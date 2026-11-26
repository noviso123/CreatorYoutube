#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Motion Graphics Editorial de Alta Retenção (16:9 e 9:16).
Templates inspirados em edição viral moderna:
1. fan_stack       — Leque 3D de 3 cards inclinados + pills de métricas + marca-texto neon
2. tilted_metrics  — Quadro inclinado sobre fundo radial + pills escalonadas (views, múltiplo, %)
3. profile_float   — Card escuro flutuante de perfil/autoridade inclinado sobre cena cheia
4. status_tabs     — Barra de status/etapas animada em pílulas + resumo numérico
5. ranking_card    — Tabela/lista ranking com revelação em cascata + pill TOTAL verde neon
6. bw_quote        — Corte dramático Preto & Branco de alto contraste com citação progressiva
"""

from __future__ import annotations

import math
import re

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter


_SUNBURST_CACHE: dict[tuple[int, int, int], Image.Image] = {}


def _ease_out_back(t: float) -> float:
    t = max(0.0, min(1.0, float(t)))
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * ((t - 1.0) ** 3) + c1 * ((t - 1.0) ** 2)


def _ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, float(t)))
    return 1.0 - ((1.0 - t) ** 3)


def _extrair_palavra_destaque(texto: str) -> str:
    palavras = [re.sub(r"[^\wÀ-ÿ%+-]", "", w) for w in (texto or "").split()]
    candidatas = [w for w in palavras if len(w) >= 4]
    if not candidatas:
        return palavras[-1] if palavras else ""
    for w in candidatas:
        if any(ch.isdigit() for ch in w):
            return w
    return max(candidatas, key=len)


def render_editorial_canvas(w: int, h: int, p: float = 0.0) -> Image.Image:
    """Fundo Bento Studio escuro unificado (#0C1222) com raios radiais sutis animados em cache de 12 passos."""
    step = int((p * 12.0)) % 12
    key = (w, h, step)
    if key in _SUNBURST_CACHE:
        return _SUNBURST_CACHE[key].copy()

    base = Image.new("RGB", (w, h), (12, 18, 34))
    draw = ImageDraw.Draw(base, "RGBA")
    cx, cy = w // 2, int(h * 0.60)
    r_max = int(math.hypot(w, h) * 0.85)
    n_rays = 24
    rot = (step / 12.0) * (2.0 * math.pi / n_rays)
    for i in range(n_rays):
        if i % 2 != 0:
            continue
        a0 = rot + i * (2.0 * math.pi / n_rays)
        a1 = a0 + (2.0 * math.pi / n_rays) * 0.46
        pts = [
            (cx + int(math.cos(a0) * 60), cy + int(math.sin(a0) * 60)),
            (cx + int(math.cos(a0) * r_max), cy + int(math.sin(a0) * r_max)),
            (cx + int(math.cos(a1) * r_max), cy + int(math.sin(a1) * r_max)),
            (cx + int(math.cos(a1) * 60), cy + int(math.sin(a1) * 60)),
        ]
        draw.polygon(pts, fill=(22, 38, 68, 95))
    if len(_SUNBURST_CACHE) > 48:
        _SUNBURST_CACHE.clear()
    _SUNBURST_CACHE[key] = base
    return base.copy()


_ME_MASK_CACHE: dict[tuple[int, int, int], Image.Image] = {}
_ME_SHADOW_CACHE: dict[tuple[int, int, int], Image.Image] = {}
_ME_CARD_SH_CACHE: dict[tuple, Image.Image] = {}


def _round_and_shadow(
    card_rgb: Image.Image,
    radius: int = 24,
    border_col: tuple[int, int, int] | None = (255, 255, 255),
    border_w: int = 4,
    angle_deg: float = 0.0,
) -> Image.Image:
    cw, ch = card_rgb.size
    mk_k = (cw, ch, int(radius))
    mask = _ME_MASK_CACHE.get(mk_k)
    if mask is None:
        mask = Image.new("L", (cw, ch), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, cw - 1, ch - 1), radius=radius, fill=255)
        if len(_ME_MASK_CACHE) >= 32:
            _ME_MASK_CACHE.clear()
        _ME_MASK_CACHE[mk_k] = mask

    rgba = card_rgb.convert("RGBA")
    rgba.putalpha(mask)
    if border_col and border_w > 0:
        ImageDraw.Draw(rgba).rounded_rectangle(
            (0, 0, cw - 1, ch - 1), radius=radius, outline=border_col + (255,), width=border_w
        )
    pad = 36
    sh = _ME_SHADOW_CACHE.get(mk_k)
    if sh is None:
        sh = Image.new("RGBA", (cw + pad * 2, ch + pad * 2), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle(
            (pad + 4, pad + 12, pad + cw + 4, pad + ch + 12), radius=radius, fill=(10, 18, 28, 75)
        )
        sh = sh.filter(ImageFilter.GaussianBlur(14))
        if len(_ME_SHADOW_CACHE) >= 24:
            _ME_SHADOW_CACHE.clear()
        _ME_SHADOW_CACHE[mk_k] = sh
    canvas = sh.copy()
    canvas.paste(rgba, (pad, pad), rgba)
    return canvas


def draw_highlighter_headline(
    img: Image.Image,
    title: str,
    highlight_word: str,
    p: float,
    font_fn,
    y: int,
    max_w: int | None = None,
) -> None:
    """Desenha título editorial com palavra-chave grifada por marca-texto verde neon animado."""
    w, _ = img.size
    max_w = max_w or int(w * 0.86)
    palavras = (title or "").strip().split()
    if not palavras:
        return
    vis_n = max(1, int(math.ceil(len(palavras) * min(1.0, p / 0.28))))
    vis_palavras = palavras[:vis_n]
    f_size = max(32, min(58, int(w * 0.044)))
    font = font_fn(f_size, bold=True)
    draw = ImageDraw.Draw(img, "RGBA")

    # Quebra em até 2 linhas
    linhas: list[list[str]] = [[]]
    for pw in vis_palavras:
        cand = " ".join(linhas[-1] + [pw])
        if draw.textlength(cand, font=font) > max_w and linhas[-1]:
            linhas.append([pw])
        else:
            linhas[-1].append(pw)
    linhas = linhas[:2]

    hl_low = re.sub(r"[^\wÀ-ÿ]", "", (highlight_word or "").lower())
    hl_prog = _ease_out_cubic(max(0.0, (p - 0.14) / 0.25))
    line_h = int(f_size * 1.28)
    for li, l_words in enumerate(linhas):
        full_l = " ".join(l_words)
        tw = draw.textlength(full_l, font=font)
        x_cur = (w - tw) / 2.0
        y_cur = y + li * line_h
        for wi, pw in enumerate(l_words):
            pw_clean = re.sub(r"[^\wÀ-ÿ]", "", pw.lower())
            pw_w = draw.textlength(pw, font=font)
            eh_hl = bool(hl_low and (pw_clean == hl_low or (len(hl_low) >= 4 and hl_low in pw_clean)) and hl_prog > 0.02)
            if eh_hl:
                fill_w = int((pw_w + 16) * hl_prog)
                draw.rounded_rectangle(
                    (int(x_cur) - 8, int(y_cur) + int(f_size * 0.14), int(x_cur) - 8 + fill_w, int(y_cur) + f_size + 10),
                    radius=10,
                    fill=(255, 196, 0, 248),
                )
                draw.text((int(x_cur), int(y_cur)), pw, font=font, fill=(10, 16, 30, 255))
            else:
                draw.text((int(x_cur) + 2, int(y_cur) + 2), pw, font=font, fill=(0, 0, 0, 210))
                draw.text((int(x_cur), int(y_cur)), pw, font=font, fill=(248, 250, 252, 255))
            x_cur += pw_w + draw.textlength(" ", font=font)


def _draw_pill(
    img: Image.Image,
    text: str,
    cx: int,
    cy: int,
    font_fn,
    is_green: bool = False,
    scale: float = 1.0,
    f_size: int = 26,
) -> None:
    if scale <= 0.05 or not text:
        return
    font = font_fn(max(16, int(f_size * scale)), bold=True)
    draw = ImageDraw.Draw(img, "RGBA")
    tw = draw.textlength(text, font=font)
    pw = int(tw + 40 * scale)
    ph = int((f_size + 22) * scale)
    x0, y0 = cx - pw // 2, cy - ph // 2
    bg = (255, 196, 0, 255) if is_green else (14, 23, 44, 248)
    fg = (10, 16, 30, 255) if is_green else (248, 250, 252, 255)
    borda = (255, 215, 64, 255) if is_green else (56, 189, 248, 225)
    draw.rounded_rectangle((x0 + 3, y0 + 6, x0 + pw + 3, y0 + ph + 6), radius=ph // 2, fill=(0, 0, 0, 90))
    draw.rounded_rectangle((x0, y0, x0 + pw, y0 + ph), radius=ph // 2, fill=bg, outline=borda, width=2)
    draw.text((x0 + (pw - tw) // 2, y0 + int(9 * scale)), text, font=font, fill=fg)


def render_fan_stack_cards(
    cards: list[Image.Image],
    title: str,
    highlight_word: str,
    p: float,
    w: int,
    h: int,
    font_fn,
    winner_idx: int = 1,
    pills: list[str] | None = None,
) -> np.ndarray:
    """Leque 3D de 3 cards inclinados + pills de métricas + título grifado."""
    canvas = render_editorial_canvas(w, h, p).convert("RGBA")
    vert = h > w
    y_title = int(h * 0.14) if vert else int(h * 0.06)
    draw_highlighter_headline(canvas, title, highlight_word or _extrair_palavra_destaque(title), p, font_fn, y=y_title)

    c_list = (cards or [])[:3]
    while len(c_list) < 3 and c_list:
        c_list.append(c_list[-1])
    if not c_list:
        return cv2.cvtColor(np.asarray(canvas), cv2.COLOR_RGBA2BGR)

    cw = int(w * (0.24 if not vert else 0.30))
    ch = int(cw * (1.02 if vert else 1.15))
    cx_mid = w // 2
    cy_mid = int(h * (0.50 if not vert else 0.315))
    spread = int(cw * (0.72 if not vert else 0.78))

    configs = [
        (0, cx_mid - spread, cy_mid + 14, 8.0, 0.08),
        (2, cx_mid + spread, cy_mid + 14, -8.0, 0.14),
        (1, cx_mid, cy_mid - 10, 0.0, 0.02),
    ]
    for idx_c, px, py, ang, t0 in configs:
        anim = _ease_out_back(max(0.0, (p - t0) / 0.28))
        if anim <= 0.05:
            continue
        src_card = c_list[idx_c % len(c_list)]
        b_col_c = (255, 196, 0) if idx_c == winner_idx else (56, 189, 248)
        b_w_c = 5 if idx_c == winner_idx else 3
        ck_c = ("fan", id(src_card), cw, ch, b_col_c, b_w_c)
        card_sh = _ME_CARD_SH_CACHE.get(ck_c)
        if card_sh is None:
            im_r = src_card if src_card.mode == "RGB" else src_card.convert("RGB")
            im_fit = im_r.resize((cw, ch), Image.Resampling.LANCZOS)
            card_sh = _round_and_shadow(
                im_fit,
                radius=22,
                border_col=b_col_c,
                border_w=b_w_c,
                angle_deg=ang,
            )
            if len(_ME_CARD_SH_CACHE) >= 24:
                _ME_CARD_SH_CACHE.clear()
            _ME_CARD_SH_CACHE[ck_c] = card_sh
        cur_y = int(py + (1.0 - anim) * 55)
        canvas.alpha_composite(card_sh, (px - card_sh.width // 2, cur_y - card_sh.height // 2))

    if pills:
        y_pills = min(int(h * 0.43), cy_mid + ch // 2 + 34) if vert else (cy_mid + ch // 2 + 44)
        for idx_p, (px_p, is_win, delay) in enumerate(
            [(cx_mid - spread, winner_idx == 0, 0.30), (cx_mid, winner_idx == 1, 0.38), (cx_mid + spread, winner_idx == 2, 0.46)]
        ):
            if idx_p < len(pills) and pills[idx_p]:
                sc = _ease_out_back(max(0.0, (p - delay) / 0.20))
                _draw_pill(canvas, pills[idx_p], px_p, y_pills + (6 if idx_p != 1 else 0), font_fn, is_green=is_win, scale=sc, f_size=22)

    return cv2.cvtColor(np.asarray(canvas), cv2.COLOR_RGBA2BGR)


def render_tilted_frame_metrics(
    media_img: Image.Image,
    title: str,
    highlight_word: str,
    pills: list[tuple[str, bool]],
    p: float,
    w: int,
    h: int,
    font_fn,
) -> np.ndarray:
    """Quadro inclinado central sobre fundo radial + pills de métricas escalonadas."""
    canvas = render_editorial_canvas(w, h, p).convert("RGBA")
    vert = h > w
    y_title = int(h * 0.14) if vert else int(h * 0.06)
    draw_highlighter_headline(canvas, title, highlight_word or _extrair_palavra_destaque(title), p, font_fn, y=y_title)

    fw = int(w * (0.48 if not vert else 0.62))
    fh = int(h * (0.50 if not vert else 0.185))
    zoom = 1.0 + 0.08 * _ease_out_cubic(p)
    iw, ih = media_img.size
    crop_w, crop_h = max(16, int(iw / zoom)), max(16, int(ih / zoom))
    ck_t = ("tilt", id(media_img), fw, fh)
    card_sh = _ME_CARD_SH_CACHE.get(ck_t)
    if card_sh is None:
        x0 = (iw - crop_w) // 2
        y0 = (ih - crop_h) // 2
        im_src = media_img if media_img.mode == "RGB" else media_img.convert("RGB")
        im_fit = im_src.crop((x0, y0, x0 + crop_w, y0 + crop_h)).resize((fw, fh), Image.Resampling.LANCZOS)
        card_sh = _round_and_shadow(im_fit, radius=24, border_col=(56, 189, 248), border_w=4, angle_deg=0.0)
        if len(_ME_CARD_SH_CACHE) >= 24:
            _ME_CARD_SH_CACHE.clear()
        _ME_CARD_SH_CACHE[ck_t] = card_sh
    sc_in = _ease_out_back(min(1.0, p / 0.24))
    cy_card = int(h * (0.48 if not vert else 0.305) + (1.0 - sc_in) * 50)
    canvas.alpha_composite(card_sh, (w // 2 - card_sh.width // 2, cy_card - card_sh.height // 2))

    y_p0 = min(int(h * 0.41), cy_card + fh // 2 + 34) if vert else (cy_card + fh // 2 + 48)
    max_pills = 2 if vert else 3
    for idx_p, (p_txt, is_green) in enumerate((pills or [])[:max_pills]):
        sc = _ease_out_back(max(0.0, (p - (0.28 + idx_p * 0.12)) / 0.18))
        _draw_pill(canvas, p_txt, w // 2 + (idx_p * 18 if idx_p % 2 else -12), y_p0 + idx_p * 48, font_fn, is_green=is_green, scale=sc, f_size=24 if vert else 26)

    return cv2.cvtColor(np.asarray(canvas), cv2.COLOR_RGBA2BGR)


def overlay_floating_profile_card(
    bgr_frame: np.ndarray,
    handle: str,
    subtitle: str,
    stats: list[tuple[str, str]],
    bullets: list[str],
    p: float,
    font_fn,
) -> np.ndarray:
    """Card Bento escuro de perfil/autoridade sobreposto no topo da cena."""
    h, w = bgr_frame.shape[:2]
    sc = _ease_out_back(min(1.0, p / 0.25))
    if sc <= 0.05:
        return bgr_frame

    cw = int(w * (0.48 if w > h else 0.84))
    ch = int(200 + 36 * min(2, len(bullets)))
    card = Image.new("RGBA", (cw, ch), (14, 23, 44, 248))
    d = ImageDraw.Draw(card, "RGBA")
    d.rounded_rectangle((0, 0, cw - 1, ch - 1), radius=22, outline=(56, 189, 248, 235), width=3)
    d.rounded_rectangle((18, 22, 26, 78), radius=4, fill=(255, 196, 0, 255))

    f_hdr = font_fn(28, bold=True)
    f_sub = font_fn(20, bold=True)
    f_stat = font_fn(22, bold=True)
    d.text((40, 20), handle, font=f_hdr, fill=(248, 250, 252, 255))
    hx = 48 + int(d.textlength(handle, font=f_hdr))
    d.ellipse((hx, 24, hx + 26, 50), fill=(56, 189, 248, 255))
    d.ellipse((hx + 8, 32, hx + 18, 42), fill=(10, 16, 30, 255))
    if subtitle:
        d.text((40, 58), subtitle[:48], font=f_sub, fill=(255, 196, 0, 255))

    x_st = 40
    for val, lbl in (stats or [])[:3]:
        txt_s = f"{val} {lbl}".strip()
        d.text((x_st, 100), txt_s, font=f_stat, fill=(56, 189, 248, 255))
        x_st += int(d.textlength(txt_s, font=f_stat)) + 26

    for bi, b_txt in enumerate((bullets or [])[:2]):
        yy_b = 142 + bi * 34
        d.ellipse((40, yy_b + 8, 50, yy_b + 18), fill=(255, 196, 0, 255))
        d.text((62, yy_b), b_txt[:54], font=f_sub, fill=(238, 244, 252, 255))

    rot = card
    base_rgba = Image.fromarray(cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)).convert("RGBA")
    px = (w - rot.width) // 2
    py = int(h * (0.145 if h > w else 0.06) - (1.0 - sc) * 45)
    base_rgba.alpha_composite(rot, (max(0, px), max(0, py)))
    return cv2.cvtColor(np.asarray(base_rgba), cv2.COLOR_RGBA2BGR)


def render_status_tabs_bar(
    title: str,
    highlight_word: str,
    tabs: list[str],
    active_idx: int,
    summary_label: str,
    summary_text: str,
    p: float,
    w: int,
    h: int,
    font_fn,
) -> np.ndarray:
    """Barras flutuantes de abas em pílula Bento Studio + barra resumo de resultados."""
    canvas = render_editorial_canvas(w, h, p).convert("RGBA")
    y_title = int(h * 0.14) if h > w else int(h * 0.10)
    draw_highlighter_headline(canvas, title, highlight_word or _extrair_palavra_destaque(title), p, font_fn, y=y_title)

    bw = int(w * (0.64 if w > h else 0.88))
    bh1 = 82
    bar1 = Image.new("RGBA", (bw, bh1), (14, 23, 44, 248))
    d1 = ImageDraw.Draw(bar1, "RGBA")
    d1.rounded_rectangle((0, 0, bw - 1, bh1 - 1), radius=41, outline=(56, 189, 248, 225), width=3)

    f_tab = font_fn(20, bold=True)
    tabs_vis = (tabs or [])[:4]
    if tabs_vis:
        slot_w = (bw - 28) // len(tabs_vis)
        anim_idx = min(len(tabs_vis) - 1, max(0, active_idx if p > 0.35 else max(0, active_idx - 1)))
        for ti, t_txt in enumerate(tabs_vis):
            tx0 = 14 + ti * slot_w
            is_act = (ti == anim_idx)
            if is_act:
                d1.rounded_rectangle((tx0 + 4, 12, tx0 + slot_w - 4, bh1 - 12), radius=29, fill=(255, 196, 0, 255))
                fg_t = (10, 16, 30, 255)
            else:
                d1.rounded_rectangle((tx0 + 4, 12, tx0 + slot_w - 4, bh1 - 12), radius=29, fill=(20, 34, 64, 230), outline=(56, 189, 248, 120), width=1)
                fg_t = (210, 224, 242, 255)
            t_clean = t_txt[:16].rsplit(" ", 1)[0] if len(t_txt) > 16 and " " in t_txt[:16] else t_txt[:16]
            tw = d1.textlength(t_clean, font=f_tab)
            d1.text((tx0 + (slot_w - tw) // 2, 28), t_clean, font=f_tab, fill=fg_t)

    bh2 = 76
    bar2 = Image.new("RGBA", (bw, bh2), (14, 23, 44, 248))
    d2 = ImageDraw.Draw(bar2, "RGBA")
    d2.rounded_rectangle((0, 0, bw - 1, bh2 - 1), radius=38, outline=(56, 189, 248, 210), width=2)
    f_sum_l = font_fn(21, bold=True)
    f_sum_r = font_fn(19, bold=True)
    lbl_s = summary_label[:24]
    d2.text((28, 24), lbl_s, font=f_sum_l, fill=(255, 196, 0, 255))
    lx = 46 + int(d2.textlength(lbl_s, font=f_sum_l))
    max_sum_w = max(120, bw - lx - 28)
    sum_words = (summary_text or "").split()
    sum_fit = ""
    for sw in sum_words:
        cand_s = f"{sum_fit} {sw}".strip()
        if d2.textlength(cand_s, font=f_sum_r) <= max_sum_w:
            sum_fit = cand_s
        else:
            break
    d2.text((lx, 26), sum_fit, font=f_sum_r, fill=(240, 246, 255, 255))

    sc1 = _ease_out_back(max(0.0, (p - 0.08) / 0.25))
    sc2 = _ease_out_back(max(0.0, (p - 0.22) / 0.25))
    r1 = bar1
    r2 = bar2
    vert = h > w
    y_b1 = int(h * (0.27 if vert else 0.44) + (1.0 - sc1) * 35)
    y_b2 = int(h * (0.34 if vert else 0.56) + (1.0 - sc2) * 35)
    if sc1 > 0.05:
        canvas.alpha_composite(r1, ((w - r1.width) // 2, y_b1))
    if sc2 > 0.05:
        canvas.alpha_composite(r2, ((w - r2.width) // 2, y_b2))
    return cv2.cvtColor(np.asarray(canvas), cv2.COLOR_RGBA2BGR)


def render_animated_ranking_card(
    title: str,
    highlight_word: str,
    header: str,
    rows: list[tuple[str, str]],
    total_label: str,
    total_val: str,
    p: float,
    w: int,
    h: int,
    font_fn,
) -> np.ndarray:
    """Card Bento Studio escuro com ranking/lista numerada em cascata + pill TOTAL em Ouro."""
    canvas = render_editorial_canvas(w, h, p).convert("RGBA")
    vert = h > w
    y_title = int(h * 0.14) if vert else int(h * 0.06)
    draw_highlighter_headline(canvas, title, highlight_word or _extrair_palavra_destaque(title), p, font_fn, y=y_title)

    cw = int(w * (0.50 if not vert else 0.82))
    rows_v = (rows or [])[:(4 if vert else 6)]
    row_h = 60 if vert else 68
    ch = 148 + len(rows_v) * row_h
    card = Image.new("RGBA", (cw, ch), (14, 23, 44, 248))
    d = ImageDraw.Draw(card, "RGBA")
    d.rounded_rectangle((0, 0, cw - 1, ch - 1), radius=24, outline=(56, 189, 248, 235), width=3)

    d.ellipse((28, 28, 40, 40), fill=(255, 196, 0, 255))
    d.text((50, 21), header.upper()[:36], font=font_fn(22, bold=True), fill=(56, 189, 248, 255))
    d.line((28, 62, cw - 28, 62), fill=(36, 56, 94, 255), width=2)

    f_num = font_fn(18, bold=True)
    f_row = font_fn(22 if vert else 23, bold=True)
    f_val = font_fn(24 if vert else 25, bold=True)
    for ri, (r_lbl, r_val) in enumerate(rows_v):
        prog_r = _ease_out_cubic(max(0.0, (p - (0.10 + ri * 0.09)) / 0.16))
        if prog_r <= 0.05:
            continue
        ry = 72 + ri * row_h + int((1.0 - prog_r) * 18)
        badge_col = (255, 196, 0, 255) if ri == 0 else (56, 189, 248, 235)
        d.rounded_rectangle((28, ry + 8, 72, ry + row_h - 12), radius=10, fill=badge_col)
        num_s = f"{ri + 1:02d}"
        nw = d.textlength(num_s, font=f_num)
        d.text((28 + (44 - nw) / 2, ry + 15), num_s, font=f_num, fill=(10, 16, 30, 255))
        d.text((88, ry + 12), r_lbl[:32], font=f_row, fill=(248, 250, 252, 255))
        vw = d.textlength(r_val, font=f_val)
        d.text((cw - 34 - int(vw), ry + 11), r_val, font=f_val, fill=badge_col)
        d.line((28, ry + row_h - 4, cw - 28, ry + row_h - 4), fill=(26, 42, 74, 255), width=1)

    fy = ch - 70
    d.text((32, fy + 16), total_label.upper(), font=font_fn(22, bold=True), fill=(186, 206, 234, 255))
    sc_tot = _ease_out_back(max(0.0, (p - 0.58) / 0.22))
    if sc_tot > 0.05:
        f_tot = font_fn(25, bold=True)
        tw = d.textlength(total_val, font=f_tot)
        pw = int(tw + 38)
        d.rounded_rectangle((cw - 32 - pw, fy + 6, cw - 32, fy + 54), radius=14, fill=(255, 196, 0, 255))
        d.text((cw - 32 - pw + 19, fy + 13), total_val, font=f_tot, fill=(10, 16, 30, 255))

    rot = card
    sc_in = _ease_out_back(min(1.0, p / 0.22))
    y_card = int(h * (0.235 if vert else 0.23) + (1.0 - sc_in) * 45)
    canvas.alpha_composite(rot, ((w - rot.width) // 2, y_card))
    return cv2.cvtColor(np.asarray(canvas), cv2.COLOR_RGBA2BGR)


def apply_bw_quote_contrast(
    bgr_frame: np.ndarray,
    quote_text: str,
    p: float,
    font_fn,
) -> np.ndarray:
    """Corte dramático em Preto & Branco de alto contraste com citação Bento no topo."""
    h, w = bgr_frame.shape[:2]
    gray = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2GRAY)
    gray = cv2.convertScaleAbs(gray, alpha=1.18, beta=-8)
    bw_bgr = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
    if not quote_text:
        return bw_bgr

    pil = Image.fromarray(cv2.cvtColor(bw_bgr, cv2.COLOR_BGR2RGB)).convert("RGBA")
    d = ImageDraw.Draw(pil, "RGBA")
    words = quote_text.strip().split()
    vis = words[: max(1, int(math.ceil(len(words) * min(1.0, p / 0.45))))]
    txt = f"\"{ ' '.join(vis) }\""
    font = font_fn(max(26, min(42, int(w * 0.033))), bold=True)
    tw = d.textlength(txt[:48], font=font)
    px = max(24, int((w - tw) // 2))
    py = int(h * 0.14)
    d.rounded_rectangle((px - 22, py - 12, px + int(tw) + 22, py + 58), radius=16, fill=(12, 18, 34, 242), outline=(255, 196, 0, 240), width=3)
    d.text((px, py), txt[:48], font=font, fill=(248, 250, 252, 255))
    return cv2.cvtColor(np.asarray(pil), cv2.COLOR_RGBA2BGR)


def escolher_template_editorial(texto: str, tem_numeros: bool = False, eh_lista: bool = False, eh_perfil: bool = False) -> str:
    """Seleciona o template de motion graphics mais adequado ao texto falado."""
    low = (texto or "").lower()
    if eh_lista or re.search(r"\b(total|ranking|top\s+\d+|vers[õo]es|lugares|etapas|compar)\b", low):
        return "ranking_card"
    if re.search(r"\b(a[ií] voc[eê] me fala|mas e se|mentira|mito|dizem que|rebat|obje[cç][aã]o|wait|but they say)\b", low):
        return "bw_quote"
    if re.search(r"\b(testes|fila|autom[aá]tico|processo|passo a passo|etapa|pipeline|status|publicad)\b", low):
        return "status_tabs"
    if eh_perfil or re.search(r"\b(criador|fundador|empres[aá]rio|perfil|canal|seguidores|autor|founder|creator)\b", low):
        return "profile_float"
    if re.search(r"\b(carrossel|varia[cç][õo]es|diferentes|vers[õo]es|postagens|posts|prints|op[cç][õo]es)\b", low):
        return "fan_stack"
    if tem_numeros or re.search(r"\d+(?:[.,]\d+)?\s*(?:%|x|mil|milh|bilh|views|pontos)", low):
        return "tilted_metrics"
    return "tilted_metrics"


def detect_avatar_head_fx(texto: str) -> str:
    """Detecta se a fala pede um efeito flutuante contextual acima da cabeça do apresentador."""
    low = (texto or "").lower()
    if re.search(
        r"\b(gta|grand theft auto|vice city|rockstar|estrelas?|wanted|procurad[oa]|persegui[cç][aã]o|pol[ií]cia|fuga|n[ií]vel\s+\d)\b",
        low,
    ):
        return "wanted_stars"
    if re.search(r"\b(alerta|urgente|perigo|risco|warning|breaking|outage|fraude|golpe)\b", low):
        return "alert_badge"
    if re.search(r"\b(ideia|descoberta|segredo|revela|inovação|breakthrough|secret|hack|dica)\b", low):
        return "idea_spark"
    return ""


def _star_points(cx: float, cy: float, r_out: float, r_in: float) -> list[tuple[float, float]]:
    pts = []
    for i in range(10):
        ang = -math.pi / 2.0 + i * (math.pi / 5.0)
        r = r_out if i % 2 == 0 else r_in
        pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
    return pts


def render_avatar_head_fx(fx_kind: str, p: float, w_pill: int = 296, h_pill: int = 56) -> Image.Image:
    """
    Renderiza pílula flutuante contextual para ficar acima da cabeça do avatar:
    - wanted_stars: 6 estrelas vermelhas estilo GTA 6 preenchendo uma a uma com brilho
    - alert_badge: barra pulsante de alerta vermelho/âmbar
    - idea_spark: medidor neon ciano/dourado de descoberta
    """
    pill = Image.new("RGBA", (w_pill, h_pill), (0, 0, 0, 0))
    d = ImageDraw.Draw(pill, "RGBA")
    d.rounded_rectangle((2, 4, w_pill - 2, h_pill - 2), radius=h_pill // 2, fill=(0, 0, 0, 90))
    d.rounded_rectangle((0, 0, w_pill - 4, h_pill - 4), radius=h_pill // 2, fill=(32, 34, 40, 245), outline=(72, 76, 88, 220), width=2)

    p_c = max(0.0, min(1.0, float(p)))
    if fx_kind == "wanted_stars":
        n_stars = 6
        filled_f = p_c * (n_stars + 0.6)
        step_x = (w_pill - 40) / float(n_stars)
        start_x = 20 + step_x * 0.5
        cy = (h_pill - 4) * 0.5
        for si in range(n_stars):
            cx = start_x + si * step_x
            prog_s = max(0.0, min(1.0, filled_f - si))
            if prog_s > 0.05:
                sc = _ease_out_back(prog_s)
                r_out = min(17.0, 14.5 * sc)
                d.ellipse((cx - r_out - 4, cy - r_out - 4, cx + r_out + 4, cy + r_out + 4), fill=(239, 68, 68, int(65 * prog_s)))
                d.polygon(_star_points(cx, cy, r_out, r_out * 0.44), fill=(244, 63, 74, 255))
            else:
                d.polygon(_star_points(cx, cy, 13.0, 5.8), fill=(72, 76, 86, 180))
    elif fx_kind == "alert_badge":
        pulse = 0.5 + 0.5 * math.sin(p_c * math.pi * 6.0)
        n_bars = 8
        for bi in range(n_bars):
            bx = 28 + bi * ((w_pill - 60) // n_bars)
            act = (bi / float(n_bars)) <= p_c
            col = (245, 158, 11, int(200 + 55 * pulse)) if act else (72, 76, 86, 160)
            d.rounded_rectangle((bx, 16, bx + 20, h_pill - 20), radius=6, fill=col)
    else:
        n_bars = 7
        for bi in range(n_bars):
            bx = 28 + bi * ((w_pill - 60) // n_bars)
            act = (bi / float(n_bars)) <= p_c
            col = (34, 211, 238, 245) if act else (72, 76, 86, 160)
            d.rounded_rectangle((bx, 16, bx + 22, h_pill - 20), radius=6, fill=col)
    return pill
