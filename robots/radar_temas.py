#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Radar de Temas em Alta (Exclusivo Google Trends Brasil)

Fonte:
  Google Trends Brasil -> RSS público oficial "Pesquisas em alta" (https://trends.google.com/trending/rss?geo=BR)

Para cada candidato: filtra temas ruins para monetização (política, tragédia, reality, jogo do dia),
confere se existe artigo na Wikipedia PT (o nosso vídeo depende disso), calcula uma nota e sugere
o comando pronto do video-maker.

Uso:
  python robots/radar_temas.py            # mostra o ranking e salva content/radar-temas.json e .md
  python robots/radar_temas.py --top 15   # quantidade de sugestões
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import math
import os
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

# Força UTF-8 na saída do console do Windows (evita erro de charmap em emojis e acentos)
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ROOT_DIR = Path(__file__).resolve().parent.parent
SAIDA_DIR = ROOT_DIR / "content"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"

# ------------------------------------------------------------------------------
# Filtros (edite à vontade: é só texto)
# ------------------------------------------------------------------------------
BLOQUEIO = [
    # política
    r"\blula\b", r"bolsonar", r"\bstf\b", r"elei[cç]", r"deputad", r"senad", r"ministr", r"governo",
    r"president[ea]", r"\bpt\b", r"\bpl\b", r"partido", r"impeachment", r"\bcpi\b", r"prefeit", r"vereador",
    # tragédia / violência / crime (limitam anúncios)
    r"\bmort[eo]s?\b", r"\bmorre", r"faleceu", r"falecimento", r"acidente", r"assassin", r"tiroteio",
    r"\bataque", r"guerra", r"v[ií]tima", r"pol[ií]cia", r"\bpres[oa]\b", r"estupr", r"sequestr", r"chacina",
    r"enchente", r"tragédia|tragedia", r"suic[ií]d",
    # reality / fofoca de TV
    r"\bbbb\b", r"big brother", r"\ba fazenda\b", r"pared[aã]o", r"eliminad",
    # Wikipedia: páginas técnicas
    r"^especial:", r"^wikip[eé]dia:", r"^ficheiro:", r"^arquivo:", r"^categoria:", r"^predefini", r"^p[aá]gina principal",
    r"^ajuda:", r"^portal:", r"^usu[aá]rio",
]
# Bloqueio pelo RESUMO da Wikipedia (1ª frase do artigo): pega o que o nome não revela
BLOQUEIO_RESUMO = [
    r"pol[ií]tic[oa]", r"presidente d[aoe]", r"deputad", r"senador", r"ministr[oa]", r"governador", r"prefeit",
    r"partido", r"secret[aá]rio", r"diplomata",
    r"sexual", r"pornogr", r"parafilia", r"zoofilia", r"fetich", r"er[oó]tic", r"prostitu", r"\bnu[ae]?s?\b",
    r"criminos", r"assassin", r"terroris", r"serial killer", r"traficante", r"condenad", r"massacre", r"genoc",
    r"suic[ií]d", r"droga", r"narc[oó]tic",
    r"\bpres[oa]\b", r"investigad", r"fraude", r"esc[aâ]ndalo", r"acusad", r"opera[cç][aã]o policial", r"lavagem de dinheiro",
    r"corrup", r"pir[aâ]mide financeira", r"golpe",
    r"\bapostas?\b", r"cassino", r"jogos de azar",      # apostas: anúncios limitados no YouTube
]
# temas genéricos demais (não viram um vídeo com gancho)
GENERICOS = {"brasil", "portugal", "paraguai", "argentina", "estadosunidos", "clima", "tempo", "previsaodotempo",
             "google", "youtube", "whatsapp", "instagram", "facebook", "netflix", "mortes", "copadomundo"}

# jogo do dia: "Flamengo x Palmeiras", "#FLAxPAL", "vs"
JOGO = re.compile(r"\b\w+\s+(x|vs\.?)\s+\w+\b|^#?\w{2,4}x\w{2,4}$", re.IGNORECASE)
# hashtags de fandom/campanha (#FreenVelvetDreamLucid, #XSeriesEP1, #StreamX...) raramente viram documentário
FANDOM = re.compile(r"(ep\d+|series|stream|vote|voting|fancam|day\d*|\d{4}tour)$", re.IGNORECASE)


def sem_acento(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def chave(s: str) -> str:
    s = sem_acento(s.lower().lstrip("#"))
    return re.sub(r"[^a-z0-9]+", "", s)


MESES_RX = r"(janeiro|fevereiro|mar[cç]o|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro)"


def bloqueado(nome: str, resumo: str = "") -> str | None:
    if chave(nome) in GENERICOS:
        return "genérico"
    try:
        ign = json.loads((SAIDA_DIR / "temas-ignorados.json").read_text(encoding="utf-8"))
        if any(chave(nome) == chave(x) for x in ign):
            return "tema ignorado pelo usuário"
    except Exception:
        pass
    n0 = nome.strip().lower()
    if re.fullmatch(r"\d{1,2}\s+de\s+" + MESES_RX + r"(\s+de\s+\d{4})?", n0) or re.fullmatch(r"\d{3,4}", n0) \
            or re.fullmatch(MESES_RX + r"(\s+de\s+\d{4})?", n0):
        return "página de data/ano (sem história)"
    if re.match(r"^(lista|listas) d", n0) or "(desambigua" in n0 or re.match(r"^(mortes|nascimentos) em", n0):
        return "lista/desambiguação"
    if re.search(r"\b(19|20)\d\d\b", nome) and re.search(r"(?i)campeonato|temporada|edi[cç][aã]o|copa|liga|torneio|elei", nome):
        return "edição/temporada anual (sem história própria)"
    if len(nome) > 45:
        return "título longo demais para vídeo"
    r = sem_acento(resumo.lower())
    for padrao in BLOQUEIO_RESUMO:
        if r and re.search(sem_acento(padrao), r):
            return "resumo:" + padrao
    n = sem_acento(nome.lower())
    for padrao in BLOQUEIO:
        if re.search(sem_acento(padrao), n):
            return padrao
    if JOGO.search(nome):
        return "jogo"
    if nome.startswith("#") and FANDOM.search(nome):
        return "fandom"
    return None


def separar_hashtag(tag: str) -> str:
    """#PorQueOsEventos -> Por Que Os Eventos"""
    t = tag.lstrip("#")
    if " " in t or t.isupper() or t.islower():
        return t
    return re.sub(r"(?<=[a-zà-ÿ0-9])(?=[A-ZÀ-Þ])", " ", t)


UA_NAVEGADOR = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/130.0 Safari/537.36")


def baixar(url: str, timeout: int = 15, navegador: bool = False) -> str:
    req = urllib.request.Request(url, headers={
        "User-Agent": UA_NAVEGADOR if navegador else UA, "Accept-Language": "pt-BR,pt;q=0.9",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="replace")


# ------------------------------------------------------------------------------
# Fontes
# ------------------------------------------------------------------------------
def fonte_x() -> dict[str, dict]:
    """X Brasil: tenta trends24 (24 listas por hora); se bloquear, usa getdaytrends como reserva."""
    try:
        return _x_trends24()
    except Exception as err:
        print(f"> [radar] x/trends24: {err} -> usando getdaytrends")
        return _x_getdaytrends()


def _x_getdaytrends() -> dict[str, dict]:
    """getdaytrends: várias tabelas (agora, 1h, 2h...); cada <tr> tem posição e <td class="main"><a>nome</a>."""
    pagina = baixar("https://getdaytrends.com/brazil/", navegador=True)
    tabelas = re.findall(r"<table[^>]*>(.*?)</table>", pagina, re.S)
    res: dict[str, dict] = {}
    for hora, tabela in enumerate(tabelas):
        nomes = [html.unescape(n).strip() for n in re.findall(r'<td class="main"><a[^>]*>(.*?)</a>', tabela, re.S)]
        for pos, nome in enumerate(nomes, 1):
            k = chave(nome)
            if not k:
                continue
            item = res.setdefault(k, {"nome": nome, "horas": 0, "melhor_pos": 99, "agora": False})
            item["horas"] += 1
            item["melhor_pos"] = min(item["melhor_pos"], pos)
            item["agora"] = item["agora"] or hora == 0
    if not res:
        raise RuntimeError("getdaytrends também não respondeu com a lista")
    return res


def _x_trends24() -> dict[str, dict]:
    """trends24: cada <ol class="trend-card__list"> é uma hora (a 1ª é a mais recente)."""
    pagina = baixar("https://trends24.in/brazil/", navegador=True)
    listas = re.findall(r'<ol class="trend-card__list"[^>]*>(.*?)</ol>', pagina, re.S)
    if not listas:
        motivo = "bloqueio anti-robô (Cloudflare)" if ("cf-chl" in pagina or "Just a moment" in pagina) else "formato da página mudou"
        raise RuntimeError(f"nenhuma lista encontrada — {motivo}")
    res: dict[str, dict] = {}
    for hora, bloco in enumerate(listas[:24]):
        nomes = [html.unescape(n).strip() for n in re.findall(r'class="trend-link"[^>]*>(.*?)</a>', bloco, re.S)]
        for pos, nome in enumerate(nomes, 1):
            k = chave(nome)
            if not k:
                continue
            item = res.setdefault(k, {"nome": nome, "horas": 0, "melhor_pos": 99, "agora": False})
            item["horas"] += 1
            item["melhor_pos"] = min(item["melhor_pos"], pos)
            if hora == 0:
                item["agora"] = True
    return res


def fonte_google() -> dict[str, dict]:
    xml = baixar("https://trends.google.com/trending/rss?geo=BR")
    res: dict[str, dict] = {}
    for item in re.findall(r"<item>(.*?)</item>", xml, re.S):
        t = re.search(r"<title>(.*?)</title>", item, re.S)
        tr = re.search(r"<ht:approx_traffic>(.*?)</ht:approx_traffic>", item, re.S)
        if not t:
            continue
        nome = html.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", t.group(1))).strip()
        trafego = int(re.sub(r"\D", "", tr.group(1)) or 0) if tr else 0
        manchetes = [html.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", n)).strip()
                     for n in re.findall(r"<ht:news_item_title>(.*?)</ht:news_item_title>", item, re.S)]
        manchete = next((m for m in manchetes if em_portugues(m)), "")
        res[chave(nome)] = {"nome": nome, "trafego": trafego, "manchete": manchete}
    return res


def fonte_wikipedia() -> dict[str, dict]:
    dados, erro = None, None
    for dias in (1, 2):                                   # o dia anterior só fica pronto algumas horas depois
        dia = dt.date.today() - dt.timedelta(days=dias)
        url = (f"https://wikimedia.org/api/rest_v1/metrics/pageviews/top/pt.wikipedia/all-access/"
               f"{dia:%Y/%m/%d}")
        try:
            dados = json.loads(baixar(url))
            break
        except Exception as err:
            erro = err
    if dados is None:
        raise erro
    res: dict[str, dict] = {}
    for a in dados["items"][0]["articles"][:200]:
        nome = a["article"].replace("_", " ")
        res[chave(nome)] = {"nome": nome, "views": int(a["views"])}
    return res


PT_PAL = {"de", "da", "do", "que", "em", "para", "com", "não", "uma", "os", "as", "no", "na", "por", "mais", "é", "e", "ao"}
EN_PAL = {"the", "of", "and", "is", "to", "in", "for", "on", "with", "are", "fans", "game", "new", "how", "why", "what"}


def em_portugues(txt: str) -> bool:
    """Manchete em inglês/espanhol não serve para narrar em PT (ex.: 'A Legend of Zelda Game Is Reborn')."""
    pal = re.findall(r"[a-zà-ÿ]+", (txt or "").lower())
    if not pal:
        return False
    return sum(p in PT_PAL for p in pal) >= sum(p in EN_PAL for p in pal) and sum(p in EN_PAL for p in pal) <= 1


def temas_publicados(dias: int = 60) -> set[str]:
    try:
        hist = json.loads((SAIDA_DIR / "historico-temas.json").read_text(encoding="utf-8"))
    except Exception:
        return set()
    limite = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=dias)
    usados = set()
    for h in hist:
        q = h.get("publicadoEm") or h.get("data") or h.get("publishAt")
        try:
            d = dt.datetime.fromisoformat(str(q).replace("Z", "+00:00"))
            d = d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)
            if d < limite:
                continue
        except Exception:
            pass
        usados.add(chave(h.get("tema", "")))
    return usados


def artigo_wikipedia(termo: str) -> dict | None:
    """Confere se existe artigo na Wikipedia PT com suporte a variações de maiúsculas e busca inteligente."""
    clean_term = termo.strip()
    t_base = re.sub(r"\s+\b(19|20)\d\d\b$", "", clean_term).strip()

    candidatos_slug = [
        clean_term.title().replace(" ", "_"),
        clean_term.replace(" ", "_"),
        clean_term.capitalize().replace(" ", "_"),
    ]
    if t_base and t_base != clean_term:
        candidatos_slug.extend([t_base.title().replace(" ", "_"), t_base.replace(" ", "_")])

    vistos = set()
    for slug in candidatos_slug:
        if slug in vistos:
            continue
        vistos.add(slug)
        url_rest = f"https://pt.wikipedia.org/api/rest_v1/page/summary/{urllib.parse.quote(slug)}"
        try:
            req = urllib.request.Request(url_rest, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=4) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
                if data.get("type") in ("standard", "disambiguation") and data.get("extract"):
                    if data.get("type") == "disambiguation":
                        continue
                    tit = data.get("title", clean_term)
                    m_qual = re.search(r"\s*\(([^)]+)\)$", tit)
                    qualificador = m_qual.group(1).strip() if m_qual else ""
                    tit_limpo = re.sub(r"\s*\([^)]*\)$", "", tit).strip()
                    ext = data["extract"].strip()
                    palavras = len(ext.split()) * 5
                    return {"titulo": tit_limpo, "qualificador": qualificador, "resumo": ext, "palavras": max(350, palavras)}
        except Exception:
            pass

    # Fallback na API de busca
    url = ("https://pt.wikipedia.org/w/api.php?action=query&list=search&srlimit=5&format=json&utf8=1&srsearch="
           + urllib.parse.quote(t_base or clean_term))
    for tentativa in range(2):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=6) as resp:
                hit = json.loads(resp.read().decode("utf-8", errors="replace")).get("query", {}).get("search", [])
                if not hit:
                    return None
                melhor_hit = None
                for h in hit:
                    h_tit = h["title"]
                    if "desambigua" in h_tit.lower() or "lista" in h_tit.lower():
                        continue
                    if chave(clean_term) in chave(h_tit) or chave(h_tit) in chave(clean_term):
                        melhor_hit = h
                        break
                if not melhor_hit:
                    melhor_hit = hit[0]
                    if "desambigua" in melhor_hit["title"].lower() or "lista" in melhor_hit["title"].lower():
                        return None
                titulo = melhor_hit["title"]
                palavras = int(melhor_hit.get("wordcount", 0))
                m_qual = re.search(r"\s*\(([^)]+)\)$", titulo)
                qualificador = m_qual.group(1).strip() if m_qual else ""
                titulo_limpo = re.sub(r"\s*\([^)]*\)$", "", titulo).strip() or titulo
                url2 = ("https://pt.wikipedia.org/w/api.php?action=query&prop=extracts&exintro=1&explaintext=1"
                        "&exsentences=3&redirects=1&format=json&titles=" + urllib.parse.quote(titulo))
                req2 = urllib.request.Request(url2, headers={"User-Agent": UA})
                with urllib.request.urlopen(req2, timeout=6) as resp2:
                    pages = json.loads(resp2.read().decode("utf-8", errors="replace"))["query"]["pages"]
                    extrato = next(iter(pages.values())).get("extract", "")
                    if not extrato:
                        return None
                    return {"titulo": titulo_limpo, "qualificador": qualificador, "resumo": extrato.strip(), "palavras": palavras}
        except urllib.error.HTTPError as he:
            if he.code == 429:
                time.sleep(1.0)
                continue
            return None
        except Exception:
            return None
    return None


def buscar_manchete_quente(termo: str) -> str:
    """Busca a manchete jornalística mais recente e relevante no Google News Brasil."""
    clean_t = re.sub(r"[^\w\s]", " ", termo).strip()
    url = f"https://news.google.com/rss/search?q={urllib.parse.quote(clean_t)}&hl=pt-BR&gl=BR&ceid=BR:pt-419"
    req = urllib.request.Request(url, headers={"User-Agent": UA_NAVEGADOR})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            xml = r.read().decode("utf-8", errors="replace")
            titles = re.findall(r"<item>.*?<title>(.*?)</title>", xml, re.S)
            for t in titles[:4]:
                t = html.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", t)).strip()
                t = re.sub(r"\s*-\s*[^-]+$", "", t).strip()  # remove nome da fonte (- G1, - UOL, etc.)
                if len(t) >= 15 and em_portugues(t):
                    if not any(re.search(p, t, re.I) for p in [r"\bmort[eo]s?\b", r"assassin", r"estupr", r"chacina", r"suic[ií]d"]):
                        return t
    except Exception:
        pass
    return ""


CATEGORIAS_TEMA = [
    ("esporte",   r"futebolista|jogador|piloto|automobilista|tenista|lutador|atleta|nadador|ginasta|treinador|clube|"
                  r"campeonato|grande prêmio|fórmula|copa|olimp"),
    ("pessoa",    r"\b(é|foi) (um|uma)\b[^.]{0,60}\b(ator|atriz|cantor|cantora|músic|rapper|escritor|empresári|"
                  r"youtuber|streamer|apresentador|influenciador|cientista|inventor|modelo|diretor|cineasta)"),
    ("ciencia",   r"espécie|planeta|estrela|galáxia|doença|vírus|molécula|elemento químico|fenômeno|teoria|tecnologia|"
                  r"inteligência artificial|software|satélite|foguete|vulcão|terremoto|furacão"),
    ("historia",  r"\bfoi (um|uma)\b|século|império|guerra|batalha|revolução|antig|histór"),
    ("empresa",   r"empresa|companhia|marca|fabricante|cervejaria|multinacional|startup|rede de|varejista|montadora"),
    ("lugar",     r"\b(é|foi) (um|uma|o|a) (cidade|município|bairro|estado|região|praia|país|ilha|montanha|rio|lago|parque|monumento|edifício|estádio|autódromo)"),
    ("entreten",  r"filme|série|novela|jogo eletrônico|videogame|álbum|canção|banda|programa de televisão|anime"),
]


def categoria_tema(resumo: str) -> str:
    r = resumo.lower()
    for cat, padrao in CATEGORIAS_TEMA:
        if re.search(padrao, r):
            return cat
    return "geral"


def pergunta_viral(titulo: str, categoria: str, resumo: str, manchete: str) -> str:
    """Pergunta-gancho viral de altíssimo impacto psicológico (estilo Edu Dark / YouTube Viral)."""
    r_low = resumo.lower()
    m_clean = re.sub(r"\s+", " ", manchete).strip() if manchete else ""
    fem = bool(re.search(r"\b(é|foi) uma\b", r_low))
    art = "a" if fem else "o"
    pro = "ela" if fem else "ele"
    passado = bool(re.search(r"\bfoi (um|uma)\b", r_low))

    # 1. Se temos manchete jornalística real em português:
    if m_clean and len(m_clean) >= 14:
        m_low = m_clean.lower()
        if any(w in m_low for w in ["vence", "ganha", "campe", "ouro", "conquist", "recorde", "bateu", "histórico"]):
            return f"Como {titulo} superou todos os limites para fazer história — e o que quase ninguém percebeu?"
        if any(w in m_low for w in ["anuncia", "lança", "revela", "confirma", "descobert", "apresenta", "novo"]):
            return f"O que {titulo} acabou de revelar para o mundo — e qual é o segredo por trás disso?"
        if any(w in m_low for w in ["crise", "polêmica", "fim", "alerta", "risco", "desafio", "troca", "deixa"]):
            return f"Qual é a verdade que ninguém está te contando sobre o que aconteceu com {titulo}?"
        if any(w in m_low for w in ["sucessor", "substitu", "contrat", "fechou", "negocia", "acerto"]):
            return f"O que está por trás da reviravolta envolvendo {titulo} — e o que quase ninguém percebeu?"
        m_curta = m_clean.rstrip(".!?:")
        if len(m_curta) <= 65:
            return f"{m_curta}: o que realmente está por trás de {titulo}?"
        return f"Por que todo mundo está comentando sobre {titulo} hoje — e qual é a verdade dessa história?"

    # 2. Ganchos categoriais magnéticos
    if passado and categoria in ("pessoa", "esporte"):
        return f"Quem foi {titulo} de verdade — e qual é o segredo que a maioria nunca descobriu?"

    modelos = {
        "esporte":  f"Como {titulo} chegou ao topo absoluto — e qual é o bastidor que poucos conhecem?",
        "pessoa":   f"Quem é {titulo} por trás dos holofotes — e por que o nome {pro} virou uma febre mundial?",
        "ciencia":  f"O que a ciência descobriu sobre {titulo} que pode mudar tudo o que você sabia?",
        "historia": f"Qual é o mistério esquecido sobre {titulo} que os livros de história nunca te contaram?",
        "empresa":  f"Como a {titulo} ergueu um império bilionário — e qual o segredo oculto desse sucesso?",
        "lugar":    f"O que {titulo} esconde de mais impressionante que quase ninguém no mundo conhece?",
        "entreten": f"Por que {titulo} se tornou esse fenômeno mundial — e o que está por trás dessa loucura?",
        "geral":    f"Por que todo mundo só fala de {titulo} hoje — e o que você realmente precisa saber?",
    }
    return modelos.get(categoria, modelos["geral"])


def sugerir_prefixo(titulo: str, resumo: str) -> str:
    r = resumo.lower()
    pessoa = (r"(ator|atriz|cantor|cantora|jogador|jogadora|futebolista|piloto|automobilista|tenista|lutador|lutadora|"
              r"escritor|escritora|inventor|inventora|cientista|físic[oa]|químic[oa]|matemátic[oa]|empresári[oa]|"
              r"youtuber|streamer|apresentador|apresentadora|músic[oa]|compositor|compositora|rapper|pintor|pintora|"
              r"filósof[oa]|influenciador|influenciadora|treinador|treinadora|atleta|nadador|nadadora|ginasta|"
              r"supermodelo|modelo fotogr[aá]fic[oa]|diretor|diretora|cineasta|astronauta|explorador|exploradora|imperador|imperatriz|rei|rainha)")
    if re.search(r"\b(é|foi) (um|uma)\b[^.]{0,60}\b" + pessoa, r):
        return "Quem é" if re.search(r"\bé (um|uma)\b", r) else "Quem foi"
    if re.search(r"\b(é|foi) (uma|um) .*\b(empresa|marca|banda|time|clube|série|filme|jogo|evento|festival)", r):
        return "A história de"
    return "O que é"



# ------------------------------------------------------------------------------
# Busca de Tendências por Nicho / Tema Específico
# ------------------------------------------------------------------------------
STOPWORDS_ENTIDADES = {
    "como", "onde", "quando", "quem", "para", "sobre", "apos", "após", "veja", "saiba", "novo", "nova", "mais",
    "brasil", "governo", "justica", "justiça", "policia", "polícia", "morte", "morto", "morre", "acidente", "preso", "presa",
    "globo", "uol", "noticias", "notícias", "cnn", "folha", "estadao", "metropoles", "g1"
}

def extrair_entidades(titulos: list[str], tema_base: str) -> list[str]:
    candidatos = []
    base_lower = tema_base.lower()
    for t in titulos:
        t_limpo = re.sub(r"\s*-\s*[^-]+$", "", t).strip()
        aspas = re.findall(r"['\"]([^'\"]+)['\"]", t_limpo)
        for a in aspas:
            if 3 <= len(a) <= 30 and a.lower() not in base_lower:
                candidatos.append(a.strip())
        caps = re.findall(r"\b[A-ZÀ-Ý][a-zà-ÿ0-9]+(?:\s+[A-ZÀ-Ý][a-zà-ÿ0-9]+)*\b", t_limpo)
        for c in caps:
            c_low = c.lower()
            if c_low not in base_lower and len(c) > 3 and c_low not in STOPWORDS_ENTIDADES:
                candidatos.append(c)
    return list(dict.fromkeys(candidatos))

def buscar_tendencias_do_nicho(tema_base: str, max_resultados: int = 12) -> tuple[list[dict], dict]:
    tema_clean = tema_base.strip()
    if not tema_clean:
        return [], {}

    candidatos = []
    # 1. Tema principal digitado
    candidatos.append({"termo": tema_clean, "tipo": "tema_principal"})

    # 2. Consultas do Google Suggest (o que o público brasileiro mais busca sobre esse tema)
    try:
        url_suggest = f"https://suggestqueries.google.com/complete/search?client=firefox&q={urllib.parse.quote(tema_clean)}&hl=pt-BR&gl=BR"
        req = urllib.request.Request(url_suggest, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=5) as r:
            data = json.loads(r.read().decode("utf-8", errors="replace"))
            sugestoes = data[1] if len(data) > 1 else []
            for s in sugestoes[:10]:
                s_str = s.strip()
                if s_str.lower() != tema_clean.lower() and len(s_str) > len(tema_clean):
                    candidatos.append({"termo": s_str, "tipo": "busca_popular"})
    except Exception:
        pass

    # 3. Notícias no Google News sobre o tema (para ganchos quentes e nomes próprios)
    manchetes_raw = []
    try:
        url_news = f"https://news.google.com/rss/search?q={urllib.parse.quote(tema_clean)}&hl=pt-BR&gl=BR&ceid=BR:pt-419"
        req = urllib.request.Request(url_news, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=5) as r:
            xml = r.read().decode("utf-8", errors="replace")
            for it in re.findall(r"<item>(.*?)</item>", xml, re.S)[:20]:
                tit_m = re.search(r"<title>(.*?)</title>", it, re.S)
                if tit_m:
                    tit_txt = html.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", tit_m.group(1))).strip()
                    tit_txt = re.sub(r"\s*-\s*[^-]+$", "", tit_txt).strip()
                    if len(tit_txt) >= 15 and em_portugues(tit_txt):
                        manchetes_raw.append(tit_txt)
    except Exception:
        pass

    for ent in extrair_entidades(manchetes_raw, tema_clean)[:10]:
        candidatos.append({"termo": ent, "tipo": "entidade_noticia"})

    resultados = []
    descartados = {}
    vistos_termos = set()
    vistos_titulos = set()
    usados = temas_publicados()

    for cand in candidatos:
        termo = cand["termo"]
        k = chave(termo)
        if k in vistos_termos:
            continue
        vistos_termos.add(k)

        art = artigo_wikipedia(termo)
        if not art:
            sub_termo = re.sub(re.escape(tema_clean), "", termo, flags=re.I).strip()
            if len(sub_termo) > 3:
                art = artigo_wikipedia(sub_termo)
        if not art:
            descartados[termo] = "sem artigo na Wikipédia em português"
            continue

        titulo = art["titulo"]
        k_tit = chave(titulo)
        if k_tit in vistos_titulos:
            continue
        if k_tit in usados and cand["tipo"] != "tema_principal":
            descartados[titulo] = "já publicado nos últimos 60 dias"
            continue
        vistos_titulos.add(k_tit)

        motivo = bloqueado(titulo, art.get("resumo", ""))
        if motivo:
            descartados[titulo] = motivo
            continue

        manchete = ""
        for m in manchetes_raw:
            if chave(titulo) in chave(m) or chave(termo) in chave(m):
                manchete = m
                break
        if not manchete:
            manchete = buscar_manchete_quente(f"{tema_clean} {titulo}")
        if not manchete:
            manchete = buscar_manchete_quente(titulo)

        if manchete:
            padroes_tragedia = [r"\bmort[eo]s?\b", r"\bmorre[mu]?\b", r"\bfalece", r"\bfalecimento\b", r"acidente fatal", r"trag[eé]dia"]
            if any(re.search(p, manchete, re.I) for p in padroes_tragedia):
                descartados[titulo] = "manchete sobre morte/tragédia recente (limitação de anúncios)"
                continue

        cat = categoria_tema(art.get("resumo", ""))
        pref = sugerir_prefixo(titulo, art.get("resumo", ""))
        perg = pergunta_viral(titulo, cat, art.get("resumo", ""), manchete)

        if cand["tipo"] == "tema_principal":
            nota = 9.5
            indicacao = f"🔥 Tema Selecionado ({tema_clean})"
        elif cand["tipo"] == "entidade_noticia":
            nota = 8.8
            indicacao = f"🚀 Em Alta no Nicho ({tema_clean})"
        else:
            nota = 8.2
            indicacao = f"📈 Busca Popular ({tema_clean})"

        if manchete:
            nota += 0.5
        if art.get("palavras", 0) >= 1200:
            nota += 0.4
        elif art.get("palavras", 0) >= 600:
            nota += 0.2

        nota_final = min(10.0, max(5.0, round(nota, 1)))
        tema_final = titulo
        if art.get("qualificador") and len(titulo.split()) == 1:
            tema_final = f"{titulo} ({art['qualificador']})"

        resultados.append({
            "categoria": cat,
            "pergunta": perg,
            "manchete": manchete,
            "resumo": art.get("resumo", "")[:240],
            "tema": tema_final,
            "qualificador": art.get("qualificador", ""),
            "nota": nota_final,
            "indicacao": indicacao,
            "fontes": ["google"],
            "google_buscas": 5000 if cand["tipo"] == "tema_principal" else 1000,
            "prefixo": pref,
            "comando": f'node index.js --term "{tema_final}" --prefix "{pref}" --lang pt --tts auto --privacy private'
        })
        if len(resultados) >= max_resultados:
            break

    resultados.sort(key=lambda x: x["nota"], reverse=True)
    return resultados, descartados

# ------------------------------------------------------------------------------
# Ranking
# ------------------------------------------------------------------------------
def main():
    try:
        if os.name == "nt":
            import ctypes
            ctypes.windll.kernel32.SetConsoleOutputCP(65001)
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=12)
    ap.add_argument("--tema", type=str, default="", help="Pesquisa o que está mais em alta dentro de um tema ou nicho específico")
    args = ap.parse_args()

    if args.tema.strip():
        tema_alvo = args.tema.strip()
        print(f"> [radar] Pesquisando o que está mais em alta sobre '{tema_alvo}' no Google Brasil...")
        sugestoes, descartados = buscar_tendencias_do_nicho(tema_alvo, max_resultados=args.top)
        agora = dt.datetime.now().strftime("%d/%m/%Y %H:%M")
        agora_iso = dt.datetime.now().astimezone().isoformat()
        print(f"\n=== TENDÊNCIAS EM ALTA NO GOOGLE — TEMA: {tema_alvo.upper()} ===\n")
        for i, s in enumerate(sugestoes, 1):
            ind = s.get("indicacao", "Google Trends")
            print("%2d. [⭐ %4.1f/10] %-26s [%s]  Indicação: %s" % (i, s["nota"], s["tema"], s["categoria"], ind))
            print("      ❓ " + s["pergunta"])
            if s["manchete"]:
                print("      📰 " + s["manchete"])
            print(f"      {s['comando']}")
        print(f"\n> [radar] {len(sugestoes)} temas em alta identificados no nicho '{tema_alvo}'.")
        SAIDA_DIR.mkdir(exist_ok=True)
        (SAIDA_DIR / "radar-temas.json").write_text(json.dumps({"tema_pesquisado": tema_alvo, "gerado_em": agora, "gerado_em_iso": agora_iso, "sugestoes": sugestoes, "descartados": descartados}, ensure_ascii=False, indent=2), encoding="utf-8")
        md = [f"# Tendências em Alta: {tema_alvo} — {agora} (Google Brasil)", "",
              "| # | Nota | Indicação | Tema | Categoria | Pergunta do vídeo | Por que está em alta |",
              "|---|---|---|---|---|---|---|"]
        md += [f"| {i} | {s['nota']}/10 | {s.get('indicacao', '-')} | {s['tema']} | {s['categoria']} | {s['pergunta']} | {s['manchete'] or '-'} |"
               for i, s in enumerate(sugestoes, 1)]
        (SAIDA_DIR / "radar-temas.md").write_text("\n".join(md) + "\n", encoding="utf-8")
        print(f"> [radar] Salvo em content/radar-temas.json e content/radar-temas.md")
        return

    fontes = {}
    # Busca EXCLUSIVAMENTE no Google Trends Brasil (Pesquisas em alta)
    for nome, fn in (("google", fonte_google),):
        try:
            fontes[nome] = fn()
            print(f"> [radar] Google Trends: {len(fontes[nome])} temas coletados")
        except Exception as err:
            fontes[nome] = {}
            print(f"> [radar] Google Trends: indisponível agora ({err})")

    candidatos: dict[str, dict] = {}
    for origem, itens in fontes.items():
        for k, v in itens.items():
            c = candidatos.setdefault(k, {"nome": v["nome"], "fontes": set()})
            c["fontes"].add(origem)
            c.update({kk: vv for kk, vv in v.items() if kk != "nome"})

    if not any(fontes.values()):
        # sem internet / todas as fontes fora: NÃO apaga o radar anterior (o app e a rotina continuam com ele)
        print("> [radar] Nenhuma fonte respondeu. Mantendo o radar anterior em content/radar-temas.json.")
        sys.exit(2)

    usados = temas_publicados()
    descartados, lista = {}, []
    for k, c in candidatos.items():
        motivo = bloqueado(c["nome"])
        if motivo:
            descartados[c["nome"]] = motivo
            continue
        # Foco Exclusivo no Google Trends Brasil (Volume Real de Buscas)
        nota = 5.0 + 3.0 * math.log10(c.get("trafego", 0) + 1)          # Google Trends: peso amplificado por volume
        c["nota"] = round(nota, 1)
        lista.append(c)
    lista.sort(key=lambda c: c["nota"], reverse=True)

    # confere artigo na Wikipedia só para os melhores (poucas consultas, educado com a API)
    sugestoes = []
    # verifica bem mais candidatos (antes só 18): a maioria cai nos filtros ou não tem artigo em PT
    for c in lista[: max(args.top * 10, 60)]:
        if len(sugestoes) >= args.top * 2:
            break
        termo = separar_hashtag(c["nome"])
        art = artigo_wikipedia(termo)
        time.sleep(0.25)
        if not art:
            descartados[c["nome"]] = "sem artigo na Wikipédia em português"
            continue
        motivo = bloqueado(art["titulo"], art.get("resumo", ""))
        if motivo:
            descartados[art["titulo"]] = motivo
            continue
        if chave(art["titulo"]) in usados or chave(termo) in usados:
            descartados[art["titulo"]] = "já publicado nos últimos 60 dias"
            continue
        if c["fontes"] == {"wiki"} and categoria_tema(art.get("resumo", "")) == "geral":
            descartados[art["titulo"]] = "só Wikipédia e sem gancho (tráfego de robô/curiosidade solta)"
            continue
        if art.get("palavras", 0) and art["palavras"] < 350:
            descartados[art["titulo"]] = "artigo curto demais"
            continue
        prefixo = sugerir_prefixo(art["titulo"], art.get("resumo", ""))
        cat = categoria_tema(art.get("resumo", ""))
        manchete = c.get("manchete", "") if em_portugues(c.get("manchete", "")) else ""
        if not manchete:
            manchete = buscar_manchete_quente(art["titulo"])

        # Filtra temas cuja manchete seja morte, falecimento ou tragédia recente (Diretriz Ad-Friendly 6162278)
        if manchete:
            padroes_tragedia = [r"\bmort[eo]s?\b", r"\bmorre[mu]?\b", r"\bfalece", r"\bfalecimento\b", r"acidente fatal", r"trag[eé]dia"]
            if any(re.search(p, manchete, re.I) for p in padroes_tragedia):
                descartados[art["titulo"]] = "manchete sobre morte/tragédia recente (limitação de anúncios)"
                continue

        # Calcula nota normalizada (0.0 a 10.0) e indicação com base nas métricas reais do Google Trends
        trafego = c.get("trafego", 0)
        if trafego >= 500000:
            base_nota = 9.5
            indicacao = f"🔥 Explosão Viral ({trafego:,}+ buscas)"
        elif trafego >= 100000:
            base_nota = 9.2
            indicacao = f"🔥 Tendência Máxima ({trafego:,}+ buscas)"
        elif trafego >= 50000:
            base_nota = 8.8
            indicacao = f"🔥 Muito Alta ({trafego:,}+ buscas)"
        elif trafego >= 10000:
            base_nota = 8.2
            indicacao = f"🚀 Alta ({trafego:,}+ buscas)"
        elif trafego >= 5000:
            base_nota = 7.8
            indicacao = f"📈 Forte ({trafego:,}+ buscas)"
        elif trafego >= 1000:
            base_nota = 7.4
            indicacao = f"📈 Em Alta ({trafego:,}+ buscas)"
        elif trafego >= 200:
            base_nota = 7.0
            indicacao = f"⭐ Emergente ({trafego:,}+ buscas)"
        else:
            base_nota = 6.5
            indicacao = "⭐ Em Alta no Google"

        if manchete:
            base_nota += 0.5
        if art.get("palavras", 0) >= 1200:
            base_nota += 0.5
        elif art.get("palavras", 0) >= 600:
            base_nota += 0.3
        if cat == "geral":
            base_nota -= 0.2

        nota_final = min(10.0, max(5.0, round(base_nota, 1)))
        tema_final = art["titulo"]
        if art.get("qualificador") and len(art["titulo"].split()) == 1:
            tema_final = f"{art['titulo']} ({art['qualificador']})"
        sugestoes.append({
            "categoria": cat,
            "pergunta": pergunta_viral(art["titulo"], cat, art.get("resumo", ""), manchete),
            "manchete": manchete,
            "resumo": art.get("resumo", "")[:240],
            "tema": tema_final,
            "qualificador": art.get("qualificador", ""),
            "nota": nota_final,
            "indicacao": indicacao,
            "fontes": ["google"],
            "x_horas": 0,
            "google_buscas": trafego,
            "wiki_leituras": 0,
            "prefixo": prefixo,
            "comando": f'node index.js --term "{tema_final}" --prefix "{prefixo}" --lang pt --tts auto --privacy private',
        })
        if len(sugestoes) >= args.top * 2:
            break
    sugestoes.sort(key=lambda x: x["nota"], reverse=True)
    sugestoes = sugestoes[: args.top]

    agora = dt.datetime.now().strftime("%d/%m/%Y %H:%M")
    agora_iso = dt.datetime.now().astimezone().isoformat()
    print(f"\n=== RADAR DE TEMAS — {agora} — GOOGLE TRENDS BRASIL (com Indicação e Nota de 0 a 10) ===\n")
    for i, s in enumerate(sugestoes, 1):
        ind = s.get("indicacao", "Google Trends")
        print("%2d. [⭐ %4.1f/10] %-26s [%s]  Indicação: %s" % (i, s["nota"], s["tema"], s["categoria"], ind))
        print("      ❓ " + s["pergunta"])
        if s["manchete"]:
            print("      📰 " + s["manchete"])
        print(f"      {s['comando']}")
    print(f"\n> [radar] {len(descartados)} temas descartados pelos filtros (política, tragédia, reality, jogos, fandom).")

    SAIDA_DIR.mkdir(exist_ok=True)
    (SAIDA_DIR / "radar-temas.json").write_text(json.dumps({"gerado_em": agora, "gerado_em_iso": agora_iso, "sugestoes": sugestoes,
                                                             "descartados": descartados}, ensure_ascii=False, indent=2),
                                                 encoding="utf-8")
    md = [f"# Radar de temas — {agora} (Google Trends Brasil)", "",
          "| # | Nota | Indicação | Tema | Categoria | Pergunta do vídeo | Por que está em alta |",
          "|---|---|---|---|---|---|---|"]
    md += [f"| {i} | {s['nota']}/10 | {s.get('indicacao', '-')} | {s['tema']} | {s['categoria']} | {s['pergunta']} | {s['manchete'] or '-'} |"
           for i, s in enumerate(sugestoes, 1)]
    (SAIDA_DIR / "radar-temas.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"> [radar] Salvo em content/radar-temas.json e content/radar-temas.md")


if __name__ == "__main__":
    main()
