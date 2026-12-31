#!/usr/bin/env python3
"""Hub diário Guia SC Turismo — busca notícias reais de Santa Catarina via RSS.

Categorias: Turismo, Eventos, Natureza e Qualidade de Vida.
Somente biblioteca padrão. Se nenhum feed responder (ou nenhuma notícia
passar no filtro), mantém o dados.json anterior e sai com erro — nunca
grava notícia inventada. Título, resumo, fonte, link e data vêm do feed.

Cada edição do dia também é arquivada em arquivo.json (seção "Edições
anteriores" da página): itens com a data da edição, deduplicados por
link, retenção de 30 dias e teto de 720 itens (30 dias × 24), para o
arquivo não inchar o repositório. Arquivo ausente/corrompido recomeça
do zero sem quebrar a edição do dia.

O campo "defesa_civil" traz os alertas/avisos recentes da Defesa Civil
de SC (seção "Defesa Civil SC — Alertas"): o site oficial não expõe RSS
acessível, então a coleta usa o Google News restrito ao domínio
defesacivil.sc.gov.br, filtrando só títulos de alerta/tempo severo dos
últimos 7 dias (até 6 itens). Se a fonte falhar, os itens da edição
anterior são mantidos — alerta nunca é inventado.
"""

import html
import json
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent
SAIDA = BASE / "dados.json"
ARQUIVO = BASE / "arquivo.json"
FUSO_BRASILIA = timezone(timedelta(hours=-3))
LIMITE_TOTAL = 24
LIMITE_POR_CATEGORIA = 8
# Arquivo de edições anteriores: últimos 30 dias, no máximo 720 itens.
RETENCAO_ARQUIVO_DIAS = 30
LIMITE_ARQUIVO_ITENS = 720


def _google_news(consulta):
    q = urllib.parse.quote(consulta + " when:30d")
    return f"https://news.google.com/rss/search?q={q}&hl=pt-BR&gl=BR&ceid=BR:pt-419"


# (categoria, nome do feed, url)
FEEDS = [
    ("Turismo", "Google News", _google_news("turismo Santa Catarina")),
    ("Turismo", "Google News", _google_news('turismo Florianópolis OR "Balneário Camboriú" OR Blumenau OR Pomerode')),
    ("Eventos", "Google News", _google_news('evento OR festival OR festa OR show "Santa Catarina"')),
    ("Eventos", "Google News", _google_news('Oktoberfest OR Sommerfest OR "festa" Blumenau OR Pomerode OR Florianópolis')),
    ("Natureza", "Google News", _google_news('natureza OR parque OR trilha OR cachoeira OR "meio ambiente" "Santa Catarina"')),
    ("Natureza", "Google News", _google_news('praia OR "Bandeira Azul" OR baleia OR tartaruga "Santa Catarina"')),
    ("Qualidade de Vida", "Google News", _google_news('"qualidade de vida" OR "bem-estar" OR saúde OR mobilidade "Santa Catarina"')),
    ("Qualidade de Vida", "Google News", _google_news('Florianópolis OR Blumenau OR Joinville "qualidade de vida" OR "melhor cidade"')),
    ("Qualidade de Vida", "Google News", _google_news('"melhor cidade para morar" OR IDH OR "índice de qualidade de vida" "Santa Catarina"')),
    ("Qualidade de Vida", "Google News", _google_news('ciclovia OR "parque urbano" OR revitalização OR orla Florianópolis OR Blumenau OR Joinville OR "Balneário Camboriú"')),
    ("Qualidade de Vida", "Google News", _google_news('saneamento OR arborização OR "bem-estar" OR lazer "Santa Catarina" cidade')),
    # Feeds locais genéricos: categoria detectada pelo conteúdo.
    (None, "SC Todo Dia", "https://sctd.com.br/feed/"),
    (None, "Floripa.com", "https://floripa.com/feed/"),
    # Fontes oficiais do setor (testadas em 17/12/2026): os sites oficiais
    # não expõem RSS estável (descubrasc.com.br é SPA sem feed; portais
    # .gov.br não responderam ao /feed/), então coletamos via Google News
    # restrito ao domínio oficial — título/link/data são da matéria oficial
    # e a fonte exibida identifica o órgão. Santur foi extinta e a pasta
    # virou Secretaria de Estado do Turismo (Setur/SC), via noticias.sc.gov.br.
    (None, "Governo de SC / Setur (oficial)", _google_news("site:noticias.sc.gov.br turismo")),
    (None, "Prefeitura de Blumenau (oficial)", _google_news("site:blumenau.sc.gov.br turismo OR evento OR festa")),
    (None, "Prefeitura de Florianópolis (oficial)", _google_news("site:pmf.sc.gov.br turismo OR evento OR festa")),
    (None, "Prefeitura de Balneário Camboriú (oficial)", _google_news("site:bc.sc.gov.br turismo OR evento OR festa")),
    (None, "Prefeitura de Pomerode (oficial)", _google_news("site:pomerode.sc.gov.br turismo OR festa OR evento")),
    (None, "Portal de Turismo de Penha (oficial)", _google_news("site:penha.sc.gov.br turismo OR festa OR evento")),
]

# Palavras que precisam aparecer no título, por categoria.
PALAVRAS_TITULO = {
    "Turismo": [
        "turismo", "turista", "turístico", "turística", "viagem", "roteiro",
        "hotel", "pousada", "hospedagem", "destino", "temporada", "cruzeiro",
        "visitante", "beto carrero", "gastronomia", "restaurante", "verão",
    ],
    "Eventos": [
        "evento", "festival", "festa", "show", "feira", "oktoberfest",
        "sommerfest", "natal", "réveillon", "reveillon", "carnaval",
        "congresso", "exposição", "espetáculo", "programação",
    ],
    "Natureza": [
        "natureza", "parque", "trilha", "cachoeira", "catarata", "praia",
        "baleia", "tartaruga", "meio ambiente", "preservação", "reserva",
        "serra", "cânion", "canion", "mata", "rio", "lagoa", "ilha",
        "bandeira azul", "ecoturismo", "fauna", "flora",
    ],
    "Qualidade de Vida": [
        "qualidade de vida", "bem-estar", "saúde", "mobilidade", "parque",
        "ciclovia", "educação", "segurança", "saneamento", "arborização",
        "lazer", "esporte", "cultura", "moradia", "transporte", "idh",
        "melhor cidade", "para morar", "praça", "revitalização", "orla",
    ],
}

# Para feeds genéricos, detecta a categoria pelo conteúdo (ordem importa).
DETECTAR_CATEGORIA = [
    ("Eventos", PALAVRAS_TITULO["Eventos"]),
    ("Natureza", PALAVRAS_TITULO["Natureza"]),
    ("Qualidade de Vida", ["qualidade de vida", "bem-estar", "ciclovia", "mobilidade"]),
    ("Turismo", PALAVRAS_TITULO["Turismo"]),
]

REGIOES = [
    (["pomerode"], "Pomerode"),
    (["blumenau"], "Vale Europeu"),
    (["florianópolis", "florianopolis", "floripa", "lagoa da conceição", "são josé", "palhoça", "biguaçu"], "Grande Floripa"),
    (["balneário camboriú", "balneario camboriu", "itajaí", "itajai", "bombinhas", "penha", "navegantes", "piçarras", "picarras", "itapema", "porto belo"], "Litoral Norte"),
    (["joinville", "jaraguá", "jaragua", "são francisco do sul"], "Norte do Estado"),
    (["urubici", "são joaquim", "sao joaquim", "serra catarinense", "corvo branco", "rio do rastro", "lages", "bom jardim da serra"], "Serra Catarinense"),
    (["criciúma", "criciuma", "tubarão", "tubarao", "garopaba", "praia do rosa", "laguna", "araranguá", "ararangua", "imbituba", "sul de sc", "sul catarinense"], "Sul do Estado"),
    (["chapecó", "chapeco", "oeste catarinense", "oeste de sc", "treze tílias", "treze tilias", "piratuba", "concórdia", "concordia"], "Oeste Catarinense"),
]

HASHTAGS = [
    ("florianópolis|floripa", "#Florianopolis"),
    ("balneário camboriú", "#BalnearioCamboriu"),
    ("blumenau", "#Blumenau"),
    ("pomerode", "#Pomerode"),
    ("serra|urubici|são joaquim", "#SerraCatarinense"),
    ("praia do rosa|garopaba", "#PraiaDoRosa"),
    ("beto carrero|penha", "#BetoCarrero"),
    ("oktoberfest", "#OktoberfestBlumenau"),
    ("natureza|parque|trilha", "#NaturezaSC"),
    ("turismo", "#TurismoSC"),
]


def limpar_texto(bruto, limite=280):
    texto = re.sub(r"<[^>]+>", " ", bruto or "")
    texto = html.unescape(texto)
    texto = re.sub(r"\s+", " ", texto).strip()
    texto = re.sub(r"\s*The post .*? appeared first on .*?$", "", texto).strip()
    if len(texto) > limite:
        texto = texto[: limite - 1].rsplit(" ", 1)[0] + "…"
    return texto


def baixar_feed(url):
    req = urllib.request.Request(
        url, headers={"User-Agent": "GuiaSCTurismo/2.0 (+https://github.com/liberdadedestino/landingpage)"}
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read()


def campo(item, tag):
    el = item.find(tag)
    return (el.text or "").strip() if el is not None and el.text else ""


def extrair_imagem(item, descricao_bruta=""):
    """Imagem real do item RSS: media:content/thumbnail, enclosure ou <img>."""
    candidatos = []
    for el in item.iter():
        tag = el.tag.rsplit("}", 1)[-1].lower()
        if tag in ("content", "thumbnail") and el.get("url"):
            tipo = (el.get("type") or el.get("medium") or "").lower()
            if not tipo or "image" in tipo:
                candidatos.append(el.get("url"))
        elif tag == "enclosure" and el.get("url"):
            if "image" in (el.get("type") or "").lower():
                candidatos.append(el.get("url"))
    if not candidatos and descricao_bruta:
        m = re.search(r"<img[^>]+src=[\"\']([^\"\']+)[\"\']", descricao_bruta, re.I)
        if m:
            candidatos.append(html.unescape(m.group(1)))
    for url in candidatos:
        url = (url or "").strip()
        if url.startswith(("http://", "https://")) and not re.search(
            r"(1x1|pixel|tracking|spacer|logo|icon)", url, re.I
        ):
            return url
    return ""


def contem_palavra(texto, palavras):
    return any(re.search(r"\b" + re.escape(p) + r"\b", texto) for p in palavras)


def detectar_regiao(texto):
    baixo = texto.lower()
    for termos, regiao in REGIOES:
        if any(t in baixo for t in termos):
            return regiao
    return "Estadual"


def detectar_categoria(titulo_baixo):
    for categoria, palavras in DETECTAR_CATEGORIA:
        if contem_palavra(titulo_baixo, palavras):
            return categoria
    return None


def formatar_data(pub_date):
    try:
        dt = parsedate_to_datetime(pub_date)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(FUSO_BRASILIA).strftime("%d/%m/%Y às %H:%M"), dt
    except (TypeError, ValueError):
        return pub_date, None


def coletar():
    noticias = []
    vistos = set()
    titulos_vistos = []
    feeds_ok = 0
    for categoria_feed, nome_feed, url in FEEDS:
        time.sleep(1)
        try:
            raiz = ET.fromstring(baixar_feed(url))
        except Exception as exc:
            print(f"AVISO: feed {nome_feed} ({categoria_feed or 'geral'}) falhou: {exc}", file=sys.stderr)
            continue
        feeds_ok += 1
        for item in raiz.findall(".//item"):
            titulo = limpar_texto(campo(item, "title"), limite=200)
            link = campo(item, "link")
            descricao_bruta = campo(item, "description")
            resumo = limpar_texto(descricao_bruta)
            imagem = extrair_imagem(item, descricao_bruta)
            if not titulo or not link.startswith(("http://", "https://")):
                continue
            fonte_el = item.find("source")
            fonte = limpar_texto(fonte_el.text, limite=60) if fonte_el is not None and fonte_el.text else nome_feed
            oficial = "(oficial)" in nome_feed
            if oficial:
                fonte = nome_feed
            if fonte and titulo.lower().endswith(f" - {fonte.lower()}"):
                titulo = titulo[: -(len(fonte) + 3)].strip()
            if " | " in titulo and fonte.split()[0].lower() in titulo.rsplit(" | ", 1)[1].lower():
                titulo = titulo.rsplit(" | ", 1)[0].strip()
            titulo_baixo = titulo.lower()
            categoria = categoria_feed or detectar_categoria(titulo_baixo)
            if categoria is None:
                continue
            if not contem_palavra(titulo_baixo, PALAVRAS_TITULO[categoria]):
                continue
            if "pancho" in fonte.lower() or "pancho" in titulo_baixo:
                continue  # fonte bloqueada pelo Luiz (19/12/2026)
            if contem_palavra(titulo_baixo, ["morre", "morte", "acidente", "preso", "crime", "homicídio", "homicidio", "assassinato",
                 "campeonato", "escolinha", "escolinhas", "recesso", "defesa civil", "concurso público",
                 "guarda municipal", "licitação", "edital de chamamento",
                 "restrição de trânsito", "interdição", "combate policial",
                 # Só turismo/eventos/lazer de SC (regra do Luiz, 19/12/2026):
                 "câmera de vigilância", "vigilância", "celesc", "ar-condicionado",
                 "saúde mental", "hospital", "uti", "utis", "motolância", "motolâncias",
                 "saneamento", "esgoto", "concretagem", "secretaria municipal",
                 "furto", "empregos", "paraná", "rio grande do sul", "creche",
                 "casa destruída", "trânsito", "segurança", "política", "orçamento",
                 "centro-oeste", "arrecadação", "bem-estar animal", "mpox",
                 "ministério da saúde", "saúde", "mobilidade", "serviços municipais",
                 "ambulância", "ambulâncias", "maior são joão",
                 # Fora de tema vistos na auditoria de 26/12/2026:
                 "procon", "trocar seu presente", "troca de presente",
                 "cursos gratuitos", "curso gratuito", "futuros médicos",
                 "médicos aprendem", "medicina",
                 # Fora de tema vistos na auditoria de 27/12/2026:
                 "furtado", "furtada", "roubado", "roubada", "upa",
                 "unidade de pronto atendimento", "aviso de pauta",
                 "curitiba", "diversão e arte", "itapetininga",
                 # Fora de tema vistos na auditoria de 28/12/2026:
                 "alagoas", "reservação de água", "emasa",
                 "restrição à navegação", "capitania dos portos",
                 "produtor de água", "abordagem da polícia", "polícia",
                 # Fora de tema vistos na auditoria de 29/12/2026:
                 "incêndio", "incendio", "cepon", "oncológico", "oncologico",
                 "pacientes", "bloqueio", "bloqueios", "educação especial",
                 "parques tecnológicos", "parque tecnológico",
                 "dores de cabeça", "cidade mineira", "minas gerais",
                 "redemoinho", "tempestade de areia", "interditado",
                 "interditados", "interditada", "interditadas",
                 # Fora de tema vistos na auditoria de 30/12/2026:
                 "pega fogo", "pegou fogo", "exportações", "exportacoes",
                 "floram -", "fundação municipal do meio ambiente",
                 "pega jacaré", "troca beijos", "crescimento econômico",
                 "contas em dia", "funchal",
                 "parque de santa catarina",
                 # Fora de tema vistos na auditoria de 31/12/2026:
                 "tomba", "sai da pista", "valeta", "defeito no freio",
                 "apreendido pela prf", "brasília lidera",
                 "brasilia lidera"]) or "funchal" in fonte.lower():
                continue  # Funchal/Portugal: "Santa Catarina" fora de SC
            palavras_titulo = set(re.findall(r"[a-zà-ÿ]{4,}", titulo_baixo))
            # 0.5 (era 0.6): em 30/12/2026 a mesma história de Cabeçudas
            # entrou 2x com títulos diferentes (sobreposição 0,56).
            if any(len(palavras_titulo & outro) / max(1, min(len(palavras_titulo), len(outro))) > 0.5
                   for outro in titulos_vistos):
                continue
            chave = link.split("?")[0].rstrip("/").lower()
            titulo_chave = re.sub(r"\W+", "", titulo_baixo)
            if chave in vistos or titulo_chave in vistos:
                continue
            vistos.add(chave)
            vistos.add(titulo_chave)
            titulos_vistos.append(palavras_titulo)
            if resumo.lower().startswith(titulo_baixo[:60]):
                resumo = ""
            data_fmt, dt = formatar_data(campo(item, "pubDate"))
            texto = f"{titulo} {resumo}"
            noticias.append({
                "_dt": dt or datetime.min.replace(tzinfo=timezone.utc),
                "fonte": fonte,
                "regiao": detectar_regiao(texto),
                "categoria": categoria,
                "titulo": titulo,
                "resumo": resumo or "Leia a matéria completa na fonte.",
                "link": link,
                "imagem": imagem,
                "data": data_fmt,
                "relevancia": "Alta" if oficial or contem_palavra(
                    titulo_baixo, ["turismo", "turista", "turistas", "festival", "oktoberfest", "inaugura", "recorde"]
                ) else "Média",
            })
    return feeds_ok, noticias


def selecionar(noticias):
    """Até LIMITE_POR_CATEGORIA por categoria, total LIMITE_TOTAL, recentes primeiro.

    Duas passadas: primeiro reserva uma cota igual para cada categoria
    (para uma categoria com menos destaques, como Qualidade de Vida, não
    ficar de fora quando as outras enchem o total), depois preenche as
    vagas restantes com as melhores que sobraram.
    """
    noticias.sort(key=lambda n: (n["relevancia"] == "Alta", n["_dt"]), reverse=True)
    categorias = {n["categoria"] for n in noticias}
    cota = max(1, LIMITE_TOTAL // max(1, len(categorias)))
    por_categoria = {}
    selecionadas = []
    escolhidas = set()
    for limite in (cota, LIMITE_POR_CATEGORIA):
        for n in noticias:
            if len(selecionadas) >= LIMITE_TOTAL:
                break
            if id(n) in escolhidas:
                continue
            if por_categoria.get(n["categoria"], 0) >= limite:
                continue
            por_categoria[n["categoria"]] = por_categoria.get(n["categoria"], 0) + 1
            selecionadas.append(n)
            escolhidas.add(id(n))
    # Destaques (Alta) primeiro na página, depois por data.
    selecionadas.sort(key=lambda n: (n["relevancia"] == "Alta", n["_dt"]), reverse=True)
    # Giro de regiões (regra do Luiz, 18/12/2026): nunca duas seguidas da
    # mesma região quando houver alternativa, preservando a ordem acima.
    # Busca com retrocesso (30/12/2026): o giro guloso encalhava duas
    # "Estadual" seguidas no fim mesmo havendo arranjo válido. Tenta os
    # itens na ordem original e poda quando uma região passa da metade
    # do que resta; se não houver arranjo, cai no guloso.
    def girar(restantes, ultima, orcamento):
        if not restantes:
            return []
        if orcamento[0] <= 0:
            return None
        orcamento[0] -= 1
        contagens = {}
        for n in restantes:
            contagens[n["regiao"]] = contagens.get(n["regiao"], 0) + 1
        if max(contagens.values()) > (len(restantes) + 1) // 2:
            return None
        vistos_regiao = set()
        for i, n in enumerate(restantes):
            if n["regiao"] == ultima or n["regiao"] in vistos_regiao:
                continue
            vistos_regiao.add(n["regiao"])
            resto = girar(restantes[:i] + restantes[i + 1:], n["regiao"], orcamento)
            if resto is not None:
                return [n] + resto
        return None

    giradas = girar(list(selecionadas), None, [20000])
    if giradas is None:
        giradas, restantes = [], list(selecionadas)
        while restantes:
            idx = next((i for i, n in enumerate(restantes)
                        if not giradas or n["regiao"] != giradas[-1]["regiao"]), 0)
            giradas.append(restantes.pop(idx))
    selecionadas = giradas
    resultado = []
    for i, n in enumerate(selecionadas, start=1):
        n = dict(n)
        n.pop("_dt", None)
        resultado.append({"id": i, **n})
    return resultado


def montar_tags(noticias):
    texto = " ".join(f"{n['titulo']} {n['resumo']}".lower() for n in noticias)
    contagens = sorted(
        ((len(re.findall(padrao, texto)), tag) for padrao, tag in HASHTAGS),
        key=lambda x: -x[0],
    )
    tags = []
    for qtd, tag in contagens[:10]:
        volume = "Alto" if qtd >= 3 else "Médio" if qtd >= 1 else "Baixo"
        tendencia = "🔥 Alta" if qtd >= 3 else "↗️ Subindo" if qtd >= 1 else "↔️ Estável"
        tags.append({"tag": tag, "volume": volume, "tendencia": tendencia})
    return tags


def _chave_link(link):
    return (link or "").split("?")[0].split("#")[0].rstrip("/").lower()


def _data_edicao(item):
    try:
        return datetime.strptime(item.get("edicao", ""), "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def carregar_arquivo():
    """Itens já arquivados; arquivo ausente/corrompido vira lista vazia."""
    try:
        dados = json.loads(ARQUIVO.read_text(encoding="utf-8"))
        itens = dados.get("itens") if isinstance(dados, dict) else None
        if not isinstance(itens, list):
            return []
        return [i for i in itens if isinstance(i, dict) and i.get("link") and _data_edicao(i)]
    except (OSError, ValueError):
        return []


def arquivar_edicao(noticias, dia):
    """Acumula a edição do dia no arquivo.json (dedup por link, retenção).

    A edição mais recente de um link vence (se a mesma matéria voltar em
    outro dia, fica com a data nova). Itens fora da janela de retenção ou
    acima do teto são descartados, os mais antigos primeiro.
    """
    corte = dia - timedelta(days=RETENCAO_ARQUIVO_DIAS - 1)
    vistos = set()
    itens = []
    novos = [{**n, "edicao": dia.isoformat()} for n in noticias]
    for item in novos + carregar_arquivo():
        chave = _chave_link(item.get("link"))
        data = _data_edicao(item)
        if not chave or chave in vistos or data is None or data < corte or data > dia:
            continue
        vistos.add(chave)
        itens.append(item)
    itens.sort(key=lambda i: i["edicao"], reverse=True)
    itens = itens[:LIMITE_ARQUIVO_ITENS]
    payload = {
        "atualizado_em": datetime.now(FUSO_BRASILIA).strftime("%d/%m/%Y às %H:%M"),
        "retencao_dias": RETENCAO_ARQUIVO_DIAS,
        "total": len(itens),
        "itens": itens,
    }
    temporario = ARQUIVO.with_suffix(".json.tmp")
    temporario.write_text(json.dumps(payload, ensure_ascii=False, indent=4) + "\n", encoding="utf-8")
    temporario.replace(ARQUIVO)
    return len(itens)


# --- Defesa Civil SC: alertas oficiais recentes -------------------------
# Testado em 18/12/2026: defesacivil.sc.gov.br não respondeu direto nem
# expõe /feed/ acessível; o Google News restrito ao domínio oficial
# retorna os alertas reais (título/data/link da matéria oficial).
DEFESA_CIVIL_CONSULTAS = [
    "site:defesacivil.sc.gov.br alerta",
    "site:defesacivil.sc.gov.br",
]
DEFESA_CIVIL_PALAVRAS = [
    "alerta", "observação", "observacao", "temporal", "temporais",
    "tempestade", "granizo", "ciclone", "tornado", "enchente",
    "alagamento", "enxurrada", "vendaval", "rajada", "chuva intensa",
    "chuva pontualmente", "risco", "inundação", "inundacao",
    "deslizamento", "onda de calor", "calor", "frio intenso", "geada",
]
LIMITE_DEFESA_CIVIL = 6
JANELA_DEFESA_CIVIL_DIAS = 1  # só alertas das últimas 24h (pedido do Luiz)


def coletar_defesa_civil():
    """Alertas recentes da Defesa Civil SC; lista vazia se a fonte falhar."""
    itens = []
    vistos = set()
    corte = datetime.now(timezone.utc) - timedelta(days=JANELA_DEFESA_CIVIL_DIAS)
    for consulta in DEFESA_CIVIL_CONSULTAS:
        time.sleep(1)
        try:
            raiz = ET.fromstring(baixar_feed(_google_news(consulta)))
        except Exception as exc:
            print(f"AVISO: Defesa Civil ({consulta}) falhou: {exc}", file=sys.stderr)
            continue
        for item in raiz.findall(".//item"):
            titulo = limpar_texto(campo(item, "title"), limite=220)
            link = campo(item, "link")
            if not titulo or not link.startswith(("http://", "https://")):
                continue
            for sufixo in (" - Defesa Civil – SC", " – Defesa Civil – SC"):
                if titulo.endswith(sufixo):
                    titulo = titulo[: -len(sufixo)].strip()
            if not contem_palavra(titulo.lower(), DEFESA_CIVIL_PALAVRAS):
                continue
            data_fmt, dt = formatar_data(campo(item, "pubDate"))
            if dt is None or dt < corte:
                continue
            # Alertas trazem a data no título ("ALERTA – 14/12 03:41 – ...");
            # o Google às vezes reindexa aviso antigo com data nova, então a
            # data do título manda: fora da janela, fora da lista.
            m = re.search(r"\b(\d{2})/(\d{2})\b", titulo)
            if m:
                hoje = datetime.now(FUSO_BRASILIA).date()
                try:
                    data_titulo = hoje.replace(day=int(m.group(1)), month=int(m.group(2)))
                except ValueError:
                    data_titulo = None
                if data_titulo and not (0 <= (hoje - data_titulo).days <= JANELA_DEFESA_CIVIL_DIAS):
                    continue
            chave = _chave_link(link)
            titulo_chave = re.sub(r"\W+", "", titulo.lower())
            if chave in vistos or titulo_chave in vistos:
                continue
            vistos.add(chave)
            vistos.add(titulo_chave)
            itens.append({
                "_dt": dt,
                "titulo": titulo,
                "link": link,
                "data": data_fmt,
                "fonte": "Defesa Civil de Santa Catarina (oficial)",
            })
    itens.sort(key=lambda i: i["_dt"], reverse=True)
    resultado = []
    for i in itens[:LIMITE_DEFESA_CIVIL]:
        i = dict(i)
        i.pop("_dt", None)
        resultado.append(i)
    return resultado


def defesa_civil_anterior():
    """Itens da edição anterior, para não apagar alertas se a fonte cair."""
    try:
        dados = json.loads(SAIDA.read_text(encoding="utf-8"))
        itens = dados.get("defesa_civil") if isinstance(dados, dict) else None
        if isinstance(itens, list):
            return [i for i in itens if isinstance(i, dict) and i.get("titulo") and i.get("link")]
    except (OSError, ValueError):
        pass
    return []


def prerender_index(payload):
    """Embute as noticias do dia no HTML da home (visivel sem JavaScript,
    para buscadores/AdSense). O JS da pagina substitui pelos cards com foto
    quando carrega. Falha aqui nao invalida a edicao."""
    import html as _html
    index = BASE / "index.html"
    try:
        pagina = index.read_text(encoding="utf-8")
    except OSError:
        return False
    itens = []
    for n in payload.get("noticias", [])[:24]:
        titulo = _html.escape(str(n.get("titulo", "")).strip())
        if not titulo:
            continue
        link = str(n.get("link", "")).strip()
        if not link.startswith(("http://", "https://")):
            link = "#hoje"
        meta = " · ".join(x for x in [str(n.get("categoria", "")).strip(),
                                      str(n.get("regiao", "")).strip(),
                                      str(n.get("data", "")).strip()] if x)
        fonte = _html.escape(str(n.get("fonte", "")).strip())
        itens.append(
            '<article class="card prerender"><div class="corpo">'
            f'<div class="meta"><span class="selo">{_html.escape(meta)}</span></div>'
            f'<h3><a href="{_html.escape(link, quote=True)}" target="_blank" rel="noopener">{titulo}</a></h3>'
            f'<p>Fonte: {fonte}. Curadoria do Guia SC Turismo: turismo, eventos e lazer em Santa Catarina.</p>'
            '</div></article>')
    bloco = "<!--PRERENDER:NOTICIAS-->" + "".join(itens) + "<!--/PRERENDER:NOTICIAS-->"
    import re as _re
    if "<!--PRERENDER:NOTICIAS-->" in pagina:
        pagina = _re.sub(r"<!--PRERENDER:NOTICIAS-->.*?<!--/PRERENDER:NOTICIAS-->",
                         lambda m: bloco, pagina, flags=_re.S)
    else:
        pagina = pagina.replace('<div class="grade" id="noticias"></div>',
                                '<div class="grade" id="noticias">' + bloco + "</div>", 1)
    atualizado = _html.escape(str(payload.get("atualizado_em", "")))
    pagina = _re.sub(r'(<span class="atualizado" id="atualizado">).*?(</span>)',
                     lambda m: m.group(1) + "Atualizado em " + atualizado + m.group(2),
                     pagina, count=1, flags=_re.S)
    index.write_text(pagina, encoding="utf-8")
    return True


def main():
    feeds_ok, noticias = coletar()
    if feeds_ok == 0:
        print("ERRO: nenhum feed RSS respondeu; dados.json anterior mantido.", file=sys.stderr)
        return 1
    selecionadas = selecionar(noticias)
    if not selecionadas:
        print("ERRO: nenhuma notícia encontrada; dados.json anterior mantido.", file=sys.stderr)
        return 1

    agora_dt = datetime.now(FUSO_BRASILIA)
    agora = agora_dt.strftime("%d/%m/%Y às %H:%M")
    defesa_civil = coletar_defesa_civil()
    if not defesa_civil:
        defesa_civil = defesa_civil_anterior()
        print(f"AVISO: sem alertas novos da Defesa Civil; mantidos {len(defesa_civil)} da edição anterior.", file=sys.stderr)
    payload = {
        "atualizado_em": agora,
        "top_tags": montar_tags(selecionadas),
        "noticias": selecionadas,
        "defesa_civil": defesa_civil,
    }
    temporario = SAIDA.with_suffix(".json.tmp")
    temporario.write_text(json.dumps(payload, ensure_ascii=False, indent=4) + "\n", encoding="utf-8")
    temporario.replace(SAIDA)
    try:
        if prerender_index(payload):
            print("index.html pre-renderizado com as noticias do dia (HTML estatico).")
    except Exception as exc:
        print(f"AVISO: nao foi possivel pre-renderizar index.html: {exc}", file=sys.stderr)
    # Arquivo de edições anteriores: falha aqui não invalida a edição do dia.
    try:
        total_arquivo = arquivar_edicao(selecionadas, agora_dt.date())
        print(f"arquivo.json atualizado: {total_arquivo} itens (retenção {RETENCAO_ARQUIVO_DIAS} dias).")
    except Exception as exc:
        print(f"AVISO: não foi possível atualizar arquivo.json: {exc}", file=sys.stderr)
    por_cat = {}
    for n in selecionadas:
        por_cat[n["categoria"]] = por_cat.get(n["categoria"], 0) + 1
    print(f"dados.json atualizado: {len(selecionadas)} notícias reais de {feeds_ok} feed(s) em {agora}. Por categoria: {por_cat}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
