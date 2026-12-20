/**
 * Backend grátis do blog "Histórias Proibidas do Brasil" (Google Apps Script + Google Planilhas).
 *
 * Guarda os contatos (e-mail/WhatsApp) e as notas das histórias numa planilha PRIVADA sua.
 * O site só consegue: (1) enviar um cadastro, (2) enviar uma nota, (3) ler as MÉDIAS das notas.
 * Ninguém de fora consegue ler a lista de contatos: não existe nenhuma função que devolva os contatos.
 *
 * Proteções:
 *  - validação de tudo que chega (tamanho, formato de e-mail e WhatsApp, nota de 1 a 5);
 *  - armadilha para robôs (campo invisível "site") e tempo mínimo de preenchimento;
 *  - limite de envios por aparelho e limite geral por minuto (contra enxurrada de spam);
 *  - proteção contra "fórmula maliciosa" na planilha (valores que começam com = + - @);
 *  - trava de escrita (LockService) para não corromper a planilha com envios simultâneos;
 *  - cadastro repetido (mesmo e-mail ou WhatsApp) só atualiza a data, não duplica;
 *  - uma nota por aparelho por história (votar de novo troca a nota, não soma).
 *
 * Instalação: veja planilha/COMO_LIGAR_A_PLANILHA.md
 */

var ABA_CONTATOS = 'Contatos';
var ABA_NOTAS = 'Notas';
var LIMITE_POR_APARELHO_HORA = 20;
var LIMITE_GERAL_MINUTO = 120;

function doPost(e) {
  try {
    var corpo = (e && e.postData && e.postData.contents) || '';
    if (corpo.length > 4000) return resposta({ ok: false });
    var d = JSON.parse(corpo);
    if (!d || typeof d !== 'object') return resposta({ ok: false });
    var disp = limpa(d.dispositivo, 40).replace(/[^a-f0-9]/g, '');
    if (!disp || !dentroDoLimite(disp)) return resposta({ ok: false, motivo: 'limite' });

    if (d.acao === 'lead') return resposta(salvaContato(d, disp));
    if (d.acao === 'nota') return resposta(salvaNota(d, disp));
    return resposta({ ok: false });
  } catch (err) {
    return resposta({ ok: false });
  }
}

function doGet(e) {
  var acao = e && e.parameter && e.parameter.acao;
  if (acao !== 'notas') return resposta({ ok: true });
  var cache = CacheService.getScriptCache();
  var pronto = cache.get('medias');
  if (pronto) return ContentService.createTextOutput(pronto).setMimeType(ContentService.MimeType.JSON);
  var aba = planilha().getSheetByName(ABA_NOTAS);
  var medias = {};
  if (aba && aba.getLastRow() > 1) {
    var linhas = aba.getRange(2, 1, aba.getLastRow() - 1, 3).getValues();
    linhas.forEach(function (l) {
      var slug = String(l[0]), nota = Number(l[2]);
      if (!slug || !(nota >= 1 && nota <= 5)) return;
      medias[slug] = medias[slug] || { soma: 0, total: 0 };
      medias[slug].soma += nota; medias[slug].total += 1;
    });
    Object.keys(medias).forEach(function (k) {
      medias[k] = { media: Math.round(medias[k].soma / medias[k].total * 10) / 10, total: medias[k].total };
    });
  }
  var json = JSON.stringify(medias);
  cache.put('medias', json, 300);
  return ContentService.createTextOutput(json).setMimeType(ContentService.MimeType.JSON);
}

function salvaContato(d, disp) {
  if (d.site) return { ok: true };                 // robô caiu na armadilha: finge que deu certo
  if (Number(d.tempo) < 2500) return { ok: true };  // preenchido rápido demais para um humano
  var email = limpa(d.email, 120).toLowerCase();
  var whats = limpa(d.whatsapp, 20).replace(/\D/g, '');
  if (email && !/^[^\s@<>"']+@[^\s@<>"']+\.[a-z]{2,}$/.test(email)) email = '';
  if (whats && (whats.length < 10 || whats.length > 13)) whats = '';
  if (!email && !whats) return { ok: false };
  var idade = parseInt(d.idade, 10);
  if (!(idade >= 18 && idade <= 120)) return { ok: false };

  var trava = LockService.getScriptLock();
  trava.waitLock(10000);
  try {
    var aba = aba_(ABA_CONTATOS, ['Data', 'Nome', 'E-mail', 'WhatsApp', 'Idade', 'História', 'Origem', 'Aparelho', 'Última visita', 'Situação']);
    var n = aba.getLastRow();
    if (n > 1) {
      var dados = aba.getRange(2, 3, n - 1, 2).getValues();
      for (var i = 0; i < dados.length; i++) {
        if ((email && dados[i][0] === email) || (whats && String(dados[i][1]) === whats)) {
          aba.getRange(i + 2, 9).setValue(new Date());
          return { ok: true };
        }
      }
    }
    aba.appendRow([new Date(), seguro(limpa(d.nome, 60)), seguro(email), whats ? "'" + whats : '', idade,
      seguro(limpa(d.historia, 80)), seguro(limpa(d.origem, 200)), disp, new Date(), 'ativo']);
  } finally {
    trava.releaseLock();
  }
  return { ok: true };
}

function salvaNota(d, disp) {
  var slug = limpa(d.historia, 80);
  var nota = parseInt(d.nota, 10);
  if (!/^[a-z0-9-]{3,80}$/.test(slug) || !(nota >= 1 && nota <= 5)) return { ok: false };
  var trava = LockService.getScriptLock();
  trava.waitLock(10000);
  try {
    var aba = aba_(ABA_NOTAS, ['História', 'Aparelho', 'Nota', 'Data']);
    var n = aba.getLastRow();
    if (n > 1) {
      var dados = aba.getRange(2, 1, n - 1, 2).getValues();
      for (var i = 0; i < dados.length; i++) {
        if (dados[i][0] === slug && dados[i][1] === disp) {
          aba.getRange(i + 2, 3, 1, 2).setValues([[nota, new Date()]]);
          CacheService.getScriptCache().remove('medias');
          return { ok: true };
        }
      }
    }
    aba.appendRow([slug, disp, nota, new Date()]);
    CacheService.getScriptCache().remove('medias');
  } finally {
    trava.releaseLock();
  }
  return { ok: true };
}

/* ---------------- utilidades ---------------- */

function dentroDoLimite(disp) {
  var cache = CacheService.getScriptCache();
  var minuto = 'g' + Math.floor(Date.now() / 60000);
  var geral = Number(cache.get(minuto) || 0) + 1;
  cache.put(minuto, String(geral), 120);
  if (geral > LIMITE_GERAL_MINUTO) return false;
  var chave = 'd' + disp;
  var dele = Number(cache.get(chave) || 0) + 1;
  cache.put(chave, String(dele), 3600);
  return dele <= LIMITE_POR_APARELHO_HORA;
}

function limpa(v, max) {
  return String(v == null ? '' : v).replace(/[\u0000-\u001f\u007f<>]/g, '').trim().slice(0, max);
}

function seguro(v) {
  return /^[=+\-@\t\r]/.test(v) ? "'" + v : v;   // impede que um texto vire fórmula na planilha
}

function planilha() {
  var id = PropertiesService.getScriptProperties().getProperty('PLANILHA_ID');
  return id ? SpreadsheetApp.openById(id) : SpreadsheetApp.getActiveSpreadsheet();
}

function aba_(nome, cabecalho) {
  var p = planilha();
  var aba = p.getSheetByName(nome);
  if (!aba) {
    aba = p.insertSheet(nome);
    aba.appendRow(cabecalho);
    aba.setFrozenRows(1);
    aba.getRange(1, 1, 1, cabecalho.length).setFontWeight('bold');
  }
  return aba;
}

function resposta(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}

/** Rode esta função uma vez pelo editor (botão Executar) para criar as abas e autorizar. */
function preparar() {
  aba_(ABA_CONTATOS, ['Data', 'Nome', 'E-mail', 'WhatsApp', 'Idade', 'História', 'Origem', 'Aparelho', 'Última visita', 'Situação']);
  aba_(ABA_NOTAS, ['História', 'Aparelho', 'Nota', 'Data']);
}
