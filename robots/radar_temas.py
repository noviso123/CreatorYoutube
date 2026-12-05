"""Radar de Temas em Alta: YouTube + Google Trends + Reddit + X -> agentes determinísticos (sem API).

Coleta paralela e ultra-rápida (~2-3s) exclusivamente das 4 fontes que ditam o que está em alta:
  1. Google Trends (RSS oficial por país do canal)
  2. YouTube (vídeos em alta do nicho/idioma do canal)
  3. Reddit (posts quentes nos subreddits do nicho/idioma)
  4. X / Twitter (trending topics em tempo real por país)

Depois, 1 única chamada aos agentes determinísticos (robots/agentes, sem API) seleciona os 10 melhores temas aderentes ao canal.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
ROBOTS_DIR = Path(__file__).resolve().parent
CONTENT_DIR = ROOT_DIR / "content"
RADAR_JSON = CONTENT_DIR / "radar-temas.json"
# Saída da coleta (buscar_temas): arquivo próprio, para que a coleta nunca
# sobrescreva as pautas curadas por canal em radar-temas.json.
RADAR_COLETA_JSON = CONTENT_DIR / "radar-temas-coleta.json"

if str(ROBOTS_DIR) not in sys.path:
    sys.path.insert(0, str(ROBOTS_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

try:
    from robots.agentes import compat as AGENTES  # type: ignore
except ImportError:  # executado a partir de robots/
    from agentes import compat as AGENTES  # type: ignore

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
SEM_JANELA = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0

PAIS_X_SLUG = {
    "BR": "brazil",
    "US": "united-states",
    "DE": "germany",
    "AT": "austria",
    "ES": "spain",
    "MX": "mexico",
    "FR": "france",
    "IT": "italy",
    "PT": "portugal",
    "GB": "united-kingdom",
}

SUBREDDITS_POR_PERFIL = {
    "tech_pt": "technology+artificial+brdev",
    "tech_en": "technology+artificial+Futurology",
    "tech_de": "de+technology+artificial",
    "hist_de": "Geschichte+de+History",
    "hist_at": "Austria+Geschichte+de+History",
    "vlog_pt": "brasil+brdev+Conversas",
    "terapia_pt": "psicologia+relacionamentos+desabafos+brasil",
    "gta6": "GTA6+GTAVI+rockstar",
    "geral": "popular",
}


def _http_get(url: str, timeout: int = 8) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def coletar_google_trends(pais: str = "BR", limite: int = 20) -> list[str]:
    geo = (pais or "BR").strip().upper()
    xml_txt = _http_get(f"https://trends.google.com/trending/rss?geo={geo}")
    root = ET.fromstring(xml_txt)
    out = []
    for item in root.findall(".//item"):
        t = (item.findtext("title") or "").strip()
        if t and t not in out:
            out.append(t)
            if len(out) >= limite:
                break
    return out


def coletar_x_trends(pais: str = "BR", limite: int = 22) -> list[str]:
    slug = PAIS_X_SLUG.get((pais or "BR").strip().upper(), "united-states")
    html = _http_get(f"https://trends24.in/{slug}/")
    links = re.findall(r'<a[^>]+href="https://(?:twitter|x)\.com/search\?[^"]*"[^>]*>([^<]+)</a>', html)
    out = []
    for x in links:
        t = x.strip()
        if t and t not in out:
            out.append(t)
            if len(out) >= limite:
                break
    return out


def coletar_youtube_alta(consulta: str, limite: int = 20, pais: str = "BR", lang: str = "pt-BR") -> list[str]:
    q = urllib.parse.quote((consulta or "artificial intelligence technology").strip())
    gl = (pais or "BR").strip().upper()
    hl = (lang or "pt-BR").strip()
    # sp=CAMSAhAB ordena vídeos recentes/populares no YouTube no país/idioma do canal
    html = _http_get(f"https://www.youtube.com/results?search_query={q}&sp=CAMSAhAB&gl={gl}&hl={hl}")
    titulos = re.findall(r'"title":\{"runs":\[\{"text":"([^"]{14,110})"\}', html)
    out = []
    for t in titulos:
        limpo = t.replace("\\u0026", "&").replace('\\"', '"').strip()
        if limpo and limpo not in out:
            out.append(limpo)
            if len(out) >= limite:
                break
    return out


def coletar_reddit_alta(subreddits: str = "technology+artificial", limite: int = 20) -> list[str]:
    url = f"https://www.reddit.com/r/{subreddits}/.rss"
    res = subprocess.run(
        ["curl.exe", "-sL", "--max-time", "8", "-A", "python:creator-youtube-radar:v1.0 (by /u/localradar)", url],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=SEM_JANELA,
        timeout=12,
    )
    if res.returncode != 0 or not res.stdout.strip().startswith("<?xml"):
        return []
    root = ET.fromstring(res.stdout)
    ns = {"a": "http://www.w3.org/2005/Atom"}
    out = []
    for entry in root.findall("a:entry", ns):
        t = (entry.findtext("a:title", "", ns) or "").strip()
        if t and t not in out:
            out.append(t)
            if len(out) >= limite:
                break
    return out


def coletar_google_news_rss(consulta: str, limite: int = 20, pais: str = "BR", lang: str = "pt-BR") -> list[str]:
    """Fallback público oficial via Google News RSS localizado por país e idioma."""
    q = urllib.parse.quote((consulta or "artificial intelligence technology").strip())
    gl = (pais or "BR").strip().upper()
    hl = (lang or "pt-BR").strip()
    l2 = hl.split("-")[0].lower()
    ceid = f"{gl}:{l2}" if gl != "BR" else "BR:pt-419"
    xml_txt = _http_get(f"https://news.google.com/rss/search?q={q}&hl={hl}&gl={gl}&ceid={ceid}")
    root = ET.fromstring(xml_txt)
    out = []
    for item in root.findall(".//item"):
        t = (item.findtext("title") or "").strip()
        if t and t not in out:
            out.append(t)
            if len(out) >= limite:
                break
    return out


def _escolher_subreddits(ch: dict) -> str:
    nicho_l = f"{ch.get('nicho', '')} {ch.get('segmento', '')}".lower()
    lang_b = str(ch.get("idioma") or "pt-BR").split("-")[0].lower()
    pais_u = str(ch.get("pais") or ch.get("regiao") or "").strip().upper()
    if "gta" in nicho_l or "vice city" in nicho_l or "rockstar" in nicho_l:
        return SUBREDDITS_POR_PERFIL["gta6"]
    if "constela" in nicho_l or "terap" in nicho_l or "psicol" in nicho_l or "cura emocional" in nicho_l:
        return SUBREDDITS_POR_PERFIL["terapia_pt"]
    if "vlog" in nicho_l or "home office" in nicho_l:
        return SUBREDDITS_POR_PERFIL["vlog_pt"]
    if "geschichte" in nicho_l or "myster" in nicho_l:
        return SUBREDDITS_POR_PERFIL["hist_at"] if pais_u == "AT" else SUBREDDITS_POR_PERFIL["hist_de"]
    if lang_b == "de":
        return SUBREDDITS_POR_PERFIL["tech_de"]
    if lang_b == "en":
        return SUBREDDITS_POR_PERFIL["tech_en"]
    return SUBREDDITS_POR_PERFIL["tech_pt"]


def buscar_temas(canal_id: str = "", quantidade: int = 20) -> dict:
    """Coleta em paralelo de Google Trends, YouTube, Reddit e X + seleção final via agentes determinísticos (sem API)."""
    lang = os.environ.get("VIDEO_MAKER_LANG", "pt-BR").strip() or "pt-BR"
    pais = "BR"
    nicho = "Inteligência Artificial, Tecnologia & Curiosidades"
    nome_canal = "Canal Padrão"
    consulta_yt = "inteligencia artificial tecnologia"
    subreddits = "technology+artificial"

    temas_foco_txt = ""
    try:
        import canais as _CN  # type: ignore
        cid = canal_id or os.environ.get("VIDEO_MAKER_CHANNEL", "").strip() or _CN.carregar_registro().get("canal_ativo", "jhonatan-satiro")
        ch = _CN.obter_canal(cid) or {}
        if ch:
            lang = str(ch.get("idioma") or lang)
            pais = str(ch.get("pais") or ch.get("regiao") or pais).upper()
            nicho = str(ch.get("nicho") or ch.get("slogan") or nicho)
            nome_canal = str(ch.get("nome") or nome_canal)
            subreddits = _escolher_subreddits(ch)
            # Remove o próprio nome do canal das keywords para buscar o que está REALMENTE em alta no nicho
            kws = [
                k.strip() for k in str(ch.get("palavras_chave_canal") or "").split(",")
                if k.strip() and k.strip().lower() != nome_canal.lower()
            ]
            consulta_yt = " ".join(kws[:3]) if kws else nicho[:50]
            foco = [str(f).strip() for f in (ch.get("temas_foco") or []) if str(f).strip()]
            if foco:
                temas_foco_txt = "\nPilares de foco do canal:\n" + "\n".join(f"- {f}" for f in foco[:6])
    except Exception:
        pass

    def _safe(fn, *a):
        try:
            return fn(*a) or []
        except Exception:
            return []

    with ThreadPoolExecutor(max_workers=5) as pool:
        f_gt = pool.submit(_safe, coletar_google_trends, pais, 20)
        f_yt = pool.submit(_safe, coletar_youtube_alta, consulta_yt, 20, pais, lang)
        f_rd = pool.submit(_safe, coletar_reddit_alta, subreddits, 20)
        f_gn = pool.submit(_safe, coletar_google_news_rss, consulta_yt, 20, pais, lang)
        f_x = pool.submit(_safe, coletar_x_trends, pais, 22)
        gt_list, yt_list, rd_list, gn_list, x_list = f_gt.result(), f_yt.result(), f_rd.result(), f_gn.result(), f_x.result()

    bloco_fontes = (
        "[YOUTUBE EM ALTA]\n" + ("\n".join(f"- {x}" for x in yt_list) or "- (vazio)") + "\n\n"
        f"[GOOGLE TRENDS ({pais})]\n" + ("\n".join(f"- {x}" for x in gt_list) or "- (vazio)") + "\n\n"
        "[REDDIT EM ALTA]\n" + ("\n".join(f"- {x}" for x in rd_list) or "- (vazio - NUNCA use fonte 'Reddit' se vazio)") + "\n\n"
        f"[GOOGLE NEWS ({pais})]\n" + ("\n".join(f"- {x}" for x in gn_list) or "- (vazio)") + "\n\n"
        f"[X / TWITTER TRENDS ({pais})]\n" + ("\n".join(f"- {x}" for x in x_list) or "- (vazio)")
    )

    system = (
        "Você é um estrategista de pautas virais de YouTube especializado em localização por país e idioma. "
        f"Escreva TODOS os campos (tema, prefixo, gancho, angulo) 100% EXCLUSIVAMENTE no idioma {lang}, otimizado para o público do país {pais}. "
        "NUNCA misture português em saídas de canais não-portugueses. "
        "Responda EXCLUSIVAMENTE com um JSON Array válido, sem markdown."
    )
    prompt = f"""Analise os dados REAIS em alta agora nessas 5 fontes (YouTube, Google Trends, Reddit, Google News e X) e selecione os {quantidade} melhores temas de vídeo para este canal:

Canal: "{nome_canal}"
Nicho: "{nicho}"
País / Mercado-alvo: "{pais}"
Idioma ÚNICO E OBRIGATÓRIO da saída: {lang}{temas_foco_txt}

DADOS EM ALTA AGORA:
{bloco_fontes}

Regras:
- Priorize assuntos que aparecem em alta agora nessas 5 plataformas, tenham forte aderência ao nicho "{nicho}" e alto interesse no país "{pais}".
- Adapte vocabulário, curiosidade e ângulo editorial especificamente para o público de "{pais}" no idioma "{lang}" (ex.: se de-AT use alemão natural da Áustria/DACH; se de-DE alemão da Alemanha; se en-US inglês americano; se pt-BR português do Brasil).
- Descarte jogos de futebol aleatórios, política rasa ou spam fora do nicho.
- Para cada tema, devolva um objeto JSON com:
  - "tema": nome limpo e direto do assunto (3 a 7 palavras, EXCLUSIVAMENTE em {lang})
  - "prefixo": enfoque/prefixo editorial ideal para este tema específico EXCLUSIVAMENTE em {lang}
  - "gancho": pergunta ou frase de curiosidade forte em 1 linha (EXCLUSIVAMENTE em {lang})
  - "angulo": ângulo editorial curto para o vídeo (EXCLUSIVAMENTE em {lang})
  - "fonte": plataforma(s) exata(s) onde esse tema realmente apareceu acima ("YouTube", "Google Trends", "Reddit", "Google News", "X"). Quando aparecer em mais de uma fonte, combine usando " + " (ex.: "Google News + X", "YouTube + Google Trends", "Reddit + Google News"). PROIBIDO rotular notícias de [GOOGLE NEWS] como "Reddit".

Retorne APENAS o JSON Array:
[{{"tema": "...", "prefixo": "...", "gancho": "...", "angulo": "...", "fonte": "..."}}]"""

    sugestoes = AGENTES.chamar_agente_json(prompt=prompt, system=system, perfil="radar")
    # compat retorna {"temas": [...]}; aceitar também lista direta (formato antigo).
    if isinstance(sugestoes, dict):
        sugestoes = sugestoes.get("temas") or []
    if not isinstance(sugestoes, list):
        raise RuntimeError("Os agentes determinísticos não retornaram lista de temas válida.")

    itens = []
    for s in sugestoes[:quantidade]:
        if isinstance(s, dict) and s.get("tema"):
            fonte_raw = str(s.get("fonte", "Tendências")).strip() or "Tendências"
            if not rd_list and gn_list and re.search(r"\breddit\b", fonte_raw, re.I):
                partes_f = [
                    "Google News" if pt.strip().lower() == "reddit" else pt.strip()
                    for pt in re.split(r"\s*[+,/|]\s*", fonte_raw)
                    if pt.strip()
                ]
                fonte_ok = " + ".join(dict.fromkeys(partes_f)) if partes_f else "Google News"
            else:
                fonte_ok = fonte_raw
            itens.append(
                {
                    "tema": str(s.get("tema", "")).strip(),
                    "prefixo": str(s.get("prefixo", "")).strip(),
                    "gancho": str(s.get("gancho", "")).strip(),
                    "angulo": str(s.get("angulo", "")).strip(),
                    "fonte": fonte_ok,
                    "idioma": lang,
                }
            )

    pacote = {
        "atualizadoEm": dt.datetime.now().isoformat(timespec="seconds"),
        "canal": nome_canal,
        "pais": pais,
        "idioma": lang,
        "nicho": nicho,
        "contagem_fontes": {
            "youtube": len(yt_list),
            "google_trends": len(gt_list),
            "reddit": len(rd_list),
            "google_news": len(gn_list),
            "x": len(x_list),
        },
        "temas": itens,
    }
    CONTENT_DIR.mkdir(parents=True, exist_ok=True)
    RADAR_COLETA_JSON.write_text(json.dumps(pacote, ensure_ascii=False, indent=2), encoding="utf-8")
    return pacote


def main():
    ap = argparse.ArgumentParser(description="Radar de Temas (YouTube + Google Trends + Reddit + Google News + X + agentes determinísticos, sem API)")
    ap.add_argument("--canal", default="", help="ID do canal")
    ap.add_argument("--qtd", type=int, default=20, help="Quantidade de temas")
    args = ap.parse_args()
    res = buscar_temas(canal_id=args.canal, quantidade=args.qtd)
    cf = res.get("contagem_fontes", {})
    print(f"> [radar] Coleta: YouTube={cf.get('youtube',0)} | Google Trends={cf.get('google_trends',0)} | Reddit={cf.get('reddit',0)} | Google News={cf.get('google_news',0)} | X={cf.get('x',0)}")
    for i, t in enumerate(res["temas"], 1):
        print(f"  {i:02d}. [{t['fonte']}] {t['tema']} — {t['gancho']}")


if __name__ == "__main__":
    main()
