#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Sistema Visual Unificado Híbrido (H1, H2, H3) para Vídeo Longo (16:9) e Shorts (9:16).
Integra de forma organizada os 3 conceitos aprovados:
  - H1 (`h1_spotlight`): Modo Spotlight Documental (perspectiva 3D + spotlight focal + callout + busto livre com lower-third)
  - H2 (`h2_bento`):     Modo Bento Insight (grid modular + personagem ajustado dentro do card + métricas/tópicos + headline)
  - H3 (`h3_broadcast`): Modo Broadcast Foco Total (busto grande presença de TV + watermark + deck em camadas 3D + lower-third)
"""

from __future__ import annotations

import math
import os
import re

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

try:
    from robots.idioma_textos import T as _T
except ImportError:
    from idioma_textos import T as _T  # type: ignore

try:
    try:
        from robots import hw_accel as _HW_SL
    except ImportError:
        import hw_accel as _HW_SL  # type: ignore
    _HW_SL.configurar_hardware_notebook()
except Exception:
    _HW_SL = None


MODOS_HIBRIDOS = ("h1_spotlight", "h2_bento", "h3_broadcast")

_BACKDROP_CACHE: dict[tuple, Image.Image] = {}
_GLOW_MASK_CACHE: dict[tuple, Image.Image] = {}
_ROUND_MASK_CACHE: dict[tuple, Image.Image] = {}
_BBOX_CACHE: dict[int, tuple[int, int, int, int]] = {}
_AVATAR_STAR_ANCHOR: dict[str, tuple[int, int, int, int]] = {}
_AURA_CACHE: dict[tuple, Image.Image] = {}
_SHADOW_CACHE: dict[tuple, Image.Image] = {}
_BOKEH_CACHE: dict[tuple, Image.Image] = {}


_BLACK_FONT_CACHE: dict[int, object] = {}
_BLACK_FONT_PATH: str | None = None
_LOWER_THIRD_CACHE: dict[tuple, Image.Image] = {}
_VP_PANEL_CACHE: dict[tuple, Image.Image] = {}
_CTA_SCAN_CACHE: dict[int, tuple[int, int | None, int | None, int | None]] = {}
_RE_NONWORD_SL = re.compile(r"[^\w]")


def _get_font(font_fn, size: int, bold: bool = True, black: bool = False):
    global _BLACK_FONT_PATH
    sz = int(size)
    if black:
        cached = _BLACK_FONT_CACHE.get(sz)
        if cached is not None:
            return cached
        if _BLACK_FONT_PATH is None:
            for fp in ("C:/Windows/Fonts/seguibl.ttf", "C:/Windows/Fonts/arialbd.ttf"):
                if os.path.exists(fp):
                    _BLACK_FONT_PATH = fp
                    break
            else:
                _BLACK_FONT_PATH = ""
        if _BLACK_FONT_PATH:
            try:
                f_b = ImageFont.truetype(_BLACK_FONT_PATH, size=sz)
                if len(_BLACK_FONT_CACHE) >= 96:
                    _BLACK_FONT_CACHE.clear()
                _BLACK_FONT_CACHE[sz] = f_b
                return f_b
            except Exception:
                pass
    if font_fn is not None:
        try:
            return font_fn(sz, bold=bold)
        except TypeError:
            return font_fn(sz)
    return ImageFont.load_default()


def _round_mask(w: int, h: int, radius: int) -> Image.Image:
    key = (w, h, radius)
    m = _ROUND_MASK_CACHE.get(key)
    if m is not None:
        return m
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), radius=radius, fill=255)
    if len(_ROUND_MASK_CACHE) > 64:
        _ROUND_MASK_CACHE.clear()
    _ROUND_MASK_CACHE[key] = m
    return m


def _fit_text_font(d: ImageDraw.ImageDraw, text: str, max_w: int, font_fn, start_sz: int, min_sz: int = 12, bold: bool = True, black: bool = False):
    sz = int(start_sz)
    f = _get_font(font_fn, sz, bold=bold, black=black)
    while sz > min_sz and d.textlength(str(text or ""), font=f) > max_w:
        sz -= 2
        f = _get_font(font_fn, sz, bold=bold, black=black)
    return f


def _draw_centered_xy(d: ImageDraw.ImageDraw, box: tuple[int, int, int, int], text: str, font, fill) -> None:
    x1, y1, x2, y2 = box
    bb = d.textbbox((0, 0), text, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    d.text((x1 + ((x2 - x1) - tw) // 2 - bb[0], y1 + ((y2 - y1) - th) // 2 - bb[1]), text, font=font, fill=fill)


def _draw_centered_y(d: ImageDraw.ImageDraw, x: int, y1: int, y2: int, text: str, font, fill) -> None:
    bb = d.textbbox((0, 0), text, font=font)
    th = bb[3] - bb[1]
    d.text((x - bb[0], y1 + ((y2 - y1) - th) // 2 - bb[1]), text, font=font, fill=fill)


def escolher_modo_hibrido(
    scene_idx: int = 0,
    cut_idx: int = 0,
    total_scenes: int = 7,
    emotion: str = "neutro",
    layout_hint: str = "",
    move_mode: str = "",
    has_numbers: bool = False,
    has_sidebar: bool = False,
    bloco_tipo: str = "",
    formato: str = "16x9",
) -> str:
    """
    Seleciona dinamicamente o enquadramento de estúdio (`h1_spotlight`, `h2_bento` ou `h3_broadcast`)
    com psicologia diferenciada por formato:
      - Shorts (9:16): alterna enquadramento também por `cut_idx` (mudança visual rápida anti-swipe a cada ~3-4s)
      - Vídeos Longos (16:9): progressão cinematográfica por capítulo/ato + Re-Hook Broadcast a cada 4 cenas
    """
    override = (os.environ.get("VIDEO_MAKER_LAYOUT_MODO") or "").strip().lower()
    if override in MODOS_HIBRIDOS:
        return override

    bt = str(bloco_tipo or "").strip().lower()
    emo = str(emotion or "").strip().lower()
    lh = str(layout_hint or "").strip().lower()
    eh_916 = ("9x16" in str(formato).lower()) or (total_scenes <= 9 and not lh)

    if (
        scene_idx == 0
        or bt in ("hook", "gancho", "cta", "outro", "fechamento", "abertura")
        or emo in ("surpreso", "epico", "impacto", "choque", "gancho_choque", "climax_epico")
        or (total_scenes >= 4 and scene_idx >= total_scenes - 1 and bt not in ("meio", "desenvolvimento"))
    ):
        if eh_916 and cut_idx % 3 == 1 and scene_idx == 0:
            return "h1_spotlight"
        return "h3_broadcast"

    if eh_916:
        # Nos Shorts, alterna entre H1/H2/H3 a cada sub-corte para renovar o estímulo visual a cada ~3s
        if bool(has_numbers) or (cut_idx % 3 == 1):
            return "h2_bento"
        if cut_idx % 4 == 3 or (scene_idx % 3 == 2 and cut_idx == 0):
            return "h3_broadcast"
        return "h1_spotlight"

    # Vídeo Longo (16:9): layout linear e estável durante toda a cena (sem vai-e-volta por cut_idx)
    if (scene_idx % 4 == 3) or emo == "virada_revelacao":
        return "h3_broadcast"
    if bool(has_numbers) or bool(has_sidebar) or lh in ("bento", "stats", "sidebar", "kpi") or (scene_idx % 4 == 2):
        return "h2_bento"

    return "h1_spotlight"


def _truncar_palavras(texto: str, max_chars: int) -> str:
    """Limita o texto respeitando fronteira de palavras (NUNCA corta uma palavra no meio)."""
    s = re.sub(r"\s+", " ", str(texto or "").strip())
    if len(s) <= max_chars:
        return s
    corte = s[:max_chars].rsplit(" ", 1)[0].strip(" .,:;-—•")
    return corte if len(corte) >= 3 else s[:max_chars]


def _extrair_palavra_destaque(texto: str) -> str:
    palavras = [re.sub(r"[^\wÀ-ÿ%+-]", "", w) for w in (texto or "").split()]
    candidatas = [w for w in palavras if len(w) >= 4 and not w.isdigit()]
    if not candidatas:
        return (palavras[-1] if palavras else "")
    for w in candidatas:
        if any(ch.isdigit() for ch in w) and len(w) >= 4:
            return w
    return max(candidatas, key=len)


def extrair_metrica_e_pontos(
    texto_cena: str,
    keywords: list[str] | None = None,
    sidebar_spec: dict | None = None,
    tema: str = "",
    lang: str = "pt-BR",
) -> tuple[str, str, list[tuple[str, str, bool]]]:
    """Extrai KPI/destaque e 3 bullets curtos reais da cena para o card Bento (H2) ou Callout (H1)."""
    l_code = (lang or "pt-BR").split("-")[0].lower()
    _fb_foco = {"pt": "FOCO", "en": "FOCUS", "de": "FOKUS", "es": "ENFOQUE", "fr": "FOCUS"}.get(l_code, "FOCUS")
    if isinstance(sidebar_spec, dict) and sidebar_spec:
        if sidebar_spec.get("type") == "poll_3_opts":
            opts = list(sidebar_spec.get("options") or [])[:3]
            pcts = list(sidebar_spec.get("pcts") or [48, 31, 21])
            hero = f"{pcts[0]}%" if pcts else "LIVE"
            sub = _truncar_palavras(str(sidebar_spec.get("question") or tema), 42)
            rows = [(f"0{i+1}", f"{_truncar_palavras(str(op), 22)} ({pcts[i]}%)" if i < len(pcts) else _truncar_palavras(str(op), 24), i == 0) for i, op in enumerate(opts)]
            while len(rows) < 3:
                rows.append((f"0{len(rows)+1}", _truncar_palavras(str(tema or _T("hud_em_analise", l_code)), 24), False))
            return hero, sub, rows[:3]
        termo_s = _truncar_palavras(str(sidebar_spec.get("term") or tema or _T("hud_doc_visual", l_code)).upper(), 18)
        sub_s = _truncar_palavras(str(sidebar_spec.get("subtitle") or tema), 42)
        buls = list(sidebar_spec.get("bullets") or [])[:3]
        rows = [(f"0{i+1}", _truncar_palavras(str(b), 26), i < 2) for i, b in enumerate(buls)]
        while len(rows) < 3:
            k_fb = (keywords or [tema])[min(len(rows), max(0, len(keywords or [tema]) - 1))]
            rows.append((f"0{len(rows)+1}", _truncar_palavras(str(k_fb), 26), len(rows) < 2))
        return termo_s, sub_s, rows[:3]

    txt = (texto_cena or "").strip()
    # Só captura números com unidade/escala real (%, x, mil, milhões, bilhões, M/K/B, US$/R$) ou anos de 4 dígitos (19xx/20xx).
    # Nunca captura um dígito solto aleatório como "3" ou "2"!
    nums = re.findall(
        r"(?:(?:US\$|R\$|\$|€)\s*\d+(?:[.,]\d+)?\s*(?:mil|milh[õo]es|bilh[õo]es|trilh[õo]es|M|K|B)?|\d+(?:[.,]\d+)?\s*(?:%|x\b|mil\b|milh[õo]es|bilh[õo]es|trilh[õo]es|million|billion|M\b|K\b|B\b|\+)|\b(?:19|20)\d{2}\b)",
        txt,
        re.I,
    )
    if nums:
        hero = _truncar_palavras(nums[0].strip().upper(), 18)
    else:
        hero = _truncar_palavras((_extrair_palavra_destaque(txt) or tema or _fb_foco).upper(), 18)
    kws = [str(k).strip() for k in (keywords or []) if str(k).strip()]
    sub = _truncar_palavras(kws[0] if kws else tema, 44)

    # Quando só há 1 rótulo/tema genérico, sintetiza o ponto-chave REAL da cena em vez de repetir o título
    kws_distintas = [k for k in kws if k.lower() != (tema or "").strip().lower()]
    rows: list[tuple[str, str, bool]] = []
    if len(kws_distintas) >= 2:
        for k in kws_distintas:
            if len(rows) >= 3:
                break
            if all(k.lower() not in r[1].lower() for r in rows):
                rows.append((f"0{len(rows)+1}", _truncar_palavras(k, 26), len(rows) < 2))
    elif len(txt) >= 18:
        limpo = re.sub(r"[\"“”'«»]", "", txt).strip()
        frases = [f.strip() for f in re.split(r"(?<=[.!?])\s+", limpo) if len(f.strip()) >= 12]
        sintese = frases[0] if frases else limpo
        rows.append(("01", _truncar_palavras(sintese, 96), True))
    else:
        for k in kws:
            if len(rows) >= 3:
                break
            rows.append((f"0{len(rows)+1}", _truncar_palavras(k, 26), len(rows) < 2))
    if not rows and tema:
        rows.append(("01", _truncar_palavras(tema, 26), True))
    return hero, sub, rows[:3]


def avatar_tem_recorte_transparente(avatar_rgba: Image.Image | None) -> bool:
    if avatar_rgba is None:
        return False
    arr = np.array(avatar_rgba.convert("RGBA"))
    h, w = arr.shape[:2]
    corners = (arr[0, 0, 3], arr[0, w - 1, 3], arr[h - 1, 0, 3], arr[h - 1, w - 1, 3])
    return min(corners) < 160


def _avatar_silhueta_bbox(avatar_rgba: Image.Image) -> tuple[int, int, int, int]:
    rgba = avatar_rgba if avatar_rgba.mode == "RGBA" else avatar_rgba.convert("RGBA")
    arr = np.asarray(rgba)
    h, w = arr.shape[:2]
    mask = arr[:, :, 3] > 28
    ys, xs = np.nonzero(mask)
    if len(xs) < 16:
        return (0, 0, w, h)
    return (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)


def preparar_busto_com_rim_light(
    avatar_rgba: Image.Image,
    target_h: int,
    glow_rgb: tuple[int, int, int] = (34, 211, 238),
    usar_rim: bool = True,
) -> Image.Image:
    """
    Prepara o avatar (3D corpo/mãos, busto recortado transparente ou retrato opaco) com rim-light suave.
    Avatar 3D dinâmico ignora `_rim_cache` por `id()` para nunca congelar fala/lábios por colisão de ponteiro.
    """
    eh_3d = bool(getattr(avatar_rgba, "info", {}).get("avatar_3d"))
    rgba = avatar_rgba if avatar_rgba.mode == "RGBA" else avatar_rgba.convert("RGBA")
    nh = max(16, int(round(target_h)))

    if eh_3d:
        cw, ch = rgba.size
        if ch == nh:
            return rgba
        scale = nh / float(max(1, ch))
        nw = max(16, int(round(cw * scale)))
        src_np = getattr(rgba, "_np_buf", None)
        if src_np is not None and src_np.ndim == 3 and src_np.shape[2] == 4:
            interp = cv2.INTER_AREA if nh < ch else cv2.INTER_LINEAR
            arr_rs = np.ascontiguousarray(cv2.resize(src_np, (nw, nh), interpolation=interp))
            resized = _pil_rgba_from_np(arr_rs)
        else:
            resized = rgba.resize((nw, nh), Image.Resampling.LANCZOS)
        resized.info["avatar_3d"] = True
        return resized

    _rc = getattr(preparar_busto_com_rim_light, "_rim_cache", None)
    if _rc is None:
        _rc = {}
        preparar_busto_com_rim_light._rim_cache = _rc
    _rk = (id(avatar_rgba), int(target_h), tuple(glow_rgb[:3]), bool(usar_rim))
    if _rk in _rc:
        return _rc[_rk]

    tem_alpha = avatar_tem_recorte_transparente(rgba)
    if tem_alpha:
        bx1, by1, bx2, by2 = _avatar_silhueta_bbox(rgba)
        cropped = rgba.crop((bx1, by1, bx2, by2))
    else:
        cw, ch = rgba.size
        cropped = rgba.copy()
        cropped.putalpha(_round_mask(cw, ch, max(18, min(cw, ch) // 7)))

    cw, ch = cropped.size
    if ch == nh:
        resized = cropped
    else:
        scale = nh / float(max(1, ch))
        nw = max(16, int(round(cw * scale)))
        resized = cropped.resize((nw, nh), Image.Resampling.LANCZOS)

    if not usar_rim:
        if len(_rc) >= 160:
            _rc.clear()
        _rc[_rk] = resized
        return resized

    nw, nh = resized.size
    pad = 16
    gw, gh = nw + pad * 2, nh + pad * 2
    alpha_ch = resized.split()[3]
    a_pad = Image.new("L", (gw, gh), 0)
    a_pad.paste(alpha_ch, (pad, pad))
    small = a_pad.resize((max(8, gw // 4), max(8, gh // 4)), Image.Resampling.BILINEAR).filter(ImageFilter.GaussianBlur(3))
    a_blur = small.resize((gw, gh), Image.Resampling.BILINEAR)
    a_edge = np.clip(
        np.array(a_blur, dtype=np.float32) * 0.72 - np.array(a_pad, dtype=np.float32) * 0.55,
        0,
        205,
    ).astype(np.uint8)
    glow_layer = Image.new("RGBA", (gw, gh), glow_rgb[:3] + (0,))
    glow_layer.putalpha(Image.fromarray(a_edge))
    glow_layer.paste(resized, (pad, pad), resized)
    if len(_rc) >= 160:
        _rc.clear()
    _rc[_rk] = glow_layer
    return glow_layer


def encaixar_personagem_no_card(
    canvas: Image.Image,
    avatar_rgba: Image.Image,
    card_box: tuple[int, int, int, int],
    radius: int = 20,
    glow_rgb: tuple[int, int, int] = (255, 184, 28),
    top_headroom_px: int = 10,
    bottom_fade_px: int = 18,
    allow_top_popout_px: int = 0,
) -> None:
    """
    Adequa e encaixa o personagem CORRETAMENTE dentro de qualquer card (`card_box`),
    preservando proporção de cabeça/ombros, centralizando o rosto, evitando vazamento lateral
    ou sobreposição em textos, aplicando degradê na base e recorte preciso nos cantos arredondados.
    """
    x1, y1, x2, y2 = card_box
    cw, ch = max(32, x2 - x1), max(32, y2 - y1)
    pop_top = max(0, allow_top_popout_px)
    eh_3d = bool(getattr(avatar_rgba, "info", {}).get("avatar_3d"))

    # Cache do layer apenas para avatares 2D pré-renderizados; Avatar 3D gera objetos temporários cujo id() colide
    _av_cache = None
    _av_key = None
    if not eh_3d:
        _av_cache = getattr(encaixar_personagem_no_card, "_layer_cache", None)
        if _av_cache is None:
            _av_cache = {}
            encaixar_personagem_no_card._layer_cache = _av_cache
        _av_key = (id(avatar_rgba), cw, ch, radius, glow_rgb[:3], top_headroom_px, bottom_fade_px, pop_top)
        _cached_layer = _av_cache.get(_av_key)
        if _cached_layer is not None:
            _blend_rgba(canvas, _cached_layer, (x1, y1 - pop_top))
            return

    rgba = avatar_rgba if avatar_rgba.mode == "RGBA" else avatar_rgba.convert("RGBA")
    tem_alpha = True if eh_3d else avatar_tem_recorte_transparente(rgba)

    if eh_3d:
        sw0, sh0 = rgba.size
        # Enquadra busto superior + rosto bem legível no card Bento sem cortar topo da cabeça
        if (ch / float(max(1, cw))) > 1.30:
            sil = rgba.crop((int(sw0 * 0.14), 0, int(sw0 * 0.86), int(sh0 * 0.68)))
        else:
            sil = rgba.crop((int(sw0 * 0.12), 0, int(sw0 * 0.88), int(sh0 * 0.66)))
        sil.info["avatar_3d"] = True
    elif tem_alpha:
        bx1, by1, bx2, by2 = _avatar_silhueta_bbox(rgba)
        sil = rgba.crop((bx1, by1, bx2, by2))
    else:
        sil = rgba

    sw, sh = sil.size
    usable_h = ch - top_headroom_px + pop_top
    usable_w = max(24, cw - 12)
    # Escala 'contain' pela menor dimensão útil para ombros e cabeça caberem perfeitamente no card
    scale = min(usable_w / float(max(1, sw)), usable_h / float(max(1, sh)))
    th = max(16, int(round(sh * scale)))
    busto_fit = preparar_busto_com_rim_light(sil, th, glow_rgb=glow_rgb, usar_rim=(tem_alpha and not eh_3d))

    # Centraliza horizontalmente e ancora os ombros na base exata do card
    px_in = (cw - busto_fit.width) // 2
    py_in = ch - busto_fit.height + (4 if eh_3d else (14 if tem_alpha else 0))

    # Compõe num layer local do tamanho do card (+ popout superior se houver)
    layer = Image.new("RGBA", (cw, ch + pop_top), (0, 0, 0, 0))
    layer.paste(busto_fit, (px_in, py_in + pop_top), busto_fit)

    # Aplica degradê suave na base (últimos `bottom_fade_px` dentro do card) para acabamento de estúdio
    if bottom_fade_px > 0 and bottom_fade_px < ch:
        l_arr = np.array(layer)
        fade_start = (ch + pop_top) - bottom_fade_px
        ramp = np.linspace(1.0, 0.0, bottom_fade_px, dtype=np.float32)[:, None]
        l_arr[fade_start:, :, 3] = np.clip(l_arr[fade_start:, :, 3].astype(np.float32) * ramp, 0, 255).astype(np.uint8)
        layer = Image.fromarray(l_arr, "RGBA")

    # Máscara estrita em cache para garantir 100% de encaixe nos cantos arredondados e laterais (sem vazamento!)
    _cm_cache = getattr(encaixar_personagem_no_card, "_clip_cache", None)
    if _cm_cache is None:
        _cm_cache = {}
        encaixar_personagem_no_card._clip_cache = _cm_cache
    _cm_key = (cw, ch, pop_top, radius)
    clip_mask = _cm_cache.get(_cm_key)
    if clip_mask is None:
        clip_mask = Image.new("L", (cw, ch + pop_top), 0)
        cd = ImageDraw.Draw(clip_mask)
        if pop_top > 0:
            cd.rectangle((6, 0, cw - 6, pop_top + radius), fill=255)
        cd.rounded_rectangle((0, pop_top, cw - 1, ch + pop_top - 1), radius=radius, fill=255)
        if len(_cm_cache) > 32:
            _cm_cache.clear()
        _cm_cache[_cm_key] = clip_mask

    final_layer = Image.new("RGBA", (cw, ch + pop_top), (0, 0, 0, 0))
    final_layer.paste(layer, (0, 0), clip_mask)
    if not eh_3d and _av_cache is not None and _av_key is not None:
        if len(_av_cache) >= 96:
            _av_cache.clear()
        _av_cache[_av_key] = final_layer
    _blend_rgba(canvas, final_layer, (x1, y1 - pop_top))


def build_unified_backdrop(
    w: int,
    h: int,
    bg_img: Image.Image | None,
    progress: float = 0.0,
    accent_rgb: tuple[int, int, int] = (255, 184, 28),
    cyan_rgb: tuple[int, int, int] = (34, 211, 238),
    bg_key: str = "default",
) -> Image.Image:
    """Constrói o fundo atmosférico unificado (grid técnico + iluminação radial suave adaptada à psicologia de cada canal, em cache por cena)."""
    cid_bg = str(os.environ.get("VIDEO_MAKER_CHANNEL") or "jhonatan-satiro").strip().lower()
    ck = (w, h, cid_bg, accent_rgb[:3], cyan_rgb[:3], bg_key)
    base = _BACKDROP_CACHE.get(ck)
    if base is None:
        if "constelacao" in cid_bg or "terapia" in cid_bg:
            bg_solid = (18, 12, 8, 255)
            glow_top = (145, 95, 35, 64)
            eh_organico = True
        elif "drama" in cid_bg:
            bg_solid = (22, 10, 14, 255)
            glow_top = (175, 28, 54, 72)
            eh_organico = False
        elif "inside" in cid_bg and "tech" in cid_bg:
            bg_solid = (12, 8, 12, 255)
            glow_top = (155, 22, 38, 66)
            eh_organico = False
        elif "geheime" in cid_bg:
            bg_solid = (8, 13, 20, 255)
            glow_top = (52, 84, 122, 62)
            eh_organico = False
        elif "gta" in cid_bg:
            bg_solid = (14, 7, 24, 255)
            glow_top = (165, 24, 118, 68)
            eh_organico = False
        else:
            bg_solid = (8, 12, 22, 255)
            glow_top = (22, 82, 165, 68)
            eh_organico = False

        base = Image.new("RGBA", (w, h), bg_solid)
        if bg_img is not None:
            bg_b = ImageEnhance.Brightness(
                bg_img.convert("RGB").resize((w, h), Image.Resampling.BILINEAR).filter(ImageFilter.GaussianBlur(44))
            ).enhance(0.14).convert("RGBA")
            bg_b.putalpha(92)
            base = Image.alpha_composite(base, bg_b)

        grid = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        gd = ImageDraw.Draw(grid)
        if eh_organico:
            # Aneis harmônicos concêntricos dourados sutis para Constelação Sistêmica (sem grade cibernética fria)
            cx_o, cy_o = int(w * 0.50), int(h * 0.46)
            max_ro = int(max(w, h) * 0.62)
            for k_o in range(1, 7):
                ro = int(max_ro * (k_o / 6.0))
                gd.ellipse(
                    (cx_o - ro, cy_o - int(ro * 0.68), cx_o + ro, cy_o + int(ro * 0.68)),
                    outline=(accent_rgb[0], accent_rgb[1], accent_rgb[2], 18 if k_o % 2 == 0 else 11),
                    width=1,
                )
        else:
            step = 80 if w >= 1400 else 64
            for gx in range(0, w, step):
                gd.line([(gx, 0), (gx, h)], fill=(cyan_rgb[0], cyan_rgb[1], cyan_rgb[2], 14), width=1)
            for gy in range(0, h, step):
                gd.line([(0, gy), (w, gy)], fill=(cyan_rgb[0], cyan_rgb[1], cyan_rgb[2], 14), width=1)

            # Piso 3D em perspectiva na faixa inferior (custo zero por frame via _BACKDROP_CACHE)
            y_hor = int(h * 0.68)
            vx, vy_vp = w * 0.50, h * 0.35
            gd.line([(0, y_hor), (w, y_hor)], fill=(cyan_rgb[0], cyan_rgb[1], cyan_rgb[2], 42), width=2)
            for k_ln in range(-7, 8):
                xb = int(vx + k_ln * (w * 0.105))
                xh = int(vx + (xb - vx) * ((y_hor - vy_vp) / max(1.0, float(h - vy_vp))))
                gd.line([(xh, y_hor), (xb, h)], fill=(cyan_rgb[0], cyan_rgb[1], cyan_rgb[2], 26), width=1)
            for k_r in range(1, 7):
                frac_r = (k_r / 7.0) ** 1.65
                y_r = int(y_hor + (h - y_hor) * frac_r)
                a_r = int(20 + 20 * frac_r)
                gd.line([(0, y_r), (w, y_r)], fill=(cyan_rgb[0], cyan_rgb[1], cyan_rgb[2], a_r), width=1)
        base = Image.alpha_composite(base, grid)

        glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        gld = ImageDraw.Draw(glow)
        gld.ellipse((int(w * 0.18), int(h * 0.04), int(w * 0.96), int(h * 0.78)), fill=glow_top)
        gld.ellipse((-int(w * 0.12), int(h * 0.40), int(w * 0.45), int(h * 0.98)), fill=(accent_rgb[0], accent_rgb[1], accent_rgb[2], 26))
        # 2 Feixes volumétricos diagonais suaves atrás do apresentador e do palco principal
        gld.polygon(
            [(int(w * 0.03), -40), (int(w * 0.25), -40), (int(w * 0.42), h + 40), (int(w * 0.05), h + 40)],
            fill=(cyan_rgb[0], cyan_rgb[1], cyan_rgb[2], 24),
        )
        gld.polygon(
            [(int(w * 0.62), -40), (int(w * 0.86), -40), (int(w * 0.98), h + 40), (int(w * 0.56), h + 40)],
            fill=(accent_rgb[0], accent_rgb[1], accent_rgb[2], 20),
        )
        glow = glow.filter(ImageFilter.GaussianBlur(85))
        base = Image.alpha_composite(base, glow)
        base_rgb = base.convert("RGB")
        if len(_BACKDROP_CACHE) > 24:
            _BACKDROP_CACHE.clear()
        _BACKDROP_CACHE[ck] = base_rgb
        base = base_rgb

    out = base.copy()
    d = ImageDraw.Draw(out, "RGBA")
    prog_clamped = max(0.0, min(1.0, float(progress)))
    bar_h = 8 if w >= 1400 else 8
    # Barra de progresso gamificada com Aceleração Subliminar diferenciada:
    # - Shorts (w < 1400): aceleração forte (0.78) para sensação de recompensa ultra-rápida
    # - Vídeos Longos (w >= 1400): aceleração suave (0.88) para manter compromisso (Sunk-Cost + Goal-Gradient)
    exp_gg = 0.88 if w >= 1400 else 0.78
    vis_prog = prog_clamped ** exp_gg
    fill_w = max(8, int(w * vis_prog))
    d.rectangle((0, 0, w, bar_h), fill=(18, 28, 48, 235))
    d.rectangle((0, 0, fill_w, bar_h), fill=accent_rgb[:3] + (255,))
    # Ponta luminosa viva na frente da barra
    d.ellipse((max(0, fill_w - 7), 0, min(w, fill_w + 7), bar_h + 4), fill=(255, 255, 255, 255))
    # Marcos de fase (checkpoints visuais que acendem conforme o espectador avança)
    for frac in (0.25, 0.50, 0.75):
        mx = int(w * frac)
        atingiu = vis_prog >= frac
        cor_m = (255, 255, 255, 255) if atingiu else (cyan_rgb[0], cyan_rgb[1], cyan_rgb[2], 145)
        r_m = 5 if atingiu else 4
        d.ellipse((mx - r_m, 1, mx + r_m, 1 + r_m * 2), fill=cor_m, outline=(10, 14, 24, 220), width=1)
    return out


def draw_topbar_unified(
    d: ImageDraw.ImageDraw,
    w: int,
    chap: str,
    meta: str,
    font_fn=None,
    cyan_rgb: tuple[int, int, int] = (34, 211, 238),
    accent_rgb: tuple[int, int, int] = (255, 184, 28),
    compact: bool = False,
) -> None:
    f = _get_font(font_fn, 17 if compact else 18, bold=True)
    mx = 36 if compact else 48
    y1, y2 = (24, 66) if compact else (20, 62)

    if chap:
        c_vis = chap[:42]
        bb_l = d.textbbox((0, 0), c_vis, font=f)
        lw = bb_l[2] - bb_l[0]
        p_l = (mx, y1, min(w // 2, mx + lw + 40), y2)
        d.rounded_rectangle(p_l, radius=21, fill=(12, 20, 40, 226), outline=cyan_rgb[:3] + (175,), width=2)
        _draw_centered_xy(d, p_l, c_vis, f, (248, 250, 252, 255))

    if meta:
        m_vis = meta[:48]
        bb_r = d.textbbox((0, 0), m_vis, font=f)
        rw = bb_r[2] - bb_r[0]
        p_r = (max(w // 2 + 12, w - rw - 40 - mx), y1, w - mx, y2)
        d.rounded_rectangle(p_r, radius=21, fill=(12, 20, 40, 226), outline=accent_rgb[:3] + (175,), width=2)
        _draw_centered_xy(d, p_r, m_vis, f, accent_rgb[:3] + (255,))


def draw_highlighter_headline(
    d: ImageDraw.ImageDraw,
    x: int,
    y: int,
    max_w: int,
    title: str,
    highlight: str,
    font_fn=None,
    base_size: int = 36,
    hl_bg: tuple[int, int, int, int] = (255, 184, 28, 255),
) -> int:
    """Desenha headline editorial com marca-texto neon na palavra-chave, ajustando tamanho para nunca vazar."""
    txt = (title or "").strip().upper()
    if not txt:
        return y
    hl = (highlight or _extrair_palavra_destaque(txt)).strip().upper()
    _CONECTORES_FIM = {
        "DE", "DA", "DO", "DAS", "DOS", "EM", "NO", "NA", "NOS", "NAS",
        "E", "OU", "A", "O", "AS", "OS", "POR", "PARA", "COM", "QUE",
        "SE", "UM", "UMA", "AO", "AOS", "PELO", "PELA", "THE", "OF", "IN", "TO", "AND", "FOR",
    }
    words = txt.split()
    if len(words) > 7:
        words = words[:7]
    while len(words) > 2 and re.sub(r"[^\wÀ-ÿ]", "", words[-1]) in _CONECTORES_FIM:
        words.pop()
    txt_fit = " ".join(words)
    sz = base_size
    f = _get_font(font_fn, sz, bold=True, black=True)
    while sz >= 20:
        f = _get_font(font_fn, sz, bold=True, black=True)
        bb = d.textbbox((0, 0), txt_fit, font=f)
        if (bb[2] - bb[0]) + 36 <= max_w:
            break
        sz -= 2

    cur_x = x
    sp = max(8, sz // 4)
    matched = False
    for wd in words:
        clean_w = re.sub(r"[^\wÀ-ÿ%+-]", "", wd)
        is_hl = (not matched) and bool(hl and (clean_w == hl or hl in clean_w))
        bb = d.textbbox((0, 0), wd, font=f)
        ww, wh = bb[2] - bb[0], bb[3] - bb[1]
        if cur_x + ww > x + max_w:
            break
        if is_hl:
            matched = True
            d.rounded_rectangle(
                (cur_x - 8, y + bb[1] - 4, cur_x + ww + 8, y + bb[1] + wh + 7),
                radius=10,
                fill=hl_bg,
            )
            d.text((cur_x - bb[0], y), wd, font=f, fill=(10, 14, 24, 255))
            cur_x += ww + sp + 8
        else:
            d.text((cur_x + 2 - bb[0], y + 2), wd, font=f, fill=(0, 0, 0, 190))
            d.text((cur_x - bb[0], y), wd, font=f, fill=(248, 250, 252, 255))
            cur_x += ww + sp
    return y + sz + 14


_RUST_SL_TRIED = False
_RUST_ALPHA_OVER = None
_RUST_PASTE_MASKED = None
_ROUND_MASK_NP_CACHE: dict[tuple[int, int, int], np.ndarray] = {}
_TLS_CANVAS_BUFS: dict[tuple[int, int], np.ndarray] = {}
_VP_PANEL_BGR_CACHE: dict[tuple, np.ndarray] = {}


_RUST_SL_TRIED = False
_RUST_ALPHA_OVER = None
_RUST_PASTE_MASKED = None
_RUST_COMPOSITE_VP = None


def _obter_rust_v2_sl():
    global _RUST_SL_TRIED, _RUST_ALPHA_OVER, _RUST_PASTE_MASKED, _RUST_COMPOSITE_VP
    if _RUST_SL_TRIED:
        return _RUST_ALPHA_OVER, _RUST_PASTE_MASKED
    _RUST_SL_TRIED = True
    try:
        try:
            from robots import native_rs as _NRS_SL
        except ImportError:
            import native_rs as _NRS_SL  # type: ignore
        if _NRS_SL.rust_v2_disponivel():
            _RUST_ALPHA_OVER = _NRS_SL.alpha_over_rgba_roi
            _RUST_PASTE_MASKED = _NRS_SL.paste_bgr_masked_into_rgba
        if hasattr(_NRS_SL, "composite_viewport_bgr_into_rgba"):
            _RUST_COMPOSITE_VP = _NRS_SL.composite_viewport_bgr_into_rgba
    except Exception:
        _RUST_ALPHA_OVER = None
        _RUST_PASTE_MASKED = None
        _RUST_COMPOSITE_VP = None
    return _RUST_ALPHA_OVER, _RUST_PASTE_MASKED



def _pil_rgba_from_np(arr_rgba: np.ndarray) -> Image.Image:
    """Cria `PIL.Image` RGBA zero-copy diretamente sobre um buffer NumPy C-contíguo `(H, W, 4)`."""
    buf = arr_rgba if (arr_rgba.dtype == np.uint8 and arr_rgba.flags["C_CONTIGUOUS"]) else np.ascontiguousarray(arr_rgba, dtype=np.uint8)
    im = Image.frombuffer("RGBA", (buf.shape[1], buf.shape[0]), buf, "raw", "RGBA", 0, 1)
    im.readonly = 0
    im._np_buf = buf  # type: ignore[attr-defined]
    return im


def _garantir_np_rgba(im: Image.Image) -> np.ndarray:
    """Obtém (e cacheia no objeto) o buffer NumPy RGBA C-contíguo de uma `PIL.Image`."""
    buf = getattr(im, "_np_buf", None)
    if buf is not None and isinstance(buf, np.ndarray) and buf.ndim == 3 and buf.shape[2] == 4:
        return buf
    ov = im if im.mode == "RGBA" else im.convert("RGBA")
    arr = np.ascontiguousarray(np.asarray(ov, dtype=np.uint8))
    try:
        im._np_buf = arr  # type: ignore[attr-defined]
    except Exception:
        pass
    return arr


def _novo_canvas_zero_copy(base_rgba: np.ndarray, reutilizar_tls: bool = False) -> Image.Image:
    """Clona `base_rgba` para um buffer NumPy `(H, W, 4)` e devolve `PIL.Image` RGBA zero-copy."""
    h, w = base_rgba.shape[:2]
    if reutilizar_tls:
        key = (h, w)
        buf = _TLS_CANVAS_BUFS.get(key)
        if buf is None or buf.shape != (h, w, 4):
            buf = np.empty((h, w, 4), dtype=np.uint8)
            _TLS_CANVAS_BUFS[key] = buf
        np.copyto(buf, base_rgba)
    else:
        buf = base_rgba.copy()
    return _pil_rgba_from_np(buf)


def _round_mask_np(w: int, h: int, radius: int) -> np.ndarray:
    key = (int(w), int(h), int(radius))
    arr = _ROUND_MASK_NP_CACHE.get(key)
    if arr is not None:
        return arr
    arr = np.ascontiguousarray(np.asarray(_round_mask(w, h, radius), dtype=np.uint8))
    if len(_ROUND_MASK_NP_CACHE) > 64:
        _ROUND_MASK_NP_CACHE.clear()
    _ROUND_MASK_NP_CACHE[key] = arr
    return arr


def _blend_rgba(canvas: Image.Image, overlay: Image.Image, pos: tuple[int, int] = (0, 0)) -> None:
    """Compõe patch RGBA sobre canvas: via Rust SIMD zero-copy quando disponível, ou Pillow fallback."""
    dst_buf = getattr(canvas, "_np_buf", None)
    if dst_buf is not None:
        rs_over, _ = _obter_rust_v2_sl()
        if rs_over is not None:
            src_buf = _garantir_np_rgba(overlay)
            rs_over(dst_buf, src_buf, int(pos[0]), int(pos[1]))
            return
    ov = overlay if overlay.mode == "RGBA" else overlay.convert("RGBA")
    if canvas.mode == "RGB":
        canvas.paste(ov, pos, ov)
    else:
        canvas.alpha_composite(ov, dest=pos)


def _blend_rgba_crop_h(canvas: Image.Image, overlay: Image.Image, pos: tuple[int, int], crop_h: int) -> None:
    """Compõe `overlay` recortado até `crop_h` em zero-copy (slice NumPy) quando Rust v2 está ativo."""
    ch = min(int(crop_h), overlay.height)
    if ch <= 0:
        return
    dst_buf = getattr(canvas, "_np_buf", None)
    if dst_buf is not None:
        rs_over, _ = _obter_rust_v2_sl()
        if rs_over is not None:
            src_buf = _garantir_np_rgba(overlay)
            rs_over(dst_buf, src_buf[:ch], int(pos[0]), int(pos[1]))
            return
    ov_use = overlay if ch >= overlay.height else overlay.crop((0, 0, overlay.width, ch))
    _blend_rgba(canvas, ov_use, pos)


def _desenhar_sombra_card_3d(canvas: Image.Image, rect: tuple[int, int, int, int], offset: tuple[int, int] = (14, 16)) -> None:
    """Projeta sombra flutuante 3D suave atrás do card/viewport (em cache RAM de sprite 1/4)."""
    x1, y1, x2, y2 = rect
    rw, rh = max(64, int(x2 - x1)), max(64, int(y2 - y1))
    pad = 22
    ck = (rw, rh, pad)
    sh = _SHADOW_CACHE.get(ck)
    if sh is None:
        sw, sh_h = rw + pad * 2, rh + pad * 2
        sm_w, sm_h = max(16, sw // 4), max(16, sh_h // 4)
        sm = Image.new("L", (sm_w, sm_h), 0)
        sd = ImageDraw.Draw(sm)
        sd.rounded_rectangle(
            (max(2, pad // 4), max(2, pad // 4), sm_w - max(2, pad // 4) - 1, sm_h - max(2, pad // 4) - 1),
            radius=max(4, 24 // 4),
            fill=175,
        )
        sm = sm.filter(ImageFilter.GaussianBlur(5))
        a_full = sm.resize((sw, sh_h), Image.Resampling.BILINEAR)
        sh = Image.new("RGBA", (sw, sh_h), (4, 8, 18, 0))
        sh.putalpha(a_full)
        if len(_SHADOW_CACHE) >= 16:
            _SHADOW_CACHE.clear()
        _SHADOW_CACHE[ck] = sh
    ox, oy = int(x1 - pad + offset[0]), int(y1 - pad + offset[1])
    cw, ch = canvas.size
    cx1, cy1 = max(0, ox), max(0, oy)
    cx2, cy2 = min(cw, ox + sh.width), min(ch, oy + sh.height)
    if cx2 > cx1 and cy2 > cy1:
        _blend_rgba(canvas, sh.crop((cx1 - ox, cy1 - oy, cx2 - ox, cy2 - oy)), (cx1, cy1))


def _desenhar_palco_holografico_3d(
    canvas: Image.Image,
    cx: int,
    cy: int,
    rx: int,
    accent_rgb: tuple[int, int, int],
    cyan_rgb: tuple[int, int, int],
    t_sec: float,
    v_energy: float = 0.4,
) -> None:
    """Desenha anel holográfico 3D inclinado em perspectiva com arcos rotativos sob o apresentador."""
    rx_i = max(60, int(rx))
    ry_i = max(14, int(round(rx_i * 0.24)))
    ener = max(0.0, min(1.0, float(v_energy)))
    ang_base = (float(t_sec) * 45.0) % 360.0
    cd = ImageDraw.Draw(canvas, "RGBA")

    # Disco base escuro translúcido de profundidade
    cd.ellipse((cx - rx_i, cy - ry_i, cx + rx_i, cy + ry_i), fill=(8, 14, 30, 120), outline=cyan_rgb[:3] + (int(110 + 75 * ener),), width=2)
    # Anel interno secundário
    rx2, ry2 = int(rx_i * 0.78), max(10, int(ry_i * 0.76))
    cd.ellipse((cx - rx2, cy - ry2, cx + rx2, cy + ry2), outline=accent_rgb[:3] + (int(85 + 75 * ener),), width=1)
    # 2 Arcos neon rotativos opostos
    bbox_o = (cx - rx_i - 4, cy - ry_i - 2, cx + rx_i + 4, cy + ry_i + 2)
    a_arc = int(170 + 85 * ener)
    cd.arc(bbox_o, start=ang_base, end=ang_base + 95.0, fill=cyan_rgb[:3] + (a_arc,), width=3)
    cd.arc(bbox_o, start=ang_base + 180.0, end=ang_base + 275.0, fill=accent_rgb[:3] + (a_arc,), width=3)
    # Marcadores orbitais laterais
    for deg in (ang_base, ang_base + 180.0):
        rad = math.radians(deg)
        px = int(cx + rx_i * math.cos(rad))
        py = int(cy + ry_i * math.sin(rad))
        cd.ellipse((px - 4, py - 3, px + 4, py + 3), fill=(255, 255, 255, a_arc))


def _obter_sprite_bokeh(size_px: int, cor_rgb: tuple[int, int, int], alpha_max: int) -> Image.Image:
    ck = (int(size_px), tuple(cor_rgb[:3]), int(alpha_max))
    sp = _BOKEH_CACHE.get(ck)
    if sp is not None:
        return sp
    d = max(8, int(size_px))
    yy, xx = np.ogrid[:d, :d]
    c = (d - 1) * 0.5
    dist = np.sqrt((xx - c) ** 2 + (yy - c) ** 2) / max(1.0, c)
    fall = np.clip(1.0 - dist, 0.0, 1.0) ** 1.9
    rgba = np.zeros((d, d, 4), dtype=np.uint8)
    rgba[:, :, 0] = int(cor_rgb[0])
    rgba[:, :, 1] = int(cor_rgb[1])
    rgba[:, :, 2] = int(cor_rgb[2])
    rgba[:, :, 3] = (fall * float(alpha_max)).astype(np.uint8)
    sp = _pil_rgba_from_np(rgba)
    if len(_BOKEH_CACHE) >= 128:
        _BOKEH_CACHE.clear()
    _BOKEH_CACHE[ck] = sp
    return sp


def _desenhar_particulas_3d(
    canvas: Image.Image,
    accent_rgb: tuple[int, int, int],
    cyan_rgb: tuple[int, int, int],
    t_sec: float,
    v_energy: float = 0.4,
) -> None:
    """Compõe 10 partículas bokeh em 2 planos de paralaxe em zonas seguras fora de texto (< 0.15ms/quadro)."""
    w, h = canvas.size
    ener = max(0.0, min(1.0, float(v_energy)))
    a_far = int(75 + 45 * ener) & ~7
    a_near = int(95 + 75 * ener) & ~7
    sp_far_c = _obter_sprite_bokeh(10, cyan_rgb[:3], a_far)
    sp_far_a = _obter_sprite_bokeh(10, accent_rgb[:3], a_far)
    sp_near_c = _obter_sprite_bokeh(20, cyan_rgb[:3], a_near)
    sp_near_a = _obter_sprite_bokeh(20, accent_rgb[:3], a_near)

    # Coordenadas normalizadas em faixas laterais/profundidade seguras (evita cobrir legenda e textos)
    pts_far = (
        (0.04, 0.24), (0.12, 0.72), (0.28, 0.18),
        (0.51, 0.28), (0.93, 0.22), (0.96, 0.76),
    )
    for idx, (nx, ny) in enumerate(pts_far):
        dy = ((t_sec * 0.025 + idx * 0.17) % 1.0) * 0.08 - 0.04
        dx = math.sin(t_sec * 0.7 + idx * 1.3) * 0.012
        px = max(4, min(w - 14, int((nx + dx) * w)))
        py = max(70, min(h - 16, int((ny - dy) * h)))
        _blend_rgba(canvas, sp_far_c if idx % 2 == 0 else sp_far_a, (px, py))

    pts_near = ((0.06, 0.56), (0.31, 0.62), (0.50, 0.52), (0.94, 0.48))
    for idx, (nx, ny) in enumerate(pts_near):
        dy = ((t_sec * 0.055 + idx * 0.23) % 1.0) * 0.11 - 0.055
        dx = math.cos(t_sec * 1.1 + idx * 1.7) * 0.018 * (1.0 + 0.35 * ener)
        px = max(4, min(w - 24, int((nx + dx) * w)))
        py = max(72, min(h - 24, int((ny - dy) * h)))
        _blend_rgba(canvas, sp_near_a if idx % 2 == 0 else sp_near_c, (px, py))


def _desenhar_aura_estudio_avatar(
    canvas: Image.Image,
    cx: int,
    cy: int,
    raio: int,
    cor_rgb: tuple[int, int, int],
    v_energy: float = 0.4,
) -> None:
    """Desenha halo radial sutil de estúdio atrás do apresentador 3D, reativo à energia vocal e em cache."""
    r = max(48, int(raio))
    e_b = max(0, min(4, int(round(max(0.0, min(1.0, float(v_energy))) * 4.0))))
    col = (int(cor_rgb[0]), int(cor_rgb[1]), int(cor_rgb[2]))
    ck = (r, col, e_b)
    sprite = _AURA_CACHE.get(ck)
    if sprite is None:
        d = r * 2
        yy, xx = np.ogrid[:d, :d]
        dist = np.sqrt((xx - r) ** 2 + (yy - r) ** 2) / float(max(1, r))
        fall = np.clip(1.0 - dist, 0.0, 1.0) ** 1.85
        alpha_max = 64.0 + (e_b / 4.0) * 44.0
        a_arr = (fall * alpha_max).astype(np.uint8)
        rgba = np.zeros((d, d, 4), dtype=np.uint8)
        rgba[:, :, 0] = col[0]
        rgba[:, :, 1] = col[1]
        rgba[:, :, 2] = col[2]
        rgba[:, :, 3] = a_arr
        sprite = _pil_rgba_from_np(rgba)
        if len(_AURA_CACHE) >= 32:
            _AURA_CACHE.clear()
        _AURA_CACHE[ck] = sprite

    cw, ch = canvas.size
    x0, y0 = int(cx) - r, int(cy) - r
    if getattr(canvas, "_np_buf", None) is not None and _obter_rust_v2_sl()[0] is not None:
        _blend_rgba(canvas, sprite, (x0, y0))
        return
    x1, y1 = max(0, x0), max(0, y0)
    x2, y2 = min(cw, x0 + r * 2), min(ch, y0 + r * 2)
    if x2 <= x1 or y2 <= y1:
        return
    sx1, sy1 = x1 - x0, y1 - y0
    sx2, sy2 = sx1 + (x2 - x1), sy1 + (y2 - y1)
    _blend_rgba(canvas, sprite.crop((sx1, sy1, sx2, sy2)), (x1, y1))


def _draw_lower_third_host(
    canvas: Image.Image,
    x: int,
    y: int,
    w_box: int,
    name: str,
    sub: str,
    v_energy: float,
    t_sec: float,
    font_fn=None,
    accent_rgb: tuple[int, int, int] = (255, 184, 28),
    cyan_rgb: tuple[int, int, int] = (34, 211, 238),
) -> Image.Image:
    # Patch local (w_box x 72) em vez de alocar 1920x1080 RGBA inteiro (elimina ~8 MB/quadro)
    wb = max(120, int(w_box))
    ener = max(0.0, min(1.0, float(v_energy)))
    b_alpha = 230 if ener > 0.55 else 175
    b_col = accent_rgb[:3] if ener > 0.72 else cyan_rgb[:3]
    lt_key = (wb, name.upper()[:20], sub[:30], b_col, b_alpha, accent_rgb[:3], cyan_rgb[:3])
    lt_base = _LOWER_THIRD_CACHE.get(lt_key)
    if lt_base is None:
        arr_lt = np.zeros((72, wb, 4), dtype=np.uint8)
        lt_base = _pil_rgba_from_np(arr_lt)
        dl0 = ImageDraw.Draw(lt_base, "RGBA")
        dl0.rounded_rectangle((0, 0, wb - 1, 71), radius=16, fill=(10, 17, 34, 232), outline=b_col + (b_alpha,), width=2)
        dl0.rounded_rectangle((0, 0, 10, 71), radius=5, fill=accent_rgb[:3] + (255,))
        dl0.text((38, 10), lt_key[1], font=_get_font(font_fn, 19, True, black=True), fill=(255, 255, 255, 255))
        dl0.text((24, 39), lt_key[2], font=_get_font(font_fn, 14, True), fill=cyan_rgb[:3] + (255,))
        if len(_LOWER_THIRD_CACHE) >= 32:
            _LOWER_THIRD_CACHE.clear()
        _LOWER_THIRD_CACHE[lt_key] = lt_base
    patch = _pil_rgba_from_np(lt_base._np_buf.copy())  # type: ignore[attr-defined]
    dl = ImageDraw.Draw(patch, "RGBA")

    pulso = 0.5 + 0.5 * math.sin(float(t_sec) * 6.0)
    dot_a = int(165 + 90 * pulso)
    dl.ellipse((19, 14, 31, 26), fill=(239, 68, 68, max(70, dot_a // 2)))
    dl.ellipse((21, 16, 29, 24), fill=(239, 68, 68, dot_a))

    eq_x0 = wb - 114
    for bi in range(8):
        mod = 0.35 + 0.65 * abs(math.sin(t_sec * 12.2 + bi * 0.75))
        bh = int(4 + 17 * max(0.22, ener) * mod)
        bx = eq_x0 + bi * 12
        col = accent_rgb[:3] + (248,) if bi in (3, 4) else cyan_rgb[:3] + (235,)
        dl.rounded_rectangle((bx, 36 - bh, bx + 6, 36 + bh), radius=3, fill=col)

    _blend_rgba(canvas, patch, (int(x), int(y)))
    return canvas


def _cv_resize_rgb(src_im: Image.Image | np.ndarray, tw: int, th: int, src_is_bgr: bool = False) -> Image.Image:
    """Redimensiona usando OpenCV AVX2 multi-thread; evita roundtrip BGR->PIL->NumPy quando recebe ndarray."""
    if isinstance(src_im, np.ndarray):
        ih, iw = src_im.shape[:2]
        interp = cv2.INTER_AREA if (tw < int(iw * 0.72) or th < int(ih * 0.72)) else cv2.INTER_LINEAR
        res = src_im if (iw == tw and ih == th) else cv2.resize(src_im, (int(tw), int(th)), interpolation=interp)
        if src_is_bgr:
            res = cv2.cvtColor(res, cv2.COLOR_BGR2RGB)
        return Image.fromarray(res, mode="RGB")
    rgb_im = src_im if src_im.mode == "RGB" else src_im.convert("RGB")
    if rgb_im.size == (tw, th):
        return rgb_im
    arr = np.asarray(rgb_im)
    iw, ih = rgb_im.size
    interp = cv2.INTER_AREA if (tw < int(iw * 0.72) or th < int(ih * 0.72)) else cv2.INTER_LINEAR
    res = cv2.resize(arr, (int(tw), int(th)), interpolation=interp)
    return Image.fromarray(res, mode="RGB")


def _compose_viewport_card(
    canvas: Image.Image,
    vp_rgb_pil: Image.Image | None,
    rect: tuple[int, int, int, int],
    border_rgb: tuple[int, int, int],
    progress: float = 0.5,
    layered_back: bool = False,
    spotlight_box: bool = False,
    tilt_perspective: bool = False,
    fit_exact: bool = False,
    max_cover_ratio: float = 2.25,
    vp_bgr: np.ndarray | None = None,
    animate_motion: bool = False,
    motion_variant: int = 0,
    focal_xy: tuple[float, float] | None = None,
    v_energy: float = 0.0,
    media_kind: str = "",
) -> None:
    x1, y1, x2, y2 = rect
    rw, rh = max(64, x2 - x1), max(64, y2 - y1)
    b_col = border_rgb[:3]
    ener_v = max(0.0, min(1.0, float(v_energy)))

    use_bgr = vp_bgr is not None
    if use_bgr:
        ih, iw = vp_bgr.shape[:2]
        src_obj = vp_bgr
    else:
        iw, ih = vp_rgb_pil.size
        src_obj = vp_rgb_pil
    ar_img = float(max(1, iw)) / float(max(1, ih))
    ar_box = float(rw) / float(max(1, rh))
    ratio_diff = max(ar_img / max(0.01, ar_box), ar_box / max(0.01, ar_img))

    # Smoothstep Ken Burns sutil para fotos estáticas (evita "efeito slide congelado" sem cortar rostos)
    prog_cl = max(0.0, min(1.0, float(progress)))
    ease_kb = prog_cl * prog_cl * (3.0 - 2.0 * prog_cl)
    mv = int(motion_variant) % 4
    fx_foc = max(0.22, min(0.78, float(focal_xy[0]))) if (focal_xy and len(focal_xy) >= 2) else 0.50
    fy_foc = max(0.18, min(0.72, float(focal_xy[1]))) if (focal_xy and len(focal_xy) >= 2) else 0.30

    def _apply_kb_crop_bgr(tw_box: int, th_box: int) -> np.ndarray:
        """Recorte ROI-first em BGR: recorta a região exata na origem antes de redimensionar (3.5x mais rápido)."""
        # Movimentos lineares e progressivos para a frente (sem alternância de zoom out ou vai-e-volta)
        if mv in (0, 1):
            z = 1.0 + 0.052 * ease_kb
            dx_n = 0.0
        elif mv == 2:
            z = 1.01 + 0.038 * ease_kb
            dx_n = -0.015 + 0.030 * ease_kb
        else:
            z = 1.01 + 0.038 * ease_kb
            dx_n = 0.015 - 0.030 * ease_kb
        scale_c = max(tw_box / float(max(1, iw)), th_box / float(max(1, ih))) * z
        src_w_roi = max(16, min(iw, int(round(tw_box / scale_c))))
        src_h_roi = max(16, min(ih, int(round(th_box / scale_c))))
        max_sx = max(0, iw - src_w_roi)
        max_sy = max(0, ih - src_h_roi)
        sx0 = int(round(max_sx * max(0.0, min(1.0, fx_foc + dx_n))))
        sy0 = int(round(max_sy * max(0.0, min(1.0, fy_foc))))
        roi = vp_bgr[sy0 : sy0 + src_h_roi, sx0 : sx0 + src_w_roi]
        interp = cv2.INTER_AREA if (tw_box < int(src_w_roi * 0.72) or th_box < int(src_h_roi * 0.72)) else cv2.INTER_LINEAR
        if roi.shape[1] == tw_box and roi.shape[0] == th_box:
            return np.ascontiguousarray(roi)
        return cv2.resize(roi, (int(tw_box), int(th_box)), interpolation=interp)

    def _apply_kb_crop(tw_box: int, th_box: int) -> Image.Image:
        if use_bgr:
            res_bgr = _apply_kb_crop_bgr(tw_box, th_box)
            return Image.fromarray(cv2.cvtColor(res_bgr, cv2.COLOR_BGR2RGB), mode="RGB")
        # Movimentos lineares e progressivos para a frente (sem alternância de zoom out ou vai-e-volta)
        if mv in (0, 1):
            z = 1.0 + 0.052 * ease_kb
            dx_n = 0.0
        elif mv == 2:
            z = 1.01 + 0.038 * ease_kb
            dx_n = -0.015 + 0.030 * ease_kb
        else:
            z = 1.01 + 0.038 * ease_kb
            dx_n = 0.015 - 0.030 * ease_kb
        scale_c = max(tw_box / float(max(1, iw)), th_box / float(max(1, ih))) * z
        cw_c = max(tw_box, int(round(iw * scale_c)))
        ch_c = max(th_box, int(round(ih * scale_c)))
        res_c = _cv_resize_rgb(src_obj, cw_c, ch_c, src_is_bgr=False)
        max_ox = max(0, cw_c - tw_box)
        max_oy = max(0, ch_c - th_box)
        ox_c = int(round(max_ox * max(0.0, min(1.0, fx_foc + dx_n))))
        oy_c = int(round(max_oy * max(0.0, min(1.0, fy_foc))))
        return res_c.crop((ox_c, oy_c, ox_c + tw_box, oy_c + th_box))

    def _fast_blur_bg_bgr(tw_b: int, th_b: int, bright: float = 0.25) -> np.ndarray:
        sm = cv2.resize(vp_bgr, (max(16, tw_b // 4), max(16, th_b // 4)), interpolation=cv2.INTER_AREA)
        sm = cv2.GaussianBlur(sm, (9, 9), 0)
        if bright < 0.99:
            sm = cv2.convertScaleAbs(sm, alpha=float(bright), beta=0.0)
        return cv2.resize(sm, (tw_b, th_b), interpolation=cv2.INTER_LINEAR)

    def _fast_blur_bg(tw_b: int, th_b: int, bright: float = 0.25) -> Image.Image:
        if use_bgr:
            bg = cv2.cvtColor(_fast_blur_bg_bgr(tw_b, th_b, bright), cv2.COLOR_BGR2RGB)
            return Image.fromarray(bg, mode="RGB")
        rgb_src = vp_rgb_pil if vp_rgb_pil.mode == "RGB" else vp_rgb_pil.convert("RGB")
        sm = cv2.resize(np.asarray(rgb_src), (max(16, tw_b // 4), max(16, th_b // 4)), interpolation=cv2.INTER_AREA)
        sm = cv2.GaussianBlur(sm, (9, 9), 0)
        if bright < 0.99:
            sm = cv2.convertScaleAbs(sm, alpha=float(bright), beta=0.0)
        bg = cv2.resize(sm, (tw_b, th_b), interpolation=cv2.INTER_LINEAR)
        return Image.fromarray(bg, mode="RGB")

    def _resize_bgr_fast(tw_r: int, th_r: int) -> np.ndarray:
        if iw == tw_r and ih == th_r:
            return np.ascontiguousarray(vp_bgr)
        interp = cv2.INTER_AREA if (tw_r < int(iw * 0.72) or th_r < int(ih * 0.72)) else cv2.INTER_LINEAR
        return cv2.resize(vp_bgr, (int(tw_r), int(th_r)), interpolation=interp)

    # Caminho ultrarrápido zero-copy: mantém painel em NumPy BGR e cola direto no canvas RGBA via Rust SIMD!
    _dst_buf_vp = getattr(canvas, "_np_buf", None)
    _, _rs_paste_vp = _obter_rust_v2_sl()
    _mk_low = str(media_kind or "").strip().lower()
    _pode_cache_vp = (not animate_motion) and (_mk_low == "foto")
    if use_bgr and _dst_buf_vp is not None and (_rs_paste_vp is not None or _RUST_COMPOSITE_VP is not None):
        _vp_bgr_ck = None
        panel_bgr = None
        # Cache apenas para fotos estáticas reais com assinatura rápida de pixels (nunca para clipes/vídeos ou vazio)
        if _pode_cache_vp:
            _pix_sig = (
                int(vp_bgr[0, 0, 0]),
                int(vp_bgr[ih // 2, iw // 2, 1]),
                int(vp_bgr[ih - 1, iw - 1, 2]),
                int(vp_bgr[ih // 4, (iw * 3) // 4, 0]),
                int(vp_bgr[(ih * 3) // 4, iw // 4, 2]),
            )
            _vp_bgr_ck = (id(vp_bgr), _pix_sig, iw, ih, rw, rh, bool(fit_exact), round(max_cover_ratio, 2), b_col, round(fx_foc, 2), round(fy_foc, 2))
            panel_bgr = _VP_PANEL_BGR_CACHE.get(_vp_bgr_ck)

        if panel_bgr is None:
            b_bgr = (int(b_col[2]), int(b_col[1]), int(b_col[0]))
            if fit_exact:
                if ratio_diff <= 1.12:
                    panel_bgr = _resize_bgr_fast(rw, rh)
                else:
                    scale = min(rw / float(max(1, iw)), rh / float(max(1, ih)))
                    nw, nh = max(16, int(round(iw * scale))), max(16, int(round(ih * scale)))
                    fg_b = _resize_bgr_fast(nw, nh)
                    panel_bgr = _fast_blur_bg_bgr(rw, rh, 0.24)
                    oy_fg = (rh - nh) // 2
                    ox_fg = (rw - nw) // 2
                    panel_bgr[oy_fg : oy_fg + nh, ox_fg : ox_fg + nw] = fg_b
                    cv2.rectangle(panel_bgr, (ox_fg, oy_fg), (ox_fg + nw - 1, oy_fg + nh - 1), b_bgr, 1)
            elif ar_img > ar_box * 1.12:
                scale_w = rw / float(max(1, iw))
                nw = rw
                nh = min(rh, max(16, int(round(ih * scale_w))))
                if nh >= rh - 16:
                    panel_bgr = _apply_kb_crop_bgr(rw, rh) if animate_motion else _resize_bgr_fast(rw, rh)
                else:
                    fg_b = _apply_kb_crop_bgr(nw, nh) if animate_motion else _resize_bgr_fast(nw, nh)
                    panel_bgr = _fast_blur_bg_bgr(rw, rh, 0.26)
                    oy_fg = (rh - nh) // 2
                    panel_bgr[oy_fg : oy_fg + nh, 0:nw] = fg_b
                    cv2.line(panel_bgr, (0, oy_fg), (rw - 1, oy_fg), b_bgr, 2)
                    cv2.line(panel_bgr, (0, oy_fg + nh - 1), (rw - 1, oy_fg + nh - 1), b_bgr, 2)
            elif ratio_diff <= max_cover_ratio:
                if animate_motion:
                    panel_bgr = _apply_kb_crop_bgr(rw, rh)
                else:
                    scale_cov = max(rw / float(max(1, iw)), rh / float(max(1, ih)))
                    src_w_c = max(16, min(iw, int(round(rw / scale_cov))))
                    src_h_c = max(16, min(ih, int(round(rh / scale_cov))))
                    sx_c = max(0, int(round((iw - src_w_c) * fx_foc)))
                    sy_c = max(0, int(round((ih - src_h_c) * fy_foc)))
                    roi_c = vp_bgr[sy_c : sy_c + src_h_c, sx_c : sx_c + src_w_c]
                    interp_c = cv2.INTER_AREA if (rw < int(src_w_c * 0.72) or rh < int(src_h_c * 0.72)) else cv2.INTER_LINEAR
                    panel_bgr = cv2.resize(roi_c, (rw, rh), interpolation=interp_c)
            else:
                scale = min(rw / float(max(1, iw)), rh / float(max(1, ih)))
                nw, nh = max(16, int(round(iw * scale))), max(16, int(round(ih * scale)))
                fg_b = _apply_kb_crop_bgr(nw, nh) if animate_motion else _resize_bgr_fast(nw, nh)
                panel_bgr = _fast_blur_bg_bgr(rw, rh, 0.24)
                ox_fg = (rw - nw) // 2
                oy_fg = (rh - nh) // 2
                panel_bgr[oy_fg : oy_fg + nh, ox_fg : ox_fg + nw] = fg_b

            if _vp_bgr_ck is not None:
                if len(_VP_PANEL_BGR_CACHE) >= 16:
                    _VP_PANEL_BGR_CACHE.clear()
                _VP_PANEL_BGR_CACHE[_vp_bgr_ck] = panel_bgr

        if _RUST_COMPOSITE_VP is not None:
            _RUST_COMPOSITE_VP(_dst_buf_vp, panel_bgr, _round_mask_np(rw, rh, 24), int(x1), int(y1), b_col, border_width=0)
        else:
            _rs_paste_vp(_dst_buf_vp, panel_bgr, _round_mask_np(rw, rh, 24), int(x1), int(y1), True)

    else:
        _vp_ck = None
        if _pode_cache_vp and src_obj is not None:
            if use_bgr:
                _pix_sig_p = (
                    int(vp_bgr[0, 0, 0]),
                    int(vp_bgr[ih // 2, iw // 2, 1]),
                    int(vp_bgr[ih - 1, iw - 1, 2]),
                )
            else:
                _pix_sig_p = src_obj.getpixel((iw // 2, ih // 2))
            _vp_ck = (id(src_obj), _pix_sig_p, iw, ih, rw, rh, bool(fit_exact), round(max_cover_ratio, 2), b_col, round(fx_foc, 2), round(fy_foc, 2))
            _vp_cached = _VP_PANEL_CACHE.get(_vp_ck)
            if _vp_cached is not None:
                panel = _vp_cached
            else:
                panel = None
        else:
            panel = None

        if panel is not None:
            pass
        elif fit_exact:
            if ratio_diff <= 1.12:
                panel = _cv_resize_rgb(src_obj, rw, rh, src_is_bgr=use_bgr)
            else:
                scale = min(rw / float(max(1, iw)), rh / float(max(1, ih)))
                nw, nh = max(16, int(round(iw * scale))), max(16, int(round(ih * scale)))
                fg = _cv_resize_rgb(src_obj, nw, nh, src_is_bgr=use_bgr)
                panel = _fast_blur_bg(rw, rh, 0.24)
                oy_fg = (rh - nh) // 2
                ox_fg = (rw - nw) // 2
                panel.paste(fg, (ox_fg, oy_fg))
                ImageDraw.Draw(panel).rectangle((ox_fg, oy_fg, ox_fg + nw - 1, oy_fg + nh - 1), outline=b_col, width=1)
        elif ar_img > ar_box * 1.12:
            scale_w = rw / float(max(1, iw))
            nw = rw
            nh = min(rh, max(16, int(round(ih * scale_w))))
            if nh >= rh - 16:
                panel = _apply_kb_crop(rw, rh) if animate_motion else _cv_resize_rgb(src_obj, rw, rh, src_is_bgr=use_bgr)
            else:
                fg = _apply_kb_crop(nw, nh) if animate_motion else _cv_resize_rgb(src_obj, nw, nh, src_is_bgr=use_bgr)
                panel = _fast_blur_bg(rw, rh, 0.26)
                oy_fg = (rh - nh) // 2
                panel.paste(fg, (0, oy_fg))
                d_tmp = ImageDraw.Draw(panel)
                d_tmp.line([(0, oy_fg), (rw, oy_fg)], fill=b_col, width=2)
                d_tmp.line([(0, oy_fg + nh - 1), (rw, oy_fg + nh - 1)], fill=b_col, width=2)
        elif ratio_diff <= max_cover_ratio:
            if animate_motion:
                panel = _apply_kb_crop(rw, rh)
            else:
                scale_cov = max(rw / float(max(1, iw)), rh / float(max(1, ih)))
                cw_cov = max(rw, int(round(iw * scale_cov)))
                ch_cov = max(rh, int(round(ih * scale_cov)))
                res = _cv_resize_rgb(src_obj, cw_cov, ch_cov, src_is_bgr=use_bgr)
                ox = max(0, int(round((cw_cov - rw) * fx_foc)))
                oy = max(0, int(round((ch_cov - rh) * fy_foc)))
                panel = res.crop((ox, oy, ox + rw, oy + rh))
        else:
            scale = min(rw / float(max(1, iw)), rh / float(max(1, ih)))
            nw, nh = max(16, int(round(iw * scale))), max(16, int(round(ih * scale)))
            fg = _apply_kb_crop(nw, nh) if animate_motion else _cv_resize_rgb(src_obj, nw, nh, src_is_bgr=use_bgr)
            panel = _fast_blur_bg(rw, rh, 0.24)
            panel.paste(fg, ((rw - nw) // 2, (rh - nh) // 2))

        if _vp_ck is not None and _vp_ck not in _VP_PANEL_CACHE:
            if len(_VP_PANEL_CACHE) >= 16:
                _VP_PANEL_CACHE.clear()
            _VP_PANEL_CACHE[_vp_ck] = panel

        # Cola miolo RGB opaco usando máscara arredondada AA (mais rápido que alpha_composite full-box)
        canvas.paste(panel, (x1, y1), _round_mask(rw, rh, 24))
    cd = ImageDraw.Draw(canvas, "RGBA")
    prog_f = float(progress)
    # Varredura especular no bisel superior do vidro ("Top-Bezel Glass Glint") em 0.02..0.12 e 0.52..0.62
    sheen_t = -1.0
    if 0.02 <= prog_f <= 0.12:
        sheen_t = (prog_f - 0.02) / 0.10
    elif 0.52 <= prog_f <= 0.62:
        sheen_t = (prog_f - 0.52) / 0.10
    if 0.0 <= sheen_t <= 1.0:
        sx_mid = int(x1 + 40 + (rw - 80) * sheen_t)
        span_w = min(220, rw // 4)
        sx_a = max(x1 + 24, min(x1 + rw - 28, sx_mid - span_w // 2))
        sx_b = max(sx_a + 12, min(x1 + rw - 24, sx_mid + span_w // 2))
        a_sh = int(145 * math.sin(math.pi * sheen_t))
        if a_sh > 8 and sx_b > sx_a + 8:
            tint_glint = tuple(min(255, int(c + (255 - c) * 0.55)) for c in b_col)
            cd.line([(sx_a, y1 + 2), (sx_b, y1 + 2)], fill=(255, 255, 255, a_sh), width=4)
            sx_t1 = min(sx_b - 6, sx_a + 18)
            sx_t2 = min(x1 + rw - 24, sx_b + 14)
            cd.line([(sx_t1, y1 + 5), (sx_t2, y1 + 5)], fill=tint_glint + (max(6, int(a_sh * 0.55)),), width=2)
            cd.line([(sx_a + 28, y1 + 7), (max(sx_a + 36, sx_b - 12), y1 + 7)], fill=b_col + (max(4, a_sh // 4),), width=1)
    if 0.0 <= prog_f <= 0.08:
        cut_k = max(0.0, min(1.0, 1.0 - (prog_f / 0.08)))
        pulse_rgb = tuple(min(255, int(c + (255 - c) * (0.55 * cut_k))) for c in b_col)
        cd.rounded_rectangle((x1, y1, x1 + rw - 1, y1 + rh - 1), radius=24, outline=pulse_rgb + (255,), width=5)
        cd.line([(x1 + 26, y1 + 2), (int(x1 + 26 + (rw - 52) * (1.0 - 0.5 * cut_k)), y1 + 2)], fill=(255, 255, 255, int(135 * cut_k)), width=2)
    elif ener_v > 0.62:
        # Borda reativa de dopamina em picos de ênfase vocal
        v_k = min(1.0, (ener_v - 0.62) / 0.38)
        pulse_rgb = tuple(min(255, int(c + (255 - c) * (0.38 * v_k))) for c in b_col)
        cd.rounded_rectangle((x1, y1, x1 + rw - 1, y1 + rh - 1), radius=24, outline=pulse_rgb + (int(215 + 40 * v_k),), width=4)
    else:
        cd.rounded_rectangle((x1, y1, x1 + rw - 1, y1 + rh - 1), radius=24, outline=b_col + (215,), width=3)

    pw = max(20, int((rw - 48) * prog_cl))
    cd.rounded_rectangle((x1 + 24, y1 + rh - 9, x1 + rw - 24, y1 + rh - 5), radius=2, fill=(24, 38, 68, 175))
    cd.rounded_rectangle((x1 + 24, y1 + rh - 9, x1 + 24 + pw, y1 + rh - 5), radius=2, fill=b_col + (235,))
    _desenhar_assinatura_viewport_canal(cd, (x1, y1, x1 + rw, y1 + rh), b_col, prog_cl, ener_v)


def _desenhar_assinatura_viewport_canal(
    cd: ImageDraw.ImageDraw,
    rect: tuple[int, int, int, int],
    border_col: tuple[int, int, int],
    prog_cl: float,
    ener_v: float,
) -> None:
    """Adiciona micro-detalhes visuais exclusivos por canal nos cantos da evidência (ancoragem subliminar da atenção)."""
    cid = str(os.environ.get("VIDEO_MAKER_CHANNEL") or "jhonatan-satiro").strip().lower()
    x1, y1, x2, y2 = rect
    al_base = int(165 + 75 * min(1.0, ener_v))
    if "constelacao" in cid or "terapia" in cid:
        # Nó dourado orgânico de luz nos 4 cantos internos
        col_g = (245, 215, 142, al_base)
        for cx_c, cy_c, sx, sy in ((x1 + 18, y1 + 18, 1, 1), (x2 - 18, y1 + 18, -1, 1), (x1 + 18, y2 - 18, 1, -1), (x2 - 18, y2 - 18, -1, -1)):
            cd.ellipse((cx_c - 3, cy_c - 3, cx_c + 3, cy_c + 3), fill=col_g)
            cd.line([(cx_c, cy_c), (cx_c + sx * 22, cy_c)], fill=col_g, width=2)
            cd.line([(cx_c, cy_c), (cx_c, cy_c + sy * 22)], fill=col_g, width=2)
    elif "geheime" in cid:
        # Cantoneiras documentais europeias + marcação de arquivo histórico
        col_a = (226, 194, 117, al_base)
        for cx_c, cy_c, sx, sy in ((x1 + 14, y1 + 14, 1, 1), (x2 - 14, y1 + 14, -1, 1), (x1 + 14, y2 - 14, 1, -1), (x2 - 14, y2 - 14, -1, -1)):
            cd.line([(cx_c, cy_c), (cx_c + sx * 26, cy_c)], fill=col_a, width=2)
            cd.line([(cx_c, cy_c), (cx_c, cy_c + sy * 26)], fill=col_a, width=2)
            cd.line([(cx_c + sx * 6, cy_c + sy * 6), (cx_c + sx * 14, cy_c + sy * 6)], fill=(140, 175, 210, al_base - 30), width=1)
    elif "inside" in cid and "tech" in cid:
        # Mira de telemetria Carmesim + Ouro (Investigative Tech Dossier)
        col_r = (220, 46, 68, al_base)
        col_y = (255, 204, 0, al_base)
        for cx_c, cy_c, sx, sy in ((x1 + 14, y1 + 14, 1, 1), (x2 - 14, y1 + 14, -1, 1), (x1 + 14, y2 - 14, 1, -1), (x2 - 14, y2 - 14, -1, -1)):
            cd.line([(cx_c, cy_c), (cx_c + sx * 28, cy_c)], fill=col_r, width=3)
            cd.line([(cx_c, cy_c), (cx_c, cy_c + sy * 28)], fill=col_r, width=3)
            cd.rectangle((cx_c + sx * 6 - 2, cy_c + sy * 6 - 2, cx_c + sx * 6 + 2, cy_c + sy * 6 + 2), fill=col_y)
    elif "drama" in cid:
        # Drama Shorts Play: Cantoneiras Carmesim Teatro + Dourado de Suspense
        col_dr = (230, 40, 75, al_base)
        col_gd = (255, 195, 80, al_base)
        for cx_c, cy_c, sx, sy in ((x1 + 14, y1 + 14, 1, 1), (x2 - 14, y1 + 14, -1, 1), (x1 + 14, y2 - 14, 1, -1), (x2 - 14, y2 - 14, -1, -1)):
            cd.line([(cx_c, cy_c), (cx_c + sx * 26, cy_c)], fill=col_dr, width=3)
            cd.line([(cx_c, cy_c), (cx_c, cy_c + sy * 26)], fill=col_dr, width=3)
            cd.ellipse((cx_c + sx * 8 - 2, cy_c + sy * 8 - 2, cx_c + sx * 8 + 2, cy_c + sy * 8 + 2), fill=col_gd)
    elif "gta" in cid:
        # Cantoneiras Neon Vice City Magenta + Amarelo Ouro Dossiê
        col_m = (255, 46, 147, al_base)
        col_o = (250, 204, 21, al_base)
        for cx_c, cy_c, sx, sy in ((x1 + 14, y1 + 14, 1, 1), (x2 - 14, y1 + 14, -1, 1), (x1 + 14, y2 - 14, 1, -1), (x2 - 14, y2 - 14, -1, -1)):
            cd.line([(cx_c, cy_c), (cx_c + sx * 30, cy_c)], fill=col_o if (sx * sy > 0) else col_m, width=3)
            cd.line([(cx_c, cy_c), (cx_c, cy_c + sy * 30)], fill=col_o if (sx * sy > 0) else col_m, width=3)
    else:
        # @jhonatan.satiro: Cantoneiras Cyber-Investigativas Ciano + Âmbar
        col_c = border_col[:3] + (al_base,)
        for cx_c, cy_c, sx, sy in ((x1 + 14, y1 + 14, 1, 1), (x2 - 14, y1 + 14, -1, 1), (x1 + 14, y2 - 14, 1, -1), (x2 - 14, y2 - 14, -1, -1)):
            cd.line([(cx_c, cy_c), (cx_c + sx * 24, cy_c)], fill=col_c, width=2)
            cd.line([(cx_c, cy_c), (cx_c, cy_c + sy * 24)], fill=col_c, width=2)


def _desenhar_grafo_constelacao_sistemica(
    d: ImageDraw.ImageDraw,
    cx: int,
    cy: int,
    rx: int,
    ry: int,
    t_sec: float,
    v_energy: float,
    accent: tuple[int, int, int] = (245, 215, 142),
    cyan: tuple[int, int, int] = (217, 164, 65),
) -> None:
    """
    Desenha uma Constelação Familiar Sistêmica viva (nós dourados interconectados por fios de luz
    que respiram com a voz da narradora), gerando conexão emocional, oxitocina e retenção hipnótica
    para o canal 100% faceless `constelacao-sistemica-terapia`.
    """
    ener = max(0.18, min(1.0, float(v_energy)))
    pulso = 0.5 + 0.5 * math.sin(float(t_sec) * 2.4)
    # 2 anéis harmônicos de pertencimento (As Ordens do Amor)
    for k_ring, frac in ((1, 0.52), (2, 0.90)):
        rr_x = int(rx * frac * (1.0 + 0.025 * ener * math.sin(t_sec * 1.8 + k_ring)))
        rr_y = int(ry * frac * (1.0 + 0.025 * ener * math.cos(t_sec * 1.8 + k_ring)))
        a_ring = int(55 + 45 * ener) if k_ring == 1 else int(38 + 30 * pulso)
        d.ellipse((cx - rr_x, cy - rr_y, cx + rr_x, cy + rr_y), outline=accent[:3] + (a_ring,), width=2 if k_ring == 1 else 1)

    # 7 Nós sistêmicos (Ancestrais / Pais / Filhos / Vínculo Central) com deriva orgânica suave
    base_nodes = (
        (0.0, 0.0, 11, True),       # 0: Vínculo Central (Self / Cura)
        (-0.56, -0.52, 8, False),   # 1: Linhagem Paterna
        (0.56, -0.52, 8, False),    # 2: Linhagem Materna
        (-0.78, 0.14, 7, False),    # 3: Ancestral 1
        (0.78, 0.14, 7, False),     # 4: Ancestral 2
        (-0.38, 0.68, 8, True),     # 5: Descendência / Criança Interior
        (0.38, 0.68, 8, False),     # 6: Destino / Harmonia
    )
    pts: list[tuple[int, int, int, bool]] = []
    for idx_n, (nx, ny, r_n, is_gold) in enumerate(base_nodes):
        dx = math.sin(t_sec * 1.15 + idx_n * 1.3) * 0.055 * rx
        dy = math.cos(t_sec * 0.95 + idx_n * 1.7) * 0.055 * ry
        px = int(cx + nx * rx + dx)
        py = int(cy + ny * ry + dy)
        pts.append((px, py, r_n, is_gold))

    # Fios dourados de conexão sistêmica (lealdades e fluxo de amor)
    edges = ((0, 1), (0, 2), (0, 5), (0, 6), (1, 2), (1, 3), (2, 4), (3, 5), (4, 6), (5, 6))
    for i_a, i_b in edges:
        xa, ya, _, _ = pts[i_a]
        xb, yb, _, _ = pts[i_b]
        wave_e = 0.5 + 0.5 * math.sin(t_sec * 3.2 + (i_a + i_b) * 0.8)
        a_line = int(75 + 95 * ener * wave_e)
        col_l = accent[:3] + (a_line,) if (i_a == 0 or i_b == 0) else cyan[:3] + (max(50, a_line - 28),)
        d.line([(xa, ya), (xb, yb)], fill=col_l, width=2 if (i_a == 0 or i_b == 0) else 1)
        # Partícula de luz viajando pelo vínculo até o nó central
        if i_a == 0 or i_b == 0:
            u_p = ((t_sec * 0.45 + (i_a + i_b) * 0.21) % 1.0)
            mx = int(xb + (xa - xb) * u_p)
            my = int(yb + (ya - yb) * u_p)
            d.ellipse((mx - 3, my - 3, mx + 3, my + 3), fill=(255, 248, 225, int(160 + 85 * ener)))

    # Desenha cada nó com halo acolhedor pulsante
    for idx_n, (px, py, r_n, is_gold) in enumerate(pts):
        r_dyn = int(r_n + (3 if idx_n == 0 else 2) * ener * (0.5 + 0.5 * math.sin(t_sec * 4.0 + idx_n)))
        col_node = accent[:3] if is_gold else cyan[:3]
        d.ellipse((px - r_dyn - 6, py - r_dyn - 6, px + r_dyn + 6, py + r_dyn + 6), fill=col_node + (int(48 + 45 * ener),))
        d.ellipse((px - r_dyn, py - r_dyn, px + r_dyn, py + r_dyn), fill=col_node + (245,), outline=(255, 250, 235, 240), width=2)


def draw_floating_subtitle_cinema(
    canvas: Image.Image,
    word_timings: list[dict],
    audio_time_sec: float,
    y_center: int,
    font_fn=None,
    font_size: int = 54,
    grad_start_y: int = 760,
    accent_rgb: tuple[int, int, int] = (255, 184, 28),
    cyan_rgb: tuple[int, int, int] = (34, 211, 238),
    caption_title: str = "",
    caption_highlight: str = "",
    scene_idx: int = 0,
    total_scenes: int = 10,
    lang: str = "pt-BR",
) -> Image.Image:
    """Legenda flutuante sobre degradê cinematográfico sem barra preta seca e sem tremor lateral + Card Branco V1 nos 2 momentos de CTA."""
    if not word_timings:
        return canvas
    w, h = canvas.size
    # Cache do degradê inferior da legenda (apenas a faixa y=grad_start_y..h): elimina 160 draws + 8MB RGBA por quadro!
    g_key = (w, h, grad_start_y)
    g_cache = getattr(draw_floating_subtitle_cinema, "_grad_cache", None)
    if g_cache is None:
        g_cache = {}
        draw_floating_subtitle_cinema._grad_cache = g_cache
    grad_strip = g_cache.get(g_key)
    if grad_strip is None:
        span = max(1, h - grad_start_y)
        grad_strip = Image.new("RGBA", (w, span), (0, 0, 0, 0))
        gd = ImageDraw.Draw(grad_strip)
        for dy in range(0, span, 2):
            frac = dy / float(span)
            gd.line([(0, dy), (w, dy)], fill=(5, 8, 16, int(220 * (frac ** 1.35))), width=2)
        if len(g_cache) > 8:
            g_cache.clear()
        g_cache[g_key] = grad_strip

    active_idx = 0
    for idx, wt in enumerate(word_timings):
        if audio_time_sec >= float(wt.get("start", 0.0)):
            active_idx = idx
        else:
            break

    # Detecta se esta cena tem CTA de inscrição (falado pelo narrador OU nos 2 momentos estratégicos: meio e fim)
    show_cta_bar = False
    sub_clicked = False
    if len(word_timings) >= 4:
        _wt_id = id(word_timings)
        _cta_c = _CTA_SCAN_CACHE.get(_wt_id)
        if _cta_c is not None and _cta_c[0] == len(word_timings):
            _, _achou_sub_idx, _achou_like_idx, _achou_com_idx = _cta_c
        else:
            _cta_sub_words = {
                "inscreve", "inscreva", "inscrito", "inscrever", "subscribe", "subscribed",
                "suscríbete", "suscribete", "abonnez", "abonne", "abonniere", "abonnieren",
                "subscreve", "subscreva",
            }
            _cta_like_words = {
                "curtindo", "agregou", "like", "enjoying", "gusta", "aimez", "gefällt", "gefallt", "disfrutando", "gostar",
            }
            _cta_com_words = {
                "comente", "comenta", "comentário", "comentarios", "comentários", "opinião", "opiniao",
                "comment", "comments", "kommentar", "kommentare", "meinung", "commentaire", "commentaires",
            }
            _achou_sub_idx = None
            _achou_like_idx = None
            _achou_com_idx = None
            for w_i, wt in enumerate(word_timings):
                clean_tok = _RE_NONWORD_SL.sub("", str(wt.get("word") or "").lower())
                if _achou_like_idx is None and clean_tok in _cta_like_words:
                    _achou_like_idx = max(0, w_i - 1)
                if _achou_com_idx is None and clean_tok in _cta_com_words:
                    _achou_com_idx = w_i
                if clean_tok in _cta_sub_words:
                    _achou_sub_idx = w_i
                    break
            if len(_CTA_SCAN_CACHE) >= 64:
                _CTA_SCAN_CACHE.clear()
            _CTA_SCAN_CACHE[_wt_id] = (len(word_timings), _achou_sub_idx, _achou_like_idx, _achou_com_idx)
        _n_tot = max(1, int(total_scenes or 10))
        _cena_meio = max(2, _n_tot // 2) if _n_tot >= 5 else 2
        _cena_fim = max(1, _n_tot - 1)
        if _achou_sub_idx is not None:
            first_cta_idx = _achou_like_idx if (_achou_like_idx is not None and (_achou_sub_idx - _achou_like_idx) <= 8) else max(0, _achou_sub_idx - 4)
            end_cta_idx = min(len(word_timings) - 1, _achou_sub_idx + 12)
            if first_cta_idx <= active_idx <= end_cta_idx:
                show_cta_bar = True
                sub_clicked = active_idx >= _achou_sub_idx
        elif scene_idx in (_cena_meio, _cena_fim):
            first_cta_idx = int(len(word_timings) * 0.45)
            inscreve_idx = int(len(word_timings) * 0.68)
            end_cta_idx = min(len(word_timings) - 1, inscreve_idx + 10)
            if first_cta_idx <= active_idx <= end_cta_idx:
                show_cta_bar = True
                sub_clicked = active_idx >= inscreve_idx

    if show_cta_bar:
        y_center = min(h - 72, y_center + 38)
        caption_title = ""

    chunk_size = 3
    start_w = (active_idx // chunk_size) * chunk_size
    chunk_words = word_timings[start_w:min(len(word_timings), start_w + chunk_size)]
    if not chunk_words:
        _blend_rgba(canvas, grad_strip, (0, grad_start_y))
        return canvas

    words_tuple = tuple(str(wt.get("word") or "").upper() for wt in chunk_words)
    sub_y0 = min(grad_start_y, max(0, y_center - 130))
    sub_h = max(1, h - sub_y0)
    sub_key = (
        w, h, sub_y0, y_center, font_size, words_tuple,
        active_idx - start_w, caption_title, caption_highlight,
        accent_rgb[:3], cyan_rgb[:3], grad_start_y,
    )
    sub_cache = getattr(draw_floating_subtitle_cinema, "_sub_strip_cache", None)
    if sub_cache is None:
        sub_cache = {}
        draw_floating_subtitle_cinema._sub_strip_cache = sub_cache
    cached_entry = sub_cache.get(sub_key)
    if cached_entry is not None:
        sub_strip, act_box_rel = cached_entry
    else:
        sub_strip = Image.new("RGBA", (w, sub_h), (0, 0, 0, 0))
        if sub_y0 <= grad_start_y:
            sub_strip.paste(grad_strip, (0, grad_start_y - sub_y0))
        else:
            sub_strip.paste(grad_strip.crop((0, sub_y0 - grad_start_y, w, grad_strip.height)), (0, 0))
        d = ImageDraw.Draw(sub_strip)
        max_sub_w = int(w * 0.86)
        cur_fs = font_size
        meas = []
        tot_w = 0
        sp = 22
        while cur_fs >= 32:
            f = _get_font(font_fn, cur_fs, bold=True, black=True)
            sp = max(14, int(cur_fs * 0.38))
            meas = []
            for li, wt in enumerate(chunk_words):
                gi = start_w + li
                w_str = words_tuple[li]
                bb = d.textbbox((0, 0), w_str, font=f)
                meas.append((gi, wt, w_str, bb[2] - bb[0], bb[3] - bb[1], bb, f))
            tot_w = sum(m[3] for m in meas) + sp * max(0, len(meas) - 1)
            if tot_w <= max_sub_w:
                break
            cur_fs -= 3

        cx = (w - tot_w) // 2
        max_h = max((m[4] for m in meas), default=40)
        y_top = (y_center - max_h // 2) - sub_y0

        if caption_title:
            f_cap = _get_font(font_fn, 17, bold=True)
            txt_cap = caption_title.upper()[:34]
            cbb = d.textbbox((0, 0), txt_cap, font=f_cap)
            cw_c = cbb[2] - cbb[0]
            c_box = ((w - cw_c) // 2 - 16, y_top - 42, (w + cw_c) // 2 + 16, y_top - 12)
            d.rounded_rectangle(c_box, radius=10, fill=(10, 18, 38, 225), outline=cyan_rgb[:3] + (190,), width=2)
            _draw_centered_xy(d, c_box, txt_cap, f_cap, cyan_rgb[:3] + (255,))

        hl_clean = re.sub(r"[^\w]", "", caption_highlight.upper()) if caption_highlight else ""
        act_box_rel = None
        for gi, wt, w_str, wp, hp, bb, f_use in meas:
            is_act = (gi == active_idx)
            clean_w = re.sub(r"[^\w]", "", w_str)
            is_hl = bool(hl_clean and (clean_w == hl_clean or hl_clean in clean_w))
            ty = y_top - bb[1]
            if is_act or is_hl:
                pad_x, pad_top, pad_bot = 18, 10, 18
                box = (cx - pad_x, y_top - pad_top, cx + wp + pad_x, y_top + max_h + pad_bot)
                pill_col = accent_rgb[:3] + (255,) if is_act else cyan_rgb[:3] + (235,)
                d.rounded_rectangle(box, radius=15, fill=pill_col, outline=(255, 255, 255, 200), width=2)
                if is_act:
                    act_box_rel = (box[0], box[1] + sub_y0, box[2], box[3] + sub_y0)
                d.text((cx - bb[0], ty), w_str, font=f_use, fill=(10, 14, 24, 255))
            else:
                d.text((cx + 3 - bb[0], ty + 4), w_str, font=f_use, fill=(0, 0, 0, 220))
                d.text((cx - bb[0], ty), w_str, font=f_use, fill=(248, 250, 252, 255), stroke_width=3, stroke_fill=(6, 10, 20, 240))
            cx += wp + sp
        if len(sub_cache) >= 32:
            sub_cache.clear()
        sub_cache[sub_key] = (sub_strip, act_box_rel)

    _blend_rgba(canvas, sub_strip, (0, sub_y0))
    karaoke = os.environ.get("VIDEO_MAKER_KARAOKE", "1") != "0"
    if karaoke and act_box_rel is not None:
        wt_act = chunk_words[active_idx - start_w]
        w_st = float(wt_act.get("start", 0.0))
        w_en = max(w_st + 0.08, float(wt_act.get("end", w_st + 0.25)))
        w_prog = max(0.08, min(1.0, (audio_time_sec - w_st) / (w_en - w_st)))
        bw = max(8, int((act_box_rel[2] - act_box_rel[0] - 28) * w_prog))
        dc = ImageDraw.Draw(canvas, "RGBA")
        # Halo de impacto dopaminérgico nos primeiros 90ms da palavra ativa
        if w_prog <= 0.38:
            pop_a = int(165 * math.sin((w_prog / 0.38) * math.pi))
            dc.rounded_rectangle(
                (act_box_rel[0] - 3, act_box_rel[1] - 3, act_box_rel[2] + 3, act_box_rel[3] + 3),
                radius=18,
                outline=(255, 255, 255, pop_a),
                width=2,
            )
        dc.rounded_rectangle((act_box_rel[0] + 14, act_box_rel[3] - 9, act_box_rel[2] - 14, act_box_rel[3] - 5), radius=2, fill=(10, 14, 24, 65))
        dc.rounded_rectangle((act_box_rel[0] + 14, act_box_rel[3] - 9, act_box_rel[0] + 14 + bw, act_box_rel[3] - 5), radius=2, fill=(10, 14, 24, 225))

    if show_cta_bar:
        try:
            try:
                from robots.free_engine import _obter_card_inscricao_branco as _get_card_v1
            except ImportError:
                from free_engine import _obter_card_inscricao_branco as _get_card_v1
            _lg_c = (lang or os.environ.get("VIDEO_MAKER_LANG") or "pt-BR").split("-")[0].lower()
            _card_v1 = _get_card_v1(430, 74, bool(sub_clicked), _lg_c)
            if _card_v1 is not None:
                _blend_rgba(canvas, _card_v1, ((w - _card_v1.width) // 2, 834))
        except Exception:
            pass
    elif len(word_timings) >= 4 and locals().get("_achou_com_idx") is not None:
        _c_idx = int(locals()["_achou_com_idx"])
        if max(0, _c_idx - 3) <= active_idx <= min(len(word_timings) - 1, _c_idx + 8):
            try:
                _lg_cm = (lang or os.environ.get("VIDEO_MAKER_LANG") or "pt-BR").strip()
                _txt_cm = f"💬 {_T('fig_comenta', _lg_cm)}"
                _f_cm = _get_font(font_fn, 19, bold=True)
                _dc_cm = ImageDraw.Draw(canvas, "RGBA")
                _bb_cm = _dc_cm.textbbox((0, 0), _txt_cm, font=_f_cm)
                _cw_cm = (_bb_cm[2] - _bb_cm[0]) + 48
                _cx0_cm = (w - _cw_cm) // 2
                _cy0_cm = 842
                _dc_cm.rounded_rectangle((_cx0_cm, _cy0_cm, _cx0_cm + _cw_cm, _cy0_cm + 44), radius=22, fill=(14, 23, 44, 242), outline=accent_rgb[:3] + (245,), width=2)
                _draw_centered_xy(_dc_cm, (_cx0_cm, _cy0_cm, _cx0_cm + _cw_cm, _cy0_cm + 44), _txt_cm, _f_cm, (248, 250, 252, 255))
            except Exception:
                pass
    return canvas


def render_hybrid_16x9_frame(
    mode: str,
    vp_bgr: np.ndarray,
    avatar_talking: Image.Image | None,
    chapter_label: str,
    handle_meta: str,
    headline: str,
    presenter_name: str,
    presenter_sub: str,
    keyword: str,
    hero_metric: str,
    metric_sub: str,
    bullets: list[tuple[str, str, bool]],
    word_timings: list[dict],
    audio_time_sec: float,
    overall_progress: float,
    shot_progress: float,
    v_energy: float,
    theme: dict,
    lang: str = "pt-BR",
    font_fn=None,
    caption_title: str = "",
    caption_highlight: str = "",
    spotlight_focus: bool = False,
    scene_tag: str = "default",
    media_kind: str = "",
) -> np.ndarray:
    """Renderiza um quadro 1920x1080 completo no sistema híbrido (`h1_spotlight`, `h2_bento` ou `h3_broadcast`)."""
    W, H = 1920, 1080
    l_code = (lang or "pt-BR").split("-")[0].lower()
    _cid_16, _pal_acc, _pal_cyan, card_inner, card_border, card_fill = _paleta_shorts_canal()
    if _cid_16 and _cid_16 != "jhonatan-satiro":
        accent = _pal_acc
        cyan = _pal_cyan
    else:
        accent = theme.get("accent", _pal_acc)[:3]
        cyan = theme.get("cyan", _pal_cyan)[:3]
    green = theme.get("green", (34, 197, 94, 255))[:3]

    def _draw_faceless_16x9_stage_card(fx1: int, fy1: int, fx2: int, fy2: int) -> None:
        """Painel vivo de Constelação Familiar & Síntese Reflexiva para 16:9 sem avatar (zero palco vazio à esquerda)."""
        d_f16 = ImageDraw.Draw(canvas, "RGBA")
        d_f16.rounded_rectangle((fx1, fy1, fx2, fy2), radius=26, fill=card_fill + (236,), outline=card_border + (185,), width=2)
        # Área superior do card: Grafo Vivo de Constelação Sistêmica
        g_box = (fx1 + 20, fy1 + 20, fx2 - 20, fy1 + 292)
        d_f16.rounded_rectangle(g_box, radius=18, fill=card_inner + (235,), outline=accent + (135,), width=1)
        _desenhar_grafo_constelacao_sistemica(
            d_f16,
            (g_box[0] + g_box[2]) // 2,
            (g_box[1] + g_box[3]) // 2,
            max(60, (g_box[2] - g_box[0]) // 2 - 26),
            max(48, (g_box[3] - g_box[1]) // 2 - 22),
            audio_time_sec,
            v_energy,
            accent=accent,
            cyan=cyan,
        )
        # Pílula de tema / palavra-chave emocional logo abaixo do grafo
        _kw_f16 = _truncar_palavras(str(keyword or hero_metric or chapter_label or presenter_name).upper(), 24)
        d_f16.rounded_rectangle((fx1 + 24, fy1 + 310, fx2 - 24, fy1 + 350), radius=11, fill=card_fill + (240,), outline=accent + (195,), width=1)
        _f_kw16 = _fit_text_font(d_f16, _kw_f16, (fx2 - fx1) - 68, font_fn, 16, min_sz=12, bold=True)
        _draw_centered_xy(d_f16, (fx1 + 24, fy1 + 310, fx2 - 24, fy1 + 350), _kw_f16, _f_kw16, accent + (255,))
        # Síntese reflexiva completa da cena
        d_f16.rounded_rectangle((fx1 + 24, fy1 + 368, fx1 + 30, fy2 - 26), radius=3, fill=accent + (255,))
        _txt_f16 = " ".join(str(t_b).strip() for _, t_b, _ in (bullets or []) if str(t_b).strip()) or str(headline or "")
        _f_b16 = _get_font(font_fn, 19, True)
        _max_w16 = (fx2 - fx1) - 72
        _lns_16: list[str] = []
        _cur_16 = ""
        for _w16 in _txt_f16.split():
            _c16 = f"{_cur_16} {_w16}".strip()
            if (d_f16.textbbox((0, 0), _c16, font=_f_b16)[2] - d_f16.textbbox((0, 0), _c16, font=_f_b16)[0]) <= _max_w16:
                _cur_16 = _c16
            else:
                if _cur_16:
                    _lns_16.append(_cur_16)
                _cur_16 = _w16
        if _cur_16:
            _lns_16.append(_cur_16)
        _lns_16 = _lns_16[:5]
        _y0_16 = fy1 + 374 + max(0, ((fy2 - fy1 - 404) - len(_lns_16) * 34) // 2)
        for _i16, _ln16 in enumerate(_lns_16):
            d_f16.text((fx1 + 44, _y0_16 + _i16 * 34), _ln16, font=_f_b16, fill=(248, 246, 240, 255))

    _top_hdr_16 = (caption_title or re.sub(r"^\d+\s*[•·\-]?\s*", "", (chapter_label or "")).strip() or keyword or headline).strip()
    # Cache da base estática RGBA zero-copy (fundo + watermark + topbar + headline) por tomada
    _st_key = (W, H, _cid_16, mode, scene_tag, chapter_label, handle_meta, accent, cyan, headline, keyword, _top_hdr_16)
    _st_cache = getattr(render_hybrid_16x9_frame, "_static_base_cache", None)
    if _st_cache is None:
        _st_cache = {}
        render_hybrid_16x9_frame._static_base_cache = _st_cache
    if _st_key in _st_cache:
        canvas = _novo_canvas_zero_copy(_st_cache[_st_key], reutilizar_tls=True)
        d = ImageDraw.Draw(canvas, "RGBA")
    else:
        vp_pil_bg = Image.fromarray(cv2.cvtColor(vp_bgr, cv2.COLOR_BGR2RGB))
        canvas_init = build_unified_backdrop(W, H, vp_pil_bg, overall_progress, accent, cyan, bg_key=f"16x9_{_cid_16}_{scene_tag}")
        d = ImageDraw.Draw(canvas_init, "RGBA")
        draw_topbar_unified(d, W, chapter_label, handle_meta, font_fn=font_fn, cyan_rgb=cyan, accent_rgb=accent)
        if mode == "h2_bento":
            _desenhar_sombra_card_3d(canvas_init, (486, 86, 1872, 842), offset=(14, 16))
            d = ImageDraw.Draw(canvas_init, "RGBA")
            d.rounded_rectangle((486, 86, 1872, 842), radius=28, fill=card_fill + (242,), outline=accent + (175,), width=2)
            draw_highlighter_headline(d, 560, 108, 1240, headline, keyword, font_fn=font_fn, base_size=34, hl_bg=accent + (255,))
        elif mode == "h3_broadcast":
            _desenhar_sombra_card_3d(canvas_init, (630, 146, 1832, 822), offset=(14, 16))
            d = ImageDraw.Draw(canvas_init, "RGBA")
            draw_highlighter_headline(d, 632, 84, 1210, headline, keyword, font_fn=font_fn, base_size=34, hl_bg=accent + (255,))
        else:
            _desenhar_sombra_card_3d(canvas_init, (580, 146, 1782, 822), offset=(14, 16))
            d = ImageDraw.Draw(canvas_init, "RGBA")
            draw_highlighter_headline(d, 580, 86, 1240, _top_hdr_16, keyword, font_fn=font_fn, base_size=32, hl_bg=accent + (255,))
        base_rgba_np = np.ascontiguousarray(np.asarray(canvas_init.convert("RGBA"), dtype=np.uint8))
        if len(_st_cache) >= 8:
            _st_cache.clear()
        _st_cache[_st_key] = base_rgba_np
        canvas = _novo_canvas_zero_copy(base_rgba_np, reutilizar_tls=True)
        d = ImageDraw.Draw(canvas, "RGBA")
    _desenhar_particulas_3d(canvas, accent, cyan, audio_time_sec, v_energy)
    d = ImageDraw.Draw(canvas, "RGBA")

    if mode == "h2_bento":
        # Card Bento Superior Esquerdo: Personagem perfeitamente adequado dentro da moldura + textos à direita
        card_host = (48, 88, 466, 388)
        d.rounded_rectangle(card_host, radius=26, fill=card_fill + (238,), outline=card_border + (175,), width=2)
        inner_av = (62, 102, 230, 374)
        _AVATAR_STAR_ANCHOR["16x9"] = (146, 128, 11, 26)
        d.rounded_rectangle(inner_av, radius=18, fill=card_inner + (255,))
        if avatar_talking is not None:
            encaixar_personagem_no_card(
                canvas,
                avatar_talking,
                inner_av,
                radius=18,
                glow_rgb=accent,
                top_headroom_px=12,
                bottom_fade_px=18,
                allow_top_popout_px=8,
            )
            d = ImageDraw.Draw(canvas, "RGBA")
        else:
            _desenhar_grafo_constelacao_sistemica(
                d, 146, 238, 66, 108, audio_time_sec, v_energy, accent=accent, cyan=cyan
            )
        d.rounded_rectangle(card_host, radius=26, outline=card_border + (175,), width=2)

        d.text((246, 118), _T("hud_em_analise", l_code)[:18], font=_get_font(font_fn, 13, True), fill=cyan + (255,))
        _sys_fb = {"pt": "SISTEMA", "en": "SYSTEM", "de": "SYSTEM", "es": "SISTEMA", "fr": "SYSTÈME"}.get(l_code, "SYSTEM")
        raw_sub_ch = re.sub(r"^(?:ATO|CAP[ÍI]TULO|PARTE|ACT|CHAPTER|TEIL)?\s*\d+\s*[•·\-:]?\s*", "", (chapter_label or _sys_fb).upper()).strip()
        tit_sub = _truncar_palavras(raw_sub_ch or _sys_fb, 22)
        _f_tsub = _fit_text_font(d, tit_sub, 202, font_fn, 20, min_sz=13, bold=True, black=True)
        d.text((246, 142), tit_sub, font=_f_tsub, fill=accent + (255,))
        d.text((246, 182), presenter_name[:18], font=_get_font(font_fn, 17, True), fill=(248, 250, 252, 255))
        if keyword:
            kw_s = f"{_T('hud_foco_tema', l_code)} {_truncar_palavras(keyword.upper(), 16)}"
            d.rounded_rectangle((246, 222, 448, 256), radius=10, fill=card_fill + (235,), outline=accent + (180,), width=1)
            _f_kws = _fit_text_font(d, kw_s, 186, font_fn, 13, min_sz=10, bold=True)
            _draw_centered_xy(d, (246, 222, 448, 256), kw_s, _f_kws, accent + (255,))
        for bi in range(8):
            mod = 0.4 + 0.6 * abs(math.sin(audio_time_sec * 11.5 + bi * 0.75))
            bh = int(5 + 18 * max(0.2, v_energy) * mod)
            bx = 250 + bi * 21
            d.rounded_rectangle((bx, 336 - bh, bx + 8, 336 + bh), radius=4, fill=accent + (245,) if bi in (2, 4) else cyan + (230,))

        # Bento Inferior Esquerdo: Métrica + Síntese Contextual Completa (sem cortar palavras ao meio e sem fatiar em 01/02/03)
        d.rounded_rectangle((48, 410, 466, 842), radius=26, fill=card_fill + (238,), outline=card_border + (165,), width=2)
        d.text((74, 434), _T("hud_impacto_verif", l_code), font=_get_font(font_fn, 14, True), fill=cyan + (255,))
        _dest_fb = {"pt": "DESTAQUE", "en": "HIGHLIGHT", "de": "FOKUS", "es": "DESTACADO", "fr": "POINT CLÉ"}.get(l_code, "HIGHLIGHT")
        _hm_txt = str(hero_metric or _dest_fb).strip()
        _f_hm = _fit_text_font(d, _hm_txt, 368, font_fn, 44, min_sz=22, bold=True, black=True)
        d.text((74, 460), _hm_txt, font=_f_hm, fill=accent + (255,))
        _ms_txt = str(metric_sub or "").strip()
        _f_ms = _fit_text_font(d, _ms_txt, 368, font_fn, 16, min_sz=12, bold=False)
        d.text((74, 520), _ms_txt, font=_f_ms, fill=(204, 214, 232, 255))
        d.line([(74, 558), (440, 558)], fill=card_border + (75,), width=1)
        d.rounded_rectangle((70, 578, 444, 818), radius=18, fill=card_inner + (225,), outline=card_border + (130,), width=2)
        d.rounded_rectangle((84, 598, 90, 798), radius=3, fill=accent + (255,))
        _full_b_txt = " ".join(str(t_b).strip() for _, t_b, _ in (bullets or []) if str(t_b).strip()) or headline
        _f_b_ctx = _get_font(font_fn, 18, True)
        _b_lines: list[str] = []
        _cur_bl = ""
        for _w_b in _full_b_txt.split():
            _cand_bl = f"{_cur_bl} {_w_b}".strip()
            if (d.textbbox((0, 0), _cand_bl, font=_f_b_ctx)[2] - d.textbbox((0, 0), _cand_bl, font=_f_b_ctx)[0]) <= 318:
                _cur_bl = _cand_bl
            else:
                if _cur_bl:
                    _b_lines.append(_cur_bl)
                _cur_bl = _w_b
        if _cur_bl:
            _b_lines.append(_cur_bl)
        _b_lines = _b_lines[:5]
        _by_start = 598 + max(0, (200 - len(_b_lines) * 34) // 2)
        for _li_b, _ln_b in enumerate(_b_lines):
            d.text((104, _by_start + _li_b * 34), _ln_b, font=_f_b_ctx, fill=(244, 248, 255, 255))

        _compose_viewport_card(canvas, None, (604, 172, 1754, 818), cyan, progress=shot_progress, fit_exact=bool(spotlight_focus), max_cover_ratio=1.38, vp_bgr=vp_bgr, v_energy=v_energy, media_kind=media_kind)
        d = ImageDraw.Draw(canvas, "RGBA")
        tag_s = _T("hud_fonte_oficial", l_code)
        d.rounded_rectangle((624, 192, 912, 232), radius=11, fill=card_fill + (238,), outline=cyan + (210,), width=2)
        d.ellipse((640, 206, 652, 218), fill=green + (255,))
        d.text((664, 202), tag_s[:26], font=_get_font(font_fn, 15, True), fill=(248, 250, 252, 255))

    elif mode == "h3_broadcast":
        # H3 Broadcast: Busto Grande + Deck 16:9 Exato + Lower-Third
        if avatar_talking is not None:
            busto_big = preparar_busto_com_rim_light(avatar_talking, 620, glow_rgb=accent, usar_rim=True)
            # Encaixa sem vazar abaixo da lower-third
            by_host = 242
            bx_host = max(-10, 210 - busto_big.width // 2)
            _AVATAR_STAR_ANCHOR["16x9"] = (bx_host + busto_big.width // 2, by_host - 36, 16, 40)
            _desenhar_aura_estudio_avatar(canvas, bx_host + busto_big.width // 2, by_host + 260, 265, accent, v_energy)
            _desenhar_palco_holografico_3d(canvas, bx_host + busto_big.width // 2, 770, 205, accent, cyan, audio_time_sec, v_energy)
            # Recorta qualquer pixel abaixo do rodapé da lower-third (y=846)
            crop_h = min(busto_big.height, 846 - by_host)
            if crop_h > 32:
                _blend_rgba_crop_h(canvas, busto_big, (bx_host, by_host), crop_h)
        else:
            _draw_faceless_16x9_stage_card(44, 146, 588, 756)
        _compose_viewport_card(canvas, None, (630, 146, 1832, 822), accent, progress=shot_progress, layered_back=False, fit_exact=bool(spotlight_focus), max_cover_ratio=1.38, vp_bgr=vp_bgr, v_energy=v_energy, media_kind=media_kind)
        d = ImageDraw.Draw(canvas, "RGBA")
        live_tag = f"{_T('hud_fonte_vivo', l_code)}  •  {keyword.upper()[:16] if keyword else _T('hud_doc_visual', l_code)}"
        d.rounded_rectangle((654, 166, 1030, 208), radius=11, fill=card_fill + (238,), outline=cyan + (220,), width=2)
        d.ellipse((672, 181, 684, 193), fill=(239, 68, 68, 255))
        d.text((696, 177), live_tag[:32], font=_get_font(font_fn, 15, True), fill=(248, 250, 252, 255))
        canvas = _draw_lower_third_host(canvas, 44, 774, 544 if avatar_talking is None else 480, presenter_name, presenter_sub, v_energy, audio_time_sec, font_fn, accent, cyan)

    else:
        # H1 Spotlight Documental: Título do capítulo limpo + Deck 16:9 Exato (1202x676) sem cortar topo/laterais + Busto + Lower-Third
        _compose_viewport_card(
            canvas, None, (580, 146, 1782, 822), cyan, progress=shot_progress,
            layered_back=False, spotlight_box=None, tilt_perspective=False, fit_exact=bool(spotlight_focus), max_cover_ratio=1.38, vp_bgr=vp_bgr, v_energy=v_energy, media_kind=media_kind,
        )

        if avatar_talking is not None:
            if bool(getattr(avatar_talking, "info", {}).get("avatar_3d")):
                busto_h1 = preparar_busto_com_rim_light(avatar_talking, 460, glow_rgb=cyan, usar_rim=True)
            else:
                _h1_cache = getattr(render_hybrid_16x9_frame, "_h1_busto_cache", None)
                if _h1_cache is None:
                    _h1_cache = {}
                    render_hybrid_16x9_frame._h1_busto_cache = _h1_cache
                _h1_k = (id(avatar_talking), cyan[:3])
                busto_h1 = _h1_cache.get(_h1_k)
                if busto_h1 is None:
                    busto_h1 = preparar_busto_com_rim_light(avatar_talking, 460, glow_rgb=cyan, usar_rim=True)
                    if len(_h1_cache) >= 96:
                        _h1_cache.clear()
                    _h1_cache[_h1_k] = busto_h1
            by_h1 = 396
            bx_h1 = max(14, 218 - busto_h1.width // 2)
            _AVATAR_STAR_ANCHOR["16x9"] = (bx_h1 + busto_h1.width // 2, by_h1 - 40, 16, 40)
            _desenhar_aura_estudio_avatar(canvas, bx_h1 + busto_h1.width // 2, by_h1 + 210, 225, cyan, v_energy)
            _desenhar_palco_holografico_3d(canvas, bx_h1 + busto_h1.width // 2, 792, 185, accent, cyan, audio_time_sec, v_energy)
            crop_h = min(busto_h1.height, 864 - by_h1)
            if crop_h > 32:
                _blend_rgba_crop_h(canvas, busto_h1, (bx_h1, by_h1), crop_h)
        else:
            _draw_faceless_16x9_stage_card(36, 146, 544, 776)
        canvas = _draw_lower_third_host(canvas, 36, 796, 508 if avatar_talking is None else 404, presenter_name, presenter_sub, v_energy, audio_time_sec, font_fn, accent, cyan)

    if word_timings:
        _m_sc = re.search(r"s(\d+)", str(scene_tag or ""))
        _sc_i = int(_m_sc.group(1)) if _m_sc else 0
        _m_tot = re.search(r"_t(\d+)", str(scene_tag or ""))
        _tot_sc = int(_m_tot.group(1)) if _m_tot else (max(6, int(round(1.0 / max(0.02, overall_progress - (_sc_i * 0.05))))) if overall_progress > 0 else 10)
        canvas = draw_floating_subtitle_cinema(
            canvas, word_timings, audio_time_sec, y_center=924, font_fn=font_fn, font_size=54,
            grad_start_y=760, accent_rgb=accent, cyan_rgb=cyan,
            caption_title=caption_title, caption_highlight=caption_highlight,
            scene_idx=_sc_i, total_scenes=_tot_sc, lang=lang,
        )

    # Micro-Quebra de Padrão Zeigarnik na metade do vídeo longo (46%-54%): ancora retenção no ponto de fadiga
    if 0.46 <= float(overall_progress) <= 0.54 and float(shot_progress) <= 0.35:
        _z_txt = _T("zeigarnik_metade", lang).strip()
        if _z_txt:
            dz = ImageDraw.Draw(canvas, "RGBA")
            fz = _get_font(font_fn, 16, True)
            z_bb = dz.textbbox((0, 0), _z_txt, font=fz)
            zw = (z_bb[2] - z_bb[0]) + 66
            zx2 = 1734 if mode == "h2_bento" else (1812 if mode == "h3_broadcast" else 1762)
            zx1 = max(1060, zx2 - zw)
            zy1 = 192 if mode == "h2_bento" else 166
            zy2 = zy1 + 40
            dz.rounded_rectangle((zx1, zy1, zx2, zy2), radius=12, fill=card_fill + (238,), outline=accent + (235,), width=2)
            # Anel pulsante 50% à esquerda do texto
            rx_z, ry_z = zx1 + 20, (zy1 + zy2) // 2
            r_z = 8 + int(2.0 * abs(math.sin(float(audio_time_sec) * 6.0)))
            dz.ellipse((rx_z - r_z, ry_z - r_z, rx_z + r_z, ry_z + r_z), outline=cyan + (220,), width=2)
            dz.arc((rx_z - 6, ry_z - 6, rx_z + 6, ry_z + 6), start=-90, end=90, fill=accent + (255,), width=3)
            _draw_centered_xy(dz, (zx1 + 32, zy1, zx2 - 8, zy2), _z_txt, fz, (248, 250, 252, 255))

    _out_np = getattr(canvas, "_np_buf", None)
    if _out_np is not None:
        return cv2.cvtColor(_out_np, cv2.COLOR_RGBA2BGR)
    if canvas.mode == "RGB":
        return cv2.cvtColor(np.asarray(canvas), cv2.COLOR_RGB2BGR)
    return cv2.cvtColor(np.asarray(canvas), cv2.COLOR_RGBA2BGR)


def _paleta_shorts_canal() -> tuple[str, tuple[int, int, int], tuple[int, int, int], tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]]:
    """Retorna `(cid, accent, primary, card_inner, card_border, card_fill)` conforme identidade visual do canal ativo."""
    cid = str(os.environ.get("VIDEO_MAKER_CHANNEL") or "jhonatan-satiro").strip().lower()
    if cid == "inside-hidden-tech" or ("inside" in cid and "tech" in cid):
        return cid, (255, 204, 0), (220, 46, 68), (46, 16, 26), (220, 46, 68), (22, 12, 18)
    if cid == "geheime-verborgene-geschichte" or "geheime" in cid:
        return cid, (226, 194, 117), (115, 150, 185), (22, 34, 52), (140, 175, 210), (14, 20, 32)
    if cid == "constelacao-sistemica-terapia" or "constelacao" in cid or "terapia" in cid:
        return cid, (245, 215, 142), (217, 164, 65), (42, 30, 20), (217, 164, 65), (26, 20, 14)
    if cid == "drama-shorts-play" or "drama" in cid:
        # Drama Shorts Play: Vinho Rubi, Vermelho Tensão e Ouro de Reviravolta
        return cid, (255, 195, 80), (230, 40, 75), (48, 16, 24), (230, 40, 75), (24, 10, 16)
    if cid == "dossies-gta-6" or "gta" in cid:
        return cid, (250, 204, 21), (255, 46, 147), (44, 16, 58), (255, 46, 147), (22, 12, 34)
    return cid, (245, 158, 11), (14, 165, 233), (20, 44, 96), (56, 189, 248), (12, 18, 34)


def render_hybrid_shorts_frame(
    mode: str,
    vp_bgr: np.ndarray,
    avatar_talking: Image.Image | None,
    chapter_label: str,
    handle_txt: str,
    headline: str,
    presenter_name: str,
    presenter_sub: str,
    keyword: str,
    hero_metric: str,
    metric_sub: str,
    bullets: list[tuple[str, str, bool]],
    progress: float,
    shot_progress: float,
    v_energy: float,
    t_sec: float,
    show_presenter: bool = True,
    presenter_slide_px: int = 0,
    font_fn=None,
    lang: str = "pt-BR",
    scene_tag: str = "default",
    spotlight_focus: bool = False,
    animate_motion: bool = False,
    focal_xy: tuple[float, float] | None = None,
    media_kind: str = "",
) -> Image.Image:
    """
    Compõe o fundo, evidência, cards e personagem (1080x1920) nos modos H1/H2/H3 para Shorts,
    respeitando as Safe Zones do YouTube Shorts (coluna direita x > 915 e rodapé y > 1680 livres).
    Retorna `PIL.Image` RGBA pronta para receber legendas, selos e CTAs de engajamento.
    """
    W, H = 1080, 1920
    l_code = (lang or "pt-BR").split("-")[0].lower()
    _cid_sh, accent, cyan, card_inner, card_border, card_fill = _paleta_shorts_canal()
    green = (34, 197, 94)
    _mv_sh = abs(sum(ord(ch) for ch in str(scene_tag or "0"))) % 4

    def _draw_faceless_editorial_card() -> None:
        """Card editorial limpo, acolhedor e com Grafo Vivo de Constelação Sistêmica na zona segura inferior (y=1168..1624) para canais sem avatar."""
        d_fl = ImageDraw.Draw(canvas, "RGBA")
        fx1, fy1, fx2, fy2 = 72, 1168, 910, 1624
        d_fl.rounded_rectangle((fx1, fy1, fx2, fy2), radius=28, fill=card_fill + (235,), outline=card_border + (185,), width=3)
        d_fl.rounded_rectangle((fx1 + 24, fy1 + 28, fx1 + 32, fy2 - 28), radius=4, fill=accent + (255,))
        # Grafo vivo de Constelação Sistêmica na metade direita do card faceless (x=664..888)
        g_cx, g_cy = fx2 - 122, (fy1 + fy2) // 2 - 14
        d_fl.rounded_rectangle((fx2 - 228, fy1 + 26, fx2 - 22, fy2 - 74), radius=20, fill=card_inner + (210,), outline=accent + (120,), width=1)
        _desenhar_grafo_constelacao_sistemica(d_fl, g_cx, g_cy, 82, 128, t_sec, v_energy, accent=accent, cyan=cyan)
        _lbl_fl = str(chapter_label or presenter_name or "").strip().upper()[:30]
        d_fl.text((fx1 + 52, fy1 + 32), _lbl_fl, font=_get_font(font_fn, 18, True), fill=cyan + (255,))
        if keyword or hero_metric:
            _kw_fl = _truncar_palavras(str(keyword or hero_metric).upper(), 22)
            d_fl.rounded_rectangle((fx1 + 52, fy1 + 66, fx2 - 246, fy1 + 102), radius=10, fill=card_inner + (235,), outline=accent + (185,), width=1)
            _f_kw_fl = _fit_text_font(d_fl, _kw_fl, (fx2 - fx1) - 320, font_fn, 15, min_sz=11, bold=True)
            _draw_centered_xy(d_fl, (fx1 + 52, fy1 + 66, fx2 - 246, fy1 + 102), _kw_fl, _f_kw_fl, accent + (255,))
        _txt_fl = " ".join(str(t_b).strip() for _, t_b, _ in (bullets or []) if str(t_b).strip()) or str(headline or "")
        _f_fl = _get_font(font_fn, 24, True)
        _max_fw = (fx2 - fx1) - 306
        _fl_lines: list[str] = []
        _cur_fl = ""
        for _w_fl in _txt_fl.split():
            _cand_fl = f"{_cur_fl} {_w_fl}".strip()
            if (d_fl.textbbox((0, 0), _cand_fl, font=_f_fl)[2] - d_fl.textbbox((0, 0), _cand_fl, font=_f_fl)[0]) <= _max_fw:
                _cur_fl = _cand_fl
            else:
                if _cur_fl:
                    _fl_lines.append(_cur_fl)
                _cur_fl = _w_fl
        if _cur_fl:
            _fl_lines.append(_cur_fl)
        _fl_lines = _fl_lines[:5]
        _y_fl = fy1 + 116 + max(0, (226 - len(_fl_lines) * 40) // 2)
        for _idx_fl, _ln_fl in enumerate(_fl_lines):
            d_fl.text((fx1 + 52, _y_fl + _idx_fl * 40), _ln_fl, font=_f_fl, fill=(246, 248, 252, 255))
        # Equalizador suave da voz no rodapé do card editorial
        for _bi_fl in range(10):
            _mod_fl = 0.35 + 0.65 * abs(math.sin(t_sec * 8.5 + _bi_fl * 0.7))
            _bh_fl = int(4 + 14 * max(0.18, v_energy) * _mod_fl)
            _bx_fl = fx1 + 52 + _bi_fl * 20
            d_fl.rounded_rectangle((_bx_fl, fy2 - 38 - _bh_fl, _bx_fl + 7, fy2 - 38 + _bh_fl), radius=3, fill=accent + (230,) if _bi_fl % 2 == 0 else cyan + (210,))
        _hnd_fl = str(handle_txt or presenter_name or "").strip()[:34]
        _f_hnd = _get_font(font_fn, 18, True)
        _hw_fl = d_fl.textbbox((0, 0), _hnd_fl, font=_f_hnd)[2] - d_fl.textbbox((0, 0), _hnd_fl, font=_f_hnd)[0]
        d_fl.text((max(fx1 + 270, fx2 - 36 - _hw_fl), fy2 - 50), _hnd_fl, font=_f_hnd, fill=(196, 210, 232, 235))

    _sh_st_key = (W, H, _cid_sh, mode, scene_tag, chapter_label, handle_txt, accent, cyan)
    _sh_st_cache = getattr(render_hybrid_shorts_frame, "_static_base_cache", None)
    if _sh_st_cache is None:
        _sh_st_cache = {}
        render_hybrid_shorts_frame._static_base_cache = _sh_st_cache
    if _sh_st_key in _sh_st_cache:
        canvas = _novo_canvas_zero_copy(_sh_st_cache[_sh_st_key], reutilizar_tls=False)
        d = ImageDraw.Draw(canvas, "RGBA")
    else:
        vp_pil_bg = Image.fromarray(cv2.cvtColor(vp_bgr, cv2.COLOR_BGR2RGB))
        canvas_init = build_unified_backdrop(W, H, vp_pil_bg, progress, accent, cyan, bg_key=f"sh_{_cid_sh}_{scene_tag}")
        d = ImageDraw.Draw(canvas_init, "RGBA")
        draw_topbar_unified(d, W, chapter_label, handle_txt, font_fn=font_fn, cyan_rgb=cyan, accent_rgb=accent, compact=True)
        if mode == "h2_bento":
            _desenhar_sombra_card_3d(canvas_init, (42, 260, 1038, 846), offset=(12, 14))
        elif mode == "h3_broadcast":
            _desenhar_sombra_card_3d(canvas_init, (52, 250, 1028, 800), offset=(12, 14))
        else:
            _desenhar_sombra_card_3d(canvas_init, (44, 96, 1036, 904), offset=(12, 14))
        base_sh_rgba = np.ascontiguousarray(np.asarray(canvas_init.convert("RGBA"), dtype=np.uint8))
        if len(_sh_st_cache) >= 8:
            _sh_st_cache.clear()
        _sh_st_cache[_sh_st_key] = base_sh_rgba
        canvas = _novo_canvas_zero_copy(base_sh_rgba, reutilizar_tls=False)
        d = ImageDraw.Draw(canvas, "RGBA")
    _desenhar_particulas_3d(canvas, accent, cyan, t_sec, v_energy)
    d = ImageDraw.Draw(canvas, "RGBA")

    if mode == "h2_bento":
        # Bento Evidência no terço superior
        d.rounded_rectangle((42, 260, 1038, 846), radius=28, fill=card_fill + (240,), outline=accent + (180,), width=2)
        _compose_viewport_card(
            canvas, None, (62, 286, 1018, 824), cyan, progress=shot_progress,
            fit_exact=bool(spotlight_focus), vp_bgr=vp_bgr,
            animate_motion=bool(animate_motion), motion_variant=_mv_sh, focal_xy=focal_xy, v_energy=v_energy,
            media_kind=media_kind,
        )
        d = ImageDraw.Draw(canvas, "RGBA")
        _tag_h2 = _T("hud_fonte_vivo", l_code) if media_kind == "clipe" else _T("hud_fonte_oficial", l_code)
        _dot_h2 = (239, 68, 68, 255) if media_kind == "clipe" else (green + (255,))
        d.rounded_rectangle((82, 306, 428, 348), radius=11, fill=card_fill + (235,), outline=cyan + (210,), width=2)
        d.ellipse((98, 321, 110, 333), fill=_dot_h2)
        d.text((122, 317), _tag_h2[:24], font=_get_font(font_fn, 15, True), fill=(248, 250, 252, 255))

        # Bento Inferior: Esquerda (Apresentador Oficial) + Direita (Dossiê / Pontos-Chave com Tipografia Executiva)
        _dy_b2 = 44
        if show_presenter:
            dy_p = _dy_b2
            card_av = (42, 1126 + dy_p, 478, 1672 + dy_p)
            _AVATAR_STAR_ANCHOR["9x16"] = (260, 1084 + dy_p, 20, 52)
            d.rounded_rectangle(card_av, radius=24, fill=card_fill + (245,), outline=cyan + (140,), width=2)
            inner_av = (58, 1142 + dy_p, 462, 1496 + dy_p)
            d.rounded_rectangle(inner_av, radius=18, fill=card_inner + (255,))
            if avatar_talking is not None:
                encaixar_personagem_no_card(
                    canvas, avatar_talking, inner_av, radius=18, glow_rgb=accent,
                    top_headroom_px=10, bottom_fade_px=18, allow_top_popout_px=6,
                )
                d = ImageDraw.Draw(canvas, "RGBA")
            d.rounded_rectangle(card_av, radius=24, outline=card_border + (180,), width=2)
            _draw_centered_xy(d, (58, 1512 + dy_p, 462, 1548 + dy_p), presenter_name.upper()[:22], _get_font(font_fn, 20, True, black=True), (255, 255, 255, 255))
            _draw_centered_xy(d, (58, 1550 + dy_p, 462, 1578 + dy_p), _truncar_palavras(presenter_sub, 24), _get_font(font_fn, 13, True), cyan + (255,))
            # Equalizador de áudio estilizado e sutil
            for bi in range(9):
                mod = 0.35 + 0.65 * abs(math.sin(t_sec * 10.0 + bi * 0.7))
                bh = int(4 + 14 * max(0.2, v_energy) * mod)
                bx = 172 + bi * 18
                d.rounded_rectangle((bx, 1618 + dy_p - bh, bx + 6, 1618 + dy_p + bh), radius=3, fill=accent + (255,) if bi in (2, 5) else cyan + (230,))

        # Card Pontos-Chave / Dossiê (x=500..914)
        if not show_presenter:
            d.rounded_rectangle((72, 1126 + _dy_b2, 294, 1672 + _dy_b2), radius=24, fill=card_fill + (245,), outline=card_border + (185,), width=2)
            _desenhar_grafo_constelacao_sistemica(d, 183, 1399 + _dy_b2, 86, 224, t_sec, v_energy, accent=accent, cyan=cyan)
        
        bx_k1 = 498 if show_presenter else 312
        bx_k2 = 918 if show_presenter else 918
        # Container principal com gradiente de borda suave
        d.rounded_rectangle((bx_k1, 1126 + _dy_b2, bx_k2, 1672 + _dy_b2), radius=24, fill=card_fill + (248,), outline=cyan + (150,), width=2)
        
        # Header do Card: Tag "PONTOS-CHAVE" com badge estilo terminal
        _tag_pt = _T("hud_pontos_chave", l_code)[:18].upper()
        _f_tag = _get_font(font_fn, 13, True)
        _w_tag = d.textbbox((0, 0), _tag_pt, font=_f_tag)[2] - d.textbbox((0, 0), _tag_pt, font=_f_tag)[0]
        d.rounded_rectangle((bx_k1 + 24, 1146 + _dy_b2, bx_k1 + 38 + _w_tag, 1176 + _dy_b2), radius=6, fill=cyan + (35,), outline=cyan + (110,), width=1)
        d.text((bx_k1 + 31, 1152 + _dy_b2), _tag_pt, font=_f_tag, fill=cyan + (255,))
        
        # Valor de Destaque / Cifra Heroica com glow elegante
        _fb_hm = {"pt": "FOCO", "en": "FOCUS", "de": "FOKUS", "es": "ENFOQUE", "fr": "FOCUS"}.get(l_code, "FOCUS")
        _hm_h2 = str(hero_metric or _fb_hm).strip().upper()
        _f_hm2 = _fit_text_font(d, _hm_h2, max(200, bx_k2 - bx_k1 - 48), font_fn, 44, min_sz=22, bold=True, black=True)
        d.text((bx_k1 + 24, 1188 + _dy_b2), _hm_h2, font=_f_hm2, fill=(255, 204, 0, 255))
        
        # Subtítulo da Métrica
        _ms_h2 = str(metric_sub or "FATO CONFIRMADO").strip().upper()
        _f_ms2 = _fit_text_font(d, _ms_h2, max(200, bx_k2 - bx_k1 - 48), font_fn, 13, min_sz=11, bold=True)
        d.text((bx_k1 + 24, 1248 + _dy_b2), _ms_h2, font=_f_ms2, fill=(160, 185, 220, 240))
        
        # Divisor sutil de dados
        d.line([(bx_k1 + 24, 1276 + _dy_b2), (bx_k2 - 24, 1276 + _dy_b2)], fill=card_border + (90,), width=1)
        
        # Caixa de texto interna (estilo dossiê confidencial moderno com barra de destaque)
        inner_box = (bx_k1 + 18, 1292 + _dy_b2, bx_k2 - 18, 1648 + _dy_b2)
        d.rounded_rectangle(inner_box, radius=16, fill=card_inner + (240,), outline=card_border + (120,), width=1)
        d.rounded_rectangle((bx_k1 + 28, 1312 + _dy_b2, bx_k1 + 33, 1628 + _dy_b2), radius=3, fill=(255, 180, 0, 255))
        
        # Formatação gramatical e quebra de linhas inteligente com espaçamento respirável
        _full_sh_txt = " ".join(str(t_b).strip() for _, t_b, _ in (bullets or []) if str(t_b).strip()) or headline
        # Corrige siglas como CIA para maiúsculas e capitaliza início de frase
        _full_sh_txt = re.sub(r"\bcia\b", "CIA", _full_sh_txt, flags=re.I)
        _full_sh_txt = re.sub(r"\br\$\s*", "R$ ", _full_sh_txt, flags=re.I)
        if _full_sh_txt:
            _full_sh_txt = _full_sh_txt[0].upper() + _full_sh_txt[1:]
            
        _f_sh_ctx = _get_font(font_fn, 23, True)
        _max_sh_w = max(180, (bx_k2 - bx_k1) - 76)
        _sh_lines: list[str] = []
        _cur_sh = ""
        for _w_sh in _full_sh_txt.split():
            _cand_sh = f"{_cur_sh} {_w_sh}".strip()
            if (d.textbbox((0, 0), _cand_sh, font=_f_sh_ctx)[2] - d.textbbox((0, 0), _cand_sh, font=_f_sh_ctx)[0]) <= _max_sh_w:
                _cur_sh = _cand_sh
            else:
                if _cur_sh:
                    _sh_lines.append(_cur_sh)
                _cur_sh = _w_sh
        if _cur_sh:
            _sh_lines.append(_cur_sh)
        _sh_lines = _sh_lines[:6]
        
        # Centralização vertical dinâmica dentro da caixa de texto
        _line_h = 42
        _sy_start = 1308 + _dy_b2 + max(0, (320 - len(_sh_lines) * _line_h) // 2)
        for _li_s, _ln_s in enumerate(_sh_lines):
            # Se a linha for o CTA de comentário, destaca em amarelo ouro
            _cor_ln = (255, 215, 0, 255) if re.search(r"\b(comenta|acertei|confessa|duvido)\b", _ln_s, re.I) else (245, 250, 255, 255)
            d.text((bx_k1 + 46, _sy_start + _li_s * _line_h), _ln_s, font=_f_sh_ctx, fill=_cor_ln)

    elif mode == "h3_broadcast":
        _compose_viewport_card(
            canvas, None, (52, 250, 1028, 800), accent, progress=shot_progress,
            layered_back=True, fit_exact=bool(spotlight_focus), vp_bgr=vp_bgr,
            animate_motion=bool(animate_motion), motion_variant=_mv_sh, focal_xy=focal_xy, v_energy=v_energy,
            media_kind=media_kind,
        )
        d = ImageDraw.Draw(canvas, "RGBA")
        live_tag = f"{_T('hud_fonte_vivo', l_code)}  •  {keyword.upper()[:16] if keyword else _T('hud_doc_visual', l_code)}"
        d.rounded_rectangle((78, 274, 490, 318), radius=11, fill=card_fill + (238,), outline=cyan + (220,), width=2)
        d.ellipse((96, 290, 108, 302), fill=(239, 68, 68, 255))
        d.text((120, 286), live_tag[:30], font=_get_font(font_fn, 16, True), fill=(248, 250, 252, 255))
        if show_presenter and avatar_talking is not None:
            dy_p = 44
            b_big = preparar_busto_com_rim_light(avatar_talking, 620, glow_rgb=accent, usar_rim=True)
            by_s = 1130 + dy_p
            bx_s = max(40, (1080 - b_big.width) // 2)
            _AVATAR_STAR_ANCHOR["9x16"] = (bx_s + b_big.width // 2, by_s - 42, 20, 52)
            _desenhar_aura_estudio_avatar(canvas, bx_s + b_big.width // 2, by_s + 260, 285, accent, v_energy)
            _desenhar_palco_holografico_3d(canvas, bx_s + b_big.width // 2, 1608 + dy_p, 220, accent, cyan, t_sec, v_energy)
            crop_h = min(b_big.height, (1685 + dy_p) - by_s)
            if crop_h > 32:
                _blend_rgba_crop_h(canvas, b_big, (bx_s, by_s), crop_h)
            _lt_w = 620
            canvas = _draw_lower_third_host(canvas, (1080 - _lt_w) // 2, 1612 + dy_p, _lt_w, presenter_name, presenter_sub, v_energy, t_sec, font_fn, accent, cyan)
        elif not show_presenter:
            _draw_faceless_editorial_card()

    else:
        # H1 Spotlight Shorts: Deck grande e imersivo (992x808 em y=96..904) + apresentador limpo sem card repetitivo ao lado
        _compose_viewport_card(
            canvas, None, (44, 96, 1036, 904), cyan, progress=shot_progress,
            layered_back=False, spotlight_box=None, tilt_perspective=False,
            fit_exact=bool(spotlight_focus), vp_bgr=vp_bgr,
            animate_motion=bool(animate_motion), motion_variant=_mv_sh, focal_xy=focal_xy, v_energy=v_energy,
            media_kind=media_kind,
        )

        if show_presenter:
            dy_p = 0
            if avatar_talking is not None:
                b_h1 = preparar_busto_com_rim_light(avatar_talking, 560, glow_rgb=cyan, usar_rim=True)
                by_s = 1165 + dy_p
                bx_s = max(24, 260 - b_h1.width // 2)
                _AVATAR_STAR_ANCHOR["9x16"] = (bx_s + b_h1.width // 2, by_s - 42, 20, 52)
                _desenhar_aura_estudio_avatar(canvas, bx_s + b_h1.width // 2, by_s + 220, 235, cyan, v_energy)
                _desenhar_palco_holografico_3d(canvas, bx_s + b_h1.width // 2, 1620 + dy_p, 195, accent, cyan, t_sec, v_energy)
                crop_h = min(b_h1.height, 1694 - by_s)
                if crop_h > 32:
                    _blend_rgba_crop_h(canvas, b_h1, (bx_s, by_s), crop_h)
            canvas = _draw_lower_third_host(canvas, 42, 1626 + dy_p, 520, presenter_name, _T("hud_apresentador_vivo", l_code), v_energy, t_sec, font_fn, accent, cyan)
        else:
            _draw_faceless_editorial_card()

    return canvas
