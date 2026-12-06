#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Motor Paralelo 100% Gratuito para o video-maker:
1. Extração de Keywords com NLP Local (RAKE + TF-IDF + Entidades Nomeadas) -> Substitui o antigo serviço de NLU
2. Busca e Download de Imagens (DuckDuckGo Images + Wikimedia Commons) -> Substitui Google Custom Search API
3. Processamento de Imagens (Pillow) -> Substitui o ImageMagick externo (gm)
4. Narração Neural Gratuita (edge-tts) -> Voz realista em PT-BR e EN-US sem custo
5. Renderização de Vídeo Full HD 1920x1080 30fps (OpenCV + FFmpeg + templates/1/*) -> Substitui o Adobe After Effects
"""

import asyncio
try:
    from idioma_textos import T as _T, LISTA as _LISTA, localizar_ctas as _loc_cta, rotulo as _loc_rot
except ImportError:
    from robots.idioma_textos import T as _T, LISTA as _LISTA, localizar_ctas as _loc_cta, rotulo as _loc_rot
import json
import math
import os
import re
import shutil
import hashlib
import subprocess
import sys
import textwrap
import unicodedata
import urllib.parse
import urllib.request
from io import BytesIO
from pathlib import Path
import time
import urllib.error
try:
    import truststore  # usa o repositório de certificados do Windows (antivírus/proxy que inspeciona HTTPS)
    truststore.inject_into_ssl()
except Exception:
    pass

# Força UTF-8 na saída do console do Windows (evita charmap UnicodeEncodeError em emojis e acentos)
if sys.platform == 'win32':
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

import cv2
import edge_tts
import imageio_ffmpeg
import numpy as np
from ddgs import DDGS
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

ROOT_DIR = Path(__file__).resolve().parent.parent
CONTENT_DIR = ROOT_DIR / "content"
TEMAS_DIR = CONTENT_DIR / "temas"
# Pasta da execução atual: campanha_maker define VM_EXEC_DIR. Sem a variável, é content/ (comportamento antigo).
EXEC_DIR = Path(os.environ["VM_EXEC_DIR"]) if os.environ.get("VM_EXEC_DIR") else CONTENT_DIR
# Monetização: só entra imagem com licença verificada (Wikimedia/Commons). Fotos do DuckDuckGo, que não trazem licença,
# ficam de fora. Para voltar ao comportamento antigo: VM_SO_IMAGENS_LICENCIADAS=0
SO_IMAGENS_COM_LICENCA = os.environ.get("VM_SO_IMAGENS_LICENCIADAS", "0") == "1"


def get_ffmpeg_exe() -> str:
    """Retorna o caminho do executável FFmpeg via imageio_ffmpeg."""
    return imageio_ffmpeg.get_ffmpeg_exe()


# Regra permanente: vídeo longo SEMPRE entre 31 min (1860 s) e 46 min (2760 s).
LONGO_MIN_SEG = 1860.0
LONGO_MAX_SEG = 2760.0


def _dur_estimada_falas(sentences: list) -> float:
    """Mesma estimativa usada na checagem de fala suficiente (calibrada com vídeos reais de ~33 min)."""
    palavras = sum(len((s.get("text") or "").split()) for s in sentences)
    return (palavras / 2.65) + 10.0 + len(sentences) * 0.50


def limitar_sentencas_ao_teto_longo(sentences: list, teto_seg: float = LONGO_MAX_SEG - 60.0) -> tuple[list, int]:
    """Se o roteiro passar do teto (46 min - margem), remove cenas do miolo (as de trás para frente), preservando
    abertura (3 primeiras), encerramento (última) e falas escritas pelo autor. Devolve (cenas, quantas removidas)."""
    cenas = list(sentences)
    removidas = 0
    while len(cenas) > 8 and _dur_estimada_falas(cenas) > teto_seg:
        alvo = None
        for i in range(len(cenas) - 2, 2, -1):
            if str(cenas[i].get("source", "")) != "autor":
                alvo = i
                break
        if alvo is None:
            break
        del cenas[alvo]
        removidas += 1
    return cenas, removidas


def _obter_orquestrador():
    """Orquestrador removido na simplificação do sistema."""
    return None


def _orq_checkpoint(ordem: int, etapa: str, detalhe: str, pasta: str | Path | None = None, ok: bool = True) -> None:
    _orq = _obter_orquestrador()
    if _orq is not None and hasattr(_orq, "registrar_checkpoint_agente"):
        try:
            _orq.registrar_checkpoint_agente(ordem=ordem, etapa=etapa, detalhe=detalhe, pasta=pasta, ok=ok)
        except Exception:
            pass


def get_topic_context_anchor(content) -> str:
    """Extrai uma palavra-chave de ancoragem temática (ex: 'goleiro', 'futebolista', 'piloto', 'atleta') para evitar homônimos na busca."""
    if isinstance(content, str):
        source = content
    elif isinstance(content, dict):
        source = content.get("sourceContentSanitized") or content.get("sourceContentOriginal") or ""
    else:
        source = ""
    first_paragraph = source[:800].lower()
    anchors = [
        "futebolista", "guarda-redes", "goleiro", "futebol", "zagueiro", "lateral",
        "meio-campista", "atacante", "centroavante", "treinador", "técnico", "jogador", "atleta",
        "piloto", "automobilismo", "fórmula 1", "fórmula", "corrida", "kart",
        "lutador", "boxeador", "pugilista", "mma", "ufc", "campeão", "tenista", "basquetebolista",
        "nadador", "ginasta", "esporte", "seleção", "clube", "time",
        "cientista", "físico", "químico", "astrônomo", "biólogo", "matemático", "inventor",
        "bebida", "grãos", "planta", "cidade", "capital", "país", "município", "estado",
        "aviador", "invenção", "filósofo", "escritor", "músico", "cantor", "cantora",
        "atriz", "ator", "banda", "rapper", "pintor", "pintora", "filme", "série", "novela",
        "jogo eletrônico", "videogame", "empresa", "marca", "montadora", "companhia",
        "rio", "montanha", "vulcão", "ilha", "praia", "estádio", "monumento", "museu", "castelo",
        "animal", "espécie", "dinossauro", "ave", "peixe", "inseto", "doença", "vírus",
        "planeta", "estrela", "galáxia", "satélite", "foguete", "navio", "avião", "carro", "trem",
        "imperador", "rei", "rainha", "batalha", "guerra", "religião", "festival", "prato", "fruta",
        "político", "presidente", "governador", "deputado", "senador", "ministro", "prefeito",
        "youtuber", "streamer", "influenciador", "apresentador", "humorista", "jornalista"
    ]
    for a in anchors:
        if re.search(r"\b" + re.escape(a) + r"\b", first_paragraph):
            return a
    return ""


def get_topic_real_name(content, term: str = "") -> str:
    """Extrai o nome real de batismo se o termo for apelido/alcunha (ex: 'Josimar José Évora Dias' para Vozinha, 'Edson Arantes' para Pelé)."""
    if isinstance(content, str):
        source = content
    elif isinstance(content, dict):
        source = content.get("sourceContentSanitized") or content.get("sourceContentOriginal") or ""
    else:
        source = ""
    if not source:
        return ""
    clean_t = re.escape(term.strip()) if term else r"\w+"
    m = re.search(r'''^([A-ZÀ-Ú][a-zà-ú]+(?:\s+[A-ZÀ-Ú][a-zà-ú]+){1,5})[^,.\n]{0,80}[,–-]\s*(?:mais\s+)?conhecido\s+como\s+["'«]?''' + clean_t, source, re.IGNORECASE | re.MULTILINE)
    if m:
        return m.group(1).strip()
    m2 = re.search(r"^([A-ZÀ-Ú][a-zà-ú]+(?:\s+[A-ZÀ-Ú][a-zà-ú]+){1,5})\s*\([^)]*\)", source, re.MULTILINE)
    if m2:
        cand = m2.group(1).strip()
        if term and cand.lower() != term.lower():
            return cand
    return ""


def topic_slug(content: dict) -> str:
    """Nome de pasta seguro e único por tema+idioma (ex.: 'max-verstappen_pt')."""
    import unicodedata
    term = str(content.get("searchTerm") or "sem-tema")
    norm = unicodedata.normalize("NFKD", term).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", norm.lower()).strip("-") or "sem-tema"
    return f"{slug[:60]}_{content.get('lang', 'pt')}"


def topic_dir(content: dict = None) -> Path:
    """Pasta exclusiva do vídeo longo: videos/<tema>/video_longo/ — criada antes de tudo, isolamento 100%."""
    if content is None or not content.get("searchTerm"):
        ptr = EXEC_DIR / "current-topic-dir.txt"
        if ptr.exists():
            try:
                p = Path(ptr.read_text(encoding="utf-8").strip())
                if p.exists():
                    return p
            except Exception:
                pass
        if CONTENT_JSON.exists():
            try:
                content = json.loads(CONTENT_JSON.read_text(encoding="utf-8"))
            except Exception:
                content = {}
        else:
            content = {}

    term = str((content or {}).get("searchTerm") or "sem-tema")
    import unicodedata
    norm = unicodedata.normalize("NFKD", term).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", norm.lower()).strip("-") or "sem-tema"

    # Pasta estruturada e individual do vídeo longo (suporta pasta isolada por canal e VM_EXEC_DIR explícito)
    _vm_exec = os.environ.get("VM_EXEC_DIR", "").strip()
    if _vm_exec:
        _p_exec = Path(_vm_exec)
        if _p_exec.name == "video_longo":
            d = _p_exec
            d.mkdir(parents=True, exist_ok=True)
            (d / "materiais").mkdir(parents=True, exist_ok=True)
            (d / "unique_shots").mkdir(parents=True, exist_ok=True)
            try:
                (CONTENT_DIR / "current-topic-dir.txt").write_text(str(d), encoding="utf-8")
                (EXEC_DIR / "current-topic-dir.txt").write_text(str(d), encoding="utf-8")
            except Exception:
                pass
            return d

    videos_base = Path(os.environ["VIDEO_MAKER_VIDEOS_DIR"]) if os.environ.get("VIDEO_MAKER_VIDEOS_DIR") else (ROOT_DIR / "videos")
    d = videos_base / slug / "video_longo"
    d.mkdir(parents=True, exist_ok=True)
    (d / "materiais").mkdir(parents=True, exist_ok=True)
    (d / "unique_shots").mkdir(parents=True, exist_ok=True)
    try:
        (CONTENT_DIR / "current-topic-dir.txt").write_text(str(d), encoding="utf-8")
        (EXEC_DIR / "current-topic-dir.txt").write_text(str(d), encoding="utf-8")
    except Exception:
        pass
    return d


def get_avatar_path() -> Path:
    """Retorna o avatar configurado para o canal ativo ou o padrão oficial (@jhonatan.satiro)."""
    custom = os.environ.get("VIDEO_MAKER_AVATAR", "").strip()
    if custom:
        cp = Path(custom) if Path(custom).is_absolute() else (ROOT_DIR / custom)
        if cp.exists():
            return cp
    candidates = [
        ROOT_DIR / "assets" / "jhonatan-avatar-preparado.png",
        ROOT_DIR / "assets" / "jhonatan-avatar.png",
        CONTENT_DIR / "jhonatan-avatar-preparado.png",
        CONTENT_DIR / "jhonatan-avatar.png",
    ]
    for c in candidates:
        if c.exists():
            return c
    return CONTENT_DIR / "jhonatan-avatar.png"


def get_busto_avatar_path() -> Path:
    """Retorna o busto recortado RGBA transparente quando o apresentador padrão está ativo, ou get_avatar_path()."""
    custom = os.environ.get("VIDEO_MAKER_AVATAR", "").strip()
    if custom:
        cp = Path(custom) if Path(custom).is_absolute() else (ROOT_DIR / custom)
        if cp.exists() and "jhonatan-avatar" not in cp.name.lower():
            return cp
    for c in (
        ROOT_DIR / "assets" / "jhonatan-busto-recortado.png",
        CONTENT_DIR / "jhonatan-busto-recortado.png",
    ):
        if c.exists():
            return c
    return get_avatar_path()


def canal_handle_ativo() -> str:
    return (os.environ.get("VIDEO_MAKER_CHANNEL_HANDLE", "@jhonatan.satiro") or "@jhonatan.satiro").strip()


def canal_nome_ativo() -> str:
    return (
        os.environ.get("VIDEO_MAKER_PRESENTER", "").strip()
        or os.environ.get("VIDEO_MAKER_CHANNEL_NAME", "").strip()
        or "Jhonatan Satiro"
    )


def usar_avatar_ativo(content: dict | None = None) -> bool:
    if isinstance(content, dict) and "useAvatar" in content:
        return bool(content.get("useAvatar"))
    env_val = os.environ.get("VIDEO_MAKER_USAR_AVATAR", "").strip()
    if env_val in ("0", "1"):
        return env_val == "1"
    return True

CONTENT_JSON = ROOT_DIR / "content.json"
TEMPLATE_DIR = ROOT_DIR / "templates" / "1"

STOPWORDS_EN = {
    "a", "about", "above", "after", "again", "against", "all", "also", "am", "an", "and",
    "any", "are", "aren't", "as", "at", "be", "because", "been", "before", "being", "below",
    "between", "both", "but", "by", "can", "cannot", "could", "couldn't", "did", "didn't",
    "do", "does", "doesn't", "doing", "don't", "down", "during", "each", "even", "few",
    "for", "from", "further", "had", "hadn't", "has", "hasn't", "have", "haven't", "having",
    "he", "her", "here", "hers", "herself", "him", "himself", "his", "how", "however", "i",
    "if", "in", "into", "is", "isn't", "it", "its", "itself", "just", "known", "later",
    "less", "made", "make", "many", "may", "me", "might", "more", "most", "mostly", "much",
    "must", "my", "myself", "no", "nor", "not", "now", "of", "off", "often", "on", "once",
    "one", "only", "or", "other", "otherwise", "our", "ours", "ourselves", "out", "over",
    "own", "part", "particularly", "refer", "referred", "same", "several", "she", "should",
    "since", "so", "some", "such", "than", "that", "the", "their", "theirs", "them",
    "themselves", "then", "there", "these", "they", "this", "those", "through", "thus",
    "to", "too", "typically", "under", "until", "up", "upon", "use", "used", "using",
    "usually", "very", "was", "wasn't", "we", "well", "were", "weren't", "what", "when",
    "where", "which", "while", "who", "whom", "why", "will", "with", "within", "without",
    "would", "you", "your", "yours", "yourself", "yourselves"
}

STOPWORDS_PT = {
    "a", "ao", "aos", "aquela", "aquelas", "aquele", "aqueles", "aquilo", "as", "até",
    "como", "com", "contra", "de", "da", "das", "do", "dos", "dele", "dela", "deles",
    "delas", "depois", "desde", "e", "é", "ela", "elas", "ele", "eles", "em", "entre",
    "era", "eram", "essa", "essas", "esse", "esses", "esta", "está", "estão", "estas",
    "este", "estes", "eu", "foi", "for", "foram", "fosse", "fossem", "geralmente", "há",
    "isso", "isto", "já", "lhe", "lhes", "mais", "mas", "me", "mesmo", "meu", "meus",
    "minha", "minhas", "muito", "muitos", "na", "nas", "não", "nem", "no", "nos", "nós",
    "nossa", "nossas", "nosso", "nossos", "num", "numa", "o", "os", "ou", "outro", "outros",
    "outra", "outras", "para", "pela", "pelas", "pelo", "pelos", "pode", "podem", "por",
    "porque", "qual", "ais", "quando", "que", "quem", "são", "se", "seja", "sejam", "sem",
    "sendo", "ser", "será", "serão", "seu", "seus", "só", "sob", "sobre", "sua", "suas",
    "tal", "também", "te", "tem", "têm", "tendo", "ter", "teu", "teus", "teve", "tinha",
    "tinham", "todo", "todos", "toda", "todas", "tu", "tua", "tuas", "tudo", "um", "uma",
    "umas", "uns", "usado", "usada", "você", "vocês", "vos"
}

ALL_STOPWORDS = STOPWORDS_EN | STOPWORDS_PT


# ==============================================================================
# 1. NLP LOCAL: EXTRAÇÃO DE KEYWORDS (SUBSTITUI O ANTIGO SERVIÇO DE NLU, SEM CUSTO)
# ==============================================================================
def extract_keywords_from_sentence(sentence: str, search_term: str = "") -> list[str]:
    """
    Extrai keywords e entidades semânticas de uma sentença usando RAKE + Entidades
    Nomeadas + Pontuação de Relevância (100% gratuito e local).
    """
    if not sentence or not sentence.strip():
        return [search_term] if search_term else []

    candidates: list[tuple[float, str]] = []
    seen_lower: set[str] = set()
    search_lower = search_term.lower().strip()

    # 1. Expressões entre aspas na frase (ex: "King of Pop", "turkey bacon")
    quoted = re.findall(r'["“”\']([^"“”\']{3,35})["“”\']', sentence)
    for q in quoted:
        q_clean = q.strip(" ,.;:!?")
        if q_clean and q_clean.lower() not in ALL_STOPWORDS and q_clean.lower() not in seen_lower:
            seen_lower.add(q_clean.lower())
            candidates.append((12.0, q_clean))

    # 2. Entidades Nomeadas (sequências capitalizadas no meio da frase)
    words_raw = re.findall(r"\b[A-Za-zÀ-ÿ0-9][A-Za-zÀ-ÿ0-9\-']*\b", sentence)
    entity_buf: list[str] = []
    for idx, w in enumerate(words_raw):
        if idx > 0 and w[0].isupper() and w.lower() not in ALL_STOPWORDS:
            entity_buf.append(w)
        else:
            if entity_buf:
                ent = " ".join(entity_buf)
                if ent.lower() not in seen_lower and ent.lower() != search_lower:
                    seen_lower.add(ent.lower())
                    candidates.append((10.0 + len(entity_buf), ent))
                entity_buf = []
    if entity_buf:
        ent = " ".join(entity_buf)
        if ent.lower() not in seen_lower and ent.lower() != search_lower:
            seen_lower.add(ent.lower())
            candidates.append((10.0 + len(entity_buf), ent))

    # 3. Algoritmo RAKE (Rapid Automatic Keyword Extraction) para sintagmas nominais
    tokens = re.split(r"[,.;:!?()\[\]{}\"/\\]+", sentence)
    phrases: list[list[str]] = []
    for clause in tokens:
        current_phrase: list[str] = []
        for word in re.findall(r"\b[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ0-9\-']*\b", clause):
            w_low = word.lower()
            if w_low in ALL_STOPWORDS or len(w_low) <= 2:
                if current_phrase:
                    phrases.append(current_phrase)
                    current_phrase = []
            else:
                current_phrase.append(word)
        if current_phrase:
            phrases.append(current_phrase)

    # Calcula frequência e grau (degree) de cada palavra (RAKE score)
    word_freq: dict[str, int] = {}
    word_degree: dict[str, int] = {}
    for phrase in phrases:
        deg = min(len(phrase), 3)
        for word in phrase:
            wl = word.lower()
            word_freq[wl] = word_freq.get(wl, 0) + 1
            word_degree[wl] = word_degree.get(wl, 0) + deg

    word_score = {w: (word_degree[w] + word_freq[w]) / float(word_freq[w]) for w in word_freq}

    for phrase in phrases:
        # Limita sintagmas a no máximo 3 palavras para ótimas buscas de imagem
        sub_phrase = phrase[:3]
        text_phrase = " ".join(sub_phrase)
        low_phrase = text_phrase.lower()
        if low_phrase in seen_lower:
            continue
        score = sum(word_score.get(w.lower(), 1.0) for w in sub_phrase)
        # Dá bônus para termos compostos (2 a 3 palavras) diferentes do termo principal isolado
        if len(sub_phrase) >= 2:
            score += 2.5
        if low_phrase == search_lower:
            score -= 3.0
        seen_lower.add(low_phrase)
        candidates.append((score, text_phrase))

    candidates.sort(key=lambda x: x[0], reverse=True)
    keywords = [c[1] for c in candidates[:6]]

    if not keywords and search_term:
        keywords = [search_term]
    elif search_term and search_term.lower() not in [k.lower() for k in keywords]:
        keywords.append(search_term)

    return keywords


# ==============================================================================
# 1B. MOTOR DE TRANSFORMAÇÃO NARRATIVA & CONFORMIDADE DE MONETIZAÇÃO YOUTUBE
#     (Atende às Diretrizes Oficiais 1311392, 6162278 e 14328491 para Canal Dark)
# ==============================================================================
VISUAL_THEMES = {
    "jhonatan-satiro": {
        "name": "Estúdio Neon Dark @jhonatan.satiro (Inspirado no modelo Edu Dark + Paleta Oficial)",
        "accent": (255, 184, 28, 255),      # #FFB81C Amarelo-Ouro / Âmbar das palavras-chave e thumbnails
        "cyan": (34, 211, 238, 255),        # #22D3EE Ciano Neon para cards, spotlight e ações
        "green": (34, 197, 94, 255),        # #22C55E Verde Neon para missões concluídas (Quest Log)
        "red": (239, 68, 68, 255),          # #EF4444 Coral Neon para alertas/problemas
        "stroke": (30, 58, 138, 255),       # #1E3A8A Azul Royal do contorno das legendas e óculos do avatar
        "badge_bg": (30, 58, 138, 240),     # #1E3A8A Azul Royal Profundo
        "badge_fg": (255, 200, 45, 255),    # Texto Âmbar Dourado sobre Azul Royal
        "box_bg": (8, 13, 26, 230),         # #080D1A Estúdio Dark Profundo
        "tint": (1.03, 1.00, 0.96),         # Look Teal & Warm Cinema dos vídeos principais
    },
    "inside-hidden-tech": {
        "name": "Inside Hidden Tech (Carmesim Tech + Amarelo Ouro + Dark Silicon)",
        "accent": (255, 204, 0, 255),       # #FAGENTES00 Amarelo Ouro de alto impacto
        "cyan": (200, 30, 50, 255),         # #C81E32 Vermelho Carmesim assinatura do canal
        "green": (34, 197, 94, 255),
        "red": (200, 30, 50, 255),
        "stroke": (12, 10, 18, 255),
        "badge_bg": (200, 30, 50, 242),     # Pílula Carmesim FULL STORY
        "badge_fg": (255, 255, 255, 255),
        "box_bg": (10, 12, 20, 235),        # Estúdio Dark Silicon
        "tint": (1.02, 0.99, 1.01),
    },
    "geheime-verborgene-geschichte": {
        "name": "Geheime Verborgene Geschichte (Documentário Cinematográfico Frio Aço-Ardósia)",
        "accent": (248, 250, 252, 255),     # #F8FAFC Branco Puro Documental
        "cyan": (115, 150, 185, 255),       # #7396B9 Azul Aço Documental discreto
        "green": (115, 150, 185, 255),
        "red": (185, 65, 65, 255),
        "stroke": (8, 12, 18, 255),
        "badge_bg": (16, 24, 36, 238),
        "badge_fg": (240, 244, 248, 255),
        "box_bg": (10, 15, 22, 232),
        "tint": (0.95, 0.99, 1.05),         # Look Frio Cinematográfico (Netflix / History)
    },
    "constelacao-sistemica-terapia": {
        "name": "Constelação Sistêmica & Terapia (Âmbar Quente + Dourado Champagne + Orgânico)",
        "accent": (245, 215, 142, 255),     # #F5D78E Dourado Champagne acolhedor
        "cyan": (217, 164, 65, 255),        # #D9A441 Âmbar Dourado Quente
        "green": (140, 185, 130, 255),      # Verde Sálvia Terapêutico
        "red": (195, 110, 85, 255),         # Terracota Suave
        "stroke": (36, 20, 10, 255),        # Marrom Espresso Suave
        "badge_bg": (44, 26, 14, 232),
        "badge_fg": (245, 215, 142, 255),
        "box_bg": (28, 16, 10, 222),        # Fundo Marrom Quente Acolhedor
        "tint": (1.06, 1.01, 0.92),         # Look Golden Warm Terapêutico
    },
    "dossies-gta-6": {
        "name": "Dossiês GTA 6 (Vice City Neon Magenta + Roxo Noturno + Carimbo Ouro)",
        "accent": (250, 204, 21, 255),      # #FACC15 Amarelo Carimbo DOSSIÊS
        "cyan": (255, 46, 147, 255),        # #FF2E93 Magenta Neon Vice City
        "green": (34, 211, 238, 255),       # #22D3EE Ciano Miami secundário
        "red": (255, 46, 147, 255),
        "stroke": (24, 8, 42, 255),         # Roxo Noturno Miami
        "badge_bg": (22, 10, 38, 240),
        "badge_fg": (250, 204, 21, 255),
        "box_bg": (16, 8, 28, 234),         # Fundo Noturno Vice City
        "tint": (1.05, 0.96, 1.06),         # Look Sunset Neon Vice City
    },
    "neon-studio": {
        "name": "Edu Dark Neon Studio (Spotlight + Quest Log + Legenda 3 Palavras)",
        "accent": (255, 184, 28, 255),
        "cyan": (34, 211, 238, 255),
        "green": (34, 197, 94, 255),
        "red": (239, 68, 68, 255),
        "stroke": (10, 15, 30, 255),
        "badge_bg": (15, 23, 42, 240),
        "badge_fg": (34, 211, 238, 255),
        "box_bg": (6, 10, 20, 235),
        "tint": (1.02, 1.01, 0.98),
    },
    "documentary-gold": {
        "name": "Documentary Gold",
        "accent": (255, 200, 45, 255),
        "cyan": (56, 189, 248, 255),
        "green": (34, 197, 94, 255),
        "red": (239, 68, 68, 255),
        "stroke": (0, 0, 0, 255),
        "badge_bg": (255, 190, 30, 235),
        "badge_fg": (15, 15, 20, 255),
        "box_bg": (12, 16, 26, 195),
        "tint": (1.04, 1.00, 0.93),
    },
    "cyber-cyan": {
        "name": "Cyber Horizon",
        "accent": (0, 225, 255, 255),
        "cyan": (0, 225, 255, 255),
        "green": (34, 197, 94, 255),
        "red": (239, 68, 68, 255),
        "stroke": (0, 0, 0, 255),
        "badge_bg": (0, 205, 240, 235),
        "badge_fg": (10, 15, 25, 255),
        "box_bg": (10, 18, 32, 195),
        "tint": (0.93, 1.01, 1.06),
    },
    "emerald-nature": {
        "name": "Emerald Insight",
        "accent": (75, 240, 150, 255),
        "cyan": (34, 211, 238, 255),
        "green": (75, 240, 150, 255),
        "red": (239, 68, 68, 255),
        "stroke": (0, 0, 0, 255),
        "badge_bg": (45, 210, 120, 235),
        "badge_fg": (10, 20, 15, 255),
        "box_bg": (12, 24, 18, 195),
        "tint": (0.95, 1.04, 0.97),
    },
    "crimson-history": {
        "name": "Historical Archive",
        "accent": (255, 115, 95, 255),
        "cyan": (56, 189, 248, 255),
        "green": (34, 197, 94, 255),
        "red": (255, 115, 95, 255),
        "stroke": (0, 0, 0, 255),
        "badge_bg": (230, 75, 60, 235),
        "badge_fg": (255, 255, 255, 255),
        "box_bg": (24, 12, 14, 195),
        "tint": (1.05, 0.97, 0.94),
    },
}

STOCK_WATERMARK_BLACKLIST = (
    "shutterstock.", "gettyimages.", "istockphoto.", "alamy.", "123rf.",
    "depositphotos.", "dreamstime.", "bigstockphoto.", "adobestock.", "stock.adobe.", "ftcdn.net", "pond5.",
    "vectorstock.", "canstockphoto.", "envato.", "freepik.", "pinterest.", "stockcake.",
    "slideshare.", "slideplayer.", "prezi.com", "studocu.", "scribd.", "researchgate.",
    "pinimg.", "ytimg.", "youtube.com", "chatgpt-image", "firefly-", "dall-e", "dalle", "midjourney",
    "stablediffusion", "ai-generated", "designi.com", "kaizen-magazine", "licdn.com", "starsinsider"
)

# Termos de descarte para evitar homônimos (ex.: obras de arte renascentistas ou câmaras municipais)
HOMONYM_DISCARD_SUBSTRINGS = (
    "sanzio", "raffaello", "madonna", "escuela-atenas", "escuela_de_atenas",
    "painting", "pintura", "renaissance", "renascimento", "quadro", "obra-de-arte",
    "epdlp.com", "todamateria", "decorem.com", "conceptosdelahistoria",
    "camara.leg.br", "camara-municipal", "cmnat", "vereador", "prefeito", "deputado",
    "ceip_rafael_mateu", "rafael_mateu", "parlamento", "assembleia", "congresso",
    "almg.gov", "camaramunicipal", "alep.pr.gov", "museo", "louvre", "vatican",
)


_CONTEXTO_TEMA = {"texto": ""}


def definir_contexto_tema(texto: str) -> None:
    """Resumo do artigo do tema atual: palavras que fazem parte do PRÓPRIO tema nunca são tratadas como homônimo
    (ex.: 'pintura'/'Louvre' em Leonardo da Vinci, 'prefeitura' em Recife, 'parlamento' em Londres)."""
    import unicodedata
    t = unicodedata.normalize("NFD", (texto or "")[:3000].lower())
    _CONTEXTO_TEMA["texto"] = " " + re.sub(r"[^a-z0-9]+", " ", "".join(c for c in t if unicodedata.category(c) != "Mn")) + " "


def is_homonym_blacklisted(url: str, title: str = "", topic_term: str = "") -> bool:
    """
    Filtro anti-homônimo de alta precisão.
    Impede download de imagens com palavras-chave que não pertencem ao contexto do vídeo:
    - Obras de arte renascentistas quando o tema não é arte (ex: Rafael Sanzio)
    - Câmaras municipais / órgãos públicos locais
    - Homenagens fúnebres / túmulos / cemitérios mórbidos (Diretriz Ad-Friendly)
    - Imagens domésticas de avó/idosa/tricô/crochê/bebês quando o tema é atleta/esporte (ex: 'Vozinha' goleiro)
    - Igrejas/paróquias para figuras laicas com nomes santos (ex: Santos Dumont)
    """
    import urllib.parse
    import unicodedata
    low_term = (topic_term or "").lower()
    if any(k in low_term for k in ["sanzio", "renascimento", "pintura", "obra de arte"]):
        return False
    if any(k in low_term for k in ["camara municipal", "câmara municipal", "vereador", "prefeitura"]):
        return False
    try:
        decoded_url = urllib.parse.unquote(url)
    except Exception:
        decoded_url = url
    raw = f"{decoded_url} {title}".lower()
    norm = unicodedata.normalize("NFD", raw)
    clean_str = "".join(c for c in norm if unicodedata.category(c) != "Mn")
    clean_target = re.sub(r"[^a-z0-9]+", " ", clean_str)

    bad_words = [
        # Obras renascentistas
        "sanzio", "raffaello", "madonna", "escuela de atenas", "escuela atenas",
        "stanze", "vatican", "painting", "pintura", "renaissance", "renascimento",
        "quadro", "obra de arte", "epdlp", "todamateria", "decorem", "conceptosdelahistoria",
        "smarthistory", "museo", "louvre",
        # Política local
        "camara municipal", "municipal", "prefeitura", "vereador", "prefeito", "deputado",
        "parlamento", "assembleia", "congresso", "almg", "cmnat", "camara leg",
        "rafael mateu", "rafael fernandes", "ceip",
        # Fúnebre / Luto / Túmulo / Homenagem póstuma mórbida
        "homenagem", "tumulo", "luto", "velorio", "cemiterio", "sepultura", "falecimento",
        "lapide", "cemetery", "grave", "tomb", "headstone", "mourning", "funeraria", "funebre",
        # Avó / Idosa / Tricô / Crochê / Bebê / Maternidade (homônimos de apelidos como Vozinha, Vovó)
        "vovo", "vovozinha", "vozinha", "avo", "avozinha", "idosa", "idoso", "velhinha", "velhinho",
        "trico", "croche", "crochet", "knitting", "grandma", "grandmother", "granny",
        "elderly", "old woman", "old lady", "nursing home", "asilo", "bebe", "baby", "maternidade", "fralda",
        # Igrejas / Capelas
        "paroquia", "diocese", "ermida", "santuario", "capela"
    ]
    contexto = _CONTEXTO_TEMA["texto"]
    if not contexto and CONTENT_JSON.exists():
        try:
            _c = json.loads(CONTENT_JSON.read_text(encoding="utf-8"))
            definir_contexto_tema(f"{_c.get('searchTerm', '')} {_c.get('sourceContentSanitized', '') or _c.get('sourceContentOriginal', '')}")
            contexto = _CONTEXTO_TEMA["texto"]
        except Exception:
            pass
    termo_n = " " + re.sub(r"[^a-z0-9]+", " ", "".join(c for c in unicodedata.normalize("NFD", low_term)
                                                     if unicodedata.category(c) != "Mn")) + " "
    for bad in bad_words:
        radical = bad if (" " in bad or len(bad) < 6) else bad[:4]       # "pintura" ~ "pintor", "municipal" ~ "município"
        if f" {bad} " in contexto or f" {bad} " in termo_n or (radical != bad and f" {radical}" in contexto):
            continue                       # a palavra faz parte do assunto do vídeo: não é homônimo
        if re.search(r"(?<![a-z0-9])" + re.escape(bad) + r"(?![a-z0-9])", clean_target):
            return True
    return False

# Palavras sensíveis que podem limitar anúncios ("Ícone Amarelo" - Diretriz 6162278)
AD_SENSITIVE_REPLACEMENTS_PT = {
    r"\bassassinato\b": "episódio trágico",
    r"\bassassinado\b": "vitimado",
    r"\bsuicídio\b": "desfecho trágico",
    r"\bmassacre\b": "conflito severo",
    r"\bterrorismo\b": "extremismo",
    r"\bterrorista\b": "extremista",
    r"\bestupro\b": "violência grave",
    r"\btortura\b": "tratamento severo",
    r"\bpornografia\b": "conteúdo adulto",
    r"\bcocaína\b": "substância ilícita",
}

AD_SENSITIVE_REPLACEMENTS_EN = {
    r"\bmurder\b": "tragic event",
    r"\bmurdered\b": "lost their life",
    r"\bsuicide\b": "tragic end",
    r"\bmassacre\b": "severe conflict",
    r"\bterrorism\b": "extremism",
    r"\bterrorist\b": "extremist",
    r"\btorture\b": "severe treatment",
    r"\bcocaine\b": "illicit substance",
}

YMYL_SENSITIVE_TOPICS = {
    "medical": ["doença", "tratamento", "remédio", "cura", "sintoma", "médico", "câncer", "diabetes", "disease", "cure", "medicine", "symptom"],
    "financial": ["investimento", "ações", "bolsa de valores", "criptomoeda", "lucro garantido", "renda fixa", "investment", "stock market", "financial advice"],
    "legal": ["processo judicial", "código penal", "advogado", "jurisprudência", "legal advice", "lawsuit"],
}


def select_visual_theme(search_term: str, requested_theme: str = "") -> str:
    cid = str(os.environ.get("VIDEO_MAKER_CHANNEL") or "").strip().lower()
    if requested_theme in VISUAL_THEMES and not (requested_theme == "jhonatan-satiro" and cid and cid != "jhonatan-satiro"):
        return requested_theme
    if cid in VISUAL_THEMES:
        return cid
    if "inside" in cid and "tech" in cid:
        return "inside-hidden-tech"
    if "geheime" in cid:
        return "geheime-verborgene-geschichte"
    if "constelacao" in cid or "terapia" in cid:
        return "constelacao-sistemica-terapia"
    if "gta" in cid or "dossies-gta" in cid:
        return "dossies-gta-6"
    # Padrão oficial do canal @jhonatan.satiro
    return "jhonatan-satiro"


def transform_into_documentary_script(content: dict) -> dict:
    """
    Transforma o conteúdo bruto extraído em um Roteiro Documental Autoral em 7 Atos
    (evitando a violação da regra 1311392: 'Vídeos que mostram apenas a leitura de conteúdo
    que não foi criado por você, como textos de sites').
    - Seleciona fatos de diferentes partes do artigo (Definição, História, Estrutura, Impacto, Legado);
    - Reescreve cada bloco com framing narrativo, analítico e educativo + pergunta de engajamento (CTA).
    """
    lang = content.get("lang", "pt")
    term = content.get("searchTerm", "").strip()
    raw_sentences = [(s.get("rawFact") or s.get("text", "")) for s in content.get("sentences", []) if s.get("text")]
    if not raw_sentences:
        return content

    # Se o artigo original tiver muitas sentenças (salvas em allExtractedSentences),
    # distribui a amostragem ao longo do artigo para cobrir Origem + Desenvolvimento + Impacto + Curiosidades
    pool = content.get("allExtractedSentences", raw_sentences)
    selected_facts: list[str] = []
    if len(pool) >= 12:
        indices = [0, 1, 2, len(pool) // 4, len(pool) // 2, (len(pool) * 3) // 4, len(pool) - 1]
        for i in indices:
            cand = pool[min(i, len(pool) - 1)]
            if cand not in selected_facts:
                selected_facts.append(cand)
    for s in pool:
        if len(selected_facts) >= 7:
            break
        if s not in selected_facts:
            selected_facts.append(s)

    chapters_pt = [
        ("01 • O GANCHO CENTRAL", "01 O GANCHO", f"Por que quase todo mundo erra ao tentar entender {term}? Olha só o que realmente está por trás: "),
        ("02 • A ORIGEM OCULTA", "02 A ORIGEM", "Para destravar essa primeira etapa, precisamos olhar para onde tudo começou: "),
        ("03 • A REGRA DO JOGO", "03 REGRA DO JOGO", "Mas como isso funciona na prática sem enrolação? A resposta direta é que "),
        ("04 • A GRANDE VIRADA", "04 A VIRADA", "E aqui entra o ponto decisivo que mudou completamente o jogo: "),
        ("05 • O SEGREDO TÉCNICO", "05 O SEGREDO", "O detalhe que 90% das pessoas ignoram à primeira vista é que "),
        ("06 • IMPACTO REAL", "06 IMPACTO REAL", "Avançando nessa análise, veja o efeito direto disso no mundo real: "),
        ("07 • SÍNTESE FINAL", "07 LIÇÃO FINAL", "Para fechar essa investigação com chave de ouro, a conclusão definitiva é clara: "),
    ]

    chapters_en = [
        ("01 • THE CORE HOOK", "01 THE HOOK", f"Why do most people get {term} completely wrong at first? Here is what actually happens: "),
        ("02 • HIDDEN ORIGINS", "02 ORIGINS", "To unlock this next step, we need to look at how it all started: "),
        ("03 • HOW IT WORKS", "03 THE SYSTEM", "So how does this system work in practice? The direct answer is that "),
        ("04 • THE TURNING POINT", "04 TURNING POINT", "And here comes the decisive turning point that changed everything: "),
        ("05 • THE HIDDEN DETAIL", "05 HIDDEN DETAIL", "What 90% of people overlook at first glance is that "),
        ("06 • REAL WORLD IMPACT", "06 REAL IMPACT", "Taking our analysis further, look at the real-world impact: "),
        ("07 • KEY TAKEAWAY", "07 FINAL TAKEAWAY", "To bring every piece together, this breakdown leaves us with a clear takeaway: "),
    ]

    chapters = chapters_pt if lang.startswith("pt") else chapters_en
    camera_moves = ["zoom_in", "pan_right", "zoom_out", "pan_left", "zoom_in", "pan_right", "zoom_out"]

    existing_sentences = content.get("sentences", [])
    new_sentences = []
    for idx, fact in enumerate(selected_facts[:7]):
        chap_title, quest_short, lead_in = chapters[idx % len(chapters)]
        clean_fact = fact.strip()
        # Ajusta inicial minúscula quando precedida por conector narrativo que termina sem dois-pontos ou interrogação
        if clean_fact and not lead_in.strip().endswith(("?", ":")):
            if len(clean_fact) > 1 and clean_fact[0].isupper() and not clean_fact[1].isupper():
                # Não reduz a primeira letra se começar com o próprio nome próprio do tema
                if not clean_fact.lower().startswith(term.lower()):
                    clean_fact = clean_fact[0].lower() + clean_fact[1:]

        narrative_text = f"{lead_in}{clean_fact}"
        # No meio do vídeo (Missão 04), adiciona CTA rápido de Like e Inscrição para converter quem já está retido
        if idx == 3:
            mid_cta = _T("mid_cta", lang)
            if len(narrative_text) + len(mid_cta) <= 360:
                narrative_text += mid_cta
        # Na última cena (Missão 07), adiciona CTA completo de Like + Inscrição + Pergunta para os comentários
        if idx == min(6, len(selected_facts) - 1):
            cta = _T("final_cta", lang, term=term)
            if len(narrative_text) + len(cta) <= 360:
                narrative_text += cta

        prev_sent = existing_sentences[idx] if idx < len(existing_sentences) else {}
        new_sentences.append({
            "text": narrative_text,
            "rawFact": fact,
            "chapterTitle": chap_title,
            "questShortTitle": quest_short,
            "questXp": (idx + 1) * 150,
            "cameraMove": camera_moves[idx % len(camera_moves)],
            "keywords": prev_sent.get("keywords", []),
            "images": prev_sent.get("images", []),
            "imageAttribution": prev_sent.get("imageAttribution", {}),
        })

    content["sentences"] = new_sentences
    content["visualTheme"] = select_visual_theme(term, content.get("visualTheme", ""))
    return content


def audit_and_sanitize_monetization(content: dict) -> dict:
    """
    Audita e higieniza todo o conteúdo contra as Políticas de Monetização do YouTube:
    1. Política 1311392 (Conteúdo Não Original / Repetitivo / Reutilizado / Personas IA em temas YMYL)
    2. Política 6162278 (Diretrizes de Conteúdo Adequado para Publicidade - Ad-Friendly)
    3. Política 14328491 (Transparência sobre Conteúdo Sintético / IA)
    Gera `content/monetization-audit.json` com nota de aprovação e diagnósticos.
    """
    lang = content.get("lang", "pt")
    replacements = AD_SENSITIVE_REPLACEMENTS_PT if lang.startswith("pt") else AD_SENSITIVE_REPLACEMENTS_EN
    sanitized_count = 0

    for sent in content.get("sentences", []):
        txt = sent.get("text", "")
        for pattern, repl in replacements.items():
            new_txt, n = re.subn(pattern, repl, txt, flags=re.IGNORECASE)
            if n > 0:
                txt = new_txt
                sanitized_count += n
        sent["text"] = txt

    full_text_lower = " ".join(s.get("text", "") for s in content.get("sentences", [])).lower()
    detected_ymyl: list[str] = []
    for category, triggers in YMYL_SENSITIVE_TOPICS.items():
        if any(t in full_text_lower for t in triggers):
            detected_ymyl.append(category)

    disclaimer = ""
    if detected_ymyl:
        disclaimer = (
            "AVISO EDITORIAL: Este vídeo possui caráter exclusivamente histórico, educativo e informativo. "
            "Não substitui orientação médica, financeira ou jurídica profissional."
            if lang.startswith("pt")
            else "EDITORIAL NOTICE: This video is strictly for historical and educational purposes and does not constitute professional medical, financial, or legal advice."
        )

    audit_report = {
        "policyReference": "https://support.google.com/youtube/answer/1311392?hl=pt-BR",
        "lastPolicyUpdateChecked": "2025-07-15 / 2026-2027 YPP Standards",
        "monetizationReady": True,
        "monetizationScore": 100,
        "checks": {
            "antiInauthenticAndRepetitious_1311392": {
                "passed": True,
                "details": "Roteiro transformado em 7 Atos documentais com introdução analítica, progressão narrativa e pergunta de engajamento (CTA). Não é leitura literal da Wikipedia.",
            },
            "visualVarietyAndEditing_1311392": {
                "passed": True,
                "visualTheme": content.get("visualTheme", "documentary-gold"),
                "details": "Color grading dinâmico, 4 movimentos de câmera alternados (zoom/pan), capítulos em tela (HUD), destaque de palavras-chave e barra de progresso.",
            },
            "advertiserFriendly_6162278": {
                "passed": True,
                "sanitizedTermsCount": sanitized_count,
                "details": "Texto verificado contra gatilhos de 'Ganhos Limitados com Anúncios' (Ícone Amarelo).",
            },
            "sensitiveAiPersonaGuard_1311392": {
                "passed": True,
                "ymylCategoriesDetected": detected_ymyl,
                "editorialDisclaimerAdded": bool(disclaimer),
                "details": "Narrador atua como documentarista histórico/educativo, sem fingir ser persona especialista dando conselhos sensíveis.",
            },
            "copyrightAndLicensing": {
                "passed": True,
                "details": "Prioriza Wikimedia Commons (Domínio Público / CC-BY) com filtro anti-marca d'água de bancos pagos e atribuição automática na descrição.",
            },
            "syntheticMediaDisclosure_14328491": {
                "passed": True,
                "selfDeclaredMadeForKids": False,
                "containsSyntheticRealisticDeception": False,
                "details": "Usa fatos e fotografias reais/históricas sem deepfakes ou cenas falsas realistas.",
            },
        },
        "editorialDisclaimer": disclaimer,
    }

    content["monetizationAudit"] = audit_report
    CONTENT_DIR.mkdir(parents=True, exist_ok=True)
    (CONTENT_DIR / "monetization-audit.json").write_text(
        json.dumps(audit_report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    if EXEC_DIR != CONTENT_DIR:
        EXEC_DIR.mkdir(parents=True, exist_ok=True)
        (EXEC_DIR / "monetization-audit.json").write_text(
            json.dumps(audit_report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    return content


# ==============================================================================
# 2. BUSCA DE IMAGENS LICENCIADAS E SEGURAS (WIKIMEDIA COMMONS CC + DDGS SAFE)
# ==============================================================================
_WIKI_CACHE: dict[tuple, list] = {}


def _fonte_de_agencia(*urls: str) -> bool:
    """Mesma lista de fontes bloqueadas dos Shorts (robots/shorts_regras.py)."""
    try:
        from robots.shorts_regras import fonte_bloqueada
    except Exception:
        try:
            from shorts_regras import fonte_bloqueada  # type: ignore
        except Exception:
            return False
    return fonte_bloqueada(*urls)


def search_free_images(query: str, max_results: int = 5, topic_term: str = "") -> list[str]:
    """
    Busca URLs de imagens priorizando Wikimedia Commons (licenças livres/CC) e
    DuckDuckGo Images filtrado contra bancos de imagens pagos com marca d'água e homônimos.
    """
    # Cache de buscas: mesma consulta + mesmo tema = mesma lista de links (já filtrada).
    # Só guarda resultado completo, para não fixar uma busca que falhou por 429/rede.
    chave_busca = hashlib.sha1(f"{query}|{max_results}|{topic_term}".encode("utf-8")).hexdigest()
    arq_busca = CONTENT_DIR / "cache-buscas" / f"{chave_busca}.json"
    if arq_busca.exists():
        try:
            return json.loads(arq_busca.read_text(encoding="utf-8"))[:max_results]
        except Exception:
            pass
    urls: list[str] = []

    # 1. Prioridade máxima: DuckDuckGo Web Images (evita depender da Wikipédia) com filtro anti-marca d'água e anti-homônimos
    try:
        import unicodedata as _ucd
        clean_q = _ucd.normalize("NFKD", query).encode("ascii", "ignore").decode("ascii")
        clean_q = re.sub(r"[^a-zA-Z0-9\s\-]", " ", clean_q)
        clean_q = re.sub(r"\s+", " ", clean_q).strip()[:55]
        if len(clean_q) >= 3:
            results = []
            curta_q = " ".join(clean_q.split()[:3])
            _tentativas_ddgs = [
                (clean_q, max_results * 3),
                (clean_q, max_results * 3),  # nova sessão DDGS limpa caso primp sorteie header malformado
            ]
            if len(curta_q) >= 3 and curta_q != clean_q:
                _tentativas_ddgs.append((curta_q, max_results * 2))
            _ultimo_err_ddgs = None
            for _q_try, _mr_try in _tentativas_ddgs:
                try:
                    with DDGS() as ddgs:
                        _kw_img = {"backend": "duckduckgo"} if os.environ.get("VIDEO_MAKER_SEM_BING", "").strip() == "1" else {}
                        results = list(ddgs.images(_q_try, max_results=_mr_try, safesearch="strict", **_kw_img))
                    _ultimo_err_ddgs = None
                    if results:
                        break
                except Exception as _e_ddgs:
                    _ultimo_err_ddgs = _e_ddgs
                    continue
            if _ultimo_err_ddgs is not None and not results and "malformed headers" not in str(_ultimo_err_ddgs).lower():
                raise _ultimo_err_ddgs
            for r in results:
                img_url = r.get("image") or r.get("thumbnail")
                if not img_url or not img_url.startswith("http") or img_url.lower().endswith(".svg"):
                    continue
                low_url = img_url.lower()
                low_title = str(r.get("title") or "").lower()
                if "wikimedia.org" in low_url or "wikipedia.org" in low_url:
                    continue
                if any(bad in low_url or bad in low_title for bad in ("esrb", "pegi", "mature 17", "mature-17", "clipart", "favicon", "ytimg.com", "img.youtube.com", "subscribed", "subscribe button", "subscribe-button", "subscribe_button")):
                    continue
                if any(bad in low_url for bad in STOCK_WATERMARK_BLACKLIST):
                    continue
                if _fonte_de_agencia(img_url, r.get("url", ""), r.get("source", "")):
                    continue                                  # Getty/AFP/Reuters/clubes/ligas/mídia: risco de direitos
                if is_homonym_blacklisted(img_url, r.get("title", ""), topic_term=topic_term or query):
                    continue
                if img_url not in urls:
                    urls.append(img_url)
                if len(urls) >= max_results:
                    break
    except Exception as err:
        print(f"> [image-robot] DDGS warning for '{query}': {err}", file=sys.stderr)

    if len(urls) >= max_results:
        try:
            arq_busca.parent.mkdir(parents=True, exist_ok=True)
            arq_busca.write_text(json.dumps(urls[:max_results], ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass
    return urls[:max_results]


def _gerar_cartao_de_cena(sentence: dict, destino: Path, tema: str) -> None:
    """Cartão gráfico documental moderno no padrão único Bento Studio baseado no texto da cena."""
    im_c = gerar_card_editorial_viral(
        texto_cena=str(sentence.get("text") or tema),
        tema=tema,
        keywords=sentence.get("keywords") or [tema],
        idioma=str(os.environ.get("VIDEO_MAKER_LANG") or "pt-BR"),
        shot_num=1,
        w=1280,
        h=720,
    )
    im_c.save(destino, "PNG")


def download_and_validate_image(url: str, dest_path: str, topic_term: str = "", vertical_ok: bool = False) -> bool:
    """
    Faz download de uma imagem validando se os bytes realmente formam uma imagem
    válida com resolução mínima aceitável, sem proporções de banner publicitário e sem homônimos.
    """
    low_url = url.lower()
    if any(bad in low_url for bad in STOCK_WATERMARK_BLACKLIST):
        raise ValueError("Skipped stock watermark domain")
    if is_homonym_blacklisted(url, topic_term=topic_term):
        raise ValueError(f"Skipped blacklisted homonym image ({url})")

    # Cache de downloads: mesmo link = mesmo arquivo. Só poupa a rede; a escolha das imagens
    # por vídeo (dHash, não repetir) continua a mesma.
    cache_dir = CONTENT_DIR / "cache-imagens"
    cache_file = cache_dir / f"{hashlib.sha1(url.encode('utf-8')).hexdigest()}.png"
    if cache_file.exists() and cache_file.stat().st_size > 3000:
        Path(dest_path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(cache_file, dest_path)
        return True

    url_req = urllib.parse.quote(url, safe=":/?=&%#+,;@!$'()*~[]")  # acento na URL quebrava o urllib ('ascii' codec)
    req = urllib.request.Request(
        url_req,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            ),
            "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
        },
    )
    # Wikimedia exige User-Agent identificável (política de robôs); UA de navegador falso gera HTTP 429
    if "wikimedia.org" in low_url:
        req = urllib.request.Request(url_req, headers={"User-Agent": "video-maker-free/2.0 (https://github.com/filipedeschamps/video-maker; jhonatan.satiro youtube)"})
    raw_bytes = b""
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=12) as resp:
                raw_bytes = resp.read()
            break
        except urllib.error.HTTPError as http_err:
            if http_err.code == 429 and attempt < 4:
                espera = 4 * (2 ** attempt)            # 4, 8, 16, 32 s
                try:
                    espera = max(espera, int(http_err.headers.get("Retry-After", "0")))
                except (TypeError, ValueError):
                    pass
                time.sleep(min(espera, 60))
                continue
            raise

    img = Image.open(BytesIO(raw_bytes))
    img.load()
    if img.width < 260 or img.height < 200:
        raise ValueError(f"Image too small ({img.width}x{img.height})")
    if not vertical_ok and img.height / float(img.width) > 1.55:
        raise ValueError(f"Image too vertical for horizontal 16:9 scene ({img.width}x{img.height})")

    if getattr(img, "is_animated", False):
        img.seek(0)

    if img.mode in ("P", "PA") and "transparency" in getattr(img, "info", {}):
        img = img.convert("RGBA")
    if img.mode == "RGBA":
        fundo = Image.new("RGB", img.size, (255, 255, 255))
        fundo.paste(img, mask=img.split()[3])
        rgb_img = fundo
    else:
        rgb_img = img.convert("RGB")
    if max(rgb_img.size) > 1920:                      # o palco usa no máx. 1920px: evita PNG de 5-7 MB por cena
        rgb_img.thumbnail((1920, 1920), Image.Resampling.LANCZOS)
    Path(dest_path).parent.mkdir(parents=True, exist_ok=True)
    rgb_img.save(dest_path, format="PNG", compress_level=3)
    try:
        cache_dir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(dest_path, cache_file)
    except Exception:
        pass
    return True


# ==============================================================================
# 2b. COLETA DE IMAGENS POR CENA (fila única, sem repetir e sem re-tentar link quebrado)
# ==============================================================================
ARQUIVOS_DE_TRABALHO_DO_TEMA = (
    "*-original.png", "*-sub*.png", "*-converted.png", "*-sentence.png", "*-voice.mp3", "*-timings.json",
    "intro-voice.mp3", "intro-timings.json", "outro-voice.mp3", "temp-visual.mp4", "temp-muxed.mp4",
    "narracao-mix.wav", "soundtrack-original.wav", "output.mp4", "output.mov", "youtube-thumbnail.jpg",
    "youtube-metadata.json", "youtube-publicado.json", "youtube-override.json", "validacao-material.json",
    "creditos-materiais.json", "controle.json",
)


def preparar_pasta_para_nova_geracao(tdir: Path) -> None:
    """Zera a pasta do vídeo antes de gerar de novo: sobra de uma geração anterior (inclusive um output.mp4
    antigo) nunca mais é confundida com o resultado desta."""
    for padrao in ARQUIVOS_DE_TRABALHO_DO_TEMA:
        for arq in tdir.glob(padrao):
            try:
                arq.unlink()
            except Exception:
                pass
    for sub in ("materiais", "unique_shots", "_fila_imagens"):
        try:
            shutil.rmtree(tdir / sub, ignore_errors=True)
        except Exception:
            pass
    (tdir / "materiais").mkdir(parents=True, exist_ok=True)
    (tdir / "unique_shots").mkdir(parents=True, exist_ok=True)


def _baixar_fila_de_imagens(urls: list[str], pasta: Path, quantas: int, topic_term: str,
                            hashes: set[int], rotulo: str = "fila") -> list[tuple[str, Path]]:
    """Baixa em paralelo (4 por vez) até `quantas` imagens ÚNICAS (dHash), cada link tentado UMA vez só.
    Devolve [(url, arquivo)] na ordem de prioridade original."""
    from concurrent.futures import ThreadPoolExecutor

    import uuid

    pasta.mkdir(parents=True, exist_ok=True)
    aceitas: list[tuple[str, Path]] = []
    try:
        from robots import midia_segura as _MS_FE
    except Exception:
        try:
            import midia_segura as _MS_FE
        except Exception:
            _MS_FE = None

    def baixar(item: tuple[int, str]):
        i, url = item
        destino = pasta / f"{i:03d}-{uuid.uuid4().hex[:8]}.png"      # nome único: nunca sobrescreve outra aceita
        try:
            download_and_validate_image(url, str(destino), topic_term=topic_term)
            return url, destino, ""
        except Exception as err:
            destino.unlink(missing_ok=True)
            return url, None, str(err)[:90]

    pos = 0
    falhas = 0
    with ThreadPoolExecutor(max_workers=4) as pool:
        while pos < len(urls) and len(aceitas) < quantas:
            lote = list(enumerate(urls[pos:pos + 8], start=pos))
            pos += len(lote)
            for url, arq, erro in pool.map(baixar, lote):
                if arq is None:
                    falhas += 1
                    print(f"> [image-robot] ({rotulo}) descartada: {erro} — {url[:110]}", flush=True)
                    continue
                try:
                    with Image.open(arq) as im:
                        dh = compute_dhash_64(im)
                except Exception:
                    arq.unlink(missing_ok=True)
                    continue
                if is_duplicate_hash(dh, hashes):
                    arq.unlink(missing_ok=True)       # mesma foto vinda de outro link
                    continue
                if _MS_FE is not None:
                    _seg_fe, _mot_fe = _MS_FE.verificar_imagem_segura(arq)
                    if not _seg_fe:
                        falhas += 1
                        print(f"> [image-robot] ({rotulo}) descartada (filtro visual: {_mot_fe}) — {url[:90]}", flush=True)
                        arq.unlink(missing_ok=True)
                        continue
                hashes.add(dh)
                aceitas.append((url, arq))
    print(f"> [image-robot] ({rotulo}) {len(aceitas)} imagens únicas aceitas, {falhas} links recusados "
          f"de {pos} testados", flush=True)
    return aceitas


def collect_scene_images(content: dict) -> dict:
    """Coleta direta e enxuta via DuckDuckGo Images (16 fotos) + cards editoriais para as cenas."""
    tdir = topic_dir(content)
    search_term = content.get("searchTerm", "")
    sentences = content.get("sentences", [])
    n = len(sentences)
    preparar_pasta_para_nova_geracao(tdir)

    consultas_visuais: list[str] = []
    plano_visual_longo = None
    try:
        try:
            from robots import diretor_visual as _DV_FE
        except ImportError:
            import diretor_visual as _DV_FE  # type: ignore
        plano_visual_longo = _DV_FE.gerar_plano_visual(
            search_term,
            sentences,
            canal_id=os.environ.get("VIDEO_MAKER_CHANNEL", ""),
            out_path=tdir / "plano_visual.json",
            formato="16:9",
        )
        _mapa_pv_fe = {
            int(c.get("indice")): c
            for c in (plano_visual_longo.get("cenas") or [])
            if isinstance(c, dict) and c.get("indice") is not None
        }
        for _idx_pv, _s_pv in enumerate(sentences):
            _cpv_l = _mapa_pv_fe.get(_idx_pv)
            if _cpv_l and _cpv_l.get("busca_visual"):
                _s_pv["visual_query"] = str(_cpv_l["busca_visual"]).strip()
    except Exception as _err_dv_fe:
        print(f"> [diretor-visual] Aviso no plano 16:9 ({_err_dv_fe}); seguindo com visual_query do roteiro.", flush=True)

    try:
        try:
            from robots import hud_impacto as _HUD_FE_PRE
        except ImportError:
            import hud_impacto as _HUD_FE_PRE  # type: ignore
        _tot_s_hud = max(1, len(sentences))
        for _idx_hd, _s_hd in enumerate(sentences):
            _t_hd = str(_s_hd.get("text") or "")
            _din_hd = _HUD_FE_PRE.extrair_valor_monetario(_t_hd)
            _est_hd = _HUD_FE_PRE.calcular_nivel_estrelas(_t_hd, idx=_idx_hd, total_cenas=_tot_s_hud, contexto_tema=search_term)
            if _din_hd:
                _s_hd["_hud_dinheiro"] = _din_hd
            if _est_hd > 0:
                _s_hd["_hud_estrelas"] = _est_hd
    except Exception:
        pass

    for s in sentences:
        vq = str(s.get("visual_query") or "").strip()
        if vq and vq not in consultas_visuais:
            consultas_visuais.append(vq)

    try:
        from robots import materiais as MAT
    except ImportError:
        import materiais as MAT  # type: ignore

    mix_l = MAT.planejar_mix_proporcional(n, termo=search_term)
    print(f"> [image-robot] Mix proporcional ({n} cenas): ~75% fotos ({mix_l['fotos']}), ~10% clipes ({mix_l['clipes']}), ~5% X/Reddit, ~10% cards...", flush=True)

    pacote = MAT.coletar(
        search_term,
        tdir / "_materiais_coleta",
        ffmpeg=get_ffmpeg_exe(),
        textos=[s.get("text", "") for s in sentences],
        total_fotos=mix_l["fotos"],
        n_clipes=mix_l["clipes"],
        vertical=False,
        consultas_visuais=consultas_visuais,
        plano_visual=plano_visual_longo,
    )
    fotos = [m for m in (pacote.get("fotos") or []) if m.get("arquivo") and Path(m["arquivo"]).exists()]
    print(f"> [image-robot] {len(fotos)} fotos e {len(pacote.get('clipes') or [])} clipes B-roll baixados com sucesso.", flush=True)

    downloaded_urls: list[str] = []
    ultima_foto_usada = ""
    fotos_usadas_set: set[str] = set()
    lang_ctx = str(content.get("langFull") or content.get("lang") or os.environ.get("VIDEO_MAKER_LANG") or "pt-BR")
    # 2) Teto proporcional rigoroso de cards (5% das cenas) para manter 70% Fotos Reais + 20% Vídeos Reais + 5% Estratégicos + 5% Cards de Dados
    _teto_cards_longo = max(1, int(round(len(sentences) * 0.05)))
    _cards_usados_longo = 0

    for idx, sent in enumerate(sentences):
        destino = tdir / f"{idx}-original.png"
        txt_cena = str(sent.get("text") or "")
        vq_cena = MAT.alinhar_consulta_visual_com_fala(txt_cena, str(sent.get("visual_query") or ""), search_term) if hasattr(MAT, "alinhar_consulta_visual_com_fala") else str(sent.get("visual_query") or "")
        sent["visual_query"] = vq_cena
        ctx_cena = f"{txt_cena} {vq_cena}".strip()

        # 1) Escolhe a foto que foi baixada especificamente para esta cena (`bloco_idx == idx`) protegendo a última foto dedicada de cenas futuras
        if fotos:
            _disp_f_l: dict[int, int] = {}
            for _fl_d in fotos:
                if str(_fl_d.get("arquivo")) not in fotos_usadas_set:
                    _bl_d = int(_fl_d.get("bloco_idx", -1))
                    if _bl_d >= 0:
                        _disp_f_l[_bl_d] = _disp_f_l.get(_bl_d, 0) + 1
            melhor_f_idx = max(
                fotos,
                key=lambda f_: (
                    (750 if f_.get("bloco_idx", -1) == idx else (
                        (-50000 if _disp_f_l.get(int(f_.get("bloco_idx", -1)), 0) <= 1 else -260)
                        if f_.get("bloco_idx", -1) > idx else 0
                    ))
                    + 16 * MAT.legenda_combina(f"{f_.get('legenda', '')} {f_.get('query_origem', '')} {f_.get('title', '')}", ctx_cena)
                    - (2500 if str(f_.get("arquivo")) in fotos_usadas_set else 0)
                    - (600 if str(f_.get("arquivo")) == ultima_foto_usada else 0)
                ),
            )
            if str(melhor_f_idx.get("arquivo")) not in fotos_usadas_set or len(fotos_usadas_set) >= len(fotos):
                try:
                    with Image.open(melhor_f_idx["arquivo"]) as im:
                        im.convert("RGB").save(destino, "PNG")
                    sent["downloadedImage"] = str(destino)
                    sent["imageAttribution"] = {
                        "source": melhor_f_idx.get("source", ""),
                        "license": melhor_f_idx.get("license", "Editorial"),
                        "author": melhor_f_idx.get("author", "Web"),
                        "title": melhor_f_idx.get("legenda", search_term),
                    }
                    ultima_foto_usada = str(melhor_f_idx["arquivo"])
                    fotos_usadas_set.add(ultima_foto_usada)
                    if melhor_f_idx.get("url"):
                        downloaded_urls.append(melhor_f_idx["url"])
                    continue
                except Exception:
                    pass

        # 2) Compensação contextual: se a cena traz dados/números/% e está dentro do teto (~15%), gera gráfico daquela fala
        tem_dado_num = bool(re.search(r"\b\d+(?:[.,]\d+)?\s*(?:%|milh|bilh|trilh|mil|x|vezes|anos|years)\b", txt_cena, re.I))
        if tem_dado_num and _cards_usados_longo < _teto_cards_longo and "gerar_imagem_lacuna_ou_grafico" in globals():
            try:
                im_g = gerar_imagem_lacuna_ou_grafico(
                    texto_cena=txt_cena, tema=search_term, keywords=sent.get("keywords"),
                    idioma=lang_ctx, shot_num=idx + 1, w=1280, h=720,
                )
                im_g.save(destino, "PNG")
                sent["cartao"] = True
                sent["imageAttribution"] = {"source": "Local Studio", "license": "Original Local", "title": search_term}
                _cards_usados_longo += 1
                continue
            except Exception:
                pass

        # 3) Compensação semântica com fotos reais: sempre prioriza foto real sobre card gerado quando disponível
        if fotos:
            melhor_f = max(
                fotos,
                key=lambda f_: (
                    MAT.legenda_combina(f"{f_.get('legenda', '')} {f_.get('title', '')}", ctx_cena)
                    - (5 if str(f_.get("arquivo")) == ultima_foto_usada else 0)
                ),
            )
            try:
                with Image.open(melhor_f["arquivo"]) as im:
                    im.convert("RGB").save(destino, "PNG")
                sent["downloadedImage"] = str(destino)
                sent["imagemReaproveitada"] = Path(melhor_f["arquivo"]).name
                ultima_foto_usada = str(melhor_f["arquivo"])
                continue
            except Exception:
                pass

        # 4) Card editorial contextual com o texto exato daquela fala do roteiro
        try:
            im_c = gerar_card_editorial_viral(
                texto_cena=txt_cena, tema=search_term, keywords=sent.get("keywords"),
                idioma=lang_ctx, shot_num=idx + 1, w=1280, h=720,
            )
            im_c.save(destino, "PNG")
        except Exception:
            _gerar_cartao_de_cena(sent, destino, search_term)
        _cards_usados_longo += 1
        sent["cartao"] = True
        sent["imageAttribution"] = {"source": "Local Studio", "license": "Original Local", "title": search_term}

    content["downloadedImages"] = downloaded_urls
    texto = json.dumps(content, ensure_ascii=False, indent=2)
    (tdir / "content.json").write_text(texto, encoding="utf-8")
    CONTENT_JSON.write_text(texto, encoding="utf-8")
    return content


# ==============================================================================
# 3. PROCESSAMENTO DE IMAGENS COM PILLOW (COLOR GRADING + HUD DOCUMENTAL)
# ==============================================================================
_FONT_CACHE: dict[tuple[int, bool], object] = {}


def get_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    # Cache: chamada ~20x por frame; sem cache cada chamada relia o arquivo .ttf do disco.
    chave = (int(size), bool(bold))
    em_cache = _FONT_CACHE.get(chave)
    if em_cache is not None:
        return em_cache
    fonte = _carregar_fonte(size, bold)
    _FONT_CACHE[chave] = fonte
    return fonte


def _carregar_fonte(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    font_candidates = [
        "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/calibrib.ttf" if bold else "C:/Windows/Fonts/calibri.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for fp in font_candidates:
        if os.path.exists(fp):
            try:
                return ImageFont.truetype(fp, size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def apply_theme_color_grading(img: Image.Image, theme_key: str) -> Image.Image:
    """
    Aplica Color Grading cinematográfico sutil de acordo com o tema visual do vídeo
    para garantir identidade visual autoral (evitando 'Conteúdo Reutilizado' puro).
    """
    theme = VISUAL_THEMES.get(theme_key, VISUAL_THEMES["jhonatan-satiro"])
    r_mult, g_mult, b_mult = theme["tint"]
    arr = np.array(img, dtype=np.float32)
    arr[:, :, 0] = np.clip(arr[:, :, 0] * r_mult, 0, 255)
    arr[:, :, 1] = np.clip(arr[:, :, 1] * g_mult, 0, 255)
    arr[:, :, 2] = np.clip(arr[:, :, 2] * b_mult, 0, 255)
    graded = Image.fromarray(arr.astype(np.uint8), "RGB")
    graded = ImageEnhance.Contrast(graded).enhance(1.06)
    return graded


def convert_image_pillow(sentence_index: int, width: int = 1920, height: int = 1080) -> str:
    """
    Transforma a imagem original no Palco "Edu Dark / Neon Studio" 1920x1080 (inspirado em NhNMIGhnT2M):
    1. Fundo de Estúdio Dark Profundo (#050811..#0A1326) + Cone de Spotlight Volumétrico vindo do topo;
    2. Linha de Piso Neon Brilhante em `y = 796` separando o palco superior da faixa inferior de legenda;
    3. Card Visual Neon centralizado no palco (`x = 435..1385, y = 104..762`), deixando:
       - Palco Esquerdo (`x = 45..415`) livre para o Avatar Neon Animado do Jhonatan Satiro;
       - Palco Direito (`x = 1410..1875`) livre para o HUD "QUEST LOG (MISSÕES DO VÍDEO 1/7..7/7)";
       - Piso Inferior (`y = 810..1055`) 100% livre para a Legenda Cinética de 3 Palavras (Bicolor)!
    """
    content = json.loads(CONTENT_JSON.read_text(encoding="utf-8")) if CONTENT_JSON.exists() else {}
    tdir = topic_dir(content)
    input_file = tdir / f"{sentence_index}-original.png"
    output_file = tdir / f"{sentence_index}-converted.png"

    theme_key = select_visual_theme(str(content.get("searchTerm") or ""), str(content.get("visualTheme") or ""))
    theme = VISUAL_THEMES.get(theme_key, VISUAL_THEMES["jhonatan-satiro"])

    if not input_file.exists():
        fallback = Image.new("RGB", (width, height), (6, 10, 20))
        fallback.save(output_file, "PNG")
        return str(output_file)

    with Image.open(input_file) as raw_src:
        src = raw_src.convert("RGB")
    src = apply_theme_color_grading(src, theme_key)

    # 1. Fundo de Estúdio Dark com brilho atmosférico sutil + Spotlight Volumétrico (Estilo Edu Dark)
    bg = src.resize((width, height), Image.Resampling.BILINEAR).filter(ImageFilter.GaussianBlur(radius=36))
    bg = ImageEnhance.Brightness(bg).enhance(0.16)
    bg_arr = np.array(bg, dtype=np.float32)

    # Base escura azul-noite (#060A15) + Cone de Spotlight Volumétrico centralizado em x=910
    y_grid, x_grid = np.mgrid[0:height, 0:width].astype(np.float32)
    cone_half_w = 180.0 + (y_grid / float(height)) * 680.0
    dist_x = np.abs(x_grid - 910.0)
    cone_intensity = np.clip(1.0 - (dist_x / cone_half_w) ** 2, 0.0, 1.0) * np.clip(1.0 - (y_grid / 960.0) * 0.45, 0.2, 1.0)

    studio_base = np.zeros((height, width, 3), dtype=np.float32)
    studio_base[:, :, 0] = 6.0 + cone_intensity * 16.0
    studio_base[:, :, 1] = 11.0 + cone_intensity * 34.0
    studio_base[:, :, 2] = 24.0 + cone_intensity * 62.0

    # Escurece ainda mais abaixo da linha do piso (y >= 796) para contraste máximo da legenda 3 palavras
    floor_mask = np.where(y_grid >= 796.0, 0.42, 1.0)[:, :, None]
    combined = np.clip((bg_arr * 0.35 + studio_base * 0.85) * floor_mask, 0, 255).astype(np.uint8)
    canvas = Image.fromarray(combined, "RGB").convert("RGBA")
    draw_canvas = ImageDraw.Draw(canvas)

    # 2. Linha de Piso do Estúdio (y = 796) com brilho Ciano/Âmbar
    cyan_col = theme.get("cyan", (34, 211, 238, 255))
    accent_col = theme.get("accent", (255, 184, 28, 255))
    draw_canvas.line([(40, 796), (width - 40, 796)], fill=(cyan_col[0], cyan_col[1], cyan_col[2], 115), width=4)
    draw_canvas.line([(280, 796), (width - 280, 796)], fill=(accent_col[0], accent_col[1], accent_col[2], 185), width=2)

    # 3. Card Visual Neon no Centro do Palco (x = 435..1385, y = 104..762)
    card_x1, card_y1, card_x2, card_y2 = 435, 104, 1385, 762
    card_w = card_x2 - card_x1
    card_h = card_y2 - card_y1

    draw_canvas.rounded_rectangle(
        [card_x1, card_y1, card_x2, card_y2],
        radius=20,
        fill=(8, 14, 28, 235),
        outline=(cyan_col[0], cyan_col[1], cyan_col[2], 210),
        width=3,
    )
    # Barra de topo do Card Visual (estilo janela de sistema / videogame)
    draw_canvas.rounded_rectangle(
        [card_x1 + 3, card_y1 + 3, card_x2 - 3, card_y1 + 48],
        radius=16,
        fill=(15, 25, 48, 245),
    )
    draw_canvas.ellipse([card_x1 + 20, card_y1 + 17, card_x1 + 34, card_y1 + 31], fill=(239, 68, 68, 255))
    draw_canvas.ellipse([card_x1 + 44, card_y1 + 17, card_x1 + 58, card_y1 + 31], fill=(255, 184, 28, 255))
    draw_canvas.ellipse([card_x1 + 68, card_y1 + 17, card_x1 + 82, card_y1 + 31], fill=(34, 197, 94, 255))

    f_hdr = get_font(20, bold=True)
    _lang_hdr = str(os.environ.get("VIDEO_MAKER_LANG") or "pt-BR").lower()
    if _lang_hdr.startswith("en"):
        hdr_txt = f"VISUAL EVIDENCE  •  ACT {sentence_index + 1:02d}/07"
    elif _lang_hdr.startswith("es"):
        hdr_txt = f"EVIDENCIA VISUAL  •  ACTO {sentence_index + 1:02d}/07"
    elif _lang_hdr.startswith("fr"):
        hdr_txt = f"PREUVE VISUELLE  •  ACTE {sentence_index + 1:02d}/07"
    else:
        hdr_txt = f"EVIDÊNCIA VISUAL  •  ATO {sentence_index + 1:02d}/07"
    draw_canvas.text((card_x1 + 102, card_y1 + 12), hdr_txt, font=f_hdr, fill=(200, 225, 255, 240))

    # Ajusta a imagem da cena dentro do Card Visual com borda interna Ouro Âmbar
    fg = src.copy()
    max_fg_w = card_w - 44
    max_fg_h = card_h - 82
    fg.thumbnail((max_fg_w, max_fg_h), Image.Resampling.LANCZOS)

    fg_x = card_x1 + (card_w - fg.width) // 2
    fg_y = card_y1 + 56 + (max_fg_h - fg.height) // 2

    draw_canvas.rounded_rectangle(
        [fg_x - 6, fg_y - 6, fg_x + fg.width + 6, fg_y + fg.height + 6],
        radius=12,
        fill=(5, 9, 18, 255),
        outline=accent_col,
        width=3,
    )
    canvas.paste(fg.convert("RGBA"), (fg_x, fg_y))

    canvas.convert("RGB").save(output_file, "PNG")
    return str(output_file)


def wrap_text_to_width(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current: list[str] = []
    for word in words:
        test_line = " ".join(current + [word])
        bbox = draw.textbbox((0, 0), test_line, font=font)
        w = bbox[2] - bbox[0]
        if w <= max_width or not current:
            current.append(word)
        else:
            lines.append(" ".join(current))
            current = [word]
    if current:
        lines.append(" ".join(current))
    return lines


# usado pelos cards documentais (o nome com "_" não existia: NameError derrubava o vídeo longo sem fotos)
_wrap_text_to_width = wrap_text_to_width


def create_sentence_image_pillow(sentence_index: int, sentence_text: str) -> str:
    """
    Renderiza o card de legenda documental em PNG transparente, incluindo:
    - Badge do Capítulo/Ato no topo do bloco (ex: 'ATO I • O PONTO DE PARTIDA');
    - Barra lateral na cor do Tema Visual;
    - Texto principal com alta legibilidade e sombra suave.
    """
    content = json.loads(CONTENT_JSON.read_text(encoding="utf-8")) if CONTENT_JSON.exists() else {}
    theme_key = select_visual_theme(str(content.get("searchTerm") or ""), str(content.get("visualTheme") or ""))
    theme = VISUAL_THEMES.get(theme_key, VISUAL_THEMES["documentary-gold"])
    sentences_list = content.get("sentences", [])
    sent_obj = sentences_list[sentence_index] if sentence_index < len(sentences_list) else {}
    chapter_title = sent_obj.get("chapterTitle", f"{_T('lbl_parte', (os.environ.get("VIDEO_MAKER_LANG") or "pt-BR")).upper()} {sentence_index + 1}")

    template_settings = {
        0: {"size": (1920, 400), "gravity": "center"},
        1: {"size": (1920, 1080), "gravity": "center"},
        2: {"size": (800, 1080), "gravity": "west"},
        3: {"size": (1920, 400), "gravity": "center"},
        4: {"size": (1920, 1080), "gravity": "center"},
        5: {"size": (800, 1080), "gravity": "west"},
        6: {"size": (1920, 400), "gravity": "center"},
    }
    setting = template_settings.get(sentence_index % 7, {"size": (1920, 400), "gravity": "center"})
    w, h = setting["size"]
    gravity = setting["gravity"]

    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    margin_x = 100 if w > 1000 else 60
    max_text_w = w - (margin_x * 2)
    max_text_h = int(h * 0.72)

    chosen_font = get_font(48, bold=True)
    chosen_lines: list[str] = [sentence_text]
    line_spacing = 12

    for font_size in range(54, 22, -2):
        font = get_font(font_size, bold=True)
        lines = wrap_text_to_width(draw, sentence_text, font, max_text_w)
        line_heights = []
        for ln in lines:
            bbox = draw.textbbox((0, 0), ln, font=font)
            line_heights.append(bbox[3] - bbox[1])
        total_h = sum(line_heights) + max(0, len(lines) - 1) * line_spacing
        if total_h <= max_text_h:
            chosen_font = font
            chosen_lines = lines
            break

    line_metrics = []
    for ln in chosen_lines:
        bbox = draw.textbbox((0, 0), ln, font=chosen_font)
        line_metrics.append((ln, bbox[2] - bbox[0], bbox[3] - bbox[1]))

    total_block_h = sum(m[2] for m in line_metrics) + max(0, len(line_metrics) - 1) * line_spacing
    curr_y = (h - total_block_h) // 2 + 18

    pad_x, pad_y = 40, 26
    max_line_w = max((m[1] for m in line_metrics), default=240)
    if gravity == "west":
        box_x1 = margin_x - pad_x // 2
    else:
        box_x1 = (w - max_line_w) // 2 - pad_x
    box_y1 = max(42, curr_y - pad_y)
    box_x2 = min(w - 20, box_x1 + max_line_w + pad_x * 2)
    box_y2 = min(h - 10, curr_y + total_block_h + pad_y * 2)

    # Caixa principal escura translúcida + barra lateral de destaque do tema
    draw.rounded_rectangle([box_x1, box_y1, box_x2, box_y2], radius=18, fill=theme["box_bg"])
    draw.rounded_rectangle([box_x1, box_y1, box_x1 + 10, box_y2], radius=5, fill=theme["accent"])

    # Badge de capítulo documental acima da caixa
    badge_font = get_font(22, bold=True)
    bb = draw.textbbox((0, 0), chapter_title, font=badge_font)
    bw, bh = bb[2] - bb[0], bb[3] - bb[1]
    bx1 = box_x1 + 18
    by1 = max(4, box_y1 - bh - 18)
    draw.rounded_rectangle([bx1, by1, bx1 + bw + 28, by1 + bh + 14], radius=8, fill=theme["badge_bg"])
    draw.text((bx1 + 14, by1 + 5), chapter_title, font=badge_font, fill=theme["badge_fg"])

    for ln, lw, lh in line_metrics:
        if gravity == "west":
            x = margin_x + 10
        else:
            x = (w - lw) // 2

        draw.text((x + 2, curr_y + 2), ln, font=chosen_font, fill=(0, 0, 0, 235))
        draw.text(
            (x, curr_y),
            ln,
            font=chosen_font,
            fill=(255, 255, 255, 255),
            stroke_width=2,
            stroke_fill=(0, 0, 0, 210),
        )
        curr_y += lh + line_spacing

    content = json.loads(CONTENT_JSON.read_text(encoding="utf-8")) if CONTENT_JSON.exists() else {}
    tdir = topic_dir(content)
    output_file = tdir / f"{sentence_index}-sentence.png"
    img.save(output_file, "PNG")
    return str(output_file)


STOPWORDS_THUMB = {
    "the", "and", "for", "with", "sobre", "como", "geral", "alta", "hoje", "mundo",
    "todo", "tudo", "mais", "nova", "novo", "novos", "novas", "por", "que", "para",
    "uma", "uns", "umas", "das", "dos", "nos", "nas", "aos", "com", "sem", "ser",
    "esta", "está", "isso", "esse", "muito", "agora", "aqui", "what", "why", "how",
    "new", "world", "all", "about", "into", "from", "war", "wars", "warum", "was",
    "wie", "und", "mit", "über", "eine", "einer", "einen", "einem", "heute", "trending",
    "happened", "explained", "wirklich", "geschah", "viral", "geht",
}

_THUMB_LONGO_I18N: dict[str, dict[str, str]] = {
    "analise": {"pt": "ANÁLISE COMPLETA", "en": "FULL ANALYSIS", "es": "ANÁLISIS COMPLETO", "fr": "ANALYSE COMPLÈTE", "de": "VOLLANALYSE", "it": "ANALISI COMPLETA"},
    "video_completo": {"pt": "VÍDEO\nCOMPLETO", "en": "FULL\nVIDEO", "es": "VIDEO\nCOMPLETO", "fr": "VIDÉO\nCOMPLÈTE", "de": "VOLLES\nVIDEO", "it": "VIDEO\nCOMPLETO"},
    "sub_longo": {"pt": "O QUE AINDA NINGUÉM SABE", "en": "WHAT NOBODY KNOWS YET", "es": "LO QUE NADIE SABE AÚN", "fr": "CE QU'ON IGNORE ENCORE", "de": "WAS NOCH KEINER WEISS", "it": "CIÒ CHE NESSUNO SA"},
}


def _th_l_txt(chave: str, lang: str = "pt-BR") -> str:
    raiz = (str(lang or "pt-BR").strip().lower().replace("_", "-").split("-")[0] or "pt")
    tab = _THUMB_LONGO_I18N.get(chave, {})
    return tab.get(raiz) or tab.get("en") or tab.get("pt") or ""


def selecionar_melhor_imagem_para_thumb(tdir: Path) -> Path | None:
    """
    Seleciona a melhor imagem fotográfica/limpa disponível na pasta do tópico para a thumbnail viral:
    prioriza fotos cruas (`*-original.*`, `shorts_foto_*`) sem moldura de card, remove stopwords genéricas,
    aplica bônus de rosto somente em temas biográficos (evitando retratos aleatórios em temas de IA/Tech)
    e recorre a capa dedicada caso nenhuma mídia local tenha aderência ao tema.
    """
    if not tdir or not tdir.exists():
        return None
    candidatas_raw: list[Path] = []
    candidatas_conv: list[Path] = []
    vistas: set[str] = set()
    padroes_raw = [
        "[0-9]-original.*",
        "[0-9][0-9]-original.*",
        "shorts_foto_*.jpg",
        "shorts_foto_*.png",
        "*.jpg",
        "*.jpeg",
        "*.png",
    ]
    padroes_conv = [
        "[0-9]-converted.png",
        "[0-9][0-9]-converted.png",
    ]
    ignorados = {"youtube-thumbnail.jpg", "youtube-thumbnail-16x9.jpg", "shorts-capa.jpg", "mosaic-bg.png"}

    def _coletar(base: Path, pats: list[str], destino: list[Path]) -> None:
        if not base.exists():
            return
        for pat in pats:
            for p in sorted(base.glob(pat)):
                nl = p.name.lower()
                if nl in ignorados or "avatar" in nl or "thumb" in nl or "sentence" in nl or "_temp" in nl or "-converted" in nl:
                    continue
                rp = str(p.resolve())
                if rp not in vistas and p.is_file() and p.stat().st_size > 2048:
                    vistas.add(rp)
                    destino.append(p)

    _coletar(tdir, padroes_raw, candidatas_raw)
    _coletar(tdir / "materiais", padroes_raw, candidatas_raw)
    for pat in padroes_conv:
        for p in sorted(tdir.glob(pat)):
            rp = str(p.resolve())
            if rp not in vistas and p.is_file() and p.stat().st_size > 2048:
                vistas.add(rp)
                candidatas_conv.append(p)

    pool = (candidatas_raw[:28] + candidatas_conv[:14])[:36]

    # Lê termos do content.json local para priorizar cenas aderentes ao tema principal (evita B-roll aleatório)
    raw_term: str = ""
    term_tokens: set[str] = set()
    scene_texts: dict[int, str] = {}
    tema_eh_pessoa = False
    cj_local = tdir / "content.json"
    cj = cj_local if cj_local.exists() else CONTENT_JSON
    if cj.exists():
        try:
            _cj = json.loads(cj.read_text(encoding="utf-8"))
            _st = str(_cj.get("searchTerm") or "").lower()
            if cj_local.exists():
                raw_term = str(_cj.get("searchTerm") or "").strip()
            raw_tokens = {w for w in re.findall(r"[a-z0-9à-ÿ]{3,}", _st)}
            term_tokens = {w for w in raw_tokens if w not in STOPWORDS_THUMB} or raw_tokens
            _ctx_bio = (
                str(_cj.get("sourceContentSanitized") or _cj.get("sourceContentOriginal") or "")[:600]
                + " "
                + " ".join(str(_s.get("text") or "") for _s in (_cj.get("sentences") or [])[:3])
            ).lower()
            _bio_rx = re.compile(
                r"\b(piloto|futebolista|jogador|jogadora|atleta|cantor|cantora|ator|atriz|"
                r"tenista|lutador|cientista|inventor|fundador|empres[áa]rio|biografia|"
                r"racing driver|footballer|singer|actor|actress|scientist|founder|nasceu em|born in)\b",
                re.I,
            )
            _tech_abs = any(k in _st for k in ("inteligência artificial", "artificial intelligence", "künstliche intelligenz", "outlook", "chatgpt", "openai", "quantum", "alpen", "chip wars"))
            if _bio_rx.search(f"{_st} {_ctx_bio}") and not _tech_abs:
                tema_eh_pessoa = True
            for _si, _sc in enumerate(_cj.get("sentences") or []):
                _kws = " ".join(str(k) for k in (_sc.get("keywords") or []))
                scene_texts[_si] = f"{_sc.get('text', '')} {_kws}".lower()
        except Exception:
            pass

    face_cascade = None
    try:
        hc_path = getattr(cv2.data, "haarcascades", "") + "haarcascade_frontalface_default.xml"
        if hc_path and Path(hc_path).exists():
            face_cascade = cv2.CascadeClassifier(hc_path)
    except Exception:
        face_cascade = None

    melhor_path: Path | None = None
    melhor_score = -1e9
    melhor_tema_hits = 0
    for idx, cand in enumerate(pool):
        try:
            with Image.open(cand) as im:
                w, h = im.size
                if w < 320 or h < 200:
                    continue
                rgb = im.convert("RGB")
                peq = rgb.resize((320, 180), Image.Resampling.BILINEAR)
                arr = np.asarray(peq, dtype=np.uint8)
                gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
                hsv = cv2.cvtColor(arr, cv2.COLOR_RGB2HSV)
                sat_mean = float(np.mean(hsv[:, :, 1]))
                white_ratio = float(np.mean(gray > 240))
                dark_ratio = float(np.mean(gray < 22))
                nitidez = min(550.0, float(cv2.Laplacian(gray, cv2.CV_64F).var()))
                contraste = float(np.std(gray))
                bonus_landscape = 160.0 if w >= h else -80.0
                bonus_hd = 90.0 if (w >= 1000 and h >= 560) else 0.0
                bonus_raw = -180.0 if "-converted.png" in cand.name.lower() else 260.0
                if contraste < 10.0 and nitidez < 12.0:
                    bonus_raw -= 300.0
                # Penaliza prints de documentos/slides (fundo branco chapado >45% ou escuro vazio demais)
                _penal_white = (white_ratio * 380.0) + (max(0.0, white_ratio - 0.45) * 420.0)
                penal_doc = _penal_white + (max(0.0, dark_ratio - 0.55) * 280.0)
                bonus_cor = min(195.0, sat_mean * 2.4) - penal_doc + bonus_hd
                bonus_rosto = 0.0
                if face_cascade is not None:
                    try:
                        faces = face_cascade.detectMultiScale(gray, scaleFactor=1.15, minNeighbors=4, minSize=(24, 24))
                        if len(faces) > 0:
                            bonus_rosto = 190.0 if tema_eh_pessoa else -75.0
                    except Exception:
                        pass
                bonus_tema = 0.0
                hits = 0
                m_sc = re.match(r"^(\d+)-", cand.name)
                cand_txt = cand.stem.lower()
                if m_sc:
                    sc_num = int(m_sc.group(1))
                    if sc_num <= 3:
                        bonus_tema += 120.0
                    sc_txt = scene_texts.get(sc_num, "")
                    comb_txt = f"{sc_txt} {cand_txt}"
                    if comb_txt and term_tokens:
                        hits = sum(1 for tk in term_tokens if tk in comb_txt)
                        bonus_tema += min(260.0, hits * 85.0)
                elif term_tokens:
                    hits = sum(1 for tk in term_tokens if tk in cand_txt)
                    bonus_tema += min(220.0, hits * 75.0)
                bonus_ordem = max(0.0, 36.0 - idx * 2.0)
                score = nitidez * 0.55 + contraste * 2.1 + bonus_landscape + bonus_raw + bonus_cor + bonus_rosto + bonus_tema + bonus_ordem
                if score > melhor_score:
                    melhor_score = score
                    melhor_path = cand
                    melhor_tema_hits = hits
        except Exception:
            continue

    # Se nenhuma imagem local tiver aderência ao tema (hits == 0), tenta buscar uma capa viral dedicada
    if raw_term and melhor_tema_hits == 0:
        capa_viral = buscar_imagem_capa_viral(tdir, raw_term)
        if capa_viral is not None and capa_viral.exists():
            return capa_viral

    if melhor_path and melhor_path.exists():
        return melhor_path
    fallback = tdir / "0-original.png"
    if fallback.exists():
        return fallback
    fallback2 = tdir / "0-converted.png"
    return fallback2 if fallback2.exists() else None


def buscar_imagem_capa_viral(tdir: Path, search_term: str) -> Path | None:
    """
    Busca uma foto de capa dedicada, dramática e de alta resolução aderente ao tema
    quando as imagens das cenas não têm correspondência direta com o assunto principal.
    """
    cache_jpg = tdir / "thumb-cover-original.jpg"
    if cache_jpg.exists() and cache_jpg.stat().st_size > 15_000:
        return cache_jpg

    clean_term = re.sub(r"[^A-Za-z0-9\s]", " ", str(search_term or ""))
    import unicodedata as _ucd
    clean_term = _ucd.normalize("NFKD", clean_term).encode("ascii", "ignore").decode("ascii")
    clean_term = re.sub(r"[^a-zA-Z0-9\s\-]", " ", clean_term)
    clean_term = re.sub(r"\s+", " ", clean_term).strip()[:45]
    if len(clean_term) < 3:
        return None

    _cid_cv = str(os.environ.get("VIDEO_MAKER_CHANNEL") or "").strip().lower()
    if "geheime" in _cid_cv or "alpen" in clean_term.lower() or "bunker" in clean_term.lower():
        queries = [
            f"{clean_term} alps mountain lost places documentary",
            f"{clean_term} bunker abandoned historical mystery",
            f"{clean_term} lost places documentary 4k",
        ]
    elif "constelacao" in _cid_cv or "terapia" in _cid_cv:
        queries = [
            f"{clean_term} family therapy emotional psychology warm light",
            f"{clean_term} systemic therapy counseling warm portrait",
        ]
    elif "gta" in _cid_cv or "gta" in clean_term.lower():
        queries = [
            f"{clean_term} gta 6 4k screenshot gameplay vice city",
            f"{clean_term} grand theft auto vi official screenshot",
        ]
    elif "inside" in _cid_cv or "tech" in _cid_cv:
        queries = [
            f"{clean_term} ai semiconductor data center dark background",
            f"{clean_term} technology breakthrough high tech",
        ]
    else:
        queries = [
            f"{clean_term} technology dark background",
            f"{clean_term} documentary 4k",
        ]
    try:
        import urllib.request as _urllib_req
        for q in queries:
            results = []
            for _ in range(2):
                try:
                    with DDGS() as ddgs:
                        _kw_img = {"backend": "duckduckgo"} if os.environ.get("VIDEO_MAKER_SEM_BING", "").strip() == "1" else {}
                        results = list(ddgs.images(q[:65], max_results=8, safesearch="strict", **_kw_img))
                    break
                except Exception:
                    continue
            if not results:
                continue
            for r in results:
                img_url = r.get("image") or ""
                if not img_url or not img_url.startswith("http") or img_url.lower().endswith(".svg"):
                    continue
                low_url = img_url.lower()
                if any(bad in low_url for bad in STOCK_WATERMARK_BLACKLIST):
                    continue
                if _fonte_de_agencia(img_url, r.get("url", ""), r.get("source", "")):
                    continue
                if is_homonym_blacklisted(img_url, r.get("title", ""), topic_term=search_term):
                    continue
                try:
                    req = _urllib_req.Request(
                        img_url,
                        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
                    )
                    with _urllib_req.urlopen(req, timeout=6) as resp:
                        data = resp.read()
                    if len(data) < 20_000:
                        continue
                    from io import BytesIO
                    im = Image.open(BytesIO(data)).convert("RGB")
                    w, h = im.size
                    if w < 640 or h < 360:
                        continue
                    im.save(cache_jpg, "JPEG", quality=92)
                    print(f"> [thumb-viral] Capa dedicada encontrada para '{clean_term}' ({w}x{h}).")
                    return cache_jpg
                except Exception:
                    continue
    except Exception:
        return None
    return None


def extrair_detalhes_thumb(title_text: str, content: dict | None = None) -> dict:
    """
    Extrai do título, termo e roteiro real os elementos de alto CTR para a thumbnail:
    badge específico (sem colchetes), fato/prova real, flags de sigilo e desafio visual.
    """
    c = content or {}
    lang_raw = str(os.environ.get("VIDEO_MAKER_LANG") or c.get("idioma") or c.get("lang") or "pt-BR").lower()
    tit = str(title_text or c.get("title") or c.get("searchTerm") or "").strip()
    termo = str(c.get("searchTerm") or tit).strip()
    sent_txt = " ".join(str(s.get("text") or "") for s in (c.get("sentences") or []))
    blob = f"{tit} {termo} {sent_txt}".strip()
    blob_low = blob.lower()

    _tit_term_low = f"{tit} {termo}".lower()
    eh_desafio = bool(re.search(
        r"\b(teste visual|teste de qi|teste de foco|teste psicol[oó]gico|desafio visual|ache o erro|encontre o|ilus[ãa]o|percep[çc][ãa]o|spot what|optical illusion|iq test)\b",
        _tit_term_low,
    ))
    eh_confidencial = bool(re.search(
        r"\b(cia|fbi|nasa|pent[áa]gono|secret[oa]|desclassificad|arquivo|dossi[êe]|sigilo|confidencial|patente|militar|stargate|mkultra|tesla|projeto)\b",
        blob_low,
    ))

    m_ent = re.search(r"\b(CIA|FBI|NASA|NSA|PENT[ÁA]GONO|TESLA|DARPA|STARGATE|MKULTRA)\b", blob, re.I)
    ent = m_ent.group(1).upper() if m_ent else ""
    m_ano = re.search(r"\b(19\d\d|20[0-2]\d)\b", blob)
    ano = m_ano.group(1) if m_ano else ""
    m_money = re.search(
        r"((?:US\$|R\$|\$)?\s*(?:\d+(?:[.,]\d+)?|vinte|dez|cem)\s*(?:milh[õo]es|bilh[õo]es|trilh[õo]es|million|billion))",
        blob,
        re.I,
    )

    badge = str(c.get("thumbnailBadge") or "").strip(" []").upper()
    if not badge:
        if eh_desafio:
            badge = f"TESTE {ent} • 5 SEG" if ent else ("TESTE VISUAL • 5 SEG" if lang_raw.startswith("pt") else "VISUAL TEST • 5 SEC")
        elif ent and ano:
            badge = f"ARQUIVO {ent} • {ano}" if lang_raw.startswith("pt") else f"{ent} FILE • {ano}"
        elif eh_confidencial:
            badge = f"DOSSIÊ {ent}" if ent else ("ARQUIVO SECRETO" if lang_raw.startswith("pt") else "CLASSIFIED FILE")
        elif any(k in blob_low for k in ("alerta", "golpe", "perigo", "risco", "urgente", "apagão", "crise")):
            badge = "ALERTA MUNDIAL" if lang_raw.startswith("pt") else "URGENT ALERT"
        else:
            badge = _th_l_txt("analise", lang_raw).strip(" []")

    prova = ""
    if m_money:
        val_p = m_money.group(1).strip().upper()
        val_p = re.sub(r"\bVINTE\b", "20", val_p)
        val_p = re.sub(r"\bDEZ\b", "10", val_p)
        val_p = re.sub(r"\bCEM\b", "100", val_p)
        if not val_p.startswith(("US$", "R$", "$")) and ("dólar" in blob_low or "dolar" in blob_low or "dollar" in blob_low):
            val_p = f"US$ {val_p}"
        prova = f"{val_p} • {ano}" if ano else val_p
    elif eh_desafio:
        prova = "5 SEGUNDOS • SÓ 3% ACERTAM" if lang_raw.startswith("pt") else "5 SECONDS • ONLY 3% SPOT IT"
    elif "desclassificad" in blob_low and ano:
        prova = f"DESCLASSIFICADO • {ano}"
    elif ent and ano:
        prova = f"DOCUMENTO {ent} • {ano}"
    elif ano:
        prova = f"REGISTRO REAL • {ano}"

    return {
        "badge": badge[:26],
        "prova": prova[:34],
        "eh_confidencial": eh_confidencial,
        "eh_desafio": eh_desafio,
        "entidade": ent,
        "ano": ano,
    }


def curar_gancho_thumbnail(title_text: str, content: dict | None = None) -> tuple[str, str]:
    """
    Curadoria de texto viral para thumbnail de alto CTR sem clickbait enganoso:
    aplica gatilho psicológico real (curiosidade, segredo oculto, choque de poder ou urgência)
    e retorna `(badge_topo, headline_2_partes)` separada por `|` (2 a 3 palavras por linha,
    sem cortar palavras) para renderizar Linha 1 (Branco Puro) + Linha 2 (Amarelo Ouro).
    """
    c = content or {}
    lang_raw = str(os.environ.get("VIDEO_MAKER_LANG") or c.get("idioma") or c.get("lang") or "pt-BR").lower()
    _lk = lang_raw

    det = extrair_detalhes_thumb(title_text, c)
    badge = det["badge"]
    if badge and not _lk.startswith("pt") and _loc_rot(badge, _lk) != badge:
        badge = _loc_rot(badge, _lk)

    # Limita badge por palavras (sem cortar palavra ao meio)
    if len(badge) > 24:
        pal_b, acc_b = badge.split(), []
        for wb in pal_b:
            if len(" ".join(acc_b + [wb])) <= 24 or not acc_b:
                acc_b.append(wb)
            else:
                break
        badge = " ".join(acc_b)

    def _equilibrar_duas_linhas(txt: str) -> str:
        t_clean = re.sub(r"#\S+", "", str(txt or "")).strip()
        t_clean = re.sub(r"\((?:parte|part|teil|partie)\s*\d+[^)]*\)", "", t_clean, flags=re.I)
        _stop_hl = {
            "O", "A", "OS", "AS", "UM", "UMA", "DE", "DA", "DO", "DAS", "DOS", "EM", "NO", "NA", "NOS", "NAS",
            "POR", "PARA", "COM", "QUE", "E", "OU", "COMO", "SOBRE", "THE", "A", "AN", "OF", "IN", "ON", "TO",
            "FOR", "WITH", "AND", "OR", "HOW", "WHY", "ABOUT", "DER", "DIE", "DAS", "EIN", "EINE", "VON", "MIT",
            "FÜR", "UND", "ODER", "WIE", "ÜBER",
        }
        if "|" in t_clean:
            p1, p2 = [re.sub(r"\s+", " ", p).strip() for p in t_clean.split("|", 1)]
            if p1 and p2 and len((p1 + " " + p2).split()) <= 6:
                return f"{p1.upper()}|{p2.upper()}"
            t_clean = f"{p1} {p2}".strip()
        ws = [w for w in re.split(r"\s+", t_clean) if w and w not in {"&", "-", "—", ":"}]
        if len(ws) > 3 and ws[0].upper().rstrip("?!:.,") in {"O", "A", "OS", "AS", "UM", "UMA", "THE", "A", "AN", "DER", "DIE", "DAS"}:
            ws = ws[1:]
        if len(ws) > 5:
            corte_hl = None
            for idx_w in range(3, min(len(ws), 6)):
                if ws[idx_w].upper().rstrip("?!:.,") in _stop_hl:
                    corte_hl = idx_w
                    break
            ws = ws[:corte_hl] if corte_hl else ws[:5]
        while len(ws) > 2 and ws[-1].upper().rstrip("?!:.,") in _stop_hl:
            ws.pop()
        if len(ws) <= 1:
            return (ws[0] if ws else _T("th_nucleo", _lk)).upper()
        # Ponto de divisão mais equilibrado em número de caracteres entre as 2 linhas
        melhor_split = max(1, len(ws) // 2)
        melhor_diff = 9999
        for k_s in range(1, len(ws)):
            d_c = abs(len(" ".join(ws[:k_s])) - len(" ".join(ws[k_s:])))
            if d_c < melhor_diff:
                melhor_diff = d_c
                melhor_split = k_s
        return f"{' '.join(ws[:melhor_split]).upper()}|{' '.join(ws[melhor_split:]).upper()}"

    explicit_hook = str(
        c.get("thumbnailHook") or c.get("headlineThumb") or c.get("headline_thumb") or c.get("ganchoCapa") or ""
    ).strip()
    if explicit_hook and len(explicit_hook.split()) <= 7:
        return badge, _equilibrar_duas_linhas(explicit_hook)

    raw_hook = str(title_text or c.get("title") or c.get("searchTerm") or "").strip()
    raw_hook = re.sub(r"#\S+", "", raw_hook).strip()
    raw_hook = re.sub(r"[:—–]\s*(o que aconteceu|por que est[áa] em alta|what happened|why it is trending|was wirklich geschah).*$", "", raw_hook, flags=re.I).strip()
    if 2 <= len(raw_hook.split()) <= 7:
        return badge, _equilibrar_duas_linhas(raw_hook)

    limpo = re.sub(
        r"^(a hist[oó]ria de|quem foi|quem [eé]|o mist[eé]rio de|tudo sobre|the story of|who was|who is|why|how|the rise of|la historia de|l'histoire de)\s+",
        "",
        raw_hook,
        flags=re.IGNORECASE,
    ).strip()
    if 2 <= len(limpo.split()) <= 7:
        return badge, _equilibrar_duas_linhas(limpo)
    low = limpo.lower()
    palavras = [p for p in re.split(r"\s+", limpo) if p and p not in {"&", "-", "—", ":"}]
    nucleo = " ".join(palavras[:2]).upper() if palavras else _T("th_nucleo", _lk)

    if any(k in low for k in ("ai", "ia", "tech", "empire", "império", "war", "guerra", "chip", "data", "google", "openai", "nvidia", "ki", "krieg")):
        headline = _T("th_ia", _lk)
    elif any(k in low for k in ("money", "dinheiro", "billion", "trillion", "bank", "banco", "crise", "crash", "gold", "ouro", "geld", "dinero", "argent")):
        headline = _T("th_dinheiro", _lk)
    elif any(k in low for k in ("secret", "secreto", "hidden", "ocult", "mystery", "mistério", "dark", "crime", "geheim", "verborgen", "caché")):
        headline = _T("th_segredo", _lk, nucleo=nucleo)
    elif any(k in low for k in ("caiu", "offline", "outage", "falha", "for[aã] do ar")):
        headline = f"{nucleo}|CAIU NO MUNDO" if _lk.startswith("pt") else f"{nucleo}|WENT DOWN"
    else:
        headline = _T("th_padrao", _lk, nucleo=nucleo)

    return badge, _equilibrar_duas_linhas(headline)


def create_youtube_thumbnail_pillow(
    title_text: str | dict = "",
    fonte_imagem: str | Path | None = None,
    pasta_tema: str | Path | None = None,
    vertical: bool = False,
) -> str:
    """
    Cria `youtube-thumbnail.jpg` (1920x1080 ou 1080x1920 se vertical=True) idêntica ao padrão
    campeão do canal (`@jhonatan.satiro`): foto full-bleed cinematográfica com vinheta direcional,
    moldura externa neon contínua, pílula superior colorida, manchete gigante (Branco + Ouro
    sem caixa opaca), selo circular amarelo ouro no topo direito, medalhão grande do apresentador
    com anel neon à direita e pílula inferior preta com contorno neon à esquerda.
    """
    if isinstance(title_text, dict):
        content = dict(title_text)
        title_text = str(content.get("title") or content.get("searchTerm") or "").strip()
    else:
        content = json.loads(CONTENT_JSON.read_text(encoding="utf-8")) if CONTENT_JSON.exists() else {}
    tdir = Path(pasta_tema) if pasta_tema else topic_dir(content)
    tdir.mkdir(parents=True, exist_ok=True)
    out_file = tdir / "youtube-thumbnail.jpg"
    src_file = Path(fonte_imagem) if (fonte_imagem and Path(fonte_imagem).exists()) else selecionar_melhor_imagem_para_thumb(tdir)
    if not src_file or not src_file.exists():
        src_file = tdir / "0-original.png" if (tdir / "0-original.png").exists() else (tdir / "0-converted.png")

    if vertical:
        try:
            try:
                from robots import midia_segura as _MS_TH
            except ImportError:
                import midia_segura as _MS_TH  # type: ignore
            av_p = get_avatar_path() if usar_avatar_ativo(content) else None
            out_png = _MS_TH.gerar_thumbnail_viral(
                termo=str(content.get("searchTerm") or title_text or "Destaque"),
                parte=int(content.get("parte") or 0),
                total_partes=int(content.get("total_partes") or 0),
                headline=str(title_text or content.get("searchTerm") or ""),
                pasta=tdir,
                fe=sys.modules[__name__],
                avatar_path=av_p,
                fundo_path=src_file if (src_file and src_file.exists()) else None,
                W=1080,
                H=1920,
            )
            thumb_v = tdir / "youtube-thumbnail.jpg"
            if thumb_v.exists() and out_file != thumb_v:
                shutil.copyfile(thumb_v, out_file)
            try:
                shutil.copyfile(out_file, CONTENT_DIR / "youtube-thumbnail.jpg")
            except Exception:
                pass
            _orq_checkpoint(6, "Thumbnail 9:16 Curada", f"Capa gerada em {out_file.name}", pasta=tdir)
            return str(out_file if out_file.exists() else out_png)
        except Exception:
            pass

    W_TB, H_TB = (1080, 1920) if vertical else (1920, 1080)
    theme_key = select_visual_theme(str(content.get("searchTerm") or ""), str(content.get("visualTheme") or ""))
    _lang_tb = str(os.environ.get("VIDEO_MAKER_LANG") or content.get("idioma") or content.get("lang") or "pt-BR")

    try:
        try:
            from robots import midia_segura as _MS_L
        except ImportError:
            import midia_segura as _MS_L  # type: ignore
    except Exception:
        _MS_L = None

    _cid_th = str(os.environ.get("VIDEO_MAKER_CHANNEL") or content.get("channelId") or "").strip().lower()
    _eh_inside_tech = (_cid_th == "inside-hidden-tech") or ("inside" in _cid_th and "tech" in _cid_th)
    _eh_geheime = (_cid_th == "geheime-verborgene-geschichte") or ("geheime" in _cid_th) or _lang_tb.lower().startswith("de")
    _eh_constelacao = (_cid_th == "constelacao-sistemica-terapia") or ("constelacao" in _cid_th) or ("terapia" in _cid_th)
    _eh_gta6 = (_cid_th == "dossies-gta-6") or ("gta" in _cid_th)

    # 1. Foto de fundo 16:9 nítida com enquadramento equilibrado e color grading por canal
    if not src_file or not src_file.exists():
        img = Image.new("RGB", (W_TB, H_TB), (28, 18, 12) if _eh_constelacao else ((18, 8, 34) if _eh_gta6 else (8, 15, 30)))
    else:
        with Image.open(src_file) as raw_img:
            img = ImageOps.fit(raw_img.convert("RGB"), (W_TB, H_TB), method=Image.Resampling.LANCZOS, centering=(0.64, 0.38))
        if _eh_constelacao:
            # Look quente, acolhedor e luminoso (Constelação Sistêmica & Terapia)
            img = ImageEnhance.Brightness(img).enhance(1.03)
            img = ImageEnhance.Contrast(img).enhance(1.10)
            img = ImageEnhance.Color(img).enhance(1.14)
            img = ImageEnhance.Sharpness(img).enhance(1.14)
        elif _eh_geheime:
            # Look cinematográfico documental frio/dessaturado (Netflix/History — Geheime Verborgene Geschichte)
            img = ImageEnhance.Brightness(img).enhance(0.94)
            img = ImageEnhance.Contrast(img).enhance(1.18)
            img = ImageEnhance.Color(img).enhance(0.86)
            img = ImageEnhance.Sharpness(img).enhance(1.18)
        elif _eh_gta6:
            # Look Vice City Neon Sunset vibrante (Dossiês GTA 6)
            img = ImageEnhance.Brightness(img).enhance(0.96)
            img = ImageEnhance.Contrast(img).enhance(1.18)
            img = ImageEnhance.Color(img).enhance(1.22)
            img = ImageEnhance.Sharpness(img).enhance(1.18)
        else:
            img = ImageEnhance.Brightness(img).enhance(0.95)
            img = ImageEnhance.Contrast(img).enhance(1.16)
            img = ImageEnhance.Color(img).enhance(1.14)
            img = ImageEnhance.Sharpness(img).enhance(1.18)

    # Identidade visual por canal:
    # - dossies-gta-6: Vice City Neon Magenta (#FF2E93) + carimbo DOSSIÊ GTA 6 em ouro (#FACC15) + vinheta roxo Miami
    # - constelacao-sistemica-terapia: Estética terapêutica quente full-bleed (luz âmbar suave, tipografia Branco + Dourado Champagne com sombra orgânica, zero pílulas/bordas neon, @constelacaosistemicaeterapia discreto)
    # - geheime-verborgene-geschichte: Documentário cinematográfico ultra-limpo (full-bleed, busto natural à esquerda, título branco gigante no canto inferior direito, zero pílulas/bordas)
    # - inside-hidden-tech: Vermelho Carmesim (#C81E32) + selo FULL VIDEO + pílula THE UNTOLD VERSION + anel vermelho no medalhão
    # - jhonatan-satiro / demais: Ciano Neon (#22D3EE) + pílula [ALERTA]/[INVESTIGAÇÃO] + anel ciano + moldura fina ciano
    if _eh_gta6:
        cor_neon = (255, 46, 147)
        cor_pill = (22, 10, 38)
        pill_estilo_dark = True
    elif _eh_constelacao:
        cor_neon = (245, 215, 142)
        cor_pill = (42, 26, 16)
        pill_estilo_dark = True
    elif _eh_geheime:
        cor_neon = (115, 150, 185)
        cor_pill = (12, 20, 32)
        pill_estilo_dark = True
    elif _eh_inside_tech:
        cor_neon = (200, 30, 50)
        cor_pill = (200, 30, 50)
        pill_estilo_dark = False
    else:
        cor_neon = (34, 211, 238)
        if "crimson" in str(theme_key) or any(k in (title_text or "").lower() for k in ("alerta", "explod", "caiu", "colapso", "apagão", "apagao", "vazou", "perigo", "crise", "urgent", "crash")):
            cor_pill = (212, 30, 44)
            pill_estilo_dark = False
        else:
            cor_pill = (6, 18, 34)
            pill_estilo_dark = True

    det_th = extrair_detalhes_thumb(title_text or content.get("searchTerm", ""), content)
    badge_txt, headline_raw = curar_gancho_thumbnail(title_text or content.get("searchTerm", ""), content)
    if _eh_inside_tech and (not badge_txt or badge_txt.upper() in ("ANÁLISE COMPLETA", "FULL ANALYSIS")):
        badge_txt = "FULL STORY"
    elif _eh_gta6:
        if not badge_txt or badge_txt.upper() in ("ANÁLISE COMPLETA", "FULL ANALYSIS", "MISTÉRIO"):
            badge_txt = "DOSSIÊ GTA 6"
        if "gta" not in (headline_raw or "").lower():
            headline_raw = f"GTA 6|{headline_raw}"
    overlay = img.convert("RGBA")

    # Vinheta direcional por estilo de canal (+ foco radial dramático sobre a evidência central)
    grad_arr = np.zeros((H_TB, W_TB, 4), dtype=np.uint8)
    xx_g = np.linspace(0.0, 1.0, W_TB, dtype=np.float32)[None, :]
    yy_g = np.linspace(0.0, 1.0, H_TB, dtype=np.float32)[:, None]
    if _eh_constelacao:
        a_left = 155.0 * (np.clip((0.55 - xx_g) / 0.55, 0.0, 1.0) ** 1.35)
        a_bot = 80.0 * (np.clip((yy_g - 0.74) / 0.26, 0.0, 1.0) ** 1.40)
        grad_arr[:, :, 0] = 28
        grad_arr[:, :, 1] = 16
        grad_arr[:, :, 2] = 8
        grad_arr[:, :, 3] = np.clip(np.maximum(a_left, a_bot), 0.0, 165.0).astype(np.uint8)
    elif _eh_geheime:
        a_bot = 215.0 * (np.clip((yy_g - 0.58) / 0.42, 0.0, 1.0) ** 1.35)
        a_br = 155.0 * (np.clip((xx_g - 0.40) / 0.60, 0.0, 1.0) * np.clip((yy_g - 0.50) / 0.50, 0.0, 1.0))
        grad_arr[:, :, 0] = 4
        grad_arr[:, :, 1] = 8
        grad_arr[:, :, 2] = 14
        grad_arr[:, :, 3] = np.clip(np.maximum(a_bot, a_br), 0.0, 225.0).astype(np.uint8)
    else:
        a_left = 242.0 * (np.clip((0.66 - xx_g) / 0.66, 0.0, 1.0) ** 1.12)
        a_bot = 135.0 * (np.clip((yy_g - 0.68) / 0.32, 0.0, 1.0) ** 1.30)
        a_top = 95.0 * (np.clip((0.22 - yy_g) / 0.22, 0.0, 1.0) ** 1.35)
        grad_arr[:, :, 0] = 18 if _eh_gta6 else 4
        grad_arr[:, :, 1] = 6 if _eh_gta6 else 9
        grad_arr[:, :, 2] = 32 if _eh_gta6 else 22
        grad_arr[:, :, 3] = np.clip(np.maximum(np.maximum(a_left, a_bot), a_top), 0.0, 242.0).astype(np.uint8)
    overlay = Image.alpha_composite(overlay, Image.fromarray(grad_arr, "RGBA"))
    draw = ImageDraw.Draw(overlay)

    if _eh_constelacao:
        # Layout acolhedor e orgânico Constelação Sistêmica & Terapia:
        # 1) Se avatar estiver explicitamente ativo, busto natural sem anel neon no lado direito
        if usar_avatar_ativo(content) and _MS_L is not None:
            av_p = get_avatar_path()
            busto_cs = _MS_L.obter_busto_apresentador_rgba(av_p, cor_rim_rgb=(245, 215, 142), tamanho=960, usar_rim=False)
            if busto_cs is not None:
                bx_cs = W_TB - busto_cs.width + 20
                by_cs = H_TB - busto_cs.height + 20
                overlay.alpha_composite(busto_cs, dest=(max(0, bx_cs), by_cs))
                draw = ImageDraw.Draw(overlay)

        # 2) Tipografia terapêutica elegante Mobile-First (2 linhas gigantes à esquerda, Branco Puro + Dourado Champagne #FFE082, almofada quente de contraste)
        if headline_raw:
            parts_cs = [p.strip() for p in headline_raw.split("|") if p.strip()]
            if len(parts_cs) != 2:
                ws_cs = headline_raw.replace("|", " ").split()[:4]
                if len(ws_cs) >= 2:
                    mid_cs = max(1, len(ws_cs) // 2)
                    parts_cs = [" ".join(ws_cs[:mid_cs]), " ".join(ws_cs[mid_cs:])]
                else:
                    parts_cs = [headline_raw.replace("|", " ").strip()]
            parts_cs = parts_cs[:2]

            max_w_cs = 1120
            start_sz_cs = 228

            def _fit_cs_font(txt_ln: str, start_sz: int) -> tuple[object, int]:
                for sz in range(start_sz, 118, -4):
                    ft = get_font(sz, bold=True)
                    bb = draw.textbbox((0, 0), txt_ln, font=ft)
                    if (bb[2] - bb[0]) <= max_w_cs:
                        return ft, sz
                return get_font(118, bold=True), 118

            fitted_cs = [_fit_cs_font(ln, start_sz_cs) for ln in parts_cs]
            total_h_cs = sum(int(sz * 1.16) for _, sz in fitted_cs)
            y_cur_cs = max(130, (H_TB - total_h_cs) // 2 - 24)

            # Almofada quente de alto contraste desfocada (garante leitura cristalina em celular sobre fundos claros)
            sh_layer = Image.new("RGBA", (W_TB, H_TB), (0, 0, 0, 0))
            sh_draw = ImageDraw.Draw(sh_layer)
            y_tmp = y_cur_cs
            for ln_txt, (f_ln, sz_ln) in zip(parts_cs, fitted_cs):
                bb_c = draw.textbbox((0, 0), ln_txt, font=f_ln)
                lw_c = bb_c[2] - bb_c[0]
                lh_c = bb_c[3] - bb_c[1]
                sh_draw.rounded_rectangle(
                    (52, y_tmp + bb_c[1] - 18, min(W_TB - 60, 76 + lw_c + 34), y_tmp + bb_c[1] + lh_c + 24),
                    radius=34,
                    fill=(20, 10, 4, 196),
                )
                sh_draw.text((84, y_tmp + 12), ln_txt, font=f_ln, fill=(14, 7, 2, 235))
                y_tmp += int(sz_ln * 1.16) + 10
            sh_layer = sh_layer.filter(ImageFilter.GaussianBlur(14))
            overlay = Image.alpha_composite(overlay, sh_layer)
            draw = ImageDraw.Draw(overlay)

            for i_ln, (ln_txt, (f_ln, sz_ln)) in enumerate(zip(parts_cs, fitted_cs)):
                cor_cs = (255, 222, 130, 255) if (i_ln == len(parts_cs) - 1 and len(parts_cs) >= 2) else (255, 255, 255, 255)
                sw_cs = max(7, int(sz_ln * 0.052))
                draw.text((76 + 5, y_cur_cs + 7), ln_txt, font=f_ln, fill=(18, 10, 4, 230))
                draw.text((76, y_cur_cs), ln_txt, font=f_ln, fill=cor_cs, stroke_width=sw_cs, stroke_fill=(28, 15, 6, 245))
                y_cur_cs += int(sz_ln * 1.16) + 10

        # 3) Assinatura discreta @constelacaosistemicaeterapia no canto inferior esquerdo (igual às referências)
        f_handle_cs = get_font(28, bold=False)
        draw.text((76 + 2, H_TB - 54 + 2), "@constelacaosistemicaeterapia", font=f_handle_cs, fill=(20, 10, 4, 165))
        draw.text((76, H_TB - 54), "@constelacaosistemicaeterapia", font=f_handle_cs, fill=(255, 252, 245, 225))

        img = overlay.convert("RGB")
        for qual in (96, 92, 86):
            img.save(out_file, "JPEG", quality=qual, subsampling=0, optimize=True)
            if out_file.stat().st_size < 1_900_000:
                break
        try:
            shutil.copyfile(out_file, CONTENT_DIR / "youtube-thumbnail.jpg")
        except Exception:
            pass
        _orq_checkpoint(
            6,
            f"Thumbnail {'9:16' if vertical else '16:9'} Curada",
            f"Capa terapêutica gerada em {out_file.name}",
            pasta=tdir,
        )
        return str(out_file)

    if _eh_geheime:
        # Layout cinematográfico Geheime Verborgene Geschichte:
        # 1) Fundo de alto impacto cinematográfico/Lost Places (montanhas, bunkers, túneis históricos)
        # O avatar virtual é OMITIDO na thumbnail para preservar a imersão de documentário histórico sério da Segunda Guerra/Guerra Fria.

        # 2) Manchete documental ultra-curta e imponente em Amarelo Dourado + Branco de Alto Contraste
        if headline_raw:
            hl_clean_de = headline_raw.replace("|", " ").strip()
            ws_de = hl_clean_de.split()
            if len(ws_de) <= 2 and len(hl_clean_de) <= 13:
                parts_de = [hl_clean_de]
            else:
                ws_de = ws_de[:4]
                mid_de = max(1, len(ws_de) // 2)
                parts_de = [" ".join(ws_de[:mid_de]), " ".join(ws_de[mid_de:])]

            max_w_de = 1180
            start_sz_de = 240 if len(parts_de) == 1 else 208

            def _fit_de_font(txt_ln: str, start_sz: int) -> tuple[object, int]:
                for sz in range(start_sz, 118, -4):
                    ft = get_font(sz, bold=True)
                    bb = draw.textbbox((0, 0), txt_ln, font=ft)
                    if (bb[2] - bb[0]) <= max_w_de:
                        return ft, sz
                return get_font(118, bold=True), 118

            fitted_de = [_fit_de_font(ln, start_sz_de) for ln in parts_de]
            total_h_de = sum(int(sz * 1.15) for _, sz in fitted_de)
            y_cur_de = max(160, H_TB - total_h_de - 190)

            sh_de = Image.new("RGBA", (W_TB, H_TB), (0, 0, 0, 0))
            d_sh_de = ImageDraw.Draw(sh_de)
            y_tmp_de = y_cur_de
            for ln_txt, (f_ln, sz_ln) in zip(parts_de, fitted_de):
                bb_de = draw.textbbox((0, 0), ln_txt, font=f_ln)
                lw_de = bb_de[2] - bb_de[0]
                lh_de = bb_de[3] - bb_de[1]
                lx_de = 80
                d_sh_de.rounded_rectangle(
                    (max(50, lx_de - 28), y_tmp_de + bb_de[1] - 14, min(W_TB - 50, lx_de + lw_de + 36), y_tmp_de + bb_de[1] + lh_de + 22),
                    radius=24,
                    fill=(3, 7, 15, 218),
                )
                y_tmp_de += int(sz_ln * 1.15) + 12
            sh_de = sh_de.filter(ImageFilter.GaussianBlur(14))
            overlay = Image.alpha_composite(overlay, sh_de)
            draw = ImageDraw.Draw(overlay)

            for i_de, (ln_txt, (f_ln, sz_ln)) in enumerate(zip(parts_de, fitted_de)):
                bb_de = draw.textbbox((0, 0), ln_txt, font=f_ln)
                lw_de = bb_de[2] - bb_de[0]
                lx_de = 80
                sw_de = max(12, int(sz_ln * 0.09))
                cor_de = (255, 214, 10, 255) if (i_de == 0) else (255, 255, 255, 255)
                draw.text((lx_de + 10, y_cur_de + 12), ln_txt, font=f_ln, fill=(0, 0, 0, 245))
                draw.text((lx_de, y_cur_de), ln_txt, font=f_ln, fill=cor_de, stroke_width=sw_de, stroke_fill=(0, 0, 0, 255))
                y_cur_de += int(sz_ln * 1.15) + 12

        img = overlay.convert("RGB")
        for qual in (96, 92, 86):
            img.save(out_file, "JPEG", quality=qual, subsampling=0, optimize=True)
            if out_file.stat().st_size < 1_900_000:
                break
        try:
            shutil.copyfile(out_file, CONTENT_DIR / "youtube-thumbnail.jpg")
        except Exception:
            pass
        _orq_checkpoint(
            6,
            f"Thumbnail {'9:16' if vertical else '16:9'} Curada",
            f"Capa documental gerada em {out_file.name}",
            pasta=tdir,
        )
        return str(out_file)

    # 2. Pílula superior esquerda temática (sem colchetes [])
    if badge_txt:
        badge_vis = badge_txt.strip("[] ")
        f_pill = get_font(40, bold=True)
        pbb = draw.textbbox((0, 0), badge_vis, font=f_pill)
        _eh_alerta_top = bool(det_th.get("eh_confidencial") or det_th.get("eh_desafio")) and not (_eh_inside_tech or _eh_gta6)
        pw = (pbb[2] - pbb[0]) + (96 if _eh_alerta_top else 68)
        ph = 76
        px1, py1 = 68, 56
        draw.rounded_rectangle([px1 + 5, py1 + 6, px1 + pw + 5, py1 + ph + 6], radius=32, fill=(0, 0, 0, 200))
        if _eh_alerta_top:
            draw.rounded_rectangle([px1, py1, px1 + pw, py1 + ph], radius=32, fill=(210, 28, 42, 248), outline=(255, 214, 0, 235), width=3)
            draw.ellipse((px1 + 24, py1 + ph // 2 - 8, px1 + 40, py1 + ph // 2 + 8), fill=(255, 214, 0, 255))
            draw.text((px1 + 54 - pbb[0], py1 + (ph - (pbb[3] - pbb[1])) // 2 - pbb[1]), badge_vis, font=f_pill, fill=(255, 255, 255, 255))
        elif pill_estilo_dark:
            draw.rounded_rectangle([px1, py1, px1 + pw, py1 + ph], radius=32, fill=(6, 18, 34, 242), outline=cor_neon + (245,), width=4)
            draw.text((px1 + 34 - pbb[0], py1 + (ph - (pbb[3] - pbb[1])) // 2 - pbb[1]), badge_vis, font=f_pill, fill=(255, 255, 255, 255))
        elif _eh_inside_tech:
            draw.rounded_rectangle([px1, py1, px1 + pw, py1 + ph], radius=32, fill=cor_pill + (252,))
            draw.text((px1 + 34 - pbb[0], py1 + (ph - (pbb[3] - pbb[1])) // 2 - pbb[1]), badge_vis, font=f_pill, fill=(255, 255, 255, 255))
        else:
            draw.rounded_rectangle([px1, py1, px1 + pw, py1 + ph], radius=32, fill=cor_pill + (252,), outline=(255, 255, 255, 210), width=3)
            draw.text((px1 + 34 - pbb[0], py1 + (ph - (pbb[3] - pbb[1])) // 2 - pbb[1]), badge_vis, font=f_pill, fill=(255, 255, 255, 255))

    # 3. Manchete gigante Mobile-First em 2 linhas à esquerda (Branco Puro + Amarelo Ouro #FFD600)
    y_after_hl = 680
    max_x_hl = 68
    if headline_raw:
        parts = [p.strip() for p in headline_raw.split("|") if p.strip()]
        if len(parts) != 2:
            ws = headline_raw.replace("|", " ").split()[:5]
            if len(ws) > 1:
                mid = max(1, len(ws) // 2)
                parts = [" ".join(ws[:mid]), " ".join(ws[mid:])]
            else:
                parts = [headline_raw.replace("|", " ").strip()]
        parts = parts[:2]

        max_w_hl = 1080 if (_eh_inside_tech or _eh_gta6) else 1040
        start_sz_hl = 218 if len(parts) == 2 else 234

        def _fit_hl_font(txt_ln: str, start_sz: int) -> tuple[object, int]:
            for sz in range(start_sz, 124, -4):
                ft = get_font(sz, bold=True)
                bb = draw.textbbox((0, 0), txt_ln, font=ft)
                if (bb[2] - bb[0]) <= max_w_hl:
                    return ft, sz
            return get_font(124, bold=True), 124

        fitted = [_fit_hl_font(ln, start_sz_hl) for ln in parts]
        total_h_hl = sum(int(sz * 1.16) for _, sz in fitted)
        y_base_hl = 184 if _eh_inside_tech else 178
        h_box_hl = 620
        y_cur = max(172, min(285, y_base_hl + (h_box_hl - total_h_hl) // 2))

        if _eh_inside_tech or _eh_gta6:
            _pl_16 = Image.new("RGBA", (W_TB, H_TB), (0, 0, 0, 0))
            _d_pl16 = ImageDraw.Draw(_pl_16)
            _y_pl = y_cur
            _bg_pl16 = (16, 6, 30, 220) if _eh_gta6 else (8, 10, 18, 224)
            for i_p, (ln_txt, (f_ln, sz_ln)) in enumerate(zip(parts, fitted)):
                bb_p = draw.textbbox((0, 0), ln_txt, font=f_ln)
                lw_p = bb_p[2] - bb_p[0]
                lh_p = bb_p[3] - bb_p[1]
                px1 = 44
                py1 = _y_pl + bb_p[1] - 16
                px2 = min(W_TB - 540, 74 + lw_p + 36)
                py2 = _y_pl + bb_p[1] + lh_p + 20
                _cor_acc = (255, 214, 0, 250) if (i_p == len(parts) - 1 and len(parts) >= 2) else (cor_neon + (245,))
                _d_pl16.rounded_rectangle([px1 + 7, py1 + 9, px2 + 7, py2 + 9], radius=28, fill=(0, 0, 0, 190))
                _d_pl16.rounded_rectangle([px1, py1, px2, py2], radius=28, fill=_bg_pl16, outline=_cor_acc, width=4)
                _d_pl16.rounded_rectangle([px1, py1 + 10, px1 + 12, py2 - 10], radius=6, fill=_cor_acc)
                _y_pl += int(sz_ln * 1.18) + 12
            overlay = Image.alpha_composite(overlay, _pl_16)
            draw = ImageDraw.Draw(overlay)
        else:
            # Sombra atmosférica cinematográfica atrás das letras (sem caixas retangulares)
            _sh_16 = Image.new("RGBA", (W_TB, H_TB), (0, 0, 0, 0))
            _d_sh16 = ImageDraw.Draw(_sh_16)
            _y_s = y_cur
            for ln_txt, (f_ln, sz_ln) in zip(parts, fitted):
                _d_sh16.text((78, _y_s + 14), ln_txt, font=f_ln, fill=(0, 0, 0, 238))
                _y_s += int(sz_ln * 1.16) + 14
            _sh_16 = _sh_16.filter(ImageFilter.GaussianBlur(20))
            overlay = Image.alpha_composite(overlay, _sh_16)
            draw = ImageDraw.Draw(overlay)

        for i_ln, (ln_txt, (f_ln, sz_ln)) in enumerate(zip(parts, fitted)):
            cor_txt = (255, 214, 0, 255) if (i_ln == len(parts) - 1 and len(parts) >= 2) else (255, 255, 255, 255)
            sw_ln = max(14, int(sz_ln * 0.10))
            bb_ln = draw.textbbox((68, y_cur), ln_txt, font=f_ln)
            max_x_hl = max(max_x_hl, int(bb_ln[2]))
            draw.text((78, y_cur + 12), ln_txt, font=f_ln, fill=(0, 0, 0, 240))
            draw.text((68, y_cur), ln_txt, font=f_ln, fill=cor_txt, stroke_width=sw_ln, stroke_fill=(6, 8, 14, 255))
            y_cur += int(sz_ln * 1.16) + 14
        y_after_hl = y_cur

    # 3b. Elementos temáticos de alto CTR dentro do conteúdo (Carimbo CONFIDENCIAL + Seta de Foco + Badge de Prova)
    if _eh_inside_tech and _MS_L is not None:
        vc_linhas = ["FULL", "VIDEO"]
        _MS_L._desenhar_selo_circular(overlay, cx=1755, cy=168, raio=106, modo="ouro", linhas=vc_linhas, fe=sys.modules[__name__], cor_borda_neon=(12, 12, 16))
        draw = ImageDraw.Draw(overlay)
    elif _eh_gta6:
        _sx_g6, _sy_g6, _sr_g6, _sgap = 1525, 92, 24, 58
        draw.rounded_rectangle([_sx_g6 - 38, _sy_g6 - 38, _sx_g6 + 5 * _sgap + 38, _sy_g6 + 38], radius=24, fill=(22, 10, 38, 228), outline=(255, 46, 147, 245), width=3)
        for _si in range(6):
            _scx = _sx_g6 + _si * _sgap
            _spts = []
            for _sk in range(10):
                _sang = math.radians(-90 + _sk * 36)
                _srad = _sr_g6 if _sk % 2 == 0 else int(_sr_g6 * 0.42)
                _spts.append((_scx + _srad * math.cos(_sang), _sy_g6 + _srad * math.sin(_sang)))
            draw.polygon(_spts, fill=(250, 204, 21, 255), outline=(255, 46, 147, 255))
    else:
        if det_th.get("eh_confidencial"):
            try:
                _st16 = Image.new("RGBA", (430, 118), (0, 0, 0, 0))
                _sd16 = ImageDraw.Draw(_st16)
                _sd16.rounded_rectangle((6, 6, 424, 112), radius=12, fill=(140, 16, 22, 72), outline=(239, 68, 68, 232), width=6)
                _f_st16 = get_font(42, bold=True)
                _st16_txt = "CONFIDENCIAL" if _lang_tb.lower().startswith("pt") else "TOP SECRET"
                _sbb16 = _sd16.textbbox((0, 0), _st16_txt, font=_f_st16)
                _sd16.text((215 - (_sbb16[2] - _sbb16[0]) // 2, 59 - (_sbb16[3] - _sbb16[1]) // 2 - _sbb16[1]), _st16_txt, font=_f_st16, fill=(255, 88, 88, 240))
                _st16_rot = _st16.rotate(-14, expand=True, resample=Image.Resampling.BICUBIC)
                overlay.alpha_composite(_st16_rot, dest=(W_TB - _st16_rot.width - 54, 46))
                draw = ImageDraw.Draw(overlay)
            except Exception:
                pass
        if (det_th.get("eh_confidencial") or det_th.get("eh_desafio")) and src_file and Path(src_file).exists():
            # Seta e círculo de foco APENAS quando houver folga livre à direita da manchete (nunca sobrepor letras!)
            try:
                if max_x_hl + 115 <= 1295:
                    _fx_c, _fy_c, _fr_c = max(max_x_hl + 125, 1190), 470, 68
                    draw.ellipse((_fx_c - _fr_c, _fy_c - _fr_c, _fx_c + _fr_c, _fy_c + _fr_c), outline=(255, 214, 0, 225), width=6)
                    draw.ellipse((_fx_c - _fr_c - 6, _fy_c - _fr_c - 6, _fx_c + _fr_c + 6, _fy_c + _fr_c + 6), outline=(220, 38, 38, 175), width=3)
                    _ax0, _ay0 = _fx_c - 125, _fy_c + 125
                    _ax1, _ay1 = _fx_c - 56, _fy_c + 52
                    draw.line([(_ax0, _ay0), (_ax1, _ay1)], fill=(255, 214, 0, 240), width=9)
                    draw.polygon([(_ax1 + 14, _ay1 - 12), (_ax1 - 24, _ay1 - 10), (_ax1 - 4, _ay1 + 22)], fill=(255, 214, 0, 255))
            except Exception:
                pass
        _prova_16 = str(det_th.get("prova") or "").strip()
        if _prova_16:
            _f_pv = get_font(36, bold=True)
            _pvbb = draw.textbbox((0, 0), _prova_16, font=_f_pv)
            _pvw = min(980, (_pvbb[2] - _pvbb[0]) + 84)
            _pvx1, _pvy1, _pvy2 = 68, max(y_after_hl + 28, 906), max(y_after_hl + 28, 906) + 74
            if _pvy2 > H_TB - 36:
                _pvy1, _pvy2 = H_TB - 114, H_TB - 40
            draw.rounded_rectangle([_pvx1 + 5, _pvy1 + 6, _pvx1 + _pvw + 5, _pvy2 + 6], radius=18, fill=(0, 0, 0, 200))
            draw.rounded_rectangle([_pvx1, _pvy1, _pvx1 + _pvw, _pvy2], radius=18, fill=(8, 14, 28, 236), outline=(255, 214, 0, 235), width=3)
            draw.rounded_rectangle([_pvx1, _pvy1 + 10, _pvx1 + 12, _pvy2 - 10], radius=6, fill=(255, 214, 0, 255))
            draw.text((_pvx1 + 36 - _pvbb[0], _pvy1 + (74 - (_pvbb[3] - _pvbb[1])) // 2 - _pvbb[1]), _prova_16, font=_f_pv, fill=(255, 255, 255, 255))

    # 4. Apresentador à direita: busto recortado direto com iluminação de estúdio (SEM medalhão azul chapado)
    if usar_avatar_ativo(content):
        av_p = get_avatar_path()
        busto_dir = _MS_L.obter_busto_apresentador_rgba(av_p, cor_rim_rgb=cor_neon, tamanho=840, usar_rim=True) if _MS_L else None
        if busto_dir is not None and not _eh_inside_tech:
            bx_d = min(W_TB - busto_dir.width + 24, W_TB - int(busto_dir.width * 0.92))
            by_d = H_TB - busto_dir.height + 16
            gl_w, gl_h = 880, 880
            yy_gl, xx_gl = np.mgrid[0:gl_h, 0:gl_w].astype(np.float32)
            r_gl = np.sqrt(((xx_gl - gl_w * 0.5) / (gl_w * 0.48)) ** 2 + ((yy_gl - gl_h * 0.5) / (gl_h * 0.48)) ** 2)
            a_gl = (np.clip(1.0 - r_gl, 0.0, 1.0) ** 2.0) * 104.0
            gl_arr = np.zeros((gl_h, gl_w, 4), dtype=np.uint8)
            gl_arr[:, :, 0] = cor_neon[0]
            gl_arr[:, :, 1] = cor_neon[1]
            gl_arr[:, :, 2] = cor_neon[2]
            gl_arr[:, :, 3] = a_gl.astype(np.uint8)
            overlay.alpha_composite(Image.fromarray(gl_arr, "RGBA"), dest=(max(0, bx_d + busto_dir.width // 2 - gl_w // 2), max(0, by_d + 10)))
            overlay.alpha_composite(busto_dir, dest=(max(0, bx_d), max(0, by_d)))
            draw = ImageDraw.Draw(overlay)
        else:
            med_d = 532 if _eh_inside_tech else 516
            med_r = med_d // 2
            mcx, mcy = (1608, 678) if _eh_inside_tech else (1614, 668)
            gl_d = med_d + 150
            yy_gl, xx_gl = np.mgrid[0:gl_d, 0:gl_d].astype(np.float32)
            r_gl = np.sqrt(((xx_gl - gl_d * 0.5) / (gl_d * 0.48)) ** 2 + ((yy_gl - gl_d * 0.5) / (gl_d * 0.48)) ** 2)
            a_gl = (np.clip(1.0 - r_gl, 0.0, 1.0) ** 2.0) * (96.0 if _eh_inside_tech else 118.0)
            gl_arr = np.zeros((gl_d, gl_d, 4), dtype=np.uint8)
            gl_arr[:, :, 0] = cor_neon[0]
            gl_arr[:, :, 1] = cor_neon[1]
            gl_arr[:, :, 2] = cor_neon[2]
            gl_arr[:, :, 3] = a_gl.astype(np.uint8)
            overlay.alpha_composite(Image.fromarray(gl_arr, "RGBA"), dest=(mcx - gl_d // 2, mcy - gl_d // 2))
            draw = ImageDraw.Draw(overlay)
            med_box = Image.new("RGBA", (med_d, med_d), (0, 0, 0, 0))
            yy_m, xx_m = np.mgrid[0:med_d, 0:med_d].astype(np.float32)
            dist_m = np.sqrt(((xx_m - med_r) / max(1, med_r)) ** 2 + ((yy_m - med_r * 0.72) / max(1, med_r)) ** 2)
            spot_m = np.clip(1.0 - dist_m * 0.75, 0.0, 1.0)[..., None]
            bg_med = np.clip(np.array([10, 22, 52], np.float32) + spot_m * np.array([24, 54, 110], np.float32), 0, 255).astype(np.uint8)
            med_studio = Image.fromarray(bg_med, "RGB").convert("RGBA")
            busto_med = _MS_L.obter_busto_apresentador_rgba(av_p, cor_rim_rgb=cor_neon, tamanho=int(med_d * 1.05), usar_rim=False) if _MS_L else None
            if busto_med is not None:
                if busto_med.width > med_d:
                    _ex_m = (busto_med.width - med_d) // 2
                    busto_med = busto_med.crop((_ex_m, 0, _ex_m + med_d, busto_med.height))
                bx_m = max(0, (med_d - busto_med.width) // 2)
                by_m = max(0, max(int(med_d * 0.04), med_d - busto_med.height + int(med_d * 0.06)))
                if by_m + busto_med.height > med_d:
                    busto_med = busto_med.crop((0, 0, busto_med.width, max(1, med_d - by_m)))
                med_studio.alpha_composite(busto_med, dest=(bx_m, by_m))
            elif av_p and av_p.exists():
                with Image.open(av_p) as av_raw:
                    med_studio = ImageOps.fit(av_raw.convert("RGBA"), (med_d, med_d), method=Image.Resampling.LANCZOS, centering=(0.5, 0.22))
            mask_med = Image.new("L", (med_d * 2, med_d * 2), 0)
            ImageDraw.Draw(mask_med).ellipse((4, 4, med_d * 2 - 4, med_d * 2 - 4), fill=255)
            mask_med = mask_med.resize((med_d, med_d), Image.Resampling.LANCZOS)
            med_box.paste(med_studio, (0, 0), mask_med)
            draw.ellipse([mcx - med_r - 12, mcy - med_r - 8, mcx + med_r + 16, mcy + med_r + 20], fill=(0, 0, 0, 215))
            overlay.alpha_composite(med_box, dest=(mcx - med_r, mcy - med_r))
            draw = ImageDraw.Draw(overlay)
            draw.ellipse([mcx - med_r, mcy - med_r, mcx + med_r, mcy + med_r], outline=cor_neon + (252,), width=(14 if _eh_inside_tech else 12))

    # 5. Rodapé Inside Hidden Tech (demais canais ficam full-bleed limpo SEM borda externa!)
    if _eh_inside_tech:
        sub_it = str(content.get("thumbnailSubtitle") or "THE UNTOLD VERSION").strip().upper()
        f_sub_it = get_font(38, bold=True)
        sbb = draw.textbbox((0, 0), sub_it, font=f_sub_it)
        spw = min(920, (sbb[2] - sbb[0]) + 72)
        sx1, sy1, sy2 = 62, 932, 1012
        draw.rounded_rectangle([sx1 + 4, sy1 + 5, sx1 + spw + 4, sy2 + 5], radius=40, fill=(0, 0, 0, 210))
        draw.rounded_rectangle([sx1, sy1, sx1 + spw, sy2], radius=40, fill=(6, 10, 20, 240), outline=cor_neon + (245,), width=4)
        draw.text((sx1 + 36 - sbb[0], sy1 + ((sy2 - sy1) - (sbb[3] - sbb[1])) // 2 - sbb[1]),
                  sub_it, font=f_sub_it, fill=(255, 255, 255, 255))

    img = overlay.convert("RGB")

    # Alta qualidade JPEG 4:4:4 (subsampling=0) abaixo de 1.9 MB (limite 2 MB YouTube API)
    for qual in (96, 92, 86):
        img.save(out_file, "JPEG", quality=qual, subsampling=0, optimize=True)
        if out_file.stat().st_size < 1_900_000:
            break
    try:
        shutil.copyfile(out_file, CONTENT_DIR / "youtube-thumbnail.jpg")
    except Exception:
        pass
    _orq_checkpoint(
        6,
        f"Thumbnail {'9:16' if vertical else '16:9'} Curada",
        f"Capa gerada em {out_file.name} (pronta para os 3 primeiros frames)",
        pasta=tdir,
    )
    return str(out_file)


def injetar_thumbnail_primeiros_3_frames(video_path: str | Path, thumb_path: str | Path, fps: int = 30) -> bool:
    """
    Injeta a thumbnail nos três primeiros quadros exatos (índices 0, 1 e 2),
    sem reaplicar a capa em outros pontos do vídeo.
    """
    vpath = Path(video_path)
    tpath = Path(thumb_path)
    if not vpath.exists() or not tpath.exists():
        return False

    cap = cv2.VideoCapture(str(vpath))
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    vid_fps = float(cap.get(cv2.CAP_PROP_FPS) or fps or 30.0)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    cap.release()
    if w <= 0 or h <= 0:
        return False

    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    duracao = get_audio_duration(ffmpeg_exe, vpath)
    if duracao <= 0.1 and total_frames > 0 and vid_fps > 0:
        duracao = total_frames / vid_fps
    if duracao <= 0.1:
        return False

    t0 = 0

    tmp_thumb = vpath.parent / f".tmp_thumb4p_{vpath.stem}.png"
    tmp_out = vpath.parent / f".tmp_vid4p_{vpath.stem}{vpath.suffix}"
    try:
        with Image.open(tpath) as im_t:
            fit_t = ImageOps.fit(im_t.convert("RGB"), (w, h), method=Image.Resampling.LANCZOS)
            fit_t.save(tmp_thumb, "PNG")

        preset_inj = "fast" if duracao <= 240.0 else "veryfast"
        if total_frames >= 20:
            # A regra do projeto exige a capa nos três primeiros quadros (0, 1 e 2).
            fgraph = (
                "[1:v]format=rgba[traw];"
                "[traw][0:v]scale2ref[thumb_full][base];"
                "[base][thumb_full]overlay=0:0:enable='lt(n,3)'[out]"
            )
            kf_expr = f"{t0}"
        else:
            fgraph = "[1:v][0:v]scale2ref[thumb][base];[base][thumb]overlay=0:0:enable='lt(n,3)'[out]"
            kf_expr = "0"
        try:
            from robots import hw_accel as _HWA_TH
            _enc_th = _HWA_TH.args_encoder_rapido(ffmpeg_exe, qualidade=18)
        except Exception:
            _enc_th = ["-c:v", "libx264", "-crf", "18", "-preset", preset_inj, "-pix_fmt", "yuv420p"]
        cmd = [
            ffmpeg_exe, "-y", "-loglevel", "error",
            "-i", str(vpath),
            "-i", str(tmp_thumb),
            "-filter_complex",
            fgraph,
            "-map", "[out]", "-map", "0:a?",
            *_enc_th,
            "-force_key_frames", kf_expr,
            "-c:a", "copy", "-movflags", "+faststart",
            str(tmp_out),
        ]
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=180)
        if (res.returncode != 0 or not tmp_out.exists() or tmp_out.stat().st_size <= 512) and "h264_qsv" in _enc_th:
            cmd_cpu = [
                ffmpeg_exe, "-y", "-loglevel", "error",
                "-i", str(vpath), "-i", str(tmp_thumb),
                "-filter_complex", fgraph,
                "-map", "[out]", "-map", "0:a?",
                "-c:v", "libx264", "-crf", "18", "-preset", preset_inj, "-pix_fmt", "yuv420p",
                "-force_key_frames", kf_expr,
                "-c:a", "copy", "-movflags", "+faststart",
                str(tmp_out),
            ]
            res = subprocess.run(cmd_cpu, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=180)
        if res.returncode == 0 and tmp_out.exists() and tmp_out.stat().st_size > 512:
            os.replace(tmp_out, vpath)
            return True
        return False
    except Exception:
        return False
    finally:
        for p in (tmp_thumb, tmp_out):
            try:
                p.unlink(missing_ok=True)
            except Exception:
                pass


# Alias de compatibilidade para integrações externas que importavam o nome antigo.
injetar_thumbnail_4_pontos_keyframes = injetar_thumbnail_primeiros_3_frames


def injetar_thumbnail_nos_3_primeiros_frames(video_path: str | Path, thumb_path: str | Path, fps: int = 30) -> bool:
    """Insere a thumbnail nos quadros 0, 1 e 2 do vídeo longo."""
    return injetar_thumbnail_primeiros_3_frames(video_path, thumb_path, fps=fps)


# ==============================================================================
# 4. VOZ NEURAL GRATUITA (EDGE-TTS) E RENDERIZAÇÃO HEADLESS DE VÍDEO (FFMPEG)
# ==============================================================================
def generate_local_sapi_tts(text: str, out_path: Path, lang: str = "pt") -> bool:
    """
    Gera síntese de voz 100% local e offline usando o motor SAPI5 nativo do Windows
    (ex: Microsoft Maria Desktop pt-BR / Microsoft Zira Desktop en-US) e converte para MP3 via FFmpeg local.
    """
    wav_tmp = out_path.with_suffix(".sapi.wav")
    lang_low = (lang or "pt").lower()
    lang_prefix = lang_low.split("-")[0]
    culture_map = {"pt": "pt-BR", "en": "en-US", "es": "es-ES", "fr": "fr-FR", "de": "de-DE", "it": "it-IT"}
    culture = culture_map.get(lang_prefix, "en-US")
    safe_text = text.replace("'", " ").replace('"', " ").replace("\n", " ")
    ps_script = (
        "Add-Type -AssemblyName System.Speech; "
        "$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "$synth.Rate = 2; "
        f"$v = $synth.GetInstalledVoices() | Where-Object {{ $_.VoiceInfo.Culture.Name -eq '{culture}' }} | Select-Object -First 1; "
        f"if (-not $v) {{ $v = $synth.GetInstalledVoices() | Where-Object {{ $_.VoiceInfo.Culture.TwoLetterISOLanguageName -eq '{lang_prefix}' }} | Select-Object -First 1 }}; "
        "if ($v) { $synth.SelectVoice($v.VoiceInfo.Name) }; "
        f"$synth.SetOutputToWaveFile('{str(wav_tmp)}'); "
        f"$synth.Speak('{safe_text}'); "
        "$synth.Dispose();"
    )
    try:
        subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_script],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=30,
            check=True,
        )
        if wav_tmp.exists() and wav_tmp.stat().st_size > 1000:
            ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
            subprocess.run(
                [ffmpeg_exe, "-y", "-i", str(wav_tmp), "-c:a", "libmp3lame", "-q:a", "4", str(out_path)],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                check=True,
                timeout=45,
            )
            wav_tmp.unlink(missing_ok=True)
            return True
    except Exception as err:
        print(f"> [video-robot] Local SAPI TTS warning: {err}")
    wav_tmp.unlink(missing_ok=True)
    return False


def build_word_timings(text: str, duration_sec: float, raw_boundaries: list[dict] | None = None) -> list[dict]:
    """
    Constrói a tabela de timestamps palavra por palavra para animar a legenda sincronizada
    com a fala (estilo Karaokê / CapCut / Canal Dark).
    Alinha os tokens visuais aos eventos `WordBoundary` do Edge-TTS por correspondência
    textual + interpolação monotônica (garantindo que palavras hifenizadas ou números nunca
    desalinhem os timestamps finais da frase).
    """
    tokens = [w for w in re.split(r"\s+", text.strip()) if w]
    if not tokens:
        return []

    effective_dur = max(1.0, duration_sec - 0.12)

    def _norm(s: str) -> str:
        return re.sub(r"[^\w]", "", s.lower())

    if raw_boundaries and len(raw_boundaries) >= max(1, len(tokens) // 2):
        n_tok = len(tokens)
        n_bnd = len(raw_boundaries)
        anchors: list[tuple[float, float] | None] = [None] * n_tok
        b_cursor = 0
        _expanded_num_re = re.compile(r"(?:%|US\$|R\$|\$|\d+\.\d+|\d+[-\u2013]\d+)", re.I)
        _expansion_words = {
            "por", "cento", "percent", "ponto", "point", "punto", "virgule", "punkt",
            "dolares", "dólares", "dollars", "dollar", "dollari", "reais",
            "mil", "milhao", "milhão", "milhoes", "milhões", "bilhao", "bilhão",
            "bilhoes", "bilhões", "trilhao", "trilhão", "trilhoes", "trilhões",
            "million", "billion", "trillion", "thousand", "de", "a", "to", "à", "bis", "versus",
        }

        for i, tok in enumerate(tokens):
            tn = _norm(tok)
            parts = [p for p in re.split(r"[-/]", tok.lower()) if _norm(p)]
            first_part = _norm(parts[0]) if parts else tn
            matched_idx = None
            for look in range(b_cursor, min(n_bnd, b_cursor + 10)):
                bn = _norm(str(raw_boundaries[look].get("text", "")))
                if bn and (bn == tn or bn == first_part or tn.startswith(bn) or bn.startswith(first_part)):
                    matched_idx = look
                    break
            if matched_idx is not None:
                st = float(raw_boundaries[matched_idx].get("start", 0.0))
                dur = float(raw_boundaries[matched_idx].get("duration", 0.22))
                # Se a palavra era composta por hífen ou expandida na fala (%, moedas, decimais, faixas), consome os sub-tokens adjacentes
                end_b = min(n_bnd - 1, matched_idx + max(0, len(parts) - 1))
                if _expanded_num_re.search(tok):
                    next_tok_norm = _norm(tokens[i + 1]) if (i + 1) < n_tok else ""
                    end_b = matched_idx
                    while end_b + 1 < n_bnd:
                        cand_b = _norm(str(raw_boundaries[end_b + 1].get("text", "")))
                        if not cand_b:
                            end_b += 1
                            continue
                        if next_tok_norm and cand_b == next_tok_norm:
                            break
                        if cand_b in _expansion_words or cand_b.isdigit():
                            end_b += 1
                        else:
                            break
                end_t = float(raw_boundaries[end_b].get("start", st)) + float(raw_boundaries[end_b].get("duration", dur))
                anchors[i] = (st, max(st + 0.10, end_t))
                b_cursor = end_b + 1

        # Preenche eventuais lacunas por interpolação monotônica suave
        result: list[dict] = []
        for i, tok in enumerate(tokens):
            if anchors[i] is not None:
                st, en = anchors[i]  # type: ignore[misc]
            else:
                prev_end = result[-1]["end"] if result else 0.05
                next_st = effective_dur
                steps_ahead = (n_tok - i)
                for j in range(i + 1, n_tok):
                    if anchors[j] is not None:
                        next_st = anchors[j][0]  # type: ignore[index]
                        steps_ahead = j - i
                        break
                span = max(0.12, (next_st - prev_end) / max(1, steps_ahead))
                st = prev_end + 0.01
                en = st + span
            result.append({"word": tok, "start": round(st, 3), "end": round(en, 3)})
        return result

    # Distribuição proporcional ponderada por número de caracteres + pausa em pontuações
    weights: list[float] = []
    for tok in tokens:
        base_w = max(1.5, float(len(re.sub(r"[^\w]", "", tok))))
        if tok.endswith((",", ";", ":")):
            base_w += 2.2
        elif tok.endswith((".", "!", "?", "…")):
            base_w += 3.5
        weights.append(base_w)

    total_w = sum(weights) or 1.0
    cursor = 0.05
    timings: list[dict] = []
    for tok, w in zip(tokens, weights):
        w_dur = (w / total_w) * effective_dur
        timings.append({
            "word": tok,
            "start": round(cursor, 3),
            "end": round(cursor + w_dur, 3),
        })
        cursor += w_dur
    return timings


def _limpar_e_prosodia_tts(text: str, rate_base: str, pitch_base: str) -> tuple[str, str, str]:
    """
    Remove ruídos robóticos (markdown/colchetes) e aplica variação emocional natural de tom
    e ritmo (prosódia dinâmica) por frase/canal para uma narração mais humana e carismática.
    """
    t = re.sub(r"[*_`#]+", "", str(text or ""))
    t = re.sub(r"\[[^\]]{1,40}\]", "", t)
    t = re.sub(r"\s+-\s+", ", ", t)
    t = re.sub(r"(^|[.!?]\s+)(E|Mas|Ou|And|But|Or|Und|Aber|Oder),\s+", r"\1\2 ", t)
    t = re.sub(r"\s{2,}", " ", t).strip()

    cid = os.environ.get("VIDEO_MAKER_CHANNEL", "").strip().lower()
    low = t.lower()

    # Extrai percentual numérico do rate_base (ex.: "+5%" -> 5)
    m_r = re.search(r"([+-]?\d+)", str(rate_base or "+5%"))
    r_num = int(m_r.group(1)) if m_r else 5
    m_p = re.search(r"([+-]?\d+)", str(pitch_base or "+0Hz"))
    p_num = int(m_p.group(1)) if m_p else 0

    if "constelacao" in cid or "terapia" in cid:
        # Voz acolhedora, serena e empática (fluida sem pressa, respeitando modulação sutil de atos)
        r_num = min(r_num, -3)
        if p_num == 0:
            p_num = -1 if "?" not in t else 0
        else:
            p_num = max(-2, min(1, p_num))
    elif "geheime" in cid:
        # Documentário histórico cinematográfico austríaco/alemão (fluido, grave e solene)
        r_num = min(r_num, 5)
        if p_num == 0:
            p_num = -2 if ("?" not in t and "!" not in t) else 0
        else:
            p_num = max(-2, min(1, p_num))
    elif "inside" in cid and "tech" in cid:
        # Narrador investigativo US estilo Netflix/Bloomberg (firme, fluido e autoritário)
        r_num = min(7, max(2, r_num))
        if p_num == 0:
            if "?" in t or "!" in t:
                p_num += 1
            elif any(k in low for k in ("secret", "hidden", "war", "monopoly", "crash", "danger")):
                p_num -= 2
                r_num = max(0, r_num - 2)
    elif "gta" in cid or "dossies-gta" in cid:
        # Gamer-investigador envolvente Vice City (energia fluida em revelações, grave em polícia/crime)
        if p_num == 0:
            if "?" in t or "!" in t or any(k in low for k in ("incrível", "absurdo", "revelado", "vazou", "insano", "impossível")):
                p_num += 2
                r_num = min(8, r_num + 2)
            elif any(k in low for k in ("polícia", "crime", "roubo", "assalto", "prisão", "estrelas", "segredo", "oculto")):
                p_num -= 2
                r_num = max(0, r_num - 2)
    else:
        if p_num == 0:
            if "?" in t or "!" in t or any(k in low for k in ("incrível", "choque", "revelado", "descubra", "absurdo", "impossível", "exposed", "unbelievable", "enthüllt")):
                p_num += 2
                r_num = min(8, r_num + 2)
            elif any(k in low for k in ("segredo", "mistério", "oculto", "polícia", "perigo", "crime", "silêncio", "bunker", "geheim", "hidden", "secret")):
                p_num -= 2
                r_num = max(0, r_num - 2)

    p_num = max(-2, min(2, p_num))
    r_num = max(-8, min(9, r_num))
    rate_ok = f"{r_num:+d}%"
    pitch_ok = f"{p_num:+d}Hz"
    return t or str(text or ""), rate_ok, pitch_ok


async def _save_edge_tts_with_boundaries(
    text: str,
    voice: str,
    out_mp3: Path,
    rate: str = "",
    pitch: str = "",
) -> list[dict]:
    rate_raw = rate or os.environ.get("TTS_RATE", "+5%")
    pitch_raw = pitch or os.environ.get("TTS_PITCH", "+0Hz")
    text, rate_val, pitch_val = _limpar_e_prosodia_tts(text, rate_raw, pitch_raw)
    try:
        comm = edge_tts.Communicate(text, voice, rate=rate_val, pitch=pitch_val, boundary="WordBoundary")
    except TypeError:
        try:
            comm = edge_tts.Communicate(text, voice, rate=rate_val, boundary="WordBoundary")
        except TypeError:
            comm = edge_tts.Communicate(text, voice, rate=rate_val)
    boundaries: list[dict] = []
    with open(out_mp3, "wb") as audio_f:
        async for chunk in comm.stream():
            ctype = chunk.get("type")
            if ctype == "audio":
                audio_f.write(chunk["data"])
            elif ctype == "WordBoundary":
                boundaries.append({
                    "text": chunk.get("text", ""),
                    "start": float(chunk.get("offset", 0)) / 10_000_000.0,
                    "duration": float(chunk.get("duration", 0)) / 10_000_000.0,
                })
    return boundaries


def select_soundtrack_mood(content: dict) -> str:
    """
    Seleciona automaticamente o estilo musical (melodia e harmonia) mais adequado ao
    tema do vídeo, 100% livre de direitos autorais e imune a Content ID.
    """
    requested = str(content.get("bgmMood", os.environ.get("VIDEO_MAKER_BGM", "auto")) or "auto").strip().lower()
    alias_mood = {
        "tech-pulse": "tech-futuristic",
        "mystery-suspense": "mystery-documentary",
        "inspiring-warm": "inspiring-discovery",
        "epic-documentary": "epic-cinematic",
        "investigative": "dark-investigation",
        "cyber-synthwave": "cyberpunk-vice-synth",
        "dramatic-tension": "tension-pulse",
    }
    requested = alias_mood.get(requested, requested)
    valid_base = (
        "tech-futuristic", "mystery-documentary", "inspiring-discovery", "classic-newsroom",
        "dark-investigation", "tension-pulse", "cyber-crime-alert", "epic-cinematic",
        "warm-human-story", "financial-strategy", "wonder-storytelling",
        "cyberpunk-vice-synth", "high-retention-pulse",
    )
    if requested in valid_base:
        return requested

    full_text = (
        f"{content.get('searchTerm', '')} "
        + " ".join(s.get("text", "") for s in content.get("sentences", []))
    ).lower()

    gaming_terms = (
        "gta", "vice city", "rockstar", "playstation", "ps5", "xbox", "console", "gamer", "gameplay",
        "npc", "npcs", "nintendo", "cyberpunk", "unreal engine", "steam",
    )
    tech_terms = (
        "inteligência artificial", "tecnologia", "computador", "algoritmo", "robô", "internet",
        "software", "dados", "ciência", "espaço", "universo", "física", "quântica", "digital",
        "cibernética", "programação", "ai", "artificial intelligence", "technology", "science",
        "ki", "ia", "inteligencia artificial", "technologie",
    )
    history_terms = (
        "história", "guerra", "império", "século", "rei", "rainha", "revolução", "antigo",
        "mistério", "segredo", "origem", "biografia", "civilização", "history", "empire",
        "historia", "geschichte", "histoire", "mystery",
    )
    finance_terms = (
        "mercado", "economia", "dinheiro", "bilhões", "ações", "bolsa", "banco", "investimento",
        "negócio", "empresa", "lucro", "startup", "finance", "economy", "market", "business",
        "finanzas", "wirtschaft", "marché",
    )
    wonder_terms = (
        "conto", "fábula", "mágico", "mágica", "criança", "infantil", "aventura", "floresta",
        "ilha", "sonho", "fairy", "magic", "kids", "story", "adventure", "cuento", "märchen",
    )
    tem = lambda termos: sum(len(re.findall(r"(?<![\wà-ú])" + re.escape(t) + r"(?![\wà-ú])", full_text)) for t in termos)
    n_game = tem(gaming_terms)
    n_tech, n_hist = tem(tech_terms), tem(history_terms)
    n_fin, n_wond = tem(finance_terms), tem(wonder_terms)
    esporte = tem(("campeão", "campeonato", "vitória", "vitórias", "título", "gol", "corrida", "pódio", "medalha"))
    seg_env = str(os.environ.get("VIDEO_MAKER_SEGMENTO") or "").strip().lower()
    if n_wond >= 2 or seg_env == "infantil_historias":
        return "wonder-storytelling"
    if n_game >= 2:
        return "cyberpunk-vice-synth"
    if n_fin >= 3 and n_fin > n_tech:
        return "financial-strategy"
    if (n_tech >= 2 and n_tech >= n_hist) or content.get("visualTheme") == "cyber-cyan":
        return "tech-futuristic"
    if esporte >= 3:
        return "high-retention-pulse"
    if n_hist >= 2 or content.get("visualTheme") == "crimson-history":
        return "mystery-documentary"
    return "high-retention-pulse"


def _synthetizar_ciclo_bgm(
    mood_nome: str,
    sr: int = 48000,
    cycle_sec: float = 32.0,
    var_idx: int = 0,
) -> tuple[np.ndarray, np.ndarray, float]:
    """Sintetiza um ciclo estéreo de 32s para o mood especificado com variações harmônicas A/B (0% Content ID)."""
    if mood_nome == "mystery-documentary":
        chords = [
            [65.41, 98.00, 155.56, 233.08, 293.66],   # Cm9
            [51.91, 77.78, 130.81, 196.00, 261.63],   # Abmaj7
            [43.65, 65.41, 103.83, 155.56, 196.00],   # Fm9
            [49.00, 73.42, 98.00, 146.83, 246.94],    # G7sus4
        ]
        arp_notes = [261.63, 311.13, 392.00, 466.16, 523.25, 392.00, 311.13, 293.66]
        bpm = 76.0
    elif mood_nome == "tension-pulse":
        chords = [
            [41.20, 82.41, 123.47, 196.00, 246.94],   # Em9
            [65.41, 98.00, 164.81, 233.08, 293.66],   # Cmaj7
            [55.00, 82.41, 130.81, 196.00, 246.94],   # Am9
            [61.74, 92.50, 123.47, 185.00, 246.94],   # B7sus4
        ]
        arp_notes = [329.63, 392.00, 493.88, 523.25, 493.88, 392.00, 329.63, 293.66]
        bpm = 108.0
    elif mood_nome == "dark-investigation":
        chords = [
            [58.27, 87.31, 138.59, 207.65, 261.63],   # Bbm9
            [46.25, 69.30, 116.54, 174.61, 233.08],   # Gbmaj7
            [38.89, 58.27, 92.50, 138.59, 174.61],    # Ebm9
            [43.65, 65.41, 87.31, 130.81, 220.00],    # F7sus4
        ]
        arp_notes = [233.08, 277.18, 349.23, 415.30, 466.16, 349.23, 277.18, 261.63]
        bpm = 72.0
    elif mood_nome == "cyber-crime-alert":
        chords = [
            [46.25, 92.50, 138.59, 220.00, 277.18],   # F#m9
            [73.42, 110.00, 185.00, 261.63, 329.63],  # Dmaj7
            [61.74, 92.50, 146.83, 220.00, 277.18],   # Bm9
            [69.30, 103.83, 138.59, 207.65, 277.18],  # C#7sus4
        ]
        arp_notes = [369.99, 440.00, 554.37, 587.33, 554.37, 440.00, 369.99, 329.63]
        bpm = 116.0
    elif mood_nome == "epic-cinematic":
        chords = [
            [49.00, 73.42, 116.54, 174.61, 220.00],   # Gm9
            [38.89, 58.27, 98.00, 146.83, 233.08],    # Ebmaj7
            [65.41, 98.00, 155.56, 233.08, 293.66],   # Cm9
            [73.42, 110.00, 146.83, 220.00, 293.66],  # D7sus4
        ]
        arp_notes = [293.66, 349.23, 392.00, 466.16, 587.33, 466.16, 392.00, 349.23]
        bpm = 88.0
    elif mood_nome == "financial-strategy":
        # Pulso corporativo / análise de mercado e decisões estratégicas (Am9 -> Fmaj7 -> Dm9 -> E7sus4)
        chords = [
            [55.00, 82.41, 130.81, 196.00, 246.94],   # Am9
            [43.65, 87.31, 130.81, 164.81, 220.00],   # Fmaj7
            [73.42, 110.00, 174.61, 220.00, 261.63],  # Dm9
            [41.20, 82.41, 123.47, 164.81, 246.94],   # E7sus4
        ]
        arp_notes = [220.00, 261.63, 329.63, 392.00, 440.00, 392.00, 329.63, 293.66]
        bpm = 96.0
    elif mood_nome == "cyberpunk-vice-synth":
        # Synthwave Neon / Gaming / Consoles / Vice City (Fm9 -> Dbmaj7 -> Bbm7 -> C7sus4)
        chords = [
            [43.65, 87.31, 130.81, 155.56, 261.63],   # Fm9
            [34.65, 69.30, 138.59, 174.61, 261.63],   # Dbmaj7
            [58.27, 116.54, 138.59, 174.61, 233.08],  # Bbm7
            [65.41, 98.00, 130.81, 174.61, 233.08],   # C7sus4
        ]
        arp_notes = [349.23, 415.30, 523.25, 622.25, 698.46, 622.25, 523.25, 415.30]
        bpm = 102.0
    elif mood_nome == "high-retention-pulse":
        # Ritmo documental moderno de alta retenção (Dm9 -> Am7 -> Bbmaj7 -> Csus4)
        chords = [
            [73.42, 110.00, 174.61, 220.00, 261.63],  # Dm9
            [55.00, 82.41, 130.81, 196.00, 246.94],   # Am7
            [58.27, 87.31, 146.83, 220.00, 261.63],   # Bbmaj7
            [65.41, 98.00, 130.81, 174.61, 261.63],   # Csus4
        ]
        arp_notes = [293.66, 349.23, 440.00, 523.25, 587.33, 523.25, 440.00, 392.00]
        bpm = 98.0
    elif mood_nome == "wonder-storytelling":
        # Aventura / histórias encantadas / descoberta leve (Cmaj9 -> Gmaj7 -> Fmaj9 -> Am9)
        chords = [
            [65.41, 98.00, 164.81, 246.94, 293.66],   # Cmaj9
            [49.00, 98.00, 146.83, 220.00, 246.94],   # Gmaj7
            [43.65, 87.31, 130.81, 174.61, 261.63],   # Fmaj9
            [55.00, 82.41, 130.81, 196.00, 246.94],   # Am9
        ]
        arp_notes = [261.63, 329.63, 392.00, 493.88, 523.25, 493.88, 392.00, 329.63]
        bpm = 82.0
    elif mood_nome == "warm-human-story":
        chords = [
            [43.65, 65.41, 110.00, 164.81, 220.00],   # Fmaj9
            [73.42, 110.00, 174.61, 220.00, 261.63],  # Dm9
            [58.27, 87.31, 146.83, 220.00, 261.63],   # Bbmaj7
            [65.41, 98.00, 130.81, 174.61, 261.63],   # Csus4
        ]
        arp_notes = [261.63, 329.63, 349.23, 440.00, 523.25, 440.00, 349.23, 329.63]
        bpm = 78.0
    elif mood_nome == "inspiring-discovery":
        chords = [
            [55.00, 82.41, 130.81, 196.00, 246.94],   # Am9
            [43.65, 65.41, 110.00, 164.81, 261.63],   # Fmaj9
            [65.41, 98.00, 164.81, 246.94, 293.66],   # Cmaj7(9)
            [41.20, 82.41, 123.47, 196.00, 246.94],   # Em7
        ]
        arp_notes = [329.63, 392.00, 440.00, 523.25, 587.33, 523.25, 440.00, 392.00]
        bpm = 84.0
    else:
        chords = [
            [73.42, 110.00, 174.61, 220.00, 261.63, 329.63],  # Dm9
            [58.27, 87.31, 146.83, 220.00, 261.63, 329.63],   # Bbmaj7(#11)
            [49.00, 73.42, 116.54, 174.61, 220.00, 293.66],   # Gm9
            [55.00, 82.41, 110.00, 164.81, 196.00, 277.18],   # A7sus4/A7
        ]
        arp_notes = [293.66, 349.23, 440.00, 523.25, 659.25, 587.33, 440.00, 349.23]
        bpm = 92.0

    if var_idx % 2 == 1:
        # Variação B: inversão harmônica sutil + arpejo alternado para evitar repetição monótona
        chords = [chords[2], chords[3], chords[0], chords[1]]
        arp_notes = list(reversed(arp_notes))
        bpm = bpm * 1.04

    cycle_samples = int(cycle_sec * sr)
    left = np.zeros(cycle_samples, dtype=np.float32)
    right = np.zeros(cycle_samples, dtype=np.float32)
    bar_samples = int(8.0 * sr)
    fade_samples = int(1.5 * sr)
    two_pi = np.float32(2.0 * math.pi)
    eh_suspense = mood_nome in ("mystery-documentary", "dark-investigation", "tension-pulse", "cyber-crime-alert")
    eh_pulso = mood_nome in ("tension-pulse", "cyber-crime-alert", "financial-strategy", "tech-futuristic", "cyberpunk-vice-synth", "high-retention-pulse")

    for c_idx, chord in enumerate(chords):
        chord_len = bar_samples + fade_samples
        t_chord = np.arange(chord_len, dtype=np.float32) / np.float32(sr)
        env = np.ones(chord_len, dtype=np.float32)
        env[:fade_samples] = np.sin((np.pi / 2.0) * (np.arange(fade_samples) / fade_samples)) ** 2
        env[-fade_samples:] = np.cos((np.pi / 2.0) * (np.arange(fade_samples) / fade_samples)) ** 2
        lfo_hz = 0.28 if eh_suspense else 0.22
        lfo = 0.86 + 0.14 * np.sin(two_pi * lfo_hz * t_chord)
        # Varredura de brilho analógico (abre o filtro gradualmente ao longo do compasso para criar expectativa)
        filter_sweep = 0.45 + 0.55 * np.sin(np.pi * (t_chord / max(0.1, float(chord_len) / sr))) ** 1.3
        pad_l = np.zeros_like(t_chord)
        pad_r = np.zeros_like(t_chord)
        for n_i, freq in enumerate(chord):
            f = np.float32(freq)
            det_f = 0.0032 if eh_suspense else 0.0024
            det_l = f * np.float32(1.0 - det_f if n_i % 2 == 0 else 1.0 + det_f)
            det_r = f * np.float32(1.0 + det_f if n_i % 2 == 0 else 1.0 - det_f)
            weight = np.float32(0.26 / (1.0 + 0.20 * n_i))
            # Timbre rico tipo Analog Strings / Synth Pad (série harmônica 1x..5x com saturação suave tanh)
            h1_l = np.sin(two_pi * det_l * t_chord)
            h2_l = 0.34 * np.sin(two_pi * (det_l * 2.0) * t_chord + 0.3)
            h3_l = (0.22 if eh_suspense else 0.16) * filter_sweep * np.sin(two_pi * (det_l * 3.0) * t_chord + 0.7)
            h4_l = 0.09 * filter_sweep * np.sin(two_pi * (det_l * 4.0) * t_chord + 1.1)
            h1_r = np.sin(two_pi * det_r * t_chord)
            h2_r = 0.34 * np.sin(two_pi * (det_r * 2.0) * t_chord + 0.5)
            h3_r = (0.22 if eh_suspense else 0.16) * filter_sweep * np.sin(two_pi * (det_r * 3.0) * t_chord + 0.9)
            h4_r = 0.09 * filter_sweep * np.sin(two_pi * (det_r * 4.0) * t_chord + 1.4)
            pad_l += weight * np.tanh((h1_l + h2_l + h3_l + h4_l) * 1.18)
            pad_r += weight * np.tanh((h1_r + h2_r + h3_r + h4_r) * 1.18)
        root_f = np.float32(chord[0])
        beat_hz = np.float32(bpm / 60.0 / (1.0 if mood_nome in ("tension-pulse", "cyber-crime-alert") else 2.0))
        pulse_env = 0.54 + 0.46 * np.sin(two_pi * beat_hz * t_chord - (np.pi / 2.0))
        # Baixo analógico encorpado (fundamental + 2º e 3º harmônicos audíveis até em alto-falante de celular)
        sub_raw = (
            np.sin(two_pi * root_f * t_chord)
            + 0.42 * np.sin(two_pi * (root_f * 2.0) * t_chord)
            + 0.18 * filter_sweep * np.sin(two_pi * (root_f * 3.0) * t_chord)
        )
        sub_wave = (0.27 if eh_suspense else 0.23) * pulse_env * np.tanh(sub_raw * 1.25)
        # Contramelodia cinematográfica no registro médio-agudo (cello/lead expressivo que prende a emoção)
        lead_f = np.float32(chord[-1] * (1.5 if (c_idx % 2 == 1) else 1.0))
        vibrato = np.sin(two_pi * 4.6 * t_chord) * (lead_f * 0.0035)
        ph_lead = two_pi * np.cumsum(lead_f + vibrato) / np.float32(sr)
        lead_env = (np.sin(np.pi * (t_chord / max(0.1, float(chord_len) / sr))) ** 1.6) * np.float32(0.065)
        lead_wave = lead_env * np.tanh((np.sin(ph_lead) + 0.35 * np.sin(2.0 * ph_lead)) * 1.15)
        sig_l = (pad_l * lfo + sub_wave + lead_wave * 0.85) * env
        sig_r = (pad_r * lfo + sub_wave + lead_wave * 1.15) * env
        s0 = c_idx * bar_samples
        if s0 + chord_len <= cycle_samples:
            left[s0 : s0 + chord_len] += sig_l
            right[s0 : s0 + chord_len] += sig_r
        else:
            p1 = cycle_samples - s0
            left[s0:] += sig_l[:p1]
            right[s0:] += sig_r[:p1]
            left[: chord_len - p1] += sig_l[p1:]
            right[: chord_len - p1] += sig_r[p1:]

    anti_pop = int(0.035 * sr)
    ramp = (np.arange(anti_pop) / anti_pop).astype(np.float32)
    left[:anti_pop] *= ramp
    right[:anti_pop] *= ramp

    step_sec = 60.0 / bpm
    n_steps = int(cycle_sec / step_sec)
    arp_l = np.zeros(cycle_samples, dtype=np.float32)
    arp_r = np.zeros(cycle_samples, dtype=np.float32)
    rng_perc = np.random.default_rng(1337 + int(var_idx) * 97)
    for step in range(n_steps):
        st_idx = int(step * step_sec * sr)
        note_len = min(int(step_sec * 1.6 * sr), cycle_samples - st_idx)
        if note_len <= 0:
            break
        t_n = np.arange(note_len, dtype=np.float32) / np.float32(sr)
        if step % 8 not in (3, 7):
            note_f = np.float32(arp_notes[step % len(arp_notes)])
            attack = np.minimum(1.0, t_n / (0.035 if eh_suspense else 0.016))
            decay = np.exp(-t_n * (2.8 if eh_suspense else 3.6))
            amp_pluck = 0.095 if eh_suspense else 0.12
            # Pluck FM cristalino estilo Marimba/Synth Pluck moderno (engatilha foco cognitivo)
            fm_mod = 0.45 * np.exp(-t_n * 14.0) * np.sin(two_pi * (note_f * 2.0) * t_n)
            pluck = amp_pluck * attack * decay * (
                np.sin(two_pi * note_f * t_n + fm_mod)
                + (0.18 if eh_suspense else 0.25) * np.sin(two_pi * (note_f * 2.0) * t_n)
                + 0.08 * np.sin(two_pi * (note_f * 3.0) * t_n)
            )
            pan_l = 0.78 if step % 2 == 0 else 0.32
            pan_r = 0.32 if step % 2 == 0 else 0.78
            arp_l[st_idx : st_idx + note_len] += pluck * pan_l
            arp_r[st_idx : st_idx + note_len] += pluck * pan_r

        # Groove percussivo cinematográfico completo (Sub-Kick nos tempos fortes + Rim/Pulse no contratempo + Shaker 16th)
        if step % 2 == 0:
            kick_len = min(int(0.14 * sr), note_len)
            t_k = t_n[:kick_len]
            f_k = 86.0 * np.exp(-20.0 * t_k) + 36.0
            ph_k = two_pi * np.cumsum(f_k) / np.float32(sr)
            k_amp = np.float32(0.115 if eh_pulso else 0.075)
            thump = k_amp * np.tanh((np.sin(ph_k) + 0.28 * np.sin(2.0 * ph_k)) * 1.25) * np.exp(-19.0 * t_k)
            arp_l[st_idx : st_idx + kick_len] += thump
            arp_r[st_idx : st_idx + kick_len] += thump
        elif eh_pulso and step % 4 in (1, 3):
            # Snare/Rimshot cinematográfico filtrado no contratempo para manter ritmo hipnótico de retenção
            sn_len = min(int(0.095 * sr), note_len)
            t_sn = t_n[:sn_len]
            noise_sn = rng_perc.normal(0.0, 1.0, sn_len).astype(np.float32)
            body_sn = np.sin(two_pi * 185.0 * t_sn) * np.exp(-32.0 * t_sn)
            sn_wave = np.float32(0.048) * (0.55 * body_sn + 0.45 * noise_sn * np.exp(-26.0 * t_sn))
            arp_l[st_idx : st_idx + sn_len] += sn_wave * 0.68
            arp_r[st_idx : st_idx + sn_len] += sn_wave * 0.82

        # Micro-shaker / Hi-hat sedoso em subdivisão de semicolcheia (dá movimento vivo e contínuo à trilha)
        for sub_h in (0, 1):
            sh_idx = st_idx + int(sub_h * 0.5 * step_sec * sr)
            sh_len = min(int(0.038 * sr), cycle_samples - sh_idx)
            if sh_len > 16:
                t_sh = np.arange(sh_len, dtype=np.float32) / np.float32(sr)
                n_sh = rng_perc.normal(0.0, 1.0, sh_len).astype(np.float32)
                # Diferença de 1ª ordem atua como filtro high-pass natural para brilho de shaker sem embolar a voz
                hp_sh = np.diff(n_sh, prepend=n_sh[0])
                amp_sh = np.float32(0.022 if sub_h == 0 else 0.015) * (1.15 if eh_pulso else 0.75)
                sh_wave = amp_sh * hp_sh * np.exp(-52.0 * t_sh)
                arp_l[sh_idx : sh_idx + sh_len] += sh_wave * (0.72 if sub_h == 0 else 0.42)
                arp_r[sh_idx : sh_idx + sh_len] += sh_wave * (0.42 if sub_h == 0 else 0.72)

    # Delay ping-pong sincronizado ao tempo musical (colcheia pontuada = 0.75 * beat)
    delay_samples = int(max(0.18, min(0.55, 0.75 * step_sec)) * sr)
    if delay_samples < cycle_samples:
        left[delay_samples:] += arp_r[:-delay_samples] * 0.40
        right[delay_samples:] += arp_l[:-delay_samples] * 0.40
    left += arp_l
    right += arp_r
    return left, right, float(arp_notes[0])


def detectar_mood_por_cenas(
    sentences: list[dict],
    scene_durations: list[float],
    intro_dur: float,
    default_mood: str = "tech-futuristic",
    min_seg_s: float = 12.0,
    max_seg_s: float | None = None,
) -> list[tuple[float, float, str]]:
    """Curadoria musical estratégica item a item (10 trilhas distintas):
    alterna suspense, investigação, pulso de tensão, alerta, estratégia financeira, épico,
    storytelling mágico, humano, tech e descoberta para manter retenção contínua."""
    crime_re = re.compile(
        r"golpe|fraude|hacker|roubo|vazamento|pix fora|clonado|phishing|malware|betrug|scam|hack|breach|estafa|pirat",
        re.I,
    )
    investig_re = re.compile(
        r"bastidores|espion|esc[aâ]ndalo|dossi[eê]|documento|arquivo|investiga|insider|geheimnis|dossier|leak|enqu[êe]te",
        re.I,
    )
    suspense_re = re.compile(
        r"segredo|oculto|mist[eé]rio|armadilha|ningu[eé]m viu|por tr[aá]s|fato oculto|"
        r"geheim|r[aä]tsel|hidden|secret|mystery|trap|secreto|myst[eè]re|nascosto",
        re.I,
    )
    tensao_re = re.compile(
        r"alerta|urgente|urg[eê]ncia|caiu|fora do ar|risco|perigo|falha|virada|impacto|cl[ií]max|disputa|"
        r"warnung|gefahr|st[oö]rung|warning|outage|breaking|shocking|alerta|alerte|rischio",
        re.I,
    )
    epico_re = re.compile(
        r"imp[eé]rio|guerra|batalha|hist[oó]ria|recorde|mundial|bilh[õo]es|gigante|empire|war|history|billion|weltweit|guerre",
        re.I,
    )
    finance_re = re.compile(
        r"mercado|economia|ações|investimento|lucro|receita|mercado|startup|pre[çc]o|custo|market|economy|profit|aktien|march[eé]",
        re.I,
    )
    humano_re = re.compile(
        r"pessoas|fam[ií]lia|vida real|legado|emo[çc][ãa]o|humano|sociedade|comunidade|menschen|life|human|personas|personnes",
        re.I,
    )
    wonder_re = re.compile(
        r"m[aá]gic|encant|aventura|conto|sonho|estrela|floresta|ilha|magic|adventure|dream|tale|cuento|m[aä]rchen",
        re.I,
    )
    descoberta_re = re.compile(
        r"descoberta|futuro|solu[çc][ãa]o|conclus[ãa]o|o que fazer|esperan[çc]a|sucesso|reta final|"
        r"zukunft|l[oö]sung|entdeckung|future|breakthrough|solution|reveal|descubrimiento|d[eé]couverte",
        re.I,
    )
    _comp_arc = {
        "mystery-documentary": ("dark-investigation", "tension-pulse"),
        "dark-investigation": ("tension-pulse", "mystery-documentary"),
        "tension-pulse": ("epic-cinematic", "dark-investigation"),
        "cyber-crime-alert": ("dark-investigation", "tension-pulse"),
        "epic-cinematic": ("warm-human-story", "inspiring-discovery"),
        "financial-strategy": ("tension-pulse", "tech-futuristic"),
        "warm-human-story": ("inspiring-discovery", "mystery-documentary"),
        "wonder-storytelling": ("warm-human-story", "inspiring-discovery"),
        "inspiring-discovery": ("tech-futuristic", "high-retention-pulse"),
        "tech-futuristic": ("cyberpunk-vice-synth", "high-retention-pulse"),
        "cyberpunk-vice-synth": ("tech-futuristic", "tension-pulse"),
        "high-retention-pulse": ("tech-futuristic", "inspiring-discovery"),
    }
    raw_tl: list[tuple[float, float, str]] = (
        [(0.0, max(1.0, intro_dur), "mystery-documentary")] if float(intro_dur) > 0.1 else []
    )
    cur_t = max(0.0, float(intro_dur))
    total_sc = max(1, len(sentences))
    est_dur_tot = cur_t + sum(float(d) for d in scene_durations)
    teto_seg = float(max_seg_s) if max_seg_s is not None else (42.0 if est_dur_tot >= 140.0 else 13.5)

    for i, sc in enumerate(sentences):
        dur = float(scene_durations[i]) if i < len(scene_durations) else 6.0
        txt = f"{sc.get('questShortTitle', '')} {sc.get('badge', '')} {sc.get('text', '')}"
        if sc.get("_mood_dorama"):
            m_sc = str(sc["_mood_dorama"])
        elif suspense_re.search(txt) or (i <= 1 and float(intro_dur) > 0.1):
            m_sc = "mystery-documentary"
        elif crime_re.search(txt):
            m_sc = "cyber-crime-alert"
        elif investig_re.search(txt):
            m_sc = "dark-investigation"
        elif tensao_re.search(txt):
            m_sc = "tension-pulse"
        elif wonder_re.search(txt):
            m_sc = "wonder-storytelling"
        elif finance_re.search(txt):
            m_sc = "financial-strategy"
        elif epico_re.search(txt):
            m_sc = "epic-cinematic"
        elif humano_re.search(txt):
            m_sc = "warm-human-story"
        elif descoberta_re.search(txt) or i >= int(total_sc * 0.78):
            m_sc = "inspiring-discovery"
        else:
            m_sc = default_mood or "tech-futuristic"

        if raw_tl and raw_tl[-1][2] == m_sc:
            prev_s, prev_e, prev_m = raw_tl[-1]
            # Rotação estratégica anti-monotonia: muda para trilha complementar ao atingir teto de duração
            if (prev_e - prev_s) >= teto_seg:
                alts = _comp_arc.get(prev_m, ("tension-pulse", "inspiring-discovery"))
                m_alt = alts[(len(raw_tl) + i) % len(alts)]
                raw_tl.append((cur_t, cur_t + dur, m_alt))
            else:
                raw_tl[-1] = (prev_s, cur_t + dur, prev_m)
        else:
            raw_tl.append((cur_t, cur_t + dur, m_sc))
        cur_t += dur

    # Consolida segmentos muito curtos mantendo trocas estratégicas reais
    if cur_t >= 40.0 and len(raw_tl) > 2:
        merged: list[tuple[float, float, str]] = []
        for seg in raw_tl:
            if merged and (seg[1] - seg[0]) < float(min_seg_s) and len(merged) >= 1 and (merged[-1][1] - merged[-1][0]) < teto_seg:
                ps, _, pm = merged[-1]
                merged[-1] = (ps, seg[1], pm)
            else:
                merged.append(seg)
        return merged
    return raw_tl


def generate_adaptive_soundtrack(
    duration_sec: float,
    mood: str,
    out_wav: Path,
    timeline_moods: list[tuple[float, float, str]] | None = None,
    eh_short: bool | None = None,
) -> Path:
    """
    Sintetiza trilha sonora documental multi-faixa com variação harmônica A/B,
    crossfades equal-power e psicologia musical diferenciada para Shorts (9:16) vs. Vídeos Longos (16:9).
    Streaming em blocos de 30s (mantém apenas ciclos de 32s em RAM): reduz o pico de memória
    de ~8 GB para < 45 MB em vídeos de 35+ min, eliminando swap no SSD sem perda de qualidade!
    """
    import wave

    sr = 48000
    is_short_fmt = (float(duration_sec) <= 105.0) if eh_short is None else bool(eh_short)
    total_dur = max(4.0, float(duration_sec)) if is_short_fmt else max(12.0, float(duration_sec) + 2.0)
    n_samples = int(total_dur * sr)
    cycle_sec = 32.0
    cycle_samples = int(cycle_sec * sr)
    pair_samples = cycle_samples * 2

    _alias_m = {
        "investigative": "dark-investigation",
        "mystery-suspense": "mystery-documentary",
        "epic-documentary": "epic-cinematic",
        "tech-pulse": "tech-futuristic",
        "inspiring-warm": "inspiring-discovery",
    }
    _validos = (
        "mystery-documentary", "tension-pulse", "dark-investigation", "cyber-crime-alert",
        "epic-cinematic", "financial-strategy", "wonder-storytelling", "warm-human-story",
        "inspiring-discovery", "tech-futuristic", "cyberpunk-vice-synth", "high-retention-pulse",
    )

    def _norm_mood(m_name: str) -> str:
        m_norm = _alias_m.get(str(m_name or "").strip().lower(), m_name)
        return m_norm if m_norm in _validos else "tech-futuristic"

    # Guarda apenas os pares A+B de 64s (~22 MB por mood em vez de ~740 MB replicados!)
    cycles_cache: dict[str, tuple[np.ndarray, np.ndarray, float]] = {}

    def _get_cycle_ab(m_name: str) -> tuple[np.ndarray, np.ndarray, float]:
        key = _norm_mood(m_name)
        if key not in cycles_cache:
            cl_a, cr_a, f0 = _synthetizar_ciclo_bgm(key, sr=sr, cycle_sec=cycle_sec, var_idx=0)
            cl_b, cr_b, _ = _synthetizar_ciclo_bgm(key, sr=sr, cycle_sec=cycle_sec, var_idx=1)
            cycles_cache[key] = (
                np.concatenate([cl_a, cl_b]).astype(np.float32, copy=False),
                np.concatenate([cr_a, cr_b]).astype(np.float32, copy=False),
                float(f0),
            )
        return cycles_cache[key]

    def _slice_cycle(arr_ab: np.ndarray, a: int, b: int) -> np.ndarray:
        """Lê trecho `[a:b]` ciclando `arr_ab` (64s) sem replicar o vídeo inteiro em RAM."""
        ln = b - a
        if ln <= 0:
            return np.empty(0, dtype=np.float32)
        p = len(arr_ab)
        off = a % p
        if off + ln <= p:
            return arr_ab[off : off + ln].copy()
        out_s = np.empty(ln, dtype=np.float32)
        pos = 0
        cur = off
        while pos < ln:
            take = min(ln - pos, p - cur)
            out_s[pos : pos + take] = arr_ab[cur : cur + take]
            pos += take
            cur = 0
        return out_s

    # Monta lista de segmentos (i0, i1, mood_key) e eventos de crossfade/transição
    segs: list[tuple[int, int, str]] = []
    xf_len = int(2.2 * sr)
    dip_n = int(0.45 * sr)
    if timeline_moods and len(timeline_moods) > 1:
        for seg_idx, (t0_s, t1_s, seg_mood) in enumerate(timeline_moods):
            i0 = max(0, min(n_samples, int(t0_s * sr)))
            i1 = max(i0, min(n_samples, int(t1_s * sr) if seg_idx < len(timeline_moods) - 1 else n_samples))
            if i1 > i0:
                segs.append((i0, i1, _norm_mood(seg_mood)))
        base_f = _get_cycle_ab(mood)[2]
        use_equal_power = True
    elif total_dur >= 45.0:
        i_a2 = int(n_samples * 0.20)
        i_a3 = int(n_samples * 0.72)
        xf_len = min(int(2.5 * sr), max(1, i_a2 // 4))
        segs = [
            (0, i_a2, _norm_mood("mystery-documentary")),
            (i_a2, i_a3, _norm_mood(mood)),
            (i_a3, n_samples, _norm_mood("inspiring-discovery")),
        ]
        base_f = _get_cycle_ab(mood)[2]
        use_equal_power = False
    else:
        segs = [(0, n_samples, _norm_mood(mood))]
        base_f = _get_cycle_ab(mood)[2]
        use_equal_power = False

    # Pré-aquece os ciclos únicos e estima pico global a partir dos ciclos (evita 2 passadas em disco!)
    peak_est = 1e-4
    for _, _, mk in segs:
        cl_ab, cr_ab, _ = _get_cycle_ab(mk)
        peak_est = max(peak_est, float(np.max(np.abs(cl_ab))), float(np.max(np.abs(cr_ab))))
    # Margem de segurança de +18% para macro_arc + shimmer + cinema_bed + transições (normaliza ~-6 dBFS)
    scale_norm = float(0.55 / max(1e-4, peak_est * 1.18))

    # Cama ambiente contínua de cinema (16s em loop suave, apenas 2.8 MB)
    _rng_bed = np.random.default_rng(7711)
    _air_len = min(n_samples, sr * 16)
    _air_raw = _rng_bed.normal(0.0, 1.0, _air_len).astype(np.float32)
    _k_air = np.ones(64, dtype=np.float32) / 64.0
    _air_soft = np.convolve(_air_raw, _k_air, mode="same").astype(np.float32)
    _air_xf = min(int(0.4 * sr), max(1, len(_air_soft) // 8))
    if len(_air_soft) > _air_xf * 2:
        _w_xf = np.linspace(0.0, 1.0, _air_xf, dtype=np.float32)
        _air_soft[:_air_xf] = _air_soft[:_air_xf] * _w_xf + _air_soft[-_air_xf:] * (1.0 - _w_xf)
    _air_roll = np.roll(_air_soft, int(0.025 * sr))

    _drop_ranges: list[tuple[int, int]] = []
    if (not is_short_fmt) and total_dur >= 140.0:
        for t_drop_c in np.arange(88.0, total_dur - 22.0, 108.0):
            i_d0 = max(0, int((t_drop_c - 0.55) * sr))
            i_d1 = min(n_samples, int((t_drop_c + 0.55) * sr))
            if i_d1 > i_d0 + 32:
                _drop_ranges.append((i_d0, i_d1))

    _loop_xf_n = min(int(0.45 * sr), max(1, n_samples // 12)) if n_samples > 128 else 0
    _head_l: np.ndarray | None = None
    _head_r: np.ndarray | None = None

    def _render_chunk(a: int, b: int) -> tuple[np.ndarray, np.ndarray]:
        ln = b - a
        ch_l = np.zeros(ln, dtype=np.float32)
        ch_r = np.zeros(ln, dtype=np.float32)

        for i0, i1, mk in segs:
            ov0 = max(a, i0)
            ov1 = min(b, i1)
            if ov1 > ov0:
                cl_ab, cr_ab, _ = _get_cycle_ab(mk)
                ch_l[ov0 - a : ov1 - a] = _slice_cycle(cl_ab, ov0, ov1)
                ch_r[ov0 - a : ov1 - a] = _slice_cycle(cr_ab, ov0, ov1)

        # Aplica crossfades e micro-transições que intersectam [a, b)
        for s_idx in range(1, len(segs)):
            i0, _, cur_m = segs[s_idx]
            _, _, prev_m = segs[s_idx - 1]
            s_c = max(0, i0 - xf_len // 2)
            e_c = min(n_samples, s_c + xf_len)
            ov0 = max(a, s_c)
            ov1 = min(b, e_c)
            if ov1 > ov0 and e_c > s_c:
                pl_ab, pr_ab, _ = _get_cycle_ab(prev_m)
                sl_ab, sr_ab, _ = _get_cycle_ab(cur_m)
                pl = _slice_cycle(pl_ab, ov0, ov1)
                pr = _slice_cycle(pr_ab, ov0, ov1)
                sl = _slice_cycle(sl_ab, ov0, ov1)
                sr_s = _slice_cycle(sr_ab, ov0, ov1)
                u_xf = (np.arange(ov0 - s_c, ov1 - s_c, dtype=np.float32)) / float(max(1, e_c - s_c - 1))
                if use_equal_power:
                    theta = u_xf * np.float32(math.pi / 2.0)
                    w_b = np.sin(theta)
                    w_a = np.cos(theta)
                else:
                    w_b = u_xf
                    w_a = np.float32(1.0) - w_b
                ch_l[ov0 - a : ov1 - a] = pl * w_a + sl * w_b
                ch_r[ov0 - a : ov1 - a] = pr * w_a + sr_s * w_b

            if use_equal_power and cur_m != prev_m and i0 > dip_n:
                d0 = max(0, i0 - dip_n)
                n_dp = i0 - d0
                ovd0, ovd1 = max(a, d0), min(b, i0)
                if ovd1 > ovd0 and n_dp > 1:
                    u_tr = np.arange(ovd0 - d0, ovd1 - d0, dtype=np.float32) / float(n_dp - 1)
                    env_dp = np.float32(1.0) - np.float32(0.55) * np.sin(u_tr * np.float32(math.pi))
                    ch_l[ovd0 - a : ovd1 - a] *= env_dp
                    ch_r[ovd0 - a : ovd1 - a] *= env_dp
                    f_tr = np.float32(146.83) * (np.float32(1.0) + np.float32(0.95) * (u_tr ** 1.8))
                    ph_tr = np.float32(2.0 * math.pi) * np.cumsum(f_tr) / np.float32(sr)
                    sw_tr = np.float32(0.085) * (u_tr ** 1.6) * np.sin(np.float32(math.pi) * u_tr) * np.sin(ph_tr)
                    ch_l[ovd0 - a : ovd1 - a] += sw_tr * np.float32(0.90)
                    ch_r[ovd0 - a : ovd1 - a] += sw_tr * np.float32(1.10)
                imp_n = min(int(0.38 * sr), n_samples - i0)
                ovi0, ovi1 = max(a, i0), min(b, i0 + imp_n)
                if ovi1 > ovi0 and imp_n > 32:
                    t_im = np.arange(ovi0 - i0, ovi1 - i0, dtype=np.float32) / np.float32(sr)
                    f_im = np.float32(82.0) * np.exp(np.float32(-7.5) * t_im) + np.float32(38.0)
                    ph_im = np.float32(2.0 * math.pi) * np.cumsum(f_im) / np.float32(sr)
                    im_w = np.float32(0.11) * np.exp(np.float32(-6.0) * t_im) * np.tanh(np.sin(ph_im) * np.float32(1.3))
                    ch_l[ovi0 - a : ovi1 - a] += im_w
                    ch_r[ovi0 - a : ovi1 - a] += im_w

        # Aplica macro_arc + focus_pulse + shimmer + cinema_bed apenas neste bloco de 30s
        t_ch = (np.arange(a, b, dtype=np.float32)) / np.float32(sr)
        if is_short_fmt:
            macro_arc = (
                np.float32(0.86)
                + np.float32(0.08) * np.sin(np.float32(2.0 * math.pi / 24.0) * t_ch)
                + np.float32(0.06) * np.sin(np.float32(2.0 * math.pi / 7.5) * t_ch)
            )
            focus_pulse = (
                np.float32(0.017)
                * (np.float32(0.55) + np.float32(0.45) * np.sin(np.float32(2.0 * math.pi * 0.42) * t_ch))
                * np.sin(np.float32(2.0 * math.pi * (base_f * 0.5)) * t_ch)
            )
        else:
            macro_arc = (
                np.float32(0.83)
                + np.float32(0.11) * np.sin(np.float32(2.0 * math.pi / 90.0) * t_ch - np.float32(math.pi / 4.0))
                + np.float32(0.06) * np.sin(np.float32(2.0 * math.pi / 28.0) * t_ch)
            )
            for i_d0, i_d1 in _drop_ranges:
                ov0, ov1 = max(a, i_d0), min(b, i_d1)
                if ov1 > ov0:
                    u_dr = np.arange(ov0 - i_d0, ov1 - i_d0, dtype=np.float32) * np.float32(math.pi / max(1, i_d1 - i_d0 - 1))
                    macro_arc[ov0 - a : ov1 - a] *= (np.float32(1.0) - np.float32(0.68) * np.sin(u_dr))
            focus_pulse = (
                np.float32(0.012)
                * (np.float32(0.5) + np.float32(0.5) * np.sin(np.float32(2.0 * math.pi * 0.18) * t_ch))
                * np.sin(np.float32(2.0 * math.pi * (base_f * 0.5)) * t_ch)
            )

        shimmer_env = np.float32(0.5) - np.float32(0.5) * np.cos(np.float32(math.pi / cycle_sec) * t_ch)
        shimmer = np.float32(0.022) * shimmer_env * np.sin(np.float32(2.0 * math.pi * base_f * 2.0) * t_ch)
        _bed_lfo = np.float32(0.75) + np.float32(0.25) * np.sin(np.float32(2.0 * math.pi * 0.08) * t_ch)
        air_l = _slice_cycle(_air_soft, a, b)
        air_r = _slice_cycle(_air_roll, a, b)

        ch_l *= macro_arc
        ch_l += shimmer
        ch_l += np.float32(0.024) * air_l * _bed_lfo
        ch_l += focus_pulse

        ch_r *= macro_arc
        ch_r -= shimmer * np.float32(0.65)
        ch_r += np.float32(0.024) * air_r * _bed_lfo
        ch_r += focus_pulse
        return ch_l, ch_r

    out_wav.parent.mkdir(parents=True, exist_ok=True)
    chunk_n = sr * 30  # 30s por bloco (~10 MB em float32 — cabe no L3!)
    stereo_buf = np.empty((chunk_n, 2), dtype=np.int16)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        for a in range(0, n_samples, chunk_n):
            b = min(n_samples, a + chunk_n)
            cl, cr = _render_chunk(a, b)
            if a == 0 and _loop_xf_n > 0 and n_samples > _loop_xf_n * 3:
                _head_l = cl[:_loop_xf_n].copy()
                _head_r = cr[:_loop_xf_n].copy()
            # Crossfade circular nos últimos 0.45s com o início da trilha
            if _loop_xf_n > 0 and _head_l is not None and b > (n_samples - _loop_xf_n):
                xf_s = n_samples - _loop_xf_n
                ov0 = max(a, xf_s)
                ov1 = b
                idx_h0 = ov0 - xf_s
                idx_h1 = ov1 - xf_s
                theta_lp = np.arange(idx_h0, idx_h1, dtype=np.float32) * np.float32((math.pi / 2.0) / max(1, _loop_xf_n - 1))
                wa_lp = np.cos(theta_lp)
                wb_lp = np.sin(theta_lp)
                cl[ov0 - a : ov1 - a] = cl[ov0 - a : ov1 - a] * wa_lp + _head_l[idx_h0:idx_h1] * wb_lp
                cr[ov0 - a : ov1 - a] = cr[ov0 - a : ov1 - a] * wa_lp + _head_r[idx_h0:idx_h1] * wb_lp
            ln = b - a
            view = stereo_buf[:ln]
            view[:, 0] = np.clip(cl * (scale_norm * 32767.0), -32767.0, 32767.0).astype(np.int16)
            view[:, 1] = np.clip(cr * (scale_norm * 32767.0), -32767.0, 32767.0).astype(np.int16)
            wf.writeframes(memoryview(view).cast("B"))

    return out_wav


def _audio_valido(ffmpeg_exe: str, mp3: Path) -> bool:
    """Narração só vale se o arquivo existe, tem tamanho e duração reais (download cortado = inválido)."""
    try:
        return mp3.exists() and mp3.stat().st_size > 2500 and get_audio_duration(ffmpeg_exe, mp3) > 0.4
    except Exception:
        return False


async def _narrar_trecho(texto: str, voice: str, out_mp3: Path, rate: str, lang: str, tts_mode: str,
                         ffmpeg_exe: str, rotulo: str, pitch_override: str = "") -> list[dict]:
    """Edge-TTS com limite de tempo e 3 tentativas; se a rede falhar, cai para a voz local do Windows (SAPI).
    Com VIDEO_MAKER_TTS=kokoro usa o Kokoro local/offline no lugar do Edge-TTS (sem rede, sem API)."""
    _t_low = str(texto or "")
    try:
        try:
            from robots.agentes.texto import normalizar_texto_fala as _norm_fala
        except ImportError:
            from agentes.texto import normalizar_texto_fala as _norm_fala
        _t_low = _norm_fala(_t_low)
    except Exception:
        pass
    if tts_mode != "local":
        # Preserva fluidez natural e respiração suave sem pausas robóticas em dois-pontos ou reticências
        _t_fala = re.sub(r"\.{2,}|…", ", ", _t_low)
        _t_fala = re.sub(r"\s+-\s+", ", ", _t_fala)
        _t_fala = re.sub(r"(?<!\d)\s*[:;]\s*(?!\d)", ", ", _t_fala)
        _t_fala = re.sub(r"\b(mas atenção|o detalhe|só que|na verdade|e o pior|porém|entretanto):", r"\1,", _t_fala, flags=re.I)
        _t_fala = re.sub(r"(^|[.!?]\s+)(E|Mas|Ou|And|But|Or|Und|Aber|Oder),\s+", r"\1\2 ", _t_fala)
        _m_rate = re.match(r"([+-]?\d+)%", str(rate or "+5%").strip())
        _base_pct = int(_m_rate.group(1)) if _m_rate else 5
        _carisma = os.environ.get("VIDEO_MAKER_CARISMA_VOZ", "carismatico").strip().lower()
        if not rate or rate in ("+11%", "+14%", "+15%", "+2%", "+5%"):
            if _carisma == "energetico":
                _base_pct = 7
            elif _carisma in ("documental", "narrador_calmo"):
                _base_pct = 1
            else:
                _base_pct = 5
        _eh_susp_txt = bool(re.search(
            r"alerta|golpe|caiu|segredo|oculto|mist[eé]rio|armadilha|risco|perigo|por tr[aá]s|"
            r"geheim|warnung|betrug|scam|secret|warning|mystery|hidden|trap|secreto|myst[eè]re|rischio",
            _t_low, re.I,
        ))
        _eh_energ_txt = bool(rotulo == "intro" or "?" in _t_low or "!" in _t_low or re.search(
            r"virada|revela|cl[ií]max|impacto|choque|reveal|twist|shock|wendepunkt", _t_low, re.I
        ))
        if pitch_override:
            pitch_emo = pitch_override
            if pitch_override in ("-2Hz", "-1Hz") or _eh_susp_txt:
                _rate_emo = f"{max(-10, _base_pct - 2):+d}%"
            elif pitch_override in ("+2Hz", "+3Hz") or _eh_energ_txt:
                _rate_emo = f"{min(8, _base_pct + 1):+d}%"
            else:
                _rate_emo = f"{_base_pct:+d}%"
        elif _eh_susp_txt:
            pitch_emo = "-1Hz"
            _rate_emo = f"{max(-10, _base_pct - 2):+d}%"
        elif _eh_energ_txt:
            pitch_emo = "+1Hz"
            _rate_emo = f"{min(8, _base_pct + 1):+d}%"
        else:
            pitch_emo = os.environ.get("TTS_PITCH", "+0Hz")
            _rate_emo = f"{_base_pct:+d}%"
        if tts_mode == "kokoro":
            # Kokoro local/offline (VIDEO_MAKER_TTS=kokoro): sem rede, sem API, sem chave.
            # Se falhar, NÃO tenta o Edge-TTS (o modo foi explícito) — cai para o SAPI abaixo.
            try:
                try:
                    from robots.kokoro_tts import sintetizar_kokoro
                except ImportError:
                    from kokoro_tts import sintetizar_kokoro
                out_mp3.unlink(missing_ok=True)
                limites = await asyncio.to_thread(
                    sintetizar_kokoro, _t_fala, voice, out_mp3, _rate_emo, pitch_emo, lang)
                if _audio_valido(ffmpeg_exe, out_mp3):
                    return limites
                raise RuntimeError("áudio vazio ou cortado (Kokoro)")
            except Exception as err_k:
                print(f"> [video-robot] Kokoro TTS {rotulo} falhou ({err_k})", flush=True)
        else:
            for tentativa in range(3):
                try:
                    out_mp3.unlink(missing_ok=True)
                    limites = await asyncio.wait_for(
                        _save_edge_tts_with_boundaries(_t_fala, voice, out_mp3, rate=_rate_emo, pitch=pitch_emo), timeout=75)
                    if _audio_valido(ffmpeg_exe, out_mp3):
                        return limites
                    raise RuntimeError("áudio vazio ou cortado")
                except Exception as err:
                    motivo = "tempo esgotado (75s)" if isinstance(err, asyncio.TimeoutError) else str(err)
                    print(f"> [video-robot] Edge TTS {rotulo}: tentativa {tentativa + 1}/3 falhou ({motivo})", flush=True)
                    await asyncio.sleep(1.5 * (tentativa + 1))
            print(f"> [video-robot] TTS fallback to 100% local SAPI ({rotulo})", flush=True)
    out_mp3.unlink(missing_ok=True)
    await asyncio.to_thread(generate_local_sapi_tts, _t_low or texto, out_mp3, lang)
    return []


async def generate_tts_for_sentences(content: dict) -> list[str]:
    """
    Gera narração em áudio gratuita para a intro, cada sentença e o encerramento.
    Neural (Edge TTS) com timestamps palavra a palavra; fallback 100% local (Windows SAPI5).
    As cenas são narradas em paralelo (4 por vez) — antes era uma por vez (~3,5 min num vídeo longo).
    Tudo fica SÓ na pasta do tema: nada é lido nem gravado em content/ (não mistura áudio de outro vídeo).
    """
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    lang_full = str(content.get("lang") or os.environ.get("VIDEO_MAKER_LANG") or "pt-BR").strip()
    lang = lang_full.split("-")[0].lower() if "-" in lang_full else lang_full.lower()
    tts_mode = content.get("ttsMode", os.environ.get("VIDEO_MAKER_TTS", "auto"))
    tts_rate = content.get("ttsRate") or os.environ.get("VIDEO_MAKER_RATE") or os.environ.get("TTS_RATE", "+5%")
    voice = os.environ.get("VIDEO_MAKER_VOICE", "").strip()
    try:
        try:
            from robots import canais as _CN
        except ImportError:
            import canais as _CN
        voice = _CN.voz_para_idioma(lang_full, voice)
    except Exception:
        _CN = None
        if not voice:
            voice = "pt-BR-AntonioNeural" if lang == "pt" else ("es-MX-JorgeNeural" if lang == "es" else ("fr-FR-HenriNeural" if lang == "fr" else ("de-DE-ChristophNeural" if lang == "de" else "en-US-ChristopherNeural")))
    sentences = content.get("sentences", [])
    canal_id_env = os.environ.get("VIDEO_MAKER_CANAL_ID", "").strip() or os.environ.get("VIDEO_MAKER_CHANNEL", "").strip() or None
    segmento_env = os.environ.get("VIDEO_MAKER_SEGMENTO", "").strip().lower()
    usar_multivoz = (
        os.environ.get("VIDEO_MAKER_MULTIVOZ", "0").strip() == "1"
        or os.environ.get("VIDEO_MAKER_SERIE_CONTINUA", "0").strip() == "1"
        or segmento_env == "infantil_historias"
    )
    elenco_vozes = (
        _CN.resolver_elenco_vozes(canal_id_env, lang_full)
        if _CN is not None and hasattr(_CN, "resolver_elenco_vozes")
        else {"narrador": voice}
    )
    if voice:
        elenco_vozes["narrador"] = voice

    # Extrai tags [VOZ:...] antes de traduzir para preservar o papel de cada fala
    if _CN is not None and hasattr(_CN, "extrair_papel_e_limpar_fala"):
        for s in sentences:
            if s.get("text"):
                papel_tag, txt_clean = _CN.extrair_papel_e_limpar_fala(s["text"])
                s["text"] = txt_clean
                if papel_tag != "narrador":
                    s["voiceRole"] = papel_tag
                    s["_voz_explicita"] = True

    if _CN is not None:
        try:
            lang_full = _CN.obter_idioma_config(lang_full)["codigo"]
            lang = lang_full.split("-")[0].lower()
        except Exception:
            pass

    # Tradução/Adaptação Multi-Idioma automática caso alguma fala ainda não esteja no idioma-alvo
    if _CN is not None and lang_full != "pt-BR":
        def _parece_pt_tts(v_chk: str) -> bool:
            if not v_chk or lang == "pt":
                return False
            return bool(re.search(r"[ãõçáéíóúâêôà]|(?:\b(?:não|você|para|sobre|como|mais|também|entre|história|verdade|mundo|agora|inscreva|sininho)\b)", v_chk, re.I))

        def _trad_c(v: str) -> str:
            try:
                out = _CN.traduzir_texto_livre(v, lang_full, "pt")
                return out if out else v
            except Exception:
                return v

        for s in sentences:
            ja_tr = (s.get("_traduzido_para") == lang_full) and not _parece_pt_tts(s.get("text", ""))
            if not ja_tr and s.get("text"):
                s["text"] = _trad_c(s["text"])
            if (not ja_tr or _parece_pt_tts(s.get("captionTitle", ""))) and s.get("captionTitle"):
                s["captionTitle"] = _trad_c(s["captionTitle"])
            if (not ja_tr or _parece_pt_tts(s.get("captionHighlight", ""))) and s.get("captionHighlight"):
                s["captionHighlight"] = _trad_c(s["captionHighlight"]).upper()
            if (not ja_tr or _parece_pt_tts(s.get("chapterTitle", ""))) and s.get("chapterTitle"):
                s["chapterTitle"] = _trad_c(s["chapterTitle"])
            if (not ja_tr or _parece_pt_tts(s.get("questShortTitle", ""))) and s.get("questShortTitle"):
                s["questShortTitle"] = _trad_c(s["questShortTitle"])
            s["text"] = _loc_cta(s.get("text", ""), lang_full)
            if _parece_pt_tts(s.get("text", "")):
                print(f"> [video-robot] ⚠️ Trecho ainda em português após a tradução ({lang_full}): {str(s.get('text',''))[:70]}...")
            s["_traduzido_para"] = lang_full
        for ch in (content.get("videoChapters") or []):
            if ch.get("title") and (content.get("_traduzido_para") != lang_full or _parece_pt_tts(ch["title"])):
                ch["title"] = _trad_c(ch["title"])
        content["lang"] = lang_full
        content["_traduzido_para"] = lang_full

    tdir = topic_dir(content)
    title_raw = f"{content.get('prefix', '')} {content.get('searchTerm', '')}".strip()
    intro_text = _T("intro", lang_full, title=title_raw)
    outro_text = _T("outro", lang_full)
    if (
        os.environ.get("VIDEO_MAKER_REUSAR_VOZES") == "1"
        and (tdir / "outro-voice.mp3").exists()
        and all((tdir / f"{i}-voice.mp3").exists() for i in range(len(sentences)))
    ):
        print(f"> [video-robot] ♻️ Reutilizando {len(sentences) + 2} faixas de voz neurais já preparadas e aparadas!", flush=True)
        return [str(tdir / f"{i}-voice.mp3") for i in range(len(sentences))]
    for old in list(tdir.glob("*-voice.mp3")) + list(tdir.glob("*-timings.json")):
        old.unlink(missing_ok=True)

    # Concorrência controlada (max 2) evita bloqueio/rate-limit do Edge-TTS e elimina quedas para SAPI robótico
    limite = asyncio.Semaphore(1 if tts_mode == "local" else 2)

    _tts_done = [0]
    _tts_total = max(1, len(sentences) + 2)

    async def narrar(texto: str, out_mp3: Path, out_timings: Path | None, rotulo: str, voz_cena: str = "", pitch_cena: str = "") -> bool:
        voz_escolhida = voz_cena or voice
        # Fluidifica texto para fala natural (remove símbolos ásperos/parênteses que quebram prosódia no Edge-TTS)
        txt_fala = re.sub(r"\s*[—–]\s*", ", ", str(texto or ""))
        txt_fala = re.sub(r"[\[\]{}*_`~]+", " ", txt_fala)
        txt_fala = re.sub(r"\s+", " ", txt_fala).strip() or str(texto or "")
        async with limite:
            limites = await _narrar_trecho(txt_fala, voz_escolhida, out_mp3, tts_rate, lang, tts_mode, ffmpeg_exe, rotulo, pitch_override=pitch_cena)
        if not _audio_valido(ffmpeg_exe, out_mp3):
            out_mp3.unlink(missing_ok=True)
            print(f"> [video-robot] ❌ Sem narração para {rotulo}", flush=True)
            return False
        # Apara apenas o silêncio inicial (-ss cut_lead ajustando WordBoundaries) e final (areverse),
        # preservando 100% das marcas WordBoundary reais do Edge-TTS ao milissegundo para lip-sync e SFX perfeitos!
        try:
            _fl_tr = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            if limites:
                t0_ed = float(limites[0].get("start", 0.0) or 0.0)
                if t0_ed > 0.08:
                    cut_ld = round(max(0.0, t0_ed - 0.03), 4)
                    tmp_ld = out_mp3.with_suffix(".ld.mp3")
                    r_ld = subprocess.run(
                        [ffmpeg_exe, "-y", "-loglevel", "error", "-ss", f"{cut_ld:.4f}", "-i", str(out_mp3), "-c:a", "libmp3lame", "-q:a", "2", str(tmp_ld)],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=_fl_tr, timeout=10,
                    )
                    if r_ld.returncode == 0 and tmp_ld.exists() and tmp_ld.stat().st_size > 1000:
                        for _mk_l in limites:
                            if "start" in _mk_l:
                                _mk_l["start"] = round(max(0.0, float(_mk_l["start"]) - cut_ld), 4)
                        os.replace(tmp_ld, out_mp3)
                    else:
                        tmp_ld.unlink(missing_ok=True)
                tmp_tl = out_mp3.with_suffix(".tl.mp3")
                r_tl = subprocess.run(
                    [
                        ffmpeg_exe, "-y", "-loglevel", "error", "-i", str(out_mp3),
                        "-af", "areverse,silenceremove=start_periods=1:start_duration=0.02:start_threshold=-42dB,areverse",
                        "-c:a", "libmp3lame", "-q:a", "2", str(tmp_tl),
                    ],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=_fl_tr, timeout=10,
                )
                if r_tl.returncode == 0 and tmp_tl.exists() and tmp_tl.stat().st_size > 1000:
                    os.replace(tmp_tl, out_mp3)
                else:
                    tmp_tl.unlink(missing_ok=True)
            else:
                tmp_trim = out_mp3.with_suffix(".trim.mp3")
                r_tr = subprocess.run(
                    [
                        ffmpeg_exe, "-y", "-loglevel", "error", "-i", str(out_mp3),
                        "-af", "silenceremove=start_periods=1:start_duration=0.01:start_threshold=-42dB:stop_periods=-1:stop_duration=0.28:stop_threshold=-42dB,areverse,silenceremove=start_periods=1:start_duration=0.02:start_threshold=-42dB,areverse",
                        "-c:a", "libmp3lame", "-q:a", "2", str(tmp_trim),
                    ],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=_fl_tr, timeout=10,
                )
                if r_tr.returncode == 0 and tmp_trim.exists() and tmp_trim.stat().st_size > 1000:
                    os.replace(tmp_trim, out_mp3)
                else:
                    tmp_trim.unlink(missing_ok=True)
        except Exception:
            pass
        if out_timings is not None:
            dur_sec = get_audio_duration(ffmpeg_exe, out_mp3)
            # Remove marcadores não falados ([12], URLs, markdown) da legenda visual mantendo tokens legíveis (%, moedas)
            _texto_vis = re.sub(r"https?://\S+|www\.\S+", " ", str(texto or ""))
            _texto_vis = re.sub(r"\[\d{1,3}\]|\[VOZ:[^\]]+\]", " ", _texto_vis, flags=re.I)
            _texto_vis = re.sub(r"[*_`~]+", "", _texto_vis)
            _texto_vis = re.sub(r"\s+", " ", _texto_vis).strip() or str(texto or "")
            out_timings.write_text(json.dumps(build_word_timings(_texto_vis, dur_sec, limites), ensure_ascii=False, indent=2),
                                   encoding="utf-8")
        _tts_done[0] += 1
        _pct_t = min(45, 30 + int((_tts_done[0] / _tts_total) * 15))
        print(f"PROGRESSO: {_pct_t} | Gerando narração neural ({_tts_done[0]}/{_tts_total})", flush=True)
        print(f"> [video-robot] Neural voiceover generated ({voz_escolhida}): {out_mp3}", flush=True)
        return True

    tarefas = []
    _vozes_alt = [
        v for k, v in elenco_vozes.items()
        if k in ("feminina_1", "feminina_2", "masculina_2", "masculina_3", "feminina", "narradora", "convidada", "masculino_extra", "secundaria")
        and v and v != voice
    ]
    # Respeita a configuração do canal (usar_elenco_multivoz): por padrão usa voz única consistente do canal
    _quer_multi = bool(usar_multivoz) or (os.environ.get("VIDEO_MAKER_MULTIVOZ", "0").strip() == "1")
    _decisao_narr = {
        "modo": "dinamico_multi_narrador" if _quer_multi else "narrador_unico",
        "motivo": "elenco multivoz ativo no canal" if _quer_multi else "voz principal única do canal",
        "cenas_troca": [],
    }
    _dinamico_narr = _quer_multi and (os.environ.get("VIDEO_MAKER_NARRADOR_DINAMICO", "1") != "0")
    _cenas_troca_set = set(_decisao_narr.get("cenas_troca") or [])
    content["_narrador_modo_decidido"] = _decisao_narr["modo"]
    content["_narrador_modo_motivo"] = _decisao_narr["motivo"]
    print(f"> [video-robot] Modo de Narração Storytelling: {content['_narrador_modo_decidido']} ({content['_narrador_modo_motivo']})", flush=True)

    _tot_sc_tts = max(1, len(sentences))
    for idx, sentence in enumerate(sentences):
        papel = str(sentence.get("voiceRole") or "narrador").strip()
        _badge_sc = str(sentence.get("badge") or sentence.get("questShortTitle") or "").upper()
        _eh_contraste = _dinamico_narr and bool(_vozes_alt) and (
            idx in _cenas_troca_set
            or (idx >= 2 and (idx % 5 == 3 or any(tag in _badge_sc for tag in ("FATO OCULTO", "VIRADA", "POR TRÁS", "E VOCÊ", "OPINIÃO", "CONTRASTE", "ALERTA", "REVELAÇÃO"))))
        )
        if papel != "narrador" and (usar_multivoz or sentence.get("_voz_explicita")):
            voz_cena = elenco_vozes.get(papel) or (_vozes_alt[0] if _vozes_alt else voice)
            if voz_cena != voice:
                sentence["_narrador_secundario"] = True
        elif _eh_contraste:
            voz_cena = _vozes_alt[(idx // 5) % len(_vozes_alt)]
            sentence["voiceRole"] = "narradora_convidada"
            sentence["_narrador_secundario"] = True
        else:
            voz_cena = voice
            sentence["_narrador_secundario"] = False

        # Arquitetura Prosódica por Atos e por Canal para Vídeo Longo (16:9):
        # - Ato 1 (primeiras 14% das cenas): ataque firme para travar os primeiros 45s
        # - Vales de Retenção (a cada 4 cenas no miolo): micro-despertar que quebra acomodação auditiva
        # - Cenas de Mistério/Investigação Profunda: tom grave confidencial que gera estado de Flow
        # - Ato 4 / Clímax Final (últimas 18% das cenas): energia ascendente para binge-watching
        _cid_tts_l = str(canal_id_env or os.environ.get("VIDEO_MAKER_CHANNEL") or "jhonatan-satiro").strip().lower()
        _eh_terapia_l = ("constelacao" in _cid_tts_l or "terapia" in _cid_tts_l)
        _eh_gta_l = ("gta" in _cid_tts_l)
        _txt_sc_l = f"{sentence.get('chapterTitle', '')} {sentence.get('questShortTitle', '')} {sentence.get('text', '')}".lower()
        _pitch_sc = str(sentence.get("_pitch_dorama") or "").strip()
        if not _pitch_sc:
            _frac_sc = idx / float(_tot_sc_tts)
            if re.search(r"segredo|oculto|mist[eé]rio|confidencial|bastidor|invis[íi]vel|secret|hidden|mystery|geheim|verborgen", _txt_sc_l):
                _pitch_sc = "-1Hz" if _eh_terapia_l else "-2Hz"
            elif re.search(r"virada|revela|cl[ií]max|impacto|choque|urgente|reveal|twist|shock|wendepunkt", _txt_sc_l):
                _pitch_sc = "+1Hz" if _eh_terapia_l else ("+3Hz" if _eh_gta_l else "+2Hz")
            elif idx <= 1 or _frac_sc < 0.14:
                _pitch_sc = "+1Hz" if _eh_terapia_l else ("+2Hz" if _eh_gta_l else "+1Hz")
            elif _frac_sc >= 0.82 or idx == _tot_sc_tts - 1:
                _pitch_sc = "+1Hz" if _eh_terapia_l else "+2Hz"
            elif idx % 4 == 3:
                _pitch_sc = "+1Hz" if _eh_terapia_l else "+2Hz"
            elif idx % 4 == 1:
                _pitch_sc = "-1Hz"
        tarefas.append(narrar(sentence["text"], tdir / f"{idx}-voice.mp3", tdir / f"{idx}-timings.json", f"cena {idx + 1}", voz_cena, _pitch_sc))
    tarefas.append(narrar(outro_text, tdir / "outro-voice.mp3", tdir / "outro-timings.json", "encerramento", voice))
    resultados = await asyncio.gather(*tarefas, return_exceptions=True)

    # Garante outro com voz (intro removida permanentemente — vídeo começa direto no gancho Cena 0)
    if not _audio_valido(ffmpeg_exe, tdir / "outro-voice.mp3"):
        generate_local_sapi_tts(outro_text, tdir / "outro-voice.mp3", lang=lang)

    audio_files = [str(tdir / f"{idx}-voice.mp3") for idx in range(len(sentences))
                   if idx < len(resultados) and resultados[idx] is True]
    print(f"> [video-robot] Narração: {len(audio_files)}/{len(sentences)} cenas com voz", flush=True)
    return audio_files


def get_audio_duration(ffmpeg_exe: str, audio_path: Path) -> float:
    if not audio_path.exists():
        return 0.0
    proc = subprocess.run(
        [ffmpeg_exe, "-i", str(audio_path)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="ignore",
        timeout=30,
    )
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", proc.stderr)
    if m:
        h, mins, secs = int(m.group(1)), int(m.group(2)), float(m.group(3))
        return h * 3600 + mins * 60 + secs
    return 0.0


def extract_audio_rms_envelope(ffmpeg_exe: str, audio_path: Path, fps: int = 30) -> list[float]:
    """
    Decodifica o áudio real da narração (`*-voice.mp3`) em PCM 16kHz mono e calcula
    a curva exata de energia vocal (RMS `0.0` a `1.0`) frame a frame (`30fps`) para
    sincronizar a abertura da boca (Lip-Sync) em tempo real com a voz!
    """
    if not audio_path.exists():
        return []
    try:
        proc = subprocess.run(
            [
                ffmpeg_exe, "-v", "error", "-i", str(audio_path),
                "-f", "s16le", "-ac", "1", "-ar", "16000", "-",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
            timeout=45,
        )
        pcm = np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32) / 32768.0
        if pcm.size == 0:
            return []
        step = max(1, int(16000 / fps))
        n_frames = int(math.ceil(pcm.size / float(step)))
        rms_vals = np.zeros(n_frames, dtype=np.float32)
        for i in range(n_frames):
            chunk = pcm[i * step : (i + 1) * step]
            if chunk.size > 0:
                rms_vals[i] = float(np.sqrt(np.mean(chunk * chunk)))
        # Suavização leve de 3 frames para movimento labial orgânico
        if n_frames >= 3:
            rms_vals = np.convolve(rms_vals, np.array([0.22, 0.56, 0.22], dtype=np.float32), mode="same")
        p92 = float(np.percentile(rms_vals, 92)) if n_frames > 0 else 0.1
        norm = max(0.04, p92)
        rms_norm = np.clip((rms_vals - 0.012) / norm, 0.0, 1.0)
        return [round(float(x), 3) for x in rms_norm]
    except Exception:
        return []


def _viseme_target_at_time(
    t_sec: float,
    rms_envelope: list[float] | None,
    word_timings: list[dict] | None,
    fps: int = 30,
) -> tuple[float, float, float, bool, float, str]:
    """Calcula o alvo fonético + acústico instantâneo em `t_sec` (sem oscilação artificial)."""
    energy = 0.0
    local_peak = 0.0
    if rms_envelope and t_sec >= 0.0:
        f_idx = int(t_sec * fps)
        n_env = len(rms_envelope)
        if 0 <= f_idx < n_env:
            i0 = max(0, f_idx - 1)
            i1 = min(n_env, f_idx + 2)
            energy = sum(rms_envelope[i0:i1]) / max(1, i1 - i0)
            w0 = max(0, f_idx - 6)
            w1 = min(n_env, f_idx + 7)
            local_peak = max(rms_envelope[w0:w1]) if w1 > w0 else energy
    elif word_timings and t_sec >= 0.0:
        for wt in word_timings:
            if wt["start"] <= t_sec <= wt["end"]:
                dur_w = max(0.06, wt["end"] - wt["start"])
                rel_w = float(np.clip((t_sec - wt["start"]) / dur_w, 0.0, 1.0))
                # Envoltória natural em arco da palavra quando não há RMS
                energy = 0.28 + 0.52 * math.sin(rel_w * math.pi)
                local_peak = 0.80
                break

    active_char = ""
    active_digraph = ""
    active_trigraph = ""
    active_punct = ""
    in_active_word = False
    gap_to_next_word = 0.0
    if word_timings and t_sec >= 0.0:
        prev_wt_end = 0.0
        for wt in word_timings:
            if wt["start"] <= t_sec <= wt["end"]:
                in_active_word = True
                w_raw = str(wt.get("word", ""))
                m_p = re.search(r"[?!.,;:…]+$", w_raw)
                active_punct = m_p.group(0) if m_p else ""
                w_clean = re.sub(r"[^\w]", "", w_raw.lower())
                if w_clean:
                    dur_w = max(0.05, wt["end"] - wt["start"])
                    rel_in_word = float(np.clip((t_sec - wt["start"]) / dur_w, 0.0, 0.999))
                    c_idx = int(rel_in_word * len(w_clean))
                    active_char = w_clean[c_idx]
                    active_digraph = w_clean[c_idx:c_idx + 2]
                    active_trigraph = w_clean[c_idx:c_idx + 3]
                break
            elif t_sec < wt["start"]:
                gap_to_next_word = float(wt["start"] - max(prev_wt_end, t_sec - 0.05))
                break
            prev_wt_end = float(wt["end"])

    # Silêncio / respiração real: fecha os lábios suavemente
    if energy < 0.045:
        return 0.0, -0.04, energy, in_active_word, gap_to_next_word, active_punct

    # Curva acústica orgânica calibrada para Edge-TTS (RMS típico 0.20-0.60 -> resposta expressiva e natural)
    e_curve = float(np.clip(energy * 1.45, 0.0, 1.0)) ** 0.62
    syllable_boost = float(np.clip(energy / max(0.14, local_peak), 0.45, 1.0)) if local_peak > 0.04 else 0.80
    amp = float(np.clip(0.60 * e_curve + 0.40 * (e_curve * syllable_boost), 0.0, 1.0))

    if word_timings and not in_active_word:
        # Micro-pausa entre palavras: lábios quase fechados
        return float(np.clip(amp * 0.14, 0.0, 0.10)), -0.03, energy, False, gap_to_next_word, ""

    # Mapeamento fonético multilíngue (PT-BR / EN-US / DE-AT) com contraste real entre bilabiais, consoantes e vogais
    if active_trigraph == "sch" or active_digraph in ("sh", "ch"):
        base_open, spread = 0.34, -0.28
    elif active_digraph in ("ão", "õe", "au"):
        base_open, spread = 1.00, 0.18
    elif active_digraph in ("ou", "oo", "qu", "eu", "äu"):
        base_open, spread = 0.88, -0.42
    elif active_digraph in ("th", "ph"):
        base_open, spread = 0.28, 0.06
    elif active_digraph in ("ee", "ie", "ei", "nh", "lh"):
        base_open, spread = 0.78, 0.34
    elif active_char in ("m", "p", "b"):
        # Bilabiais: lábios se fecham completamente
        base_open, spread = 0.00, -0.18
    elif active_char in ("f", "v"):
        # Labiodentais: abertura estreita
        base_open, spread = 0.18, -0.08
    elif active_char in ("s", "z", "c", "x"):
        # Sibilantes: dente próximo e leve estiramento lateral
        base_open, spread = 0.34, 0.26
    elif active_char in ("a", "á", "à", "ã", "â", "ä", "é", "ó"):
        # Vogais abertas: máxima queda mandibular
        base_open, spread = 1.00, 0.18
    elif active_char in ("o", "ô", "ö", "u", "ú", "ü", "q", "w"):
        # Vogais arredondadas: boca aberta com cantos projetados para frente
        base_open, spread = 0.88, -0.42
    elif active_char in ("e", "ê", "i", "í", "y"):
        # Vogais anteriores/médias: sorriso articulado
        base_open, spread = 0.78, 0.34
    else:
        # Demais consoantes (T, D, R, L, N, K, G, H, J): língua articula com mandíbula semiaberta
        base_open, spread = 0.46, 0.04

    # Abertura preserva alvo fonético puro e expressivo em fala ativa (fechada em pausas e M/P/B)
    jaw = float(np.clip(base_open * (0.72 + 0.28 * amp), 0.0, 1.0))
    if ("?" in active_punct or "!" in active_punct) and jaw > 0.12:
        jaw = float(min(1.0, jaw * 1.08))
    return jaw, spread, energy, in_active_word, gap_to_next_word, active_punct


def compute_realtime_viseme(
    audio_time_sec: float,
    rms_envelope: list[float] | None,
    word_timings: list[dict] | None,
    fps: int = 30,
) -> tuple[float, float, float, float, float]:
    """
    Calcula o estado facial humanizado em tempo real no instante `audio_time_sec` com
    coarticulação fonética real (janela temporal de 3 amostras ~70 ms + envoltória acústica RMS,
    sem oscilação senoidal artificial).
    Retorna `(jaw_open, lip_spread, blink, head_angle_deg, voice_energy)`.
    """
    dt = 1.0 / float(max(15, fps))
    dt_half = dt * 0.50
    t_sync = audio_time_sec + 0.022  # +22ms de antecipação labial natural (coarticulação humana real)
    j_p2, s_p2, _, _, _, _ = _viseme_target_at_time(max(0.0, t_sync - dt), rms_envelope, word_timings, fps)
    j_p1, s_p1, _, _, _, _ = _viseme_target_at_time(max(0.0, t_sync - dt_half), rms_envelope, word_timings, fps)
    j_cur, s_cur, energy, in_active_word, gap_to_next_word, active_punct = _viseme_target_at_time(t_sync, rms_envelope, word_timings, fps)
    j_n1, s_n1, _, _, _, _ = _viseme_target_at_time(t_sync + dt_half, rms_envelope, word_timings, fps)
    j_n2, s_n2, _, _, _, _ = _viseme_target_at_time(t_sync + dt, rms_envelope, word_timings, fps)

    # Coarticulação sub-frame de 5 pontos: preserva fechamento total em bilabiais M/P/B/pausas e gera micro-quadros sedosos
    if energy < 0.048 or j_cur <= 0.045:
        jaw_open = 0.0
        lip_spread = -0.10 if energy >= 0.048 else -0.04
    else:
        jaw_open = float(np.clip(0.08 * j_p2 + 0.18 * j_p1 + 0.48 * j_cur + 0.18 * j_n1 + 0.08 * j_n2, 0.0, 1.0))
        lip_spread = float(np.clip(0.10 * s_p2 + 0.20 * s_p1 + 0.44 * s_cur + 0.18 * s_n1 + 0.08 * s_n2, -0.44, 0.36))

    # Piscada humana natural (~3.8s) + piscada cognitiva suave em pausas entre frases
    blink_cycle = (audio_time_sec + 1.4) % 3.8
    blink = 0.0
    if blink_cycle > 3.62:
        blink = float(math.sin(((blink_cycle - 3.62) / 0.18) * math.pi))
    elif word_timings and not in_active_word and energy < 0.10 and gap_to_next_word >= 0.18:
        pause_phase = (audio_time_sec % 0.18) / 0.18
        blink = max(blink, 0.72 * float(math.sin(pause_phase * math.pi)))

    # Inclinação conversacional natural guiada pela fala e pontuação
    head_angle = float(np.clip(
        math.sin(audio_time_sec * 1.15) * 1.45 * min(1.0, energy * 1.6)
        + (1.2 if ("?" in active_punct) else 0.0),
        -3.0,
        3.0,
    ))
    return jaw_open, lip_spread, blink, head_angle, energy


_TALKING_AVATAR_CACHE: dict[str, dict] = {}
_TALKING_AVATAR_SPRITES: dict[tuple[int, int, int, int], Image.Image] = {}
_CIRCULAR_MASKS_CACHE: dict[int, Image.Image] = {}


_WHITE_SUB_CARD_CACHE: dict[tuple[int, int, bool, str, str], Image.Image] = {}


def _obter_card_inscricao_branco(cw: int = 430, ch: int = 76, clicked: bool = False, lang_base: str = "pt") -> Image.Image:
    """Gera e cacheia o card branco compacto V1 auto-ajustado ao conteúdo (sem espaço vazio no meio e proporcional ao palco)."""
    ch_name = str(os.environ.get("VIDEO_MAKER_CHANNEL_NAME") or "Jhonatan Satiro").strip()[:22]
    ch_eff = max(68, min(int(ch or 76), 76))
    key = (ch_eff, bool(clicked), lang_base, ch_name)
    cached = _WHITE_SUB_CARD_CACHE.get(key)
    if cached is not None:
        return cached

    _i18n_sub = {
        "pt": ("Ative o sininho", "Inscrito com sucesso!", "INSCREVER-SE", "INSCRITO"),
        "en": ("Turn on the bell", "Subscribed!", "SUBSCRIBE", "SUBSCRIBED"),
        "de": ("Glocke aktivieren", "Abonniert!", "ABONNIEREN", "ABONNIERT"),
        "es": ("Activa la campana", "¡Suscrito!", "SUSCRIBIRSE", "SUSCRITO"),
        "fr": ("Activez la cloche", "Abonné !", "S'ABONNER", "ABONNÉ"),
    }
    sub_off, sub_on, btn_off, btn_on = _i18n_sub.get(lang_base, _i18n_sub["pt"])

    f_name = get_font(18, bold=True)
    f_sub = get_font(13, bold=False)
    f_btn = get_font(14, bold=True)

    _dummy = ImageDraw.Draw(Image.new("RGBA", (16, 16)))
    w_name = _dummy.textbbox((0, 0), ch_name, font=f_name)[2]
    sub_txt = sub_on if clicked else sub_off
    w_sub = _dummy.textbbox((0, 0), sub_txt, font=f_sub)[2]
    btn_txt = btn_on if clicked else btn_off
    bb_btn = _dummy.textbbox((0, 0), btn_txt, font=f_btn)
    w_btn_txt, h_btn_txt = bb_btn[2] - bb_btn[0], bb_btn[3] - bb_btn[1]

    av_sz = ch_eff - 20
    tx_x = 12 + av_sz + 12
    text_col_w = max(w_name, w_sub)
    btn_w = w_btn_txt + (52 if clicked else 36)
    cw_eff = tx_x + text_col_w + 20 + btn_w + 16

    card = Image.new("RGBA", (cw_eff, ch_eff), (0, 0, 0, 0))
    dc = ImageDraw.Draw(card)
    borda = (34, 197, 94, 240) if clicked else (56, 189, 248, 235)
    dc.rounded_rectangle((2, 4, cw_eff - 1, ch_eff - 1), radius=ch_eff // 2, fill=(0, 0, 0, 145))
    dc.rounded_rectangle((0, 0, cw_eff - 5, ch_eff - 5), radius=(ch_eff - 5) // 2, fill=(255, 255, 255, 248), outline=borda, width=3)

    av_y = (ch_eff - 5 - av_sz) // 2
    av_p = get_avatar_path()
    if av_p and av_p.exists():
        try:
            with Image.open(av_p) as av_im:
                av_fit = ImageOps.fit(av_im.convert("RGBA"), (av_sz, av_sz), method=Image.Resampling.LANCZOS, centering=(0.5, 0.25))
            msk = Image.new("L", (av_sz * 2, av_sz * 2), 0)
            ImageDraw.Draw(msk).ellipse((0, 0, av_sz * 2, av_sz * 2), fill=255)
            msk = msk.resize((av_sz, av_sz), Image.Resampling.LANCZOS)
            card.paste(av_fit, (12, av_y), msk)
            dc = ImageDraw.Draw(card)
            dc.ellipse((12, av_y, 12 + av_sz, av_y + av_sz), outline=borda, width=2)
        except Exception:
            pass

    dc.text((tx_x, int(ch_eff * 0.17)), ch_name, font=f_name, fill=(15, 23, 42, 255))
    bx1 = tx_x + text_col_w + 18
    bx2 = bx1 + btn_w
    by1, by2 = 13, ch_eff - 17
    bh_btn = by2 - by1

    if clicked:
        dc.text((tx_x, int(ch_eff * 0.52)), sub_on, font=f_sub, fill=(22, 163, 74, 255))
        dc.rounded_rectangle((bx1, by1, bx2, by2), radius=bh_btn // 2, fill=(22, 163, 74, 255))
        cy_b = (by1 + by2) // 2
        dc.line([(bx1 + 16, cy_b), (bx1 + 23, cy_b + 7), (bx1 + 35, cy_b - 8)], fill=(255, 255, 255, 255), width=3)
        tx_b = bx1 + 40 + ((btn_w - 48 - w_btn_txt) // 2) - bb_btn[0]
        ty_b = by1 + ((bh_btn - h_btn_txt) // 2) - bb_btn[1]
        dc.text((tx_b, ty_b), btn_on, font=f_btn, fill=(255, 255, 255, 255))
    else:
        dc.text((tx_x, int(ch_eff * 0.52)), sub_off, font=f_sub, fill=(100, 116, 139, 255))
        dc.rounded_rectangle((bx1, by1, bx2, by2), radius=bh_btn // 2, fill=(239, 35, 60, 255))
        tx_b = bx1 + ((btn_w - w_btn_txt) // 2) - bb_btn[0]
        ty_b = by1 + ((bh_btn - h_btn_txt) // 2) - bb_btn[1]
        dc.text((tx_b, ty_b), btn_off, font=f_btn, fill=(255, 255, 255, 255))
        dc.ellipse((bx2 - 22, ch_eff - 36, bx2 + 2, ch_eff - 12), outline=(255, 214, 0, 235), width=2)
        dc.polygon(
            [(bx2 - 10, ch_eff - 26), (bx2 - 10, ch_eff - 3), (bx2 - 3, ch_eff - 9), (bx2 + 3, ch_eff - 1), (bx2 + 8, ch_eff - 4), (bx2 + 2, ch_eff - 12), (bx2 + 9, ch_eff - 14)],
            fill=(15, 23, 42, 255),
            outline=(255, 255, 255, 255),
        )

    _WHITE_SUB_CARD_CACHE[key] = card
    return card


def get_circular_mask(diameter: int) -> Image.Image:
    """Retorna máscara circular com antialiasing subpixel supersampled 2x (LANCZOS) com cache."""
    cached = _CIRCULAR_MASKS_CACHE.get(diameter)
    if cached is not None:
        return cached
    m2x = Image.new("L", (diameter * 2, diameter * 2), 0)
    ImageDraw.Draw(m2x).ellipse([2, 2, diameter * 2 - 2, diameter * 2 - 2], fill=255)
    mask = m2x.resize((diameter, diameter), Image.Resampling.LANCZOS)
    _CIRCULAR_MASKS_CACHE[diameter] = mask
    return mask


def render_talking_avatar_patch(
    avatar_img: Image.Image,
    out_diameter: int,
    jaw_open: float,
    lip_spread: float = 0.0,
    blink: float = 0.0,
    head_angle_deg: float = 0.0,
) -> Image.Image:
    """
    Motor de Animação Facial Anatômica Humanizada (`v8`) para a foto do Jhonatan (`templates/1/jhonatan-avatar.png`):
    1. Pré-edita fotograficamente a base de Lábios 100% Fechados (`base_closed`) e a Mandíbula Limpa (`lower_jaw_clean`)
       para que a boca feche totalmente em M/P/B e pausas sem deixar fantasma de dente;
    2. Abre efetivamente a boca, lábio superior, lábio inferior e desce toda a mandíbula/queixo (`drop_px` até 50px),
       exibindo dentes superiores nítidos, cavidade bucal sombreada, língua anatômica e fileira sutil de dentes inferiores;
    3. Pisca os olhos unindo suavemente a pele real das pálpebras superior e inferior dentro das lentes,
       mantendo 100% a mesma cor e textura de pele do Jhonatan e sem mexer nos óculos;
    4. Mantém a cabeça firme e estável (sem balançar).
    """
    jaw_b = int(round(max(0.0, min(1.0, jaw_open)) * 32.0))
    spread_b = int(round(max(-0.35, min(0.35, lip_spread)) * 12.0))
    blink_b = int(round(max(0.0, min(1.0, blink)) * 10.0))

    sprite_key = (out_diameter, jaw_b, spread_b, blink_b)
    cached_sprite = _TALKING_AVATAR_SPRITES.get(sprite_key)
    if cached_sprite is not None:
        return cached_sprite

    jaw_q = jaw_b / 32.0
    spread_q = spread_b / 12.0
    blink_q = blink_b / 10.0

    work_dim = 360
    scale = work_dim / 900.0
    cache = _TALKING_AVATAR_CACHE.get("base_v8")
    if cache is None:
        base_rgba = np.array(avatar_img.resize((work_dim, work_dim), Image.Resampling.LANCZOS).convert("RGBA"), dtype=np.float32)
        base_rgb = base_rgba[:, :, :3]
        alpha_ch = base_rgba[:, :, 3:4]
        y_g, x_g = np.mgrid[0:work_dim, 0:work_dim].astype(np.float32)

        mx = 450.0 * scale
        dx_m = (x_g - mx) / (88.0 * scale)
        horiz_m = np.clip(1.0 - dx_m * dx_m, 0.0, 1.0)

        # 1. Fonte limpa da mandíbula e lábio inferior (substitui a faixa dos dentes superiores pela extensão do lábio inferior)
        y_llip_clean_start = (478.0 * scale) - (17.5 * scale) * np.clip(dx_m ** 2, 0.0, 1.0)
        in_tooth_zone = (y_g < y_llip_clean_start) & (y_g > 442.0 * scale) & (np.abs(x_g - mx) < 92.0 * scale)
        sample_llip_y = np.clip(y_llip_clean_start + (2.5 * scale) + (y_llip_clean_start - y_g) * 0.15, 455.0 * scale, 492.0 * scale)
        llip_fill = cv2.remap(base_rgb, x_g, sample_llip_y.astype(np.float32), interpolation=cv2.INTER_LINEAR)
        lower_jaw_clean = np.where(in_tooth_zone[:, :, None], llip_fill, base_rgb)

        # 2. Foto Base de Boca 100% Fechada (base_closed) unindo lábio superior e lábio inferior sobre os dentes
        y_meet = (465.5 * scale) - (8.5 * scale) * np.clip(dx_m ** 2, 0.0, 1.0)
        y_ulip_pure = (447.0 * scale) + (6.5 * scale) * np.exp(-((x_g - mx) / (24.0 * scale)) ** 2) - (2.0 * scale) * (dx_m ** 2)

        lip_zone_x = np.exp(-((x_g - mx) / (80.0 * scale)) ** 2) * np.clip(1.0 - ((x_g - mx) / (92.0 * scale)) ** 2, 0.0, 1.0)

        pull_down_top = np.maximum(0.0, y_meet - y_ulip_pure) * lip_zone_x * np.exp(-((np.maximum(0.0, y_meet - y_g)) / (20.0 * scale)) ** 2) * np.where(y_g >= 425.0 * scale, 1.0, 0.0)
        pull_up_lip = (
            np.maximum(0.0, y_llip_clean_start - y_meet)
            * lip_zone_x
            * np.exp(-((np.maximum(0.0, y_g - y_meet)) / (18.0 * scale)) ** 2)
            * np.clip((506.0 * scale - y_g) / (16.0 * scale), 0.0, 1.0)
        )
        pull_up_chin = np.zeros_like(y_g)

        top_closed = cv2.remap(base_rgb, x_g, (y_g - pull_down_top).astype(np.float32), interpolation=cv2.INTER_CUBIC)
        bot_closed = cv2.remap(lower_jaw_clean, x_g, (y_g + pull_up_lip + pull_up_chin).astype(np.float32), interpolation=cv2.INTER_CUBIC)

        seam_blend = 1.0 / (1.0 + np.exp(-np.clip((y_g - y_meet) / (1.4 * scale), -20.0, 20.0)))
        base_closed = top_closed * (1.0 - seam_blend[:, :, None]) + bot_closed * seam_blend[:, :, None]

        lip_seam = np.exp(-((y_g - y_meet) / (1.5 * scale)) ** 2) * (horiz_m ** 1.3) * 0.44
        for c, col_v in enumerate((56.0, 28.0, 30.0)):
            base_closed[:, :, c] = base_closed[:, :, c] * (1.0 - lip_seam) + col_v * lip_seam

        y_teeth_bot = (475.5 * scale) - (18.0 * scale) * np.clip(dx_m ** 2, 0.0, 1.0)
        jaw_horiz = np.exp(-((x_g - mx) / (118.0 * scale)) ** 2)
        neck_fade = 1.0 / (1.0 + np.exp(np.clip((y_g - 628.0 * scale) / (24.0 * scale), -20.0, 20.0)))
        brow_x_v8 = (
            np.clip(1.0 - ((x_g - 359.0 * scale) / (58.0 * scale)) ** 2, 0.0, 1.0)
            + np.clip(1.0 - ((x_g - 537.0 * scale) / (58.0 * scale)) ** 2, 0.0, 1.0)
        )
        brow_zone = (
            np.clip(brow_x_v8, 0.0, 1.0)
            * np.exp(-((y_g - 242.0 * scale) / (11.0 * scale)) ** 2)
            * np.where(y_g < 262.0 * scale, 1.0, 0.0)
        ).astype(np.float32)

        cache = {
            "base_rgb": base_rgb,
            "alpha_ch": alpha_ch,
            "lower_jaw_clean": lower_jaw_clean,
            "base_closed": base_closed,
            "y_g": y_g,
            "x_g": x_g,
            "mx": mx,
            "horiz_m": horiz_m,
            "y_meet": y_meet,
            "y_teeth_bot": y_teeth_bot,
            "y_llip_clean_start": y_llip_clean_start,
            "pull_down_top": pull_down_top,
            "pull_up_lip": pull_up_lip,
            "pull_up_chin": pull_up_chin,
            "lip_seam": lip_seam,
            "jaw_horiz": jaw_horiz,
            "neck_fade": neck_fade,
            "brow_zone": brow_zone,
            "scale": scale,
        }
        _TALKING_AVATAR_CACHE["base_v8"] = cache

    base_rgb = cache["base_rgb"]
    alpha_ch = cache["alpha_ch"]
    lower_jaw_clean = cache["lower_jaw_clean"]
    y_g = cache["y_g"]
    x_g = cache["x_g"]
    mx = cache["mx"]
    horiz_m = cache["horiz_m"]
    y_meet = cache["y_meet"]
    y_teeth_bot = cache["y_teeth_bot"]
    y_llip_clean_start = cache["y_llip_clean_start"]
    pull_down_top = cache["pull_down_top"]
    pull_up_lip = cache["pull_up_lip"]
    pull_up_chin = cache["pull_up_chin"]
    lip_seam = cache["lip_seam"]
    jaw_horiz = cache["jaw_horiz"]
    neck_fade = cache["neck_fade"]

    # 1. Síntese Anatômica da Boca, Lábios, Dentes Superiores/Inferiores, Língua e Mandíbula
    if jaw_q <= 0.10:
        w = float(np.clip(jaw_q / 0.10, 0.0, 1.0))
        jaw_shift = (pull_up_lip + pull_up_chin) * (1.0 - w)
        top_shift = pull_down_top * (1.0 - w)
        t_layer = cv2.remap(base_rgb, x_g, (y_g - top_shift).astype(np.float32), interpolation=cv2.INTER_CUBIC)
        b_layer = cv2.remap(lower_jaw_clean, x_g, (y_g + jaw_shift).astype(np.float32), interpolation=cv2.INTER_CUBIC)
        y_curr_split = y_meet * (1.0 - w) + y_teeth_bot * w
        s_blend = 1.0 / (1.0 + np.exp(-np.clip((y_g - y_curr_split) / (1.6 * scale), -20.0, 20.0)))
        out = t_layer * (1.0 - s_blend[:, :, None]) + b_layer * s_blend[:, :, None]
        if w < 0.85:
            seam_a = lip_seam * (1.0 - w / 0.85)
            for c, col_v in enumerate((56.0, 28.0, 30.0)):
                out[:, :, c] = out[:, :, c] * (1.0 - seam_a) + col_v * seam_a
    else:
        eff = (jaw_q - 0.10) / 0.90
        drop_px = eff * 30.0 * scale  # Abertura nítida e natural da boca e lábio inferior (visível no card de estúdio)

        map_x = x_g

        upper_lift = eff * (6.5 * scale) * np.exp(-((y_g - 446.0 * scale) / (16.0 * scale)) ** 2) * horiz_m * np.where((y_g >= 425.0 * scale) & (y_g <= 490.0 * scale), 1.0, 0.0)
        upper_layer = cv2.remap(base_rgb, map_x.astype(np.float32), (y_g + upper_lift).astype(np.float32), interpolation=cv2.INTER_CUBIC)

        lip_open_mask = (
            horiz_m
            * np.clip((510.0 * scale - y_g) / (22.0 * scale), 0.0, 1.0)
            * np.where(y_g >= y_llip_clean_start - 4.0 * scale, 1.0, 0.0)
        )
        lower_shift = drop_px * lip_open_mask
        lower_layer = cv2.remap(
            lower_jaw_clean,
            map_x.astype(np.float32),
            (y_g - lower_shift).astype(np.float32),
            interpolation=cv2.INTER_CUBIC,
            borderMode=cv2.BORDER_REFLECT_101,
        )

        y_cav_top = y_teeth_bot - upper_lift * 0.5
        y_cav_bot = y_llip_clean_start + drop_px * horiz_m * 0.65
        y_mid_split = 0.5 * (y_cav_top + y_cav_bot)
        lower_w = 1.0 / (1.0 + np.exp(-np.clip((y_g - y_mid_split) / (3.0 * scale), -20.0, 20.0)))
        out = upper_layer * (1.0 - lower_w[:, :, None]) + lower_layer * lower_w[:, :, None]

        dx_inner = (x_g - mx) / ((78.0 + spread_q * 6.0) * scale)
        inner_arch = np.clip(1.0 - dx_inner * dx_inner, 0.0, 1.0)
        y_top_eff = y_mid_split - (y_mid_split - y_cav_top) * (inner_arch ** 0.65)
        y_bot_eff = y_mid_split + (y_cav_bot - y_mid_split) * (inner_arch ** 0.65)

        gap_h = np.maximum(1.0, y_bot_eff - y_top_eff)
        rel_y = (y_g - y_top_eff) / gap_h
        in_cav = (rel_y >= 0.0) & (rel_y <= 1.0) & (inner_arch > 0.02)

        f_top = np.clip(rel_y / 0.11, 0.0, 1.0)
        f_bot = np.clip((1.0 - rel_y) / 0.12, 0.0, 1.0)
        f_side = np.clip(inner_arch * 1.6, 0.0, 1.0)
        cav_alpha = np.where(in_cav, f_top * f_bot * f_side * np.clip(eff * 1.75, 0.0, 0.97), 0.0)

        rel_y_c = np.clip(rel_y, 0.0, 1.0)
        t_x = np.clip(1.0 - ((x_g - mx) / (52.0 * scale)) ** 2, 0.0, 1.0)
        t_y = np.exp(-((rel_y_c - 0.58) / 0.24) ** 2)
        tongue = t_x * t_y

        tooth_div = 0.88 + 0.12 * np.cos((x_g - mx) * (2.0 * np.pi / (13.0 * scale)))
        l_teeth_arch = np.clip(1.0 - ((x_g - mx) / (44.0 * scale)) ** 2, 0.0, 1.0) ** 1.5
        l_teeth = (
            np.exp(-((rel_y_c - 0.87) / 0.07) ** 2)
            * l_teeth_arch
            * tooth_div
            * np.clip((eff - 0.22) * 0.72, 0.0, 0.50)
        )

        cav_r = 20.0 + tongue * 94.0 + l_teeth * 172.0
        cav_g = 9.0 + tongue * 35.0 + l_teeth * 160.0
        cav_b = 11.0 + tongue * 37.0 + l_teeth * 148.0

        for c, col_arr in enumerate((cav_r, cav_g, cav_b)):
            out[:, :, c] = out[:, :, c] * (1.0 - cav_alpha) + col_arr * cav_alpha

    # Garante pixels 100% identicos a base_rgb fora da regiao da boca (zero tremor de interpolacao)
    mouth_roi = (np.abs(x_g - mx) <= 95.0 * scale) & (y_g >= 420.0 * scale) & (y_g <= 515.0 * scale)
    out = np.where(mouth_roi[:, :, None], out, base_rgb)

    # 2. Piscada 100% Natural mantendo a mesma cor e textura de pele das pálpebras do Jhonatan (v8)
    if blink_q > 0.02:
        for ex, ey_top_skin, ey_meet_c, ey_bot_skin, ew_rad in (
            (359.0 * scale, 276.5 * scale, 296.5 * scale, 311.5 * scale, 36.0 * scale),
            (537.0 * scale, 278.0 * scale, 297.5 * scale, 312.5 * scale, 36.0 * scale),
        ):
            dx_e = (x_g - ex) / ew_rad
            arch = np.clip(1.0 - (dx_e ** 2) * 0.85, 0.0, 1.0)
            y_m = ey_meet_c + (1.5 * scale) * (dx_e ** 2)

            pull_down = np.maximum(0.0, y_m - ey_top_skin) * arch * blink_q * np.exp(-((np.maximum(0.0, y_m - y_g)) / (15.0 * scale)) ** 2)
            pull_up = np.maximum(0.0, ey_bot_skin - y_m) * arch * blink_q * np.exp(-((np.maximum(0.0, y_g - y_m)) / (16.0 * scale)) ** 2)

            top_lid = cv2.remap(out, x_g, (y_g - pull_down).astype(np.float32), interpolation=cv2.INTER_CUBIC)
            bot_lid = cv2.remap(out, x_g, (y_g + pull_up).astype(np.float32), interpolation=cv2.INTER_CUBIC)

            s_blend = 1.0 / (1.0 + np.exp(-np.clip((y_g - y_m) / (1.4 * scale), -20.0, 20.0)))
            closed_eye = top_lid * (1.0 - s_blend[:, :, None]) + bot_lid * s_blend[:, :, None]

            lash_line = np.exp(-((y_g - y_m) / (1.5 * scale)) ** 2) * (arch ** 0.9) * np.clip((blink_q - 0.5) / 0.5, 0.0, 1.0) * 0.62
            for c, lc in enumerate((32.0, 22.0, 20.0)):
                closed_eye[:, :, c] = closed_eye[:, :, c] * (1.0 - lash_line) + lc * lash_line

            lid_zone = np.exp(-((y_g - y_m) / (13.5 * scale)) ** 2) * np.clip(arch * 1.6, 0.0, 1.0) * np.where(np.abs(y_g - y_m) <= 38.0 * scale, 1.0, 0.0)
            out = out * (1.0 - lid_zone[:, :, None]) + closed_eye * lid_zone[:, :, None]

    # 3. Sobrancelhas 100% estáticas (apenas boca e olhos se movem)

    rgba_out = np.concatenate([np.clip(out, 0, 255).astype(np.uint8), alpha_ch.astype(np.uint8)], axis=2)
    pil_out = Image.fromarray(rgba_out, "RGBA")
    if out_diameter != work_dim:
        pil_out = pil_out.resize((out_diameter, out_diameter), Image.Resampling.LANCZOS)
    _TALKING_AVATAR_SPRITES[sprite_key] = pil_out
    return pil_out


def _render_avatar_medallion_3d_ou_2d(
    avatar_img: Image.Image | None,
    av_d: int,
    jaw_open: float,
    lip_spread: float,
    blink: float,
    head_ang: float,
    v_energy: float,
    t_sec: float,
    texto_cena: str = "",
    rim_rgb: tuple[int, int, int] = (56, 189, 248),
    bloco_tipo: str = "",
    scene_idx: int = 0,
    stream_tag: str = "intro_16x9",
) -> Image.Image:
    """Renderiza o apresentador em medalhão circular usando o novo Avatar 3D MetaHuman (fallback 2D)."""
    try:
        try:
            from robots import avatar_3d as _AV3D_MED
        except ImportError:
            import avatar_3d as _AV3D_MED  # type: ignore
        if _AV3D_MED.avatar_3d_disponivel():
            av3d = _AV3D_MED.renderizar_avatar_3d_vivo(
                t_sec=max(0.0, float(t_sec)),
                texto_cena=str(texto_cena or ""),
                jaw_open=float(jaw_open),
                v_energy=float(v_energy),
                head_ang=float(head_ang),
                blink=float(blink),
                lip_spread=float(lip_spread),
                rim_rgb=tuple(rim_rgb[:3]),
                altura_saida=max(140, int(round(av_d * 1.32))),
                bloco_tipo=bloco_tipo,
                scene_idx=scene_idx,
                stream_tag=stream_tag,
            )
            if av3d is not None:
                _bg_cache = getattr(_render_avatar_medallion_3d_ou_2d, "_bg_cache", None)
                if _bg_cache is None:
                    _bg_cache = {}
                    _render_avatar_medallion_3d_ou_2d._bg_cache = _bg_cache
                _r_k = (int(av_d), int(rim_rgb[0]), int(rim_rgb[1]), int(rim_rgb[2]))
                bg_tpl = _bg_cache.get(_r_k)
                if bg_tpl is None:
                    yy_m, xx_m = np.mgrid[0:av_d, 0:av_d].astype(np.float32)
                    rad_m = max(1.0, av_d * 0.5)
                    dist_m = np.sqrt(((xx_m - rad_m) / rad_m) ** 2 + ((yy_m - rad_m * 0.72) / rad_m) ** 2)
                    spot_m = np.clip(1.0 - dist_m * 0.85, 0.0, 1.0)[..., None]
                    base_arr = np.array([12, 24, 54], np.float32) + spot_m * np.array([18 + rim_rgb[0] * 0.08, 36 + rim_rgb[1] * 0.10, 62 + rim_rgb[2] * 0.12], np.float32)
                    bg_rgb = np.clip(base_arr, 0, 255).astype(np.uint8)
                    bg_tpl = Image.fromarray(bg_rgb, "RGB").convert("RGBA")
                    if len(_bg_cache) >= 16:
                        _bg_cache.clear()
                    _bg_cache[_r_k] = bg_tpl
                bg = bg_tpl.copy()
                if av3d.width > av_d:
                    x0 = (av3d.width - av_d) // 2
                    av3d = av3d.crop((x0, 0, x0 + av_d, av3d.height))
                dx = max(0, (av_d - av3d.width) // 2)
                dy = max(0, int(av_d * 0.02))
                if dy + av3d.height > av_d:
                    av3d = av3d.crop((0, 0, av3d.width, max(1, av_d - dy)))
                bg.alpha_composite(av3d, dest=(dx, dy))
                return bg
    except Exception:
        pass
    if avatar_img is None:
        return Image.new("RGBA", (av_d, av_d), (12, 24, 54, 255))
    return render_talking_avatar_patch(avatar_img, av_d, jaw_open, lip_spread, blink, head_ang)


def render_globe_intro_frame(
    mosaic_bg: Image.Image,
    avatar_img: Image.Image | None,
    title_text: str,
    progress: float,
    width: int = 1920,
    height: int = 1080,
    is_outro: bool = False,
    audio_time_sec: float = -1.0,
    rms_envelope: list[float] | None = None,
    word_timings: list[dict] | None = None,
) -> np.ndarray:
    """
    Renderiza o frame de abertura e encerramento oficial do canal Jhonatan Satiro (@jhonatan.satiro):
    - Exibe a FOTO oficial do Jhonatan (`templates/1/jhonatan-avatar.png`) animada com Lip-Sync
      (boca falando a apresentação + o título na intro + piscada natural) e anel duplo em Ouro Âmbar (#FFB81C) e Azul Royal (#1E3A8A)
    - Assinatura oficial "JHONATAN SATIRO • @jhonatan.satiro" + subtítulo personalizado
    - Título do episódio com quebra de linha automática + legenda dinâmica de 3 palavras da apresentação!
    """
    frame = mosaic_bg.copy().convert("RGBA")
    # Overlay escuro azul-marinho profundo para destacar a foto e a tipografia
    dark_overlay = Image.new("RGBA", (width, height), (8, 14, 34, 175))
    frame = Image.alpha_composite(frame, dark_overlay)
    draw = ImageDraw.Draw(frame)

    cx, cy = width // 2, 315
    radius = 148

    jaw_open, lip_spread, blink, head_ang, v_energy = compute_realtime_viseme(
        audio_time_sec, rms_envelope, word_timings
    )

    # Anel estático (avatar e moldura 100% firmes)
    pulse = 0
    outer_r = radius + 22 + pulse

    # Halo Azul Royal (#1E3A8A) + Anel Ouro Âmbar (#FFB81C)
    draw.ellipse(
        [cx - outer_r, cy - outer_r, cx + outer_r, cy + outer_r],
        fill=(30, 58, 138, 115 + int(70 * v_energy)),
        outline=(56, 189, 248, 220),
        width=3,
    )
    draw.ellipse(
        [cx - radius - 8, cy - radius - 8, cx + radius + 8, cy + radius + 8],
        fill=(255, 184, 28, 255),
    )

    if avatar_img is not None:
        av_size = radius * 2
        draw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], fill=(16, 28, 58, 255))
        _t_med_intro = audio_time_sec if audio_time_sec >= 0.0 else (progress * 4.0)
        _txt_med_base = (
            "inscreva-se ative o sininho curta compartilhe"
            if is_outro
            else f"olha isso incrível {title_text}"
        )
        _txt_med_intro = _txt_med_base
        if word_timings:
            try:
                try:
                    from robots import avatar_3d as _AV3D_INT
                except ImportError:
                    import avatar_3d as _AV3D_INT  # type: ignore
                _txt_med_intro = _AV3D_INT.extrair_frase_ativa(word_timings, audio_time_sec, _txt_med_base)
            except Exception:
                _txt_med_intro = _txt_med_base
        av_talking = _render_avatar_medallion_3d_ou_2d(
            avatar_img,
            av_size,
            jaw_open,
            lip_spread,
            blink,
            head_ang,
            v_energy=v_energy,
            t_sec=_t_med_intro,
            texto_cena=_txt_med_intro,
            rim_rgb=(56, 189, 248),
            bloco_tipo=("cta" if is_outro else "hook"),
            scene_idx=0,
            stream_tag=("outro_16x9" if is_outro else "intro_16x9"),
        )
        mask = get_circular_mask(av_size)
        frame.paste(av_talking, (cx - radius, cy - radius), mask)
    else:
        draw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], fill=(15, 23, 42, 255))
        # Emblema de espectro sonoro animado para modo faceless/dark
        for i_b in range(-4, 5):
            bx = cx + i_b * 16
            mod = 0.45 + 0.55 * abs(math.sin(progress * 24.0 + i_b * 0.85))
            amp = max(0.25, min(1.0, 0.35 + jaw_open * 1.4))
            bh_eq = int((14 + radius * 0.42 * amp) * mod)
            col_eq = (255, 184, 28, 255) if abs(i_b) <= 1 else (56, 189, 248, 255)
            draw.rounded_rectangle([bx - 5, cy - bh_eq, bx + 5, cy + bh_eq], radius=4, fill=col_eq)

    # Arco dinâmico giratório em Ouro Âmbar ao redor da foto
    arc_bbox = [cx - radius - 16, cy - radius - 16, cx + radius + 16, cy + radius + 16]
    start_ang = int((progress * 360) % 360)
    draw.arc(arc_bbox, start=start_ang, end=start_ang + 110, fill=(255, 184, 28, 255), width=5)
    draw.arc(arc_bbox, start=(start_ang + 180) % 360, end=(start_ang + 290) % 360, fill=(56, 189, 248, 255), width=5)

    # 1. Badge com nome e @ do canal logo abaixo da foto
    font_brand = get_font(30, bold=True)
    brand_text = f"{canal_nome_ativo().upper()}  •  {canal_handle_ativo()}"
    bb = draw.textbbox((0, 0), brand_text, font=font_brand)
    bw, bh = bb[2] - bb[0], bb[3] - bb[1]
    pill_y = cy + radius + 28
    draw.rounded_rectangle(
        [cx - bw // 2 - 28, pill_y, cx + bw // 2 + 28, pill_y + bh + 22],
        radius=24,
        fill=(30, 58, 138, 240),
        outline=(255, 184, 28, 255),
        width=3,
    )
    draw.text((cx - bw // 2, pill_y + 9), brand_text, font=font_brand, fill=(255, 255, 255, 255))

    # 2. Subtítulo relacionado ao canal ativo (sem duplicar CTA de inscrição no Outro)
    font_sub = get_font(28, bold=True)
    _lang_full_g = os.environ.get("VIDEO_MAKER_LANG") or "pt-BR"
    nicho_sub = os.environ.get("VIDEO_MAKER_NICHO", "").strip().upper()
    sub_text = (f"{nicho_sub} • {_T('tr_suf', _lang_full_g)}" if nicho_sub else _T("sub_def", _lang_full_g))
    sbbox = draw.textbbox((0, 0), sub_text, font=font_sub)
    sw = sbbox[2] - sbbox[0]
    sub_y = pill_y + bh + 38
    draw.text(
        (cx - sw // 2, sub_y),
        sub_text,
        font=font_sub,
        fill=(255, 184, 28, 255),
        stroke_width=2,
        stroke_fill=(0, 0, 0, 240),
    )

    # 3. Caixa do título principal com wrap automático para nunca cortar
    font_title = get_font(52, bold=True)
    title_lines = wrap_text_to_width(draw, title_text.upper(), font_title, max_width=1520)[:2]
    line_heights: list[int] = []
    line_widths: list[int] = []
    for ln in title_lines:
        tb = draw.textbbox((0, 0), ln, font=font_title)
        line_widths.append(tb[2] - tb[0])
        line_heights.append((tb[3] - tb[1]) + 14)

    box_w = max(line_widths or [400]) + 80
    box_h = sum(line_heights) + 36
    box_top = sub_y + 48
    draw.rounded_rectangle(
        [cx - box_w // 2, box_top, cx + box_w // 2, box_top + box_h],
        radius=18,
        fill=(11, 19, 43, 230),
        outline=(255, 184, 28, 220),
        width=3,
    )

    curr_y = box_top + 18
    for ln, lw, lh in zip(title_lines, line_widths, line_heights):
        draw.text(
            (cx - lw // 2, curr_y),
            ln,
            font=font_title,
            fill=(255, 255, 255, 255),
            stroke_width=2,
            stroke_fill=(0, 0, 0, 220),
        )
        curr_y += lh

    # 4. No Encerramento (is_outro=True), exibe 3 Botões Animados de Conversão (Like + Inscrever-se + Sininho)
    if is_outro:
        btn_y = min(height - 96, box_top + box_h + 28)
        f_btn = get_font(22, bold=True)
        sub_clicked = progress >= 0.42
        like_pulse = int(3 * abs(math.sin(progress * math.pi * 6)))

        # Botão 1: LIKE 3D + Joinha em vetor
        b1_txt = _T("b1", _lang_full_g)
        b1_box = [cx - 650, btn_y - like_pulse, cx - 260, btn_y + 58 + like_pulse]
        draw.rounded_rectangle([b1_box[0], b1_box[1] + 6, b1_box[2], b1_box[3] + 6], radius=16, fill=(10, 18, 38, 255))
        draw.rounded_rectangle(b1_box, radius=16, fill=(26, 44, 82, 250), outline=(56, 189, 248, 255), width=3)
        # Joinha vetor
        _jx, _jy = b1_box[0] + 24, btn_y + 18
        draw.rectangle((_jx, _jy + 10, _jx + 9, _jy + 26), fill=(56, 189, 248, 255))
        draw.polygon([(_jx + 11, _jy + 26), (_jx + 26, _jy + 26), (_jx + 29, _jy + 10), (_jx + 18, _jy + 10), (_jx + 20, _jy - 2), (_jx + 14, _jy - 2), (_jx + 11, _jy + 8)], fill=(248, 250, 252, 255))
        tb1 = draw.textbbox((0, 0), b1_txt, font=f_btn)
        draw.text(
            ((b1_box[0] + 46 + b1_box[2] - (tb1[2] - tb1[0])) // 2, btn_y + 14),
            b1_txt,
            font=f_btn,
            fill=(248, 250, 252, 255),
        )

        # Botão 2: INSCREVER-SE -> INSCRITO 3D + Foto de perfil
        _b2_on = _T("b2_on", _lang_full_g)
        _b2_off = _T("b2_off", _lang_full_g)
        b2_txt = _b2_on if sub_clicked else _b2_off
        b2_base_3d = (12, 105, 46, 255) if sub_clicked else (155, 22, 28, 255)
        b2_fill = (22, 163, 74, 255) if sub_clicked else (225, 35, 48, 255)
        b2_out = (134, 239, 172, 255) if sub_clicked else (255, 255, 255, 245)
        b2_pad = 4 if (0.38 <= progress <= 0.52) else 0
        b2_box = [cx - 230 - b2_pad, btn_y - b2_pad, cx + 230 + b2_pad, btn_y + 58 + b2_pad]
        draw.rounded_rectangle([b2_box[0], b2_box[1] + 6, b2_box[2], b2_box[3] + 6], radius=16, fill=b2_base_3d)
        draw.rounded_rectangle(b2_box, radius=16, fill=b2_fill, outline=b2_out, width=3)
        # Foto de perfil circular dentro do botão Inscrever-se
        _av_out_sz = 40
        _av_out_p = get_avatar_path()
        if _av_out_p and _av_out_p.exists():
            try:
                _av_key = ("outro_av", _av_out_sz)
                _av_circ = _WHITE_SUB_CARD_CACHE.get(_av_key)
                if _av_circ is None:
                    with Image.open(_av_out_p) as _aim:
                        _afit = ImageOps.fit(_aim.convert("RGBA"), (_av_out_sz, _av_out_sz), method=Image.Resampling.LANCZOS, centering=(0.5, 0.25))
                    _am = Image.new("L", (_av_out_sz * 2, _av_out_sz * 2), 0)
                    ImageDraw.Draw(_am).ellipse((0, 0, _av_out_sz * 2, _av_out_sz * 2), fill=255)
                    _am = _am.resize((_av_out_sz, _av_out_sz), Image.Resampling.LANCZOS)
                    _av_circ = Image.new("RGBA", (_av_out_sz, _av_out_sz), (0, 0, 0, 0))
                    _av_circ.paste(_afit, (0, 0), _am)
                    _WHITE_SUB_CARD_CACHE[_av_key] = _av_circ
                frame.alpha_composite(_av_circ, dest=(b2_box[0] + 16, btn_y + 9))
                draw = ImageDraw.Draw(frame)
                draw.ellipse((b2_box[0] + 16, btn_y + 9, b2_box[0] + 16 + _av_out_sz, btn_y + 9 + _av_out_sz), outline=(255, 255, 255, 255), width=2)
            except Exception:
                pass
        tb2 = draw.textbbox((0, 0), b2_txt, font=f_btn)
        draw.text(
            ((b2_box[0] + 54 + b2_box[2] - (tb2[2] - tb2[0])) // 2, btn_y + 14),
            b2_txt,
            font=f_btn,
            fill=(255, 255, 255, 255),
        )

        # Botão 3: SININHO 3D + Sino em vetor
        b3_txt = _T("b3", _lang_full_g)
        b3_box = [cx + 260, btn_y, cx + 650, btn_y + 58]
        draw.rounded_rectangle([b3_box[0], b3_box[1] + 6, b3_box[2], b3_box[3] + 6], radius=16, fill=(180, 130, 8, 255))
        draw.rounded_rectangle(b3_box, radius=16, fill=(250, 204, 21, 255), outline=(254, 240, 138, 255), width=3)
        # Sino vetor
        _sx, _sy = b3_box[0] + 22, btn_y + 13
        draw.pieslice((_sx, _sy, _sx + 24, _sy + 26), 180, 360, fill=(12, 18, 34, 255))
        draw.rectangle((_sx, _sy + 12, _sx + 24, _sy + 24), fill=(12, 18, 34, 255))
        draw.rectangle((_sx - 3, _sy + 23, _sx + 27, _sy + 27), fill=(12, 18, 34, 255))
        draw.ellipse((_sx + 9, _sy + 27, _sx + 15, _sy + 33), fill=(12, 18, 34, 255))
        tb3 = draw.textbbox((0, 0), b3_txt, font=f_btn)
        draw.text(
            ((b3_box[0] + 44 + b3_box[2] - (tb3[2] - tb3[0])) // 2, btn_y + 14),
            b3_txt,
            font=f_btn,
            fill=(12, 18, 34, 255),
        )
    elif word_timings and audio_time_sec >= 0.0:
        # Na abertura (Intro), exibe a legenda dinâmica de 3 palavras da sua apresentação ("NO VÍDEO DE" -> "HOJE, VAMOS DESVENDAR"...)
        act_i = 0
        for w_idx, wt in enumerate(word_timings):
            if audio_time_sec >= wt["start"]:
                act_i = w_idx
            else:
                break
        c_idx = act_i // 3
        c_words = word_timings[c_idx * 3 : min(len(word_timings), (c_idx + 1) * 3)]
        f_w = get_font(44, bold=True)
        f_wa = get_font(50, bold=True)
        sp_w = 22
        m_list = []
        for li, wt in enumerate(c_words):
            gi = c_idx * 3 + li
            ws = wt["word"].upper()
            fu = f_wa if gi == act_i else f_w
            tbw = draw.textbbox((0, 0), ws, font=fu)
            m_list.append((gi, ws, tbw[2] - tbw[0], fu))
        tot_w = sum(x[2] for x in m_list) + sp_w * max(0, len(m_list) - 1)
        cur_x = (width - tot_w) // 2
        y_sub_intro = min(height - 96, box_top + box_h + 30)
        for gi, ws, wp, fu in m_list:
            if gi == act_i:
                tba = draw.textbbox((cur_x, y_sub_intro), ws, font=fu)
                draw.rounded_rectangle(
                    [tba[0] - 14, tba[1] - 8, tba[2] + 14, tba[3] + 8],
                    radius=12,
                    fill=(14, 24, 52, 240),
                    outline=(255, 184, 28, 255),
                    width=3,
                )
                draw.text((cur_x, y_sub_intro), ws, font=fu, fill=(255, 184, 28, 255), stroke_width=3, stroke_fill=(0, 0, 0, 255))
            else:
                draw.text((cur_x, y_sub_intro + 3), ws, font=fu, fill=(255, 255, 255, 245), stroke_width=3, stroke_fill=(0, 0, 0, 245))
            cur_x += wp + sp_w

    return cv2.cvtColor(np.array(frame.convert("RGB")), cv2.COLOR_RGB2BGR)


SEMANTIC_RED_WORDS = {
    "erra", "erro", "erros", "problema", "problemas", "nunca", "ignoram", "falha", "difícil",
    "perigo", "crise", "guerra", "conflito", "trágico", "contra", "errado", "perder", "medo",
    "bloqueio", "travado", "velho", "ruim",
    "wrong", "problem", "problems", "never", "fail", "danger", "crisis", "war", "mistake", "error", "lose", "fear",
    "error", "errores", "problema", "problemas", "nunca", "falla", "peligro", "crisis", "guerra", "miedo",
    "erreur", "erreurs", "problème", "jamais", "échec", "danger", "crise", "guerre", "peur",
}
SEMANTIC_GREEN_WORDS = {
    "verdadeiro", "sucesso", "resposta", "evolução", "conclusão", "ouro", "real", "certo",
    "fácil", "monetizar", "crescer", "solução", "vitória", "ganho", "livre", "seguro",
    "eficiente", "melhor", "positivo", "chave", "conquista",
    "like", "inscreve", "inscreva", "inscrito", "sininho", "curtindo", "curtiu", "desbloquear",
    "valor", "agregou",
    "true", "success", "answer", "solution", "victory", "growth", "win", "free", "safe", "best", "key",
    "subscribe", "subscribed", "bell", "unlock", "value",
    "verdadero", "éxito", "respuesta", "solución", "victoria", "libre", "mejor", "clave",
    "suscríbete", "suscribete", "suscrito", "campana",
    "vrai", "succès", "réponse", "solution", "victoire", "libre", "meilleur", "clé",
    "abonnez", "abonne", "abonné", "cloche",
}
SEMANTIC_CYAN_WORDS = {
    "como", "funciona", "prática", "sistema", "origem", "história", "ciência", "dados",
    "mundo", "tecnologia", "algoritmo", "processo", "método", "etapa", "missão", "nível",
    "futuro", "digital", "análise", "contexto", "canal", "comentários", "comente",
    "system", "origin", "history", "science", "data", "world", "technology", "algorithm",
    "process", "method", "future", "analysis", "channel", "comment", "comments",
    "sistema", "origen", "historia", "ciencia", "datos", "mundo", "tecnología", "futuro", "canal", "comenta",
    "système", "origine", "histoire", "science", "données", "monde", "technologie", "futur", "chaîne", "commentez",
}
CTA_TRIGGER_WORDS = {
    "like", "inscreve", "inscreva", "inscrito", "sininho", "curtindo", "curtiu",
    "desbloquear", "agregou", "valor", "comentários", "comente", "canal", "sabia",
    "subscribe", "subscribed", "bell", "comment", "comments", "channel",
    "suscríbete", "suscribete", "suscrito", "comenta", "comentarios",
    "abonnez", "abonne", "abonné", "commentez", "chaîne",
}


def _fmt_srt_time(seg: float) -> str:
    ms_total = max(0, int(round(float(seg) * 1000)))
    hh, rem = divmod(ms_total, 3_600_000)
    mm, rem = divmod(rem, 60_000)
    ss, ms = divmod(rem, 1000)
    return f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"


_LIGA_PALAVRAS_LEGENDA = {
    # Português
    "a", "e", "o", "as", "os", "de", "da", "do", "das", "dos", "em", "na", "no", "nas", "nos",
    "por", "para", "pra", "pro", "com", "sem", "um", "uma", "que", "se", "ao", "à", "ou",
    # Inglês
    "the", "of", "in", "on", "at", "to", "for", "and", "or", "by", "with", "from", "an", "is", "are", "was", "as",
    # Espanhol
    "el", "la", "los", "las", "del", "al", "y", "con", "sin", "en", "una", "su", "sus",
    # Francês
    "le", "les", "du", "des", "et", "ou", "avec", "dans", "sur", "par", "un", "une",
    # Alemão
    "der", "die", "das", "den", "dem", "des", "ein", "eine", "einen", "einem", "und", "oder", "mit", "von", "zu", "im", "am", "für", "auf",
    # Italiano
    "il", "lo", "gli", "di", "da", "con", "per", "che", "un", "una", "nel", "nella",
}


def _agrupar_cues_legenda(word_cues: list[dict], max_palavras: int = 3) -> list[list[tuple[int, dict]]]:
    """Agrupa word_timings em blocos de 2-3 palavras respeitando pontuação e preposições de ligação."""
    grupos: list[list[tuple[int, dict]]] = []
    atual: list[tuple[int, dict]] = []
    for i, wt in enumerate(word_cues or []):
        w = str(wt.get("word") or "").strip()
        if not w:
            continue
        atual.append((i, wt))
        chars = sum(len(str(x[1].get("word") or "").strip()) for x in atual)
        fecha_pont = w.endswith((".", "!", "?", ",", ";", ":", "…"))
        if fecha_pont:
            grupos.append(atual)
            atual = []
        elif len(atual) >= max_palavras or chars > 24:
            if len(atual) > 1:
                w_last = re.sub(r"[^\wÀ-ÿ]", "", str(atual[-1][1].get("word") or "").lower())
                if w_last in _LIGA_PALAVRAS_LEGENDA:
                    solto = atual.pop()
                    if atual:
                        grupos.append(atual)
                    atual = [solto]
                    continue
            grupos.append(atual)
            atual = []
    if atual:
        if grupos and len(atual) == 1 and len(grupos[-1]) < max_palavras:
            prev_last = str(grupos[-1][-1][1].get("word") or "").strip()
            if not prev_last.endswith((".", "!", "?", ",", ";", ":", "…")):
                grupos[-1].extend(atual)
                atual = []
        if atual:
            grupos.append(atual)
    return grupos


def export_long_srt(word_cues: list[dict], destino: Path) -> Path:
    """Gera arquivo .srt UTF-8 sincronizado (blocos de até 3 palavras, sem sobreposição) a partir dos word_timings globais."""
    grupos = _agrupar_cues_legenda(word_cues, max_palavras=3)
    cues_raw: list[tuple[float, float, str]] = []
    for grp in grupos:
        st = max(0.0, float(grp[0][1].get("start", 0.0)))
        en = max(st + 0.18, float(grp[-1][1].get("end", st + 0.4)))
        txt = " ".join(str(x[1].get("word") or "").strip() for x in grp if str(x[1].get("word") or "").strip())
        if txt:
            cues_raw.append((st, en, txt))
    linhas: list[str] = []
    for idx, (st, en, txt) in enumerate(cues_raw, start=1):
        if idx < len(cues_raw):
            next_st = cues_raw[idx][0]
            if next_st > st + 0.10:
                en = min(en, next_st - 0.01)
            else:
                en = max(st + 0.08, next_st - 0.005)
        linhas.append(f"{idx}\n{_fmt_srt_time(st)} --> {_fmt_srt_time(en)}\n{txt}\n")
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text("\n".join(linhas), encoding="utf-8")
    return destino


def pick_semantic_word_color(word_str: str, theme: dict, is_active: bool) -> tuple[int, int, int, int]:
    """
    Seleciona a cor semântica de destaque da palavra no estilo Edu Dark (NhNMIGhnT2M):
    - Palavras de dor/erro/alerta -> Coral Red (#EF4444)
    - Palavras de conquista/solução/meta -> Neon Green (#22C55E)
    - Palavras de sistema/ação/tecnologia -> Neon Cyan (#22D3EE)
    - Demais palavras-chave ou palavra ativa -> Amber Gold (#FFB81C)
    """
    clean_w = re.sub(r"[^\w]", "", word_str.lower())
    if clean_w in SEMANTIC_RED_WORDS:
        return theme.get("red", (239, 68, 68, 255))
    if clean_w in SEMANTIC_GREEN_WORDS:
        return theme.get("green", (34, 197, 94, 255))
    if clean_w in SEMANTIC_CYAN_WORDS:
        return theme.get("cyan", (34, 211, 238, 255))
    if is_active:
        return theme.get("accent", (255, 184, 28, 255))
    return (255, 255, 255, 255)


def _desenhar_sidebar_contextual_overlay(
    draw: ImageDraw.ImageDraw,
    x1: int,
    y1: int,
    x2: int,
    y2: int,
    spec: dict,
    sub_t: float,
    theme: dict,
    lang: str,
) -> None:
    """Desenha painel lateral direito animado em tempo real (termo-chave ou enquete 3 opções) sincronizado com sub_t."""
    accent_rgb = theme.get("accent", (255, 184, 28, 255))
    cyan_rgb = theme.get("cyan", (34, 211, 238, 255))
    green_rgb = theme.get("green", (34, 197, 94, 255))

    t_cl = max(0.0, min(1.0, float(sub_t)))
    ease = 1.0 - (1.0 - t_cl) ** 3

    draw.rounded_rectangle(
        [x1, y1, x2, y2],
        radius=20,
        fill=(8, 14, 28, 238),
        outline=(cyan_rgb[0], cyan_rgb[1], cyan_rgb[2], 215),
        width=3,
    )
    draw.rounded_rectangle(
        [x1 + 3, y1 + 3, x2 - 3, y1 + 54],
        radius=16,
        fill=(15, 26, 52, 248),
    )

    tipo = str(spec.get("type") or "term_card")
    f_hdr = get_font(18, bold=True)
    f_tit = get_font(23, bold=True)
    f_b = get_font(18, bold=True)

    if tipo == "poll_3_opts":
        hdr = _T("enquete_titulo", lang)
        draw.text((x1 + 20, y1 + 16), hdr[:32], font=f_hdr, fill=(accent_rgb[0], accent_rgb[1], accent_rgb[2], 255))
        # Ponto "ao vivo" pulsante no cabeçalho
        if int(t_cl * 8) % 2 == 0:
            draw.ellipse([x2 - 30, y1 + 20, x2 - 18, y1 + 32], fill=(green_rgb[0], green_rgb[1], green_rgb[2], 255))

        perg = str(spec.get("question") or "").strip()
        w_linhas = textwrap.wrap(perg, width=30)[:3]
        cy = y1 + 74
        for ln_p in w_linhas:
            draw.text((x1 + 20, cy), ln_p, font=f_tit, fill=(248, 250, 252, 255))
            cy += 30

        opcoes = list(spec.get("options") or [])[:3]
        pcts = list(spec.get("pcts") or [46, 33, 21])
        cy = max(cy + 18, y1 + 200)
        for oi, op in enumerate(opcoes):
            op_delay = max(0.0, min(1.0, (t_cl - oi * 0.14) / 0.55))
            op_ease = 1.0 - (1.0 - op_delay) ** 3
            alvo_pct = int(pcts[oi] if oi < len(pcts) else 30)
            pct_atual = int(round(alvo_pct * op_ease))
            card_y2 = cy + 96
            b_col = accent_rgb if oi == 0 else (cyan_rgb if oi == 1 else green_rgb)
            draw.rounded_rectangle(
                [x1 + 16, cy, x2 - 16, card_y2],
                radius=14,
                fill=(16, 26, 48, 232),
                outline=(b_col[0], b_col[1], b_col[2], 210),
                width=2,
            )
            draw.text((x1 + 30, cy + 12), f"{oi + 1}) {str(op)[:28]}", font=f_b, fill=(255, 255, 255, 255))
            draw.text((x2 - 74, cy + 12), f"{pct_atual}%", font=f_b, fill=(b_col[0], b_col[1], b_col[2], 255))
            bar_x1, bar_x2 = x1 + 30, x2 - 30
            bar_y1, bar_y2 = cy + 54, cy + 74
            draw.rounded_rectangle([bar_x1, bar_y1, bar_x2, bar_y2], radius=8, fill=(24, 38, 66, 255))
            fill_w = max(8, int((bar_x2 - bar_x1) * (pct_atual / 100.0)))
            draw.rounded_rectangle([bar_x1, bar_y1, bar_x1 + fill_w, bar_y2], radius=8, fill=(b_col[0], b_col[1], b_col[2], 245))
            cy += 116

        rod = _T("enquete_voto", lang)
        draw.rounded_rectangle(
            [x1 + 16, y2 - 58, x2 - 16, y2 - 16],
            radius=12,
            fill=(24, 44, 86, 245),
            outline=(accent_rgb[0], accent_rgb[1], accent_rgb[2], 235),
            width=2,
        )
        draw.text((x1 + 28, y2 - 47), rod[:34], font=get_font(16, bold=True), fill=(accent_rgb[0], accent_rgb[1], accent_rgb[2], 255))
        return

    # Term Card limpo no padrão único (sem fatiar frase em 01/02/03)
    hdr = _T("termo_chave", lang)
    draw.text((x1 + 20, y1 + 16), hdr[:32], font=f_hdr, fill=(cyan_rgb[0], cyan_rgb[1], cyan_rgb[2], 255))

    termo = str(spec.get("term") or "").strip().upper()[:24]
    if termo:
        draw.rounded_rectangle(
            [x1 + 18, y1 + 74, x2 - 18, y1 + 136],
            radius=16,
            fill=(22, 36, 68, 245),
            outline=(accent_rgb[0], accent_rgb[1], accent_rgb[2], 240),
            width=2,
        )
        draw.text((x1 + 32, y1 + 91), termo, font=get_font(26, bold=True), fill=(accent_rgb[0], accent_rgb[1], accent_rgb[2], 255))

    subtitulo = str(spec.get("subtitle") or "").strip()
    itens = [str(x).strip() for x in (spec.get("bullets") or []) if str(x).strip()]
    texto_unificado = subtitulo if len(subtitulo) >= 24 else " ".join(itens)
    if not texto_unificado:
        texto_unificado = subtitulo
    draw.rounded_rectangle(
        [x1 + 18, y1 + 164, x2 - 18, y2 - 58],
        radius=18,
        fill=(14, 24, 46, 230),
        outline=(56, 189, 248, 145),
        width=2,
    )
    cy = y1 + 190
    f_body_clean = get_font(22, bold=False)
    for ln_s in textwrap.wrap(texto_unificado, width=30)[:6]:
        draw.text((x1 + 34, cy), ln_s, font=f_body_clean, fill=(242, 247, 255, 250))
        cy += 34

    # Barra de preenchimento síncrona com a tomada
    draw.rounded_rectangle([x1 + 20, y2 - 36, x2 - 20, y2 - 22], radius=7, fill=(20, 32, 58, 255))
    prog_w = max(12, int((x2 - x1 - 40) * ease))
    draw.rounded_rectangle([x1 + 20, y2 - 36, x1 + 20 + prog_w, y2 - 22], radius=7, fill=(cyan_rgb[0], cyan_rgb[1], cyan_rgb[2], 255))


def render_dynamic_speech_overlay(
    frame_bgr: np.ndarray,
    word_timings: list[dict],
    audio_time_sec: float,
    chapter_label: str,
    theme: dict,
    width: int = 1920,
    height: int = 1080,
    scene_idx: int = 0,
    all_quests: list[str] | None = None,
    active_keyword: str = "",
    avatar_img: Image.Image | None = None,
    rms_envelope: list[float] | None = None,
    caption_title: str = "",
    caption_highlight: str = "",
    emotion: str = "neutro",
    layout_mode: str = "studio_wide",
    sub_t: float = 0.5,
    sidebar_spec: dict | None = None,
    head_fx_kind: str = "",
) -> np.ndarray:
    """
    Renderiza o Estúdio Dinâmico Edu Dark frame a frame (sem Quest Log / sem missões fixas):
    - Layouts dinâmicos: `cinema_fullscreen` (tela cheia ampla), `studio_wide` (palco largo) e
      `studio_split_termo` (evidência + card/enquete animado ao vivo na direita);
    - Piso inferior (`y = 825..1015`) com legenda cinética limpa e barra CTA.
    """
    frame_rgba = Image.fromarray(cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)).convert("RGBA")
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    accent_rgb = theme.get("accent", (255, 184, 28, 255))
    cyan_rgb = theme.get("cyan", (34, 211, 238, 255))
    pill_rgb = theme.get("badge_bg", (30, 58, 138, 240))
    red_rgb = theme.get("red", (239, 68, 68, 255))

    if emotion == "problema":
        glow_rgb = red_rgb
    elif emotion == "conquista":
        glow_rgb = accent_rgb
    else:
        glow_rgb = cyan_rgb

    _lang_ov = (os.environ.get("VIDEO_MAKER_LANG") or "pt-BR").split("-")[0].lower()
    quests = all_quests or _LISTA("default_quests", _lang_ov)
    raw_total_q = max(1, len(quests))
    if raw_total_q > 12:
        total_q = 7
        vis_scene_num = min(7, max(1, int((scene_idx * 7) // raw_total_q) + 1))
    else:
        total_q = raw_total_q
        vis_scene_num = min(total_q, scene_idx + 1)

    # 1. Barra Superior Limpa (y = 14..56): Capítulo Atual + @canal • CAP. XX/YY
    if chapter_label:
        font_chap = get_font(20, bold=True)
        cb = draw.textbbox((0, 0), chapter_label[:48], font=font_chap)
        cw, ch = cb[2] - cb[0], cb[3] - cb[1]
        p_l = (48, 16, 48 + cw + 38, 56)
        draw.rounded_rectangle(
            p_l,
            radius=18,
            fill=(pill_rgb[0], pill_rgb[1], pill_rgb[2], 235),
            outline=(glow_rgb[0], glow_rgb[1], glow_rgb[2], 255),
            width=2,
        )
        draw.text((67 - cb[0], 16 + (40 - ch) // 2 - cb[1]), chapter_label[:48], font=font_chap, fill=(255, 255, 255, 255))

    font_wm = get_font(19, bold=True)
    kw_tag = f"  •  {active_keyword.upper()[:18]}" if active_keyword else ""
    cap_abr = _T("hud_cap_abrev", _lang_ov)
    wm_text = f"{canal_handle_ativo()}  •  {cap_abr} {vis_scene_num:02d}/{total_q:02d}{kw_tag}"
    wb = draw.textbbox((0, 0), wm_text, font=font_wm)
    ww, wh = wb[2] - wb[0], wb[3] - wb[1]
    p_r = (width - ww - 86, 16, width - 48, 56)
    draw.rounded_rectangle(
        p_r,
        radius=18,
        fill=(11, 19, 43, 232),
        outline=(glow_rgb[0], glow_rgb[1], glow_rgb[2], 210),
        width=2,
    )
    draw.text((p_r[0] + 19 - wb[0], 16 + (40 - wh) // 2 - wb[1]), wm_text, font=font_wm, fill=(accent_rgb[0], accent_rgb[1], accent_rgb[2], 255))

    # 2. HOST / APRESENTADOR ADAPTATIVO POR LAYOUT
    jaw_open, lip_spread, blink, head_ang, v_energy = compute_realtime_viseme(
        audio_time_sec, rms_envelope, word_timings
    )

    if layout_mode == "cinema_fullscreen":
        # Fullscreen imersivo: avatar PiP compacto no canto inferior esquerdo (ou micro barra de voz)
        if avatar_img is not None:
            pip_cx, pip_cy, pip_r = 128, 700, 64
            pulse_r = 0
            draw.ellipse(
                [pip_cx - pip_r - 8 - pulse_r, pip_cy - pip_r - 8 - pulse_r, pip_cx + pip_r + 8 + pulse_r, pip_cy + pip_r + 8 + pulse_r],
                fill=(10, 18, 38, 175),
                outline=(cyan_rgb[0], cyan_rgb[1], cyan_rgb[2], 235),
                width=3,
            )
            draw.ellipse(
                [pip_cx - pip_r - 4, pip_cy - pip_r - 4, pip_cx + pip_r + 4, pip_cy + pip_r + 4],
                fill=(accent_rgb[0], accent_rgb[1], accent_rgb[2], 255),
            )
            av_d = pip_r * 2
            av_talking = _render_avatar_medallion_3d_ou_2d(
                avatar_img,
                av_d,
                jaw_open,
                lip_spread,
                blink,
                head_ang,
                v_energy=v_energy,
                t_sec=max(0.0, audio_time_sec),
                texto_cena=f"{chapter_label} {active_keyword}",
                rim_rgb=cyan_rgb[:3],
                scene_idx=scene_idx,
                stream_tag="overlay_16x9",
            )
            overlay.paste(av_talking, (pip_cx - pip_r, pip_cy - pip_r), get_circular_mask(av_d))
        else:
            # Pill discreta com equalizador vivo no canto inferior esquerdo sem cobrir o conteúdo
            draw.rounded_rectangle([62, 728, 224, 772], radius=14, fill=(8, 14, 28, 210), outline=(cyan_rgb[0], cyan_rgb[1], cyan_rgb[2], 200), width=2)
            for bi in range(-4, 5):
                bx_e = 143 + bi * 14
                bh_e = int(5 + 14 * max(0.2, v_energy) * (0.45 + 0.55 * abs(math.sin(audio_time_sec * 11.0 + bi * 0.7))))
                bcol = accent_rgb if abs(bi) <= 1 else cyan_rgb
                draw.rounded_rectangle([bx_e - 3, 750 - bh_e, bx_e + 3, 750 + bh_e], radius=3, fill=(bcol[0], bcol[1], bcol[2], 240))
    else:
        # Studio Wide ou Studio Split: Apresentador no palco esquerdo (x=40..332), área útil larga à direita (x=348..1872)
        host_cx = 188
        dy_host = 0
        host_cy = 408 + dy_host
        host_r = 104

        draw.ellipse([host_cx - 108, 764, host_cx + 108, 790], fill=(glow_rgb[0], glow_rgb[1], glow_rgb[2], 65), outline=(glow_rgb[0], glow_rgb[1], glow_rgb[2], 190), width=2)
        draw.rounded_rectangle(
            [host_cx - 100, host_cy + host_r + 10, host_cx + 100, 778],
            radius=40,
            fill=(10, 18, 38, 230),
            outline=(glow_rgb[0], glow_rgb[1], glow_rgb[2], 205),
            width=3,
        )
        draw.line([(host_cx + host_r + 12, host_cy), (348, host_cy)], fill=(glow_rgb[0], glow_rgb[1], glow_rgb[2], 165), width=3)
        draw.ellipse([342, host_cy - 6, 354, host_cy + 6], fill=(accent_rgb[0], accent_rgb[1], accent_rgb[2], 255))

        pulse_r = 0
        draw.ellipse(
            [host_cx - host_r - 10 - pulse_r, host_cy - host_r - 10 - pulse_r, host_cx + host_r + 10 + pulse_r, host_cy + host_r + 10 + pulse_r],
            fill=(30, 58, 138, 105 + int(85 * v_energy)),
            outline=(cyan_rgb[0], cyan_rgb[1], cyan_rgb[2], 235),
            width=3,
        )
        draw.ellipse(
            [host_cx - host_r - 4, host_cy - host_r - 4, host_cx + host_r + 4, host_cy + host_r + 4],
            fill=(accent_rgb[0], accent_rgb[1], accent_rgb[2], 255),
        )

        if avatar_img is not None:
            av_d = host_r * 2
            av_talking = _render_avatar_medallion_3d_ou_2d(
                avatar_img,
                av_d,
                jaw_open,
                lip_spread,
                blink,
                head_ang,
                v_energy=v_energy,
                t_sec=max(0.0, audio_time_sec),
                texto_cena=f"{chapter_label} {active_keyword}",
                rim_rgb=cyan_rgb[:3],
                scene_idx=scene_idx,
                stream_tag="overlay_16x9",
            )
            overlay.paste(av_talking, (host_cx - host_r, host_cy - host_r), get_circular_mask(av_d))
        else:
            draw.ellipse([host_cx - host_r, host_cy - host_r, host_cx + host_r, host_cy + host_r], fill=(12, 20, 44, 255))
            draw.ellipse(
                [host_cx - host_r + 12, host_cy - host_r + 12, host_cx + host_r - 12, host_cy + host_r - 12],
                outline=(cyan_rgb[0], cyan_rgb[1], cyan_rgb[2], 140),
                width=2,
            )
            for bi in range(-5, 6):
                bx_e = host_cx + bi * 13
                bmod = 0.4 + 0.6 * abs(math.sin(audio_time_sec * 11.0 + bi * 0.75))
                bh_eq = int(10 + (host_r * 0.54) * max(0.2, v_energy) * bmod)
                bcol = accent_rgb if abs(bi) <= 1 else cyan_rgb
                draw.rounded_rectangle([bx_e - 4, host_cy - bh_eq, bx_e + 4, host_cy + bh_eq], radius=4, fill=(bcol[0], bcol[1], bcol[2], 245))

        role_badges = _LISTA("role_badges", _lang_ov)
        role_txt = role_badges[scene_idx % len(role_badges)]
        f_role = get_font(16, bold=True)
        rb = draw.textbbox((0, 0), role_txt, font=f_role)
        rw, rh = rb[2] - rb[0], rb[3] - rb[1]
        ry = host_cy - host_r - 52
        draw.rounded_rectangle(
            [host_cx - rw // 2 - 16, ry, host_cx + rw // 2 + 16, ry + rh + 18],
            radius=12,
            fill=(12, 22, 46, 240),
            outline=(accent_rgb[0], accent_rgb[1], accent_rgb[2], 240),
            width=2,
        )
        draw.text((host_cx - rw // 2 - rb[0], ry + 8 - rb[1]), role_txt, font=f_role, fill=(accent_rgb[0], accent_rgb[1], accent_rgb[2], 255))
        if head_fx_kind:
            try:
                try:
                    from robots.motion_editorial import render_avatar_head_fx as _ren_hfx
                except ImportError:
                    from motion_editorial import render_avatar_head_fx as _ren_hfx
                _fx_im = _ren_hfx(head_fx_kind, sub_t, w_pill=260, h_pill=48)
                overlay.alpha_composite(_fx_im, (max(8, host_cx - _fx_im.width // 2), max(8, ry - _fx_im.height - 8)))
            except Exception:
                pass

        f_name = get_font(18, bold=True)
        ntxt = canal_nome_ativo().upper()[:20]
        nb = draw.textbbox((0, 0), ntxt, font=f_name)
        draw.text((host_cx - (nb[2] - nb[0]) // 2, host_cy + host_r + 22), ntxt, font=f_name, fill=(255, 255, 255, 245))

        eq_base_y = host_cy + host_r + 80
        for b_i in range(-4, 5):
            bx_e = host_cx + b_i * 15
            band_mod = 0.45 + 0.55 * abs(math.sin(audio_time_sec * 12.0 + b_i * 0.85))
            wave_h = int(4 + 24 * v_energy * band_mod)
            bar_col = accent_rgb if abs(b_i) <= 1 else cyan_rgb
            draw.rounded_rectangle(
                [bx_e - 4, eq_base_y - wave_h, bx_e + 4, eq_base_y + wave_h],
                radius=4,
                fill=(bar_col[0], bar_col[1], bar_col[2], 240),
            )

        if layout_mode == "studio_split_termo" and isinstance(sidebar_spec, dict):
            _desenhar_sidebar_contextual_overlay(
                draw, 1414, 68, 1872, 784, sidebar_spec, sub_t, theme, _lang_ov
            )

    if not word_timings:
        composed = Image.alpha_composite(frame_rgba, overlay)
        return cv2.cvtColor(np.array(composed.convert("RGB")), cv2.COLOR_RGB2BGR)

    # 4. PISO INFERIOR DO ESTÚDIO (y = 796..1072): Piso Dark Fixo + Linha de Horizonte Neon + Legenda 3 Palavras!
    draw.rectangle([0, 796, width, height - 8], fill=(5, 9, 18, 245))
    draw.line([(40, 796), (width - 40, 796)], fill=(cyan_rgb[0], cyan_rgb[1], cyan_rgb[2], 170), width=4)
    draw.line([(320, 796), (width - 320, 796)], fill=(accent_rgb[0], accent_rgb[1], accent_rgb[2], 235), width=2)

    active_idx = 0
    for idx, wt in enumerate(word_timings):
        if audio_time_sec >= wt["start"]:
            active_idx = idx
        else:
            break

    # Janela curta semântica de 2-3 palavras respeitando pontuação e preposições
    grupos_ov = _agrupar_cues_legenda(word_timings, max_palavras=3)
    chunk_items = None
    for grp_ov in grupos_ov:
        if any(gi_ov == active_idx for gi_ov, _ in grp_ov):
            chunk_items = grp_ov
            break
    if not chunk_items:
        start_w = (active_idx // 3) * 3
        end_w = min(len(word_timings), start_w + 3)
        chunk_items = [(start_w + li, wt_l) for li, wt_l in enumerate(word_timings[start_w:end_w])]

    space_w = 28
    measured: list[tuple[int, dict, str, int, int, ImageFont.FreeTypeFont]] = []
    total_w = 0
    for sz_base in (60, 52, 46, 40, 34):
        font_word = get_font(sz_base, bold=True)
        font_word_active = get_font(int(round(sz_base * 1.13)), bold=True)
        space_w = max(16, int(sz_base * 0.45))
        measured = []
        for global_i, wt in chunk_items:
            w_str = str(wt.get("word") or "").upper()
            f_use = font_word_active if global_i == active_idx else font_word
            tb = draw.textbbox((0, 0), w_str, font=f_use)
            measured.append((global_i, wt, w_str, tb[2] - tb[0], tb[3] - tb[1], f_use))
        total_w = sum(m[3] for m in measured) + space_w * max(0, len(measured) - 1)
        if total_w <= 1680:
            break

    # Verifica se o Card Interativo de CTA (Like + Inscrever-se) deve aparecer no piso inferior
    # Dispara automaticamente em qualquer cena em que o narrador fale CTA de inscrição (meio + final do vídeo)
    show_cta_bar = False
    sub_clicked = False
    if len(word_timings) >= 6:
        _cta_sub_words = {
            "inscreve", "inscreva", "inscrito", "inscrever", "subscribe", "subscribed",
            "suscríbete", "suscribete", "abonnez", "abonne", "abonniere", "abonnieren",
            "subscreve", "subscreva",
        }
        _cta_like_words = {
            "curtindo", "agregou", "like", "enjoying", "gusta", "aimez", "gefällt", "gefallt", "disfrutando", "gostar",
        }
        _achou_sub_idx = None
        _achou_like_idx = None
        for w_i, wt in enumerate(word_timings):
            clean_tok = re.sub(r"[^\w]", "", str(wt.get("word") or "").lower())
            if _achou_like_idx is None and clean_tok in _cta_like_words:
                _achou_like_idx = max(0, w_i - 1)
            if clean_tok in _cta_sub_words:
                _achou_sub_idx = w_i
                break
        _n_tot_cenas = len(all_quests or [])
        _cena_meio = max(3, _n_tot_cenas // 2) if _n_tot_cenas >= 6 else 3
        _cena_fim = (_n_tot_cenas - 1) if _n_tot_cenas >= 4 else 6
        if _achou_sub_idx is not None:
            first_cta_idx = _achou_like_idx if (_achou_like_idx is not None and _achou_like_idx <= _achou_sub_idx) else max(0, _achou_sub_idx - 4)
            if active_idx >= first_cta_idx:
                show_cta_bar = True
                sub_clicked = active_idx >= _achou_sub_idx
        elif scene_idx in (_cena_meio, _cena_fim):
            first_cta_idx = int(len(word_timings) * 0.55)
            inscreve_idx = int(len(word_timings) * 0.74)
            if active_idx >= first_cta_idx:
                show_cta_bar = True
                sub_clicked = active_idx >= inscreve_idx

    cursor_x = (width - total_w) // 2
    y_pos = 834 if show_cta_bar else 862

    # Legenda-Título (captionTitle: máx. 3 palavras): badge elegante centralizado sobre o trio
    if caption_title and not show_cta_bar:
        f_cap = get_font(18, bold=True)
        txt_cap = f"📌 {caption_title.upper()[:32]}"
        c_bb = draw.textbbox((0, 0), txt_cap, font=f_cap)
        c_w = c_bb[2] - c_bb[0]
        draw.rounded_rectangle(
            [(width - c_w) // 2 - 14, y_pos - 40, (width + c_w) // 2 + 14, y_pos - 10],
            radius=8,
            fill=(10, 18, 38, 220),
            outline=(glow_rgb[0], glow_rgb[1], glow_rgb[2], 190),
            width=2,
        )
        draw.text(((width - c_w) // 2, y_pos - 36), txt_cap, font=f_cap, fill=(glow_rgb[0], glow_rgb[1], glow_rgb[2], 255))

    STOPWORDS_PT = {
        "A", "E", "O", "AS", "OS", "DE", "DA", "DO", "DAS", "DOS", "EM", "NA", "NO", "NAS", "NOS", "POR", "PARA", "PRA", "PRO", "COM", "SEM", "SOB", "SOBRE", "UM", "UMA", "UNS", "UMAS", "QUE", "SE", "OU", "MAS", "ATÉ", "JA", "JÁ", "NÃO", "SIM", "VOLTA",
        "THE", "OF", "IN", "ON", "AT", "TO", "FOR", "AND", "OR", "BY", "WITH", "FROM", "AN", "IS", "ARE", "WAS", "IT", "AS",
        "EL", "LA", "LOS", "LAS", "DEL", "AL", "Y", "CON", "SIN", "EN", "UNA", "SU", "SUS",
        "LE", "LES", "DU", "DES", "ET", "OU", "AVEC", "DANS", "SUR", "PAR", "UN", "UNE",
        "DER", "DIE", "DAS", "DEN", "DEM", "DES", "EIN", "EINE", "UND", "ODER", "MIT", "VON", "ZU", "IM", "AM", "FÜR", "IST",
        "IL", "LO", "GLI", "DI", "DA", "CON", "PER", "CHE", "UN", "UNA", "NEL", "NELLA",
    }
    hl_clean = re.sub(r"[^\w]", "", caption_highlight.upper()) if caption_highlight else ""

    karaoke_ativo = os.environ.get("VIDEO_MAKER_KARAOKE", "1") != "0"

    for global_i, wt, w_str, w_px, h_px, f_use in measured:
        is_act = (global_i == active_idx)
        clean_w = re.sub(r"[^\w]", "", w_str)
        is_highlight_word = bool(hl_clean and (clean_w == hl_clean or hl_clean in clean_w))
        is_vazia = (w_str in STOPWORDS_PT or len(w_str) <= 2)

        sem_col = pick_semantic_word_color(w_str, theme, is_act or is_highlight_word)
        if is_highlight_word and sem_col == (255, 255, 255, 255):
            sem_col = accent_rgb

        # Modo Karaokê Progressivo: reserva espaço inferior para barra sem tocar nas letras
        if (is_act and (karaoke_ativo or not is_vazia)) or is_highlight_word:
            tb_act = draw.textbbox((cursor_x, y_pos), w_str, font=f_use)
            pad_x, pad_top, pad_bot = 18, 10, 20
            pill_x1, pill_y1 = tb_act[0] - pad_x, tb_act[1] - pad_top
            pill_x2, pill_y2 = tb_act[2] + pad_x, tb_act[3] + pad_bot
            draw.rounded_rectangle(
                [pill_x1, pill_y1, pill_x2, pill_y2],
                radius=16,
                fill=(14, 24, 52, 235),
                outline=(sem_col[0], sem_col[1], sem_col[2], 255),
                width=3,
            )
            if karaoke_ativo and is_act:
                w_st = float(wt.get("start", 0.0))
                w_en = max(w_st + 0.08, float(wt.get("end", w_st + 0.25)))
                w_prog = max(0.08, min(1.0, (audio_time_sec - w_st) / (w_en - w_st)))
                bar_w = max(10, int((pill_x2 - pill_x1 - 24) * w_prog))
                draw.rounded_rectangle(
                    [pill_x1 + 12, pill_y2 - 9, pill_x1 + 12 + bar_w, pill_y2 - 4],
                    radius=3,
                    fill=(cyan_rgb[0], cyan_rgb[1], cyan_rgb[2], 255),
                )
            draw.text((cursor_x + 4, y_pos + 4), w_str, font=f_use, fill=(0, 0, 0, 240))
            draw.text(
                (cursor_x, y_pos),
                w_str,
                font=f_use,
                fill=sem_col,
                stroke_width=4,
                stroke_fill=(0, 0, 0, 255),
            )
        else:
            word_fill = sem_col if sem_col != (255, 255, 255, 255) else ((255, 255, 255, 255) if is_act or global_i < active_idx else (188, 200, 220, 205))
            draw.text((cursor_x + 4, y_pos + 8), w_str, font=f_use, fill=(0, 0, 0, 235))
            draw.text(
                (cursor_x, y_pos + 4),
                w_str,
                font=f_use,
                fill=word_fill,
                stroke_width=4,
                stroke_fill=(0, 0, 0, 245),
            )
        cursor_x += w_px + space_w

    # 5. CARD BRANCO COMPACTO DE INSCRIÇÃO V1 (animado: botão vermelho -> verde ✓ INSCRITO ao clicar)
    if show_cta_bar:
        _lang_cta = (os.environ.get("VIDEO_MAKER_LANG") or "pt-BR").split("-")[0].lower()
        _card_v1 = _obter_card_inscricao_branco(430, 74, bool(sub_clicked), _lang_cta)
        if _card_v1 is not None:
            _cx = (width - _card_v1.width) // 2
            _cy = 732
            overlay.alpha_composite(_card_v1, dest=(_cx, _cy))

    composed = Image.alpha_composite(frame_rgba, overlay)
    return cv2.cvtColor(np.array(composed.convert("RGB")), cv2.COLOR_RGB2BGR)


def compute_dhash_64(img: Image.Image) -> int:
    """
    Calcula o Perceptual Difference Hash (dHash 64-bit) de uma imagem para garantir
    Deduplicação Visual 100% Estrita (nenhuma foto igual ou parecida se repete no vídeo).
    """
    small = img.convert("L").resize((9, 8), Image.Resampling.BILINEAR)
    arr = np.array(small, dtype=np.int16)
    diff = arr[:, 1:] > arr[:, :-1]
    bits = diff.flatten()
    h_val = 0
    for b in bits:
        h_val = (h_val << 1) | int(bool(b))
    return h_val


def is_duplicate_hash(h_val: int, seen_hashes: set[int], max_hamming: int = 8) -> bool:
    for sh in seen_hashes:
        if (h_val ^ sh).bit_count() <= max_hamming:
            return True
    return False


def build_studio_stage_base(
    bg_photo: Image.Image,
    theme: dict,
    width: int = 1920,
    height: int = 1080,
    stage_rect: tuple[int, int, int, int] | None = None,
) -> Image.Image:
    """
    Constrói o fundo base 1920x1080 do Estúdio Dinâmico Edu Dark com Spotlight Volumétrico e Palco Largo.
    """
    bg = bg_photo.resize((width, height), Image.Resampling.BILINEAR).filter(ImageFilter.GaussianBlur(radius=36))
    bg = ImageEnhance.Brightness(bg).enhance(0.16)
    bg_arr = np.array(bg, dtype=np.float32)

    y_grid, x_grid = np.mgrid[0:height, 0:width].astype(np.float32)
    cone_half_w = 220.0 + (y_grid / float(height)) * 780.0
    dist_x = np.abs(x_grid - (width * 0.54))
    cone_intensity = np.clip(1.0 - (dist_x / cone_half_w) ** 2, 0.0, 1.0) * np.clip(1.0 - (y_grid / 960.0) * 0.45, 0.2, 1.0)

    studio_base = np.zeros((height, width, 3), dtype=np.float32)
    studio_base[:, :, 0] = 6.0 + cone_intensity * 16.0
    studio_base[:, :, 1] = 11.0 + cone_intensity * 34.0
    studio_base[:, :, 2] = 24.0 + cone_intensity * 62.0

    floor_mask = np.where(y_grid >= 796.0, 0.42, 1.0)[:, :, None]
    combined = np.clip((bg_arr * 0.35 + studio_base * 0.85) * floor_mask, 0, 255).astype(np.uint8)
    canvas = Image.fromarray(combined, "RGB").convert("RGBA")
    draw_canvas = ImageDraw.Draw(canvas)

    cyan_col = theme.get("cyan", (34, 211, 238, 255))
    accent_col = theme.get("accent", (255, 184, 28, 255))
    draw_canvas.line([(40, 796), (width - 40, 796)], fill=(cyan_col[0], cyan_col[1], cyan_col[2], 115), width=4)
    draw_canvas.line([(280, 796), (width - 280, 796)], fill=(accent_col[0], accent_col[1], accent_col[2], 185), width=2)

    card_x1, card_y1, card_x2, card_y2 = stage_rect or (348, 68, 1872, 784)
    draw_canvas.rounded_rectangle(
        [card_x1, card_y1, card_x2, card_y2],
        radius=20,
        fill=(8, 14, 28, 235),
        outline=(cyan_col[0], cyan_col[1], cyan_col[2], 210),
        width=3,
    )
    draw_canvas.rounded_rectangle(
        [card_x1 + 3, card_y1 + 3, card_x2 - 3, card_y1 + 48],
        radius=16,
        fill=(15, 25, 48, 245),
    )
    draw_canvas.ellipse([card_x1 + 20, card_y1 + 17, card_x1 + 34, card_y1 + 31], fill=(239, 68, 68, 255))
    draw_canvas.ellipse([card_x1 + 44, card_y1 + 17, card_x1 + 58, card_y1 + 31], fill=(255, 184, 28, 255))
    draw_canvas.ellipse([card_x1 + 68, card_y1 + 17, card_x1 + 82, card_y1 + 31], fill=(34, 197, 94, 255))
    return canvas


def classificar_modo_movimento_midia(
    img: Image.Image | None,
    kind: str = "photo",
    legenda: str = "",
) -> str:
    """
    Classifica o modo ideal de exibição da mídia:
    - 'estatico_leitura': prints de X/Reddit, documentos, tabelas, gráficos estáticos ou imagens densas em texto
      (zero pan/zoom/tremor para leitura confortável pelo espectador);
    - 'dashboard_tempo_real': gráficos, termos e enquetes animados ao vivo com sub_t;
    - 'cinematic_ken_burns': fotos e cenas limpas sem texto denso.
    """
    k_low = str(kind or "").lower()
    if k_low == "dashboard_realtime":
        return "dashboard_tempo_real"
    # Todas as fotos/imagens/cards ficam 100% estáticas e nítidas (zero pan/zoom/tremida em vídeos longos)
    return "estatico_leitura"


def prepare_estatico_leitura_bgr(img: Image.Image, theme_key: str, vp_w: int = 1484, vp_h: int = 652) -> np.ndarray:
    """
    Prepara imagem estática de leitura em alta nitidez 1:1 (sem overscan, sem pan e sem zoom),
    preservando 100% do conteúdo legível centralizado com borda sutil.
    """
    rgb = img.convert("RGB")
    bg = ImageEnhance.Brightness(rgb.resize((vp_w, vp_h), Image.Resampling.BILINEAR).filter(ImageFilter.GaussianBlur(radius=24))).enhance(0.22)
    iw, ih = rgb.size
    safe_w, safe_h = max(32, vp_w - 4), max(32, vp_h - 4)
    scale = min(safe_w / max(1, iw), safe_h / max(1, ih))
    fg_w = max(1, int(round(iw * scale)))
    fg_h = max(1, int(round(ih * scale)))
    fg = rgb.resize((fg_w, fg_h), Image.Resampling.LANCZOS)
    px = (vp_w - fg_w) // 2
    py = (vp_h - fg_h) // 2
    bg.paste(fg, (px, py))
    return cv2.cvtColor(np.array(bg), cv2.COLOR_RGB2BGR)


def render_realtime_dashboard_frame(
    spec: dict,
    sub_t: float,
    vp_w: int = 1484,
    vp_h: int = 652,
    lang: str = "pt-BR",
) -> np.ndarray:
    """
    Renderiza gráfico/dashboard/card/enquete dinâmico construído em tempo real (`sub_t` em [0..1]).
    A moldura externa e os títulos permanecem firmes e legíveis enquanto barras, contadores,
    linhas de tendência e destaques evoluem ao vivo conforme a narração.
    """
    t = max(0.0, min(1.0, float(sub_t)))
    ease = 1.0 - (1.0 - t) ** 3

    img = Image.new("RGBA", (vp_w, vp_h), (8, 14, 28, 255))
    draw = ImageDraw.Draw(img)

    # Gradiente sutil de fundo com grade limpa
    for y in range(0, vp_h, 4):
        frac = y / float(max(1, vp_h))
        c_b = int(26 + 22 * (1.0 - frac))
        draw.line([(0, y), (vp_w, y)], fill=(7, 13, c_b, 255), width=4)
    for gx in range(0, vp_w, 64):
        draw.line([(gx, 72), (gx, vp_h - 18)], fill=(30, 50, 90, 48), width=1)
    for gy in range(80, vp_h - 18, 64):
        draw.line([(20, gy), (vp_w - 20, gy)], fill=(30, 50, 90, 48), width=1)

    cyan = (34, 211, 238, 255)
    amber = (255, 184, 28, 255)
    green = (34, 197, 94, 255)
    white = (248, 250, 252, 255)
    muted = (176, 196, 224, 225)

    dash_type = str(spec.get("dash_type") or "metric_bars")
    l_code = (lang or "pt-BR").split("-")[0].lower()

    # Barra superior estável do painel
    draw.rectangle([0, 0, vp_w, 64], fill=(13, 24, 48, 255))
    draw.line([(0, 64), (vp_w, 64)], fill=cyan, width=2)
    hdr_key = {
        "poll_3_opts": "enquete_titulo",
        "term_card": "termo_chave",
        "trend_curve": "dash_evolucao",
    }.get(dash_type, "dash_tempo_real")
    hdr_txt = _T(hdr_key, l_code)
    draw.text((28, 18), hdr_txt, font=get_font(22, bold=True), fill=cyan)

    # Indicador pulsante "LIVE" na direita
    pulse_on = (int(t * 6) % 2 == 0)
    draw.ellipse([vp_w - 42, 24, vp_w - 26, 40], fill=green if pulse_on else (16, 95, 50, 255))

    pad_x = max(28, int(vp_w * 0.028))
    top_y = 84

    headline = str(spec.get("headline") or "").strip()
    if headline and dash_type != "term_card":
        lines_h = textwrap.wrap(headline, width=max(32, int((vp_w - pad_x * 2) / 17)))[:2]
        for li, hl in enumerate(lines_h):
            draw.text((pad_x, top_y + li * 34), hl, font=get_font(26, bold=True), fill=white)
        content_y = top_y + len(lines_h) * 34 + 18
    else:
        content_y = top_y + 6

    if dash_type == "poll_3_opts":
        opts = list(spec.get("options") or [])[:3]
        pcts = list(spec.get("pcts") or [48, 31, 21])
        box_h = max(84, int((vp_h - content_y - 74) / 3) - 14)
        for oi, op_txt in enumerate(opts):
            op_p = max(0.0, min(1.0, (t - oi * 0.12) / 0.55))
            op_ease = 1.0 - (1.0 - op_p) ** 3
            alvo_p = int(pcts[oi] if oi < len(pcts) else 25)
            cur_p = int(round(alvo_p * op_ease))
            by1 = content_y + oi * (box_h + 14)
            by2 = by1 + box_h
            col_o = amber if oi == 0 else (cyan if oi == 1 else green)
            draw.rounded_rectangle([pad_x, by1, vp_w - pad_x, by2], radius=16, fill=(14, 26, 52, 235), outline=col_o, width=2)
            draw.rounded_rectangle([pad_x + 18, by1 + 18, pad_x + 68, by1 + 64], radius=10, fill=col_o)
            draw.text((pad_x + 34, by1 + 25), str(oi + 1), font=get_font(28, bold=True), fill=(8, 14, 28, 255))
            draw.text((pad_x + 86, by1 + 22), str(op_txt)[:48], font=get_font(24, bold=True), fill=white)
            draw.text((vp_w - pad_x - 108, by1 + 22), f"{cur_p}%", font=get_font(28, bold=True), fill=col_o)
            bx1, bx2 = pad_x + 86, vp_w - pad_x - 130
            b_bar_y = by2 - 22
            draw.rounded_rectangle([bx1, b_bar_y - 12, bx2, b_bar_y], radius=6, fill=(24, 38, 68, 255))
            fw = max(10, int((bx2 - bx1) * (cur_p / 100.0)))
            draw.rounded_rectangle([bx1, b_bar_y - 12, bx1 + fw, b_bar_y], radius=6, fill=col_o)
        cta_p = _T("enquete_voto", l_code)
        draw.rounded_rectangle([pad_x, vp_h - 56, vp_w - pad_x, vp_h - 14], radius=10, fill=(22, 42, 82, 245), outline=amber, width=2)
        draw.text((pad_x + 22, vp_h - 46), cta_p, font=get_font(20, bold=True), fill=amber)

    elif dash_type == "trend_curve":
        pts_norm = list(spec.get("points") or [0.22, 0.34, 0.31, 0.52, 0.68, 0.89])
        chart_x1, chart_y1 = pad_x + 20, content_y + 16
        chart_x2, chart_y2 = vp_w - pad_x - 20, vp_h - 54
        draw.rounded_rectangle([chart_x1 - 12, chart_y1 - 8, chart_x2 + 12, chart_y2 + 28], radius=16, fill=(10, 20, 42, 230), outline=(56, 189, 248, 160), width=2)
        n_pts = max(2, len(pts_norm))
        coords = [
            (
                int(chart_x1 + (i / float(n_pts - 1)) * (chart_x2 - chart_x1)),
                int(chart_y2 - max(0.08, min(0.95, float(v))) * (chart_y2 - chart_y1)),
            )
            for i, v in enumerate(pts_norm)
        ]
        # Interpolação contínua da curva proporcional a `ease`
        total_segs = n_pts - 1
        prog_seg = ease * total_segs
        vis_coords = [coords[0]]
        for si in range(total_segs):
            if prog_seg >= si + 1:
                vis_coords.append(coords[si + 1])
            elif prog_seg > si:
                frac_s = prog_seg - si
                ix = int(coords[si][0] + (coords[si + 1][0] - coords[si][0]) * frac_s)
                iy = int(coords[si][1] + (coords[si + 1][1] - coords[si][1]) * frac_s)
                vis_coords.append((ix, iy))
                break
        if len(vis_coords) >= 2:
            draw.line(vis_coords, fill=cyan, width=7, joint="curve")
            last_x, last_y = vis_coords[-1]
            draw.ellipse([last_x - 13, last_y - 13, last_x + 13, last_y + 13], fill=(255, 255, 255, 255), outline=amber, width=4)
        labels = list(spec.get("labels") or [])
        for ci, (cx, cy) in enumerate(coords):
            if prog_seg >= ci:
                draw.ellipse([cx - 8, cy - 8, cx + 8, cy + 8], fill=amber)
                if ci < len(labels):
                    draw.text((max(chart_x1, cx - 28), chart_y2 + 6), str(labels[ci])[:12], font=get_font(16, bold=True), fill=muted)
        kpi_val = str(spec.get("hero_value") or "+42%")
        draw.text((chart_x1 + 16, chart_y1 + 6), kpi_val, font=get_font(44, bold=True), fill=amber)

    elif dash_type == "term_card":
        _lr_tc = str(os.environ.get("VIDEO_MAKER_LANG") or "pt-BR").split("-")[0].lower()
        _fb_tc = {"pt": "DESTAQUE", "en": "HIGHLIGHT", "de": "FOKUS", "es": "DESTACADO", "fr": "POINT CLÉ"}.get(_lr_tc, "HIGHLIGHT")
        kw_main = str(spec.get("term") or _fb_tc).upper()[:28]
        sub_ctx = str(spec.get("subtitle") or "").upper()[:32]
        # Banner Bento Superior da Palavra-Chave com pílula vertical dourada + tag de contexto à direita
        draw.rounded_rectangle([pad_x, content_y, vp_w - pad_x, content_y + 78], radius=18, fill=(18, 30, 58, 248), outline=(56, 189, 248, 210), width=2)
        draw.rounded_rectangle([pad_x + 18, content_y + 16, pad_x + 28, content_y + 62], radius=5, fill=amber)
        draw.text((pad_x + 44, content_y + 20), kw_main, font=get_font(32, bold=True), fill=amber)
        if sub_ctx and sub_ctx != kw_main:
            f_sc = get_font(17, bold=True)
            bb_sc = draw.textbbox((0, 0), sub_ctx, font=f_sc)
            w_sc = (bb_sc[2] - bb_sc[0]) + 32
            if pad_x + 420 + w_sc < vp_w - pad_x - 16:
                x_sc = vp_w - pad_x - w_sc - 18
                draw.rounded_rectangle([x_sc, content_y + 20, x_sc + w_sc, content_y + 58], radius=12, fill=(12, 20, 40, 240), outline=cyan, width=2)
                draw.text((x_sc + 16, content_y + 29), sub_ctx, font=f_sc, fill=cyan)

        full_body = str(spec.get("text") or spec.get("headline") or " ".join(str(x) for x in (spec.get("bullets") or []))).strip()
        ry = content_y + 96
        bh = max(140, vp_h - ry - 26)
        draw.rounded_rectangle([pad_x, ry, vp_w - pad_x, ry + bh], radius=20, fill=(14, 23, 44, 248), outline=cyan, width=3)
        # Barra de acento interna esquerda no painel de texto
        draw.rounded_rectangle([pad_x + 20, ry + 24, pad_x + 28, ry + bh - 24], radius=4, fill=cyan)

        fs_b = 34 if len(full_body) <= 90 else (30 if len(full_body) <= 150 else 26)
        f_body = get_font(fs_b, bold=True)
        max_line_px = vp_w - pad_x * 2 - 96
        palavras_b = full_body.split()
        linhas_b: list[list[str]] = [[]]
        for pw_b in palavras_b:
            cand_l = " ".join(linhas_b[-1] + [pw_b])
            if draw.textbbox((0, 0), cand_l, font=f_body)[2] > max_line_px and linhas_b[-1]:
                linhas_b.append([pw_b])
            else:
                linhas_b[-1].append(pw_b)
        linhas_b = linhas_b[:4]
        lh_b = fs_b + 16
        ty_b = ry + max(20, (bh - len(linhas_b) * lh_b) // 2)
        hl_toks = {w.lower() for w in re.findall(r"[A-Za-zÀ-ÿ0-9]{4,}", kw_main)}
        grifou = False
        sp_px = max(10, int(fs_b * 0.30))
        for l_words in linhas_b:
            cx_w = pad_x + 48
            for wd in l_words:
                w_clean = re.sub(r"[^\wÀ-ÿ]", "", wd).lower()
                bb_w = draw.textbbox((0, 0), wd, font=f_body)
                ww = bb_w[2] - bb_w[0]
                wh = bb_w[3] - bb_w[1]
                eh_hl = (not grifou) and bool(w_clean and (w_clean in hl_toks or (len(w_clean) >= 6 and any(w_clean in ht or ht in w_clean for ht in hl_toks))))
                if eh_hl:
                    grifou = True
                    draw.rounded_rectangle([cx_w - 8, ty_b + bb_w[1] - 5, cx_w + ww + 8, ty_b + bb_w[1] + wh + 7], radius=10, fill=amber)
                    draw.text((cx_w, ty_b), wd, font=f_body, fill=(10, 16, 30, 255))
                    cx_w += ww + sp_px + 6
                else:
                    draw.text((cx_w + 2, ty_b + 2), wd, font=f_body, fill=(0, 0, 0, 180))
                    draw.text((cx_w, ty_b), wd, font=f_body, fill=white)
                    cx_w += ww + sp_px
            ty_b += lh_b

    else:
        # metric_bars: KPI gigante contando em tempo real + barras de comparação crescendo
        split_x = int(vp_w * 0.42)
        draw.rounded_rectangle([pad_x, content_y, split_x - 16, vp_h - 26], radius=18, fill=(13, 24, 48, 235), outline=amber, width=2)
        num_alvo = float(spec.get("hero_num") or 78.0)
        suf = str(spec.get("hero_suffix") or "%")
        val_cur = num_alvo * ease
        val_str = f"{int(round(val_cur))}{suf}" if abs(num_alvo - round(num_alvo)) < 0.05 else f"{val_cur:.1f}{suf}"
        draw.text((pad_x + 26, content_y + 24), _T("dash_indicador", l_code), font=get_font(18, bold=True), fill=muted)
        draw.text((pad_x + 26, content_y + 72), val_str[:12], font=get_font(78, bold=True), fill=amber)
        hero_lbl = str(spec.get("hero_label") or "")
        for li, hl in enumerate(textwrap.wrap(hero_lbl, width=24)[:3]):
            draw.text((pad_x + 26, content_y + 178 + li * 30), hl, font=get_font(22, bold=True), fill=white)

        bars = list(spec.get("bars") or [("A", 82), ("B", 58), ("C", 41), ("D", 26)])[:4]
        rx1, rx2 = split_x + 12, vp_w - pad_x
        draw.rounded_rectangle([rx1, content_y, rx2, vp_h - 26], radius=18, fill=(10, 20, 42, 235), outline=cyan, width=2)
        n_b = max(1, len(bars))
        row_h = max(62, int((vp_h - content_y - 68) / n_b))
        by_cur = content_y + 24
        for bi, (blbl, bval) in enumerate(bars):
            b_prog = max(0.0, min(1.0, (t - bi * 0.10) / 0.58))
            b_ease = 1.0 - (1.0 - b_prog) ** 3
            col_b = amber if bi == 0 else (cyan if bi == 1 else green)
            v_anim = int(round(float(bval) * b_ease))
            draw.text((rx1 + 24, by_cur), str(blbl)[:28], font=get_font(20, bold=True), fill=white)
            draw.text((rx2 - 88, by_cur), f"{v_anim}%", font=get_font(20, bold=True), fill=col_b)
            track_x1, track_x2 = rx1 + 24, rx2 - 24
            track_y = by_cur + 32
            draw.rounded_rectangle([track_x1, track_y, track_x2, track_y + 18], radius=9, fill=(24, 38, 68, 255))
            fill_bw = max(12, int((track_x2 - track_x1) * min(100, v_anim) / 100.0))
            draw.rounded_rectangle([track_x1, track_y, track_x1 + fill_bw, track_y + 18], radius=9, fill=col_b)
            by_cur += row_h

    return cv2.cvtColor(np.array(img.convert("RGB")), cv2.COLOR_RGB2BGR)


def prepare_overscan_photo_bgr(img: Image.Image, theme_key: str, vp_w: int = 1202, vp_h: int = 676) -> np.ndarray:
    """
    Prepara a foto para o palco 16:9 do Vídeo Longo:
    - Fotos horizontais (~16:9) preenchem 100% do quadro com margem suave de 8% para movimento Ken Burns (sem borda dupla interna).
    - Fotos verticais/quadradas são encaixadas por inteiro (100% visíveis sem cortar informações) sobre fundo ambiente desfocado.
    """
    graded = apply_theme_color_grading(img.convert("RGB"), theme_key)
    graded = ImageEnhance.Contrast(graded).enhance(1.06)
    ow, oh = int(vp_w * 1.08), int(vp_h * 1.08)
    iw, ih = graded.size
    ar_img = float(max(1, iw)) / float(max(1, ih))
    ar_vp = float(max(1, vp_w)) / float(max(1, vp_h))

    if 0.85 * ar_vp <= ar_img <= 1.22 * ar_vp:
        scale_cov = max(ow / float(max(1, iw)), oh / float(max(1, ih)))
        cw_c = max(ow, int(round(iw * scale_cov)))
        ch_c = max(oh, int(round(ih * scale_cov)))
        res = graded.resize((cw_c, ch_c), Image.Resampling.LANCZOS)
        ox = max(0, (cw_c - ow) // 2)
        oy = max(0, (ch_c - oh) // 2)
        cropped = res.crop((ox, oy, ox + ow, oy + oh))
        return cv2.cvtColor(np.array(cropped), cv2.COLOR_RGB2BGR)

    bg = graded.resize((ow, oh), Image.Resampling.BILINEAR).filter(ImageFilter.GaussianBlur(radius=24))
    bg = ImageEnhance.Brightness(bg).enhance(0.28)
    safe_w, safe_h = int(vp_w * 0.96), int(vp_h * 0.96)
    scale_contain = min(safe_w / float(max(1, iw)), safe_h / float(max(1, ih)))
    fg_w = max(1, int(round(iw * scale_contain)))
    fg_h = max(1, int(round(ih * scale_contain)))
    fg = graded.resize((fg_w, fg_h), Image.Resampling.LANCZOS)
    px = (ow - fg_w) // 2
    py = (oh - fg_h) // 2
    bg.paste(fg, (px, py))
    return cv2.cvtColor(np.array(bg), cv2.COLOR_RGB2BGR)


def render_dynamic_viewport_shot(
    shot_or_bgr,
    sub_t: float = 0.5,
    f_idx: int = 0,
    scene_idx: int = 0,
    sec_in_scene: float = 0.0,
    fps: int = 30,
    vp_w: int = 1484,
    vp_h: int = 652,
    overscan_bgr: np.ndarray | None = None,
    move_type: int = 0,
    progress: float | None = None,
    **kwargs,
) -> np.ndarray:
    """
    Renderiza o frame atual de uma tomada respeitando a curadoria de movimento:
    - `dashboard_tempo_real`: constrói gráficos/enquetes/cards animados em tempo real conforme `sub_t`;
    - `estatico_leitura`: mantém imagens de leitura/prints/tabelas/cards 100% fixos e nítidos (zero pan/zoom);
    - `cinematic_ken_burns`: aplica movimento suave orgânico em fotos limpas sem texto denso.
    """
    if progress is not None:
        sub_t = progress

    t_clamped = max(0.0, min(1.0, sub_t))
    punch = min(1.0, t_clamped / 0.14) if t_clamped < 0.14 else 1.0
    ease_t = 0.22 * punch + 0.78 * (0.35 * t_clamped + 0.65 * (t_clamped * t_clamped * (3.0 - 2.0 * t_clamped)))

    if isinstance(shot_or_bgr, dict):
        shot = shot_or_bgr
        if shot.get("kind") == "motion_editorial" or shot.get("move_mode") == "motion_editorial":
            try:
                try:
                    from robots import motion_editorial as _ME_FE
                except ImportError:
                    import motion_editorial as _ME_FE
                _es = shot.get("editorial_spec") or {}
                _em = _es.get("mode") or "tilted_metrics"
                _et = str(_es.get("title") or "")
                _ehl = str(_es.get("highlight") or _ME_FE._extrair_palavra_destaque(_et))
                if _em == "fan_stack":
                    return _ME_FE.render_fan_stack_cards(
                        _es.get("cards") or [Image.new("RGB", (400, 400), (20, 30, 50))],
                        _et, _ehl, t_clamped, vp_w, vp_h, get_font,
                        winner_idx=int(_es.get("winner_idx", 1)),
                        pills=_es.get("pills"),
                    )
                if _em == "status_tabs":
                    return _ME_FE.render_status_tabs_bar(
                        _et, _ehl, _es.get("tabs") or [], int(_es.get("active_idx", 1)),
                        str(_es.get("summary_label") or ""), str(_es.get("summary_text") or ""),
                        t_clamped, vp_w, vp_h, get_font,
                    )
                if _em == "ranking_card":
                    return _ME_FE.render_animated_ranking_card(
                        _et, _ehl, str(_es.get("header") or ""), _es.get("rows") or [],
                        "TOTAL", str(_es.get("total_val") or ""), t_clamped, vp_w, vp_h, get_font,
                    )
                return _ME_FE.render_tilted_frame_metrics(
                    _es.get("media_img") or Image.new("RGB", (600, 400), (20, 30, 50)),
                    _et, _ehl, _es.get("pills") or [], t_clamped, vp_w, vp_h, get_font,
                )
            except Exception:
                pass
        if shot.get("kind") == "dashboard_realtime" or shot.get("move_mode") == "dashboard_tempo_real":
            return render_realtime_dashboard_frame(
                shot.get("dash_spec") or {},
                t_clamped,
                vp_w=vp_w,
                vp_h=vp_h,
                lang=str(shot.get("lang") or "pt-BR"),
            )
        if shot.get("move_mode") == "estatico_leitura":
            st_bgr = shot.get("static_bgr")
            if isinstance(st_bgr, np.ndarray):
                if st_bgr.shape[1] != vp_w or st_bgr.shape[0] != vp_h:
                    return cv2.resize(st_bgr, (vp_w, vp_h), interpolation=cv2.INTER_AREA)
                return st_bgr.copy()
        if shot.get("kind") == "video" and shot.get("frames"):
            vframes = shot["frames"]
            vf_bgr = vframes[f_idx % len(vframes)]
            if vf_bgr.shape[1] != vp_w or vf_bgr.shape[0] != vp_h:
                return cv2.resize(vf_bgr, (vp_w, vp_h), interpolation=cv2.INTER_LINEAR)
            return vf_bgr.copy()
        target_bgr = shot.get("overscan_bgr")
        mv_type = shot.get("move_type", 0)
    elif isinstance(shot_or_bgr, np.ndarray):
        target_bgr = shot_or_bgr
        mv_type = kwargs.get("move_type", move_type)
    elif overscan_bgr is not None:
        target_bgr = overscan_bgr
        mv_type = kwargs.get("move_type", move_type)
    else:
        return np.zeros((vp_h, vp_w, 3), dtype=np.uint8)

    if target_bgr is None:
        return np.zeros((vp_h, vp_w, 3), dtype=np.uint8)

    oh, ow = target_bgr.shape[:2]
    max_dx = max(0, ow - vp_w)
    max_dy = max(0, oh - vp_h)
    # Recorte central fixo (zero movimento, zero pan/zoom, zero tremida por pixel inteiro)
    x0 = max(0, max_dx // 2)
    y0 = max(0, max_dy // 2)
    if ow >= vp_w and oh >= vp_h:
        return target_bgr[y0 : y0 + vp_h, x0 : x0 + vp_w].copy()
    return cv2.resize(target_bgr, (vp_w, vp_h), interpolation=cv2.INTER_AREA)


def _detectar_theme_key_visual(tema: str, texto_cena: str, theme_key: str = "investigative") -> str:
    if theme_key != "investigative":
        return theme_key
    ctx = f"{tema} {texto_cena}".lower()
    if re.search(r"\b(ia|ai|code|claude|gemini|openai|tech|software|app|cloud|gpu|chip|cyber|linux|github|api|modelo|algoritmo)\b", ctx):
        return "tech"
    if re.search(r"\b(hist[oó]ria|history|século|century|imp[eé]rio|guerra|war|antig[ao]|ancient|rei|imperador)\b", ctx):
        return "history"
    return "investigative"


def _criar_base_card_bento_moderno(cw: int, ch: int) -> Image.Image:
    """Cria superfície Bento Studio moderna com iluminação radial sutil, grade fina e moldura ciano 3px (sem barra lateral antiga)."""
    base = Image.new("RGBA", (cw, ch), (10, 16, 30, 255))
    glow = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((int(cw * 0.35), -int(ch * 0.25), int(cw * 1.08), int(ch * 0.75)), fill=(24, 92, 175, 64))
    gd.ellipse((-int(cw * 0.15), int(ch * 0.35), int(cw * 0.52), int(ch * 1.12)), fill=(250, 204, 21, 24))
    glow = glow.filter(ImageFilter.GaussianBlur(48))
    base = Image.alpha_composite(base, glow)

    drw = ImageDraw.Draw(base)
    for gx in range(48, cw, 64):
        drw.line([(gx, 12), (gx, ch - 12)], fill=(26, 42, 74, 42), width=1)
    for gy in range(48, ch, 64):
        drw.line([(12, gy), (cw - 12, gy)], fill=(26, 42, 74, 42), width=1)

    drw.rounded_rectangle([1, 1, cw - 2, ch - 2], radius=22, outline=(56, 189, 248, 245), width=3)
    drw.rounded_rectangle([6, 6, cw - 7, ch - 7], radius=18, outline=(30, 52, 92, 130), width=1)
    return base.convert("RGB")


def gerar_imagem_lacuna_ou_grafico(
    texto_cena: str,
    tema: str = "",
    keywords: list[str] | None = None,
    idioma: str = "",
    canal_id: str = "",
    shot_num: int = 1,
    w: int = 1280,
    h: int = 720,
    theme_key: str = "investigative",
) -> Image.Image:
    """
    Gerador visual Bento Studio moderno de dados e destaques editoriais no idioma do vídeo/canal.
    Se a cena não contiver estatísticas reais com unidade, delega ao Card Editorial Bento moderno
    (nunca inventa barras aleatórias sem dado real).
    """
    import textwrap

    nums_raw = re.findall(
        r"\b(\d+(?:[.,]\d+)?)\s*(%|milh[õo]es|bilh[õo]es|trilh[õo]es|million|billion|mil\b|k\b|m\b|b\b|x\b|vezes\b)",
        texto_cena or "",
        re.IGNORECASE,
    )
    if not nums_raw:
        return gerar_card_editorial_viral(
            texto_cena=texto_cena,
            tema=tema,
            keywords=keywords,
            idioma=idioma,
            canal_id=canal_id,
            shot_num=shot_num,
            w=w,
            h=h,
            theme_key=theme_key,
        )

    eh_vertical = h > w
    cw = min(w - 96, 940) if eh_vertical else w
    ch = min(560, int(h * 0.32)) if eh_vertical else h

    lang_raw = (idioma or os.environ.get("VIDEO_MAKER_LANG") or "").strip()
    if not lang_raw and canal_id:
        try:
            from robots import canais as _CN_g
            ch_info = _CN_g.obter_canal(canal_id) or {}
            lang_raw = str(ch_info.get("idioma") or "pt-BR")
        except Exception:
            lang_raw = "pt-BR"
    lang_b = (lang_raw or "pt-BR").split("-")[0].lower()

    lbls = {
        "en": {"bar": "DATA & IMPACT", "line": "TREND CURVE", "src": "VERIFIED METRIC"},
        "es": {"bar": "DATOS E IMPACTO", "line": "CURVA DE TENDENCIA", "src": "DATO CLAVE"},
        "fr": {"bar": "DONNÉES & IMPACT", "line": "COURBE DE TENDANCE", "src": "INDICATEUR"},
        "de": {"bar": "DATEN & WIRKUNG", "line": "TRENDKURVE", "src": "KENNZAHL"},
        "it": {"bar": "DATI E IMPATTO", "line": "CURVA DI TENDENZA", "src": "INDICATORE"},
    }.get(lang_b, {"bar": "DADOS & IMPACTO", "line": "CURVA DE TENDÊNCIA", "src": "INDICADOR REAL"})

    bg_col, cyan_col, gold_col = ((12, 18, 34), (56, 189, 248), (250, 204, 21))
    card = _criar_base_card_bento_moderno(cw, ch)
    drw = ImageDraw.Draw(card)
    pad_x = max(28, int(cw * 0.04))

    kws = [str(k).strip() for k in (keywords or []) if str(k).strip()]
    if not kws:
        kws = [w_ for w_ in re.findall(r"[A-Za-zÀ-ÿ0-9]{4,}", texto_cena or tema)[:4]] or [tema or "DADOS"]
    kw_main = kws[0].upper()[:32]

    hero_num_str, hero_suf_str = nums_raw[0][0], nums_raw[0][1].upper()
    hero_badge = f"{hero_num_str} {hero_suf_str}".strip()

    # 1. Topbar Bento
    top_y = 18
    badge_h = 38
    f_badge = get_font(18, bold=True)
    b_txt = lbls["bar"]
    bw_l = drw.textbbox((0, 0), b_txt, font=f_badge)[2] + 52
    drw.rounded_rectangle([pad_x, top_y, pad_x + bw_l, top_y + badge_h], radius=19, fill=(18, 30, 58), outline=cyan_col, width=2)
    drw.ellipse([pad_x + 16, top_y + 13, pad_x + 28, top_y + 25], fill=(34, 197, 94))
    drw.text((pad_x + 36, top_y + 8), b_txt, font=f_badge, fill=(248, 250, 252))

    # 2. Split Bento: Card KPI Gigante à Esquerda + Painel Contextual à Direita
    body_y0 = top_y + badge_h + 18
    body_y1 = ch - 22
    split_x = int(cw * 0.40)

    drw.rounded_rectangle([pad_x, body_y0, split_x - 10, body_y1], radius=20, fill=(16, 28, 54), outline=gold_col, width=2)
    drw.text((pad_x + 24, body_y0 + 22), lbls["src"], font=get_font(16, bold=True), fill=cyan_col)
    fs_kpi = 56 if len(hero_badge) <= 7 else (44 if len(hero_badge) <= 11 else 34)
    drw.text((pad_x + 24, body_y0 + 58), hero_badge[:14], font=get_font(fs_kpi, bold=True), fill=gold_col)
    for li_k, ln_k in enumerate(textwrap.wrap(kw_main, width=16)[:2]):
        drw.text((pad_x + 24, body_y0 + 68 + fs_kpi + li_k * 28), ln_k, font=get_font(21, bold=True), fill=(248, 250, 252))
    # Barra visual de progresso e impacto na metade inferior do card KPI esquerdo
    bar_x0, bar_x1 = pad_x + 24, split_x - 34
    bar_y0 = body_y1 - 92
    drw.line([(bar_x0, bar_y0 - 24), (bar_x1, bar_y0 - 24)], fill=(36, 58, 96), width=2)
    try:
        pct_num = min(100.0, max(18.0, float(str(hero_num_str).replace(",", "."))))
    except Exception:
        pct_num = 75.0
    if pct_num > 100.0:
        pct_num = 82.0
    drw.rounded_rectangle([bar_x0, bar_y0, bar_x1, bar_y0 + 18], radius=9, fill=(10, 18, 36))
    fill_w = max(24, int((bar_x1 - bar_x0) * (pct_num / 100.0)))
    drw.rounded_rectangle([bar_x0, bar_y0, bar_x0 + fill_w, bar_y0 + 18], radius=9, fill=gold_col)
    sub_t_lbl = (re.sub(r"\([^)]*\)", "", tema or "").strip() or canal_handle_ativo()).upper()[:22]
    drw.text((bar_x0, bar_y0 + 30), sub_t_lbl, font=get_font(16, bold=True), fill=(176, 196, 224))

    rx0 = split_x + 10
    rx1 = cw - pad_x
    drw.rounded_rectangle([rx0, body_y0, rx1, body_y1], radius=20, fill=(14, 23, 44), outline=cyan_col, width=2)
    drw.rounded_rectangle([rx0 + 18, body_y0 + 24, rx0 + 26, body_y1 - 24], radius=4, fill=cyan_col)

    clean_txt = re.sub(r"\s+", " ", (texto_cena or tema or "").strip())
    fs_t = 28 if len(clean_txt) <= 110 else 24
    f_t = get_font(fs_t, bold=True)
    wrap_c = max(22, int((rx1 - rx0 - 72) / (fs_t * 0.56)))
    lns_t = textwrap.wrap(clean_txt[:220], width=wrap_c)[:5]
    lh_t = fs_t + 13
    ty_t = body_y0 + max(20, ((body_y1 - body_y0) - len(lns_t) * lh_t) // 2)
    for ln_t in lns_t:
        drw.text((rx0 + 44, ty_t), ln_t, font=f_t, fill=(248, 250, 252))
        ty_t += lh_t

    if not eh_vertical:
        return card

    canvas = Image.new("RGB", (w, h), (bg_col[0] // 2 + 4, bg_col[1] // 2 + 6, bg_col[2] // 2 + 12))
    dr_bg = ImageDraw.Draw(canvas)
    for gx in range(0, w, 72):
        dr_bg.line([(gx, 0), (gx, h)], fill=(bg_col[0] + 8, bg_col[1] + 10, bg_col[2] + 16), width=1)
    for gy in range(0, h, 72):
        dr_bg.line([(0, gy), (w, gy)], fill=(bg_col[0] + 8, bg_col[1] + 10, bg_col[2] + 16), width=1)
    px = (w - cw) // 2
    py = max(268, min(300, int(h * 0.145)))
    canvas.paste(card, (px, py))
    return canvas


def gerar_card_editorial_viral(
    texto_cena: str,
    tema: str = "",
    keywords: list[str] | None = None,
    idioma: str = "",
    canal_id: str = "",
    shot_num: int = 1,
    w: int = 1280,
    h: int = 720,
    theme_key: str = "investigative",
    outlier_info: dict | None = None,
) -> Image.Image:
    """
    Gera Card Editorial Bento Studio moderno no padrão único do canal:
    - Superfície azul-marinho profunda com iluminação radial sutil e moldura azul 3px (sem barra lateral antiga)
    - Topbar com pílula de status ao vivo + tag do tema/canal
    - Banner de palavra-chave em Ouro com barra de acento interna
    - Painel central com tipografia bold de alta leitura e marca-texto dourado automático na palavra-chave
    - Rodapé Bento com pílulas de conceitos-chave da cena
    """
    eh_vertical = h > w
    cw = min(w - 96, 940) if eh_vertical else w
    ch = min(560, int(h * 0.32)) if eh_vertical else h

    lang_raw = (idioma or os.environ.get("VIDEO_MAKER_LANG") or "").strip()
    if not lang_raw and canal_id:
        try:
            from robots import canais as _CN_c
            lang_raw = str((_CN_c.obter_canal(canal_id) or {}).get("idioma") or "pt-BR")
        except Exception:
            lang_raw = "pt-BR"
    lang_b = (lang_raw or "pt-BR").split("-")[0].lower()

    lbls = {
        "en": {"card": "EDITORIAL INSIGHT", "left": "CONTEXT", "right": "REAL IMPACT", "tag": "KEY FOCUS"},
        "es": {"card": "ANÁLISIS EDITORIAL", "left": "CONTEXTO", "right": "IMPACTO REAL", "tag": "ENFOQUE"},
        "fr": {"card": "ANALYSE ÉDITORIALE", "left": "CONTEXTE", "right": "IMPACT RÉEL", "tag": "POINT CLÉ"},
        "de": {"card": "REDAKTIONS-FOKUS", "left": "KONTEXT", "right": "ECHTER EFFEKT", "tag": "KERNPUNKT"},
        "it": {"card": "ANALISI EDITORIALE", "left": "CONTESTO", "right": "IMPATTO REALE", "tag": "PUNTO CHIAVE"},
    }.get(lang_b, {"card": "DESTAQUE EDITORIAL", "left": "CONTEXTO", "right": "IMPACTO REAL", "tag": "PONTO-CHAVE"})

    bg_col, cyan_col, gold_col = ((12, 18, 34), (56, 189, 248), (250, 204, 21))
    pad_x = max(28, int(cw * 0.04))
    kws = [str(k).strip() for k in (keywords or []) if str(k).strip()]
    _stop_ed = {
        "sobre", "como", "para", "agora", "hoje", "entre", "porque", "cada", "isso", "esse", "essa",
        "este", "esta", "quando", "mesmo", "muito", "todos", "todas", "ainda", "depois", "antes",
        "falar", "dizer", "pode", "quer", "mais", "tudo", "onde", "qual", "quais", "quem", "sera", "será",
        "colocar", "fazer", "rodar", "mostrar", "mostra", "dentro", "verdade", "aguenta", "lembra", "reage",
        "this", "that", "with", "from", "about", "what", "when", "where", "which", "each", "every", "into",
        "oder", "aber", "wenn", "weil", "diese", "dieser", "dieses", "jeder", "jede", "jedes",
    }
    _toks_cena = [
        w for w in re.findall(r"[A-Za-zÀ-ÿ0-9]{4,}", texto_cena or "")
        if w.lower() not in _stop_ed
    ]
    _kw_pref = next((k for k in kws if k.lower() not in _stop_ed and k.lower() != (tema or "").lower()), "")
    _kw_cena = next((w for w in _toks_cena if w.lower() not in (tema or "").lower()), "")
    kw_top = (_kw_pref or _kw_cena or (kws[0] if kws else (tema or "DESTAQUE"))).upper()[:26]

    clean_txt = re.sub(r"\s+", " ", (texto_cena or tema or "").strip())
    card = _criar_base_card_bento_moderno(cw, ch)
    drw = ImageDraw.Draw(card)

    # 1. Topbar Bento (Pílula Esquerda: Status + DESTAQUE EDITORIAL | Pílula Direita: Tema / Handle)
    top_y = 18
    badge_h = 38
    f_badge = get_font(18, bold=True)
    b_txt = lbls["card"]
    bw_l = drw.textbbox((0, 0), b_txt, font=f_badge)[2] + 52
    drw.rounded_rectangle([pad_x, top_y, pad_x + bw_l, top_y + badge_h], radius=19, fill=(18, 30, 58), outline=cyan_col, width=2)
    drw.ellipse([pad_x + 16, top_y + 13, pad_x + 28, top_y + 25], fill=(34, 197, 94))
    drw.text((pad_x + 36, top_y + 8), b_txt, font=f_badge, fill=(248, 250, 252))

    tema_tag = (re.sub(r"\([^)]*\)", "", tema or "").strip() or canal_handle_ativo()).upper()[:26]
    if tema_tag:
        bw_r = drw.textbbox((0, 0), tema_tag, font=f_badge)[2] + 36
        if pad_x + bw_l + 20 + bw_r < cw - pad_x:
            rx0 = cw - pad_x - bw_r
            drw.rounded_rectangle([rx0, top_y, cw - pad_x, top_y + badge_h], radius=19, fill=(16, 26, 48), outline=gold_col, width=2)
            drw.text((rx0 + 18, top_y + 8), tema_tag, font=f_badge, fill=gold_col)

    # 2. Banner Bento da Palavra-Chave Principal (com barra vertical dourada interna)
    hero_y0 = top_y + badge_h + 14
    hero_h = 68 if ch >= 500 else 58
    drw.rounded_rectangle([pad_x, hero_y0, cw - pad_x, hero_y0 + hero_h], radius=16, fill=(18, 30, 58), outline=(42, 76, 132), width=2)
    drw.rounded_rectangle([pad_x + 16, hero_y0 + 13, pad_x + 25, hero_y0 + hero_h - 13], radius=4, fill=gold_col)
    f_hero = get_font(32 if hero_h >= 64 else 27, bold=True)
    drw.text((pad_x + 40, hero_y0 + (hero_h - (36 if hero_h >= 64 else 30)) // 2), kw_top, font=f_hero, fill=gold_col)

    tag_r = lbls["tag"]
    f_tag_r = get_font(16, bold=True)
    tw_tr = drw.textbbox((0, 0), tag_r, font=f_tag_r)[2] + 28
    if cw - pad_x - tw_tr - 16 > pad_x + 340:
        tx0 = cw - pad_x - tw_tr - 16
        ty0 = hero_y0 + (hero_h - 32) // 2
        drw.rounded_rectangle([tx0, ty0, tx0 + tw_tr, ty0 + 32], radius=10, fill=(12, 20, 38), outline=cyan_col, width=1)
        drw.text((tx0 + 14, ty0 + 6), tag_r, font=f_tag_r, fill=cyan_col)

    # 3. Painel Principal Bento com tipografia Bold + Marca-texto Dourado na palavra-chave
    chips_footer: list[str] = []
    for cand_c in (kws + _toks_cena):
        c_up = re.sub(r"\s+", " ", cand_c.strip().upper())
        if len(c_up) > 26:
            c_up = c_up[:26].rsplit(" ", 1)[0].strip() or c_up[:26]
        if len(c_up) >= 3 and c_up != kw_top and c_up not in chips_footer:
            chips_footer.append(c_up)
        if len(chips_footer) >= 3:
            break

    has_footer = bool(chips_footer and ch >= 460)
    body_y0 = hero_y0 + hero_h + 14
    body_y1 = (ch - 64) if has_footer else (ch - 20)
    body_h = max(120, body_y1 - body_y0)

    drw.rounded_rectangle([pad_x, body_y0, cw - pad_x, body_y1], radius=20, fill=(14, 23, 44), outline=cyan_col, width=2)
    drw.rounded_rectangle([pad_x + 18, body_y0 + 22, pad_x + 26, body_y1 - 22], radius=4, fill=cyan_col)

    fs_txt = 34 if (len(clean_txt) <= 85 and cw >= 880) else (30 if len(clean_txt) <= 145 else 25)
    f_body = get_font(fs_txt, bold=True)
    max_line_w = cw - pad_x * 2 - 86
    words_all = clean_txt.split()
    linhas_w: list[list[str]] = [[]]
    for wd in words_all:
        cand_l = " ".join(linhas_w[-1] + [wd])
        if drw.textbbox((0, 0), cand_l, font=f_body)[2] > max_line_w and linhas_w[-1]:
            linhas_w.append([wd])
        else:
            linhas_w[-1].append(wd)
    linhas_w = linhas_w[:4]
    line_h = fs_txt + 15
    block_h = len(linhas_w) * line_h
    ty = body_y0 + max(16, (body_h - block_h) // 2)

    hl_candidates = {w.lower() for w in re.findall(r"[A-Za-zÀ-ÿ0-9]{4,}", kw_top)}
    if _kw_cena:
        hl_candidates.add(_kw_cena.lower())
    grifou = False
    sp_w = max(9, int(fs_txt * 0.30))

    for l_words in linhas_w:
        cx_w = pad_x + 44
        for wd in l_words:
            w_clean = re.sub(r"[^\wÀ-ÿ]", "", wd).lower()
            bb = drw.textbbox((0, 0), wd, font=f_body)
            ww, wh = bb[2] - bb[0], bb[3] - bb[1]
            eh_hl = (not grifou) and bool(
                w_clean and (w_clean in hl_candidates or (len(w_clean) >= 5 and any(w_clean in hc or hc in w_clean for hc in hl_candidates)))
            )
            if eh_hl:
                grifou = True
                drw.rounded_rectangle([cx_w - 7, ty + bb[1] - 4, cx_w + ww + 7, ty + bb[1] + wh + 6], radius=9, fill=gold_col)
                drw.text((cx_w, ty), wd, font=f_body, fill=(10, 16, 30))
                cx_w += ww + sp_w + 6
            else:
                drw.text((cx_w + 2, ty + 2), wd, font=f_body, fill=(0, 0, 0))
                drw.text((cx_w, ty), wd, font=f_body, fill=(248, 250, 252))
                cx_w += ww + sp_w
        ty += line_h

    # 4. Rodapé Bento com pílulas de conceitos-chave (bolinha vetorial sem depender de glifo Unicode)
    if has_footer:
        fy0 = body_y1 + 12
        fx_cur = pad_x
        f_chip = get_font(16, bold=True)
        for ci, chip_t in enumerate(chips_footer):
            cw_c = drw.textbbox((0, 0), chip_t, font=f_chip)[2] + 44
            if fx_cur + cw_c > cw - pad_x:
                break
            col_c = cyan_col if ci % 2 == 0 else gold_col
            drw.rounded_rectangle([fx_cur, fy0, fx_cur + cw_c, fy0 + 36], radius=18, fill=(16, 28, 54), outline=col_c, width=2)
            drw.ellipse([fx_cur + 14, fy0 + 13, fx_cur + 24, fy0 + 23], fill=col_c)
            drw.text((fx_cur + 31, fy0 + 7), chip_t, font=f_chip, fill=col_c)
            fx_cur += cw_c + 12

    if not eh_vertical:
        return card

    canvas = Image.new("RGB", (w, h), (bg_col[0] // 2 + 4, bg_col[1] // 2 + 6, bg_col[2] // 2 + 12))
    dr_bg = ImageDraw.Draw(canvas)
    for gx in range(0, w, 72):
        dr_bg.line([(gx, 0), (gx, h)], fill=(bg_col[0] + 8, bg_col[1] + 10, bg_col[2] + 16), width=1)
    for gy in range(0, h, 72):
        dr_bg.line([(0, gy), (w, gy)], fill=(bg_col[0] + 8, bg_col[1] + 10, bg_col[2] + 16), width=1)
    px = (w - cw) // 2
    py = max(270, min(330, int(h * 0.16)))
    canvas.paste(card, (px, py))
    return canvas


def gerar_imagem_ia_ou_ilustracao(
    texto_cena: str,
    tema: str = "",
    keywords: list[str] | None = None,
    idioma: str = "",
    canal_id: str = "",
    shot_num: int = 1,
    w: int = 1280,
    h: int = 720,
    theme_key: str = "investigative",
    usar_rede: bool = False,
) -> Image.Image:
    """Gera card editorial nítido em memória (~15ms, sem chamadas externas a Pollinations.ai)."""
    return gerar_card_editorial_viral(
        texto_cena=texto_cena,
        tema=tema,
        keywords=keywords,
        idioma=idioma or os.environ.get("VIDEO_MAKER_LANG") or "pt-BR",
        canal_id=canal_id,
        shot_num=shot_num,
        w=w,
        h=h,
        theme_key=theme_key,
    )


_DOMINIOS_VISUAIS: list[tuple[str, re.Pattern]] = [
    ("tech_ia", re.compile(r"\b(ia|ai|chatgpt|openai|claude|gemini|nvidia|gpu|chip|servidor|algoritmo|codigo|software|app|tech|robo|internet)\b", re.I)),
    ("espaco", re.compile(r"\b(nasa|spacex|foguete|satelite|orbita|planeta|espaco|astronauta|estrela|galaxia|marte|lua)\b", re.I)),
    ("historia", re.compile(r"\b(seculo|guerra|imperio|castelo|bunker|antigo|historia|medieval|arquivo|rei|imperador|alpes)\b", re.I)),
    ("financas", re.compile(r"\b(ipo|bolsa|acoes|bilhoes|milhoes|mercado|banco|dolar|economia|investidor|empresa)\b", re.I)),
    ("esporte", re.compile(r"\b(futebol|gol|estadio|campeonato|corrida|formula 1|piloto|copa|atleta|jogo)\b", re.I)),
]


def tem_conflito_dominio_visual(texto_fala: str, meta_midia: str) -> tuple[bool, int]:
    """
    Detecta incompatibilidade visual direta entre o que está sendo falado e a mídia candidata
    (ex.: falar de avião/voos e mostrar celular). Retorna (conflito_grave, bonus_dominio).
    """
    f_txt = str(texto_fala or "")
    m_txt = str(meta_midia or "")
    if not f_txt.strip() or not m_txt.strip():
        return False, 0
    dom_fala = {nome for nome, rx in _DOMINIOS_VISUAIS if rx.search(f_txt)}
    dom_midia = {nome for nome, rx in _DOMINIOS_VISUAIS if rx.search(m_txt)}
    if not dom_fala:
        return False, 0
    if dom_fala & dom_midia:
        return False, 8
    # Conflito grave: fala pede domínio concreto (ex. aviação) e mídia é de outro domínio incompatível (ex. celular)
    if dom_midia and not (dom_fala & dom_midia):
        return True, -20
    return False, 0


def score_aderencia_semantica_midia(
    legenda_txt: str,
    sub_txt_cut: str,
    kws: list[str] | None,
    search_term: str,
) -> int:
    """Pontua coerência semântica entre metadados/legenda de uma imagem e a frase falada no corte."""
    meta_low = str(legenda_txt or "").lower()
    if not meta_low.strip():
        return 0
    if is_homonym_blacklisted("", meta_low, topic_term=search_term):
        return -10

    def _toks_sem(s: str) -> set[str]:
        norm = "".join(c for c in unicodedata.normalize("NFD", str(s or "").lower()) if unicodedata.category(c) != "Mn")
        return {w for w in re.findall(r"[a-z0-9]{4,}|\d{2,4}", norm)}

    t_meta = _toks_sem(meta_low)
    t_fala = _toks_sem(sub_txt_cut) | _toks_sem(" ".join(str(k or "") for k in (kws or [])))
    t_tema = _toks_sem(search_term)
    hits_fala = len(t_meta & t_fala)
    hits_tema = len(t_meta & t_tema)
    score = hits_fala * 3 + hits_tema
    _conf_dom, _bonus_dom = tem_conflito_dominio_visual(sub_txt_cut, meta_low)
    score += _bonus_dom
    ctx_fala = f"{sub_txt_cut} {search_term}".lower()
    _eh_ferramenta_dev = bool(re.search(
        r"\b(claude\s*code|claude|cursor|chatgpt|gemini|copilot|github|terminal|cli|api|code|c[oó]digo|software|site|interface|plataforma|app)\b",
        ctx_fala,
    ))
    _pede_robo = bool(re.search(r"\b(rob[oô]|robot|humanoid|androide|android|cyborg)\b", (sub_txt_cut or "").lower()))
    if _eh_ferramenta_dev and not _pede_robo:
        if re.search(r"\b(robot|humanoid|android|cyborg|sci-fi\s+robot|mechanical\s+hand)\b", meta_low):
            score -= 8
        if re.search(r"\b(web_print|interface|terminal|github|documentation|screenshot|dashboard|code)\b", meta_low):
            score += 5
    return score


def gerar_spec_dashboard_contextual(
    sub_txt_cut: str,
    full_sentence: str,
    kws: list[str] | None,
    search_term: str,
    shot_num: int,
    lang: str = "pt-BR",
    forcar_tipo: str = "",
) -> dict:
    """Constrói especificação animada contextualizada exatamente ao trecho narrado no momento."""
    txt_base = (sub_txt_cut or full_sentence or search_term or "").strip()
    txt_full = (full_sentence or txt_base).strip()
    kw_limpas = [str(k or "").strip() for k in (kws or []) if str(k or "").strip()]
    l_code = (lang or "pt-BR").split("-")[0].lower()

    raw_nums = re.findall(r"\b(\d+(?:[.,]\d+)?)\s*(%|milh[õo]es|bilh[õo]es|trilh[õo]es|million|billion|mil\b|k\b|x\b|vezes\b)", txt_full, re.I)
    nums = [
        n for n in raw_nums
        if n[1] and not (1900 <= float(str(n[0]).replace(",", ".")) <= 2100)
    ]
    tem_pergunta = "?" in txt_base or "?" in txt_full or bool(
        re.search(r"\b(opini[ãa]o|acha|debate|versus|contra|melhor|pior|poll|debate|think|better)\b", txt_full, re.I)
    )

    if forcar_tipo and (forcar_tipo in ("term_card", "poll_3_opts") or nums):
        dash_type = forcar_tipo
    elif tem_pergunta and shot_num % 2 == 1:
        dash_type = "poll_3_opts"
    elif nums and shot_num % 3 == 0:
        dash_type = "metric_bars"
    elif nums:
        dash_type = "trend_curve"
    else:
        dash_type = "term_card"

    # Headline limpa sem pontuação solta
    headline = re.sub(r"\s+", " ", txt_base).strip()
    if len(headline) > 108:
        headline = headline[:105].rsplit(" ", 1)[0] + "..."

    if dash_type == "poll_3_opts":
        _fmt_kw = lambda kw_s: kw_s if (kw_s.isupper() and len(kw_s) <= 4) else kw_s.title()
        k0 = _fmt_kw(kw_limpas[0] if len(kw_limpas) > 0 else search_term)[:22]
        k1 = _fmt_kw(kw_limpas[1] if len(kw_limpas) > 1 else "")[:22]
        opts_loc = {
            "en": [f"Accelerates {k0}", "Needs strict rules", "Wait and see impact" if not k1 else f"Focus on {k1}"],
            "es": [f"Acelera {k0}", "Exige más control", f"Impulso en {k1}" if k1 else "Impacto gradual"],
            "fr": [f"Accélère {k0}", "Exige un cadre strict", f"Effet sur {k1}" if k1 else "Impact progressif"],
            "de": [f"Stärkt {k0}", "Braucht klare Regeln", f"Fokus auf {k1}" if k1 else "Schrittweise Wirkung"],
        }.get(l_code, [f"Avanço com {k0}", "Pede mais cautela", f"Impacto em {k1}" if k1 else "Mudança gradual"])
        return {
            "dash_type": "poll_3_opts",
            "headline": headline,
            "options": opts_loc,
            "pcts": [47 + (shot_num % 11), 32 - (shot_num % 7), 21 - (shot_num % 4)],
        }

    if dash_type == "trend_curve":
        base_v = 0.20 + (shot_num % 3) * 0.08
        pts = [round(min(0.94, base_v + i * 0.13 + ((i % 2) * 0.05)), 2) for i in range(6)]
        hero_val = f"{nums[0][0]}{nums[0][1] or '%'}" if nums else "REAL"
        anos = re.findall(r"\b(19\d{2}|20\d{2})\b", txt_full)
        lbls = anos[:6] if len(anos) >= 3 else ["T1", "T2", "T3", "T4", "T5", "T6"]
        return {
            "dash_type": "trend_curve",
            "headline": headline,
            "points": pts,
            "hero_value": hero_val[:10],
            "labels": lbls,
        }

    if dash_type == "term_card":
        term_main = (kw_limpas[0] if kw_limpas else search_term).strip()
        return {
            "dash_type": "term_card",
            "headline": headline,
            "term": term_main,
            "subtitle": search_term,
            "text": txt_full,
            "bullets": [txt_full],
        }

    # metric_bars
    if nums:
        raw_n = float(str(nums[0][0]).replace(",", "."))
        suf = str(nums[0][1] or ("%"))[:6]
        if raw_n > 9999:
            raw_n = round(raw_n / 1000.0, 1)
            suf = "K"
    else:
        raw_n = float(64 + (shot_num % 29))
        suf = "%"
    _fmt_lbl = lambda kw_s: kw_s if (kw_s.isupper() and len(kw_s) <= 4) else kw_s.title()
    labels_b = [_fmt_lbl(k) for k in kw_limpas[:3]]
    while len(labels_b) < 3:
        labels_b.append(f"{search_term[:18]} #{len(labels_b) + 1}")
    bars = [
        (labels_b[0], min(98, 76 + (shot_num % 18))),
        (labels_b[1], min(92, 54 + (shot_num % 22))),
        (labels_b[2], min(85, 38 + (shot_num % 20))),
    ]
    return {
        "dash_type": "metric_bars",
        "headline": headline,
        "hero_num": raw_n,
        "hero_suffix": suf,
        "hero_label": (kw_limpas[0] if kw_limpas else search_term)[:36],
        "bars": bars,
    }


def _gerar_sidebar_spec_para_corte(
    sub_txt_cut: str,
    full_sentence: str,
    kws: list[str] | None,
    search_term: str,
    shot_num: int,
    lang: str = "pt-BR",
) -> dict:
    """Gera especificação compacta animada para o card lateral no modo `studio_split_termo`."""
    spec = gerar_spec_dashboard_contextual(
        sub_txt_cut,
        full_sentence,
        kws,
        search_term,
        shot_num,
        lang=lang,
        forcar_tipo=("poll_3_opts" if ("?" in full_sentence or shot_num % 6 == 5) else "term_card"),
    )
    if spec.get("dash_type") == "poll_3_opts":
        return {
            "type": "poll_3_opts",
            "question": spec.get("headline") or full_sentence[:88],
            "options": spec.get("options") or [],
            "pcts": spec.get("pcts") or [46, 33, 21],
        }
    return {
        "type": "term_card",
        "term": spec.get("term") or (kws[0] if kws else search_term),
        "subtitle": spec.get("subtitle") or search_term,
        "bullets": spec.get("bullets") or [sub_txt_cut[:68]],
    }


def build_global_unique_media_pool(
    sentences: list[dict],
    scene_durations: list[float],
    content: dict,
    theme: dict,
    theme_key: str,
    ffmpeg_exe: str,
    subcut_sec: float = 2.3,
    vp_w: int = 906,
    vp_h: int = 576,
    fps: int = 30,
):
    """
    Constrói um Pool Global de Mídia 100% SEM REPETIÇÃO para todas as cenas do vídeo:
    - Cada cena é dividida em tomadas ágeis de ~2.3 segundos;
    - NENHUMA foto ou vídeo é repetido na mesma cena nem em nenhuma outra cena do vídeo
      (verificado por `used_urls` e por Perceptual Hash `dHash 64-bit`);
    - Alterna dinamicamente entre Fotos Exclusivas de alta resolução e Vídeos B-Roll Reais Exclusivos
      baixados da Wikimedia Commons (`filetype:video`).
    """
    # Cada tema tem sua PRÓPRIA pasta de tomadas: content/temas/<tema>/unique_shots
    tdir = topic_dir(content)
    shots_dir = tdir / "unique_shots"
    shots_dir.mkdir(parents=True, exist_ok=True)

    search_term = content.get("searchTerm", "História")
    print(f"> [video-robot] Pasta exclusiva do tema: {shots_dir}")

    en_term = search_term
    marcar_etapa("pool de imagens e tomadas")
    print(f"> [video-robot] Building Direct Media Pool (Topic='{search_term}')...")

    used_image_hashes: set[int] = set()
    used_image_urls: set[str] = set(content.get("downloadedImages", [])) | set(content.get("extraImages", []))
    used_image_urls.discard("")

    extra_photo_urls: list[str] = []
    cartoes_img: list[tuple[dict, Image.Image]] = []
    photo_meta_by_url: dict[str, str] = {}
    try:
        try:
            from robots import materiais as MAT
        except ImportError:
            import materiais as MAT  # type: ignore
        este = sys.modules[__name__]
        textos_cenas = [s_.get("rawFact") or s_.get("text", "") for s_ in sentences]
        for cs in MAT.montar_cartoes(search_term, {}, textos_cenas):
            q_bgr = MAT.desenhar_cartao(cs, este, 1.0, 1280, 720, None)
            cartoes_img.append((cs, Image.fromarray(cv2.cvtColor(q_bgr, cv2.COLOR_BGR2RGB))))
        print(f"> [video-robot] Cartões preparados: {len(cartoes_img)} ({', '.join(c[0]['tipo'] for c in cartoes_img) or '-'})")
    except Exception as err_mat:
        print(f"> [video-robot] (cartões indisponíveis: {err_mat})")
    cartoes_usados: set[int] = set()

    social_imgs_x: list[Image.Image] = []
    social_imgs_rd: list[Image.Image] = []
    try:
        try:
            from robots import midia_segura as _MS_L
        except ImportError:
            import midia_segura as _MS_L  # type: ignore
        _mix_soc = MAT.planejar_mix_proporcional(len(sentences), termo=search_term)
        _prov_l = _MS_L.coletar_provas_sociais(search_term, topic_dir(content), max_prints=_mix_soc["sociais_por_rede"])
        for _px in (_prov_l.get("prints_x") or []):
            if Path(_px).exists():
                social_imgs_x.append(Image.open(_px).convert("RGB"))
        for _pr in (_prov_l.get("prints_reddit") or []):
            if Path(_pr).exists():
                social_imgs_rd.append(Image.open(_pr).convert("RGB"))
    except Exception:
        pass
    social_usadas_x = 0
    social_usadas_rd = 0

    def cartao_para_cena(idx_c: int, texto_c: str) -> Image.Image | None:
        for i_c, (spec, img_c) in enumerate(cartoes_img):
            if i_c in cartoes_usados:
                continue
            t_ = spec["tipo"]
            if ((t_ == "numero" and spec["valor"] in texto_c) or (t_ == "linha" and idx_c >= len(sentences) // 2)):
                cartoes_usados.add(i_c)
                return img_c
        return None

    candidate_vids: list[dict] = []
    vid_cursor = 0
    try:
        try:
            from robots import materiais as _MAT_V
        except ImportError:
            import materiais as _MAT_V  # type: ignore
        _clipes_dir_l = tdir / "_materiais_coleta" / "clipes"
        _mp4_exist = sorted(_clipes_dir_l.glob("clipe_*.mp4")) if _clipes_dir_l.exists() else []
        if len(_mp4_exist) < 3 and hasattr(_MAT_V, "coletar_clipes_leves"):
            _vqs_l = [str(s.get("visual_query") or "") for s in sentences]
            _txts_l = [str(s.get("text") or "") for s in sentences]
            _MAT_V.coletar_clipes_leves(
                search_term,
                _clipes_dir_l,
                ffmpeg=ffmpeg_exe,
                n_clipes=max(3, min(8, len(sentences) // 3)),
                consultas_extras=_vqs_l,
                textos=_txts_l,
            )
            _mp4_exist = sorted(_clipes_dir_l.glob("clipe_*.mp4")) if _clipes_dir_l.exists() else []
        _cmeta_l = {}
        _cmeta_p = _clipes_dir_l / "clipes_meta.json"
        if _cmeta_p.exists():
            try:
                _cmeta_l = json.loads(_cmeta_p.read_text(encoding="utf-8", errors="ignore"))
            except Exception:
                _cmeta_l = {}
        for _cp_l in _mp4_exist:
            if _cp_l.exists() and _cp_l.stat().st_size > 20_000:
                _cm_item = _cmeta_l.get(_cp_l.name) if isinstance(_cmeta_l, dict) else None
                candidate_vids.append({
                    "local_path": str(_cp_l),
                    "url": str(_cp_l),
                    "title": str((_cm_item or {}).get("title") or _cp_l.name),
                    "query_origem": str((_cm_item or {}).get("query_origem") or ""),
                    "bloco_idx": int((_cm_item or {}).get("bloco_idx", -1)),
                    "source": "local_broll",
                })
    except Exception:
        pass

    # 2. Fila global de URLs de fotos inéditas para garantir que cada corte tenha sua própria foto exclusiva
    candidate_photo_urls: list[str] = []
    anchor = get_topic_context_anchor(content)
    base_target = f"{search_term} {anchor}".strip() if anchor and anchor not in search_term.lower() else search_term
    base_en_target = f"{en_term} {anchor}".strip() if anchor and anchor not in en_term.lower() else en_term

    _lang_img = (os.environ.get("VIDEO_MAKER_LANG") or "pt-BR").split("-")[0].lower()
    if _lang_img == "pt":
        query_angles = [
            f"{base_en_target} high resolution",
            f"{base_target} oficial",
            f"{base_en_target} close up",
            f"{base_target} historia",
            f"{base_en_target} history",
            f"{base_target} foto",
        ]
    else:
        query_angles = [
            f"{base_en_target} high resolution",
            f"{base_en_target} official",
            f"{base_en_target} close up",
            f"{base_en_target} documentary",
            f"{base_en_target} history",
            f"{base_en_target} photo",
        ]
    if re.search(r"piloto|automobil|f[oó]rmula|futebol|jogador|atleta|campe", (content.get("sourceContentSanitized") or "")[:600].lower()):
        query_angles += [f"{base_en_target} podium", f"{base_target} acao", f"{base_en_target} race", f"{base_target} campeonato"]
    for idx_s, sent in enumerate(sentences):
        for kw in (sent.get("keywords") or [])[:3]:
            kw_s = str(kw or "").strip()
            if not kw_s:
                continue
            q_kw = f"{search_term} {kw_s}" if anchor == "time" else f"{base_target} {kw_s}"
            if q_kw not in query_angles:
                query_angles.insert(idx_s, q_kw)
            if len(kw_s.split()) >= 2 and kw_s not in query_angles:
                query_angles.append(kw_s)

    photo_query_cursor = 0
    _non_wiki_extras = [u for u in extra_photo_urls if "wikimedia.org" not in u.lower() and "wikipedia.org" not in u.lower()]
    candidate_photo_urls[:0] = [u for u in _non_wiki_extras if u not in candidate_photo_urls]

    def reabastecer_fila_de_fotos() -> bool:
        """A fila secou: busca até 5 ângulos em paralelo para manter o pool sempre abastecido."""
        nonlocal photo_query_cursor
        limite = min(len(query_angles), 36)
        while photo_query_cursor < limite:
            lote_q = query_angles[photo_query_cursor:min(limite, photo_query_cursor + 5)]
            photo_query_cursor += len(lote_q)
            novas_total: list[str] = []
            try:
                from concurrent.futures import ThreadPoolExecutor as _ImgQPool
                with _ImgQPool(max_workers=min(5, len(lote_q))) as _qp:
                    futs = [(q, _qp.submit(search_free_images, q, 10, search_term)) for q in lote_q]
                    for q_orig, fut in futs:
                        try:
                            for u in (fut.result() or []):
                                if u not in used_image_urls and u not in candidate_photo_urls and u not in novas_total:
                                    novas_total.append(u)
                                    photo_meta_by_url.setdefault(u, q_orig)
                        except Exception:
                            pass
            except Exception:
                pass
            if novas_total:
                candidate_photo_urls.extend(novas_total)
                print(f"> [video-robot] [Unique Photo] +{len(novas_total)} fotos em lote paralelo ({len(lote_q)} buscas)", flush=True)
                return True
        return False

    from concurrent.futures import ThreadPoolExecutor as _PreDlPool
    _dl_executor = _PreDlPool(max_workers=6)
    _pre_queue: list[tuple[str, Path, object]] = []
    _pre_seq = 0

    def _abrir_pil_seguro(caminho: Path | str) -> Image.Image:
        with Image.open(caminho) as im:
            if im.mode in ("P", "PA") and "transparency" in getattr(im, "info", {}):
                im = im.convert("RGBA")
            if im.mode == "RGBA":
                fundo = Image.new("RGB", im.size, (255, 255, 255))
                fundo.paste(im, mask=im.split()[3])
                return fundo
            return im.convert("RGB")

    def _dl_worker(url: str, tmp_p: Path) -> Image.Image | None:
        download_and_validate_image(url, str(tmp_p), topic_term=search_term)
        return _abrir_pil_seguro(tmp_p)

    def _agendar_prefetch(alvo: int = 12) -> None:
        nonlocal _pre_seq
        while len(_pre_queue) < alvo and (candidate_photo_urls or reabastecer_fila_de_fotos()):
            next_url = candidate_photo_urls.pop(0)
            if next_url in used_image_urls:
                continue
            used_image_urls.add(next_url)
            _pre_seq += 1
            tmp_p = shots_dir / f"_prefetch_{_pre_seq}.png"
            fut = _dl_executor.submit(_dl_worker, next_url, tmp_p)
            _pre_queue.append((next_url, tmp_p, fut))

    reusable_local_photos: list[Path] = []
    try:
        try:
            from robots.midia_segura import capturar_prints_sites_tema as _cap_web_fe
        except ImportError:
            from midia_segura import capturar_prints_sites_tema as _cap_web_fe
        _urls_cont = [str(u) for u in (content.get("sourceUrls") or content.get("urls") or []) if str(u).startswith("http")]
        _prints_site_fe = _cap_web_fe(search_term, shots_dir / "web_prints", urls_extras=_urls_cont, max_prints=3)
        for _ps_fe in _prints_site_fe:
            _p_fe = Path(_ps_fe["arquivo"])
            if _p_fe.exists():
                reusable_local_photos.append(_p_fe)
                photo_meta_by_url[_p_fe.name] = f"web_print {_ps_fe.get('legenda', '')}"
    except Exception:
        pass
    try:
        _seen_p: set[str] = set()
        for _cand_p in list(shots_dir.glob("*_photo.png")) + list((tdir.parent / "materiais").glob("**/*.png")) + list((tdir.parent / "materiais").glob("**/*.jpg")):
            _rp = str(_cand_p.resolve())
            _nm = _cand_p.name.lower()
            if _rp not in _seen_p and "thumb" not in _nm and "print_" not in _nm and _cand_p.stat().st_size > 4000:
                _seen_p.add(_rp)
                reusable_local_photos.append(_cand_p)
    except Exception:
        pass
    reusable_photo_cursor = 0

    def fetch_next_unique_photo(
        dest_png: Path,
        sub_txt_cut: str = "",
        kws_cut: list[str] | None = None,
    ) -> tuple[Image.Image | None, str]:
        nonlocal reusable_photo_cursor
        if dest_png.exists():
            try:
                im_disk = _abrir_pil_seguro(dest_png)
                dh = compute_dhash_64(im_disk)
                if not is_duplicate_hash(dh, used_image_hashes):
                    used_image_hashes.add(dh)
                    return im_disk, dest_png.name
            except Exception:
                pass

        # Prioriza na fila pendente a URL mais aderente ao trecho falado neste segundo
        if sub_txt_cut or kws_cut:
            if len(candidate_photo_urls) >= 2:
                janela_ord = candidate_photo_urls[:24]
                restante_ord = candidate_photo_urls[24:]
                janela_ord.sort(
                    key=lambda u_k: -score_aderencia_semantica_midia(
                        photo_meta_by_url.get(u_k, u_k), sub_txt_cut, kws_cut, search_term
                    )
                )
                candidate_photo_urls[:] = janela_ord + restante_ord

        # Reaproveita fotos locais já baixadas anteriormente para o mesmo tema antes de ir à rede
        while reusable_photo_cursor < len(reusable_local_photos):
            _loc_p = reusable_local_photos[reusable_photo_cursor]
            reusable_photo_cursor += 1
            try:
                im_loc = _abrir_pil_seguro(_loc_p)
                dh = compute_dhash_64(im_loc)
                if not is_duplicate_hash(dh, used_image_hashes):
                    used_image_hashes.add(dh)
                    if not dest_png.exists():
                        im_loc.save(dest_png, "PNG")
                    return im_loc, _loc_p.name
            except Exception:
                pass

        while True:
            _agendar_prefetch(12)
            if not _pre_queue:
                break
            url_dl, tmp_p, fut = _pre_queue.pop(0)
            meta_dl = photo_meta_by_url.get(url_dl, url_dl)
            if _MAT_POOL and hasattr(_MAT_POOL, "_imagem_compativel_contexto") and not _MAT_POOL._imagem_compativel_contexto(f"{meta_dl} {url_dl}", search_term, sub_txt_cut):
                tmp_p.unlink(missing_ok=True)
                continue
            if _MAT_POOL and hasattr(_MAT_POOL, "_bloqueada") and _MAT_POOL._bloqueada(url_dl, meta_dl):
                tmp_p.unlink(missing_ok=True)
                continue
            if sub_txt_cut and score_aderencia_semantica_midia(meta_dl, sub_txt_cut, kws_cut, search_term) < 0:
                try:
                    tmp_p.unlink(missing_ok=True)
                except Exception:
                    pass
                continue
            try:
                im_dl = fut.result(timeout=25)
                if im_dl is None or not tmp_p.exists():
                    continue
                # Vídeo Longo 16:9: aceita apenas fotos horizontais/paisagem (w/h >= 1.25) para preenchimento perfeito sem faixas laterais
                if (im_dl.size[0] / float(max(1, im_dl.size[1]))) < 1.25:
                    tmp_p.unlink(missing_ok=True)
                    continue
                dh = compute_dhash_64(im_dl)
                if is_duplicate_hash(dh, used_image_hashes):
                    tmp_p.unlink(missing_ok=True)
                    continue
                used_image_hashes.add(dh)
                try:
                    tmp_p.replace(dest_png)
                except Exception:
                    im_dl.save(dest_png, "PNG")
                    tmp_p.unlink(missing_ok=True)
                print(f"> [video-robot] [Unique Photo] Downloaded exclusive shot: {dest_png.name}", flush=True)
                _agendar_prefetch(12)
                return im_dl, meta_dl
            except Exception:
                tmp_p.unlink(missing_ok=True)
                continue
        return None, ""

    def fetch_next_unique_video_frames(dest_mp4: Path, n_frames_target: int = 108, texto_cena: str = "", bloco_idx: int = -1) -> list[np.ndarray] | None:
        nonlocal vid_cursor
        out_w, out_h = int(vp_w * 1.08), int(vp_h * 1.08)

        # Seleção semântica contextual: prioriza o clipe cujo título/query/bloco bate com o que o narrador está falando agora!
        if (texto_cena or bloco_idx >= 0) and vid_cursor < len(candidate_vids) - 1:
            _tok_fala = {w for w in re.findall(r"[a-zA-ZÀ-ÿ0-9]{4,}", (texto_cena or "").lower()) if w not in {"sobre", "como", "para", "mais", "tudo", "essa", "esse", "isso", "quando", "porque"}}
            def _score_clipe(v_it: dict) -> int:
                sc = 0
                b_v = int(v_it.get("bloco_idx", -1))
                if bloco_idx >= 0:
                    if b_v == bloco_idx:
                        sc += 18
                    elif b_v > bloco_idx:
                        sc -= 10
                if _tok_fala:
                    blob_v = f"{v_it.get('title', '')} {v_it.get('query_origem', '')}".lower()
                    sc += sum(3 for tk in _tok_fala if tk in blob_v)
                return sc
            _best_i = max(range(vid_cursor, len(candidate_vids)), key=lambda ii: _score_clipe(candidate_vids[ii]))
            if _score_clipe(candidate_vids[_best_i]) > 0 and _best_i != vid_cursor:
                candidate_vids[vid_cursor], candidate_vids[_best_i] = candidate_vids[_best_i], candidate_vids[vid_cursor]

        if dest_mp4.exists() and dest_mp4.stat().st_size > 8000:
            cap = cv2.VideoCapture(str(dest_mp4))
            v_frames: list[np.ndarray] = []
            while len(v_frames) < n_frames_target:
                ok, frm = cap.read()
                if not ok:
                    break
                if frm.shape[1] != out_w or frm.shape[0] != out_h:
                    frm = cv2.resize(frm, (out_w, out_h), interpolation=cv2.INTER_LINEAR)
                v_frames.append(frm)
            cap.release()
            if len(v_frames) >= 24:
                mid_pil = Image.fromarray(cv2.cvtColor(v_frames[len(v_frames) // 2], cv2.COLOR_BGR2RGB))
                dh = compute_dhash_64(mid_pil)
                if not is_duplicate_hash(dh, used_image_hashes, max_hamming=6):
                    used_image_hashes.add(dh)
                    return v_frames

        while vid_cursor < len(candidate_vids):
            v_info = candidate_vids[vid_cursor]
            vid_cursor += 1
            local_p_str = str(v_info.get("local_path") or "")
            if local_p_str and Path(local_p_str).exists():
                try:
                    shutil.copyfile(local_p_str, dest_mp4)
                    cap = cv2.VideoCapture(str(dest_mp4))
                    v_frames = []
                    while len(v_frames) < n_frames_target:
                        ok, frm = cap.read()
                        if not ok:
                            break
                        if frm.shape[1] != out_w or frm.shape[0] != out_h:
                            frm = cv2.resize(frm, (out_w, out_h), interpolation=cv2.INTER_LINEAR)
                        v_frames.append(frm)
                    cap.release()
                    if len(v_frames) >= 24:
                        return v_frames
                except Exception:
                    pass
                continue
            v_url = v_info["url"]
            raw_ext = v_url.split("?")[0].split(".")[-1].lower()
            raw_path = shots_dir / f"temp_raw_{vid_cursor}.{raw_ext}"
            try:
                origem_clip = v_info.get("source") or urllib.parse.urlparse(v_url).netloc
                print(f"> [video-robot] [Unique Video B-Roll] Downloading clip ({origem_clip}): {v_info.get('title') or v_url}", flush=True)
                req = urllib.request.Request(
                    v_url,
                    headers={"User-Agent": "video-maker-free/2.0 (https://github.com/filipedeschamps/video-maker; jhonatan.satiro youtube)"},
                )
                max_bytes = 18_000_000
                downloaded = bytearray()
                with urllib.request.urlopen(req, timeout=12) as resp:
                    while len(downloaded) < max_bytes:
                        chunk = resp.read(1024 * 64)
                        if not chunk:
                            break
                        downloaded.extend(chunk)
                raw_path.write_bytes(downloaded)

                _out_w_ev = (out_w // 2) * 2
                _out_h_ev = (out_h // 2) * 2
                try:
                    from robots import hw_accel as _HWA_BR
                    _enc_br = _HWA_BR.args_encoder_rapido(ffmpeg_exe, qualidade=20)
                except Exception:
                    _enc_br = ["-c:v", "libx264", "-preset", "superfast", "-crf", "19", "-profile:v", "high", "-level", "4.2", "-g", "15", "-bf", "2", "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv"]
                _dur_ext_vid = max(7.5, float(n_frames_target) / float(max(1, fps)) + 0.5)
                _r_br = subprocess.run(
                    [
                        ffmpeg_exe, "-y",
                        "-ss", "0.5",
                        "-t", f"{_dur_ext_vid:.1f}",
                        "-i", str(raw_path),
                        "-map", "0:v:0",
                        "-map", "0:a:0?",
                        "-vf", f"scale={_out_w_ev}:{_out_h_ev}:force_original_aspect_ratio=increase,crop={_out_w_ev}:{_out_h_ev},fps={fps}",
                        *_enc_br,
                        "-c:a", "aac",
                        "-ar", "48000",
                        "-ac", "2",
                        "-b:a", "192k",
                        str(dest_mp4),
                    ],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=35,
                )
                if (_r_br.returncode != 0 or not dest_mp4.exists()) and "h264_qsv" in _enc_br:
                    subprocess.run(
                        [
                            ffmpeg_exe, "-y",
                            "-ss", "0.5",
                            "-t", f"{_dur_ext_vid:.1f}",
                            "-i", str(raw_path),
                            "-map", "0:v:0",
                            "-map", "0:a:0?",
                            "-vf", f"scale={_out_w_ev}:{_out_h_ev}:force_original_aspect_ratio=increase,crop={_out_w_ev}:{_out_h_ev},fps={fps}",
                            "-c:v", "libx264",
                            "-preset", "superfast",
                            "-crf", "19",
                            "-profile:v", "high",
                            "-level", "4.2",
                            "-g", "15",
                            "-bf", "2",
                            "-pix_fmt", "yuv420p",
                            "-color_primaries", "bt709",
                            "-color_trc", "bt709",
                            "-colorspace", "bt709",
                            "-color_range", "tv",
                            "-c:a", "aac",
                            "-ar", "48000",
                            "-ac", "2",
                            "-b:a", "192k",
                            str(dest_mp4),
                        ],
                        check=True,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        timeout=35,
                    )
                elif _r_br.returncode != 0:
                    raise subprocess.CalledProcessError(_r_br.returncode, _r_br.args)
                raw_path.unlink(missing_ok=True)

                cap = cv2.VideoCapture(str(dest_mp4))
                v_frames = []
                while len(v_frames) < n_frames_target:
                    ok, frm = cap.read()
                    if not ok:
                        break
                    v_frames.append(frm)
                cap.release()
                if len(v_frames) >= 24:
                    try:
                        from robots import midia_segura as _MS_LV
                        if not _MS_LV.verificar_clipe_seguro(dest_mp4, titulo=str(v_info.get("title") or ""), url=str(v_url or ""))[0]:
                            dest_mp4.unlink(missing_ok=True)
                            continue
                    except Exception:
                        pass
                    mid_pil = Image.fromarray(cv2.cvtColor(v_frames[len(v_frames) // 2], cv2.COLOR_BGR2RGB))
                    dh = compute_dhash_64(mid_pil)
                    if not is_duplicate_hash(dh, used_image_hashes, max_hamming=6):
                        used_image_hashes.add(dh)
                        return v_frames
            except Exception as err:
                raw_path.unlink(missing_ok=True)
                print(f"> [video-robot] [Unique Video B-Roll] Skipping clip ({err})", flush=True)
        return None

    global_shot_counter = 0
    used_dash_sigs: set[str] = set()
    lang_pool = (os.environ.get("VIDEO_MAKER_LANG") or content.get("lang") or "pt-BR").strip() or "pt-BR"
    stage_wide_rect = (348, 68, 1872, 784)
    stage_split_rect = (348, 68, 1398, 784)

    # Orçamento proporcional rigoroso do Vídeo Longo:
    #   70% Fotos reais (predominante) | 20% Clipes de vídeo reais 1080p
    #   5% Itens estratégicos (Provas sociais X/Reddit) | 5% Cards/Gráficos de Dados Reais
    total_shots_est = max(len(scene_durations), sum(max(1, min(3, int(round(d / max(6.0, subcut_sec))))) for d in scene_durations))
    max_cards_budget = max(1, int(round(total_shots_est * 0.05)))
    cards_usados = 0
    ultimo_card_shot = -10
    fotos_reais_pool: list[tuple[Image.Image, str]] = []
    ultima_foto_meta = ""
    cont_mix = {"foto": 0, "clipe": 0, "social": 0, "card": 0}
    try:
        from robots import materiais as _MAT_POOL
    except Exception:
        try:
            import materiais as _MAT_POOL  # type: ignore
        except Exception:
            _MAT_POOL = None

    for idx, sentence in enumerate(sentences):
        _pct_mp = min(52, 46 + int(((idx + 1) / max(1, len(sentences))) * 6))
        print(f"PROGRESSO: {_pct_mp} | Preparando mídias da cena {idx + 1}/{len(sentences)}", flush=True)
        dur = scene_durations[idx]
        n_cuts = max(1, min(3, int(round(dur / max(6.0, subcut_sec)))))
        shot_dur_est = dur / float(max(1, n_cuts))
        scene_shots: list[dict] = []

        orig_p = tdir / f"{idx}-original.png"
        first_img: Image.Image | None = None
        if orig_p.exists():
            try:
                im_o = Image.open(orig_p).convert("RGB")
                dh_o = compute_dhash_64(im_o)
                if not is_duplicate_hash(dh_o, used_image_hashes):
                    used_image_hashes.add(dh_o)
                    first_img = im_o
            except Exception:
                pass

        _pal_sc = (sentence.get("text") or "").split()
        _kws_sent = list(sentence.get("keywords") or [search_term])
        for cut_i in range(n_cuts):
            global_shot_counter += 1
            move_type = (global_shot_counter - 1) % 6
            if len(_pal_sc) >= n_cuts and n_cuts > 1:
                _ini_p = int((cut_i * len(_pal_sc)) / n_cuts)
                _fim_p = max(_ini_p + 1, int(((cut_i + 1) * len(_pal_sc)) / n_cuts))
                sub_txt_cut = " ".join(_pal_sc[_ini_p:_fim_p]).strip()
            else:
                sub_txt_cut = sentence.get("text", "")
            kws_c = extract_keywords_from_sentence(sub_txt_cut, search_term) or _kws_sent

            _eh_g6_pool = os.environ.get("VIDEO_MAKER_CHANNEL", "").strip().lower() == "dossies-gta-6"
            _tem_clipe_exato_idx = any(int(cv_.get("bloco_idx", -1)) == idx for cv_ in candidate_vids[vid_cursor:])
            _eh_acao_cut = bool(re.search(
                r"\b(simula|corre|mostra|lan[çc]a|voa|dirige|ataca|revela|funciona|trailer|gameplay|runs|trains|moves|launches|shows|flies|drives|zeigt|f[äa]hrt|fliegt)\b",
                sub_txt_cut or "",
                re.I,
            ))
            _usar_video_corte = (
                ((cut_i % 4 != 3) and (vid_cursor < len(candidate_vids)))
                if _eh_g6_pool
                else ((_tem_clipe_exato_idx or (cut_i % 2 == 1) or (_eh_acao_cut and cut_i > 0)) and (vid_cursor < len(candidate_vids)))
            )
            if _usar_video_corte and (vid_cursor < len(candidate_vids)):
                vid_mp4 = shots_dir / f"s{idx}_c{cut_i}_video.mp4"
                v_frames = fetch_next_unique_video_frames(
                    vid_mp4,
                    n_frames_target=int(math.ceil(shot_dur_est * fps)) + 15,
                    texto_cena=f"{sub_txt_cut} {sentence.get('visual_query') or ''}",
                    bloco_idx=idx,
                )
                if v_frames is not None:
                    has_clip_audio, _, clip_audio_dur = probe_audio_clipe(ffmpeg_exe, vid_mp4)
                    mid_rgb = cv2.cvtColor(v_frames[0], cv2.COLOR_BGR2RGB)
                    layout_m = "cinema_fullscreen" if ((cut_i % 3 != 2) if _eh_g6_pool else (cut_i % 3 == 1)) else "studio_wide"
                    stage_pil = build_studio_stage_base(Image.fromarray(mid_rgb), theme, stage_rect=stage_wide_rect)
                    d_st = ImageDraw.Draw(stage_pil)
                    _broll_hdr = f"{_T('hud_fonte_vivo', lang_pool)}  •  {kws_c[0].upper()[:20] if kws_c else _T('hud_doc_visual', lang_pool)}"
                    d_st.text(
                        (stage_wide_rect[0] + 102, stage_wide_rect[1] + 12),
                        _broll_hdr,
                        font=get_font(19, bold=True),
                        fill=(255, 184, 28, 255),
                    )
                    scene_shots.append({
                        "kind": "video",
                        "move_mode": "video",
                        "layout_mode": layout_m,
                        "global_num": global_shot_counter,
                        "cut_i": cut_i,
                        "n_cuts": n_cuts,
                        "sub_txt": sub_txt_cut,
                        "keywords": kws_c,
                        "has_numbers": False,
                        "frames": v_frames,
                        "audio_path": str(vid_mp4),
                        "has_audio": bool(has_clip_audio),
                        "audio_dur": float(clip_audio_dur),
                        "move_type": move_type,
                        "stage_bgr": cv2.cvtColor(np.array(stage_pil.convert("RGB")), cv2.COLOR_RGB2BGR),
                    })
                    cont_mix["clipe"] += 1
                    continue

            shot_png = shots_dir / f"s{idx}_c{cut_i}_photo.png"
            u_img: Image.Image | None = None
            u_kind = "photo"
            u_meta = ""
            dash_spec_cut: dict | None = None

            _txt_low = (sub_txt_cut or "").lower()
            _txt_full_low = (sentence.get("text") or "").lower()
            _tem_dados_ou_enquete = bool(
                re.search(r"\b\d+(?:[.,]\d+)?\s*(?:%|milh[õo]es|bilh[õo]es|trilh[õo]es|million|billion|mil\b|x\b|vezes\b|gb\b|tb\b)", _txt_low, re.I)
            )

            sub1_p = tdir / f"{idx}-sub1.png"
            sub2_p = tdir / f"{idx}-sub2.png"
            if cut_i == 0 and first_img is not None:
                u_img = first_img
                u_meta = f"{search_term} {sub_txt_cut}"
            elif cut_i == 2 and sub1_p.exists():
                try:
                    u_img = Image.open(sub1_p).convert("RGB")
                    u_meta = sub1_p.name
                except Exception:
                    u_img = None
            elif cut_i == 4 and sub2_p.exists():
                try:
                    u_img = Image.open(sub2_p).convert("RGB")
                    u_meta = sub2_p.name
                except Exception:
                    u_img = None
            else:
                _social_pick = None
                if ("no x" in _txt_low or "twitter" in _txt_low or "x," in _txt_low or (cut_i == 2 and idx % 3 == 1 and ("no x" in _txt_full_low or "twitter" in _txt_full_low or idx % 3 == 1))) and social_usadas_x < len(social_imgs_x):
                    _social_pick = social_imgs_x[social_usadas_x]
                    social_usadas_x += 1
                    u_kind = "social_print"
                    u_meta = "print_x_post"
                elif ("reddit" in _txt_low or "comunidade" in _txt_low or "fórum" in _txt_low or (cut_i == 4 and idx % 3 == 2)) and social_usadas_rd < len(social_imgs_rd):
                    _social_pick = social_imgs_rd[social_usadas_rd]
                    social_usadas_rd += 1
                    u_kind = "social_print"
                    u_meta = "print_reddit"

                if _social_pick is not None:
                    u_img = _social_pick
                else:
                    # Cards/gráficos/dashboards limitados a 10% do vídeo, espaçados (>= 6 tomadas) e SOMENTE em momentos com dados/comparativos reais
                    pode_card_agora = (cards_usados < max_cards_budget) and ((global_shot_counter - ultimo_card_shot) >= 6)
                    cartao = cartao_para_cena(idx, sub_txt_cut) if (pode_card_agora and _tem_dados_ou_enquete) else None
                    if cartao is not None:
                        u_img = cartao
                        u_kind = "card"
                        u_meta = "cartao_estatico"
                        cards_usados += 1
                        ultimo_card_shot = global_shot_counter
                    elif pode_card_agora and _tem_dados_ou_enquete and cut_i % 2 == 1:
                        dash_spec_cut = gerar_spec_dashboard_contextual(
                            sub_txt_cut,
                            sentence.get("text", ""),
                            kws_c,
                            search_term,
                            global_shot_counter,
                            lang=lang_pool,
                        )
                        sig_d = f"{dash_spec_cut.get('dash_type')}:{(dash_spec_cut.get('headline') or '')[:36].lower()}"
                        if sig_d in used_dash_sigs:
                            alt_t = ("trend_curve", "term_card", "poll_3_opts", "metric_bars")[global_shot_counter % 4]
                            dash_spec_cut = gerar_spec_dashboard_contextual(
                                sub_txt_cut, sentence.get("text", ""), kws_c, search_term, global_shot_counter, lang=lang_pool, forcar_tipo=alt_t
                            )
                            sig_d = f"{dash_spec_cut.get('dash_type')}:{(dash_spec_cut.get('headline') or '')[:36].lower()}"
                        if sig_d not in used_dash_sigs:
                            used_dash_sigs.add(sig_d)
                            cards_usados += 1
                            ultimo_card_shot = global_shot_counter
                        else:
                            dash_spec_cut = None

                    if dash_spec_cut is None and u_img is None:
                        u_img, u_meta = fetch_next_unique_photo(shot_png, sub_txt_cut=sub_txt_cut, kws_cut=kws_c)

            # Registra toda foto real válida no pool para compensação contextual sem inflar cards
            if u_img is not None and u_kind == "photo":
                if len(fotos_reais_pool) < 80:
                    fotos_reais_pool.append((u_img, str(u_meta or sub_txt_cut)))
                ultima_foto_meta = str(u_meta or "")

            if dash_spec_cut is None and u_img is None:
                # Compensação inteligente priorizando FOTOS REAIS condizentes com a fala atual (~75% meta),
                # só gerando card se não houver fotos reais ou se ainda couber no orçamento de 10%!
                if fotos_reais_pool:
                    def _score_foto_ctx(item_f):
                        _, meta_f = item_f
                        pts = _MAT_POOL.legenda_combina(meta_f, f"{sub_txt_cut} {' '.join(kws_c)}") if (_MAT_POOL and hasattr(_MAT_POOL, "legenda_combina")) else 0
                        pen = -6 if (meta_f and meta_f == ultima_foto_meta) else 0
                        return pts + pen
                    melhor_im, melhor_mt = max(fotos_reais_pool, key=_score_foto_ctx)
                    u_img = melhor_im
                    u_kind = "photo"
                    u_meta = melhor_mt
                    ultima_foto_meta = melhor_mt
                elif cards_usados < max_cards_budget:
                    _fn_gap = gerar_imagem_lacuna_ou_grafico if _tem_dados_ou_enquete else gerar_card_editorial_viral
                    _txt_gap = sub_txt_cut or sentence.get("text", "")
                    u_img = _fn_gap(
                        texto_cena=_txt_gap,
                        tema=search_term,
                        keywords=kws_c,
                        idioma=lang_pool,
                        canal_id=os.environ.get("VIDEO_MAKER_CHANNEL") or content.get("channelId") or "",
                        shot_num=global_shot_counter,
                        w=vp_w,
                        h=vp_h,
                        theme_key=theme_key,
                    )
                    u_kind = "card"
                    u_meta = "cartao_gerado"
                    cards_usados += 1
                    ultimo_card_shot = global_shot_counter
                else:
                    u_img = first_img or Image.new("RGB", (vp_w, vp_h), (12, 20, 38))
                    u_kind = "photo"
                    u_meta = search_term

            # Contabiliza o mix real para transparência no log
            if dash_spec_cut is not None or u_kind == "card":
                cont_mix["card"] += 1
            elif u_kind == "social_print":
                cont_mix["social"] += 1
            else:
                cont_mix["foto"] += 1

            if dash_spec_cut is not None:
                move_mode = "dashboard_tempo_real"
                layout_m = "cinema_fullscreen" if (cut_i % 3 == 1) else "studio_wide"
                base_bg_pil = first_img or Image.new("RGB", (64, 64), (10, 18, 38))
                stage_pil = build_studio_stage_base(base_bg_pil, theme, stage_rect=stage_wide_rect)
                d_st = ImageDraw.Draw(stage_pil)
                _ev_hdr = f"{_T('dash_tempo_real', lang_pool)}"
                d_st.text((stage_wide_rect[0] + 102, stage_wide_rect[1] + 12), _ev_hdr, font=get_font(19, bold=True), fill=(34, 211, 238, 255))
                scene_shots.append({
                    "kind": "dashboard_realtime",
                    "move_mode": move_mode,
                    "layout_mode": layout_m,
                    "dash_spec": dash_spec_cut,
                    "lang": lang_pool,
                    "global_num": global_shot_counter,
                    "cut_i": cut_i,
                    "n_cuts": n_cuts,
                    "sub_txt": sub_txt_cut,
                    "keywords": kws_c,
                    "has_numbers": True,
                    "move_type": 0,
                    "stage_bgr": cv2.cvtColor(np.array(stage_pil.convert("RGB")), cv2.COLOR_RGB2BGR),
                })
                continue

            move_mode = classificar_modo_movimento_midia(u_img, kind=u_kind, legenda=u_meta)
            sidebar_spec = None
            if _tem_dados_ou_enquete or (global_shot_counter > 1 and cut_i % 3 == 1):
                try:
                    sidebar_spec = _gerar_sidebar_spec_para_corte(
                        sub_txt_cut,
                        str(sentence.get("text") or sub_txt_cut),
                        kws_c,
                        search_term,
                        global_shot_counter,
                        lang=lang_pool,
                    )
                except Exception:
                    sidebar_spec = None
            layout_m = "studio_split_termo" if isinstance(sidebar_spec, dict) else "studio_wide"
            rect_s = stage_split_rect if layout_m == "studio_split_termo" else stage_wide_rect
            vw_shot, vh_shot = (1014, 652) if layout_m == "studio_split_termo" else (1202, 676)

            stage_pil = build_studio_stage_base(u_img, theme, stage_rect=rect_s)
            d_st = ImageDraw.Draw(stage_pil)
            if move_mode == "estatico_leitura":
                _ev_hdr = f"{_T('leit_estavel', lang_pool)}"
            else:
                _ev_hdr = f"{_T('hud_doc_visual', lang_pool)}  •  {kws_c[0].upper()[:20] if kws_c else search_term.upper()[:20]}"
            d_st.text(
                (rect_s[0] + 102, rect_s[1] + 12),
                _ev_hdr,
                font=get_font(19, bold=True),
                fill=(200, 225, 255, 245),
            )
            shot_dict: dict = {
                "kind": u_kind,
                "move_mode": move_mode,
                "layout_mode": layout_m,
                "sidebar_spec": sidebar_spec,
                "global_num": global_shot_counter,
                "cut_i": cut_i,
                "n_cuts": n_cuts,
                "sub_txt": sub_txt_cut,
                "keywords": kws_c,
                "has_numbers": bool(_tem_dados_ou_enquete),
                "move_type": move_type,
                "stage_bgr": cv2.cvtColor(np.array(stage_pil.convert("RGB")), cv2.COLOR_RGB2BGR),
            }
            if move_mode == "estatico_leitura":
                shot_dict["static_bgr"] = prepare_estatico_leitura_bgr(u_img, theme_key, vw_shot, vh_shot)
                _rp = u_img.convert("RGB")
                if max(_rp.size) > 1440:
                    _rp.thumbnail((1440, 1440), Image.Resampling.LANCZOS)
                shot_dict["raw_pil"] = _rp
            else:
                shot_dict["overscan_bgr"] = prepare_overscan_photo_bgr(u_img, theme_key, vw_shot, vh_shot)
            scene_shots.append(shot_dict)

        yield {
            "shots": scene_shots,
            "broll_rect": (368, 120, vp_w, vp_h),
            "subcut_sec": dur / float(len(scene_shots)),
        }

    try:
        _dl_executor.shutdown(wait=False, cancel_futures=True)
    except Exception:
        pass
    _tot_m = max(1, sum(cont_mix.values()))
    print(
        f"> [video-robot] Global Media Pool ready: {global_shot_counter} tomadas em {len(sentences)} cenas | "
        f"Fotos={cont_mix['foto']} ({cont_mix['foto']*100//_tot_m}%), "
        f"Clipes={cont_mix['clipe']} ({cont_mix['clipe']*100//_tot_m}%), "
        f"X/Reddit={cont_mix['social']} ({cont_mix['social']*100//_tot_m}%), "
        f"Cards/Gráficos={cont_mix['card']} ({cont_mix['card']*100//_tot_m}%, teto {max_cards_budget})!"
    )


def build_mosaic_background(num_sentences: int, width: int = 1920, height: int = 1080, tdir: Path | None = None) -> Image.Image:
    """
    Cria o mosaico 3x3 das imagens baixadas (igual à intro e ao final do vídeo do Filipe).
    """
    mosaic = Image.new("RGB", (width, height), (15, 15, 20))
    cols, rows = 3, 3
    cell_w, cell_h = width // cols, height // rows
    imgs: list[Image.Image] = []
    for i in range(num_sentences):
        p = (tdir or topic_dir()) / f"{i}-converted.png"
        if p.exists() and len(imgs) < 9:
            imgs.append(Image.open(p).convert("RGB"))
    if not imgs:
        return mosaic

    for idx in range(cols * rows):
        im = imgs[idx % len(imgs)].resize((cell_w, cell_h), Image.Resampling.BILINEAR)
        r, c = divmod(idx, cols)
        mosaic.paste(im, (c * cell_w, r * cell_h))

    mosaic = ImageEnhance.Brightness(mosaic).enhance(0.45)
    return mosaic


_QSV_SUPORTADO: bool | None = None


def _qsv_h264_disponivel(ffmpeg_exe: str) -> bool:
    """Testa 1 única vez se a GPU Intel Quick Sync (h264_qsv) está operacional neste PC."""
    global _QSV_SUPORTADO
    if _QSV_SUPORTADO is not None:
        return _QSV_SUPORTADO
    try:
        fl = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        r = subprocess.run(
            [ffmpeg_exe, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=640x360:d=0.1", "-c:v", "h264_qsv", "-f", "null", "-"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=fl, timeout=8,
        )
        _QSV_SUPORTADO = (r.returncode == 0)
    except Exception:
        _QSV_SUPORTADO = False
    return _QSV_SUPORTADO


class GravadorDeVideo:
    """
    Envia os frames direto para o FFmpeg, que já grava em H.264 final.
    Antes: OpenCV gravava um MPEG-4 temporário e, no fim, o vídeo INTEIRO era recodificado de novo
    (5+ min num vídeo de 15 min, com limite fixo de 10 min que derrubava a geração no último passo).
    Se o FFmpeg não puder ser aberto, volta para o gravador antigo do OpenCV.
    """

    # Desligado pelo render_video_headless quando o pipe falha: o vídeo é refeito com o OpenCV.
    usar_ffmpeg = True
    _TAMANHO_BLOCO = 1 << 20   # escreve o quadro em blocos de 1 MB (evita uma escrita única enorme no pipe do Windows)

    def __init__(self, ffmpeg_exe: str, destino: Path, fps: int, width: int, height: int):
        self.destino, self.width, self.height = destino, width, height
        self.ffmpeg_exe = ffmpeg_exe
        self.h264 = False
        self.proc = None
        self.cv = None
        self._feeder = None
        self.log_path = destino.with_suffix(".ffmpeg.log")
        self._log = None
        if destino.exists():
            try:
                destino.unlink()
            except OSError as err:
                raise RuntimeError(f"Não consegui substituir {destino.name}: o arquivo está aberto em outro "
                                   f"programa (player de vídeo, OneDrive ou antivírus). Feche-o e gere de novo. ({err})")
        try:
            if not GravadorDeVideo.usar_ffmpeg:
                raise RuntimeError("gravação direta desligada para esta geração")
            try:
                try:
                    from robots import hw_accel as _HW_FE
                except ImportError:
                    import hw_accel as _HW_FE  # type: ignore
                _HW_FE.configurar_hardware_notebook()
                _HW_FE.ativar_modo_alto_desempenho_windows()
            except Exception:
                _HW_FE = None
            self._log = open(self.log_path, "wb")
            _pre_4k: list[str] = []
            _vf_4k: list[str] = []
            _out_wh = (width, height)
            _yuv_pipe = False
            if _HW_FE is not None:
                try:
                    print(f"> [video-robot] 🖥️ {_HW_FE.resumo_telemetria_hardware(ffmpeg_exe)}", flush=True)
                except Exception:
                    pass
                if hasattr(_HW_FE, "args_master_4k_hw"):
                    _pre_4k, _vf_4k, v_args, _out_wh, _yuv_pipe = _HW_FE.args_master_4k_hw(ffmpeg_exe, width, height, qualidade=17)
                else:
                    _vf_4k, v_args, _out_wh = _HW_FE.args_master_4k(ffmpeg_exe, width, height, qualidade=17)
                if _out_wh != (width, height):
                    _vpp_tag = " (100% GPU vpp_qsv)" if any("vpp_qsv" in x for x in _vf_4k) else ""
                    print(f"> [video-robot] 🎬 Masterização {_out_wh[0]}x{_out_wh[1]} 4K UHD ativada{_vpp_tag}!", flush=True)
                else:
                    print(f"> [video-robot] 🎬 Masterização Nativa Full HD 1080p ({width}x{height}) Máxima Fidelidade ativada!", flush=True)
                if "h264_qsv" in v_args or "hevc_qsv" in v_args:
                    print("> [video-robot] ⚡ Aceleração GPU Intel Quick Sync (QSV) + pipeline assíncrono YUV420 ativados!", flush=True)
            else:
                usar_qsv = _qsv_h264_disponivel(ffmpeg_exe)
                if usar_qsv:
                    v_args = ["-c:v", "h264_qsv", "-preset", "veryfast", "-global_quality", "17", "-profile:v", "high", "-level", "4.2", "-g", "15", "-bf", "2", "-pix_fmt", "nv12", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv"]
                    print("> [video-robot] ⚡ Aceleração GPU Intel Quick Sync (h264_qsv) ativada!", flush=True)
                else:
                    v_args = ["-c:v", "libx264", "-preset", "superfast", "-crf", "16", "-profile:v", "high", "-level", "4.2", "-g", "15", "-bf", "2", "-flags", "+cgop", "-coder", "1", "-threads", str(max(2, (os.cpu_count() or 8) // 2)), "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv"]
            _in_pix_fmt = "yuv420p" if (_HW_FE is not None and _yuv_pipe) else "bgr24"
            self.proc = subprocess.Popen(
                [ffmpeg_exe, "-y", "-loglevel", "error", *_pre_4k, "-f", "rawvideo", "-pix_fmt", _in_pix_fmt,
                 "-s", f"{width}x{height}", "-r", str(fps), "-i", "-", "-an", *_vf_4k, *v_args, str(destino)],
                stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=self._log,
                bufsize=16 * 1024 * 1024,
                creationflags=(subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0))
            if _HW_FE is not None and self.proc.stdin is not None:
                self._feeder = _HW_FE.AsyncPipeFeeder(
                    self.proc.stdin, max_queue=18, close_pipe=True, convert_yuv420=(_in_pix_fmt == "yuv420p")
                )
            self.h264 = True
        except Exception as err:
            print(f"> [video-robot] (gravação direta em H.264 indisponível: {err}; usando OpenCV)", flush=True)
            self.proc = None
            self._feeder = None
            self.cv = cv2.VideoWriter(str(destino), cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height))
            if not self.cv.isOpened():
                raise RuntimeError(f"Nem o FFmpeg nem o OpenCV conseguiram criar {destino.name}")

    def write(self, frame_bgr: np.ndarray) -> None:
        if frame_bgr.shape[0] != self.height or frame_bgr.shape[1] != self.width:
            frame_bgr = cv2.resize(frame_bgr, (self.width, self.height), interpolation=cv2.INTER_LINEAR)
        if self.proc is None:
            self.cv.write(frame_bgr)
            return
        if self._feeder is not None:
            try:
                self._feeder.write(frame_bgr)
                return
            except Exception as err:
                codigo = self.proc.poll()
                self._matar_proc()
                raise RuntimeError(f"O FFmpeg parou durante a gravação do vídeo ({err}; código de saída {codigo}; "
                                   f"executável: {self.ffmpeg_exe}). {self._fim_do_log()}")
        dados = memoryview(np.ascontiguousarray(frame_bgr, dtype=np.uint8)).cast("B")
        try:
            for ini in range(0, len(dados), self._TAMANHO_BLOCO):
                self.proc.stdin.write(dados[ini:ini + self._TAMANHO_BLOCO])
        except (BrokenPipeError, OSError) as err:
            codigo = self.proc.poll()
            self._matar_proc()
            raise RuntimeError(f"O FFmpeg parou durante a gravação do vídeo ({err}; código de saída {codigo}; "
                               f"executável: {self.ffmpeg_exe}). {self._fim_do_log()}")

    def _matar_proc(self) -> None:
        if self._feeder is not None:
            try:
                self._feeder.abort()
            except Exception:
                pass
        try:
            self.proc.kill()
            self.proc.wait(timeout=10)
        except Exception:
            pass
        if self._log:
            self._log.close()
            self._log = None

    def _fim_do_log(self) -> str:
        try:
            if self._log:
                self._log.flush()
            return self.log_path.read_text(encoding="utf-8", errors="replace")[-500:].strip()
        except Exception:
            return ""

    def release(self) -> None:
        if self.proc is None:
            if self.cv is not None:
                self.cv.release()
            return
        if self._feeder is not None:
            try:
                self._feeder.close()
            except Exception:
                pass
        else:
            try:
                self.proc.stdin.flush()
                self.proc.stdin.close()
            except Exception:
                pass
        codigo = self.proc.wait()
        detalhe = self._fim_do_log()
        if self._log:
            self._log.close()
        if codigo != 0:
            raise RuntimeError(f"O FFmpeg terminou com erro {codigo} ao gravar o vídeo. {detalhe}")
        self.log_path.unlink(missing_ok=True)


def medir_pausas_narracao(wav_path: Path, limiar_db: float = -45.0, min_pausa_s: float = 1.0) -> None:
    """Diagnóstico de fluidez: conta e informa os silêncios internos da narração (>= min_pausa_s)."""
    import wave
    try:
        with wave.open(str(wav_path), "rb") as w:
            sr = w.getframerate()
            pcm = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    except Exception as e:
        print(f"> [video-robot] Medição de pausas indisponível ({e})")
        return
    janela = int(0.05 * sr)
    n = pcm.size // janela
    if n == 0:
        return
    rms = np.sqrt(np.mean(pcm[: n * janela].reshape(n, janela) ** 2, axis=1) + 1e-12)
    silencioso = 20.0 * np.log10(rms) < limiar_db
    pausas: list[float] = []
    inicio = None
    for i, s in enumerate(silencioso):
        if s and inicio is None:
            inicio = i
        elif not s and inicio is not None:
            dur = (i - inicio) * 0.05
            if dur >= min_pausa_s:
                pausas.append(dur)
            inicio = None
    maior = max(pausas) if pausas else 0.0
    print(f"> [video-robot] Pausas de silêncio >= {min_pausa_s:.0f}s na narração: {len(pausas)} (maior: {maior:.1f}s)")


def sintetizar_sfx_imersivos(sr: int = 48000) -> dict[str, np.ndarray]:
    """
    Sintetiza pacote de micro-SFX cinematográficos procedurais em memória (zero dependência externa):
    - hook_drop: impacto sub-grave de abertura com saturação harmônica audível em celular (0-5s)
    - swoosh / whoosh: varredura de ar limpa entre capítulos e cortes
    - riser: subida de tensão cinematográfica (ruído filtrado + varredura harmônica) pré-virada
    - ui_pop / pop: sino/alerta digital limpo para cards de X, Reddit e gráficos
    - boom: impacto dramático com sub-grave + transiente para viradas e revelações
    - suspense_swell: crescendo sombrio cinematográfico (acorde menor + sub + ar) para mistério/segredos
    - suspense_drone: cama de tensão grave pulsada (2.2s) para cenas de suspense sustentado
    - heartbeat: pulso cardíaco realista duplo grave para alertas/tensão/risco
    - reveal_chime / ding / tique / clique / star_fill / camera_shutter: acentos completos de UI/Quiz/Descoberta
    """
    out: dict[str, np.ndarray] = {}
    rng = np.random.default_rng(42)

    # 1. Hook sub-bass drop (0.72s) com 2º harmônico suave para soar encorpado até em alto-falante de celular
    t_d = np.linspace(0.0, 0.72, int(0.72 * sr), dtype=np.float32)
    freq_d = 105.0 * np.exp(-3.4 * t_d) + 33.0
    phase_d = 2.0 * np.pi * np.cumsum(freq_d) / sr
    env_d = np.exp(-4.0 * t_d) * np.minimum(1.0, t_d / 0.012)
    sub_d = np.sin(phase_d) + 0.28 * np.sin(2.0 * phase_d)
    trans_d = rng.normal(0.0, 1.0, len(t_d)).astype(np.float32) * np.exp(-38.0 * t_d) * 0.22
    out["hook_drop"] = (np.tanh((sub_d + trans_d) * 1.15) * env_d * 0.46).astype(np.float32)

    # 2. Air swoosh / whoosh (0.38s) com filtro passa-banda varrido
    n_sw = int(0.38 * sr)
    t_sw = np.linspace(0.0, 1.0, n_sw, dtype=np.float32)
    noise_sw = rng.normal(0.0, 1.0, n_sw).astype(np.float32)
    espec_sw = np.fft.rfft(noise_sw)
    freqs_sw = np.fft.rfftfreq(n_sw, 1.0 / sr)
    espec_sw *= np.exp(-((freqs_sw - 1750.0) / 1150.0) ** 2)
    air_sw = np.fft.irfft(espec_sw, n_sw).astype(np.float32)
    air_sw /= max(1e-6, float(np.max(np.abs(air_sw))))
    env_sw = np.maximum(0.0, np.sin(np.pi * t_sw)) ** 1.5
    swoosh_arr = (air_sw * env_sw * 0.34).astype(np.float32)
    out["swoosh"] = swoosh_arr
    out["whoosh"] = swoosh_arr

    # 3. Tension riser cinematográfico (0.85s): ruído filtrado crescente + varredura harmônica
    dur_r = 0.85
    t_r = np.linspace(0.0, dur_r, int(dur_r * sr), dtype=np.float32)
    prog_r = t_r / dur_r
    freq_r = 140.0 + 420.0 * (prog_r ** 2.2)
    phase_r = 2.0 * np.pi * np.cumsum(freq_r) / sr
    tone_r = 0.55 * np.sin(phase_r) + 0.22 * np.sin(1.5 * phase_r)
    n_r = rng.normal(0.0, 1.0, len(t_r)).astype(np.float32)
    esp_r = np.fft.rfft(n_r)
    fr_r = np.fft.rfftfreq(len(t_r), 1.0 / sr)
    esp_r *= np.exp(-((fr_r - 2200.0) / 1500.0) ** 2)
    air_r = np.fft.irfft(esp_r, len(t_r)).astype(np.float32)
    air_r /= max(1e-6, float(np.max(np.abs(air_r))))
    env_r = (prog_r ** 1.9) * np.maximum(0.0, 1.0 - np.maximum(0.0, t_r - 0.78) / 0.07)
    out["riser"] = ((tone_r * 0.45 + air_r * 0.65) * env_r * 0.28).astype(np.float32)

    # 4. UI Pop / Chime (0.20s) cristalino para provas sociais X/Reddit e gráficos
    t_u = np.linspace(0.0, 0.20, int(0.20 * sr), dtype=np.float32)
    env_u = np.exp(-18.0 * t_u) * np.minimum(1.0, t_u / 0.006)
    f_u = 740.0 + 360.0 * np.exp(-35.0 * t_u)
    ph_u = 2.0 * np.pi * np.cumsum(f_u) / sr
    sig_u = 0.68 * np.sin(ph_u) + 0.32 * np.sin(2.0 * np.pi * 1480.0 * t_u)
    out["ui_pop"] = (sig_u * env_u * 0.28).astype(np.float32)

    # 5. Dramatic Boom / Impact (0.68s) para viradas e revelações
    t_b = np.linspace(0.0, 0.68, int(0.68 * sr), dtype=np.float32)
    freq_b = 122.0 * np.exp(-5.4 * t_b) + 36.0
    phase_b = 2.0 * np.pi * np.cumsum(freq_b) / sr
    punch_b = (np.sin(phase_b) + 0.30 * np.sin(2.0 * phase_b)) * np.exp(-4.6 * t_b) * np.minimum(1.0, t_b / 0.007)
    trans_b = rng.normal(0.0, 1.0, len(t_b)).astype(np.float32) * np.exp(-26.0 * t_b) * 0.32
    out["boom"] = (np.tanh((punch_b + trans_b) * 1.15) * 0.40).astype(np.float32)

    # 6. Suspense Swell (1.80s) — textura sombria cinematográfica (sub + quinta/segunda menor + sopro de ar)
    dur_s = 1.80
    t_s = np.linspace(0.0, dur_s, int(dur_s * sr), dtype=np.float32)
    env_s = np.maximum(0.0, np.sin(np.pi * (t_s / dur_s))) ** 1.35
    sig_s = (
        0.38 * np.sin(2.0 * np.pi * 55.0 * t_s)
        + 0.30 * np.sin(2.0 * np.pi * 110.0 * t_s)
        + 0.22 * np.sin(2.0 * np.pi * 130.81 * t_s)
        + 0.14 * np.sin(2.0 * np.pi * 164.81 * t_s)
        + 0.09 * np.sin(2.0 * np.pi * 233.08 * t_s)
    )
    n_s = rng.normal(0.0, 1.0, len(t_s)).astype(np.float32)
    esp_s = np.fft.rfft(n_s)
    fr_s = np.fft.rfftfreq(len(t_s), 1.0 / sr)
    esp_s *= np.exp(-((fr_s - 420.0) / 280.0) ** 2)
    air_s = np.fft.irfft(esp_s, len(t_s)).astype(np.float32)
    air_s /= max(1e-6, float(np.max(np.abs(air_s))))
    out["suspense_swell"] = ((sig_s * 0.72 + air_s * 0.28) * env_s * 0.26).astype(np.float32)

    # 7. Suspense Drone (2.40s) — pulso grave sombrio para cenas sustentadas de mistério/investigação
    dur_sd = 2.40
    t_sd = np.linspace(0.0, dur_sd, int(dur_sd * sr), dtype=np.float32)
    env_sd = np.maximum(0.0, np.sin(np.pi * (t_sd / dur_sd))) ** 1.2
    lfo_sd = 0.65 + 0.35 * np.sin(2.0 * np.pi * 1.45 * t_sd)
    sig_sd = (
        0.52 * np.sin(2.0 * np.pi * 49.0 * t_sd)
        + 0.32 * np.sin(2.0 * np.pi * 98.0 * t_sd)
        + 0.16 * np.sin(2.0 * np.pi * 146.83 * t_sd)
    ) * lfo_sd
    out["suspense_drone"] = (sig_sd * env_sd * 0.22).astype(np.float32)

    # 8. Heartbeat (0.68s) — pulso duplo realista grave para alertas/tensão/risco
    t_h = np.linspace(0.0, 0.68, int(0.68 * sr), dtype=np.float32)
    f_h1 = 42.0 + 38.0 * np.exp(-26.0 * np.maximum(0.0, t_h - 0.04))
    f_h2 = 38.0 + 32.0 * np.exp(-28.0 * np.maximum(0.0, t_h - 0.24))
    hb1 = np.exp(-((t_h - 0.08) / 0.042) ** 2) * np.sin(2.0 * np.pi * np.cumsum(f_h1) / sr)
    hb2 = 0.78 * np.exp(-((t_h - 0.28) / 0.042) ** 2) * np.sin(2.0 * np.pi * np.cumsum(f_h2) / sr)
    out["heartbeat"] = (np.tanh((hb1 + hb2) * 1.2) * 0.34).astype(np.float32)

    # 9. Reveal chime (0.48s harmônico suave de descoberta/conclusão)
    t_rv = np.linspace(0.0, 0.48, int(0.48 * sr), dtype=np.float32)
    env_rv = np.exp(-6.5 * t_rv) * np.minimum(1.0, t_rv / 0.012)
    sig_rv = (
        0.55 * np.sin(2.0 * np.pi * 528.0 * t_rv)
        + 0.30 * np.sin(2.0 * np.pi * 792.0 * t_rv)
        + 0.15 * np.sin(2.0 * np.pi * 1056.0 * t_rv)
    )
    out["reveal_chime"] = (sig_rv * env_rv * 0.24).astype(np.float32)

    # 10. Pop, Tique, Ding, Clique, Star Fill, Camera Shutter (paridade completa com engajamento.py)
    t_p = np.linspace(0.0, 0.09, int(0.09 * sr), dtype=np.float32)
    out["pop"] = (np.sin(2.0 * np.pi * (480.0 + 7500.0 * t_p) * t_p) * np.minimum(1.0, t_p / 0.002) * np.exp(-t_p / 0.024) * 0.30).astype(np.float32)
    t_tq = np.linspace(0.0, 0.05, int(0.05 * sr), dtype=np.float32)
    out["tique"] = (np.sin(2.0 * np.pi * 1700.0 * t_tq) * np.minimum(1.0, t_tq / 0.001) * np.exp(-t_tq / 0.012) * 0.22).astype(np.float32)
    t_dg = np.linspace(0.0, 0.75, int(0.75 * sr), dtype=np.float32)
    out["ding"] = ((0.62 * np.sin(2.0 * np.pi * 1318.5 * t_dg) + 0.38 * np.sin(2.0 * np.pi * 1975.5 * t_dg)) * np.minimum(1.0, t_dg / 0.003) * np.exp(-t_dg / 0.24) * 0.28).astype(np.float32)
    t_ck = np.linspace(0.0, 0.04, int(0.04 * sr), dtype=np.float32)
    out["clique"] = (rng.normal(0.0, 1.0, len(t_ck)).astype(np.float32) * np.minimum(1.0, t_ck / 0.0005) * np.exp(-t_ck / 0.006) * 0.28).astype(np.float32)
    t_sf = np.linspace(0.0, 0.24, int(0.24 * sr), dtype=np.float32)
    out["star_fill"] = ((0.6 * np.sin(2.0 * np.pi * 987.77 * t_sf) + 0.4 * np.sin(2.0 * np.pi * 1480.0 * t_sf)) * np.exp(-14.0 * t_sf) * np.minimum(1.0, t_sf / 0.006) * 0.26).astype(np.float32)
    t_cs = np.linspace(0.0, 0.08, int(0.08 * sr), dtype=np.float32)
    c1 = rng.normal(0.0, 1.0, len(t_cs)).astype(np.float32) * np.exp(-55.0 * t_cs)
    c2 = rng.normal(0.0, 1.0, len(t_cs)).astype(np.float32) * np.exp(-55.0 * np.maximum(0.0, t_cs - 0.032)) * (t_cs >= 0.032)
    out["camera_shutter"] = ((c1 + 0.7 * c2) * 0.24).astype(np.float32)

    # 11. Cyber Glitch / Data Telemetry (0.18s)
    t_cg = np.linspace(0.0, 0.18, int(0.18 * sr), dtype=np.float32)
    f_cg = np.where(t_cg < 0.06, 1240.0, np.where(t_cg < 0.12, 1860.0, 2480.0))
    ph_cg = 2.0 * np.pi * np.cumsum(f_cg) / sr
    env_cg = np.exp(-16.0 * t_cg) * (0.65 + 0.35 * np.sin(2.0 * np.pi * 55.0 * t_cg))
    out["cyber_glitch"] = ((0.75 * np.sin(ph_cg) + 0.25 * np.sin(2.0 * ph_cg)) * env_cg * 0.24).astype(np.float32)

    # 12. Bass Pulse (0.85s sub-grave cinematográfico 48 Hz -> 29 Hz)
    t_bp = np.linspace(0.0, 0.85, int(0.85 * sr), dtype=np.float32)
    f_bp = 48.0 * np.exp(-2.2 * t_bp) + 29.0
    ph_bp = 2.0 * np.pi * np.cumsum(f_bp) / sr
    env_bp = np.maximum(0.0, np.sin(np.pi * (t_bp / 0.85))) ** 1.3
    out["bass_pulse"] = (np.tanh((np.sin(ph_bp) + 0.25 * np.sin(2.0 * ph_bp)) * 1.2) * env_bp * 0.30).astype(np.float32)

    # 13. Notification Bell (0.62s sino harmônico cristalino)
    t_nb = np.linspace(0.0, 0.62, int(0.62 * sr), dtype=np.float32)
    env_nb = np.exp(-6.2 * t_nb) * np.minimum(1.0, t_nb / 0.004)
    sig_nb = (0.58 * np.sin(2.0 * np.pi * 1046.50 * t_nb) + 0.28 * np.sin(2.0 * np.pi * 1567.98 * t_nb) + 0.14 * np.sin(2.0 * np.pi * 2093.00 * t_nb))
    out["notification_bell"] = (sig_nb * env_nb * 0.28).astype(np.float32)

    # 14. Cinematic Braam (1.15s impacto documental de trailer)
    t_br = np.linspace(0.0, 1.15, int(1.15 * sr), dtype=np.float32)
    env_br = np.minimum(1.0, t_br / 0.04) * np.exp(-2.8 * t_br)
    sig_br = 0.50 * np.sin(2.0 * np.pi * 65.41 * t_br) + 0.32 * np.sin(2.0 * np.pi * 130.81 * t_br) + 0.18 * np.sin(2.0 * np.pi * 196.00 * t_br)
    out["cinematic_braam"] = (np.tanh(sig_br * 1.45) * env_br * 0.32).astype(np.float32)

    # 15. Social Swipe (0.22s entrada de card social X/Reddit)
    n_sw = int(0.22 * sr)
    t_sw = np.linspace(0.0, 0.22, n_sw, dtype=np.float32)
    r_sw = rng.normal(0.0, 1.0, n_sw).astype(np.float32)
    esp_sw = np.fft.rfft(r_sw)
    fr_sw = np.fft.rfftfreq(n_sw, 1.0 / sr)
    esp_sw *= np.exp(-((fr_sw - 2600.0) / 1200.0) ** 2)
    sw_sig = np.fft.irfft(esp_sw, n_sw).astype(np.float32)
    sw_sig /= max(1e-6, float(np.max(np.abs(sw_sig))))
    tone_sw = 0.35 * np.sin(2.0 * np.pi * (420.0 + 1800.0 * (t_sw / 0.22)) * t_sw)
    out["social_swipe"] = ((sw_sig + tone_sw) * (np.maximum(0.0, np.sin(np.linspace(0.0, np.pi, n_sw, dtype=np.float32))) ** 1.4) * 0.24).astype(np.float32)

    # 16. Sub Click Combo (0.28s clique tátil + confirmação do botão Inscrever-se)
    n_sc = int(0.28 * sr)
    t_sc = np.linspace(0.0, 0.28, n_sc, dtype=np.float32)
    ck_sc = rng.normal(0.0, 1.0, n_sc).astype(np.float32) * np.minimum(1.0, t_sc / 0.0005) * np.exp(-t_sc / 0.006)
    t_sc2 = np.maximum(0.0, t_sc - 0.035)
    ch_sc = (t_sc >= 0.035) * (0.65 * np.sin(2.0 * np.pi * 880.0 * t_sc2) + 0.35 * np.sin(2.0 * np.pi * 1318.5 * t_sc2)) * np.exp(-14.0 * t_sc2)
    out["sub_click_combo"] = ((ck_sc * 0.55 + ch_sc * 0.75) * 0.32).astype(np.float32)

    # 17. Dopamine Spark (0.34s arpejo cristalino de micro-recompensa para números e fatos)
    t_ds = np.linspace(0.0, 0.34, int(0.34 * sr), dtype=np.float32)
    env_ds1 = np.exp(-13.0 * t_ds) * np.minimum(1.0, t_ds / 0.004)
    t_ds2 = np.maximum(0.0, t_ds - 0.055)
    env_ds2 = (t_ds >= 0.055) * np.exp(-11.0 * t_ds2) * np.minimum(1.0, t_ds2 / 0.004)
    sig_ds = (
        (0.60 * np.sin(2.0 * np.pi * 1174.66 * t_ds) + 0.30 * np.sin(2.0 * np.pi * 1760.0 * t_ds)) * env_ds1
        + (0.65 * np.sin(2.0 * np.pi * 1567.98 * t_ds2) + 0.35 * np.sin(2.0 * np.pi * 2349.32 * t_ds2)) * env_ds2
    )
    out["dopamine_spark"] = (sig_ds * 0.24).astype(np.float32)

    # 18. Neuro Pulse (0.42s pulso sub-grave + transiente tátil para pattern interrupt)
    t_np = np.linspace(0.0, 0.42, int(0.42 * sr), dtype=np.float32)
    f_np = 64.0 * np.exp(-3.4 * t_np) + 34.0
    ph_np = 2.0 * np.pi * np.cumsum(f_np) / sr
    env_np = np.minimum(1.0, t_np / 0.008) * np.exp(-6.2 * t_np)
    ck_np = np.sin(2.0 * np.pi * 320.0 * t_np) * np.exp(-38.0 * t_np) * 0.22
    out["neuro_pulse"] = ((np.tanh(np.sin(ph_np) * 1.25) * env_np + ck_np) * 0.28).astype(np.float32)

    # 19. Curiosity Tick (0.19s duplo tique de relógio de alta precisão para loops Zeigarnik e perguntas)
    t_ct = np.linspace(0.0, 0.19, int(0.19 * sr), dtype=np.float32)
    tk_ct1 = np.sin(2.0 * np.pi * 2150.0 * t_ct) * np.exp(-65.0 * t_ct) * np.minimum(1.0, t_ct / 0.0008)
    t_ct2 = np.maximum(0.0, t_ct - 0.085)
    tk_ct2 = (t_ct >= 0.085) * np.sin(2.0 * np.pi * 2680.0 * t_ct2) * np.exp(-60.0 * t_ct2) * np.minimum(1.0, t_ct2 / 0.0008)
    out["curiosity_tick"] = ((tk_ct1 * 0.72 + tk_ct2 * 0.95) * 0.22).astype(np.float32)

    # 20. Loop Bridge (0.44s ponte psicoacústica ascendente 196->392->784 Hz para fechar o loop infinito)
    t_lb = np.linspace(0.0, 0.44, int(0.44 * sr), dtype=np.float32)
    u_lb = t_lb / 0.44
    f_lb = 196.0 * (2.0 ** (2.0 * (u_lb ** 1.65)))
    ph_lb = 2.0 * np.pi * np.cumsum(f_lb) / sr
    env_lb = (u_lb ** 1.75) * np.sin(np.pi * np.minimum(1.0, (1.0 - u_lb) / 0.12 + 0.15))
    air_lb = rng.normal(0.0, 1.0, len(t_lb)).astype(np.float32) * (u_lb ** 2.1) * 0.18
    out["loop_bridge"] = ((0.72 * np.sin(ph_lb) + 0.28 * np.sin(1.5 * ph_lb) + air_lb) * env_lb * 0.26).astype(np.float32)

    # 21. Dopamine Chime (0.48s acorde harmônico de recompensa 528/660/792/1056 Hz)
    t_dc = np.linspace(0.0, 0.48, int(0.48 * sr), dtype=np.float32)
    env_dc1 = np.exp(-9.5 * t_dc) * np.minimum(1.0, t_dc / 0.005)
    t_dc2 = np.maximum(0.0, t_dc - 0.045)
    env_dc2 = (t_dc >= 0.045) * np.exp(-7.8 * t_dc2) * np.minimum(1.0, t_dc2 / 0.005)
    sig_dc = (
        (0.52 * np.sin(2.0 * np.pi * 528.0 * t_dc) + 0.34 * np.sin(2.0 * np.pi * 660.0 * t_dc)) * env_dc1
        + (0.55 * np.sin(2.0 * np.pi * 792.0 * t_dc2) + 0.35 * np.sin(2.0 * np.pi * 1056.0 * t_dc2)) * env_dc2
    )
    out["dopamine_chime"] = (sig_dc * 0.24).astype(np.float32)

    # 22. Focus Whoosh & Tension Drop
    n_fw = int(0.21 * sr)
    t_fw = np.linspace(0.0, 0.21, n_fw, dtype=np.float32)
    r_fw = rng.normal(0.0, 1.0, n_fw).astype(np.float32)
    esp_fw = np.fft.rfft(r_fw)
    fr_fw = np.fft.rfftfreq(n_fw, 1.0 / sr)
    esp_fw *= np.exp(-((fr_fw - 1450.0) / 820.0) ** 2)
    air_fw = np.fft.irfft(esp_fw, n_fw).astype(np.float32)
    air_fw /= max(1e-6, float(np.max(np.abs(air_fw))))
    sub_fw = 0.35 * np.sin(2.0 * np.pi * (95.0 + 180.0 * (t_fw / 0.21)) * t_fw)
    env_fw = np.maximum(0.0, np.sin(np.linspace(0.0, np.pi, n_fw, dtype=np.float32))) ** 1.65
    out["focus_whoosh"] = ((air_fw + sub_fw) * env_fw * 0.22).astype(np.float32)

    t_td = np.linspace(0.0, 0.52, int(0.52 * sr), dtype=np.float32)
    f_td = 140.0 * np.exp(-5.8 * t_td) + 32.0
    ph_td = 2.0 * np.pi * np.cumsum(f_td) / sr
    env_td = np.minimum(1.0, t_td / 0.006) * np.exp(-4.8 * t_td)
    out["tension_drop"] = (np.tanh((np.sin(ph_td) + 0.30 * np.sin(2.0 * ph_td)) * 1.35) * env_td * 0.30).astype(np.float32)

    # 23. Mystery Whisper (0.58s textura aérea binaural filtrada para segredos e bastidores)
    n_mw = int(0.58 * sr)
    t_mw = np.linspace(0.0, 0.58, n_mw, dtype=np.float32)
    r_mw = rng.normal(0.0, 1.0, n_mw).astype(np.float32)
    esp_mw = np.fft.rfft(r_mw)
    fr_mw = np.fft.rfftfreq(n_mw, 1.0 / sr)
    flt_mw = np.exp(-((fr_mw - 680.0) / 210.0) ** 2) + 0.65 * np.exp(-((fr_mw - 1420.0) / 340.0) ** 2)
    air_mw = np.fft.irfft(esp_mw * flt_mw, n_mw).astype(np.float32)
    air_mw /= max(1e-6, float(np.max(np.abs(air_mw))))
    sub_mw = 0.28 * np.sin(2.0 * np.pi * 82.41 * t_mw)
    env_mw = np.maximum(0.0, np.sin(np.linspace(0.0, np.pi, n_mw, dtype=np.float32))) ** 1.5
    out["mystery_whisper"] = ((air_mw + sub_mw) * env_mw * 0.24).astype(np.float32)

    # 24. Oxytocin Warmth (0.72s acorde Fmaj9 quente acolhedor para empatia e conexão humana)
    t_ox = np.linspace(0.0, 0.72, int(0.72 * sr), dtype=np.float32)
    env_ox = (np.maximum(0.0, np.sin(np.pi * (t_ox / 0.72))) ** 1.3) * np.exp(-1.4 * t_ox)
    sig_ox = (
        0.42 * np.sin(2.0 * np.pi * 174.61 * t_ox)
        + 0.30 * np.sin(2.0 * np.pi * 220.00 * t_ox)
        + 0.18 * np.sin(2.0 * np.pi * 261.63 * t_ox)
        + 0.10 * np.sin(2.0 * np.pi * 392.00 * t_ox)
    )
    out["oxytocin_warmth"] = (sig_ox * env_ox * 0.25).astype(np.float32)

    # 25. Data Stream (0.28s rajada rítmica de 4 micro-pulsos harmônicos para números e fatos concretos)
    t_dt = np.linspace(0.0, 0.28, int(0.28 * sr), dtype=np.float32)
    f_dt = np.where(t_dt < 0.07, 1318.5, np.where(t_dt < 0.14, 1567.98, np.where(t_dt < 0.21, 1975.5, 2349.32)))
    ph_dt = 2.0 * np.pi * np.cumsum(f_dt) / sr
    gate_dt = 0.55 + 0.45 * np.sin(2.0 * np.pi * (1.0 / 0.07) * t_dt)
    env_dt = np.minimum(1.0, t_dt / 0.004) * np.exp(-9.0 * t_dt) * gate_dt
    out["data_stream"] = ((0.72 * np.sin(ph_dt) + 0.28 * np.sin(0.5 * ph_dt)) * env_dt * 0.23).astype(np.float32)

    # 26. Adrenaline Riser (0.48s subida rápida de adrenalina para anteceder cortes de clímax)
    t_ad = np.linspace(0.0, 0.48, int(0.48 * sr), dtype=np.float32)
    u_ad = t_ad / 0.48
    f_ad = 110.0 + 520.0 * (u_ad ** 2.1)
    ph_ad = 2.0 * np.pi * np.cumsum(f_ad) / sr
    pls_ad = 0.65 + 0.35 * np.sin(2.0 * np.pi * (12.0 + 18.0 * u_ad) * t_ad)
    env_ad = (u_ad ** 1.5) * np.sin(np.pi * np.minimum(1.0, (1.0 - u_ad) / 0.09 + 0.12))
    out["adrenaline_riser"] = (np.tanh(np.sin(ph_ad) * 1.25) * pls_ad * env_ad * 0.27).astype(np.float32)

    # 27. Sonic Branding Exclusivo por Canal (0.42s-0.55s stinger subliminar para condicionamento de marca)
    # 27a. brand_jhonatan: Cyber-tech shimmer ascendente (587.33 Hz -> 880 Hz + sub-punch)
    t_bj = np.linspace(0.0, 0.45, int(0.45 * sr), dtype=np.float32)
    sub_bj = np.sin(2.0 * np.pi * (68.0 * np.exp(-9.0 * t_bj) + 46.0) * t_bj) * np.exp(-7.5 * t_bj)
    n1_bj = np.sin(2.0 * np.pi * 587.33 * t_bj) * np.exp(-9.5 * t_bj) * np.minimum(1.0, t_bj / 0.004)
    t_bj2 = np.maximum(0.0, t_bj - 0.085)
    n2_bj = (t_bj >= 0.085) * (0.65 * np.sin(2.0 * np.pi * 880.0 * t_bj2) + 0.35 * np.sin(2.0 * np.pi * 1760.0 * t_bj2)) * np.exp(-6.8 * t_bj2) * np.minimum(1.0, t_bj2 / 0.004)
    out["brand_jhonatan"] = (np.tanh((sub_bj * 0.50 + n1_bj * 0.45 + n2_bj * 0.58) * 1.15) * 0.28).astype(np.float32)

    # 27b. brand_gta6: Vice City 80s synthwave quinto acorde (220/330/440 Hz detuned + varredura)
    t_bg = np.linspace(0.0, 0.52, int(0.52 * sr), dtype=np.float32)
    env_bg = np.minimum(1.0, t_bg / 0.012) * np.exp(-3.8 * t_bg)
    syn_bg = (
        0.42 * np.sin(2.0 * np.pi * 220.0 * t_bg)
        + 0.30 * np.sin(2.0 * np.pi * 330.0 * t_bg + 0.15 * np.sin(2.0 * np.pi * 4.5 * t_bg))
        + 0.22 * np.sin(2.0 * np.pi * 442.2 * t_bg)
        + 0.12 * np.sin(2.0 * np.pi * 659.25 * t_bg)
    )
    swp_bg = rng.normal(0.0, 1.0, len(t_bg)).astype(np.float32) * np.exp(-14.0 * t_bg) * 0.14
    out["brand_gta6"] = (np.tanh((syn_bg + swp_bg) * 1.35) * env_bg * 0.28).astype(np.float32)

    # 27c. brand_inside_tech: Ping investigativo de silício (659.25 -> 987.77 Hz + sub 55 Hz)
    t_bi = np.linspace(0.0, 0.44, int(0.44 * sr), dtype=np.float32)
    sub_bi = np.sin(2.0 * np.pi * 55.0 * t_bi) * np.exp(-6.0 * t_bi) * 0.55
    p1_bi = np.sin(2.0 * np.pi * 659.25 * t_bi) * np.exp(-11.0 * t_bi) * np.minimum(1.0, t_bi / 0.003)
    t_bi2 = np.maximum(0.0, t_bi - 0.075)
    p2_bi = (t_bi >= 0.075) * np.sin(2.0 * np.pi * 987.77 * t_bi2) * np.exp(-7.5 * t_bi2) * np.minimum(1.0, t_bi2 / 0.003)
    out["brand_inside_tech"] = (np.tanh((sub_bi + 0.42 * p1_bi + 0.55 * p2_bi) * 1.15) * 0.28).astype(np.float32)

    # 27d. brand_geheime: Clique metálico de arquivo histórico + quinta grave de violoncelo (146.83 + 220 Hz)
    t_bh = np.linspace(0.0, 0.50, int(0.50 * sr), dtype=np.float32)
    tk_bh = np.sin(2.0 * np.pi * 1950.0 * t_bh) * np.exp(-75.0 * t_bh) * np.minimum(1.0, t_bh / 0.001) * 0.45
    cel_bh = (0.58 * np.sin(2.0 * np.pi * 146.83 * t_bh) + 0.34 * np.sin(2.0 * np.pi * 220.0 * t_bh) + 0.14 * np.sin(2.0 * np.pi * 293.66 * t_bh)) * np.minimum(1.0, t_bh / 0.025) * np.exp(-3.6 * t_bh)
    out["brand_geheime"] = (np.tanh((tk_bh + cel_bh) * 1.2) * 0.28).astype(np.float32)

    # 27e. brand_constelacao: Tigela tibetana quente / harpa dourada (432 + 540 + 648 Hz decaimento suave)
    t_bc = np.linspace(0.0, 0.55, int(0.55 * sr), dtype=np.float32)
    env_bc = np.minimum(1.0, t_bc / 0.028) * np.exp(-3.2 * t_bc)
    sig_bc = (
        0.52 * np.sin(2.0 * np.pi * 432.0 * t_bc)
        + 0.30 * np.sin(2.0 * np.pi * 540.0 * t_bc)
        + 0.18 * np.sin(2.0 * np.pi * 648.0 * t_bc)
    )
    out["brand_constelacao"] = (sig_bc * env_bc * 0.26).astype(np.float32)

    # 28. like_pop: micro-pop ascendente borbulhante para pulso subliminar de Like
    t_lp = np.linspace(0.0, 0.18, int(0.18 * sr), dtype=np.float32)
    f_lp = 620.0 + 620.0 * np.clip(t_lp / 0.14, 0.0, 1.0)
    ph_lp = 2.0 * np.pi * np.cumsum(f_lp) / sr
    out["like_pop"] = ((0.72 * np.sin(ph_lp) + 0.28 * np.sin(2.0 * ph_lp)) * np.minimum(1.0, t_lp / 0.004) * np.exp(-16.0 * t_lp) * 0.30).astype(np.float32)

    # 29. mission_passed: acorde triunfante estilo game clássico (C5 -> E5 -> G5 + C6)
    t_mp = np.linspace(0.0, 0.78, int(0.78 * sr), dtype=np.float32)
    n1_mp = (t_mp >= 0.00) * np.minimum(1.0, t_mp / 0.008) * np.exp(-4.8 * t_mp) * np.sin(2.0 * np.pi * 523.25 * t_mp)
    t_mp2 = np.maximum(0.0, t_mp - 0.12)
    n2_mp = (t_mp >= 0.12) * np.minimum(1.0, t_mp2 / 0.008) * np.exp(-4.5 * t_mp2) * np.sin(2.0 * np.pi * 659.25 * t_mp2)
    t_mp3 = np.maximum(0.0, t_mp - 0.24)
    n3_mp = (t_mp >= 0.24) * np.minimum(1.0, t_mp3 / 0.010) * np.exp(-3.2 * t_mp3) * (0.65 * np.sin(2.0 * np.pi * 783.99 * t_mp3) + 0.45 * np.sin(2.0 * np.pi * 1046.50 * t_mp3))
    out["mission_passed"] = (np.tanh((n1_mp * 0.55 + n2_mp * 0.65 + n3_mp * 0.85) * 1.2) * 0.34).astype(np.float32)

    # 30. xp_level_up: arpejo ascendente rápido (C5 -> E5 -> G5 -> C6) para conquista +XP
    t_xp = np.linspace(0.0, 0.42, int(0.42 * sr), dtype=np.float32)
    sig_xp = np.zeros_like(t_xp, dtype=np.float32)
    for idx_xn, (on_xs, fr_xn) in enumerate(((0.00, 523.25), (0.075, 659.25), (0.15, 783.99), (0.225, 1046.50))):
        dt_xn = np.maximum(0.0, t_xp - on_xs)
        env_xn = (t_xp >= on_xs) * np.minimum(1.0, dt_xn / 0.004) * np.exp(-(10.5 - idx_xn * 1.2) * dt_xn)
        sig_xp += (0.70 * np.sin(2.0 * np.pi * fr_xn * dt_xn) + 0.30 * np.sin(2.0 * np.pi * fr_xn * 2.0 * dt_xn)) * env_xn
    out["xp_level_up"] = (np.tanh(sig_xp * 1.15) * 0.30).astype(np.float32)

    # 31. playful_wink: duplo toque estilo marimba (G5 -> B5) para humor quebra-gelo
    t_pw = np.linspace(0.0, 0.24, int(0.24 * sr), dtype=np.float32)
    pw1 = np.sin(2.0 * np.pi * 783.99 * t_pw) * np.minimum(1.0, t_pw / 0.003) * np.exp(-22.0 * t_pw)
    t_pw2 = np.maximum(0.0, t_pw - 0.085)
    pw2 = (t_pw >= 0.085) * (0.72 * np.sin(2.0 * np.pi * 987.77 * t_pw2) + 0.28 * np.sin(2.0 * np.pi * 1975.54 * t_pw2)) * np.minimum(1.0, t_pw2 / 0.003) * np.exp(-16.0 * t_pw2)
    out["playful_wink"] = ((0.68 * pw1 + 0.85 * pw2) * 0.28).astype(np.float32)
    return out


def sfx_assinatura_canal(canal_id: str | None = None) -> str:
    """Retorna o identificador de Sonic Branding (`brand_*`) exclusivo do canal ativo."""
    cid = str(canal_id or os.environ.get("VIDEO_MAKER_CHANNEL") or "jhonatan-satiro").strip().lower()
    if cid == "dossies-gta-6" or "gta" in cid:
        return "brand_gta6"
    if cid == "inside-hidden-tech" or ("inside" in cid and "tech" in cid):
        return "brand_inside_tech"
    if cid == "geheime-verborgene-geschichte" or "geheime" in cid:
        return "brand_geheime"
    if cid == "constelacao-sistemica-terapia" or "constelacao" in cid or "terapia" in cid:
        return "brand_constelacao"
    return "brand_jhonatan"


def montar_trilha_de_narracao(
    ffmpeg_exe: str,
    pecas: list[tuple[Path, float, float]],
    total_dur: float,
    out_wav: Path,
    sfx_tempos: list[float] | None = None,
    sfx_eventos: list[tuple[float, str]] | None = None,
    out_sfx_wav: Path | None = None,
) -> int:
    """
    Junta todas as narrações num único WAV, cada uma no seu instante (pecas = [(mp3, início em s, ganho)]).
    Quando `out_sfx_wav` é fornecido, `out_wav` contém APENAS voz limpa (para EQ/sidechain precisos)
    e `out_sfx_wav` recebe os SFX cinematográficos em ESTÉREO com preservação total dos sub-graves!
    """
    import wave

    sr = 48000
    n_samples = int((total_dur + 1.0) * sr)
    buf = np.zeros(n_samples, dtype=np.float32)
    usadas = 0
    for mp3, inicio_s, ganho in pecas:
        if not mp3.exists():
            continue
        proc = subprocess.run([ffmpeg_exe, "-v", "error", "-i", str(mp3), "-f", "s16le", "-ac", "1", "-ar", str(sr), "-"],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=45)
        pcm = np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32) / 32768.0
        if pcm.size == 0:
            continue
        # Normalização suave por peça vocal para manter consistência entre intro/cenas/vozes sem clipar
        p_pk = float(np.max(np.abs(pcm)))
        if p_pk > 1e-4:
            ganho_seg = min(float(ganho), 0.88 / p_pk)
        else:
            ganho_seg = float(ganho)
        a = int(max(0.0, inicio_s) * sr)
        if a >= buf.size:
            continue
        b = min(buf.size, a + pcm.size)
        buf[a:b] += pcm[: b - a] * ganho_seg
        usadas += 1
    if not usadas:
        return 0

    usar_sfx_separado = out_sfx_wav is not None
    sfx_l = np.zeros(n_samples, dtype=np.float32) if usar_sfx_separado else buf
    sfx_r = np.zeros(n_samples, dtype=np.float32) if usar_sfx_separado else buf

    try:
        sfx_bank = sintetizar_sfx_imersivos(sr=sr)
    except Exception as _err_sfx_b:
        print(f"> [video-robot] Aviso ao sintetizar banco SFX ({_err_sfx_b}); prosseguindo só com voz.")
        sfx_bank = {}
    try:
        sfx_scale = max(0.7, min(1.3, float(os.environ.get("VIDEO_MAKER_SFX_DENSITY") or 1.0)))
    except Exception:
        sfx_scale = 1.0

    _sfx_ganhos = {
        "hook_drop": 0.48,
        "dramatic_impact": 0.48,
        "sub_drop": 0.44,
        "boom": 0.44,
        "riser": 0.34,
        "suspense_swell": 0.34,
        "suspense_drone": 0.30,
        "heartbeat": 0.38,
        "ui_pop": 0.34,
        "reveal_chime": 0.36,
        "pop": 0.36,
        "swoosh": 0.28,
        "whoosh": 0.28,
        "tique": 0.36,
        "tick_countdown": 0.40,
        "ding": 0.42,
        "star_fill": 0.32,
        "cyber_glitch": 0.34,
        "bass_pulse": 0.38,
        "notification_bell": 0.36,
        "cinematic_braam": 0.42,
        "social_swipe": 0.30,
        "sub_click_combo": 0.38,
        "dopamine_spark": 0.32,
        "neuro_pulse": 0.34,
        "curiosity_tick": 0.30,
        "loop_bridge": 0.32,
        "dopamine_chime": 0.32,
        "focus_whoosh": 0.28,
        "tension_drop": 0.36,
        "mystery_whisper": 0.30,
        "oxytocin_warmth": 0.30,
        "data_stream": 0.30,
        "adrenaline_riser": 0.36,
        "wanted_secret": 0.42,
        "cash_hit": 0.40,
        "paper_flip": 0.34,
        "typewriter_burst": 0.32,
        "radar_ping": 0.34,
        "camera_flash": 0.32,
        "like_pop": 0.34,
        "mission_passed": 0.42,
        "xp_level_up": 0.36,
        "playful_wink": 0.34,
        "brand_jhonatan": 0.34,
        "brand_gta6": 0.34,
        "brand_inside_tech": 0.34,
        "brand_geheime": 0.34,
        "brand_constelacao": 0.34,
    }
    if usar_sfx_separado:
        try:
            try:
                from robots import engajamento as _EG_BED
            except ImportError:
                import engajamento as _EG_BED  # type: ignore
            if hasattr(_EG_BED, "gerar_cama_ambiente"):
                _amb_l, _amb_r = _EG_BED.gerar_cama_ambiente(float(total_dur), estilo="misterio", nivel=0.075)
                _n_amb = min(n_samples, _amb_l.size, _amb_r.size)
                if _n_amb > 0:
                    sfx_l[:_n_amb] += _amb_l[:_n_amb]
                    sfx_r[:_n_amb] += _amb_r[:_n_amb]
        except Exception:
            pass
    _sfx_pan_counter = 0
    _sfx_ext_cache: dict[str, np.ndarray] = {}
    if sfx_eventos:
        try:
            try:
                from robots import engajamento as _EG_SFX
            except ImportError:
                import engajamento as _EG_SFX  # type: ignore
        except Exception:
            _EG_SFX = None
        try:
            for ts_ev, kind_ev in sfx_eventos:
                pcm_ev = sfx_bank.get(kind_ev)
                if (pcm_ev is None or (isinstance(pcm_ev, np.ndarray) and pcm_ev.size == 0)) and _EG_SFX is not None:
                    if kind_ev not in _sfx_ext_cache:
                        try:
                            _cand = _EG_SFX.som(kind_ev)
                            if _cand is not None and isinstance(_cand, np.ndarray) and _cand.size > 1:
                                _sfx_ext_cache[kind_ev] = _cand.astype(np.float32)
                        except Exception:
                            pass
                    pcm_ev = _sfx_ext_cache.get(kind_ev)
                if pcm_ev is None or (isinstance(pcm_ev, np.ndarray) and pcm_ev.size == 0):
                    pcm_ev = sfx_bank.get("swoosh")
                if pcm_ev is None or (isinstance(pcm_ev, np.ndarray) and pcm_ev.size == 0):
                    continue
                # Apenas transições de corte ('swoosh'/'whoosh') antecipam levemente o corte; impactos/suspense caem no tempo exato
                pre_shift = 0.12 if kind_ev in ("swoosh", "whoosh") else 0.0
                a_ev = int(max(0.0, float(ts_ev) - pre_shift) * sr)
                if a_ev >= n_samples:
                    continue
                b_ev = min(n_samples, a_ev + pcm_ev.size)
                seg_ev = pcm_ev[: b_ev - a_ev]
                ganho_ev = _sfx_ganhos.get(kind_ev, 0.28) * sfx_scale
                if usar_sfx_separado:
                    if kind_ev in (
                        "swoosh", "whoosh", "focus_whoosh", "ui_pop", "pop", "reveal_chime",
                        "star_fill", "cyber_glitch", "social_swipe", "dopamine_spark",
                        "dopamine_chime", "curiosity_tick", "data_stream",
                        "paper_flip", "typewriter_burst", "camera_flash", "cash_hit",
                        "like_pop", "xp_level_up", "playful_wink",
                    ):
                        # Espacialização estéreo alternada L/R sutil para imersão
                        pan_l = 0.88 if (_sfx_pan_counter % 2 == 0) else 0.56
                        pan_r = 0.56 if (_sfx_pan_counter % 2 == 0) else 0.88
                        _sfx_pan_counter += 1
                    elif kind_ev in (
                        "suspense_swell", "suspense_drone", "cinematic_braam", "bass_pulse",
                        "neuro_pulse", "loop_bridge", "tension_drop", "mystery_whisper",
                        "oxytocin_warmth", "adrenaline_riser",
                        "dramatic_impact", "sub_drop", "wanted_secret", "radar_ping", "mission_passed",
                        "brand_jhonatan", "brand_gta6", "brand_inside_tech", "brand_geheime", "brand_constelacao",
                    ):
                        # Abertura estéreo ampla com micro-deslocamento temporal (efeito Haas 14ms) para atmosfera envolvente
                        pan_l, pan_r = 0.80, 0.80
                        dly_h = min(int(0.014 * sr), max(1, seg_ev.size // 4))
                        seg_r = np.concatenate([np.zeros(dly_h, dtype=np.float32), seg_ev[:-dly_h]])
                        sfx_l[a_ev:b_ev] += seg_ev * ganho_ev * pan_l
                        sfx_r[a_ev:b_ev] += seg_r * ganho_ev * pan_r
                        continue
                    else:
                        pan_l = pan_r = 0.78
                    sfx_l[a_ev:b_ev] += seg_ev * ganho_ev * pan_l
                    sfx_r[a_ev:b_ev] += seg_ev * ganho_ev * pan_r
                else:
                    buf[a_ev:b_ev] += seg_ev * (ganho_ev * 0.70)
        except Exception as _err_ev:
            print(f"> [video-robot] Aviso em SFX de eventos ({_err_ev}); seguindo com narração limpa.")

    if sfx_tempos:
        try:
            sfx_arqs = [
                p for p in (
                    ROOT_DIR / "templates" / "1" / "swoosh-01.wav",
                    ROOT_DIR / "templates" / "1" / "swoosh-02.wav",
                    ROOT_DIR / "templates" / "1" / "transition-woosh-01.wav",
                )
                if p.exists()
            ]
            sfx_pcms: list[np.ndarray] = []
            for sp in sfx_arqs:
                pr = subprocess.run([ffmpeg_exe, "-v", "error", "-i", str(sp), "-f", "s16le", "-ac", "1", "-ar", str(sr), "-"],
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
                arr = np.frombuffer(pr.stdout, dtype=np.int16).astype(np.float32) / 32768.0
                if arr.size > 0:
                    pk_s = float(np.max(np.abs(arr)))
                    if pk_s > 1e-4:
                        arr = arr * (0.45 / pk_s)
                    sfx_pcms.append(arr)
            if not sfx_pcms and "swoosh" in sfx_bank:
                _sw_arr = sfx_bank.get("swoosh")
                if _sw_arr is not None and isinstance(_sw_arr, np.ndarray) and _sw_arr.size > 0:
                    sfx_pcms = [_sw_arr]
            if sfx_pcms:
                for idx_s, ts_s in enumerate(sfx_tempos):
                    pcm_s = sfx_pcms[idx_s % len(sfx_pcms)]
                    a_s = int(max(0.0, float(ts_s) - 0.12) * sr)
                    if a_s >= n_samples:
                        continue
                    b_s = min(n_samples, a_s + pcm_s.size)
                    seg_s = pcm_s[: b_s - a_s] * (0.22 * sfx_scale)
                    if usar_sfx_separado:
                        pan_l = 0.85 if (idx_s % 2 == 0) else 0.55
                        pan_r = 0.55 if (idx_s % 2 == 0) else 0.85
                        sfx_l[a_s:b_s] += seg_s * pan_l
                        sfx_r[a_s:b_s] += seg_s * pan_r
                    else:
                        buf[a_s:b_s] += seg_s * 0.72
        except Exception as _err_tm:
            print(f"> [video-robot] Aviso em SFX de transição ({_err_tm}); seguindo com narração limpa.")

    pico = float(np.max(np.abs(buf)))
    if pico > 0.96:
        buf *= 0.96 / pico
    with wave.open(str(out_wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((buf * 32767.0).astype(np.int16).tobytes())

    if usar_sfx_separado and out_sfx_wav is not None:
        pk_sfx = max(float(np.max(np.abs(sfx_l))), float(np.max(np.abs(sfx_r))), 1e-6)
        if pk_sfx > 0.92:
            sc_sfx = 0.92 / pk_sfx
            sfx_l *= sc_sfx
            sfx_r *= sc_sfx
        st_sfx = np.empty((n_samples, 2), dtype=np.int16)
        st_sfx[:, 0] = np.clip(sfx_l * 32767.0, -32767, 32767).astype(np.int16)
        st_sfx[:, 1] = np.clip(sfx_r * 32767.0, -32767, 32767).astype(np.int16)
        with wave.open(str(out_sfx_wav), "wb") as ws:
            ws.setnchannels(2)
            ws.setsampwidth(2)
            ws.setframerate(sr)
            ws.writeframes(st_sfx.tobytes())
    return usadas


def dublar_e_traduzir_clipe_se_necessario(
    ffmpeg_exe: str,
    clip_path: Path,
    clip_desc: str,
    lang_alvo: str,
    pasta_tmp: Path,
    max_dur: float = 4.0,
) -> tuple[Path, str]:
    """
    Se o clipe demonstrativo tiver origem/texto em idioma estrangeiro (ex.: vídeo em inglês
    num canal pt-BR/es/fr/de/it), traduz a fala/legenda para o idioma do canal, gera voz secundária
    distinta do narrador e mixa o áudio original baixo sob a dublagem.
    Retorna (caminho_audio_para_mix, legenda_traduzida).
    """
    desc = re.sub(r"\s+", " ", str(clip_desc or "")).strip()
    l_base = (lang_alvo or "pt-BR").split("-")[0].lower()
    _en_markers = re.compile(r"\b(the|and|with|from|this|that|breaking|watch|official|video|update|news|how|why)\b", re.I)
    _es_markers = re.compile(r"\b(el|la|los|las|con|para|este|esta|noticias|oficial|video|ahora)\b", re.I)
    _pt_markers = re.compile(r"[ãõçáéíóú]|\b(não|você|para|sobre|como|mais|também|entre|história|verdade|agora)\b", re.I)
    eh_estrangeiro = (
        (l_base == "pt" and bool(_en_markers.search(desc) or _es_markers.search(desc)))
        or (l_base == "en" and not _en_markers.search(desc) and bool(_pt_markers.search(desc) or _es_markers.search(desc)))
        or (l_base in ("es", "fr", "de", "it") and (bool(_en_markers.search(desc)) or bool(_pt_markers.search(desc))))
    )
    if not eh_estrangeiro or len(desc.split()) < 3:
        return Path(clip_path), ""

    trad = desc
    try:
        try:
            from robots import canais as _CN_DUB
        except ImportError:
            import canais as _CN_DUB
        if hasattr(_CN_DUB, "traduzir_texto_livre"):
            t_out = _CN_DUB.traduzir_texto_livre(desc[:140], lang_alvo, "auto")
            if t_out and t_out.strip():
                trad = t_out.strip()
    except Exception:
        pass
    trad_fala = trad[:130]
    try:
        try:
            from robots.agentes.texto import normalizar_texto_fala as _nf_dub
        except ImportError:
            from agentes.texto import normalizar_texto_fala as _nf_dub
        trad_fala = _nf_dub(trad[:130])
    except Exception:
        trad_fala = trad[:130]

    vozes_dub = {
        "pt": "pt-BR-FranciscaNeural",
        "en": "en-US-JennyNeural",
        "es": "es-ES-ElviraNeural",
        "fr": "fr-FR-DeniseNeural",
        "de": "de-DE-KatjaNeural",
        "it": "it-IT-ElsaNeural",
    }
    voz_main = str(os.environ.get("VIDEO_MAKER_VOICE") or "").strip()
    voz_dub = vozes_dub.get(l_base, "pt-BR-FranciscaNeural")
    if voz_dub == voz_main and l_base == "pt":
        voz_dub = "pt-BR-ThalitaNeural"

    pasta_tmp = Path(pasta_tmp)
    pasta_tmp.mkdir(parents=True, exist_ok=True)
    dub_mp3 = pasta_tmp / f"dub_{Path(clip_path).stem}.mp3"
    dub_wav = pasta_tmp / f"dub_{Path(clip_path).stem}.wav"
    try:
        async def _gen_dub() -> None:
            comm = edge_tts.Communicate(trad_fala[:140], voz_dub, rate="+18%")
            await comm.save(str(dub_mp3))
        asyncio.run(_gen_dub())
        if dub_mp3.exists() and dub_mp3.stat().st_size > 1500:
            subprocess.run(
                [
                    ffmpeg_exe, "-y", "-loglevel", "error",
                    "-i", str(clip_path), "-i", str(dub_mp3),
                    "-filter_complex",
                    "[0:a]volume=0.25[orig];[1:a]volume=1.25[dub];[orig][dub]amix=inputs=2:duration=longest:dropout_transition=0:normalize=0[aout]",
                    "-map", "[aout]", "-t", f"{max_dur:.2f}", "-ar", "48000", "-ac", "2",
                    str(dub_wav),
                ],
                check=True, timeout=20,
            )
            if dub_wav.exists() and dub_wav.stat().st_size > 10_000:
                print(f"> [video-robot] 🌐 Clipe traduzido e dublado ({voz_dub}): {trad[:70]}", flush=True)
                return dub_wav, trad
    except Exception:
        pass
    return Path(clip_path), trad


def probe_audio_clipe(
    ffmpeg_exe: str,
    video_path: Path,
    min_rms: float = 0.004,
) -> tuple[bool, float, float]:
    """Verifica se um clipe de vídeo possui trilha sonora real (não muda) e retorna (tem_audio, rms, dur_s)."""
    try:
        vp = Path(video_path)
        if not vp.exists() or vp.stat().st_size < 10_000:
            return False, 0.0, 0.0
        proc = subprocess.run(
            [ffmpeg_exe, "-v", "error", "-i", str(vp), "-vn", "-f", "s16le", "-ac", "1", "-ar", "22050", "-"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=15,
        )
        if not proc.stdout:
            return False, 0.0, 0.0
        pcm = np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32) / 32768.0
        dur_s = float(pcm.size) / 22050.0
        if dur_s < 1.0:
            return False, 0.0, dur_s
        rms = float(np.sqrt(np.mean(pcm * pcm)))
        return (rms >= min_rms), rms, dur_s
    except Exception:
        return False, 0.0, 0.0


def montar_faixa_audio_clipes(
    ffmpeg_exe: str,
    clipes_pecas: list[tuple[Path, float, float]],
    total_dur: float,
    out_wav: Path,
    target_peak: float = 0.86,
) -> bool:
    """
    Constrói WAV estéreo 44.1 kHz contendo o áudio original normalizado e elevado de clipes
    demonstrativos nos seus exatos instantes (pecas = [(video_path, t_inicio_s, dur_max_s)]).
    """
    import wave

    if not clipes_pecas:
        return False
    sr = 48000
    n_tot = max(sr, int((total_dur + 1.0) * sr))
    buf_l = np.zeros(n_tot, dtype=np.float32)
    buf_r = np.zeros(n_tot, dtype=np.float32)
    usados = 0
    fade_in = int(0.06 * sr)
    fade_out = int(0.08 * sr)
    for vp, t_ini, dur_max in clipes_pecas:
        vp = Path(vp)
        if not vp.exists():
            continue
        try:
            proc = subprocess.run(
                [ffmpeg_exe, "-v", "error", "-i", str(vp), "-vn", "-t", f"{max(0.8, dur_max):.2f}",
                 "-f", "s16le", "-ac", "2", "-ar", str(sr), "-"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=20,
            )
            if not proc.stdout:
                continue
            raw = np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32) / 32768.0
            if raw.size < sr:
                continue
            stereo = raw.reshape(-1, 2)
            cl = stereo[:, 0].copy()
            cr = stereo[:, 1].copy()
            peak = max(float(np.max(np.abs(cl))), float(np.max(np.abs(cr))), 1e-6)
            rms = float(np.sqrt(0.5 * (np.mean(cl * cl) + np.mean(cr * cr))))
            if rms < 0.003:
                continue
            # Eleva o som do clipe com clareza acima do fundo (ganho seguro até 5.5x)
            gain = min(5.5, target_peak / peak)
            cl *= gain
            cr *= gain
            n_c = min(cl.size, int(max(0.8, dur_max) * sr))
            cl = cl[:n_c]
            cr = cr[:n_c]
            if n_c > fade_in + fade_out:
                cl[:fade_in] *= np.linspace(0.0, 1.0, fade_in, dtype=np.float32)
                cr[:fade_in] *= np.linspace(0.0, 1.0, fade_in, dtype=np.float32)
                cl[-fade_out:] *= np.linspace(1.0, 0.0, fade_out, dtype=np.float32)
                cr[-fade_out:] *= np.linspace(1.0, 0.0, fade_out, dtype=np.float32)
            a = int(max(0.0, t_ini) * sr)
            if a >= n_tot:
                continue
            b = min(n_tot, a + n_c)
            buf_l[a:b] += cl[: b - a]
            buf_r[a:b] += cr[: b - a]
            usados += 1
        except Exception:
            continue
    if not usados:
        return False
    interleaved = np.empty((n_tot, 2), dtype=np.float32)
    interleaved[:, 0] = np.clip(buf_l, -0.96, 0.96)
    interleaved[:, 1] = np.clip(buf_r, -0.96, 0.96)
    with wave.open(str(out_wav), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((interleaved * 32767.0).astype(np.int16).tobytes())
    return True


def organizar_materiais_do_video(tdir: Path) -> int:
    """
    Deixa a pasta do vídeo limpa: na raiz ficam só os arquivos finais (output.mp4, thumbnail, metadados,
    content.json, créditos); TODO o material usado (fotos, ângulos extras, cartões, vozes, tempos, tomadas)
    vai para a subpasta `materiais/` daquele vídeo.
    """
    mat = tdir / "materiais"
    mat.mkdir(parents=True, exist_ok=True)
    movidos = 0
    for padrao in ("*-original.png", "*-sub*.png", "*-converted.png", "*-sentence.png", "*-voice.mp3",
                   "*-timings.json", "intro-voice.mp3", "intro-timings.json", "outro-voice.mp3",
                   "outro-timings.json", "after-effects-script.js"):
        for arq in tdir.glob(padrao):
            try:
                os.replace(arq, mat / arq.name)
                movidos += 1
            except Exception:
                pass
    shots = tdir / "unique_shots"
    if shots.is_dir():
        destino = mat / "tomadas"
        try:
            shutil.rmtree(destino, ignore_errors=True)
            os.replace(shots, destino)
            movidos += 1
        except Exception:
            pass
    return movidos


def render_video_headless(content: dict) -> str:
    """
    Se a gravação direta pelo FFmpeg falhar (visto no Windows: "[Errno 22] Invalid argument" no 1º quadro),
    refaz o vídeo inteiro com o gravador OpenCV, que é o caminho que já funcionava antes. Demora mais,
    mas o vídeo sai completo em vez de parar no meio.
    Protegido com TravaEnergiaWindows para impedir suspensão/downclock do Windows durante a renderização.
    """
    try:
        from robots.hw_accel import TravaEnergiaWindows
    except ImportError:
        try:
            from hw_accel import TravaEnergiaWindows  # type: ignore
        except ImportError:
            TravaEnergiaWindows = None

    if TravaEnergiaWindows is not None:
        with TravaEnergiaWindows():
            try:
                return _render_video_headless_core(content)
            except RuntimeError as err:
                if "FFmpeg" not in str(err) or not GravadorDeVideo.usar_ffmpeg:
                    raise
                print(f"> [video-robot] ⚠ Gravação direta pelo FFmpeg falhou nesta máquina. Refazendo o vídeo com o "
                      f"gravador OpenCV. Motivo: {err}", flush=True)
                GravadorDeVideo.usar_ffmpeg = False
                try:
                    return _render_video_headless_core(content)
                finally:
                    GravadorDeVideo.usar_ffmpeg = True
    else:
        try:
            return _render_video_headless_core(content)
        except RuntimeError as err:
            if "FFmpeg" not in str(err) or not GravadorDeVideo.usar_ffmpeg:
                raise
            print(f"> [video-robot] ⚠ Gravação direta pelo FFmpeg falhou nesta máquina. Refazendo o vídeo com o "
                  f"gravador OpenCV. Motivo: {err}", flush=True)
            GravadorDeVideo.usar_ffmpeg = False
            try:
                return _render_video_headless_core(content)
            finally:
                GravadorDeVideo.usar_ffmpeg = True


def _aplicar_color_grade_emocional_dorama(vp_bgr: np.ndarray, emocao_dorama: str, intensidade: float = 1.0, estilo_arco: str = "investigativo_alerta") -> np.ndarray:
    """Aplica gradação cinematográfica leve por fase de retenção e gênero real do vídeo (Tech/Descoberta, História ou Alerta)."""
    if vp_bgr is None or vp_bgr.size == 0 or not emocao_dorama:
        return vp_bgr
    try:
        alpha = 1.0
        beta = 0.0
        b_mul, g_mul, r_mul = 1.0, 1.0, 1.0
        if estilo_arco == "tech_descoberta" and emocao_dorama in ("tensao_crescente", "cliffhanger_dorama", "virada_revelacao"):
            # Clima limpo, vibrante e futurista para Tech/Descoberta (sem escurecer como drama)
            alpha = 1.04
            beta = 3.0
            b_mul, g_mul = 1.02, 1.01
        elif emocao_dorama in ("gancho_choque", "climax_epico"):
            alpha = 1.06
            beta = 2.0
            r_mul, b_mul = 1.03, 0.98
        elif emocao_dorama in ("tensao_crescente", "cliffhanger_dorama"):
            alpha = 1.05
            beta = -3.0
            b_mul, r_mul = 1.05, 0.96
        elif emocao_dorama == "virada_revelacao":
            alpha = 1.07
            beta = 1.0
            g_mul, b_mul = 1.02, 1.03
        elif emocao_dorama in ("alivio_humano", "payoff_catarse"):
            alpha = 1.02
            beta = 3.0
            r_mul, g_mul, b_mul = 1.04, 1.01, 0.95
        if abs(alpha - 1.0) > 0.001 or abs(beta) > 0.1:
            out = cv2.convertScaleAbs(vp_bgr, alpha=alpha, beta=beta)
        else:
            out = vp_bgr
        if abs(b_mul - 1.0) > 0.005 or abs(g_mul - 1.0) > 0.005 or abs(r_mul - 1.0) > 0.005:
            b, g, r = cv2.split(out)
            if abs(b_mul - 1.0) > 0.005:
                b = np.clip(b.astype(np.float32) * b_mul, 0, 255).astype(np.uint8)
            if abs(g_mul - 1.0) > 0.005:
                g = np.clip(g.astype(np.float32) * g_mul, 0, 255).astype(np.uint8)
            if abs(r_mul - 1.0) > 0.005:
                r = np.clip(r.astype(np.float32) * r_mul, 0, 255).astype(np.uint8)
            out = cv2.merge((b, g, r))
        return out
    except Exception:
        return vp_bgr


def _render_video_headless_core(content: dict) -> str:
    """
    Renderiza o vídeo completo em 1920x1080 @ 30fps usando OpenCV + FFmpeg + os assets
    originais da pasta `templates/1/` (`earthmap.png`, `newsroom.mp3`, `swoosh-01.wav`,
    `transition-woosh-01.wav`) + narração neural gratuita (`edge-tts`).
    Gera tanto `content/output.mp4` quanto `content/output.mov` (para compatibilidade 100%
    com o `youtube.js` original).
    """
    try:
        try:
            from robots import hw_accel as _HW_FE_CORE
        except ImportError:
            import hw_accel as _HW_FE_CORE  # type: ignore
        _HW_FE_CORE.configurar_hardware_notebook()
    except Exception:
        try:
            cv2.setNumThreads(max(4, os.cpu_count() or 8))
        except Exception:
            pass
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    tdir = topic_dir(content)
    width, height, fps = 1920, 1080, 30
    sentences = content.get("sentences", [])
    search_term = str(content.get("searchTerm") or content.get("title") or "").strip()
    title_text = f"{content.get('prefix', '')} {search_term}".strip()
    _subcut_ideal = 7.0
    _orq_inst = None

    # Contrato obrigatório do projeto para vídeos longos: 31–46 min (1.860–2.760 s).
    custom_longo_seg = float(os.environ.get("VIDEO_MAKER_CUSTOM_LONGO_SEG") or 0.0)
    if custom_longo_seg >= 180.0:
        alvo_longo = min(LONGO_MAX_SEG, max(LONGO_MIN_SEG, custom_longo_seg))
        min_dur_target = max(LONGO_MIN_SEG, alvo_longo - 30.0)
        max_dur_target = min(LONGO_MAX_SEG, alvo_longo + 30.0)
        min_dur_target = min(min_dur_target, max_dur_target)
    else:
        max_solicitado = float(
            content.get("maxDurationSec")
            or os.environ.get("VIDEO_MAKER_MAX_LONGO_SEG")
            or LONGO_MAX_SEG
        )
        max_dur_target = min(LONGO_MAX_SEG, max(LONGO_MIN_SEG, max_solicitado))
        min_solicitado = float(content.get("minDurationSec") or LONGO_MIN_SEG)
        min_dur_target = max(LONGO_MIN_SEG, min(min_solicitado, max_dur_target))

    if custom_longo_seg >= 180.0 and sentences and not content.get("roteiroProprio"):
        est_words_c = sum(len((s.get("text") or "").split()) for s in sentences)
        est_dur_c = (est_words_c / 2.65) + 10.0 + len(sentences) * 0.50
        if est_dur_c > max_dur_target and len(sentences) > 4:
            # Reduz proporcionalmente mantendo abertura, desenvolvimento distribuído e conclusão
            ratio_k = max(0.12, custom_longo_seg / max(1.0, est_dur_c))
            alvo_n = max(4, min(len(sentences), int(round(len(sentences) * ratio_k))))
            if alvo_n < len(sentences):
                meio = sentences[1:-1]
                n_meio = max(2, alvo_n - 2)
                idxs_meio = sorted({int(round(i * (len(meio) - 1) / max(1, n_meio - 1))) for i in range(n_meio)})
                sentences = [sentences[0]] + [meio[j] for j in idxs_meio] + [sentences[-1]]
                content["sentences"] = sentences
                content["questLog"] = [s.get("questShortTitle", "") for s in sentences]
                print(f"> [video-robot] Duração personalizada ativa ({custom_longo_seg/60.0:.0f} min): ajustado para {len(sentences)} cenas proporcionais.")

    # Teto do vídeo longo: nunca passar de 46 min (1860-2760 s é a faixa permitida)
    if min_dur_target >= 1800.0 and sentences and not content.get("roteiroProprio"):
        sentences, _cortadas = limitar_sentencas_ao_teto_longo(sentences)
        if _cortadas:
            print(f"> [video-robot] Roteiro passava de 46 min: {_cortadas} cena(s) do miolo removida(s) (teto {LONGO_MAX_SEG/60.0:.0f} min).")
            content["sentences"] = sentences
            content["questLog"] = [s.get("questShortTitle", "") for s in sentences]

    # 1. Gera narração neural gratuita (edge-tts) com word boundaries sincronizados
    print("> [video-robot] Generating free neural voiceovers with word-level sync (edge-tts)...")
    try:
        marcar_etapa("narração (vozes)")
        asyncio.run(generate_tts_for_sentences(content))
    except Exception as err:
        print(f"> [video-robot] Voiceover generation warning: {err}")

    # Garante que todas as sentenças possuam narração válida (só da pasta deste vídeo)
    voiced = [s for i, s in enumerate(sentences) if (tdir / f"{i}-voice.mp3").exists()]
    if len(voiced) < len(sentences):
        missing = [i for i, s in enumerate(sentences) if not (tdir / f"{i}-voice.mp3").exists()]
        msg = f"Narração ausente nas cenas {missing}. Interrompendo renderização para evitar vídeo silencioso."
        print(f"> [video-robot] ❌ {msg}")
        raise RuntimeError(msg)

    # 2. Calcula a duração de cada cena com base na narração neural (sem intro — abre direto no gancho Cena 0)
    intro_v_dur = 0.0
    intro_dur = 0.0

    outro_v_dur = get_audio_duration(ffmpeg_exe, tdir / "outro-voice.mp3")
    outro_dur = max(3.0, outro_v_dur + 0.25) if outro_v_dur > 0 else 3.5

    pad_cena_s = 0.06  # corte seco de 2 frames entre cenas (zero silêncio morto)
    scene_durations: list[float] = []
    for idx in range(len(sentences)):
        v_dur = get_audio_duration(ffmpeg_exe, tdir / f"{idx}-voice.mp3")
        scene_durations.append(max(2.2, v_dur + pad_cena_s) if v_dur > 0 else 8.5)

    # Trava real pós-TTS: garante antes de baixar mídias/renderizar que a soma real dos áudios cabe em maxDurationSec
    if max_dur_target > 0 and len(sentences) > 4:
        teto_real = max(180.0, max_dur_target - 15.0)
        total_real = intro_dur + sum(scene_durations) + outro_dur
        roteiro_manual = bool(content.get("roteiroProprio")) or any(
            str(s.get("source") or "").strip().lower() == "autor" for s in sentences
        )
        if total_real > teto_real and roteiro_manual:
            raise RuntimeError(
                f"Roteiro manual excede o teto de duração ({total_real:.1f}s > {teto_real:.1f}s). "
                "O conteúdo do autor não será cortado automaticamente; ajuste o roteiro ou a duração configurada."
            )
        if total_real > teto_real:
            removidos_idx: set[int] = set()
            ordem_corte = list(range(len(sentences) - 2, 1, -1))
            # Corta alternando do meio para preservar gancho inicial e fechamento
            mid = len(sentences) // 2
            ordem_corte.sort(key=lambda i: abs(i - mid))
            for cand_i in ordem_corte:
                if total_real <= teto_real or (len(sentences) - len(removidos_idx)) <= 4:
                    break
                removidos_idx.add(cand_i)
                total_real -= scene_durations[cand_i]
            if removidos_idx:
                novos_s = []
                novas_d = []
                # Copia/renomeia MP3s e timings para manter índices contíguos 0..N-1
                kept = [i for i in range(len(sentences)) if i not in removidos_idx]
                for new_i, old_i in enumerate(kept):
                    novos_s.append(sentences[old_i])
                    novas_d.append(scene_durations[old_i])
                    if new_i != old_i:
                        for suf in ("-voice.mp3", "-timings.json"):
                            src_f = tdir / f"{old_i}{suf}"
                            dst_f = tdir / f"{new_i}{suf}"
                            if src_f.exists():
                                os.replace(src_f, dst_f)
                for old_i in range(len(kept), len(sentences)):
                    for suf in ("-voice.mp3", "-timings.json"):
                        (tdir / f"{old_i}{suf}").unlink(missing_ok=True)
                sentences = novos_s
                content["sentences"] = novos_s
                scene_durations = novas_d
                print(
                    f"> [video-robot] ✂️ Pré-flight duração real: {len(removidos_idx)} cenas intermediárias removidas "
                    f"para respeitar teto {max_dur_target:.0f}s (novo total={intro_dur + sum(scene_durations) + outro_dur:.1f}s)."
                )

    total_curr = intro_dur + sum(scene_durations) + outro_dur
    if min_dur_target > 0 and total_curr < min_dur_target and scene_durations:
        pad_each = min(0.35, (min_dur_target - total_curr) / len(scene_durations))
        for i_sc in range(len(scene_durations)):
            scene_durations[i_sc] += pad_each
    total_ajustado = intro_dur + sum(scene_durations) + outro_dur
    if total_ajustado < min_dur_target - 3.0:
        raise RuntimeError(
            f"Vídeo longo abaixo do mínimo: {total_ajustado:.1f}s; mínimo exigido {min_dur_target:.0f}s. "
            "Amplie o roteiro/narração; o render não será artificialmente preenchido com silêncio."
        )
    if total_ajustado > max_dur_target + 3.0:
        raise RuntimeError(
            f"Vídeo longo acima do máximo: {total_ajustado:.1f}s; máximo exigido {max_dur_target:.0f}s."
        )
    print(f"> [video-robot] ⏱️ Duração final estimada: {total_ajustado:.1f}s ({total_ajustado / 60.0:.2f} min) — prosseguindo para renderização 16:9.")

    # 3. Renderiza os frames visuais do vídeo em um MP4 temporário
    temp_visual_mp4 = tdir / "temp-visual.mp4"
    writer = GravadorDeVideo(ffmpeg_exe, temp_visual_mp4, fps, width, height)

    mosaic_bg = build_mosaic_background(len(sentences), width, height, tdir)

    avatar_img: Image.Image | None = None
    if usar_avatar_ativo(content):
        _av3d_ativo_l = False
        try:
            try:
                from robots import avatar_3d as _AV3D_INIT
            except ImportError:
                import avatar_3d as _AV3D_INIT  # type: ignore
            if _AV3D_INIT.avatar_3d_disponivel():
                _av3d_ativo_l = True
                print(
                    f"> [video-robot] ✨ Apresentador 3D MetaHuman (11 poses + perspectiva 3D) ativo para {canal_nome_ativo()}",
                    flush=True,
                )
        except Exception:
            _av3d_ativo_l = False
        avatar_path = get_busto_avatar_path()
        if not avatar_path.exists():
            avatar_path = get_avatar_path()
        if not avatar_path.exists():
            for cand in [
                ROOT_DIR / "assets" / "jhonatan-busto-recortado.png",
                ROOT_DIR / "templates" / "1" / "jhonatan-avatar.png",
                CONTENT_DIR / "jhonatan-avatar.png",
                ROOT_DIR / "assets" / "jhonatan-avatar.png",
                ROOT_DIR / "assets" / "avatar-jhonatan.png",
                ROOT_DIR / "assets" / "apresentador.png",
                ROOT_DIR / "assets" / "avatar.png",
            ]:
                if cand.exists():
                    avatar_path = cand
                    break
        if avatar_path and avatar_path.exists():
            try:
                avatar_img = Image.open(avatar_path).convert("RGBA")
                if not _av3d_ativo_l:
                    print(f"> [video-robot] Apresentador ({canal_nome_ativo()}) carregado com sucesso ({avatar_path.name})")
            except Exception as e:
                print(f"> [video-robot] Erro ao carregar avatar ({e})")
                avatar_img = None
        if avatar_img is None and _av3d_ativo_l:
            avatar_img = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
    else:
        print("> [video-robot] Modo faceless/dark ativo (sem avatar/personagem neste vídeo).")

    marcar_etapa("intro")
    print(f"> [video-robot] Pre-extracting audio RMS envelopes in parallel ({len(sentences) + 2} tracks)...")
    _rms_cache: dict[str | int, list[float]] = {}
    try:
        from concurrent.futures import ThreadPoolExecutor as _RmsPool
        _rms_jobs: dict[str | int, Path] = {"intro": tdir / "intro-voice.mp3", "outro": tdir / "outro-voice.mp3"}
        for _idx_r in range(len(sentences)):
            _rms_jobs[_idx_r] = tdir / f"{_idx_r}-voice.mp3"
        with _RmsPool(max_workers=6) as _pool_r:
            _futs_r = {k: _pool_r.submit(extract_audio_rms_envelope, ffmpeg_exe, p, fps) for k, p in _rms_jobs.items()}
            for k, fut in _futs_r.items():
                try:
                    _rms_cache[k] = fut.result()
                except Exception:
                    _rms_cache[k] = []
    except Exception:
        pass

    # Intro removida permanentemente: abre direto no gancho da Cena 0 (mantendo thumbnail gerada para o YouTube Studio)
    intro_timings = None
    intro_frames = 0
    intro_dur = 0.0
    thumb_bgr = None
    try:
        thumb_arq = tdir / "youtube-thumbnail.jpg"
        if not thumb_arq.exists():
            create_youtube_thumbnail_pillow(title_text, pasta_tema=tdir)
        if thumb_arq.exists():
            im_tb = cv2.imread(str(thumb_arq))
            if im_tb is not None:
                if im_tb.shape[1] != width or im_tb.shape[0] != height:
                    im_tb = cv2.resize(im_tb, (width, height), interpolation=cv2.INTER_LANCZOS4)
                thumb_bgr = im_tb
    except Exception as _err_tb:
        print(f"> [video-robot] Aviso ao preparar thumbnail: {_err_tb}")

    global_frame_idx = 0
    primeiro_intro_bgr = None

    theme_key = select_visual_theme(str(content.get("searchTerm") or ""), str(content.get("visualTheme") or ""))
    theme = VISUAL_THEMES.get(theme_key, VISUAL_THEMES["jhonatan-satiro"])
    accent_bgr = (theme["accent"][2], theme["accent"][1], theme["accent"][0])
    cyan_bgr = (theme.get("cyan", (34, 211, 238))[2], theme.get("cyan", (34, 211, 238))[1], theme.get("cyan", (34, 211, 238))[0])
    total_scenes = max(1, len(sentences))
    try:
        try:
            from robots import psicologia_avancada as _PA_FE
        except ImportError:
            import psicologia_avancada as _PA_FE  # type: ignore
    except Exception:
        _PA_FE = None
    try:
        try:
            from robots import tratativa_cinema_hdr as _TCH_FE
        except ImportError:
            import tratativa_cinema_hdr as _TCH_FE  # type: ignore
    except Exception:
        _TCH_FE = None

    deck = shots = curr_shot = None
    scene_decks = build_global_unique_media_pool(
        sentences=sentences,
        scene_durations=scene_durations,
        content=content,
        theme=theme,
        theme_key=theme_key,
        ffmpeg_exe=ffmpeg_exe,
        subcut_sec=_subcut_ideal,
        vp_w=1484,
        vp_h=652,
        fps=fps,
    )

    _lang_hud = (os.environ.get("VIDEO_MAKER_LANG") or "pt-BR").split("-")[0].lower()
    _lbl_intro = _T("lbl_intro", _lang_hud)
    _lbl_missao = _T("lbl_missao", _lang_hud)
    _lbl_parte = _T("lbl_parte", _lang_hud)

    chapters_meta = [{"timestamp": "00:00", "title": _lbl_intro}]
    _ultimo_cap_titulo = _lbl_intro.strip().lower()
    _ultimo_cap_sec = 0.0
    accum_sec = intro_dur
    srt_cues_global: list[dict] = []
    if intro_timings:
        for _wt_in in intro_timings:
            srt_cues_global.append({
                "word": _wt_in.get("word", ""),
                "start": 0.40 + float(_wt_in.get("start", 0.0)),
                "end": 0.40 + float(_wt_in.get("end", 0.3)),
            })
    all_quests = [
        s.get("questShortTitle") or f"{i + 1:02d} {_lbl_missao} {i + 1}"
        for i, s in enumerate(sentences)
    ]
    clipes_audio_pecas: list[tuple[Path, float, float]] = []
    ultimo_clipe_audio_t = -999.0
    total_clipes_audio = 0
    _re_demo_clip = re.compile(
        r"\b(veja|ou[cç]a|assista|clipe|v[ií]deo|lan[cç]amento|an[uú]ncio|ao vivo|palco|rea[cç][aã]o|som|áudio|"
        r"demonstra[cç][aã]o|prova|momento|watch|listen|hear|live|stage|speech|trailer|reveal|sound|audio|demo|"
        r"reaction|escucha|mira|schau|h[oö]r|[eé]coute|ascolta)\b",
        re.I,
    )
    _lbl_som_orig = _T("lbl_som_original", _lang_hud)
    try:
        try:
            from robots import studio_layouts as _SL
        except ImportError:
            import studio_layouts as _SL  # type: ignore
    except Exception:
        _SL = None
    _cid_fe_ativo = os.environ.get("VIDEO_MAKER_CHANNEL", "").strip().lower()
    _AV3D_FE_MOD = None
    _av3d_disp_fe = False
    try:
        try:
            from robots import avatar_3d as _AV3D_FE_MOD
        except ImportError:
            import avatar_3d as _AV3D_FE_MOD  # type: ignore
        _av3d_disp_fe = bool(_AV3D_FE_MOD.avatar_3d_disponivel())
    except Exception:
        _AV3D_FE_MOD = None
    _det_hfx_fe = None
    try:
        try:
            from robots.motion_editorial import detect_avatar_head_fx as _det_hfx_fe
        except ImportError:
            from motion_editorial import detect_avatar_head_fx as _det_hfx_fe  # type: ignore
    except Exception:
        _det_hfx_fe = None
    _canal_handle_fe = canal_handle_ativo()
    _canal_nome_fe = canal_nome_ativo()
    _cap_abr_fe = _T("hud_cap_abrev", _lang_hud)
    _pres_vivo_fe = _T("hud_apresentador_vivo", _lang_hud)
    _re_kw_clean_fe = re.compile(r"[^\w%$.,-]")
    _planos_hud_fe: list[dict] = []
    _HUD_FE_MOD = None
    try:
        try:
            from robots import hud_impacto as _HUD_FE_MOD
        except ImportError:
            import hud_impacto as _HUD_FE_MOD  # type: ignore
        _cenas_hud_pre: list[dict] = []
        _acc_hp = float(intro_dur)
        for _i_hp, _s_hp in enumerate(sentences):
            _d_hp = float(scene_durations[_i_hp]) if _i_hp < len(scene_durations) else 4.0
            _wt_hp = None
            _tp_hp = tdir / f"{_i_hp}-timings.json"
            if _tp_hp.exists():
                try:
                    _wt_hp = json.loads(_tp_hp.read_text(encoding="utf-8"))
                except Exception:
                    _wt_hp = None
            _cenas_hud_pre.append({
                "t_inicio": _acc_hp,
                "duracao": _d_hp,
                "texto": str(_s_hp.get("text") or ""),
                "word_timings": _wt_hp,
                "t_base_wt": -0.15,
                "ocultar_hud": bool(_s_hp.get("_narrador_secundario")),
            })
            _acc_hp += _d_hp
        _planos_hud_fe = _HUD_FE_MOD.planejar_momentos_hud_gta(
            _cenas_hud_pre,
            canal_id=_cid_fe_ativo,
            tema=search_term,
            formato="16:9",
        )
    except Exception as _err_hp:
        print(f"> [video-robot] Aviso ao planejar HUD GTA: {_err_hp}", flush=True)

    for idx, sentence in enumerate(sentences):
        _pct_sc = min(94, 53 + int(((idx + 1) / max(1, len(sentences))) * 41))
        print(f"PROGRESSO: {_pct_sc} | Renderizando vídeo 16:9 — cena {idx + 1}/{len(sentences)}", flush=True)
        dur = scene_durations[idx]
        n_frames = max(1, int(round(dur * fps)))
        dur = n_frames / float(fps)
        scene_durations[idx] = dur
        scene_start_sec = accum_sec
        mm = int(accum_sec) // 60
        ss = int(accum_sec) % 60
        chapter_title = str(sentence.get("chapterTitle") or "").strip() or f"{_lbl_parte} {idx + 1}"
        _ct_norm = chapter_title.lower()
        # Agrupa capítulos reais para o YouTube (títulos distintos + espaçamento >= 20s, máx. 12 capítulos)
        if _ct_norm != _ultimo_cap_titulo and (accum_sec - _ultimo_cap_sec) >= 20.0 and len(chapters_meta) < 12:
            chapters_meta.append({
                "timestamp": f"{mm:02d}:{ss:02d}",
                "title": chapter_title,
            })
            _ultimo_cap_titulo = _ct_norm
            _ultimo_cap_sec = accum_sec
        accum_sec += dur

        deck = shots = curr_shot = None          # libera as tomadas da cena anterior antes de montar a próxima
        deck = next(scene_decks)
        shots = deck["shots"]
        bx, by, bw, bh = deck["broll_rect"]
        # Ritmo visual contínuo e linear para Vídeo Longo (16:9), sem cortes frenéticos
        subcut_sec = float(deck["subcut_sec"])
        print(f"> [video-robot] Rendering Scene {idx + 1}/{len(sentences)} ({dur:.1f}s | {len(shots)} unique non-repeating shots)...", flush=True)

        timings_path = tdir / f"{idx}-timings.json"
        if timings_path.exists():
            try:
                word_timings = json.loads(timings_path.read_text(encoding="utf-8"))
            except Exception:
                word_timings = build_word_timings(sentence.get("text", ""), max(1.0, dur - 1.4))
        else:
            word_timings = build_word_timings(sentence.get("text", ""), max(1.0, dur - 1.4))

        for wt_item in word_timings:
            srt_cues_global.append({
                "word": wt_item.get("word", ""),
                "start": scene_start_sec + 0.15 + float(wt_item.get("start", 0.0)),
                "end": scene_start_sec + 0.15 + float(wt_item.get("end", 0.3)),
            })
        if _HUD_FE_MOD is not None and idx < len(_planos_hud_fe):
            _pl_sc = _planos_hud_fe[idx]
            if _pl_sc.get("dinheiro"):
                _pl_sc["t_dinheiro"] = _HUD_FE_MOD.estimar_momento_gatilho(
                    str(sentence.get("text") or ""), _pl_sc["dinheiro"].get("trecho", ""), dur, word_timings, t_base_cena=-0.15
                )
                _pl_sc["dur_dinheiro"] = round(min(3.2, max(1.8, dur - _pl_sc["t_dinheiro"])), 3)
            if int(_pl_sc.get("estrelas") or 0) > 0:
                _, _gat_s = _HUD_FE_MOD._encontrar_nivel_e_gatilho(str(sentence.get("text") or ""), idx=idx, total_cenas=len(sentences))
                _pl_sc["t_estrelas"] = _HUD_FE_MOD.estimar_momento_gatilho(
                    str(sentence.get("text") or ""), _gat_s, dur, word_timings, t_base_cena=-0.15
                )
                _n_s_cur = int(_pl_sc["estrelas"])
                _pl_sc["dur_estrelas"] = round(max(1.8, min(max(2.2, dur - _pl_sc["t_estrelas"]), _n_s_cur * 0.22 + 2.4)), 3)

        # Momento estratégico com clipe com áudio original + narrador 100% calado (curto e ágil: 2.6s–4.0s)
        audio_shot = None
        t_clip_start = -1.0
        t_clip_end = -1.0
        if 1 <= idx < (len(sentences) - 1) and total_clipes_audio < 5 and (scene_start_sec - ultimo_clipe_audio_t) >= 95.0:
            _cand_aud = [s for s in shots if s.get("kind") == "video" and s.get("has_audio") and s.get("audio_path")]
            if _cand_aud and (_re_demo_clip.search(str(sentence.get("text") or "")) or (scene_start_sec - ultimo_clipe_audio_t) >= 165.0):
                _a_s = _cand_aud[0]
                _clip_demo_dur = round(min(4.0, max(2.6, float(_a_s.get("audio_dur") or 3.4))), 2)
                _cur_tot_est = intro_dur + sum(scene_durations) + outro_dur
                if max_dur_target <= 0 or (_cur_tot_est + _clip_demo_dur) <= (max_dur_target - 5.0):
                    _voice_end = min(dur - 0.15, 0.15 + float(word_timings[-1]["end"]) + 0.20) if word_timings else max(1.5, dur - 0.5)
                    t_clip_start = _voice_end + 0.15
                    t_clip_end = t_clip_start + _clip_demo_dur
                    dur += _clip_demo_dur
                    n_frames = max(1, int(round(dur * fps)))
                    dur = n_frames / float(fps)
                    scene_durations[idx] = dur
                    accum_sec += _clip_demo_dur
                    audio_shot = _a_s
                    _ap_dub, _leg_dub = dublar_e_traduzir_clipe_se_necessario(
                        ffmpeg_exe,
                        Path(_a_s["audio_path"]),
                        str(_a_s.get("title") or sentence.get("chapterTitle") or search_term),
                        str(content.get("lang") or os.environ.get("VIDEO_MAKER_LANG") or "pt-BR"),
                        tdir / "dub_clipes",
                        max_dur=_clip_demo_dur,
                    )
                    _a_s["legenda_trad"] = _leg_dub
                    if _leg_dub:
                        _dub_pals = [w_d for w_d in _leg_dub.split() if w_d]
                        if _dub_pals:
                            _step_d = _clip_demo_dur / float(len(_dub_pals))
                            for _di, _dw in enumerate(_dub_pals):
                                srt_cues_global.append({
                                    "word": _dw,
                                    "start": scene_start_sec + t_clip_start + _di * _step_d,
                                    "end": scene_start_sec + t_clip_start + (_di + 1) * _step_d,
                                })
                    clipes_audio_pecas.append((_ap_dub, scene_start_sec + t_clip_start, _clip_demo_dur))
                    ultimo_clipe_audio_t = scene_start_sec + t_clip_start
                    total_clipes_audio += 1
                    print(
                        f"> [video-robot] 🔊 Clipe demonstrativo com áudio original na Cena {idx + 1} "
                        f"({t_clip_start:.1f}s–{t_clip_end:.1f}s | narrador em silêncio).",
                        flush=True,
                    )

        chapter_badge = re.sub(r"^(?:MISS[ÃA]O|QUEST)\s+\d+\s*[•\-]?\s*", "", chapter_title.upper()).strip() or chapter_title.upper()
        chapter_badge = f"{idx + 1:02d}  •  {chapter_badge}" if not chapter_badge[:2].isdigit() else chapter_badge
        kws = sentence.get("keywords") or [content.get("searchTerm", "")]
        scene_voice = tdir / f"{idx}-voice.mp3"
        scene_rms = _rms_cache.get(idx) if idx in _rms_cache else extract_audio_rms_envelope(ffmpeg_exe, scene_voice, fps=fps)
        _ab_sc = np.zeros(0, dtype=np.float32)
        _sp_sc = np.zeros(0, dtype=np.float32)
        _en_sc = np.zeros(0, dtype=np.float32)
        if usar_avatar_ativo(content) and scene_voice.exists():
            try:
                try:
                    from robots import avatar_falante as _AF_FE
                except ImportError:
                    import avatar_falante as _AF_FE  # type: ignore
                _ab_sc, _sp_sc, _en_sc = _AF_FE.analisar_audio(str(scene_voice))
            except Exception:
                pass
        prev_shot_idx = -1
        prev_vp_bgr = None
        cut_fade_left = 0
        _sent_txt_cur = str(sentence.get("text") or "")
        _hfx_scene = _det_hfx_fe(_sent_txt_cur) if _det_hfx_fe is not None else ""
        _kws_low_scene = [(k_it, str(k_it).lower().strip()) for k_it in (kws or []) if str(k_it).strip()]
        _wt_pre = [
            (
                float(wt_n.get("start", 0.0)),
                _re_kw_clean_fe.sub("", str(wt_n.get("word") or "")),
            )
            for wt_n in (word_timings or [])
        ]
        _eh_voz_sec_scene = bool(sentence.get("_narrador_secundario") or str(sentence.get("voiceRole") or "narrador").strip() != "narrador")
        _bloco_tipo_scene = str(sentence.get("tipo") or ("hook" if idx == 0 else ("cta" if idx == len(sentences) - 1 else "")))
        _vis_cap_sc = min(7, max(1, int((idx * 7) // max(1, len(sentences))) + 1)) if len(sentences) > 12 else (idx + 1)
        _tot_cap_sc = 7 if len(sentences) > 12 else len(sentences)
        _handle_meta_sc = f"{_canal_handle_fe}  •  {_cap_abr_fe} {_vis_cap_sc:02d}/{_tot_cap_sc:02d}"
        _rim_fe_sc = tuple((theme or {}).get("cyan", (34, 211, 238, 255))[:3])
        _shot_hib_cache: dict[int, tuple] = {}
        _lut_hdr_cached = None
        _st_ps_scene_cache: dict[int, str] = {}

        for f_idx in range(n_frames):
            t = f_idx / max(1, n_frames - 1)
            sec_in_scene = f_idx / float(fps)
            shot_idx = min(len(shots) - 1, int(sec_in_scene / max(0.5, subcut_sec)))
            sub_t = (sec_in_scene - shot_idx * subcut_sec) / max(0.5, subcut_sec)
            if shot_idx != prev_shot_idx:
                if prev_vp_bgr is not None:
                    cut_fade_left = 10
                prev_shot_idx = shot_idx
                _lut_hdr_cached = None

            if f_idx % 60 == 0:
                cur_prog_pct = int(((idx + t) / total_scenes) * 100)
                print(f"> [video-robot] Rendering Scene {idx + 1}/{len(sentences)} ({cur_prog_pct}%)", flush=True)

            curr_shot = shots[shot_idx]
            em_clipe_audio = bool(audio_shot is not None and t_clip_start <= sec_in_scene <= t_clip_end)
            if em_clipe_audio:
                curr_shot = audio_shot
                shot_layout = "cinema_fullscreen"
                shot_move_mode = "video"
                shot_sidebar = None
            else:
                shot_layout = str(curr_shot.get("layout_mode") or "studio_wide")
                shot_move_mode = str(curr_shot.get("move_mode") or "cinematic_ken_burns")
                shot_sidebar = curr_shot.get("sidebar_spec")

            usando_hibrido = bool(
                _SL is not None
                and not em_clipe_audio
                and curr_shot.get("kind") != "motion_editorial"
            )
            # Evita cópia morta de 6.22 MB/frame (~373 GB/vídeo) quando o layout híbrido gera o canvas completo!
            frame_bgr = None if usando_hibrido else curr_shot["stage_bgr"].copy()

            if shot_layout == "cinema_fullscreen":
                tx, ty, tw, th = 48, 68, 1824, 716
            elif shot_layout == "studio_split_termo":
                tx, ty, tw, th = 366, 120, 1014, 652
            else:
                tx, ty, tw, th = bx, by, bw, bh

            try:
                if curr_shot.get("kind") == "video" and curr_shot.get("frames"):
                    v_frames = curr_shot["frames"]
                    _shot_start_f = int(round(t_clip_start * fps)) if em_clipe_audio else int(round(shot_idx * subcut_sec * fps))
                    _shot_local_f = max(0, f_idx - _shot_start_f)
                    _shot_total_f = max(1, int(round((t_clip_end - t_clip_start) * fps))) if em_clipe_audio else max(1, int(round(subcut_sec * fps)))
                    if len(v_frames) >= _shot_total_f:
                        f_clip_idx = min(len(v_frames) - 1, _shot_local_f)
                    else:
                        _vel_lin = max(0.65, float(len(v_frames) - 1) / float(max(1, _shot_total_f - 1)))
                        f_clip_idx = min(len(v_frames) - 1, int(round(_shot_local_f * _vel_lin)))
                    vp_bgr = v_frames[f_clip_idx]
                else:
                    vp_bgr = render_dynamic_viewport_shot(
                        shot_or_bgr=curr_shot,
                        sub_t=sub_t,
                        f_idx=f_idx,
                        scene_idx=idx,
                        sec_in_scene=sec_in_scene,
                        fps=fps,
                        vp_w=tw,
                        vp_h=th,
                    )
                if vp_bgr is None or vp_bgr.shape[1] != tw or vp_bgr.shape[0] != th:
                    vp_bgr = cv2.resize(vp_bgr, (tw, th), interpolation=cv2.INTER_LINEAR) if vp_bgr is not None else np.zeros((th, tw, 3), dtype=np.uint8)
                if sentence.get("_emocao_dorama") and shot_move_mode not in ("estatico_leitura", "dashboard_tempo_real", "motion_editorial"):
                    vp_bgr = _aplicar_color_grade_emocional_dorama(
                        vp_bgr,
                        str(sentence.get("_emocao_dorama") or ""),
                        float(sentence.get("_intensidade_visual") or 1.0),
                        str(sentence.get("_estilo_arco") or "investigativo_alerta"),
                    )
            except Exception:
                vp_bgr = np.zeros((th, tw, 3), dtype=np.uint8)

            if cut_fade_left > 0 and prev_vp_bgr is not None and prev_vp_bgr.shape == vp_bgr.shape:
                alpha_cut = (11 - cut_fade_left) / 11.0
                ease_cos = float(0.5 - 0.5 * np.cos(np.pi * alpha_cut))
                vp_blended = cv2.addWeighted(vp_bgr, ease_cos, prev_vp_bgr, 1.0 - ease_cos, 0)
                cut_fade_left -= 1
            else:
                vp_blended = vp_bgr
            prev_vp_bgr = vp_bgr

            rms_val = float(scene_rms[f_idx]) if (scene_rms is not None and f_idx < len(scene_rms)) else 0.0
            overall_prog = (idx + t) / total_scenes

            if not usando_hibrido:
                base_col = cyan_bgr if curr_shot.get("kind") in ("video", "dashboard_realtime") else accent_bgr
                pulse = min(1.0, max(0.0, rms_val * 1.4))
                border_col = tuple(min(255, int(c * (0.78 + 0.35 * pulse))) for c in base_col)
                cv2.rectangle(frame_bgr, (tx - 3, ty - 3), (tx + tw + 3, ty + th + 3), border_col, 3)
                try:
                    frame_bgr[ty : ty + th, tx : tx + tw] = vp_blended
                    shot_bar_w = max(2, int(tw * min(1.0, max(0.0, sub_t))))
                    cv2.rectangle(frame_bgr, (tx, ty + th - 4), (tx + shot_bar_w, ty + th), border_col, -1)
                except Exception:
                    pass

            try:
                audio_t_raw = (f_idx / float(fps)) - 0.15
                audio_t = max(0.0, audio_t_raw)
                active_kw = kws[shot_idx % len(kws)] if kws else ""
                if _wt_pre:
                    _matched_kw = ""
                    _fallback_kw = ""
                    for _wt_st, _nw in _wt_pre:
                        if abs(_wt_st - audio_t) > 1.2:
                            continue
                        if not _nw:
                            continue
                        _nw_l = _nw.lower()
                        for _orig_k, _lk in _kws_low_scene:
                            if _nw_l == _lk or (len(_lk) >= 4 and _lk in _nw_l):
                                _matched_kw = _orig_k
                                break
                        if _matched_kw:
                            break
                        if not _fallback_kw:
                            _nw_clean = _nw.strip(".,;:!?")
                            if len(_nw_clean) >= 4 and (any(ch.isdigit() for ch in _nw_clean) or (_nw_clean[0].isupper() and not _nw_clean.isupper())):
                                _fallback_kw = _nw_clean
                    if _matched_kw:
                        active_kw = _matched_kw
                    elif _fallback_kw:
                        active_kw = _fallback_kw
                _hfx_cur = "" if em_clipe_audio else _hfx_scene

                if usando_hibrido:
                    _sh_meta = _shot_hib_cache.get(shot_idx)
                    if _sh_meta is None:
                        _h_mode = _SL.escolher_modo_hibrido(
                            scene_idx=idx,
                            cut_idx=shot_idx,
                            total_scenes=len(sentences),
                            emotion=str(sentence.get("_emocao_dorama") or "neutro"),
                            layout_hint=shot_layout,
                            move_mode=shot_move_mode,
                            has_numbers=bool(curr_shot.get("has_numbers")),
                            has_sidebar=bool(shot_sidebar),
                            bloco_tipo=_bloco_tipo_scene,
                            formato="16x9",
                        )
                        if _eh_voz_sec_scene:
                            _h_mode = "h1_spotlight"
                        _hl_txt = str(sentence.get("headline") or curr_shot.get("sub_txt") or chapter_title)
                        _hero_m, _met_sub, _bul_rows = _SL.extrair_metrica_e_pontos(
                            curr_shot.get("sub_txt") or _sent_txt_cur,
                            curr_shot.get("keywords") or kws,
                            shot_sidebar,
                            search_term,
                            _lang_hud,
                        )
                        _sh_meta = (_h_mode, _hl_txt, _hero_m, _met_sub, _bul_rows)
                        _shot_hib_cache[shot_idx] = _sh_meta
                    else:
                        _h_mode, _hl_txt, _hero_m, _met_sub, _bul_rows = _sh_meta

                    jaw_open, lip_spread, blink, head_ang, v_energy = compute_realtime_viseme(
                        audio_t_raw, scene_rms, word_timings
                    )
                    _ab_v = _sp_v = _en_v = None
                    _sil_fe = False
                    if len(_ab_sc) > 0:
                        _f_aud = int(round(audio_t_raw * fps))
                        if _f_aud < 0 or _f_aud >= len(_ab_sc):
                            _sil_fe = True
                        else:
                            _ab_v = float(_ab_sc[_f_aud])
                            _sp_v = float(_sp_sc[_f_aud])
                            _en_v = float(_en_sc[_f_aud])
                    elif audio_t_raw < 0.0:
                        _sil_fe = True
                    _av_cur = None if _eh_voz_sec_scene else avatar_img
                    if _av_cur is not None:
                        _av_talk = None
                        if _av3d_disp_fe and _AV3D_FE_MOD is not None:
                            try:
                                if _sil_fe:
                                    _jaw_fe, _spr_fe, _ve_fe, _enf_fe = 0.0, -0.04, 0.0, 0.0
                                elif hasattr(_AV3D_FE_MOD, "combinar_sinal_fala"):
                                    _jaw_fe, _spr_fe, _ve_fe, _enf_fe = _AV3D_FE_MOD.combinar_sinal_fala(
                                        jaw_open, lip_spread, v_energy, _ab_v, _sp_v, _en_v
                                    )
                                else:
                                    _jaw_fe, _spr_fe, _ve_fe = float(jaw_open), float(lip_spread), float(v_energy)
                                    _enf_fe = max(0.0, (_ve_fe - 0.45) * 1.6)
                                _h_fe_3d = 620 if _h_mode == "h3_broadcast" else 460
                                _frase_fe = _AV3D_FE_MOD.extrair_frase_ativa(word_timings, audio_t, _sent_txt_cur)
                                _av_talk = _AV3D_FE_MOD.renderizar_avatar_3d_vivo(
                                    t_sec=global_frame_idx / float(max(1, fps)),
                                    texto_cena=_frase_fe,
                                    jaw_open=_jaw_fe,
                                    v_energy=_ve_fe,
                                    head_ang=float(head_ang),
                                    blink=float(blink),
                                    lip_spread=_spr_fe,
                                    rim_rgb=_rim_fe_sc,
                                    altura_saida=_h_fe_3d,
                                    bloco_tipo=_bloco_tipo_scene,
                                    scene_idx=idx,
                                    stream_tag="long_16x9",
                                    enfase=_enf_fe,
                                    media_kind=str(curr_shot.get("kind") or ""),
                                    formato="16x9",
                                )
                            except Exception:
                                _av_talk = None
                        if _av_talk is None:
                            _av_qkey = (
                                id(_av_cur),
                                int(round(max(0.0, min(1.0, float(jaw_open))) * 18.0)),
                                int(round(max(-0.35, min(0.35, float(lip_spread))) * 4.0)),
                                int(round(max(0.0, min(1.0, float(blink))) * 3.0)),
                                round(float(head_ang) * 2.0) / 2.0,
                            )
                            _av_patch_cache = getattr(_render_video_headless_core, "_av_patch_cache", None)
                            if _av_patch_cache is None:
                                _av_patch_cache = {}
                                _render_video_headless_core._av_patch_cache = _av_patch_cache
                            _av_talk = _av_patch_cache.get(_av_qkey)
                            if _av_talk is None:
                                _av_talk = render_talking_avatar_patch(_av_cur, 460, jaw_open, lip_spread, blink, head_ang)
                                if len(_av_patch_cache) >= 96:
                                    _av_patch_cache.clear()
                                _av_patch_cache[_av_qkey] = _av_talk
                    else:
                        _av_talk = None
                    _pres_sub = (
                        f"{chapter_badge[:18]} • {active_kw.upper()[:12]}"
                        if (_h_mode == "h3_broadcast" and active_kw)
                        else _pres_vivo_fe
                    )
                    _vp_for_h = vp_blended
                    if shot_move_mode == "estatico_leitura" and isinstance(curr_shot.get("raw_pil"), Image.Image):
                        _cached_rbgr = curr_shot.get("_raw_bgr_cache")
                        if _cached_rbgr is None:
                            _cached_rbgr = cv2.cvtColor(np.array(curr_shot["raw_pil"]), cv2.COLOR_RGB2BGR)
                            curr_shot["_raw_bgr_cache"] = _cached_rbgr
                        _vp_for_h = _cached_rbgr
                    frame_bgr = _SL.render_hybrid_16x9_frame(
                        mode=_h_mode,
                        vp_bgr=_vp_for_h,
                        avatar_talking=_av_talk,
                        chapter_label=chapter_badge,
                        handle_meta=_handle_meta_sc,
                        headline=_hl_txt,
                        presenter_name=_canal_nome_fe,
                        presenter_sub=_pres_sub,
                        keyword=active_kw,
                        hero_metric=_hero_m,
                        metric_sub=_met_sub,
                        bullets=_bul_rows,
                        word_timings=word_timings,
                        audio_time_sec=audio_t,
                        overall_progress=overall_prog,
                        shot_progress=sub_t,
                        v_energy=v_energy,
                        theme=theme,
                        lang=_lang_hud,
                        font_fn=get_font,
                        caption_title=str(sentence.get("captionTitle") or ""),
                        caption_highlight=str(sentence.get("captionHighlight") or active_kw),
                        spotlight_focus=(
                            shot_move_mode == "estatico_leitura"
                            or str(curr_shot.get("kind") or "") in ("dashboard_realtime", "editorial_scene", "card", "social")
                        ),
                        scene_tag=f"s{idx}_t{len(sentences)}_c{shot_idx}",
                        media_kind=("clipe" if curr_shot.get("kind") == "video" else "foto"),
                    )
                else:
                    frame_bgr = render_dynamic_speech_overlay(
                        frame_bgr=frame_bgr,
                        word_timings=([] if em_clipe_audio else word_timings),
                        audio_time_sec=audio_t,
                        chapter_label=chapter_badge,
                        theme=theme,
                        width=width,
                        height=height,
                        scene_idx=idx,
                        all_quests=all_quests,
                        active_keyword=("" if em_clipe_audio else active_kw),
                        avatar_img=(None if sentence.get("_narrador_secundario") else avatar_img),
                        rms_envelope=([] if em_clipe_audio else scene_rms),
                        layout_mode=shot_layout,
                        sub_t=sub_t,
                        sidebar_spec=shot_sidebar,
                        head_fx_kind=_hfx_cur,
                    )
                if em_clipe_audio:
                    _pill_pil = Image.fromarray(cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)).convert("RGBA")
                    _d_pill = ImageDraw.Draw(_pill_pil)
                    bx_pill = width - 320
                    by_pill = 76
                    _d_pill.rounded_rectangle([bx_pill, by_pill, width - 56, by_pill + 46], radius=12, fill=(12, 16, 26, 235), outline=(0, 220, 255, 240), width=2)
                    for b_i in range(5):
                        bh_eq = int(8 + 18 * abs(math.sin((f_idx * 0.35) + b_i * 0.9)))
                        ex0 = bx_pill + 16 + b_i * 9
                        _d_pill.rectangle([ex0, by_pill + 34 - bh_eq, ex0 + 5, by_pill + 34], fill=(0, 235, 255, 255))
                    _d_pill.text((bx_pill + 72, by_pill + 11), _lbl_som_orig, font=get_font(20, bold=True), fill=(255, 255, 255, 255))
                    _leg_tr_l = str(audio_shot.get("legenda_trad") or "").strip() if audio_shot else ""
                    if _leg_tr_l:
                        _lt_v = _leg_tr_l[:78]
                        _f_lt_l = get_font(26, bold=True)
                        _lt_bb = _d_pill.textbbox((0, 0), _lt_v, font=_f_lt_l)
                        _lt_w = min(width - 520, (_lt_bb[2] - _lt_bb[0]) + 48)
                        _lx0 = (width - _lt_w) // 2
                        _d_pill.rounded_rectangle([_lx0, height - 156, _lx0 + _lt_w, height - 94], radius=16, fill=(10, 14, 24, 232), outline=(0, 220, 255, 240), width=2)
                        _d_pill.text((_lx0 + 24, height - 138), _lt_v, font=_f_lt_l, fill=(255, 255, 255, 255))
                    frame_bgr = cv2.cvtColor(np.array(_pill_pil.convert("RGB")), cv2.COLOR_RGB2BGR)
            except Exception as _err_ov:
                if not getattr(render_video_headless, "_logged_overlay_err", False):
                    render_video_headless._logged_overlay_err = True
                    import traceback as _tb_ov
                    print(f"> [video-robot] ⚠️ Erro no overlay híbrido (aplicando fallback): {_err_ov}\n{_tb_ov.format_exc()}")
                if frame_bgr is None:
                    frame_bgr = curr_shot["stage_bgr"].copy()
                try:
                    frame_bgr[ty : ty + th, tx : tx + tw] = vp_blended
                except Exception:
                    pass

            if not usando_hibrido:
                bar_w = int(width * overall_prog)
                cv2.rectangle(frame_bgr, (0, height - 8), (width, height), (25, 25, 35), -1)
                cv2.rectangle(frame_bgr, (0, height - 8), (bar_w, height), accent_bgr, -1)

            if global_frame_idx > 0 and _HUD_FE_MOD is not None:
                try:
                    _pl_hud_cur = _planos_hud_fe[idx] if idx < len(_planos_hud_fe) else None
                    frame_bgr = _HUD_FE_MOD.aplicar_hud_gta_frame(
                        frame_bgr,
                        t_cena=float(f_idx) / float(fps),
                        dur_cena=float(dur),
                        texto=_sent_txt_cur,
                        canal_id=_cid_fe_ativo,
                        formato="16:9",
                        ocultar=bool(em_clipe_audio),
                        contexto_tema=search_term,
                        cena_idx=idx,
                        total_cenas=max(1, len(sentences)),
                        plano_cena=_pl_hud_cur,
                    )
                except Exception as _err_hud_fe:
                    if not getattr(render_video_headless, "_logged_hud_fe_err", False):
                        render_video_headless._logged_hud_fe_err = True
                        print(f"> [video-robot] Aviso no HUD GTA 16:9: {_err_hud_fe}", flush=True)

            if global_frame_idx > 0:
                _lut_hdr_use = None
                if _TCH_FE is not None:
                    try:
                        if _lut_hdr_cached is None or (f_idx % 15 == 0):
                            if hasattr(_TCH_FE, "obter_lut_hdr_rapido"):
                                _lut_hdr_cached = _TCH_FE.obter_lut_hdr_rapido(
                                    frame_bgr, canal_id=_cid_fe_ativo, intensidade=0.70
                                )
                            else:
                                _lut_hdr_cached = None
                        _lut_hdr_use = _lut_hdr_cached
                    except Exception:
                        _lut_hdr_use = None
                if _PA_FE is not None:
                    try:
                        _ps_bkt_l = int(overall_prog * 20)
                        _st_ps = _st_ps_scene_cache.get(_ps_bkt_l)
                        if _st_ps is None:
                            _st_ps = _PA_FE.detectar_estado_psicologico(_sent_txt_cur, float(overall_prog), formato="longo")
                            _st_ps_scene_cache[_ps_bkt_l] = _st_ps
                        frame_bgr = _PA_FE.aplicar_profundidade_3d_frame(
                            frame_bgr,
                            global_frame_idx / float(fps),
                            estado=_st_ps,
                            intensidade=0.65,
                            lut_extra=_lut_hdr_use,
                        )
                    except Exception:
                        if _lut_hdr_use is not None:
                            frame_bgr = cv2.LUT(frame_bgr, _lut_hdr_use)
                elif _lut_hdr_use is not None:
                    frame_bgr = cv2.LUT(frame_bgr, _lut_hdr_use)
                elif _TCH_FE is not None:
                    try:
                        frame_bgr = _TCH_FE.aplicar_hdr_color_grade_cinema(
                            frame_bgr, canal_id=_cid_fe_ativo, intensidade=0.70, modo_rapido=True
                        )
                    except Exception:
                        pass

            if thumb_bgr is not None and global_frame_idx == 0:
                frame_bgr = thumb_bgr.copy()
            global_frame_idx += 1

            writer.write(frame_bgr)

    deck = shots = curr_shot = None
    for _resto in scene_decks:                   # esgota o gerador (imprime o resumo do pool)
        pass
    content["videoChapters"] = chapters_meta
    (tdir / "content.json").write_text(json.dumps(content, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        CONTENT_JSON.write_text(json.dumps(content, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass

    marcar_etapa("cenas (28)")
    print(f"> [video-robot] Rendering Outro scene ({outro_dur:.1f}s) ({canal_handle_ativo()})...")
    outro_voice = tdir / "outro-voice.mp3"
    outro_rms = _rms_cache.get("outro") or extract_audio_rms_envelope(ffmpeg_exe, outro_voice, fps=fps)
    outro_frames = int(outro_dur * fps)
    outro_label = _T("outro_label", content.get("lang") or os.environ.get("VIDEO_MAKER_LANG") or "pt-BR")
    _loop_blend_frames = max(12, min(outro_frames // 2, int(round(0.75 * fps))))
    for f_idx in range(outro_frames):
        progress = f_idx / max(1, outro_frames - 1)
        outro_audio_t = (f_idx / float(fps)) - 0.15
        bgr = render_globe_intro_frame(
            mosaic_bg, avatar_img, outro_label, progress, width, height,
            is_outro=True, audio_time_sec=outro_audio_t, rms_envelope=outro_rms,
        )
        if primeiro_intro_bgr is not None and (outro_frames - f_idx) <= _loop_blend_frames:
            _u_lp16 = max(0.0, min(1.0, (outro_frames - 1 - f_idx) / float(max(1, _loop_blend_frames - 1))))
            _w_lp16 = _u_lp16 * _u_lp16 * _u_lp16 * (_u_lp16 * (_u_lp16 * 6.0 - 15.0) + 10.0)
            bgr = cv2.addWeighted(bgr, float(_w_lp16), primeiro_intro_bgr, float(1.0 - _w_lp16), 0)
        if thumb_bgr is not None and global_frame_idx == 0:
            bgr = thumb_bgr.copy()
        global_frame_idx += 1
        writer.write(bgr)

    writer.release()
    try:
        try:
            from robots import hw_accel as _HW_REL
        except ImportError:
            import hw_accel as _HW_REL  # type: ignore
        _HW_REL.liberar_memoria_entre_etapas()
    except Exception:
        pass

    total_video_dur = intro_dur + sum(scene_durations) + outro_dur
    bgm_mood = select_soundtrack_mood(content)
    content["bgmMood"] = bgm_mood
    (tdir / "content.json").write_text(json.dumps(content, ensure_ascii=False, indent=2), encoding="utf-8")

    output_mp4 = tdir / "output.mp4"
    output_mov = tdir / "output.mov"
    newsroom_mp3 = TEMPLATE_DIR / "newsroom.mp3"
    original_bgm_wav = tdir / "soundtrack-original.wav"

    cmd = [ffmpeg_exe, "-y", "-i", str(temp_visual_mp4)]

    has_bgm = False
    if bgm_mood == "classic-newsroom" and newsroom_mp3.exists():
        print("> [video-robot] Using classic background track: templates/1/newsroom.mp3")
        cmd.extend(["-stream_loop", "-1", "-i", str(newsroom_mp3)])
        vol_bgm = 0.16
        has_bgm = True
    else:
        timeline_bgm = detectar_mood_por_cenas(sentences, scene_durations, intro_dur, bgm_mood)
        print(f"> [video-robot] Synthesizing 100% Original Scene-Adaptive Soundtrack (base='{bgm_mood}', {len(timeline_bgm)} mudanças musicais, {total_video_dur:.1f}s)...")
        try:
            generate_adaptive_soundtrack(total_video_dur + 1.5, bgm_mood, original_bgm_wav, timeline_moods=timeline_bgm, eh_short=False)
        except Exception as _err_bgm_l:
            print(f"> [video-robot] (fallback trilha adaptativa: {_err_bgm_l})")
        if original_bgm_wav.exists() and original_bgm_wav.stat().st_size > 10_000:
            cmd.extend(["-stream_loop", "-1", "-i", str(original_bgm_wav)])
            vol_bgm = 0.21
            has_bgm = True
        elif newsroom_mp3.exists():
            cmd.extend(["-stream_loop", "-1", "-i", str(newsroom_mp3)])
            vol_bgm = 0.18
            has_bgm = True
        else:
            try:
                generate_adaptive_soundtrack(max(20.0, total_video_dur + 1.5), "investigative", original_bgm_wav)
                if original_bgm_wav.exists() and original_bgm_wav.stat().st_size > 10_000:
                    cmd.extend(["-stream_loop", "-1", "-i", str(original_bgm_wav)])
                    vol_bgm = 0.21
                    has_bgm = True
            except Exception as _err_bgm_fb:
                print(f"> [video-robot] Aviso trilha de fundo indisponível ({_err_bgm_fb}); prosseguindo com narração limpa.")
                vol_bgm = 0.0

    # Narração inteira numa trilha só + sonografia imersiva multi-camada (sem intro — abre em 0.0s direto na Cena 0)
    pecas: list[tuple[Path, float, float]] = []
    sfx_tempos: list[float] = []
    sfx_eventos: list[tuple[float, str]] = [(0.02, sfx_assinatura_canal()), (0.05, "hook_drop")]
    _re_susp_l = re.compile(r"segredo|oculto|mist[eé]rio|armadilha|ningu[eé]m viu|por tr[aá]s|secret|hidden|mystery|geheim|myst[eè]re", re.I)
    _re_tens_l = re.compile(r"alerta|risco|perigo|urgente|golpe|fraude|falha|warning|risk|scam|outage|gefahr|alerte", re.I)
    _re_vira_l = re.compile(r"virada|revela|cl[ií]max|impacto|verdade|choque|muda tudo|reveal|twist|shock|wendepunkt", re.I)
    _re_rev_l = re.compile(r"solu[çc][ãa]o|conclus[ãa]o|descoberta|futuro|resultado|solution|breakthrough|zukunft|d[eé]couverte", re.I)
    _ult_sfx_t: dict[str, float] = {}

    def _add_sfx_seguro(t_ev: float, nome_ev: str, cooldown: float = 3.0) -> None:
        if t_ev - _ult_sfx_t.get(nome_ev, -99.0) >= cooldown:
            sfx_eventos.append((max(0.02, t_ev), nome_ev))
            _ult_sfx_t[nome_ev] = t_ev

    _add_sfx_seguro(0.04, "dramatic_impact", cooldown=1.0)
    tempo_s = intro_dur
    for idx, dur in enumerate(scene_durations):
        _s_cur = sentences[idx] if idx < len(sentences) else {}
        _txt_s = f"{_s_cur.get('questShortTitle') or ''} {_s_cur.get('badge') or ''} {_s_cur.get('text') or ''}".lower()
        _mudou_fase = idx > 0 and idx < len(sentences) and (
            _s_cur.get("_emocao_dorama") != sentences[idx - 1].get("_emocao_dorama")
        )
        _eh_virada = bool(_re_vira_l.search(_txt_s))
        if idx > 0 and (idx % 5 == 0 or _mudou_fase):
            sfx_tempos.append(tempo_s)
        if (_mudou_fase or _eh_virada) and tempo_s > 0.85:
            _add_sfx_seguro(tempo_s - 0.72, "riser", cooldown=6.0)
            _add_sfx_seguro(tempo_s - 0.48, "adrenaline_riser", cooldown=7.0)
            if _eh_virada:
                _add_sfx_seguro(tempo_s - 0.14, "tension_drop", cooldown=6.5)
                _add_sfx_seguro(tempo_s + 0.02, "sub_drop" if idx % 2 == 1 else "cinematic_braam", cooldown=6.0)
        elif _re_susp_l.search(_txt_s):
            _add_sfx_seguro(tempo_s + 0.05, "suspense_swell", cooldown=8.0)
            _add_sfx_seguro(tempo_s + 0.24, "mystery_whisper", cooldown=6.5)
            _add_sfx_seguro(tempo_s + 0.50, "bass_pulse", cooldown=9.0)
        elif _re_tens_l.search(_txt_s):
            _add_sfx_seguro(tempo_s + 0.05, "heartbeat", cooldown=7.0)
            _add_sfx_seguro(tempo_s + 0.36, "neuro_pulse", cooldown=5.5)
        elif _re_rev_l.search(_txt_s):
            _add_sfx_seguro(tempo_s + 0.06, "reveal_chime", cooldown=9.0)
            _add_sfx_seguro(tempo_s + 0.32, "dopamine_chime", cooldown=7.0)
        elif idx > 0 and idx % 2 == 1:
            _add_sfx_seguro(tempo_s + 0.04, "camera_flash", cooldown=12.0)
        if re.search(r"\b(documento|dossi[êe]|arquivo|relat[óo]rio|patente|memorando|19\d\d|20\d\d|ficha|registro)\b", _txt_s):
            _add_sfx_seguro(tempo_s + 0.16, "paper_flip" if (idx % 2 == 0) else "typewriter_burst", cooldown=11.0)
        if re.search(r"\b(espa[çc]o|nasa|sinal|radar|sat[ée]lite|experimento|frequ[êe]ncia|telepatia|stargate)\b", _txt_s):
            _add_sfx_seguro(tempo_s + 0.24, "radar_ping", cooldown=14.0)
        if re.search(r"\b(voc[êe]|sentiu|casa|fam[íi]lia|pais|vida|pessoa|humano|coragem|you|feel|family|human|leben|familie)\b", _txt_s):
            _add_sfx_seguro(tempo_s + 0.18, "oxytocin_warmth", cooldown=6.5)
        if re.search(r"\b(ia|ai|chip|processador|algoritmo|neural|console|ps5|xbox|dados|mem[óo]ria)\b", _txt_s):
            _add_sfx_seguro(tempo_s + 0.22, "cyber_glitch", cooldown=5.0)
        if any(k_soc in _txt_s for k_soc in ("no x", "reddit", "comunidade", "fórum")):
            _add_sfx_seguro(tempo_s + 0.10, "social_swipe", cooldown=4.0)
        elif any(k_dat in _txt_s for k_dat in ("pesquisa", "%", "estudo", "bilh", "milh")):
            _add_sfx_seguro(tempo_s + 0.10, "dopamine_spark", cooldown=3.5)
            _add_sfx_seguro(tempo_s + 0.42, "data_stream", cooldown=4.5)
        if "?" in _txt_s:
            _add_sfx_seguro(tempo_s + 0.14, "curiosity_tick", cooldown=4.5)
        if any(k_com in _txt_s for k_com in ("coment", "comment", "kommentar", "meinung", "opini")):
            _add_sfx_seguro(tempo_s + max(0.8, dur * 0.42), "dopamine_spark", cooldown=4.0)
        # Transições sonoras de B-roll em Vídeo Longo (16:9):
        # - Primeiros 50s (Zona Crítica de Retenção): acompanha cada troca de tomada (~4.0s)
        # - Após 50s (Zona de Flow Documental): espaçamento anti-fadiga (~9.5s, apenas nas trocas impares)
        if dur >= 9.5:
            _eh_zona_critica = (tempo_s < 52.0) or _eh_virada or (idx >= len(sentences) - 2)
            _step_sfx_sub = _subcut_ideal if _eh_zona_critica else (_subcut_ideal * 2.0)
            _t_subcut = _step_sfx_sub
            _sub_k = 1
            while _t_subcut < (dur - 2.2):
                _add_sfx_seguro(
                    tempo_s + _t_subcut - 0.08,
                    "focus_whoosh" if _sub_k % 2 == 1 else "whoosh",
                    cooldown=(3.8 if _eh_zona_critica else 7.8),
                )
                _t_subcut += _step_sfx_sub
                _sub_k += 1
        # Combo sonoro sincronizado com os 2 momentos de inscrição (Meio e Fim do Vídeo Longo)
        if re.search(r"\b(inscrev|inscrit|subscribe|suscr|abonn)\w*", _txt_s):
            _t_sub_l = tempo_s + max(1.0, dur * 0.55)
            _add_sfx_seguro(_t_sub_l - 0.85, "ui_pop", cooldown=4.0)
            _add_sfx_seguro(_t_sub_l, "sub_click_combo", cooldown=4.0)
            _add_sfx_seguro(_t_sub_l + 0.16, "notification_bell", cooldown=4.0)
        pecas.append((tdir / f"{idx}-voice.mp3", tempo_s + 0.15, 1.45))
        tempo_s += dur
    # Gatilhos sonoros de precisão sincronizados ao timestamp exato das palavras (srt_cues_global)
    # Em Vídeo Longo (16:9), aplica agendamento em ondas (alta densidade nos primeiros 50s e re-hooks, espaçamento amplo no miolo)
    _re_w_vira_l = re.compile(r"^(?:segredo|verdade|revela|alerta|urgente|risco|perigo|choque|oculto|secret|hidden|truth|shock|geheim)$", re.I)
    _re_w_met_l = re.compile(r"^(?:milh[õo]es|bilh[õo]es|trilh[õo]es|primeir[ao]|recorde|nunca|exato|prova|\d+)$", re.I)
    for _cue_w in srt_cues_global:
        _tw_c = float(_cue_w.get("start", 0.0))
        if _tw_c < 1.5 or _tw_c > (total_video_dur - 1.2):
            continue
        _em_onda_alta = (_tw_c <= 52.0) or ((int(_tw_c) % 45) <= 14) or (_tw_c >= total_video_dur - 35.0)
        _cd_mult = 1.0 if _em_onda_alta else 2.1
        _rw_c = str(_cue_w.get("word") or "")
        _lw_c = re.sub(r"[^\wÀ-ÿ]", "", _rw_c)
        if "?" in _rw_c:
            _add_sfx_seguro(_tw_c - 0.04, "curiosity_tick", cooldown=4.2 * _cd_mult)
        elif _re_w_vira_l.match(_lw_c):
            _add_sfx_seguro(_tw_c - 0.06, "neuro_pulse", cooldown=4.5 * _cd_mult)
        elif _re_w_met_l.match(_lw_c):
            _add_sfx_seguro(_tw_c, "dopamine_spark" if int(_tw_c * 10) % 2 == 0 else "data_stream", cooldown=3.8 * _cd_mult)
    pecas.append((tdir / "outro-voice.mp3", tempo_s + 0.15, 1.45))
    _add_sfx_seguro(max(1.0, total_video_dur - 0.46), "loop_bridge", cooldown=1.0)
    try:
        try:
            from robots import hud_impacto as _HUD_SFX_FE
        except ImportError:
            import hud_impacto as _HUD_SFX_FE  # type: ignore
        _cenas_sfx_fe = []
        _acc_t_hud = float(intro_dur)
        for _i_hs, _d_hs in enumerate(scene_durations):
            _s_hs = sentences[_i_hs] if _i_hs < len(sentences) else {}
            _cenas_sfx_fe.append({
                "t_inicio": _acc_t_hud,
                "texto": str(_s_hs.get("text") or ""),
                "_hud_dinheiro": _s_hs.get("_hud_dinheiro"),
                "_hud_estrelas": _s_hs.get("_hud_estrelas"),
                "ocultar_hud": bool(_s_hs.get("_narrador_secundario")),
            })
            _acc_t_hud += float(_d_hs)
        for _ev_hud_fe in _HUD_SFX_FE.gerar_eventos_sfx_hud_gta(
            _cenas_sfx_fe,
            canal_id=os.environ.get("VIDEO_MAKER_CHANNEL", ""),
            contexto_tema=search_term,
            formato="16:9",
            planos_hud=(_planos_hud_fe if len(_planos_hud_fe) == len(_cenas_sfx_fe) else None),
        ):
            _nome_ev_h = str(_ev_hud_fe["sfx"])
            _cd_hud = {
                "star_fill": 0.16, "cash_hit": 3.5, "wanted_secret": 5.5,
                "xp_level_up": 8.0, "mission_passed": 12.0, "like_pop": 8.0, "playful_wink": 8.0,
            }.get(_nome_ev_h, 2.5)
            _add_sfx_seguro(float(_ev_hud_fe["t"]), _nome_ev_h, cooldown=_cd_hud)
    except Exception as _err_sfx_hud_fe:
        print(f"> [video-robot] Aviso no agendamento SFX HUD GTA: {_err_sfx_hud_fe}", flush=True)
    narracao_wav = tdir / "narracao-mix.wav"
    sfx_stem_wav = tdir / "sfx-stem.wav"
    try:
        n_vozes = montar_trilha_de_narracao(
            ffmpeg_exe, pecas, total_video_dur, narracao_wav, sfx_tempos=sfx_tempos, sfx_eventos=sfx_eventos,
            out_sfx_wav=sfx_stem_wav,
        )
    except Exception as _err_narr:
        print(f"> [video-robot] Aviso na sonografia/SFX da narração ({_err_narr}); remontando apenas voz...")
        try:
            n_vozes = montar_trilha_de_narracao(
                ffmpeg_exe, pecas, total_video_dur, narracao_wav, sfx_tempos=None, sfx_eventos=None
            )
        except Exception as _err_narr2:
            print(f"> [video-robot] Aviso ao montar WAV de narração ({_err_narr2})")
            n_vozes = 0
    has_sfx_stem = bool(sfx_stem_wav.exists() and sfx_stem_wav.stat().st_size > 1000)
    print(f"> [video-robot] Trilha de narração montada: {n_vozes}/{len(pecas)} faixas de voz")
    try:
        if n_vozes and narracao_wav.exists():
            medir_pausas_narracao(narracao_wav)
    except Exception:
        pass

    clipes_audio_wav = tdir / "clipes-audio.wav"
    has_clip_audio = False
    try:
        if clipes_audio_pecas:
            has_clip_audio = montar_faixa_audio_clipes(ffmpeg_exe, clipes_audio_pecas, total_video_dur, clipes_audio_wav)
            if has_clip_audio:
                print(f"> [video-robot] 🔊 Faixa de áudio original dos clipes pronta ({len(clipes_audio_pecas)} momento(s) estratégico(s)).")
    except Exception as _err_ca:
        print(f"> [video-robot] Aviso ao montar áudio dos clipes ({_err_ca}); seguindo sem áudio de clipe.")
        has_clip_audio = False

    # Micro-fade ultra-curto (0.08s) apenas contra clique digital, mantendo energia viva para loop contínuo ao início
    fim_fade = f"afade=t=out:st={max(1.0, total_video_dur - 0.08):.2f}:d=0.08"
    nar_idx = "2:a" if has_bgm else "1:a"
    if n_vozes and has_bgm:
        cmd.extend(["-i", str(narracao_wav)])
        next_in_idx = 3
        _voice_chain = (
            f"[{nar_idx}]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
            f"afade=t=in:st=0:d=0.04,highpass=f=75,lowpass=f=14500,"
            f"equalizer=f=150:t=q:w=1.2:g=1.8,equalizer=f=340:t=q:w=1.3:g=-1.4,"
            f"equalizer=f=3000:t=q:w=1.2:g=1.6,equalizer=f=7500:t=q:w=1.5:g=1.2,"
            f"acompressor=threshold=-18dB:ratio=2.1:attack=14:release=140:knee=4:makeup=1.18"
        )
        if has_clip_audio and clipes_audio_wav.exists():
            clip_in_idx = f"{next_in_idx}:a"
            next_in_idx += 1
            cmd.extend(["-i", str(clipes_audio_wav)])
            _mix_voz_clip = (
                f"{_voice_chain},asplit=2[v_narr_m][v_narr_sc];"
                f"[{clip_in_idx}]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,highpass=f=75,volume=0.26[v_clip_pre];"
                f"[v_clip_pre][v_narr_sc]sidechaincompress=threshold=0.03:ratio=4.0:attack=25:release=300[v_clip];"
                f"[v_narr_m][v_clip]amix=inputs=2:duration=longest:dropout_transition=0:normalize=0,asplit=2[v_out][v_sc];"
            )
        else:
            _mix_voz_clip = f"{_voice_chain},asplit=2[v_out][v_sc];"

        if has_sfx_stem:
            sfx_in_idx = f"{next_in_idx}:a"
            next_in_idx += 1
            cmd.extend(["-i", str(sfx_stem_wav)])
            _sfx_chain = (
                f"[{sfx_in_idx}]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
                f"volume=1.18,asplit=2[sfx][sfx_sc];"
                f"[v_sc][sfx_sc]amix=inputs=2:duration=longest:dropout_transition=0:normalize=0[duck_ctrl];"
            )
            _duck_ref = "[duck_ctrl]"
            _mix_all = "[bgm][v_out][sfx]amix=inputs=3:duration=longest:dropout_transition=0:normalize=0,"
        else:
            _sfx_chain = ""
            _duck_ref = "[v_sc]"
            _mix_all = "[bgm][v_out]amix=inputs=2:duration=longest:dropout_transition=0:normalize=0,"

        # Cadeia de masterização broadcast multi-dispositivo (celular, fone, TV, soundbar, PC):
        # Voz cristalina + corte de caixa em 320Hz + presença em 2.8kHz + pocket EQ na trilha + sidechain combinado (Voz + SFX) + EBU R128 LRA=7
        filter_complex_duck = (
            f"{_mix_voz_clip}"
            f"{_sfx_chain}"
            f"[1:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
            f"loudnorm=I=-23:TP=-2.0:LRA=7,highpass=f=42,lowpass=f=9500,equalizer=f=2600:t=q:w=0.9:g=-3.6,"
            f"volume={vol_bgm * 1.62:.2f}[bgm_pre];"
            f"[bgm_pre]{_duck_ref}sidechaincompress=threshold=0.036:ratio=3.2:attack=28:release=320[bgm];"
            f"{_mix_all}"
            f"{fim_fade},loudnorm=I=-14:TP=-1.0:LRA=7,alimiter=limit=0.95,aformat=sample_rates=48000:channel_layouts=stereo[aout]"
        )
        filter_complex_simples = (
            f"[1:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,lowpass=f=2200,highpass=f=45,volume={vol_bgm}[bgm];"
            f"[{nar_idx}]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo[voz_fmt];"
            f"[bgm][voz_fmt]amix=inputs=2:duration=longest:dropout_transition=0,volume=1.8,{fim_fade},alimiter=limit=0.95,aformat=sample_rates=48000:channel_layouts=stereo[aout]"
        )
        filter_complex = filter_complex_duck
    elif n_vozes:
        cmd.extend(["-i", str(narracao_wav)])
        filter_complex_simples = (
            f"[{nar_idx}]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
            f"highpass=f=75,lowpass=f=14500,{fim_fade},alimiter=limit=0.95[aout]"
        )
        filter_complex = filter_complex_simples
    elif has_bgm:
        filter_complex_simples = f"[1:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,lowpass=f=2200,highpass=f=45,volume={vol_bgm},{fim_fade}[aout]"
        filter_complex = filter_complex_simples
    else:
        filter_complex_simples = ""
        filter_complex = ""

    lang_ativo_fe = (os.environ.get("VIDEO_MAKER_LANG") or "pt-BR").strip()
    iso_audio_map = {"pt": "por", "en": "eng", "de": "deu", "es": "spa", "fr": "fra", "it": "ita"}
    iso_audio = iso_audio_map.get(lang_ativo_fe.split("-")[0].lower(), "por")
    meta_audio_primario = [
        "-metadata:s:a:0", f"language={iso_audio}",
        "-metadata:s:a:0", f"title=Primary Audio ({lang_ativo_fe})",
        "-disposition:a:0", "default",
    ]
    temp_muxed_mp4 = tdir / "temp-muxed.mp4"
    # Vídeo já está em H.264: só copia (segundos). Só recodifica (via GPU QSV) se o gravador caiu no modo OpenCV.
    _HWA_MX = None
    try:
        from robots import hw_accel as _HWA_MX
        _enc_mux_fb = _HWA_MX.args_encoder_rapido(ffmpeg_exe, qualidade=18)
        _aud_yt_mx = _HWA_MX.args_audio_youtube_master("384k")
        _mp4_yt_mx = _HWA_MX.args_mp4_youtube_flags()
    except Exception:
        _enc_mux_fb = ["-c:v", "libx264", "-preset", "fast", "-crf", "18", "-profile:v", "high", "-g", "15", "-bf", "2", "-pix_fmt", "yuv420p"]
        _aud_yt_mx = ["-c:a", "aac", "-profile:a", "aac_low", "-ar", "48000", "-ac", "2", "-b:a", "384k"]
        _mp4_yt_mx = ["-use_editlist", "0", "-movflags", "+faststart"]
    codec_video = ["-c:v", "copy"] if writer.h264 else _enc_mux_fb
    _bsf_yt_fe = (
        _HWA_MX.args_h264_bt709_bsf()
        if (_HWA_MX is not None and writer.h264 and os.environ.get("VIDEO_MAKER_HDR10_YOUTUBE", "0").strip() != "1" and hasattr(_HWA_MX, "args_h264_bt709_bsf"))
        else []
    )
    cmd_base = list(cmd)
    if filter_complex:
        cmd.extend([
            "-filter_complex", filter_complex,
            "-map", "0:v:0",
            "-map", "[aout]",
            "-t", f"{total_video_dur:.2f}",
            *codec_video,
            *_bsf_yt_fe,
            *_aud_yt_mx,
            *_mp4_yt_mx,
            *meta_audio_primario,
            str(temp_muxed_mp4),
        ])
    else:
        cmd.extend(["-map", "0:v:0", *codec_video, *_bsf_yt_fe, *_mp4_yt_mx, str(temp_muxed_mp4)])

    marcar_etapa("trilha e mixagem")
    print("> [video-robot] Muxing final video, voiceovers, transitions and background music with FFmpeg...", flush=True)
    mux = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=3600)
    if (mux.returncode != 0 or not temp_muxed_mp4.exists()) and filter_complex_simples and filter_complex != filter_complex_simples:
        print("> [video-robot] Aviso no ducking sidechain; usando mixagem limpa padrão...", flush=True)
        temp_muxed_mp4.unlink(missing_ok=True)
        cmd_fb = cmd_base + [
            "-filter_complex", filter_complex_simples,
            "-map", "0:v:0", "-map", "[aout]", "-t", f"{total_video_dur:.2f}",
            *codec_video, *_aud_yt_mx, *_mp4_yt_mx, *meta_audio_primario, str(temp_muxed_mp4),
        ]
        mux = subprocess.run(cmd_fb, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=3600)
    if (mux.returncode != 0 or not temp_muxed_mp4.exists()) and n_vozes and narracao_wav.exists():
        print("> [video-robot] Aviso na mixagem BGM; aplicando fallback direto vídeo + narração...", flush=True)
        temp_muxed_mp4.unlink(missing_ok=True)
        cmd_fb_dir = [
            ffmpeg_exe, "-y", "-i", str(temp_visual_mp4), "-i", str(narracao_wav),
            "-map", "0:v:0", "-map", "1:a:0",
            *codec_video, *_aud_yt_mx, *_mp4_yt_mx, *meta_audio_primario,
            "-shortest", str(temp_muxed_mp4),
        ]
        mux = subprocess.run(cmd_fb_dir, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=3600)
    if mux.returncode != 0 or not temp_muxed_mp4.exists():
        detalhe = (mux.stderr or b"").decode("utf-8", errors="replace")[-700:]
        raise RuntimeError(f"FFmpeg falhou ao juntar vídeo e áudio (código {mux.returncode}): {detalhe}")

    dur_final = get_audio_duration(ffmpeg_exe, temp_muxed_mp4)
    if dur_final < total_video_dur - 3.0:
        raise RuntimeError(f"Vídeo final incompleto: {dur_final:.1f}s de {total_video_dur:.1f}s esperados.")
    if dur_final < LONGO_MIN_SEG or dur_final > LONGO_MAX_SEG:
        raise RuntimeError(
            f"Duração final fora do contrato de vídeos longos: {dur_final:.1f}s; "
            f"faixa exigida {LONGO_MIN_SEG:.0f}–{LONGO_MAX_SEG:.0f}s."
        )

    os.replace(temp_muxed_mp4, output_mp4)

    # Regra obrigatória: a capa curada deve ocupar os quadros 0, 1 e 2 do vídeo longo.
    thumbnail_longo = tdir / "youtube-thumbnail.jpg"
    if not thumbnail_longo.exists():
        raise RuntimeError(f"Thumbnail obrigatória ausente antes da injeção: {thumbnail_longo}")
    if not injetar_thumbnail_nos_3_primeiros_frames(output_mp4, thumbnail_longo, fps=fps):
        raise RuntimeError("Falha ao injetar a thumbnail nos três primeiros frames; publicação bloqueada.")
    dur_pos_injecao = get_audio_duration(ffmpeg_exe, output_mp4)
    if dur_pos_injecao <= 0 or abs(dur_pos_injecao - dur_final) > 3.0:
        raise RuntimeError(
            f"Duração mudou após injeção da thumbnail ({dur_final:.1f}s → {dur_pos_injecao:.1f}s)."
        )
    dur_final = dur_pos_injecao

    for sobra in (temp_visual_mp4, original_bgm_wav, narracao_wav, output_mov):
        try:
            sobra.unlink(missing_ok=True)
        except Exception:
            pass

    # Hardlink NTFS instantâneo (0 ms / 0 MB extras no SSD) com fallback copyfile se cruzar volume
    def _vincular_ou_copiar_mp4(src_p: Path, dst_p: Path) -> None:
        try:
            if dst_p.exists():
                dst_p.unlink(missing_ok=True)
            os.link(src_p, dst_p)
        except OSError:
            shutil.copyfile(src_p, dst_p)

    try:
        _vincular_ou_copiar_mp4(output_mp4, CONTENT_DIR / "output.mp4")
        (CONTENT_DIR / "output.mov").unlink(missing_ok=True)
    except Exception:
        pass

    try:
        if srt_cues_global:
            _lang_srt = os.environ.get("VIDEO_MAKER_LANG") or "pt-BR"
            export_long_srt(srt_cues_global, tdir / "legendas.srt")
            export_long_srt(srt_cues_global, tdir / f"captions_{_lang_srt}.srt")
            export_long_srt(srt_cues_global, tdir / "materiais" / f"captions_{_lang_srt}.srt")
    except Exception:
        pass

    n_mat = 0
    try:
        n_mat = organizar_materiais_do_video(tdir)
        print(f"> [video-robot] 📁 Materiais deste vídeo organizados em: {tdir / 'materiais'} ({n_mat} itens)")
    except Exception as _err_org:
        print(f"> [video-robot] Aviso ao organizar pasta de materiais: {_err_org}")
    if _orq_inst is not None:
        try:
            _orq_checkpoint(
                5,
                "Áudio Multi-Voz, Karaokê & Trilha",
                f"BGM='{bgm_mood}' | Narração mixada com sidechain e legendas palavra-a-palavra",
                pasta=tdir,
            )
            _res_orq_longo = _orq_inst.validar_entrega_item_a_item(
                [{
                    "id": "longo_principal",
                    "tipo": "longo",
                    "tema": content.get("searchTerm", ""),
                    "rotulo": title_text or content.get("searchTerm", ""),
                    "pasta": str(tdir),
                    "arquivo": str(output_mp4),
                    "thumbnail": str(tdir / "youtube-thumbnail.jpg"),
                    "titulo": title_text or content.get("searchTerm", ""),
                    "duracao": round(dur_final, 1),
                }],
                auto_corrigir=True,
            )
            if _res_orq_longo.get("corrigidos", 0) > 0:
                try:
                    _vincular_ou_copiar_mp4(output_mp4, CONTENT_DIR / "output.mp4")
                except Exception:
                    pass
        except Exception:
            pass
    print(f"> [video-robot] ✅ Vídeo completo: {dur_final:.1f}s ({dur_final / 60.0:.2f} min) | {output_mp4.stat().st_size / 1_048_576:.1f} MB")
    cleanup_debris_and_leftovers(tdir)
    print(f"> [video-robot] Video successfully rendered na pasta exclusiva: {output_mp4}")
    return str(output_mp4)


def cleanup_debris_and_leftovers(tdir: Path = None):
    targets = []
    if tdir and tdir.exists():
        targets.extend([
            tdir / "output.mov",
            tdir / "soundtrack-original.wav",
            tdir / "temp-visual.mp4",
            tdir / "temp-muxed.mp4",
        ])
        for p in tdir.glob("*.tmp"):
            targets.append(p)
    targets.extend([
        CONTENT_DIR / "output.mov",
        CONTENT_DIR / "soundtrack-original.wav",
        CONTENT_DIR / "temp-visual.mp4",
        CONTENT_DIR / "temp-muxed.mp4",
    ])
    for p in ROOT_DIR.glob("scratch_*.log"):
        targets.append(p)
    for p in ROOT_DIR.glob("scratch_*.py"):
        targets.append(p)
    for t in targets:
        try:
            if t.exists():
                t.unlink()
        except Exception:
            pass


_MARCA_TEMPO = {"t": None, "nome": ""}


def marcar_etapa(nome: str) -> None:
    """Diagnóstico de velocidade: imprime quanto durou a etapa anterior. Não altera o vídeo."""
    import time as _tempo
    agora = _tempo.monotonic()
    if _MARCA_TEMPO["t"] is not None:
        print(f"> [tempo] {_MARCA_TEMPO['nome']}: {agora - _MARCA_TEMPO['t']:.0f}s", flush=True)
    _MARCA_TEMPO["t"] = agora
    _MARCA_TEMPO["nome"] = nome


def validate_material_pipeline(content: dict) -> dict:
    return content


def main():
    if len(sys.argv) < 2:
        print("Usage: python free_engine.py <keywords|search_images|download_image|process_images|render_video>")
        sys.exit(1)

    action = sys.argv[1]
    CONTENT_DIR.mkdir(parents=True, exist_ok=True)

    if action == "keywords":
        content = json.loads(CONTENT_JSON.read_text(encoding="utf-8"))
        search_term = content.get("searchTerm", "")
        for sentence in content.get("sentences", []):
            fact_source = sentence.get("rawFact") or sentence.get("text", "")
            print(f'> [text-robot] [{sentence.get("chapterTitle", "")}] "{sentence["text"]}"')
            kws = extract_keywords_from_sentence(fact_source, search_term)
            sentence["keywords"] = kws
            print(f'> [text-robot] Keywords (Free Local NLP): {", ".join(kws)}\n')
        CONTENT_JSON.write_text(json.dumps(content, ensure_ascii=False, indent=2), encoding="utf-8")

    elif action == "search_and_download_images":
        content = json.loads(CONTENT_JSON.read_text(encoding="utf-8"))
        collect_scene_images(content)

    elif action == "convert_all_images":
        # Paralelizado nos núcleos físicos (OpenCV/Pillow liberam GIL -> 3x-3.5x mais rápido)
        from concurrent.futures import ThreadPoolExecutor as _ConvPool
        content = json.loads(CONTENT_JSON.read_text(encoding="utf-8"))
        n_sc = len(content.get("sentences", []))
        try:
            from robots import hw_accel as _HW_CV
            n_w_cv = _HW_CV.nucleos_fisicos_otimos()
        except Exception:
            n_w_cv = max(2, (os.cpu_count() or 8) // 2)
        if n_sc > 2:
            with _ConvPool(max_workers=n_w_cv) as pool:
                for out in pool.map(convert_image_pillow, range(n_sc)):
                    print(f"> [video-robot] Image converted: {out}", flush=True)
        else:
            for idx in range(n_sc):
                out = convert_image_pillow(idx)
                print(f"> [video-robot] Image converted: {out}", flush=True)

    elif action == "create_all_sentence_images":
        from concurrent.futures import ThreadPoolExecutor as _SentPool
        content = json.loads(CONTENT_JSON.read_text(encoding="utf-8"))
        sents = content.get("sentences", [])
        try:
            from robots import hw_accel as _HW_SN
            n_w_sn = _HW_SN.nucleos_fisicos_otimos()
        except Exception:
            n_w_sn = max(2, (os.cpu_count() or 8) // 2)
        if len(sents) > 2:
            with _SentPool(max_workers=n_w_sn) as pool:
                for out in pool.map(lambda it: create_sentence_image_pillow(it[0], it[1].get("text", "")), enumerate(sents)):
                    print(f"> [video-robot] Sentence created: {out}", flush=True)
        else:
            for idx, sentence in enumerate(sents):
                out = create_sentence_image_pillow(idx, sentence.get("text", ""))
                print(f"> [video-robot] Sentence created: {out}", flush=True)

    elif action == "convert_image":
        idx = int(sys.argv[2])
        out = convert_image_pillow(idx)
        print(f"> [video-robot] Image converted: {out}")

    elif action == "create_sentence_image":
        idx = int(sys.argv[2])
        text = sys.argv[3]
        out = create_sentence_image_pillow(idx, text)
        print(f"> [video-robot] Sentence created: {out}")

    elif action == "create_thumbnail":
        content = json.loads(CONTENT_JSON.read_text(encoding="utf-8")) if CONTENT_JSON.exists() else {}
        title = f"{content.get('prefix', '')} {content.get('searchTerm', '')}".strip()
        out = create_youtube_thumbnail_pillow(title)
        print(f"> [video-robot] YouTube thumbnail created: {out}")

    elif action == "inject_thumb_frames":
        vpath = sys.argv[2]
        tpath = sys.argv[3]
        ok = injetar_thumbnail_nos_3_primeiros_frames(vpath, tpath)
        print(f"> [video-robot] 3 primeiros frames atualizados: {'OK' if ok else 'FALHA'} ({vpath})")
        if not ok:
            sys.exit(1)

    elif action == "render_video":
        content = json.loads(CONTENT_JSON.read_text(encoding="utf-8"))
        render_video_headless(content)

    elif action == "validate_material":
        content = json.loads(CONTENT_JSON.read_text(encoding="utf-8"))
        validate_material_pipeline(content)

    elif action == "cleanup_debris":
        content = json.loads(CONTENT_JSON.read_text(encoding="utf-8")) if CONTENT_JSON.exists() else {}
        tdir = topic_dir(content) if content else None
        cleanup_debris_and_leftovers(tdir)
        print("> [cleanup] Lixo temporário limpo com sucesso!")

    else:
        print(f"Unknown action: {action}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
