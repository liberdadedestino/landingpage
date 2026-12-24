#!/usr/bin/env python3
"""Coleta eventos do portal oficial Descubra SC (https://descubra.sc.gov.br).

Uso: python3 eventos_descubra.py > eventos.json
Fonte pública oficial do Governo de SC. Respeite os termos do portal:
atribua a fonte (Descubra SC) e linke para a página oficial.
Não inventa eventos: só extrai nome/data/cidade/região/preço exibidos.
Se o layout mudar, o script retorna lista vazia em vez de chutar.
"""
import json, re, sys, urllib.request

URL = "https://descubra.sc.gov.br"

def main():
    req = urllib.request.Request(URL, headers={"User-Agent": "GuiaSCTurismo/1.0 (+https://liberdadedestino.github.io/landingpage/)"})
    html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")
    texto = re.sub(r"<[^>]+>", "\n", html)
    linhas = [l.strip() for l in texto.splitlines() if l.strip()]
    eventos, i = [], 0
    padrao_data = re.compile(r"^(\d{2} (jan|fev|mar|abr|mai|jun|jul|ago|set|out|nov|dez))(\d{2} (jan|fev|mar|abr|mai|jun|jul|ago|set|out|nov|dez))?$")
    while i < len(linhas) - 2:
        if padrao_data.match(linhas[i]):
            nome, local = linhas[i + 1], linhas[i + 2]
            cidade, _, regiao = local.partition(" - ")
            preco = linhas[i - 1] if i and (linhas[i - 1] == "GRÁTIS" or linhas[i - 1].startswith("R$")) else ""
            eventos.append({"data": linhas[i], "nome": nome, "cidade": cidade,
                            "regiao": regiao, "preco": preco, "fonte": URL})
            i += 3
        else:
            i += 1
    json.dump({"fonte": URL, "total": len(eventos), "eventos": eventos},
              sys.stdout, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
