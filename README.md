# Guia SC Turismo — página única

Hub diário + landing page do **@guiascturismo**: tudo sobre turismo, eventos,
natureza e qualidade de vida em Santa Catarina num lugar só.

- **Defesa Civil SC — Alertas** — últimos avisos oficiais da Defesa Civil
  de Santa Catarina (tempestade severa, granizo, ciclone, tornado,
  enchente), em destaque no topo, com link para a fonte oficial e
  telefones de emergência (199/193). Junto, **previsão do tempo hoje e
  amanhã por região** (Vale do Itajaí, Litoral Norte, Florianópolis, Sul,
  Planalto e Extremo Oeste) com mini mapa esquemático de SC, via
  Open-Meteo (grátis, sem chave) direto no navegador.
- **Hoje em SC** — novidades e destaques do setor, atualizados toda manhã,
  com filtros por categoria (Turismo, Eventos, Natureza, Qualidade de Vida),
  busca e botão **"Virar pauta"** para montar a lista de temas que viram
  matérias e posts (salva no aparelho, com botão de copiar).
- **Edições anteriores** — arquivo dos últimos 30 dias do Hoje em SC, com
  abas Ontem / Últimos 7 dias / Todo o arquivo, busca, filtros por
  categoria, data da edição em cada card e "Virar pauta" também no arquivo.
- **Destinos & roteiros** — Balneário Camboriú, Blumenau, Pomerode,
  Florianópolis, Serra Catarinense/Urubici, Penha, Bombinhas e Laguna,
  com fotos reais dos destinos.
- **Parcerias** e links sociais (Instagram, Facebook e X: @guiascturismo).

Esta página **substitui a landing page separada** que existia fora deste
repositório. Depois de publicada, o link da bio do Instagram
(@guiascturismo, "Roteiros de SC") passa a apontar para cá.

## Como o robô diário funciona

- `.github/workflows/atualizar_turismo.yml` roda todo dia às **09:00 UTC
  (06:00 de Brasília)** e também pode ser disparado manualmente na aba
  **Actions → Atualizacao Diaria Guia SC Turismo → Run workflow**.
- Ele executa `scraper.py` (só biblioteca padrão do Python), que busca
  notícias reais via feeds RSS públicos (Google News por tema, SC Todo Dia
  e Floripa.com), filtra por categoria/palavra-chave, deduplica e grava
  `dados.json` (até 24 itens, com fonte, região, data e link originais).
- Se nenhum feed responder, o `dados.json` anterior é mantido e o workflow
  falha visivelmente — nenhuma notícia é inventada.
- Cada edição também é acumulada em `arquivo.json` (itens com a data da
  edição, deduplicados por link — a edição mais recente de um link vence),
  com **retenção de 30 dias e teto de 720 itens** (30 × 24), para o
  arquivo não inchar o repositório. Se o `arquivo.json` não existir ou
  estiver corrompido, ele recomeça do zero sem quebrar a edição do dia.
- O commit automático só acontece se `dados.json`/`arquivo.json` mudaram.
  O workflow já declara `permissions: contents: write` para o push funcionar.

## Como publicar (GitHub Pages)

1. No repositório, vá em **Settings → Pages**.
2. Em **Build and deployment → Source**, escolha **Deploy from a branch**.
3. Selecione a branch **`main`** e a pasta **`/ (root)`**, e salve.
4. Em alguns minutos a página fica no ar em
   `https://liberdadedestino.github.io/landingpage/`.

Depois disso, atualizar o link da bio do Instagram para esse endereço
(decisão/aprovação na conversa de marketing).

## Arquivos

- `index.html` — a página (HTML/CSS/JS puro, mobile-first, sem framework).
- `dados.json` — notícias do dia geradas pelo robô.
- `arquivo.json` — edições anteriores acumuladas pelo robô (30 dias).
- `scraper.py` — coletor RSS das 4 categorias.
- `assets/destinos/` — fotos reais dos destinos (Bombinhas e Laguna vêm do
  Wikimedia Commons, com crédito na página).
- `script.js` / `style.css` — arquivos antigos de outro projeto, não usados
  pela página atual; podem ser removidos numa limpeza futura.

## Contador de visitantes
A página mostra visitas totais e uma aproximação de "online" (abas ativas no
último minuto) via CountAPI (`countapi.mileshilliard.com`), sem cookies e sem
dados pessoais. Online em tempo real de verdade exige backend/serviço de
presença com conta própria (ex.: GoatCounter, Pusher/Ably) — o GitHub Pages é
estático. Se o serviço cair, o contador simplesmente não aparece.

## Newsletter — conectar em 2 minutos
O formulário já está na página, mas **ainda não envia para nenhum provedor**:
sem conta conectada, ele só guarda o interesse no aparelho do visitante e
avisa isso na tela (nada de fingir assinatura).
Para conectar: 1) crie uma conta gratuita no Buttondown (buttondown.com) ou
Mailchimp/Substack; 2) copie o endpoint de assinatura da sua lista;
3) no `index.html`, cole o endpoint em `const NEWSLETTER_ENDPOINT="..."`;
4) faça commit. Pronto — o formulário passa a enviar nome/e-mail de verdade.

## Fontes oficiais no robô
Além da imprensa, o `scraper.py` coleta dos canais oficiais: Governo de
SC/Setur (noticias.sc.gov.br — a Santur foi extinta e virou secretaria),
prefeituras de Blumenau, Florianópolis, Balneário Camboriú e Pomerode e o
Portal de Turismo de Penha. Esses sites não expõem RSS estável
(descubrasc.com.br é um app sem feed; os portais .gov.br não responderam ao
`/feed/` no teste de 17/12/2026), então a coleta usa o Google News restrito
ao domínio oficial, com a fonte identificada como "(oficial)" nos cards.
Descubra SC ficou de fora por não ter feed nem página raspável estável.

## Defesa Civil e previsão do tempo
O campo `defesa_civil` do `dados.json` (até 6 itens) é coletado pelo
`scraper.py` via Google News restrito a `defesacivil.sc.gov.br` — o site
oficial não expõe RSS acessível (teste em 18/12/2026) — filtrando só
títulos de alerta/tempo severo dos últimos 7 dias, deduplicados e do mais
recente para o mais antigo. Se a fonte falhar, os itens da edição anterior
são mantidos; sem alerta recente, a página mostra estado honesto e o botão
para a fonte oficial. A previsão por região usa a API pública da
Open-Meteo no navegador (temperatura atual/mín/máx, condição, chance de
chuva e vento, hoje e amanhã); se a API cair, aparece aviso sem número
inventado. Alertas oficiais continuam sendo da Defesa Civil/INMET.

## Visual v3 (17/12/2026)
- Identidade vermelho e branco premium (cores da logo do Guia SC): hero
  grande com foto real de Balneário Camboriú e overlay vermelho, faixa de
  4 destinos, cards com foto, sombra suave e cantos arredondados.
- 14 destinos com fotos reais do Wikimedia Commons (crédito em cada card,
  lazy loading). Cards de notícia usam a imagem do feed quando ela existe
  (campo `imagem` no dados.json, extraído pelo scraper de
  media:content/enclosure/<img>); sem imagem no feed, foto temática real
  da região/categoria, também com crédito.
- Seção "SC em vídeo" com embed do YouTube do canal oficial do Governo de
  Santa Catarina (Descubra SC).
