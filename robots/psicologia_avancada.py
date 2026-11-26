#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==============================================================================
   PSICOLOGIA AVANÇADA, NEURO-RETENÇÃO, CORES, LINGUAGEM CORPORAL & 3D
==============================================================================
Motor centralizado de psicologia aplicada à retenção extrema e imersão:
  1. `PALETA_EMOCIONAL_PSICO`: 8 estados psicológicos com assinatura cromática
     BGR, rim-light 3D direcional, vinheta emocional, pulsação hipnótica e
     diretriz de linguagem corporal do avatar.
  2. `detectar_estado_psicologico(...)`: classifica o momento narrativo por
     progresso (0..1) e gatilhos semânticos em PT/EN/DE.
  3. `aplicar_profundidade_3d_frame(...)`: aplica rim-light 3D, vinheta
     respiratória e 2 planos de partículas bokeh 3D em parallax com operações
     OpenCV AVX2 nativas (< 15 ms em 1080p) sem perda de nitidez para 4K.
  4. `aplicar_emenda_loop_visual(...)`: dissolve o último segundo para o
     primeiro quadro real via smoothstep, tornando o recomeço imperceptível.
  5. `construir_diretiva_psicologia_roteiro(...)`: diretrizes avançadas para
     Shorts (loop infinito invisível + dopamina em razão variável) e Longos
     (micro-loops Zeigarnik + pertencimento + ponte indireta de maratona).
==============================================================================
"""
from __future__ import annotations

import math
import os
import re
import subprocess
import threading
import wave
from pathlib import Path
from typing import Any

import cv2
import numpy as np

# ==============================================================================
# 1. PALETA PSICOLÓGICA & LINGUAGEM CORPORAL (8 ESTADOS EMOCIONAIS)
# ==============================================================================
PALETA_EMOCIONAL_PSICO: dict[str, dict[str, Any]] = {
    "gancho_choque": {
        # Vermelho-âmbar sutil: quebra de padrão imediata nos 0-2s sem flash agressivo
        "bgr": (36, 98, 255),
        "rim_alpha": 0.12,
        "vignette": 0.20,
        "pulse_hz": 0.55,
        "pose_sugerida": "inclinado para frente, olhar fixo na câmera, sobrancelha erguida e gesto de impacto imediato",
    },
    "tensao_misterio": {
        # Violeta-índigo profundo: reduz distração periférica e amplia foco tunelar
        "bgr": (215, 72, 138),
        "rim_alpha": 0.10,
        "vignette": 0.22,
        "pulse_hz": 0.30,
        "pose_sugerida": "postura contida e próxima da lente, olhar investigativo, pausas dramáticas antes da frase-chave",
    },
    "revelacao_dopamina": {
        # Ciano-dourado elétrico: recompensa cognitiva e clareza após pico de curiosidade
        "bgr": (255, 212, 48),
        "rim_alpha": 0.11,
        "vignette": 0.14,
        "pulse_hz": 0.42,
        "pose_sugerida": "peito aberto, expressão luminosa de insight, mão apontando para evidência visual na tela",
    },
    "autoridade_ciencia": {
        # Azul-safira técnico: transmite precisão, credibilidade e confiança racional
        "bgr": (245, 152, 58),
        "rim_alpha": 0.07,
        "vignette": 0.12,
        "pulse_hz": 0.25,
        "pose_sugerida": "postura ereta e serena, cabeça firme, gestos simétricos de explicação estruturada",
    },
    "empatia_conexao": {
        # Âmbar quente humano: favorece liberação de ocitocina, acolhimento e identificação
        "bgr": (78, 176, 255),
        "rim_alpha": 0.08,
        "vignette": 0.13,
        "pulse_hz": 0.28,
        "pose_sugerida": "micro-sorriso acolhedor, leve inclinação empática de cabeça, tom de confidência íntima",
    },
    "alerta_urgencia": {
        # Vermelho-laranja crítico: senso de perda iminente (loss aversion) com tensão controlada
        "bgr": (42, 68, 245),
        "rim_alpha": 0.13,
        "vignette": 0.21,
        "pulse_hz": 0.52,
        "pose_sugerida": "gesto firme de advertência, ritmo vocal incisivo, foco rígido sem sorrisos",
    },
    "climax_epico": {
        # Ouro solar cinematográfico: ápice emocional e sensação de grande descoberta
        "bgr": (46, 204, 255),
        "rim_alpha": 0.12,
        "vignette": 0.16,
        "pulse_hz": 0.45,
        "pose_sugerida": "expressão expansiva de impacto, variação ampla de entonação e ênfase no clímax",
    },
    "ponte_proximo": {
        # Ciano-magenta hipnótico: mantém circuito Zeigarnik aberto para loop ou próximo vídeo
        "bgr": (235, 145, 195),
        "rim_alpha": 0.09,
        "vignette": 0.17,
        "pulse_hz": 0.35,
        "pose_sugerida": "ritmo contínuo sem tom de despedida, olhar de continuidade apontando para o próximo mistério",
    },
}

_KW_MISTERIO = re.compile(
    r"\b(segredo|ocult|escondid|mister|bizarro|ningu[eé]m|vazou|censurad|proibid|sombra|bastidor|"
    r"secret|hidden|mystery|nobody|leaked|banned|dark|behind|geheim|versteckt|r[aä]tsel|niemand)\b",
    re.I,
)
_KW_ALERTA = re.compile(
    r"\b(alerta|perigo|cuidado|erro|armadilha|risco|urgente|nunca|pare|destr[oó]i|culpa|tra[ií]|"
    r"warning|danger|mistake|trap|risk|urgent|never|stop|ruin|achtung|gefahr|fehler|falle|warnung)\b",
    re.I,
)
_KW_REVELACAO = re.compile(
    r"\b(revel|descobr|verdade|prova|bilh[oõ]|milh[oõ]|chocan|incr[ií]vel|exatament|motivo|porque|"
    r"reveal|discover|truth|proof|billion|million|shocking|reason|entdeck|wahrheit|beweis|grund)\b|\d+[%xX]?",
    re.I,
)
_KW_CIENCIA = re.compile(
    r"\b(estudo|pesquisa|ci[eê]ncia|psicolog|c[eé]rebro|dopamina|neuro|dados|estat[ií]st|c[oó]digo|"
    r"study|research|science|psycholog|brain|dopamine|data|engine|studie|forschung|gehirn|daten)\b",
    re.I,
)
_KW_EMPATIA = re.compile(
    r"\b(voc[eê]|sua|seu|fam[ií]lia|m[aã]e|pai|filh[oa]|sent|cora[cç][aã]o|vida|dor|amor|sozinh|"
    r"you|your|family|mother|father|feel|heart|life|pain|love|du|dein|familie|mutter|vater|herz)\b",
    re.I,
)

# Cache de geometria base por (h, w) + buffers reutilizáveis por thread (zero-alloc)
_GEO_CACHE: dict[tuple[int, int], dict[str, np.ndarray]] = {}
_GEO_LOCK = threading.Lock()
_TLS_BUF = threading.local()


def _obter_buffers_tls(h: int, w: int, bh: int, bw: int) -> dict[str, np.ndarray]:
    """Reutiliza buffers contíguos por thread e resolução para evitar alocações e GC."""
    bufs = getattr(_TLS_BUF, "bufs", None)
    key = (int(h), int(w), int(bh), int(bw))
    if bufs is None or bufs.get("key") != key:
        bufs = {
            "key": key,
            "overlay_low": np.zeros((bh, bw, 3), dtype=np.uint8),
            "bokeh_low": np.zeros((bh, bw, 3), dtype=np.uint8),
            "bokeh_blur": np.zeros((bh, bw, 3), dtype=np.uint8),
            "vig_3_low": np.zeros((bh, bw, 3), dtype=np.uint8),
            "vig_3_full": np.empty((h, w, 3), dtype=np.uint8),
            "overlay_full": np.empty((h, w, 3), dtype=np.uint8),
        }
        _TLS_BUF.bufs = bufs
    return bufs


def _obter_geometria_3d(h: int, w: int) -> dict[str, np.ndarray]:
    """Pré-calcula mapas normalizados `(h, w)` uma única vez por resolução (fast-path lock-free)."""
    key = (int(h), int(w))
    cached = _GEO_CACHE.get(key)
    if cached is not None:
        return cached
    with _GEO_LOCK:
        cached = _GEO_CACHE.get(key)
        if cached is not None:
            return cached

        # Calcula em grade 1/4 e amplia com INTER_LINEAR (gradiente perfeitamente liso e instantâneo)
        sw = max(64, w // 4)
        sh = max(64, h // 4)
        xs = np.linspace(-1.0, 1.0, sw, dtype=np.float32)
        ys = np.linspace(-1.0, 1.0, sh, dtype=np.float32)
        gx, gy = np.meshgrid(xs, ys)

        # Vinheta elíptica centrada ligeiramente acima (terço dos olhos / legenda)
        dist_v = np.sqrt((gx * 0.92) ** 2 + ((gy + 0.06) * 1.04) ** 2)
        vig_small = np.clip((dist_v - 0.56) / 0.88, 0.0, 1.0) ** 1.75
        vig_low = np.clip(vig_small * 255.0, 0, 255).astype(np.uint8)

        # Rim-light direcional nas laterais e topo para recorte 3D de profundidade
        edge_lr = np.clip((np.abs(gx) - 0.62) / 0.38, 0.0, 1.0) ** 1.9
        edge_top = np.clip(((-gy) - 0.55) / 0.45, 0.0, 1.0) ** 2.0
        rim_small = np.clip(edge_lr * 0.85 + edge_top * 0.55, 0.0, 1.0)
        rim_low = np.clip(rim_small * 255.0, 0, 255).astype(np.uint8)

        data = {"vig_low": vig_low, "rim_low": rim_low, "sw": sw, "sh": sh}
        if len(_GEO_CACHE) >= 8:
            _GEO_CACHE.clear()
        _GEO_CACHE[key] = data
        return data


def detectar_estado_psicologico(texto: str, progresso: float, formato: str = "short") -> str:
    """Classifica o estado psicológico ideal para o trecho com base em progresso e gatilhos."""
    p = min(1.0, max(0.0, float(progresso)))
    txt = str(texto or "")
    if p < 0.08:
        return "gancho_choque"
    if p >= 0.88:
        return "ponte_proximo"
    if _KW_ALERTA.search(txt):
        return "alerta_urgencia"
    if _KW_MISTERIO.search(txt):
        return "tensao_misterio"
    if _KW_EMPATIA.search(txt) and not _KW_CIENCIA.search(txt):
        return "empatia_conexao"
    if _KW_CIENCIA.search(txt) and p < 0.72:
        return "autoridade_ciencia"
    if _KW_REVELACAO.search(txt):
        return "revelacao_dopamina"
    if 0.62 <= p < 0.88:
        return "climax_epico"
    return "revelacao_dopamina" if str(formato).lower() == "short" else "autoridade_ciencia"


_LUT_PSICO_CACHE: dict[tuple[str, int, int, int], np.ndarray | None] = {}
_BOKEH_SPRITE_CACHE: dict[tuple[int, int, int, int, int], np.ndarray] = {}
_RUST_POST_FN = None
_RUST_POST_LOW_FN = None
_RUST_POST_TRIED = False


def _obter_bokeh_sprite_bgr(rad: int, sigma_q: int, col_bgr: tuple[int, int, int]) -> np.ndarray:
    """Pré-renderiza e borra 1x cada bolinha bokeh em sprite pequeno (elimina GaussianBlur 480x270/quadro)."""
    key = (int(rad), int(sigma_q), int(col_bgr[0]), int(col_bgr[1]), int(col_bgr[2]))
    sp = _BOKEH_SPRITE_CACHE.get(key)
    if sp is not None:
        return sp
    sigma = sigma_q / 10.0
    pad = max(4, int(math.ceil(sigma * 3.0)) + 2)
    half = max(2, int(rad)) + pad
    sz = half * 2 + 1
    patch = np.zeros((sz, sz, 3), dtype=np.uint8)
    cv2.circle(patch, (half, half), int(rad), col_bgr, -1, cv2.LINE_AA)
    sp = cv2.GaussianBlur(patch, (0, 0), sigmaX=sigma)
    if len(_BOKEH_SPRITE_CACHE) >= 96:
        _BOKEH_SPRITE_CACHE.clear()
    _BOKEH_SPRITE_CACHE[key] = sp
    return sp


def _obter_rust_post_fns():
    global _RUST_POST_FN, _RUST_POST_LOW_FN, _RUST_POST_TRIED
    if _RUST_POST_TRIED:
        return _RUST_POST_LOW_FN, _RUST_POST_FN
    _RUST_POST_TRIED = True
    try:
        try:
            from robots import native_rs as _NRS_PA
        except ImportError:
            import native_rs as _NRS_PA  # type: ignore
        if _NRS_PA.rust_v3_disponivel():
            _RUST_POST_LOW_FN = _NRS_PA.fused_vig_lut_add_bgr_low
        if _NRS_PA.rust_disponivel():
            _RUST_POST_FN = _NRS_PA.fused_vig_lut_add_bgr
    except Exception:
        _RUST_POST_LOW_FN = None
        _RUST_POST_FN = None
    return _RUST_POST_LOW_FN, _RUST_POST_FN


def _obter_rust_post_fn():
    _, fn = _obter_rust_post_fns()
    return fn


def _obter_lut_respiracao_cor(
    estado: str,
    pulso: float,
    inten: float,
    punch_pulso: float = 0.0,
) -> np.ndarray | None:
    """
    Retorna LUT `(1, 256, 3)` em cache combinando:
      - S-Curve filmic contrast sutil (aprofundamento limpo de sombras e brilho de realces)
      - Split-Toning emocional complementar (sombras vs realces)
      - Micro-lift luminoso opcional em `punch_pulso > 0.05`
    """
    est = str(estado or "").strip().lower()
    f = max(0.0, min(1.0, float(pulso) * min(1.0, float(inten))))
    pp = max(0.0, min(1.0, float(punch_pulso)))
    if f <= 0.02 and pp <= 0.05:
        return None

    ck = (est, int(round(f * 50.0)), int(round(pp * 20.0)), 1)
    if ck in _LUT_PSICO_CACHE:
        return _LUT_PSICO_CACHE[ck]

    # Parâmetros (sh_b, sh_g, sh_r, hi_b, hi_g, hi_r, contrast_k) em espaço normalizado 0..1
    if est in ("alerta", "alerta_urgencia", "misterio", "tensao_misterio"):
        split = (0.032, 0.008, -0.026, 0.018, 0.004, -0.014, 0.042)
    elif est == "autoridade_ciencia":
        split = (0.024, 0.006, -0.018, 0.014, 0.004, -0.010, 0.028)
    elif est in ("revelacao", "revelacao_dopamina", "climax", "climax_epico", "gancho_choque"):
        ck_v = 0.042 if est == "gancho_choque" else 0.036
        split = (0.018, 0.002, -0.014, -0.022, 0.016, 0.036, ck_v)
    elif est == "empatia_conexao":
        split = (-0.006, 0.006, 0.012, -0.020, 0.015, 0.032, 0.026)
    elif est == "ponte_proximo":
        split = (0.020, -0.004, 0.012, 0.022, 0.006, 0.020, 0.028)
    else:
        return None

    sh_b, sh_g, sh_r, hi_b, hi_g, hi_r, contrast_k = split
    x = np.arange(256, dtype=np.float32) / 255.0
    c_eff = contrast_k * (0.65 + 0.35 * f)
    s_base = x - c_eff * np.sin(2.0 * math.pi * x)
    sh = (1.0 - x) ** 2
    hi = x ** 2
    punch_lift = (0.035 * pp * hi) if pp > 0.05 else 0.0

    lut = np.empty((1, 256, 3), dtype=np.uint8)
    for ci, (ks, kh) in enumerate(((sh_b, hi_b), (sh_g, hi_g), (sh_r, hi_r))):
        lut[0, :, ci] = np.clip((s_base + f * (ks * sh + kh * hi) + punch_lift) * 255.0, 0.0, 255.0).astype(np.uint8)
    if len(_LUT_PSICO_CACHE) >= 256:
        _LUT_PSICO_CACHE.clear()
    _LUT_PSICO_CACHE[ck] = lut
    return lut


def aplicar_profundidade_3d_frame(
    frame_bgr: np.ndarray,
    t: float,
    estado: str = "revelacao_dopamina",
    intensidade: float = 1.0,
    punch_pulso: float = 0.0,
    spotlight_pulso: float = 0.0,
    lut_extra: np.ndarray | None = None,
) -> np.ndarray:
    """
    Aplica camada rápida de imersão 3D e psicologia das cores preservando nitidez total para 4K:
      1) Vinheta emocional com micro-pulsação hipnótica (`pulse_hz`) + Spotlight de Flow
      2) Respiração sutil de cor/contraste por estado emocional (fundida com `lut_extra` HDR em 1 passe!)
      3) Punch-in visual sutil (até 1.032x) sincronizado às entradas de bloco
      4) Rim-light direcional 3D + 2 planos de partículas bokeh 3D em parallax
      * Quando o micro-módulo nativo Rust está disponível, funde (Vinheta + LUT combinada + Overlay)
        em 1 única passada multi-thread SIMD sobre a RAM (0 cópias extras!).
    """
    if frame_bgr is None or not isinstance(frame_bgr, np.ndarray) or frame_bgr.ndim != 3:
        return frame_bgr
    try:
        h, w = frame_bgr.shape[:2]
        if h < 64 or w < 64:
            return frame_bgr

        cfg = PALETA_EMOCIONAL_PSICO.get(estado, PALETA_EMOCIONAL_PSICO["revelacao_dopamina"])
        inten = max(0.0, min(1.5, float(intensidade)))
        if inten <= 0.01:
            return cv2.LUT(frame_bgr, lut_extra) if lut_extra is not None else frame_bgr

        src = frame_bgr
        pp = max(0.0, min(1.0, float(punch_pulso)))
        if pp > 0.01:
            zoom = 1.0 + 0.032 * pp
            cw = max(32, min(w, int(round(w / zoom))))
            ch = max(32, min(h, int(round(h / zoom))))
            x0 = (w - cw) // 2
            y0 = (h - ch) // 2
            src = cv2.resize(frame_bgr[y0 : y0 + ch, x0 : x0 + cw], (w, h), interpolation=cv2.INTER_LINEAR)

        pulse_hz = float(cfg.get("pulse_hz", 0.7))
        pulse = 0.86 + 0.14 * math.sin(2.0 * math.pi * pulse_hz * float(t))
        geo = _obter_geometria_3d(h, w)
        bw, bh = int(geo["sw"]), int(geo["sh"])
        bufs = _obter_buffers_tls(h, w, bh, bw)

        # 1) Prepara vinheta emocional 1/4 + LUT combinada (HDR + Psicologia)
        spot_add = 0.12 * max(0.0, min(1.0, float(spotlight_pulso)))
        vig_strength = min(0.50, float(cfg.get("vignette", 0.20)) * inten * pulse + spot_add)
        vig_low = cv2.convertScaleAbs(geo["vig_low"], alpha=-vig_strength, beta=255.0)

        lut_psico = _obter_lut_respiracao_cor(estado, pulse, inten, punch_pulso=pp)
        if lut_extra is not None and lut_psico is not None:
            # Composição exata das 2 LUTs: aplica lut_extra (HDR) e depois lut_psico em 1 única tabela 256x3!
            lut_final = cv2.LUT(lut_extra, lut_psico)
        elif lut_psico is not None:
            lut_final = lut_psico
        else:
            lut_final = lut_extra

        # 2) Rim-light 3D + 2 planos de partículas bokeh 3D combinados em 1/4
        b_c, g_c, r_c = cfg["bgr"]
        overlay_low = bufs["overlay_low"]
        overlay_low.fill(0)
        rim_gain = min(0.32, float(cfg.get("rim_alpha", 0.14)) * inten * (0.9 + 0.15 * pulse))
        if rim_gain > 0.01:
            rim_m = geo["rim_low"]
            overlay_low[:, :, 0] = cv2.convertScaleAbs(rim_m, alpha=(b_c / 255.0) * rim_gain)
            overlay_low[:, :, 1] = cv2.convertScaleAbs(rim_m, alpha=(g_c / 255.0) * rim_gain)
            overlay_low[:, :, 2] = cv2.convertScaleAbs(rim_m, alpha=(r_c / 255.0) * rim_gain)

        tf = float(t)
        sig_q = 22 if min(bw, bh) > 150 else 14
        for layer in (0, 1):
            n_pts = 7 if layer == 0 else 5
            speed = 0.045 if layer == 0 else 0.115
            rad = max(2, int(round(min(bw, bh) * (0.012 if layer == 0 else 0.022))))
            alpha_p = (0.16 if layer == 0 else 0.24) * inten
            col_p = (
                int(min(255, b_c * alpha_p)),
                int(min(255, g_c * alpha_p)),
                int(min(255, r_c * alpha_p)),
            )
            sp = _obter_bokeh_sprite_bgr(rad, sig_q, col_p)
            sh_sp, sw_sp = sp.shape[:2]
            hr_y, hr_x = sh_sp // 2, sw_sp // 2
            for idx in range(n_pts):
                seed = (idx + 1) * (1.37 if layer == 0 else 2.41)
                px = int(((math.sin(seed * 3.1 + tf * speed * 1.3) * 0.5 + 0.5) * 0.92 + 0.04) * bw)
                py_f = (seed * 0.29 - tf * speed + 0.05 * math.cos(tf * 0.8 + seed)) % 1.0
                py = int(py_f * bh)
                if 0.26 * bw < px < 0.74 * bw and 0.22 * bh < py < 0.78 * bh:
                    px = int(0.14 * bw) if (idx % 2 == 0) else int(0.86 * bw)
                dx0, dy0 = px - hr_x, py - hr_y
                x1, y1 = max(0, dx0), max(0, dy0)
                x2, y2 = min(bw, dx0 + sw_sp), min(bh, dy0 + sh_sp)
                if x2 > x1 and y2 > y1:
                    sx1, sy1 = x1 - dx0, y1 - dy0
                    roi_ov = overlay_low[y1:y2, x1:x2]
                    cv2.add(roi_ov, sp[sy1 : sy1 + (y2 - y1), sx1 : sx1 + (x2 - x1)], dst=roi_ov)

        # Caminho ultrarrápido Rust v3 (lê vig_low e overlay_low direto do cache L2 -> 0 cv2.resize Full HD!)
        rust_low_fn, rust_fn = _obter_rust_post_fns()
        if rust_low_fn is not None:
            out_rs = src if src.flags["C_CONTIGUOUS"] else np.ascontiguousarray(src)
            rust_low_fn(out_rs, vig_low, overlay_low, lut_extra, lut_psico)
            return out_rs

        if rust_fn is not None:
            vig_1_full = bufs.get("vig_1_full")
            if vig_1_full is None or vig_1_full.shape != (h, w):
                vig_1_full = np.empty((h, w), dtype=np.uint8)
                bufs["vig_1_full"] = vig_1_full
            cv2.resize(vig_low, (w, h), dst=vig_1_full, interpolation=cv2.INTER_LINEAR)
            overlay_full = bufs["overlay_full"]
            cv2.resize(overlay_low, (w, h), dst=overlay_full, interpolation=cv2.INTER_LINEAR)
            out_rs = src if src.flags["C_CONTIGUOUS"] else np.ascontiguousarray(src)
            rust_fn(out_rs, vig_1_full, overlay_full, lut_extra, lut_psico)
            return out_rs

        # Fallback OpenCV AVX2 in-place (com LUT combinada em 1 passe)
        vig_3_low = bufs["vig_3_low"]
        vig_3_low[:, :, 0] = vig_low
        vig_3_low[:, :, 1] = vig_low
        vig_3_low[:, :, 2] = vig_low
        vig_3_full = bufs["vig_3_full"]
        cv2.resize(vig_3_low, (w, h), dst=vig_3_full, interpolation=cv2.INTER_LINEAR)
        out = cv2.multiply(src, vig_3_full, scale=1.0 / 255.0, dtype=cv2.CV_8U)
        if lut_final is not None:
            cv2.LUT(out, lut_final, dst=out)
        overlay_full = bufs["overlay_full"]
        cv2.resize(overlay_low, (w, h), dst=overlay_full, interpolation=cv2.INTER_LINEAR)
        cv2.add(out, overlay_full, dst=out)
        return out
    except Exception:
        return frame_bgr


def aplicar_emenda_loop_visual(
    frame_atual: np.ndarray,
    frame_inicio: np.ndarray | None,
    progresso_fim: float,
) -> np.ndarray:
    """
    Suaviza os últimos quadros rumo ao `frame_inicio` usando curva smoothstep para criar
    transição circular imperceptível (loop infinito em Shorts).
    """
    if frame_atual is None or frame_inicio is None:
        return frame_atual
    try:
        p = min(1.0, max(0.0, float(progresso_fim)))
        if p <= 0.0:
            return frame_atual
        alpha_ini = p * p * (3.0 - 2.0 * p)
        ref = frame_inicio
        if ref.shape[:2] != frame_atual.shape[:2]:
            ref = cv2.resize(ref, (frame_atual.shape[1], frame_atual.shape[0]), interpolation=cv2.INTER_LINEAR)
        return cv2.addWeighted(frame_atual, 1.0 - alpha_ini, ref, alpha_ini, 0.0)
    except Exception:
        return frame_atual


_RE_REVELACAO_PSICO_SFX = re.compile(
    r"\b(segredo|escondid|ningu[eé]m|ocult|revela|verdade|mist[eé]r|choque|"
    r"secret|hidden|nobody|reveal|truth|mystery|shock)\b",
    re.I,
)
_RE_TENSAO_HEARTBEAT = re.compile(
    r"\b(segredo|ocult|mist[eé]r|alerta|perigo|urgente|ningu[eé]m|"
    r"secret|hidden|mystery|warning|danger|nobody)\b",
    re.I,
)


def _sintetizar_sweep_stereo(
    buf: np.ndarray,
    idx_ini: int,
    n_amostras: int,
    f0: float,
    f1: float,
    ganho: float,
    sr: int,
    modo: str = "rise",
) -> None:
    """Soma uma varredura senoidal limpa (`rise` ascendente ou `drop` sub-bass) em `buf[idx_ini:]`."""
    if n_amostras <= 16 or idx_ini >= len(buf) or idx_ini + n_amostras <= 0:
        return
    seg_s = max(0, idx_ini)
    seg_e = min(len(buf), idx_ini + n_amostras)
    if seg_e <= seg_s:
        return
    u_full = np.arange(n_amostras, dtype=np.float32) / float(max(1, n_amostras - 1))
    t_full = np.arange(n_amostras, dtype=np.float32) / float(sr)
    dur_s = max(1e-4, float(n_amostras) / float(sr))
    phase = 2.0 * math.pi * (f0 * t_full + 0.5 * (f1 - f0) * (t_full * t_full) / dur_s)
    if modo == "rise":
        env = (u_full ** 1.5) * np.minimum(1.0, (1.0 - u_full) * 28.0)
    else:
        env = np.minimum(1.0, u_full * 35.0) * np.exp(-5.0 * u_full)
    wave_s = (np.sin(phase) * env * float(ganho)).astype(np.float32)
    off0 = seg_s - idx_ini
    off1 = off0 + (seg_e - seg_s)
    buf[seg_s:seg_e, 0] += wave_s[off0:off1]
    buf[seg_s:seg_e, 1] += wave_s[off0:off1]


def _sintetizar_chime_stereo(buf: np.ndarray, idx_ini: int, sr: int, ganho: float = 0.045) -> None:
    """Soma micro-chime harmônico (`880 Hz + 1320 Hz`, decaimento `0.11s`) para recompensar trocas de card/cena."""
    n_amostras = int(round(0.11 * sr))
    if n_amostras <= 16 or idx_ini < 0 or idx_ini >= len(buf):
        return
    seg_e = min(len(buf), idx_ini + n_amostras)
    n_real = seg_e - idx_ini
    t_arr = np.arange(n_real, dtype=np.float32) / float(sr)
    u_arr = t_arr / 0.11
    env = np.minimum(1.0, t_arr / 0.004) * np.exp(-6.2 * u_arr)
    sig = ((0.65 * np.sin(2.0 * math.pi * 880.0 * t_arr) + 0.35 * np.sin(2.0 * math.pi * 1320.0 * t_arr)) * env * float(ganho)).astype(np.float32)
    buf[idx_ini:seg_e, 0] += sig
    buf[idx_ini:seg_e, 1] += sig


def _sintetizar_sparkle_stereo(buf: np.ndarray, idx_ini: int, sr: int, ganho: float = 0.042) -> None:
    """Soma recompensa espacial em quinta justa (880 Hz L -> 1320 Hz R com +35 ms de defasagem)."""
    n_tone = int(round(0.12 * sr))
    lag = int(round(0.035 * sr))
    if n_tone <= 16 or idx_ini < 0 or idx_ini >= len(buf):
        return
    for ch, f_hz, st in ((0, 880.0, idx_ini), (1, 1320.0, idx_ini + lag)):
        if st < 0 or st >= len(buf):
            continue
        en = min(len(buf), st + n_tone)
        t_arr = np.arange(en - st, dtype=np.float32) / float(sr)
        env = np.minimum(1.0, t_arr / 0.004) * np.exp(-5.8 * (t_arr / 0.12))
        sig = ((0.82 * np.sin(2.0 * math.pi * f_hz * t_arr) + 0.18 * np.sin(4.0 * math.pi * f_hz * t_arr)) * env * float(ganho)).astype(np.float32)
        buf[st:en, ch] += sig


def _sintetizar_heartbeat_sub(buf: np.ndarray, idx_ini: int, sr: int, ganho: float = 0.040) -> None:
    """Soma pulso cardíaco sub-grave subliminar (`52 Hz`, dois batimentos `0.00s` e `+0.22s`, `-28 dB`)."""
    n_pulse = int(round(0.10 * sr))
    gap = int(round(0.22 * sr))
    # Evita colidir com a costura de loop nos extremos do buffer
    if n_pulse <= 16 or idx_ini < int(0.08 * sr) or idx_ini + gap + n_pulse >= len(buf) - int(0.18 * sr):
        return
    t_arr = np.arange(n_pulse, dtype=np.float32) / float(sr)
    env = np.minimum(1.0, t_arr / 0.004) * np.exp(-5.0 * (t_arr / 0.10))
    wave_hb = (np.sin(2.0 * math.pi * 52.0 * t_arr) * env * float(ganho)).astype(np.float32)
    for st, amp in ((idx_ini, 1.0), (idx_ini + gap, 0.72)):
        en = min(len(buf), st + n_pulse)
        n_r = en - st
        buf[st:en, 0] += wave_hb[:n_r] * amp
        buf[st:en, 1] += wave_hb[:n_r] * amp


def _escrever_wav_stereo_16(saida_wav: Path, samples: np.ndarray, sr: int) -> Path:
    pcm = np.clip(samples, -0.98, 0.98)
    pcm_i16 = (pcm * 32767.0).astype(np.int16)
    saida_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(saida_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(int(sr))
        wf.writeframes(pcm_i16.tobytes())
    return saida_wav


def preparar_trilha_loop_invisivel(
    trilha_in: Path,
    duracao: float,
    pasta: Path,
    ffmpeg: str = "ffmpeg",
) -> Path:
    """
    Transforma a trilha sonora em um loop circular perfeitamente imperceptível:
      1) Wrap-Around Crossfade (0.40s): dobra a continuação pós-duracao sobre t=0..0.40s via cos²
      2) Riser de Costura nos últimos 0.35s (90 -> 220 Hz) resolvendo em sub-bass suave (62 -> 42 Hz) em t=0.00s
    """
    trilha_in = Path(trilha_in)
    if not trilha_in.exists() or float(duracao) <= 1.0:
        return trilha_in
    sr = 48000
    dur = float(duracao)
    pasta = Path(pasta)
    tmp_ext = pasta / "_trilha_ext_loop_tmp.wav"
    saida_wav = pasta / "trilha_loop_invisivel.wav"
    try:
        dur_ext = dur + 0.45
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        r = subprocess.run(
            [
                ffmpeg, "-y", "-loglevel", "error",
                "-stream_loop", "-1", "-i", str(trilha_in),
                "-t", f"{dur_ext:.3f}",
                "-ar", str(sr), "-ac", "2", "-c:a", "pcm_s16le",
                str(tmp_ext),
            ],
            capture_output=True,
            creationflags=flags,
            timeout=45,
        )
        if r.returncode != 0 or not tmp_ext.exists() or tmp_ext.stat().st_size < 1000:
            return trilha_in

        with wave.open(str(tmp_ext), "rb") as wf:
            n_ch = wf.getnchannels()
            sw = wf.getsampwidth()
            sr = wf.getframerate()
            raw = wf.readframes(wf.getnframes())
        if n_ch != 2 or sw != 2:
            return trilha_in

        samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32).reshape(-1, 2) / 32768.0
        n_dur = int(round(dur * sr))
        if n_dur <= 64:
            return trilha_in

        if len(samples) < n_dur:
            core = np.zeros((n_dur, 2), dtype=np.float32)
            core[: len(samples)] = samples
        else:
            core = samples[:n_dur].copy()

        n_wrap = min(int(round(0.40 * sr)), n_dur // 3, max(0, len(samples) - n_dur))
        if n_wrap > 32:
            tail_extra = samples[n_dur : n_dur + n_wrap]
            t_lin = np.linspace(0.0, 1.0, n_wrap, dtype=np.float32)[:, None]
            w_in = 0.5 * (1.0 - np.cos(math.pi * t_lin))
            w_out = 1.0 - w_in
            core[:n_wrap] = tail_extra * w_out + core[:n_wrap] * w_in

        # Riser ascendente no fecho resolvendo em sub-bass quente exatamente em t=0.00s do recomeço
        n_riser = min(int(round(0.35 * sr)), n_dur // 4)
        if n_riser > 32:
            _sintetizar_sweep_stereo(core, n_dur - n_riser, n_riser, 90.0, 220.0, 0.075, sr, modo="rise")
        n_sub = min(int(round(0.28 * sr)), n_dur // 4)
        if n_sub > 32:
            _sintetizar_sweep_stereo(core, 0, n_sub, 62.0, 42.0, 0.11, sr, modo="drop")

        return _escrever_wav_stereo_16(saida_wav, core, sr)
    except Exception:
        return trilha_in
    finally:
        try:
            tmp_ext.unlink(missing_ok=True)
        except Exception:
            pass


def gerar_camada_psicoacustica_wav(
    blocos: list[dict],
    marcas_blocos: list[tuple[float, float]],
    duracao: float,
    saida_wav: Path,
    sr: int = 48000,
) -> Path | None:
    """
    Sintetiza complexo psicoacústico subliminar de retenção e dopamina (-20 a -32 dB):
      - Pulso binaural de foco pleno (110 Hz L / 124 Hz R = 14 Hz Beta-Baixo em ciclos exatos sem clique no loop)
      - Micro-heartbeat sub-grave (52 Hz em -28 dB) nos blocos de tensão/mistério/alerta
      - Sub-drop suave (85 -> 52 Hz, 0.18s) no impacto inicial dos blocos
      - Riser de tensão sutil (110 -> 260 Hz, 0.32s) antes de blocos de revelação/mistério
      - Reward Sparkle estéreo (880 Hz L -> 1320 Hz R, +35 ms) em revelações/clímax e chime harmônico nas transições
    """
    dur = float(duracao or 0.0)
    if dur <= 0.5 or not marcas_blocos:
        return None
    try:
        n_dur = max(1, int(round(dur * sr)))
        buf = np.zeros((n_dur, 2), dtype=np.float32)

        # 1) Pulso binaural de foco pleno (14 Hz Beta-Baixo em -32 dB, fase fechada no ciclo inteiro do vídeo!)
        dur_real = float(n_dur) / float(sr)
        f_bin_l = max(1.0, round(110.0 * dur_real)) / dur_real
        f_bin_r = max(1.0, round(124.0 * dur_real)) / dur_real
        t_axis = np.arange(n_dur, dtype=np.float64) / float(sr)
        buf[:, 0] += (0.022 * np.sin(2.0 * math.pi * f_bin_l * t_axis)).astype(np.float32)
        buf[:, 1] += (0.022 * np.sin(2.0 * math.pi * f_bin_r * t_axis)).astype(np.float32)

        n_drop = int(round(0.18 * sr))
        n_riser = int(round(0.32 * sr))

        for bi, pair in enumerate(marcas_blocos):
            t_ini = float(pair[0])
            if t_ini < 0.0 or t_ini >= dur:
                continue
            b = blocos[bi] if bi < len(blocos) else {}
            txt_b = f"{b.get('badge', '')} {b.get('texto', '')}"
            tipo_b = str(b.get("tipo") or "").strip().lower()
            eh_rev = bool(_RE_REVELACAO_PSICO_SFX.search(txt_b)) or (tipo_b in ("revelacao", "virada", "climax"))
            eh_ten = bool(_RE_TENSAO_HEARTBEAT.search(txt_b))
            idx_ini = int(round(t_ini * sr))
            if bi > 0:
                _sintetizar_sweep_stereo(buf, idx_ini, n_drop, 85.0, 52.0, 0.095, sr, modo="drop")
                if eh_rev:
                    _sintetizar_sparkle_stereo(buf, idx_ini, sr, ganho=0.042)
                else:
                    _sintetizar_chime_stereo(buf, idx_ini, sr, ganho=0.045)
            if eh_rev and t_ini >= 0.34:
                _sintetizar_sweep_stereo(buf, max(0, idx_ini - n_riser), n_riser, 110.0, 260.0, 0.055, sr, modo="rise")
            if eh_ten:
                _sintetizar_heartbeat_sub(buf, idx_ini + int(round(0.28 * sr)), sr, ganho=0.040)

        # Teto de segurança (-9 dBFS max) para permanecer subliminar e nunca clipar na mixagem
        peak = float(np.max(np.abs(buf)))
        if peak > 0.32:
            buf *= (0.32 / peak)
        return _escrever_wav_stereo_16(Path(saida_wav), buf, sr)
    except Exception:
        return None


def construir_diretiva_psicologia_roteiro(formato: str = "short") -> str:
    """
    Gera diretriz avançada de psicologia comportamental, comunicação e ritmo para prompts de roteiro.
    """
    fmt = str(formato or "short").strip().lower()
    if fmt == "short":
        return (
            "\n\n[NEURO-PSICOLOGIA AVANÇADA DE RETENÇÃO & DOPAMINA — SHORTS]\n"
            "• Dissonância Cognitiva Imediata (0-2s): comece direto no conflito, segredo ou erro de predição — zero saudações ou preâmbulos.\n"
            "• Efeito Zeigarnik em Cascata: NUNCA feche uma curiosidade antes de abrir a próxima — quando o Short termina, o cérebro ainda deve segurar uma pergunta aberta que só fecha no loop ou na continuação.\n"
            "• Ritmo de Combo 2+1 (Recompensa Variável): entregue 2 fatos rápidos seguidos de 1 virada/quebra de expectativa pesada para impedir habituação.\n"
            "• Micro-Desafio de Jogador: insira 1 convite rápido de percepção ('repara bem nesse detalhe... você conseguiu ver?') para ativar conferência e replay natural.\n"
            "• Escolha Identitária (Clã/Lado): provoque escolha rápida de identidade ('Você é do time A ou time B?') em vez de pergunta genérica.\n"
            "• Espelhamento de Identidade ('você percebeu'): use frases de cumplicidade em 2ª pessoa que validam a atenção de quem assiste ('quase ninguém pausou aqui, mas você vai notar...').\n"
            "• Variação Vocal e Corporal Implícita: use frases curtas nos momentos de alerta/impacto e frases acolhedoras de confidência nos pontos emocionais.\n"
            "• Loop Circular 100% Invisível: termine o último bloco no meio de uma conexão causal que se encaixe gramaticalmente na PRIMEIRA palavra do Bloco 1.\n"
        )
    return (
        "\n\n[NEURO-PSICOLOGIA AVANÇADA DE IMERSÃO, RETENÇÃO & MARATONA — VÍDEO LONGO 4K]\n"
        "• Micro-Loops Zeigarnik em Cascata: NUNCA encerre a última curiosidade antes de plantar a próxima pergunta maior para manter a atenção presa entre capítulos.\n"
        "• Ritmo de Combo 2+1 (Recompensa Variável): alterne 2 provas ou contextos ágeis com 1 grande virada narrativa que redefine tudo o que veio antes.\n"
        "• Micro-Desafio de Jogador: lance pequenos desafios de observação antes de grandes revelações ('observe esse detalhe antes de eu te mostrar o motivo...') para gerar foco ativo.\n"
        "• Escolha Identitária & Pertencimento: estimule posicionamento claro ('Time A vs Time B') e valide o espectador como parte de um grupo seleto que enxerga além da superfície.\n"
        "• Espelhamento de Identidade ('você percebeu'): valide a percepção inteligente do espectador ('poucos notam esse detalhe à primeira vista, mas você já reparou que...') para criar conexão real e fidelidade ao canal.\n"
        "• Quebras de Padrão a cada 45-75s: alterne dados concretos, histórias humanas sensoriais, reviravoltas de bastidores e pausas dramáticas.\n"
        "• Psicologia Vocal, Corporal & Cromática: module a pontuação para alternar firmeza técnica, acolhimento íntimo e clímax revelador em sintonia com o cenário.\n"
        "• Ponte Indireta Irresistível de Próximo Vídeo: no desfecho final, amarre a conclusão a um enigma maior ainda não respondido que leva naturalmente o espectador a querer assistir ao próximo vídeo do canal.\n"
    )
