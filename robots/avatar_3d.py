#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==============================================================================
   MOTOR DE AVATAR 3D REALISTA EM PRODUÇÃO (CORPO + MÃOS + EXPRESSÕES)
==============================================================================
Recursos integrados aos vídeos 16:9 e Shorts 9:16:
  1. 6 Poses 3D estilo MetaHuman (cintura para cima, mãos expressivas):
       - `neutro`     : postura firme e confiante
       - `explicando` : gestualizando com as duas mãos abertas
       - `apontando`  : apontando para o espectador (alerta / dado / atenção)
       - `suspense`   : mãos unidas próximas ao queixo (mistério / investigação)
       - `surpreso`   : expressão de espanto + mãos abertas ("uau!")
       - `cta`        : sorriso caloroso + polegar positivo (fechamento / inscrição)
  2. Chroma-key de estúdio (#00FF00) com despill anti-halo verde e cache em disco
     (`assets/avatar_3d/_rgba_cache/`) + rim-light temático dinâmico por canal.
  3. Transições suaves (crossfade smoothstep de 0.45s) guiadas pelo contexto real
     da fala (`selecionar_pose_semantica`) com tempo mínimo de permanência (2.2s).
  4. Animação orgânica contínua em tempo real (< 1 ms/quadro no Core i5-1135G7):
       - Respiração + micro-balanço 2.5D + aceno de cabeça guiado pela energia vocal
       - Articulação labial com máscara elíptica suavizada e sombra interna da boca
       - Piscada natural sincronizada atrás dos óculos
==============================================================================
"""
from __future__ import annotations

import math
import os
import re
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT_DIR = Path(__file__).resolve().parent.parent
ASSETS_3D_DIR = ROOT_DIR / "assets" / "avatar_3d"
PROTO_POSES_DIR = ROOT_DIR / "avatar_3d_prototipo" / "poses"
RGBA_CACHE_DIR = ASSETS_3D_DIR / "_rgba_cache"

# Recorta apenas a margem verde vazia acima da cabeça (y=0..46), mantendo 100% dos braços/mãos/cintura (896x1154)
_TOP_CROP_PX = 46

# Mapeamento oficial de poses + âncoras faciais calibradas pós-recorte (eye_y_frac, mouth_y_frac)
POSE_FILES: dict[str, str] = {
    "neutro": "pose_neutro_3d.png",
    "explicando": "pose_explicando_maos_3d.png",
    "apontando": "pose_apontando_impacto_3d.png",
    "suspense": "pose_suspense_3d.png",
    "surpreso": "pose_surpreso_choque_3d.png",
    "cta": "pose_celebrando_cta_3d.png",
    "rindo_carisma": "pose_rindo_carisma_3d.png",
    "pensativo_ideia": "pose_pensativo_ideia_3d.png",
    "epico_impacto": "pose_epico_impacto_3d.png",
    "olhando_tela": "pose_olhando_tela_3d.png",
    "segredo_proximo": "pose_segredo_proximo_3d.png",
    "comemorando_vitoria": "pose_comemorando_vitoria_3d.png",
    "serio_falando": "pose_serio_falando_3d.png",
    "explicando_serio": "pose_explicando_serio_3d.png",
    "analise_tela_serio": "pose_analise_tela_serio_3d.png",
    "alerta_firme": "pose_alerta_firme_3d.png",
    "reflexivo_serio": "pose_reflexivo_serio_3d.png",
}

POSE_LANDMARKS: dict[str, tuple[float, float]] = {
    "neutro": (0.155, 0.244),
    "explicando": (0.155, 0.244),
    "apontando": (0.152, 0.254),
    "suspense": (0.177, 0.258),
    "surpreso": (0.151, 0.253),
    "cta": (0.155, 0.244),
    "rindo_carisma": (0.155, 0.254),
    "pensativo_ideia": (0.151, 0.254),
    "epico_impacto": (0.152, 0.255),
    "olhando_tela": (0.155, 0.244),
    "segredo_proximo": (0.176, 0.268),
    "comemorando_vitoria": (0.153, 0.250),
    "serio_falando": (0.162, 0.255),
    "explicando_serio": (0.156, 0.249),
    "analise_tela_serio": (0.162, 0.256),
    "alerta_firme": (0.172, 0.268),
    "reflexivo_serio": (0.171, 0.268),
}

# Rig facial medido nos PNGs pós-corte superior (896x1154):
# (eye_lx, eye_rx, eye_y, mouth_cx, mouth_y_seam, mouth_y_bot, mouth_rw, native_cav)
POSE_FACE_RIG: dict[str, tuple[float, float, float, float, float, float, float, float]] = {
    "neutro": (0.446, 0.564, 0.154, 0.504, 0.239, 0.253, 0.068, 0.00),
    "explicando": (0.446, 0.564, 0.154, 0.504, 0.239, 0.253, 0.068, 0.00),
    "cta": (0.446, 0.564, 0.154, 0.504, 0.239, 0.253, 0.068, 0.00),
    "olhando_tela": (0.446, 0.564, 0.154, 0.504, 0.239, 0.253, 0.068, 0.00),
    "pensativo_ideia": (0.446, 0.564, 0.154, 0.504, 0.239, 0.256, 0.069, 0.04),
    "rindo_carisma": (0.446, 0.564, 0.154, 0.504, 0.239, 0.260, 0.071, 0.08),
    "surpreso": (0.446, 0.564, 0.153, 0.502, 0.241, 0.261, 0.065, 0.22),
    "epico_impacto": (0.442, 0.560, 0.154, 0.500, 0.244, 0.265, 0.061, 0.26),
    "apontando": (0.446, 0.564, 0.154, 0.502, 0.242, 0.268, 0.065, 0.30),
    "suspense": (0.446, 0.564, 0.177, 0.504, 0.273, 0.278, 0.058, 0.00),
    "segredo_proximo": (0.474, 0.592, 0.179, 0.530, 0.275, 0.280, 0.062, 0.00),
    "comemorando_vitoria": (0.446, 0.564, 0.154, 0.504, 0.239, 0.255, 0.068, 0.04),
    "serio_falando": (0.448, 0.562, 0.162, 0.505, 0.252, 0.257, 0.060, 0.00),
    "explicando_serio": (0.448, 0.562, 0.156, 0.504, 0.246, 0.251, 0.060, 0.00),
    "analise_tela_serio": (0.402, 0.506, 0.162, 0.446, 0.253, 0.258, 0.049, 0.00),
    "alerta_firme": (0.448, 0.562, 0.172, 0.504, 0.265, 0.270, 0.059, 0.00),
    "reflexivo_serio": (0.448, 0.562, 0.171, 0.504, 0.265, 0.270, 0.059, 0.00),
}

# Centroides anatômicos medidos das mãos/antebraços (lx, ly, rx, ry) para morphing contínuo sem mãos fantasmas
POSE_ARM_RIG: dict[str, tuple[float, float, float, float]] = {
    "neutro": (0.433, 0.872, 0.575, 0.859),
    "explicando": (0.313, 0.770, 0.697, 0.776),
    "apontando": (0.339, 0.604, 0.731, 0.795),
    "suspense": (0.325, 0.757, 0.540, 0.750),
    "surpreso": (0.259, 0.640, 0.730, 0.625),
    "cta": (0.377, 0.676, 0.700, 0.880),
    "rindo_carisma": (0.361, 0.673, 0.602, 0.868),
    "pensativo_ideia": (0.214, 0.444, 0.689, 0.807),
    "epico_impacto": (0.181, 0.756, 0.839, 0.769),
    "olhando_tela": (0.421, 0.856, 0.754, 0.750),
    "segredo_proximo": (0.413, 0.586, 0.580, 0.841),
    "comemorando_vitoria": (0.361, 0.673, 0.602, 0.867),
    "serio_falando": (0.476, 0.773, 0.600, 0.831),
    "explicando_serio": (0.291, 0.699, 0.700, 0.702),
    "analise_tela_serio": (0.158, 0.457, 0.607, 0.874),
    "alerta_firme": (0.266, 0.540, 0.700, 0.880),
    "reflexivo_serio": (0.323, 0.761, 0.581, 0.750),
}

_RE_CTA = re.compile(
    r"\b(inscrev[ae]-?se|se inscrev|ativa o sino|sininho|curt[ae]|deixa o like|"
    r"comenta|compartilh|pr[óo]ximo v[íi]deo|dossi[êe] conclu[íi]do|subscribe|"
    r"follow|like and|nos vemos|at[ée] o pr[óo]ximo|vem comigo|clique abaixo)\b",
    re.IGNORECASE,
)
_RE_OLHANDO_TELA = re.compile(
    r"\b(olh[ae]\s+na\s+tela|olh[ae]\s+ess[ea]|veja\s+ess[ea]|mostra\s+na\s+tela|veja\s+aqui|neste\s+v[íi]deo|"
    r"nessa\s+imagem|ness[ea]\s+gr[áa]fico|gr[áa]fico|diagrama|painel|nesta\s+cena|clipe|trailer|gameplay|"
    r"na\s+tela|tela\s+do|look\s+at\s+this|on\s+screen|watch\s+this)\b",
    re.IGNORECASE,
)
_RE_SEGREDO_PROXIMO = re.compile(
    r"\b(entre\s+n[óo]s|te\s+contar|ningu[ée]m\s+te\s+conta|bastidor|exclusiv[oa]|"
    r"confidencial|vazou|vazamento|segredo\s+interno|whisper|between\s+us|leaked|insider)\b",
    re.IGNORECASE,
)
_RE_VITORIA = re.compile(
    r"\b(vit[óo]ria|venceu|sucesso|conquist[ae]|incr[íi]vel|perfeit[oa]|"
    r"melhor\s+de\s+todos|campe[ãa]o|win|victory|amazing|brilliant)\b",
    re.IGNORECASE,
)
_RE_EPICO = re.compile(
    r"\b([ée]pic[oa]|hist[óo]ric[oa]|gigante|revolu[çc][ãa]o|mudou\s+tudo|muda\s+tudo|o\s+jogo\s+vira|"
    r"jogo\s+vira|nunca\s+antes|guerra|imp[ée]rio|domina[çc][ãa]o|colossal|lend[áa]ri[oa]|cl[íi]max|"
    r"epic|massive|historic|game\s+changer)\b",
    re.IGNORECASE,
)
_RE_SURPRESO = re.compile(
    r"\b(inacredit[áa]vel|absurd[oa]|imposs[íi]vel|choque|choca|chocante|bizarro|"
    r"surpreend|nunca viu|revela[çc]|explod|recorde|bilh[õo]es|milh[õo]es|"
    r"inesperad[oa]|insano|surreal|impressionante|omg|shocking|unbelievable|insane)\b",
    re.IGNORECASE,
)
_RE_RINDO = re.compile(
    r"\b(engra[çc]ad[oa]?|piada|rindo|haha|hehe|brincadeira|ir[ôo]nic[oa]|"
    r"estagi[áa]ri[oa]|pregui[çc]os[oa]|hil[áa]ri[oa]|funny|joke|hilarious|lustig|gracioso)\b",
    re.IGNORECASE,
)
_RE_ALERTA_SERIO = re.compile(
    r"\b(risco|riscos|perigo|erro|erros|trava|trav[ae]m|gastar|problema|problemas|cansa|"
    r"cuidado|alerta|aten[çc][ãa]o|mentira|armadilha|grave|s[ée]ri[oa]|crise|colapso|"
    r"guerra|crime|proibid[oa]|fracasso|preju[íi]zo|acaba|acabou|fim\s+d[oa]|n[ãa]o\s+basta)\b",
    re.IGNORECASE,
)
_RE_POSITIVO = re.compile(
    r"\b(bem-vindo|parab[ée]ns|sucesso|conquista|vit[óo]ria|solu[çc][ãa]o\s+perfeita|maravilhos[oa]|[óo]tim[oa]|excelente)\b",
    re.IGNORECASE,
)
_RE_IDEIA = re.compile(
    r"\b(ideia|sacada|segredo\s+d[oa]|dica|truque|pense\s+nisso|pense\s+n[oa]|imagine|imagina|sabia\s+que|"
    r"qual\s+a\s+diferen[çc]a|j[áa]\s+testou|solu[çc][ãa]o|estrat[ée]gia|genial|smart|genius|trick|hack|insight)\b",
    re.IGNORECASE,
)
_RE_SUSPENSE = re.compile(
    r"\b(mist[ée]r|segred[oa]|ocult[oa]|escondid[oa]|sombri[oa]|ningu[ée]m sabe|"
    r"estranh[oa]|suspeit[oa]|investiga|conspira|sumi|desaparec|enigma|ocult|"
    r"assustador[a]?|perigo|risco|cuidado|armadilha|alerta|crime|assalto|roubo|pol[íi]cia|persegui|"
    r"secret|mystery|hidden|dark)\b",
    re.IGNORECASE,
)
_RE_APONTANDO = re.compile(
    r"\b(aten[çc][ãa]o|olha isso|olha s[óo]|veja bem|fato|"
    r"prova|dado|verdade|exatamente|descubra|entenda agora|foco|look|warning|fact)\b",
    re.IGNORECASE,
)
_RE_EXPLICANDO = re.compile(
    r"\b(porque|por que|como funciona|acontece|motivo|hist[óo]ria|sistema|efeito|"
    r"an[áa]lis|detalh|entender|explica|c[ée]rebro|dopamina|psicologia|f[íi]sica|gr[áa]fico)\b",
    re.IGNORECASE,
)

# Caches em RAM para rodar em <1ms/quadro no Core i5-1135G7
_MEM_BASE_BGRA: dict[str, np.ndarray] = {}
_MEM_SCALED_RIM: dict[tuple[str, int, int, int, int, str], np.ndarray] = {}
_MEM_FRAME_CACHE: dict[tuple, Image.Image] = {}
_BUSTO_3D_CACHE: dict[tuple, Image.Image] = {}

# Catálogo de Figurinos 3D Dinâmicos (Troca de Roupas por Canal e Contexto Psicológico):
# Preserva 100% as sombras, dobras 3D e textura do tecido da camiseta original via Luminance-Preserving Albedo Shader!
FIGURINOS_3D_CATALOGO: dict[str, dict] = {
    "branco_estudio": {
        "nome": "Branco Estúdio Clássico",
        "rgb": (245.0, 247.0, 250.0),
        "strength": 0.0,
        "gamma": 1.0,
    },
    "azul_marinho_executivo": {
        "nome": "Azul Marinho Executivo Tech",
        "rgb": (28.0, 56.0, 108.0),
        "strength": 0.88,
        "gamma": 1.08,
    },
    "preto_obsidian": {
        "nome": "Preto Obsidian Carbon (Investigativo / Mistério)",
        "rgb": (26.0, 30.0, 38.0),
        "strength": 0.90,
        "gamma": 1.14,
    },
    "carmesim_imperial": {
        "nome": "Carmesim Imperial (Inside Hidden Tech / Urgência)",
        "rgb": (118.0, 24.0, 38.0),
        "strength": 0.88,
        "gamma": 1.08,
    },
    "roxo_vice_neon": {
        "nome": "Roxo Vice City Noturno (Dossiês GTA 6)",
        "rgb": (64.0, 22.0, 96.0),
        "strength": 0.88,
        "gamma": 1.08,
    },
    "ardosia_documental": {
        "nome": "Cinza Ardósia Documental (Geheime Geschichte)",
        "rgb": (42.0, 56.0, 76.0),
        "strength": 0.88,
        "gamma": 1.10,
    },
    "verde_esmeralda_tech": {
        "nome": "Verde Esmeralda Cyber (Finanças / Inovação / Sucesso)",
        "rgb": (22.0, 78.0, 64.0),
        "strength": 0.86,
        "gamma": 1.08,
    },
}


def escolher_figurino_contextual(texto_contexto: str = "", canal_id: str = "") -> str:
    """
    Seleciona automaticamente a roupa ideal do personagem conforme o canal e o tema/contexto do vídeo,
    usando a psicologia das cores no vestuário para maximizar autoridade, carisma e retenção visual.
    Aceita override explícito via `VIDEO_MAKER_AVATAR_OUTFIT`.
    """
    override = (os.environ.get("VIDEO_MAKER_AVATAR_OUTFIT") or "").strip().lower()
    if override in FIGURINOS_3D_CATALOGO:
        return override

    cid = (canal_id or os.environ.get("VIDEO_MAKER_CHANNEL") or "jhonatan-satiro").strip().lower()
    txt = f"{os.environ.get('VIDEO_MAKER_TOPIC', '')} {texto_contexto or ''}".lower()

    if cid == "dossies-gta-6" or "gta" in cid:
        if re.search(r"\b(cartel|m[áa]fia|sombri[oa]|submundo|ocult[oa])\b", txt):
            return "preto_obsidian"
        return "roxo_vice_neon"

    if cid == "inside-hidden-tech" or ("inside" in cid and "tech" in cid):
        if re.search(r"\b(classified|dark\s+web|hack|cyber\s+attack|shadow|pentagon|black\s+budget)\b", txt):
            return "preto_obsidian"
        return "carmesim_imperial"

    if cid == "geheime-verborgene-geschichte" or "geheime" in cid:
        if re.search(r"\b(schatten|verschw[öo]rung|dunkel|untergrund|verboten)\b", txt):
            return "preto_obsidian"
        return "ardosia_documental"

    # Canal principal @jhonatan.satiro (ou geral): adapta o figurino ao tom psicológico do vídeo!
    if re.search(r"\b(segredo|oculto|hacker|ataque|golpe|perigo|alerta|sombrio|proibido|crime|deep\s*web)\b", txt):
        return "preto_obsidian"
    if re.search(r"\b(urgente|guerra|colapso|crise|bomba|choque|perdeu|bilh[õo]es\s+em\s+risco)\b", txt):
        return "carmesim_imperial"
    if re.search(r"\b(dinheiro|lucro|mercado|nvidia|investimento|oportunidade|futuro|revolu[çc][ãa]o|sucesso)\b", txt):
        return "verde_esmeralda_tech"
    if re.search(r"\b(ia|intelig[êe]ncia\s+artificial|openai|gemini|claude|chip|gpu|rob[ôo]|agente|tecnologia)\b", txt):
        return "azul_marinho_executivo"
    return "branco_estudio"


def _aplicar_figurino_3d_bgra(scaled_bgra: np.ndarray, outfit_id: str) -> np.ndarray:
    """
    Shader PBR de Troca de Roupa 3D com Preservação de Luminância e Dobras:
      - Isola cirurgicamente o tecido neutro da camiseta (baixa saturação HSV + máscara espacial do tronco y > 0.37)
      - Protege 100% a pele (mãos, braços, pescoço e rosto possuem saturação quente e matiz de pele)
      - Preserva todas as dobras, costuras, oclusão de ambiente e iluminação especular 3D!
    """
    cfg = FIGURINOS_3D_CATALOGO.get(outfit_id)
    if not cfg or float(cfg.get("strength", 0.0)) <= 0.01:
        return scaled_bgra

    h, w = scaled_bgra.shape[:2]
    b = scaled_bgra[:, :, 0].astype(np.float32)
    g = scaled_bgra[:, :, 1].astype(np.float32)
    r = scaled_bgra[:, :, 2].astype(np.float32)
    a = scaled_bgra[:, :, 3].astype(np.float32) / 255.0

    max_c = np.maximum(np.maximum(r, g), b)
    min_c = np.minimum(np.minimum(r, g), b)
    delta = max_c - min_c
    sat = delta / np.maximum(1.0, max_c)
    # Pele humana tem r > g > b com excesso cálido (r - b) alto; tecido branco/cinza da camiseta é acromático
    warm_skin = np.maximum(0.0, (r - b) - 18.0) + np.maximum(0.0, (r - g) - 10.0)
    fabric_chroma = np.clip((0.17 - sat) / 0.10, 0.0, 1.0) * np.clip((22.0 - warm_skin) / 14.0, 0.0, 1.0)
    fabric_luma = np.clip((max_c - 68.0) / 55.0, 0.0, 1.0)

    yg = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    torso_y = np.clip((yg - 0.365) / 0.045, 0.0, 1.0)

    mask = (fabric_chroma * fabric_luma * torso_y * (a > 0.25).astype(np.float32)).astype(np.float32)
    mask = cv2.GaussianBlur(mask, (7, 7), 1.6)

    # Luminância normalizada do tecido original para transferir 100% das dobras 3D e volume para a nova cor
    luma_norm = np.clip((0.299 * r + 0.587 * g + 0.114 * b) / 242.0, 0.0, 1.15)
    gamma = float(cfg.get("gamma", 1.08))
    shade = np.power(np.maximum(0.05, luma_norm), gamma)
    spec = np.power(np.clip((luma_norm - 0.78) / 0.28, 0.0, 1.0), 1.6) * 26.0

    tr, tg, tb = cfg["rgb"]
    new_r = np.clip(tr * shade + spec, 0.0, 255.0)
    new_g = np.clip(tg * shade + spec, 0.0, 255.0)
    new_b = np.clip(tb * shade + spec, 0.0, 255.0)

    w_m = mask * float(cfg["strength"])
    out = scaled_bgra.copy()
    out[:, :, 0] = np.clip(b * (1.0 - w_m) + new_b * w_m, 0.0, 255.0).astype(np.uint8)
    out[:, :, 1] = np.clip(g * (1.0 - w_m) + new_g * w_m, 0.0, 255.0).astype(np.uint8)
    out[:, :, 2] = np.clip(r * (1.0 - w_m) + new_r * w_m, 0.0, 255.0).astype(np.uint8)
    return out
_MOUTH_RIG_CACHE: dict[tuple, dict] = {}
_CLOSED_MOUTH_DONOR_CACHE: dict[int, tuple[np.ndarray, float, float, float]] = {}
_UPPER_TEETH_DONOR_CACHE: dict[int, tuple[np.ndarray, float, float, float, np.ndarray]] = {}
# Mapas de zona dos braços + punhos/dedos em cache: (xg, yg, wl, wr, fl, fr)
_ZONE_MASK_CACHE: dict[tuple[int, int], tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]] = {}
# Mapas de desacoplamento cervical e expansão torácica em cache: (xg_h, yg_h, w_head, w_chest)
_HEAD_NECK_MASK_CACHE: dict[tuple[int, int], tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]] = {}
# Mapa psico-comportamental de olhar e linguagem corporal para os 8 estados de psicologia_avancada
_PSICO_OLHAR_CORPO: dict[str, dict[str, float]] = {
    "gancho_choque": {
        "eye_lock": 0.92, "brow_bias": 0.24, "tilt_bias": 0.05,
        "lean_bias": 0.014, "nod_bias": 0.14, "warm_bias": 0.08,
    },
    "tensao_misterio": {
        "eye_lock": 0.85, "brow_bias": -0.05, "tilt_bias": -0.22,
        "lean_bias": 0.012, "nod_bias": 0.04, "warm_bias": 0.00,
    },
    "revelacao_dopamina": {
        "eye_lock": 0.45, "brow_bias": 0.22, "tilt_bias": 0.14,
        "lean_bias": 0.009, "nod_bias": 0.22, "warm_bias": 0.20,
    },
    "autoridade_ciencia": {
        "eye_lock": 0.78, "brow_bias": 0.04, "tilt_bias": 0.00,
        "lean_bias": 0.003, "nod_bias": 0.16, "warm_bias": 0.04,
    },
    "empatia_conexao": {
        "eye_lock": 0.65, "brow_bias": 0.12, "tilt_bias": 0.34,
        "lean_bias": 0.010, "nod_bias": 0.18, "warm_bias": 0.22,
    },
    "alerta_urgencia": {
        "eye_lock": 0.95, "brow_bias": -0.04, "tilt_bias": -0.14,
        "lean_bias": 0.013, "nod_bias": 0.24, "warm_bias": 0.02,
    },
    "climax_epico": {
        "eye_lock": 0.72, "brow_bias": 0.25, "tilt_bias": 0.10,
        "lean_bias": 0.011, "nod_bias": 0.25, "warm_bias": 0.18,
    },
    "ponte_proximo": {
        "eye_lock": 0.88, "brow_bias": 0.16, "tilt_bias": 0.18,
        "lean_bias": 0.008, "nod_bias": 0.15, "warm_bias": 0.12,
    },
}
_KIN_STATE: dict[str, dict] = {}
_POSE_TRACKER: dict[str, dict] = {}
_DIR_POSES_CACHE: tuple[bool, Path | None] = (False, None)
_POSE_EXISTS_CACHE: dict[tuple[str, str], Path | None] = {}
_FEATHER_MASK_CACHE: dict[tuple, np.ndarray] = {}
_WARM_LUT_CACHE: dict[int, np.ndarray] = {}
_REMAP_BUF_CACHE: dict[tuple[str, int, int], tuple[np.ndarray, np.ndarray]] = {}
_EST_PSICO_CACHE: dict[tuple[str, int, bool], str] = {}
_PA_AV_MOD = None
_PA_AV_TRIED = False
_RUST_AV_TRIED = False
_RUST_HEAD_MAPS = None
_RUST_ARM_MAPS = None


def _obter_rust_av_maps():
    global _RUST_AV_TRIED, _RUST_HEAD_MAPS, _RUST_ARM_MAPS
    if _RUST_AV_TRIED:
        return _RUST_HEAD_MAPS, _RUST_ARM_MAPS
    _RUST_AV_TRIED = True
    try:
        try:
            from robots import native_rs as _NRS_AV
        except ImportError:
            import native_rs as _NRS_AV  # type: ignore
        if _NRS_AV.rust_v2_disponivel():
            _RUST_HEAD_MAPS = _NRS_AV.avatar_head_maps_into
            _RUST_ARM_MAPS = _NRS_AV.avatar_arm_maps_into
    except Exception:
        _RUST_HEAD_MAPS = None
        _RUST_ARM_MAPS = None
    return _RUST_HEAD_MAPS, _RUST_ARM_MAPS


def _obter_remap_bufs(tag: str, h: int, w: int) -> tuple[np.ndarray, np.ndarray]:
    key = (tag, int(h), int(w))
    buf = _REMAP_BUF_CACHE.get(key)
    if buf is None:
        if len(_REMAP_BUF_CACHE) >= 16:
            _REMAP_BUF_CACHE.clear()
        buf = (np.empty((h, w), dtype=np.float32), np.empty((h, w), dtype=np.float32))
        _REMAP_BUF_CACHE[key] = buf
    return buf


def _obter_mascara_elipse_suave(key: tuple, h: int, w: int, elipses: tuple[tuple[int, int, int, int], ...], ksize: tuple[int, int], sigma: float, gain: float) -> np.ndarray:
    m = _FEATHER_MASK_CACHE.get(key)
    if m is not None:
        return m
    arr = np.zeros((h, w), dtype=np.float32)
    for cx, cy, rx, ry in elipses:
        cv2.ellipse(arr, (cx, cy), (rx, ry), 0, 0, 360, 1.0, -1)
    arr = cv2.GaussianBlur(arr, ksize, sigma) * float(gain)
    if len(_FEATHER_MASK_CACHE) >= 64:
        _FEATHER_MASK_CACHE.clear()
    _FEATHER_MASK_CACHE[key] = arr
    return arr


def _obter_warm_lut(warm_k: float) -> np.ndarray:
    q = max(1, min(80, int(round(warm_k * 1000.0))))
    lut = _WARM_LUT_CACHE.get(q)
    if lut is not None:
        return lut
    wk = q / 1000.0
    idx = np.arange(256, dtype=np.float32)
    lut = np.empty((1, 256, 3), dtype=np.uint8)
    lut[0, :, 0] = np.clip(idx * (1.0 + wk * 0.35), 0, 255).astype(np.uint8)
    lut[0, :, 1] = np.clip(idx * (1.0 + wk * 0.80), 0, 255).astype(np.uint8)
    lut[0, :, 2] = np.clip(idx * (1.0 + wk), 0, 255).astype(np.uint8)
    if len(_WARM_LUT_CACHE) >= 96:
        _WARM_LUT_CACHE.clear()
    _WARM_LUT_CACHE[q] = lut
    return lut


def _dir_poses_ativo() -> Path | None:
    global _DIR_POSES_CACHE
    if _DIR_POSES_CACHE[0]:
        return _DIR_POSES_CACHE[1]
    res: Path | None = None
    if (ASSETS_3D_DIR / POSE_FILES["neutro"]).exists():
        res = ASSETS_3D_DIR
    elif (PROTO_POSES_DIR / POSE_FILES["neutro"]).exists():
        res = PROTO_POSES_DIR
    _DIR_POSES_CACHE = (True, res)
    return res


def avatar_3d_disponivel() -> bool:
    """Retorna True se o modo avatar 3D estiver habilitado e os assets existirem."""
    if os.environ.get("VIDEO_MAKER_AVATAR_3D", "1").strip().lower() in ("0", "false", "no", "off"):
        return False
    return _dir_poses_ativo() is not None


def _chroma_verde_para_rgba(img_path: Path, cache_version: str = "v3") -> np.ndarray:
    """
    Remove fundo verde estúdio (#00FF00) com proteção de interior (zero vazamento em camiseta/pele),
    despill anti-halo e cache RGBA em disco (`assets/avatar_3d/_rgba_cache/`).
    """
    RGBA_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_path = RGBA_CACHE_DIR / f"{img_path.stem}_{cache_version}.png"
    try:
        if cache_path.exists() and cache_path.stat().st_mtime >= img_path.stat().st_mtime:
            cached = cv2.imread(str(cache_path), cv2.IMREAD_UNCHANGED)
            if cached is not None and cached.ndim == 3 and cached.shape[2] == 4:
                return cached
    except Exception:
        pass

    bgr = cv2.imread(str(img_path), cv2.IMREAD_COLOR)
    if bgr is None:
        raise FileNotFoundError(f"Pose 3D não encontrada: {img_path}")

    if bgr.shape[0] > (_TOP_CROP_PX + 200):
        bgr = bgr[_TOP_CROP_PX:, :, :]

    b = bgr[:, :, 0].astype(np.float32)
    g = bgr[:, :, 1].astype(np.float32)
    r = bgr[:, :, 2].astype(np.float32)

    max_rb = np.maximum(r, b)
    green_excess = g - max_rb

    # Só considera fundo o verde real de estúdio; preserva dobras claras/sombreadas da camiseta
    alpha = np.clip(1.0 - (green_excess - 32.0) / 56.0, 0.0, 1.0)
    alpha = cv2.GaussianBlur(alpha, (3, 3), 0.7)
    alpha[alpha < 0.05] = 0.0
    alpha[alpha > 0.94] = 1.0

    # Preenche qualquer pocket interno não-verde cercado pela silhueta sólida (camiseta/pele 100% opacas)
    mask_u8 = (alpha >= 0.70).astype(np.uint8)
    inv = (1 - mask_u8).copy()
    fh, fw = inv.shape
    ff_mask = np.zeros((fh + 2, fw + 2), dtype=np.uint8)
    for sx, sy in ((0, 0), (fw - 1, 0), (0, fh // 2), (fw - 1, fh // 2)):
        if inv[sy, sx] > 0:
            cv2.floodFill(inv, ff_mask, (sx, sy), 2)
    interior_hole = (inv == 1) & (green_excess < 68.0)
    alpha[interior_hole] = 1.0

    # Despill apenas próximo às bordas/regiões realmente verdes para não tingir a camiseta branca
    edge_band = (alpha < 0.99) | (green_excess > 22.0)
    spill = np.where(edge_band, np.maximum(0.0, green_excess), 0.0)
    g_clean = np.clip(g - spill * 0.88, 0.0, 255.0)
    r_clean = np.clip(r + spill * 0.12, 0.0, 255.0)
    b_clean = np.clip(b + spill * 0.14, 0.0, 255.0)

    bgra = np.dstack([
        b_clean.astype(np.uint8),
        g_clean.astype(np.uint8),
        r_clean.astype(np.uint8),
        (alpha * 255.0).astype(np.uint8),
    ])
    try:
        cv2.imwrite(str(cache_path), bgra)
    except Exception:
        pass
    return bgra


def _estilizar_pose_bgra(
    scaled_bgra: np.ndarray,
    r_key: tuple[int, int, int] = (34, 211, 238),
    usar_rim: bool = True,
    usar_sombra: bool = True,
) -> np.ndarray:
    """Aplica rim-light duplo de estúdio, sombra opcional e saída uint8 BGRA sem duplicar código."""
    scaled = scaled_bgra.astype(np.float32) if scaled_bgra.dtype != np.float32 else scaled_bgra
    h_out, nw = scaled.shape[:2]
    alpha_n = np.clip(scaled[:, :, 3] / 255.0, 0.0, 1.0)

    if usar_rim:
        sil_u8 = (alpha_n >= 0.55).astype(np.uint8) * 255
        edge = cv2.Canny(sil_u8, 80, 180).astype(np.float32) / 255.0
        edge_blur = cv2.GaussianBlur(edge, (7, 7), 2.0) * alpha_n
        top_w = np.linspace(1.0, 0.15, h_out, dtype=np.float32)[:, None]
        rim_c = edge_blur * 0.42
        key_c = edge_blur * top_w * 0.16
        fg_b = np.clip(scaled[:, :, 0] + rim_c * r_key[2] + key_c * 215.0, 0, 255)
        fg_g = np.clip(scaled[:, :, 1] + rim_c * r_key[1] + key_c * 240.0, 0, 255)
        fg_r = np.clip(scaled[:, :, 2] + rim_c * r_key[0] + key_c * 255.0, 0, 255)
    else:
        fg_b, fg_g, fg_r = scaled[:, :, 0], scaled[:, :, 1], scaled[:, :, 2]

    if usar_sombra:
        ox, oy = max(3, int(round(nw * 0.012))), max(3, int(round(h_out * 0.011)))
        sh_alpha = np.zeros((h_out, nw), dtype=np.float32)
        sh_alpha[oy:, ox:] = alpha_n[: h_out - oy, : nw - ox]
        sh_alpha = cv2.GaussianBlur(sh_alpha, (15, 15), 4.5) * 0.42
        inv_fg = 1.0 - alpha_n
        out_a = alpha_n + sh_alpha * inv_fg
        denom = np.maximum(1e-5, out_a)
        sh_coeff = sh_alpha * inv_fg
        out_b = np.clip((fg_b * alpha_n + 22.0 * sh_coeff) / denom, 0, 255)
        out_g = np.clip((fg_g * alpha_n + 12.0 * sh_coeff) / denom, 0, 255)
        out_r = np.clip((fg_r * alpha_n + 8.0 * sh_coeff) / denom, 0, 255)
    else:
        out_a, out_b, out_g, out_r = alpha_n, fg_b, fg_g, fg_r

    return np.dstack([
        np.clip(out_b, 0, 255).astype(np.uint8),
        np.clip(out_g, 0, 255).astype(np.uint8),
        np.clip(out_r, 0, 255).astype(np.uint8),
        np.clip(out_a * 255.0, 0, 255).astype(np.uint8),
    ])


def _carregar_pose_rgba(
    pose_id: str,
    rim_rgb: tuple[int, int, int] = (34, 211, 238),
    altura_saida: int = 540,
    outfit_id: str = "",
) -> np.ndarray | None:
    """Carrega pose RGBA pré-redimensionada para `altura_saida`, com figurino contextual e rim-light do canal em RAM."""
    base_dir = _dir_poses_ativo()
    if base_dir is None:
        return None

    pid = pose_id if pose_id in POSE_FILES else "neutro"
    out_id = outfit_id if outfit_id in FIGURINOS_3D_CATALOGO else escolher_figurino_contextual()
    r_key = (int(rim_rgb[0]), int(rim_rgb[1]), int(rim_rgb[2]))
    h_out = max(120, int(altura_saida))
    s_key = (pid, r_key[0], r_key[1], r_key[2], h_out, out_id)
    cached = _MEM_SCALED_RIM.get(s_key)
    if cached is not None:
        return cached

    p_ck = (str(base_dir), pid)
    if p_ck in _POSE_EXISTS_CACHE:
        fpath = _POSE_EXISTS_CACHE[p_ck]
        if fpath is None:
            pid = "neutro"
            fpath = _POSE_EXISTS_CACHE.get((str(base_dir), "neutro"))
    else:
        cand = base_dir / POSE_FILES[pid]
        if cand.exists():
            fpath = cand
            _POSE_EXISTS_CACHE[p_ck] = fpath
        else:
            _POSE_EXISTS_CACHE[p_ck] = None
            pid = "neutro"
            cand_n = base_dir / POSE_FILES["neutro"]
            fpath = cand_n if cand_n.exists() else None
            _POSE_EXISTS_CACHE[(str(base_dir), "neutro")] = fpath
    if fpath is None:
        return None
    s_key = (pid, r_key[0], r_key[1], r_key[2], h_out, out_id)
    cached = _MEM_SCALED_RIM.get(s_key)
    if cached is not None:
        return cached

    base_bgra = _MEM_BASE_BGRA.get(pid)
    if base_bgra is None:
        base_bgra = _chroma_verde_para_rgba(fpath)
        _MEM_BASE_BGRA[pid] = base_bgra

    bh, bw = base_bgra.shape[:2]
    nw = max(64, int(round(bw * (h_out / float(max(1, bh))))))
    interp = cv2.INTER_AREA if h_out < bh else cv2.INTER_LINEAR
    scaled = cv2.resize(base_bgra, (nw, h_out), interpolation=interp)
    dressed = _aplicar_figurino_3d_bgra(scaled, out_id)
    out = _estilizar_pose_bgra(dressed, r_key=r_key, usar_rim=True, usar_sombra=True)

    if len(_MEM_SCALED_RIM) >= 96:
        _MEM_SCALED_RIM.clear()
    _MEM_SCALED_RIM[s_key] = out
    return out


def extrair_frase_ativa(
    word_timings: list[dict] | None,
    audio_t: float,
    texto_fallback: str = "",
) -> str:
    """Retorna apenas as palavras ativas na janela [audio_t - 0.55, audio_t + 1.85] (sem vazar final da cena)."""
    if word_timings is None:
        return str(texto_fallback or "")
    if not word_timings or audio_t < 0.0:
        return ""
    w0 = float(audio_t) - 0.55
    w1 = float(audio_t) + 1.85
    ativas: list[str] = []
    for wt in word_timings:
        st = float(wt.get("start", 0.0))
        en = float(wt.get("end", st))
        if en >= w0 and st <= w1:
            p = str(wt.get("word") or "").strip()
            if p:
                ativas.append(p)
    return " ".join(ativas)


def selecionar_pose_semantica(
    texto_cena: str,
    t_sec: float,
    bloco_tipo: str = "",
    scene_idx: int = 0,
    media_kind: str = "",
    v_energy: float = 0.5,
) -> str:
    """
    Escolhe pose humanizada estritamente guiada pelo tom real da frase, contexto e arquétipo
    psicológico do canal ativo (comunicação corporal e carisma sob medida por canal).
    """
    txt = str(texto_cena or "").strip()
    tipo = str(bloco_tipo or "").strip().lower()
    mk = str(media_kind or "").strip().lower()
    ve = float(v_energy)
    cid = str(os.environ.get("VIDEO_MAKER_CHANNEL") or "jhonatan-satiro").strip().lower()
    base_dir = _dir_poses_ativo()

    if not txt and ve < 0.07 and tipo not in ("cta", "outro", "fechamento"):
        cand = "serio_falando"
    elif tipo in ("cta", "outro", "fechamento") or _RE_CTA.search(txt):
        cand = "cta"
    elif _RE_ALERTA_SERIO.search(txt):
        cand = "apontando" if ("gta" in cid and int(scene_idx) % 2 == 0) else "alerta_firme"
    elif _RE_SEGREDO_PROXIMO.search(txt):
        cand = "segredo_proximo"
    elif _RE_SUSPENSE.search(txt):
        cand = "suspense"
    elif _RE_APONTANDO.search(txt):
        cand = "apontando" if ("gta" in cid or int(scene_idx) % 2 == 0) else "alerta_firme"
    elif _RE_VITORIA.search(txt):
        cand = "explicando_serio" if "geheime" in cid else "comemorando_vitoria"
    elif ("?" in txt) or _RE_IDEIA.search(txt):
        if "gta" in cid or cid == "jhonatan-satiro":
            cand = "pensativo_ideia" if (int(scene_idx) % 2 == 0) else "reflexivo_serio"
        else:
            cand = "reflexivo_serio"
    elif _RE_RINDO.search(txt):
        cand = "reflexivo_serio" if "geheime" in cid else "rindo_carisma"
    elif _RE_SURPRESO.search(txt):
        cand = "alerta_firme" if "geheime" in cid else "surpreso"
    elif _RE_EPICO.search(txt):
        cand = "epico_impacto"
    elif _RE_POSITIVO.search(txt):
        if "geheime" in cid:
            cand = "explicando_serio"
        else:
            cand = "rindo_carisma" if (int(scene_idx) % 3 == 0) else ("neutro" if (int(scene_idx) % 2 == 1) else "explicando")
    elif _RE_OLHANDO_TELA.search(txt) or (
        mk in ("dashboard_realtime", "print_x", "print_reddit", "card", "cartao", "video", "clipe") and ve >= 0.14
    ):
        if "gta" in cid and mk in ("video", "clipe"):
            cand = "olhando_tela" if (int(scene_idx) % 2 == 0) else "analise_tela_serio"
        else:
            cand = "explicando_serio" if (int(scene_idx) % 2 == 1) else "analise_tela_serio"
    else:
        if "geheime" in cid:
            cand = "reflexivo_serio" if (int(scene_idx) % 3 == 2) else ("serio_falando" if (int(scene_idx) % 2 == 1) else "explicando_serio")
        elif "inside" in cid and "tech" in cid:
            cand = "analise_tela_serio" if (int(scene_idx) % 3 == 2) else ("serio_falando" if (int(scene_idx) % 2 == 1) else "explicando_serio")
        elif "gta" in cid:
            cand = "explicando" if (int(scene_idx) % 3 == 0) else ("serio_falando" if (int(scene_idx) % 2 == 1) else "explicando_serio")
        else:
            cand = "explicando" if (int(scene_idx) % 4 == 2) else ("serio_falando" if (int(scene_idx) % 2 == 1) else "explicando_serio")

    if base_dir is not None and not (base_dir / POSE_FILES.get(cand, "")).exists():
        return "neutro"
    return cand


def _atualizar_transicao_pose(
    stream_tag: str,
    pose_desejada: str,
    t_sec: float,
    v_energy: float = 0.0,
    enfase: float = 0.0,
    fmt_916: bool = False,
) -> tuple[str, str, float]:
    """
    Suaviza trocas de pose acopladas a fronteiras naturais de frase ou picos de ênfase,
    com curva septic C3-contínua (-20t^7 + 70t^6 - 84t^5 + 35t^4) e cadência diferenciada:
      - Shorts (9:16): trocas mais ágeis e expressivas (min_hold 1.05s / 1.45s / 1.95s, trans_dur 0.52s)
      - Vídeos Longos (16:9): postura documental estável e autoritária (min_hold 1.40s / 1.95s / 2.65s, trans_dur 0.62s)
    """
    tr = _POSE_TRACKER.get(stream_tag)
    if tr is None or t_sec < float(tr["last_t"]) - 0.5 or t_sec < 0.08:
        tr = {
            "curr": pose_desejada,
            "prev": pose_desejada,
            "chg_t": -10.0,
            "last_t": float(t_sec),
            "last_ve": float(v_energy),
        }
        _POSE_TRACKER[stream_tag] = tr
        return pose_desejada, pose_desejada, 1.0

    prev_ve = float(tr.get("last_ve", v_energy))
    tr["last_ve"] = float(v_energy)
    tr["last_t"] = float(t_sec)
    curr = str(tr["curr"])
    if pose_desejada != curr:
        dur_desde_troca = t_sec - float(tr["chg_t"])
        prioridade = pose_desejada in (
            "cta", "alerta_firme", "rindo_carisma", "surpreso", "suspense",
            "epico_impacto", "comemorando_vitoria", "segredo_proximo",
        )
        # Detecta início de cláusula/frase ou pico de ênfase para trocar pose em momentos humanos naturais
        fronteira_fala = (prev_ve < 0.11 and float(v_energy) >= 0.16) or (float(enfase) >= 0.34)
        if fmt_916:
            min_hold = 1.05 if prioridade else (1.45 if fronteira_fala else 1.95)
        else:
            min_hold = 1.40 if prioridade else (1.95 if fronteira_fala else 2.65)
        if dur_desde_troca >= min_hold:
            tr["prev"] = curr
            tr["curr"] = pose_desejada
            tr["chg_t"] = float(t_sec)

    dt = max(0.0, t_sec - float(tr["chg_t"]))
    trans_dur = 0.52 if fmt_916 else 0.62
    if dt >= trans_dur or tr["prev"] == tr["curr"]:
        return str(tr["curr"]), str(tr["curr"]), 1.0
    lin = min(1.0, max(0.0, dt / trans_dur))
    # Curva Septic C3-contínua (velocidade, aceleração e jerk zero nos extremos = movimento ultra-humano)
    l4 = lin * lin * lin * lin
    smooth = l4 * (35.0 + lin * (-84.0 + lin * (70.0 - 20.0 * lin)))
    return str(tr["prev"]), str(tr["curr"]), float(smooth)


def _matriz_perspectiva_3d(
    w: int,
    h: int,
    yaw_deg: float,
    pitch_deg: float,
    roll_deg: float,
    scale: float,
    tx: float,
    ty: float,
) -> np.ndarray:
    """Calcula matriz homográfica 3D real em espaço focal de estúdio (R_z @ R_y @ R_x)."""
    px = w * 0.50
    py = h * 0.22
    f = max(120.0, 1.65 * float(w))

    yr = math.radians(yaw_deg)
    pr = math.radians(pitch_deg)
    rr = math.radians(roll_deg)

    cy, sy = math.cos(yr), math.sin(yr)
    cp, sp = math.cos(pr), math.sin(pr)
    cr, sr = math.cos(rr), math.sin(rr)

    Rx = np.array([[1.0, 0.0, 0.0], [0.0, cp, -sp], [0.0, sp, cp]], dtype=np.float64)
    Ry = np.array([[cy, 0.0, sy], [0.0, 1.0, 0.0], [-sy, 0.0, cy]], dtype=np.float64)
    Rz = np.array([[cr, -sr, 0.0], [sr, cr, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64)
    R = Rz @ Ry @ Rx

    s = float(scale)
    T0 = np.array([[1.0, 0.0, -px], [0.0, 1.0, -py], [0.0, 0.0, 1.0]], dtype=np.float64)
    M_rot = np.array([
        [s * R[0, 0], s * R[0, 1], 0.0],
        [s * R[1, 0], s * R[1, 1], 0.0],
        [s * R[2, 0] / f, s * R[2, 1] / f, 1.0],
    ], dtype=np.float64)
    T1 = np.array([[1.0, 0.0, px + float(tx)], [0.0, 1.0, py + float(ty)], [0.0, 0.0, 1.0]], dtype=np.float64)
    return (T1 @ M_rot @ T0).astype(np.float32)


def _obter_malha_boca_roi(
    ph: int,
    pw: int,
    mx_l: float,
    y_seam_l: float,
    y_bot_l: float,
    rw_l: float,
    scale_h: float,
) -> dict:
    """Pré-calcula campos parabólicos anatômicos curvos ao redor da boca para fechamento bilateral e abertura."""
    key = ("v6", ph, pw, round(mx_l, 1), round(y_seam_l, 1), round(y_bot_l, 1), round(rw_l, 1), round(scale_h, 2))
    cached = _MOUTH_RIG_CACHE.get(key)
    if cached is not None:
        return cached

    y_g, x_g = np.mgrid[0:ph, 0:pw].astype(np.float32)
    dx = (x_g - mx_l) / max(4.0, rw_l)
    arch = np.clip(1.0 - dx * dx, 0.0, 1.0).astype(np.float32)

    gap_c = max(0.0, float(y_bot_l - y_seam_l))
    y_corner = y_seam_l + 0.24 * gap_c
    y_upper_c = (y_corner - (y_corner - y_seam_l) * arch).astype(np.float32)
    y_lower_c = (y_corner + (y_bot_l - y_corner) * arch).astype(np.float32)
    y_meet_c = (y_corner + 0.12 * gap_c * arch).astype(np.float32)

    corner_x_field = (
        dx
        * np.exp(-((y_g - y_meet_c) / max(4.0, 0.58 * rw_l)) ** 2)
        * np.exp(-((x_g - mx_l) / max(6.0, 1.45 * rw_l)) ** 2)
    ).astype(np.float32)

    pull_up_mask = (arch * np.exp(-((np.maximum(0.0, y_g - y_meet_c)) / max(4.5, 13.0 * scale_h)) ** 2)).astype(np.float32)
    pull_down_mask = (arch * np.exp(-((np.maximum(0.0, y_meet_c - y_g)) / max(3.5, 9.5 * scale_h)) ** 2)).astype(np.float32)
    close_sigmoid = (1.0 / (1.0 + np.exp(-np.clip((y_g - y_meet_c) / max(0.65, 1.0 * scale_h), -18.0, 18.0)))).astype(np.float32)
    close_zone = (
        np.exp(-((y_g - y_meet_c) / max(5.0, max(12.0 * scale_h, gap_c * 1.15))) ** 2)
        * np.clip(arch * 1.55, 0.0, 1.0)
    ).astype(np.float32)
    seal_line = (np.exp(-((y_g - y_meet_c) / max(0.7, 1.35 * scale_h)) ** 2) * (arch ** 0.85)).astype(np.float32)

    o_fade = max(14.0, 38.0 * scale_h)
    y_o0 = y_lower_c - 0.8 * scale_h
    y_o1 = y_lower_c + 1.8 * scale_h
    w_open = (
        np.where(
            y_g < y_o0,
            0.0,
            np.where(
                y_g < y_o1,
                (y_g - y_o0) / np.maximum(1.0, y_o1 - y_o0),
                np.clip((y_o1 + o_fade - y_g) / o_fade, 0.0, 1.0),
            ),
        )
        * (arch ** 0.85)
    ).astype(np.float32)

    y_ch_start = y_lower_c + 1.5 * scale_h
    y_ch_end = np.maximum(y_o1 + 10.0, float(ph - 3))
    w_chin = (
        np.where(
            y_g < y_ch_start,
            0.0,
            np.sin(np.clip((y_g - y_ch_start) / np.maximum(4.0, y_ch_end - y_ch_start), 0.0, 1.0) * math.pi),
        )
        * np.exp(-((x_g - mx_l) / max(6.0, 1.40 * rw_l)) ** 2)
    ).astype(np.float32)

    upper_lift_w = (
        np.exp(-((y_g - (y_upper_c - 4.5 * scale_h)) / max(2.0, 6.5 * scale_h)) ** 2)
        * arch
        * np.where((y_g >= np.maximum(1.0, y_upper_c - 14.0 * scale_h)) & (y_g <= y_lower_c), 1.0, 0.0)
    ).astype(np.float32)

    rig_dict = {
        "x_g": x_g, "y_g": y_g, "arch": arch,
        "y_upper_c": y_upper_c, "y_lower_c": y_lower_c, "y_meet_c": y_meet_c,
        "gap_c": gap_c, "corner_x_field": corner_x_field,
        "pull_up_mask": pull_up_mask, "pull_down_mask": pull_down_mask,
        "close_sigmoid": close_sigmoid, "close_zone": close_zone, "seal_line": seal_line,
        "w_open": w_open, "w_chin": w_chin, "upper_lift_w": upper_lift_w,
    }
    if len(_MOUTH_RIG_CACHE) >= 48:
        _MOUTH_RIG_CACHE.clear()
    _MOUTH_RIG_CACHE[key] = rig_dict
    return rig_dict


def _obter_doador_labio_fechado(h: int) -> tuple[np.ndarray, float, float, float] | None:
    """Retorna patch fotorrealista de boca fechada (`serio_falando` nativo, fallback `neutro`) em cache RAM."""
    h_key = max(120, int(h))
    cached = _CLOSED_MOUTH_DONOR_CACHE.get(h_key)
    if cached is not None:
        return cached

    bgra_s = _carregar_pose_rgba("serio_falando", (34, 211, 238), h_key)
    if bgra_s is not None:
        tmp = bgra_s[:, :, :3]
        w_n = tmp.shape[1]
        rig_n = POSE_FACE_RIG["serio_falando"]
        mx_n = rig_n[3] * w_n
        y_meet_n = 0.5 * (rig_n[4] + rig_n[5]) * h_key
        rw_n = max(6.0, rig_n[6] * w_n)
    else:
        bgra_n = _carregar_pose_rgba("neutro", (34, 211, 238), h_key)
        if bgra_n is None:
            return None
        tmp = bgra_n.copy()
        w_n = tmp.shape[1]
        rig_n = POSE_FACE_RIG["neutro"]
        _aplicar_lipsync_roi(tmp, h_key, w_n, rig_n, 0.0, -0.06, usar_doador=False)
        mx_n = rig_n[3] * w_n
        ys_n = rig_n[4] * h_key
        yb_n = rig_n[5] * h_key
        rw_n = max(6.0, rig_n[6] * w_n)
        y_meet_n = ys_n + 0.36 * (yb_n - ys_n)

    px1 = max(0, int(round(mx_n - 1.55 * rw_n)))
    px2 = min(w_n, int(round(mx_n + 1.55 * rw_n)))
    py1 = max(0, int(round(y_meet_n - 0.032 * h_key)))
    py2 = min(h_key, int(round(y_meet_n + 0.042 * h_key)))
    if (py2 - py1) < 8 or (px2 - px1) < 12:
        return None

    patch = tmp[py1:py2, px1:px2, :3].copy()
    res = (patch, float(mx_n - px1), float(y_meet_n - py1), float(rw_n))
    if len(_CLOSED_MOUTH_DONOR_CACHE) >= 12:
        _CLOSED_MOUTH_DONOR_CACHE.clear()
    _CLOSED_MOUTH_DONOR_CACHE[h_key] = res
    return res


def _obter_doador_dentes_superiores(
    h: int,
) -> tuple[np.ndarray, float, float, float, np.ndarray] | None:
    """Retorna tira fotográfica real dos dentes superiores de `neutro` + cor de pele de referência."""
    h_key = max(120, int(h))
    cached = _UPPER_TEETH_DONOR_CACHE.get(h_key)
    if cached is not None:
        return cached
    bgra_n = _carregar_pose_rgba("neutro", (34, 211, 238), h_key)
    if bgra_n is None:
        return None

    scale_h = h_key / 900.0
    w_n = bgra_n.shape[1]
    rig_n = POSE_FACE_RIG["neutro"]
    mx_n = rig_n[3] * w_n
    ys_n = rig_n[4] * h_key
    yb_n = rig_n[5] * h_key
    rw_n = max(6.0, rig_n[6] * w_n)

    tx1 = max(0, int(round(mx_n - 1.15 * rw_n)))
    tx2 = min(w_n, int(round(mx_n + 1.15 * rw_n)))
    ty1 = max(0, int(round(ys_n + 1.2 * scale_h)))
    ty2 = min(h_key, int(round(yb_n - 0.2 * scale_h)))
    if (ty2 - ty1) < 3 or (tx2 - tx1) < 8:
        return None

    ref_y1 = max(0, int(round(ys_n - 12.0 * scale_h)))
    ref_y2 = max(ref_y1 + 2, min(h_key, int(round(ys_n - 2.0 * scale_h))))
    ref_x1 = max(0, int(round(mx_n - 0.9 * rw_n)))
    ref_x2 = min(w_n, max(ref_x1 + 2, int(round(mx_n + 0.9 * rw_n))))
    ref_skin_bgr = bgra_n[ref_y1:ref_y2, ref_x1:ref_x2, :3].mean(axis=(0, 1)).astype(np.float32)

    teeth_bgr = bgra_n[ty1:ty2, tx1:tx2, :3].astype(np.float32).copy()
    res = (teeth_bgr, float(mx_n - tx1), float(ty2 - ty1), float(rw_n), ref_skin_bgr)
    if len(_UPPER_TEETH_DONOR_CACHE) >= 12:
        _UPPER_TEETH_DONOR_CACHE.clear()
    _UPPER_TEETH_DONOR_CACHE[h_key] = res
    return res


def _aplicar_lipsync_roi(
    out: np.ndarray,
    h: int,
    w: int,
    rig: tuple[float, float, float, float, float, float, float, float],
    jaw_val: float,
    lip_spread: float,
    usar_doador: bool = True,
) -> None:
    """Executa articulação labial bilateral (M/P/B/silêncio) e abertura mandibular de alta nitidez no ROI."""
    mx_c = rig[3] * w
    y_seam_c = rig[4] * h
    y_bot_c = rig[5] * h
    rw_c = max(6.0, rig[6] * w)
    native_cav = float(rig[7])
    scale_h = h / 900.0

    y1 = max(0, int(round(y_seam_c - 0.045 * h)))
    y2 = min(h, int(round(y_bot_c + 0.110 * h)))
    x1 = max(0, int(round(mx_c - 2.0 * rw_c)))
    x2 = min(w, int(round(mx_c + 2.0 * rw_c)))
    ph, pw = y2 - y1, x2 - x1
    if ph < 14 or pw < 16:
        return

    mx_l = mx_c - x1
    y_seam_l = y_seam_c - y1
    y_bot_l = y_bot_c - y1
    rig_m = _obter_malha_boca_roi(ph, pw, mx_l, y_seam_l, y_bot_l, rw_c, scale_h)
    x_g = rig_m["x_g"]
    y_g = rig_m["y_g"]
    arch = rig_m["arch"]
    y_upper_c = rig_m["y_upper_c"]
    y_lower_c = rig_m["y_lower_c"]
    y_meet_c = rig_m["y_meet_c"]
    gap_c = float(rig_m["gap_c"])

    spread_c = max(-0.42, min(0.34, float(lip_spread)))
    map_x = (x_g - (spread_c * rw_c * 0.52) * rig_m["corner_x_field"]).astype(np.float32)
    roi = out[y1:y2, x1:x2]

    is_closed_pose = gap_c <= (6.0 * scale_h)
    close_thresh = 0.06 if is_closed_pose else (0.26 if native_cav >= 0.20 else 0.16)

    if is_closed_pose and jaw_val < close_thresh:
        # Poses sérias fechadas mantêm 100% os lábios reais fotográficos em silêncio/bilabiais
        return

    if (not is_closed_pose) and jaw_val < close_thresh:
        close_k = max(0.0, min(1.0, (close_thresh - jaw_val) / max(0.08, close_thresh)))
        eh_pose_larga = bool(usar_doador and (native_cav >= 0.06 or gap_c > 9.5 * scale_h))
        warp_k = close_k * 0.42 if eh_pose_larga else close_k
        pull_down = (y_meet_c - y_upper_c + 1.4 * scale_h) * warp_k * rig_m["pull_down_mask"]
        pull_up = (y_lower_c - y_meet_c + 1.4 * scale_h) * warp_k * rig_m["pull_up_mask"]
        roi_rgb = roi[:, :, :3]
        top_lip = cv2.remap(roi_rgb, map_x, (y_g - pull_down).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
        bot_lip = cv2.remap(roi_rgb, map_x, (y_g + pull_up).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
        sig = rig_m["close_sigmoid"][:, :, None]
        sealed = top_lip * (1.0 - sig) + bot_lip * sig
        if (not eh_pose_larga) and close_k > 0.30:
            crease = (min(0.45, (close_k - 0.30) * 0.64) * rig_m["seal_line"])[:, :, None]
            dark_seal = np.array([30.0, 22.0, 42.0], dtype=np.float32).reshape((1, 1, 3))
            sealed = sealed * (1.0 - crease) + dark_seal * crease
        if abs(spread_c) > 0.03:
            roi_x = cv2.remap(roi_rgb, map_x, y_g, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
        else:
            roi_x = roi_rgb.astype(np.float32)
        cz = (rig_m["close_zone"] * min(1.0, warp_k * 1.15))[:, :, None]
        warped_close = roi_x * (1.0 - cz) + sealed * cz

        if eh_pose_larga:
            donor = _obter_doador_labio_fechado(h)
            if donor is not None:
                donor_bgr, d_mx, d_ym, d_rw = donor
                sx = rw_c / max(4.0, d_rw)
                sy = max(0.95, min(1.32, (gap_c / max(4.0, 0.014 * h)) * 0.65 + 0.35))
                m_align = np.float32([
                    [sx, 0.0, mx_l - d_mx * sx],
                    [0.0, sy, (y_seam_l + 0.36 * gap_c) - d_ym * sy],
                ])
                d_canvas = cv2.warpAffine(
                    donor_bgr.astype(np.float32),
                    m_align,
                    (pw, ph),
                    flags=cv2.INTER_LINEAR,
                    borderMode=cv2.BORDER_REPLICATE,
                )
                if abs(spread_c) > 0.03:
                    d_canvas = cv2.remap(d_canvas, map_x, y_g, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
                d_mask = (
                    np.clip(arch * 1.48, 0.0, 1.0)
                    * np.exp(-((y_g - y_meet_c) / max(5.5, gap_c * 0.95)) ** 2)
                ).astype(np.float32)
                ring = (d_mask > 0.10) & (d_mask < 0.45)
                if np.any(ring):
                    src_mean = d_canvas[ring].mean(axis=0)
                    dst_mean = warped_close[ring].mean(axis=0)
                    gain = np.clip(dst_mean / np.maximum(1.0, src_mean), 0.84, 1.18).reshape((1, 1, 3))
                    d_canvas = np.clip(d_canvas * gain, 0.0, 255.0)
                donor_w = max(0.0, min(1.0, (close_k - 0.12) / 0.68))
                m_blend = (d_mask * donor_w)[:, :, None]
                warped_close = warped_close * (1.0 - m_blend) + d_canvas * m_blend

        roi[:, :, :3] = np.clip(warped_close, 0, 255).astype(np.uint8)
        return

    if jaw_val >= close_thresh:
        open_k = max(0.0, min(1.0, (jaw_val - close_thresh) / max(0.20, 1.0 - close_thresh)))
        max_drop = h * (0.020 if is_closed_pose else (0.020 if native_cav < 0.20 else 0.011))
        drop = max_drop * (open_k ** (1.02 if is_closed_pose else 0.96))
        up_lift = (h * (0.0020 if is_closed_pose else 0.0024)) * (open_k ** 0.90) * rig_m["upper_lift_w"]
        arch_d = (arch ** 0.96).astype(np.float32)
        map_y = (y_g - (drop * arch_d * rig_m["w_open"] + drop * 0.22 * rig_m["w_chin"]) + up_lift).astype(np.float32)
        warped_rgb = cv2.remap(roi[:, :, :3], map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)

        if (is_closed_pose or native_cav < 0.20) and drop > 1.0:
            w_cav_mul = 0.85 if is_closed_pose else 0.80
            w_scale = max(0.82, min(1.08, 1.0 + (0.28 if is_closed_pose else 0.30) * spread_c))
            dx_cav = (x_g - mx_l) / max(4.0, rw_c * w_cav_mul * w_scale)
            arch_cav = np.clip(1.0 - dx_cav * dx_cav, 0.0, 1.0).astype(np.float32)
            arch_cd = (arch_cav ** 0.96).astype(np.float32)

            if is_closed_pose:
                y_cav_top = y_upper_c + (1.3 * scale_h) - up_lift * 0.20
                y_cav_bot = y_upper_c + (1.3 * scale_h) + drop * 0.82 * arch_cd
            else:
                y_cav_top = y_lower_c + (0.6 * scale_h) - up_lift * 0.15
                y_cav_bot = y_lower_c + (0.6 * scale_h) + drop * 0.78 * arch_cd

            in_cav = (y_g >= y_cav_top) & (y_g <= y_cav_bot) & (arch_cav > 0.08)
            h_c = np.maximum(1.0, y_cav_bot - y_cav_top)
            rel_c = np.clip((y_g - y_cav_top) / h_c, 0.0, 1.0)
            sin_edge = np.clip(np.sin(rel_c * math.pi), 0.0, 1.0) ** 0.48
            arch_edge = (arch_cav ** (0.95 if is_closed_pose else 1.15)).astype(np.float32)
            cav_alpha = min(0.86, drop / max(1.8, 3.6 * scale_h))
            c_mask = np.where(in_cav, sin_edge * arch_edge * cav_alpha, 0.0)[:, :, None]

            dark_bg = np.array([18.0, 13.0, 25.0], dtype=np.float32).reshape((1, 1, 3))
            if open_k > 0.48:
                tongue_col = np.array([52.0, 44.0, 122.0], dtype=np.float32).reshape((1, 1, 3))
                tongue_b = (np.clip((rel_c - 0.54) / 0.40, 0.0, 1.0) * np.clip(arch_cav * 1.10, 0.0, 1.0) * 0.45)[:, :, None]
                cav_col = dark_bg * (1.0 - tongue_b) + tongue_col * tongue_b
            else:
                cav_col = dark_bg

            if is_closed_pose and drop > 2.0 * scale_h:
                tdonor = _obter_doador_dentes_superiores(h)
                if tdonor is not None:
                    t_bgr, d_mx_t, d_th_t, d_rw_t, ref_skin_bgr = tdonor
                    sx_t = (rw_c * 0.94 * w_scale) / max(4.0, d_rw_t)
                    teeth_h = min(drop * 0.45, 5.4 * scale_h)
                    sy_t = max(0.32, min(0.88, teeth_h / max(2.0, d_th_t)))
                    cy_i = min(ph - 1, max(0, int(round(y_seam_l))))
                    cx_i = min(pw - 1, max(0, int(round(mx_l))))
                    ty_top_c = float(y_cav_top[cy_i, cx_i]) - 0.3 * scale_h
                    m_teeth = np.float32([
                        [sx_t, 0.0, mx_l - d_mx_t * sx_t],
                        [0.0, sy_t, ty_top_c],
                    ])
                    d_teeth = cv2.warpAffine(
                        t_bgr,
                        m_teeth,
                        (pw, ph),
                        flags=cv2.INTER_LINEAR,
                        borderMode=cv2.BORDER_REPLICATE,
                    )
                    ry1 = max(0, int(round(y_seam_l - 12.0 * scale_h)))
                    ry2 = max(ry1 + 2, min(ph, int(round(y_seam_l - 2.0 * scale_h))))
                    rx1 = max(0, int(round(mx_l - 0.9 * rw_c)))
                    rx2 = min(pw, max(rx1 + 2, int(round(mx_l + 0.9 * rw_c))))
                    dst_skin = roi[ry1:ry2, rx1:rx2, :3].mean(axis=(0, 1)).astype(np.float32)
                    gain_t = np.clip((dst_skin / np.maximum(1.0, ref_skin_bgr)) * 0.90, 0.78, 1.14).reshape((1, 1, 3))
                    d_teeth = np.clip(d_teeth * gain_t, 0.0, 255.0)

                    rel_t = (y_g - y_cav_top) / max(1.0, teeth_h)
                    lip_shadow = 0.62 + 0.38 * np.clip(rel_t * 1.6, 0.0, 1.0)
                    side_shadow = 0.52 + 0.48 * (arch_cav ** 0.70)
                    d_teeth = d_teeth * (lip_shadow * side_shadow)[:, :, None]

                    v_band = np.where(
                        in_cav & (rel_t >= 0.0) & (rel_t <= 1.0),
                        np.clip(rel_t / 0.18, 0.0, 1.0) * np.clip((1.0 - rel_t) / 0.28, 0.0, 1.0),
                        0.0,
                    )
                    vis_t = max(0.30, min(1.0, 0.95 + spread_c * 1.35)) * min(
                        1.0, (drop - 1.8 * scale_h) / max(1.0, 2.4 * scale_h)
                    )
                    t_mask = (v_band * vis_t * arch_edge)[:, :, None]
                    cav_col = cav_col * (1.0 - t_mask) + d_teeth * t_mask

            warped_rgb = warped_rgb * (1.0 - c_mask) + cav_col * c_mask

            lip_hl_w = 2.4 * scale_h
            lower_lip_hl = (
                np.exp(-((y_g - (y_cav_bot + 1.4 * scale_h)) / max(0.8, lip_hl_w)) ** 2)
                * arch_cav
                * min(1.0, open_k * 1.10)
                * 0.06
            )[:, :, None]
            warped_rgb = warped_rgb * (1.0 + lower_lip_hl)

        roi[:, :, :3] = np.clip(warped_rgb, 0, 255).astype(np.uint8)
        return

    if abs(spread_c) > 0.03:
        roi[:, :, :3] = cv2.remap(roi[:, :, :3], map_x, y_g, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def combinar_sinal_fala(
    j_vis: float,
    s_vis: float,
    v_en: float,
    ab_val: float | None = None,
    sp_val: float | None = None,
    en_val: float | None = None,
) -> tuple[float, float, float, float]:
    """Fusão travada no formante F1 + forma vocálica (ciclos reais de abre↔fecha por sílaba)."""
    jv = max(0.0, min(1.0, float(j_vis)))
    sv = max(-0.42, min(0.34, float(s_vis)))
    ve = max(0.0, min(1.0, float(v_en)))
    ab = ve if ab_val is None else max(0.0, min(1.0, float(ab_val)))
    sp = sv if sp_val is None else max(-0.42, min(0.34, float(sp_val)))
    ef = max(0.0, (ve - 0.45) * 1.6) if en_val is None else max(0.0, min(1.0, float(en_val)))

    if ab < 0.05 and ve < 0.05:
        return 0.0, -0.04, 0.0, 0.0
    if jv <= 0.06:
        return 0.0, -0.18, float(max(ve, ab * 0.4)), float(ef * 0.3)

    if jv <= 0.20:
        jaw_out = float(min(ab * 0.55, 0.22))
    else:
        jaw_out = float(np.clip(ab * (0.68 + 0.32 * jv), 0.0, 1.0))

    spread_out = float(np.clip((0.65 * sv + 0.35 * sp) * min(1.0, jaw_out * 2.2), -0.42, 0.34))
    ve_out = float(max(ve, ab))
    ef_out = float(ef) if (jaw_out > 0.08 or ve_out >= 0.08) else 0.0
    return jaw_out, spread_out, ve_out, ef_out


def _aplicar_piscada_rosto(
    out: np.ndarray,
    h: int,
    w: int,
    rig: tuple[float, float, float, float, float, float, float, float],
    blink_int: float,
    v_energy: float,
    t_sec: float,
) -> None:
    """Aplica piscada anatômica real das pálpebras dentro dos óculos, catchlight e glint 3D nas lentes."""
    ey_c = rig[2] * h
    ew_rad = max(5.0, w * 0.036)

    if blink_int > 0.04:
        for ex_f in (rig[0], rig[1]):
            ex_c = ex_f * w
            ry1 = max(0, int(round(ey_c - 0.017 * h)))
            ry2 = min(h, int(round(ey_c + 0.017 * h)))
            rx1 = max(0, int(round(ex_c - 1.25 * ew_rad)))
            rx2 = min(w, int(round(ex_c + 1.25 * ew_rad)))
            eh, ew = ry2 - ry1, rx2 - rx1
            if eh < 6 or ew < 8:
                continue
            eye_roi = out[ry1:ry2, rx1:rx2]
            yg, xg = np.mgrid[0:eh, 0:ew].astype(np.float32)
            ex_l, ey_l = ex_c - rx1, ey_c - ry1
            dx_e = (xg - ex_l) / ew_rad
            arch_e = np.clip(1.0 - (dx_e * dx_e) * 0.85, 0.0, 1.0)
            y_m = ey_l + (0.004 * h) * (dx_e * dx_e) + (0.002 * h)

            ey_top = max(0.0, ey_l - 0.011 * h)
            ey_bot = min(float(eh - 1), ey_l + 0.008 * h)
            scale_e = max(0.35, h / 900.0)

            pull_down = np.maximum(0.0, y_m - ey_top) * arch_e * blink_int * np.exp(-((np.maximum(0.0, y_m - yg)) / (9.5 * scale_e)) ** 2)
            pull_up = np.maximum(0.0, ey_bot - y_m) * arch_e * blink_int * np.exp(-((np.maximum(0.0, yg - y_m)) / (9.5 * scale_e)) ** 2)

            src_rgb = eye_roi[:, :, :3]
            top_lid = cv2.remap(src_rgb, xg, (yg - pull_down).astype(np.float32), interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
            bot_lid = cv2.remap(src_rgb, xg, (yg + pull_up).astype(np.float32), interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)

            s_blend = (1.0 / (1.0 + np.exp(-np.clip((yg - y_m) / max(0.7, 1.2 * scale_e), -18.0, 18.0))))[:, :, None]
            closed_eye = top_lid * (1.0 - s_blend) + bot_lid * s_blend

            if blink_int > 0.45:
                lash_line = np.exp(-((yg - y_m) / max(0.8, 1.2 * scale_e)) ** 2) * (arch_e ** 0.9) * min(1.0, (blink_int - 0.45) / 0.55) * 0.62
                lash_col = np.array([28.0, 20.0, 18.0], dtype=np.float32).reshape((1, 1, 3))
                closed_eye = closed_eye * (1.0 - lash_line[:, :, None]) + lash_col * lash_line[:, :, None]

            lid_zone = (np.exp(-((yg - y_m) / max(3.5, 9.5 * scale_e)) ** 2) * np.clip(arch_e * 1.5, 0.0, 1.0))[:, :, None]
            orig_f = src_rgb.astype(np.float32)
            eye_roi[:, :, :3] = np.clip(orig_f * (1.0 - lid_zone) + closed_eye * lid_zone, 0, 255).astype(np.uint8)
    else:
        ey1, ey2 = max(0, int(ey_c - h * 0.015)), min(h, int(ey_c + h * 0.015))
        ex1 = max(0, int((rig[0] - 0.08) * w))
        ex2 = min(w, int((rig[1] + 0.08) * w))
        roi = out[ey1:ey2, ex1:ex2]
        if roi.size > 0:
            eh, ew = roi.shape[:2]
            cm = np.zeros((eh, ew), dtype=np.float32)
            cv2.ellipse(cm, (ew // 2, eh // 2), (max(4, ew // 2 - 2), max(2, eh // 2 - 1)), 0, 0, 360, 1.0, -1)
            cm = cv2.GaussianBlur(cm, (5, 3), 1.0)[:, :, None]
            boost = 1.0 + 0.046 * max(0.25, min(1.0, float(v_energy))) * cm
            roi_f = roi[:, :, :3].astype(np.float32) * boost

            # Micro-saccades oculares, dilatação/brilho pupilar empático e catchlight vivo contínuo quadro a quadro
            sac_x = _drift_organico(t_sec * 1.65, 5.1) * (w * 0.0026)
            sac_y = _drift_organico(t_sec * 1.45, 8.3) * (h * 0.0017)
            for ex_f in (rig[0], rig[1]):
                cx_i = int(round(ex_f * w - ex1 + sac_x - 1.0))
                cy_i = int(round(ey_c - ey1 + sac_y - 1.0))
                if 2 <= cx_i < ew - 2 and 2 <= cy_i < eh - 2:
                    sp_r = max(1, int(round(h * 0.0024)))
                    y0_s, y1_s = max(0, cy_i - sp_r), min(eh, cy_i + sp_r + 1)
                    x0_s, x1_s = max(0, cx_i - sp_r), min(ew, cx_i + sp_r + 1)
                    roi_f[y0_s:y1_s, x0_s:x1_s, :] += (16.0 + 12.0 * float(v_energy))
                    # Catchlight secundário lateral (dá profundidade 3D de córnea real ao olhar)
                    cx2_i = min(ew - 2, cx_i + max(2, sp_r + 1))
                    cy2_i = min(eh - 2, cy_i + max(1, sp_r))
                    roi_f[cy2_i : cy2_i + 1, cx2_i : cx2_i + 1, :] += (10.0 + 8.0 * float(v_energy))

            roi[:, :, :3] = np.clip(roi_f, 0, 255).astype(np.uint8)
            cyc_g = t_sec % 5.4
            if 0.45 <= cyc_g <= 1.05:
                s_g = (cyc_g - 0.45) / 0.60
                cx_g = int((-0.15 + 1.30 * s_g) * ew)
                sw_g = max(4, int(ew * 0.11))
                gl = np.zeros((eh, ew), dtype=np.float32)
                cv2.line(gl, (cx_g - 4, eh - 1), (cx_g + 4, 0), 1.0, thickness=sw_g)
                gl = cv2.GaussianBlur(gl, (5, 3), 1.2)
                alpha_m = roi[:, :, 3].astype(np.float32) / 255.0
                env_g = math.sin(s_g * math.pi)
                g_mask = (gl * alpha_m * (0.14 * env_g))[:, :, None]
                spec_col = np.array([255.0, 248.0, 232.0], dtype=np.float32).reshape((1, 1, 3))
                roi[:, :, :3] = np.clip(roi[:, :, :3].astype(np.float32) * (1.0 - g_mask) + spec_col * g_mask, 0, 255).astype(np.uint8)


def _obter_zonas_bracos(lh: int, lw: int) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Pré-calcula mapas de deslocamento suave dos dois braços/antebraços (wl, wr) e micro-articulação de punhos/dedos (fl, fr)."""
    key = (lh, lw)
    cached = _ZONE_MASK_CACHE.get(key)
    if cached is not None:
        return cached
    yg, xg = np.mgrid[0:lh, 0:lw].astype(np.float32)
    yn = yg / float(max(1, lh))
    vy = np.clip(yn / 0.24, 0.0, 1.0) ** 1.25
    xn = xg / float(max(1, lw))
    wl = (np.clip((0.56 - xn) / 0.18, 0.0, 1.0) * vy).astype(np.float32)
    wr = (np.clip((xn - 0.44) / 0.18, 0.0, 1.0) * vy).astype(np.float32)
    # Zona distal de punhos e dedos (concentrada na região das mãos para micro-articulação viva frame a frame)
    vy_dist = (np.clip((yn - 0.18) / 0.45, 0.0, 1.0) ** 1.6) * np.clip((1.05 - yn) / 0.25, 0.2, 1.0)
    fl = (wl * vy_dist * np.clip((0.46 - xn) / 0.22, 0.15, 1.0)).astype(np.float32)
    fr = (wr * vy_dist * np.clip((xn - 0.54) / 0.22, 0.15, 1.0)).astype(np.float32)
    if len(_ZONE_MASK_CACHE) >= 16:
        _ZONE_MASK_CACHE.clear()
    _ZONE_MASK_CACHE[key] = (xg, yg, wl, wr, fl, fr)
    return xg, yg, wl, wr, fl, fr


def _obter_mascaras_cabeca_torax(h: int, w: int) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Pré-calcula máscaras suaves para desacoplamento cervical da cabeça e expansão respiratória do tórax."""
    key = (int(h), int(w))
    cached = _HEAD_NECK_MASK_CACHE.get(key)
    if cached is not None:
        return cached

    y_neck = max(16, int(h * 0.40))
    yg_h, xg_h = np.mgrid[0:y_neck, 0:w].astype(np.float32)
    yn_h = yg_h / float(max(1, h))
    t_neck = np.clip((yn_h - 0.30) / 0.09, 0.0, 1.0)
    w_head = (1.0 - (t_neck * t_neck * (3.0 - 2.0 * t_neck))).astype(np.float32)

    y_arm = int(h * 0.36)
    lh = max(1, h - y_arm)
    yn_c = (np.arange(y_arm, y_arm + lh, dtype=np.float32)[:, None]) / float(max(1, h))
    xn_c = (np.arange(0, w, dtype=np.float32)[None, :]) / float(max(1, w))
    dx_c = (xn_c - 0.50) / 0.16
    dy_c = (yn_c - 0.50) / 0.09
    taper_top = np.clip((yn_c - 0.365) / 0.035, 0.0, 1.0)
    taper_bot = np.clip((0.66 - yn_c) / 0.06, 0.0, 1.0)
    w_chest = (np.exp(-0.5 * (dx_c * dx_c + dy_c * dy_c)) * taper_top * taper_bot).astype(np.float32)

    if len(_HEAD_NECK_MASK_CACHE) >= 16:
        _HEAD_NECK_MASK_CACHE.clear()
    _HEAD_NECK_MASK_CACHE[key] = (xg_h, yg_h, w_head, w_chest)
    return xg_h, yg_h, w_head, w_chest


def _drift_organico(t_sec: float, seed: float = 0.0) -> float:
    """Combina 3 frequências não-harmônicas lentas para movimento orgânico que nunca se repete."""
    t = float(t_sec) + float(seed) * 1.73
    return float(
        0.50 * math.sin(0.37 * t + 0.41 * seed)
        + 0.32 * math.sin(0.83 * t + 1.19 * seed)
        + 0.18 * math.sin(1.41 * t + 2.07 * seed)
    )


def _atualizar_cinematica(
    stream_tag: str,
    t_sec: float,
    v_energy: float,
    head_ang: float,
    enfase: float,
    olhando_midia: bool = False,
    fmt_916: bool = False,
    tem_pergunta: bool = False,
) -> dict[str, float]:
    """Atualiza física contínua amortecida de 2ª ordem (mola-amortecedor crítica) e micro-articulação de mãos/dedos."""
    st = _KIN_STATE.get(stream_tag)
    if st is None or t_sec < float(st["last_t"]) - 0.5 or t_sec < 0.08:
        st = {
            "last_t": float(t_sec),
            "v_smooth": float(v_energy),
            "v_prev": float(v_energy),
            "presence": min(1.0, max(0.0, (float(v_energy) - 0.06) / 0.28)),
            "enf_smooth": float(enfase),
            "nod_imp": 0.0,
            "nod_vel": 0.0,
            "tilt_pos": float(head_ang) * 0.35,
            "lean_pos": 0.0,
            "brow_pos": 0.0,
            "warm_pos": 0.0,
            "gaze_x": 0.0,
            "gaze_y": 0.0,
            "gest_l": 0.0,
            "gest_r": 0.0,
            "gest_vel_l": 0.0,
            "gest_vel_r": 0.0,
            "finger_l": 0.0,
            "finger_r": 0.0,
            "gest_mode": 0,
            "last_gest_t": float(t_sec) - 1.0,
            "blink_next_t": float(t_sec) + 3.4,
            "blink_val": 0.0,
        }
        _KIN_STATE[stream_tag] = st
        return st

    v_prev = float(st.get("v_prev", v_energy))
    st["v_prev"] = float(v_energy)
    st["last_t"] = float(t_sec)

    vs = float(st["v_smooth"])
    st["v_smooth"] = vs + (v_energy - vs) * (0.48 if v_energy > vs else 0.22)
    v_cur = float(st["v_smooth"])

    # Envelope postural lento (sem tremor): a postura de fala sobe/desce em ~0.6–1.2s, nunca quadro a quadro
    pres_t = min(1.0, max(0.0, (v_cur - 0.06) / 0.28))
    pr = float(st.get("presence", pres_t))
    st["presence"] = pr + (pres_t - pr) * (0.055 if pres_t > pr else 0.028)
    p_cur = float(st["presence"])

    enf_t = max(float(enfase), max(0.0, (v_energy - 0.56) * 2.0))
    es = float(st["enf_smooth"])
    st["enf_smooth"] = es + (enf_t - es) * (0.30 if enf_t > es else 0.12)
    e_cur = float(st["enf_smooth"])

    # Mola-amortecedor de 2ª ordem para o aceno de cabeça (nod) com antecipação e follow-through natural
    nod_t = max(0.0, (e_cur - 0.34) / 0.66)
    np_cur = float(st["nod_imp"])
    nv_cur = float(st.get("nod_vel", 0.0))
    nv_cur = nv_cur * 0.72 + (nod_t - np_cur) * 0.14
    st["nod_vel"] = nv_cur
    st["nod_imp"] = max(-0.08, min(1.12, np_cur + nv_cur))

    tilt_t = float(head_ang) * (0.75 if fmt_916 else 0.58) + _drift_organico(t_sec, 3.1) * (0.95 if fmt_916 else 0.75) * p_cur
    st["tilt_pos"] = float(st["tilt_pos"]) + (tilt_t - float(st["tilt_pos"])) * 0.06

    # Em Shorts (9:16), inclinação frontal (lean-in) mais intensa nos picos emocionais; em Longos (16:9), postura âncora estável
    lean_max = 0.016 if fmt_916 else 0.011
    lean_t = lean_max * max(0.0, min(1.0, (max(v_cur, e_cur) - 0.46) / 0.54))
    lp = float(st.get("lean_pos", 0.0))
    st["lean_pos"] = lp + (lean_t - lp) * (0.055 if lean_t > lp else 0.025)

    brow_t = max(max(0.0, (v_cur - 0.42) / 0.58), max(0.0, (e_cur - 0.30) / 0.70))
    if tem_pergunta and p_cur > 0.15:
        brow_t = min(1.0, brow_t + 0.25)
    bp = float(st.get("brow_pos", 0.0))
    st["brow_pos"] = bp + (brow_t - bp) * (0.12 if brow_t > bp else 0.05)

    warm_t = max(0.0, (max(v_cur, e_cur) - 0.50) / 0.50)
    wp = float(st.get("warm_pos", 0.0))
    st["warm_pos"] = wp + (warm_t - wp) * (0.08 if warm_t > wp else 0.04)

    # Em Vídeo Longo (16:9), o apresentador vira sutilmente a cabeça na direção do card de evidência à direita (2.6 graus)
    gx_t = 2.6 if (olhando_midia and not fmt_916) else 0.0
    gy_t = 1.3 if (olhando_midia and fmt_916) else 0.0
    st["gaze_x"] = float(st.get("gaze_x", 0.0)) + (gx_t - float(st.get("gaze_x", 0.0))) * 0.07
    st["gaze_y"] = float(st.get("gaze_y", 0.0)) + (gy_t - float(st.get("gaze_y", 0.0))) * 0.07

    phrase_start = (v_prev < 0.08 and v_energy >= 0.16)
    strong_enf = (enf_t > (0.32 if fmt_916 else 0.38))
    gest_cooldown = 0.58 if fmt_916 else 0.82
    if v_cur < 0.06:
        tgt_l, tgt_r = 0.0, 0.0
    elif (strong_enf or phrase_start) and (t_sec - float(st["last_gest_t"])) >= gest_cooldown:
        st["last_gest_t"] = float(t_sec)
        sel = int(round((_drift_organico(t_sec, 7.3) + 1.0) * 1.5)) % 3
        st["gest_mode"] = sel
        amp_scale = 1.08 if fmt_916 else 0.92
        amp = max(0.45, min(1.05, (0.55 + 0.45 * max(enf_t, v_cur)) * amp_scale))
        tgt_l = amp if sel in (0, 2) else 0.14
        tgt_r = amp if sel in (1, 2) else 0.14
    else:
        sel = int(st["gest_mode"])
        base_hold = min(0.52, p_cur * 0.44)
        tgt_l = max(float(st["gest_l"]) * 0.93, base_hold if sel in (0, 2) else base_hold * 0.42)
        tgt_r = max(float(st["gest_r"]) * 0.93, base_hold if sel in (1, 2) else base_hold * 0.42)

    # Dinâmica muscular de 2ª ordem nos braços (inércia real + desaceleração fluida frame a frame)
    gl = float(st["gest_l"])
    gr = float(st["gest_r"])
    gvl = float(st.get("gest_vel_l", 0.0))
    gvr = float(st.get("gest_vel_r", 0.0))
    gvl = gvl * 0.70 + (tgt_l - gl) * (0.16 if tgt_l > gl else 0.09)
    gvr = gvr * 0.70 + (tgt_r - gr) * (0.16 if tgt_r > gr else 0.09)
    st["gest_vel_l"] = gvl
    st["gest_vel_r"] = gvr
    st["gest_l"] = max(0.0, min(1.08, gl + gvl))
    st["gest_r"] = max(0.0, min(1.08, gr + gvr))

    # Micro-articulação distal de punhos e dedos acoplada às sílabas da fala (follow-through de 1.5 quadros)
    f_tgt_l = (0.35 * v_cur + 0.65 * e_cur) * (0.65 + 0.35 * _drift_organico(t_sec * 2.4, 4.1)) * p_cur
    f_tgt_r = (0.35 * v_cur + 0.65 * e_cur) * (0.65 + 0.35 * _drift_organico(t_sec * 2.4, 9.7)) * p_cur
    st["finger_l"] = float(st.get("finger_l", 0.0)) + (f_tgt_l - float(st.get("finger_l", 0.0))) * 0.34
    st["finger_r"] = float(st.get("finger_r", 0.0)) + (f_tgt_r - float(st.get("finger_r", 0.0))) * 0.34

    bn = float(st["blink_next_t"])
    b_nat = 0.0
    if t_sec >= bn:
        dt_b = t_sec - bn
        # Curva palpebral humana assimétrica: fechamento rápido (55ms) e reabertura orgânica (125ms)
        if dt_b <= 0.055:
            u = dt_b / 0.055
            b_nat = u * u * (3.0 - 2.0 * u)
        elif dt_b <= 0.180:
            u = (dt_b - 0.055) / 0.125
            b_nat = 1.0 - (u * u * (3.0 - 2.0 * u))
        else:
            gap_b = 2.9 + 1.9 * (0.5 + 0.5 * _drift_organico(t_sec, 11.7))
            st["blink_next_t"] = float(t_sec) + gap_b
    elif phrase_start and (bn - t_sec) > 0.45 and (t_sec - float(st.get("last_phrase_blink_t", -5.0))) >= 2.6:
        # Piscada cognitiva natural em transição de pensamento/frase
        st["blink_next_t"] = float(t_sec)
        st["last_phrase_blink_t"] = float(t_sec)
    st["blink_val"] = float(b_nat)
    return st


def _animar_quadro_bgra(
    bgra: np.ndarray,
    t_sec: float,
    jaw_val: float,
    v_energy: float,
    head_ang: float,
    blink_val: float,
    rig: tuple[float, float, float, float, float, float, float, float],
    lip_spread: float = 0.0,
    enfase: float = 0.0,
    pose_id: str = "neutro",
    kin: dict[str, float] | None = None,
    extra_scale: float = 0.0,
    extra_yaw: float = 0.0,
    media_kind: str = "",
    formato: str = "16x9",
    estado_psico: str = "",
) -> np.ndarray:
    """
    Pipeline de animação 3D humanizada sem repetições:
      FASE A (pré-3D): Lip-sync silábico F1 + visemas O/U/E/I/A + vedação natural,
        sobrancelhas em ênfase, piscada palpebral aperiódica e catchlight.
      FASE B (cinemática aperiódica pós-facial): Gestos por impulso de ênfase e início de frase
        (sem oscilação periódica) + perspectiva 3D com olhar direcional de contexto.
    """
    h, w = bgra.shape[:2]
    out = bgra.copy()
    k = kin or {}
    v_s = float(k.get("v_smooth", v_energy))
    enf_s = float(k.get("enf_smooth", enfase))
    nod_p = float(k.get("nod_imp", enf_s))
    tilt_p = float(k.get("tilt_pos", head_ang))
    hl = float(k.get("gest_l", 0.0))
    hr = float(k.get("gest_r", 0.0))

    ps_cfg = _PSICO_OLHAR_CORPO.get(str(estado_psico or "").strip().lower(), {})
    eye_lock_ps = float(ps_cfg.get("eye_lock", 0.0))
    brow_bias_ps = float(ps_cfg.get("brow_bias", 0.0))
    tilt_bias_ps = float(ps_cfg.get("tilt_bias", 0.0))
    lean_bias_ps = float(ps_cfg.get("lean_bias", 0.0))
    nod_bias_ps = float(ps_cfg.get("nod_bias", 0.0))
    warm_bias_ps = float(ps_cfg.get("warm_bias", 0.0))

    # --- FASE A: ARTICULAÇÃO FACIAL ANATÔMICA ANTES DO WARP 3D ---
    _aplicar_lipsync_roi(out, h, w, rig, float(jaw_val), float(lip_spread))

    # A1.5. Micro-compressão zigomática / bochechas (Duchenne cheek lift acoplado à fala e sorriso)
    cheek_act = max(0.0, float(jaw_val) * 0.52 + max(0.0, float(lip_spread)) * 1.15)
    if cheek_act > 0.08:
        cy1 = max(0, int(h * (rig[2] + 0.020)))
        cy2 = min(h, int(h * (rig[4] - 0.004)))
        cx1 = max(0, int((rig[0] - 0.055) * w))
        cx2 = min(w, int((rig[1] + 0.055) * w))
        c_roi = out[cy1:cy2, cx1:cx2]
        if c_roi.shape[0] >= 6 and c_roi.shape[1] >= 16:
            ch_r, cw_r = c_roi.shape[:2]
            c_lift = min(1.8, cheek_act * 1.65 * (h / 900.0))
            Mc = np.float32([[1.0, 0.0, 0.0], [0.0, 1.0, -c_lift]])
            c_up = cv2.warpAffine(c_roi, Mc, (cw_r, ch_r), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            cm = _obter_mascara_elipse_suave(
                ("cheek", ch_r, cw_r), ch_r, cw_r,
                (
                    (int(cw_r * 0.24), ch_r // 2, max(3, int(cw_r * 0.18)), max(2, ch_r // 2 - 1)),
                    (int(cw_r * 0.76), ch_r // 2, max(3, int(cw_r * 0.18)), max(2, ch_r // 2 - 1)),
                ),
                (5, 5), 1.2, 0.72,
            )
            c_roi[:] = cv2.blendLinear(c_up, c_roi, cm, 1.0 - cm)

    speech_act = float(k.get("presence", min(1.0, max(0.0, (v_s - 0.06) / 0.28))))
    breath = math.sin(2.0 * math.pi * 0.22 * t_sec)
    nod_p_eff = max(-0.5, min(1.3, nod_p + nod_bias_ps * speech_act))
    tilt_p_eff = max(-1.5, min(1.5, tilt_p + tilt_bias_ps))
    gaze_yaw = float(k.get("gaze_x", 0.0)) * speech_act
    gaze_pitch = float(k.get("gaze_y", 0.0)) * speech_act
    lean_boost = min(0.032, float(k.get("lean_pos", 0.0)) + lean_bias_ps)

    # A2. Sobrancelhas assimétricas empáticas e contínuas (esquerda e direita independentes)
    eye_y_f = rig[2]
    brow_p = max(0.0, min(1.25, float(k.get("brow_pos", max(max(0.0, (v_energy - 0.42) / 0.58), max(0.0, (enf_s - 0.30) / 0.70)))) + brow_bias_ps))
    asym_amp = 0.26 if pose_id in ("pensativo_ideia", "suspense", "segredo_proximo", "reflexivo_serio") else 0.18
    asym = asym_amp * math.sin(t_sec * 0.75 + 0.9) if brow_p > 0.15 else 0.0
    lift_l = min(2.2, max(0.0, brow_p * (1.0 + asym) * 2.2))
    lift_r = min(2.2, max(0.0, brow_p * (1.0 - asym) * 2.2))
    by1 = max(0, int(h * (eye_y_f - 0.036)))
    by2 = min(h, int(h * (eye_y_f - 0.012)))
    if by2 - by1 >= 5 and (lift_l > 0.12 or lift_r > 0.12):
        brow_boxes = (
            (max(0, int((rig[0] - 0.048) * w)), min(w, int((rig[0] + 0.042) * w)), lift_l),
            (max(0, int((rig[1] - 0.042) * w)), min(w, int((rig[1] + 0.048) * w)), lift_r),
        )
        for bx1, bx2, lift_px in brow_boxes:
            if lift_px <= 0.12 or (bx2 - bx1) < 10:
                continue
            b_roi = out[by1:by2, bx1:bx2]
            bh_r, bw_r = b_roi.shape[:2]
            Mb = np.float32([[1.0, 0.0, 0.0], [0.0, 1.0, -lift_px]])
            b_up = cv2.warpAffine(b_roi[:, :, :3], Mb, (bw_r, bh_r), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            bm = _obter_mascara_elipse_suave(
                ("brow", bh_r, bw_r), bh_r, bw_r,
                ((bw_r // 2, bh_r // 2, max(3, bw_r // 2 - 2), max(2, bh_r // 2 - 1)),),
                (5, 3), 1.0, 0.78,
            )
            b_roi[:, :, :3] = cv2.blendLinear(b_up, b_roi[:, :, :3], bm, 1.0 - bm)

    # A2.5 / A3. Micro-movimento ocular (saccades guiadas pela psicologia do olhar) + piscada aperiódica + catchlight
    if "blink_val" in k:
        nat_blink = float(k["blink_val"])
    else:
        cyc_b = t_sec % 3.7
        nat_blink = (1.0 - abs(2.0 * ((cyc_b - 3.55) / 0.15) - 1.0)) if cyc_b >= 3.55 else 0.0
    b_int = max(nat_blink, min(1.0, max(0.0, float(blink_val))))

    if b_int < 0.35:
        eye_scale = max(0.4, h / 900.0)
        eye_drift_gain = max(0.25, 1.0 - 0.65 * eye_lock_ps)
        dx_eye = max(-1.15, min(1.15, (_drift_organico(t_sec, 6.1) * 0.85 + gaze_yaw * 0.22) * eye_drift_gain)) * eye_scale
        dy_eye = max(-0.45, min(0.45, _drift_organico(t_sec, 9.4) * 0.38 * eye_drift_gain)) * eye_scale
        if abs(dx_eye) > 0.04 or abs(dy_eye) > 0.04:
            rx_e = max(4, int(w * 0.022))
            ry_e = max(3, int(h * 0.011))
            pad_ex, pad_ey = rx_e + 2, ry_e + 2
            eye_fade = 0.85 * (1.0 - b_int / 0.35)
            Me = np.float32([[1.0, 0.0, dx_eye], [0.0, 1.0, dy_eye]])
            for ex_f in (rig[0], rig[1]):
                ecx, ecy = int(round(ex_f * w)), int(round(eye_y_f * h))
                ex1, ex2 = max(0, ecx - pad_ex), min(w, ecx + pad_ex)
                ey1, ey2 = max(0, ecy - pad_ey), min(h, ecy + pad_ey)
                e_roi = out[ey1:ey2, ex1:ex2]
                eh_r, ew_r = e_roi.shape[:2]
                if eh_r < 6 or ew_r < 8:
                    continue
                e_shift = cv2.warpAffine(e_roi[:, :, :3], Me, (ew_r, eh_r), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
                em_base = _obter_mascara_elipse_suave(
                    ("eye", eh_r, ew_r, ecx - ex1, ecy - ey1, rx_e, ry_e), eh_r, ew_r,
                    ((ecx - ex1, ecy - ey1, rx_e, ry_e),),
                    (5, 3), 1.0, 1.0,
                )
                em = em_base * eye_fade if eye_fade < 0.99 else em_base
                e_roi[:, :, :3] = cv2.blendLinear(e_shift, e_roi[:, :, :3], em, 1.0 - em)

    _aplicar_piscada_rosto(out, h, w, rig, b_int, speech_act, t_sec)

    # A4. Key-light quente facial contínuo e carismático (zero flash súbito)
    warm_p = min(1.25, float(k.get("warm_pos", max(0.0, (max(v_s, enf_s) - 0.50) / 0.50))) + warm_bias_ps)
    warm_k = warm_p * (0.036 if pose_id in ("cta", "neutro", "explicando", "rindo_carisma", "comemorando_vitoria") else 0.024)
    if warm_k > 0.003:
        fy1, fy2 = max(0, int(h * 0.06)), min(h, int(h * 0.34))
        fx1, fx2 = max(0, int(w * 0.30)), min(w, int(w * 0.70))
        f_roi = out[fy1:fy2, fx1:fx2]
        if f_roi.size > 0:
            f_roi[:, :, :3] = cv2.LUT(f_roi[:, :, :3], _obter_warm_lut(warm_k))

    # A4.5. Desacoplamento cervical cabeça vs ombros/colarinho (inclinação, micro-aceno e sway independentes)
    rs_head_fn, rs_arm_fn = _obter_rust_av_maps()
    xg_h, yg_h, w_head, w_chest = _obter_mascaras_cabeca_torax(h, w)
    y_neck = w_head.shape[0]
    head_roll_rad = max(-0.016, min(0.016, (_drift_organico(t_sec, 7.2) * 0.012 + tilt_p_eff * 0.008) * speech_act))
    head_nod_px = max(-1.8, min(1.8, (-nod_p_eff * 1.45 * speech_act + breath * 0.35) * (h / 900.0)))
    head_sway_px = max(-1.4, min(1.4, (_drift_organico(t_sec, 4.3) * 1.15 * speech_act) * (w / 700.0)))
    if y_neck <= h and (abs(head_roll_rad) > 1e-4 or abs(head_nod_px) > 0.04 or abs(head_sway_px) > 0.04):
        piv_x, piv_y = 0.50 * w, 0.34 * h
        cos_r, sin_r = math.cos(head_roll_rad), math.sin(head_roll_rad)
        if rs_head_fn is not None:
            mx_h, my_h = _obter_remap_bufs("head", y_neck, w)
            rs_head_fn(xg_h, yg_h, w_head, mx_h, my_h, piv_x, piv_y, cos_r, sin_r, head_sway_px, head_nod_px)
        else:
            rx_h, ry_h = xg_h - piv_x, yg_h - piv_y
            mx_raw = piv_x + rx_h * cos_r + ry_h * sin_r - head_sway_px
            my_raw = piv_y - rx_h * sin_r + ry_h * cos_r - head_nod_px
            mx_h = (xg_h + (mx_raw - xg_h) * w_head).astype(np.float32)
            my_h = (yg_h + (my_raw - yg_h) * w_head).astype(np.float32)
        out[:y_neck, :] = cv2.remap(
            out[:y_neck, :], mx_h, my_h,
            interpolation=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_REPLICATE,
        )

    # --- FASE B: GESTOS APERIÓDICOS POR IMPULSO + PROJEÇÃO 3D REAL ---
    # B1. Desacoplamento anatômico de ombros assimétricos + expansão torácica + trajetória de antebraços + punhos/dedos
    hl_eff = hl * speech_act
    hr_eff = hr * speech_act
    fl_eff = float(k.get("finger_l", 0.0)) * speech_act
    fr_eff = float(k.get("finger_r", 0.0)) * speech_act
    y_arm = int(h * 0.36)
    low = out[y_arm:, :]
    lh, lw = low.shape[:2]
    if lh > 24 and lw > 24 and (speech_act > 0.02 or abs(breath) > 0.05):
        xg, yg, wl, wr, fl_m, fr_m = _obter_zonas_bracos(lh, lw)
        breath_l = breath
        breath_r = math.sin(2.0 * math.pi * 0.22 * t_sec + 0.45)
        sh_breath_l = -breath_l * (h * (0.0015 + 0.0013 * speech_act))
        sh_breath_r = -breath_r * (h * (0.0015 + 0.0013 * speech_act))
        arc_l = math.sin(min(1.0, hl_eff) * math.pi * 0.5)
        arc_r = math.sin(min(1.0, hr_eff) * math.pi * 0.5)
        dy_l = sh_breath_l - arc_l * (h * 0.018) * (0.72 + 0.28 * _drift_organico(t_sec, 2.1))
        dx_l = -arc_l * (w * 0.0080) * (0.35 + 0.65 * _drift_organico(t_sec, 4.7))
        dy_r = sh_breath_r - arc_r * (h * 0.018) * (0.72 + 0.28 * _drift_organico(t_sec, 5.3))
        dx_r = arc_r * (w * 0.0080) * (0.35 + 0.65 * _drift_organico(t_sec, 8.9))
        # Micro-articulação viva de punhos e dedos sincronizada às sílabas (elimina mãos congeladas entre trocas de pose)
        f_dy_l = -fl_eff * (h * 0.0075) * math.sin(t_sec * 6.8 + 0.7)
        f_dx_l = -fl_eff * (w * 0.0048) * math.cos(t_sec * 5.4 + 1.2)
        f_dy_r = -fr_eff * (h * 0.0075) * math.sin(t_sec * 6.4 + 2.3)
        f_dx_r = fr_eff * (w * 0.0048) * math.cos(t_sec * 5.1 + 2.9)
        # Expansão respiratória sutil e contínua do tórax sincronizada ao ritmo vocal
        chest_exp = breath * 0.0032 * (0.5 + 0.5 * speech_act)
        dy_chest_k = -breath * (h * 0.0010) * (0.5 + 0.5 * speech_act)
        has_chest = (w_chest.shape == (lh, lw))
        if rs_arm_fn is not None:
            mx_z, my_z = _obter_remap_bufs("arm", lh, lw)
            rs_arm_fn(
                xg, yg, wl, wr, fl_m, fr_m,
                w_chest if has_chest else None,
                mx_z, my_z,
                dx_l, dy_l, dx_r, dy_r,
                f_dx_l, f_dy_l, f_dx_r, f_dy_r,
                chest_exp * 4.0, 0.5 * float(lw), dy_chest_k,
            )
            out[y_arm:, :] = cv2.remap(
                low, mx_z, my_z,
                interpolation=cv2.INTER_LINEAR,
                borderMode=cv2.BORDER_CONSTANT,
                borderValue=(0, 0, 0, 0),
            )
        else:
            if has_chest:
                dx_chest = chest_exp * (xg - 0.5 * float(lw)) * 4.0 * w_chest
                dy_chest = dy_chest_k * w_chest
            else:
                dx_chest = 0.0
                dy_chest = 0.0
            mx_z = xg - (dx_l * wl + dx_r * wr + f_dx_l * fl_m + f_dx_r * fr_m + dx_chest)
            my_z = yg - (dy_l * wl + dy_r * wr + f_dy_l * fl_m + f_dy_r * fr_m + dy_chest)
            out[y_arm:, :] = cv2.remap(
                low, mx_z.astype(np.float32), my_z.astype(np.float32),
                interpolation=cv2.INTER_LINEAR,
                borderMode=cv2.BORDER_CONSTANT,
                borderValue=(0, 0, 0, 0),
            )

    breath_y = breath * (h * (0.0010 + 0.0016 * speech_act))
    nod_y = -nod_p_eff * speech_act * (h * 0.0036)
    headroom_y = h * 0.017
    sway_x = _drift_organico(t_sec, 1.9) * (w * 0.0028) * speech_act

    yaw_deg = _drift_organico(t_sec, 1.3) * (1.4 * speech_act) + gaze_yaw + float(extra_yaw)
    pitch_deg = breath * (0.08 + 0.42 * speech_act) + gaze_pitch - (1.8 * nod_p_eff) * speech_act
    roll_deg = max(-1.6, min(1.6, (_drift_organico(t_sec, 3.7) * 0.55 + tilt_p_eff * 0.65) * speech_act))
    scale = 1.0 + (0.0008 + 0.0020 * speech_act) * breath + lean_boost * speech_act + float(extra_scale)

    H_3d = _matriz_perspectiva_3d(w, h, yaw_deg, pitch_deg, roll_deg, scale, sway_x, headroom_y + breath_y + nod_y)
    return cv2.warpPerspective(
        out, H_3d, (w, h),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=(0, 0, 0, 0),
    )


def renderizar_avatar_3d_vivo(
    t_sec: float,
    texto_cena: str = "",
    jaw_open: float = -1.0,
    v_energy: float = 0.0,
    head_ang: float = 0.0,
    blink: float = 0.0,
    lip_spread: float = 0.0,
    rim_rgb: tuple[int, int, int] = (34, 211, 238),
    altura_saida: int = 540,
    bloco_tipo: str = "",
    scene_idx: int = 0,
    stream_tag: str = "main",
    enfase: float = 0.0,
    media_kind: str = "",
    formato: str = "16x9",
) -> Image.Image | None:
    """
    Gera um frame `PIL.Image` RGBA do avatar 3D realista vivo em 30fps fluidos para
    composição nos layouts híbridos 16:9 e Shorts 9:16. Retorna `None` se indisponível.
    """
    if not avatar_3d_disponivel():
        return None

    try:
        t_val = max(0.0, float(t_sec))
        e_val = max(0.0, min(1.0, float(v_energy)))
        if jaw_open < 0.0:
            jaw_val = min(1.0, e_val * 1.15)
        else:
            jaw_val = max(0.0, min(1.0, float(jaw_open)))
        spr_val = max(-0.42, min(0.34, float(lip_spread)))
        b_val = max(0.0, min(1.0, float(blink)))
        enf_val = max(0.0, min(1.0, float(enfase)))
        r_rgb = (int(rim_rgb[0]), int(rim_rgb[1]), int(rim_rgb[2]))
        h_out = max(120, int(altura_saida))

        pose_desejada = selecionar_pose_semantica(
            texto_cena,
            t_val,
            bloco_tipo=bloco_tipo,
            scene_idx=scene_idx,
            media_kind=media_kind,
            v_energy=e_val,
        )
        eh_916 = ("9x16" in str(formato).lower())
        pose_a, pose_b, blend = _atualizar_transicao_pose(
            stream_tag, pose_desejada, t_val, v_energy=e_val, enfase=enf_val, fmt_916=eh_916
        )
        mk_l = str(media_kind or "").strip().lower()
        olh_midia = pose_b in ("analise_tela_serio", "olhando_tela") or (
            mk_l in ("dashboard_realtime", "video", "clipe", "print_x", "print_reddit", "card", "cartao") and e_val > 0.10
        )
        kin = _atualizar_cinematica(
            stream_tag, t_val, e_val, float(head_ang), enf_val,
            olhando_midia=olh_midia,
            fmt_916=eh_916,
            tem_pergunta=("?" in str(texto_cena or "")),
        )

        tr_cur = _POSE_TRACKER.get(stream_tag)
        outfit_use = str((tr_cur or {}).get("outfit_id") or "")
        if not outfit_use:
            outfit_use = escolher_figurino_contextual(texto_cena)
            if tr_cur is not None:
                tr_cur["outfit_id"] = outfit_use

        bgra_b = _carregar_pose_rgba(pose_b, r_rgb, h_out, outfit_id=outfit_use)
        if bgra_b is None:
            return None

        rig_b = POSE_FACE_RIG.get(pose_b, POSE_FACE_RIG["neutro"])
        if pose_a == pose_b or blend >= 0.995:
            bgra_mix = bgra_b
            rig_mix = rig_b
        else:
            bgra_a = _carregar_pose_rgba(pose_a, r_rgb, h_out, outfit_id=outfit_use)
            if bgra_a is None or bgra_a.shape != bgra_b.shape:
                bgra_mix = bgra_b
                rig_mix = rig_b
            else:
                rig_a = POSE_FACE_RIG.get(pose_a, POSE_FACE_RIG["neutro"])
                bh_m, bw_m = bgra_b.shape[:2]
                ax_e = (rig_a[0] + rig_a[1]) * 0.5 * bw_m
                ay_e = rig_a[2] * bh_m
                bx_e = (rig_b[0] + rig_b[1]) * 0.5 * bw_m
                by_e = rig_b[2] * bh_m
                max_sx = 0.08 * bw_m
                max_sy = 0.08 * bh_m
                dx_e = max(-max_sx, min(max_sx, bx_e - ax_e))
                dy_e = max(-max_sy, min(max_sy, by_e - ay_e))
                bgra_a_al = bgra_a.copy()
                bgra_b_al = bgra_b.copy()
                if abs(dx_e) > 0.35 or abs(dy_e) > 0.35:
                    m_a = np.float32([[1.0, 0.0, dx_e * blend], [0.0, 1.0, dy_e * blend]])
                    m_b = np.float32([[1.0, 0.0, -dx_e * (1.0 - blend)], [0.0, 1.0, -dy_e * (1.0 - blend)]])
                    bgra_a_al = cv2.warpAffine(bgra_a_al, m_a, (bw_m, bh_m), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
                    bgra_b_al = cv2.warpAffine(bgra_b_al, m_b, (bw_m, bh_m), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))

                # Morphing anatômico direcional + troca limpa das mãos (elimina mãos fantasmas em fade)
                arm_a = POSE_ARM_RIG.get(pose_a, POSE_ARM_RIG["neutro"])
                arm_b = POSE_ARM_RIG.get(pose_b, POSE_ARM_RIG["neutro"])
                y_tr = int(bh_m * 0.36)
                lh_tr, lw_tr = bh_m - y_tr, bw_m
                if lh_tr > 24 and lw_tr > 24:
                    xg_t, yg_t, wl_t, wr_t, _, _ = _obter_zonas_bracos(lh_tr, lw_tr)
                    dlx = max(-0.22 * bw_m, min(0.22 * bw_m, (arm_b[0] - arm_a[0]) * bw_m * 0.88))
                    dly = max(-0.22 * bh_m, min(0.22 * bh_m, (arm_b[1] - arm_a[1]) * bh_m * 0.88))
                    drx = max(-0.22 * bw_m, min(0.22 * bw_m, (arm_b[2] - arm_a[2]) * bw_m * 0.88))
                    dry = max(-0.22 * bh_m, min(0.22 * bh_m, (arm_b[3] - arm_a[3]) * bh_m * 0.88))
                    arc_lift = -math.sin(math.pi * blend) * (bh_m * 0.014)

                    # Pose A viaja fisicamente na direção da Pose B enquanto Pose B chega da Pose A
                    mx_a = xg_t - ((dlx * blend) * wl_t + (drx * blend) * wr_t)
                    my_a = yg_t - ((dly * blend + arc_lift) * wl_t + (dry * blend + arc_lift) * wr_t)
                    mx_b = xg_t - ((-dlx * (1.0 - blend)) * wl_t + (-drx * (1.0 - blend)) * wr_t)
                    my_b = yg_t - ((-dly * (1.0 - blend) + arc_lift) * wl_t + (-dry * (1.0 - blend) + arc_lift) * wr_t)

                    bgra_a_al[y_tr:, :] = cv2.remap(
                        bgra_a_al[y_tr:, :], mx_a.astype(np.float32), my_a.astype(np.float32),
                        interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0),
                    )
                    bgra_b_al[y_tr:, :] = cv2.remap(
                        bgra_b_al[y_tr:, :], mx_b.astype(np.float32), my_b.astype(np.float32),
                        interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0),
                    )

                # Troca espacialmente desacoplada: cabeça/tórax faz crossfade suave (blend),
                # enquanto a zona dos braços/mãos faz handoff rápido no ápice do movimento (evita 2 mãos duplicadas!)
                bgra_head_mix = cv2.addWeighted(bgra_b_al, blend, bgra_a_al, 1.0 - blend, 0)
                arm_blend = max(0.0, min(1.0, (blend - 0.36) / 0.28))
                arm_blend = arm_blend * arm_blend * (3.0 - 2.0 * arm_blend)
                bgra_arm_mix = cv2.addWeighted(bgra_b_al, arm_blend, bgra_a_al, 1.0 - arm_blend, 0)
                bgra_mix = bgra_head_mix.copy()
                y_seam_arm = int(bh_m * 0.40)
                band_h = max(8, int(bh_m * 0.06))
                w_band = np.linspace(0.0, 1.0, band_h, dtype=np.float32)[:, None, None]
                bgra_mix[y_seam_arm : y_seam_arm + band_h] = (
                    bgra_head_mix[y_seam_arm : y_seam_arm + band_h].astype(np.float32) * (1.0 - w_band)
                    + bgra_arm_mix[y_seam_arm : y_seam_arm + band_h].astype(np.float32) * w_band
                ).astype(np.uint8)
                bgra_mix[y_seam_arm + band_h :] = bgra_arm_mix[y_seam_arm + band_h :]
                rig_mix = (
                    (rig_a[0] + (dx_e * blend) / max(1.0, bw_m)) * (1.0 - blend) + (rig_b[0] - (dx_e * (1.0 - blend)) / max(1.0, bw_m)) * blend,
                    (rig_a[1] + (dx_e * blend) / max(1.0, bw_m)) * (1.0 - blend) + (rig_b[1] - (dx_e * (1.0 - blend)) / max(1.0, bw_m)) * blend,
                    (rig_a[2] + (dy_e * blend) / max(1.0, bh_m)) * (1.0 - blend) + (rig_b[2] - (dy_e * (1.0 - blend)) / max(1.0, bh_m)) * blend,
                    (rig_a[3] + (dx_e * blend) / max(1.0, bw_m)) * (1.0 - blend) + (rig_b[3] - (dx_e * (1.0 - blend)) / max(1.0, bw_m)) * blend,
                    (rig_a[4] + (dy_e * blend) / max(1.0, bh_m)) * (1.0 - blend) + (rig_b[4] - (dy_e * (1.0 - blend)) / max(1.0, bh_m)) * blend,
                    (rig_a[5] + (dy_e * blend) / max(1.0, bh_m)) * (1.0 - blend) + (rig_b[5] - (dy_e * (1.0 - blend)) / max(1.0, bh_m)) * blend,
                    rig_a[6] * (1.0 - blend) + rig_b[6] * blend,
                    rig_a[7] * (1.0 - blend) + rig_b[7] * blend,
                )

        in_trans = (pose_a != pose_b and 0.0 < blend < 1.0)
        pop_s = (0.015 * math.sin(math.pi * blend)) if in_trans else 0.0
        trans_yaw = (3.2 * math.sin(math.pi * blend) * (1.0 if (scene_idx % 2 == 0) else -1.0)) if in_trans else 0.0
        global _PA_AV_MOD, _PA_AV_TRIED
        _est_psico = ""
        try:
            if not _PA_AV_TRIED:
                _PA_AV_TRIED = True
                try:
                    from robots import psicologia_avancada as _PA_AV_IMP
                except ImportError:
                    import psicologia_avancada as _PA_AV_IMP  # type: ignore
                _PA_AV_MOD = _PA_AV_IMP
            if _PA_AV_MOD is not None:
                _bt_l = str(bloco_tipo or "").strip().lower()
                if _bt_l in ("cta", "ponte", "fechamento"):
                    _prog_ps = 0.92
                elif scene_idx == 0 and t_val < 2.5:
                    _prog_ps = 0.04
                else:
                    _prog_ps = min(0.84, max(0.10, t_val / 45.0))
                _eps_k = (str(texto_cena or "")[:120], int(round(_prog_ps * 12)), eh_916)
                _est_psico = _EST_PSICO_CACHE.get(_eps_k, "")
                if not _est_psico:
                    _est_psico = str(_PA_AV_MOD.detectar_estado_psicologico(texto_cena, _prog_ps, formato="short" if eh_916 else "long"))
                    if len(_EST_PSICO_CACHE) >= 128:
                        _EST_PSICO_CACHE.clear()
                    _EST_PSICO_CACHE[_eps_k] = _est_psico
        except Exception:
            _est_psico = ""
        anim_bgra = _animar_quadro_bgra(
            bgra_mix,
            t_val,
            jaw_val,
            e_val,
            float(head_ang),
            b_val,
            rig_mix,
            lip_spread=spr_val,
            enfase=enf_val,
            pose_id=pose_b,
            kin=kin,
            extra_scale=pop_s,
            extra_yaw=trans_yaw,
            media_kind=media_kind,
            formato=formato,
            estado_psico=_est_psico,
        )
        rgba = np.ascontiguousarray(cv2.cvtColor(anim_bgra, cv2.COLOR_BGRA2RGBA))
        pil_out = Image.frombuffer("RGBA", (rgba.shape[1], rgba.shape[0]), rgba, "raw", "RGBA", 0, 1)
        pil_out.readonly = 0
        pil_out._np_buf = rgba
        pil_out.info["avatar_3d"] = True
        return pil_out
    except Exception:
        return None


def escolher_pose_capa_canal(canal_id: str = "") -> str:
    """Seleciona a pose 3D ideal de capa/thumbnail de acordo com a identidade do canal."""
    cid = (canal_id or os.environ.get("VIDEO_MAKER_CHANNEL") or "").strip().lower()
    mapa = {
        "dossies-gta-6": "apontando",
        "geheime-verborgene-geschichte": "suspense",
        "inside-hidden-tech": "epico_impacto",
    }
    return mapa.get(cid, "rindo_carisma")


def obter_busto_3d_rgba(
    pose: str = "rindo_carisma",
    altura: int = 960,
    cor_rim_rgb: tuple[int, int, int] = (34, 211, 238),
    usar_rim: bool = True,
    recorte_medalhao: bool = False,
    outfit_id: str = "",
) -> Image.Image | None:
    """Retorna o busto 3D MetaHuman recortado em alta definição para thumbnails e capas (com figurino contextual)."""
    if not avatar_3d_disponivel():
        return None
    base_dir = _dir_poses_ativo()
    if base_dir is None:
        return None

    pid = pose if pose in POSE_FILES else "rindo_carisma"
    fpath = base_dir / POSE_FILES[pid]
    if not fpath.exists():
        pid = "rindo_carisma" if (base_dir / POSE_FILES["rindo_carisma"]).exists() else "neutro"
        fpath = base_dir / POSE_FILES[pid]
        if not fpath.exists():
            return None

    out_id = outfit_id if outfit_id in FIGURINOS_3D_CATALOGO else escolher_figurino_contextual()
    h_out = max(120, int(altura))
    r_key = (int(cor_rim_rgb[0]), int(cor_rim_rgb[1]), int(cor_rim_rgb[2]))
    c_key = (pid, h_out, r_key, bool(usar_rim), bool(recorte_medalhao), out_id)
    cached = _BUSTO_3D_CACHE.get(c_key)
    if cached is not None:
        cp = cached.copy()
        cp.info["avatar_3d"] = True
        return cp

    try:
        base_bgra = _MEM_BASE_BGRA.get(pid)
        if base_bgra is None:
            base_bgra = _chroma_verde_para_rgba(fpath)
            _MEM_BASE_BGRA[pid] = base_bgra

        src = base_bgra
        if recorte_medalhao:
            h_cut = max(120, int(round(src.shape[0] * 0.84)))
            src = src[:h_cut, :, :]
            if src.shape[1] >= src.shape[0]:
                novo_w = max(64, int(src.shape[0] * 0.92))
                x_ini = max(0, (src.shape[1] - novo_w) // 2)
                src = src[:, x_ini : x_ini + novo_w, :]

        bh, bw = src.shape[:2]
        nw = max(64, int(round(bw * (h_out / float(max(1, bh))))))
        if recorte_medalhao and nw >= h_out:
            nw = max(64, int(round(h_out * 0.92)))
        interp = cv2.INTER_AREA if h_out < bh else cv2.INTER_CUBIC
        scaled = cv2.resize(src, (nw, h_out), interpolation=interp)
        dressed = _aplicar_figurino_3d_bgra(scaled, out_id)

        styled = _estilizar_pose_bgra(dressed, r_key=r_key, usar_rim=bool(usar_rim), usar_sombra=False)
        rgb = cv2.convertScaleAbs(styled[:, :, :3], alpha=1.06, beta=2)
        styled[:, :, :3] = rgb
        rgba = cv2.cvtColor(styled, cv2.COLOR_BGRA2RGBA)
        pil_im = Image.fromarray(rgba, mode="RGBA")
        pil_im.info["avatar_3d"] = True

        if len(_BUSTO_3D_CACHE) >= 24:
            _BUSTO_3D_CACHE.clear()
        _BUSTO_3D_CACHE[c_key] = pil_im
        out_cp = pil_im.copy()
        out_cp.info["avatar_3d"] = True
        return out_cp
    except Exception:
        return None

