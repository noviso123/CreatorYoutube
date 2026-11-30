"""
Motor de Geração de Micro-Novelas 2D (estilo ReelShort / Drama Shorts Play).
Renderiza episódios verticais 1080x1920 @ 30fps com:
- Múltiplos personagens e vozes neurais (edge-tts com fallback automático)
- Lip-sync real guiado pela amplitude do áudio, piscar de olhos e emoções
- Cenário 2.5D vivo (chuva, partículas douradas, paralaxe e camera shake)
- Card final contínuo ("CONTINUA NO EPISÓDIO X+1..." ou "CONTINUA NA PRÓXIMA TEMPORADA...")
"""

import asyncio
import json
import math
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import tempfile
import time
import unicodedata
import wave
import cv2
import edge_tts
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

_ROOT_DIR = Path(__file__).resolve().parent.parent
if str(_ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(_ROOT_DIR))

try:
    from robots.animador_personagem_2d import SCENE_RIGS, animar_cena_2d_frame
except Exception:
    SCENE_RIGS, animar_cena_2d_frame = {}, None

try:
    from robots.rig_cutout_2d import carregar_rig_camadas, render_cutout_frame
except Exception:
    carregar_rig_camadas, render_cutout_frame = None, None

try:
    from robots.elenco_modular_2d import PERFIS_REUSO_PADRAO, carregar_rig_customizado
except Exception:
    PERFIS_REUSO_PADRAO, carregar_rig_customizado = {}, None

try:
    from robots.camera_vfx_2d import (
        aplicar_camera_cinema,
        aplicar_profundidade_campo,
        aplicar_vfx_cinema,
    )
except Exception:
    aplicar_camera_cinema = lambda im, *a, **k: im
    aplicar_profundidade_campo = lambda im, *a, **k: im
    aplicar_vfx_cinema = lambda im, *a, **k: im
from robots.hw_otimizador import (
    configurar_opencv_maximo,
    criar_pipe_render,
    obter_args_ffmpeg_video,
)
from robots.fabrica_novela_2d import (
    HIGHLIGHT_KEYWORDS,
    VOZES_ELENCO,
    _aplicar_atmosfera,
    _blend_roi,
    _criar_card_tela,
    _criar_overlay_hud,
    _criar_overlay_legenda,
    _estruturar_legenda_karaoke,
    _desenhar_onda_vocal,
    _paginar_legenda,
    _recorte_camera_25d,
    _strip_accents_upper,
    montar_timeline_audio,
    sintetizar_todo_audio,
)
from robots.roteiros_temporadas_1_2 import ASSETS_PRO

W, H = 1080, 1920
FPS = 30

CHARS = {
    # Elenco Principal (7 personagens)
    "gabriel":      {"voice": "pt-BR-AntonioNeural",             "pitch": "+0Hz",  "country": "BR", "suit": (25, 32, 48, 255),   "tie": (185, 28, 38, 255), "skin": (224, 182, 154, 255), "hair": (32, 24, 20, 255),   "eye_color": (40, 70, 105, 255),  "long_hair": False, "glasses": False, "beard": True,  "jewelry": False, "hair_style": "fade"},
    "helena":       {"voice": "pt-BR-FranciscaNeural",           "pitch": "+0Hz",  "country": "BR", "suit": (185, 22, 45, 255),  "tie": None,               "skin": (240, 202, 180, 255), "hair": (58, 28, 18, 255),   "eye_color": (30, 115, 80, 255),  "long_hair": True,  "glasses": False, "beard": False, "jewelry": True,  "hair_style": "long_wavy"},
    "beatriz":      {"voice": "pt-BR-ThalitaMultilingualNeural", "pitch": "+8Hz",  "country": "BR", "suit": (65, 20, 85, 255),   "tie": None,               "skin": (235, 192, 165, 255), "hair": (165, 45, 25, 255),  "eye_color": (145, 85, 35, 255),  "long_hair": True,  "glasses": True,  "beard": False, "jewelry": True,  "hair_style": "redhead"},
    "ricardo":      {"voice": "pt-BR-AntonioNeural",             "pitch": "-12Hz", "country": "BR", "suit": (45, 48, 55, 255),   "tie": (180, 145, 55, 255),"skin": (215, 175, 145, 255), "hair": (95, 95, 105, 255),  "eye_color": (55, 55, 65, 255),   "long_hair": False, "glasses": True,  "beard": False, "jewelry": False},
    "henrique":     {"voice": "pt-BR-AntonioNeural",             "pitch": "-22Hz", "country": "BR", "suit": (210, 212, 220, 255),"tie": (25, 35, 60, 255),  "skin": (222, 185, 158, 255), "hair": (185, 188, 195, 255),"eye_color": (50, 75, 110, 255),  "long_hair": False, "glasses": False, "beard": True,  "jewelry": False},
    "clarice":      {"voice": "pt-BR-FranciscaNeural",           "pitch": "-12Hz", "country": "FR", "suit": (230, 215, 195, 255),"tie": None,               "skin": (235, 196, 174, 255), "hair": (165, 160, 170, 255),"eye_color": (45, 90, 115, 255),  "long_hair": True,  "glasses": False, "beard": False, "jewelry": True},
    "sofia":        {"voice": "pt-BR-ThalitaMultilingualNeural", "pitch": "-6Hz",  "country": "BR", "suit": (18, 95, 72, 255),   "tie": None,               "skin": (238, 198, 175, 255), "hair": (20, 18, 22, 255),   "eye_color": (30, 115, 85, 255),  "long_hair": True,  "glasses": False, "beard": False, "jewelry": True},
    # Elenco Internacional & Expandido (11 arquétipos = 18 personagens distintos)
    "vilao_toquio": {"voice": "pt-PT-DuarteNeural",              "pitch": "-8Hz",  "country": "JP", "suit": (15, 15, 20, 255),   "tie": (180, 20, 30, 255), "skin": (232, 198, 172, 255), "hair": (15, 15, 18, 255),   "eye_color": (25, 22, 25, 255),   "long_hair": False, "glasses": True,  "beard": False, "jewelry": False},
    "executiva_eu": {"voice": "pt-PT-RaquelNeural",              "pitch": "+0Hz",  "country": "PT", "suit": (30, 55, 85, 255),   "tie": None,               "skin": (236, 200, 178, 255), "hair": (110, 75, 45, 255),  "eye_color": (45, 85, 130, 255),  "long_hair": True,  "glasses": False, "beard": False, "jewelry": True},
    "detetive":     {"voice": "pt-BR-AntonioNeural",             "pitch": "-16Hz", "country": "US", "suit": (55, 45, 38, 255),   "tie": (30, 30, 35, 255),  "skin": (210, 170, 140, 255), "hair": (35, 30, 28, 255),   "eye_color": (60, 48, 35, 255),   "long_hair": False, "glasses": False, "beard": True,  "jewelry": False},
    "juiz":         {"voice": "pt-PT-DuarteNeural",              "pitch": "-16Hz", "country": "UK", "suit": (20, 20, 24, 255),   "tie": (220, 220, 225, 255),"skin": (220, 182, 155, 255), "hair": (195, 195, 205, 255),"eye_color": (55, 70, 85, 255),   "long_hair": False, "glasses": True,  "beard": False, "jewelry": False},
    "advogada":     {"voice": "pt-BR-FranciscaNeural",           "pitch": "+8Hz",  "country": "BR", "suit": (85, 25, 45, 255),   "tie": None,               "skin": (226, 184, 156, 255), "hair": (25, 20, 22, 255),   "eye_color": (65, 45, 30, 255),   "long_hair": True,  "glasses": True,  "beard": False, "jewelry": True},
    "herdeiro":     {"voice": "pt-BR-AntonioNeural",             "pitch": "+10Hz", "country": "US", "suit": (65, 80, 110, 255),  "tie": (200, 170, 80, 255), "skin": (234, 196, 170, 255), "hair": (70, 50, 35, 255),   "eye_color": (40, 95, 130, 255),  "long_hair": False, "glasses": False, "beard": False, "jewelry": False},
    "jornalista":   {"voice": "pt-BR-ThalitaMultilingualNeural", "pitch": "+14Hz", "country": "BR", "suit": (180, 120, 30, 255), "tie": None,               "skin": (228, 188, 160, 255), "hair": (90, 45, 25, 255),   "eye_color": (55, 85, 45, 255),   "long_hair": True,  "glasses": True,  "beard": False, "jewelry": False},
    "medica":       {"voice": "pt-PT-RaquelNeural",              "pitch": "-8Hz",  "country": "UK", "suit": (235, 240, 245, 255),"tie": None,               "skin": (232, 192, 168, 255), "hair": (45, 32, 26, 255),   "eye_color": (45, 80, 100, 255),  "long_hair": True,  "glasses": False, "beard": False, "jewelry": False},
    "magnata":      {"voice": "pt-PT-DuarteNeural",              "pitch": "+6Hz",  "country": "JP", "suit": (70, 25, 25, 255),   "tie": (215, 175, 55, 255), "skin": (224, 186, 158, 255), "hair": (140, 140, 150, 255),"eye_color": (40, 40, 50, 255),   "long_hair": False, "glasses": True,  "beard": True,  "jewelry": False},
    "sheik_dubai":  {"voice": "pt-PT-DuarteNeural",              "pitch": "-12Hz", "country": "AE", "suit": (240, 238, 232, 255),"tie": (212, 175, 55, 255), "skin": (205, 162, 130, 255), "hair": (22, 18, 18, 255),   "eye_color": (35, 28, 22, 255),   "long_hair": False, "glasses": False, "beard": True,  "jewelry": True},
    "modelo_paris": {"voice": "pt-PT-RaquelNeural",              "pitch": "+6Hz",  "country": "FR", "suit": (185, 45, 105, 255), "tie": None,               "skin": (240, 204, 182, 255), "hair": (195, 155, 80, 255), "eye_color": (50, 110, 150, 255), "long_hair": True,  "glasses": False, "beard": False, "jewelry": True},
    # Perfis modulares reutilizáveis (novos papéis/séries/animes usando rigs articulados)
    "lucas":        {"voice": "pt-BR-AntonioNeural",             "pitch": "+6Hz",  "country": "BR", "suit": (18, 95, 72, 255),   "tie": None,               "skin": (210, 170, 140, 255), "hair": (45, 32, 25, 255),   "eye_color": (55, 42, 32, 255),   "long_hair": False, "glasses": True,  "beard": True,  "jewelry": False},
    "rafael":       {"voice": "pt-BR-AntonioNeural",             "pitch": "-4Hz",  "country": "BR", "suit": (25, 25, 30, 255),   "tie": None,               "skin": (222, 182, 152, 255), "hair": (18, 18, 22, 255),   "eye_color": (85, 92, 100, 255),  "long_hair": False, "glasses": False, "beard": True,  "jewelry": False},
    "camila":       {"voice": "pt-BR-FranciscaNeural",           "pitch": "+6Hz",  "country": "BR", "suit": (32, 52, 108, 255),  "tie": None,               "skin": (242, 208, 188, 255), "hair": (215, 182, 95, 255), "eye_color": (45, 105, 165, 255), "long_hair": True,  "glasses": False, "beard": False, "jewelry": False},
    "marcos":       {"voice": "pt-PT-DuarteNeural",              "pitch": "-10Hz", "country": "BR", "suit": (128, 28, 38, 255),  "tie": None,               "skin": (224, 184, 156, 255), "hair": (180, 184, 195, 255),"eye_color": (135, 90, 35, 255),  "long_hair": False, "glasses": True,  "beard": True,  "jewelry": False},
    "amanda":       {"voice": "pt-BR-ThalitaMultilingualNeural", "pitch": "+10Hz", "country": "BR", "suit": (95, 35, 128, 255),  "tie": None,               "skin": (240, 205, 185, 255), "hair": (175, 42, 28, 255),  "eye_color": (125, 55, 165, 255), "long_hair": True,  "glasses": False, "beard": False, "jewelry": False},
    # Expansão para mais de 30 Vozes e Personagens Únicos (100% Gratuitos e Ilimitados)
    "rodrigo":      {"voice": "pt-BR-AntonioNeural",             "pitch": "+14Hz", "country": "BR", "suit": (35, 60, 115, 255),  "tie": (205, 140, 40, 255),"skin": (225, 180, 150, 255), "hair": (40, 30, 25, 255),   "eye_color": (50, 80, 120, 255),  "long_hair": False, "glasses": False, "beard": True,  "jewelry": False},
    "larissa":      {"voice": "pt-BR-FranciscaNeural",           "pitch": "+12Hz", "country": "BR", "suit": (160, 30, 70, 255),  "tie": None,               "skin": (238, 195, 170, 255), "hair": (145, 50, 30, 255),  "eye_color": (40, 110, 85, 255),  "long_hair": True,  "glasses": True,  "beard": False, "jewelry": True},
    "bruno":        {"voice": "pt-BR-AntonioNeural",             "pitch": "-8Hz",  "country": "BR", "suit": (50, 50, 55, 255),   "tie": (160, 40, 40, 255), "skin": (218, 172, 142, 255), "hair": (25, 25, 30, 255),   "eye_color": (55, 55, 60, 255),   "long_hair": False, "glasses": False, "beard": True,  "jewelry": False},
    "vanessa":      {"voice": "pt-BR-ThalitaMultilingualNeural", "pitch": "-10Hz", "country": "BR", "suit": (75, 40, 110, 255),  "tie": None,               "skin": (232, 190, 162, 255), "hair": (35, 25, 22, 255),   "eye_color": (70, 50, 35, 255),   "long_hair": True,  "glasses": False, "beard": False, "jewelry": True},
    "tiago":        {"voice": "pt-PT-DuarteNeural",              "pitch": "+4Hz",  "country": "PT", "suit": (28, 48, 85, 255),   "tie": (210, 180, 70, 255),"skin": (226, 185, 155, 255), "hair": (60, 45, 35, 255),   "eye_color": (45, 90, 130, 255),  "long_hair": False, "glasses": True,  "beard": False, "jewelry": False},
    "isabela":      {"voice": "pt-PT-RaquelNeural",              "pitch": "+10Hz", "country": "PT", "suit": (195, 55, 95, 255),  "tie": None,               "skin": (242, 202, 180, 255), "hair": (210, 175, 90, 255), "eye_color": (50, 105, 150, 255), "long_hair": True,  "glasses": False, "beard": False, "jewelry": True},
    "felipe":       {"voice": "pt-BR-AntonioNeural",             "pitch": "-18Hz", "country": "BR", "suit": (60, 25, 30, 255),   "tie": (220, 180, 60, 255),"skin": (215, 168, 138, 255), "hair": (20, 20, 25, 255),   "eye_color": (40, 40, 45, 255),   "long_hair": False, "glasses": False, "beard": True,  "jewelry": False},
    "patricia":     {"voice": "pt-BR-FranciscaNeural",           "pitch": "-4Hz",  "country": "BR", "suit": (40, 85, 75, 255),   "tie": None,               "skin": (236, 198, 172, 255), "hair": (30, 25, 25, 255),   "eye_color": (35, 105, 75, 255),  "long_hair": True,  "glasses": True,  "beard": False, "jewelry": True},
    "eduardo":      {"voice": "pt-PT-DuarteNeural",              "pitch": "-14Hz", "country": "BR", "suit": (30, 30, 35, 255),   "tie": (190, 30, 30, 255), "skin": (220, 178, 148, 255), "hair": (160, 165, 175, 255),"eye_color": (60, 60, 65, 255),   "long_hair": False, "glasses": True,  "beard": True,  "jewelry": False},
    "renata":       {"voice": "pt-BR-ThalitaMultilingualNeural", "pitch": "+4Hz",  "country": "BR", "suit": (140, 35, 60, 255),  "tie": None,               "skin": (238, 200, 176, 255), "hair": (185, 135, 60, 255), "eye_color": (120, 75, 35, 255),  "long_hair": True,  "glasses": False, "beard": False, "jewelry": True},
    # Personagens Infantis (Menino e Menina)
    "leo_crianca":  {"voice": "pt-BR-AntonioNeural",             "pitch": "+32Hz", "rate": "+8%",  "country": "BR", "suit": (35, 75, 145, 255),  "tie": (225, 65, 45, 255), "skin": (246, 212, 190, 255), "hair": (55, 38, 28, 255),   "eye_color": (45, 85, 130, 255),  "long_hair": False, "glasses": False, "beard": False, "jewelry": False, "crianca": True},
    "nina_crianca": {"voice": "pt-BR-FranciscaNeural",           "pitch": "+26Hz", "rate": "+10%", "country": "BR", "suit": (235, 75, 130, 255), "tie": None,               "skin": (248, 215, 195, 255), "hair": (195, 145, 65, 255), "eye_color": (35, 120, 85, 255),  "long_hair": True,  "glasses": False, "beard": False, "jewelry": False, "crianca": True},
}

_ELENCO_CORES_E_ROTULOS = {
    "leo_crianca":  {"label": "LÉO",        "color": (59, 130, 246)},
    "nina_crianca": {"label": "NINA",       "color": (244, 114, 182)},
    "ricardo":      {"label": "RICARDO",    "color": (180, 145, 55)},
    "henrique":     {"label": "HENRIQUE",   "color": (56, 189, 248)},
    "clarice":      {"label": "CLARICE",    "color": (236, 72, 153)},
    "vilao_toquio": {"label": "KENJI",      "color": (239, 68, 68)},
    "executiva_eu": {"label": "VICTORIA",   "color": (99, 102, 241)},
    "detetive":     {"label": "DETETIVE",   "color": (245, 158, 11)},
    "juiz":         {"label": "JUIZ",       "color": (148, 163, 184)},
    "advogada":     {"label": "ADVOGADA",   "color": (225, 29, 72)},
    "herdeiro":     {"label": "LUCAS",      "color": (59, 130, 246)},
    "jornalista":   {"label": "REPÓRTER",   "color": (234, 179, 8)},
    "magnata":      {"label": "MAGNATA",    "color": (217, 119, 6)},
    "sheik_dubai":  {"label": "SHEIK",      "color": (234, 179, 8)},
    "modelo_paris": {"label": "CAMILLE",    "color": (244, 63, 94)},
    "lucas":        {"label": "LUCAS",      "color": (34, 197, 94)},
    "rafael":       {"label": "RAFAEL",     "color": (56, 189, 248)},
    "camila":       {"label": "CAMILA",     "color": (244, 114, 182)},
    "marcos":       {"label": "MARCOS",     "color": (248, 113, 113)},
    "amanda":       {"label": "AMANDA",     "color": (168, 85, 247)},
    "rodrigo":      {"label": "RODRIGO",    "color": (59, 130, 246)},
    "larissa":      {"label": "LARISSA",    "color": (236, 72, 153)},
    "bruno":        {"label": "BRUNO",      "color": (107, 114, 128)},
    "vanessa":      {"label": "VANESSA",    "color": (139, 92, 246)},
    "tiago":        {"label": "TIAGO",      "color": (14, 165, 233)},
    "isabela":      {"label": "ISABELA",    "color": (244, 63, 94)},
    "felipe":       {"label": "FELIPE",     "color": (239, 68, 68)},
    "patricia":     {"label": "PATRICIA",   "color": (16, 185, 129)},
    "eduardo":      {"label": "EDUARDO",    "color": (180, 83, 9)},
    "renata":       {"label": "RENATA",     "color": (217, 70, 239)},
}

_MALE_CHARS = {
    "gabriel", "ricardo", "henrique", "vilao_toquio",
    "detetive", "juiz", "herdeiro", "magnata", "sheik_dubai",
    "lucas", "rafael", "marcos", "rodrigo", "bruno", "tiago", "felipe", "eduardo",
}

_ASSETS_BASE_CACHE = {}

HIGHLIGHT_KEYWORDS.update({
    "MANDAR", "PISAR", "TRAICAO", "COMECO", "COFRE", "ARMADILHA", "DONO",
    "MUDAR", "MENTIRAS", "DESCOBRIU", "GRAVACAO", "DERRUBAR", "HERDEIRA",
    "DIVORCIO", "TESTAMENTO", "SEGREDO", "BILHOES", "CONTRATO", "DEMITIDO",
    "JUSTICA", "ACORDO", "PROVAS", "CHAVE", "FALSIDADE", "PRISAO",
})


def _sync_vozes_elenco():
    """Garante que todos os 18 personagens de CHARS + narrador estejam registrados no motor 2D Pro."""
    for cid, cfg in CHARS.items():
        if cid not in VOZES_ELENCO:
            meta = _ELENCO_CORES_E_ROTULOS.get(cid, {"label": cid.upper()[:10], "color": (245, 185, 66)})
            VOZES_ELENCO[cid] = {
                "voice": cfg["voice"],
                "pitch": cfg.get("pitch", "+0Hz"),
                "label": meta["label"],
                "color": meta["color"],
            }


_sync_vozes_elenco()


ASSETS_LIMPOS = {
    "mansao_limpo": "assets/cenarios_limpos/mansao_limpo.png",
    "elevador_limpo": "assets/cenarios_limpos/elevador_limpo.png",
    "hospital_limpo": "assets/cenarios_limpos/hospital_limpo.png",
    "quarto_limpo": "assets/cenarios_limpos/quarto_limpo.png",
    "carro_limpo": "assets/cenarios_limpos/carro_limpo.png",
}

_CHAR_TO_CUTOUT_RIG = {
    "helena": "helena",
    "sofia": "sofia",
    "medica": "medica",
    "advogada": "helena",
    "jornalista": "helena",
    "beatriz": "beatriz",
    "clarice": "beatriz",
    "executiva_eu": "beatriz",
    "modelo_paris": "beatriz",
    "gabriel": "gabriel",
    "ricardo": "gabriel",
    "henrique": "gabriel",
    "detetive": "gabriel",
    "juiz": "gabriel",
    "herdeiro": "gabriel",
    "magnata": "gabriel",
    "vilao_toquio": "gabriel",
    "sheik_dubai": "gabriel",
}

_ASSETS_LIMPOS_CACHE = {}
_RIGS_CAMADAS_CACHE = {}


def _carregar_assets_pro_base():
    """Carrega e faz cache dos 8 assets 2D cartoon verificados com vinheta de estúdio."""
    if _ASSETS_BASE_CACHE:
        return _ASSETS_BASE_CACHE
    for key, rel in ASSETS_PRO.items():
        p = _ROOT_DIR / rel
        bgr = cv2.imread(str(p), cv2.IMREAD_COLOR)
        if bgr is None:
            raise FileNotFoundError(f"Asset 2D Cartoon nao encontrado: {p}")
        ih, iw = bgr.shape[:2]
        yy, xx = np.ogrid[:ih, :iw]
        dist = np.sqrt(((xx - iw / 2) / (iw / 2)) ** 2 + ((yy - ih / 2) / (ih / 2)) ** 2)
        vig = np.clip(1.03 - 0.14 * (dist ** 2), 0.80, 1.0).astype(np.float32)[:, :, None]
        _ASSETS_BASE_CACHE[key] = (bgr.astype(np.float32) * vig).astype(np.uint8)
    return _ASSETS_BASE_CACHE


def _carregar_limpos_e_rigs():
    """Carrega cenários limpos sem personagens e rigs articulados em camadas PNG."""
    if not _ASSETS_LIMPOS_CACHE:
        for key, rel in ASSETS_LIMPOS.items():
            p = _ROOT_DIR / rel
            if p.is_file():
                bgr = cv2.imread(str(p), cv2.IMREAD_COLOR)
                if bgr is not None:
                    ih, iw = bgr.shape[:2]
                    yy, xx = np.ogrid[:ih, :iw]
                    dist = np.sqrt(((xx - iw / 2) / (iw / 2)) ** 2 + ((yy - ih / 2) / (ih / 2)) ** 2)
                    vig = np.clip(1.03 - 0.14 * (dist ** 2), 0.80, 1.0).astype(np.float32)[:, :, None]
                    _ASSETS_LIMPOS_CACHE[key] = (bgr.astype(np.float32) * vig).astype(np.uint8)
    for cname in ("helena", "gabriel", "beatriz", "sofia", "medica"):
        if cname not in _RIGS_CAMADAS_CACHE:
            rig = (carregar_rig_customizado(cname) if callable(carregar_rig_customizado) else None) or (carregar_rig_camadas(cname) if callable(carregar_rig_camadas) else None)
            if rig is not None:
                _RIGS_CAMADAS_CACHE[cname] = rig
    for alias_name in PERFIS_REUSO_PADRAO:
        if alias_name not in _RIGS_CAMADAS_CACHE:
            rig_c = carregar_rig_customizado(alias_name)
            if rig_c is not None:
                _RIGS_CAMADAS_CACHE[alias_name] = rig_c
    return _ASSETS_LIMPOS_CACHE, _RIGS_CAMADAS_CACHE


def _validar_mp4(mp4_path, min_dur=6.0):
    """Valida MP4 gerado via ffprobe (1080x1920, audio ativo e duracao valida)."""
    if not os.path.isfile(mp4_path) or os.path.getsize(mp4_path) < 60_000:
        return None
    try:
        probe = subprocess.run(
            ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", str(mp4_path)],
            capture_output=True, text=True, check=True, timeout=15,
        )
        info = json.loads(probe.stdout)
        dur = float(info.get("format", {}).get("duration", 0.0))
        vs = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), None)
        as_ = next((s for s in info.get("streams", []) if s.get("codec_type") == "audio"), None)
        if not vs or not as_ or dur < min_dur:
            return None
        res = f"{vs.get('width')}x{vs.get('height')}"
        if res != f"{W}x{H}":
            return None
        return {
            "file": str(mp4_path),
            "duration_sec": round(dur, 2),
            "resolution": res,
            "audio": True,
            "ok": True,
        }
    except Exception:
        return None


_CAMERA_CLOSE_POS = {
    ("confronto", "helena"): "close_left",
    ("confronto", "gabriel"): "close_right",
    ("confronto", "beatriz"): "close_right",
    ("cama", "gabriel"): "close_left",
    ("cama", "beatriz"): "close_right",
    ("carro", "sofia"): "close_left",
    ("carro", "helena"): "close_right",
    ("hospital", "helena"): "close_left",
    ("hospital", "medica"): "close_right",
    ("elevador", "helena"): "close_center",
    ("porta", "helena"): "close_right",
}


def _scene_to_pro_block(sc, idx, default_cenario="auto", titulo_capa=None, ep_num=1, total_eps=10, temporada_num=1):
    """Converte uma cena de roteiro em bloco animado frame a frame para o motor 2D Cartoon Pro."""
    _sync_vozes_elenco()
    char_id = sc.get("char", "helena")
    if char_id != "narrador" and char_id not in CHARS:
        char_id = "helena"
    is_male = char_id in _MALE_CHARS

    hl_raw = sc.get("highlight") or ""
    for w in str(hl_raw).split():
        clean = _strip_accents_upper(w)
        if len(clean) >= 3:
            HIGHLIGHT_KEYWORDS.add(clean)

    cen_raw = (sc.get("cenario") or default_cenario or "auto").lower()
    emo = (sc.get("emotion") or "determined").lower()
    action = (sc.get("action") or "").lower()

    # Selecao inteligente de cenario 2D cartoon variado e compativel com o genero do falante
    asset = sc.get("asset")
    if not asset or asset not in ASSETS_PRO:
        if cen_raw in ASSETS_PRO:
            asset = cen_raw
        elif cen_raw == "elevador" or action == "elevator":
            asset = "confronto" if is_male and idx == 0 else "elevador"
        elif cen_raw in ("hospital", "cirurgia"):
            asset = "hospital"
        elif cen_raw == "carro":
            asset = "carro"
        elif cen_raw in ("acidente", "estrada", "delegacia", "cadeia"):
            if idx == 0:
                asset = "carro"
            elif is_male:
                asset = "confronto"
            elif idx % 2 == 1:
                asset = "acidente"
            else:
                asset = "hospital"
        elif cen_raw == "quarto":
            if action == "lying_bed":
                asset = "cama"
            elif emo == "in_love":
                asset = "beijo"
            else:
                asset = "cama" if is_male else "porta"
        else:
            # Rotacao dramatica entre cenarios 2D cartoon para dar movimento real a cada cena do episodio
            if is_male:
                ciclo_m = ["confronto", "cama", "confronto", "beijo"]
                asset = ciclo_m[(idx + ep_num) % len(ciclo_m)]
                if idx == 0 or char_id in ("magnata", "henrique", "detetive", "juiz", "ricardo"):
                    asset = "confronto" if (idx % 3 != 1) else "cama"
            else:
                if char_id in ("beatriz", "clarice", "executiva_eu"):
                    asset = "beijo" if emo == "in_love" else ("cama" if (ep_num + idx) % 2 == 1 else "confronto")
                elif char_id in ("sofia", "jornalista"):
                    asset = "carro"
                elif char_id == "medica":
                    asset = "hospital"
                else:
                    ciclo_f = ["elevador", "porta", "carro", "confronto", "hospital", "beijo"]
                    if sc.get("shake") and emo == "shocked" and idx >= 2:
                        asset = "acidente" if idx == 3 else "porta"
                    elif emo == "crying":
                        asset = "carro" if (ep_num + idx) % 2 == 0 else "hospital"
                    elif emo == "in_love":
                        asset = "beijo" if (idx % 2 == 0) else "cama"
                    elif emo in ("smirk", "happy") and idx == 1:
                        asset = "elevador"
                    else:
                        asset = ciclo_f[(idx + ep_num) % len(ciclo_f)]

    # Mapeamento seguro do falante para o rig de boca/cabeca da cena sem trocar genero
    rig_chars = SCENE_RIGS.get(asset, {}).get("chars", {})
    if char_id == "narrador":
        anim_char = "narrador"
    elif char_id in rig_chars and rig_chars[char_id].get("mouth") is not None:
        anim_char = char_id
    elif is_male:
        anim_char = "gabriel" if ("gabriel" in rig_chars and rig_chars["gabriel"].get("mouth") is not None) else "narrador"
    else:
        if char_id in ("beatriz", "clarice", "executiva_eu", "modelo_paris") and "beatriz" in rig_chars and rig_chars["beatriz"].get("mouth"):
            anim_char = "beatriz"
        elif char_id in ("medica", "advogada", "juiz") and "medica" in rig_chars and rig_chars["medica"].get("mouth"):
            anim_char = "medica"
        elif char_id in ("sofia", "jornalista") and "sofia" in rig_chars and rig_chars["sofia"].get("mouth"):
            anim_char = "sofia"
        elif "helena" in rig_chars and rig_chars["helena"].get("mouth"):
            anim_char = "helena"
        elif "beatriz" in rig_chars and rig_chars["beatriz"].get("mouth"):
            anim_char = "beatriz"
        else:
            anim_char = "narrador"

    # Camera 2.5D suportada por fabrica_novela_2d._recorte_camera_25d
    valid_cams = {
        "zoom_in", "zoom_out", "pan_left", "pan_right",
        "close_left", "close_right", "close_center", "close_bottom", "shake",
    }
    raw_cam = sc.get("camera")
    if sc.get("shake"):
        cam = "shake"
    elif raw_cam in valid_cams:
        cam = raw_cam
    elif raw_cam == "close_up":
        cam = _CAMERA_CLOSE_POS.get((asset, anim_char), "zoom_in")
    else:
        presets = [
            "zoom_out" if idx == 0 else "zoom_in",
            _CAMERA_CLOSE_POS.get((asset, anim_char), "close_center"),
            "pan_right" if idx % 2 == 0 else "pan_left",
            "zoom_in",
        ]
        cam = presets[idx % len(presets)]

    # Atmosfera (rain | gold_dust | siren | none)
    if sc.get("weather") in ("rain", "gold_dust", "siren", "none"):
        weather = sc["weather"]
    elif asset == "carro" or cen_raw in ("carro", "estrada", "floresta"):
        weather = "rain"
    elif asset == "acidente" or cen_raw in ("acidente", "delegacia"):
        weather = "siren"
    elif emo in ("happy", "in_love", "smirk") or cen_raw in ("mansao", "cobertura", "balada", "paris"):
        weather = "gold_dust"
    else:
        weather = "none"

    # SFX dramatico
    if sc.get("sfx") in ("boom", "chime", "heartbeat", "thunder", "crash", "none"):
        sfx = sc["sfx"]
    elif sc.get("shake"):
        sfx = "boom"
    elif asset == "acidente":
        sfx = "crash"
    elif asset in ("cama", "porta") or emo == "shocked":
        sfx = "heartbeat"
    elif sc.get("flash"):
        sfx = "chime"
    else:
        sfx = "none"

    _asset_local = {
        "carro": "CARRO • FUGA NA CHUVA",
        "elevador": "ELEVADOR PRIVATIVO",
        "hospital": "HOSPITAL CENTRAL",
        "acidente": "RODOVIA • ACIDENTE",
        "cama": "SUÍTE MASTER",
        "beijo": "SUÍTE MASTER",
    }
    nome_curto = (titulo_capa or "DRAMA SHORTS").upper()[:20]
    act_label = f"T{temporada_num:02d} • EP {ep_num:02d}/{total_eps:02d} • {nome_curto}"

    # Seleção do Modo Camadas Articuladas Reais (Cenário Limpo + Rigs Customizáveis / Reutilizáveis)
    bgs_limpos, rigs_camadas = _carregar_limpos_e_rigs()
    if sc.get("char_perfil"):
        custom_rig = carregar_rig_customizado(char_id, perfil=sc["char_perfil"])
        if custom_rig is not None:
            rigs_camadas[f"custom_{idx}_{char_id}"] = custom_rig
            cutout_char = f"custom_{idx}_{char_id}"
        else:
            cutout_char = char_id if char_id in rigs_camadas else _CHAR_TO_CUTOUT_RIG.get(char_id, "helena")
    elif char_id in rigs_camadas:
        cutout_char = char_id
    else:
        cutout_char = _CHAR_TO_CUTOUT_RIG.get(char_id, "helena")

    partner_id = sc.get("partner")
    if partner_id and partner_id in rigs_camadas:
        cutout_partner = partner_id
    else:
        cutout_partner = _CHAR_TO_CUTOUT_RIG.get(partner_id, "") if partner_id else ""
    if cutout_partner == cutout_char and cutout_partner:
        cutout_partner = "helena" if cutout_char != "helena" else "beatriz"

    bg_limpo_key = ""
    if cen_raw == "elevador" or action == "elevator" or asset == "elevador":
        bg_limpo_key = "elevador_limpo"
    elif cen_raw in ("hospital", "cirurgia") or asset == "hospital":
        bg_limpo_key = "hospital_limpo"
    elif cen_raw in ("carro", "estrada") or asset == "carro":
        bg_limpo_key = "carro_limpo"
    elif cen_raw in ("quarto", "suite", "cama", "porta", "beijo", "confronto") or asset in ("cama", "beijo", "porta", "confronto"):
        bg_limpo_key = "quarto_limpo"
    else:
        bg_limpo_key = "mansao_limpo"

    if asset in ("beijo", "cama"):
        if not partner_id or partner_id == char_id:
            cutout_partner = "beatriz" if cutout_char == "gabriel" else "gabriel"
    elif asset == "carro":
        if not partner_id or partner_id == char_id:
            cutout_partner = "sofia" if cutout_char == "helena" else "helena"

    use_cutout = (
        bool(bg_limpo_key)
        and bg_limpo_key in bgs_limpos
        and char_id != "narrador"
        and cutout_char in rigs_camadas
    )

    local_sc = str(sc.get("local") or "").strip()
    if local_sc:
        local_label = (local_sc if local_sc.upper().startswith("LOCAL") else f"LOCAL • {local_sc.upper()}")[:32]
    else:
        local_base = (
            "ELEVADOR PRIVATIVO" if bg_limpo_key == "elevador_limpo"
            else ("HOSPITAL CENTRAL" if bg_limpo_key == "hospital_limpo" else (_asset_local.get(asset) or LOCAIS_ROTULOS.get(cen_raw, cen_raw.upper())))
        )
        local_label = f"LOCAL • {local_base}"[:32]

    cutout_action = action
    if not cutout_action and emo in ("crying", "shocked", "angry"):
        cutout_action = emo

    # Direção automática de câmera cinematográfica 2D, VFX, gradação e props de mão mesmo em roteiros simples
    cin_shot = sc.get("cinema_shot", "")
    if not cin_shot:
        if sc.get("shake"):
            cin_shot = "handheld_shake"
        elif emo == "shocked" or cutout_action in ("slap", "impact"):
            cin_shot = "crash_zoom"
        elif emo == "angry":
            cin_shot = "dutch_angle"
        elif emo in ("crying", "sad"):
            cin_shot = "closeup"
        elif cutout_action in ("walking", "running"):
            cin_shot = "pan_right" if idx % 2 == 0 else "pan_left"
        else:
            cin_shot = ("dolly_in", "medium", "dolly_out")[idx % 3]

    vfx_auto = list(sc.get("vfx", []) or [])
    if not vfx_auto:
        if cen_raw in ("neve", "inverno", "montanha"):
            vfx_auto = ["snow", "vignette"]
        elif weather == "rain":
            vfx_auto = ["rain", "lightning", "vignette"] if (sfx == "thunder" or emo == "shocked") else ["rain", "vignette"]
        elif cutout_action in ("running", "slap", "impact") or emo == "shocked":
            vfx_auto = ["speed_lines", "vignette"]
        elif cutout_action == "swimming":
            vfx_auto = ["water_splash", "vignette"]
        elif weather == "gold_dust":
            vfx_auto = ["dust_motes", "vignette"]

    c_grade = sc.get("color_grade", "")
    if not c_grade:
        if bg_limpo_key == "hospital_limpo":
            c_grade = "hospital_clinical"
        elif cen_raw in ("neve", "inverno", "montanha"):
            c_grade = "cold_winter"
        elif cutout_action == "gym_workout":
            c_grade = "gym_energetic"
        elif weather == "rain":
            c_grade = "drama_night"

    prop_auto = sc.get("prop", "")
    if not prop_auto:
        txt_l = str(sc.get("text", "")).lower()
        if any(k in txt_l for k in ("contrato", "divórcio", "divorcio", "testamento", "provas", "documento", "papel")):
            prop_auto = "documents"
        elif any(k in txt_l for k in ("ligação", "ligacao", "celular", "mensagem", "gravação", "gravacao", "telefone")):
            prop_auto = "phone"
        elif any(k in txt_l for k in ("vinho", "champanhe", "brinde", "taça", "taca")):
            prop_auto = "wine_glass"
        elif cutout_action == "gym_workout":
            prop_auto = "dumbbell"

    return {
        "act": act_label,
        "local": local_label,
        "asset": asset,
        "cenario": cen_raw,
        "char": char_id,
        "anim_char": anim_char,
        "action": cutout_action,
        "emotion": emo,
        "gaze": tuple(sc.get("gaze", (0.0, 0.0))),
        "prop": prop_auto,
        "cinema_shot": cin_shot,
        "vfx": vfx_auto,
        "color_grade": c_grade,
        "use_cutout": use_cutout,
        "bg_limpo": bg_limpo_key if use_cutout else "",
        "cutout_char": cutout_char if use_cutout else "",
        "cutout_partner": cutout_partner if (use_cutout and cutout_partner in rigs_camadas) else "",
        "text": sc.get("text", ""),
        "camera": cam,
        "weather": weather,
        "rate": sc.get("rate", "+2%"),
        "sfx": sfx,
        "pause": float(sc.get("pause", 0.22)),
    }


async def synth_episode(ep_idx, scenes, work_dir):
    paths = []
    for i, sc in enumerate(scenes):
        mp3_path = os.path.join(work_dir, f"ep{ep_idx}_l{i}.mp3")
        wav_path = os.path.join(work_dir, f"ep{ep_idx}_l{i}.wav")
        c_cfg = CHARS.get(sc["char"], CHARS["gabriel"])
        voice = c_cfg["voice"]
        fallback = "pt-BR-FranciscaNeural" if c_cfg["long_hair"] else "pt-BR-AntonioNeural"
        for attempt in range(4):
            v = voice if attempt == 0 else fallback
            p = c_cfg.get("pitch", "+0Hz") if attempt == 0 else "+0Hz"
            try:
                comm = edge_tts.Communicate(sc["text"], v, rate=sc.get("rate", "+5%"), pitch=p)
                await comm.save(mp3_path)
                break
            except Exception:
                if attempt == 3:
                    raise
                await asyncio.sleep(1.5)
        subprocess.run(
            ["ffmpeg", "-y", "-i", mp3_path, "-ar", "44100", "-ac", "1", wav_path],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True,
        )
        paths.append(wav_path)
    return paths


def read_wav_envelope(wav_path):
    with wave.open(wav_path, "rb") as wf:
        sr = wf.getframerate()
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)
    samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    dur = n_frames / sr
    n_vid_frames = max(1, int(math.ceil(dur * FPS)))
    env = []
    spf = sr / FPS
    for f in range(n_vid_frames):
        s0 = int(f * spf)
        s1 = min(len(samples), int((f + 1) * spf))
        rms = float(np.sqrt(np.mean(samples[s0:s1] ** 2))) if s1 > s0 else 0.0
        env.append(min(1.0, rms * 4.5))
    return samples, sr, dur, env


def build_audio_track(ep_idx, scenes, wav_list, scene_durs, work_dir):
    sr = 44100
    total_dur = sum(scene_durs) + 1.8
    total_samples = int(total_dur * sr)
    mix = np.zeros(total_samples, dtype=np.float32)

    t = np.linspace(0, total_dur, total_samples, endpoint=False)
    # Trilha dramática audível em celulares (médios-graves 110Hz-330Hz + pulso rítmico)
    pad = (
        0.07 * np.sin(2 * np.pi * 110.0 * t)
        + 0.05 * np.sin(2 * np.pi * 164.81 * t)
        + 0.04 * np.sin(2 * np.pi * 220.0 * t)
    )
    pulse = np.where((t % 0.5) < 0.10, np.exp(-((t % 0.5) * 28)) * 0.14 * np.sin(2 * np.pi * 95.0 * t), 0.0)
    mix += pad + pulse

    cursor = 0
    for i, (samples, _, dur) in enumerate(wav_list):
        end = min(total_samples, cursor + len(samples))
        mix[cursor:end] += samples[: end - cursor] * 1.15
        if scenes[i].get("flash") or scenes[i].get("shake"):
            boom_len = min(int(0.6 * sr), total_samples - cursor)
            bt = np.linspace(0, boom_len / sr, boom_len, endpoint=False)
            boom = 0.35 * np.exp(-bt * 7.0) * np.sin(2 * np.pi * (95 - 45 * bt) * bt)
            mix[cursor : cursor + boom_len] += boom

        # SFX específicos por cenário
        sc_cen = scenes[i].get("cenario", "")
        sc_len = max(0, end - cursor)
        if sc_len > 0:
            st = np.linspace(0, sc_len / sr, sc_len, endpoint=False)
            if sc_cen == "hospital":
                beep = np.where((st % 1.0) < 0.08, 0.10 * np.sin(2 * np.pi * 880.0 * st), 0.0)
                mix[cursor:end] += beep
            elif sc_cen == "cirurgia":
                beep = np.where((st % 0.75) < 0.07, 0.12 * np.sin(2 * np.pi * 880.0 * st), 0.0)
                mix[cursor:end] += beep
            elif sc_cen in ("acidente", "delegacia"):
                siren_freq = 650.0 + 130.0 * np.sin(2 * np.pi * 1.6 * st)
                mix[cursor:end] += 0.08 * np.sin(2 * np.pi * siren_freq * st)
            elif sc_cen == "balada":
                beat = np.where((st % 0.45) < 0.11, np.exp(-((st % 0.45) * 24)) * 0.20 * np.sin(2 * np.pi * 75.0 * st), 0.0)
                mix[cursor:end] += beat

        cursor += int(dur * sr)

    c_start = int(sum(scene_durs) * sr)
    c_len = min(int(1.2 * sr), total_samples - c_start)
    if c_len > 0:
        ct = np.linspace(0, c_len / sr, c_len, endpoint=False)
        mix[c_start : c_start + c_len] += 0.4 * np.exp(-ct * 3.5) * np.sin(2 * np.pi * 60 * ct)

    mix = np.clip(mix, -0.95, 0.95)
    out_wav = os.path.join(work_dir, f"final_mix_ep{ep_idx}.wav")
    with wave.open(out_wav, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes((mix * 32767).astype(np.int16).tobytes())
    return out_wav


CENARIOS_DISPONIVEIS = [
    "escritorio", "cobertura", "tribunal", "corredor",
    "paris", "toquio", "nova_york", "londres",
    "aviao", "carro", "acidente", "luta",
    "futebol", "provador", "hospital", "mansao",
    "praia", "neve", "balada", "parque",
    "restaurante", "delegacia",
    "cadeia", "quarto", "bar", "floresta",
    "estrada", "banco_cofre", "montanhas", "iate",
    "cirurgia", "sala_reuniao", "elevador",
]


LOCAIS_ROTULOS = {
    "escritorio": "ESCRITÓRIO",
    "cobertura": "COBERTURA",
    "tribunal": "TRIBUNAL",
    "corredor": "CORREDOR CORPORATIVO",
    "paris": "PARIS • FRANÇA",
    "toquio": "TÓQUIO • JAPÃO",
    "nova_york": "NOVA YORK • EUA",
    "londres": "LONDRES • REINO UNIDO",
    "aviao": "JATO PARTICULAR",
    "carro": "CARRO EM MOVIMENTO",
    "acidente": "ESTRADA • ACIDENTE",
    "luta": "ARENA DE LUTA",
    "futebol": "ESTÁDIO DE FUTEBOL",
    "provador": "PROVADOR DE LUXO",
    "hospital": "HOSPITAL",
    "mansao": "MANSÃO",
    "praia": "PRAIA",
    "neve": "MONTANHAS DE NEVE",
    "balada": "BALADA VIP",
    "parque": "PARQUE",
    "restaurante": "RESTAURANTE",
    "delegacia": "DELEGACIA",
    "cadeia": "PRESÍDIO",
    "quarto": "QUARTO DE LUXO",
    "bar": "BAR NOTURNO",
    "floresta": "MATA FECHADA",
    "estrada": "RODOVIA",
    "banco_cofre": "COFRE CENTRAL",
    "montanhas": "MONTANHAS",
    "iate": "IATE DE LUXO",
    "cirurgia": "CENTRO CIRÚRGICO",
    "sala_reuniao": "SALA DE REUNIÃO",
    "elevador": "ELEVADOR PANORÂMICO",
}


def _aplicar_vinheta_cinema(bg):
    """Aplica vinheta suave nas bordas para profundidade cinematográfica e destaque do elenco."""
    arr = np.asarray(bg, dtype=np.float32)
    h, w, _ = arr.shape
    yy = np.linspace(-1.0, 1.0, h, dtype=np.float32)[:, None]
    xx = np.linspace(-1.0, 1.0, w, dtype=np.float32)[None, :]
    dist = np.sqrt(xx * xx * 0.55 + yy * yy * 0.85)
    mask = np.clip(1.05 - 0.42 * np.clip(dist - 0.35, 0.0, 1.5), 0.48, 1.0)[..., None]
    out = np.clip(arr * mask, 0, 255).astype(np.uint8)
    return Image.fromarray(out, mode="RGB")


def make_bg(cenario="escritorio"):
    # 1. Tentar renderizar ou carregar maquete 3D nativa via Three.js Playwright Headless
    try:
        from robots.render_3d_bridge import renderizar_imagem_3d
        c_low = str(cenario).lower()
        mapa_3d = {
            "sala": "sala", "mansao": "sala", "mansao_luxo": "sala", "cobertura": "sala",
            "escritorio": "escritorio", "diretoria": "escritorio", "holding": "escritorio",
            "predio": "predio", "cidade": "predio", "rua": "predio", "noturno": "predio",
            "hospital": "sala", "quarto": "sala"
        }
        tipo_3d = mapa_3d.get(c_low, "sala")
        cache_3d_p = _ROOT_DIR / "saida" / "cache_3d_cenarios" / f"bg_3d_{tipo_3d}.png"
        if not cache_3d_p.exists():
            renderizar_imagem_3d(tipo=tipo_3d, caminho_saida=cache_3d_p, largura=1080, altura=1920, mood="dusk")
        if cache_3d_p.exists() and cache_3d_p.stat().st_size > 2000:
            pil_3d = Image.open(str(cache_3d_p)).convert("RGB")
            return _aplicar_vinheta_cinema(pil_3d.resize((W + 160, H + 160), Image.Resampling.LANCZOS))
    except Exception:
        pass

    # 2. Integração nativa com o motor vetorial 2D canônico refinado (Paris, Jato, Cobertura, Hospital, Diretoria)
    try:
        from robots.renderizador_2d_canonico import (
            desenhar_cenario_cobertura,
            desenhar_cenario_hospital_procedural,
            desenhar_cenario_diretoria,
            desenhar_cenario_cofre,
            desenhar_cenario_paris_noturno,
            desenhar_cenario_jato_luxo
        )
        c_low = cenario.lower()
        if c_low in ("paris", "palacete", "franca"):
            raw = desenhar_cenario_paris_noturno(0)
            return _aplicar_vinheta_cinema(raw.resize((W + 160, H + 160), Image.Resampling.LANCZOS))
        elif c_low in ("jato", "aviao", "voo", "primeira_classe"):
            raw = desenhar_cenario_jato_luxo(0)
            return _aplicar_vinheta_cinema(raw.resize((W + 160, H + 160), Image.Resampling.LANCZOS))
        elif c_low in ("cobertura", "escritorio", "mansao"):
            raw = desenhar_cenario_cobertura(0)
            return _aplicar_vinheta_cinema(raw.resize((W + 160, H + 160), Image.Resampling.LANCZOS))
        elif c_low in ("hospital", "quarto_hospital", "cirurgia"):
            raw = desenhar_cenario_hospital_procedural(0)
            return _aplicar_vinheta_cinema(raw.resize((W + 160, H + 160), Image.Resampling.LANCZOS))
        elif c_low in ("diretoria", "sala_reuniao", "holding"):
            raw = desenhar_cenario_diretoria(0)
            return _aplicar_vinheta_cinema(raw.resize((W + 160, H + 160), Image.Resampling.LANCZOS))
        elif c_low in ("cofre", "banco", "segredo"):
            raw = desenhar_cenario_cofre(0)
            return _aplicar_vinheta_cinema(raw.resize((W + 160, H + 160), Image.Resampling.LANCZOS))
    except Exception:
        pass

    try:
        try:
            import robots.cenarios_3d as cenarios_3d
        except Exception:
            import cenarios_3d
        raw = cenarios_3d.desenhar_cenario_3d(cenario)
        return _aplicar_vinheta_cinema(raw)
    except Exception:
        return _aplicar_vinheta_cinema(_make_bg_raw(cenario))


def _make_bg_raw(cenario="escritorio"):
    bg = Image.new("RGB", (W + 160, H + 160), (10, 14, 28))
    draw = ImageDraw.Draw(bg)

    if cenario == "cobertura":
        for y in range(0, H + 160, 8):
            t = y / (H + 160)
            draw.rectangle([0, y, W + 160, y + 8], fill=(int(35 + 75 * (1 - t)), int(24 + 45 * (1 - t)), int(30 + 25 * t)))
        draw.ellipse([240, 280, 1000, 1040], fill=(160, 110, 45))
        bg = bg.filter(ImageFilter.GaussianBlur(radius=28))
        draw = ImageDraw.Draw(bg)
        for x in [200, 620, 1040]:
            draw.rectangle([x, 0, x + 14, H + 160], fill=(22, 18, 16))
        draw.rectangle([0, 1440, W + 160, H + 160], fill=(28, 20, 18))
        return bg

    if cenario == "tribunal":
        for y in range(0, H + 160, 8):
            v = int(18 + 20 * (y / (H + 160)))
            draw.rectangle([0, y, W + 160, y + 8], fill=(v + 8, v, v + 14))
        bg = bg.filter(ImageFilter.GaussianBlur(radius=4))
        draw = ImageDraw.Draw(bg)
        for x in [75, 340, 890, 1140]:
            draw.rectangle([x, 0, x + 65, H + 160], fill=(42, 26, 20), outline=(95, 68, 38), width=3)
        draw.rectangle([380, 210, 860, 960], fill=(48, 28, 22), outline=(185, 145, 70), width=6)
        draw.ellipse([545, 320, 695, 470], fill=(185, 145, 55), outline=(245, 210, 110), width=5)
        draw.rectangle([0, 1370, W + 160, H + 160], fill=(64, 34, 20), outline=(175, 130, 60), width=5)
        return bg

    if cenario == "corredor":
        for y in range(0, H + 160, 8):
            v = int(18 + 25 * (y / (H + 160)))
            draw.rectangle([0, y, W + 160, y + 8], fill=(v, v + 8, v + 24))
        for x in range(80, W + 160, 220):
            draw.rectangle([x, 120, x + 160, 1500], fill=(28, 42, 68), outline=(70, 95, 130), width=4)
            draw.line([(x + 20, 200), (x + 120, 1300)], fill=(90, 130, 175), width=6)
        for lx in [220, 620, 1020]:
            draw.ellipse([lx - 60, 40, lx + 60, 100], fill=(180, 225, 255))
        return bg.filter(ImageFilter.GaussianBlur(radius=4))

    if cenario == "paris":
        for y in range(0, H + 160, 8):
            t = y / (H + 160)
            draw.rectangle([0, y, W + 160, y + 8], fill=(int(18 + 25 * t), int(14 + 18 * t), int(48 + 38 * (1 - t))))
        # Silhueta da Torre Eiffel iluminada
        cx = (W + 160) // 2
        draw.polygon([(cx - 18, 260), (cx + 18, 260), (cx + 210, 1480), (cx - 210, 1480)], fill=(22, 18, 36), outline=(255, 200, 100), width=4)
        draw.rectangle([cx - 140, 950, cx + 140, 980], fill=(255, 205, 110))
        draw.rectangle([cx - 85, 650, cx + 85, 675], fill=(255, 205, 110))
        return bg.filter(ImageFilter.GaussianBlur(radius=4))

    if cenario == "toquio":
        for y in range(0, H + 160, 8):
            draw.rectangle([0, y, W + 160, y + 8], fill=(10, 12, 26))
        rng = np.random.default_rng(77)
        neons = [(0, 235, 255), (255, 35, 130), (255, 190, 40)]
        for bx in range(20, W + 140, 110):
            bh = int(rng.integers(600, 1350))
            by = H + 160 - bh
            draw.rectangle([bx, by, bx + 92, H + 160], fill=(14, 16, 30))
            nc = neons[bx % len(neons)]
            draw.rectangle([bx + 12, by + 40, bx + 80, by + 95], fill=nc)
            draw.rectangle([bx + 16, by + 130, bx + 76, by + 165], fill=neons[(bx + 1) % len(neons)])
        return bg.filter(ImageFilter.GaussianBlur(radius=5))

    if cenario == "nova_york":
        for y in range(0, H + 160, 8):
            t = y / (H + 160)
            draw.rectangle([0, y, W + 160, y + 8], fill=(int(12 + 12 * t), int(20 + 20 * t), int(42 + 25 * t)))
        rng = np.random.default_rng(99)
        for bx in range(10, W + 140, 72):
            bh = int(rng.integers(550, 1450))
            by = H + 160 - bh
            draw.rectangle([bx, by, bx + 62, H + 160], fill=(8, 12, 22))
            for wy in range(by + 30, H - 60, 26):
                if rng.random() > 0.35:
                    draw.rectangle([bx + 10, wy, bx + 52, wy + 10], fill=(245, 225, 165))
        return bg.filter(ImageFilter.GaussianBlur(radius=4))

    if cenario == "londres":
        for y in range(0, H + 160, 8):
            t = y / (H + 160)
            draw.rectangle([0, y, W + 160, y + 8], fill=(int(18 + 20 * t), int(26 + 22 * t), int(46 + 18 * t)))
        # Torre do relógio (Big Ben)
        draw.rectangle([760, 320, 930, 1480], fill=(24, 22, 30))
        draw.polygon([(760, 320), (845, 140), (930, 320)], fill=(20, 20, 28))
        draw.ellipse([790, 420, 900, 530], fill=(255, 225, 140), outline=(140, 110, 50), width=6)
        return bg.filter(ImageFilter.GaussianBlur(radius=5))

    if cenario == "aviao":
        for y in range(0, H + 160, 8):
            t = y / (H + 160)
            draw.rectangle([0, y, W + 160, y + 8], fill=(int(35 + 30 * (1 - t)), int(40 + 35 * (1 - t)), int(65 + 40 * (1 - t))))
        # Cabine de jato particular + janelas ovais mostrando céu/nuvens
        draw.rectangle([0, 0, W + 160, H + 160], outline=(190, 175, 150), width=18)
        for wx in [140, 500, 860]:
            draw.rounded_rectangle([wx, 380, wx + 220, 740], radius=95, fill=(65, 125, 195), outline=(225, 215, 195), width=14)
            draw.ellipse([wx + 20, 560, wx + 200, 640], fill=(235, 240, 250))
        draw.rectangle([0, 1420, W + 160, H + 160], fill=(55, 38, 28))
        return bg.filter(ImageFilter.GaussianBlur(radius=4))

    if cenario == "carro":
        for y in range(0, H + 160, 8):
            draw.rectangle([0, y, W + 160, y + 8], fill=(12, 16, 28))
        draw.polygon([(480, 1120), (760, 1120), (650, 520), (590, 520)], fill=(28, 30, 38))
        draw.ellipse([260, 640, 340, 710], fill=(255, 230, 140))
        draw.ellipse([900, 640, 980, 710], fill=(255, 65, 65))
        bg = bg.filter(ImageFilter.GaussianBlur(radius=8))
        draw = ImageDraw.Draw(bg)
        # Moldura nítida do para-brisa, retrovisor e painel/volante
        draw.polygon([(90, 260), (1150, 260), (1220, 1180), (20, 1180)], outline=(24, 26, 34), width=28)
        draw.rounded_rectangle([500, 280, 740, 355], radius=14, fill=(20, 22, 28), outline=(95, 110, 130), width=4)
        draw.rectangle([0, 1180, W + 160, H + 160], fill=(16, 18, 24))
        draw.ellipse([180, 1260, 540, 1620], outline=(45, 50, 62), width=26)
        draw.rounded_rectangle([680, 1240, 1020, 1360], radius=12, fill=(10, 24, 38), outline=(55, 145, 225), width=4)
        return bg

    if cenario == "acidente":
        for y in range(0, H + 160, 8):
            draw.rectangle([0, y, W + 160, y + 8], fill=(14, 12, 18))
        # Sirenes vermelha e azul + estrada molhada e fumaça
        draw.ellipse([40, 160, 580, 700], fill=(185, 20, 35))
        draw.ellipse([660, 160, 1200, 700], fill=(20, 85, 210))
        draw.ellipse([240, 520, 980, 1180], fill=(85, 88, 95))
        bg = bg.filter(ImageFilter.GaussianBlur(radius=32))
        draw = ImageDraw.Draw(bg)
        draw.polygon([(220, 1600), (1020, 1600), (720, 820), (520, 820)], fill=(25, 26, 32))
        return bg

    if cenario == "luta":
        for y in range(0, H + 160, 8):
            draw.rectangle([0, y, W + 160, y + 8], fill=(14, 10, 14))
        # Holofotes de arena + cordas do ringue
        draw.ellipse([320, 80, 920, 680], fill=(145, 45, 45))
        bg = bg.filter(ImageFilter.GaussianBlur(radius=24))
        draw = ImageDraw.Draw(bg)
        for ry in [820, 960, 1100]:
            draw.line([(0, ry), (W + 160, ry)], fill=(210, 35, 45), width=12)
        draw.rectangle([0, 1260, W + 160, H + 160], fill=(32, 34, 48))
        return bg

    if cenario == "futebol":
        for y in range(0, 900, 8):
            draw.rectangle([0, y, W + 160, y + 8], fill=(12, 22, 42))
        # Refletores do estádio
        for lx in [180, 1020]:
            draw.ellipse([lx - 90, 120, lx + 90, 260], fill=(245, 250, 255))
        # Gramado verde com faixas
        for gy in range(900, H + 160, 80):
            col = (22, 95, 42) if (gy // 80) % 2 == 0 else (28, 115, 50)
            draw.rectangle([0, gy, W + 160, gy + 80], fill=col)
        draw.line([(0, 900), (W + 160, 900)], fill=(235, 240, 235), width=6)
        return bg.filter(ImageFilter.GaussianBlur(radius=4))

    if cenario == "provador":
        for y in range(0, H + 160, 8):
            draw.rectangle([0, y, W + 160, y + 8], fill=(42, 30, 36))
        bg = bg.filter(ImageFilter.GaussianBlur(radius=6))
        draw = ImageDraw.Draw(bg)
        # Espelho com lâmpadas de camarim e araras nítidas
        draw.rounded_rectangle([310, 180, 930, 1340], radius=24, fill=(75, 58, 66), outline=(255, 225, 165), width=14)
        for ly in range(230, 1300, 130):
            draw.ellipse([300, ly, 326, ly + 26], fill=(255, 245, 195))
            draw.ellipse([914, ly, 940, ly + 26], fill=(255, 245, 195))
        for rx, rc in [(95, (190, 35, 55)), (170, (25, 35, 65)), (1035, (215, 175, 65)), (1105, (25, 95, 72))]:
            draw.rectangle([rx, 460, rx + 55, 1180], fill=rc, outline=(25, 18, 20), width=3)
        return bg

    if cenario == "hospital":
        for y in range(0, H + 160, 8):
            draw.rectangle([0, y, W + 160, y + 8], fill=(26, 46, 56))
        bg = bg.filter(ImageFilter.GaussianBlur(radius=6))
        draw = ImageDraw.Draw(bg)
        # Janela clínica, cruz vermelha e monitor ECG nítidos
        draw.rectangle([160, 260, 1080, 1020], fill=(38, 68, 82), outline=(170, 215, 230), width=6)
        draw.rectangle([220, 330, 340, 365], fill=(225, 45, 60))
        draw.rectangle([262, 290, 298, 405], fill=(225, 45, 60))
        draw.rectangle([810, 640, 1055, 820], fill=(10, 22, 26), outline=(110, 175, 185), width=5)
        draw.line([(830, 730), (890, 730), (920, 665), (950, 785), (980, 730), (1035, 730)], fill=(45, 245, 135), width=6)
        return bg

    if cenario == "mansao":
        for y in range(0, H + 160, 8):
            t = y / (H + 160)
            draw.rectangle([0, y, W + 160, y + 8], fill=(int(54 - 20 * t), int(34 - 12 * t), int(26)))
        draw.ellipse([390, 80, 850, 390], fill=(255, 215, 110))
        bg = bg.filter(ImageFilter.GaussianBlur(radius=16))
        draw = ImageDraw.Draw(bg)
        # Colunas clássicas, lustre detalhado e escadaria com corrimão dourado
        for cx in [95, 1075]:
            draw.rectangle([cx, 0, cx + 75, 1140], fill=(75, 52, 38), outline=(185, 145, 75), width=4)
        draw.ellipse([480, 120, 760, 310], fill=(255, 225, 130), outline=(210, 165, 65), width=6)
        for sy in range(1120, H + 160, 68):
            draw.rectangle([0, sy, W + 160, sy + 48], fill=(66, 44, 30), outline=(195, 150, 75), width=4)
        return bg

    if cenario == "praia":
        for y in range(0, 960, 8):
            t = y / 960
            draw.rectangle([0, y, W + 160, y + 8], fill=(int(65 + 45 * t), int(155 + 45 * t), int(235)))
        draw.ellipse([860, 140, 1080, 360], fill=(255, 225, 95))
        draw.rectangle([0, 960, W + 160, 1320], fill=(20, 135, 175))
        draw.rectangle([0, 1320, W + 160, H + 160], fill=(225, 195, 135))
        return bg.filter(ImageFilter.GaussianBlur(radius=4))

    if cenario == "neve":
        for y in range(0, 1050, 8):
            t = y / 1050
            draw.rectangle([0, y, W + 160, y + 8], fill=(int(120 + 60 * t), int(165 + 45 * t), int(225)))
        draw.polygon([(0, 1180), (340, 520), (740, 1180)], fill=(195, 215, 235))
        draw.polygon([(460, 1180), (880, 440), (1240, 1180)], fill=(215, 230, 245))
        draw.rectangle([0, 1180, W + 160, H + 160], fill=(238, 245, 252))
        return bg.filter(ImageFilter.GaussianBlur(radius=4))

    if cenario == "balada":
        for y in range(0, H + 160, 8):
            draw.rectangle([0, y, W + 160, y + 8], fill=(12, 8, 22))
        draw.line([(620, 0), (120, 1350)], fill=(255, 35, 145), width=28)
        draw.line([(620, 0), (1120, 1350)], fill=(0, 235, 255), width=28)
        draw.line([(620, 0), (620, 1450)], fill=(165, 55, 255), width=24)
        return bg.filter(ImageFilter.GaussianBlur(radius=18))

    if cenario == "parque":
        for y in range(0, 1080, 8):
            t = y / 1080
            draw.rectangle([0, y, W + 160, y + 8], fill=(int(225 - 60 * t), int(110 + 40 * t), int(85 + 65 * t)))
        for ax in [140, 440, 820, 1100]:
            draw.ellipse([ax - 120, 620, ax + 120, 960], fill=(24, 65, 36))
        draw.rectangle([0, 1080, W + 160, H + 160], fill=(38, 88, 42))
        draw.polygon([(260, H + 160), (980, H + 160), (720, 1080), (520, 1080)], fill=(95, 95, 105))
        return bg.filter(ImageFilter.GaussianBlur(radius=5))

    if cenario == "restaurante":
        for y in range(0, H + 160, 8):
            draw.rectangle([0, y, W + 160, y + 8], fill=(24, 14, 16))
        for cx in [280, 620, 960]:
            draw.ellipse([cx - 110, 880, cx + 110, 1100], fill=(215, 135, 45))
        bg = bg.filter(ImageFilter.GaussianBlur(radius=28))
        draw = ImageDraw.Draw(bg)
        draw.rectangle([0, 1380, W + 160, H + 160], fill=(45, 18, 20))
        return bg

    if cenario == "delegacia":
        for y in range(0, H + 160, 8):
            draw.rectangle([0, y, W + 160, y + 8], fill=(24, 30, 38))
        draw.ellipse([360, 120, 880, 420], fill=(165, 195, 220))
        bg = bg.filter(ImageFilter.GaussianBlur(radius=18))
        draw = ImageDraw.Draw(bg)
        for gx in range(180, 1100, 95):
            draw.line([(gx, 320), (gx, 1350)], fill=(45, 52, 62), width=10)
        draw.rectangle([0, 1350, W + 160, H + 160], fill=(32, 36, 42))
        return bg

    if cenario == "cadeia":
        for y in range(0, H + 160, 8):
            draw.rectangle([0, y, W + 160, y + 8], fill=(16, 18, 22))
        draw.rectangle([420, 220, 820, 460], fill=(35, 55, 85))
        bg = bg.filter(ImageFilter.GaussianBlur(radius=10))
        draw = ImageDraw.Draw(bg)
        for gx in range(80, W + 160, 110):
            draw.line([(gx, 0), (gx, H + 160)], fill=(55, 58, 64), width=18)
        draw.rectangle([0, 920, W + 160, 950], fill=(55, 58, 64))
        return bg

    if cenario == "quarto":
        # Parede elegante com papel de parede escuro e molduras clássicas (Boiserie)
        for y in range(0, H + 160, 8):
            draw.rectangle([0, y, W + 160, y + 8], fill=(38, 26, 32))
        # Molduras Boiserie na parede
        for mx in [140, 540, 940]:
            draw.rounded_rectangle([mx, 260, mx + 280, 860], radius=16, outline=(60, 42, 50), width=6)
            draw.rounded_rectangle([mx + 18, 278, mx + 262, 842], radius=10, outline=(48, 34, 40), width=3)
        # Abajures de luxo com cúpula e haste metálica dourada
        for ax in [180, 1060]:
            draw.ellipse([ax - 90, 700, ax + 90, 880], fill=(245, 190, 110))
        bg = bg.filter(ImageFilter.GaussianBlur(radius=16))
        draw = ImageDraw.Draw(bg)
        for ax in [180, 1060]:
            # Haste dourada e base do abajur
            draw.rectangle([ax - 8, 800, ax + 8, 1060], fill=(215, 180, 95))
            draw.rounded_rectangle([ax - 45, 1050, ax + 45, 1080], radius=6, fill=(185, 150, 75))
            # Cúpula trapezoidal do abajur
            draw.polygon([(ax - 65, 800), (ax + 65, 800), (ax + 40, 720), (ax - 40, 720)], fill=(248, 238, 215), outline=(195, 160, 85), width=4)
            # Mesinha de cabeceira de mogno
            draw.rounded_rectangle([ax - 75, 1075, ax + 75, 1380], radius=12, fill=(48, 25, 20), outline=(130, 90, 50), width=4)

        # Cabeceira luxuosa estofada capitonê com moldura dourada
        draw.rounded_rectangle([250, 720, 990, 1360], radius=32, fill=(55, 30, 38), outline=(215, 180, 95), width=8)
        # Linhas do capitonê
        for kx in range(320, 960, 110):
            draw.line([(kx, 730), (kx, 1350)], fill=(75, 42, 52), width=3)
        for ky in range(800, 1340, 110):
            draw.line([(260, ky), (980, ky)], fill=(75, 42, 52), width=3)
        # Almofadas volumosas da cama de luxo
        draw.rounded_rectangle([290, 1040, 580, 1260], radius=24, fill=(245, 240, 235), outline=(200, 195, 190), width=4)
        draw.rounded_rectangle([660, 1040, 950, 1260], radius=24, fill=(245, 240, 235), outline=(200, 195, 190), width=4)
        # Estrutura do colchão e edredom inferior
        draw.rectangle([210, 1260, 1030, H + 160], fill=(235, 230, 225))
        return bg

    if cenario == "bar":
        for y in range(0, H + 160, 8):
            draw.rectangle([0, y, W + 160, y + 8], fill=(22, 14, 18))
        for sy in [360, 580, 800]:
            draw.rectangle([120, sy, 1120, sy + 18], fill=(125, 75, 35))
            for bx in range(180, 1060, 95):
                draw.rectangle([bx, sy - 110, bx + 36, sy], fill=(185, 120, 45))
        bg = bg.filter(ImageFilter.GaussianBlur(radius=6))
        draw = ImageDraw.Draw(bg)
        draw.rectangle([0, 1340, W + 160, H + 160], fill=(42, 22, 18))
        return bg

    if cenario == "floresta":
        for y in range(0, H + 160, 8):
            t = y / (H + 160)
            draw.rectangle([0, y, W + 160, y + 8], fill=(int(14 + 14 * t), int(38 + 20 * t), int(22 + 12 * t)))
        for tx in [80, 290, 560, 840, 1090]:
            draw.rectangle([tx, 260, tx + 65, H + 160], fill=(32, 22, 16))
            draw.ellipse([tx - 120, 80, tx + 185, 520], fill=(18, 65, 30))
        return bg.filter(ImageFilter.GaussianBlur(radius=5))

    if cenario == "estrada":
        for y in range(0, 920, 8):
            t = y / 920
            draw.rectangle([0, y, W + 160, y + 8], fill=(int(215 - 95 * t), int(95 + 25 * t), int(65 + 45 * t)))
        draw.rectangle([0, 920, W + 160, H + 160], fill=(38, 42, 34))
        draw.polygon([(200, H + 160), (1040, H + 160), (690, 920), (550, 920)], fill=(32, 34, 40))
        for ly in range(960, H + 100, 90):
            draw.rectangle([612, ly, 628, ly + 45], fill=(245, 200, 55))
        return bg.filter(ImageFilter.GaussianBlur(radius=4))

    if cenario == "banco_cofre":
        for y in range(0, H + 160, 8):
            draw.rectangle([0, y, W + 160, y + 8], fill=(24, 28, 34))
        bg = bg.filter(ImageFilter.GaussianBlur(radius=6))
        draw = ImageDraw.Draw(bg)
        draw.ellipse([310, 300, 930, 920], fill=(65, 72, 82), outline=(205, 210, 220), width=18)
        draw.ellipse([540, 530, 700, 690], fill=(45, 50, 58), outline=(215, 185, 85), width=10)
        for gx in range(210, 1000, 130):
            draw.rectangle([gx, 1180, gx + 105, 1240], fill=(245, 195, 55), outline=(180, 130, 30), width=3)
            draw.rectangle([gx + 20, 1120, gx + 125, 1180], fill=(225, 175, 45), outline=(165, 120, 25), width=3)
        return bg

    if cenario == "montanhas":
        for y in range(0, 1120, 8):
            t = y / 1120
            draw.rectangle([0, y, W + 160, y + 8], fill=(int(180 - 80 * t), int(105 + 30 * t), int(145 + 35 * t)))
        draw.polygon([(0, 1480), (360, 520), (760, 1480)], fill=(45, 42, 65))
        draw.polygon([(440, 1480), (880, 420), (1240, 1480)], fill=(34, 34, 54))
        draw.rectangle([0, 1480, W + 160, H + 160], fill=(24, 28, 38))
        return bg.filter(ImageFilter.GaussianBlur(radius=4))

    if cenario == "iate":
        for y in range(0, 960, 8):
            t = y / 960
            draw.rectangle([0, y, W + 160, y + 8], fill=(int(235 - 75 * t), int(130 + 30 * t), int(95 + 85 * t)))
        draw.rectangle([0, 960, W + 160, 1380], fill=(18, 65, 115))
        draw.polygon([(120, 1380), (1120, 1380), (1240, H + 160), (0, H + 160)], fill=(145, 95, 55))
        draw.line([(80, 1280), (1160, 1280)], fill=(235, 240, 245), width=10)
        return bg.filter(ImageFilter.GaussianBlur(radius=4))

    if cenario == "cirurgia":
        for y in range(0, H + 160, 8):
            draw.rectangle([0, y, W + 160, y + 8], fill=(18, 42, 46))
        draw.ellipse([340, 50, 900, 370], fill=(210, 248, 255))
        bg = bg.filter(ImageFilter.GaussianBlur(radius=12))
        draw = ImageDraw.Draw(bg)
        # Foco cirúrgico nítido, monitor ECG e mesa
        draw.ellipse([430, 105, 810, 315], fill=(245, 255, 255), outline=(135, 205, 215), width=8)
        draw.rectangle([800, 540, 1105, 750], fill=(10, 20, 24), outline=(105, 175, 185), width=5)
        draw.line([(825, 645), (890, 645), (920, 575), (950, 710), (980, 645), (1085, 645)], fill=(45, 245, 135), width=6)
        draw.rectangle([130, 1320, 1110, H + 160], fill=(28, 72, 78), outline=(155, 220, 225), width=6)
        return bg

    if cenario == "sala_reuniao":
        for y in range(0, H + 160, 8):
            v = int(16 + 18 * (y / (H + 160)))
            draw.rectangle([0, y, W + 160, y + 8], fill=(v, v + 6, v + 18))
        bg = bg.filter(ImageFilter.GaussianBlur(radius=5))
        draw = ImageDraw.Draw(bg)
        # Telão corporativo + molduras de janela
        draw.rectangle([250, 240, 990, 680], fill=(12, 24, 42), outline=(110, 150, 195), width=6)
        draw.line([(310, 590), (470, 510), (620, 540), (790, 390), (930, 330)], fill=(50, 220, 145), width=6)
        draw.rectangle([80, 1360, 1160, H + 160], fill=(48, 28, 18), outline=(165, 125, 70), width=5)
        return bg

    if cenario == "elevador":
        for y in range(0, H + 160, 8):
            v = int(32 + 18 * math.sin(y / 140))
            draw.rectangle([0, y, W + 160, y + 8], fill=(v, v + 4, v + 10))
        # Portas metálicas espelhadas + painel digital lateral
        draw.line([(620, 120), (620, H + 160)], fill=(18, 20, 26), width=10)
        draw.rectangle([140, 120, 1100, H + 160], outline=(195, 175, 115), width=12)
        draw.rectangle([940, 540, 1065, 720], fill=(12, 16, 22), outline=(195, 175, 115), width=4)
        return bg

    # Padrão: "escritorio"
    for y in range(0, H + 160, 8):
        r = int(10 + 20 * (y / (H + 160)))
        g = int(14 + 24 * (y / (H + 160)))
        b = int(32 + 34 * (y / (H + 160)))
        draw.rectangle([0, y, W + 160, y + 8], fill=(r, g, b))
    draw.ellipse([260, 320, 980, 1040], fill=(24, 38, 68))
    rng = np.random.default_rng(42)
    for bx in range(20, W + 140, 88):
        bw = int(rng.integers(62, 108))
        bh = int(rng.integers(480, 1120))
        by = H + 160 - bh - 180
        draw.rectangle([bx, by, bx + bw, H + 160], fill=(7, 10, 20))
        for wy in range(by + 28, H - 80, 34):
            for wx in range(bx + 10, bx + bw - 14, 20):
                if rng.random() > 0.42:
                    col = (255, 210, 120) if rng.random() > 0.3 else (130, 200, 255)
                    draw.rectangle([wx, wy, wx + 9, wy + 16], fill=col)
    bg = bg.filter(ImageFilter.GaussianBlur(radius=5))
    draw = ImageDraw.Draw(bg)
    for x in [280, 620, 960]:
        draw.rectangle([x, 0, x + 18, H + 160], fill=(16, 18, 26))
    draw.rectangle([0, 1400, W + 160, H + 160], fill=(32, 16, 14))
    draw.ellipse([70, 1270, 250, 1360], fill=(255, 195, 85))
    return bg


def add_bg_life(frame, global_f, cenario="escritorio"):
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    if cenario == "neve":
        for k in range(42):
            sx = int((k * 97 + 25 * math.sin(global_f * 0.05 + k)) % W)
            sy = int((k * 173 + global_f * 8) % H)
            r = 4 + (k % 5)
            d.ellipse([sx - r, sy - r, sx + r, sy + r], fill=(255, 255, 255, 145))
        return Image.alpha_composite(frame, overlay)
    if cenario == "praia":
        for k in range(22):
            px = int((k * 131 + 20 * math.sin(global_f * 0.04 + k)) % W)
            py = int((k * 197 + 15 * math.cos(global_f * 0.03 + k)) % H)
            r = 4 + (k % 5)
            alpha = int(70 + 60 * math.sin(global_f * 0.09 + k))
            d.ellipse([px - r, py - r, px + r, py + r], fill=(255, 240, 150, alpha))
        return Image.alpha_composite(frame, overlay)
    if cenario == "balada":
        cols = [(255, 45, 155, 110), (0, 235, 255, 110), (185, 65, 255, 110)]
        for k in range(28):
            px = int((k * 113 + global_f * 4) % W)
            py = int((k * 181 + global_f * 7) % H)
            r = 5 + (k % 6)
            d.ellipse([px - r, py - r, px + r, py + r], fill=cols[k % len(cols)])
        return Image.alpha_composite(frame, overlay)
    if cenario in ("estrada", "acidente", "floresta"):
        for k in range(45):
            rx = (k * 97 + global_f * 4) % W
            ry = (k * 173 + global_f * 32) % (H - 250)
            d.line([(rx, ry), (rx - 10, ry + 42)], fill=(185, 220, 255, 80), width=2)
    for k in range(18):
        px = int((k * 131 + 35 * math.sin(global_f * 0.04 + k)) % W)
        py = int((k * 211 - global_f * 1.4) % H)
        r = 3 + (k % 4)
        alpha = int(50 + 40 * math.sin(global_f * 0.08 + k))
        d.ellipse([px - r, py - r, px + r, py + r], fill=(255, 220, 140, alpha))
    return Image.alpha_composite(frame, overlay)


def draw_character(char_name, emotion, mouth_open, blink, outfit=None, bag=False, injured=False, sunglasses=False, prop=None):
    from robots.personagens_2d_pro import desenhar_personagem_vetorial_2d
    # Mapeamento de emoções dramáticas para o motor 2D Pro
    emo_map = {
        "crying": "choro",
        "angry": "raiva",
        "shocked": "choque",
        "in_love": "sorriso",
        "happy": "sorriso",
        "sleeping": "dormindo",
    }
    emo_pro = emo_map.get(emotion, "neutro")
    img = desenhar_personagem_vetorial_2d(
        char_id=char_name,
        emocao=emo_pro,
        abertura_boca=mouth_open,
        piscar=blink,
        traje=outfit or "padrao",
        machucado=injured,
        oculos=(char_name == "beatriz" or sunglasses),
        joias=True,
    )
    d = ImageDraw.Draw(img)
    if bag:
        d.line([(260, 830), (210, 1280)], fill=(35, 22, 18, 255), width=16)
        d.rounded_rectangle([120, 1090, 290, 1280], radius=20, fill=(135, 35, 45, 255), outline=(225, 185, 80, 255), width=6)
    if sunglasses:
        d.rounded_rectangle([336, 450, 434, 515], radius=14, fill=(14, 16, 22, 235), outline=(220, 185, 85, 255), width=5)
        d.rounded_rectangle([466, 450, 564, 515], radius=14, fill=(14, 16, 22, 235), outline=(220, 185, 85, 255), width=5)
        d.line([(434, 480), (466, 480)], fill=(220, 185, 85, 255), width=5)
    return img



def get_font(size):
    for p in [r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\segoeuib.ttf"]:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def draw_subtitle(frame, text, highlight, y_pos=1470):
    d = ImageDraw.Draw(frame)
    font = get_font(52)
    lines = text.split("\n")
    y0 = y_pos
    for line in lines:
        bbox = d.textbbox((0, 0), line, font=font)
        tw = bbox[2] - bbox[0]
        x = (W - tw) // 2
        # Sombra espessa para legibilidade de cinema em qualquer fundo
        for ox, oy in [(-3, -3), (-3, 3), (3, -3), (3, 3), (0, 4), (0, -4), (4, 0), (-4, 0)]:
            d.text((x + ox, y0 + oy), line, font=font, fill=(0, 0, 0))
        if highlight and highlight in line:
            parts = line.split(highlight)
            cx = x
            for idx, part in enumerate(parts):
                d.text((cx, y0), part, font=font, fill=(255, 255, 255))
                pb = d.textbbox((0, 0), part, font=font)
                cx += pb[2] - pb[0]
                if idx < len(parts) - 1:
                    d.text((cx, y0), highlight, font=font, fill=(255, 215, 0))
                    hb = d.textbbox((0, 0), highlight, font=font)
                    cx += hb[2] - hb[0]
        else:
            d.text((x, y0), line, font=font, fill=(255, 255, 255))
        y0 += 66


def _animar_card_vivo(card_bgr, prog, global_frame, reverse=False):
    """Aplica zoom cinematográfico contínuo e partículas fora da caixa de texto em cards de abertura/fim."""
    scale = (1.04 - 0.04 * prog) if reverse else (1.00 + 0.04 * prog)
    cw, ch = int(W / scale), int(H / scale)
    x0, y0 = (W - cw) // 2, (H - ch) // 2
    fr = cv2.resize(card_bgr[y0 : y0 + ch, x0 : x0 + cw], (W, H), interpolation=cv2.INTER_LINEAR)
    for p in range(18):
        px = (p * 439 + int(math.sin(global_frame * 0.05 + p) * 40)) % W
        py = H - ((p * 773 + global_frame * 4) % H)
        if py < 405 or py > 1495:
            cv2.circle(fr, (px, py), (p % 3) + 2, (110, 215, 255), -1, cv2.LINE_AA)
    return fr


def render_episode(ep_num, scenes, out_video, bg_master=None, total_eps=10, cenario="escritorio", titulo_capa=None, temporada_num=1):
    """Renderiza episódio 1080x1920 @ 30fps usando animação frame a frame 2D Cartoon Pro."""
    t0 = time.perf_counter()
    if not scenes:
        raise ValueError(f"Lista de cenas vazia para EP {ep_num}")
    if _validar_mp4(out_video, min_dur=6.0) is not None:
        return out_video

    out_dir = os.path.dirname(os.path.abspath(out_video))
    os.makedirs(out_dir, exist_ok=True)
    hw_info = configurar_opencv_maximo()
    enc_cfg = obter_args_ffmpeg_video("ffmpeg", qualidade=19)
    print(
        f"[1/6] EP {ep_num:02d} (T{temporada_num:02d}) | {len(scenes)} cenas | {W}x{H}@{FPS}fps | "
        f"encoder={enc_cfg['encoder']} | threads={hw_info['threads_fisicos']} | rust_simd={hw_info['rust_simd']}",
        flush=True,
    )
    imgs_base = _carregar_assets_pro_base()
    bgs_limpos, rigs_camadas = _carregar_limpos_e_rigs()
    cache_dir = _ROOT_DIR / "saida" / "audio_cache_novelas"

    pro_falas = [
        _scene_to_pro_block(
            sc,
            idx,
            default_cenario=cenario,
            titulo_capa=titulo_capa,
            ep_num=ep_num,
            total_eps=total_eps,
            temporada_num=temporada_num,
        )
        for idx, sc in enumerate(scenes)
    ]

    with tempfile.TemporaryDirectory() as work_dir:
        work_p = Path(work_dir)
        t_tts = time.perf_counter()
        print(f"[2/6] Sintetizando/verificando vozes neurais ({len(pro_falas)} falas)...", flush=True)
        wav_paths = asyncio.run(sintetizar_todo_audio(pro_falas, cache_dir))
        print(f"[2/6] Vozes prontas ({len(wav_paths)} arquivos) em {time.perf_counter() - t_tts:.1f}s", flush=True)

        t_tl = time.perf_counter()
        print("[3/6] Montando timeline de áudio + análise de fonemas (Rhubarb Lip Sync)...", flush=True)
        outro_sec = 1.8
        final_wav, timeline, total_frames = montar_timeline_audio(
            pro_falas, wav_paths, work_p, intro_sec=0.0, outro_sec=outro_sec
        )
        print(
            f"[3/6] Timeline pronta: {len(timeline)} cenas | {total_frames} frames ({total_frames / FPS:.1f}s) "
            f"em {time.perf_counter() - t_tl:.1f}s",
            flush=True,
        )
        print("[4/6] Preparando overlays de HUD, legendas e card final...", flush=True)

        hud_cache = {}
        cap_cache = {}
        for item in timeline:
            hk = (item["act"], item["local"], item["char"])
            if hk not in hud_cache:
                hud_cache[hk] = _criar_overlay_hud(item["act"], item["local"], item["char"])
            cap_cache[item["idx"]] = _estruturar_legenda_karaoke(
                text=item["text"],
                speaker_key=item["char"],
                words_timing=item.get("words_timing", []),
                trim_offset_s=item.get("trim_offset_s", 0.0),
                max_chars_per_page=62,
            )

        ep_titulo = f"EPISÓDIO {ep_num:02d}"
        gancho = "CONTINUA NA PRÓXIMA TEMPORADA..." if ep_num >= total_eps else f"CONTINUA NO EPISÓDIO {ep_num + 1:02d}..."

        last_block = pro_falas[-1]
        bg_outro_src = (
            bgs_limpos[last_block["bg_limpo"]]
            if (last_block.get("use_cutout") and last_block.get("bg_limpo") in bgs_limpos)
            else imgs_base[last_block["asset"]]
        )
        outro_card = _criar_card_tela(
            ep_titulo,
            gancho,
            cv2.resize(bg_outro_src, (W, H), interpolation=cv2.INTER_CUBIC),
            "COMENTE O QUE ACHOU • NOVO EPISÓDIO TODO DIA",
        )

        ffmpeg_log_path = work_p / "ffmpeg_render.log"
        ffmpeg_log = open(ffmpeg_log_path, "wb")
        ffmpeg_cmd = [
            "ffmpeg", "-y", "-loglevel", "warning",
            "-f", "rawvideo", "-vcodec", "rawvideo",
            "-s", f"{W}x{H}", "-pix_fmt", enc_cfg["pix_fmt_in"], "-r", str(FPS),
            "-i", "-", "-i", str(final_wav),
            "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
            *enc_cfg["args"],
            "-c:a", "aac", "-b:a", "192k", "-shortest",
            str(out_video),
        ]
        proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=ffmpeg_log)
        feeder = criar_pipe_render(proc.stdin, convert_yuv420=(enc_cfg["pix_fmt_in"] == "yuv420p"))

        global_frame = 0
        t_render = time.perf_counter()
        n_scenes_tl = len(timeline)
        print(f"[5/6] Iniciando renderização frame a frame ({total_frames} frames via {enc_cfg['encoder']})...", flush=True)
        try:
            # Cache de cenários 3D puros renderizados sob demanda
            cenarios_3d_cache = {}
            for item in timeline:
                use_cutout = bool(item.get("use_cutout"))
                cen_id = item.get("cenario") or cenario or "mansao_luxo"
                if not use_cutout:
                    if cen_id not in cenarios_3d_cache:
                        bg_pil_raw = make_bg(cen_id)
                        bg_arr = cv2.cvtColor(np.array(bg_pil_raw.convert("RGB")), cv2.COLOR_RGB2BGR)
                        cenarios_3d_cache[cen_id] = cv2.resize(bg_arr, (W, H), interpolation=cv2.INTER_CUBIC)
                    img_src = cenarios_3d_cache[cen_id]
                else:
                    img_src = bgs_limpos.get(item["bg_limpo"]) or imgs_base[item["asset"]]
                nf = item["n_frames"]
                sf = item["speech_frames"]
                pages_ov = cap_cache[item["idx"]]
                n_pages = len(pages_ov)
                roi_top, roi_spk = hud_cache[(item["act"], item["local"], item["char"])]
                rms_list = item["rms"]
                phon_list = item.get("phonemes", [])
                anim_char = item.get("anim_char", item["char"])
                act_name = item.get("action", "")
                emo_v = item.get("emotion", "neutral")
                gaze_v = item.get("gaze", (0.0, 0.0))
                prop_v = item.get("prop", "")
                cin_shot = item.get("cinema_shot", "")
                vfx_list = item.get("vfx", [])
                c_grade = item.get("color_grade", "")
                spk_rig = rigs_camadas.get(item.get("cutout_char", "")) if use_cutout else None
                prt_rig = rigs_camadas.get(item.get("cutout_partner", "")) if use_cutout else None

                bg_prepared = (
                    aplicar_profundidade_campo(img_src, 0.25)
                    if (use_cutout and str(cin_shot).startswith("closeup"))
                    else img_src
                )

                for f in range(nf):
                    rms_v = rms_list[f] if f < len(rms_list) else 0.0
                    ph_v = phon_list[f] if f < len(phon_list) else "X"
                    prog = f / max(1, nf - 1)

                    # 1. Renderização em Camadas Articuladas (Cut-Out 2D) OU Deformação Elástica Cinematográfica
                    if use_cutout and spk_rig is not None:
                        canvas = bg_prepared.copy()
                        blink_spk = ((global_frame % 90) < 3)
                        blink_prt = (((global_frame + 42) % 90) < 3)
                        if act_name in ("walking", "running"):
                            # Personagem anda/corre cruzando a cena e para diante do parceiro sem atravessá-lo
                            left_to_right = ((item["idx"] + ep_num) % 2 == 0)
                            if prt_rig is not None:
                                px_fix = 560 if left_to_right else 210
                                x0_w, x1_w = (120, 290) if left_to_right else (645, 480)
                                canvas = render_cutout_frame(
                                    canvas, prt_rig, px_fix, 690,
                                    action="idle", phoneme="X", blink=blink_prt,
                                    global_frame=global_frame, scale=0.63, flip_x=left_to_right, rms_val=0.0,
                                )
                            else:
                                x0_w, x1_w = (190, 550) if left_to_right else (550, 190)
                            xp = int(x0_w + (x1_w - x0_w) * prog)
                            anim_img = render_cutout_frame(
                                canvas, spk_rig, xp, 690,
                                action=act_name, phoneme=ph_v, blink=blink_spk,
                                global_frame=global_frame, scale=0.65, flip_x=(not left_to_right),
                                rms_val=rms_v, emotion=emo_v, gaze=gaze_v,
                            )
                        elif prt_rig is not None:
                            spk_on_left = (item["idx"] % 2 == 0)
                            spk_x = 240 if spk_on_left else 528
                            prt_x = 528 if spk_on_left else 240
                            canvas = render_cutout_frame(
                                canvas, prt_rig, prt_x, 690,
                                action="idle", phoneme="X", blink=blink_prt,
                                global_frame=global_frame, scale=0.64, flip_x=spk_on_left, rms_val=0.0,
                            )
                            anim_img = render_cutout_frame(
                                canvas, spk_rig, spk_x, 690,
                                action="angry" if act_name in ("", "angry", "pointing") else act_name,
                                phoneme=ph_v, blink=blink_spk,
                                global_frame=global_frame, scale=0.65, flip_x=(not spk_on_left),
                                rms_val=rms_v, emotion=emo_v, gaze=gaze_v, prop=prop_v,
                            )
                        else:
                            is_horiz = act_name in ("lying", "swimming")
                            xp = 364 if is_horiz else (int(340 + 85 * prog) if (item["idx"] % 2 == 0) else int(425 - 85 * prog))
                            yp = 740 if act_name == "lying" else (700 if act_name == "swimming" else 690)
                            sc_f = 0.48 if is_horiz else 0.66
                            anim_img = render_cutout_frame(
                                canvas, spk_rig, xp, yp,
                                action=act_name or "talking", phoneme=ph_v, blink=blink_spk,
                                global_frame=global_frame, scale=sc_f, flip_x=(False if is_horiz else (item["idx"] % 2 == 1)),
                                rms_val=rms_v, emotion=emo_v, gaze=gaze_v, prop=prop_v,
                            )
                    elif callable(animar_cena_2d_frame):
                        anim_img = animar_cena_2d_frame(
                            img_src, item["asset"], anim_char, rms_v, global_frame, f, action=act_name, phoneme=ph_v
                        )
                    else:
                        # Composição Cinematográfica em Camadas com Efeito 3D, Profundidade de Campo e Paralaxe
                        bg_base = img_src.copy()
                        # 1. Profundidade de Campo (DoF) no Fundo 3D
                        k_blur = 15 if (cin_shot and "close" in str(cin_shot).lower()) else 7
                        bg_dof = cv2.GaussianBlur(bg_base, (k_blur, k_blur), 0)
                        # Movimento de câmera no fundo com paralaxe suave (0.5x da velocidade da câmera)
                        para_dx = int(math.sin(prog * math.pi) * 24.0)
                        para_dy = int(math.cos(prog * math.pi) * 12.0)
                        M_bg = np.float32([[1, 0, para_dx], [0, 1, para_dy]])
                        anim_img = cv2.warpAffine(bg_dof, M_bg, (bg_dof.shape[1], bg_dof.shape[0]), borderMode=cv2.BORDER_REPLICATE)

                        spk_id = item.get("char", "helena")
                        if spk_id != "narrador":
                            try:
                                from robots.personagens_2d_pro import desenhar_personagem_vetorial_2d
                                emo_map = {"crying": "choro", "angry": "raiva", "shocked": "choque", "smirk": "ironico", "determined": "determinado"}
                                emo_pro = emo_map.get(emo_v, "neutro")
                                boca_val = min(1.0, max(0.0, rms_v * 4.5))
                                piscar_val = ((global_frame % 90) < 3)
                                char_pil = desenhar_personagem_vetorial_2d(
                                    char_id=spk_id,
                                    emocao=emo_pro,
                                    abertura_boca=boca_val,
                                    piscar=piscar_val,
                                    traje="padrao",
                                    fonema=ph_v,
                                )
                                char_np = cv2.cvtColor(np.array(char_pil), cv2.COLOR_RGBA2BGRA)
                                ch_h, ch_w = char_np.shape[:2]
                                target_h = int(H * 0.68)
                                target_w = int(ch_w * (target_h / ch_h))
                                char_resized = cv2.resize(char_np, (target_w, target_h), interpolation=cv2.INTER_AREA)

                                # Posição na tela com respiração harmônica e enquadramento acima da legenda
                                spk_left = (item.get("idx", 0) % 2 == 0)
                                bob_y = int(math.sin(global_frame * 0.18) * 5.0)
                                bob_x = int(math.cos(global_frame * 0.12) * 3.0)
                                x_offset = max(10, min(W - target_w - 10, (80 + bob_x) if spk_left else (W - target_w - 80 + bob_x)))
                                y_offset = max(10, min(H - target_h - 10, int(H * 0.22) + bob_y))

                                alpha_s = char_resized[:, :, 3] / 255.0
                                # Iluminação 3D Rim Light (realce dourado na silhueta do personagem contra o fundo)
                                rim_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
                                mask_u8 = (alpha_s * 255).astype(np.uint8)
                                dilated_mask = cv2.dilate(mask_u8, rim_kernel, iterations=1)
                                rim_edge = cv2.subtract(dilated_mask, mask_u8).astype(np.float32) / 255.0

                                roi_bg = anim_img[y_offset:y_offset+target_h, x_offset:x_offset+target_w]
                                for c_idx in range(3):
                                    # Cor de luz de recorte 3D (âmbar quente / azul volumétrico)
                                    rim_val = 160.0 * rim_edge if c_idx == 0 else (210.0 * rim_edge if c_idx == 1 else 255.0 * rim_edge)
                                    char_cor = np.clip(char_resized[:, :, c_idx] + rim_val, 0, 255)
                                    roi_bg[:, :, c_idx] = (
                                        alpha_s * char_cor + (1.0 - alpha_s) * roi_bg[:, :, c_idx]
                                    ).astype(np.uint8)
                            except Exception as _e_comp:
                                pass

                    # 2. Enquadramento cinematográfico 2.5D + ângulo de câmera de filme
                    fr = _recorte_camera_25d(anim_img, item["camera"], prog, f)
                    if cin_shot:
                        fr = aplicar_camera_cinema(fr, shot_type=cin_shot, progress=prog)

                    # 3. Atmosfera, partículas VFX especiais e gradação de cor
                    if vfx_list or c_grade:
                        fr = aplicar_vfx_cinema(fr, effects=vfx_list, global_frame=global_frame, color_grade=c_grade or None)
                    else:
                        _aplicar_atmosfera(fr, item.get("weather", "none"), global_frame, item["asset"])
                    if f < 4:
                        cv2.convertScaleAbs(fr, fr, alpha=0.55 + 0.45 * (f / 4.0))

                    # 4. Barra de progresso sutil no topo + HUD + onda vocal + legendas em zona segura
                    prog_w = max(4, int(W * (global_frame / max(1, total_frames))))
                    cv2.rectangle(fr, (0, 0), (W, 5), (24, 24, 34), -1)
                    cv2.rectangle(fr, (0, 0), (prog_w, 5), (72, 29, 225), -1)
                    _blend_roi(fr, roi_top)
                    _blend_roi(fr, roi_spk)
                    _desenhar_onda_vocal(fr, item["char"], rms_v)

                    # Legenda em modo Karaokê sincronizada frame a frame no tempo exato
                    t_frame_s = f / float(FPS)
                    pg_idx = min(n_pages - 1, int((f / max(1, sf)) * n_pages))
                    pg_info = pages_ov[pg_idx]
                    active_w = -1
                    for w_i, pw in enumerate(pg_info["words"]):
                        if pw["has_timing"] and (pw["start"] <= t_frame_s <= pw["end"]):
                            active_w = w_i
                            break
                    roi_legenda = pg_info["overlays"].get(active_w) or pg_info["overlays"][-1]
                    _blend_roi(fr, roi_legenda)

                    feeder.write(fr)
                    global_frame += 1

                # Log detalhado por cena com % real, FPS efetivo e ETA restante
                elapsed_r = max(0.01, time.perf_counter() - t_render)
                fps_now = global_frame / elapsed_r
                pct_now = 100.0 * (global_frame / max(1, total_frames))
                eta_s = max(0.0, (total_frames - global_frame) / max(0.1, fps_now))
                eta_m, eta_rem = divmod(int(round(eta_s)), 60)
                modo_str = "cutout" if (use_cutout and spk_rig is not None) else "2d_pro"
                vfx_str = ",".join(vfx_list) if vfx_list else "none"
                print(
                    f"  [Cena {item['idx'] + 1:02d}/{n_scenes_tl:02d} | {pct_now:5.1f}% | {fps_now:4.1f} FPS | "
                    f"ETA {eta_m:02d}m{eta_rem:02d}s] char={item['char']} | modo={modo_str} | "
                    f"acao={act_name or 'talking'} | cam={cin_shot or item['camera']} | vfx={vfx_str} | prop={prop_v or 'none'}",
                    flush=True,
                )

            print("[6/6] Renderizando card final, drenando pipe FFmpeg e validando MP4...", flush=True)
            outro_frames = max(1, total_frames - global_frame)
            for f in range(outro_frames):
                fr = _animar_card_vivo(outro_card, f / max(1, outro_frames - 1), global_frame, reverse=True)
                if f < 8:
                    cv2.convertScaleAbs(fr, fr, alpha=f / 8.0)
                elif f > outro_frames - 8:
                    cv2.convertScaleAbs(fr, fr, alpha=(outro_frames - f) / 8.0)
                feeder.write(fr)
                global_frame += 1

            feeder.close()
        except Exception:
            feeder.abort()
            try:
                proc.kill()
            except Exception:
                pass
            ffmpeg_log.close()
            raise

        rc = proc.wait()
        ffmpeg_log.close()
        if rc != 0:
            err_txt = ffmpeg_log_path.read_text(errors="ignore")
            raise RuntimeError(f"FFmpeg falhou em {out_video} (code={rc}): {err_txt}")

    val = _validar_mp4(out_video, min_dur=4.0)
    if val is None:
        raise RuntimeError(f"Arquivo renderizado falhou na validação ffprobe: {out_video}")

    print(f"EP {ep_num:02d} (T{temporada_num:02d}, {val['duration_sec']}s) concluído em {time.perf_counter() - t0:.1f}s -> {out_video}")
    return out_video


def gerar_temporada(temporada_num, episodios, out_dir, on_progress=None, cenario="escritorio", titulo_capa=None):
    os.makedirs(out_dir, exist_ok=True)
    resultados = []
    relatorio = []
    total_eps = len(episodios)
    for idx, scenes in enumerate(episodios, start=1):
        out_video = os.path.join(out_dir, f"novela_t{temporada_num:02d}_ep{idx:02d}.mp4")
        res = render_episode(
            idx,
            scenes,
            out_video,
            total_eps=total_eps,
            cenario=cenario,
            titulo_capa=titulo_capa,
            temporada_num=temporada_num,
        )
        resultados.append(res)
        val = _validar_mp4(res, min_dur=4.0)
        relatorio.append(val or {"file": str(res), "ok": False})
        if on_progress:
            on_progress(temporada_num, idx, total_eps, res)

    try:
        val_path = os.path.join(out_dir, "validacao_temporada.json")
        with open(val_path, "w", encoding="utf-8") as vf:
            json.dump(relatorio, vf, indent=2, ensure_ascii=False)
    except Exception:
        pass
    return resultados


def _slugify(texto):
    norm = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", norm.lower()).strip("_")
    return slug or "novela_original"


def gerar_roteiro_novela(nome, tema, num_temporadas=1, eps_por_temporada=10):
    """Gera roteiros estruturados por temporada e episódio usando o catálogo de 16 vozes."""
    num_temporadas = max(1, int(num_temporadas))
    eps_por_temporada = max(1, int(eps_por_temporada))

    elencos = [
        ("helena", "gabriel", "beatriz", "ricardo"),
        ("sofia", "henrique", "clarice", "detetive"),
        ("advogada", "magnata", "executiva_eu", "herdeiro"),
        ("jornalista", "vilao_toquio", "juiz", "medica"),
    ]

    arcos_temporada = [
        "o choque inicial e a descoberta da traição",
        "o contra-ataque silencioso e as provas ocultas",
        "o segredo familiar que muda todo o testamento",
        "a aliança inesperada e a guerra pelo controle",
        "o julgamento público e o retorno do verdadeiro herdeiro",
        "a conspiração internacional nos bastidores",
        "o acerto de contas definitivo",
    ]

    arcos_episodio = [
        ("angry", "shocked", "crying", "smirk", True, True),
        ("determined", "angry", "shocked", "happy", False, True),
        ("crying", "determined", "angry", "in_love", True, True),
        ("smirk", "shocked", "determined", "angry", True, False),
    ]

    cenarios_ciclo = [
        "mansao", "sala_reuniao", "escritorio", "elevador",
        "tribunal", "hospital", "cirurgia", "banco_cofre",
        "restaurante", "bar", "quarto", "paris", "toquio",
    ]

    temporadas = {}
    for t in range(1, num_temporadas + 1):
        p1, p2, p3, p4 = elencos[(t - 1) % len(elencos)]
        arco_t = arcos_temporada[(t - 1) % len(arcos_temporada)]
        eps = []
        for ep in range(1, eps_por_temporada + 1):
            e1, e2, e3, e4, sh, fl = arcos_episodio[(ep - 1) % len(arcos_episodio)]
            cen_ep = cenarios_ciclo[(t + ep - 2) % len(cenarios_ciclo)]
            acao_padrao = "sitting" if cen_ep in ("sala_reuniao", "restaurante") else ("elevator" if cen_ep == "elevador" else None)
            if ep == 1:
                falas = [
                    (p2, p1, "shocked", "mansao", None, "walking", e1, "+5%", f"Você acha mesmo que pode mandar em tudo aqui? Esqueceu quem assina os cheques!", "Acha que pode MANDAR\nem tudo aqui?!", "MANDAR", False, False),
                    (p1, p2, "smirk", "mansao", "vestido", None, e3, "+3%", f"Em {nome}, ninguém mais vai pisar em mim por causa de {tema}.", "Ninguém mais vai\nPISAR em mim!", "PISAR", False, True),
                    (p3, None, None, "mansao", None, None, e2, "+6%", f"Atenção! O conselho acabou de receber os documentos sobre {arco_t}!", "Receberam os documentos\nsobre a TRAIÇÃO!", "TRAIÇÃO!", True, True),
                    (p4, p1, "determined", "mansao", None, None, e4, "+2%", f"E isso é só o começo da temporada {t}. Vocês não fazem ideia do que vem agora.", "Isso é só o COMEÇO!\nPreparem-se.", "COMEÇO!", False, True),
                ]
            elif ep == eps_por_temporada:
                falas = [
                    (p3, p1, "shocked", "tribunal", None, "sitting", "shocked", "+6%", f"O cofre foi aberto! A verdade inteira sobre {tema} está diante dos nossos olhos!", "O COFRE foi aberto!\nA verdade apareceu!", "COFRE", True, False),
                    (p2, p3, "determined", "tribunal", None, None, "angry", "+7%", f"Isso é uma armadilha! Vocês destruíram tudo o que construí!", "Isso é uma ARMADILHA!\nVocês destruíram tudo!", "ARMADILHA!", True, True),
                    (p1, p2, "shocked", "tribunal", "vestido", None, "determined", "+3%", f"O capítulo {ep} encerra este ciclo em {nome}, mas o verdadeiro dono acabou de chegar.", "O verdadeiro DONO\nacabou de chegar!", "DONO", False, True),
                    (p4, None, None, "tribunal", None, "walking", "smirk", "+2%", f"Abram as portas! O que vai acontecer na próxima temporada vai mudar tudo para sempre.", "A próxima temporada\nvai MUDAR TUDO!", "MUDAR TUDO!", True, True),
                ]
            else:
                outfit_ep = "vestido" if cen_ep in ("mansao", "provador", "restaurante") else ("jaleco" if cen_ep == "hospital" else ("cirurgiao" if cen_ep == "cirurgia" else None))
                falas = [
                    (p1, p2, "angry", cen_ep, outfit_ep, acao_padrao or "walking", e1, "+4%", f"No episódio {ep}, não há mais espaço para mentiras sobre {tema}.", f"Episódio {ep}: sem espaço\npara MENTIRAS!", "MENTIRAS!", sh, False),
                    (p2, p1, "determined", cen_ep, None, acao_padrao, e2, "+6%", f"Como você descobriu isso?! Ninguém tinha acesso a esses arquivos secretos!", "Como DESCOBRIU\nos arquivos secretos?!", "DESCOBRIU", True, fl),
                    (p3, None, None, cen_ep, outfit_ep, acao_padrao, e3, "+4%", f"A gravação já está nas mãos certas. Agora {arco_t} vai aparecer ao vivo!", "A GRAVAÇÃO está\nnas mãos certas!", "GRAVAÇÃO", False, True),
                    (p4, p1, "shocked", cen_ep, None, acao_padrao, e4, "+2%", f"Fiquem atentos! O próximo passo em {nome} vai derrubar quem estava no topo.", "O próximo passo vai\nDERRUBAR o topo!", "DERRUBAR", sh, True),
                ]

            scenes = []
            for char_id, partner_id, p_emo, cen_sc, outfit_sc, act_sc, emo, rate, txt, sub, hl, use_sh, use_fl in falas:
                sc_dict = {
                    "char": char_id,
                    "cenario": cen_sc,
                    "rate": rate,
                    "emotion": emo,
                    "text": txt,
                    "sub": sub,
                    "highlight": hl,
                    "shake": use_sh,
                    "flash": use_fl,
                }
                if partner_id:
                    sc_dict["partner"] = partner_id
                    sc_dict["partner_emotion"] = p_emo or "shocked"
                if outfit_sc:
                    sc_dict["outfit"] = outfit_sc
                if act_sc:
                    sc_dict["action"] = act_sc
                scenes.append(sc_dict)
            eps.append(scenes)
        temporadas[t] = eps
    return temporadas


def gerar_novela_completa(nome, tema, num_temporadas, eps_por_temporada, base_out_dir, on_progress=None, cenario="escritorio"):
    """Gera roteiro, salva roteiro.json e renderiza todas as temporadas e episódios."""
    slug = _slugify(nome)
    novela_dir = os.path.join(base_out_dir, slug)
    os.makedirs(novela_dir, exist_ok=True)

    temporadas = gerar_roteiro_novela(nome, tema, num_temporadas, eps_por_temporada)
    roteiro_path = os.path.join(novela_dir, "roteiro.json")
    with open(roteiro_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "nome": nome,
                "tema": tema,
                "cenario": cenario,
                "num_temporadas": num_temporadas,
                "eps_por_temporada": eps_por_temporada,
                "temporadas": {str(k): v for k, v in temporadas.items()},
            },
            f,
            ensure_ascii=False,
            indent=2,
        )

    caminhos = {}
    for temp_num, episodios in temporadas.items():
        temp_dir = os.path.join(novela_dir, f"temporada_{temp_num:02d}")
        caminhos[temp_num] = gerar_temporada(temp_num, episodios, temp_dir, on_progress=on_progress, cenario=cenario, titulo_capa=nome)
    return novela_dir, roteiro_path, caminhos


CATALOGO_PREMISSAS = [
    "A Herdeira Humilhada | Esposa desprezada compra a empresa do ex-marido na hora do divórcio",
    "O Segredo do Testamento | Filho bastardo assume o império da família após morte misteriosa",
    "A Irmã Gêmea Bilionária | Gêmea desaparecida volta depois de dez anos para cobrar vingança",
    "Divórcio por Contrato | Casamento de fachada entre rivais vira guerra de poder",
    "A Secretária Infiltrada | Assistente descobre desvio bilionário e derruba o próprio CEO",
    "O Médico Renegado | Cirurgião expulso do hospital salva a vida do dono do conselho",
    "A Filha da Empregada | Jovem humilhada na mansão descobre que é a única herdeira",
    "O Leilão Proibido | Colecionadora arremata o dossiê que incrimina toda a diretoria",
    "Justiça no Tribunal | Juiz incorruptível enfrenta o próprio irmão no maior caso do país",
    "A Dívida de Tóquio | Executiva brasileira enfrenta o cartel financeiro asiático por uma ilha",
    "O Cofre da Presidência | Gravação secreta no cofre revela quem mandou sabotar a empresa",
    "Herança Congelada | Advogada bloqueia bilhões dos sócios traidores em tempo real",
    "A Volta da Sócia | Sócia dada como morta aparece ao vivo durante a reunião de acionistas",
    "O Falso Motorista | Bilionário disfarçado testa a lealdade da noiva antes do casamento",
    "A Troca na Maternidade | Duas mulheres descobrem na fase adulta que tiveram suas vidas trocadas",
    "Império em Chamas | Jornalista revela esquema oculto que derruba três bancos em um dia",
    "O Contrato de Ouro | Estagiária humilhada se revela acionista majoritária oculta do grupo",
    "A Última Assinatura | Sócios tentam roubar patente milionária antes da abertura da bolsa",
]


def listar_novelas_prontas(base_out_dir):
    """Lista todas as novelas e temporadas prontas em disco com contagem de episódios."""
    itens = []
    if not base_out_dir or not os.path.isdir(base_out_dir):
        return itens

    for entry in sorted(os.listdir(base_out_dir)):
        full = os.path.join(base_out_dir, entry)
        if not os.path.isdir(full):
            continue
        m_anim = re.fullmatch(r"temporada_(\d+)_animada", entry)
        if m_anim:
            mp4s = [f for f in os.listdir(full) if f.lower().endswith(".mp4")]
            if mp4s:
                itens.append({
                    "novela": "A Vingança de Helena (2D Animada)",
                    "temporada": int(m_anim.group(1)),
                    "qtd_eps": len(mp4s),
                    "pasta": full,
                })
            continue
        m_legado = re.fullmatch(r"temporada_(\d+)", entry)
        if m_legado:
            mp4s = [f for f in os.listdir(full) if f.lower().endswith(".mp4")]
            if mp4s:
                itens.append({
                    "novela": "A Vingança de Helena",
                    "temporada": int(m_legado.group(1)),
                    "qtd_eps": len(mp4s),
                    "pasta": full,
                })
            continue

        # Subpasta de novela (<slug>/temporada_XX)
        novela_nome = entry.replace("_", " ").title()
        rot_path = os.path.join(full, "roteiro.json")
        if os.path.isfile(rot_path):
            try:
                with open(rot_path, encoding="utf-8") as rf:
                    dados = json.load(rf)
                if dados.get("nome"):
                    novela_nome = str(dados["nome"])
            except Exception:
                pass
        for sub in sorted(os.listdir(full)):
            sub_full = os.path.join(full, sub)
            m_sub = re.fullmatch(r"temporada_(\d+)", sub)
            if m_sub and os.path.isdir(sub_full):
                mp4s = [f for f in os.listdir(sub_full) if f.lower().endswith(".mp4")]
                if mp4s:
                    itens.append({
                        "novela": novela_nome,
                        "temporada": int(m_sub.group(1)),
                        "qtd_eps": len(mp4s),
                        "pasta": sub_full,
                    })

    itens.sort(key=lambda x: (x["novela"].lower(), x["temporada"]))
    return itens


def sugerir_historias_ineditas(base_out_dir, qtd=8):
    """Retorna sugestões inéditas ainda não produzidas na pasta base_out_dir."""
    prontas = listar_novelas_prontas(base_out_dir)
    existentes_slugs = {_slugify(it["novela"]) for it in prontas}
    candidatas = [
        item for item in CATALOGO_PREMISSAS
        if _slugify(item.split("|", 1)[0].strip()) not in existentes_slugs
    ]
    if not candidatas:
        candidatas = list(CATALOGO_PREMISSAS)
    random.shuffle(candidatas)
    return candidatas[: max(1, min(int(qtd), len(candidatas)))]
