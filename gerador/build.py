#!/usr/bin/env python3
"""Gera o blog "Histórias Proibidas do Brasil" (site estático para o GitHub Pages).

Uso:
    python3 gerador/build.py              # gera em _site/
    python3 gerador/build.py --videos     # antes, busca os vídeos longos novos do canal no YouTube

Como funciona:
- Cada história é um arquivo em conteudo/historias/*.md com cabeçalho (titulo, tipo, publicar,
  resumo, fontes e, se for de vídeo longo, video/video_titulo/youtube).
- O texto antes de ===CONTINUA=== é o gancho (aberto). O que vem depois só aparece quando a
  pessoa deixa e-mail ou WhatsApp.
- Só entra no site o que já passou da data/hora de "publicar" (horário de Brasília). O robô
  do GitHub roda todo dia, então a história do dia aparece sozinha.
- Com --videos, o robô lê o feed público de vídeos longos do canal. Se o vídeo bate com o
  video_titulo de uma história, o player entra nela. Se não bate com nenhuma, vira um post
  automático com o título e a descrição do vídeo.
"""
import base64
import datetime as dt
import html
import json
import math
import re
import shutil
import sys
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / "_site"
TZ = ZoneInfo("America/Sao_Paulo")
CFG = json.loads((RAIZ / "site_config.json").read_text(encoding="utf-8"))
VIDEOS_JSON = RAIZ / "dados" / "videos.json"
# Só entram no blog vídeos publicados a partir desta data (pedido do Felipe em 23/12/2026).
DESDE = CFG.get("videos_a_partir_de", "2026-12-23")
SEP = "===CONTINUA==="
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto",
         "setembro", "outubro", "novembro", "dezembro"]
TIPOS = {"terror": "Terror", "romance": "Romance proibido", "lenda": "Lenda", "video": "Do canal"}

esc = html.escape
# Segurança: o navegador só roda scripts do próprio site e só conversa com a planilha do Google.
CSP = ("default-src 'self'; script-src 'self'; style-src 'self' https://fonts.googleapis.com; "
       "font-src https://fonts.gstatic.com; img-src 'self' data: https://i.ytimg.com; "
       "frame-src https://www.youtube-nocookie.com; "
       "connect-src https://script.google.com https://script.googleusercontent.com; "
       "form-action 'none'; base-uri 'self'; object-src 'none'")


def normaliza(t):
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def slugify(t):
    return normaliza(t).replace(" ", "-")[:70].strip("-")


def le_historia(p):
    bruto = p.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n(.*)", bruto, re.S)
    if not m:
        raise SystemExit(f"{p.name}: falta o cabeçalho entre ---")
    meta = {}
    for linha in m.group(1).splitlines():
        if ":" in linha:
            k, v = linha.split(":", 1)
            meta[k.strip()] = v.strip().strip('"') if v.strip().startswith('"') and v.strip().endswith('"') else v.strip()
    corpo = m.group(2)
    if SEP not in corpo:
        raise SystemExit(f"{p.name}: falta a linha {SEP}")
    gancho, resto = corpo.split(SEP, 1)
    for k in ("titulo", "tipo", "publicar", "resumo"):
        if not meta.get(k):
            raise SystemExit(f"{p.name}: falta '{k}' no cabeçalho")
    meta["quando"] = dt.datetime.strptime(meta["publicar"], "%Y-%m-%d %H:%M").replace(tzinfo=TZ)
    meta["slug"] = re.sub(r"^\d{4}-\d{2}-\d{2}-", "", p.stem)
    meta["gancho"] = gancho.strip()
    meta["resto"] = resto.strip()
    return meta


# ---------------------------------------------------------------- vídeos do YouTube

def baixa(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (blog-historias-proibidas)",
                                               "Accept-Language": "pt-BR"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def atualiza_videos():
    cache = json.loads(VIDEOS_JSON.read_text(encoding="utf-8")) if VIDEOS_JSON.exists() else {"canal": "", "videos": []}
    canal = CFG.get("youtube_channel_id") or cache.get("canal")
    if not canal:
        pagina = baixa(f"https://www.youtube.com/@{CFG['youtube_handle']}")
        m = re.search(r'"(?:externalId|channelId)":"(UC[\w-]{22})"', pagina)
        if not m:
            print("Aviso: não achei o ID do canal; vídeos não atualizados.")
            return
        canal = m.group(1)
    cache["canal"] = canal
    # UULF = playlist automática só com os vídeos longos (sem Shorts e sem lives)
    feed = baixa(f"https://www.youtube.com/feeds/videos.xml?playlist_id=UULF{canal[2:]}")
    ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015",
          "media": "http://search.yahoo.com/mrss/"}
    conhecidos = {v["id"] for v in cache["videos"]}
    for e in ET.fromstring(feed).findall("a:entry", ns):
        vid = e.findtext("yt:videoId", namespaces=ns)
        if vid in conhecidos or (e.findtext("a:published", namespaces=ns) or "")[:10] < DESDE:
            continue
        cache["videos"].append({
            "id": vid,
            "titulo": e.findtext("a:title", namespaces=ns) or "",
            "publicado": e.findtext("a:published", namespaces=ns) or "",
            "descricao": e.findtext("media:group/media:description", namespaces=ns) or "",
        })
        print("Vídeo longo novo:", vid, e.findtext("a:title", namespaces=ns))
    cache["videos"].sort(key=lambda v: v["publicado"])
    VIDEOS_JSON.parent.mkdir(exist_ok=True)
    VIDEOS_JSON.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")


def posts_de_videos(historias):
    if not VIDEOS_JSON.exists():
        return []
    novos = []
    for v in json.loads(VIDEOS_JSON.read_text(encoding="utf-8"))["videos"]:
        if v["publicado"][:10] < DESDE:
            continue
        nt = normaliza(v["titulo"])
        dono = next((h for h in historias if h.get("youtube") == v["id"]), None) or next(
            (h for h in historias if h.get("video_titulo") and nt.startswith(normaliza(h["video_titulo"]))), None)
        if dono:
            dono["youtube"] = v["id"]
            continue
        pars = [p.strip() for p in re.split(r"\n\s*\n", v["descricao"]) if p.strip()]
        pars = [p for p in pars if not p.startswith("#")] or [v["titulo"]]
        quando = dt.datetime.fromisoformat(v["publicado"]).astimezone(TZ)
        novos.append({
            "titulo": v["titulo"], "tipo": "video", "quando": quando, "youtube": v["id"],
            "slug": "video-" + slugify(v["titulo"])[:50] + "-" + v["id"][:4].lower(),
            "resumo": pars[0][:220], "fontes": "",
            "gancho": "\n\n".join(pars[:2]),
            "resto": "\n\n".join(pars[2:]) or "Assista ao vídeo completo logo abaixo.",
        })
    return novos


# ---------------------------------------------------------------- HTML

def paragrafos(txt):
    out = []
    for p in re.split(r"\n\s*\n", txt.strip()):
        p = esc(p.strip()).replace("\n", "<br>")
        out.append(f"<p>{p}</p>")
    return "\n".join(out)


def data_br(d):
    return f"{d.day} de {MESES[d.month - 1]} de {d.year}"


def minutos(h):
    return max(2, math.ceil(len((h["gancho"] + " " + h["resto"]).split()) / 200))


def url(caminho=""):
    return CFG["url_base"].rstrip("/") + "/" + caminho


def pagina(titulo, corpo, descricao, caminho, raiz="", og_tipo="website", extra_head=""):
    nome = esc(CFG["nome"])
    redes = "".join(
        f'<a href="{esc(link)}" target="_blank" rel="noopener">{rot}</a>' for rot, link in [
            ("YouTube", f"https://www.youtube.com/@{CFG['youtube_handle']}"),
            ("Instagram", CFG.get("instagram")), ("TikTok", CFG.get("tiktok"))] if link)
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(titulo)}</title>
<meta name="description" content="{esc(descricao)}">
<meta name="rating" content="adult">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<meta name="referrer" content="strict-origin-when-cross-origin">
<link rel="canonical" href="{esc(url(caminho))}">
<meta property="og:title" content="{esc(titulo)}">
<meta property="og:description" content="{esc(descricao)}">
<meta property="og:type" content="{og_tipo}">
<meta property="og:url" content="{esc(url(caminho))}">
<meta property="og:image" content="{esc(url('assets/capa-social.png'))}">
<meta name="theme-color" content="#0d0a0b">
<link rel="icon" href="{raiz}assets/icone.svg" type="image/svg+xml">
<link rel="alternate" type="application/rss+xml" title="{nome}" href="{raiz}feed.xml">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Cinzel:wght@500;700&family=Cormorant+Garamond:ital,wght@0,500;0,700;1,500&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{raiz}assets/estilo.css">
{extra_head}
<script src="{raiz}assets/config.js"></script>
</head>
<body>
<header class="topo"><div class="faixa">
<a class="marca" href="{raiz}index.html"><span class="marca-nome">{nome}</span><span class="marca-ass">{esc(CFG['assinatura'])}</span></a>
<nav><a href="{raiz}index.html#terror">Terror</a><a href="{raiz}index.html#romance">Romance proibido</a><a href="{raiz}index.html#lenda">Lendas</a><a href="{raiz}sobre.html">Sobre</a><a class="botao-mini" href="#" data-abre-clube>Entrar no Clube</a></nav>
</div></header>
<main>
{corpo}
</main>
<footer class="rodape"><div class="faixa">
<p class="rodape-marca">{nome}</p>
<p>Fatos reais e lendas do Brasil, contados no escuro. Conteúdo para maiores de 18 anos.</p>
<p class="rodape-links">{redes}<a href="{raiz}sobre.html">Sobre</a><a href="{raiz}privacidade-leitores.html">Privacidade dos leitores</a><a href="{raiz}termos.html">Termos</a><a href="{raiz}feed.xml">RSS</a></p>
<p class="pequeno">© {dt.date.today().year} Brasil Adormecido. Você pode sair da lista a qualquer momento.</p>
</div></footer>
<script src="{raiz}assets/funil.js" defer></script>
</body>
</html>
"""


EMBLEMAS = {
    "terror": '<svg viewBox="0 0 100 100" aria-hidden="true"><path d="M50 8c-20 0-34 14-34 33 0 12 6 20 12 25v14h10v-8h6v8h12v-8h6v8h10V66c6-5 12-13 12-25 0-19-14-33-34-33z" fill="none" stroke="currentColor" stroke-width="2.5"/><circle cx="36" cy="44" r="8" fill="currentColor"/><circle cx="64" cy="44" r="8" fill="currentColor"/><path d="M50 52l-5 10h10z" fill="currentColor"/></svg>',
    "romance": '<svg viewBox="0 0 100 100" aria-hidden="true"><path d="M50 30c-6-10-22-10-22 4 0 12 22 24 22 24s22-12 22-24c0-14-16-14-22-4z" fill="none" stroke="currentColor" stroke-width="2.5"/><path d="M50 58v34M50 72l-10-6M50 80l10-6M43 88l-3 3M57 66l3-3" stroke="currentColor" stroke-width="2.5" fill="none"/><path d="M50 40c-3-3-8-3-8 2" stroke="currentColor" stroke-width="2" fill="none"/></svg>',
    "lenda": '<svg viewBox="0 0 100 100" aria-hidden="true"><path d="M62 14a34 34 0 1 0 24 52A28 28 0 0 1 62 14z" fill="none" stroke="currentColor" stroke-width="2.5"/><path d="M20 80c10-6 20-6 30 0s20 6 30 0" stroke="currentColor" stroke-width="2.5" fill="none"/><circle cx="30" cy="30" r="1.8" fill="currentColor"/><circle cx="42" cy="18" r="1.2" fill="currentColor"/></svg>',
    "video": '<svg viewBox="0 0 100 100" aria-hidden="true"><circle cx="50" cy="50" r="34" fill="none" stroke="currentColor" stroke-width="2.5"/><path d="M42 36l24 14-24 14z" fill="currentColor"/></svg>',
}


def cartao(h, raiz=""):
    tipo = h["tipo"]
    return f"""<a class="cartao tipo-{tipo}" href="{raiz}historia/{h['slug']}.html" data-tipo="{tipo}">
<div class="cartao-capa"><span class="selo">{TIPOS.get(tipo, tipo)}</span><span class="emblema">{EMBLEMAS.get(tipo, "")}</span><span class="nevoa"></span></div>
<div class="cartao-corpo"><h3>{esc(h['titulo'])}</h3><p>{esc(h['resumo'])}</p>
<div class="cartao-rodape"><span>{data_br(h['quando'])} · {minutos(h)} min</span><span class="nota" data-nota="{h['slug']}"></span></div></div></a>"""


def youtube_embed(vid):
    return (f'<div class="video"><iframe src="https://www.youtube-nocookie.com/embed/{esc(vid)}" title="Vídeo no YouTube" '
            'loading="lazy" allow="accelerometer; encrypted-media; picture-in-picture" allowfullscreen></iframe></div>')


def pagina_historia(h, todas):
    resto64 = base64.b64encode(paragrafos(h["resto"]).encode("utf-8")).decode()
    outras = [o for o in todas if o["slug"] != h["slug"]]
    mesmo = [o for o in outras if o["tipo"] == h["tipo"]][:2]
    sugestoes = (mesmo + [o for o in outras if o not in mesmo])[:3]
    video = ""
    if h.get("youtube"):
        video = f"""<section class="bloco-video"><h2>Assista à história completa no canal</h2>{youtube_embed(h['youtube'])}</section>"""
    elif h.get("video"):
        video = f"""<section class="bloco-video"><h2>Essa história também está no nosso vídeo longo</h2>
<p>O vídeo sai no canal <a href="https://www.youtube.com/@{CFG['youtube_handle']}" target="_blank" rel="noopener">Brasil Adormecido</a>. Ative o sininho para não perder.</p></section>"""
    fontes = f'<p class="fontes"><strong>Fontes:</strong> {esc(h["fontes"])}</p>' if h.get("fontes") else ""
    compartilhar = "https://wa.me/?text=" + urllib.request.quote(f"{h['titulo']} {url('historia/' + h['slug'] + '.html')}")
    corpo = f"""<article class="historia tipo-{h['tipo']}" data-slug="{h['slug']}">
<header class="historia-topo faixa-estreita"><span class="emblema-grande tipo-{h['tipo']}">{EMBLEMAS.get(h['tipo'], "")}</span>
<span class="selo">{TIPOS.get(h['tipo'], h['tipo'])}</span>
<h1>{esc(h['titulo'])}</h1>
<p class="linha-fina">{esc(h['resumo'])}</p>
<p class="meta">{data_br(h['quando'])} · {minutos(h)} min de leitura <span class="nota" data-nota="{h['slug']}"></span></p>
</header>
<div class="texto faixa-estreita">
{paragrafos(h['gancho'])}
<div class="portao" id="portao">
<div class="portao-sombra"></div>
<p class="portao-chamada">O resto desta história está trancado.</p>
<button class="botao" data-continuar>Continuar lendo</button>
<p class="pequeno">Grátis. Deixe seu e-mail ou WhatsApp uma única vez e todos os finais se abrem para você.</p>
</div>
<div class="continuacao" id="continuacao" data-resto="{resto64}" hidden></div>
</div>
<div class="depois faixa-estreita" id="depois" hidden>
{fontes}
<section class="avaliar"><h2>O que você achou desta história?</h2>
<div class="estrelas" data-avaliar="{h['slug']}">{''.join(f'<button aria-label="{i} estrela{"s" if i > 1 else ""}" data-n="{i}">★</button>' for i in range(1, 6))}</div>
<p class="pequeno" data-avaliar-msg></p></section>
<p class="compartilhar"><a class="botao-contorno" href="{esc(compartilhar)}" target="_blank" rel="noopener">Mandar para alguém no WhatsApp</a></p>
</div>
<div class="faixa-estreita">{video}</div>
</article>
<section class="faixa mais"><h2>Leia também</h2><div class="grade">{''.join(cartao(o, '../') for o in sugestoes)}</div></section>
"""
    ld = json.dumps({"@context": "https://schema.org", "@type": "Article", "headline": h["titulo"],
                     "datePublished": h["quando"].isoformat(), "description": h["resumo"],
                     "author": {"@type": "Organization", "name": "Brasil Adormecido"},
                     "isAccessibleForFree": False, "hasPart": {"@type": "WebPageElement", "isAccessibleForFree": False,
                                                               "cssSelector": ".continuacao"}}, ensure_ascii=False)
    return pagina(f"{h['titulo']} | {CFG['nome']}", corpo, h["resumo"], f"historia/{h['slug']}.html", "../",
                  "article", f'<script type="application/ld+json">{ld}</script>')


def pagina_inicial(hs, ultimo_video):
    destaque = hs[0]
    video = ""
    if ultimo_video:
        video = f"""<section class="faixa canal"><div class="canal-txt"><span class="selo">Novo no canal</span>
<h2>{esc(ultimo_video['titulo'])}</h2><p>O vídeo mais novo do canal Brasil Adormecido.</p>
<a class="botao-contorno" href="https://www.youtube.com/watch?v={esc(ultimo_video['id'])}" target="_blank" rel="noopener">Ver no YouTube</a></div>
{youtube_embed(ultimo_video['id'])}</section>"""
    filtros = "".join(f'<button data-filtro="{k}"{" class=ativo" if k == "todas" else ""}>{v}</button>'
                      for k, v in [("todas", "Todas"), ("terror", "Terror"), ("romance", "Romance proibido"), ("lenda", "Lendas"), ("video", "Do canal")]
                      if k == "todas" or any(h["tipo"] == k for h in hs))
    corpo = f"""<section class="capa"><div class="vela" aria-hidden="true"></div><div class="faixa capa-grade">
<div><p class="sobretitulo">Uma história nova toda noite · 18+</p>
<h1>Algumas histórias o Brasil preferiu enterrar.</h1>
<p class="capa-txt">Amantes de imperadores. Cartas que a Inquisição leu em voz alta. Cabeças expostas em escadarias. Mulheres que viraram lenda à beira do rio. Fatos reais e lendas do nosso folclore, contados do jeito que não se conta na escola.</p>
<p><a class="botao" href="historia/{destaque['slug']}.html">Ler a história desta noite</a> <a class="botao-contorno" href="#" data-abre-clube>Entrar no Clube (grátis)</a></p></div>
<a class="destaque tipo-{destaque['tipo']}" href="historia/{destaque['slug']}.html"><span class="selo">{TIPOS.get(destaque['tipo'])} · hoje</span>
<h2>{esc(destaque['titulo'])}</h2><p>{esc(destaque['resumo'])}</p><span class="ler">Começar a ler →</span></a>
</div></section>
<section class="faixa lista" id="historias"><div class="lista-topo"><h2>O arquivo proibido</h2><div class="filtros" id="terror"><span id="romance"></span><span id="lenda"></span>{filtros}</div></div>
<div class="grade" id="grade">{''.join(cartao(h) for h in hs)}</div></section>
{video}
<section class="faixa clube"><div><span class="selo">Clube das Histórias Proibidas</span>
<h2>Entre no Clube. Se tiver coragem.</h2>
<p>Entre com seu e-mail ou WhatsApp e libere o final de todas as histórias do site. {esc(CFG['produto_em_breve'])}</p></div>
<button class="botao" data-abre-clube>Quero entrar</button></section>"""
    return pagina(f"{CFG['nome']} | Terror e romance reais da história do Brasil", corpo, CFG["slogan"], "index.html")


def pagina_sobre():
    corpo = """<section class="faixa-estreita texto-simples"><h1>Sobre</h1>
<p>Histórias Proibidas do Brasil é o blog do canal Brasil Adormecido. Aqui contamos histórias que aconteceram de verdade, com o clima de um conto de terror ou de um romance: amantes de imperadores, prisioneiros da Inquisição, cangaceiros, rainhas que enlouqueceram, cartas que ficaram escondidas por séculos.</p>
<p>Toda história traz as fontes no final. Quando um fato é lenda ou boato da época, dizemos isso no texto.</p>
<p>Uma história nova sai todos os dias. Quando um vídeo novo sai no canal, ele também aparece aqui.</p>
<p>O conteúdo é para maiores de 18 anos: há violência histórica e temas de amor e desejo, sempre sem cenas explícitas.</p></section>"""
    return pagina(f"Sobre | {CFG['nome']}", corpo, "Quem somos e como escolhemos as histórias.", "sobre.html")


def pagina_privacidade():
    corpo = """<section class="faixa-estreita texto-simples"><h1>Privacidade dos leitores</h1>
<p>Última atualização: 20 de dezembro de 2026.</p>
<h2>O que coletamos</h2><p>Quando você entra no Clube para continuar lendo, guardamos o nome, o e-mail e/ou o WhatsApp que você digitar, a idade informada, a história em que você se cadastrou e a data. Quando você avalia uma história, guardamos a nota dada. Nada disso é coletado sem você digitar.</p>
<h2>Para que usamos</h2><p>Para enviar novas histórias, avisos de vídeos e ofertas de produtos do Brasil Adormecido, como livros e coleções. Usamos com base no seu consentimento (Lei Geral de Proteção de Dados, art. 7º, I).</p>
<h2>Com quem compartilhamos</h2><p>Com ninguém. Os dados ficam numa planilha privada do responsável pelo canal, no Google.</p>
<h2>Seus direitos</h2><p>Você pode pedir a qualquer momento para ver, corrigir ou apagar seus dados, ou sair da lista: responda qualquer mensagem nossa com a palavra SAIR, ou escreva pelo canal do YouTube.</p>
<h2>No seu aparelho</h2><p>O site guarda no seu navegador (localStorage) a idade informada e se você já entrou no Clube, para não perguntar de novo. Não usamos cookies de publicidade. O player do YouTube usa o modo de privacidade reforçada.</p>
<h2>Idade</h2><p>O site é para maiores de 18 anos. Não cadastramos quem informar idade menor.</p></section>"""
    return pagina(f"Privacidade dos leitores | {CFG['nome']}", corpo, "Como tratamos seus dados.", "privacidade-leitores.html")


def feed(hs):
    itens = "".join(f"""<item><title>{esc(h['titulo'])}</title><link>{esc(url('historia/' + h['slug'] + '.html'))}</link>
<guid>{esc(url('historia/' + h['slug'] + '.html'))}</guid><pubDate>{h['quando'].strftime('%a, %d %b %Y %H:%M:%S %z')}</pubDate>
<description>{esc(h['resumo'])}</description></item>""" for h in hs[:30])
    return f"""<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>{esc(CFG['nome'])}</title>
<link>{esc(url())}</link><description>{esc(CFG['slogan'])}</description><language>pt-br</language>{itens}</channel></rss>"""


def main():
    if "--videos" in sys.argv:
        try:
            atualiza_videos()
        except Exception as e:  # o site sai mesmo se o YouTube falhar
            print("Aviso: falha ao ler o YouTube:", e)
    agora = dt.datetime.now(TZ)
    if "--previa" in sys.argv:  # mostra tudo, inclusive agendadas e rascunhos (só para conferir, não publicar)
        agora = dt.datetime(2100, 1, 1, tzinfo=TZ)
    pastas = ["historias/*.md"] + (["rascunhos/*/*.md"] if "--previa" in sys.argv else [])
    todas = [le_historia(p) for padrao in pastas for p in sorted((RAIZ / "conteudo").glob(padrao))]
    slugs = [h["slug"] for h in todas]
    if len(slugs) != len(set(slugs)):
        raise SystemExit("Há duas histórias com o mesmo nome de arquivo")
    todas += posts_de_videos(todas)
    hs = sorted([h for h in todas if h["quando"] <= agora], key=lambda h: h["quando"], reverse=True)
    if not hs:
        raise SystemExit("Nenhuma história publicada ainda")
    videos = json.loads(VIDEOS_JSON.read_text(encoding="utf-8"))["videos"] if VIDEOS_JSON.exists() else []
    videos = [v for v in videos if v["publicado"][:10] >= DESDE]
    ultimo = videos[-1] if videos else None

    if SAIDA.exists():
        shutil.rmtree(SAIDA)
    (SAIDA / "historia").mkdir(parents=True)
    shutil.copytree(RAIZ / "assets", SAIDA / "assets")
    endpoint = CFG.get("endpoint_planilha", "").strip()
    if endpoint and not re.fullmatch(r"https://script\.google\.com/macros/s/[\w-]+/exec", endpoint):
        raise SystemExit("endpoint_planilha precisa ser o link do Apps Script terminado em /exec")
    (SAIDA / "assets" / "config.js").write_text("window.HP_CFG=" + json.dumps({"endpoint": endpoint}) + ";\n", encoding="utf-8")
    for fixo in ("privacidade.html", "termos.html", ".nojekyll"):
        if (RAIZ / "fixos" / fixo).exists():
            shutil.copy(RAIZ / "fixos" / fixo, SAIDA / fixo)
    (SAIDA / "index.html").write_text(pagina_inicial(hs, ultimo), encoding="utf-8")
    (SAIDA / "sobre.html").write_text(pagina_sobre(), encoding="utf-8")
    (SAIDA / "privacidade-leitores.html").write_text(pagina_privacidade(), encoding="utf-8")
    for h in hs:
        (SAIDA / "historia" / f"{h['slug']}.html").write_text(pagina_historia(h, hs), encoding="utf-8")
    (SAIDA / "feed.xml").write_text(feed(hs), encoding="utf-8")
    mapa = "".join(f"<url><loc>{esc(url(c))}</loc></url>" for c in
                   ["index.html", "sobre.html"] + [f"historia/{h['slug']}.html" for h in hs])
    (SAIDA / "sitemap.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{mapa}</urlset>',
        encoding="utf-8")
    (SAIDA / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {url('sitemap.xml')}\n", encoding="utf-8")
    agendadas = [h for h in todas if h["quando"] > agora]
    print(f"Publicadas: {len(hs)} | agendadas: {len(agendadas)}"
          + (f" | próxima: {min(a['quando'] for a in agendadas):%d/%m %H:%M}" if agendadas else " | ATENÇÃO: nenhuma agendada"))


if __name__ == "__main__":
    main()
