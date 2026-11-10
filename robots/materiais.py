#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MAIS MATERIAIS para os vídeos (100% grátis, sem IA, sem chave de API)

Fontes de FOTOS (todas com licença livre e crédito automático):
  1. Fotos do PRÓPRIO artigo da Wikipédia (com a legenda de cada foto -> casa a foto com o fato narrado)
  2. Wikidata: foto oficial (P18), logotipo (P154), foto da cidade natal, mapa de localização (P242), bandeira
  3. Categoria certa da Wikimedia Commons (P373: "Coffee" para Café, "Rafael Câmara" etc.)
  4. Openverse (Flickr + museus + Wikimedia) só com licença que permite uso comercial
  5. NASA (domínio público) para ciência/espaço
Fontes de CLIPES de vídeo (2,5–3,5 s): Wikimedia Commons (vídeos livres) e NASA
CARTÕES ORIGINAIS (gerados aqui, conteúdo 100% nosso, ajuda na monetização):
  ficha (nascimento, cidade, país, profissão, equipe), número animado ("6 VITÓRIAS"), linha do tempo, mapa

Uso de teste:  python robots/materiais.py "Rafael Câmara"   -> baixa tudo em content/temas/_materiais_teste
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
UA = "video-maker-materiais/1.0 (https://github.com/filipedeschamps/video-maker; canal YouTube jhonatan.satiro)"
_CACHE: dict[str, object] = {}

MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
         "novembro", "dezembro"]


# ==============================================================================
# utilidades
# ==============================================================================
def _chave(s: str) -> str:
    s = "".join(c for c in unicodedata.normalize("NFD", str(s).lower()) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _json(url: str, timeout: int = 12):
    if url in _CACHE:
        return _CACHE[url]
    erro = None
    for tentativa in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                dados = json.loads(r.read().decode("utf-8"))
            _CACHE[url] = dados
            return dados
        except urllib.error.HTTPError as e:
            erro = e
            if e.code in (429, 503):
                time.sleep(2 + 3 * tentativa)
                continue
            break
        except Exception as e:
            erro = e
            time.sleep(1)
    raise erro if erro else RuntimeError("falha")


def _bloqueada(*urls: str) -> bool:
    try:
        from shorts_regras import fonte_bloqueada
    except Exception:
        try:
            from robots.shorts_regras import fonte_bloqueada
        except Exception:
            return False
    return fonte_bloqueada(*urls)


def _relevante(termo: str, *textos: str) -> bool:
    """Todas as palavras (>2 letras) do tema aparecem no título/tags (evita 'Ermida de São Rafael')."""
    alvo = " " + _chave(" ".join(t or "" for t in textos)) + " "
    palavras = [p for p in _chave(termo).split() if len(p) > 2] or _chave(termo).split()
    return all(f" {p} " in alvo or f" {p}" in alvo for p in palavras)


# ==============================================================================
# 1. Wikipédia: fotos do artigo com legenda
# ==============================================================================
def fotos_do_artigo(titulo: str, lang: str = "pt") -> list[dict]:
    try:
        d = _json(f"https://{lang}.wikipedia.org/api/rest_v1/page/media-list/{urllib.parse.quote(titulo.replace(' ', '_'))}")
    except Exception:
        return []
    out = []
    for it in d.get("items", []):
        if it.get("type") != "image":
            continue
        arq = it.get("title", "")
        arq = re.sub(r"^(Ficheiro|Arquivo|Imagem|File):", "File:", arq)
        if arq.lower().endswith((".svg", ".gif")) and not it.get("leadImage"):
            continue
        out.append({"arquivo": arq, "legenda": (it.get("caption") or {}).get("text", ""), "principal": it.get("leadImage", False)})
    return out


def info_commons(arquivos: list[str], largura: int = 1920) -> dict[str, dict]:
    """URL em alta + licença + autor de vários arquivos da Commons (50 por consulta)."""
    res: dict[str, dict] = {}
    arquivos = [a if a.startswith("File:") else "File:" + a for a in arquivos if a]
    for i in range(0, len(arquivos), 45):
        lote = "|".join(arquivos[i:i + 45])
        url = ("https://commons.wikimedia.org/w/api.php?action=query&prop=imageinfo&iiprop=url|size|extmetadata"
               f"&iiurlwidth={largura}&iiextmetadatafilter=LicenseShortName|Artist&format=json&titles="
               + urllib.parse.quote(lote))
        try:
            d = _json(url)
        except Exception:
            continue
        norm = {n["to"]: n["from"] for n in d.get("query", {}).get("normalized", [])}
        for p in d.get("query", {}).get("pages", {}).values():
            ii = (p.get("imageinfo") or [{}])[0]
            if not ii.get("url"):
                continue
            ext = ii.get("extmetadata", {})
            autor = re.sub(r"<[^>]+>", "", ext.get("Artist", {}).get("value", "Wikimedia Commons")).strip()[:60]
            info = {"url": ii.get("thumburl") or ii["url"], "largura": ii.get("width", 0), "altura": ii.get("height", 0),
                    "license": ext.get("LicenseShortName", {}).get("value", "CC / Wikimedia Commons"),
                    "author": autor or "Wikimedia Commons", "source": ii.get("descriptionurl", "Wikimedia Commons")}
            res[p.get("title", "")] = info
            if p.get("title") in norm:
                res[norm[p["title"]]] = info
    return res


# ==============================================================================
# 2. Wikidata: ficha + imagens oficiais
# ==============================================================================
def _wd_valor(claims: dict, prop: str, n: int = 1) -> list:
    out = []
    for c in claims.get(prop, [])[:n]:
        v = (c.get("mainsnak") or {}).get("datavalue", {}).get("value")
        if v is not None:
            out.append(v)
    return out


def _data_wd(v: dict) -> str:
    try:
        t = v["time"].lstrip("+")
        a, m, d = t[:10].split("-")
        if v.get("precision", 11) >= 11 and int(m) and int(d):
            return f"{int(d)} de {MESES[int(m) - 1]} de {int(a)}"
        return str(int(a))
    except Exception:
        return ""


def _num_br(v: float) -> str:
    if v >= 1e9:
        return f"{v / 1e9:.1f} bilhões".replace(".", ",").replace(",0 ", " ")
    if v >= 1e6:
        return f"{v / 1e6:.1f} milhões".replace(".", ",").replace(",0 ", " ")
    return f"{v:,.0f}".replace(",", ".")


def _quantidade(claims: dict, prop: str) -> float | None:
    cs = claims.get(prop, [])
    if not cs:
        return None
    pref = [c for c in cs if c.get("rank") == "preferred"] or cs
    try:
        return float(pref[-1]["mainsnak"]["datavalue"]["value"]["amount"])
    except Exception:
        return None


TIPOS_WD = {  # P31 (instância de) -> tipo do tema
    "Q5": "pessoa", "Q4830453": "empresa", "Q783794": "empresa", "Q6881511": "empresa", "Q891723": "empresa",
    "Q43229": "organizacao", "Q476028": "clube", "Q847017": "clube", "Q515": "lugar", "Q1549591": "lugar",
    "Q6256": "lugar", "Q3624078": "lugar", "Q5119": "lugar", "Q4022": "lugar", "Q8502": "lugar", "Q23397": "lugar",
    "Q11424": "obra", "Q5398426": "obra", "Q7889": "obra", "Q7725634": "obra", "Q482994": "obra", "Q134556": "obra",
    "Q7366": "obra", "Q16521": "especie", "Q1656682": "evento", "Q198": "evento", "Q178561": "evento",
    "Q13406463": "lista", "Q167270": "empresa", "Q431289": "empresa", "Q7058673": "obra", "Q7725310": "obra",
    "Q215380": "banda", "Q5741069": "banda", "Q3184121": "lugar", "Q486972": "lugar", "Q35657": "lugar",
    "Q1093829": "lugar", "Q12280": "lugar", "Q39614": "lugar", "Q8072": "lugar", "Q46831": "lugar",
}


def dados_wikidata(titulo: str, lang: str = "pt") -> dict:
    """Ficha do tema conforme o TIPO (pessoa, lugar, empresa, clube, obra, espécie, evento) + imagens oficiais."""
    try:
        d = _json(f"https://{lang}.wikipedia.org/w/api.php?action=query&prop=pageprops&redirects=1&format=json&titles="
                  + urllib.parse.quote(titulo))
        qid = next(iter(d["query"]["pages"].values()))["pageprops"]["wikibase_item"]
        ent = _json(f"https://www.wikidata.org/w/api.php?action=wbgetentities&ids={qid}&props=claims&format=json")
        c = ent["entities"][qid]["claims"]
    except Exception:
        return {}
    props_ref = ("P19", "P20", "P27", "P106", "P54", "P17", "P159", "P112", "P131", "P495", "P57", "P178", "P50",
                 "P175", "P136", "P276", "P141", "P170", "P286", "P115", "P118", "P31", "P30")
    ref = {p: [v["id"] for v in _wd_valor(c, p, 3) if isinstance(v, dict) and "id" in v] for p in props_ref}
    ids = sorted({i for lst in ref.values() for i in lst})
    nomes, ents = {}, {}
    for i in range(0, len(ids), 45):
        try:
            e2 = _json("https://www.wikidata.org/w/api.php?action=wbgetentities&props=labels|claims&languages=pt|en"
                       f"&format=json&ids={'|'.join(ids[i:i + 45])}")
            for k, e in e2.get("entities", {}).items():
                lab = e.get("labels", {})
                nomes[k] = (lab.get("pt") or lab.get("en") or {}).get("value", "")
                ents[k] = e.get("claims", {})
        except Exception:
            pass
    nome = lambda p, n=1: [nomes.get(i, "") for i in ref.get(p, [])[:n] if nomes.get(i)]
    tipo = next((TIPOS_WD[i] for i in ref.get("P31", []) if i in TIPOS_WD), "")
    if not tipo:
        if _wd_valor(c, "P569"):
            tipo = "pessoa"
        elif _wd_valor(c, "P625") and (_wd_valor(c, "P1082") or _wd_valor(c, "P2046")):
            tipo = "lugar"
        elif _wd_valor(c, "P577"):
            tipo = "obra"
        elif _wd_valor(c, "P225"):
            tipo = "especie"
        elif _wd_valor(c, "P571") and (_wd_valor(c, "P112") or _wd_valor(c, "P159")):
            tipo = "empresa"
        else:
            tipo = "geral"
    pais_id = (ref.get("P27") or ref.get("P17") or ref.get("P495") or [None])[0]
    cidade_id = (ref.get("P19") or ref.get("P159") or ref.get("P131") or ref.get("P276") or [None])[0]
    data = lambda p: _data_wd(_wd_valor(c, p)[0]) if _wd_valor(c, p) else ""
    pop, area = _quantidade(c, "P1082"), _quantidade(c, "P2046")
    dados = {
        "qid": qid, "tipo": tipo,
        "nascimento": data("P569"), "morte": data("P570"), "fundacao": data("P571"), "lancamento": data("P577"),
        "data_evento": data("P585") or data("P580"),
        "cidade": nomes.get(cidade_id, "") if cidade_id else "",
        "pais": nomes.get(pais_id, "") if pais_id else "",
        "profissao": ", ".join(nome("P106", 2)),
        "equipes": nome("P54", 3),
        "fundadores": nome("P112", 2),
        "diretor": ", ".join(nome("P57", 2)), "desenvolvedora": ", ".join(nome("P178", 2)),
        "autor": ", ".join(nome("P50", 2) or nome("P170", 2)), "interprete": ", ".join(nome("P175", 2)),
        "genero": ", ".join(nome("P136", 2)), "estadio": ", ".join(nome("P115", 1)), "liga": ", ".join(nome("P118", 1)),
        "continente": ", ".join(nome("P30", 1)),
        "populacao": _num_br(pop) + " habitantes" if pop else "", "area": (_num_br(area) + " km²") if area else "",
        "nome_cientifico": (_wd_valor(c, "P225") or [""])[0], "conservacao": ", ".join(nome("P141", 1)),
        "categoria_commons": (_wd_valor(c, "P373") or [""])[0],
        "imagens": {
            "oficial": (_wd_valor(c, "P18") or [""])[0],
            "logo": (_wd_valor(c, "P154") or [""])[0],
            "bandeira": ((_wd_valor(c, "P41") or [""])[0] if tipo == "lugar" else "") or
                        ((_wd_valor(ents.get(pais_id, {}), "P41") or [""])[0] if pais_id else ""),
            "cidade": (_wd_valor(ents.get(cidade_id, {}), "P18") or [""])[0] if cidade_id and tipo != "lugar" else "",
            # mapa: o do próprio lugar; senão o da cidade natal/sede; senão o do país
            "mapa": (_wd_valor(c, "P242", 2) or [""])[-1] or
                    ((_wd_valor(ents.get(cidade_id, {}), "P242", 2) or [""])[-1] if cidade_id else "") or
                    ((_wd_valor(ents.get(pais_id, {}), "P242") or [""])[0] if pais_id else ""),
        },
    }
    return dados


# ==============================================================================
# 3. Openverse (CC, uso comercial) e NASA (domínio público)
# ==============================================================================
def openverse(termo: str, n: int = 12) -> list[dict]:
    out = []
    for pagina in (1, 2):
        try:
            d = _json("https://api.openverse.org/v1/images/?license_type=commercial&mature=false&page_size=20"
                      f"&page={pagina}&q=" + urllib.parse.quote(termo))
        except Exception:
            break
        for r in d.get("results", []):
            tags = " ".join(t.get("name", "") for t in (r.get("tags") or []) if isinstance(t, dict))
            if not _relevante(termo, r.get("title", ""), tags):
                continue
            if _bloqueada(r.get("url", ""), r.get("foreign_landing_url", ""), r.get("creator_url") or ""):
                continue
            if (r.get("width") or 0) and (r.get("width") or 0) < 700:
                continue
            lic = f"CC {str(r.get('license', '')).upper()} {r.get('license_version') or ''}".strip()
            out.append({"url": r["url"], "license": lic, "author": (r.get("creator") or r.get("source") or "Openverse")[:60],
                        "source": r.get("foreign_landing_url") or "Openverse", "legenda": r.get("title", "")})
            if len(out) >= n:
                return out
        if len(d.get("results", [])) < 20:
            break
    return out


def nasa(termo_en: str, n_fotos: int = 8, n_videos: int = 3) -> tuple[list[dict], list[dict]]:
    fotos, videos = [], []
    try:
        d = _json("https://images-api.nasa.gov/search?media_type=image,video&page_size=40&q=" + urllib.parse.quote(termo_en))
    except Exception:
        return fotos, videos
    for it in d.get("collection", {}).get("items", []):
        info = (it.get("data") or [{}])[0]
        titulo = info.get("title", "")
        if not _relevante(termo_en, titulo, info.get("description", "")[:300], " ".join(info.get("keywords") or [])):
            continue
        cred = {"license": "Domínio público (NASA)", "author": f"NASA {info.get('center', '')}".strip(),
                "source": f"https://images.nasa.gov/details/{urllib.parse.quote(info.get('nasa_id', ''))}", "legenda": titulo}
        if info.get("media_type") == "image" and len(fotos) < n_fotos:
            prev = [l.get("href", "") for l in it.get("links", [])]
            if prev:
                url = re.sub(r"~(small|thumb|medium)\.jpg$", "~large.jpg", prev[0])
                fotos.append({**cred, "url": url, "url_alternativa": prev[0]})
        elif info.get("media_type") == "video" and len(videos) < n_videos:
            try:
                arqs = _json(it["href"].replace(" ", "%20"))
                mp4 = next((a for a in arqs if a.endswith("~mobile.mp4")), None) or \
                    next((a for a in arqs if a.endswith("~small.mp4")), None)
                if mp4:
                    videos.append({**cred, "url": mp4.replace("http://", "https://").replace(" ", "%20"), "title": titulo})
            except Exception:
                pass
    return fotos, videos


def videos_commons(consultas: list[str], termo: str, n: int = 4) -> list[dict]:
    out, vistos = [], set()
    for q in consultas:
        if not q:
            continue
        url = ("https://commons.wikimedia.org/w/api.php?action=query&generator=search&gsrnamespace=6&gsrlimit=20"
               "&prop=imageinfo&iiprop=url|size|extmetadata&iiextmetadatafilter=LicenseShortName|Artist&format=json"
               "&gsrsearch=" + urllib.parse.quote(f"filetype:video {q}"))
        try:
            d = _json(url)
        except Exception:
            continue
        for p in d.get("query", {}).get("pages", {}).values():
            ii = (p.get("imageinfo") or [{}])[0]
            u = ii.get("url", "")
            if not u or u in vistos or not (30_000 < ii.get("size", 0) < 40_000_000):
                continue
            if not _relevante(termo, p.get("title", "")) and not _relevante(q, p.get("title", "")):
                continue
            vistos.add(u)
            ext = ii.get("extmetadata", {})
            out.append({"url": u, "title": p.get("title", ""),
                        "license": ext.get("LicenseShortName", {}).get("value", "CC / Wikimedia Commons"),
                        "author": re.sub(r"<[^>]+>", "", ext.get("Artist", {}).get("value", "Wikimedia Commons"))[:60],
                        "source": ii.get("descriptionurl", "Wikimedia Commons")})
            if len(out) >= n:
                return out
    return out


# ==============================================================================
# 4. LISTA DE FOTOS (ordem de qualidade) — usada pelo Short e pelo vídeo longo
# ==============================================================================
def eh_ciencia(texto: str) -> bool:
    return bool(re.search(r"espaço|nasa|planeta|galáxia|estrela|universo|buraco negro|astron|foguete|satélite|lua\b|marte|"
                          r"órbita|cometa|asteroide|telescópio|sol\b", (texto or "")[:800].lower()))


def _titulo_en_wiki(titulo: str, lang: str = "pt") -> str:
    """Título em inglês do artigo (langlink da Wikipédia). Bancos de imagem têm mais resultados em inglês."""
    if not titulo:
        return ""
    try:
        d = _json(f"https://{lang}.wikipedia.org/w/api.php?action=query&prop=langlinks&lllang=en&redirects=1&format=json&titles="
                  + urllib.parse.quote(titulo))
        for p in d.get("query", {}).get("pages", {}).values():
            for ll in p.get("langlinks", []) or []:
                t = ll.get("*") or ll.get("title") or ""
                if t:
                    return t
    except Exception:
        pass
    return ""


def candidatos_fotos(termo: str, titulo_wiki: str = "", extract: str = "", fe=None) -> tuple[list[dict], dict]:
    """Lista ordenada de fotos {url, legenda, license, author, source} + ficha do Wikidata."""
    titulo_wiki = titulo_wiki or termo
    fotos: list[dict] = []
    vistos: set[str] = set()

    def add(item: dict):
        u = item.get("url", "")
        k = re.sub(r"/\d+px-", "/", u.split("?")[0])
        if u and k not in vistos and not _bloqueada(u, item.get("source", "")):
            if fe is not None and hasattr(fe, "is_homonym_blacklisted"):
                if fe.is_homonym_blacklisted(u, item.get("legenda", "") or item.get("title", ""), topic_term=termo):
                    return
            vistos.add(k)
            fotos.append(item)

    ficha = dados_wikidata(titulo_wiki)
    artigo = fotos_do_artigo(titulo_wiki)
    imgs = ficha.get("imagens", {}) if ficha else {}
    arquivos = [a["arquivo"] for a in artigo] + [imgs.get(k) for k in ("oficial", "logo", "cidade") if imgs.get(k)]
    info = info_commons([a for a in arquivos if a])
    oficial = imgs.get("oficial", "")
    for a in artigo:                                     # fotos do artigo, com legenda (casam com o fato narrado)
        i = info.get(a["arquivo"])
        if i and i.get("largura", 0) >= 500:
            add({**i, "legenda": a["legenda"], "origem": "artigo"})
    if oficial and info.get("File:" + oficial):
        add({**info["File:" + oficial], "legenda": termo, "origem": "wikidata"})
    if imgs.get("cidade") and info.get("File:" + imgs["cidade"]):
        add({**info["File:" + imgs["cidade"]], "legenda": ficha.get("cidade", ""), "origem": "cidade"})

    if fe is not None:                                   # categoria certa da Commons (P373) e a do próprio termo
        for cat in dict.fromkeys([ficha.get("categoria_commons", ""), termo]):
            if not cat:
                continue
            try:
                for it in fe.search_wikimedia_category_images(cat, max_results=25):
                    add({**it, "legenda": cat, "origem": "commons"})
            except Exception:
                pass
    ancora = ""
    if fe is not None and extract and hasattr(fe, "get_topic_context_anchor"):
        try:
            ancora = fe.get_topic_context_anchor(extract)
        except Exception:
            pass
    termo_ov = f"{termo} {ancora}".strip() if (ancora and len(termo.split()) <= 2) else termo
    en_titulo = _titulo_en_wiki(titulo_wiki or termo)
    for consulta in dict.fromkeys(c for c in (termo_ov, en_titulo) if c):
        for it in openverse(consulta, 12):
            add({**it, "origem": "openverse"})
    if len(fotos) < 12:                                  # fallback sem chave: busca livre na Commons
        for it in commons_busca_imagens([termo, termo_ov, titulo_wiki], termo, 12):
            add({**it, "origem": "commons-busca"})
    if len(fotos) < 12:                                  # fallbacks extras (sem chave, exceto Pexels opcional)
        for it in archive_imagens(termo, 8):
            add({**it, "origem": "archive-imagem"})
        for it in loc_fotos(termo, 8):
            add({**it, "origem": "loc"})
        for it in pexels_fotos(en_titulo or termo, 12):
            add({**it, "origem": "pexels"})
        for it in pixabay_fotos(en_titulo or termo, 12):
            add({**it, "origem": "pixabay"})
    if eh_ciencia(extract):
        en = termo
        if fe is not None:
            try:
                en = fe.get_wikipedia_en_title(titulo_wiki)
            except Exception:
                pass
        f_nasa, _ = nasa(en, 8, 0)
        for it in f_nasa:
            add({**it, "origem": "nasa"})
    return fotos, ficha


def baixar_fotos(fotos: list[dict], pasta: Path, total: int, fe, termo: str = "") -> list[dict]:
    """Baixa até `total` fotos válidas (>=400 px, sem duplicadas). Devolve [{arquivo, legenda, crédito...}]."""
    from PIL import Image
    pasta.mkdir(parents=True, exist_ok=True)
    ok, hashes = [], set()
    for it in fotos:
        if len(ok) >= total:
            break
        destino = pasta / f"mat_{len(ok):02d}.png"
        for url in (it["url"], it.get("url_alternativa", "")):
            if not url:
                continue
            try:
                fe.download_and_validate_image(url, str(destino), topic_term=termo)
                with Image.open(destino) as im:
                    if min(im.size) < 400 or im.width / im.height > 2.8:
                        raise ValueError("pequena/panorâmica")
                    h = fe.compute_dhash_64(im)
                    if fe.is_duplicate_hash(h, hashes, max_hamming=10):
                        raise ValueError("duplicada")
                    hashes.add(h)
                ok.append({**it, "arquivo": destino})
                break
            except Exception as err:
                print(f"> [materiais] foto descartada ({url[:70]}): {err}")
                try:
                    destino.unlink(missing_ok=True)
                except Exception:
                    pass
    return ok


# ==============================================================================
# 5. CLIPES (2,5–3,5 s, já no formato do vídeo)
# ==============================================================================
def baixar_clipes(videos: list[dict], pasta: Path, ffmpeg: str, n: int = 4, largura: int = 1080, altura: int = 1920,
                  dur: float = 3.2) -> list[dict]:
    """Baixa cada vídeo UMA vez e corta até 2 trechos diferentes (30% e 65% do vídeo) -> mais clipes por download."""
    pasta.mkdir(parents=True, exist_ok=True)
    out = []
    for i, v in enumerate(videos):
        if len(out) >= n:
            break
        bruto = pasta / f"clipe_bruto_{i}.{v['url'].split('?')[0].rsplit('.', 1)[-1][:4]}"
        try:
            req = urllib.request.Request(v["url"], headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=40) as r:
                bruto.write_bytes(r.read(150_000_000))
            pr = subprocess.run([ffmpeg, "-i", str(bruto)], capture_output=True, text=True)
            m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", pr.stderr)
            total = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 10.0
            if total < dur + 0.5:
                raise ValueError("curto demais")
            pontos = [0.30, 0.65] if total >= 2 * dur + 2 else [0.35]   # início costuma ter título/tela preta
            vf = (f"scale={largura}:{altura}:force_original_aspect_ratio=increase,crop={largura}:{altura},"
                  f"fps=30,eq=contrast=1.05:saturation=1.08")
            for frac in pontos:
                if len(out) >= n:
                    break
                final = pasta / f"clipe_{len(out):02d}.mp4"
                inicio = max(0.0, min(total * frac, total - dur - 0.2))
                subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-ss", f"{inicio:.2f}", "-t", f"{dur:.2f}", "-i",
                                str(bruto), "-vf", vf, "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
                                "-pix_fmt", "yuv420p", str(final)], check=True, timeout=120)
                if final.exists() and final.stat().st_size > 20_000:
                    out.append({**v, "arquivo": final})
        except Exception as err:
            print(f"> [materiais] clipe ignorado ({v.get('title', '')[:50]}): {err}")
        finally:
            bruto.unlink(missing_ok=True)
    return out


def _json_h(url: str, headers: dict, timeout: int = 12):
    """JSON com cabeçalhos extras (ex.: chave do Pexels). Sem repetição: é só fallback."""
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def archive_imagens(termo: str, n: int = 8) -> list[dict]:
    """Fallback sem chave: imagens com licença livre no Internet Archive."""
    out = []
    q = f'(title:("{termo}") OR subject:("{termo}")) AND mediatype:image AND (licenseurl:*creativecommons* OR licenseurl:*publicdomain*)'
    url = ("https://archive.org/advancedsearch.php?q=" + urllib.parse.quote(q) +
           "&fl[]=identifier&fl[]=title&fl[]=licenseurl&fl[]=creator&rows=8&page=1&output=json")
    try:
        docs = _json(url).get("response", {}).get("docs", [])
    except Exception:
        return out
    for doc in docs[:4]:
        if len(out) >= n:
            break
        titulo = doc.get("title", "") or ""
        ident = doc.get("identifier", "")
        if not ident or not _relevante(termo, titulo):
            continue
        try:
            meta = _json(f"https://archive.org/metadata/{ident}")
        except Exception:
            continue
        for f in meta.get("files", []):
            nome = f.get("name", "")
            if nome.lower().endswith((".jpg", ".jpeg", ".png")) and int(f.get("size", 0) or 0) > 50_000:
                u = f"https://archive.org/download/{ident}/{urllib.parse.quote(nome)}"
                if not _bloqueada(u):
                    criador = doc.get("creator", "Internet Archive")
                    criador = criador[0] if isinstance(criador, list) and criador else criador
                    out.append({"url": u, "legenda": titulo,
                                "license": str(doc.get("licenseurl", "CC / domínio público")),
                                "author": str(criador or "Internet Archive")[:60],
                                "source": f"https://archive.org/details/{ident}"})
                break
    return out


def loc_fotos(termo: str, n: int = 8) -> list[dict]:
    """Fallback sem chave: fotos da Library of Congress (em geral domínio público)."""
    out = []
    try:
        d = _json("https://www.loc.gov/pictures/search/?q=" + urllib.parse.quote(termo) + "&fo=json&c=12")
    except Exception:
        return out
    for r in d.get("results", []):
        titulo = r.get("title", "") or ""
        imgs = [u for u in (r.get("image_url") or []) if isinstance(u, str) and u.lower().endswith(".jpg")]
        if not imgs or not _relevante(termo, titulo) or _bloqueada(imgs[-1], r.get("url", "")):
            continue
        out.append({"url": imgs[-1], "legenda": titulo,
                    "license": "Domínio público / sem restrição conhecida (Library of Congress)",
                    "author": "Library of Congress", "source": r.get("url", "https://www.loc.gov/pictures/")})
        if len(out) >= n:
            break
    return out


def pexels_fotos(termo: str, n: int = 12) -> list[dict]:
    """Opcional: só roda se a variável de ambiente PEXELS_API_KEY estiver configurada."""
    key = os.environ.get("PEXELS_API_KEY", "").strip()
    if not key:
        return []
    try:
        d = _json_h("https://api.pexels.com/v1/search?per_page=15&orientation=portrait&query=" + urllib.parse.quote(termo),
                    {"Authorization": key})
    except Exception:
        return []
    out = []
    for p in d.get("photos", []):
        src = p.get("src", {}) or {}
        u = src.get("large2x") or src.get("large") or ""
        if not u or _bloqueada(u, p.get("url", "")):
            continue
        out.append({"url": u, "legenda": p.get("alt") or termo, "license": "Pexels License (gratuita)",
                    "author": (p.get("photographer") or "Pexels")[:60], "source": p.get("url", "https://www.pexels.com")})
        if len(out) >= n:
            break
    return out


def pixabay_fotos(termo: str, n: int = 12) -> list[dict]:
    """Opcional: só roda se a variável de ambiente PIXABAY_API_KEY estiver configurada (licença Pixabay, gratuita)."""
    key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not key:
        return []
    try:
        d = _json("https://pixabay.com/api/?key=" + urllib.parse.quote(key) + "&image_type=photo&orientation=vertical"
                  "&safesearch=true&per_page=20&q=" + urllib.parse.quote(termo))
    except Exception:
        return []
    out = []
    for h in d.get("hits", []):
        u = h.get("largeImageURL") or h.get("webformatURL") or ""
        if not u or _bloqueada(u, h.get("pageURL", "")):
            continue
        out.append({"url": u, "legenda": (h.get("tags") or termo).split(",")[0].strip(),
                    "license": "Pixabay Content License (gratuita)", "author": str(h.get("user", "Pixabay"))[:60],
                    "source": h.get("pageURL", "https://pixabay.com")})
        if len(out) >= n:
            break
    return out


def pixabay_videos(termo: str, n: int = 4) -> list[dict]:
    """Opcional: só roda se PIXABAY_API_KEY estiver configurada."""
    key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not key:
        return []
    try:
        d = _json("https://pixabay.com/api/videos/?key=" + urllib.parse.quote(key) +
                  "&safesearch=true&per_page=20&q=" + urllib.parse.quote(termo))
    except Exception:
        return []
    out = []
    for h in d.get("hits", []):
        v = h.get("videos", {}) or {}
        cand = v.get("large") or v.get("medium") or {}
        u = cand.get("url", "")
        if not u or (cand.get("width") or 0) < 720 or _bloqueada(u, h.get("pageURL", "")):
            continue
        out.append({"url": u, "title": (h.get("tags") or termo).split(",")[0].strip(),
                    "license": "Pixabay Content License (gratuita)", "author": str(h.get("user", "Pixabay"))[:60],
                    "source": h.get("pageURL", "https://pixabay.com")})
        if len(out) >= n:
            break
    return out


def pexels_videos(termo: str, n: int = 4) -> list[dict]:
    """Opcional: só roda se PEXELS_API_KEY estiver configurada."""
    key = os.environ.get("PEXELS_API_KEY", "").strip()
    if not key:
        return []
    try:
        d = _json_h("https://api.pexels.com/videos/search?per_page=10&query=" + urllib.parse.quote(termo),
                    {"Authorization": key})
    except Exception:
        return []
    out = []
    for v in d.get("videos", []):
        mp4 = [f for f in v.get("video_files", []) if f.get("file_type") == "video/mp4" and (f.get("width") or 0) >= 720]
        if not mp4 or _bloqueada(mp4[0].get("link", ""), v.get("url", "")):
            continue
        out.append({"url": mp4[0]["link"], "title": v.get("url", ""), "license": "Pexels License (gratuita)",
                    "author": (v.get("user", {}) or {}).get("name", "Pexels")[:60],
                    "source": v.get("url", "https://www.pexels.com")})
        if len(out) >= n:
            break
    return out


def commons_busca_imagens(consultas: list[str], termo: str, n: int = 12) -> list[dict]:
    """Fallback sem chave: busca livre de imagens JPEG/PNG na Wikimedia Commons."""
    out, vistos = [], set()
    for q in dict.fromkeys(c for c in consultas if c):
        url = ("https://commons.wikimedia.org/w/api.php?action=query&generator=search&gsrnamespace=6&gsrlimit=30"
               "&prop=imageinfo&iiprop=url|size|extmetadata&iiextmetadatafilter=LicenseShortName|Artist&format=json"
               "&gsrsearch=" + urllib.parse.quote(f"filetype:bitmap {q}"))
        try:
            d = _json(url)
        except Exception:
            continue
        for p in d.get("query", {}).get("pages", {}).values():
            ii = (p.get("imageinfo") or [{}])[0]
            u = ii.get("url", "")
            if not u or u in vistos or (ii.get("width") or 0) < 700:
                continue
            if not _relevante(termo, p.get("title", "")) or _bloqueada(u, ii.get("descriptionurl", "")):
                continue
            vistos.add(u)
            ext = ii.get("extmetadata", {})
            out.append({"url": u, "legenda": p.get("title", "").replace("File:", "").rsplit(".", 1)[0],
                        "license": ext.get("LicenseShortName", {}).get("value", "CC / Wikimedia Commons"),
                        "author": re.sub(r"<[^>]+>", "", ext.get("Artist", {}).get("value", "Wikimedia Commons"))[:60],
                        "source": ii.get("descriptionurl", "Wikimedia Commons")})
            if len(out) >= n:
                return out
    return out


def videos_archive(termo: str, n: int = 4) -> list[dict]:
    """Fallback sem chave: vídeos com licença Creative Commons no Internet Archive."""
    out = []
    q = f'(title:("{termo}") OR subject:("{termo}")) AND mediatype:movies AND licenseurl:*creativecommons*'
    url = ("https://archive.org/advancedsearch.php?q=" + urllib.parse.quote(q) +
           "&fl[]=identifier&fl[]=title&fl[]=licenseurl&fl[]=creator&rows=8&page=1&output=json")
    try:
        docs = _json(url).get("response", {}).get("docs", [])
    except Exception:
        return out
    for doc in docs:
        if len(out) >= n:
            break
        titulo = doc.get("title", "") or ""
        if not _relevante(termo, titulo):
            continue
        ident = doc.get("identifier", "")
        if not ident:
            continue
        try:
            meta = _json(f"https://archive.org/metadata/{ident}")
        except Exception:
            continue
        for f in meta.get("files", []):
            nome = f.get("name", "")
            tam = int(f.get("size", 0) or 0)
            if nome.lower().endswith(".mp4") and 30_000 < tam < 40_000_000:
                u = f"https://archive.org/download/{ident}/{urllib.parse.quote(nome)}"
                if not _bloqueada(u):
                    criador = doc.get("creator", "Internet Archive")
                    criador = criador[0] if isinstance(criador, list) and criador else criador
                    out.append({"url": u, "title": titulo, "license": str(doc.get("licenseurl", "CC")),
                                "author": str(criador or "Internet Archive")[:60],
                                "source": f"https://archive.org/details/{ident}"})
                break
    return out


def candidatos_videos(termo: str, titulo_wiki: str, extract: str, ficha: dict, fe=None) -> list[dict]:
    en = titulo_wiki or termo
    if fe is not None:
        try:
            en = fe.get_wikipedia_en_title(titulo_wiki or termo)
        except Exception:
            pass
    consultas = list(dict.fromkeys([termo, en, (ficha or {}).get("categoria_commons", "")]))
    vids = videos_commons(consultas, termo, 4)
    if len(vids) < 4:                                    # fallback: vídeos CC no Internet Archive
        vids += videos_archive(termo, 4 - len(vids))
    en_v = _titulo_en_wiki(titulo_wiki or termo) or termo
    if len(vids) < 4:                                    # fallback opcional: Pexels em inglês (PEXELS_API_KEY)
        vids += pexels_videos(en_v, 4 - len(vids))
    if len(vids) < 4:                                    # fallback opcional: Pixabay em inglês (PIXABAY_API_KEY)
        vids += pixabay_videos(en_v, 4 - len(vids))
    if eh_ciencia(extract):
        vids += nasa(en, 0, 3)[1]
    return vids


# ==============================================================================
# 6. CARTÕES ORIGINAIS (desenhados aqui)
# ==============================================================================
ROTULOS_NUM = (r"vit[óo]rias?|t[íi]tulos?|gols?|pontos|p[óo]dios?|poles?(?: positions?)?|corridas|medalhas?|"
               r"anos|milh(?:ões|ão)|bilh(?:ões|ão)|mil|habitantes|quil[ôo]metros|km|metros|toneladas|livros|"
               r"[áa]lbuns|filmes|pr[êe]mios|jogos|partidas|temporadas|recordes?|seguidores|vendas|países|vezes|"
               r"esp[ée]cies|epis[óo]dios|c[óo]pias|unidades|funcion[áa]rios|lojas|f[ãa]s|visualiza[çc][õo]es|"
               r"downloads|idiomas|l[íi]nguas|graus|andares|passageiros|v[íi]timas")


def achar_numeros(textos: list[str], max_n: int = 3) -> list[dict]:
    """'6 vitórias', '309 pontos', '45 milhões de euros' -> cartões de número animado."""
    out, vistos = [], set()
    for t in textos:
        for m in re.finditer(r"(?<![\d/])(\d{1,3}(?:[.\s]\d{3})*(?:,\d+)?)\s+(" + ROTULOS_NUM + r")(\s+de\s+\w+)?", t, re.I):
            valor, rot = m.group(1), (m.group(2) + (m.group(3) or "")).strip()
            if re.fullmatch(r"(19|20)\d\d", valor.replace(".", "")) or (rot.lower() == "anos" and int(re.sub(r"\D", "", valor) or 0) > 120):
                continue
            k = (valor, rot.lower())
            if k in vistos:
                continue
            vistos.add(k)
            out.append({"tipo": "numero", "valor": valor, "rotulo": rot.upper(), "frase": t})
            if len(out) >= max_n:
                return out
    return out


def _rotulo_evento(txt: str) -> str:
    palavras = [p for p in txt.strip(" ,;:").split() if p][:7]
    conect = re.compile(r"^(e|o|a|os|as|ele|ela|foi|se|que|disso|antes|depois|já|da|de|do|das|dos|na|no|em|para|pela|"
                        r"pelo|plurianual|anual|desde)$", re.I)
    mudou = True
    while mudou and palavras:                        # tira conectivos e o sujeito ("Câmara tornou-se..." -> "tornou-se...")
        mudou = False
        while palavras and conect.match(palavras[0]):
            palavras.pop(0)
            mudou = True
        if len(palavras) > 1 and palavras[0][:1].isupper() and not re.match(r"^(F[óo]rmula|Copa|Grande|Campeonato)", palavras[0]):
            # sujeito/título ("Ocarina of Time foi...", "Breath of the Wild revolucionou...") sai do rótulo
            ult = max(i for i, w in enumerate(palavras[:5]) if w[:1].isupper())
            if ult < len(palavras) - 1:
                palavras = palavras[ult + 1:]
                mudou = True
    palavras = palavras[:6]
    for j in range(2, len(palavras)):                # "estreou nos monopostos na Fórmula" -> "estreou nos monopostos"
        if re.match(r"^(na|no|nas|nos|em|pela|pelo|com|para|após|contra|ao|à)$", palavras[j], re.I):
            palavras = palavras[:j]
            break
    while palavras and re.match(r"^(e|de|da|do|em|no|na|com|a|o|um|uma|que|por|para|durante|desde|até|após)$", palavras[-1], re.I):
        palavras.pop()
    return " ".join(palavras)


def achar_linha_do_tempo(textos: list[str], max_n: int = 5) -> dict | None:
    """Anos citados no roteiro, em ordem, com 2–5 palavras do que aconteceu (nunca o ano entre parênteses)."""
    pontos = {}
    for t in textos:
        t = re.sub(r"\([^()]*\)", "", t)
        t = re.sub(r"^\s*(?:\S+\s+){0,3}\S+:\s+", "", t)       # tira "E tem mais:", "Agora olha isso:"
        for m in re.finditer(r"\b((?:1[5-9]|20)\d\d)\b", t):
            ano = int(m.group(1))
            if ano in pontos or ano > dt.date.today().year + 1:
                continue
            antes = re.sub(r"(em\s+)?\d{1,2}º?\s+de\s+\w+\s+de\s*$", "", t[:m.start()]).rstrip()
            antes = re.sub(r"(em\s+)?\w+\s+de\s*$", lambda x: "" if x.group(0).split()[-2].lower() in MESES else x.group(0), antes).rstrip()
            so_conector = re.fullmatch(r"\s*(em|no ano de|desde|a partir de)?\s*", antes, re.I)
            if not so_conector and len(antes.split()) <= 3:   # "Fundada em 1537" -> "fundada"
                rot = re.sub(r"\s+(em|de|desde)\s*$", "", antes.strip(), flags=re.I)
                if rot and not re.search(r"\d", rot):
                    pontos.setdefault(ano, rot[0].lower() + rot[1:])
                    continue
            if len(antes.split()) <= 3 and not re.search(r"\b(nasceu|morreu|faleceu)$", antes):                 # "Em 2025, Câmara tornou-se o primeiro..." -> depois do ano
                rotulo = _rotulo_evento(re.split(r"[.;]", t[m.end():])[0])
            else:                                       # "...foi campeão da Fórmula Regional em 2024" -> antes do ano
                rotulo = ""
                for trecho in reversed(re.split(r"[.;]|, ", antes)):
                    trecho = re.sub(r"\b(em|de|no ano de|desde)\s*$", "", trecho.strip(), flags=re.I).strip()
                    trecho = re.sub(r"^(da|de|do|das|dos)\s+", "", " ".join(trecho.split()[-10:]), flags=re.I)
                    rotulo = _rotulo_evento(trecho)
                    if (len(rotulo.split()) >= 2 or rotulo.lower() in ("nasceu", "morreu", "faleceu", "estreou")) \
                            and not re.search(r"\d{4}", rotulo):
                        break
                    rotulo = ""
            if len(rotulo.split()) >= 2 or rotulo.lower() in ("nasceu", "morreu", "faleceu", "estreou"):
                if rotulo in pontos.values():
                    rotulo = "repetiu o feito"
                pontos[ano] = rotulo
    if len(pontos) < 3:
        return None
    anos = sorted(pontos)[:max_n]
    return {"tipo": "linha", "pontos": [(a, pontos[a]) for a in anos]}


CORES_TEMA = {  # cor de destaque dos cartões conforme o assunto (o restante segue a identidade do canal)
    "pessoa": (255, 196, 0), "clube": (0, 230, 118), "empresa": (0, 200, 255), "organizacao": (0, 200, 255),
    "lugar": (64, 220, 160), "obra": (255, 90, 160), "banda": (255, 90, 160), "especie": (120, 220, 90), "evento": (255, 120, 60),
    "geral": (255, 196, 0),
}


def linhas_ficha(f: dict) -> list[tuple[str, str]]:
    t = f.get("tipo") or "geral"
    if t == "geral":                                   # tipo não veio do Wikidata: deduz pelos campos
        t = ("pessoa" if f.get("nascimento") else "lugar" if (f.get("populacao") or f.get("area")) else
             "obra" if f.get("lancamento") else "empresa" if f.get("fundadores") else "geral")
    L = []
    add = lambda r, v: v and L.append((r, v if isinstance(v, str) else ", ".join(v[:3])))
    if t == "pessoa":
        add("NASCIMENTO", f.get("nascimento", "") + (f" — {f['cidade']}" if f.get("cidade") and f.get("nascimento") else ""))
        add("MORTE", f.get("morte"))
        add("PAÍS", f.get("pais"))
        add("PROFISSÃO", f.get("profissao"))
        add("EQUIPES", f.get("equipes"))
    elif t in ("empresa", "organizacao"):
        add("FUNDAÇÃO", f.get("fundacao"))
        add("FUNDADORES", f.get("fundadores"))
        add("SEDE", ", ".join(x for x in (f.get("cidade"), f.get("pais")) if x))
    elif t == "clube":
        add("FUNDAÇÃO", f.get("fundacao"))
        add("CIDADE", ", ".join(x for x in (f.get("cidade"), f.get("pais")) if x))
        add("ESTÁDIO", f.get("estadio"))
        add("LIGA", f.get("liga"))
    elif t == "lugar":
        add("PAÍS", f.get("pais"))
        add("CONTINENTE", f.get("continente"))
        add("POPULAÇÃO", f.get("populacao"))
        add("ÁREA", f.get("area"))
        add("FUNDAÇÃO", f.get("fundacao"))
    elif t == "obra":
        add("LANÇAMENTO", f.get("lancamento"))
        add("DIREÇÃO", f.get("diretor"))
        add("DESENVOLVEDORA", f.get("desenvolvedora"))
        add("AUTOR", f.get("autor"))
        add("ARTISTA", f.get("interprete"))
        add("GÊNERO", f.get("genero"))
    elif t == "banda":
        add("FORMAÇÃO", f.get("fundacao"))
        add("ORIGEM", ", ".join(x for x in (f.get("cidade"), f.get("pais")) if x))
        add("GÊNERO", f.get("genero"))
    elif t == "especie":
        add("NOME CIENTÍFICO", f.get("nome_cientifico"))
        add("CONSERVAÇÃO", f.get("conservacao"))
    elif t == "evento":
        add("DATA", f.get("data_evento"))
        add("LOCAL", ", ".join(x for x in (f.get("cidade"), f.get("pais")) if x))
    else:
        add("CRIAÇÃO", f.get("fundacao") or f.get("lancamento"))
        add("ORIGEM", f.get("pais"))
        add("CRIADORES", f.get("fundadores") or f.get("autor"))
    return L[:5]


def montar_cartoes(termo: str, ficha: dict, textos: list[str], mapa: Path | None = None,
                   bandeira: Path | None = None) -> list[dict]:
    """Cartões conforme o TIPO do tema: ficha (dados do Wikidata), números citados, linha do tempo e mapa."""
    tipo = (ficha or {}).get("tipo") or ("pessoa" if (ficha or {}).get("nascimento") else "geral")
    cor = CORES_TEMA.get(tipo, CORES_TEMA["geral"])
    cartoes = []
    linhas = linhas_ficha(ficha or {})
    if len(linhas) >= 2:
        cartoes.append({"tipo": "ficha", "titulo": termo, "linhas": linhas, "bandeira": bandeira})
    cartoes += achar_numeros(textos)
    lt = achar_linha_do_tempo(textos)
    if lt:
        cartoes.append(lt)
    if mapa and Path(mapa).exists():
        if tipo == "lugar":
            lugar, sub = termo, ", ".join(x for x in ((ficha or {}).get("pais"), (ficha or {}).get("continente")) if x)
        else:
            lugar = ", ".join(x for x in ((ficha or {}).get("cidade"), (ficha or {}).get("pais")) if x) or termo
            sub = {"pessoa": "ONDE TUDO COMEÇOU", "empresa": "ONDE FICA A SEDE", "clube": "A CASA DO CLUBE",
                   "evento": "ONDE ACONTECEU"}.get(tipo, "ONDE FICA")
        cartoes.append({"tipo": "mapa", "imagem": mapa, "lugar": lugar, "sub": (sub or "ONDE FICA").upper()})
    for ct in cartoes:
        ct["cor"] = cor
    return cartoes


def desenhar_cartao(c: dict, fe, p: float, W: int = 1080, H: int = 1920, fundo=None):
    """Quadro BGR do cartão no progresso p (0..1): entra animado (número conta, itens aparecem um a um)."""
    import cv2
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter
    OURO, CIANO, BRANCO, CINZA = (255, 196, 0), (0, 229, 255), (255, 255, 255), (170, 185, 205)
    OURO = tuple(c.get("cor") or OURO)                      # destaque conforme o tipo de tema
    if fundo is not None:
        base = Image.fromarray(cv2.cvtColor(fundo, cv2.COLOR_BGR2RGB)).resize((W, H)).filter(ImageFilter.GaussianBlur(28))
        base = Image.eval(base, lambda v: int(v * 0.35))
    else:
        base = Image.new("RGB", (W, H), (10, 16, 34))
    d = ImageDraw.Draw(base)
    e = min(1.0, p / 0.25)                                   # entrada
    e = e * e * (3 - 2 * e)
    vert = H > W
    mx = 70 if vert else 160
    # vertical: entre o selo do topo e a legenda (y 250–960), sem ficar atrás do avatar do Short
    topo = int(H * (0.13 if vert else 0.16))
    painel = (mx, topo, W - mx, int(H * (0.50 if vert else 0.86)))
    d.rounded_rectangle(painel, radius=36, fill=(14, 22, 44), outline=OURO, width=4)
    f = lambda s: fe.get_font(s, bold=True)
    t = c["tipo"]
    if t == "numero":
        alvo = c["valor"]
        num = float(re.sub(r"[^\d,]", "", alvo).replace(",", ".") or 0)
        k = min(1.0, max(0.0, (p - 0.05) / 0.45))
        k = 1 - (1 - k) ** 3
        atual = num * k
        txt = (f"{atual:,.0f}".replace(",", ".") if num >= 1000 else
               (f"{atual:.1f}".replace(".", ",") if "," in alvo else f"{atual:.0f}")) if k < 1 else alvo
        fs = 300 if vert else 260
        fn = f(fs)
        while fn.getbbox(txt)[2] > (W - 2 * mx - 80) and fs > 120:
            fs -= 20
            fn = f(fs)
        bw = fn.getbbox(txt)[2]
        cy = (painel[1] + painel[3]) // 2 - fs // 2 - 60
        d.text(((W - bw) // 2, cy), txt, font=fn, fill=OURO, stroke_width=6, stroke_fill=(0, 0, 0))
        fr = f(64 if vert else 56)
        rot = c["rotulo"]
        while fr.getbbox(rot)[2] > W - 2 * mx - 60 and fr.size > 36:
            fr = f(fr.size - 4)
        d.text(((W - fr.getbbox(rot)[2]) // 2, cy + fs + 30), rot, font=fr, fill=BRANCO)
    elif t == "ficha":
        ft, fl, fv = f(64 if vert else 50), f(32 if vert else 24), f(48 if vert else 32)
        alt_v, gap = (56, 22) if vert else (38, 14)
        titulo = c["titulo"].upper()
        while ft.getbbox(titulo)[2] > W - 2 * mx - 300 and ft.size > 36:
            ft = f(ft.size - 4)
        d.text((mx + 50, painel[1] + 50), titulo, font=ft, fill=OURO)
        y = painel[1] + (150 if vert else 120)
        if c.get("bandeira") and Path(c["bandeira"]).exists():
            try:
                bd = Image.open(c["bandeira"]).convert("RGB")
                bd.thumbnail((180, 120))
                base.paste(bd, (painel[2] - bd.width - 50, painel[1] + 50))
            except Exception:
                pass
        n = len(c["linhas"])
        for i, (rot, val) in enumerate(c["linhas"]):
            vis = min(1.0, max(0.0, (p - 0.08 - i * 0.09) / 0.12))
            if vis <= 0 or y > painel[3] - (130 if vert else 70):
                continue
            cor_v = tuple(int(x * vis) for x in BRANCO)
            d.text((mx + 50, y), rot, font=fl, fill=tuple(int(x * vis) for x in CIANO))
            linhas_val, atual_l = [], ""
            for w in str(val).split():
                prova = (atual_l + " " + w).strip()
                if fv.getbbox(prova)[2] > W - 2 * mx - 100:
                    linhas_val.append(atual_l)
                    atual_l = w
                else:
                    atual_l = prova
            linhas_val.append(atual_l)
            topo_v = int(fl.size * 1.25)
            for j, lv in enumerate(linhas_val[:2]):
                d.text((mx + 50, y + topo_v + j * alt_v), lv, font=fv, fill=cor_v)
            y += topo_v + alt_v * min(2, len(linhas_val)) + gap
    elif t == "linha":
        ft = f(54)
        d.text((mx + 50, painel[1] + 45), "LINHA DO TEMPO", font=ft, fill=OURO)
        pts = c["pontos"]
        if vert:
            x0, y0, y1 = mx + 110, painel[1] + 150, painel[3] - 90
            d.line((x0, y0, x0, y0 + int((y1 - y0) * e)), fill=CIANO, width=8)
            passo = (y1 - y0) / max(1, len(pts) - 1)
            for i, (ano, txt) in enumerate(pts):
                vis = min(1.0, max(0.0, (p - 0.1 - i * 0.1) / 0.12))
                if vis <= 0:
                    continue
                yy = int(y0 + i * passo)
                d.ellipse((x0 - 22, yy - 22, x0 + 22, yy + 22), fill=OURO)
                d.text((x0 + 50, yy - 46), str(ano), font=f(50), fill=tuple(int(v * vis) for v in OURO))
                fv = f(36)
                linha, linhas = "", []
                for w in txt.split():
                    if fv.getbbox((linha + " " + w).strip())[2] > W - x0 - 140:
                        linhas.append(linha)
                        linha = w
                    else:
                        linha = (linha + " " + w).strip()
                linhas.append(linha)
                for j, l in enumerate(linhas[:2]):
                    d.text((x0 + 50, yy + 12 + j * 40), l, font=fv, fill=tuple(int(v * vis) for v in BRANCO))
        else:
            y0, x0, x1 = (painel[1] + painel[3]) // 2 + 40, mx + 90, W - mx - 90
            d.line((x0, y0, x0 + int((x1 - x0) * e), y0), fill=CIANO, width=8)
            passo = (x1 - x0) / max(1, len(pts) - 1)
            for i, (ano, txt) in enumerate(pts):
                vis = min(1.0, max(0.0, (p - 0.1 - i * 0.1) / 0.12))
                if vis <= 0:
                    continue
                xx = int(x0 + i * passo)
                d.ellipse((xx - 20, y0 - 20, xx + 20, y0 + 20), fill=OURO)
                fa = f(52)
                cima = i % 2 == 1                                   # alterna em cima/embaixo: textos não se sobrepõem
                d.text((xx - fa.getbbox(str(ano))[2] // 2, (y0 - 100) if not cima else (y0 + 34)), str(ano), font=fa, fill=OURO)
                fv, larg = f(26), int(passo * 1.6)
                linhas, linha = [], ""
                for w in txt.split():
                    if fv.getbbox((linha + " " + w).strip())[2] > larg:
                        linhas.append(linha)
                        linha = w
                    else:
                        linha = (linha + " " + w).strip()
                linhas.append(linha)
                y_txt = (y0 + 40) if not cima else (y0 - 40 - 32 * min(2, len(linhas)) - 60)
                for j, l in enumerate(linhas[:2]):
                    d.text((xx - fv.getbbox(l)[2] // 2, y_txt + j * 32), l, font=fv, fill=BRANCO)
    elif t == "mapa":
        try:
            mp = Image.open(c["imagem"]).convert("RGB")
            caixa_w, caixa_h = painel[2] - painel[0] - 80, painel[3] - painel[1] - (220 if vert else 150)
            mp.thumbnail((caixa_w, caixa_h))
            esc = 0.92 + 0.08 * e
            mp = mp.resize((max(1, int(mp.width * esc)), max(1, int(mp.height * esc))))
            base.paste(mp, ((W - mp.width) // 2, painel[1] + 40 + (caixa_h - mp.height) // 2))
        except Exception:
            pass
        fl = f(56)
        lug = c["lugar"].upper()
        while fl.getbbox(lug)[2] > W - 2 * mx - 60 and fl.size > 30:
            fl = f(fl.size - 4)
        d.text(((W - fl.getbbox(lug)[2]) // 2, painel[3] - (140 if vert else 110)), lug, font=fl, fill=OURO)
        sub = c.get("sub", "ONDE TUDO COMEÇOU")
        d.text(((W - f(30).getbbox(sub)[2]) // 2, painel[3] - (70 if vert else 50)), sub, font=f(30), fill=CINZA)
    arr = np.asarray(base, dtype=np.float32)
    if e < 1:                                                # zoom de entrada
        z = 0.94 + 0.06 * e
        M = cv2.getRotationMatrix2D((W / 2, H / 2), 0, z)
        arr = cv2.warpAffine(arr, M, (W, H), borderMode=cv2.BORDER_REPLICATE)
    return cv2.cvtColor(arr.astype(np.uint8), cv2.COLOR_RGB2BGR)


def baixar_arquivo_commons(arquivo: str, destino: Path, largura: int = 900) -> Path | None:
    """Bandeira/mapa (SVG) vira PNG pela miniatura da Commons."""
    if not arquivo:
        return None
    info = next(iter(info_commons([arquivo], largura=largura).values()), None)
    if not info:
        return None
    try:
        req = urllib.request.Request(info["url"], headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=15) as r:
            destino.write_bytes(r.read())
        from PIL import Image
        with Image.open(destino) as im:
            im.convert("RGB").save(destino.with_suffix(".png"))
        if destino.suffix.lower() != ".png":
            try:
                destino.unlink(missing_ok=True)
            except Exception:
                pass
        return destino.with_suffix(".png")
    except Exception:
        return None


# ==============================================================================
# 7. PACOTE COMPLETO
# ==============================================================================
def coletar(termo: str, pasta: Path, fe, ffmpeg: str, textos: list[str], titulo_wiki: str = "", extract: str = "",
            n_fotos: int = 18, n_clipes: int = 3, vertical: bool = True) -> dict:
    """Fotos + clipes + cartões + créditos de um tema. Nunca lança erro: o que falhar fica de fora."""
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    pacote = {"fotos": [], "clipes": [], "cartoes": [], "ficha": {}, "creditos": []}
    if hasattr(fe, "definir_contexto_tema"):
        fe.definir_contexto_tema(f"{termo} {extract}")
    try:
        cands, ficha = candidatos_fotos(termo, titulo_wiki, extract, fe)
        pacote["ficha"] = ficha
        print(f"> [materiais] {len(cands)} fotos candidatas (artigo, Wikidata, Commons, Openverse"
              f"{', NASA' if eh_ciencia(extract) else ''})")
        if not cands:
            print("> [materiais] nenhuma foto candidata: verifique a internet ou use um termo mais especifico")
        pacote["fotos"] = baixar_fotos(cands, pasta, n_fotos, fe, termo)
    except Exception as err:
        print(f"> [materiais] fotos: {err}")
    try:
        if n_clipes:
            vids = candidatos_videos(termo, titulo_wiki, extract, pacote["ficha"], fe)
            if not vids:
                print("> [materiais] nenhum clipe candidato encontrado para este termo")
            larg, alt = (1080, 1920) if vertical else (1920, 1080)
            pacote["clipes"] = baixar_clipes(vids, pasta, ffmpeg, n_clipes, larg, alt)
    except Exception as err:
        print(f"> [materiais] clipes: {err}")
    try:
        imgs = (pacote["ficha"] or {}).get("imagens", {})
        bandeira = baixar_arquivo_commons(imgs.get("bandeira", ""), pasta / "bandeira.svg", 360)
        mapa = baixar_arquivo_commons(imgs.get("mapa", ""), pasta / "mapa.svg", 900)
        pacote["cartoes"] = montar_cartoes(termo, pacote["ficha"] or {}, textos, mapa, bandeira)
    except Exception as err:
        print(f"> [materiais] cartões: {err}")
    MIN_FOTOS, MIN_CLIPES = 8, 2
    min_clipes = MIN_CLIPES if n_clipes else 0
    insuf = len(pacote["fotos"]) < MIN_FOTOS or len(pacote["clipes"]) < min_clipes
    status = {"termo": termo, "fotos": len(pacote["fotos"]), "clipes": len(pacote["clipes"]),
              "minimo_fotos": MIN_FOTOS, "minimo_clipes": min_clipes, "insuficiente": bool(insuf)}
    try:
        (CONTENT / "coleta-status.json").write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass
    if insuf:
        print(f"> [materiais] AVISO: coleta insuficiente ({status['fotos']} fotos, {status['clipes']} clipes; "
              f"mínimo {MIN_FOTOS} fotos e {min_clipes} clipes). Revise antes de publicar.")
    for it in pacote["fotos"] + pacote["clipes"]:
        pacote["creditos"].append({k: it.get(k, "") for k in ("author", "license", "source")})
    try:
        (pasta / "creditos-materiais.json").write_text(json.dumps(pacote["creditos"], ensure_ascii=False, indent=2),
                                                       encoding="utf-8")
    except Exception:
        pass
    print(f"> [materiais] ✅ {len(pacote['fotos'])} fotos, {len(pacote['clipes'])} clipes, "
          f"{len(pacote['cartoes'])} cartões ({', '.join(c['tipo'] for c in pacote['cartoes']) or '-'})")
    return pacote


def cartoes_png(pacote: dict, pasta: Path, fe, W: int = 1280, H: int = 720) -> list[Path]:
    """Versão estática (horizontal) dos cartões para o vídeo longo."""
    import cv2
    out = []
    fundo = None
    if pacote.get("fotos"):
        fundo = cv2.imread(str(pacote["fotos"][0]["arquivo"]))
    for i, c in enumerate(pacote.get("cartoes", [])):
        try:
            q = desenhar_cartao(c, fe, 1.0, W, H, fundo)
            p = Path(pasta) / f"cartao_{i:02d}_{c['tipo']}.png"
            cv2.imwrite(str(p), q)
            out.append(p)
        except Exception as err:
            print(f"> [materiais] cartão {c.get('tipo')}: {err}")
    return out


def legenda_combina(legenda: str, texto: str) -> int:
    """Quantas palavras fortes (anos, nomes, lugares) a legenda da foto divide com o trecho narrado."""
    pal = lambda s: {w for w in _chave(s).split() if len(w) > 3 or w.isdigit()}
    return len(pal(legenda) & pal(texto))


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.path.insert(0, str(ROOT))
    import imageio_ffmpeg
    import robots.free_engine as fe
    termo = " ".join(sys.argv[1:]) or "Rafael Câmara"
    pasta = CONTENT / "temas" / "_materiais_teste"
    pk = coletar(termo, pasta, fe, imageio_ffmpeg.get_ffmpeg_exe(), [], termo, "", 12, 2)
    for c in cartoes_png(pk, pasta, fe):
        print("cartão:", c)
    print("Pasta:", pasta)
