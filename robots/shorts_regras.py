#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Regras dos YouTube Shorts (100% sem IA) — usado por robots/shorts_maker.py

Corrige os pontos levantados na análise dos Shorts publicados:
  1. Tema repetido ........ histórico único (lê os 2 formatos antigos) + bloqueio de 60 dias
  2. Títulos .............. específicos, tirados do fato principal, sem repetir o mesmo molde
  3. Ritmo ................ troca de foto/enquadramento a cada 2,2–3,0 s
  4. Duração .............. 25–45 s (roteiro de ~70–105 palavras, ajusta sozinho)
  5. Legendas ............. 2–3 palavras inteiras, sincronizadas com a voz, palavra-chave colorida
  6. Foto em tela cheia ... recorte vertical 9:16 centrado no rosto/assunto + Ken Burns suave
  7. Avatar ............... maior, fora da área coberta pelos botões do YouTube, boca mais aberta
  9. Imagens seguras ...... Wikimedia primeiro; agências/sites oficiais/redes sociais bloqueados

Uso direto (teste):  python robots/shorts_regras.py "Rafael Câmara"   -> mostra roteiro e título
"""
from __future__ import annotations

import asyncio
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

try:
    import numpy as np          # só a renderização precisa; o histórico/roteiro funcionam sem
except Exception:               # pragma: no cover
    np = None

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
HIST = CONTENT / "historico-temas.json"
FUSO = dt.timezone(dt.timedelta(hours=-3))
UA = "video-maker-shorts/3.0 (https://github.com/filipedeschamps/video-maker; jhonatan.satiro youtube)"
CANAL = "@jhonatan.satiro"


# ==============================================================================
# 1. HISTÓRICO ÚNICO (nunca repetir tema)
# ==============================================================================
def chave(s: str) -> str:
    s = "".join(c for c in unicodedata.normalize("NFD", str(s).lower()) if unicodedata.category(c) != "Mn")
    s = re.sub(r"\b(parte|part)\s*\d+\b", "", s)                 # "Cristiano Ronaldo Parte 2" = mesmo tema
    return re.sub(r"[^a-z0-9]+", "", s)


def carregar_historico() -> list[dict]:
    try:
        dados = json.loads(HIST.read_text(encoding="utf-8"))
        return dados if isinstance(dados, list) else []
    except Exception:
        return []


def _quando(h: dict) -> dt.datetime | None:
    """Aceita os 3 formatos que já existem no arquivo (data / publicadoEm / publishAt)."""
    for campo in ("publicadoEm", "data", "publishAt", "enviadoEm"):
        v = h.get(campo)
        if not v:
            continue
        try:
            d = dt.datetime.fromisoformat(str(v).replace("Z", "+00:00"))
            return d if d.tzinfo else d.replace(tzinfo=FUSO)
        except Exception:
            continue
    return None


def ja_publicado(tema: str, dias: int = 60, hist: list[dict] | None = None) -> dict | None:
    """Devolve o registro se o tema já foi publicado (Short OU vídeo longo) nos últimos `dias`."""
    k = chave(tema)
    if not k:
        return None
    limite = dt.datetime.now(FUSO) - dt.timedelta(days=dias)
    for h in reversed(hist if hist is not None else carregar_historico()):
        if (h.get("chave") or chave(h.get("tema", ""))) != k:
            continue
        q = _quando(h)
        if q is None or q >= limite:
            return h
    return None


def registrar_publicacao(tema: str, info: dict, tipo: str = "shorts", origem: str = "manual",
                         prefixo: str = "Quem é", titulo: str = "") -> None:
    """Grava no formato único (com os campos antigos também, para o app/limpeza continuarem lendo)."""
    hist = carregar_historico()
    vid = info.get("videoId") or info.get("id")
    if vid and any(h.get("videoId") == vid for h in hist):
        return
    agora = dt.datetime.now(FUSO).isoformat()
    hist.append({
        "tema": tema, "chave": chave(tema), "prefixo": prefixo, "tipo": tipo, "origem": origem,
        "titulo": titulo or info.get("title", ""), "videoId": vid,
        "url": info.get("url") or (f"https://youtu.be/{vid}" if vid else ""),
        "data": agora, "publicadoEm": info.get("enviadoEm") or agora,
        "publishAt": info.get("publishAt"), "status": "agendado" if info.get("publishAt") else "public",
    })
    HIST.write_text(json.dumps(hist, ensure_ascii=False, indent=2), encoding="utf-8")


def titulos_recentes(n: int = 12) -> list[str]:
    return [h.get("titulo", "") for h in carregar_historico()[-n:] if h.get("titulo")]


def tema_do_radar(hist: list[dict] | None = None) -> dict | None:
    """1º tema do radar (content/radar-temas.json, chave "tema") que ainda não foi usado."""
    try:
        dados = json.loads((CONTENT / "radar-temas.json").read_text(encoding="utf-8"))
    except Exception:
        return None
    hist = hist if hist is not None else carregar_historico()
    for s in dados.get("sugestoes", []):
        tema = (s.get("tema") or s.get("termo") or "").strip()
        if tema and not ja_publicado(tema, hist=hist):
            return {**s, "tema": tema}
    return None


# ==============================================================================
# 2. FATOS (Wikipédia) E LIMPEZA DE TEXTO
# ==============================================================================
ABREV = ["Sr.", "Sra.", "Dr.", "Dra.", "Jr.", "Prof.", "St.", "n.º", "nº.", "a.C.", "d.C.", "etc.", "Ltda.", "S.A.", "EUA."]
MESES = {"janeiro": 1, "fevereiro": 2, "março": 3, "abril": 4, "maio": 5, "junho": 6, "julho": 7,
         "agosto": 8, "setembro": 9, "outubro": 10, "novembro": 11, "dezembro": 12}


def _get_json(url: str, timeout: int = 10) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def buscar_fatos(termo: str, extract_inicial: str = "") -> dict:
    """Introdução completa da Wikipédia PT (mais frases que o /summary)."""
    titulo, texto, url = termo, "", ""
    try:
        q = urllib.parse.quote(termo)
        d = _get_json("https://pt.wikipedia.org/w/api.php?action=query&prop=extracts|info&inprop=url"
                      f"&exintro=1&explaintext=1&redirects=1&format=json&titles={q}")
        for p in d.get("query", {}).get("pages", {}).values():
            if p.get("extract"):
                titulo, texto, url = p.get("title", termo), p["extract"], p.get("fullurl", "")
                break
    except Exception:
        pass
    if len(texto) < len(extract_inicial or ""):
        texto = extract_inicial
    if not url:
        url = "https://pt.wikipedia.org/wiki/" + urllib.parse.quote(termo.replace(" ", "_"))
    return {"titulo": titulo, "texto": texto.strip(), "url": url, "frases": dividir_frases(texto)}


def dividir_frases(texto: str) -> list[str]:
    t = re.sub(r"\s+", " ", texto or "").strip()
    for i, a in enumerate(ABREV):
        t = t.replace(a, a.replace(".", f"§{i}§"))
    t = re.sub(r"\b([A-Z])\.\s", r"\1§I§ ", t)                     # iniciais: "J. K. Rowling"
    partes = re.split(r"(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÂÊÔÃÕÇ0-9\"“])", t)
    saida = []
    for p in partes:
        p = p.replace("§I§", ".")
        for i, a in enumerate(ABREV):
            p = p.replace(a.replace(".", f"§{i}§"), a)
        if len(p.split()) >= 5:
            saida.append(p.strip())
    return saida


def limpar_frase(f: str) -> str:
    f = re.sub(r"\[[^\]]{0,40}\]", "", f)                           # [1] [carece de fontes]
    f = re.sub(r"\s*\([^()]*\)", "", f)                             # (Recife, 1 de maio de 2005) / pronúncia
    f = re.sub(r"\s*\([^()]*\)", "", f)
    f = re.sub(r"^(Além disso|No entanto|Contudo|Entretanto|Assim|Dessa forma|Por isso)\s*,\s*", "", f, flags=re.I)
    f = re.sub(r"\s+([,.;:!?])", r"\1", f)
    f = re.sub(r"\s+", " ", f).strip()
    if f and f[0].islower():
        f = f[0].upper() + f[1:]
    return f


ABRE_ORACAO = r"(que|onde|quando|sendo|tendo|com|após|apos|depois|antes|e|mas|porém|enquanto|onde|no|na|em|pelo|pela|como)"


def encurtar(f: str, max_palavras: int = 24) -> str:
    """Corta só em fronteira segura de oração (", que", ", sendo", "; ", " — "). Se não houver, mantém a frase
    inteira até max+8 palavras; acima disso devolve "" (a frase é descartada em vez de sair truncada)."""
    f = f.strip()
    palavras = f.split()
    fim = lambda x: x if x.endswith((".", "!", "?")) else x.rstrip(" ,;:—") + "."
    if len(palavras) <= max_palavras:
        return fim(f)
    melhor = -1
    for m in re.finditer(r"(;\s| — |,\s(?=" + ABRE_ORACAO + r"\b))", f, flags=re.I):
        n = len(f[:m.start()].split())
        if 8 <= n <= max_palavras:
            melhor = m.start()
    if melhor > 0:
        return fim(f[:melhor])
    if len(palavras) <= max_palavras + 8:
        return fim(f)
    return ""


def sujeito_pelo_termo(frase: str, termo: str) -> str:
    """'Vinícius José Paixão de Oliveira Júnior, mais conhecido como Vini Jr., é um futebolista...'
       -> 'Vinícius Júnior é um futebolista...'"""
    m = re.search(r"\s(é|foi|são|era)\s(um|uma|o|a|os|as|considerad[oa])\b", frase[:220])
    if m and m.start() > len(termo) + 6:
        return f"{termo}{frase[m.start():]}"
    return frase


def idade_da_pessoa(texto: str) -> int | None:
    """'(Recife, 1 de maio de 2005)' -> 21. Ignora se houver data de morte."""
    m = re.search(r"\(([^()]{0,120})\)", texto or "")
    if not m:
        return None
    dentro = m.group(1)
    datas = re.findall(r"(\d{1,2})º? de (\w+) de (\d{4})", dentro)
    if len(datas) != 1 or re.search(r"[–—]|†|morreu|falec", dentro):
        return None
    d, mes, ano = datas[0]
    if mes.lower() not in MESES:
        return None
    hoje = dt.date.today()
    nasc = dt.date(int(ano), MESES[mes.lower()], min(int(d), 28))
    idade = hoje.year - nasc.year - ((hoje.month, hoje.day) < (nasc.month, nasc.day))
    return idade if 5 < idade < 110 else None


def faleceu(texto: str) -> bool:
    m = re.search(r"\(([^()]{0,160})\)", texto or "")
    return bool(m and (len(re.findall(r"\d{4}", m.group(1))) >= 2 and re.search(r"[–—-]", m.group(1))))


def eh_pessoa(texto: str) -> bool:
    primeira = (texto or "")[:400].lower()
    return bool(re.search(r"\b(é|foi) (um|uma) [^.]{0,60}(automobilista|piloto|futebolista|jogador|jogadora|ator|atriz|"
                          r"cantor|cantora|político|política|empresário|empresária|escritor|escritora|apresentador|"
                          r"apresentadora|músico|influenciador|influenciadora|atleta|tenista|lutador|treinador|"
                          r"cientista|inventor|aviador|youtuber|rapper|compositor|compositora|modelo|jornalista)", primeira)
                or re.search(r"\(\s*[A-ZÁÉ][^()]{0,60}\d{1,2}º? de \w+ de \d{4}", texto or ""))


def feminino(texto: str) -> bool:
    p = (texto or "")[:300].lower()
    return bool(re.search(r"\b(é|foi) uma\b|\bnascida\b|\b(atriz|cantora|jogadora|apresentadora|escritora|empresária|"
                          r"influenciadora|compositora|política|pilota)\b", p))


CATEGORIAS = [
    ("automobilismo", r"automobilis|fórmula|formula 1|f1\b|piloto|kart|grande prêmio|gp\b|nascar|indy", "🏎️",
     ["automobilismo", "formula 1", "f1"]),
    ("futebol", r"futebol|futebolista|clube|seleção|gol|atacante|meio-campista|zagueiro|goleiro|copa do mundo", "⚽",
     ["futebol", "esportes"]),
    ("esporte", r"tenista|lutador|ufc|basquete|vôlei|atleta|olímpic|medalha|campeonato", "🏆", ["esportes"]),
    ("games", r"jogo eletrônico|videogame|nintendo|playstation|xbox|franquia de jogos", "🎮", ["games", "videogame"]),
    ("tecnologia", r"tecnologia|software|empresa de|aplicativo|inteligência artificial|internet|computador|smartphone",
     "🤖", ["tecnologia"]),
    ("ciencia", r"espaço|nasa|planeta|galáxia|universo|buraco negro|físic|químic|biolog|espécie|vírus", "🚀",
     ["ciência", "espaço"]),
    ("natureza", r"espécie|animal|mamífero|ave\b|réptil|peixe|inseto|planta|floresta|felino|dinossauro", "🐾",
     ["natureza", "animais"]),
    ("musica", r"cantor|cantora|banda|álbum|rapper|música|compositor", "🎤", ["música"]),
    ("cinema_tv", r"ator|atriz|novela|filme|série|televisão|apresentador", "🎬", ["famosos", "tv"]),
    ("empresa", r"empresa|marca|companhia|multinacional|fabricante|startup|refrigerante", "🏢", ["negócios", "empresas"]),
    ("lugar", r"\b(cidade|município|capital|país|ilha|praia|montanha|rio|monumento)\b", "📍", ["lugares", "viagem"]),
    ("historia", r"século|império|guerra|antig|histór|fundad", "📜", ["história"]),
]


def categoria(texto: str) -> tuple[str, str, list[str]]:
    p = (texto or "")[:600].lower()
    for nome, rx, emoji, tags in CATEGORIAS:
        if re.search(rx, p):
            return nome, emoji, tags
    return "geral", "🔥", []


SUPERLATIVO = re.compile(r"\b((?:o|a|os|as) (?:primeir[oa]s?|mais jovem|mais nov[oa]|maior(?:es)?|únic[oa]s?|"
                         r"melhor(?:es)?|mais (?:velh[oa]|rápid[oa]|vendid[oa]|premiad[oa]|caro|cara|famos[oa]|"
                         r"popular|importante|bem-sucedid[oa])))\b([^,.;]{4,90})", re.I)


# verbo de ligação (+ particípio opcional) antes do superlativo: "foi eleito o melhor", "é considerado por muitos o maior"
VERBO_SUP = (r"\b(?:é|foi|tornou-se|se tornou|era|virou|será)\s+"
             r"(?:(?:eleit[oa]|considerad[oa]|apontad[oa]|reconhecid[oa]|chamad[oa])(?:\s+(?:por muitos|como|pela crítica))?\s+)?")


def pontuar_fato(f: str) -> float:
    n = len(f.split())
    s = 1.0 if 8 <= n <= 32 else 0.2
    if re.search(r"\d", f):
        s += 0.8
    if SUPERLATIVO.search(f):
        s += 1.6
    if re.search(r"recorde|campe[ãa]o|título|venceu|conquist|medalha|pódio|histór|estreou|vitória|prêmio", f, re.I):
        s += 1.0
    if re.search(r"^(ele|ela|eles|elas|isso|este|esta)\b", f, re.I):
        s -= 0.3
    if re.search(r"também conhecid|pronúncia|em inglês|ou simplesmente", f, re.I):
        s -= 1.0
    return s


COMUNS = {"antes", "depois", "atualmente", "hoje", "agora", "ele", "ela", "eles", "elas", "deixa", "comenta", "segue",
          "revelado", "revelada", "venceu", "conta", "você", "isso", "e", "em", "the", "of", "de", "da", "do"}


def destaque_de(texto: str, termo: str) -> list[str]:
    """Palavras que ficam coloridas na legenda: números, nomes próprios (fora do início de frase) e superlativos."""
    termo_k = {chave(p) for p in termo.split()}
    out, inicio = [], True
    for w in texto.split():
        limpa = re.sub(r"[^\wÀ-ÿ%-]", "", w)
        k = chave(limpa)
        if limpa and k not in COMUNS:
            if re.search(r"\d", limpa) or limpa.lower() in {"primeiro", "primeira", "maior", "único", "única", "recorde",
                                                          "campeão", "campeã", "melhor", "título", "mundial"}:
                out.append(k)
            elif not inicio and limpa[:1].isupper() and len(limpa) > 2 and k not in termo_k:
                out.append(k)
        inicio = w.endswith((".", "!", "?", ":"))
    return out


# ==============================================================================
# 3. ROTEIRO CURTO (25–45 s)
# ==============================================================================
CTAS = [
    "Você já sabia disso? Comenta aqui e segue o canal pra mais.",
    "Conta nos comentários se você conhecia essa história. E segue o canal!",
    "Segue o canal pra entender os assuntos do momento em menos de um minuto.",
    "E aí, já conhecia? Deixa o like e segue pra mais histórias assim.",
]


def nome_com_artigo(termo: str, frases: list[str]) -> str:
    """'um buraco negro', 'a Coca-Cola', 'a onça-pintada', 'Recife' — como o próprio artigo escreve."""
    padrao = r"^(Um|Uma|O|A|Os|As)\s+(" + r"\s+".join(re.escape(w) for w in termo.split()) + r")\b"
    m = re.match(padrao, (frases or [""])[0], re.I)
    if not m:
        return termo
    return f"{m.group(1).lower()} {m.group(2)}"


def de_nome(termo: str, frases: list[str]) -> str:
    """'da Coca-Cola', 'do Recife', 'de um buraco negro', 'de The Legend of Zelda'."""
    n = nome_com_artigo(termo, frases)
    art, _, resto = n.partition(" ")
    contr = {"o": "do", "a": "da", "os": "dos", "as": "das"}.get(art)
    return f"{contr} {resto}" if contr and resto else f"de {n}"


def _escolher(lista: list, semente: str):
    return lista[int(hashlib.md5(semente.encode("utf-8")).hexdigest(), 16) % len(lista)]


def roteiro_short(termo: str, fatos: dict, pergunta: str = "", manchete: str = "",
                  max_palavras: int = 165, nivel_corte: int = 0) -> list[dict]:
    """Blocos {tipo, badge, texto, destaques}. Formata roteiro vertical garantindo duração de pelo menos 60 segundos."""
    texto = fatos.get("texto", "")
    frases = [limpar_frase(f) for f in fatos.get("frases", [])]
    frases = [f for f in frases if len(f.split()) >= 6]
    pessoa, fem, morto = eh_pessoa(texto), feminino(texto), faleceu(texto)
    pron = "ela" if fem else "ele"
    idade = idade_da_pessoa(texto) if pessoa else None
    semente = chave(termo)

    # --- gancho com apresentação pessoal obrigatória do Jhonatan Satiro
    apresentacao = "Olá, eu sou o Jhonatan Satiro!"
    if pergunta:
        gancho = pergunta.strip()
        if not gancho.endswith("?"):
            gancho = gancho.rstrip(".!") + "?"
        badge0 = "EM ALTA AGORA"
    elif pessoa:
        gancho = f"{'Quem foi' if morto else 'Quem é'} {termo}, o nome que todo mundo está pesquisando?"
        badge0 = "VOCÊ SABIA?"
    else:
        nome = nome_com_artigo(termo, frases)
        cat = categoria(texto)[0]
        if cat == "lugar":
            gancho = f"Você conhece {nome} de verdade? Tem coisa aqui que pouca gente sabe."
        elif cat in ("empresa", "games", "cinema_tv", "musica"):
            gancho = f"Você conhece a história {de_nome(termo, frases)}? Ela é bem mais surpreendente do que parece."
        else:
            gancho = f"Você sabe o que é {nome} de verdade? Em poucos segundos você vai saber."
        badge0 = "VOCÊ SABIA?"
    blocos = [{"tipo": "gancho", "badge": badge0, "texto": f"{apresentacao} {gancho}"}]

    # --- definição (1ª frase) + idade
    if frases:
        defin = encurtar(sujeito_pelo_termo(frases[0], termo), 26) or encurtar(frases[0], 30) or frases[0]
        if idade and idade <= 35:
            defin = defin.rstrip(".") + f", e tem só {idade} anos."
        elif idade:
            defin = defin.rstrip(".") + f". Hoje, {pron} tem {idade} anos."
        blocos.append({"tipo": "definicao", "badge": "QUEM É" if pessoa else "O QUE É", "texto": defin})

    # --- motivo do momento (manchete do Google Trends)
    if manchete and len(manchete.split()) <= 18:
        m = manchete.strip().rstrip(".")
        blocos.append({"tipo": "agora", "badge": "POR QUE ESTÁ EM ALTA",
                       "texto": f"E o motivo de estar em alta agora: {m}."})

    # --- fatos mais fortes (na ordem do artigo)
    resto = [(pontuar_fato(f), i, f) for i, f in enumerate(frases[1:], 1)]
    resto = [r for r in resto if r[0] >= 0.8]
    melhores = sorted(sorted(resto, reverse=True)[: max(0, 6 - nivel_corte)], key=lambda r: r[1])
    cta = _escolher(CTAS, semente)
    usados = sum(len(b["texto"].split()) for b in blocos) + len(cta.split())
    conectores = ["E tem mais:", "Agora olha isso:", "E o detalhe:", "Além disso:", "Vale destacar:", ""]
    for n, (sc, _i, f) in enumerate(melhores):
        curto = encurtar(f, 26)
        if not curto or usados + len(curto.split()) > max_palavras:
            continue
        badge = "O RECORDE" if SUPERLATIVO.search(curto) else ("O NÚMERO" if re.search(r"\d", curto) else "O DETALHE")
        con = conectores[n % len(conectores)]
        blocos.append({"tipo": "fato", "badge": badge, "texto": f"{con} {curto}".strip()})
        usados += len(curto.split()) + len(con.split())
    blocos.append({"tipo": "cta", "badge": "E VOCÊ?", "texto": cta})
    for b in blocos:
        b["destaques"] = destaque_de(b["texto"], termo)
    return blocos


# ==============================================================================
# 4. TÍTULO, DESCRIÇÃO E TAGS (variados e específicos)
# ==============================================================================
def curar_hashtags_tema(termo: str, texto_contexto: str = "") -> tuple[str, str, list[str]]:
    """Gera hashtags curadas e limpas para o tema e categoria."""
    termo_limpo = re.sub(r"\s*\([^)]*\)", "", termo).strip()
    palavras = re.findall(r"[\wÀ-ÿ]+", termo_limpo)
    tag_tema = "#" + "".join(p.capitalize() for p in palavras) if palavras else "#" + re.sub(r"[^\wÀ-ÿ]", "", termo_limpo.title())

    cat_nome, _, tags_cat = categoria(texto_contexto)
    mapa_cat = {
        "automobilismo": "#F1",
        "futebol": "#Futebol",
        "esporte": "#Esportes",
        "games": "#Games",
        "tecnologia": "#Tecnologia",
        "ciencia": "#Ciência",
        "natureza": "#Natureza",
        "musica": "#Música",
        "cinema_tv": "#Cinema",
        "empresa": "#Negócios",
        "lugar": "#Curiosidades",
        "historia": "#História",
    }
    tag_nicho = mapa_cat.get(cat_nome, "#Curiosidades")
    outras_tags = [f"#{re.sub(r'[^\wÀ-ÿ]', '', t.title())}" for t in tags_cat if t]
    return tag_tema, tag_nicho, outras_tags


def formatar_titulo_com_hashtags(base: str, tag_tema: str, tag_nicho: str = "", emoji: str = "", formato: str = "shorts") -> str:
    """Monta título elegante com curadoria de hashtags respeitando rigorosamente o limite de 100 caracteres do YouTube."""
    base_limpa = re.sub(r"\s*#[A-Za-z0-9À-ÿ_]+", "", base).strip()
    if emoji and emoji not in base_limpa:
        base_limpa = f"{base_limpa} {emoji}".strip()

    if formato == "shorts":
        sufixo_max = f"{tag_tema} {tag_nicho} #Shorts" if tag_nicho else f"{tag_tema} #Shorts"
        sufixo_med = f"{tag_tema} #Shorts"

        if len(f"{base_limpa} {sufixo_max}") <= 100:
            return f"{base_limpa} {sufixo_max}"
        if len(f"{base_limpa} {sufixo_med}") <= 100:
            return f"{base_limpa} {sufixo_med}"

        disp = 100 - len(sufixo_med) - 1
        base_cortada = base_limpa[:disp].rstrip()
        return f"{base_cortada} {sufixo_med}"
    else:
        tag_doc = "#Documentário"
        sufixo_max = f"{tag_tema} {tag_nicho} {tag_doc}" if tag_nicho else f"{tag_tema} {tag_doc}"
        sufixo_med = f"{tag_tema} {tag_doc}"
        sufixo_min = f"{tag_tema}"

        if len(f"{base_limpa} {sufixo_max}") <= 100:
            return f"{base_limpa} {sufixo_max}"
        if len(f"{base_limpa} {sufixo_med}") <= 100:
            return f"{base_limpa} {sufixo_med}"
        if len(f"{base_limpa} {sufixo_min}") <= 100:
            return f"{base_limpa} {sufixo_min}"

        disp = 100 - len(sufixo_min) - 1
        base_cortada = base_limpa[:disp].rstrip()
        return f"{base_cortada} {sufixo_min}"


def _molde(titulo: str, termo: str) -> str:
    t = titulo.lower().replace(termo.lower(), "X")
    t = re.sub(r"#\w+|[^\w\sX]", " ", t)
    t = re.sub(r"\d+", "N", t)
    return " ".join(t.split()[:4])


def titulo_short(termo: str, blocos: list[dict], fatos: dict, pergunta: str = "", manchete: str = "",
                 recentes: list[str] | None = None) -> str:
    texto = fatos.get("texto", "")
    pessoa, fem, morto = eh_pessoa(texto), feminino(texto), faleceu(texto)
    art = "a" if fem else "o"
    _cat, emoji, _ = categoria(texto)
    cands: list[str] = []

    # a) fato com superlativo cujo SUJEITO é o tema -> "Rafael Câmara: o primeiro brasileiro a ..."
    #    (nunca "o irmão mais velho" nem "o Brasil é o maior produtor")
    partes = [chave(w) for w in termo.split() if len(w) > 2]
    for b in blocos:
        m = re.search(VERBO_SUP + SUPERLATIVO.pattern, b["texto"], re.I)
        if m:
            trecho_antes = re.split(r"[.:!?]\s", b["texto"][:m.start()])[-1]
            antes = [chave(w) for w in trecho_antes.split()[-7:]]
            # sujeito oculto ("Em 2024, foi eleito...") vale; outro nome próprio antes do verbo ("O Brasil é") não
            outro_nome = [w for w in trecho_antes.split()[1:] if w[:1].isupper() and chave(w) not in partes
                          and not re.match(r"^\d", w)]
            if not any(p in antes for p in partes) and not re.search(r"\b(ele|ela)\b", trecho_antes, re.I) \
                    and (outro_nome or re.match(r"^(O|A|Os|As|Um|Uma)\s", trecho_antes.strip())):
                m = None
        if b["tipo"] in ("fato", "definicao") and m:
            pal = (m.group(1) + m.group(2)).split()
            corte = re.compile(r"^(na|no|em|nas|nos|durante|desde|pela|pelo|ao|à|após|com|segundo)$", re.I)
            for j in range(3, len(pal)):                     # corta antes de complemento ("na sua temporada...")
                if j >= 6 and corte.match(pal[j]):
                    pal = pal[:j]
                    break
            pal = pal[:11]
            while pal and re.match(r"^(e|de|da|do|das|dos|em|no|na|que|com|a|o|um|uma|seu|sua)$", pal[-1], re.I):
                pal.pop()
            trecho = " ".join(pal)
            if 3 <= len(pal) <= 11:
                cands.append(f"{termo}: {trecho[0].lower() + trecho[1:]}")
    # b) pergunta viral do radar (já é específica do momento)
    if pergunta and len(pergunta) <= 80:
        cands.append(pergunta.strip())
    # c) definição -> "Quem é Rafael Câmara, o automobilista brasileiro?"
    if fatos.get("frases"):
        m = re.search(r"\b(?:é|foi) (?:um|uma|o|a) ([^,.;]{4,140})", limpar_frase(fatos["frases"][0]))
        if m:
            pal = m.group(1).split()
            for j in range(2, len(pal)):                 # "futebolista brasileiro que atua..." -> "futebolista brasileiro"
                if re.match(r"^(que|onde|cujo|cuja|em|no|na|com|pela|pelo|para|desde|e)$", pal[j], re.I):
                    pal = pal[:j]
                    break
            pal = pal[:6]
            while pal and re.match(r"^(e|de|da|do|das|dos|em|no|na|que|com|a|o)$", pal[-1], re.I):
                pal.pop()
            desc = " ".join(pal)
            if pessoa and desc:
                cands.append(f"{'Quem foi' if morto else 'Quem é'} {termo}, {art} {desc}?")
    if not pessoa:
        # fato com número: "The Legend of Zelda: a série vendeu mais de 150 milhões de cópias"
        try:
            from robots.materiais import achar_numeros
        except Exception:
            try:
                from materiais import achar_numeros
            except Exception:
                achar_numeros = lambda t: []
        for b in blocos:
            if b["tipo"] != "fato" or not achar_numeros([b["texto"]]):
                continue                                     # só número de verdade ("150 milhões de cópias")
            frase = re.sub(r"^[^:]{0,25}:\s*", "", b["texto"]).strip().rstrip(".")
            pal = frase.split()
            if 4 <= len(pal) <= 12 and not re.search(r"\b1\d{3}\b|\b20\d\d\b", frase):
                if pal[0].lower() in {"a", "o", "as", "os", "um", "uma", "ele", "ela", "hoje", "já", "pode", "foi", "é"}:
                    frase = frase[0].lower() + frase[1:]
                cands.append(f"{termo}: {frase}")
                break
        nome = nome_com_artigo(termo, fatos.get("frases") or [])
        cat = categoria(texto)[0]
        if cat == "lugar":
            cands.append(f"{termo}: o que quase ninguém sabe sobre esse lugar")
        elif cat in ("empresa", "games", "cinema_tv", "musica"):
            cands.append(f"A história {de_nome(termo, fatos.get('frases') or [])} em menos de 1 minuto")
        cands.append(f"O que é {nome}? Explicado em menos de 1 minuto")
    # d) idade
    idade = idade_da_pessoa(texto) if pessoa else None
    if idade and idade <= 30:
        cands.append(f"{termo} tem só {idade} anos e já está em todo lugar")
    # e) manchete do momento
    if manchete and len(manchete) <= 70:
        cands.append(f"{termo}: {manchete.rstrip('.')}")
    # f) genéricos (último recurso, variados)
    cands += [f"Por que todo mundo está falando de {termo}?", f"{termo} em 40 segundos: o que você precisa saber",
              f"A história de {termo} que pouca gente conhece"]

    usados = {_molde(t, termo) for t in (recentes or [])}
    proibido = re.compile(r"segredo revelado", re.I)
    tag_tema, tag_nicho, _ = curar_hashtags_tema(termo, texto)
    escolhido = next((c for c in cands if _molde(c, termo) not in usados and not proibido.search(c)
                      and len(c) <= 75), cands[0][:75])
    escolhido = escolhido[0].upper() + escolhido[1:]
    return formatar_titulo_com_hashtags(escolhido, tag_tema, tag_nicho, emoji=emoji, formato="shorts")


def descricao_short(termo: str, titulo: str, blocos: list[dict], fatos: dict, manchete: str = "",
                    creditos: list[dict] | None = None, url_longo: str = "") -> str:
    _cat, _e, tags_cat = categoria(fatos.get("texto", ""))
    corpo = " ".join(b["texto"] for b in blocos if b["tipo"] in ("definicao", "fato"))
    linhas = []
    if url_longo:
        linhas += [f"🎬 Documentário completo: {url_longo}", ""]
    linhas += [titulo.replace("#Shorts", "").strip(), "", corpo]
    if manchete:
        linhas += ["", f"📰 Em alta: {manchete}"]
    linhas += ["", f"📚 Fonte: Wikipédia (CC BY-SA 4.0) — {fatos.get('url', '')}"]
    if creditos:
        linhas.append("📷 Imagens:")
        for c in creditos[:12]:
            linhas.append(f"- {c.get('author', 'Wikimedia Commons')} — {c.get('license', 'CC')} ({c.get('source', 'Wikimedia Commons')})")
    # Hashtags de alta retenção e viralidade no YouTube Shorts (SEO Padrão + Cirúrgico do Tema)
    termo_limpo = re.sub(r"\s*\([^)]*\)", "", termo).strip()
    tag_puro = "#" + re.sub(r"[^\wÀ-ÿ]", "", termo_limpo.title())
    tag_termo = "#" + re.sub(r"[^\wÀ-ÿ]", "", termo.title())
    hashtags = ["#Shorts", tag_puro, "#ShortsBrasil", tag_termo, "#VocêSabia", "#Curiosidades", "#FatosCuriosos"]
    for t in tags_cat:
        hashtags.append("#" + re.sub(r"[^\wÀ-ÿ]", "", t.title()))
    hashtags.append("#JhonatanSatiro")
    linhas += ["", f"👉 Inscreva-se no canal {CANAL} para entender os assuntos do momento em menos de 1 minuto.",
               "", " ".join(dict.fromkeys(hashtags))]
    return "\n".join(linhas)[:4900]


def tags_short(termo: str, fatos: dict) -> list[str]:
    _cat, _e, tags_cat = categoria(fatos.get("texto", ""))
    sem_acento = "".join(c for c in unicodedata.normalize("NFD", termo) if unicodedata.category(c) != "Mn")
    pessoa = eh_pessoa(fatos.get("texto", ""))
    tags = [
        termo,
        sem_acento,
        f"quem é {termo}" if pessoa else f"o que é {termo}",
        f"história de {termo}",
        f"curiosidades sobre {termo}",
        f"fatos sobre {termo}",
        f"{termo} resumo",
        f"{termo} shorts",
        f"você sabia {termo}",
        *tags_cat,
        "curiosidades",
        "shorts",
        "shorts brasil",
        "você sabia",
        "fatos curiosos",
        "fatos desconhecidos",
        "assunto do momento",
        "em alta",
        "jhonatan satiro",
        "canal jhonatan satiro",
        "educação",
    ]
    if pessoa and len(termo.split()) > 1:
        tags.append(termo.split()[-1])
        tags.append(f"biografia de {termo}")
    vistos, saida, total = set(), [], 0
    for t in tags:
        k = t.lower()
        if k in vistos or total + len(t) > 460:
            continue
        vistos.add(k)
        saida.append(t)
        total += len(t) + 1
    return saida


# ==============================================================================
# 5. IMAGENS SEGURAS (sem foto de agência / site oficial / rede social)
# ==============================================================================
FONTES_BLOQUEADAS = [
    # bancos e agências
    "gettyimages", "getty", "istockphoto", "shutterstock", "alamy", "dreamstime", "depositphotos", "123rf",
    "agefotostock", "imago-images", "imago", "sportsfile", "afp.com", "afpforum", "reuters", "apnews", "ap.org",
    "apimages", "epa.eu", "efe.com", "pa-images", "panoramic", "zumapress", "icon-sport", "lapresse", "ansa",
    "fotoarena", "agif", "estadaoconteudo", "folhapress", "agenciabrasil",
    # clubes, ligas, federações e equipes (fotos oficiais com direitos)
    "conmebol", "uefa", "fifa", "cbf.com", "realmadrid", "fcbarcelona", "manutd", "chelseafc", "psg.fr",
    "flamengo.com", "palmeiras.com", "corinthians", "saopaulofc", "santosfc", "nba.com", "nfl.com", "ufc.com",
    "formula1.com", "fia.com", "f1.com", "redbull", "ferrari.com", "mercedesamgf1", "mclaren", "motorsport",
    "autosport", "olympics.com",
    # veículos de mídia
    "globo.com", "glbimg", "uol.com", "terra.com", "estadao", "folha", "r7.com", "band.uol", "sbt.com", "cnn",
    "bbc.", "nytimes", "theguardian", "guim.co.uk", "marca.com", "as.com", "mundodeportivo", "sport.es", "goal.com",
    "espn", "skysports", "eurosport", "lance.com", "gazetaesportiva", "dazn", "tntsports", "ge.globo",
    # redes sociais e agregadores
    "instagram", "cdninstagram", "fbcdn", "facebook", "twimg", "x.com", "twitter", "tiktok", "pinimg", "pinterest",
    "ytimg", "youtube", "wallpaper", "wallpapers", "alphacoders", "pngtree", "freepik", "vecteezy", "redd.it",
]


def fonte_bloqueada(*urls: str) -> bool:
    alvo = " ".join(u.lower() for u in urls if u)
    return any(b in alvo for b in FONTES_BLOQUEADAS)


def _ddgs_licenciadas(consulta: str, maximo: int = 12) -> list[dict]:
    """Só imagens com licença de reuso (filtro do buscador) e fora da lista de bloqueio."""
    try:
        from ddgs import DDGS
    except Exception:
        try:
            from duckduckgo_search import DDGS  # type: ignore
        except Exception:
            return []
    saida = []
    for licenca in ("ShareCommercially", "Share"):
        try:
            with DDGS() as d:
                res = list(d.images(consulta, safesearch="moderate", license_image=licenca, max_results=maximo * 2))
        except TypeError:
            continue
        except Exception:
            continue
        for r in res:
            img, pag = r.get("image", ""), r.get("url", "")
            if not img.startswith("http") or img.lower().split("?")[0].endswith((".svg", ".gif")):
                continue
            if fonte_bloqueada(img, pag, r.get("source", "")):
                continue
            dom = urllib.parse.urlparse(pag or img).netloc.replace("www.", "")
            saida.append({"url": img, "license": "licença de reuso", "author": dom or "web", "source": pag or img})
        if len(saida) >= maximo:
            break
    return saida[:maximo]


def baixar_imagens_seguras(termo: str, pasta: Path, total: int, fe, ancora: str = "") -> tuple[list[Path], list[dict]]:
    """Wikimedia (categoria -> busca) e depois buscador com filtro de licença. Remove duplicadas (dHash)."""
    from PIL import Image
    pasta.mkdir(parents=True, exist_ok=True)
    fotos, creditos, vistos, hashes = [], [], set(), set()

    def tentar(item: dict) -> bool:
        u = item.get("url", "")
        if not u or u in vistos or fonte_bloqueada(u, item.get("source", "")):
            return False
        vistos.add(u)
        try:
            if fe.is_homonym_blacklisted(u, item.get("title", "") or item.get("source", ""), topic_term=termo):
                return False
        except Exception:
            pass
        destino = pasta / f"short_img_{len(fotos):02d}.png"
        try:
            fe.download_and_validate_image(u, str(destino), topic_term=termo)
            with Image.open(destino) as im:
                if im.width < 400 or im.height < 400 or im.width / im.height > 2.6:
                    rejeitar = True
                else:
                    h = fe.compute_dhash_64(im)
                    if fe.is_duplicate_hash(h, hashes, max_hamming=10):
                        rejeitar = True
                    else:
                        hashes.add(h)
                        rejeitar = False
            if rejeitar:
                try:
                    destino.unlink(missing_ok=True)
                except Exception:
                    pass
                return False
        except Exception:
            try:
                destino.unlink(missing_ok=True)
            except Exception:
                pass
            return False
        fotos.append(destino)
        creditos.append({k: item.get(k, "") for k in ("author", "license", "source")})
        return True

    etapas = []
    # 1. Categoria oficial na Wikimedia Commons
    etapas.append(lambda: fe.search_wikimedia_category_images(termo, max_results=30))
    # 2. Busca na Wikimedia e DDGS com âncora contextual prioritária
    if ancora and ancora.lower() not in termo.lower():
        etapas.append(lambda: fe.search_wikimedia_licensed(f"{termo} {ancora}".strip(), max_results=15, topic_term=termo))
        etapas.append(lambda: _ddgs_licenciadas(f'"{termo}" {ancora}'.strip(), 14))
        etapas.append(lambda: _ddgs_licenciadas(f"{termo} {ancora}".strip(), 12))
    # 3. Busca direta só se não for palavra única ambígua OU se não houver âncora
    etapas.append(lambda: fe.search_wikimedia_licensed(termo, max_results=10, topic_term=termo))
    if len(termo.split()) > 1 or not ancora:
        etapas.append(lambda: _ddgs_licenciadas(termo, 10))
    for etapa in etapas:
        if len(fotos) >= total:
            break
        try:
            itens = etapa() or []
        except Exception as err:
            print(f"> [shorts] aviso na busca de imagens: {err}")
            itens = []
        for it in itens:
            if len(fotos) >= total:
                break
            tentar(it)
    print(f"> [shorts] {len(fotos)} imagens seguras (Wikimedia/licença livre); fontes de agência bloqueadas.")
    return fotos, creditos


# ==============================================================================
# 6. VOZ COM TEMPO DE CADA PALAVRA
# ==============================================================================
async def _tts(texto: str, mp3: Path, voz: str, rate: str) -> list[dict]:
    import edge_tts
    try:
        com = edge_tts.Communicate(texto, voz, rate=rate, boundary="WordBoundary")
    except TypeError:
        com = edge_tts.Communicate(texto, voz, rate=rate)
    marcas = []
    with open(mp3, "wb") as f:
        async for ch in com.stream():
            if ch.get("type") == "audio":
                f.write(ch["data"])
            elif ch.get("type") == "WordBoundary":
                marcas.append({"text": ch.get("text", ""), "start": ch.get("offset", 0) / 1e7,
                               "duration": ch.get("duration", 0) / 1e7})
    return marcas


def duracao_audio(ffmpeg: str, arq: Path) -> float:
    p = subprocess.run([ffmpeg, "-i", str(arq), "-f", "null", "-"], capture_output=True, text=True)
    m = re.findall(r"time=(\d+):(\d+):(\d+\.\d+)", p.stderr) or re.findall(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", p.stderr)
    if not m:
        return 0.0
    h, mi, s = m[-1]
    return int(h) * 3600 + int(mi) * 60 + float(s)


def gerar_voz(texto: str, mp3: Path, ffmpeg: str, fe, voz: str = "pt-BR-AntonioNeural",
              rate: str = "+15%") -> tuple[float, list[dict]]:
    marcas = asyncio.run(_tts(texto, mp3, voz, rate))
    dur = duracao_audio(ffmpeg, mp3)
    tempos = fe.build_word_timings(texto, dur, marcas)
    return dur, tempos


# ==============================================================================
# 7. LEGENDAS (2–3 palavras inteiras, nunca cortando "DA FIA DE")
# ==============================================================================
LIGA = {"de", "da", "do", "das", "dos", "e", "a", "o", "as", "os", "em", "no", "na", "nos", "nas", "um", "uma",
        "com", "por", "para", "pra", "que", "se", "ao", "à", "seu", "sua", "só", "não"}


def montar_legendas(tempos: list[dict], blocos: list[dict]) -> list[dict]:
    """Agrupa palavras em blocos de 2–3, quebrando em pontuação, e marca as palavras de destaque."""
    destaques = set()
    for b in blocos:
        destaques.update(b.get("destaques", []))
    grupos, atual = [], []

    def fechar():
        if atual:
            grupos.append({"palavras": list(atual), "start": atual[0]["start"], "end": atual[-1]["end"]})
            atual.clear()

    for i, t in enumerate(tempos):
        w = t["word"]
        limpo = re.sub(r"[^\wÀ-ÿ%-]", "", w)
        atual.append({"txt": w.strip("\"“”()"), "start": t["start"], "end": t["end"],
                      "dest": chave(limpo) in destaques, "liga": limpo.lower() in LIGA})
        chars = sum(len(p["txt"]) for p in atual)
        if w.endswith((".", "!", "?", ",", ";", ":")):
            fechar()
        elif len(atual) >= 3 or chars > 21:
            if atual[-1]["liga"] and len(atual) > 1:      # "DA", "DE"... nunca no fim: vai para o próximo grupo
                soltas = []
                while len(atual) > 1 and atual[-1]["liga"]:
                    soltas.insert(0, atual.pop())
                if all(p["liga"] for p in atual):          # sobraria só "E"/"DE": fecha o grupo inteiro
                    atual.extend(soltas)
                    soltas = []
                fechar()
                atual.extend(soltas)
            else:
                fechar()
    fechar()
    # palavra sozinha ("HOJE?", "ANOS.") junta ao grupo anterior quando cabe
    finais = []
    for g in grupos:
        if finais and len(g["palavras"]) == 1 and len(finais[-1]["palavras"]) <= 3 \
                and not finais[-1]["palavras"][-1]["txt"].endswith((".", "!", "?", ",", ";", ":")) \
                and sum(len(p["txt"]) for p in finais[-1]["palavras"] + g["palavras"]) <= 24:
            finais[-1]["palavras"] += g["palavras"]
            finais[-1]["end"] = g["end"]
        else:
            finais.append(g)
    for i, g in enumerate(finais):                                   # cada grupo fica até o próximo começar
        g["fim_tela"] = finais[i + 1]["start"] if i + 1 < len(finais) else g["end"] + 0.6
    return finais


def tempos_dos_blocos(tempos: list[dict], blocos: list[dict]) -> list[float]:
    """Segundo em que cada bloco começa (para trocar o selo do topo)."""
    inicios, idx = [], 0
    for b in blocos:
        inicios.append(tempos[idx]["start"] if idx < len(tempos) else (tempos[-1]["end"] if tempos else 0))
        idx += len(b["texto"].split())
    return inicios


# ==============================================================================
# 8. RENDERIZAÇÃO VERTICAL 1080x1920
# ==============================================================================
W, H, FPS = 1080, 1920, 30
OURO, CIANO, BRANCO, AMARELO = (255, 196, 0), (0, 229, 255), (255, 255, 255), (255, 221, 0)
AV_TAM = 400                     # diâmetro do avatar (antes 460 com o rosto pequeno; agora rosto recortado)
AV_CX, AV_CY = W // 2, 1395      # fora da faixa de título/canal do YouTube (y > 1600) e dos botões (x > 940)
LEG_Y = 1000                     # centro da legenda (2 linhas não encostam no avatar)
AV_RECORTE = (170, 120, 560)     # x, y, lado do recorte do rosto na foto 900x900 (boca em 452,466)


def _foco(img_bgr) -> tuple[float, float]:
    """Centro de interesse: rosto (se o OpenCV tiver o detector) senão região com mais detalhe (terço superior)."""
    import cv2
    h, w = img_bgr.shape[:2]
    cinza = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    try:
        xml = os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml")
        if os.path.exists(xml):
            det = cv2.CascadeClassifier(xml)
            esc = 640 / max(w, h)
            peq = cv2.resize(cinza, (int(w * esc), int(h * esc)))
            rostos = det.detectMultiScale(peq, 1.1, 5, minSize=(28, 28))
            if len(rostos):
                x, y, rw, rh = max(rostos, key=lambda r: r[2] * r[3])
                return (x + rw / 2) / esc / w, (y + rh / 2) / esc / h
    except Exception:
        pass
    bordas = cv2.Canny(cv2.resize(cinza, (160, int(160 * h / w)) if w >= h else (int(160 * w / h), 160)), 60, 160)
    ys, xs = np.nonzero(bordas)
    if len(xs) < 30:
        return 0.5, 0.42
    bh, bw = bordas.shape
    fx = float(np.median(xs)) / bw
    fy = float(np.percentile(ys, 40)) / bh
    return min(0.8, max(0.2, fx)), min(0.65, max(0.25, fy))


def _planejar_cenas(n_fotos: int, duracao: float) -> list[dict]:
    """Uma cena a cada 3,2–4,0 s para ritmo orgânico e natural (sem cortes frenéticos)."""
    padrao = [3.6, 3.2, 4.0, 3.4, 3.8, 3.5]
    movs = ["zoom_in", "pan_dir", "zoom_out", "pan_esq", "sobe", "zoom_in_suave"]
    cenas, t, k = [], 0.0, 0
    while t < duracao - 0.05:
        d = min(padrao[k % len(padrao)], duracao - t)
        if duracao - (t + d) < 1.4:                 # não deixa sobrar cena curtinha no final
            d = duracao - t
        foto = k % max(1, n_fotos)
        volta = k // max(1, n_fotos)
        cenas.append({"ini": t, "fim": t + d, "foto": foto, "mov": movs[(k + volta) % len(movs)],
                      "aperto": 1.0 + 0.08 * (volta % 3)})   # 2ª passada = enquadramento sutilmente ajustado
        t += d
        k += 1
    return cenas


def _retangulo(img_w, img_h, foco, aperto, mov, p):
    """Retângulo 9:16 (float) na foto com movimento suave e natural (Ken Burns suave)."""
    asp = W / H
    if img_w / img_h > asp:
        rh = img_h
        rw = rh * asp
    else:
        rw = img_w
        rh = rw / asp
    e = p * p * (3 - 2 * p)                        # ease in-out
    zoom = {"zoom_in": 1.0 + 0.045 * e, "zoom_out": 1.045 - 0.045 * e, "zoom_in_suave": 1.02 + 0.04 * e}.get(mov, 1.03)
    zoom *= aperto
    cw, ch = rw / zoom, rh / zoom
    fx, fy = foco[0] * img_w, foco[1] * img_h
    dx = dy = 0.0
    folga_x, folga_y = (img_w - cw) / 2, (img_h - ch) / 2
    if mov == "pan_dir":
        dx = (-0.5 + e) * min(folga_x, cw * 0.05) * 2
    elif mov == "pan_esq":
        dx = (0.5 - e) * min(folga_x, cw * 0.05) * 2
    elif mov == "sobe":
        dy = (0.5 - e) * min(folga_y, ch * 0.035) * 2
    x = min(max(0.0, fx - cw / 2 + dx), img_w - cw)
    y = min(max(0.0, fy - ch * 0.42 + dy), img_h - ch)
    return x, y, cw, ch


def _fonte(fe, tam):
    return fe.get_font(tam, bold=True)


def _texto_borda(draw, xy, txt, fonte, cor, borda=7):
    draw.text(xy, txt, font=fonte, fill=cor, stroke_width=borda, stroke_fill=(0, 0, 0))


def _imagem_legenda(fe, grupo, ativa, cache):
    from PIL import Image, ImageDraw
    chave_c = (id(grupo), ativa)
    if chave_c in cache:
        return cache[chave_c]
    palavras = [p["txt"].upper().rstrip(",;:") for p in grupo["palavras"]]
    tam = 92
    # Largura base fixa por palavra: evita qualquer deslocamento/tremor lateral das legendas
    while True:
        f_norm = _fonte(fe, tam)
        f_at = _fonte(fe, int(tam * 1.05))
        esp = f_norm.getbbox(" ")[2]
        larg_base = [f_norm.getbbox(w)[2] for w in palavras]
        total = sum(larg_base) + esp * (len(palavras) - 1)
        if total <= 960 or tam <= 76:
            break
        tam -= 4
    linhas = [list(range(len(palavras)))]
    if total > 960:                                  # ainda grande: 2 linhas
        meio = (len(palavras) + 1) // 2
        linhas = [list(range(meio)), list(range(meio, len(palavras)))]
    alt_linha = int(tam * 1.20)
    img = Image.new("RGBA", (W, alt_linha * len(linhas) + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for li, idxs in enumerate(linhas):
        tl = sum(larg_base[i] for i in idxs) + esp * (len(idxs) - 1)
        x_slot = (W - tl) // 2
        for i in idxs:
            p = grupo["palavras"][i]
            w_txt = palavras[i]
            w_larg = larg_base[i]
            cor = AMARELO if i == ativa else (CIANO if p["dest"] else BRANCO)
            fonte = f_at if i == ativa else f_norm
            cx = x_slot + w_larg // 2
            w_real = fonte.getbbox(w_txt)[2]
            pos_x = cx - w_real // 2
            pos_y = 20 + li * alt_linha
            _texto_borda(d, (pos_x, pos_y), w_txt, fonte, cor, borda=max(5, tam // 12))
            x_slot += w_larg + esp
    cache[chave_c] = img
    return img


def _selo(fe, texto, cache):
    from PIL import Image, ImageDraw
    if texto in cache:
        return cache[texto]
    f = _fonte(fe, 40)
    bb = f.getbbox(texto)
    w, h = bb[2] + 56, bb[3] + 30
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=h // 2, fill=(12, 14, 20, 225), outline=OURO, width=3)
    d.text((28, 12), texto, font=f, fill=OURO)
    cache[texto] = img
    return img


def _titulo_gancho(fe, termo):
    from PIL import Image, ImageDraw
    txt = termo.upper()
    tam = 104
    f = _fonte(fe, tam)
    while f.getbbox(txt)[2] > 980 and tam > 60:
        tam -= 6
        f = _fonte(fe, tam)
    img = Image.new("RGBA", (W, tam + 60), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    _texto_borda(d, ((W - f.getbbox(txt)[2]) // 2, 20), txt, f, OURO, borda=8)
    return img


def _avatar_quadros(caminho: Path):
    import cv2
    cap = cv2.VideoCapture(str(caminho))
    quadros = []
    x0, y0, lado = AV_RECORTE
    while True:
        ok, q = cap.read()
        if not ok:
            break
        h, w = q.shape[:2]
        esc = w / 900.0
        xa, ya, la = int(x0 * esc), int(y0 * esc), int(lado * esc)
        rec = q[ya:ya + la, xa:xa + la]
        quadros.append(cv2.resize(rec, (AV_TAM, AV_TAM), interpolation=cv2.INTER_AREA))
    cap.release()
    return quadros


def _envelope(ffmpeg, mp3: Path, n: int) -> np.ndarray:
    raw = subprocess.run([ffmpeg, "-loglevel", "error", "-i", str(mp3), "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                         capture_output=True).stdout
    a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    hop = 16000 // FPS
    env = np.array([np.sqrt(np.mean(a[i:i + hop] ** 2)) if i < len(a) else 0 for i in range(0, n * hop, hop)])
    env = env / (np.percentile(env, 95) + 1e-6)
    return np.clip(np.convolve(env, np.ones(4) / 4, mode="same"), 0, 1)


def _planejar_cenas_v2(duracao: float, inicios: list[float], blocos: list[dict], fotos: list[dict],
                       n_clipes: int, cartoes: list[dict], quizzes: list[dict] | None = None) -> list[dict]:
    """Cenas de 2,2–3,0 s misturando FOTO (casada pela legenda com o que está sendo narrado), CLIPE de vídeo
    (1 a cada ~4 cenas) e CARTÃO original (ficha no 'quem é', número quando o número é falado, mapa, linha do tempo)."""
    try:
        from robots.materiais import legenda_combina
    except Exception:
        try:
            from materiais import legenda_combina
        except Exception:
            legenda_combina = lambda a, b: 0
    base = _planejar_cenas(max(1, len(fotos)), duracao)
    usados_cart, usados_clip, uso_foto = set(), 0, [0] * max(1, len(fotos))
    ultima_foto = -1
    bloco_de = lambda t: max([i for i, ini in enumerate(inicios) if t >= ini - 0.05] or [0])
    primeira_do_bloco = set()
    for k, c in enumerate(base):
        b = bloco_de(c["ini"])
        if b not in primeira_do_bloco:
            primeira_do_bloco.add(b)
            c["inicio_bloco"] = True
    for k, c in enumerate(base):
        b = bloco_de(c["ini"] + 0.3)
        bl = blocos[b] if b < len(blocos) else {"tipo": "", "texto": ""}
        escolhido = None
        if k > 0:                                         # cartões: no momento em que o assunto é falado
            for i, ct in enumerate(cartoes):
                if i in usados_cart:
                    continue
                if ct["tipo"] == "ficha" and bl["tipo"] == "definicao":
                    escolhido = i
                elif ct["tipo"] == "numero" and ct["valor"] in bl["texto"] and not c.get("inicio_bloco"):
                    escolhido = i
                elif ct["tipo"] == "mapa" and bl["tipo"] == "definicao" and not c.get("inicio_bloco"):
                    escolhido = i
                elif ct["tipo"] == "linha" and bl["tipo"] == "fato" and k >= len(base) // 2:
                    escolhido = i
                if escolhido is not None:
                    break
        if escolhido is not None:
            usados_cart.add(escolhido)
            c.update(kind="cartao", cartao=cartoes[escolhido])
            continue
        if n_clipes and k > 1 and k % 3 == 2 and usados_clip < n_clipes and bl["tipo"] != "cta":
            c.update(kind="clipe", clipe=usados_clip)
            usados_clip += 1
            continue
        # foto: a que mais combina com o trecho narrado, menos usada, nunca a mesma da cena anterior
        melhor, nota_m = 0, -1e9
        for i, fo in enumerate(fotos or [{}]):
            if i == ultima_foto and len(fotos) > 1:
                continue
            nota = 3 * legenda_combina(fo.get("legenda", ""), bl["texto"]) - 2.5 * uso_foto[i] - 0.01 * i
            if k == 0 and fo.get("origem") in ("artigo", "wikidata"):
                nota += 2                                  # abre com a foto principal do tema
            if nota > nota_m:
                melhor, nota_m = i, nota
        c.update(kind="foto", foto=melhor, aperto=1.0 + 0.18 * (uso_foto[melhor] % 3))
        uso_foto[melhor] += 1
        ultima_foto = melhor
    # QUIZ: na cena logo ANTES do bloco que fala o número (o espectador tenta adivinhar e espera a resposta)
    for q in quizzes or []:
        bq = next((i for i, b in enumerate(blocos) if q["valor"] in b["texto"] and i >= 1), None)
        if bq is None:
            continue
        alvo = [k for k, c in enumerate(base) if k >= 1 and c["fim"] <= inicios[bq] + 0.4 and c["kind"] != "cartao"]
        if alvo:
            base[alvo[-1]].update(kind="quiz", quiz=q)
            break
    return base


def renderizar_short(fe, ffmpeg: str, pasta: Path, termo: str, blocos: list[dict], legendas: list[dict],
                     inicios_blocos: list[float], fotos: list[Path], avatar_mp4: Path, voz_mp3: Path,
                     duracao: float, saida: Path, trilha: Path | None = None, midias: dict | None = None) -> Path:
    """midias (opcional, de robots/materiais.py): {"fotos": [{arquivo, legenda, origem}], "clipes": [{arquivo}],
    "cartoes": [spec]}. Sem midias, usa só a lista `fotos` (comportamento anterior)."""
    import cv2
    from PIL import Image, ImageDraw

    midias = midias or {}
    lista_fotos = [m for m in midias.get("fotos", []) if Path(m["arquivo"]).exists()] + \
        [{"arquivo": p, "legenda": "", "origem": "busca"} for p in fotos]
    clipes = [m["arquivo"] for m in midias.get("clipes", []) if Path(m["arquivo"]).exists()]
    cartoes = midias.get("cartoes", [])

    # --- fotos preparadas (BGR) + foco
    imgs = []
    for m in lista_fotos:
        im = cv2.imread(str(m["arquivo"]))
        if im is None:
            continue
        lim = 2200
        if max(im.shape[:2]) > lim:
            e = lim / max(im.shape[:2])
            im = cv2.resize(im, (int(im.shape[1] * e), int(im.shape[0] * e)), interpolation=cv2.INTER_AREA)
        imgs.append({"img": im, "foco": _foco(im), "legenda": m.get("legenda", ""), "origem": m.get("origem", "")})
    if not imgs:
        fundo = np.zeros((H, W, 3), np.uint8)
        fundo[:] = (40, 25, 20)
        imgs = [{"img": fundo, "foco": (0.5, 0.5), "legenda": "", "origem": ""}]
    try:
        from robots import engajamento as EG
    except ImportError:
        import engajamento as EG
    quizzes = []
    for ct in cartoes:
        if ct.get("tipo") == "numero":
            q = EG.montar_quiz(ct, termo + ct["valor"])
            if q:
                quizzes.append(q)
    cenas = _planejar_cenas_v2(duracao, inicios_blocos, blocos, imgs, len(clipes), cartoes, quizzes)
    tipos = [c["kind"] for c in cenas]
    print(f"> [shorts] {len(cenas)} cenas para {duracao:.1f}s ({duracao / max(1, len(cenas)):.1f}s por cena): "
          f"{tipos.count('foto')} fotos, {tipos.count('clipe')} clipes, {tipos.count('cartao')} cartões, "
          f"{tipos.count('quiz')} quiz ({len(imgs)} fotos diferentes)")
    # --- engajamento: efeitos sonoros, figurinhas, destaque do rosto, punch-in nas palavras-chave
    eventos = []
    for k, c in enumerate(cenas):
        if k == 0:
            continue
        if c["kind"] == "quiz":
            eventos += EG.tempos_quiz(c["ini"], c["fim"])
        elif c["kind"] == "cartao":
            eventos.append((c["ini"], "pop"))
        else:
            eventos.append((max(0.0, c["ini"] - 0.12), "whoosh"))
        c["transicao"] = "whip" if (k % 5 == 2 and c["kind"] in ("foto", "clipe")
                                    and cenas[k - 1]["kind"] in ("foto", "clipe")) else "funde"
    pessoa = len(blocos) > 1 and blocos[1].get("badge") == "QUEM É"
    for im in imgs:
        im["rosto"] = EG.rosto(im["img"]) if pessoa else None
    spot_cena = next((k for k, c in enumerate(cenas) if k >= 1 and c["kind"] == "foto"
                      and imgs[c["foto"]].get("rosto")), None)
    inicio_def = inicios_blocos[1] if len(inicios_blocos) > 1 else 2.0
    fig_gancho = EG.figurinha(fe, "TEM QUIZ NESTE VÍDEO!" if any(c["kind"] == "quiz" for c in cenas)
                              else "FICA ATÉ O FINAL!", tam=42)
    t_fig = min(1.0, inicio_def * 0.4)
    eventos.append((t_fig, "pop"))
    ini_cta = inicios_blocos[-1] if blocos and blocos[-1].get("tipo") == "cta" else duracao - 4.0
    fig_coment = EG.figurinha(fe, "COMENTA: 1 = SABIA  •  2 = NÃO SABIA", fundo=(255, 255, 255), tam=36, angulo=3)
    btn, btn_ok, mao = EG.botao_inscreva(fe, False), EG.botao_inscreva(fe, True), EG.cursor_mao(1.1)
    t_clique = min(duracao - 0.8, ini_cta + 1.4)
    eventos += [(ini_cta + 0.1, "pop"), (t_clique, "clique"), (ini_cta + 0.6, "pop")]
    destaques_t = sorted(p_["start"] for g_ in legendas for p_ in g_["palavras"] if p_.get("dest"))
    primeiro_out = None
    spot = None
    fundo_cartao = imgs[0]["img"]
    cap_clipe, cap_ci = None, -1

    # --- sobreposições fixas
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None]
    escurece = 1.0 - 0.55 * np.clip((0.16 - yy) / 0.16, 0, 1) - 0.62 * np.clip((yy - 0.48) / 0.30, 0, 1) ** 1.3
    escurece = np.repeat(escurece, W, axis=1)[..., None].astype(np.float32)

    av = _avatar_quadros(avatar_mp4)
    env = _envelope(ffmpeg, voz_mp3, int(duracao * FPS) + 2)
    # Máscara circular com antialiasing subpixel supersampled (2x LANCZOS)
    mask_2x = Image.new("L", (AV_TAM * 2, AV_TAM * 2), 0)
    ImageDraw.Draw(mask_2x).ellipse((2, 2, AV_TAM * 2 - 2, AV_TAM * 2 - 2), fill=255)
    mascara = mask_2x.resize((AV_TAM, AV_TAM), Image.Resampling.LANCZOS)
    aneis = []
    for nivel in range(6):                                          # anel "respira" com a voz
        r = Image.new("RGBA", (AV_TAM + 60, AV_TAM + 60), (0, 0, 0, 0))
        d = ImageDraw.Draw(r)
        for k in range(10):
            alfa = int((40 + 30 * nivel) * (1 - k / 10))
            d.ellipse((k * 2, k * 2, AV_TAM + 60 - k * 2, AV_TAM + 60 - k * 2), outline=OURO + (alfa,), width=2)
        d.ellipse((24, 24, AV_TAM + 36, AV_TAM + 36), outline=OURO + (255,), width=6)
        aneis.append(r)
    f_handle = _fonte(fe, 30)
    handle = Image.new("RGBA", (330, 54), (0, 0, 0, 0))
    hd = ImageDraw.Draw(handle)
    hd.rounded_rectangle((0, 0, 329, 53), radius=26, fill=(12, 14, 20, 235), outline=OURO, width=2)
    hd.text(((330 - f_handle.getbbox(CANAL)[2]) // 2, 9), CANAL, font=f_handle, fill=BRANCO)
    gancho_img = _titulo_gancho(fe, termo)
    cache_leg, cache_selo = {}, {}

    bruto = pasta / "short_bruto.mp4"
    proc = subprocess.Popen([ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
                             "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                             "-crf", "20", "-pix_fmt", "yuv420p", str(bruto)], stdin=subprocess.PIPE)
    total = int(duracao * FPS)
    ci, gi = 0, 0
    anterior = None
    capa_salva = False
    for f in range(total):
        t = f / FPS
        while ci + 1 < len(cenas) and t >= cenas[ci]["fim"]:
            ci += 1
        c = cenas[ci]
        p = (t - c["ini"]) / max(0.1, c["fim"] - c["ini"])
        quadro = None
        if c["kind"] == "clipe":
            if cap_ci != ci:
                if cap_clipe is not None:
                    cap_clipe.release()
                cap_clipe, cap_ci, ultimo_clipe = cv2.VideoCapture(str(clipes[c["clipe"]])), ci, None
            ok, q = cap_clipe.read()
            if ok and q is not None:
                ultimo_clipe = q if q.shape[:2] == (H, W) else cv2.resize(q, (W, H))
            quadro = ultimo_clipe
        elif c["kind"] == "quiz":
            quadro = EG.desenhar_quiz(c["quiz"], fe, p, W, H, fundo_cartao)
        elif c["kind"] == "cartao":
            try:
                try:
                    from robots.materiais import desenhar_cartao
                except ImportError:
                    from materiais import desenhar_cartao
                quadro = desenhar_cartao(c["cartao"], fe, p, W, H, fundo_cartao)
            except Exception as err:
                print(f"> [shorts] cartão {c['cartao'].get('tipo')} falhou: {err}")
                c.update(kind="foto", foto=0, aperto=1.0)
        if quadro is None:
            foto = imgs[c.get("foto", 0)]
            ih, iw = foto["img"].shape[:2]
            x, y, cw, ch = _retangulo(iw, ih, foto["foco"], c.get("aperto", 1.0), c["mov"], p)
            s = W / cw
            M = np.float32([[s, 0, -x * s], [0, s, -y * s]])
            quadro = cv2.warpAffine(foto["img"], M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            spot = None
            if ci == spot_cena and foto.get("rosto"):
                rx, ry, rr = foto["rosto"]
                spot = (int((rx * iw - x) * s), int((ry * ih - y) * s), int(rr * iw * s))
                if not (60 < spot[0] < W - 60 and 200 < spot[1] < 1000):
                    spot = None
        # transição cinematográfica: 8 quadros com curva senoidal suave (dissolve natural, sem flash ou tremor)
        q_cena = int((t - c["ini"]) * FPS)
        if anterior is not None and ci > 0 and c.get("transicao") == "whip" and q_cena < 8:
            quadro = EG.whip(anterior, quadro, (q_cena + 1) / 9.0, 1 if ci % 2 else -1)
        elif anterior is not None and q_cena < 8 and ci > 0:
            a = (q_cena + 1) / 9.0
            blend_a = float(0.5 - 0.5 * np.cos(np.pi * a))
            quadro = cv2.addWeighted(quadro, blend_a, anterior, 1.0 - blend_a, 0)
        pontos_enfase = sorted(inicios_blocos[1:]) if inicios_blocos else []
        if c["kind"] in ("foto", "clipe") and pontos_enfase:
            ult = max((x_ for x_ in pontos_enfase if x_ <= t), default=-9)
            if t - ult < 0.25:
                quadro = EG.punch(quadro, 1.0 - (t - ult) / 0.25)
        if q_cena >= 4 or ci == 0:
            ultimo_da_cena = quadro
        quadro = cv2.convertScaleAbs(quadro, alpha=1.06, beta=-3)
        quadro = (quadro.astype(np.float32) * escurece).astype(np.uint8)

        tela = Image.fromarray(cv2.cvtColor(quadro, cv2.COLOR_BGR2RGB))
        # selo do bloco atual (topo)
        bi = max([i for i, ini in enumerate(inicios_blocos) if t >= ini - 0.05] or [0])
        selo = _selo(fe, blocos[bi]["badge"], cache_selo)
        tela.paste(selo, ((W - selo.width) // 2, 168), selo)
        # nome do tema grande durante o gancho
        if bi == 0:
            tela.paste(gancho_img, (0, 270), gancho_img)
        # legenda
        while gi + 1 < len(legendas) and t >= legendas[gi + 1]["start"]:
            gi += 1
        g = legendas[gi] if legendas else None
        if g and g["start"] - 0.05 <= t <= g["fim_tela"]:
            ativa = 0
            for k, pw in enumerate(g["palavras"]):
                if t >= pw["start"] - 0.03:
                    ativa = k
            leg = _imagem_legenda(fe, g, ativa, cache_leg)
            tela.paste(leg, (0, LEG_Y - leg.height // 2), leg)
        # avatar
        if av:
            aq = av[min(f, len(av) - 1)]
            av_pil = Image.fromarray(cv2.cvtColor(aq, cv2.COLOR_BGR2RGB))
            nivel = int(min(5, env[min(f, len(env) - 1)] * 6))
            anel = aneis[nivel]
            # O vídeo do avatar já possui respiração e perspectiva 3D interna orgânica
            c_cx = AV_CX
            c_cy = AV_CY
            tela.paste(anel, (c_cx - anel.width // 2, c_cy - anel.height // 2), anel)
            tela.paste(av_pil, (c_cx - AV_TAM // 2, c_cy - AV_TAM // 2), mascara)
            tela.paste(handle, (c_cx - handle.width // 2, c_cy + AV_TAM // 2 - 18), handle)
        # destaque no rosto (pessoa) com o nome
        if c["kind"] == "foto" and ci == spot_cena and spot:
            EG.destaque_rosto(tela, spot[:2], spot[2], p, termo.upper(), fe)
        # figurinha do gancho
        if t_fig <= t < inicio_def + 0.3:
            fg = EG.escala_pop(fig_gancho, t - t_fig)
            if fg is not None:
                tela.paste(fg, ((W - fg.width) // 2, 455 - fg.height // 2 + 40), fg)
        # chamada final: enquete + botão inscreva-se clicado pelo cursor
        if t >= ini_cta + 0.1:
            fc = EG.escala_pop(fig_coment, t - ini_cta - 0.1)
            if fc is not None:
                tela.paste(fc, ((W - fc.width) // 2, 330), fc)
            bb = btn_ok if t >= t_clique else btn
            bp = EG.escala_pop(bb, t - ini_cta - 0.6)
            if bp is not None:
                bx, by = (W - bp.width) // 2 + 40, 560
                tela.paste(bp, (bx, by), bp)
                k_m = min(1.0, max(0.0, (t - ini_cta - 0.6) / max(0.2, t_clique - ini_cta - 0.6)))
                mx = int(W * 0.85 - (W * 0.85 - (bx + bp.width * 0.62)) * k_m)
                my = int(by + 260 - 200 * k_m)
                if t - t_clique < 0.12 and t >= t_clique:
                    my += 8                                 # "aperta" o botão
                tela.paste(mao, (mx, my), mao)
        # barra de progresso
        d = ImageDraw.Draw(tela)
        d.rectangle((0, 0, int(W * t / duracao), 9), fill=OURO)

        out = cv2.cvtColor(np.asarray(tela), cv2.COLOR_RGB2BGR)
        if primeiro_out is None:
            primeiro_out = out.copy()
        elif duracao - t < 0.35:                            # final em LOOP: funde no 1º quadro
            out = cv2.addWeighted(out, (duracao - t) / 0.35, primeiro_out, 1 - (duracao - t) / 0.35, 0)
        if not capa_salva and t >= 0.9:
            cv2.imwrite(str(pasta / "shorts-capa.jpg"), out, [cv2.IMWRITE_JPEG_QUALITY, 92])
            capa_salva = True
        proc.stdin.write(out.tobytes())
        anterior = ultimo_da_cena
        if f % 300 == 0:
            print(f"> [shorts] renderizando {int(100 * f / total)}%")
    proc.stdin.close()
    proc.wait()
    if cap_clipe is not None:
        cap_clipe.release()

    # --- áudio: voz + trilha original bem baixa (se houver)
    print("> [shorts-maker] Muxando vídeo vertical com a narração e a trilha...")
    efeitos = None
    try:
        efeitos = EG.faixa_efeitos(eventos, duracao, pasta / "efeitos.wav")
        print(f"> [shorts] {len(eventos)} efeitos sonoros originais (whoosh, pop, tique, ding, clique)")
    except Exception as err:
        print(f"> [shorts] (efeitos sonoros desativados: {err})")

    def montar_cmd(com_efeitos: bool):
        cmd = [ffmpeg, "-y", "-loglevel", "error", "-i", str(bruto), "-i", str(voz_mp3)]
        faixas, filtros, n = ["[1:a]"], [], 2
        if trilha and Path(trilha).exists():
            cmd += ["-i", str(trilha)]
            filtros.append(f"[{n}:a]volume=0.10[m]")
            faixas.append("[m]")
            n += 1
        if com_efeitos and efeitos:
            cmd += ["-i", str(efeitos)]
            filtros.append(f"[{n}:a]volume=0.9[e]")
            faixas.append("[e]")
        st_fade = max(0.0, duracao - 0.25)
        if len(faixas) > 1:
            filtros.append("".join(faixas) + f"amix=inputs={len(faixas)}:duration=first:dropout_transition=0:normalize=0[a_raw]")
            filtros.append(f"[a_raw]afade=t=out:st={st_fade:.2f}:d=0.25[a]")
            cmd += ["-filter_complex", ";".join(filtros), "-map", "0:v", "-map", "[a]"]
        else:
            filtros.append(f"[1:a]afade=t=out:st={st_fade:.2f}:d=0.25[a]")
            cmd += ["-filter_complex", ";".join(filtros), "-map", "0:v", "-map", "[a]"]
        return cmd + ["-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(saida)]

    r = subprocess.run(montar_cmd(True), capture_output=True, text=True)
    if r.returncode != 0:                                   # ffmpeg antigo sem "normalize": mistura sem efeitos
        print(f"> [shorts] aviso na mixagem com efeitos ({r.stderr.strip()[-160:]}); tentando sem efeitos")
        subprocess.run([x.replace(":normalize=0", "") for x in montar_cmd(False)], check=True)
    bruto.unlink(missing_ok=True)
    print(f"> [shorts] ✅ Short pronto: {saida}")
    return saida


# ==============================================================================
# 9. TESTE RÁPIDO (só roteiro + título, sem renderizar)
# ==============================================================================
if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    termo = " ".join(sys.argv[1:]) or "Rafael Câmara"
    fatos = buscar_fatos(termo)
    bl = roteiro_short(termo, fatos, os.environ.get("VIRAL_PERGUNTA", ""), os.environ.get("VIRAL_MANCHETE", ""))
    for b in bl:
        print(f"[{b['badge']}] {b['texto']}")
    print("palavras:", sum(len(b["texto"].split()) for b in bl))
    print("TÍTULO:", titulo_short(termo, bl, fatos, recentes=titulos_recentes()))
    print("JÁ PUBLICADO:", bool(ja_publicado(termo)))
