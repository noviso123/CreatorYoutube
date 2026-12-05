#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Gerenciamento Multi-Canal (múltiplas contas YouTube, identidades e nichos).

Cada canal possui:
  - id (slug único), nome, handle (@canal), youtube_channel_id
  - nicho / temas_foco (para gerar conteúdos diferentes por canal)
  - apresentador, voz (Edge-TTS), rate, avatar (.png)
  - tokens_path (arquivo OAuth2 isolado em credentials/)
  - formato padrão (longo | shorts | serie | misto), horarios, privacidade, ativo_auto
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
CONTENT_DIR = ROOT_DIR / "content"
SERIES_DIR = CONTENT_DIR / "series_continuidade"
CREDENTIALS_DIR = ROOT_DIR / "credentials"
EMAIL_PARCERIA_PADRAO = "JTSATIRO@HOTMAIL.COM"


def _obter_orquestrador():
    return None
CHANNELS_CRED_DIR = CREDENTIALS_DIR / "channels"
CANAIS_JSON = CONTENT_DIR / "canais.json"
FILA_REVISAO_PATH = CONTENT_DIR / "fila-revisao.json"
_TRANSLATE_CACHE_PATH = CONTENT_DIR / "cache_traducoes.json"
_TRANSLATE_MEM: dict[str, str] = {}

CANAL_PADRAO_ID = "jhonatan-satiro"

IDIOMAS_SUPORTADOS = {
    "pt-BR": {
        "codigo": "pt-BR",
        "nome": "🇧🇷 Português (Brasil)",
        "curto": "PT-BR",
        "lang_curto": "pt",
        "wiki_lang": "pt",
        "geo_trends": "BR",
        "hl_news": "pt-BR",
        "gl_news": "BR",
        "ceid_news": "BR:pt-419",
        "yt_lang": "pt",
        "voz_padrao": "pt-BR-AntonioNeural",
        "prefixo_padrao": "A história de",
        "termos_pais": "Brasil",
    },
    "pt-AO": {
        "codigo": "pt-AO",
        "nome": "🇦🇴 Português (Angola / PALOP)",
        "curto": "PT-AO",
        "lang_curto": "pt",
        "wiki_lang": "pt",
        "geo_trends": "PT",
        "hl_news": "pt-PT",
        "gl_news": "PT",
        "ceid_news": "PT:pt-150",
        "yt_lang": "pt",
        "voz_padrao": "pt-PT-DuarteNeural",
        "prefixo_padrao": "A história de",
        "termos_pais": "Angola",
    },
    "en-US": {
        "codigo": "en-US",
        "nome": "🇺🇸 English (USA / Global)",
        "curto": "EN-US",
        "lang_curto": "en",
        "wiki_lang": "en",
        "geo_trends": "US",
        "hl_news": "en-US",
        "gl_news": "US",
        "ceid_news": "US:en",
        "yt_lang": "en",
        "voz_padrao": "en-US-ChristopherNeural",
        "prefixo_padrao": "The story of",
        "termos_pais": "USA",
    },
    "es-ES": {
        "codigo": "es-ES",
        "nome": "🇪🇸 Español (España / LatAm)",
        "curto": "ES",
        "lang_curto": "es",
        "wiki_lang": "es",
        "geo_trends": "MX",
        "hl_news": "es-419",
        "gl_news": "MX",
        "ceid_news": "MX:es-419",
        "yt_lang": "es",
        "voz_padrao": "es-MX-JorgeNeural",
        "prefixo_padrao": "La historia de",
        "termos_pais": "Mundo Hispano",
    },
    "fr-FR": {
        "codigo": "fr-FR",
        "nome": "🇫🇷 Français (France / International)",
        "curto": "FR",
        "lang_curto": "fr",
        "wiki_lang": "fr",
        "geo_trends": "FR",
        "hl_news": "fr",
        "gl_news": "FR",
        "ceid_news": "FR:fr",
        "yt_lang": "fr",
        "voz_padrao": "fr-FR-HenriNeural",
        "prefixo_padrao": "L'histoire de",
        "termos_pais": "France",
    },
    "de-AT": {
        "codigo": "de-AT",
        "nome": "🇦🇹 Deutsch (Österreich / Austria)",
        "curto": "AT",
        "lang_curto": "de",
        "wiki_lang": "de",
        "geo_trends": "AT",
        "hl_news": "de-AT",
        "gl_news": "AT",
        "ceid_news": "AT:de",
        "yt_lang": "de",
        "voz_padrao": "de-AT-JonasNeural",
        "prefixo_padrao": "Die Geschichte von",
        "termos_pais": "Österreich",
    },
    "de-DE": {
        "codigo": "de-DE",
        "nome": "🇩🇪 Deutsch (Deutschland / Germany)",
        "curto": "DE",
        "lang_curto": "de",
        "wiki_lang": "de",
        "geo_trends": "DE",
        "hl_news": "de",
        "gl_news": "DE",
        "ceid_news": "DE:de",
        "yt_lang": "de",
        "voz_padrao": "de-DE-ChristophNeural",
        "prefixo_padrao": "Die Geschichte von",
        "termos_pais": "Deutschland",
    },
}

PAISES_DISPONIVEIS: dict[str, dict] = {
    "BR": {"codigo": "BR", "nome": "🇧🇷 Brasil", "geo": "BR", "idioma_padrao": "pt-BR", "gl": "BR", "hl": "pt-BR", "ceid": "BR:pt-419"},
    "US": {"codigo": "US", "nome": "🇺🇸 Estados Unidos (EUA)", "geo": "US", "idioma_padrao": "en-US", "gl": "US", "hl": "en-US", "ceid": "US:en"},
    "AO": {"codigo": "AO", "nome": "🇦🇴 Angola", "geo": "AO", "idioma_padrao": "pt-AO", "gl": "AO", "hl": "pt-PT", "ceid": "AO:pt-150"},
    "PT": {"codigo": "PT", "nome": "🇵🇹 Portugal", "geo": "PT", "idioma_padrao": "pt-AO", "gl": "PT", "hl": "pt-PT", "ceid": "PT:pt-150"},
    "ES": {"codigo": "ES", "nome": "🇪🇸 Espanha", "geo": "ES", "idioma_padrao": "es-ES", "gl": "ES", "hl": "es", "ceid": "ES:es"},
    "MX": {"codigo": "MX", "nome": "🇲🇽 México / LatAm", "geo": "MX", "idioma_padrao": "es-ES", "gl": "MX", "hl": "es-419", "ceid": "MX:es-419"},
    "FR": {"codigo": "FR", "nome": "🇫🇷 França", "geo": "FR", "idioma_padrao": "fr-FR", "gl": "FR", "hl": "fr", "ceid": "FR:fr"},
    "AT": {"codigo": "AT", "nome": "🇦🇹 Áustria (Österreich)", "geo": "AT", "idioma_padrao": "de-AT", "gl": "AT", "hl": "de-AT", "ceid": "AT:de"},
    "DE": {"codigo": "DE", "nome": "🇩🇪 Alemanha (Deutschland)", "geo": "DE", "idioma_padrao": "de-DE", "gl": "DE", "hl": "de", "ceid": "DE:de"},
    "GB": {"codigo": "GB", "nome": "🇬🇧 Reino Unido", "geo": "GB", "idioma_padrao": "en-US", "gl": "GB", "hl": "en-GB", "ceid": "GB:en"},
    "GLOBAL": {"codigo": "GLOBAL", "nome": "🌍 Global / Internacional", "geo": "US", "idioma_padrao": "en-US", "gl": "US", "hl": "en-US", "ceid": "US:en"},
}

SEGMENTOS_CANAL: dict[str, dict] = {
    "documental_viral": {
        "codigo": "documental_viral",
        "nome": "🔥 Documental Viral & Humor Inteligente (Padrão)",
        "tom": "envolvente_engracado",
        "bgm": "auto",
    },
    "infantil_historias": {
        "codigo": "infantil_historias",
        "nome": "🧸 Infantil: Histórias, Fábulas & Músicas de Criança",
        "tom": "infantil_musical",
        "bgm": "inspiring-discovery",
    },
    "serie_continua": {
        "codigo": "serie_continua",
        "nome": "📚 Série Contínua Episódica (Ep. 1 → Ep. 2 → Ep. 3...)",
        "tom": "epico_episodico",
        "bgm": "inspiring-discovery",
    },
    "humor_curiosidades": {
        "codigo": "humor_curiosidades",
        "nome": "😂 Curiosidades Engraçadas, Ironia Leve & Cultura Pop",
        "tom": "humor_viral",
        "bgm": "tech-futuristic",
    },
    "investigativo_misterio": {
        "codigo": "investigativo_misterio",
        "nome": "🕵️ Mistérios, Investigação & Casos Surpreendentes",
        "tom": "investigativo",
        "bgm": "mystery-documentary",
    },
}

TOM_ROTEIRO_OPCOES: list[tuple[str, str]] = [
    ("envolvente_engracado", "🔥 Envolvente, Dinâmico & Bem-Humorado"),
    ("humor_viral", "😂 Humor Ácido Leve & Irreverente"),
    ("infantil_musical", "🧸 Infantil Encantador (Histórias & Músicas)"),
    ("epico_episodico", "📚 Narrativa Contínua de Série (Gancho Episódico)"),
    ("investigativo", "🕵️ Investigativo, Suspense & Curiosidade"),
]

VOZ_PADRAO_PRINCIPAL = "pt-BR-AntonioNeural"

CATALOGO_VOZES_POR_IDIOMA: dict[str, dict] = {
    "pt-BR": {
        "principal": "pt-BR-AntonioNeural",
        "masculinas": [
            "pt-BR-AntonioNeural",
            "pt-BR-FabioNeural",
            "pt-BR-HumbertoNeural",
            "pt-BR-JulioNeural",
            "pt-BR-DonatoNeural",
        ],
        "femininas": [
            "pt-BR-FranciscaNeural",
            "pt-BR-ThalitaNeural",
            "pt-BR-BrendaNeural",
            "pt-BR-GiovannaNeural",
            "pt-BR-LeilaNeural",
            "pt-BR-ManuelaNeural",
        ],
        "infantil": "pt-BR-GiovannaNeural",
    },
    "pt-AO": {
        "principal": "pt-PT-DuarteNeural",
        "masculinas": ["pt-PT-DuarteNeural", "pt-BR-AntonioNeural", "pt-BR-FabioNeural"],
        "femininas": ["pt-PT-RaquelNeural", "pt-PT-FernandaNeural", "pt-BR-FranciscaNeural"],
        "infantil": "pt-PT-RaquelNeural",
    },
    "pt-PT": {
        "principal": "pt-PT-DuarteNeural",
        "masculinas": ["pt-PT-DuarteNeural", "pt-BR-AntonioNeural", "pt-BR-FabioNeural"],
        "femininas": ["pt-PT-RaquelNeural", "pt-PT-FernandaNeural", "pt-BR-FranciscaNeural"],
        "infantil": "pt-PT-RaquelNeural",
    },
    "en-US": {
        "principal": "en-US-ChristopherNeural",
        "masculinas": [
            "en-US-ChristopherNeural",
            "en-US-GuyNeural",
            "en-US-EricNeural",
            "en-US-RogerNeural",
            "en-US-SteffanNeural",
        ],
        "femininas": [
            "en-US-AriaNeural",
            "en-US-JennyNeural",
            "en-US-MichelleNeural",
            "en-US-EmmaNeural",
            "en-US-AnaNeural",
        ],
        "infantil": "en-US-AnaNeural",
    },
    "es-ES": {
        "principal": "es-MX-JorgeNeural",
        "masculinas": ["es-MX-JorgeNeural", "es-ES-AlvaroNeural", "es-AR-TomasNeural"],
        "femininas": ["es-MX-DaliaNeural", "es-ES-ElviraNeural", "es-CO-SalomeNeural"],
        "infantil": "es-MX-MarinaNeural",
    },
    "fr-FR": {
        "principal": "fr-FR-HenriNeural",
        "masculinas": ["fr-FR-HenriNeural", "fr-FR-AlainNeural", "fr-FR-JeromeNeural"],
        "femininas": ["fr-FR-DeniseNeural", "fr-FR-EloiseNeural", "fr-FR-BrigitteNeural"],
        "infantil": "fr-FR-EloiseNeural",
    },
    "de-AT": {
        "principal": "de-AT-JonasNeural",
        "masculinas": ["de-AT-JonasNeural", "de-DE-ChristophNeural"],
        "femininas": ["de-AT-IngridNeural", "de-DE-TanjaNeural"],
        "infantil": "de-AT-IngridNeural",
    },
    "de-DE": {
        "principal": "de-DE-ChristophNeural",
        "masculinas": ["de-DE-ChristophNeural", "de-AT-JonasNeural"],
        "femininas": ["de-DE-TanjaNeural", "de-AT-IngridNeural"],
        "infantil": "de-DE-TanjaNeural",
    },
}

VOZES_DISPONIVEIS = [
    "pt-BR-AntonioNeural",
    "pt-BR-FranciscaNeural",
    "pt-BR-ThalitaNeural",
    "pt-BR-ThalitaMultilingualNeural",
    "pt-BR-FabioNeural",
    "pt-BR-BrendaNeural",
    "pt-BR-GiovannaNeural",
    "pt-BR-HumbertoNeural",
    "pt-BR-JulioNeural",
    "pt-BR-DonatoNeural",
    "pt-BR-LeilaNeural",
    "pt-BR-LeticiaNeural",
    "pt-BR-ManuelaNeural",
    "pt-PT-DuarteNeural",
    "pt-PT-RaquelNeural",
    "pt-PT-FernandaNeural",
    "en-US-ChristopherNeural",
    "en-US-GuyNeural",
    "en-US-EricNeural",
    "en-US-RogerNeural",
    "en-US-SteffanNeural",
    "en-US-AriaNeural",
    "en-US-JennyNeural",
    "en-US-MichelleNeural",
    "en-US-EmmaNeural",
    "en-US-AnaNeural",
    "es-MX-JorgeNeural",
    "es-MX-DaliaNeural",
    "es-MX-MarinaNeural",
    "es-ES-AlvaroNeural",
    "es-ES-ElviraNeural",
    "es-AR-TomasNeural",
    "es-CO-SalomeNeural",
    "fr-FR-HenriNeural",
    "fr-FR-AlainNeural",
    "fr-FR-JeromeNeural",
    "fr-FR-DeniseNeural",
    "fr-FR-EloiseNeural",
    "fr-FR-BrigitteNeural",
    "de-AT-JonasNeural",
    "de-AT-IngridNeural",
    "de-DE-ChristophNeural",
    "de-DE-TanjaNeural",
]

TEMAS_VISUAIS_DISPONIVEIS = [
    ("jhonatan-satiro", "Dourado & Marinho Clássico"),
    ("cyber-cyan", "Tech / Cyber Cyan"),
    ("documentary-gold", "Documentário Cinema Ouro"),
    ("emerald-nature", "Esmeralda Ciência & Mundo"),
    ("crimson-history", "Carmesim História & Mistério"),
]

TRILHAS_HUMOR_DISPONIVEIS = [
    ("auto", "Automática por Situação/Ato"),
    ("epic-documentary", "Épico & Documental"),
    ("tech-pulse", "Tech & Futurismo"),
    ("mystery-suspense", "Suspense & Mistério"),
    ("inspiring-warm", "Inspirador & Dinâmico"),
]

RITMOS_EDICAO_DISPONIVEIS = [
    ("dinamico", "Dinâmico por Ato (Recomendado)"),
    ("rapido", "Rápido / Viral (Cortes Ágeis)"),
    ("cinematografico", "Cinematográfico / Imersivo"),
    ("investigativo", "Investigativo / Dossiê"),
]

ESTILOS_VOZ_DISPONIVEIS = [
    ("carismatico", "Carismático & Envolvente"),
    ("energetico", "Energético / Alta Retenção"),
    ("documental", "Narrador Documental Fluido"),
    ("narrador_calmo", "Calmo / Reflexivo"),
]


def obter_idioma_config(codigo: str | None = None) -> dict:
    raw = str(codigo or os.environ.get("VIDEO_MAKER_LANG") or "pt-BR").strip()
    if raw in IDIOMAS_SUPORTADOS:
        return dict(IDIOMAS_SUPORTADOS[raw])
    low = raw.lower()
    if low == "pt-pt":
        return dict(IDIOMAS_SUPORTADOS["pt-AO"])
    for k, v in IDIOMAS_SUPORTADOS.items():
        if k.lower() == low or v["curto"].lower() == low or v["lang_curto"] == low:
            return dict(v)
    return dict(IDIOMAS_SUPORTADOS["pt-BR"])


def obter_pais_config(codigo: str | None = None) -> dict:
    raw = str(codigo or os.environ.get("VIDEO_MAKER_PAIS") or os.environ.get("VIDEO_MAKER_GEO") or "BR").strip()
    up = raw.upper()
    if up in PAISES_DISPONIVEIS:
        return dict(PAISES_DISPONIVEIS[up])
    low = raw.lower()
    for cod, cfg in PAISES_DISPONIVEIS.items():
        if cod.lower() == low or low in cfg["nome"].lower():
            return dict(cfg)
    return dict(PAISES_DISPONIVEIS["BR"])


def listar_vozes_idioma(idioma: str = "pt-BR") -> dict:
    icfg = obter_idioma_config(idioma)
    cod = icfg["codigo"]
    base = CATALOGO_VOZES_POR_IDIOMA.get(cod) or CATALOGO_VOZES_POR_IDIOMA["pt-BR"]
    return {
        "principal": base["principal"],
        "masculinas": list(base["masculinas"]),
        "femininas": list(base["femininas"]),
        "infantil": base.get("infantil", base["femininas"][0]),
    }


def voz_para_idioma(idioma: str, voz_atual: str = "") -> str:
    """Garante que a voz escolhida pertença ao idioma desejado, preservando escolhas compatíveis."""
    cfg = obter_idioma_config(idioma)
    cod = cfg["codigo"]
    voz = str(voz_atual or "").strip()
    if cod == "pt-AO":
        if voz.startswith(("pt-PT-", "pt-BR-")):
            return voz
        return cfg["voz_padrao"]
    prefixo = cod[:2].lower() + "-"
    if voz and (voz.lower().startswith(prefixo) or "Multilingual" in voz):
        return voz
    return cfg["voz_padrao"]


def resolver_elenco_vozes(canal_id: str | None = None, idioma: str | None = None) -> dict[str, str]:
    """
    Resolve o elenco completo de vozes do canal preservando a voz principal do narrador
    e fornecendo vozes masculinas e femininas complementares para personagens.
    """
    try:
        c = obter_canal(canal_id) if canal_id else obter_canal(None)
    except Exception:
        c = {}
    cod_lang = obter_idioma_config(idioma or os.environ.get("VIDEO_MAKER_LANG") or c.get("idioma") or "pt-BR")["codigo"]
    cat = listar_vozes_idioma(cod_lang)

    voz_pref = str(os.environ.get("VIDEO_MAKER_VOICE") or c.get("voz") or cat["principal"]).strip()
    voz_principal = voz_para_idioma(cod_lang, voz_pref)

    fem_pref = str(os.environ.get("VIDEO_MAKER_VOICE_FEM") or c.get("voz_feminina") or cat["femininas"][0]).strip()
    fem_1 = fem_pref if fem_pref in cat["femininas"] else voz_para_idioma(cod_lang, fem_pref)
    if fem_1 == voz_principal or fem_1 in cat["masculinas"]:
        fem_1 = cat["femininas"][0]
    fem_2 = next((v for v in cat["femininas"] if v != fem_1), fem_1)

    masc_pref = str(os.environ.get("VIDEO_MAKER_VOICE_MASC2") or c.get("voz_masculina_extra") or "").strip()
    if masc_pref and (masc_pref in cat["masculinas"] or masc_pref.lower().startswith(cod_lang[:2].lower() + "-")):
        masc_2 = masc_pref
    else:
        masc_2 = next((v for v in cat["masculinas"] if v != voz_principal), voz_principal)
    masc_3 = next((v for v in cat["masculinas"] if v not in (voz_principal, masc_2)), masc_2)

    crianca = cat.get("infantil") or fem_2 or fem_1
    return {
        "narrador": voz_principal,
        "principal": voz_principal,
        "feminina_1": fem_1,
        "feminina_2": fem_2,
        "masculina_1": voz_principal,
        "masculina_2": masc_2,
        "masculina_3": masc_3,
        "crianca": crianca,
    }


def extrair_papel_e_limpar_fala(texto: str) -> tuple[str, str]:
    """
    Extrai marcações opcionais de voz/personagem no texto (ex: [VOZ:FEMININA],
    [VOZ:MASCULINA_2], [VOZ:CRIANCA], [PERSONAGEM:LUNA]) e retorna (papel, texto_limpo).
    """
    raw = str(texto or "").strip()
    if not raw:
        return "narrador", ""

    papel = "narrador"
    m = re.match(r"^\s*\[(VOZ|VOICE|PERSONAGEM|CHAR)\s*:\s*([^\]]+)\]\s*(.*)$", raw, re.IGNORECASE | re.DOTALL)
    if not m:
        # Suporta [NARRADOR] no início
        m_nar = re.match(r"^\s*\[NARRADOR\]\s*(.*)$", raw, re.IGNORECASE | re.DOTALL)
        if m_nar:
            return "narrador", m_nar.group(1).strip()
        return "narrador", raw

    tag_val = _norm_txt(m.group(2))
    rest = m.group(3).strip()
    if any(k in tag_val for k in ("crianca", "child", "kid", "pipo", "menino", "menina", "infantil")):
        papel = "crianca"
    elif any(k in tag_val for k in ("fem2", "feminina_2", "feminina 2", "female_2", "narradora_2")):
        papel = "feminina_2"
    elif any(k in tag_val for k in ("fem", "feminina", "female", "mulher", "luna", "fada", "princesa", "rainha", "mamae", "mae")):
        papel = "feminina_1"
    elif any(k in tag_val for k in ("masc3", "masculina_3", "masculino_3", "male_3")):
        papel = "masculina_3"
    elif any(k in tag_val for k in ("masc", "masculina", "masculino", "male", "leo", "rei", "explorador", "amigo", "pai")):
        papel = "masculina_2"
    elif any(k in tag_val for k in ("narrador", "principal", "main", "host")):
        papel = "narrador"
    else:
        papel = "masculina_2"
    return papel, rest


def slug_canal(texto: str) -> str:
    norm = "".join(c for c in unicodedata.normalize("NFD", str(texto or "")) if unicodedata.category(c) != "Mn")
    s = re.sub(r"[^a-z0-9]+", "-", norm.lower()).strip("-")
    return s[:40] or "canal"


def _perfil_padrao() -> dict:
    avatar_prep = ROOT_DIR / "assets" / "jhonatan-avatar-preparado.png"
    avatar_tpl = ROOT_DIR / "templates" / "1" / "jhonatan-avatar.png"
    avatar_rel = "assets/jhonatan-avatar-preparado.png" if avatar_prep.exists() else (
        "templates/1/jhonatan-avatar.png" if avatar_tpl.exists() else "assets/jhonatan-avatar-preparado.png"
    )
    return {
        "id": CANAL_PADRAO_ID,
        "nome": "Jhonatan Satiro",
        "apresentador": "Jhonatan Satiro",
        "handle": "@jhonatan.satiro",
        "youtube_channel_id": "UCrtwJqjr28ewq25vgwFKBCA",
        "nicho": "Inteligência Artificial (IA) & Tecnologia",
        "temas_foco": [
            "Inteligência Artificial na prática, novos modelos, LLMs e agentes autônomos (OpenAI, ChatGPT, Gemini, Claude, Meta AI)",
            "Lançamentos, chips, GPUs e infraestrutura de IA das Big Techs (Nvidia, Microsoft, Google, Apple)",
            "Automação com IA, ferramentas inteligentes e tecnologias que transformam o trabalho e os negócios",
            "Avanços em robótica, computação avançada e hardware dedicado à Inteligência Artificial",
            "Impactos, segurança digital, riscos e novidades urgentes em IA e Tecnologia no Brasil e no mundo",
        ],
        "modo_nicho": "generico",
        "nichado": False,
        "usar_avatar": True,
        "formato": "misto",
        "voz": VOZ_PADRAO_PRINCIPAL,
        "voz_feminina": "pt-BR-FranciscaNeural",
        "voz_masculina_extra": "pt-BR-FabioNeural",
        "usar_elenco_multivoz": False,
        "rate": "+5%",
        "idioma": "pt-BR",
        "idiomas_extras": [],
        "pais": "BR",
        "regiao": "BR",
        "segmento": "documental_viral",
        "tom_roteiro": "envolvente_engracado",
        "modo_serie_continua": False,
        "titulo_saga": "",
        "tema_visual": "jhonatan-satiro",
        "bgm_mood": "auto",
        "ritmo_edicao": "dinamico",
        "carisma_voz": "carismatico",
        "legenda_karaoke": True,
        "slogan": "Inteligência Artificial, Agentes & Tecnologia de Ponta",
        "descricao_canal": (
            "Canal focado 100% em Inteligência Artificial (IA) e Tecnologia: novos modelos, agentes autônomos, "
            "automação, chips de IA, ferramentas práticas e inovações das Big Techs. Inscreva-se!"
        ),
        "palavras_chave_canal": "inteligência artificial, ia, ai, tecnologia, tecnologia e ia, agentes de ia, chatgpt, openai, gemini, claude, anthropic, nvidia, chips de ia, llm, automação com ia, ferramentas de ia, machine learning, robótica, futuro da tecnologia, big techs, google ai, microsoft ai, inovação tecnológica, programação ia, segurança digital",
        "foto_perfil_path": "assets/jhonatan-avatar-preparado.png",
        "banner_path": "",
        "cor_primaria": "#0EA5E9",
        "cor_secundaria": "#F59E0B",
        "avatar": avatar_rel,
        "tokens_path": "credentials/youtube-tokens.json",
        "horarios": "09:00,12:00",
        "privacidade": "Não listado",
        "ativo_auto": True,
    }


def _normalizar_canal(cid: str, c: dict) -> dict:
    """Garante campos consistentes: cada canal tem seu nicho explícito e só o padrão usa avatar por padrão."""
    d = dict(c or {})
    d["id"] = cid
    if cid == CANAL_PADRAO_ID:
        padrao = _perfil_padrao()
        if not str(d.get("nicho") or "").strip():
            d["nicho"] = padrao["nicho"]
        if not d.get("temas_foco"):
            d["temas_foco"] = list(padrao["temas_foco"])
        if not str(d.get("modo_nicho") or "").strip():
            d["modo_nicho"] = padrao["modo_nicho"]
        if "nichado" not in d:
            d["nichado"] = (str(d.get("modo_nicho") or "").strip().lower() == "nichado")
        else:
            d["nichado"] = bool(d["nichado"])
            if d["nichado"] and str(d.get("modo_nicho") or "").strip() in ("", "generico"):
                d["modo_nicho"] = "nichado"
    else:
        d["modo_nicho"] = "nichado"
        d["nichado"] = True
    if "usar_avatar" not in d:
        d["usar_avatar"] = (cid == CANAL_PADRAO_ID)
    else:
        d["usar_avatar"] = bool(d["usar_avatar"])
    if not isinstance(d.get("temas_foco"), list):
        d["temas_foco"] = []
    icfg = obter_idioma_config(d.get("idioma") or "pt-BR")
    d["idioma"] = icfg["codigo"]
    pcfg = obter_pais_config(d.get("pais") or d.get("regiao") or icfg["geo_trends"])
    d["pais"] = pcfg["codigo"]
    d["regiao"] = d.get("regiao") or pcfg["geo"]
    if not isinstance(d.get("idiomas_extras"), list):
        d["idiomas_extras"] = []

    seg = str(d.get("segmento") or "documental_viral").strip()
    if seg not in SEGMENTOS_CANAL:
        seg = "documental_viral"
    d["segmento"] = seg
    d.setdefault("tom_roteiro", SEGMENTOS_CANAL[seg]["tom"])
    if "modo_serie_continua" not in d:
        d["modo_serie_continua"] = seg in ("infantil_historias", "serie_continua")
    else:
        d["modo_serie_continua"] = bool(d["modo_serie_continua"])
    d.setdefault("titulo_saga", "")

    cat_v = listar_vozes_idioma(icfg["codigo"])
    d["voz"] = voz_para_idioma(icfg["codigo"], d.get("voz") or cat_v["principal"])
    d.setdefault("voz_feminina", cat_v["femininas"][0])
    masc_ex = next((v for v in cat_v["masculinas"] if v != d["voz"]), cat_v["masculinas"][-1])
    d.setdefault("voz_masculina_extra", masc_ex)
    d["usar_elenco_multivoz"] = bool(d.get("usar_elenco_multivoz", False))

    d.setdefault("tema_visual", "jhonatan-satiro")
    d.setdefault("bgm_mood", "auto")
    d.setdefault("ritmo_edicao", "dinamico")
    d.setdefault("carisma_voz", "carismatico")
    d.setdefault("slogan", "")
    d.setdefault("descricao_canal", "")
    d.setdefault("palavras_chave_canal", "")
    d["email_parceria"] = str(d.get("email_parceria") or EMAIL_PARCERIA_PADRAO).strip() or EMAIL_PARCERIA_PADRAO
    d.setdefault("foto_perfil_path", d.get("avatar") or "assets/jhonatan-avatar-preparado.png")
    d.setdefault("banner_path", "")
    d.setdefault("cor_primaria", "#0EA5E9")
    d.setdefault("cor_secundaria", "#F59E0B")
    if cid == CANAL_PADRAO_ID:
        if not str(d.get("slogan") or "").strip():
            d["slogan"] = "Inteligência Artificial, Agentes & Tecnologia de Ponta"
        if not str(d.get("descricao_canal") or "").strip():
            d["descricao_canal"] = (
                "Canal focado 100% em Inteligência Artificial (IA) e Tecnologia: novos modelos, "
                "agentes autônomos, automação, chips de IA, ferramentas práticas e inovações das Big Techs. Inscreva-se!"
            )
        if not str(d.get("palavras_chave_canal") or "").strip():
            d["palavras_chave_canal"] = "inteligência artificial, ia, ai, tecnologia, agentes de ia, chatgpt, openai, gemini, claude, nvidia, llm, automação"
        banner_padrao = "assets/banner-oficial-jhonatan-2560x1440.jpg"
        if not str(d.get("banner_path") or "").strip() and (ROOT_DIR / banner_padrao).exists():
            d["banner_path"] = banner_padrao
    if "legenda_karaoke" not in d:
        d["legenda_karaoke"] = True
    else:
        d["legenda_karaoke"] = bool(d["legenda_karaoke"])
    return d


def carregar_registro() -> dict:
    """Lê content/canais.json, migrando automaticamente a configuração legada se não existir."""
    if CANAIS_JSON.exists():
        try:
            dados = json.loads(CANAIS_JSON.read_text(encoding="utf-8"))
            if isinstance(dados, dict) and isinstance(dados.get("canais"), dict) and dados["canais"]:
                dados["canais"] = {cid: _normalizar_canal(cid, c) for cid, c in dados["canais"].items()}
                ativo = dados.get("canal_ativo")
                if ativo not in dados["canais"]:
                    dados["canal_ativo"] = next(iter(dados["canais"]))
                return dados
        except Exception:
            pass
    padrao = _perfil_padrao()
    dados = {"canal_ativo": CANAL_PADRAO_ID, "canais": {CANAL_PADRAO_ID: padrao}}
    salvar_registro(dados)
    return dados


def salvar_registro(dados: dict) -> None:
    CONTENT_DIR.mkdir(parents=True, exist_ok=True)
    CANAIS_JSON.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")


def listar_canais(apenas_ativos_auto: bool = False) -> list[dict]:
    reg = carregar_registro()
    canais = list(reg.get("canais", {}).values())
    if apenas_ativos_auto:
        canais = [c for c in canais if c.get("ativo_auto", True)]
    return canais


def obter_canal(canal_id: str | None = None) -> dict:
    """Retorna o perfil do canal solicitado, de VIDEO_MAKER_CHANNEL ou do canal ativo."""
    reg = carregar_registro()
    alvo = (canal_id or os.environ.get("VIDEO_MAKER_CHANNEL") or reg.get("canal_ativo") or CANAL_PADRAO_ID).strip()
    canais = reg.get("canais", {})
    if alvo in canais:
        return canais[alvo]
    # Tenta casar por handle ou slug
    alvo_slug = slug_canal(alvo)
    for cid, c in canais.items():
        if cid == alvo_slug or slug_canal(c.get("handle", "")) == alvo_slug:
            return c
    return next(iter(canais.values()), _perfil_padrao())


def definir_canal_ativo(canal_id: str) -> dict:
    reg = carregar_registro()
    c = obter_canal(canal_id)
    if c["id"] in reg["canais"]:
        reg["canal_ativo"] = c["id"]
        salvar_registro(reg)
    return c


def caminho_tokens(canal: dict | str | None = None) -> Path:
    c = obter_canal(canal) if not isinstance(canal, dict) else canal
    rel = str(c.get("tokens_path") or "").strip()
    if rel:
        p = Path(rel)
        return p if p.is_absolute() else (ROOT_DIR / rel)
    if c.get("id") == CANAL_PADRAO_ID:
        return CREDENTIALS_DIR / "youtube-tokens.json"
    return CHANNELS_CRED_DIR / slug_canal(c.get("id", "canal")) / "youtube-tokens.json"


CREDENCIAL_COMPARTILHADA = CREDENTIALS_DIR / "google-youtube.json"


def caminho_credenciais(canal: dict | str | None = None) -> Path:
    """Arquivo de credencial OAuth (client_id/client_secret) DESTE canal.

    Cada canal tem a sua cópia nomeada (credentials/channels/<id>/google-youtube-<id>.json), idêntica à
    compartilhada, porque todos os canais pertencem ao mesmo projeto Google Cloud / mesma conta.
    O canal principal usa credentials/google-youtube.json.
    """
    c = obter_canal(canal) if not isinstance(canal, dict) else canal
    rel = str(c.get("credentials_path") or "").strip()
    if rel:
        p = Path(rel)
        return p if p.is_absolute() else (ROOT_DIR / rel)
    if c.get("id") == CANAL_PADRAO_ID:
        return CREDENCIAL_COMPARTILHADA
    cid = slug_canal(c.get("id", "canal"))
    return CHANNELS_CRED_DIR / cid / f"google-youtube-{cid}.json"


def credencial_efetiva(canal: dict | str | None = None) -> Path:
    """Credencial própria do canal se existir; senão a compartilhada (compatibilidade)."""
    p = caminho_credenciais(canal)
    return p if p.exists() and p.stat().st_size > 20 else CREDENCIAL_COMPARTILHADA


def credencial_canal_ok(canal: dict | str | None = None) -> bool:
    p = caminho_credenciais(canal)
    if not (p.exists() and p.stat().st_size > 20):
        return False
    try:
        raw = json.loads(p.read_text(encoding="utf-8-sig"))
        cfg = raw.get("web") or raw.get("installed") or {}
        return bool(cfg.get("client_id")) and bool(cfg.get("client_secret"))
    except Exception:
        return False


def garantir_credencial_canal(canal: dict | str | None = None, forcar: bool = False) -> dict:
    """Duplica a credencial compartilhada para o canal (nome do canal no arquivo) e registra em canais.json."""
    c = obter_canal(canal) if not isinstance(canal, dict) else canal
    destino = caminho_credenciais(c)
    res = {"canal": c.get("id"), "arquivo": str(destino), "copiado": False, "ok": False, "erro": ""}
    try:
        # Só duplica para o registro REAL (content/canais.json). Registros temporários (testes) nunca copiam segredos.
        if Path(CANAIS_JSON).resolve() != (ROOT_DIR / "content" / "canais.json").resolve():
            res["erro"] = "registro temporário: duplicação ignorada"
            return res
        if destino.resolve() == CREDENCIAL_COMPARTILHADA.resolve():
            res["ok"] = CREDENCIAL_COMPARTILHADA.exists()
            return res
        if not CREDENCIAL_COMPARTILHADA.exists():
            res["erro"] = "credentials/google-youtube.json (origem) não encontrado."
            return res
        if forcar or not destino.exists() or destino.stat().st_size < 20:
            destino.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(CREDENCIAL_COMPARTILHADA, destino)
            res["copiado"] = True
        res["ok"] = credencial_canal_ok(c)
        rel = destino.relative_to(ROOT_DIR).as_posix() if str(destino).startswith(str(ROOT_DIR)) else str(destino)
        reg = carregar_registro()
        alvo = reg.get("canais", {}).get(c.get("id"))
        if alvo is not None and alvo.get("credentials_path") != rel:
            alvo["credentials_path"] = rel
            salvar_registro(reg)
    except Exception as exc:  # noqa: BLE001
        res["erro"] = str(exc)
    return res


def inventario_credenciais() -> list[dict]:
    """Uma linha por canal: nome, handle, ID do YouTube, credencial nomeada e tokens (para GUI, agentes e orquestrador)."""
    inv = []
    for ch in listar_canais():
        cred = caminho_credenciais(ch)
        tok = caminho_tokens(ch)
        inv.append({
            "id": ch.get("id"),
            "nome": ch.get("nome", ""),
            "handle": ch.get("handle", ""),
            "youtube_channel_id": ch.get("youtube_channel_id", ""),
            "credencial_arquivo": cred.name,
            "credencial_propria": cred.exists() and cred.resolve() != CREDENCIAL_COMPARTILHADA.resolve(),
            "credencial_ok": credencial_canal_ok(ch),
            "tokens_arquivo": tok.name,
            "tokens_ok": canal_conectado(ch),
        })
    return inv


def duplicar_credenciais_para_todos_canais(forcar: bool = False) -> list[dict]:
    return [garantir_credencial_canal(ch, forcar=forcar) for ch in listar_canais()]


def canal_conectado(canal: dict | str | None = None) -> bool:
    p = caminho_tokens(canal)
    return p.exists() and p.stat().st_size > 20


def caminho_avatar(canal: dict | str | None = None) -> Path:
    c = obter_canal(canal) if not isinstance(canal, dict) else canal
    rel = str(c.get("avatar") or "").strip()
    if rel:
        p = Path(rel) if Path(rel).is_absolute() else (ROOT_DIR / rel)
        if p.exists():
            return p
    for cand in (
        ROOT_DIR / "assets" / "jhonatan-avatar-preparado.png",
        ROOT_DIR / "templates" / "1" / "jhonatan-avatar.png",
    ):
        if cand.exists():
            return cand
    return ROOT_DIR / "assets" / "jhonatan-avatar-preparado.png"


def pasta_videos_canal(canal: dict | str | None = None) -> Path:
    """Canal padrão preserva videos/<tema>; canais extras ficam isolados em videos/<canal_id>/<tema>."""
    c = obter_canal(canal) if not isinstance(canal, dict) else canal
    if c.get("id") == CANAL_PADRAO_ID:
        return ROOT_DIR / "videos"
    return ROOT_DIR / "videos" / slug_canal(c.get("id", "canal"))


_STOPWORDS_NICHO = {
    "para", "como", "com", "sobre", "mais", "muito", "isso", "esse", "esta",
    "tudo", "voce", "seu", "sua", "dos", "das", "nos", "nas", "por", "que",
    "uma", "uns", "umas", "the", "and", "for", "with", "del", "las", "los",
    "dicas", "segredos", "historia", "curiosidades", "novidades", "canal",
    "de", "da", "do", "em", "no", "na", "ao", "os", "as", "um", "ou", "se",
    "ja", "so", "sem", "sob", "pro", "pra", "impacto", "impactos", "risco",
    "riscos", "urgente", "urgentes", "brasil", "mundo", "global", "nacional",
    "hoje", "agora", "novo", "nova", "novos", "novas", "geral", "completo",
    "completa", "verdade", "analise",
}

_SIGLAS_NICHO_VALIDAS = {
    "ia", "ai", "ti", "vr", "ar", "3d", "5g", "6g", "pc", "tv", "f1",
    "ufc", "nba", "nfl", "pib", "mei", "clt", "gpu", "cpu", "llm", "agi",
    "api", "app", "web", "iot", "aws", "dna", "rna", "ufo",
}


def _norm_txt(s: str) -> str:
    txt = unicodedata.normalize("NFKD", str(s or ""))
    txt = "".join(ch for ch in txt if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", txt.lower()).strip()


def eh_canal_generico(canal: dict | str | None = None) -> bool:
    """Somente o canal principal (jhonatan-satiro) sem nicho restrito é genérico."""
    c = obter_canal(canal) if not isinstance(canal, dict) else _normalizar_canal(canal.get("id", CANAL_PADRAO_ID), canal)
    return c.get("id") == CANAL_PADRAO_ID and not bool(c.get("nichado"))


def usar_avatar_ativo(canal: dict | str | None = None) -> bool:
    """Indica se o canal deve renderizar o avatar falante / apresentador visual."""
    c = obter_canal(canal) if not isinstance(canal, dict) else _normalizar_canal(canal.get("id", CANAL_PADRAO_ID), canal)
    return bool(c.get("usar_avatar", c.get("id") == CANAL_PADRAO_ID))


def pilares_nicho_canal(canal: dict | str | None = None) -> list[str]:
    """Lista ordenada e única de buscas/pilares válidos para um canal nichado."""
    c = obter_canal(canal) if not isinstance(canal, dict) else _normalizar_canal(canal.get("id", CANAL_PADRAO_ID), canal)
    vistos: set[str] = set()
    pilares: list[str] = []

    def _add(item: str) -> None:
        val = str(item or "").strip()
        chave = _norm_txt(val)
        if val and chave and chave not in vistos:
            vistos.add(chave)
            pilares.append(val)

    for tf in c.get("temas_foco", []):
        _add(tf)
    nicho = str(c.get("nicho") or "").strip()
    if nicho:
        _add(nicho)
        for parte in re.split(r"[,;|/]+", nicho):
            _add(parte)
    return pilares


def tema_pertence_ao_nicho(tema: str, canal: dict | str | None = None, contexto: str = "") -> bool:
    """Valida se um assunto combina com o nicho do canal (canais secundários são estritamente nichados)."""
    c = obter_canal(canal) if not isinstance(canal, dict) else _normalizar_canal(canal.get("id", CANAL_PADRAO_ID), canal)
    if eh_canal_generico(c):
        return True
    pilares = pilares_nicho_canal(c)
    if not pilares:
        return False
    texto = _norm_txt(f"{tema} {contexto}")
    palavras_texto = re.findall(r"[a-z0-9]+", texto)
    set_texto = set(palavras_texto)
    stems_texto = {w[:5] for w in palavras_texto if len(w) >= 5} | {w.rstrip("s") for w in palavras_texto if len(w) >= 4}
    for pilar in pilares:
        p_norm = _norm_txt(pilar)
        if not p_norm:
            continue
        if (len(p_norm) >= 4 and p_norm not in _STOPWORDS_NICHO and p_norm in texto):
            return True
        toks = [
            t for t in re.findall(r"[a-z0-9]+", p_norm)
            if ((len(t) >= 4 or t in _SIGLAS_NICHO_VALIDAS) and t not in _STOPWORDS_NICHO)
        ]
        for tok in toks:
            if tok in set_texto:
                return True
            if len(tok) >= 4 and tok.rstrip("s") in stems_texto:
                return True
            if len(tok) >= 5 and tok[:5] in stems_texto:
                return True
    return False


def garantir_reserva_nicho(canal: dict | str | None = None, sobrescrever: bool = False) -> Path:
    """Cria ou garante o arquivo de temas reserva exclusivo de um canal nichado."""
    c = obter_canal(canal) if not isinstance(canal, dict) else _normalizar_canal(canal.get("id", CANAL_PADRAO_ID), canal)
    if eh_canal_generico(c):
        return CONTENT_DIR / "temas-reserva.txt"
    CONTENT_DIR.mkdir(parents=True, exist_ok=True)
    arq = CONTENT_DIR / f"temas-reserva-{slug_canal(c['id'])}.txt"
    existentes: list[str] = []
    if arq.exists() and not sobrescrever:
        existentes = [
            ln.strip() for ln in arq.read_text(encoding="utf-8", errors="ignore").splitlines()
            if ln.strip() and not ln.strip().startswith("#")
        ]
    if existentes and not sobrescrever:
        return arq

    pilares = pilares_nicho_canal(c)
    linhas = [
        f"# Reserva exclusiva do canal {c.get('nome', c['id'])} ({c.get('handle', '')})",
        f"# Modo: NICHADO — Nicho: {c.get('nicho', '') or 'não definido'}",
        "# Adicione 1 tema por linha (todos devem pertencer ao nicho acima).",
        "",
    ]
    vistos: set[str] = set()
    for p in pilares:
        for sug in (
            p,
            f"O que mudou em {p} recentemente",
            f"Como funciona {p} na prática",
            f"Curiosidades e segredos de {p}",
            f"O futuro de {p}",
        ):
            k = _norm_txt(sug)
            if k not in vistos:
                vistos.add(k)
                linhas.append(sug)
    arq.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return arq


def caminho_reserva_canal(canal: dict | str | None = None) -> Path:
    c = obter_canal(canal) if not isinstance(canal, dict) else _normalizar_canal(canal.get("id", CANAL_PADRAO_ID), canal)
    if eh_canal_generico(c):
        return CONTENT_DIR / "temas-reserva.txt"
    return garantir_reserva_nicho(c, sobrescrever=False)


def adicionar_ou_atualizar_canal(
    nome: str,
    canal_id: str = "",
    handle: str = "",
    nicho: str = "",
    apresentador: str = "",
    voz: str = "pt-BR-AntonioNeural",
    rate: str = "+5%",
    avatar: str = "",
    formato: str = "misto",
    horarios: str = "09:00,12:00",
    privacidade: str = "Não listado",
    temas_foco: list[str] | None = None,
    youtube_channel_id: str = "",
    ativo_auto: bool = True,
    usar_avatar: bool | None = None,
    modo_nicho: str = "",
    idioma: str | None = None,
    idiomas_extras: list[str] | None = None,
    regiao: str | None = None,
    tema_visual: str | None = None,
    bgm_mood: str | None = None,
    ritmo_edicao: str | None = None,
    carisma_voz: str | None = None,
    legenda_karaoke: bool | None = None,
    pais: str | None = None,
    segmento: str | None = None,
    tom_roteiro: str | None = None,
    modo_serie_continua: bool | None = None,
    titulo_saga: str | None = None,
    usar_elenco_multivoz: bool | None = None,
    voz_feminina: str | None = None,
    voz_masculina_extra: str | None = None,
    slogan: str | None = None,
    descricao_canal: str | None = None,
    palavras_chave_canal: str | None = None,
    foto_perfil_path: str | None = None,
    banner_path: str | None = None,
    cor_primaria: str | None = None,
    cor_secundaria: str | None = None,
) -> dict:
    reg = carregar_registro()
    cid = slug_canal(canal_id or nome)
    existente = reg["canais"].get(cid, {})
    if cid == CANAL_PADRAO_ID:
        tok_rel = existente.get("tokens_path") or "credentials/youtube-tokens.json"
    else:
        tok_rel = existente.get("tokens_path") or f"credentials/channels/{cid}/youtube-tokens.json"
        (ROOT_DIR / tok_rel).parent.mkdir(parents=True, exist_ok=True)

    handle_fmt = handle.strip()
    if handle_fmt and not handle_fmt.startswith("@"):
        handle_fmt = f"@{handle_fmt}"
    if not handle_fmt:
        handle_fmt = existente.get("handle") or f"@{cid}"

    nicho_val = nicho.strip() if nicho is not None else existente.get("nicho", "")
    if cid == CANAL_PADRAO_ID and not nicho_val and modo_nicho != "nichado":
        modo_val = "generico"
    else:
        modo_val = "nichado"

    if usar_avatar is not None:
        avatar_on = bool(usar_avatar)
    elif "usar_avatar" in existente:
        avatar_on = bool(existente["usar_avatar"])
    else:
        avatar_on = (cid == CANAL_PADRAO_ID)

    icfg = obter_idioma_config(idioma or existente.get("idioma") or "pt-BR")
    pcfg = obter_pais_config(pais or regiao or existente.get("pais") or existente.get("regiao") or icfg["geo_trends"])
    cat_v = listar_vozes_idioma(icfg["codigo"])
    voz_escolhida = voz_para_idioma(icfg["codigo"], voz or existente.get("voz") or cat_v["principal"])
    seg_val = (segmento or existente.get("segmento") or "documental_viral").strip()
    if seg_val not in SEGMENTOS_CANAL:
        seg_val = "documental_viral"
    tom_val = (tom_roteiro or existente.get("tom_roteiro") or SEGMENTOS_CANAL[seg_val]["tom"]).strip()
    serie_val = bool(modo_serie_continua) if modo_serie_continua is not None else bool(
        existente.get("modo_serie_continua", seg_val in ("infantil_historias", "serie_continua"))
    )
    saga_val = (titulo_saga if titulo_saga is not None else existente.get("titulo_saga", "")).strip()
    multivoz_val = bool(usar_elenco_multivoz) if usar_elenco_multivoz is not None else bool(existente.get("usar_elenco_multivoz", False))
    voz_fem_val = (voz_feminina or existente.get("voz_feminina") or cat_v["femininas"][0]).strip()
    masc_def = next((v for v in cat_v["masculinas"] if v != voz_escolhida), cat_v["masculinas"][-1])
    voz_masc2_val = (voz_masculina_extra or existente.get("voz_masculina_extra") or masc_def).strip()

    perfil = {
        "id": cid,
        "nome": (nome or existente.get("nome") or cid).strip(),
        "apresentador": (apresentador or existente.get("apresentador") or nome or cid).strip(),
        "handle": handle_fmt,
        "youtube_channel_id": youtube_channel_id or existente.get("youtube_channel_id", ""),
        "nicho": nicho_val,
        "temas_foco": temas_foco if temas_foco is not None else existente.get("temas_foco", []),
        "modo_nicho": modo_val,
        "nichado": (modo_val == "nichado"),
        "usar_avatar": avatar_on,
        "formato": formato or existente.get("formato", "misto"),
        "voz": voz_escolhida,
        "voz_feminina": voz_fem_val,
        "voz_masculina_extra": voz_masc2_val,
        "usar_elenco_multivoz": multivoz_val,
        "rate": rate or existente.get("rate", "+5%"),
        "idioma": icfg["codigo"],
        "idiomas_extras": idiomas_extras if idiomas_extras is not None else existente.get("idiomas_extras", []),
        "pais": pcfg["codigo"],
        "regiao": (regiao or pcfg["geo"] or icfg["geo_trends"]).upper(),
        "segmento": seg_val,
        "tom_roteiro": tom_val,
        "modo_serie_continua": serie_val,
        "titulo_saga": saga_val,
        "tema_visual": tema_visual or existente.get("tema_visual", "jhonatan-satiro"),
        "bgm_mood": bgm_mood or existente.get("bgm_mood", "auto"),
        "ritmo_edicao": ritmo_edicao or existente.get("ritmo_edicao", "dinamico"),
        "carisma_voz": carisma_voz or existente.get("carisma_voz", "carismatico"),
        "legenda_karaoke": bool(legenda_karaoke) if legenda_karaoke is not None else bool(existente.get("legenda_karaoke", True)),
        "slogan": slogan if slogan is not None else existente.get("slogan", ""),
        "descricao_canal": descricao_canal if descricao_canal is not None else existente.get("descricao_canal", ""),
        "palavras_chave_canal": palavras_chave_canal if palavras_chave_canal is not None else existente.get("palavras_chave_canal", ""),
        "foto_perfil_path": foto_perfil_path if foto_perfil_path is not None else (existente["foto_perfil_path"] if "foto_perfil_path" in existente else (avatar or existente.get("avatar") or "assets/jhonatan-avatar-preparado.png")),
        "banner_path": banner_path if banner_path is not None else existente.get("banner_path", ""),
        "cor_primaria": (cor_primaria or existente.get("cor_primaria") or "#0EA5E9").strip(),
        "cor_secundaria": (cor_secundaria or existente.get("cor_secundaria") or "#F59E0B").strip(),
        "avatar": avatar or existente.get("avatar") or "assets/jhonatan-avatar-preparado.png",
        "tokens_path": tok_rel,
        "credentials_path": existente.get("credentials_path") or (
            "credentials/google-youtube.json" if cid == CANAL_PADRAO_ID
            else f"credentials/channels/{cid}/google-youtube-{cid}.json"
        ),
        "horarios": horarios or existente.get("horarios", "09:00,12:00"),
        "privacidade": privacidade or existente.get("privacidade", "Não listado"),
        "ativo_auto": bool(ativo_auto),
        "email_parceria": str(existente.get("email_parceria") or EMAIL_PARCERIA_PADRAO).strip() or EMAIL_PARCERIA_PADRAO,
    }
    for _extra_k in ("redes_sociais", "autentico_camera", "categoria_youtube", "seo_padrao_videos", "padrao_publicacao"):
        if _extra_k in existente:
            perfil[_extra_k] = existente[_extra_k]
    reg["canais"][cid] = perfil
    salvar_registro(reg)
    try:
        garantir_credencial_canal(perfil)  # cada canal nasce com a sua credencial nomeada
    except Exception:
        pass
    if perfil["nichado"]:
        garantir_reserva_nicho(perfil, sobrescrever=False)
    return perfil


def remover_canal(canal_id: str) -> bool:
    cid = slug_canal(canal_id)
    if cid == CANAL_PADRAO_ID:
        return False
    reg = carregar_registro()
    if cid not in reg["canais"]:
        return False
    removido = reg["canais"].pop(cid, None)
    try:  # remove só a CÓPIA nomeada da credencial (os tokens e a origem nunca são apagados aqui)
        if removido is not None and Path(CANAIS_JSON).resolve() == (ROOT_DIR / "content" / "canais.json").resolve():
            cp = caminho_credenciais(removido)
            if cp.exists() and cp.resolve() != CREDENCIAL_COMPARTILHADA.resolve() and cp.name == f"google-youtube-{cid}.json":
                cp.unlink()
    except Exception:
        pass
    if reg.get("canal_ativo") == cid:
        reg["canal_ativo"] = CANAL_PADRAO_ID if CANAL_PADRAO_ID in reg["canais"] else next(iter(reg["canais"]), "")
    salvar_registro(reg)
    return True


# ==============================================================================
# PERFIL DE AGENTES / SUBAGENTES / ORQUESTRADORES POR CANAL
# ==============================================================================
# Fonte única: os dados do próprio canal (content/canais.json). O perfil é DERIVADO sob demanda, então nunca
# fica fora de sincronia. Não contém segredos (apenas nomes de arquivos de credencial/tokens).
AGENTES_PERFIL_NOMES: dict[int, str] = {
    1: "Estratégia de Canal, Nicho, País & Branding",
    2: "Radar Viral Multi-Rede",
    3: "Roteiro, Continuidade & Curadoria Linguística",
    4: "Curadoria de Mídia Licenciada",
    5: "Áudio, Voz & Edição",
    6: "Thumbnail & 3 Primeiros Frames",
    7: "Qualidade, Compliance & Monetização",
    8: "Publicação, SEO & Limpeza",
}

# subagente -> (ordem do agente, chaves das diretrizes do agente que ele herda)
SUBAGENTES_PERFIL: dict[str, tuple[int, tuple[str, ...]]] = {
    "sub_1_1_nicho_pais": (1, ("canal", "nicho", "modo_nicho", "pais", "idioma", "segmento")),
    "sub_1_2_branding": (1, ("slogan", "cores", "foto_perfil", "banner", "email_parceria")),
    "sub_1_3_roteamento": (1, ("canal", "handle", "nicho", "temas_foco", "idioma")),
    "sub_2_1_trends_news": (2, ("geo", "regiao", "idioma", "wiki_lang")),
    "sub_2_2_social": (2, ("idioma", "temas_foco", "filtro_por_nicho")),
    "sub_2_3_antirep": (2, ("historico_isolado", "reserva_temas")),
    "sub_3_1_gancho": (3, ("tom", "segmento", "idioma")),
    "sub_3_2_curadoria_lang": (3, ("idioma", "multivoz", "tom")),
    "sub_3_3_duracao_fontes": (3, ("teto_wikipedia_pct", "serie_continua", "titulo_saga")),
    "sub_4_1_openverse_pexels": (4, ("idioma_busca", "licenciamento")),
    "sub_4_2_antihomonimo": (4, ("nicho", "idioma_busca")),
    "sub_4_3_prints_sociais": (4, ("usar_avatar", "idioma_busca")),
    "sub_5_1_voz_neural": (5, ("voz", "voz_feminina", "voz_masculina_extra", "rate", "multivoz")),
    "sub_5_2_trilha": (5, ("bgm", "ritmo")),
    "sub_5_3_karaoke": (5, ("karaoke", "carisma_voz")),
    "sub_6_1_composicao": (6, ("cores", "tema_visual", "idioma_texto")),
    "sub_6_2_3frames": (6, ("frames_capa", "foto_perfil")),
    "sub_6_3_pixel_audit": (6, ("frames_capa",)),
    "sub_7_1_compliance": (7, ("politica_idioma", "privacidade")),
    "sub_7_2_duracao_ritmo": (7, ("duracao_longo_min_s", "duracao_short_min_s", "duracao_serie_min_s")),
    "sub_7_3_autocura": (7, ("frames_capa", "duracao_short_min_s")),
    "sub_8_1_seo": (8, ("idioma", "palavras_chave", "descricao_canal")),
    "sub_8_2_upload": (8, ("credencial", "tokens", "youtube_channel_id", "horarios", "privacidade")),
    "sub_8_3_limpeza": (8, ("pasta_videos", "limpeza")),
}

ORQUESTRADORES_DOMINIO_PERFIL: dict[str, tuple[str, tuple[int, ...]]] = {
    "editorial": ("Orquestrador Editorial (Estratégia, Radar & Roteiro)", (1, 2, 3)),
    "producao": ("Orquestrador de Produção (Mídia, Áudio/Voz & Thumb 3-Frames)", (4, 5, 6)),
    "publicacao": ("Orquestrador de Qualidade & Publicação (QA, Upload & Limpeza)", (7, 8)),
}


def perfil_agentes_canal(canal: dict | str | None = None) -> dict:
    """Configuração PERSONALIZADA de cada agente, subagente e orquestrador para UM canal."""
    c = obter_canal(canal) if not isinstance(canal, dict) else canal
    icfg = obter_idioma_config(c.get("idioma") or "pt-BR")
    pcfg = obter_pais_config(c.get("pais") or c.get("regiao") or icfg["geo_trends"])
    generico = eh_canal_generico(c)
    cat_v = listar_vozes_idioma(icfg["codigo"])
    cred = caminho_credenciais(c)
    tok = caminho_tokens(c)

    def _rel(p: Path) -> str:
        try:
            return Path(p).resolve().relative_to(ROOT_DIR.resolve()).as_posix()
        except Exception:
            return str(p)

    ag: dict[int, dict] = {
        1: {
            "canal": c.get("id"), "handle": c.get("handle", ""), "nome": c.get("nome", ""),
            "nicho": c.get("nicho", ""), "modo_nicho": "generico" if generico else "nichado",
            "pais": pcfg["codigo"], "idioma": icfg["codigo"], "segmento": c.get("segmento", "documental_viral"),
            "slogan": c.get("slogan", ""), "cores": [c.get("cor_primaria", ""), c.get("cor_secundaria", "")],
            "foto_perfil": c.get("foto_perfil_path", ""), "banner": c.get("banner_path", ""),
            "temas_foco": c.get("temas_foco", []), "email_parceria": EMAIL_PARCERIA_PADRAO,
        },
        2: {
            "geo": pcfg["geo"], "regiao": c.get("regiao") or pcfg["geo"], "idioma": icfg["codigo"],
            "wiki_lang": icfg["wiki_lang"], "filtro_por_nicho": not generico,
            "temas_foco": c.get("temas_foco", []), "pilares": pilares_nicho_canal(c),
            "historico_isolado": True, "reserva_temas": f"content/temas-reserva-{c.get('id')}.txt" if not generico else "content/temas-reserva.txt",
            "fontes": ["Google Trends", "Google News", "YouTube em alta", "Reddit", "X"],
        },
        3: {
            "tom": c.get("tom_roteiro", "envolvente_engracado"), "segmento": c.get("segmento", "documental_viral"),
            "idioma": icfg["codigo"], "multivoz": bool(c.get("usar_elenco_multivoz", False)),
            "serie_continua": bool(c.get("modo_serie_continua", False)), "titulo_saga": c.get("titulo_saga", ""),
            "teto_wikipedia_pct": 20, "sem_apresentacao_pessoal": True,
        },
        4: {
            "usar_avatar": bool(usar_avatar_ativo(c)), "idioma_busca": icfg["wiki_lang"],
            "licenciamento": "somente mídia licenciada/livre (Openverse, Pexels, Wikimedia) sem marca d'água",
            "nicho": c.get("nicho", ""),
        },
        5: {
            "voz": voz_para_idioma(icfg["codigo"], c.get("voz", icfg["voz_padrao"])),
            "voz_feminina": c.get("voz_feminina") or cat_v["femininas"][0],
            "voz_masculina_extra": c.get("voz_masculina_extra") or cat_v["masculinas"][-1],
            "rate": c.get("rate", "+5%"), "multivoz": bool(c.get("usar_elenco_multivoz", False)),
            "bgm": c.get("bgm_mood", "auto"), "ritmo": c.get("ritmo_edicao", "dinamico"),
            "karaoke": bool(c.get("legenda_karaoke", True)), "carisma_voz": c.get("carisma_voz", "carismatico"),
        },
        6: {
            "cores": [c.get("cor_primaria", ""), c.get("cor_secundaria", "")], "tema_visual": c.get("tema_visual", ""),
            "idioma_texto": icfg["codigo"], "frames_capa": 3, "foto_perfil": c.get("foto_perfil_path", ""),
            "banner": c.get("banner_path", ""),
        },
        7: {
            "duracao_longo_min_s": 1860, "duracao_longo_max_s": 2760, "duracao_short_min_s": 75, "duracao_short_max_s": 120, "duracao_serie_min_s": 85,
            "politica_idioma": icfg["codigo"], "privacidade": c.get("privacidade", "Não listado"),
        },
        8: {
            "credencial": _rel(cred), "tokens": _rel(tok), "youtube_channel_id": c.get("youtube_channel_id", ""),
            "horarios": c.get("horarios", "09:00,12:00"), "privacidade": c.get("privacidade", "Não listado"),
            "idioma": icfg["codigo"], "palavras_chave": c.get("palavras_chave_canal", ""),
            "descricao_canal": c.get("descricao_canal", ""),
            "pasta_videos": _rel(pasta_videos_canal(c)),
            "limpeza": "apagar somente após publicação confirmada (PowerShell Remove-Item -Force)",
        },
    }
    subs = {
        sid: {"agente": ordem, **{k: ag[ordem].get(k) for k in chaves}}
        for sid, (ordem, chaves) in SUBAGENTES_PERFIL.items()
    }
    doms = {
        did: {
            "nome": nome, "agentes": list(ordens), "canal": c.get("id"), "handle": c.get("handle", ""),
            "idioma": icfg["codigo"], "pais": pcfg["codigo"],
            "foco": f"{c.get('nicho') or 'geral em alta'} • {icfg['codigo']} • {pcfg['codigo']}",
        }
        for did, (nome, ordens) in ORQUESTRADORES_DOMINIO_PERFIL.items()
    }
    return {
        "canal_id": c.get("id"), "nome": c.get("nome", ""), "handle": c.get("handle", ""),
        "agentes": {o: {"nome": AGENTES_PERFIL_NOMES[o], **ag[o]} for o in ag},
        "subagentes": subs,
        "orquestradores": doms,
        "meta_orquestrador": {
            "nome": "MetaOrquestradorSupremo", "canal": c.get("id"), "handle": c.get("handle", ""),
            "credencial": _rel(cred), "dominios": list(doms),
        },
    }


def salvar_perfis_agentes_todos_canais() -> Path:
    """Grava content/agentes-por-canal.json (visão derivada de TODOS os canais, sem segredos)."""
    import datetime as _dt
    dados = {
        "gerado_em": _dt.datetime.now().isoformat(timespec="seconds"),
        "canais": {ch["id"]: perfil_agentes_canal(ch) for ch in listar_canais()},
    }
    p = CONTENT_DIR / "agentes-por-canal.json"
    p.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


def aplicar_env_canal(
    canal_id: str | None = None,
    env: dict[str, str] | None = None,
    idioma_override: str | None = None,
    pais_override: str | None = None,
) -> dict[str, str]:
    """Injeta variáveis de ambiente do canal escolhido para Node, Python e YouTube upload."""
    c = obter_canal(canal_id)
    alvo = env if env is not None else os.environ
    icfg = obter_idioma_config(idioma_override or c.get("idioma") or "pt-BR")
    pcfg = obter_pais_config(pais_override or c.get("pais") or c.get("regiao") or icfg["geo_trends"])
    voz_canal = voz_para_idioma(icfg["codigo"], c.get("voz", icfg["voz_padrao"]))
    cat_v = listar_vozes_idioma(icfg["codigo"])
    alvo["VIDEO_MAKER_CHANNEL"] = c["id"]
    alvo["VIDEO_MAKER_CHANNEL_NAME"] = c.get("nome", c["id"])
    alvo["VIDEO_MAKER_CHANNEL_HANDLE"] = c.get("handle", "@jhonatan.satiro")
    alvo["VIDEO_MAKER_CHANNEL_ID_YT"] = str(c.get("youtube_channel_id", "") or "")
    alvo["VIDEO_MAKER_PRESENTER"] = c.get("apresentador", c.get("nome", "Jhonatan Satiro"))
    alvo["VIDEO_MAKER_VOICE"] = voz_canal
    alvo["VIDEO_MAKER_VOICE_FEM"] = str(c.get("voz_feminina") or cat_v["femininas"][0])
    alvo["VIDEO_MAKER_VOICE_MASC2"] = str(c.get("voz_masculina_extra") or next((v for v in cat_v["masculinas"] if v != voz_canal), cat_v["masculinas"][-1]))
    alvo["VIDEO_MAKER_MULTIVOZ"] = "1" if c.get("usar_elenco_multivoz", False) else "0"
    alvo["VIDEO_MAKER_RATE"] = c.get("rate", "+5%")
    alvo["VIDEO_MAKER_LANG"] = icfg["codigo"]
    alvo["VIDEO_MAKER_PAIS"] = pcfg["codigo"]
    alvo["VIDEO_MAKER_GEO"] = pcfg["geo"]
    alvo["VIDEO_MAKER_SEGMENTO"] = c.get("segmento", "documental_viral")
    alvo["VIDEO_MAKER_TOM_ROTEIRO"] = c.get("tom_roteiro", "envolvente_engracado")
    alvo["VIDEO_MAKER_SERIE_CONTINUA"] = "1" if c.get("modo_serie_continua", False) else "0"
    alvo["VIDEO_MAKER_TITULO_SAGA"] = str(c.get("titulo_saga") or "")
    alvo["VIDEO_MAKER_THEME"] = c.get("tema_visual", "jhonatan-satiro")
    alvo["VIDEO_MAKER_BGM"] = c.get("bgm_mood", "auto")
    alvo["VIDEO_MAKER_RITMO"] = c.get("ritmo_edicao", "dinamico")
    alvo["VIDEO_MAKER_CARISMA_VOZ"] = c.get("carisma_voz", "carismatico")
    alvo["VIDEO_MAKER_KARAOKE"] = "1" if c.get("legenda_karaoke", True) else "0"
    alvo["VIDEO_MAKER_AVATAR"] = str(caminho_avatar(c))
    alvo["VIDEO_MAKER_USAR_AVATAR"] = "1" if usar_avatar_ativo(c) else "0"
    alvo["VIDEO_MAKER_AVATAR_3D"] = "1" if usar_avatar_ativo(c) else "0"
    alvo["VIDEO_MAKER_TOKENS"] = str(caminho_tokens(c))
    alvo["VIDEO_MAKER_CREDENTIALS"] = str(credencial_efetiva(c))
    alvo["VIDEO_MAKER_NICHO"] = c.get("nicho", "")
    alvo["VIDEO_MAKER_MODO_NICHO"] = "generico" if eh_canal_generico(c) else "nichado"
    alvo["VIDEO_MAKER_TEMAS_FOCO"] = json.dumps(c.get("temas_foco", []), ensure_ascii=False)
    alvo["VIDEO_MAKER_VIDEOS_DIR"] = str(pasta_videos_canal(c))
    return alvo


# ==============================================================================
# SUGESTÃO INTELIGENTE DE NICHOS POR PAÍS & MOTOR DE SÉRIES CONTÍNUAS EPISÓDICAS
# ==============================================================================
_CATALOGO_NICHOS_PAIS: dict[str, list[dict]] = {
    "BR": [
        {
            "nicho": "Futebol Brasileiro, Bastidores & Mercado da Bola",
            "subnichos": "Brasileirão, Seleção Brasileira, transferências, polêmicas do dia",
            "segmento": "documental_viral",
            "potencial_cpm": "Alto (Massa + Patrocínios)",
            "motivo_viral": "Pico diário no X, Google Trends e YouTube no mesmo dia",
            "exemplos_temas": ["Brasileirão hoje", "Seleção Brasileira convocação", "Mercado da bola"],
        },
        {
            "nicho": "Inteligência Artificial, Ciência e Negócios Digitais",
            "subnichos": "IA aplicada, startups, economia, novas tecnologias",
            "segmento": "humor_curiosidades",
            "potencial_cpm": "Muito Alto (Tech & Finanças)",
            "motivo_viral": "Altíssima busca no Google Trends e engajamento em comunidades tech",
            "exemplos_temas": ["Nova IA gratuita", "Mistérios do universo", "Invenções brasileiras"],
        },
        {
            "nicho": "Histórias Infantis, Fábulas e Músicas Educativas",
            "subnichos": "Aventuras em episódios contínuos, músicas de ninar, animais falantes",
            "segmento": "infantil_historias",
            "potencial_cpm": "Recorrente (Replay altíssimo)",
            "motivo_viral": "Crianças e pais assistem em sequência contínua todos os dias",
            "exemplos_temas": ["A Floresta Mágica dos Sons", "As Aventuras de Leo e Luna", "Canção das Estrelas"],
        },
        {
            "nicho": "Mistérios Históricos, Casos Curiosos & Brasil Profundo",
            "subnichos": "Lendas reais, arqueologia, segredos da história do Brasil e mundo",
            "segmento": "investigativo_misterio",
            "potencial_cpm": "Alto (Retenção longa)",
            "motivo_viral": "Alta taxa de retenção e comentários no YouTube e Reddit",
            "exemplos_temas": ["Cidades submersas no Brasil", "Mistérios da Amazônia", "Segredos antigos"],
        },
    ],
    "US": [
        {
            "nicho": "AI Breakthroughs, Silicon Valley & Tech Drama",
            "subnichos": "Artificial Intelligence, Nvidia, OpenAI, futuristic gadgets",
            "segmento": "humor_curiosidades",
            "potencial_cpm": "Ultra Alto ($12-$25 RPM)",
            "motivo_viral": "Explodes daily across X, Reddit r/technology and YouTube US",
            "exemplos_temas": ["OpenAI new release", "SpaceX Starship launch", "AI robots 2026"],
        },
        {
            "nicho": "Kids Bedtime Stories, Fables & Educational Songs",
            "subnichos": "Ongoing multi-episode fairy tales, phonics songs, animal adventures",
            "segmento": "infantil_historias",
            "potencial_cpm": "Alto (Global Family Replay)",
            "motivo_viral": "Parents binge consecutive episodes in playlists every night",
            "exemplos_temas": ["The Magic Treehouse Saga", "Brave Little Fox", "Sleepy Starlight Song"],
        },
        {
            "nicho": "Unsolved Mysteries, Deep Sea & Space Anomalies",
            "subnichos": "NASA discoveries, strange history, bizarre true stories",
            "segmento": "investigativo_misterio",
            "potencial_cpm": "Muito Alto ($8-$16 RPM)",
            "motivo_viral": "Massive Reddit r/UnresolvedMysteries and YouTube Shorts momentum",
            "exemplos_temas": ["Mariana Trench discovery", "Voyager 1 anomaly", "Lost civilization"],
        },
        {
            "nicho": "Personal Finance, Wealth Stories & Business Failures",
            "subnichos": "How billion-dollar brands rose or collapsed, smart money",
            "segmento": "serie_continua",
            "potencial_cpm": "Máximo ($15-$30 RPM)",
            "motivo_viral": "Strong advertiser demand in the United States and UK",
            "exemplos_temas": ["Why mega brands failed", "Gold & Bitcoin surge", "Billionaire habits"],
        },
    ],
    "AT": [
        {
            "nicho": "Verborgene Geschichte, Alpen-Mysterien & Geheime Macht",
            "subnichos": "Ungelöste Rätsel, Habsburg-Geheimnisse, Kalter Krieg in Europa, Geopolitik",
            "segmento": "investigativo_misterio",
            "potencial_cpm": "Sehr Hoch ($10-$20 RPM DACH)",
            "motivo_viral": "Extrem hohe Watchtime in Österreich und DACH bei historischen und geopolitischen Geheimnissen",
            "exemplos_temas": ["Geheimnisse der Alpen", "Verschwundene Schätze Österreichs", "Kalter Krieg Wien Spionage"],
        },
        {
            "nicho": "Geopolitik, Wirtschaftskrisen & Verborgene Systeme",
            "subnichos": "Energie, Banken, globale Machtverschiebungen, Europa-Analyse",
            "segmento": "documental_viral",
            "potencial_cpm": "Sehr Hoch ($12-$24 RPM DACH)",
            "motivo_viral": "Starke Diskussionen auf YouTube, X und Google Trends AT",
            "exemplos_temas": ["Europas Energiekrise Fakten", "Geheime Finanzmächte", "Österreich Wirtschaft 2026"],
        },
    ],
    "DE": [
        {
            "nicho": "KI-Revolution, Tech-Imperien & Verborgene Wirtschaft",
            "subnichos": "Künstliche Intelligenz, Big Tech, Industrie 4.0, Wirtschaftskriege",
            "segmento": "documental_viral",
            "potencial_cpm": "Extrem Hoch ($14-$28 RPM DACH)",
            "motivo_viral": "Höchste Nachfrage auf YouTube Deutschland bei tiefgehenden Tech- und Wirtschafts-Dokus",
            "exemplos_temas": ["KI Krieg Europa USA", "Geheime Tech Imperien", "Zukunft der Industrie Deutschland"],
        },
        {
            "nicho": "Wissenschaft, Raumfahrt & Ungelöste Phänomene",
            "subnichos": "Quantenphysik, Weltall, Tiefsee, historische Rätsel",
            "segmento": "humor_curiosidades",
            "potencial_cpm": "Hoch ($9-$18 RPM DACH)",
            "motivo_viral": "Hohe Retention bei Wissens-Shorts und langen Dokumentationen in Deutschland",
            "exemplos_temas": ["Rätsel des Universums", "Tiefsee Entdeckungen", "Schwarze Löcher einfach erklärt"],
        },
    ],
    "AO": [
        {
            "nicho": "Empreendedorismo, Tecnologia & Inovação em Angola",
            "subnichos": "Negócios digitais em Luanda, fintechs africanas, carreiras",
            "segmento": "documental_viral",
            "potencial_cpm": "Alto (Público Lusófono em crescimento)",
            "motivo_viral": "Forte procura local no Google Trends e YouTube Angola/PALOP",
            "exemplos_temas": ["Economia digital Angola", "Startups africanas", "Girabola e futebol angolano"],
        },
        {
            "nicho": "Contos Infantis Africanos, Fábulas & Músicas de Criança",
            "subnichos": "Histórias contínuas educativas em português angolano com canções",
            "segmento": "infantil_historias",
            "potencial_cpm": "Recorrente (Família & Educação)",
            "motivo_viral": "Baixa concorrência em pt-AO e altíssima fidelidade em séries infantis",
            "exemplos_temas": ["O Segredo do Imbondeiro Mágico", "Kamba e a Estrela", "Canções da Savana"],
        },
        {
            "nicho": "História de África, Cultura Lusófona & Curiosidades do Mundo",
            "subnichos": "Reinos antigos, Reino do Kongo, Rainha Njinga, descobertas",
            "segmento": "serie_continua",
            "potencial_cpm": "Alto (Diáspora + PALOP + Brasil)",
            "motivo_viral": "Tema apaixonante com alcance simultâneo em Angola, Portugal e Brasil",
            "exemplos_temas": ["Rainha Njinga Mbandi", "Reino do Kongo", "Maravilha da Serra da Leba"],
        },
    ],
    "PT": [
        {
            "nicho": "História de Portugal, Descobrimentos & Mistérios Europeus",
            "subnichos": "Segredos de Lisboa, castelos, curiosidades atlânticas",
            "segmento": "investigativo_misterio",
            "potencial_cpm": "Muito Alto (Europa)",
            "motivo_viral": "Audiência qualificada em Portugal e comunidade lusófona",
            "exemplos_temas": ["Liga Portugal hoje", "Castelos secretos de Portugal", "Mistério das caravelas"],
        },
        {
            "nicho": "Histórias para Adormecer & Canções Infantis em Português",
            "subnichos": "Séries episódicas educativas com personagens e rimas",
            "segmento": "infantil_historias",
            "potencial_cpm": "Recorrente",
            "motivo_viral": "Playlists contínuas geram horas seguidas de visualização",
            "exemplos_temas": ["O Farol Encantado", "Aventuras no Oceano Azul", "Cantigas do Bosque"],
        },
    ],
    "FR": [
        {
            "nicho": "Histoires Étranges, Science & Culture Pop Francophone",
            "subnichos": "Énigmes historiques, IA en Europe, sport & cinéma français",
            "segmento": "documental_viral",
            "potencial_cpm": "Muito Alto (France/Canada/Afrique)",
            "motivo_viral": "Tendances rapides sur X France, Reddit r/france et Google Actualités",
            "exemplos_temas": ["Mystères du Louvre", "Intelligence artificielle France", "Ligue 1 aujourd'hui"],
        },
        {
            "nicho": "Contes pour Enfants, Histoires Continues & Comptines",
            "subnichos": "Aventures en épisodes pour enfants, chansons douces",
            "segmento": "infantil_historias",
            "potencial_cpm": "Alto (Famille Francophone)",
            "motivo_viral": "Très forte rétention sur YouTube Kids et playlists du soir",
            "exemplos_temas": ["Le Petit Nuage Voyageur", "La Forêt Chantante", "Les Amis de la Lune"],
        },
    ],
    "ES": [
        {
            "nicho": "Curiosidades Virales, Fútbol & Tecnología en Español",
            "subnichos": "LaLiga, misterios del mundo hispano, IA y humor",
            "segmento": "humor_curiosidades",
            "potencial_cpm": "Alto (Espanha + LatAm + EUA Hispano)",
            "motivo_viral": "Escala gigantesca entre Espanha, México, Colômbia e Argentina",
            "exemplos_temas": ["LaLiga hoy", "Misterios de América Latina", "Nueva tecnología viral"],
        },
        {
            "nicho": "Cuentos Infantiles en Serie y Canciones Educativas",
            "subnichos": "Fábulas episódicas con música para niños en español",
            "segmento": "infantil_historias",
            "potencial_cpm": "Recorrente",
            "motivo_viral": "Uno de los nichos con mayor crecimiento orgánico en español",
            "exemplos_temas": ["El Bosque Musical", "Las Aventuras de Sol y Luna", "Canción de los Planetas"],
        },
    ],
}
_CATALOGO_NICHOS_PAIS["MX"] = _CATALOGO_NICHOS_PAIS["ES"]
_CATALOGO_NICHOS_PAIS["GB"] = _CATALOGO_NICHOS_PAIS["US"]
_CATALOGO_NICHOS_PAIS["GLOBAL"] = _CATALOGO_NICHOS_PAIS["US"]


def sugerir_nichos_por_pais(pais: str = "BR", segmento: str = "", idioma: str = "") -> list[dict]:
    """Sugere os nichos mais promissores e pesquisáveis para o país e segmento escolhidos."""
    pcfg = obter_pais_config(pais)
    cod_p = pcfg["codigo"]
    base = list(_CATALOGO_NICHOS_PAIS.get(cod_p) or _CATALOGO_NICHOS_PAIS["BR"])
    seg = str(segmento or "").strip()

    saida: list[dict] = []
    for it in base:
        c = dict(it)
        c["pais"] = cod_p
        c["pais_nome"] = pcfg["nome"]
        c["idioma_sugerido"] = idioma or pcfg["idioma_padrao"]
        c["temas_foco"] = list(c.get("temas_foco") or c.get("exemplos_temas") or [])
        c["serie_continua"] = bool(c.get("serie_continua") or c.get("segmento") in ("infantil_historias", "serie_continua"))
        saida.append(c)

    if seg == "infantil_historias":
        infantis = [it for it in saida if it.get("segmento") == "infantil_historias"]
        outros = [it for it in saida if it.get("segmento") != "infantil_historias"]
        # Acrescenta sugestão extra de série musical infantil para o país
        extra_ex = ["Episódio 1: O Mapa da Ilha Cantante", "Canção do Arco-Íris", "O Mistério do Jardim"]
        extra_kids = {
            "nicho": (
                "Histórias & Músicas Infantis Contínuas (Ep. 1, 2, 3...)"
                if cod_p in ("BR", "AO", "PT")
                else ("Kids Continuous Story & Song Series" if cod_p in ("US", "GB", "GLOBAL") else "Cuentos y Canciones Infantiles en Serie")
            ),
            "subnichos": "História contínua em episódios + refrão musical cativante + personagens com vozes masc/fem",
            "segmento": "infantil_historias",
            "serie_continua": True,
            "potencial_cpm": "Altíssimo Replay (Playlists Infantis)",
            "motivo_viral": "Cada episódio termina com gancho para o próximo e fixa personagens recorrentes",
            "exemplos_temas": extra_ex,
            "temas_foco": list(extra_ex),
            "pais": cod_p,
            "pais_nome": pcfg["nome"],
            "idioma_sugerido": idioma or pcfg["idioma_padrao"],
        }
        return [extra_kids, *infantis, *outros]

    if seg == "serie_continua":
        series = [it for it in saida if it.get("segmento") in ("serie_continua", "investigativo_misterio")]
        outros = [it for it in saida if it.get("segmento") not in ("serie_continua", "investigativo_misterio")]
        extra_ex = ["Capítulo 1: O Começo de Tudo", "Enigmas Não Resolvidos", "Impérios Secretos"]
        extra_serie = {
            "nicho": f"Crônicas & Mistérios em Série ({pcfg['nome']})",
            "subnichos": "Episódios numerados em sequência contínua sobre grandes sagas e bastidores",
            "segmento": "serie_continua",
            "serie_continua": True,
            "potencial_cpm": "Alto (Maratona no Canal)",
            "motivo_viral": "Aumenta drasticamente inscritos e retorno para o próximo episódio",
            "exemplos_temas": extra_ex,
            "temas_foco": list(extra_ex),
            "pais": cod_p,
            "pais_nome": pcfg["nome"],
            "idioma_sugerido": idioma or pcfg["idioma_padrao"],
        }
        return [extra_serie, *series, *outros]

    return saida


def _arquivo_serie_canal(canal_id: str | None = None) -> Path:
    cid = slug_canal(canal_id or os.environ.get("VIDEO_MAKER_CHANNEL") or CANAL_PADRAO_ID)
    SERIES_DIR.mkdir(parents=True, exist_ok=True)
    return SERIES_DIR / f"{cid}.json"


def _personagens_padrao_serie(segmento: str = "infantil_historias") -> list[dict]:
    if segmento == "infantil_historias":
        return [
            {"nome": "Leo, o Explorador Curioso", "papel": "masculina_2"},
            {"nome": "Luna, a Guardiã das Estrelas", "papel": "feminina_1"},
            {"nome": "Pipo, o Pequeno Inventor", "papel": "crianca"},
        ]
    return [
        {"nome": "Analista Helena", "papel": "feminina_1"},
        {"nome": "Cronista Marcos", "papel": "masculina_2"},
    ]


def obter_estado_serie_canal(canal_id: str | None = None) -> dict:
    """Carrega o estado persistente da série contínua episódica de um canal."""
    c = obter_canal(canal_id)
    cid = c["id"]
    seg = c.get("segmento") or os.environ.get("VIDEO_MAKER_SEGMENTO") or "documental_viral"
    ativa = bool(c.get("modo_serie_continua", False) or seg in ("infantil_historias", "serie_continua") or os.environ.get("VIDEO_MAKER_SERIE_CONTINUA") == "1")
    titulo_padrao = c.get("titulo_saga") or os.environ.get("VIDEO_MAKER_TITULO_SAGA") or (
        f"As Aventuras Mágicas de {c.get('nicho') or 'Luna e Leo'}" if seg == "infantil_historias"
        else f"Série Contínua: {c.get('nicho') or c.get('nome', cid)}"
    )
    arq = _arquivo_serie_canal(cid)
    dados: dict = {}
    if arq.exists():
        try:
            dados = json.loads(arq.read_text(encoding="utf-8"))
        except Exception:
            dados = {}
    estado = {
        "canal_id": cid,
        "ativa": ativa,
        "segmento": seg,
        "titulo_saga": str(dados.get("titulo_saga") or titulo_padrao).strip(),
        "episodio_atual": max(1, int(dados.get("episodio_atual", 1) or 1)),
        "personagens_fixos": dados.get("personagens_fixos") or _personagens_padrao_serie(seg),
        "resumo_episodio_anterior": str(dados.get("resumo_episodio_anterior") or "").strip(),
        "gancho_deixado": str(dados.get("gancho_deixado") or "").strip(),
        "historico_episodios": list(dados.get("historico_episodios") or []),
    }
    return estado


def _salvar_estado_serie_canal(estado: dict) -> dict:
    arq = _arquivo_serie_canal(estado.get("canal_id"))
    arq.write_text(json.dumps(estado, ensure_ascii=False, indent=2), encoding="utf-8")
    return estado


def registrar_episodio_serie_canal(
    canal_id: str | None,
    tema_episodio: str,
    resumo_atual: str,
    gancho_proximo: str,
) -> dict:
    """Registra o episódio atual no histórico da saga e avança o contador para Ep. N + 1."""
    import datetime as _dt

    estado = obter_estado_serie_canal(canal_id)
    ep_num = int(estado.get("episodio_atual", 1))
    registro = {
        "episodio": ep_num,
        "tema": str(tema_episodio or "").strip(),
        "resumo": str(resumo_atual or "").strip(),
        "gancho_proximo": str(gancho_proximo or "").strip(),
        "criadoEm": _dt.datetime.now().isoformat(timespec="seconds"),
    }
    hist = list(estado.get("historico_episodios") or [])
    hist.append(registro)
    estado["historico_episodios"] = hist[-50:]
    estado["resumo_episodio_anterior"] = registro["resumo"]
    estado["gancho_deixado"] = registro["gancho_proximo"]
    estado["episodio_atual"] = ep_num + 1
    return _salvar_estado_serie_canal(estado)


def resetar_serie_canal(
    canal_id: str | None = None,
    titulo_saga: str = "",
    personagens: list[dict] | None = None,
) -> dict:
    estado = obter_estado_serie_canal(canal_id)
    estado["episodio_atual"] = 1
    if titulo_saga.strip():
        estado["titulo_saga"] = titulo_saga.strip()
    if personagens:
        estado["personagens_fixos"] = list(personagens)
    estado["resumo_episodio_anterior"] = ""
    estado["gancho_deixado"] = ""
    estado["historico_episodios"] = []
    return _salvar_estado_serie_canal(estado)


def gerar_estrutura_episodio_continuo(
    tema: str,
    canal_id: str | None = None,
    idioma: str = "pt-BR",
    avancar_automatico: bool = False,
) -> dict:
    """
    Constrói uma estrutura narrativa episódica contínua (Ep. 1 -> Ep. 2 -> Ep. 3...),
    com diálogo multi-vozes (narrador titular + feminina + masculina + criança),
    estrofe musical quando segmento == 'infantil_historias' e gancho direto para o próximo episódio.
    """
    estado = obter_estado_serie_canal(canal_id)
    ep_num = int(estado["episodio_atual"])
    saga = estado["titulo_saga"]
    seg = estado["segmento"]
    pers = estado["personagens_fixos"]
    p_masc = next((p for p in pers if "masc" in p.get("papel", "")), {"nome": "Leo", "papel": "masculina_2"})
    p_fem = next((p for p in pers if "fem" in p.get("papel", "")), {"nome": "Luna", "papel": "feminina_1"})
    p_crianca = next((p for p in pers if "crianca" in p.get("papel", "")), p_fem)

    if ep_num == 1 or not estado.get("resumo_episodio_anterior"):
        abertura = (
            f"Bem-vindos ao Episódio 1 da nossa nova série, {saga}! "
            f"Hoje começa a jornada de {p_fem['nome']} e {p_masc['nome']} diante do grande mistério de {tema}."
        )
    else:
        res_ant = estado["resumo_episodio_anterior"].rstrip(".")
        gancho_ant = estado.get("gancho_deixado", "").rstrip(".")
        abertura = (
            f"No Episódio {ep_num - 1} de {saga}, vimos que {res_ant}. "
            + (f"{gancho_ant}. " if gancho_ant else "")
            + f"Agora, no Episódio {ep_num}, a história continua exatamente de onde paramos com {tema}!"
        )

    cenas: list[dict] = [
        {"role": "narrador", "badge": f"📖 EPISÓDIO {ep_num} — ABERTURA", "texto": abertura},
        {
            "role": p_fem["papel"],
            "personagem": p_fem["nome"],
            "badge": f"💬 {p_fem['nome'].split(',')[0].upper()}",
            "texto": f"Olha só esse detalhe sobre {tema}! Ninguém imaginava que essa pista fosse nos trazer até aqui!",
        },
        {
            "role": p_masc["papel"],
            "personagem": p_masc["nome"],
            "badge": f"💬 {p_masc['nome'].split(',')[0].upper()}",
            "texto": f"Tem razão, e se observarmos com atenção, cada capítulo de {tema} se encaixa como um mapa secreto!",
        },
    ]

    if seg == "infantil_historias":
        cenas.append({
            "role": p_crianca["papel"],
            "personagem": p_crianca["nome"],
            "badge": "🎵 CANÇÃO DA AVENTURA",
            "texto": (
                f"Vamos cantar juntos para abrir o caminho! Brilha a estrela, gira a roda da alegria, "
                f"com amigos e coragem descobrimos {tema} todo dia!"
            ),
        })

    resumo_atual = f"nossos heróis exploraram o segredo de {tema} e encontraram uma nova pista decisiva"
    gancho_proximo = (
        f"Mas atrás da próxima curva surgiu um novo desafio ligado a {tema} que vai se revelar no Episódio {ep_num + 1}!"
    )
    fechamento = (
        f"{gancho_proximo} Inscreva-se no canal e acompanhe o Episódio {ep_num + 1} da série {saga}!"
    )
    cenas.append({"role": "narrador", "badge": f"👉 CONTINUA NO EP. {ep_num + 1}", "texto": fechamento})

    cod_lang = obter_idioma_config(idioma)["codigo"]
    if cod_lang != "pt-BR":
        for c in cenas:
            c["texto"] = traduzir_texto_livre(c["texto"], cod_lang, "pt")
            c["badge"] = traduzir_texto_livre(c["badge"], cod_lang, "pt")
        resumo_atual = traduzir_texto_livre(resumo_atual, cod_lang, "pt")
        gancho_proximo = traduzir_texto_livre(gancho_proximo, cod_lang, "pt")
        abertura = cenas[0]["texto"]
        fechamento = cenas[-1]["texto"]

    if avancar_automatico:
        registrar_episodio_serie_canal(estado["canal_id"], tema, resumo_atual, gancho_proximo)

    return {
        "canal_id": estado["canal_id"],
        "titulo_saga": saga,
        "episodio": ep_num,
        "proximo_episodio": ep_num + 1,
        "segmento": seg,
        "abertura_conexao": abertura,
        "cenas_dialogadas": cenas,
        "fechamento_gancho": fechamento,
        "resumo_atual": resumo_atual,
        "gancho_proximo": gancho_proximo,
    }


def gerar_historia_propria_episodica(
    tema: str,
    canal_id: str | None = None,
    idioma: str = "pt-BR",
    total_cenas: int = 28,
    avancar_automatico: bool = False,
) -> dict:
    """
    Gera uma história própria completa, episódica e multi-voz (com canções infantis
    quando segmento == 'infantil_historias' e gancho contínuo Ep. N -> Ep. N+1).
    Sustenta tanto Shorts (6-10 cenas) quanto Vídeos Longos de 31 a 46 min (72+ cenas, 5300+ palavras).
    """
    ch = obter_canal(canal_id)
    estado = obter_estado_serie_canal(ch["id"])
    ep_num = int(estado.get("episodio_atual") or 1)
    saga = (estado.get("titulo_saga") or ch.get("titulo_saga") or f"Série {ch.get('nome', 'Especial')}").strip()
    seg = (estado.get("segmento") or ch.get("segmento") or "infantil_historias").strip()
    tema_limpo = str(tema or "A Grande Aventura").strip() or "A Grande Aventura"
    qtd_cenas = max(8, int(total_cenas or 28))

    pers = estado.get("personagens_fixos") or []
    p_fem = next((p for p in pers if "fem" in p.get("papel", "")), {"nome": "Luna", "papel": "feminina_1"})
    p_masc = next((p for p in pers if "masc" in p.get("papel", "")), {"nome": "Leo", "papel": "masculina_2"})
    p_crianca = next((p for p in pers if "crianca" in p.get("papel", "")), {"nome": "Pipo", "papel": "crianca"})

    n_fem = p_fem["nome"].split(",")[0].strip()
    n_masc = p_masc["nome"].split(",")[0].strip()
    n_cri = p_crianca["nome"].split(",")[0].strip()
    eh_infantil = seg == "infantil_historias" or any(k in tema_limpo.lower() for k in ("infantil", "crianca", "criança", "fabula", "fábula", "musica", "música", "cantiga", "conto"))

    tag_por_papel = {
        "narrador": "[VOZ:NARRADOR]",
        "feminina_1": "[VOZ:FEMININA]",
        "masculina_2": "[VOZ:MASCULINA2]",
        "crianca": "[VOZ:CRIANCA]",
    }

    if ep_num <= 1 or not estado.get("resumo_episodio_anterior"):
        texto_recap = (
            f"Bem-vindos ao Episódio 1 de {saga}! Hoje começa uma aventura inesquecível sobre {tema_limpo}, "
            f"onde vamos conhecer a corajosa {n_fem}, o inventivo {n_masc} e o curioso {n_cri} diante de um segredo brilhante que acaba de despertar."
        )
    else:
        res_ant = str(estado["resumo_episodio_anterior"]).strip().rstrip(".")
        gancho_ant = str(estado.get("gancho_deixado") or "").strip().rstrip(".")
        texto_recap = (
            f"No Episódio {ep_num - 1} de {saga}, acompanhamos o momento emocionante em que {res_ant}. "
            + (f"Lembra do enigma final? {gancho_ant}. " if gancho_ant else "")
            + f"Agora, no Episódio {ep_num}, a história continua exatamente daquele instante com a grande missão de {tema_limpo}!"
        )

    cenas_base: list[dict] = [
        {
            "papel_voz": "narrador",
            "personagem": ch.get("apresentador") or "Narrador",
            "badge": f"📖 EP. {ep_num:02d} • ABERTURA",
            "texto": (
                f"{texto_recap} Fique confortável e preste atenção em cada pista, porque cada personagem desta equipe tem um papel essencial "
                f"para desvendar o mistério de {tema_limpo} antes que o pôr do sol transforme todo o horizonte."
            ),
            "busca_visual": f"{tema_limpo} aventura ilustração mágica" if eh_infantil else f"{tema_limpo} documentary archive",
            "musical": False,
        },
        {
            "papel_voz": p_fem["papel"],
            "personagem": n_fem,
            "badge": f"💬 {n_fem.upper()}",
            "texto": (
                f"Olha isso aqui, pessoal! Acabei de encontrar um rastro luminoso ligado a {tema_limpo} bem na entrada da trilha principal! "
                f"Parece que alguém deixou mensagens escondidas entre as folhas, os sons do vento e as cores vibrantes deste lugar, esperando que alguém curioso soubesse decifrar cada detalhe!"
                if eh_infantil else
                f"Os registros iniciais sobre {tema_limpo} revelam movimentos estratégicos que quase ninguém percebeu quando a disputa começou nos bastidores. "
                f"Cada documento, contrato e decisão técnica aponta para uma engrenagem de poder que moldou o cenário global muito antes de virar manchete."
            ),
            "busca_visual": f"{tema_limpo} trilha mágica descoberta" if eh_infantil else f"{tema_limpo} technology analysis",
            "musical": False,
        },
        {
            "papel_voz": p_masc["papel"],
            "personagem": n_masc,
            "badge": f"🧭 {n_masc.upper()}",
            "texto": (
                f"Espere só um segundo, {n_fem}! Se juntarmos essas pistas do meu caderno de campo com tudo o que vimos sobre {tema_limpo}, "
                f"descobrimos um padrão incrível que muda o mapa inteiro. Nada aqui está por acaso: cada obstáculo na verdade ensina uma lição escondida para quem trabalha em equipe!"
                if eh_infantil else
                f"Quando cruzamos essa linha do tempo com os dados de mercado e infraestrutura ligados a {tema_limpo}, surge um padrão claro: "
                f"quem controlava os recursos críticos e as rotas de distribuição ditava as regras do jogo enquanto o público olhava apenas para a superfície."
            ),
            "busca_visual": f"{tema_limpo} mapa bússola exploração" if eh_infantil else f"{tema_limpo} global network data",
            "musical": False,
        },
        {
            "papel_voz": p_crianca["papel"],
            "personagem": n_cri,
            "badge": f"✨ {n_cri.upper()}",
            "texto": (
                f"Uau, vocês estão vendo o brilho mudando de ritmo toda vez que falamos de {tema_limpo}? "
                f"Se a gente responder com alegria, respeito e imaginação, parece até que o cenário inteiro abre uma passagem secreta só para o nosso grupo seguir adiante!"
                if eh_infantil else
                f"E o detalhe mais surpreendente sobre {tema_limpo} está justamente no impacto direto no dia a dia: "
                f"decisões tomadas em salas fechadas acabam redefinindo ferramentas, economias inteiras e o futuro da informação em escala mundial."
            ),
            "busca_visual": f"{tema_limpo} alegria luzes crianças" if eh_infantil else f"{tema_limpo} investigative report",
            "musical": False,
        },
    ]

    if eh_infantil:
        cenas_base.append({
            "papel_voz": "feminina_1",
            "personagem": n_fem,
            "badge": "🎵 CANÇÃO DA JORNADA",
            "texto": (
                f"🎵 Agora todo mundo cantando junto no compasso! Um passo pra frente, um sorriso no ar, com {tema_limpo} vamos aprender e brincar! "
                f"Bate a palma uma vez, gira devagarinho, quem caminha com amigos nunca fica sozinho! Cada nota abre uma estrela no céu, iluminando o caminho feito doce de mel!"
            ),
            "busca_visual": f"{tema_limpo} música infantil estrelas dançando",
            "musical": True,
        })
        cenas_base.append({
            "papel_voz": "crianca",
            "personagem": n_cri,
            "badge": "🎶 REFRÃO MÁGICO",
            "texto": (
                f"🎵 Olha como funciona o refrão da vitória! Se o desafio parecer gigante na estrada, respire fundo e dê a primeira passada! "
                f"Perguntar, observar, dividir e cuidar faz a magia de {tema_limpo} crescer e brilhar em cada coração!"
            ),
            "busca_visual": f"{tema_limpo} arco íris música crianças",
            "musical": True,
        })

    # Blocos narrativos modulares para expandir dinamicamente até qtd_cenas (mantendo riqueza e continuidade)
    passos_desenvolvimento = [
        ("narrador", "Narrador", "🌄 A DESCOBERTA DO CENÁRIO",
         f"À medida que o grupo avança pelo coração de {tema_limpo}, a paisagem se transforma diante de seus olhos em cores vibrantes e movimentos cheios de vida. Árvores cantarolantes, nuvens douradas, engrenagens de luz e pequenos guardiões da natureza mostram que aquele universo guarda memórias antigas e ensinamentos preciosos, esperando pacientemente por visitantes capazes de ouvir antes de agir e compreender o valor único de cada criatura pelo caminho."),
        ("masculina_2", n_masc, f"🗺️ ANÁLISE DE {n_masc.upper()}",
         f"Reparem bem nesse mecanismo antigo bem à nossa frente! Segundo as anotações históricas e mapas ilustrados que reuni sobre {tema_limpo}, esse mesmo desafio já testou dezenas de viajantes apressados que tentaram resolver tudo na força bruta ou na correria sem olhar ao redor. O segredo verdadeiro sempre esteve na calma, no raciocínio criativo e na observação muito atenta dos pequenos sinais escondidos no terreno."),
        ("feminina_1", n_fem, f"💡 INSIGHT DE {n_fem.upper()}",
         f"Já entendi a peça principal que estava faltando no quebra-cabeça! Quando combinamos as três chaves luminosas desta etapa de {tema_limpo} com uma atitude verdadeiramente gentil e acolhedora, as barreiras de pedra simplesmente se abrem como pétalas perfumadas ao amanhecer. Olhem como a luz dourada do vale responde na mesma hora exatamente quando estendemos a mão para ajudar quem precisa no meio da travessia!"),
        ("crianca", n_cri, f"🎈 OLHAR DE {n_cri.upper()}",
         f"E eu também percebi uma coisa super divertida e mágica acontecendo aqui perto! Toda vez que alguém dá um sorriso sincero ou faz uma pergunta bem curiosa sobre {tema_limpo}, nasce uma nova melodia flutuando no ar que mostra direitinho qual caminho é seguro, onde mora a alegria e qual atalho encantado leva direto ao grande tesouro de descobertas guardado neste capítulo!"),
        ("narrador", "Narrador", "⚡ O DESAFIO INESPERADO",
         f"De repente, sem que ninguém esperasse, um vento misterioso e rápido atravessa o vale trazendo um teste decisivo sobre {tema_limpo}. As pontes suspensas começam a piscar em contagem regressiva sob o céu estrelado, e os nossos amigos precisam conversar rápido e decidir com sabedoria quem segura o farol da coragem, quem lê os símbolos ocultos nas pedras e quem dá o sinal rítmico no segundo exato."),
        ("feminina_1", n_fem, f"🌟 CORAGEM DE {n_fem.upper()}",
         f"Respirem fundo e não tenham nenhum medo, pessoal! Mesmo quando a ponte de estrelas balança de um lado para o outro, nós aprendemos juntos lá no começo desta série que a amizade verdadeira sempre encontra uma saída segura e criativa. Eu vou segurar firme a lanterna da serenidade para clarear cada símbolo de {tema_limpo} enquanto vocês alinham cuidadosamente os códigos musicais finais!"),
        ("masculina_2", n_masc, f"🔧 ESTRATÉGIA DE {n_masc.upper()}",
         f"Atenção total para o alinhamento perfeito das engrenagens agora! Primeiro encaixamos o símbolo brilhante da empatia no centro, depois ajustamos a roda da curiosidade científica e, por último, giramos a nota harmônica da perseverança ligada a {tema_limpo}. Vamos contar em voz alta juntos: três, dois, um... clique perfeito! As travas antigas acabaram de girar e liberar toda a entrada da câmara central!"),
        ("narrador", "Narrador", "🎵 MOMENTO MUSICAL INTERATIVO" if eh_infantil else "🔥 A GRANDE REVELAÇÃO",
         (
             f"🎵 Todos celebram cantando em coro a melodia alegre da conquista: bate palmas no ritmo certo, pula bem alto com o coração aberto, com {tema_limpo} tudo ganhou ainda mais brilho e afeto! Cada amigo verdadeiro vale muito mais que ouro, aprender e imaginar juntos é o maior tesouro! E o eco alegre viaja pelo vale inteiro avisando que a grande prova foi vencida com nota dez!"
             if eh_infantil else
             f"Dentro da ampla câmara iluminada por lanternas antigas, o grupo descobre maravilhado que o verdadeiro segredo de {tema_limpo} não era apenas um objeto raro guardado em cofres fechados, mas sim uma transformação profunda de conhecimento capaz de ajudar toda a vila ao redor e preparar terreno fértil para descobertas ainda maiores ao longo dos próximos episódios da nossa saga."
         )),
        ("crianca", n_cri, f"🌟 LIÇÃO DE {n_cri.upper()}",
         f"Isso quer dizer uma coisa incrível para todo mundo que está assistindo agora! Qualquer pessoa, grande ou bem pequena, também consegue vencer desafios parecidos com os de {tema_limpo} lá na escola, em casa ou brincando com a família! Basta fazer boas perguntas com curiosidade, escutar com carinho as ideias diferentes dos amigos e jamais desistir logo na primeira tentativa que parecer difícil!"),
        ("narrador", "Narrador", "📚 O SENTIDO DA HISTÓRIA",
         f"Enquanto a estrela-guia brilhante do Episódio {ep_num} registra mais esta vitória memorável no grande diário ilustrado da equipe, os acontecimentos vividos em {tema_limpo} explicam por que essa narrativa contínua encanta famílias e públicos no mundo inteiro: ela mistura aventura, humor leve, curiosidade genuína, trilha envolvente e valores humanos bonitos que permanecem vivos muito depois que o episódio termina."),
    ]

    idx_passo = 0
    # Reserva 2 slots finais (moral + gancho do próximo episódio)
    while len(cenas_base) < qtd_cenas - 2:
        papel_p, nome_p, badge_p, txt_p = passos_desenvolvimento[idx_passo % len(passos_desenvolvimento)]
        ciclo = idx_passo // len(passos_desenvolvimento) + 1
        variante_txt = txt_p if ciclo == 1 else (
            f"Avançando agora para a etapa {ciclo} da grande jornada de {tema_limpo}, nossos personagens descobrem mais uma camada surpreendente dessa história: "
            + txt_p[0].lower() + txt_p[1:]
        )
        cenas_base.append({
            "papel_voz": papel_p,
            "personagem": nome_p,
            "badge": badge_p,
            "texto": variante_txt,
            "busca_visual": f"{tema_limpo} cena {len(cenas_base) + 1} ilustração",
            "musical": "🎵" in variante_txt,
        })
        idx_passo += 1

    moral_txt = (
        f"Com o mistério deste capítulo resolvido, {n_fem}, {n_masc} e {n_cri} guardam uma certeza valiosa do universo de {tema_limpo}: "
        f"quando a curiosidade anda de mãos dadas com a gentileza e o trabalho em equipe, até o enigma mais difícil vira uma aventura luminosa e inesquecível."
    )
    cenas_base.append({
        "papel_voz": p_fem["papel"],
        "personagem": n_fem,
        "badge": "🌟 A LIÇÃO DO EPISÓDIO",
        "texto": moral_txt,
        "busca_visual": f"{tema_limpo} celebração final feliz",
        "musical": False,
    })

    resumo_atual = f"a equipe desvendou os desafios centrais de {tema_limpo} no capítulo {ep_num} de {saga}"
    gancho_proximo = (
        f"Quando todos achavam que a jornada do Episódio {ep_num} havia terminado, uma nova estrela piscou no mapa secreto apontando uma pista misteriosa ligada a {tema_limpo} para o Episódio {ep_num + 1}!"
    )
    cenas_base.append({
        "papel_voz": "narrador",
        "personagem": ch.get("apresentador") or "Narrador",
        "badge": f"👉 CONTINUA NO EP. {ep_num + 1}",
        "texto": (
            f"Mas espere... olhem aquilo piscando no horizonte! {gancho_proximo} "
            f"Deixe o seu like, inscreva-se no canal {ch.get('handle', '@jhonatan.satiro')} e conte nos comentários o que você acha que vai acontecer logo no início do Episódio {ep_num + 1}!"
        ),
        "busca_visual": f"{tema_limpo} horizonte estrela próximo episódio",
        "musical": False,
    })

    cod_lang = obter_idioma_config(idioma)["codigo"]
    if cod_lang != "pt-BR":
        for c in cenas_base:
            c["texto"] = traduzir_texto_livre(c["texto"], cod_lang, "pt")
            c["badge"] = traduzir_texto_livre(c["badge"], cod_lang, "pt")
        resumo_atual = traduzir_texto_livre(resumo_atual, cod_lang, "pt")
        gancho_proximo = traduzir_texto_livre(gancho_proximo, cod_lang, "pt")

    cenas_finais: list[dict] = []
    for idx_c, c in enumerate(cenas_base[:qtd_cenas]):
        papel = c["papel_voz"]
        tag = tag_por_papel.get(papel, "[VOZ:NARRADOR]")
        txt = str(c["texto"]).strip()
        cenas_finais.append({
            "indice": idx_c,
            "papel_voz": papel,
            "tag_voz": tag,
            "personagem": c["personagem"],
            "badge": c["badge"],
            "texto": txt,
            "texto_com_tag": f"{tag} {txt}",
            "busca_visual": c["busca_visual"],
            "musical": bool(c["musical"]),
        })

    roteiro_txt = "\n\n".join(c["texto_com_tag"] for c in cenas_finais)
    texto_corrido = "\n\n".join(c["texto"] for c in cenas_finais)
    total_palavras = sum(len(c["texto"].split()) for c in cenas_finais)

    if avancar_automatico:
        registrar_episodio_serie_canal(ch["id"], tema_limpo, resumo_atual, gancho_proximo)

    return {
        "canal_id": ch["id"],
        "nome_serie": saga,
        "episodio_numero": ep_num,
        "proximo_episodio": ep_num + 1,
        "titulo_episodio": f"{saga} — Ep. {ep_num}: {tema_limpo}",
        "tema_base": tema_limpo,
        "idioma": cod_lang,
        "segmento": seg,
        "cenas": cenas_finais,
        "roteiro_txt": roteiro_txt,
        "texto_corrido": texto_corrido,
        "total_palavras": total_palavras,
        "resumo_atual": resumo_atual,
        "gancho_proximo": gancho_proximo,
    }


# ==============================================================================
# TRADUTOR GRATUITO MULTI-IDIOMA (SEM CHAVE DE API) + ADAPTAÇÃO LUSÓFONA (PT-AO)
# ==============================================================================
def _carregar_cache_trad() -> dict[str, str]:
    if _TRANSLATE_MEM:
        return _TRANSLATE_MEM
    if _TRANSLATE_CACHE_PATH.exists():
        try:
            dados = json.loads(_TRANSLATE_CACHE_PATH.read_text(encoding="utf-8"))
            if isinstance(dados, dict):
                _TRANSLATE_MEM.update(dados)
        except Exception:
            pass
    return _TRANSLATE_MEM


def _salvar_cache_trad() -> None:
    try:
        CONTENT_DIR.mkdir(parents=True, exist_ok=True)
        # Mantém cache enxuto (últimas 1500 entradas)
        if len(_TRANSLATE_MEM) > 1500:
            chaves = list(_TRANSLATE_MEM.keys())[-1200:]
            trimmed = {k: _TRANSLATE_MEM[k] for k in chaves}
            _TRANSLATE_MEM.clear()
            _TRANSLATE_MEM.update(trimmed)
        _TRANSLATE_CACHE_PATH.write_text(json.dumps(_TRANSLATE_MEM, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def adaptar_texto_pt_ao(texto: str) -> str:
    """Adapta expressões brasileiras para Português de Angola / Lusófono (pt-AO/pt-PT) mantendo fluidez."""
    if not texto:
        return ""
    subs = [
        (r"\bvocê sabia\b", "sabias", re.IGNORECASE),
        (r"\bVocê sabia\b", "Sabias", 0),
        (r"\bcelular\b", "telemóvel", re.IGNORECASE),
        (r"\bcelulares\b", "telemóveis", re.IGNORECASE),
        (r"\bônibus\b", "autocarro", re.IGNORECASE),
        (r"\btrem\b", "comboio", re.IGNORECASE),
        (r"\btime\b", "equipa", re.IGNORECASE),
        (r"\btimes\b", "equipas", re.IGNORECASE),
        (r"\bcontrole\b", "controlo", re.IGNORECASE),
        (r"\bmídia\b", "comunicação social", re.IGNORECASE),
        (r"\busuário\b", "utilizador", re.IGNORECASE),
        (r"\busuários\b", "utilizadores", re.IGNORECASE),
        (r"\bInscreva-se\b", "Subscreva o canal", 0),
        (r"\binscreva-se\b", "subscreva o canal", re.IGNORECASE),
        (r"\bdeixa o like\b", "deixa o gosto", re.IGNORECASE),
        (r"\bDeixe o seu like\b", "Deixe o seu gosto", 0),
        (r"\bsegue o canal\b", "siga o canal", re.IGNORECASE),
        (r"\bFica até o final\b", "Fica até ao final", re.IGNORECASE),
        (r"\bfica até o final\b", "fica até ao final", re.IGNORECASE),
    ]
    out = texto
    for pad, rep, flags in subs:
        out = re.sub(pad, rep, out, flags=flags)
    return out


def _traduzir_texto_livre_base(texto: str, idioma_destino: str, idioma_origem: str = "auto") -> str:
    """Traduz texto gratuitamente via endpoint público GTX, com cache e fallback offline seguro."""
    txt = str(texto or "").strip()
    if not txt:
        return ""
    cfg = obter_idioma_config(idioma_destino)
    cod = cfg["codigo"]
    if cod == "pt-BR" and str(idioma_origem or "").lower().startswith("pt"):
        return txt
    if cod == "pt-AO":
        return adaptar_texto_pt_ao(txt)

    tl = cfg["lang_curto"]  # en, es, fr
    sl = "pt" if str(idioma_origem or "auto").lower().startswith("pt") else str(idioma_origem or "auto")
    if cod == "pt-BR" and sl == "auto":
        if re.search(
            r"\b(?:the|and|for|with|this|that|from|how|why|what|when|your|you|machine|learning|breaking|news|open|source|free|workflow|feature|release|setup|pricing|build|built|code|coding|drag-and-drop|space|shooter)\b",
            txt,
            re.I,
        ):
            sl = "en"
    cache = _carregar_cache_trad()
    ck = hashlib.md5(f"{sl}:{tl}:{txt}".encode("utf-8", errors="ignore")).hexdigest()
    if ck in cache:
        cached_val = str(cache[ck] or "").strip()
        _parece_cache_pt = (
            tl in ("en", "es", "fr", "de")
            and cached_val == txt
            and len(txt.split()) >= 4
            and bool(re.search(r"[ãõçáéíóúâêôà]|(?:\b(?:não|você|para|sobre|como|mais|também|entre|história|verdade|mundo|agora)\b)", txt, re.I))
        )
        if cached_val and not _parece_cache_pt:
            return cached_val

    # Divide textos longos (> 1200 chars) respeitando limites do endpoint público
    partes = []
    if len(txt) <= 1200:
        partes = [txt]
    else:
        buf = ""
        for sent in re.split(r"(?<=[.!?])\s+", txt):
            if len(buf) + len(sent) + 1 <= 1150:
                buf = f"{buf} {sent}".strip() if buf else sent
            else:
                if buf:
                    partes.append(buf)
                buf = sent
        if buf:
            partes.append(buf)

    trad_partes = []
    teve_erro = False
    for p in partes:
        trad_ok = False
        seg_out = p
        for tent in range(3):
            try:
                url = (
                    "https://translate.googleapis.com/translate_a/single?client=gtx"
                    f"&sl={urllib.parse.quote(sl)}&tl={urllib.parse.quote(tl)}&dt=t&q={urllib.parse.quote(p)}"
                )
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=10) as r:
                    raw = json.loads(r.read().decode("utf-8"))
                if isinstance(raw, list) and raw and isinstance(raw[0], list):
                    seg = "".join(str(chunk[0]) for chunk in raw[0] if chunk and chunk[0]).strip()
                    if seg:
                        seg_out = seg
                        trad_ok = True
                        break
            except Exception:
                if tent < 2:
                    import time as _time
                    _time.sleep(0.35 * (tent + 1))
        if not trad_ok:
            # 2ª alternativa (MyMemory)
            try:
                sl_mm = "en" if sl == "auto" else sl
                if sl_mm != tl and len(p) <= 500:
                    url_mm = (
                        f"https://api.mymemory.translated.net/get?q={urllib.parse.quote(p)}"
                        f"&langpair={urllib.parse.quote(sl_mm)}|{urllib.parse.quote(tl)}"
                    )
                    req_mm = urllib.request.Request(url_mm, headers={"User-Agent": "Mozilla/5.0"})
                    with urllib.request.urlopen(req_mm, timeout=10) as r_mm:
                        raw_mm = json.loads(r_mm.read().decode("utf-8"))
                    seg_mm = str((raw_mm.get("responseData") or {}).get("translatedText") or "").strip()
                    if seg_mm and seg_mm.lower() != p.lower():
                        seg_out = seg_mm
                        trad_ok = True
            except Exception:
                pass
        if not trad_ok:
            # 3ª alternativa (Lingva Translate)
            try:
                sl_lv = "auto" if sl == "auto" else sl
                url_lv = f"https://lingva.ml/api/v1/{urllib.parse.quote(sl_lv)}/{urllib.parse.quote(tl)}/{urllib.parse.quote(p)}"
                req_lv = urllib.request.Request(url_lv, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req_lv, timeout=10) as r_lv:
                    raw_lv = json.loads(r_lv.read().decode("utf-8"))
                seg_lv = str(raw_lv.get("translation") or "").strip()
                if seg_lv and seg_lv.lower() != p.lower():
                    seg_out = seg_lv
                    trad_ok = True
            except Exception:
                pass
        if not trad_ok:
            # 4ª alternativa (LibreTranslate público)
            try:
                sl_lt = "auto" if sl == "auto" else sl
                payload_lt = json.dumps({"q": p, "source": sl_lt, "target": tl, "format": "text"}).encode("utf-8")
                req_lt = urllib.request.Request(
                    "https://translate.terraprint.co/translate",
                    data=payload_lt,
                    headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"},
                )
                with urllib.request.urlopen(req_lt, timeout=10) as r_lt:
                    raw_lt = json.loads(r_lt.read().decode("utf-8"))
                seg_lt = str(raw_lt.get("translatedText") or "").strip()
                if seg_lt and seg_lt.lower() != p.lower():
                    seg_out = seg_lt
                    trad_ok = True
            except Exception:
                pass
        if not trad_ok:
            # 5ª rodada: nova tentativa no GTX após breve pausa
            try:
                import time as _time
                _time.sleep(0.8)
                url5 = (
                    "https://translate.googleapis.com/translate_a/single?client=gtx"
                    f"&sl={urllib.parse.quote(sl)}&tl={urllib.parse.quote(tl)}&dt=t&q={urllib.parse.quote(p)}"
                )
                req5 = urllib.request.Request(url5, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req5, timeout=12) as r5:
                    raw5 = json.loads(r5.read().decode("utf-8"))
                if isinstance(raw5, list) and raw5 and isinstance(raw5[0], list):
                    seg5 = "".join(str(chunk[0]) for chunk in raw5[0] if chunk and chunk[0]).strip()
                    if seg5:
                        seg_out = seg5
                        trad_ok = True
            except Exception:
                pass
        if not trad_ok:
            # 6ª rodada: Tradutor Neural 100% Offline via argostranslate (nunca falha por rede/429)
            try:
                import argostranslate.translate as _argos_tr
                src_a = "en" if sl in ("auto", "en") else sl.split("-")[0].lower()
                dst_a = tl.split("-")[0].lower()
                if src_a != dst_a:
                    try:
                        seg_arg = str(_argos_tr.translate(p, src_a, dst_a) or "").strip()
                    except Exception:
                        seg_arg = ""
                    if not seg_arg and src_a != "en" and dst_a != "en":
                        # Pivô offline: src -> en -> dst
                        mid = str(_argos_tr.translate(p, src_a, "en") or "").strip()
                        if mid:
                            seg_arg = str(_argos_tr.translate(mid, "en", dst_a) or "").strip()
                    if seg_arg:
                        seg_out = seg_arg
                        trad_ok = True
            except Exception:
                pass
        if not trad_ok:
            teve_erro = True
        trad_partes.append(seg_out)

    res = " ".join(trad_partes).strip() or txt
    if not teve_erro and res:
        cache[ck] = res
        _salvar_cache_trad()
    return res


def traduzir_texto_livre(texto: str, idioma_destino: str, idioma_origem: str = "auto") -> str:
    """Traduz e GARANTE que CTAs (inscreva-se, comente, like, sininho) não fiquem em português
    num vídeo de outro idioma, mesmo se a tradução online falhar ou vier do cache."""
    out = _traduzir_texto_livre_base(texto, idioma_destino, idioma_origem)
    try:
        cod = obter_idioma_config(idioma_destino)["codigo"]
        if out and not str(cod).lower().startswith("pt"):
            try:
                from idioma_textos import localizar_ctas as _lc
            except ImportError:
                from robots.idioma_textos import localizar_ctas as _lc
            out = _lc(out, cod)
    except Exception:
        pass
    return out


def traduzir_lista_textos(itens: list[str], idioma_destino: str, idioma_origem: str = "pt") -> list[str]:
    return [traduzir_texto_livre(t, idioma_destino, idioma_origem=idioma_origem) for t in (itens or [])]


# ==============================================================================
# FILA DE REVISÃO NÃO-DESTRUTIVA (NUNCA SOBRESCREVE VÍDEOS NÃO PUBLICADOS)
# ==============================================================================
def carregar_fila_revisao() -> dict:
    if FILA_REVISAO_PATH.exists():
        try:
            dados = json.loads(FILA_REVISAO_PATH.read_text(encoding="utf-8"))
            if isinstance(dados, dict) and isinstance(dados.get("itens"), list):
                return dados
        except Exception:
            pass
    return {"tipo": "misto", "tema": "", "itens": []}


def salvar_fila_revisao(dados: dict) -> None:
    CONTENT_DIR.mkdir(parents=True, exist_ok=True)
    FILA_REVISAO_PATH.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")


def _chave_item_fila(it: dict) -> str:
    arq = str(it.get("arquivo") or "").strip()
    if arq:
        try:
            return str(Path(arq).resolve()).lower()
        except Exception:
            return arq.lower()
    return f"{it.get('canal_id', '')}|{it.get('tema', '')}|{it.get('idioma', '')}|{it.get('id', '')}".lower()


def mesclar_fila_revisao(
    novos_itens: list[dict],
    tema: str = "",
    tipo: str = "campanha",
    canal_id: str = "",
    pasta: str = "",
    idioma: str = "",
    manter_pendentes: bool = True,
) -> dict:
    """Adiciona ou atualiza vídeos na fila sem apagar outros vídeos já gerados anteriormente."""
    import datetime as _dt

    cid_padrao = canal_id or os.environ.get("VIDEO_MAKER_CHANNEL") or CANAL_PADRAO_ID
    lang_padrao = idioma or os.environ.get("VIDEO_MAKER_LANG") or obter_canal(cid_padrao).get("idioma", "pt-BR")

    fila_atual = carregar_fila_revisao() if manter_pendentes else {"itens": []}
    existentes = list(fila_atual.get("itens") or [])

    normalizados_novos: list[dict] = []
    chaves_novos: set[str] = set()
    for it in novos_itens or []:
        c = dict(it)
        c.setdefault("canal_id", cid_padrao)
        c.setdefault("idioma", lang_padrao)
        c.setdefault("tema", tema or c.get("tema", ""))
        c.setdefault("geradoEm", _dt.datetime.now().isoformat(timespec="seconds"))
        if not c.get("uid"):
            raw_sig = f"{c.get('arquivo', '')}|{c['canal_id']}|{c['tema']}|{c['idioma']}|{c.get('id', '')}|{c['geradoEm']}"
            c["uid"] = hashlib.md5(raw_sig.encode("utf-8", errors="ignore")).hexdigest()[:12]
        ck = _chave_item_fila(c)
        chaves_novos.add(ck)
        normalizados_novos.append(c)
        # Grava metadados isolados na própria pasta do item para nunca colidir em content/
        pasta_it = Path(c["pasta"]) if c.get("pasta") else (Path(c["arquivo"]).parent if c.get("arquivo") else None)
        if pasta_it and pasta_it.exists():
            try:
                (pasta_it / "item-revisao.json").write_text(json.dumps(c, ensure_ascii=False, indent=2), encoding="utf-8")
            except Exception:
                pass

    preservados: list[dict] = []
    if manter_pendentes:
        for ex in existentes:
            ck_ex = _chave_item_fila(ex)
            if ck_ex in chaves_novos:
                continue
            # Mantém pendentes, erros, ou recém-publicados até o usuário optar por limpar publicados
            arq_ex = str(ex.get("arquivo") or "").strip()
            if arq_ex and ex.get("status") != "publicado" and not Path(arq_ex).exists():
                continue
            ex.setdefault("canal_id", CANAL_PADRAO_ID)
            ex.setdefault("idioma", "pt-BR")
            if not ex.get("uid"):
                ex["uid"] = hashlib.md5(ck_ex.encode("utf-8", errors="ignore")).hexdigest()[:12]
            preservados.append(ex)

    todos = preservados + normalizados_novos
    dados = {
        "tipo": tipo or fila_atual.get("tipo", "misto"),
        "tema": tema or fila_atual.get("tema", ""),
        "canal_id": cid_padrao,
        "idioma": lang_padrao,
        "geradoEm": _dt.datetime.now().isoformat(),
        "pasta": pasta or fila_atual.get("pasta", ""),
        "itens": todos,
    }
    salvar_fila_revisao(dados)
    return dados


def remover_item_fila_revisao(identificador: str) -> dict:
    """Remove um item específico da fila pelo uid, arquivo ou índice textual."""
    dados = carregar_fila_revisao()
    alvo = str(identificador or "").strip()
    novos = []
    for it in dados.get("itens", []):
        if str(it.get("uid", "")) == alvo or str(it.get("arquivo", "")) == alvo or str(it.get("id", "")) == alvo:
            continue
        novos.append(it)
    dados["itens"] = novos
    salvar_fila_revisao(dados)
    return dados


def limpar_publicados_fila_revisao() -> dict:
    """Remove da fila apenas os vídeos já publicados, mantendo todos os pendentes acumulados."""
    dados = carregar_fila_revisao()
    dados["itens"] = [it for it in dados.get("itens", []) if it.get("status") != "publicado"]
    salvar_fila_revisao(dados)
    return dados


def _hex_para_rgb(cor_hex: str, padrao: tuple[int, int, int] = (14, 165, 233)) -> tuple[int, int, int]:
    """Converte cor hexadecimal (#RRGGBB) em tupla RGB segura."""
    s = str(cor_hex or "").strip().lstrip("#")
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    if len(s) == 6:
        try:
            return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
        except Exception:
            pass
    return padrao


def _carregar_fonte_branding(tamanho: int, bold: bool = True):
    """Carrega fonte TrueType disponível no sistema com fallback garantido."""
    from PIL import ImageFont

    candidatas = [
        "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/calibrib.ttf" if bold else "C:/Windows/Fonts/calibri.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for fp in candidatas:
        if os.path.exists(fp):
            try:
                return ImageFont.truetype(fp, size=max(10, int(tamanho)))
            except Exception:
                pass
    return ImageFont.load_default()


def _caminho_rel_raiz(arq: Path) -> str:
    """Retorna caminho relativo à raiz do projeto quando possível."""
    try:
        return str(arq.resolve().relative_to(ROOT_DIR.resolve())).replace("\\", "/")
    except Exception:
        return str(arq)


def gerar_sugestoes_nomes_canal(
    nicho: str,
    segmento: str = "",
    idioma: str = "pt-BR",
    pais: str = "BR",
    quantidade: int = 8,
) -> list[dict]:
    """
    Gera sugestões criativas de Nome + @handle para criação rápida de novos canais
    com base no tema/nicho, segmento, país e idioma selecionados, evitando colisões com canais já existentes.
    """
    icfg = obter_idioma_config(idioma)
    pcfg = obter_pais_config(pais)
    lang_c = icfg["lang_curto"]
    tema_limpo = re.sub(r"\s+", " ", str(nicho or "").strip())

    stops = {
        "de", "do", "da", "dos", "das", "e", "em", "no", "na", "nos", "nas", "para", "por", "com", "sobre",
        "the", "of", "and", "in", "on", "to", "for", "with", "about", "a", "an",
        "el", "la", "los", "las", "y", "en", "con", "le", "les", "et", "du", "des",
    }
    stops_genericos = {
        "historia", "historias", "história", "histórias", "infantil", "infantis", "fabula", "fábula",
        "fabulas", "fábulas", "curiosidade", "curiosidades", "fatos", "fato", "dossie", "dossiê",
        "dossies", "dossiês", "serie", "série", "series", "séries", "continua", "contínua",
        "continuas", "contínuas", "educativa", "educativas", "educativo", "educativos", "viral",
        "virais", "real", "reais", "inteligente", "canal", "videos", "vídeos", "mundo",
        "atualidades", "bastidores", "documentarios", "documentários", "narrativas", "sagas",
        "episodios", "episódios", "inusitados", "misterios", "mistérios", "investigativo",
        "investigativos", "ocultos", "jhonatan", "satiro",
    }
    todos_tokens = [w for w in re.split(r"[^\wÀ-ÿ]+", tema_limpo) if len(w) >= 3 and w.lower() not in stops]
    tokens = [w for w in todos_tokens if w.lower() not in stops_genericos]

    if not tokens:
        raizes_seg = {
            "pt": {
                "infantil_historias": ("Encanto", "Estrelinha"),
                "investigativo_misterio": ("Enigma", "Oculto"),
                "misterios_crimes": ("Enigma", "Oculto"),
                "humor_curiosidades": ("Curioso", "Incrível"),
                "serie_continua": ("Crônicas", "Horizonte"),
                "financas_negocios": ("Capital", "Estratégia"),
                "tecnologia_ia": ("Nexus", "Futuro"),
            },
            "en": {
                "infantil_historias": ("Starlight", "Wonder"),
                "investigativo_misterio": ("Enigma", "Shadow"),
                "misterios_crimes": ("Enigma", "Shadow"),
                "humor_curiosidades": ("Spark", "Weird"),
                "serie_continua": ("Chronicle", "Saga"),
                "financas_negocios": ("Capital", "Peak"),
                "tecnologia_ia": ("Nexus", "Future"),
            },
            "es": {
                "infantil_historias": ("Estrella", "Encanto"),
                "investigativo_misterio": ("Enigma", "Oculto"),
                "misterios_crimes": ("Enigma", "Oculto"),
                "humor_curiosidades": ("Insólito", "Chispa"),
                "serie_continua": ("Crónica", "Leyenda"),
            },
            "fr": {
                "infantil_historias": ("Étoile", "Songe"),
                "investigativo_misterio": ("Énigme", "Ombre"),
                "misterios_crimes": ("Énigme", "Ombre"),
                "humor_curiosidades": ("Insolite", "Éclat"),
                "serie_continua": ("Chronique", "Légende"),
            },
            "de": {
                "infantil_historias": ("Stern", "Traum"),
                "investigativo_misterio": ("Akten", "Rätsel"),
                "misterios_crimes": ("Akten", "Schatten"),
                "humor_curiosidades": ("Fakten", "Wissen"),
                "documental_viral": ("Tiefe", "Fakten"),
                "financas_negocios": ("Fokus", "Kapital"),
                "serie_continua": ("Chronik", "Welt"),
            },
        }
        raiz_1, raiz_2 = raizes_seg.get(lang_c, raizes_seg["pt"]).get(segmento, ("Horizonte", "Descoberta"))
    else:
        raiz_1 = tokens[0].capitalize()
        raiz_2 = tokens[1].capitalize() if len(tokens) > 1 else ""
    nucleo = f"{raiz_1} {raiz_2}".strip() if raiz_2 else raiz_1

    bancos_pt = {
        "infantil_historias": [
            f"Mundo {raiz_1}", f"Clubinho {nucleo}", f"Fábula {raiz_1}",
            f"Aventuras de {nucleo}", f"Contos & Músicas {raiz_1}", f"Vila Mágica {raiz_1}",
            f"Bosque de {raiz_1}", f"Reino {nucleo}",
        ],
        "financas_negocios": [
            f"Radar {nucleo}", f"Capital {raiz_1}", f"Mente {raiz_1}", f"Código {nucleo}",
            f"Estratégia {raiz_1}", f"Império {raiz_1}", f"Pulso {nucleo}", f"Visão {raiz_1}",
        ],
        "tecnologia_ia": [
            f"Nexus {raiz_1}", f"Futuro {nucleo}", f"Código {raiz_1} IA", f"Radar Tech {raiz_1}",
            f"Lab {nucleo}", f"Horizonte {raiz_1}", f"Vector {raiz_1}", f"Pulse {nucleo}",
        ],
        "investigativo_misterio": [
            f"Arquivo {nucleo}", f"Dossiê {raiz_1}", f"Sombra {nucleo}", f"Código Oculto {raiz_1}",
            f"Relato {raiz_1}", f"Bastidores {nucleo}", f"Fato Secreto {raiz_1}", f"Ponto Cego {raiz_1}",
        ],
        "misterios_crimes": [
            f"Arquivo {nucleo}", f"Dossiê {raiz_1}", f"Enigmas de {raiz_1}", f"Sombra {nucleo}",
            f"Código Oculto {raiz_1}", f"Fatos Ocultos {raiz_1}", f"Mistério {nucleo}", f"Relato {raiz_1}",
        ],
        "humor_curiosidades": [
            f"Sabe Tudo {raiz_1}", f"Que Bizarro {raiz_1}", f"Giro {nucleo}", f"Incrível {raiz_1}",
            f"Chama {raiz_1}", f"Radar {nucleo}", f"Zoom {raiz_1}", f"Mente Aberta {raiz_1}",
        ],
        "serie_continua": [
            f"Saga {nucleo}", f"Arquivo Vivo {raiz_1}", f"Capítulos de {raiz_1}", f"Lendas {nucleo}",
            f"Épico {raiz_1}", f"Teatro {nucleo}", f"Jornada {raiz_1}", f"Horizonte {nucleo}",
        ],
        "documental_viral": [
            f"Horizonte {nucleo}", f"Além de {raiz_1}", f"Bastidores {nucleo}", f"Descoberta {raiz_1}",
            f"Pulso {nucleo}", f"Mentes de {raiz_1}", f"Arquivo {raiz_1}", f"Radar {nucleo}",
        ],
        "curiosidades_fatos": [
            f"Curioso {nucleo}", f"Além de {raiz_1}", f"Universo {nucleo}", f"Descoberta {raiz_1}",
            f"Fatos {nucleo}", f"Mentes de {raiz_1}", f"Arquivo {raiz_1}", f"Sabe Tudo {raiz_1}",
        ],
    }
    bancos_en = {
        "infantil_historias": [
            f"{nucleo} StoryLand", f"Magic {raiz_1} Tales", f"Little {nucleo} Club",
            f"Dreamy {raiz_1} Songs", f"{raiz_1} & Friends", f"Golden {raiz_1} Fables",
            f"Happy {nucleo} Haven", f"Lullaby {raiz_1}",
        ],
        "financas_negocios": [
            f"{nucleo} Wealth Lab", f"Peak {raiz_1}", f"Smart {nucleo} Hub", f"Alpha {raiz_1}",
            f"NextGen {nucleo}", f"Capital {raiz_1} Daily", f"Vault {raiz_1}", f"Edge {nucleo}",
        ],
        "investigativo_misterio": [
            f"Redacted {nucleo}", f"{raiz_1} Case Files", f"Shadow {nucleo}", f"Deep {raiz_1} Dossier",
            f"Cold {nucleo} Vault", f"True {raiz_1} Files", f"Hidden {nucleo}", f"Zero Hour {raiz_1}",
        ],
        "humor_curiosidades": [
            f"Wait What {raiz_1}", f"Wild {nucleo} Facts", f"{raiz_1} Unfiltered", f"Odd {nucleo} Lab",
            f"Mind Blown {raiz_1}", f"Daily {nucleo} Pulse", f"{raiz_1} Loop", f"Curious {nucleo}",
        ],
        "serie_continua": [
            f"{nucleo} Chronicles", f"Untold {raiz_1} Saga", f"{raiz_1} Chapters", f"Epic {nucleo}",
            f"Archive {raiz_1}", f"Timeless {nucleo}", f"Realm of {raiz_1}", f"Legend {nucleo}",
        ],
        "documental_viral": [
            f"Inside {nucleo}", f"{nucleo} Uncovered", f"Mind {raiz_1} Lab", f"{raiz_1} Explained",
            f"Deep {nucleo}", f"Chronicle {raiz_1}", f"Beyond {nucleo}", f"Pulse {raiz_1}",
        ],
        "curiosidades_fatos": [
            f"Deep {nucleo}", f"Inside {raiz_1}", f"{nucleo} Uncovered", f"Mind {raiz_1} Lab",
            f"Hidden {nucleo}", f"Chronicle {raiz_1}", f"Beyond {nucleo}", f"{raiz_1} Explained",
        ],
    }
    bancos_es = {
        "infantil_historias": [
            f"Cuentos de {raiz_1}", f"Mundo Mágico {nucleo}", f"Club {raiz_1} Kids",
            f"Fábulas de {nucleo}", f"Canciones {raiz_1}", f"Bosque {nucleo}",
        ],
        "investigativo_misterio": [
            f"Expediente {nucleo}", f"Archivos {raiz_1}", f"Sombra {nucleo}",
            f"Secretos de {raiz_1}", f"Caso {nucleo}", f"Dossier {raiz_1}",
        ],
        "curiosidades_fatos": [
            f"Universo {nucleo}", f"Descubriendo {raiz_1}", f"Mente {nucleo}",
            f"Horizonte {raiz_1}", f"Verdad {nucleo}", f"Saber {raiz_1}",
        ],
    }
    bancos_es["documental_viral"] = bancos_es["curiosidades_fatos"]
    bancos_fr = {
        "infantil_historias": [
            f"Contes de {raiz_1}", f"Monde Magique {nucleo}", f"Petit Club {raiz_1}",
            f"Histoires {nucleo}", f"Chansons de {raiz_1}", f"Jardin {nucleo}",
        ],
        "investigativo_misterio": [
            f"Dossier {nucleo}", f"Archives {raiz_1}", f"Ombre {nucleo}",
            f"Secrets de {raiz_1}", f"Affaire {nucleo}", f"Enquête {raiz_1}",
        ],
        "curiosidades_fatos": [
            f"Univers {nucleo}", f"Découvrir {raiz_1}", f"Savoir {nucleo}",
            f"Légendes {raiz_1}", f"Horizon {nucleo}", f"Esprit {raiz_1}",
        ],
    }
    bancos_fr["documental_viral"] = bancos_fr["curiosidades_fatos"]
    bancos_de = {
        "infantil_historias": [
            f"Märchen {raiz_1}", f"Wunderwelt {nucleo}", f"Kleine Helden {raiz_1}",
            f"Traumwald {nucleo}", f"Geschichten {raiz_1}", f"Sternenwelt {nucleo}",
        ],
        "investigativo_misterio": [
            f"Geheime {nucleo}", f"Verborgene {raiz_1}", f"Akten {nucleo}",
            f"Rätsel {raiz_1}", f"Schatten {nucleo}", f"Dossier {raiz_1}",
        ],
        "curiosidades_fatos": [
            f"Fakten {nucleo}", f"Weltwissen {raiz_1}", f"Horizont {nucleo}",
            f"System {raiz_1}", f"Klartext {nucleo}", f"Fokus {raiz_1}",
        ],
    }
    bancos_de["documental_viral"] = bancos_de["curiosidades_fatos"]
    bancos_de["misterios_crimes"] = bancos_de["investigativo_misterio"]
    bancos_de["financas_negocios"] = bancos_de["curiosidades_fatos"]

    if lang_c == "en":
        tabela = bancos_en
    elif lang_c == "es":
        tabela = bancos_es
    elif lang_c == "fr":
        tabela = bancos_fr
    elif lang_c == "de":
        tabela = bancos_de
    else:
        tabela = bancos_pt

    candidatos = list(tabela.get(segmento) or tabela.get("documental_viral") or tabela.get("curiosidades_fatos") or [])
    if lang_c == "pt":
        candidatos.extend([
            f"{nucleo} Play", f"Canal {nucleo}", f"{raiz_1} Express",
            f"{nucleo} {pcfg['codigo']}", f"Orbe {raiz_1}", f"Guia {nucleo}",
        ])
    elif lang_c == "en":
        candidatos.extend([
            f"{nucleo} Studios", f"{raiz_1} Vault", f"{nucleo} Central",
            f"Daily {raiz_1}", f"True {nucleo}", f"{raiz_1} Nexus",
        ])
    elif lang_c == "de":
        candidatos.extend([
            f"{nucleo} Doku", f"{raiz_1} Akten", f"{nucleo} Studio",
            f"Fakten {raiz_1}", f"Welt {nucleo}", f"{raiz_1} Fokus",
        ])
    else:
        candidatos.extend([
            f"{nucleo} Studio", f"Canal {nucleo}", f"{raiz_1} Central", f"Mundo {nucleo}",
        ])

    try:
        existentes = listar_canais()
    except Exception:
        existentes = []
    ids_existentes = {str(c.get("id") or "").lower() for c in existentes}
    handles_existentes = {str(c.get("handle") or "").lower() for c in existentes}

    estilos = ["Autoridade / Editorial", "Viral / Dinâmico", "Narrativo / Storytelling", "Marca Memorável"]
    livres: list[dict] = []
    em_uso: list[dict] = []
    vistos_handles: set[str] = set()
    for idx, nome_cand in enumerate(candidatos):
        nome_clean = re.sub(r"\s+", " ", nome_cand).strip()[:48]
        slug_base = slug_canal(nome_clean)
        slug_h = slug_base.replace("-", "")
        if len(slug_h) < 4:
            slug_h = f"{slug_h}{pcfg['codigo'].lower()}"
        handle = f"@{slug_h[:28]}"
        if handle in vistos_handles:
            continue
        vistos_handles.add(handle)
        item_sug = {
            "nome": nome_clean,
            "handle": handle,
            "slug": slug_base,
            "estilo": estilos[idx % len(estilos)],
        }
        if slug_base.lower() in ids_existentes or handle.lower() in handles_existentes:
            em_uso.append(item_sug)
        else:
            livres.append(item_sug)

    saida = (livres + em_uso)[: max(1, int(quantidade))]
    return saida


def gerar_descricao_canal(
    nome: str,
    nicho: str,
    segmento: str = "",
    idioma: str = "pt-BR",
    pais: str = "BR",
    slogan: str = "",
) -> dict:
    """
    Gera Slogan, Descrição SEO completa para a página 'Sobre' do YouTube e Palavras-Chave
    do canal de acordo com nome, nicho, segmento, país e idioma.
    """
    icfg = obter_idioma_config(idioma)
    pcfg = obter_pais_config(pais)
    lang_c = icfg["lang_curto"]
    nome_c = (nome or "Novo Canal").strip()
    nicho_c = (nicho or "Curiosidades & Histórias").strip()
    seg_raw = SEGMENTOS_CANAL.get(segmento) if isinstance(SEGMENTOS_CANAL, dict) else dict(SEGMENTOS_CANAL).get(segmento)
    seg_info = seg_raw.get("nome", "Conteúdo Especializado") if isinstance(seg_raw, dict) else str(seg_raw or "Conteúdo Especializado")
    seg_info = re.sub(r"^[^\wÀ-ÿ]+\s*", "", seg_info).strip() or "Conteúdo Especializado"
    pais_nome = re.sub(r"^[^\wÀ-ÿ]+\s*", "", pcfg.get("nome", "Brasil")).strip()

    if lang_c == "en":
        slogan_out = slogan.strip() or f"Stories, facts & insights about {nicho_c} that hook you to the end."
        desc = (
            f"Welcome to {nome_c}! 🎬\n"
            f"{slogan_out}\n\n"
            f"Every week we publish high-retention videos and Shorts exploring {nicho_c} "
            f"({seg_info}), crafted for audiences in {pais_nome} and worldwide.\n\n"
            f"🔔 Subscribe and turn on notifications so you never miss the next episode!\n"
            f"💬 Comment what topic or story you want next."
        )
        kw_base = [nome_c, nicho_c, "shorts", "stories", "facts", "documentary", pais_nome, "viral"]
    elif lang_c == "es":
        slogan_out = slogan.strip() or f"Historias y curiosidades sobre {nicho_c} que atrapan de principio a fin."
        desc = (
            f"¡Bienvenido a {nome_c}! 🎬\n"
            f"{slogan_out}\n\n"
            f"Aquí encontrarás videos completos y Shorts dinámicos sobre {nicho_c}, "
            f"pensados para el público de {pais_nome} y toda la comunidad hispana.\n\n"
            f"🔔 Suscríbete y activa la campanita para no perderte ningún episodio.\n"
            f"💬 Deja en los comentarios el próximo tema que quieres ver."
        )
        kw_base = [nome_c, nicho_c, "shorts", "historias", "curiosidades", "documental", pais_nome]
    elif lang_c == "fr":
        slogan_out = slogan.strip() or f"Histoires et découvertes sur {nicho_c} qui captivent jusqu'à la fin."
        desc = (
            f"Bienvenue sur {nome_c} ! 🎬\n"
            f"{slogan_out}\n\n"
            f"Chaque semaine, des vidéos immersives et des Shorts dynamiques dédiés à {nicho_c}.\n\n"
            f"🔔 Abonnez-vous et activez la cloche pour suivre les prochains épisodes."
        )
        kw_base = [nome_c, nicho_c, "shorts", "histoires", "curiosités", "documentaire", pais_nome]
    elif lang_c == "de":
        pais_de = icfg.get("termos_pais") or "Deutschland"
        slogan_out = slogan.strip() or f"Fesselnde Fakten, verborgene Geschichte & Analysen über {nicho_c}."
        desc = (
            f"Willkommen bei {nome_c}! 🎬\n"
            f"{slogan_out}\n\n"
            f"Jede Woche veröffentlichen wir tiefgehende Dokumentationen und virale Shorts rund um {nicho_c} "
            f"– speziell aufbereitet für das Publikum in {pais_de} und im gesamten DACH-Raum.\n\n"
            f"🔔 Abonniere den Kanal und aktiviere die Glocke, um keine neue Folge zu verpassen!\n"
            f"💬 Schreib in die Kommentare, welches Thema wir als Nächstes untersuchen sollen."
        )
        kw_base = [nome_c, nicho_c, "shorts", "fakten", "doku", "geschichte", "geheimnisse", pais_de, "viral"]
    else:
        if icfg["codigo"] == "pt-AO":
            saudacao = f"Bem-vindo ao canal {nome_c}! 🇦🇴🎬"
            chamada = "Subscreve o canal e ativa o sino para acompanhares todos os novos episódios!"
        else:
            saudacao = f"Bem-vindo ao canal {nome_c}! 🎬"
            chamada = "Inscreva-se e ative o sininho para acompanhar cada novo episódio e Short!"
        slogan_out = slogan.strip() or f"Conteúdo envolvente sobre {nicho_c} com ritmo de cinema e curiosidade."
        desc = (
            f"{saudacao}\n"
            f"{slogan_out}\n\n"
            f"Aqui exploramos {nicho_c} ({seg_info}) com roteiros dinâmicos, narração imersiva e "
            f"produção pensada para o público de {pais_nome}.\n\n"
            f"📌 Vídeos completos + Shorts diários de alto impacto.\n"
            f"🔔 {chamada}\n"
            f"💬 Comente qual tema ou história você quer ver no próximo vídeo."
        )
        kw_base = [nome_c, nicho_c, "curiosidades", "histórias", "shorts", "documentário", pais_nome, "em alta"]

    rotulo_email = {
        "en": "📩 Business & Partnerships",
        "es": "📩 Contacto y Alianzas",
        "fr": "📩 Contact & Partenariats",
        "de": "📩 Kooperationen & Kontakt",
    }.get(lang_c, "📩 Parcerias & Contato")
    if EMAIL_PARCERIA_PADRAO.lower() not in desc.lower():
        desc = f"{desc}\n\n{rotulo_email}: {EMAIL_PARCERIA_PADRAO}"

    vistos: set[str] = set()
    kws_final: list[str] = []
    for k in kw_base + [w.strip() for w in re.split(r"[,;/]+", nicho_c) if len(w.strip()) >= 3]:
        kl = k.lower().strip()
        if kl and kl not in vistos:
            vistos.add(kl)
            kws_final.append(k.strip())

    return {
        "slogan": slogan_out[:120],
        "descricao": desc[:1000],
        "palavras_chave": ", ".join(kws_final[:12]),
    }


def gerar_imagem_perfil_canal(
    nome_canal: str,
    nicho: str = "",
    cor_primaria: str = "#0EA5E9",
    cor_secundaria: str = "#F59E0B",
    caminho_saida: str | Path | None = None,
    avatar_path: str | Path | None = None,
    usar_avatar: bool = False,
) -> str:
    """
    Gera a foto de perfil oficial do canal em PNG 800x800 (spec YouTube Studio)
    com degradê moderno, anel luminoso, avatar opcional ou monograma emblemático.
    """
    from PIL import Image, ImageDraw, ImageOps

    nome_c = (nome_canal or "Novo Canal").strip()
    slug = slug_canal(nome_c)
    destino = Path(caminho_saida) if caminho_saida else (ROOT_DIR / "assets" / "canais" / f"{slug}-perfil.png")
    destino.parent.mkdir(parents=True, exist_ok=True)

    c1 = _hex_para_rgb(cor_primaria, (14, 165, 233))
    c2 = _hex_para_rgb(cor_secundaria, (245, 158, 11))
    W = H = 800

    # Fundo degradê profundo diagonal
    canvas = Image.new("RGBA", (W, H), (10, 15, 30, 255))
    draw = ImageDraw.Draw(canvas)
    for y in range(0, H, 2):
        t = y / H
        r = int(10 + c1[0] * 0.22 * (1.0 - t) + c2[0] * 0.14 * t)
        g = int(14 + c1[1] * 0.22 * (1.0 - t) + c2[1] * 0.14 * t)
        b = int(28 + c1[2] * 0.26 * (1.0 - t) + c2[2] * 0.16 * t)
        draw.line([(0, y), (W, y)], fill=(min(255, r), min(255, g), min(255, b), 255), width=2)

    # Brilho radial sutil central e anéis concêntricos (visíveis após corte circular do YouTube)
    for rad, alpha, col in [(360, 48, c1), (320, 95, c2), (288, 220, c1)]:
        draw.ellipse(
            [W // 2 - rad, H // 2 - rad, W // 2 + rad, H // 2 + rad],
            outline=(col[0], col[1], col[2], alpha),
            width=12 if rad == 288 else 6,
        )

    av_p = Path(avatar_path) if avatar_path else None
    usou_foto = False
    if usar_avatar and av_p and av_p.exists():
        try:
            with Image.open(av_p) as im_av:
                im_fit = ImageOps.fit(im_av.convert("RGBA"), (540, 540), method=Image.Resampling.LANCZOS, centering=(0.5, 0.35))
            mask = Image.new("L", (540, 540), 0)
            ImageDraw.Draw(mask).ellipse([0, 0, 539, 539], fill=255)
            canvas.paste(im_fit, ((W - 540) // 2, (H - 540) // 2), mask)
            usou_foto = True
        except Exception:
            usou_foto = False

    if not usou_foto:
        # Miolo escuro elegante com monograma + barras sonoras / centelha
        draw.ellipse([128, 128, 672, 672], fill=(13, 20, 40, 245), outline=(c2[0], c2[1], c2[2], 255), width=8)
        palavras = [p for p in re.split(r"[\s\-_]+", nome_c) if p]
        iniciais = "".join(p[0].upper() for p in palavras[:2]) or "YT"
        f_mono = _carregar_fonte_branding(240, bold=True)
        bb = draw.textbbox((0, 0), iniciais, font=f_mono)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        tx = (W - tw) // 2 - bb[0]
        ty = (H - th) // 2 - bb[1] - 32
        draw.text((tx + 6, ty + 8), iniciais, font=f_mono, fill=(0, 0, 0, 190))
        draw.text((tx, ty), iniciais, font=f_mono, fill=(248, 250, 252, 255))

        # Espectro visual abaixo do monograma
        barras = [26, 48, 72, 54, 82, 54, 72, 48, 26]
        total_bw = len(barras) * 26 - 10
        bx0 = (W - total_bw) // 2
        by_base = 588
        for i, bh in enumerate(barras):
            col_b = c2 if i % 2 == 0 else c1
            draw.rounded_rectangle(
                [bx0 + i * 26, by_base - bh // 2, bx0 + i * 26 + 16, by_base + bh // 2],
                radius=8,
                fill=(col_b[0], col_b[1], col_b[2], 245),
            )

    # Pílula de nome curto na base do círculo
    f_sub = _carregar_fonte_branding(34, bold=True)
    sub_txt = (nicho or nome_c).strip().upper()[:18]
    sbb = draw.textbbox((0, 0), sub_txt, font=f_sub)
    sw = min(460, (sbb[2] - sbb[0]) + 48)
    sx1, sy1 = (W - sw) // 2, 650
    draw.rounded_rectangle([sx1, sy1, sx1 + sw, sy1 + 54], radius=27, fill=(10, 15, 30, 235), outline=(c2[0], c2[1], c2[2], 255), width=3)
    draw.text(((W - (sbb[2] - sbb[0])) // 2, sy1 + 10), sub_txt, font=f_sub, fill=(c2[0], c2[1], c2[2], 255))

    canvas.convert("RGB").save(destino, "PNG", optimize=True)
    return str(destino)


def gerar_banner_canal(
    nome_canal: str,
    slogan: str = "",
    nicho: str = "",
    canal_id: str = "",
    cor_primaria: str = "#0EA5E9",
    cor_secundaria: str = "#F59E0B",
    caminho_saida: str | Path | None = None,
    perfil_path: str | Path | None = None,
    handle: str = "",
) -> str:
    """
    Gera o Banner oficial do canal no padrão exato do YouTube (2560x1440),
    centralizando avatar/emblema, nome, slogan e CTA dentro da Zona Segura 1546x423
    [x: 507..2053, y: 508..931] para corte perfeito em TV, Desktop e Celular.
    """
    from PIL import Image, ImageDraw, ImageOps

    nome_c = (nome_canal or "Novo Canal").strip()
    slug = slug_canal(canal_id or nome_c)
    destino = Path(caminho_saida) if caminho_saida else (ROOT_DIR / "assets" / "canais" / f"{slug}-banner.jpg")
    destino.parent.mkdir(parents=True, exist_ok=True)

    c1 = _hex_para_rgb(cor_primaria, (14, 165, 233))
    c2 = _hex_para_rgb(cor_secundaria, (245, 158, 11))

    W, H = 2560, 1440
    SAFE_X1, SAFE_Y1 = (W - 1546) // 2, (H - 423) // 2  # 507, 508
    SAFE_X2, SAFE_Y2 = SAFE_X1 + 1546, SAFE_Y1 + 423    # 2053, 931

    canvas = Image.new("RGBA", (W, H), (8, 13, 28, 255))
    draw = ImageDraw.Draw(canvas)

    # Fundo gradiente full TV 2560x1440 com linhas sutis de estúdio
    for y in range(0, H, 4):
        t = y / H
        r = int(8 + c1[0] * 0.16 * (1.0 - t) + c2[0] * 0.12 * t)
        g = int(12 + c1[1] * 0.16 * (1.0 - t) + c2[1] * 0.12 * t)
        b = int(26 + c1[2] * 0.22 * (1.0 - t) + c2[2] * 0.14 * t)
        draw.line([(0, y), (W, y)], fill=(min(255, r), min(255, g), min(255, b), 255), width=4)

    for gx in range(0, W, 160):
        draw.line([(gx, 0), (gx, H)], fill=(c1[0], c1[1], c1[2], 18), width=2)
    for gy in range(0, H, 160):
        draw.line([(0, gy), (W, gy)], fill=(c2[0], c2[1], c2[2], 14), width=2)

    # Painel luminoso sutil exatamente na faixa Desktop + Safe Area
    draw.rectangle([0, SAFE_Y1 - 12, W, SAFE_Y2 + 12], fill=(11, 18, 38, 175))
    draw.line([(0, SAFE_Y1 - 12), (W, SAFE_Y1 - 12)], fill=(c1[0], c1[1], c1[2], 190), width=4)
    draw.line([(0, SAFE_Y2 + 12), (W, SAFE_Y2 + 12)], fill=(c2[0], c2[1], c2[2], 190), width=4)

    # Cartão focal DENTRO da Safe Area (1546x423 -> 507..2053, 508..931)
    pad = 16
    draw.rounded_rectangle(
        [SAFE_X1 + pad, SAFE_Y1 + pad, SAFE_X2 - pad, SAFE_Y2 - pad],
        radius=36,
        fill=(13, 21, 44, 240),
        outline=(c1[0], c1[1], c1[2], 235),
        width=4,
    )

    # Foto de perfil / emblema à esquerda dentro da Safe Area
    emblem_sz = 290
    ex = SAFE_X1 + 64
    ey = SAFE_Y1 + (423 - emblem_sz) // 2
    p_img = Path(perfil_path) if perfil_path else None
    colocou_emblema = False
    if p_img and p_img.exists():
        try:
            with Image.open(p_img) as raw_p:
                fit_p = ImageOps.fit(raw_p.convert("RGBA"), (emblem_sz, emblem_sz), method=Image.Resampling.LANCZOS)
            mask = Image.new("L", (emblem_sz, emblem_sz), 0)
            ImageDraw.Draw(mask).ellipse([0, 0, emblem_sz - 1, emblem_sz - 1], fill=255)
            draw.ellipse([ex - 8, ey - 8, ex + emblem_sz + 8, ey + emblem_sz + 8], outline=(c2[0], c2[1], c2[2], 255), width=6)
            canvas.paste(fit_p, (ex, ey), mask)
            colocou_emblema = True
        except Exception:
            colocou_emblema = False

    if not colocou_emblema:
        draw.ellipse([ex, ey, ex + emblem_sz, ey + emblem_sz], fill=(c1[0], c1[1], c1[2], 45), outline=(c2[0], c2[1], c2[2], 255), width=6)
        iniciais = "".join(w[0].upper() for w in nome_c.split()[:2]) or "YT"
        f_ini = _carregar_fonte_branding(106, bold=True)
        ibb = draw.textbbox((0, 0), iniciais, font=f_ini)
        draw.text((ex + (emblem_sz - (ibb[2] - ibb[0])) // 2, ey + (emblem_sz - (ibb[3] - ibb[1])) // 2 - 14), iniciais, font=f_ini, fill=(248, 250, 252, 255))

    # Textos principais à direita, 100% dentro de [SAFE_X1..SAFE_X2, SAFE_Y1..SAFE_Y2]
    tx = ex + emblem_sz + 56
    max_tw = (SAFE_X2 - 60) - tx

    # Badge do nicho + @handle
    handle_txt = (handle or f"@{slug.replace('-', '')}").strip()
    if not handle_txt.startswith("@"):
        handle_txt = f"@{handle_txt}"
    tag_txt = f"  {handle_txt}   •   {(nicho or 'CANAL OFICIAL').upper()[:58]}  "
    tag_sz = 28
    f_tag = _carregar_fonte_branding(tag_sz, bold=True)
    tbb = draw.textbbox((0, 0), tag_txt, font=f_tag)
    while tag_sz > 18 and (tbb[2] - tbb[0]) + 32 > max_tw:
        tag_sz -= 2
        f_tag = _carregar_fonte_branding(tag_sz, bold=True)
        tbb = draw.textbbox((0, 0), tag_txt, font=f_tag)
    tag_w = min(max_tw, (tbb[2] - tbb[0]) + 32)
    draw.rounded_rectangle([tx, SAFE_Y1 + 52, tx + tag_w, SAFE_Y1 + 102], radius=24, fill=(c1[0], c1[1], c1[2], 50), outline=(c1[0], c1[1], c1[2], 230), width=2)
    draw.text((tx + 16, SAFE_Y1 + 61 + max(0, (28 - tag_sz) // 2)), tag_txt, font=f_tag, fill=(224, 242, 254, 255))

    # Título do Canal (ajusta fonte para caber em 1 linha sem sair da Safe Area)
    titulo_up = nome_c.upper()[:38]
    font_sz = 92
    f_tit = _carregar_fonte_branding(font_sz, bold=True)
    while font_sz > 48:
        f_tit = _carregar_fonte_branding(font_sz, bold=True)
        if draw.textbbox((0, 0), titulo_up, font=f_tit)[2] <= max_tw:
            break
        font_sz -= 6
    draw.text((tx + 3, SAFE_Y1 + 132), titulo_up, font=f_tit, fill=(0, 0, 0, 180))
    draw.text((tx, SAFE_Y1 + 128), titulo_up, font=f_tit, fill=(255, 255, 255, 255))

    # Slogan abaixo do título + barra dourada de acento
    draw.rectangle([tx, SAFE_Y1 + 242, tx + 220, SAFE_Y1 + 250], fill=(c2[0], c2[1], c2[2], 255))
    slogan_c = (slogan or f"Novos vídeos e Shorts sobre {nicho or nome_c}").strip()[:74]
    f_slo = _carregar_fonte_branding(34, bold=False)
    draw.text((tx, SAFE_Y1 + 266), slogan_c, font=f_slo, fill=(226, 232, 240, 255))

    # Pílula de chamada final ainda dentro da Safe Area
    f_cta = _carregar_fonte_branding(26, bold=True)
    cta_txt = "INSCREVA-SE • VÍDEOS NOVOS TODA SEMANA"
    draw.text((tx, SAFE_Y1 + 332), cta_txt, font=f_cta, fill=(c2[0], c2[1], c2[2], 255))

    out_rgb = canvas.convert("RGB")
    if destino.suffix.lower() == ".png":
        out_rgb.save(destino, "PNG", optimize=True)
    else:
        for q in (93, 86, 78):
            out_rgb.save(destino, "JPEG", quality=q, optimize=True)
            if destino.stat().st_size < 5_500_000:
                break
    return str(destino)


def gerar_kit_completo_canal(
    tema_base: str,
    nome_canal: str = "",
    handle: str = "",
    canal_id: str = "",
    segmento: str = "curiosidades_fatos",
    idioma: str = "pt-BR",
    pais: str = "BR",
    usar_avatar: bool = False,
    cor_primaria: str = "#0EA5E9",
    cor_secundaria: str = "#F59E0B",
    avatar_path: str = "",
    voz: str = "",
    horarios: str = "09:00,12:00",
    privacidade: str = "Não listado",
    formato: str = "misto",
    tom_roteiro: str = "",
    modo_serie_continua: bool | None = None,
    temas_foco: list[str] | None = None,
    salvar_no_registro: bool = True,
) -> dict:
    """
    Fábrica Completa de Canal em 1 Clique:
    1) Sugere/define Nome + @handle a partir do tema/nicho e idioma/país;
    2) Gera Slogan, Descrição SEO completa e Palavras-chave;
    3) Gera Foto de Perfil (800x800 PNG) e Banner (2560x1440 com Safe Area);
    4) Salva o canal completo em content/canais.json com tokens isolados por canal.
    """
    icfg = obter_idioma_config(idioma)
    pcfg = obter_pais_config(pais)

    # Impede clonar/sobrescrever o canal principal ao usar a fábrica automática
    cid_limpo = slug_canal(canal_id) if (canal_id or "").strip() else ""
    if cid_limpo == CANAL_PADRAO_ID:
        cid_limpo = ""
    if (nome_canal or "").strip().lower() == "jhonatan satiro":
        nome_canal = ""
    if (handle or "").strip().lower() == "@jhonatan.satiro":
        handle = ""

    tema_limpo = (tema_base or "").strip()
    if tema_limpo.lower() in ("jhonatan satiro", "jhonatan-satiro"):
        tema_limpo = ""

    rec_canal = {}
    _orq = _obter_orquestrador()
    if _orq and hasattr(_orq, "recomendar_configuracao_canal"):
        try:
            rec_canal = _orq.recomendar_configuracao_canal(
                tema_base=tema_limpo,
                pais=pcfg["codigo"],
                idioma=icfg["codigo"],
                segmento=segmento,
                nome_canal=nome_canal,
            ) or {}
        except Exception:
            rec_canal = {}

    if not tema_limpo:
        nicho_pais = sugerir_nichos_por_pais(pcfg["codigo"], segmento=segmento, idioma=icfg["codigo"])
        tema_limpo = (
            str(rec_canal.get("nicho") or "").strip()
            or (str(nicho_pais[0].get("nicho") or "").strip() if nicho_pais else "")
            or "Curiosidades & Histórias"
        )
    nicho_limpo = tema_limpo

    sugestoes = gerar_sugestoes_nomes_canal(
        nicho=nicho_limpo,
        segmento=segmento,
        idioma=icfg["codigo"],
        pais=pcfg["codigo"],
        quantidade=8,
    )
    nome_final = (nome_canal or "").strip() or (rec_canal.get("nome_canal") if not cid_limpo and rec_canal.get("nome_canal") else (sugestoes[0]["nome"] if sugestoes else nicho_limpo.title()))
    cid_final = cid_limpo or slug_canal(nome_final)
    if cid_final == CANAL_PADRAO_ID:
        cid_final = f"{cid_final}-2"
    handle_final = (handle or "").strip() or (sugestoes[0]["handle"] if (sugestoes and not nome_canal) else f"@{cid_final.replace('-', '')}")
    if not handle_final.startswith("@"):
        handle_final = f"@{handle_final}"

    meta_txt = gerar_descricao_canal(
        nome=nome_final,
        nicho=nicho_limpo,
        segmento=segmento,
        idioma=icfg["codigo"],
        pais=pcfg["codigo"],
    )

    perfil_abs = gerar_imagem_perfil_canal(
        nome_canal=nome_final,
        nicho=nicho_limpo,
        cor_primaria=cor_primaria,
        cor_secundaria=cor_secundaria,
        avatar_path=avatar_path or None,
        usar_avatar=bool(usar_avatar),
    )
    banner_abs = gerar_banner_canal(
        nome_canal=nome_final,
        slogan=meta_txt["slogan"],
        nicho=nicho_limpo,
        canal_id=cid_final,
        cor_primaria=cor_primaria,
        cor_secundaria=cor_secundaria,
        perfil_path=perfil_abs,
        handle=handle_final,
    )

    foco_final = list(temas_foco) if temas_foco else [nicho_limpo]
    if not temas_foco:
        for ns in sugerir_nichos_por_pais(pcfg["codigo"], segmento=segmento, idioma=icfg["codigo"])[:2]:
            for ex in ns.get("temas_foco", [])[:2]:
                if ex not in foco_final:
                    foco_final.append(ex)

    voz_final = (voz or "").strip() or (rec_canal.get("voz_principal") if rec_canal else "") or voz_para_idioma(icfg["codigo"], "")
    tom_final = tom_roteiro or (rec_canal.get("tom_roteiro") if rec_canal else "") or ("divertido" if segmento == "infantil_historias" else "viral")
    if not temas_foco and rec_canal.get("temas_foco"):
        for ex_r in rec_canal["temas_foco"]:
            if ex_r not in foco_final:
                foco_final.append(ex_r)
    serie_on = bool(modo_serie_continua) if modo_serie_continua is not None else (
        bool(rec_canal.get("modo_serie_continua")) if rec_canal else (segmento in ("infantil_historias", "serie_continua"))
    )
    perfil_rel = _caminho_rel_raiz(Path(perfil_abs))
    banner_rel = _caminho_rel_raiz(Path(banner_abs))

    if salvar_no_registro:
        canal_obj = adicionar_ou_atualizar_canal(
            nome=nome_final,
            canal_id=cid_final,
            handle=handle_final,
            nicho=nicho_limpo,
            apresentador=nome_final,
            voz=voz_final,
            avatar=avatar_path or "assets/jhonatan-avatar-preparado.png",
            formato=formato,
            horarios=horarios,
            privacidade=privacidade,
            temas_foco=foco_final,
            ativo_auto=True,
            usar_avatar=bool(usar_avatar),
            modo_nicho="nichado",
            idioma=icfg["codigo"],
            pais=pcfg["codigo"],
            segmento=segmento,
            tom_roteiro=tom_final,
            modo_serie_continua=serie_on,
            slogan=meta_txt["slogan"],
            descricao_canal=meta_txt["descricao"],
            palavras_chave_canal=meta_txt["palavras_chave"],
            foto_perfil_path=perfil_rel,
            banner_path=banner_rel,
            cor_primaria=cor_primaria,
            cor_secundaria=cor_secundaria,
        )
    else:
        canal_obj = {
            "id": cid_final,
            "nome": nome_final,
            "handle": handle_final,
            "nicho": nicho_limpo,
            "slogan": meta_txt["slogan"],
            "descricao_canal": meta_txt["descricao"],
            "palavras_chave_canal": meta_txt["palavras_chave"],
            "foto_perfil_path": perfil_rel,
            "banner_path": banner_rel,
        }

    if _orq and hasattr(_orq, "registrar_checkpoint_agente"):
        try:
            _orq.registrar_checkpoint_agente(
                1,
                "Fábrica de Canal Completa",
                f"Canal '{nome_final}' ({handle_final}) | {pcfg['codigo']}/{icfg['codigo']} | Seg={segmento}",
                ok=True,
            )
        except Exception:
            pass

    return {
        "canal": canal_obj,
        "sugestoes_nomes": sugestoes,
        "foto_perfil_path": perfil_abs,
        "banner_path": banner_abs,
        "slogan": meta_txt["slogan"],
        "descricao_canal": meta_txt["descricao"],
        "palavras_chave_canal": meta_txt["palavras_chave"],
        "recomendacao_agentes": rec_canal,
    }


if __name__ == "__main__":
    if sys.platform == "win32":
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description="Gerenciador de canais do CreatorYoutube")
    ap.add_argument("--listar", action="store_true")
    ap.add_argument("--ativo", default="", help="Define o canal ativo pelo id")
    ap.add_argument("--gerar-historia-ep", default="", help="Gera JSON da história própria episódica para o tema informado")
    ap.add_argument("--sugerir-nomes", default="", help="Sugere nomes e @handles para um nicho/tema")
    ap.add_argument("--gerar-kit", default="", help="Cria kit completo do canal (nome, descrição, perfil 800x800, banner 2560x1440) para o tema")
    ap.add_argument("--canal", default="", help="ID do canal para --gerar-historia-ep ou --gerar-kit")
    ap.add_argument("--idioma", default="pt-BR", help="Idioma para geração")
    ap.add_argument("--pais", default="BR", help="País alvo")
    ap.add_argument("--segmento", default="curiosidades_fatos", help="Segmento do canal")
    ap.add_argument("--total-cenas", type=int, default=28, help="Quantidade de cenas para --gerar-historia-ep")
    ap.add_argument("--avancar", action="store_true", help="Avança o contador de episódio ao gerar a história")
    args = ap.parse_args()
    if args.sugerir_nomes:
        print(json.dumps(gerar_sugestoes_nomes_canal(args.sugerir_nomes, segmento=args.segmento, idioma=args.idioma, pais=args.pais), ensure_ascii=False))
        sys.exit(0)
    if args.gerar_kit:
        res_kit = gerar_kit_completo_canal(
            tema_base=args.gerar_kit,
            canal_id=(args.canal or ""),
            segmento=args.segmento,
            idioma=args.idioma,
            pais=args.pais,
        )
        print(json.dumps(res_kit, ensure_ascii=False))
        sys.exit(0)
    if args.gerar_historia_ep:
        res_ep = gerar_historia_propria_episodica(
            args.gerar_historia_ep,
            canal_id=(args.canal or None),
            idioma=(args.idioma or "pt-BR"),
            total_cenas=args.total_cenas,
            avancar_automatico=args.avancar,
        )
        print(json.dumps(res_ep, ensure_ascii=False))
        sys.exit(0)
    if args.ativo:
        c = definir_canal_ativo(args.ativo)
        print(f"Canal ativo: {c['id']} ({c['handle']})")
    if args.listar or not args.ativo:
        reg = carregar_registro()
        for cid, c in reg["canais"].items():
            mark = "*" if cid == reg["canal_ativo"] else " "
            conn = "conectado" if canal_conectado(c) else "sem_oauth"
            print(f"[{mark}] {cid:20s} | {c.get('handle',''):20s} | {c.get('idioma','pt-BR')} | nicho='{c.get('nicho','')}' | {conn}")
