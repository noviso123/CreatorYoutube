"""Dicionário local pt -> en para buscas visuais — 100% determinístico.

Sem API e sem IA: tradução por tabela + normalização simples. Palavras
sem entrada na tabela são mantidas como estão (o buscador de mídia
tolera termos em português quando não há equivalente cadastrado).
"""
from __future__ import annotations

import re
import unicodedata

TRADUCAO_PT_EN: dict[str, str] = {
    "farol": "lighthouse",
    "mistério": "mystery",
    "misterio": "mystery",
    "casa": "house",
    "cidade": "city",
    "arquivo": "archive",
    "documento": "document",
    "segredo": "secret",
    "noite": "night",
    "mar": "sea",
    "oceano": "ocean",
    "floresta": "forest",
    "castelo": "castle",
    "igreja": "church",
    "ponte": "bridge",
    "estrada": "road",
    "montanha": "mountain",
    "rio": "river",
    "luz": "light",
    "sombra": "shadow",
    "porta": "door",
    "chave": "key",
    "livro": "book",
    "carta": "letter",
    "foto": "photo",
    "fotografia": "photograph",
    "homem": "man",
    "mulher": "woman",
    "criança": "child",
    "crianca": "child",
    "olho": "eye",
    "mão": "hand",
    "mao": "hand",
    "tempo": "time",
    "história": "history",
    "historia": "history",
    "guerra": "war",
    "tesouro": "treasure",
    "ilha": "island",
    "navio": "ship",
    "trem": "train",
    "carro": "car",
    "avião": "airplane",
    "aviao": "airplane",
    "lua": "moon",
    "sol": "sun",
    "estrela": "star",
    "céu": "sky",
    "ceu": "sky",
    "terra": "earth",
    "fogo": "fire",
    "água": "water",
    "agua": "water",
    "neve": "snow",
    "chuva": "rain",
    "vento": "wind",
    "jardim": "garden",
    "quarto": "room",
    "cozinha": "kitchen",
    "espelho": "mirror",
    "janela": "window",
    "escada": "stairs",
    "rua": "street",
    "praça": "square",
    "praca": "square",
    "mercado": "market",
    "biblioteca": "library",
    "museu": "museum",
    "hospital": "hospital",
    "escola": "school",
    "torre": "tower",
    "prédio": "building",
    "predio": "building",
    "festa": "party",
    "dança": "dance",
    "danca": "dance",
    "música": "music",
    "musica": "music",
    "filme": "movie",
    "cinema": "cinema",
    "teatro": "theater",
    "parque": "park",
    "praia": "beach",
    "deserto": "desert",
    "vulcão": "volcano",
    "vulcao": "volcano",
    "caverna": "cave",
    "ponte": "bridge",
    "relógio": "clock",
    "relogio": "clock",
    "espada": "sword",
    "coroa": "crown",
    "rei": "king",
    "rainha": "queen",
    "cavaleiro": "knight",
    "dragão": "dragon",
    "dragao": "dragon",
    "fantasma": "ghost",
    "alienígena": "alien",
    "alienigena": "alien",
    "nave": "spaceship",
    "satélite": "satellite",
    "satelite": "satellite",
    "cientista": "scientist",
    "laboratório": "laboratory",
    "laboratorio": "laboratory",
    "investigação": "investigation",
    "investigacao": "investigation",
    "detetive": "detective",
    "polícia": "police",
    "policia": "police",
    "jornal": "newspaper",
    "notícia": "news",
    "noticia": "news",
    "entrevista": "interview",
    "discurso": "speech",
    "palestra": "lecture",
    "aula": "lesson",
    "esporte": "sport",
    "futebol": "soccer",
    "jogo": "game",
    "videogame": "videogame",
    "computador": "computer",
    "celular": "smartphone",
    "telefone": "telephone",
    "internet": "internet",
    "robô": "robot",
    "robo": "robot",
    "dinheiro": "money",
    "ouro": "gold",
    "prata": "silver",
    "joia": "jewel",
    "relíquia": "relic",
    "reliquia": "relic",
    "mapa": "map",
    "bússola": "compass",
    "bussola": "compass",
    "âncora": "anchor",
    "ancora": "anchor",
    "pirata": "pirate",
    "tesouro": "treasure",
    "flor": "flower",
    "árvore": "tree",
    "arvore": "tree",
    "animal": "animal",
    "cachorro": "dog",
    "gato": "cat",
    "pássaro": "bird",
    "passaro": "bird",
    "lobo": "wolf",
    "leão": "lion",
    "leao": "lion",
    "tigre": "tiger",
    "urso": "bear",
    "cobra": "snake",
    "peixe": "fish",
    "cavalo": "horse",
    "elefante": "elephant",
    "macaco": "monkey",
}

# Alias: o agente visual importava este dicionário como TRADUCAO_VISUAL
# (nome antigo). Mantido para compatibilidade com esse import.
TRADUCAO_VISUAL = TRADUCAO_PT_EN

# Termos que nunca devem aparecer numa busca visual (UI de plataforma, etc.).
PALAVRAS_PROIBIDAS_GLOBAIS = [
    "subscribe",
    "button",
    "youtube ui",
    "like button",
    "screenshot",
    "watermark",
    "logo",
    "text overlay",
]

_STOPWORDS_PT = {
    "o", "a", "os", "as", "um", "uma", "de", "do", "da", "dos", "das",
    "em", "no", "na", "nos", "nas", "e", "ou", "que", "com", "por",
    "para", "se", "sobre", "entre", "como", "mais", "mas", "não", "nao",
    "ao", "aos", "pelo", "pela", "pelos", "pelas", "até", "ate", "sem",
}


def _sem_acento(palavra: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", palavra)
        if unicodedata.category(c) != "Mn"
    )


def traduzir_palavra(palavra: str) -> str:
    """Traduz uma palavra pt -> en pela tabela; mantém a original se ausente."""
    p = (palavra or "").strip().lower()
    if p in TRADUCAO_PT_EN:
        return TRADUCAO_PT_EN[p]
    sem = _sem_acento(p)
    if sem in TRADUCAO_PT_EN:
        return TRADUCAO_PT_EN[sem]
    return p


def traduzir_busca_visual(texto_pt: str, max_palavras: int = 6) -> str:
    """Traduz um texto em português para uma busca visual em inglês.

    Remove stopwords, traduz palavra a palavra pela tabela e limita o
    tamanho. Se nada restar, devolve ``"mystery documentary"``.
    """
    palavras = re.findall(r"[A-Za-zÀ-ÿ]+", str(texto_pt or "").lower())
    traduzidas: list[str] = []
    for palavra in palavras:
        if palavra in _STOPWORDS_PT:
            continue
        traduzida = traduzir_palavra(palavra)
        if traduzida and traduzida not in traduzidas:
            traduzidas.append(traduzida)
    resultado = " ".join(traduzidas[:max_palavras])
    return resultado or "mystery documentary"


def palavras_chave_en(tema: str) -> list[str]:
    """Palavras-chave em inglês do tema (para ``palavras_obrigatorias``)."""
    busca = traduzir_busca_visual(tema, max_palavras=4)
    return [p for p in busca.split() if p]
