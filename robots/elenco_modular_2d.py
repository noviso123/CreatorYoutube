"""
Motor Modular de Elenco, Tipos de Corpo, Cores, Roupas e Acessórios 2D.

Permite reaproveitar qualquer personagem articulado base (`helena`, `gabriel`, `beatriz`)
em novas séries, novelas ou animes com nomes, papéis, tipos de corpo, tons de pele,
cores de cabelo/olhos, figurinos (gala, social, casual, academia, inverno, praia)
e acessórios distintos — com cache em memória e zero deformação facial.
"""

from __future__ import annotations

import copy
from typing import Any

import cv2
import numpy as np

try:
    from robots.rig_cutout_2d import carregar_rig_camadas, montar_rig_memoria
except Exception:
    def carregar_rig_camadas(name: str):
        return None

    def montar_rig_memoria(parts, mouths, blink, cfg):
        return {"parts": parts, "mouths": mouths, "blink": blink, "cfg": cfg}

_CUSTOM_RIG_CACHE: dict[str, dict[str, Any]] = {}

# Multiplicadores anatômicos proporcionais: (largura_tronco, altura_tronco, largura_membro)
TIPOS_CORPO: dict[str, tuple[float, float, float]] = {
    "default": (1.00, 1.00, 1.00),
    "slim": (0.88, 1.01, 0.90),
    "athletic": (1.06, 1.03, 1.08),
    "curvy": (1.10, 0.99, 1.02),
    "robust": (1.18, 1.01, 1.14),
    "tall": (0.98, 1.08, 0.98),
    "short": (1.02, 0.91, 1.00),
}

# Paletas alvo em HSV OpenCV (H in 0..179, scale_s, scale_v)
_EYE_HUES: dict[str, tuple[int, float, float]] = {
    "green": (58, 1.20, 1.05),
    "blue": (104, 1.25, 1.08),
    "amber": (20, 1.30, 1.05),
    "brown": (14, 0.85, 0.72),
    "gray": (100, 0.22, 0.95),
    "violet": (138, 1.15, 1.02),
    "hazel": (28, 0.95, 0.90),
}

# (target_h, target_s_floor_or_mult, v_mult, v_boost)
_HAIR_TINTS: dict[str, tuple[int | None, float, float, float]] = {
    "natural": (None, 1.0, 1.0, 0.0),
    "blonde": (21, 128.0, 1.45, 118.0),
    "platinum": (21, 42.0, 1.55, 138.0),
    "silver": (105, 24.0, 1.45, 122.0),
    "black": (None, 0.35, 0.45, 0.0),
    "dark_brown": (12, 0.78, 0.65, 8.0),
    "red": (5, 185.0, 1.38, 74.0),
    "auburn": (9, 155.0, 1.15, 36.0),
    "navy": (110, 145.0, 1.25, 48.0),
}

_SKIN_TONES: dict[str, tuple[float, float, float]] = {
    # Multipliers (B, G, R) para pele saudável sem alterar contornos
    "natural": (1.00, 1.00, 1.00),
    "light": (1.08, 1.06, 1.04),
    "warm": (0.94, 0.98, 1.04),
    "tan": (0.78, 0.84, 0.91),
    "deep": (0.58, 0.63, 0.72),
}

_OUTFIT_COLORS: dict[str, tuple[int, float, float]] = {
    "red": (175, 1.15, 1.02),
    "crimson": (174, 1.20, 0.92),
    "navy": (110, 0.95, 0.72),
    "blue": (105, 1.10, 1.05),
    "black": (0, 0.14, 0.38),
    "white": (0, 0.08, 1.65),
    "emerald": (75, 1.10, 0.90),
    "purple": (136, 1.10, 1.00),
    "pink": (162, 0.92, 1.25),
    "gold": (24, 1.20, 1.22),
    "olive": (40, 0.78, 0.78),
    "orange": (14, 1.25, 1.12),
}

# Catálogo pronto para reutilização multi-séries (mesmo rig articulado, nomes/papéis/visuais únicos)
PERFIS_REUSO_PADRAO: dict[str, dict[str, Any]] = {
    "helena": {
        "base": "helena",
        "body_type": "slim",
        "eye_color": "green",
        "hair_tint": "natural",
        "skin_tone": "natural",
        "outfit_style": "gala",
        "accessories": ["necklace"],
    },
    "gabriel": {
        "base": "gabriel",
        "body_type": "athletic",
        "eye_color": "blue",
        "hair_tint": "natural",
        "skin_tone": "natural",
        "outfit_style": "social",
        "accessories": ["watch"],
    },
    "beatriz": {
        "base": "beatriz",
        "body_type": "curvy",
        "eye_color": "amber",
        "hair_tint": "natural",
        "skin_tone": "natural",
        "outfit_style": "gala",
        "accessories": ["necklace"],
    },
    "lucas": {
        "base": "gabriel",
        "body_type": "robust",
        "eye_color": "brown",
        "hair_tint": "dark_brown",
        "skin_tone": "tan",
        "outfit_style": "casual_tshirt",
        "outfit_color": "emerald",
        "accessories": ["glasses", "watch"],
    },
    "rafael": {
        "base": "gabriel",
        "body_type": "athletic",
        "eye_color": "gray",
        "hair_tint": "natural",
        "skin_tone": "warm",
        "outfit_style": "gym_tank",
        "outfit_color": "black",
        "accessories": ["headband", "watch"],
    },
    "camila": {
        "base": "helena",
        "body_type": "slim",
        "eye_color": "blue",
        "hair_tint": "blonde",
        "skin_tone": "light",
        "outfit_style": "winter_jacket",
        "outfit_color": "navy",
        "accessories": ["scarf", "beanie"],
    },
    "sofia": {
        "base": "helena",
        "body_type": "slim",
        "eye_color": "green",
        "hair_tint": "dark_brown",
        "skin_tone": "natural",
        "outfit_style": "gala",
        "outfit_color": "navy",
        "accessories": ["necklace"],
    },
    "medica": {
        "base": "helena",
        "body_type": "slim",
        "eye_color": "blue",
        "hair_tint": "dark_brown",
        "skin_tone": "light",
        "outfit_style": "hospital_gown",
        "outfit_color": "white",
        "accessories": [],
    },
    "marcos": {
        "base": "gabriel",
        "body_type": "tall",
        "eye_color": "amber",
        "hair_tint": "silver",
        "skin_tone": "natural",
        "outfit_style": "winter_jacket",
        "outfit_color": "crimson",
        "accessories": ["sunglasses", "scarf"],
    },
    "amanda": {
        "base": "helena",
        "body_type": "athletic",
        "eye_color": "violet",
        "hair_tint": "red",
        "skin_tone": "light",
        "outfit_style": "gym_tank",
        "outfit_color": "purple",
        "accessories": ["headband"],
    },
}


def _recolor_eye_iris(head_rgba: np.ndarray, eyes_norm: list[list[float]], eye_color: str) -> None:
    spec = _EYE_HUES.get((eye_color or "").lower())
    if not spec or not eyes_norm:
        return
    h, w = head_rgba.shape[:2]
    target_h, s_mult, v_mult = spec
    for eb in eyes_norm:
        ex, ey = int(round(eb[0] * w)), int(round(eb[1] * h))
        rx, ry = max(5, int(round(eb[2] * w))), max(4, int(round(eb[3] * h)))
        x0, x1 = max(0, ex - rx), min(w, ex + rx + 1)
        y0, y1 = max(0, ey - ry), min(h, ey + ry + 1)
        if x1 <= x0 or y1 <= y0:
            continue
        roi = head_rgba[y0:y1, x0:x1, :3]
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV).astype(np.float32)
        b, g, r = roi[:, :, 0].astype(np.int16), roi[:, :, 1].astype(np.int16), roi[:, :, 2].astype(np.int16)
        # Máscara restrita à íris colorida (exclui branco da esclera, preto da pupila e pele pêssego)
        not_white = hsv[:, :, 1] > 38
        not_black = hsv[:, :, 2] > 55
        not_skin = ~((r > 175) & (g > 120) & (b > 95) & (hsv[:, :, 1] < 135))
        yy, xx = np.ogrid[y0:y1, x0:x1]
        in_ellipse = (((xx - ex) / max(1.0, rx * 0.68)) ** 2 + ((yy - ey) / max(1.0, ry * 0.90)) ** 2) <= 1.0
        iris = not_white & not_black & not_skin & in_ellipse
        if np.any(iris):
            hsv[iris, 0] = float(target_h)
            hsv[iris, 1] = np.clip(hsv[iris, 1] * s_mult, 0, 255)
            hsv[iris, 2] = np.clip(hsv[iris, 2] * v_mult, 25, 255)
            head_rgba[y0:y1, x0:x1, :3] = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)


def _sample_skin_bgr(head_rgba: np.ndarray | None) -> np.ndarray:
    if head_rgba is None or head_rgba.size == 0:
        return np.array([150.0, 188.0, 236.0], dtype=np.float32)
    h, w = head_rgba.shape[:2]
    patch = head_rgba[int(h * 0.43):int(h * 0.55), int(w * 0.43):int(w * 0.57)]
    vis = patch[:, :, 3] > 180
    bgr = patch[:, :, :3].astype(np.float32)
    warm = vis & (bgr[:, :, 2] > 135) & (bgr[:, :, 2] > bgr[:, :, 0] + 18) & (bgr[:, :, 1] > 95)
    if np.any(warm):
        return np.median(bgr[warm], axis=0).astype(np.float32)
    return np.array([150.0, 188.0, 236.0], dtype=np.float32)


def _apply_skin_tone(parts: dict[str, np.ndarray], skin_tone: str) -> None:
    mult = _SKIN_TONES.get((skin_tone or "natural").lower())
    if not mult or skin_tone == "natural":
        return
    mb, mg, mr = mult
    ref_skin = _sample_skin_bgr(parts.get("head"))
    for pname in ("head", "arm_l", "arm_r", "leg_l", "leg_r", "torso"):
        img = parts.get(pname)
        if img is None:
            continue
        bgr = img[:, :, :3].astype(np.float32)
        b, g, r = bgr[:, :, 0], bgr[:, :, 1], bgr[:, :, 2]
        hsv = cv2.cvtColor(img[:, :, :3], cv2.COLOR_BGR2HSV)
        a = img[:, :, 3] > 60
        dist = np.abs(b - ref_skin[0]) + np.abs(g - ref_skin[1]) + np.abs(r - ref_skin[2])
        skin = a & (dist < 95.0) & (r > b + 16) & (hsv[:, :, 1] < 155) & (hsv[:, :, 2] > 78)
        if np.any(skin):
            w_soft = cv2.GaussianBlur(skin.astype(np.float32), (5, 5), 1.0)[:, :, None]
            target = np.stack([bgr[:, :, 0] * mb, bgr[:, :, 1] * mg, bgr[:, :, 2] * mr], axis=2)
            out = bgr * (1.0 - w_soft) + np.clip(target, 0, 255) * w_soft
            img[:, :, :3] = np.clip(out, 0, 255).astype(np.uint8)


def _apply_hair_tint(parts: dict[str, np.ndarray], hair_tint: str, eyes_norm: list[list[float]] | None) -> None:
    spec = _HAIR_TINTS.get((hair_tint or "natural").lower())
    if not spec or hair_tint == "natural":
        return
    target_h, s_val, v_mult, v_boost = spec
    ref_skin = _sample_skin_bgr(parts.get("head"))
    for pname in ("head", "back_hair"):
        img = parts.get(pname)
        if img is None:
            continue
        h, w = img.shape[:2]
        a = img[:, :, 3] > 60
        bgr = img[:, :, :3]
        bf, gf, rf = bgr[:, :, 0].astype(np.float32), bgr[:, :, 1].astype(np.float32), bgr[:, :, 2].astype(np.float32)
        hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV).astype(np.float32)
        dist_skin = np.abs(bf - ref_skin[0]) + np.abs(gf - ref_skin[1]) + np.abs(rf - ref_skin[2])
        # Protege toda a pele do rosto/testa pela cor amostrada + contornos muito escuros
        is_skin = (dist_skin < 92.0) & (rf > bf + 14.0) & (hsv[:, :, 1] < 155)
        dark_outline = hsv[:, :, 2] < 24
        mask = a & (~is_skin) & (~dark_outline)
        if pname == "head":
            # Protege vestido/paletó na base inferior de head (> 82% da altura), zona central do rosto e testa clara
            mask[int(h * 0.82):, :] = False
            mask[int(h * 0.36):int(h * 0.84), int(w * 0.30):int(w * 0.70)] = False
            in_forehead = (np.arange(h)[:, None] >= int(h * 0.21)) & (np.abs(np.arange(w)[None, :] - w * 0.5) < w * 0.23)
            mask &= (~in_forehead) | (hsv[:, :, 2] < 88)
            if eyes_norm:
                for eb in eyes_norm:
                    ex, ey = int(eb[0] * w), int(eb[1] * h)
                    rx, ry = int(eb[2] * w * 1.45), int(eb[3] * h * 2.3)
                    mask[max(0, ey - ry):min(h, ey + ry), max(0, ex - rx):min(w, ex + rx)] = False
        if np.any(mask):
            orig_bgr = bgr.astype(np.float32)
            if target_h is not None:
                hsv[mask, 0] = float(target_h)
            if s_val > 2.0:
                hsv[mask, 1] = np.clip(hsv[mask, 1] * 0.35 + s_val * 0.75, 18.0, 235.0)
            else:
                hsv[mask, 1] = np.clip(hsv[mask, 1] * s_val, 0.0, 255.0)
            hsv[mask, 2] = np.clip(hsv[mask, 2] * v_mult + v_boost, 18.0, 240.0)
            tinted = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32)
            w_soft = cv2.GaussianBlur(mask.astype(np.float32), (3, 3), 0.7)[:, :, None]
            img[:, :, :3] = np.clip(orig_bgr * (1.0 - w_soft) + tinted * w_soft, 0, 255).astype(np.uint8)


def _apply_outfit_color(parts: dict[str, np.ndarray], outfit_color: str) -> None:
    spec = _OUTFIT_COLORS.get((outfit_color or "").lower())
    if not spec:
        return
    target_h, s_mult, v_mult = spec
    for pname in ("torso", "arm_l", "arm_r", "leg_l", "leg_r"):
        img = parts.get(pname)
        if img is None:
            continue
        h, w = img.shape[:2]
        a = img[:, :, 3] > 60
        bgr = img[:, :, :3]
        b, g, r = bgr[:, :, 0].astype(np.int16), bgr[:, :, 1].astype(np.int16), bgr[:, :, 2].astype(np.int16)
        hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV).astype(np.float32)
        skin = (r > 165) & (g > 110) & (b > 78) & (hsv[:, :, 1] < 145)
        white_shirt = (hsv[:, :, 1] < 38) & (hsv[:, :, 2] > 205)
        black_shoes = False
        cloth = a & (~skin) & (hsv[:, :, 2] > 32)
        if pname == "torso":
            # Preserva camisa branca social interna no topo de Gabriel
            cloth &= ~white_shirt
        elif pname in ("leg_l", "leg_r"):
            # Preserva sapatos no quarto inferior da perna
            cloth[int(h * 0.78):, :] = False
        else:
            # Preserva punho branco da camisa e mãos
            cloth &= ~white_shirt
            cloth[int(h * 0.76):, :] = False
        if np.any(cloth):
            hsv[cloth, 0] = float(target_h)
            hsv[cloth, 1] = np.clip(hsv[cloth, 1] * s_mult, 0, 255)
            hsv[cloth, 2] = np.clip(hsv[cloth, 2] * v_mult, 22, 242)
            img[:, :, :3] = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2BGR)


def _sample_cloth_bgr(torso_rgba: np.ndarray, skin_bgr: np.ndarray) -> np.ndarray:
    th, tw = torso_rgba.shape[:2]
    patch = torso_rgba[int(th * 0.25):int(th * 0.65), int(tw * 0.25):int(tw * 0.75)]
    vis = patch[:, :, 3] > 180
    bgr = patch[:, :, :3].astype(np.float32)
    hsv = cv2.cvtColor(patch[:, :, :3], cv2.COLOR_BGR2HSV)
    dist_sk = np.abs(bgr[:, :, 0] - skin_bgr[0]) + np.abs(bgr[:, :, 1] - skin_bgr[1]) + np.abs(bgr[:, :, 2] - skin_bgr[2])
    non_white = ~((hsv[:, :, 1] < 38) & (hsv[:, :, 2] > 195))
    c_mask = vis & (dist_sk > 75.0) & non_white & (hsv[:, :, 2] > 28)
    if np.any(c_mask):
        return np.median(bgr[c_mask], axis=0).astype(np.uint8)
    return np.array([60, 50, 45], dtype=np.uint8)


def _limpar_gravata_paleto_para_esporte(torso: np.ndarray, head: np.ndarray | None, cloth_bgr: np.ndarray, skin_bgr: np.ndarray, is_tank: bool) -> None:
    """Converte o V da camisa branca + gravata (qualquer cor) do paletó em camiseta/regata contínua sem círculo no peito."""
    th, tw = torso.shape[:2]
    cx = tw // 2
    tee_bgr = np.clip(cloth_bgr.astype(np.float32) * 0.85, 22, 235).astype(np.uint8)
    # Triângulo completo do colarinho social/gravata no topo do tronco
    yy, xx = np.mgrid[:int(th * 0.44), :tw]
    v_width = tw * (0.19 - 0.14 * (yy / max(1.0, th * 0.44)))
    v_zone = (np.abs(xx - cx) <= np.maximum(6.0, v_width)) & (torso[:int(th * 0.44), :, 3] > 140)
    if np.any(v_zone):
        torso[:int(th * 0.44), :, :3][v_zone] = tee_bgr
        # Linha discreta esportiva em Y no decote (camiseta careca / zíper leve)
        cv2.ellipse(torso, (cx, 2), (max(10, int(tw * 0.14)), max(8, int(th * 0.06))), 0, 10, 170, (24, 20, 22, 255), 2, cv2.LINE_AA)
    if head is not None:
        hh, hw = head.shape[:2]
        ha = head[int(hh * 0.80):, :, 3] > 140
        hb = head[int(hh * 0.80):, :, :3]
        hhsv = cv2.cvtColor(hb, cv2.COLOR_BGR2HSV)
        # Substitui camisa branca e gravata na gola inferior da cabeça pelo tecido liso da camiseta
        wh = ha & (hhsv[:, :, 1] < 50) & (hhsv[:, :, 2] > 160)
        vx = np.abs(np.arange(hw)[None, :] - hw * 0.50) < hw * 0.15
        hb[(wh | (ha & vx & (hhsv[:, :, 2] > 28))) & ha] = tee_bgr


def _apply_outfit_style_and_torso_acc(parts: dict[str, np.ndarray], outfit_style: str, accessories: list[str]) -> None:
    torso = parts.get("torso")
    if torso is None:
        return
    head = parts.get("head")
    th, tw = torso.shape[:2]
    style = (outfit_style or "").lower()
    accs = {str(a).lower() for a in (accessories or [])}
    cx = tw // 2
    skin_bgr = _sample_skin_bgr(head)
    cloth_bgr = _sample_cloth_bgr(torso, skin_bgr)
    orig_alpha = torso[:, :, 3].copy()

    if style == "gym_tank":
        _limpar_gravata_paleto_para_esporte(torso, head, cloth_bgr, skin_bgr, is_tank=True)
        # Regata/esporte: antebraço e bíceps em pele suave sem manchas (preservando contorno externo intacto!)
        for aname in ("arm_l", "arm_r"):
            aimg = parts.get(aname)
            if aimg is not None:
                ah, aw = aimg.shape[:2]
                vis_solid = (aimg[:, :, 3] > 180).astype(np.uint8)
                interior = cv2.erode(vis_solid, np.ones((5, 5), np.uint8)) > 0
                region = interior[:int(ah * 0.74), :]
                if np.any(region):
                    sub = aimg[:int(ah * 0.74), :, :3]
                    luma = sub[region].mean(axis=1, keepdims=True).astype(np.float32)
                    med_l = max(45.0, float(np.median(luma)))
                    shade = np.clip(0.85 + 0.15 * (luma / med_l), 0.78, 1.12)
                    sub[region] = np.clip(skin_bgr[None, :] * shade, 0, 255).astype(np.uint8)
                # Faixa esportiva limpa no punho
                xs_w = np.where((aimg[int(ah * 0.69):int(ah * 0.73), :, 3] > 180).any(axis=0))[0]
                if len(xs_w) > 4:
                    cv2.rectangle(aimg, (int(xs_w.min()), int(ah * 0.69)), (int(xs_w.max()), int(ah * 0.73)), (230, 232, 238, 255), -1)
                    cv2.rectangle(aimg, (int(xs_w.min()), int(ah * 0.69)), (int(xs_w.max()), int(ah * 0.73)), (24, 20, 24, 255), 1)
    elif style == "winter_jacket":
        # Casaco térmico de inverno fechado até o pescoço com zíper + mangas quentes e punhos tricotados
        jacket_c = tuple(int(v) for v in cloth_bgr)
        cv2.ellipse(torso, (cx, int(th * 0.08)), (max(16, int(tw * 0.25)), max(12, int(th * 0.11))), 0, 0, 180, (*jacket_c, 255), -1, cv2.LINE_AA)
        cv2.ellipse(torso, (cx, int(th * 0.08)), (max(16, int(tw * 0.25)), max(12, int(th * 0.11))), 0, 0, 180, (22, 18, 24, 255), 2, cv2.LINE_AA)
        cv2.line(torso, (cx, int(th * 0.16)), (cx, int(th * 0.68)), (192, 198, 208, 255), 2, cv2.LINE_AA)
        for aname in ("arm_l", "arm_r"):
            aimg = parts.get(aname)
            if aimg is not None:
                ah, aw = aimg.shape[:2]
                vis_solid = (aimg[:int(ah * 0.74), :, 3] > 180).astype(np.uint8)
                interior = cv2.erode(vis_solid, np.ones((5, 5), np.uint8)) > 0
                if np.any(interior):
                    aimg[:int(ah * 0.74), :, :3][interior] = np.array(jacket_c, dtype=np.uint8)
                xs_w = np.where((aimg[int(ah * 0.71):int(ah * 0.76), :, 3] > 180).any(axis=0))[0]
                if len(xs_w) > 3:
                    cv2.rectangle(aimg, (int(xs_w.min()), int(ah * 0.71)), (int(xs_w.max()), int(ah * 0.76)), (185, 190, 198, 255), -1)
                    cv2.rectangle(aimg, (int(xs_w.min()), int(ah * 0.71)), (int(xs_w.max()), int(ah * 0.76)), (22, 18, 24, 255), 1)
    elif style == "hospital_gown":
        # Avental hospitalar azul-claro limpo sobre o tronco e mangas curtas
        gown_c = np.array([224, 210, 178], dtype=np.uint8)
        _limpar_gravata_paleto_para_esporte(torso, head, gown_c, skin_bgr, is_tank=False)
        vis_t = (torso[:, :, 3] > 180).astype(np.uint8)
        int_t = cv2.erode(vis_t, np.ones((5, 5), np.uint8)) > 0
        torso[:, :, :3][int_t] = gown_c
        for aname in ("arm_l", "arm_r"):
            aimg = parts.get(aname)
            if aimg is not None:
                ah, aw = aimg.shape[:2]
                y_s = int(ah * 0.34)
                vis_a = (aimg[:int(ah * 0.76), :, 3] > 180).astype(np.uint8)
                int_a = cv2.erode(vis_a, np.ones((5, 5), np.uint8)) > 0
                aimg[:y_s, :, :3][int_a[:y_s, :]] = gown_c
                aimg[y_s:int(ah * 0.76), :, :3][int_a[y_s:, :]] = np.clip(skin_bgr, 0, 255).astype(np.uint8)
    elif style == "swimwear":
        # Traje de banho/piscina com braços e pernas descobertos
        swim_c = np.array([175, 110, 32], dtype=np.uint8)
        _limpar_gravata_paleto_para_esporte(torso, head, swim_c, skin_bgr, is_tank=True)
        for aname in ("arm_l", "arm_r"):
            aimg = parts.get(aname)
            if aimg is not None:
                ah, aw = aimg.shape[:2]
                vis_s = (aimg[:int(ah * 0.74), :, 3] > 180).astype(np.uint8)
                int_s = cv2.erode(vis_s, np.ones((5, 5), np.uint8)) > 0
                aimg[:int(ah * 0.74), :, :3][int_s] = np.clip(skin_bgr, 0, 255).astype(np.uint8)
    elif style == "hoodie":
        # Moletom casual com cordões no peito e bolso canguru
        _limpar_gravata_paleto_para_esporte(torso, head, cloth_bgr, skin_bgr, is_tank=False)
        cv2.line(torso, (cx - max(6, tw // 14), int(th * 0.08)), (cx - max(6, tw // 14), int(th * 0.28)), (235, 235, 240, 255), 2, cv2.LINE_AA)
        cv2.line(torso, (cx + max(6, tw // 14), int(th * 0.08)), (cx + max(6, tw // 14), int(th * 0.28)), (235, 235, 240, 255), 2, cv2.LINE_AA)
    elif style == "casual_tshirt":
        _limpar_gravata_paleto_para_esporte(torso, head, cloth_bgr, skin_bgr, is_tank=False)
        for aname in ("arm_l", "arm_r"):
            aimg = parts.get(aname)
            if aimg is not None:
                ah, aw = aimg.shape[:2]
                y_s = int(ah * 0.36)
                vis_solid = (aimg[y_s:int(ah * 0.76), :, 3] > 180).astype(np.uint8)
                interior = cv2.erode(vis_solid, np.ones((5, 5), np.uint8)) > 0
                if np.any(interior):
                    sub = aimg[y_s:int(ah * 0.76), :, :3]
                    luma = sub[interior].mean(axis=1, keepdims=True).astype(np.float32)
                    med_l = max(45.0, float(np.median(luma)))
                    shade = np.clip(0.86 + 0.14 * (luma / med_l), 0.78, 1.12)
                    sub[interior] = np.clip(skin_bgr[None, :] * shade, 0, 255).astype(np.uint8)
                xs_s = np.where((aimg[max(0, y_s - 2):y_s + 2, :, 3] > 180).any(axis=0))[0]
                if len(xs_s) > 6:
                    cv2.line(aimg, (int(xs_s.min()), y_s), (int(xs_s.max()), y_s), (22, 18, 22, 255), 2, cv2.LINE_AA)

    torso[:, :, 3] = orig_alpha

    if "scarf" in accs:
        # Ponta caindo no peito (a volta do pescoço fica em `head` para nunca ser cortada pelo queixo!)
        scarf_c = (44, 48, 178, 255)
        cv2.rectangle(torso, (cx + int(tw * 0.02), int(th * 0.06)), (cx + int(tw * 0.14), int(th * 0.34)), scarf_c, -1)
        cv2.rectangle(torso, (cx + int(tw * 0.02), int(th * 0.06)), (cx + int(tw * 0.14), int(th * 0.34)), (22, 18, 24, 255), 2)
        torso[:, :, 3] = np.maximum(orig_alpha, torso[:, :, 3])
    elif "necklace" in accs:
        cv2.ellipse(torso, (cx, int(th * 0.05)), (max(12, int(tw * 0.15)), max(8, int(th * 0.065))), 0, 15, 165, (65, 205, 248, 255), 2, cv2.LINE_AA)
        cv2.circle(torso, (cx, int(th * 0.12)), max(3, tw // 42), (75, 222, 255, 255), -1, cv2.LINE_AA)
        torso[:, :, 3] = orig_alpha

    if "watch" in accs and parts.get("arm_l") is not None:
        aimg = parts["arm_l"]
        ah, aw = aimg.shape[:2]
        xs_w = np.where((aimg[int(ah * 0.72):int(ah * 0.75), :, 3] > 180).any(axis=0))[0]
        if len(xs_w) > 4:
            cv2.rectangle(aimg, (int(xs_w.min()), int(ah * 0.725)), (int(xs_w.max()), int(ah * 0.75)), (45, 42, 46, 255), -1)
            cv2.circle(aimg, (int((xs_w.min() + xs_w.max()) // 2), int(ah * 0.737)), 4, (195, 215, 235, 255), -1, cv2.LINE_AA)


def _apply_head_accessories(head_rgba: np.ndarray, eyes_norm: list[list[float]] | None, accessories: list[str]) -> None:
    hh, hw = head_rgba.shape[:2]
    accs = {str(a).lower() for a in (accessories or [])}
    cx = hw // 2

    if eyes_norm and ("glasses" in accs or "sunglasses" in accs):
        e0x = int(round(eyes_norm[0][0] * hw))
        e0y = int(round(eyes_norm[0][1] * hh))
        e1x = int(round(eyes_norm[-1][0] * hw))
        e1y = int(round(eyes_norm[-1][1] * hh))
        rx = max(12, int(round(eyes_norm[0][2] * hw * 1.45)))
        ry = max(9, int(round(eyes_norm[0][3] * hh * 1.65)))
        if "sunglasses" in accs:
            ov = head_rgba.copy()
            for lx, ly in ((e0x, e0y), (e1x, e1y)):
                cv2.rectangle(ov, (lx - rx, ly - ry), (lx + rx, ly + ry), (26, 24, 30, 242), -1)
                cv2.line(ov, (lx - rx + 4, ly - ry + 3), (lx - rx + 10, ly + ry - 3), (170, 195, 215, 200), 2, cv2.LINE_AA)
            cv2.addWeighted(ov, 0.82, head_rgba, 0.18, 0, head_rgba)
        frame_c = (24, 22, 26, 255)
        for lx, ly in ((e0x, e0y), (e1x, e1y)):
            cv2.rectangle(head_rgba, (lx - rx, ly - ry), (lx + rx, ly + ry), frame_c, 2, cv2.LINE_AA)
        cv2.line(head_rgba, (e0x + rx, (e0y + e1y) // 2 - 2), (e1x - rx, (e0y + e1y) // 2 - 2), frame_c, 2, cv2.LINE_AA)

    if "headband" in accs:
        ey_top = int(round((eyes_norm[0][1] if eyes_norm else 0.41) * hh * 0.54))
        vis_row = np.where(head_rgba[ey_top, :, 3] > 180)[0]
        if len(vis_row) > 10:
            x_a, x_b = int(vis_row.min()) + 2, int(vis_row.max()) - 2
            cv2.ellipse(head_rgba, (cx, ey_top), ((x_b - x_a) // 2, max(7, hh // 26)), 0, 185, 355, (55, 65, 215, 255), max(6, hh // 34), cv2.LINE_AA)

    if "beanie" in accs:
        ys_h, xs_h = np.where(head_rgba[:, :, 3] > 180)
        if len(ys_h) > 20:
            y_top = int(ys_h.min())
            ey_top = max(y_top + 26, int(round((eyes_norm[0][1] if eyes_norm else 0.42) * hh)) - int(hh * 0.08))
            vis_row = np.where(head_rgba[min(hh - 1, ey_top), :, 3] > 180)[0]
            bw = int((vis_row.max() - vis_row.min()) * 0.51) if len(vis_row) > 10 else int(hw * 0.34)
            bh = max(22, ey_top - y_top + 6)
            cv2.ellipse(head_rgba, (cx, ey_top), (bw, bh), 0, 180, 360, (55, 72, 138, 255), -1, cv2.LINE_AA)
            cv2.ellipse(head_rgba, (cx, ey_top), (bw, bh), 0, 180, 360, (22, 20, 26, 255), 2, cv2.LINE_AA)
            cv2.ellipse(head_rgba, (cx, ey_top), (bw + 2, max(9, hh // 26)), 0, 180, 360, (72, 92, 165, 255), -1, cv2.LINE_AA)
            cv2.ellipse(head_rgba, (cx, ey_top), (bw + 2, max(9, hh // 26)), 0, 180, 360, (22, 20, 26, 255), 2, cv2.LINE_AA)

    if "cap" in accs:
        ys_h, xs_h = np.where(head_rgba[:, :, 3] > 180)
        if len(ys_h) > 20:
            y_top = int(ys_h.min())
            ey_top = max(y_top + 24, int(round((eyes_norm[0][1] if eyes_norm else 0.42) * hh)) - int(hh * 0.09))
            vis_row = np.where(head_rgba[min(hh - 1, ey_top), :, 3] > 180)[0]
            bw = int((vis_row.max() - vis_row.min()) * 0.50) if len(vis_row) > 10 else int(hw * 0.34)
            bh = max(20, ey_top - y_top + 4)
            cv2.ellipse(head_rgba, (cx, ey_top), (bw, bh), 0, 180, 360, (42, 48, 62, 255), -1, cv2.LINE_AA)
            cv2.ellipse(head_rgba, (cx, ey_top), (bw, bh), 0, 180, 360, (18, 18, 22, 255), 2, cv2.LINE_AA)
            # Aba do boné projetada para o lado
            cv2.ellipse(head_rgba, (cx + bw // 3, ey_top + 2), (int(bw * 0.95), max(8, hh // 28)), 0, 175, 365, (32, 36, 48, 255), -1, cv2.LINE_AA)
            cv2.ellipse(head_rgba, (cx + bw // 3, ey_top + 2), (int(bw * 0.95), max(8, hh // 28)), 0, 175, 365, (18, 18, 22, 255), 2, cv2.LINE_AA)

    if "beard" in accs or "goatee" in accs:
        # Barba/cavanhaque estilizado alinhado ao queixo
        y_chin = int(hh * 0.66)
        bw_b = max(14, int(hw * 0.14))
        bh_b = max(10, int(hh * 0.09))
        ov_b = head_rgba.copy()
        cv2.ellipse(ov_b, (cx, y_chin), (bw_b, bh_b), 0, 0, 180, (34, 28, 26, 255), -1, cv2.LINE_AA)
        cv2.addWeighted(ov_b, 0.72, head_rgba, 0.28, 0, head_rgba)

    if "scarf" in accs:
        # Volta do cachecol exatamente na gola de `head` (fica na frente do tronco sem corte!)
        y_neck = int(hh * 0.87)
        vis_n = np.where(head_rgba[min(hh - 1, y_neck), :, 3] > 160)[0]
        nw = max(int(hw * 0.22), int((vis_n.max() - vis_n.min()) * 0.32)) if len(vis_n) > 10 else int(hw * 0.25)
        scarf_c = (44, 48, 178, 255)
        cv2.ellipse(head_rgba, (cx, y_neck), (nw, max(12, hh // 18)), 0, -5, 185, scarf_c, -1, cv2.LINE_AA)
        cv2.ellipse(head_rgba, (cx, y_neck), (nw, max(12, hh // 18)), 0, -5, 185, (22, 18, 24, 255), 2, cv2.LINE_AA)


def _apply_body_proportions(
    parts: dict[str, np.ndarray],
    cfg: dict[str, Any],
    body_type: str,
) -> tuple[dict[str, np.ndarray], dict[str, Any]]:
    sx, sy, sm = TIPOS_CORPO.get((body_type or "default").lower(), (1.0, 1.0, 1.0))
    if abs(sx - 1.0) < 1e-3 and abs(sy - 1.0) < 1e-3 and abs(sm - 1.0) < 1e-3:
        return parts, cfg

    def _rz(img: np.ndarray | None, fw: float, fh: float) -> np.ndarray | None:
        if img is None:
            return None
        nw = max(4, int(round(img.shape[1] * fw)))
        nh = max(4, int(round(img.shape[0] * fh)))
        return cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA if (fw < 1.0 or fh < 1.0) else cv2.INTER_LINEAR)

    out_parts = {
        "torso": _rz(parts.get("torso"), sx, sy),
        "head": parts.get("head"),  # Rosto preserva proporção original sem distorção
        "arm_l": _rz(parts.get("arm_l"), sm, sy),
        "arm_r": _rz(parts.get("arm_r"), sm, sy),
        "leg_l": _rz(parts.get("leg_l"), sm, sy),
        "leg_r": _rz(parts.get("leg_r"), sm, sy),
    }
    if parts.get("back_hair") is not None:
        out_parts["back_hair"] = _rz(parts.get("back_hair"), sx, 1.0)

    out_cfg = copy.deepcopy(cfg)
    for k in ("hip_l", "hip_r", "shoulder_l", "shoulder_r"):
        if k in out_cfg:
            # Offset X escala pela largura do tronco relativa à nova altura `ref_h * sy`
            out_cfg[k] = [round(out_cfg[k][0] * (sx / sy), 4), round(out_cfg[k][1], 4)]
    if "neck" in out_cfg:
        out_cfg["neck"] = [round(out_cfg["neck"][0] * (sx / sy), 4), round(out_cfg["neck"][1], 4)]
    if "back_hair" in out_cfg:
        out_cfg["back_hair"] = [round(out_cfg["back_hair"][0] * (sx / sy), 4), round(out_cfg["back_hair"][1], 4)]
    return out_parts, out_cfg


def carregar_rig_customizado(
    char_name: str,
    perfil: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """
    Carrega e customiza um personagem 2D articulado mantendo todas as juntas calibradas.
    `char_name` pode ser um personagem base (`helena`, `gabriel`, `beatriz`) ou um novo nome
    reutilizando qualquer base via `perfil` ou `PERFIS_REUSO_PADRAO`.
    """
    key_norm = (char_name or "helena").strip().lower()
    prof = dict(PERFIS_REUSO_PADRAO.get(key_norm, {}))
    if perfil:
        prof.update(perfil)

    base_name = str(prof.get("base") or (key_norm if key_norm in ("helena", "gabriel", "beatriz") else "helena"))
    cache_key = f"{base_name}|{sorted(prof.items())}"
    if cache_key in _CUSTOM_RIG_CACHE:
        return _CUSTOM_RIG_CACHE[cache_key]

    base_rig = carregar_rig_camadas(base_name)
    if base_rig is None:
        return None

    parts = {k: v.copy() for k, v in base_rig["parts"].items()}
    mouths = {k: v.copy() for k, v in base_rig.get("mouths", {}).items()}
    blink = base_rig["blink"].copy() if base_rig.get("blink") is not None else None
    cfg = copy.deepcopy(base_rig["cfg"])

    _apply_skin_tone(parts, prof.get("skin_tone", "natural"))
    _apply_hair_tint(parts, prof.get("hair_tint", "natural"), cfg.get("eyes_norm_in_head"))
    if prof.get("eye_color") and cfg.get("eyes_norm_in_head"):
        _recolor_eye_iris(parts["head"], cfg["eyes_norm_in_head"], prof["eye_color"])
    if prof.get("outfit_color"):
        _apply_outfit_color(parts, prof["outfit_color"])
    _apply_outfit_style_and_torso_acc(parts, prof.get("outfit_style", ""), prof.get("accessories", []))
    _apply_head_accessories(parts["head"], cfg.get("eyes_norm_in_head"), prof.get("accessories", []))
    parts, cfg = _apply_body_proportions(parts, cfg, prof.get("body_type", "default"))

    # Remove eventuais valores None de back_hair
    clean_parts = {k: v for k, v in parts.items() if v is not None}
    rig_custom = montar_rig_memoria(clean_parts, mouths, blink, cfg)
    _CUSTOM_RIG_CACHE[cache_key] = rig_custom
    return rig_custom
