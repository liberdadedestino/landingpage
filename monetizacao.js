/* Guia SC Turismo — monetização (Civitatis + Amazon + AdSense)
 *
 * COMO LIGAR: preencha os IDs abaixo depois de criar as contas
 * (passo a passo em MONETIZACAO.md). Enquanto um campo estiver vazio,
 * nada daquele programa aparece no site — sem link quebrado, sem anúncio.
 * Nunca invente um ID: use só o que o painel de cada programa mostrar.
 */
window.MONETIZACAO = {
  // Civitatis: número de afiliado do painel (só dígitos, ex.: "12345")
  civitatis_aid: "",
  // Amazon Associados BR: sua tag de associado (ex.: "guiascturismo-20")
  amazon_tag: "",
  // Google AdSense: ID do cliente (ex.: "ca-pub-1234567890123456")
  adsense_client_id: "ca-pub-7045596716232854",
  // AdSense: IDs dos blocos de anúncio criados no painel (só dígitos).
  // Um slot só aparece se client_id E o slot dele estiverem preenchidos.
  adsense_slot_home: "1833391490",
  adsense_slot_rodape: "6620181295"
};

(function () {
  "use strict";
  var cfg = window.MONETIZACAO || {};
  var aid = String(cfg.civitatis_aid || "").trim();
  var tag = String(cfg.amazon_tag || "").trim();
  var client = String(cfg.adsense_client_id || "").trim();
  var slotHome = String(cfg.adsense_slot_home || "").trim();
  var slotRodape = String(cfg.adsense_slot_rodape || "").trim();

  var temCivitatis = /^\d+$/.test(aid);
  var temAmazon = /^[A-Za-z0-9][A-Za-z0-9-]*$/.test(tag);
  var temAdsense = /^ca-pub-\d+$/.test(client);
  if (!temCivitatis && !temAmazon && !temAdsense) return; // site idêntico sem IDs

  var css = document.createElement("style");
  css.textContent =
    ".monetizacao{margin:2.8rem 0}" +
    ".monetizacao .grade-botoes{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:1rem;margin-top:1rem}" +
    ".monetizacao .botao-passeio{display:block;background:#fff;border:1.5px solid var(--linha);border-radius:16px;padding:1.1rem 1.2rem;text-decoration:none;color:var(--grafite);box-shadow:0 8px 28px rgba(34,36,42,.07);transition:transform .25s,box-shadow .25s}" +
    ".monetizacao .botao-passeio:hover{transform:translateY(-3px);box-shadow:0 14px 34px rgba(143,10,32,.14)}" +
    ".monetizacao .botao-passeio strong{display:block;color:var(--vermelho-escuro);font-size:1.02rem}" +
    ".monetizacao .botao-passeio small{color:var(--muted)}" +
    ".monetizacao .divulgacao{font-size:.82rem;color:var(--muted);margin-top:1rem}" +
    ".anuncio{margin:2.2rem 0;text-align:center}" +
    ".anuncio .rotulo{display:block;font-size:.68rem;letter-spacing:.18em;text-transform:uppercase;color:var(--muted);margin-bottom:.35rem}";
  document.head.appendChild(css);

  function el(html) {
    var d = document.createElement("div");
    d.innerHTML = html;
    return d.firstElementChild;
  }
  function depoisDe(referencia, node) {
    if (referencia && referencia.parentNode) {
      referencia.parentNode.insertBefore(node, referencia.nextSibling);
    }
  }
  var divulgacao =
    '<p class="divulgacao">Alguns links desta página são de afiliado: se você reservar por eles, ' +
    "o Guia SC Turismo recebe uma comissão sem custo extra para você. Isso ajuda a manter o guia no ar. 💚</p>";

  /* ---------- Civitatis: passeios e ingressos (inventário confirmado) ---------- */
  if (temCivitatis) {
    var destinos = [
      { nome: "Balneário Camboriú", url: "https://www.civitatis.com/br/balneario-camboriu/", detalhe: "FG Big Wheel, Cristo Luz, Oceanic Aquarium e excursões" },
      { nome: "Florianópolis", url: "https://www.civitatis.com/br/florianopolis/", detalhe: "Tour completo, barco pirata, Ilha do Campeche e mais" },
      { nome: "Penha · Beto Carrero", url: "https://www.civitatis.com/br/penha/", detalhe: "Ingressos do Beto Carrero World e excursões da região" }
    ];
    var botoes = destinos.map(function (d) {
      return '<a class="botao-passeio" href="' + d.url + "?aid=" + encodeURIComponent(aid) +
        '" target="_blank" rel="sponsored nofollow noopener"><strong>Passeios e ingressos em ' +
        d.nome + "</strong><small>" + d.detalhe + " · reserve na Civitatis</small></a>";
    }).join("");
    var secao = el(
      '<section class="monetizacao" id="passeios"><h2>Passeios e ingressos em SC</h2>' +
      '<p class="sub">Atividades e excursões reserváveis nos destinos mais procurados do estado.</p>' +
      '<div class="grade-botoes">' + botoes + "</div>" + divulgacao + "</section>"
    );
    depoisDe(document.getElementById("hoje"), secao);
  }

  /* ---------- Amazon: acessórios de viagem ---------- */
  if (temAmazon) {
    var itens = [
      { nome: "Mochilas de viagem", busca: "mochila de viagem" },
      { nome: "Malas e organizadores", busca: "mala de viagem organizador" },
      { nome: "Acessórios de praia", busca: "acessorios de praia" },
      { nome: "Capas de chuva e trilha", busca: "capa de chuva trilha" }
    ];
    var botoesAmazon = itens.map(function (i) {
      return '<a class="botao-passeio" href="https://www.amazon.com.br/s?k=' +
        encodeURIComponent(i.busca) + "&tag=" + encodeURIComponent(tag) +
        '" target="_blank" rel="sponsored nofollow noopener"><strong>' + i.nome +
        "</strong><small>Ver opções na Amazon</small></a>";
    }).join("");
    var secaoAmazon = el(
      '<section class="monetizacao" id="acessorios"><h2>Para a sua viagem</h2>' +
      '<p class="sub">Acessórios úteis para aproveitar Santa Catarina.</p>' +
      '<div class="grade-botoes">' + botoesAmazon + "</div>" +
      (temCivitatis ? "" : divulgacao) + "</section>"
    );
    depoisDe(document.getElementById("parcerias"), secaoAmazon);
  }

  /* ---------- AdSense: slots responsivos rotulados ---------- */
  if (temAdsense && (/^\d+$/.test(slotHome) || /^\d+$/.test(slotRodape))) {
    var script = document.createElement("script");
    script.async = true;
    script.crossOrigin = "anonymous";
    script.src = "https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=" +
      encodeURIComponent(client);
    document.head.appendChild(script);

    function slot(id, ancora) {
      if (!/^\d+$/.test(id)) return;
      var bloco = el(
        '<div class="anuncio" aria-label="Publicidade"><span class="rotulo">Publicidade</span>' +
        '<ins class="adsbygoogle" style="display:block" data-ad-client="' + client +
        '" data-ad-slot="' + id + '" data-ad-format="auto" data-full-width-responsive="true"></ins></div>'
      );
      depoisDe(ancora, bloco);
      (window.adsbygoogle = window.adsbygoogle || []).push({});
    }
    slot(slotHome, document.getElementById("video"));
    slot(slotRodape, document.getElementById("parcerias"));
  }
})();
