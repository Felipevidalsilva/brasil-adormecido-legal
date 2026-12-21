/* Histórias Proibidas do Brasil: idade 18+, portão "continuar lendo", Clube (e-mail/WhatsApp) e estrelas. */
(function () {
  "use strict";
  var CFG = window.HP_CFG || {};
  var END = CFG.endpoint || "";
  var LS = window.localStorage;

  function ler(k) { try { return LS.getItem(k); } catch (e) { return null; } }
  function grava(k, v) { try { LS.setItem(k, v); } catch (e) {} }
  function el(tag, attrs, html) {
    var n = document.createElement(tag);
    for (var k in attrs || {}) n.setAttribute(k, attrs[k]);
    if (html) n.innerHTML = html;
    return n;
  }
  function dispositivo() {
    var id = ler("hp_disp");
    if (!id) {
      var a = new Uint8Array(12); (window.crypto || window.msCrypto).getRandomValues(a);
      id = Array.prototype.map.call(a, function (b) { return ("0" + b.toString(16)).slice(-2); }).join("");
      grava("hp_disp", id);
    }
    return id;
  }
  function envia(dados) {
    if (!END) { console.warn("Planilha ainda não ligada (endpoint_planilha vazio)."); return Promise.resolve(); }
    dados.dispositivo = dispositivo();
    dados.pagina = location.pathname.slice(0, 200);
    return fetch(END, { method: "POST", mode: "no-cors", headers: { "Content-Type": "text/plain;charset=utf-8" },
      body: JSON.stringify(dados) }).catch(function () {});
  }

  /* ---------------- 18+ ---------------- */
  function portaIdade(depois) {
    if (ler("hp_menor") === "1") return bloqueia();
    var idade = parseInt(ler("hp_idade") || "0", 10);
    if (idade >= 18) return depois();
    var fundo = el("div", { "class": "modal-fundo idade", role: "dialog", "aria-modal": "true", "aria-labelledby": "idade-t" },
      '<div class="modal"><p class="selo">Somente maiores de 18 anos</p>' +
      '<h2 id="idade-t">Antes de abrir esta porta, quantos anos você tem?</h2>' +
      '<p>Aqui moram histórias que o Brasil tentou esquecer: terror, violência histórica, desejo e lendas que não se contam para crianças.</p>' +
      '<form novalidate><label for="idade-n">Sua idade</label>' +
      '<input id="idade-n" name="idade" type="number" inputmode="numeric" min="1" max="120" required placeholder="Ex.: 25">' +
      '<p class="erro" aria-live="polite"></p>' +
      '<button class="botao" type="submit">Entrar</button></form>' +
      '<p class="pequeno">Ao entrar você declara que a idade informada é verdadeira.</p></div>');
    document.body.appendChild(fundo);
    document.body.classList.add("travado");
    var f = fundo.querySelector("form");
    f.idade.focus();
    f.addEventListener("submit", function (ev) {
      ev.preventDefault();
      var n = parseInt(f.idade.value, 10);
      if (!n || n < 1 || n > 120) { f.querySelector(".erro").textContent = "Digite sua idade em números."; return; }
      if (n < 18) { grava("hp_menor", "1"); fundo.remove(); return bloqueia(); }
      grava("hp_idade", String(n));
      fundo.remove();
      document.body.classList.remove("travado");
      depois();
    });
  }
  function bloqueia() {
    document.body.classList.add("travado");
    document.body.appendChild(el("div", { "class": "modal-fundo idade" },
      '<div class="modal"><h2>Este conteúdo é só para maiores de 18 anos</h2>' +
      '<p>Para histórias do Brasil para todas as idades, visite o canal Brasil Adormecido no YouTube.</p>' +
      '<p><a class="botao" href="https://www.youtube.com/@brasiladormecido">Ir para o canal</a></p></div>'));
  }

  /* ---------------- Clube (captação) ---------------- */
  var aoEntrar = null;
  function abreClube(motivo, cb) {
    aoEntrar = cb || null;
    var aberto = Date.now();
    var fundo = el("div", { "class": "modal-fundo", role: "dialog", "aria-modal": "true", "aria-labelledby": "clube-t" },
      '<div class="modal"><button class="fechar" aria-label="Fechar" type="button">×</button>' +
      '<p class="selo">Clube das Histórias Proibidas · grátis</p>' +
      '<h2 id="clube-t">' + (motivo === "continuar" ? "Você quer mesmo saber como termina?" : "Entre para o Clube") + '</h2>' +
      '<p>Deixe seu e-mail ou WhatsApp e destranque o final de <strong>todas</strong> as histórias. Toda noite chega uma nova, e você fica sabendo primeiro do nosso livro proibido.</p>' +
      '<form novalidate autocomplete="on">' +
      '<label for="c-nome">Seu nome</label><input id="c-nome" name="nome" maxlength="60" autocomplete="given-name" placeholder="Como podemos te chamar?">' +
      '<label for="c-email">E-mail</label><input id="c-email" name="email" type="email" maxlength="120" autocomplete="email" placeholder="voce@email.com">' +
      '<label for="c-whats">WhatsApp com DDD</label><input id="c-whats" name="whatsapp" type="tel" maxlength="20" autocomplete="tel" placeholder="(11) 91234-5678">' +
      '<div class="armadilha" aria-hidden="true"><label>Site</label><input name="site" tabindex="-1" autocomplete="off"></div>' +
      '<label class="aceite"><input type="checkbox" name="aceite"> Aceito receber histórias e ofertas por e-mail e/ou WhatsApp. Posso sair quando quiser. <a href="' + raiz() + 'privacidade-leitores.html" target="_blank">Privacidade</a></label>' +
      '<p class="erro" aria-live="polite"></p>' +
      '<button class="botao" type="submit">' + (motivo === "continuar" ? "Destrancar o final" : "Entrar no Clube") + '</button></form></div>');
    document.body.appendChild(fundo);
    document.body.classList.add("travado");
    var f = fundo.querySelector("form");
    function fecha() { fundo.remove(); document.body.classList.remove("travado"); }
    fundo.querySelector(".fechar").addEventListener("click", fecha);
    fundo.addEventListener("click", function (ev) { if (ev.target === fundo) fecha(); });
    document.addEventListener("keydown", function esc(ev) { if (ev.key === "Escape") { fecha(); document.removeEventListener("keydown", esc); } });
    f.nome.focus();
    f.addEventListener("submit", function (ev) {
      ev.preventDefault();
      var erro = f.querySelector(".erro");
      var email = f.email.value.trim().toLowerCase();
      var whats = f.whatsapp.value.replace(/\D/g, "");
      if (!email && !whats) { erro.textContent = "Preencha o e-mail ou o WhatsApp (ou os dois)."; return; }
      if (email && !/^[^\s@]+@[^\s@]+\.[a-z]{2,}$/.test(email)) { erro.textContent = "Esse e-mail parece incompleto."; return; }
      if (whats && (whats.length < 10 || whats.length > 13)) { erro.textContent = "Digite o WhatsApp com DDD, só números."; return; }
      if (!f.aceite.checked) { erro.textContent = "Marque a caixa de aceite para continuar."; return; }
      var art = document.querySelector("[data-slug]");
      envia({ acao: "lead", nome: f.nome.value.trim().slice(0, 60), email: email, whatsapp: whats,
        idade: ler("hp_idade") || "", historia: art ? art.getAttribute("data-slug") : "inicio",
        site: f.site.value, tempo: Date.now() - aberto, origem: document.referrer.slice(0, 200) });
      grava("hp_clube", "1");
      fundo.querySelector(".modal").innerHTML = '<p class="selo">Pronto</p><h2>Bem-vindo ao Clube' +
        (f.nome.value.trim() ? ", " + escapa(f.nome.value.trim().split(" ")[0]) : "") + '!</h2>' +
        '<p>Todas as histórias estão liberadas neste aparelho.</p><button class="botao" type="button">Continuar</button>';
      fundo.querySelector("button").addEventListener("click", function () { fecha(); if (aoEntrar) aoEntrar(); });
    });
  }
  function escapa(t) { return t.replace(/[&<>"']/g, function (c) { return "&#" + c.charCodeAt(0) + ";"; }); }
  function raiz() { return document.querySelector('link[rel="stylesheet"][href$="estilo.css"]').getAttribute("href").replace("assets/estilo.css", ""); }

  /* ---------------- História ---------------- */
  function libera() {
    var c = document.getElementById("continuacao");
    if (!c || !c.hidden) return;
    var bin = atob(c.getAttribute("data-resto"));
    var bytes = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    c.innerHTML = new TextDecoder("utf-8").decode(bytes);
    c.hidden = false;
    var p = document.getElementById("portao"); if (p) p.remove();
    var d = document.getElementById("depois"); if (d) d.hidden = false;
  }
  function historia() {
    var btn = document.querySelector("[data-continuar]");
    if (!btn) return;
    if (ler("hp_clube") === "1") { btn.textContent = "Continuar lendo"; btn.addEventListener("click", libera); return; }
    btn.addEventListener("click", function () { abreClube("continuar", libera); });
  }

  /* ---------------- Estrelas ---------------- */
  function estrelas() {
    document.querySelectorAll("[data-avaliar]").forEach(function (box) {
      var slug = box.getAttribute("data-avaliar");
      var msg = box.parentNode.querySelector("[data-avaliar-msg]");
      var dada = parseInt(ler("hp_nota_" + slug) || "0", 10);
      function pinta(n) { box.querySelectorAll("button").forEach(function (b) { b.classList.toggle("on", +b.getAttribute("data-n") <= n); }); }
      pinta(dada);
      if (dada) msg.textContent = "Você deu " + dada + " de 5. Obrigado!";
      box.querySelectorAll("button").forEach(function (b) {
        b.addEventListener("mouseenter", function () { pinta(+b.getAttribute("data-n")); });
        b.addEventListener("mouseleave", function () { pinta(parseInt(ler("hp_nota_" + slug) || "0", 10)); });
        b.addEventListener("click", function () {
          var n = +b.getAttribute("data-n");
          grava("hp_nota_" + slug, String(n)); pinta(n);
          msg.textContent = "Você deu " + n + " de 5. Obrigado!";
          envia({ acao: "nota", historia: slug, nota: n });
        });
      });
    });
    var alvos = document.querySelectorAll("[data-nota]");
    if (!END || !alvos.length) return;
    var guardado = sessionStorage.getItem("hp_notas");
    var p = guardado ? Promise.resolve(JSON.parse(guardado)) :
      fetch(END + "?acao=notas").then(function (r) { return r.json(); }).then(function (j) { sessionStorage.setItem("hp_notas", JSON.stringify(j)); return j; });
    p.then(function (notas) {
      alvos.forEach(function (a) {
        var n = notas[a.getAttribute("data-nota")];
        if (n && n.total >= 3) a.textContent = "★ " + n.media.toFixed(1).replace(".", ",") + " (" + n.total + ")";
      });
    }).catch(function () {});
  }

  /* ---------------- Filtros da página inicial ---------------- */
  function filtros() {
    var bts = document.querySelectorAll("[data-filtro]");
    function aplica(t) {
      bts.forEach(function (x) { x.classList.toggle("ativo", x.getAttribute("data-filtro") === t); });
      document.querySelectorAll("#grade .cartao").forEach(function (c) { c.hidden = t !== "todas" && c.getAttribute("data-tipo") !== t; });
    }
    bts.forEach(function (b) { b.addEventListener("click", function () { aplica(b.getAttribute("data-filtro")); }); });
    var h = location.hash.slice(1);
    if (h === "terror" || h === "romance" || h === "lenda") aplica(h);
    window.addEventListener("hashchange", function () { var t = location.hash.slice(1); if (t === "terror" || t === "romance" || t === "lenda") aplica(t); });
  }

  document.addEventListener("DOMContentLoaded", function () {
    portaIdade(function () {
      historia();
      document.querySelectorAll("[data-abre-clube]").forEach(function (a) {
        a.addEventListener("click", function (ev) { ev.preventDefault(); if (ler("hp_clube") === "1") { alert0(); } else abreClube("clube"); });
      });
    });
    estrelas();
    filtros();
  });
  function alert0() {
    var t = el("div", { "class": "aviso" }, "Você já está no Clube. Boa leitura!");
    document.body.appendChild(t); setTimeout(function () { t.remove(); }, 2500);
  }
})();
