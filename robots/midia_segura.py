"""Thumbnail viral e recorte de busto do apresentador (layout visual preservado).

Removidos completamente: CLIP, OCR, análise de pele, Playwright, prints X/Reddit, Archive gameplay.
"""
from __future__ import annotations

import os
import re
import subprocess
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

ROOT_DIR = Path(__file__).resolve().parent.parent
CONTENT_DIR = ROOT_DIR / "content"


_RE_NSFW_TEXT = re.compile(
    r"(?:"
    r"\b(?:nude|nudity|naked|nsfw|porn|porno|xxx|hentai|erotic|erotik|explicit|onlyfans|playboy|"
    r"stripper|strip\s*club|stripclub|pole\s*dance|lap\s*dance|brothel|prostitut\w*|escort|fetish|"
    r"boobs|tits|cleavage|topless|booty|twerk|twerking|lingerie|underwear|panties|thong|bikini|"
    r"swimsuit|swimwear|beach\s*girl|beach\s*babe|hot\s*girl|mud\s*girl|mud\s*club|jiggle\s*physics|"
    r"sexy|sex\s*scene|bed\s*scene|hot\s*coffee|kissing\s*scene|nightclub\s*girl|club\s*dancer|"
    r"nudez|pelad[oa]|seminu[ao]|biqu[ií]ni|sensual|boate|prost[ií]bulo|decote|calcinha|suti[aã]|"
    r"rebolando|nackt|freiz[üu]gig|gore|beheading|decapitat\w*|dismember\w*|bloodbath|execution|suicide)\b"
    r"|(?<!\d)18\+(?!\d)"
    r")",
    re.IGNORECASE,
)

_FACE_CASCADE_CACHE = None
_NUDENET_DETECTOR = None
_NUDENET_DISPONIVEL: bool | None = None

_CLASSES_NSFW_CRITICAS = {
    "FEMALE_BREAST_EXPOSED",
    "FEMALE_GENITALIA_EXPOSED",
    "MALE_GENITALIA_EXPOSED",
    "BUTTOCKS_EXPOSED",
    "ANUS_EXPOSED",
}
_CLASSES_NSFW_ESTRITO_EXTRAS = {
    "BUTTOCKS_COVERED",
    "FEMALE_BREAST_COVERED",
    "BELLY_EXPOSED",
}


def _obter_detector_nudenet():
    """Carrega lazily o detector neural local NudeNet ONNX (CPU) quando habilitado."""
    global _NUDENET_DETECTOR, _NUDENET_DISPONIVEL
    if os.environ.get("VIDEO_MAKER_NSFW_NEURAL", "1").strip().lower() in ("0", "false", "no", "off"):
        return None
    if _NUDENET_DISPONIVEL is False:
        return None
    if _NUDENET_DETECTOR is not None:
        return _NUDENET_DETECTOR
    try:
        from nudenet import NudeDetector
        _NUDENET_DETECTOR = NudeDetector()
        _NUDENET_DISPONIVEL = True
        return _NUDENET_DETECTOR
    except Exception:
        _NUDENET_DISPONIVEL = False
        return None


def _detectar_regioes_nsfw_neural(frame_bgr: np.ndarray, modo_estrito: bool = False) -> tuple[bool, list[dict]]:
    """
    Executa inferência local NudeNet ONNX sobre `frame_bgr` para confirmar nudez/pele exposta
    com alta precisão e zero falsos positivos em areia, madeira ou pôr do sol.
    Retorna `(usou_neural, deteccoes_ordenadas)`.
    """
    det = _obter_detector_nudenet()
    if det is None or frame_bgr is None or not isinstance(frame_bgr, np.ndarray) or frame_bgr.size == 0:
        return False, []
    try:
        fh, fw = frame_bgr.shape[:2]
        if fh < 16 or fw < 16:
            return False, []
        img_in = np.ascontiguousarray(frame_bgr[:, :, :3], dtype=np.uint8)
        raw_dets = det.detect(img_in) or []
        filtradas: list[dict] = []
        for d in raw_dets:
            cls = str(d.get("class") or "").strip().upper()
            score = float(d.get("score") or 0.0)
            ok_cls = (cls in _CLASSES_NSFW_CRITICAS and score >= 0.35) or (
                modo_estrito and cls in _CLASSES_NSFW_ESTRITO_EXTRAS and score >= 0.42
            )
            if not ok_cls:
                continue
            box = d.get("box") or []
            if len(box) < 4:
                continue
            x1 = max(0, int(round(float(box[0]))))
            y1 = max(0, int(round(float(box[1]))))
            x2 = min(fw, max(x1 + 1, int(round(float(box[0]) + float(box[2])))))
            y2 = min(fh, max(y1 + 1, int(round(float(box[1]) + float(box[3])))))
            filtradas.append({"box": (x1, y1, x2, y2), "class": cls, "score": round(score, 4)})
        filtradas.sort(key=lambda item: item["score"], reverse=True)
        return True, filtradas
    except Exception:
        return False, []


def _obter_face_cascade():
    global _FACE_CASCADE_CACHE
    if _FACE_CASCADE_CACHE is not None:
        return _FACE_CASCADE_CACHE
    try:
        xml_p = os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml")
        if os.path.exists(xml_p):
            cas = cv2.CascadeClassifier(xml_p)
            if not cas.empty():
                _FACE_CASCADE_CACHE = cas
                return cas
    except Exception:
        pass
    _FACE_CASCADE_CACHE = False
    return False


def _modo_estrito_ativo(modo_estrito: bool | None = None, texto_ref: str = "") -> bool:
    if modo_estrito is not None:
        return bool(modo_estrito)
    cid = str(os.environ.get("VIDEO_MAKER_CHANNEL") or "").strip().lower()
    if "gta" in cid or re.search(r"\b(gta\s*6|gta\s*vi|vice\s*city|leonida|beach|praia|club|party|festa)\b", texto_ref or "", re.I):
        return True
    return False


def eh_texto_nsfw(texto: str) -> tuple[bool, str]:
    """Detecta termos sugestivos, nudez, biquíni, boate, twerk ou gore que colocam o canal YouTube em risco."""
    s = str(texto or "").strip()
    if not s:
        return False, ""
    m = _RE_NSFW_TEXT.search(s)
    if m:
        return True, f"termo_bloqueado:{m.group(0).lower()}"
    return False, ""


def dhash_frame_bgr(frame_bgr: np.ndarray) -> int:
    """Hash perceptual 64-bit (dHash) rápido para detectar imagens/clipes visualmente repetidos."""
    if frame_bgr is None or frame_bgr.size == 0:
        return 0
    gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY) if frame_bgr.ndim == 3 else frame_bgr
    sm = cv2.resize(gray, (9, 8), interpolation=cv2.INTER_AREA)
    diff = sm[:, 1:] > sm[:, :-1]
    val = 0
    for bit in diff.flatten():
        val = (val << 1) | int(bool(bit))
    return val


def hamming_dhash(h1: int, h2: int) -> int:
    return (int(h1) ^ int(h2)).bit_count()


def dhash_clipe(mp4_path: str | Path) -> int:
    """Calcula dHash do quadro central de um clipe MP4 para deduplicação visual entre clipes e Shorts."""
    try:
        cap = cv2.VideoCapture(str(mp4_path))
        if not cap.isOpened():
            return 0
        n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        if n > 2:
            cap.set(cv2.CAP_PROP_POS_FRAMES, n // 2)
        ok, fr = cap.read()
        cap.release()
        return dhash_frame_bgr(fr) if (ok and fr is not None) else 0
    except Exception:
        return 0


_YCRCB_MIN = np.array([70, 135, 77], dtype=np.uint8)
_YCRCB_MAX = np.array([250, 173, 127], dtype=np.uint8)
_HSV1_MIN = np.array([0, 38, 70], dtype=np.uint8)
_HSV1_MAX = np.array([22, 175, 250], dtype=np.uint8)
_HSV2_MIN = np.array([170, 38, 70], dtype=np.uint8)
_HSV2_MAX = np.array([180, 175, 250], dtype=np.uint8)


def _mascara_pele_bgr(img_bgr: np.ndarray) -> np.ndarray:
    """Extrai máscara binária de pele via interseção conservadora YCrCb AND HSV."""
    ycrcb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2YCrCb)
    hsv = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV)
    mask_ycrcb = cv2.inRange(ycrcb, _YCRCB_MIN, _YCRCB_MAX)
    mask_hsv1 = cv2.inRange(hsv, _HSV1_MIN, _HSV1_MAX)
    mask_hsv2 = cv2.inRange(hsv, _HSV2_MIN, _HSV2_MAX)
    skin = cv2.bitwise_and(mask_ycrcb, cv2.bitwise_or(mask_hsv1, mask_hsv2))
    return cv2.morphologyEx(skin, cv2.MORPH_OPEN, np.ones((3, 3), dtype=np.uint8))


def _analisar_frame_bgr_interno(
    frame_bgr: np.ndarray,
    modo_estrito: bool = False,
    retornar_mascara: bool = False,
) -> tuple[bool, dict] | tuple[bool, dict, np.ndarray]:
    """
    Analisa exposição de pele fora da região do rosto (duplo espaço YCrCb + HSV + maior componente conectado).
    Protege contra nudez, biquíni, praia sugestiva e corpos expostos sem bloquear retratos/rostos normais.
    """
    if frame_bgr is None or frame_bgr.size == 0:
        res = (False, {"seguro": False, "motivo": "frame_vazio"})
        return (*res, np.zeros((1, 1), dtype=np.uint8)) if retornar_mascara else res
    fh, fw = frame_bgr.shape[:2]
    if fw < 16 or fh < 16:
        res = (False, {"seguro": False, "motivo": "frame_muito_pequeno"})
        return (*res, np.zeros((1, 1), dtype=np.uint8)) if retornar_mascara else res

    scale = min(1.0, 256.0 / float(max(fw, fh)))
    sw = max(32, int(round(fw * scale)))
    sh = max(32, int(round(fh * scale)))
    sm = cv2.resize(frame_bgr, (sw, sh), interpolation=cv2.INTER_AREA)

    skin = _mascara_pele_bgr(sm)

    total_px = float(sw * sh)
    skin_total = float(np.count_nonzero(skin)) / total_px

    # Subtrai regiões legítimas de rosto para nunca punir close-ups normais de personagens/entrevistados
    non_face = skin.copy()
    cas = _obter_face_cascade()
    n_faces = 0
    if cas is not False and cas is not None:
        try:
            gray = cv2.cvtColor(sm, cv2.COLOR_BGR2GRAY)
            faces = cas.detectMultiScale(gray, scaleFactor=1.12, minNeighbors=4, minSize=(20, 20))
            n_faces = len(faces)
            for (fx, fy, fbw, fbh) in faces:
                x0 = max(0, int(fx - fbw * 0.22))
                y0 = max(0, int(fy - fbh * 0.18))
                x1 = min(sw, int(fx + fbw * 1.22))
                y1 = min(sh, int(fy + fbh * 1.32))
                non_face[y0:y1, x0:x1] = 0
        except Exception:
            pass

    skin_non_face = float(np.count_nonzero(non_face)) / total_px
    cy0, cy1 = int(sh * 0.20), int(sh * 0.95)
    cx0, cx1 = int(sw * 0.10), int(sw * 0.90)
    center_roi = non_face[cy0:cy1, cx0:cx1]
    skin_center = float(np.count_nonzero(center_roi)) / float(max(1, center_roi.size))

    largest_blob = 0.0
    if skin_non_face > 0.06:
        n_lbl, _, stats, _ = cv2.connectedComponentsWithStats(non_face, connectivity=8)
        if n_lbl > 1:
            max_area = int(np.max(stats[1:, cv2.CC_STAT_AREA]))
            largest_blob = float(max_area) / total_px

    lim_nf = 0.19 if modo_estrito else 0.27
    lim_ct = 0.22 if modo_estrito else 0.31
    lim_bl = 0.115 if modo_estrito else 0.17
    lim_tot = 0.36 if modo_estrito else 0.44

    motivo = ""
    if skin_non_face > lim_nf:
        motivo = f"pele_exposta_alta({skin_non_face:.2f}>{lim_nf:.2f})"
    elif skin_center > lim_ct:
        motivo = f"pele_centro_alta({skin_center:.2f}>{lim_ct:.2f})"
    elif largest_blob > lim_bl:
        motivo = f"bloco_pele_grande({largest_blob:.2f}>{lim_bl:.2f})"
    elif skin_total > lim_tot:
        motivo = f"pele_total_extrema({skin_total:.2f}>{lim_tot:.2f})"

    info = {
        "seguro": not bool(motivo),
        "motivo": motivo,
        "skin_total": round(skin_total, 4),
        "skin_non_face": round(skin_non_face, 4),
        "skin_center": round(skin_center, 4),
        "largest_blob": round(largest_blob, 4),
        "n_faces": n_faces,
        "estrito": modo_estrito,
    }
    if retornar_mascara:
        return (not bool(motivo)), info, non_face
    return (not bool(motivo)), info


def _analisar_frame_bgr_seguro(frame_bgr: np.ndarray, modo_estrito: bool = False) -> tuple[bool, dict]:
    """Analisa exposição de pele com triagem rápida OpenCV e confirmação neural NudeNet ONNX."""
    ok, info = _analisar_frame_bgr_interno(frame_bgr, modo_estrito=modo_estrito, retornar_mascara=False)  # type: ignore[misc]
    if not ok:
        usou_neural, deteccoes = _detectar_regioes_nsfw_neural(frame_bgr, modo_estrito=modo_estrito)
        if usou_neural:
            if not deteccoes:
                return True, {**info, "seguro": True, "motivo": "neural_ok", "neural": True}
            top = deteccoes[0]
            return False, {
                **info,
                "seguro": False,
                "motivo": f"neural_{top['class']}({top['score']:.2f})",
                "caixas_neurais": deteccoes,
                "neural": True,
            }
    return bool(ok), info


def borrar_regioes_duvidosas_frame(
    frame_bgr: np.ndarray,
    modo_estrito: bool = False,
    prev_mask_sm: np.ndarray | None = None,
    retornar_mask_sm: bool = False,
) -> tuple[Any, ...]:
    """
    Aplica blur gaussiano cirúrgico pixel-a-pixel na ROI nativa exclusivamente sobre regiões
    confirmadas pelo detector neural NudeNet ONNX (ou OpenCV fallback) fora do rosto,
    com suporte temporal frame a frame para evitar flicker em movimento.
    Se a exposição extrema ultrapassar os limites seguros, marca `bloqueado_total=True`.
    """
    def _ret(out_f: np.ndarray, br: bool, inf: dict, m_next: np.ndarray | None = None):
        return (out_f, br, inf, m_next) if retornar_mask_sm else (out_f, br, inf)

    if frame_bgr is None or not isinstance(frame_bgr, np.ndarray) or frame_bgr.size == 0:
        return _ret(frame_bgr, False, {"seguro": False, "motivo": "frame_vazio"}, None)
    try:
        fh, fw = frame_bgr.shape[:2]
        ok, info, non_face = _analisar_frame_bgr_interno(frame_bgr, modo_estrito=modo_estrito, retornar_mascara=True)  # type: ignore[misc]
        skin_nf = float(info.get("skin_non_face", 0.0))
        sh, sw = non_face.shape[:2]
        zona_fronteira = (prev_mask_sm is not None) and (0.14 <= skin_nf <= 0.48)
        if ok and not zona_fronteira and skin_nf <= 0.48:
            return _ret(frame_bgr, False, info, None)

        usou_neural, deteccoes = _detectar_regioes_nsfw_neural(frame_bgr, modo_estrito=modo_estrito)
        mask_sm = np.zeros((sh, sw), dtype=np.uint8)
        usar_refino_pele = True

        if usou_neural:
            if not deteccoes and prev_mask_sm is None:
                return _ret(frame_bgr, False, {**info, "seguro": True, "motivo": "neural_ok", "neural": True}, None)
            if deteccoes:
                det_area = sum(
                    (d["box"][2] - d["box"][0]) * (d["box"][3] - d["box"][1]) for d in deteccoes
                ) / float(max(1, fw * fh))
                if skin_nf > 0.48 and det_area > 0.35:
                    return _ret(frame_bgr, False, {"bloqueado_total": True, **info, "caixas_neurais": deteccoes, "neural": True}, None)
                sx_r, sy_r = sw / float(max(1, fw)), sh / float(max(1, fh))
                for d in deteccoes:
                    x1, y1, x2, y2 = d["box"]
                    cx = int(round((x1 + x2) * 0.5 * sx_r))
                    cy = int(round((y1 + y2) * 0.5 * sy_r))
                    rx = max(2, int(round((x2 - x1) * 0.52 * sx_r)))
                    ry = max(2, int(round((y2 - y1) * 0.52 * sy_r)))
                    cv2.ellipse(mask_sm, (cx, cy), (rx, ry), 0, 0, 360, 255, -1)
                top = deteccoes[0]
                info = {
                    **info,
                    "seguro": False,
                    "motivo": f"neural_{top['class']}({top['score']:.2f})",
                    "caixas_neurais": deteccoes,
                    "neural": True,
                }
                if any("_COVERED" in str(d.get("class", "")) for d in deteccoes):
                    usar_refino_pele = False
        else:
            if skin_nf > 0.48:
                return _ret(frame_bgr, False, {"bloqueado_total": True, **info}, None)
            total_px = float(max(1, sw * sh))
            n_lbl, labels, stats, centroids = cv2.connectedComponentsWithStats(non_face, connectivity=8)
            min_area_rel = 0.014 if zona_fronteira else 0.020
            for lbl in range(1, n_lbl):
                area = float(stats[lbl, cv2.CC_STAT_AREA])
                bw_c = int(stats[lbl, cv2.CC_STAT_WIDTH])
                bh_c = int(stats[lbl, cv2.CC_STAT_HEIGHT])
                fill_ratio = area / float(max(1, bw_c * bh_c))
                cy = float(centroids[lbl][1])
                if area >= min_area_rel * total_px and fill_ratio >= 0.28 and (0.12 * sh <= cy <= 0.96 * sh):
                    mask_sm[labels == lbl] = 255

        # Continuidade temporal ancorada na pele atual (elimina flicker sem deixar rastro antigo)
        if prev_mask_sm is not None and prev_mask_sm.shape == (sh, sw):
            suporte_prev = cv2.bitwise_and(prev_mask_sm, non_face)
            if np.any(suporte_prev):
                prev_suave = (suporte_prev.astype(np.float32) * 0.65).astype(np.uint8)
                mask_sm = np.maximum(mask_sm, prev_suave)

        if not np.any(mask_sm):
            return _ret(frame_bgr, False, info, None)

        next_mask_sm = mask_sm.copy()
        k_ell = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        mask_work = cv2.morphologyEx(mask_sm, cv2.MORPH_CLOSE, k_ell)
        mask_work = cv2.dilate(mask_work, k_ell, iterations=1)
        mask_full = cv2.resize(mask_work, (fw, fh), interpolation=cv2.INTER_LINEAR)

        # Opera apenas na ROI estrita da máscara e refina pixel-a-pixel na resolução nativa
        ys, xs = np.nonzero(mask_full)
        if len(xs) == 0:
            return _ret(frame_bgr, False, info, None)
        sigma_f = max(1.8, min(fw, fh) * 0.004)
        pad = max(6, int(round(sigma_f * 2.0)))
        rx0 = max(0, int(xs.min()) - pad)
        ry0 = max(0, int(ys.min()) - pad)
        rx1 = min(fw, int(xs.max()) + pad + 1)
        ry1 = min(fh, int(ys.max()) + pad + 1)

        roi_orig = frame_bgr[ry0:ry1, rx0:rx1]
        mask_win = mask_full[ry0:ry1, rx0:rx1]
        if usar_refino_pele:
            skin_roi_nat = _mascara_pele_bgr(roi_orig)
            skin_roi_nat = cv2.morphologyEx(skin_roi_nat, cv2.MORPH_CLOSE, k_ell)
            mask_precisa = cv2.bitwise_and(mask_win, skin_roi_nat)
            if not np.any(mask_precisa):
                mask_precisa = mask_win
        else:
            mask_precisa = mask_win

        mask_roi = cv2.GaussianBlur(mask_precisa, (0, 0), sigmaX=sigma_f)
        # Corta cauda externa para travar contorno justo (zero vazamento já a <= 8px)
        mask_roi[mask_roi < 16] = 0
        if not np.any(mask_roi):
            return _ret(frame_bgr, False, info, None)

        sigma_blur = max(15.0, min(fw, fh) * 0.04)
        roi_blur = cv2.GaussianBlur(roi_orig, (0, 0), sigmaX=sigma_blur)
        alpha = (mask_roi.astype(np.float32) / 255.0)[:, :, None]
        roi_mix = np.clip(
            roi_orig.astype(np.float32) * (1.0 - alpha) + roi_blur.astype(np.float32) * alpha,
            0,
            255,
        ).astype(np.uint8)

        out = frame_bgr.copy()
        out[ry0:ry1, rx0:rx1] = roi_mix
        return _ret(out, True, info, next_mask_sm)
    except Exception:
        return _ret(frame_bgr, False, {"seguro": True, "motivo": ""}, None)


def verificar_imagem_segura(img_ou_path, nome_ou_url: str = "", modo_estrito: bool | None = None) -> tuple[bool, dict]:
    """Valida foto (arquivo, PIL Image ou ndarray BGR) contra nudez, biquíni, conteúdo sugestivo e gore."""
    ref_txt = f"{nome_ou_url or ''} {img_ou_path if isinstance(img_ou_path, (str, Path)) else ''}"
    eh_bad, mot_txt = eh_texto_nsfw(ref_txt)
    if eh_bad:
        return False, {"seguro": False, "motivo": mot_txt}

    estrito = _modo_estrito_ativo(modo_estrito, ref_txt)
    try:
        frame_bgr = None
        if isinstance(img_ou_path, np.ndarray):
            frame_bgr = img_ou_path
        elif isinstance(img_ou_path, Image.Image):
            arr_rgb = np.asarray(img_ou_path.convert("RGB"))
            frame_bgr = cv2.cvtColor(arr_rgb, cv2.COLOR_RGB2BGR)
        elif isinstance(img_ou_path, (str, Path)) and Path(img_ou_path).exists():
            with Image.open(img_ou_path) as im_chk:
                arr_rgb = np.asarray(im_chk.convert("RGB"))
                frame_bgr = cv2.cvtColor(arr_rgb, cv2.COLOR_RGB2BGR)
        if frame_bgr is None:
            return True, {"seguro": True, "motivo": ""}
        return _analisar_frame_bgr_seguro(frame_bgr, modo_estrito=estrito)
    except Exception:
        return True, {"seguro": True, "motivo": ""}


def validar_fluidez_clipe(mp4_path: str | Path, max_congelado_s: float = 1.10) -> tuple[bool, int, float]:
    """
    Verifica se o clipe possui trechos congelados / frames travados consecutivos (ex.: buffering/captura falha).
    Retorna (eh_fluido, max_frames_congelados, fps).
    """
    try:
        cap = cv2.VideoCapture(str(mp4_path))
        if not cap.isOpened():
            return False, 999, 30.0
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
        if fps <= 0.5 or fps > 240.0:
            fps = 30.0
        max_frames_est = int(round(fps * max_congelado_s))
        prev_g = None
        c_congelado = 0
        max_c = 0
        while True:
            ok, fr = cap.read()
            if not ok or fr is None:
                break
            g = cv2.cvtColor(cv2.resize(fr, (160, 90), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
            if prev_g is not None:
                diff = float(np.mean(cv2.absdiff(g, prev_g)))
                if diff < 0.14:
                    c_congelado += 1
                    if c_congelado > max_c:
                        max_c = c_congelado
                else:
                    c_congelado = 0
            prev_g = g
        cap.release()
        return (max_c <= max_frames_est), max_c, fps
    except Exception:
        return True, 0, 30.0


def recortar_trecho_fluido_clipe(
    mp4_path: str | Path,
    saida_path: str | Path | None = None,
    max_congelado_s: float = 1.10,
    duracao_min: float = 2.2,
) -> tuple[Path | None, dict]:
    """
    Encontra o maior trecho contínuo em movimento real dentro de um clipe com pausas congeladas
    e recorta esse segmento limpo com FFmpeg em vez de descartar o arquivo inteiro.
    """
    p = Path(mp4_path)
    if not p.exists() or p.stat().st_size < 4096:
        return None, {"recortado": False, "motivo": "arquivo_invalido"}

    cap = None
    try:
        cap = cv2.VideoCapture(str(p))
        if not cap.isOpened():
            return None, {"recortado": False, "motivo": "erro_leitura_video"}
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
        if fps <= 0.5 or fps > 240.0:
            fps = 30.0
        max_frames_est = max(4, int(round(fps * max_congelado_s)))

        prev_g = None
        diffs: list[float] = []
        while True:
            ok, fr = cap.read()
            if not ok or fr is None:
                break
            g = cv2.cvtColor(cv2.resize(fr, (160, 90), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
            if prev_g is not None:
                diffs.append(float(np.mean(cv2.absdiff(g, prev_g))))
            prev_g = g
        cap.release()
        cap = None
    except Exception as err:
        return None, {"recortado": False, "motivo": f"erro_analise:{err}"}
    finally:
        if cap is not None:
            try:
                cap.release()
            except Exception:
                pass

    n_diffs = len(diffs)
    if n_diffs < max(10, int(round(fps * duracao_min))):
        return None, {"recortado": False, "motivo": "trecho_fluido_insuficiente", "duracao_max": round(n_diffs / max(1.0, fps), 2)}

    # Identifica blocos máximos contínuos sem congelamento > max_frames_est
    static_flags = [d < 0.14 for d in diffs]
    intervalos: list[tuple[int, int]] = []
    cur_start: int | None = None
    c_congelado = 0
    freeze_start = 0

    for i, eh_est in enumerate(static_flags):
        if eh_est:
            if c_congelado == 0:
                freeze_start = i
            c_congelado += 1
            if c_congelado > max_frames_est and cur_start is not None:
                fim_val = freeze_start
                if fim_val > cur_start:
                    intervalos.append((cur_start, fim_val))
                cur_start = None
        else:
            c_congelado = 0
            if cur_start is None:
                cur_start = i

    if cur_start is not None:
        fim_val = n_diffs if c_congelado <= max_frames_est else freeze_start
        if fim_val > cur_start:
            intervalos.append((cur_start, fim_val))

    melhor_ini, melhor_fim, melhor_dur = 0.0, 0.0, 0.0
    for f0, f1 in intervalos:
        while f0 < f1 and static_flags[f0]:
            f0 += 1
        while f1 > f0 and static_flags[f1 - 1]:
            f1 -= 1
        dur_int = (f1 - f0) / fps
        if dur_int > melhor_dur:
            melhor_dur = dur_int
            melhor_ini = f0 / fps
            melhor_fim = f1 / fps

    if melhor_dur < float(duracao_min):
        return None, {"recortado": False, "motivo": "trecho_fluido_insuficiente", "duracao_max": round(melhor_dur, 2)}

    import shutil
    try:
        import imageio_ffmpeg
        ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        ffmpeg_exe = shutil.which("ffmpeg") or "ffmpeg"

    out_p = Path(saida_path) if saida_path else p.with_name(f"{p.stem}_fluido.mp4")
    same_target = False
    try:
        same_target = out_p.resolve() == p.resolve()
    except Exception:
        same_target = str(out_p) == str(p)
    work_out = out_p.with_name(f"{out_p.stem}.fluido{out_p.suffix}") if same_target else out_p

    creation = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    cmd = [
        ffmpeg_exe, "-y", "-loglevel", "error",
        "-ss", f"{melhor_ini:.3f}",
        "-i", str(p),
        "-t", f"{melhor_dur:.3f}",
        "-an",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        str(work_out),
    ]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60, creationflags=creation)
        if r.returncode != 0 or not work_out.exists() or work_out.stat().st_size < 4096:
            return None, {"recortado": False, "motivo": f"ffmpeg_fluido_falhou:{(r.stderr or '')[:120]}"}
        if same_target:
            os.replace(work_out, out_p)
        return out_p, {
            "recortado": True,
            "inicio": round(melhor_ini, 2),
            "fim": round(melhor_fim, 2),
            "duracao": round(melhor_dur, 2),
        }
    except Exception as err:
        return None, {"recortado": False, "motivo": f"ffmpeg_fluido_exc:{err}"}
    finally:
        if same_target and work_out.exists():
            try:
                work_out.unlink(missing_ok=True)
            except Exception:
                pass


def verificar_clipe_seguro(
    mp4_path: str | Path,
    titulo: str = "",
    url: str = "",
    modo_estrito: bool | None = None,
    n_amostras: int = 7,
) -> tuple[bool, dict]:
    """Escaneia título/URL + múltiplos quadros distribuídos de um clipe MP4 contra nudez/biquíni/cenas sugestivas."""
    ref_txt = f"{titulo or ''} {url or ''} {mp4_path}"
    eh_bad, mot_txt = eh_texto_nsfw(ref_txt)
    if eh_bad:
        return False, {"seguro": False, "motivo": mot_txt}

    p = Path(mp4_path)
    if not p.exists() or p.stat().st_size < 4096:
        return False, {"seguro": False, "motivo": "arquivo_invalido"}

    estrito = _modo_estrito_ativo(modo_estrito, ref_txt)
    cap = None
    try:
        cap = cv2.VideoCapture(str(p))
        if not cap.isOpened():
            return False, {"seguro": False, "motivo": "erro_leitura_video"}
        total_f = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        if total_f <= 0:
            ok, fr = cap.read()
            if not ok or fr is None:
                return False, {"seguro": False, "motivo": "video_sem_quadros"}
            return _analisar_frame_bgr_seguro(fr, modo_estrito=estrito)
        n_samp = max(3, min(11, int(n_amostras)))
        fracs = np.linspace(0.08, 0.92, n_samp)
        for frac in fracs:
            fi = min(total_f - 1, max(0, int(total_f * float(frac))))
            cap.set(cv2.CAP_PROP_POS_FRAMES, fi)
            ok, fr = cap.read()
            if not ok or fr is None:
                continue
            ok_f, info_f = _analisar_frame_bgr_seguro(fr, modo_estrito=estrito)
            if not ok_f:
                info_f["frame_rejeitado"] = fi
                return False, info_f
        return True, {"seguro": True, "amostras": n_samp, "estrito": estrito}
    except Exception:
        return True, {"seguro": True}
    finally:
        if cap is not None:
            cap.release()


def recortar_clipe_seguro(
    mp4_path: str | Path,
    saida_path: str | Path | None = None,
    titulo: str = "",
    url: str = "",
    modo_estrito: bool | None = None,
    duracao_min: float = 2.2,
    duracao_max: float = 8.0,
    fps_amostra: float = 1.0,
) -> tuple[Path | None, dict]:
    """
    Escaneia o vídeo quadro a quadro por amostragem (`fps_amostra`) contra conteúdo impróprio
    (Anti-NSFW) e telas sólidas/pretas/estáticas, extraindo o melhor trecho contínuo 100% seguro.
    """
    ref_txt = f"{titulo or ''} {url or ''} {mp4_path}"
    eh_bad, mot_txt = eh_texto_nsfw(ref_txt)
    if eh_bad:
        return None, {"recortado": False, "motivo": mot_txt}

    p = Path(mp4_path)
    if not p.exists() or p.stat().st_size < 4096:
        return None, {"recortado": False, "motivo": "arquivo_invalido"}

    estrito = _modo_estrito_ativo(modo_estrito, ref_txt)
    cap = None
    try:
        cap = cv2.VideoCapture(str(p))
        if not cap.isOpened():
            return None, {"recortado": False, "motivo": "erro_leitura_video"}

        fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
        if fps <= 0.5 or fps > 240.0:
            fps = 30.0
        total_f = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        if total_f <= 0:
            return None, {"recortado": False, "motivo": "video_sem_quadros"}

        dur_tot = total_f / fps
        d_min = max(0.5, float(duracao_min))
        d_max = max(d_min, float(duracao_max))
        if dur_tot < d_min:
            return None, {"recortado": False, "motivo": "duracao_insuficiente"}

        # Checagem de fluidez ativa: tolera pausas curtas e documentais
        ok_fl, max_c, _ = validar_fluidez_clipe(p, max_congelado_s=1.10)
        if not ok_fl:
            return None, {"recortado": False, "motivo": "video_congelado_travado"}

        step_s = 1.0 / max(0.25, float(fps_amostra))
        t_samples: list[float] = []
        t_cur = 0.0
        while t_cur < max(0.05, dur_tot - 0.05):
            t_samples.append(t_cur)
            t_cur += step_s
        if not t_samples:
            t_samples = [0.0]

        n_samp = len(t_samples)
        good_flags = [False] * n_samp
        nsfw_flags = [False] * n_samp
        scores = [0.0] * n_samp

        for i, t_s in enumerate(t_samples):
            fi = min(total_f - 1, max(0, int(round(t_s * fps))))
            cap.set(cv2.CAP_PROP_POS_FRAMES, fi)
            ok, fr = cap.read()
            if not ok or fr is None:
                continue

            gray_sm = cv2.cvtColor(cv2.resize(fr, (160, 90), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
            mean_g = float(np.mean(gray_sm))
            std_g = float(np.std(gray_sm))
            eh_solido = (mean_g < 12.0) or (mean_g > 245.0) or (std_g < 6.0)

            ok_nsfw, _ = _analisar_frame_bgr_seguro(fr, modo_estrito=estrito)
            if not ok_nsfw:
                nsfw_flags[i] = True
                good_flags[i] = False
                continue

            if eh_solido:
                good_flags[i] = False
                continue

            lap_var = float(cv2.Laplacian(gray_sm, cv2.CV_64F).var())
            good_flags[i] = True
            scores[i] = min(100.0, lap_var * 0.05 + std_g * 0.5)
    except Exception as err:
        return None, {"recortado": False, "motivo": f"erro_analise:{err}"}
    finally:
        if cap is not None:
            cap.release()

    # Margem de segurança ao redor de qualquer segundo bloqueado por NSFW
    safe_flags = list(good_flags)
    for i, bad_nsfw in enumerate(nsfw_flags):
        if bad_nsfw:
            if i - 1 >= 0:
                safe_flags[i - 1] = False
            if i + 1 < n_samp:
                safe_flags[i + 1] = False

    candidatos: list[tuple[float, float, float, float]] = []  # (dur_util, avg_score, ini_s, dur_cut)
    idx = 0
    while idx < n_samp:
        if not safe_flags[idx]:
            idx += 1
            continue
        i0 = idx
        while idx < n_samp and safe_flags[idx]:
            idx += 1
        i1 = idx - 1

        t_ini = t_samples[i0]
        t_fim = min(dur_tot, t_samples[i1] + step_s)
        if i0 > 0:
            t_ini += 0.3
        if i1 < n_samp - 1:
            t_fim -= 0.3

        dur_seg = t_fim - t_ini
        if dur_seg < d_min:
            continue

        if dur_seg > d_max:
            win_k = max(1, int(round(d_max / step_s)))
            span_scores = scores[i0 : i1 + 1]
            if len(span_scores) > win_k:
                best_j = max(
                    range(len(span_scores) - win_k + 1),
                    key=lambda j: sum(span_scores[j : j + win_k]) / float(win_k),
                )
                cut_ini = max(t_ini, t_samples[i0 + best_j])
                cut_dur = min(d_max, t_fim - cut_ini)
                avg_sc = sum(span_scores[best_j : best_j + win_k]) / float(win_k)
            else:
                cut_ini = t_ini
                cut_dur = d_max
                avg_sc = sum(span_scores) / float(max(1, len(span_scores)))
        else:
            cut_ini = t_ini
            cut_dur = dur_seg
            avg_sc = sum(scores[i0 : i1 + 1]) / float(max(1, i1 - i0 + 1))

        if cut_dur >= d_min:
            candidatos.append((cut_dur, avg_sc, cut_ini, cut_dur))

    if not candidatos:
        return None, {"recortado": False, "motivo": "sem_trecho_seguro"}

    _, best_sc, seg_ini, seg_dur = max(candidatos, key=lambda x: (round(x[0], 2), x[1]))

    import shutil
    try:
        import imageio_ffmpeg
        ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        ffmpeg_exe = shutil.which("ffmpeg") or "ffmpeg"

    out_p = Path(saida_path) if saida_path else p.with_name(f"{p.stem}_safe.mp4")
    same_target = False
    try:
        same_target = out_p.resolve() == p.resolve()
    except Exception:
        same_target = str(out_p) == str(p)
    work_out = out_p.with_name(f"{out_p.stem}_tmp{out_p.suffix}") if same_target else out_p

    creation = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    try:
        from robots import hw_accel as _HWA_MS
        _enc_ms = _HWA_MS.args_encoder_rapido(ffmpeg_exe, qualidade=19)
    except Exception:
        _enc_ms = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p"]
    cmd = [
        ffmpeg_exe, "-y", "-loglevel", "error",
        "-ss", f"{seg_ini:.3f}",
        "-i", str(p),
        "-t", f"{seg_dur:.3f}",
        *_enc_ms,
        "-c:a", "aac", "-movflags", "+faststart",
        str(work_out),
    ]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60, creationflags=creation)
        if (r.returncode != 0 or not work_out.exists() or work_out.stat().st_size < 4096) and "h264_qsv" in _enc_ms:
            cmd_cpu = [
                ffmpeg_exe, "-y", "-loglevel", "error",
                "-ss", f"{seg_ini:.3f}", "-i", str(p), "-t", f"{seg_dur:.3f}",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-movflags", "+faststart",
                str(work_out),
            ]
            r = subprocess.run(cmd_cpu, capture_output=True, text=True, timeout=60, creationflags=creation)
        if r.returncode != 0 or not work_out.exists() or work_out.stat().st_size < 4096:
            return None, {"recortado": False, "motivo": f"ffmpeg_recorte_falhou:{(r.stderr or '')[:120]}"}
        if same_target:
            os.replace(work_out, out_p)
        return out_p, {
            "recortado": True,
            "inicio": round(seg_ini, 2),
            "fim": round(seg_ini + seg_dur, 2),
            "duracao": round(seg_dur, 2),
            "score": round(best_sc, 2),
        }
    except Exception as err:
        return None, {"recortado": False, "motivo": f"ffmpeg_exc:{err}"}
    finally:
        if same_target and work_out.exists():
            try:
                work_out.unlink(missing_ok=True)
            except Exception:
                pass


def sanitizar_clipe_com_blur_localizado(
    mp4_path: str | Path,
    saida_path: str | Path | None = None,
    titulo: str = "",
    url: str = "",
    modo_estrito: bool | None = None,
    duracao_max: float = 8.0,
) -> tuple[Path | None, dict]:
    """
    Fallback secundário após o auto-corte: percorre o clipe quadro a quadro aplicando blur
    exclusivamente sobre regiões pontuais duvidosas. Aborta se houver exposição extrema (> 48%)
    em mais de 20% dos quadros.
    """
    ref_txt = f"{titulo or ''} {url or ''} {mp4_path}"
    eh_bad, mot_txt = eh_texto_nsfw(ref_txt)
    if eh_bad:
        return None, {"sanitizado": False, "motivo": mot_txt}

    p = Path(mp4_path)
    if not p.exists() or p.stat().st_size < 4096:
        return None, {"sanitizado": False, "motivo": "arquivo_invalido"}

    estrito = _modo_estrito_ativo(modo_estrito, ref_txt)
    cap = None
    proc = None
    out_p = Path(saida_path) if saida_path else p.with_name(f"{p.stem}_blur_safe.mp4")
    try:
        same_target = out_p.resolve() == p.resolve()
    except Exception:
        same_target = str(out_p) == str(p)
    work_out = out_p.with_name(f"{out_p.stem}_btmp{out_p.suffix}") if same_target else out_p

    import shutil
    try:
        import imageio_ffmpeg
        ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        ffmpeg_exe = shutil.which("ffmpeg") or "ffmpeg"

    try:
        cap = cv2.VideoCapture(str(p))
        if not cap.isOpened():
            return None, {"sanitizado": False, "motivo": "erro_leitura_video"}

        fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
        if fps <= 0.5 or fps > 240.0:
            fps = 30.0
        fw = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
        fh = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
        if fw < 16 or fh < 16:
            return None, {"sanitizado": False, "motivo": "video_sem_quadros"}

        max_frames = max(1, int(round(max(0.5, float(duracao_max)) * fps)))
        creation = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        try:
            from robots import hw_accel as _HWA_MS2
            _enc_ms2 = _HWA_MS2.args_encoder_rapido(ffmpeg_exe, qualidade=19)
            _feeder_cls = _HWA_MS2.AsyncPipeFeeder
        except Exception:
            _enc_ms2 = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p"]
            _feeder_cls = None
        _usar_yuv_ms = bool(_feeder_cls is not None and (fw % 2 == 0) and (fh % 2 == 0))
        _in_pix_ms = "yuv420p" if _usar_yuv_ms else "bgr24"
        cmd = [
            ffmpeg_exe, "-y", "-loglevel", "error",
            "-f", "rawvideo", "-pix_fmt", _in_pix_ms,
            "-s", f"{fw}x{fh}", "-r", f"{fps:.3f}", "-i", "-",
            "-i", str(p),
            "-map", "0:v:0", "-map", "1:a?",
            *_enc_ms2,
            "-c:a", "aac", "-shortest", "-movflags", "+faststart",
            str(work_out),
        ]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=creation)
        feeder = _feeder_cls(proc.stdin, max_queue=8, convert_yuv420=_usar_yuv_ms) if (_feeder_cls is not None and proc.stdin is not None) else None

        n_tot = 0
        n_blur = 0
        n_bloq = 0
        prev_mask_sm = None
        limpos_seguidos = 0
        while n_tot < max_frames:
            ok, fr = cap.read()
            if not ok or fr is None:
                break
            if fr.shape[1] != fw or fr.shape[0] != fh:
                fr = cv2.resize(fr, (fw, fh), interpolation=cv2.INTER_LINEAR)
            out_fr, borrou, info_f, next_m = borrar_regioes_duvidosas_frame(
                fr, modo_estrito=estrito, prev_mask_sm=prev_mask_sm, retornar_mask_sm=True,
            )
            n_tot += 1
            if info_f.get("bloqueado_total"):
                n_bloq += 1
                prev_mask_sm = None
                limpos_seguidos = 0
            elif borrou or next_m is not None:
                n_blur += 1 if borrou else 0
                prev_mask_sm = next_m
                limpos_seguidos = 0
            else:
                limpos_seguidos += 1
                if limpos_seguidos >= 2:
                    prev_mask_sm = None
            if feeder is not None:
                feeder.write(out_fr)
            elif proc.stdin is not None:
                proc.stdin.write(np.ascontiguousarray(out_fr, dtype=np.uint8).tobytes())

        if feeder is not None:
            feeder.close()
        elif proc.stdin is not None:
            try:
                proc.stdin.close()
            except Exception:
                pass
        _, err = proc.communicate(timeout=60)
        cap.release()
        cap = None

        if n_tot == 0 or (n_bloq > 0.20 * n_tot):
            work_out.unlink(missing_ok=True)
            return None, {"sanitizado": False, "motivo": "exposicao_extrema", "frames_bloqueados": n_bloq, "total_frames": n_tot}
        if proc.returncode != 0 or not work_out.exists() or work_out.stat().st_size < 4096:
            work_out.unlink(missing_ok=True)
            return None, {"sanitizado": False, "motivo": f"ffmpeg_blur_falhou:{err.decode('utf-8', 'replace')[:120]}"}

        if same_target:
            os.replace(work_out, out_p)
        return out_p, {"sanitizado": True, "frames_borrados": n_blur, "total_frames": n_tot}
    except Exception as err:
        return None, {"sanitizado": False, "motivo": f"blur_exc:{err}"}
    finally:
        if cap is not None:
            try:
                cap.release()
            except Exception:
                pass
        if proc is not None and proc.poll() is None:
            try:
                proc.kill()
            except Exception:
                pass
        if same_target and work_out.exists():
            try:
                work_out.unlink(missing_ok=True)
            except Exception:
                pass


def validar_imagem_semantica_clip(img_path, texto_ref: str, min_score: float = 0.16) -> tuple[bool, float]:
    return True, 1.0


def verificar_marca_dagua_ocr(img_path) -> tuple[bool, str]:
    return True, ""


def filtrar_fotos_seguras(fotos: list[dict], modo_estrito: bool | None = None) -> list[dict]:
    """Filtra lista de fotos removendo qualquer imagem com risco de nudez, biquíni, conteúdo sugestivo ou gore."""
    seguras: list[dict] = []
    for item in (fotos or []):
        if isinstance(item, dict):
            arq = item.get("arquivo") or item.get("path") or ""
            ref = f"{item.get('url', '')} {item.get('title', '')} {item.get('legenda', '')} {item.get('query_origem', '')}"
            ok, _ = verificar_imagem_segura(arq, ref, modo_estrito=modo_estrito)
            if ok:
                seguras.append(item)
        else:
            ok, _ = verificar_imagem_segura(item, str(item), modo_estrito=modo_estrito)
            if ok:
                seguras.append(item)
    return seguras


def _recuperar_clipe_seguro(
    arq: str | Path,
    tit: str = "",
    url: str = "",
    modo_estrito: bool | None = None,
) -> Path | None:
    """Tenta recuperar clipe por auto-corte seguro e, se restar dúvida localizada, usa blur pontual."""
    nome = Path(str(arq)).name
    novo_p, info_cut = recortar_clipe_seguro(arq, titulo=tit, url=url, modo_estrito=modo_estrito)
    if novo_p is not None and novo_p.exists():
        print(
            f"> [midia-segura] ✂️ Auto-corte seguro em {nome}: "
            f"{info_cut.get('inicio')}s–{info_cut.get('fim')}s ({info_cut.get('duracao')}s)",
            flush=True,
        )
        return novo_p
    blur_p, info_blur = sanitizar_clipe_com_blur_localizado(arq, titulo=tit, url=url, modo_estrito=modo_estrito)
    if blur_p is not None and blur_p.exists():
        print(
            f"> [midia-segura] 🔍 Blur localizado aplicado em {info_blur.get('frames_borrados', 0)} "
            f"frames de {nome}",
            flush=True,
        )
        return blur_p
    return None


def filtrar_clipes_seguros(clipes: list[dict], modo_estrito: bool | None = None) -> list[dict]:
    """
    Filtra lista de clipes MP4 contra risco NSFW/gore e tenta recuperar clipes parcialmente
    comprometidos via `recortar_clipe_seguro` ou `sanitizar_clipe_com_blur_localizado`.
    """
    _motivos_fatais = ("arquivo_invalido", "erro_leitura_video", "video_sem_quadros")
    seguros: list[dict] = []
    for item in (clipes or []):
        if isinstance(item, dict):
            arq = item.get("arquivo") or item.get("path") or ""
            tit = f"{item.get('title', '')} {item.get('legenda', '')} {item.get('query_origem', '')}"
            url = str(item.get("url") or item.get("source") or "")
            ok, info = verificar_clipe_seguro(arq, titulo=tit, url=url, modo_estrito=modo_estrito)
            if ok:
                seguros.append(item)
                continue
            mot = str(info.get("motivo") or "")
            if mot not in _motivos_fatais and not mot.startswith("termo_bloqueado:"):
                rec_p = _recuperar_clipe_seguro(arq, tit=tit, url=url, modo_estrito=modo_estrito)
                if rec_p is not None:
                    item_ok = dict(item)
                    if "arquivo" in item_ok or "path" not in item_ok:
                        item_ok["arquivo"] = str(rec_p)
                    else:
                        item_ok["path"] = str(rec_p)
                    seguros.append(item_ok)
        else:
            ok, info = verificar_clipe_seguro(item, modo_estrito=modo_estrito)
            if ok:
                seguros.append(item)
                continue
            mot = str(info.get("motivo") or "")
            if mot not in _motivos_fatais and not mot.startswith("termo_bloqueado:"):
                rec_p = _recuperar_clipe_seguro(item, modo_estrito=modo_estrito)
                if rec_p is not None:
                    seguros.append(str(rec_p))
    return seguros


def _sanitizar_texto_card(texto: str) -> str:
    """Normaliza UTF-8 (NFC) e remove emojis/símbolos sem glifo na fonte Pillow para nunca desenhar quadrados □."""
    import unicodedata
    s = unicodedata.normalize("NFC", str(texto or ""))
    # Remove variation selectors, zero-width joiners e caracteres fora do BMP (emojis/bandeiras)
    limpos: list[str] = []
    for ch in s:
        cp = ord(ch)
        if cp > 0xFFFF or cp in (0xFE0E, 0xFE0F, 0x200D, 0x200B, 0x200C):
            limpos.append(" ")
            continue
        cat = unicodedata.category(ch)
        if cat in ("So", "Cs", "Co", "Cf"):
            limpos.append(" ")
            continue
        limpos.append(ch)
    out = "".join(limpos)
    out = re.sub(r"\s+([,.;:!?])", r"\1", out)
    out = re.sub(r"\s+", " ", out).strip()
    return out


def _desenhar_card_social_pillow(
    plataforma: str,
    autor: str,
    subtitulo: str,
    texto: str,
    saida_png: Path,
) -> Path | None:
    """Desenha card visual estilo X ou Reddit em 16:9 (960x540) direto em memória com Pillow (~20ms)."""
    try:
        autor = _sanitizar_texto_card(autor)
        subtitulo = _sanitizar_texto_card(subtitulo)
        texto = _sanitizar_texto_card(texto)
        W, H = 960, 540
        bg = (15, 20, 25) if plataforma == "x" else (26, 26, 27)
        card_bg = (21, 28, 36) if plataforma == "x" else (32, 33, 36)
        borda = (47, 56, 66) if plataforma == "x" else (58, 60, 64)
        acento = (29, 155, 240) if plataforma == "x" else (255, 69, 0)
        badge_txt = "X  POST" if plataforma == "x" else "reddit"

        img = Image.new("RGB", (W, H), bg)
        d = ImageDraw.Draw(img)
        pad = 36
        d.rounded_rectangle((pad, pad, W - pad, H - pad), radius=22, fill=card_bg, outline=borda, width=2)

        f_tit = _get_font_ms(None, 27, bold=True)
        f_sub = _get_font_ms(None, 20, bold=False)
        f_body = _get_font_ms(None, 31, bold=False)
        f_badge = _get_font_ms(None, 20, bold=True)
        f_foot = _get_font_ms(None, 18, bold=True)

        # Cabeçalho: avatar circular + autor + subtítulo + badge da plataforma (margem segura interna)
        hx = pad + 28
        hy = pad + 26
        d.ellipse((hx, hy, hx + 58, hy + 58), fill=acento)
        letra = (re.sub(r"[^A-Za-z0-9]", "", autor or "")[:1] or "X").upper()
        bb_l = d.textbbox((0, 0), letra, font=f_tit)
        d.text((hx + (58 - (bb_l[2] - bb_l[0])) // 2, hy + (58 - (bb_l[3] - bb_l[1])) // 2 - 4), letra, font=f_tit, fill=(255, 255, 255))

        bw = int(d.textlength(badge_txt, font=f_badge))
        bx1 = W - pad - 28 - (bw + 34)
        d.rounded_rectangle((bx1, hy + 8, W - pad - 28, hy + 46), radius=14, fill=acento)
        d.text((bx1 + 17, hy + 15), badge_txt, font=f_badge, fill=(255, 255, 255))

        max_aut_w = max(180, bx1 - (hx + 76) - 16)
        aut_clean = re.sub(r"\s+", " ", str(autor or "")).strip()
        while len(aut_clean) > 6 and d.textlength(aut_clean, font=f_tit) > max_aut_w:
            aut_clean = aut_clean.rsplit(" ", 1)[0] if " " in aut_clean else aut_clean[:-1]
        d.text((hx + 74, hy + 2), aut_clean, font=f_tit, fill=(245, 247, 250))
        d.text((hx + 74, hy + 36), subtitulo[:42], font=f_sub, fill=(140, 154, 168))

        # Linha divisória sutil
        div_y = hy + 78
        d.line([(hx, div_y), (W - pad - 28, div_y)], fill=borda, width=1)

        # Quebra de linhas do texto principal centralizado verticalmente na área útil
        max_txt_w = (W - 2 * pad) - 56
        palavras = re.sub(r"\s+", " ", str(texto or "")).strip()[:240].split()
        linhas: list[str] = []
        atual = ""
        for p in palavras:
            cand = f"{atual} {p}".strip()
            if d.textlength(cand, font=f_body) <= max_txt_w:
                atual = cand
            else:
                if atual:
                    linhas.append(atual)
                atual = p
        if atual:
            linhas.append(atual)
        linhas = linhas[:5]

        foot_y = H - pad - 48
        d.line([(hx, foot_y - 12), (W - pad - 28, foot_y - 12)], fill=borda, width=1)
        area_top = div_y + 18
        area_bot = foot_y - 24
        lh = 44
        bloco_h = len(linhas) * lh
        y = area_top + max(0, (area_bot - area_top - bloco_h) // 2)
        for ln in linhas:
            d.text((hx, y), ln, font=f_body, fill=(238, 242, 247))
            y += lh

        # Rodapé discreto da plataforma
        rod_txt = "X  •  PUBLIC POST" if plataforma == "x" else "r/trending  •  COMMUNITY THREAD"
        d.text((hx, foot_y), rod_txt, font=f_foot, fill=(125, 140, 156))

        saida_png.parent.mkdir(parents=True, exist_ok=True)
        img.save(saida_png, "PNG")
        return saida_png
    except Exception:
        return None


def coletar_provas_sociais(
    termo: str,
    pasta_base: Path,
    radar_cruzado: dict | None = None,
    consultas_extras: list[str] | None = None,
    ffmpeg_exe: str = "",
    max_prints: int = 2,
    **kwargs,
) -> dict:
    """Coleta leve (HTTP/RSS sem navegador) + renderização rápida em Pillow para cards do Reddit e X."""
    pasta_prints = Path(pasta_base) / "provas_sociais"
    pasta_prints.mkdir(parents=True, exist_ok=True)
    prints_rd: list[str] = []
    prints_x: list[str] = []
    detalhes: list[dict] = []

    ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36"
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    _l_soc = str(os.environ.get("VIDEO_MAKER_LANG") or "pt-BR").split("-")[0].lower()
    _sub_rd = {"pt": "Reddit • em alta", "en": "Reddit • trending", "de": "Reddit • im Trend", "es": "Reddit • tendencia", "fr": "Reddit • tendance"}.get(_l_soc, "Reddit • trending")
    _sub_x = {"pt": "@x • repercussão", "en": "@x • trending", "de": "@x • im Trend", "es": "@x • tendencia", "fr": "@x • tendance"}.get(_l_soc, "@x • trending")

    # 1. Reddit via RSS leve (timeout 6s) + busca leve em texto se RSS vazio
    try:
        q = urllib.parse.quote_plus(str(termo or "").strip())
        url_rd = f"https://www.reddit.com/search.rss?q={q}&sort=top&t=month&limit={max_prints + 2}"
        r = subprocess.run(
            ["curl.exe", "-sL", "--max-time", "6", "-A", ua, url_rd],
            capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=flags, timeout=8,
        )
        if r.returncode == 0 and "<?xml" in r.stdout[:120]:
            root = ET.fromstring(r.stdout)
            ns = {"a": "http://www.w3.org/2005/Atom"}
            for i, entry in enumerate(root.findall("a:entry", ns)[:max_prints]):
                tit = (entry.findtext("a:title", "", ns) or "").strip()
                aut = (entry.findtext("a:author/a:name", "", ns) or "u/redditor").strip()
                link_el = entry.find("a:link", ns)
                href = link_el.attrib.get("href", "") if link_el is not None else ""
                if tit:
                    out = pasta_prints / f"reddit_{i}.png"
                    if _desenhar_card_social_pillow("reddit", aut, _sub_rd, tit, out):
                        prints_rd.append(str(out))
                        detalhes.append({"url": href, "subreddit": aut})
    except Exception:
        pass

    # 2. Busca web leve (DDGS text, sem navegador) para X e complemento Reddit quando RSS não retornar
    #    VIDEO_MAKER_SEM_BING=1: pula a busca DDGS text por completo. O
    #    backend "auto" do ddgs inclui mojeek, wikipedia, yahoo, duckduckgo
    #    e startpage — cada um aciona uma aprovação de rede que pausa o
    #    processo nesta VM. Os cards sociais são complemento opcional; os
    #    prints via RSS (etapa 1) já foram coletados acima.
    if os.environ.get("VIDEO_MAKER_SEM_BING", "").strip() == "1":
        return {"prints_x": prints_x, "prints_reddit": prints_rd, "videos_x": [], "detalhes": detalhes}
    try:
        try:
            from ddgs import DDGS
        except ImportError:
            from duckduckgo_search import DDGS
        termo_limpo = " ".join(str(termo or "").split()[:5])
        with DDGS() as ddgs:
            if not prints_rd:
                try:
                    res_rd = list(ddgs.text(f"{termo_limpo} reddit", max_results=max_prints + 2))
                except Exception:
                    res_rd = []
                for i, it in enumerate(res_rd[:max_prints]):
                    tit = re.sub(r"^r/\w+\s+on\s+Reddit:\s*", "", str(it.get("title") or "").strip(), flags=re.I)
                    body = re.sub(r"\d+(?:\.\d+)?[MK]?\s+subscribers\s+in\s+the\s+\w+\s+community\.?.*$", "", str(it.get("body") or tit).strip(), flags=re.I).strip()
                    href = str(it.get("href") or "").strip()
                    m_sub = re.search(r"reddit\.com/(r/[A-Za-z0-9_]+)", href, re.I)
                    aut_rd = m_sub.group(1) if m_sub else "r/trending"
                    if tit:
                        out = pasta_prints / f"reddit_{i}.png"
                        txt_raw = f"{tit} — {body}" if (body and body.lower() not in tit.lower()) else tit
                        txt_rd = (txt_raw[:205].rsplit(" ", 1)[0] + "...") if len(txt_raw) > 205 else txt_raw
                        if _desenhar_card_social_pillow("reddit", aut_rd, _sub_rd, txt_rd, out):
                            prints_rd.append(str(out))
                            detalhes.append({"url": href, "subreddit": "Reddit"})
            try:
                res_x = list(ddgs.text(f"{termo_limpo} twitter x.com", max_results=max_prints + 2))
            except Exception:
                res_x = []
            for i, it in enumerate(res_x[:max_prints]):
                tit = str(it.get("title") or "").strip()
                body = str(it.get("body") or tit).strip()
                href = str(it.get("href") or "").strip()
                if body:
                    out = pasta_prints / f"x_{i}.png"
                    autor = tit.split(" on X")[0].split(" - ")[0][:28] or "X Trending"
                    if _desenhar_card_social_pillow("x", autor, _sub_x, body[:220], out):
                        prints_x.append(str(out))
                        detalhes.append({"url": href, "handle": autor})
    except Exception:
        pass

    return {"prints_x": prints_x, "prints_reddit": prints_rd, "videos_x": [], "detalhes": detalhes}


def coletar_clipes_gameplay_seguros(*args, **kwargs) -> list[dict]:
    return []


def capturar_prints_sites_tema(*args, **kwargs) -> list[dict]:
    return []


def garantir_materiais_campanha(*args, **kwargs) -> dict:
    return {"fotos": [], "clipes": [], "prints_x": [], "prints_reddit": [], "videos_x": []}

_THUMB_TXT_MS: dict[str, dict[str, str]] = {
    "badge_urgente": {"pt": "URGENTE", "en": "BREAKING NOW", "es": "URGENTE", "fr": "ALERTE INFO", "de": "EILMELDUNG", "it": "URGENTE"},
    "badge_noticia": {"pt": "NOTÍCIA DE HOJE", "en": "TODAY'S NEWS", "es": "HOY EN REDES", "fr": "ACTU DU JOUR", "de": "AKTUELL", "it": "NOTIZIA"},
    "badge_doc": {"pt": "DOCUMENTÁRIO", "en": "DOCUMENTARY", "es": "DOCUMENTAL", "fr": "DOCUMENTAIRE", "de": "DOKU", "it": "DOCUMENTARIO"},
    "badge_verdade": {"pt": "A VERDADE", "en": "THE TRUTH", "es": "LA VERDAD", "fr": "LA VÉRITÉ", "de": "DIE WAHRHEIT", "it": "LA VERITÀ"},
    "badge_segredo": {"pt": "O QUE NINGUÉM VIU", "en": "HIDDEN TRUTH", "es": "LO QUE OCULTAN", "fr": "CE QU'ON CACHE", "de": "GEHEIMNIS", "it": "SEGRETO"},
    "parte_curta": {"pt": "PARTE {n}/{t}", "en": "PART {n}/{t}", "es": "PARTE {n}/{t}", "fr": "PARTIE {n}/{t}", "de": "TEIL {n}/{t}", "it": "PARTE {n}/{t}"},
    "selo_docs": {"pt": "DOCS\nRAROS", "en": "RARE\nFILES", "es": "DATOS\nCLAVE", "fr": "DOSSIER\nRARE", "de": "GEHEIM\nAKTEN", "it": "FILE\nRARI"},
    "selo_dado": {"pt": "DADO\nREAL", "en": "KEY\nFACT", "es": "DATO\nREAL", "fr": "FAIT\nRÉEL", "de": "ECHTE\nFAKTEN", "it": "DATO\nREALE"},
    "selo_em_alta": {"pt": "EM\nALTA", "en": "ON THE\nRISE", "es": "EN\nALZA", "fr": "EN\nHAUSSE", "de": "IM\nTREND", "it": "IN\nALZA"},
    "selo_parte": {"pt": "PARTE\n{n}/{t}", "en": "PART\n{n}/{t}", "es": "PARTE\n{n}/{t}", "fr": "PARTIE\n{n}/{t}", "de": "TEIL\n{n}/{t}", "it": "PARTE\n{n}/{t}"},
    "sub_motivo": {"pt": "MOTIVO OFICIAL", "en": "THE REAL REASON", "es": "EL MOTIVO REAL", "fr": "LA VRAIE RAISON", "de": "DER WAHRE GRUND", "it": "IL VERO MOTIVO"},
    "sub_explicou": {"pt": "O QUE NINGUÉM EXPLICOU", "en": "WHAT NOBODY EXPLAINED", "es": "LO QUE NADIE EXPLICÓ", "fr": "CE QU'ON N'A PAS DIT", "de": "WAS NIEMAND ERKLÄRTE", "it": "CIÒ CHE NESSUNO SA"},
    "sub_falhou": {"pt": "COMO TUDO MUDOU", "en": "HOW IT ALL CHANGED", "es": "CÓMO TODO CAMBIÓ", "fr": "COMMENT ÇA A CHANGÉ", "de": "WIE ALLES KAM", "it": "COME TUTTO CAMBIÒ"},
    "sub_origem": {"pt": "ONDE TUDO NASCEU", "en": "WHERE IT BEGAN", "es": "DONDE TODO NACIÓ", "fr": "OÙ TOUT A COMMENCÉ", "de": "WO ALLES BEGANN", "it": "DOVE TUTTO NACQUE"},
}


def _i18n_thumb_ms(chave: str, lang: str = "pt-BR", **kw) -> str:
    raiz = (str(lang or "pt-BR").strip().lower().replace("_", "-").split("-")[0] or "pt")
    tab = _THUMB_TXT_MS.get(chave, {})
    txt = tab.get(raiz) or tab.get("en") or tab.get("pt") or ""
    return txt.format(**kw) if kw else txt


def _get_font_ms(fe, size: int, bold: bool = True):
    if fe is not None and hasattr(fe, "get_font"):
        try:
            return fe.get_font(int(size), bold=bold)
        except Exception:
            pass
    cands = [
        "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for fp in cands:
        if os.path.exists(fp):
            try:
                return ImageFont.truetype(fp, size=int(size))
            except Exception:
                pass
    return ImageFont.load_default()


def obter_busto_apresentador_rgba(
    avatar_path: Path | None = None,
    cor_rim_rgb: tuple[int, int, int] = (0, 229, 255),
    tamanho: int = 1000,
    usar_rim: bool = True,
) -> Image.Image | None:
    """
    Carrega e recorta o busto do apresentador sem fundo, priorizando o novo Avatar 3D
    MetaHuman (`robots/avatar_3d.py`) quando ativo e mantendo fallback para o recorte
    cacheado em `assets/jhonatan-busto-mask.png`.
    """
    _nome_av = Path(avatar_path).name.lower() if avatar_path else ""
    _eh_apresentador_padrao = (not _nome_av) or any(k in _nome_av for k in ("jhonatan", "avatar", "busto", "pose_"))
    if _eh_apresentador_padrao:
        try:
            try:
                from robots import avatar_3d as _AV3D_MS
            except ImportError:
                import avatar_3d as _AV3D_MS  # type: ignore
            if _AV3D_MS.avatar_3d_disponivel():
                _busto_3d = _AV3D_MS.obter_busto_3d_rgba(
                    pose=_AV3D_MS.escolher_pose_capa_canal(),
                    altura=int(tamanho),
                    cor_rim_rgb=cor_rim_rgb,
                    usar_rim=bool(usar_rim),
                    recorte_medalhao=(int(tamanho) <= 560),
                )
                if _busto_3d is not None:
                    return _busto_3d
        except Exception:
            pass

    assets_dir = ROOT_DIR / "assets"
    cand_orig = assets_dir / "jhonatan-avatar.png"
    cand_alt = CONTENT_DIR / "jhonatan-avatar.png"

    src_p: Path | None = None
    if avatar_path and Path(avatar_path).exists():
        ap = Path(avatar_path)
        if ap.name.lower() == "jhonatan-avatar-preparado.png":
            src_p = cand_orig if cand_orig.exists() else (cand_alt if cand_alt.exists() else ap)
        else:
            src_p = ap
    else:
        src_p = cand_orig if cand_orig.exists() else (cand_alt if cand_alt.exists() else None)

    if not src_p or not src_p.exists():
        return None

    try:
        with Image.open(src_p) as im_raw:
            has_real_alpha = False
            if im_raw.mode == "RGBA":
                a_ch = np.asarray(im_raw.getchannel("A"))
                if int(a_ch.min()) < 180 and float(np.mean(a_ch > 128)) < 0.92:
                    has_real_alpha = True
            rgb = im_raw.convert("RGB")
            rgb_arr = np.asarray(rgb, dtype=np.uint8)
            if has_real_alpha:
                mask_f = np.asarray(im_raw.getchannel("A"), dtype=np.float32) / 255.0
            else:
                eh_oficial = src_p.name.lower() == "jhonatan-avatar.png"
                mask_cache = assets_dir / "jhonatan-busto-mask.png"
                rec_cache = assets_dir / "jhonatan-busto-recortado.png"
                mask_f = None
                if eh_oficial and mask_cache.exists():
                    try:
                        if mask_cache.stat().st_mtime >= src_p.stat().st_mtime:
                            with Image.open(mask_cache) as m_im:
                                if m_im.size == rgb.size:
                                    mask_f = np.asarray(m_im.convert("L"), dtype=np.float32) / 255.0
                    except Exception:
                        mask_f = None

                if mask_f is None:
                    bgr = cv2.cvtColor(rgb_arr, cv2.COLOR_RGB2BGR)
                    mask_raw = None
                    try:
                        from rembg import remove as _rembg_remove  # type: ignore
                        _rembg_im = _rembg_remove(rgb)
                        if _rembg_im is not None:
                            _rembg_a = np.asarray(_rembg_im.convert("RGBA").getchannel("A"), dtype=np.float32) / 255.0
                            _fg_ratio = float(np.mean(_rembg_a > 0.5))
                            if 0.05 <= _fg_ratio <= 0.95:
                                mask_raw = _rembg_a
                    except Exception:
                        mask_raw = None

                    if mask_raw is None:
                        try:
                            try:
                                from robots import preparar_foto as _PF
                            except ImportError:
                                import preparar_foto as _PF  # type: ignore
                            if hasattr(_PF, "mascara_fundo"):
                                mask_raw = _PF.mascara_fundo(bgr)
                        except Exception:
                            mask_raw = None

                    if mask_raw is None:
                        h_i, w_i = bgr.shape[:2]
                        gc_m = np.full((h_i, w_i), cv2.GC_PR_BGD, np.uint8)
                        cv2.rectangle(gc_m, (int(w_i * 0.12), int(h_i * 0.02)), (int(w_i * 0.88), h_i - 1), cv2.GC_PR_FGD, -1)
                        gc_m[: int(h_i * 0.02), :] = cv2.GC_BGD
                        gc_m[: int(h_i * 0.55), : int(w_i * 0.04)] = cv2.GC_BGD
                        gc_m[: int(h_i * 0.55), -int(w_i * 0.04):] = cv2.GC_BGD
                        cv2.ellipse(gc_m, (w_i // 2, int(h_i * 0.45)), (int(w_i * 0.16), int(h_i * 0.22)), 0, 0, 360, cv2.GC_FGD, -1)
                        cv2.grabCut(bgr, gc_m, None, np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64), 5, cv2.GC_INIT_WITH_MASK)
                        mask_raw = np.isin(gc_m, (cv2.GC_FGD, cv2.GC_PR_FGD)).astype(np.float32)

                    # Refina a borda com erosão leve de 1px para eliminar halo cinza no recorte
                    m_bin = (np.asarray(mask_raw, dtype=np.float32) > 0.45).astype(np.uint8)
                    m_bin = cv2.erode(m_bin, np.ones((3, 3), np.uint8), iterations=1)
                    mask_f = cv2.GaussianBlur(m_bin.astype(np.float32), (0, 0), 1.3)
                    mask_f = np.clip(mask_f, 0.0, 1.0)
                    if eh_oficial:
                        try:
                            assets_dir.mkdir(parents=True, exist_ok=True)
                            m_u8 = (mask_f * 255.0).astype(np.uint8)
                            Image.fromarray(m_u8, "L").save(mask_cache)
                            rec_rgba = np.dstack([rgb_arr, m_u8])
                            Image.fromarray(rec_rgba, "RGBA").save(rec_cache)
                        except Exception:
                            pass

        # Redimensiona mantendo proporção
        ih, iw = rgb_arr.shape[:2]
        tw = max(120, int(tamanho))
        th = max(120, int(round(tw * ih / max(1, iw))))
        rgb_res = np.asarray(Image.fromarray(rgb_arr, "RGB").resize((tw, th), Image.Resampling.LANCZOS), dtype=np.float32)
        m_res = cv2.resize(mask_f, (tw, th), interpolation=cv2.INTER_LINEAR)
        m_res = np.clip(m_res, 0.0, 1.0)

        # Contraste, micro-nitidez e presença visual otimizados para telas pequenas (Mobile OLED pop)
        pil_fg = ImageEnhance.Contrast(Image.fromarray(rgb_res.astype(np.uint8), "RGB")).enhance(1.16)
        pil_fg = ImageEnhance.Color(pil_fg).enhance(1.10)
        pil_fg = ImageEnhance.Sharpness(pil_fg).enhance(1.22)
        fg_f = np.asarray(pil_fg, dtype=np.float32)

        if usar_rim:
            k_dil = max(9, int(round(tw * 0.018)) | 1)
            m_dil = cv2.dilate((m_res > 0.35).astype(np.float32), np.ones((k_dil, k_dil), np.uint8))
            glow = np.clip(cv2.GaussianBlur(m_dil, (0, 0), max(5.0, tw * 0.011)) - m_res * 0.58, 0.0, 1.0)
            rim_arr = np.zeros((th, tw, 4), dtype=np.float32)
            rim_arr[:, :, 0] = cor_rim_rgb[0]
            rim_arr[:, :, 1] = cor_rim_rgb[1]
            rim_arr[:, :, 2] = cor_rim_rgb[2]
            rim_arr[:, :, 3] = np.clip(glow * 255.0, 0.0, 248.0)
            base_glow = Image.fromarray(rim_arr.astype(np.uint8), "RGBA")

            fg_rgba = np.dstack([fg_f, np.clip(m_res * 255.0, 0, 255)]).astype(np.uint8)
            base_fg = Image.fromarray(fg_rgba, "RGBA")
            return Image.alpha_composite(base_glow, base_fg)

        fg_rgba = np.dstack([fg_f, np.clip(m_res * 255.0, 0, 255)]).astype(np.uint8)
        return Image.fromarray(fg_rgba, "RGBA")
    except Exception:
        return None


def _escolher_paleta_thumb(termo: str, headline: str, parte: int = 0) -> dict:
    txt = f"{termo} {headline}".lower()
    if any(k in txt for k in ("armadilha", "trap", "segredo", "oculto", "hidden", "secret", "ninguém viu", "geheim")):
        return {
            "nome": "ambar",
            "borda": (245, 158, 11),
            "pill_bg": (245, 158, 11),
            "pill_fg": (255, 255, 255),
            "hl_dest": (255, 214, 0),
            "hl_alt": (239, 68, 68),
            "badge_chave": "badge_segredo",
        }
    if any(k in txt for k in ("urgente", "caiu", "falha", "outage", "breaking", "crise", "crash", "sem e-mail", "offline", "perigo", "risco")):
        return {
            "nome": "vermelho",
            "borda": (239, 68, 68),
            "pill_bg": (225, 29, 72),
            "pill_fg": (255, 255, 255),
            "hl_dest": (255, 214, 0),
            "hl_alt": (239, 68, 68),
            "badge_chave": "badge_urgente",
        }
    if any(k in txt for k in ("voltou", "1975", "origem", "origin", "consert", "histór", "story", "history", "geheimnisse", "alpen")):
        return {
            "nome": "esmeralda",
            "borda": (16, 185, 129),
            "pill_bg": (5, 150, 105),
            "pill_fg": (255, 255, 255),
            "hl_dest": (255, 214, 0),
            "hl_alt": (255, 214, 0),
            "badge_chave": "badge_noticia" if "voltou" in txt else "badge_doc",
        }
    # Rotaciona entre ciano, esmeralda, vermelho e âmbar em séries para dar variedade visual no feed
    ciclo = [
        {"nome": "ciano", "borda": (0, 229, 255), "pill_bg": (225, 29, 72), "pill_fg": (255, 255, 255), "hl_dest": (255, 214, 0), "hl_alt": (255, 214, 0), "badge_chave": "badge_urgente"},
        {"nome": "esmeralda", "borda": (16, 185, 129), "pill_bg": (5, 150, 105), "pill_fg": (255, 255, 255), "hl_dest": (255, 214, 0), "hl_alt": (255, 214, 0), "badge_chave": "badge_noticia"},
        {"nome": "vermelho", "borda": (239, 68, 68), "pill_bg": (225, 29, 72), "pill_fg": (255, 255, 255), "hl_dest": (255, 214, 0), "hl_alt": (239, 68, 68), "badge_chave": "badge_verdade"},
        {"nome": "ambar", "borda": (245, 158, 11), "pill_bg": (245, 158, 11), "pill_fg": (255, 255, 255), "hl_dest": (255, 214, 0), "hl_alt": (239, 68, 68), "badge_chave": "badge_segredo"},
    ]
    idx = (max(0, int(parte or 1) - 1)) % len(ciclo)
    return ciclo[idx]


def _extrair_selo_impacto(termo: str, headline: str, lang: str, parte: int = 0, total_partes: int = 0) -> tuple[str, list[str], str]:
    txt = f"{headline} {termo}".strip()
    m_num = re.search(
        r"\b(\d+(?:[.,]\d+)?(?:\s*(?:milh[õo]es|bilh[õo]es|trilh[õo]es|mil|k|m|b|%|x))?)\s+"
        r"(pa[ií]ses|countries|relatos|horas|hours|dias|days|anos|years|bancos|empresas|bilh[õo]es|milh[õo]es|billion|million)?",
        txt,
        re.I,
    )
    if m_num:
        val = m_num.group(1).strip().upper()
        unit = (m_num.group(2) or "").strip().upper()
        if unit and len(val) <= 7 and len(unit) <= 10:
            linhas_selo = [val, unit]
            modo = "ouro"
        else:
            linhas_selo = _i18n_thumb_ms("selo_dado", lang).splitlines()
            modo = "ouro"
    elif any(k in txt.lower() for k in ("armadilha", "falha", "risco", "alerta", "golpe", "perigo", "trap", "warning", "alert", "risk")):
        linhas_selo = ["!", ""]
        modo = "alerta"
    elif parte > 0 and total_partes > 1:
        linhas_selo = _i18n_thumb_ms("selo_parte", lang, n=parte, t=total_partes).splitlines()
        modo = "ouro"
    elif any(k in txt.lower() for k in ("1975", "origem", "doc", "arquivo", "histór", "secret", "geheim")):
        linhas_selo = _i18n_thumb_ms("selo_docs", lang).splitlines()
        modo = "neon"
    else:
        linhas_selo = _i18n_thumb_ms("selo_em_alta", lang).splitlines()
        modo = "ouro"

    low = txt.lower()
    if any(k in low for k in ("origem", "1975", "histór", "nasceu", "origin", "history", "started")):
        sub_txt = _i18n_thumb_ms("sub_origem", lang)
    elif any(k in low for k in ("falhou", "consert", "voltou", "mudou", "change", "return")):
        sub_txt = _i18n_thumb_ms("sub_falhou", lang)
    elif any(k in low for k in ("caiu", "outage", "crise", "armadilha", "por que", "why", "warum")):
        sub_txt = _i18n_thumb_ms("sub_motivo", lang)
    else:
        sub_txt = _i18n_thumb_ms("sub_explicou", lang)
    return modo, [ln for ln in linhas_selo if ln], sub_txt


def _desenhar_selo_circular(
    canvas: Image.Image,
    cx: int,
    cy: int,
    raio: int,
    modo: str,
    linhas: list[str],
    fe,
    cor_borda_neon: tuple[int, int, int],
) -> None:
    d = ImageDraw.Draw(canvas)
    if modo == "alerta":
        # Triângulo de alerta amarelo ouro com contorno preto grosso (idêntico ao padrão do canal)
        h_tri = int(raio * 1.65)
        w_tri = int(raio * 1.85)
        top_y = cy - int(h_tri * 0.56)
        bot_y = cy + int(h_tri * 0.44)
        pts = [(cx, top_y), (cx - w_tri // 2, bot_y), (cx + w_tri // 2, bot_y)]
        pts_sh = [(x + 6, y + 8) for (x, y) in pts]
        d.polygon(pts_sh, fill=(0, 0, 0, 190))
        d.polygon(pts, fill=(255, 214, 0, 255), outline=(10, 12, 18, 255), width=8)
        f_ex = _get_font_ms(fe, int(raio * 1.05), bold=True)
        bb = d.textbbox((0, 0), "!", font=f_ex)
        bw, bh = bb[2] - bb[0], bb[3] - bb[1]
        d.text((cx - bw // 2 - bb[0], cy - bh // 2 - bb[1] + int(raio * 0.08)), "!", font=f_ex, fill=(10, 12, 18, 255))
        return

    if modo == "neon":
        # Círculo escuro com brilho duplo neon (como "DOCS RAROS" / "65 MIL RELATOS")
        glow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.ellipse((cx - raio - 14, cy - raio - 14, cx + raio + 14, cy + raio + 14), outline=cor_borda_neon + (190,), width=14)
        glow = glow.filter(ImageFilter.GaussianBlur(8))
        canvas.alpha_composite(glow)
        d = ImageDraw.Draw(canvas)
        d.ellipse((cx - raio, cy - raio, cx + raio, cy + raio), fill=(8, 18, 28, 240), outline=cor_borda_neon + (255,), width=7)
        d.ellipse((cx - raio + 10, cy - raio + 10, cx + raio - 10, cy + raio - 10), outline=(255, 255, 255, 195), width=2)
        fg_col = (255, 255, 255, 255)
    else:
        # Círculo Amarelo Ouro vibrante com borda preta grossa ("74 PAÍSES" / "EM PARTE" / "VÍDEO COMPLETO")
        d.ellipse((cx - raio + 6, cy - raio + 8, cx + raio + 6, cy + raio + 8), fill=(0, 0, 0, 195))
        d.ellipse((cx - raio, cy - raio, cx + raio, cy + raio), fill=(255, 214, 0, 255), outline=(10, 12, 18, 255), width=8)
        fg_col = (10, 12, 18, 255)

    linhas_ok = [ln.strip().upper() for ln in (linhas or ["!"]) if ln.strip()][:2]
    max_w_txt = raio * 1.48
    max_h_txt = raio * 1.24

    # Auto-fit de fonte para nunca vazar da borda do círculo
    f_l1 = _get_font_ms(fe, int(raio * 0.62), bold=True)
    f_l2 = _get_font_ms(fe, int(raio * 0.42), bold=True)
    if len(linhas_ok) == 1:
        tam = int(raio * 0.64)
        while tam > 20:
            f_try = _get_font_ms(fe, tam, bold=True)
            bb = d.textbbox((0, 0), linhas_ok[0], font=f_try)
            if (bb[2] - bb[0]) <= max_w_txt and (bb[3] - bb[1]) <= max_h_txt:
                f_l1 = f_try
                break
            tam -= 3
        bb = d.textbbox((0, 0), linhas_ok[0], font=f_l1)
        tx = cx - (bb[2] - bb[0]) // 2 - bb[0]
        ty = cy - (bb[3] - bb[1]) // 2 - bb[1]
        d.text((tx, ty), linhas_ok[0], font=f_l1, fill=fg_col)
        return

    s1, s2 = linhas_ok[0], linhas_ok[1]
    t1 = int(raio * 0.56 if len(s1) <= 4 else raio * 0.40)
    t2 = int(raio * 0.36)
    while t1 > 18:
        f_l1 = _get_font_ms(fe, t1, bold=True)
        bb1 = d.textbbox((0, 0), s1, font=f_l1)
        if (bb1[2] - bb1[0]) <= max_w_txt:
            break
        t1 -= 2
    while t2 > 16:
        f_l2 = _get_font_ms(fe, t2, bold=True)
        bb2 = d.textbbox((0, 0), s2, font=f_l2)
        if (bb2[2] - bb2[0]) <= max_w_txt:
            break
        t2 -= 2

    bb1 = d.textbbox((0, 0), s1, font=f_l1)
    bb2 = d.textbbox((0, 0), s2, font=f_l2)
    h1, h2 = (bb1[3] - bb1[1]), (bb2[3] - bb2[1])
    gap = max(8, int(raio * 0.08))
    tot_h = h1 + h2 + gap
    y_top = cy - tot_h // 2
    d.text((cx - (bb1[2] - bb1[0]) // 2 - bb1[0], y_top - bb1[1]), s1, font=f_l1, fill=fg_col)
    d.text((cx - (bb2[2] - bb2[0]) // 2 - bb2[0], y_top + h1 + gap - bb2[1]), s2, font=f_l2, fill=fg_col)


def _limpar_e_quebrar_manchete(headline: str, termo: str, d: ImageDraw.ImageDraw, fe, max_w: int) -> tuple[list[str], object, int]:
    raw = str(headline or termo or "").strip()
    raw = re.sub(r"#\S+", "", raw)
    raw = re.sub(r"\((?:parte|part|teil|partie)\s*\d+[^)]*\)", "", raw, flags=re.I)
    raw = re.sub(r"\s+", " ", raw).strip(" :-—|").upper()
    # Garante que a entidade principal do tema (ex.: GTA 6, PS5, OpenAI) apareça na manchete viral da thumbnail
    # (apenas quando a manchete ainda não for um gancho autônomo completo de 3-4 palavras)
    _anc_t = re.split(r"[:—–|]", str(termo or "").strip())[0].strip().upper()
    _ignore_anc = {"POR", "COMO", "QUAL", "QUEM", "QUANDO", "ONDE", "WHY", "HOW", "WHAT", "WHO", "WHEN", "WAS", "WARUM", "WIE", "O", "A", "OS", "AS", "THE", "DER", "DIE", "DAS"}
    _anc_words = [w for w in _anc_t.split() if len(w) >= 2 and w.rstrip("?!:.,") not in _ignore_anc][:2]
    if _anc_words and raw and len(raw.split()) < 3:
        _anc_short = " ".join(_anc_words[:2]) if len(_anc_words) >= 2 and len(" ".join(_anc_words[:2])) <= 11 else _anc_words[0]
        if _anc_short not in raw and _anc_words[0] not in raw:
            _raw_rest = " ".join(raw.split()[:3])
            raw = f"{_anc_short}: {_raw_rest}"
    if not raw:
        _lr_m = str(os.environ.get("VIDEO_MAKER_LANG") or "pt-BR").split("-")[0].lower()
        _fb_m = {"pt": "DESTAQUE", "en": "HIGHLIGHT", "de": "FOKUS", "es": "DESTACADO", "fr": "POINT CLÉ"}.get(_lr_m, "HIGHLIGHT")
        raw = str(termo or _fb_m).strip().upper()

    if "|" in raw:
        brutas = [p.strip() for p in raw.split("|") if p.strip()][:2]
        raw_use = " ".join(brutas)
    else:
        brutas = []
        raw_use = raw

    _stop_m = {
        "DE", "DA", "DO", "DAS", "DOS", "EM", "NO", "NA", "NOS", "NAS", "E", "OU", "A", "O", "OS", "AS",
        "UM", "UMA", "QUE", "COM", "POR", "PARA", "COMO", "SOBRE", "THE", "OF", "IN", "ON", "TO", "FOR",
        "WITH", "AND", "OR", "HOW", "WHY", "DER", "DIE", "DAS", "EIN", "EINE", "VON", "MIT", "UND",
    }
    palavras = raw_use.split()
    if len(palavras) > 3 and palavras[0].rstrip("?!:.,") in {"O", "A", "OS", "AS", "UM", "UMA", "THE", "A", "AN", "DER", "DIE", "DAS"}:
        palavras = palavras[1:]
    if len(palavras) > 5:
        corte_m = None
        for idx_w in range(3, min(len(palavras), 6)):
            if palavras[idx_w].rstrip("?!:.,") in _stop_m:
                corte_m = idx_w
                break
        palavras = palavras[:corte_m] if corte_m else palavras[:5]
    while len(palavras) > 2 and palavras[-1].rstrip("?!:.,") in _stop_m:
        palavras.pop()
    raw_use = " ".join(palavras)
    if brutas and sum(len(b.split()) for b in brutas) > 6:
        brutas = []

    for tam in (140, 130, 120, 110, 100, 92, 84, 76, 68):
        fonte = _get_font_ms(fe, tam, bold=True)
        if brutas and len(brutas) <= 2:
            cands = brutas
        else:
            if len(palavras) >= 2:
                # Divide no ponto mais equilibrado em largura de caracteres para 2 linhas gigantes no mobile
                melhor_par = None
                melhor_diff = 9999
                for k_sp in range(1, len(palavras)):
                    l1_c = " ".join(palavras[:k_sp])
                    l2_c = " ".join(palavras[k_sp:])
                    diff_c = abs(len(l1_c) - len(l2_c))
                    if diff_c < melhor_diff:
                        melhor_diff = diff_c
                        melhor_par = [l1_c, l2_c]
                cands = melhor_par or [raw_use]
            else:
                cands = [raw_use]
        # Garante margem de segurança de pelo menos 90px de cada lado (max_w)
        if len(cands) <= 2 and all((d.textbbox((0, 0), ln, font=fonte)[2] - d.textbbox((0, 0), ln, font=fonte)[0]) <= (max_w - 60) for ln in cands):
            return cands[:2], fonte, tam

    for tam_rec in (68, 62, 56, 50):
        fonte = _get_font_ms(fe, tam_rec, bold=True)
        if len(palavras) >= 2:
            meio_fb = max(1, len(palavras) // 2)
            cands = [" ".join(palavras[:meio_fb]), " ".join(palavras[meio_fb:])]
        else:
            cands = (brutas or [raw_use])[:2]
        if all((d.textbbox((0, 0), ln, font=fonte)[2] - d.textbbox((0, 0), ln, font=fonte)[0]) <= (max_w - 60) for ln in cands):
            return cands[:2], fonte, tam_rec

    fonte = _get_font_ms(fe, 50, bold=True)
    if len(palavras) >= 2:
        meio_fb = max(1, len(palavras) // 2)
        return [" ".join(palavras[:meio_fb]), " ".join(palavras[meio_fb:])], fonte, 50
    return (brutas or [raw_use])[:2], fonte, 50



def gerar_thumbnail_viral(
    termo: str,
    parte: int = 0,
    total_partes: int = 0,
    headline: str = "",
    pasta: Path = Path("."),
    fe=None,
    avatar_path: Path | None = None,
    fundo_path: Path | None = None,
    print_social_path: Path | None = None,
    W: int = 1080,
    H: int = 1920,
    enigma_path: Path | None = None,
    subtitulo_prova: str = "",
) -> Path:
    """
    Gera thumbnail viral 9:16 de altíssimo CTR sem bordas externas coloridas nem caixas retangulares genéricas:
    - Quando `enigma_path` existe: destaque central para o ENIGMA REAL do vídeo (com marcador `?` + seta),
      manchete gigante limpa no topo e apresentador recortado na base sem obstruir o desafio.
    - Quando narrativa/mistério: foto full-bleed cinematográfica com vinheta profunda no topo/base,
      selo temático específico, manchete gigante com sombra atmosférica e apresentador na base.
    Também exporta `youtube-thumbnail-16x9.jpg` (1920x1080) para `thumbnails.set`.
    """
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    _lg_ms = os.environ.get("VIDEO_MAKER_LANG") or "pt-BR"
    paleta = _escolher_paleta_thumb(termo, headline, parte=parte)

    _cid_ms = str(os.environ.get("VIDEO_MAKER_CHANNEL") or "").strip().lower()
    _eh_inside_sh = (_cid_ms == "inside-hidden-tech") or ("inside" in _cid_ms and "tech" in _cid_ms)
    _eh_geheime_sh = (_cid_ms == "geheime-verborgene-geschichte") or ("geheime" in _cid_ms) or _lg_ms.lower().startswith("de")
    _eh_constelacao_sh = (_cid_ms == "constelacao-sistemica-terapia") or ("constelacao" in _cid_ms) or ("terapia" in _cid_ms)
    _eh_gta6_sh = (_cid_ms == "dossies-gta-6") or ("gta" in _cid_ms)

    _enigma_ok_p = Path(enigma_path) if (enigma_path and Path(enigma_path).exists()) else None
    _tem_enigma_sh = _enigma_ok_p is not None

    # 1. Fundo cinematográfico full-bleed (passe único calibrado — nunca reutiliza capa/thumb anterior!)
    def _src_valida_bg(p_cand: Path | None) -> Path | None:
        if not p_cand or not Path(p_cand).exists():
            return None
        _nm = Path(p_cand).name.lower()
        if any(k in _nm for k in ("shorts-capa", "thumb", "youtube-thumbnail")):
            return None
        return Path(p_cand)

    bg_src = _src_valida_bg(fundo_path) or _src_valida_bg(print_social_path)
    if _tem_enigma_sh:
        # Palco estúdio escuro elegante para destacar 100% o card do enigma real + manchete
        bg = Image.new("RGB", (W, H), (7, 12, 24))
        if bg_src is not None:
            try:
                with Image.open(bg_src) as raw_bg:
                    bg_tex = ImageOps.fit(raw_bg.convert("RGB"), (W, H), method=Image.Resampling.BILINEAR, centering=(0.5, 0.45))
                bg_tex = bg_tex.filter(ImageFilter.GaussianBlur(18))
                bg_tex = ImageEnhance.Brightness(bg_tex).enhance(0.24)
                bg = Image.blend(bg, bg_tex, 0.55)
            except Exception:
                pass
    elif bg_src is not None:
        with Image.open(bg_src) as raw_bg:
            bg = ImageOps.fit(raw_bg.convert("RGB"), (W, H), method=Image.Resampling.LANCZOS, centering=(0.5, 0.38))
        if bg_src == print_social_path:
            bg = bg.filter(ImageFilter.GaussianBlur(10))
        if _eh_constelacao_sh:
            bg = ImageEnhance.Brightness(bg).enhance(1.01)
            bg = ImageEnhance.Contrast(bg).enhance(1.12)
            bg = ImageEnhance.Color(bg).enhance(1.14)
            bg = ImageEnhance.Sharpness(bg).enhance(1.14)
        elif _eh_geheime_sh:
            bg = ImageEnhance.Brightness(bg).enhance(0.92)
            bg = ImageEnhance.Contrast(bg).enhance(1.18)
            bg = ImageEnhance.Color(bg).enhance(0.86)
            bg = ImageEnhance.Sharpness(bg).enhance(1.18)
        elif _eh_gta6_sh:
            bg = ImageEnhance.Brightness(bg).enhance(0.94)
            bg = ImageEnhance.Contrast(bg).enhance(1.18)
            bg = ImageEnhance.Color(bg).enhance(1.22)
            bg = ImageEnhance.Sharpness(bg).enhance(1.18)
        else:
            bg = ImageEnhance.Brightness(bg).enhance(0.90)
            bg = ImageEnhance.Contrast(bg).enhance(1.18)
            bg = ImageEnhance.Color(bg).enhance(1.12)
            bg = ImageEnhance.Sharpness(bg).enhance(1.16)
    else:
        bg = Image.new("RGB", (W, H), (24, 16, 10) if _eh_constelacao_sh else ((18, 8, 34) if _eh_gta6_sh else (8, 16, 34)))

    # Vinheta gradiente forte no topo (contraste limpo para a manchete sem caixas) e base (ancoragem do apresentador)
    grad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dg = ImageDraw.Draw(grad)
    top_lim = int(H * (0.28 if _eh_constelacao_sh else 0.42))
    for y in range(0, top_lim, 4):
        prog = 1.0 - (y / max(1, top_lim))
        _v_rgb = (18, 12, 8) if _eh_constelacao_sh else ((18, 6, 32) if _eh_gta6_sh else (3, 7, 16))
        _v_max = 165 if _eh_constelacao_sh else (210 if _eh_geheime_sh else 238)
        dg.rectangle((0, y, W, y + 4), fill=_v_rgb + (int(_v_max * (prog ** 1.05)),))
    bot_ini = int(H * 0.62)
    for y in range(bot_ini, H, 4):
        prog = (y - bot_ini) / max(1, H - bot_ini)
        _v_rgb_b = (18, 12, 8) if _eh_constelacao_sh else ((18, 6, 32) if _eh_gta6_sh else (3, 7, 16))
        dg.rectangle((0, y, W, y + 4), fill=_v_rgb_b + (int((135 if _eh_constelacao_sh else 205) * (prog ** 1.15)),))
    canvas = Image.alpha_composite(bg.convert("RGBA"), grad)
    d = ImageDraw.Draw(canvas)

    # 2. Selo superior específico do conteúdo (sem colchetes nem pílula genérica no meio da foto)
    _blob_sh = f"{termo} {headline} {subtitulo_prova}".lower()
    _m_ent_sh = re.search(r"\b(CIA|FBI|NASA|NSA|PENT[ÁA]GONO|TESLA|DARPA|STARGATE|MKULTRA)\b", f"{termo} {headline}", re.I)
    _ent_sh = _m_ent_sh.group(1).upper() if _m_ent_sh else ""
    _m_ano_sh = re.search(r"\b(19\d\d|20[0-2]\d)\b", _blob_sh)
    _ano_sh = _m_ano_sh.group(1) if _m_ano_sh else ""
    _eh_conf_sh = bool(re.search(r"\b(cia|fbi|nasa|secret|secreto|desclassificad|arquivo|dossi|sigilo|confidencial|stargate|mkultra|militar)\b", _blob_sh))

    y_pill = 72
    h_pill = 78
    if not _eh_inside_sh and not _eh_geheime_sh and not _eh_constelacao_sh:
        if _eh_gta6_sh:
            selo_topo_txt = f"DOSSIÊ GTA 6 • {parte}/{total_partes}" if (parte > 0 and total_partes > 1) else "DOSSIÊ GTA 6"
            _p_bg_sh = (22, 10, 38, 245)
            _p_out_sh = (255, 46, 147, 250)
            _p_fg_sh = (250, 204, 21, 255)
            _dot_sh = (255, 46, 147, 255)
        elif _tem_enigma_sh:
            selo_topo_txt = f"DESAFIO {_ent_sh} • 5 SEG" if _ent_sh else "TESTE VISUAL • 5 SEG"
            _p_bg_sh = (210, 28, 42, 248)
            _p_out_sh = (255, 214, 0, 245)
            _p_fg_sh = (255, 255, 255, 255)
            _dot_sh = (255, 214, 0, 255)
        elif _ent_sh and _ano_sh:
            selo_topo_txt = f"ARQUIVO {_ent_sh} • {_ano_sh}"
            _p_bg_sh = (195, 26, 40, 245)
            _p_out_sh = (255, 255, 255, 215)
            _p_fg_sh = (255, 255, 255, 255)
            _dot_sh = (255, 214, 0, 255)
        elif _eh_conf_sh:
            selo_topo_txt = f"DOSSIÊ {_ent_sh}" if _ent_sh else "ARQUIVO SECRETO"
            _p_bg_sh = (195, 26, 40, 245)
            _p_out_sh = (255, 255, 255, 215)
            _p_fg_sh = (255, 255, 255, 255)
            _dot_sh = (255, 214, 0, 255)
        else:
            if parte > 0 and total_partes > 1 and paleta["badge_chave"] not in ("badge_urgente", "badge_segredo"):
                selo_topo_txt = _i18n_thumb_ms("parte_curta", _lg_ms, n=parte, t=total_partes)
            else:
                selo_topo_txt = _i18n_thumb_ms(paleta["badge_chave"], _lg_ms)
            _p_bg_sh = paleta["pill_bg"] + (248,)
            _p_out_sh = (255, 255, 255, 215)
            _p_fg_sh = paleta["pill_fg"] + (255,)
            _dot_sh = (255, 214, 0, 255)
        f_badge = _get_font_ms(fe, 40, bold=True)
        bb_b = d.textbbox((0, 0), selo_topo_txt, font=f_badge)
        sw = min(W - 140, (bb_b[2] - bb_b[0]) + 106)
        sx = (W - sw) // 2
        d.rounded_rectangle((sx + 5, y_pill + 6, sx + sw + 5, y_pill + h_pill + 6), radius=38, fill=(0, 0, 0, 195))
        d.rounded_rectangle((sx, y_pill, sx + sw, y_pill + h_pill), radius=38, fill=_p_bg_sh, outline=_p_out_sh, width=3)
        d.ellipse((sx + 26, y_pill + h_pill // 2 - 8, sx + 42, y_pill + h_pill // 2 + 8), fill=_dot_sh)
        _txt_x_b = sx + 54 + max(0, ((sw - 78) - (bb_b[2] - bb_b[0])) // 2) - bb_b[0]
        d.text((_txt_x_b, y_pill + (h_pill - (bb_b[3] - bb_b[1])) // 2 - bb_b[1]),
               selo_topo_txt, font=f_badge, fill=_p_fg_sh)

    # 3. Manchete gigante Mobile-First em 2 linhas com sombra atmosférica suave (ZERO caixas retangulares)
    if _eh_gta6_sh and not re.search(r"\bgta\s*(6|vi)\b", str(headline or ""), flags=re.I):
        headline = f"GTA 6: {str(headline or '').strip()}"
    _termo_hl = "" if ((_eh_geheime_sh or _eh_constelacao_sh or _eh_gta6_sh) and len((headline or "").split()) >= 2) else termo
    linhas_hl, f_hl, tam_hl = _limpar_e_quebrar_manchete(headline, _termo_hl, d, fe, max_w=W - 110)
    if len(linhas_hl) > 2:
        linhas_hl = [linhas_hl[0], " ".join(linhas_hl[1:])]
        while tam_hl > 50:
            f_hl = _get_font_ms(fe, tam_hl, bold=True)
            if all((d.textbbox((0, 0), ln, font=f_hl)[2] - d.textbbox((0, 0), ln, font=f_hl)[0]) <= (W - 110) for ln in linhas_hl):
                break
            tam_hl -= 4
    passo_y = int(tam_hl * 1.18)
    y_hl = 165 if (_eh_inside_sh or _eh_constelacao_sh or _eh_geheime_sh) else (y_pill + h_pill + 26)

    # Sombra atmosférica orgânica desfocada atrás do texto (leitura máxima sem placas de PowerPoint)
    sh_txt = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d_sh_t = ImageDraw.Draw(sh_txt)
    y_tmp_sh = y_hl
    for ln in linhas_hl:
        bb_l = d.textbbox((0, 0), ln, font=f_hl)
        lw_l = bb_l[2] - bb_l[0]
        lh_l = bb_l[3] - bb_l[1]
        lx_t = (W - lw_l) // 2 - bb_l[0]
        if _eh_constelacao_sh or _eh_geheime_sh:
            _c_pad = (20, 11, 5, 190) if _eh_constelacao_sh else (4, 8, 16, 200)
            d_sh_t.rounded_rectangle(
                (max(24, (W - lw_l) // 2 - 36), y_tmp_sh + bb_l[1] - 16, min(W - 24, (W + lw_l) // 2 + 36), y_tmp_sh + bb_l[1] + lh_l + 20),
                radius=30,
                fill=_c_pad,
            )
        d_sh_t.text((lx_t + 5, y_tmp_sh + 10), ln, font=f_hl, fill=(0, 0, 0, 235))
        y_tmp_sh += passo_y
    sh_txt = sh_txt.filter(ImageFilter.GaussianBlur(18))
    canvas = Image.alpha_composite(canvas, sh_txt)
    d = ImageDraw.Draw(canvas)

    y_hl_cur = y_hl
    for idx, ln in enumerate(linhas_hl):
        if _eh_constelacao_sh:
            cor_l = (255, 220, 130, 255) if (idx == len(linhas_hl) - 1 and len(linhas_hl) >= 2) else (255, 255, 255, 255)
        else:
            cor_l = (255, 214, 0, 255) if (idx == len(linhas_hl) - 1 and len(linhas_hl) >= 2) else (255, 255, 255, 255)
        bb_l = d.textbbox((0, 0), ln, font=f_hl)
        lx = (W - (bb_l[2] - bb_l[0])) // 2 - bb_l[0]
        sw_l = max(8, int(tam_hl * 0.058)) if _eh_constelacao_sh else max(13, int(tam_hl * 0.095))
        d.text((lx + 8, y_hl_cur + 10), ln, font=f_hl, fill=(0, 0, 0, 235))
        d.text((lx, y_hl_cur), ln, font=f_hl, fill=cor_l, stroke_width=sw_l, stroke_fill=(12, 10, 8, 255))
        y_hl_cur += passo_y

    # 3b. Preview central do ENIGMA REAL do Short (quando for teste visual) OU Carimbo CONFIDENCIAL + Prova
    _card_bot_en = 1140
    if _tem_enigma_sh and _enigma_ok_p is not None:
        try:
            with Image.open(_enigma_ok_p) as _raw_en:
                _en_rgb = _raw_en.convert("RGB")
                ew, eh = _en_rgb.size
                # Recorta a área útil central onde ficam matrizes/relógios/objetos do enigma
                _en_crop = _en_rgb.crop((int(ew * 0.045), int(eh * 0.205), int(ew * 0.955), int(eh * 0.805)))
            _top_en = max(y_hl_cur + 16, 420)
            _max_en_h = min(700, 1140 - _top_en)
            _en_fit = ImageOps.contain(_en_crop, (880, max(360, _max_en_h - 18)), method=Image.Resampling.LANCZOS)
            _cw = _en_fit.width + 20
            _ch = _en_fit.height + 20
            _card_x1 = (W - _cw) // 2
            _card_y1 = _top_en
            _card_x2 = _card_x1 + _cw
            _card_y2 = _card_y1 + _ch
            _card_bot_en = _card_y2
            # Glow dourado atrás do card do enigma
            _eg = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            _egd = ImageDraw.Draw(_eg)
            _egd.rounded_rectangle((_card_x1 - 14, _card_y1 - 14, _card_x2 + 14, _card_y2 + 14), radius=34, fill=(255, 214, 0, 72))
            _eg = _eg.filter(ImageFilter.GaussianBlur(22))
            canvas = Image.alpha_composite(canvas, _eg)
            d = ImageDraw.Draw(canvas)
            d.rounded_rectangle((_card_x1 + 8, _card_y1 + 10, _card_x2 + 8, _card_y2 + 10), radius=26, fill=(0, 0, 0, 205))
            d.rounded_rectangle((_card_x1, _card_y1, _card_x2, _card_y2), radius=26, fill=(14, 20, 34, 255), outline=(255, 214, 0, 250), width=5)

            canvas.paste(_en_fit, (_card_x1 + 10, _card_y1 + 10))
            d = ImageDraw.Draw(canvas)

            # Marcador visual de mistério (? vermelho no canto externo direito do card sem cobrir o enigma!)
            _qx, _qy, _qr = min(W - 62, _card_x2 - 12), _card_y1 + 16, 44
            d.ellipse((_qx - _qr - 4, _qy - _qr - 2, _qx + _qr + 4, _qy + _qr + 6), fill=(0, 0, 0, 190))
            d.ellipse((_qx - _qr, _qy - _qr, _qx + _qr, _qy + _qr), fill=(220, 38, 38, 255), outline=(255, 214, 0, 255), width=4)
            _f_q = _get_font_ms(fe, 56, bold=True)
            _qbb = d.textbbox((0, 0), "?", font=_f_q)
            d.text((_qx - (_qbb[2] - _qbb[0]) // 2 - _qbb[0], _qy - (_qbb[3] - _qbb[1]) // 2 - _qbb[1]), "?", font=_f_q, fill=(255, 255, 255, 255))
        except Exception:
            pass

    _sp_bot_sh = max(y_hl_cur + 18, 470)
    if subtitulo_prova and not (_eh_constelacao_sh or _eh_geheime_sh or _eh_inside_sh):
        _sp_y = ((_card_bot_en + 22) if _tem_enigma_sh else max(y_hl_cur + 20, 466))
        _f_sp = _get_font_ms(fe, 34, bold=True)
        _sp_txt = str(subtitulo_prova).strip().upper()[:32]
        _spbb = d.textbbox((0, 0), _sp_txt, font=_f_sp)
        _spw = min(W - 140, (_spbb[2] - _spbb[0]) + 72)
        _spx = (W - _spw) // 2
        d.rounded_rectangle((_spx, _sp_y, _spx + _spw, _sp_y + 62), radius=18, fill=(8, 14, 28, 232), outline=(255, 214, 0, 235), width=3)
        d.rounded_rectangle((_spx, _sp_y + 10, _spx + 10, _sp_y + 52), radius=5, fill=(255, 214, 0, 255))
        d.text((_spx + (_spw - (_spbb[2] - _spbb[0])) // 2 - _spbb[0], _sp_y + (62 - (_spbb[3] - _spbb[1])) // 2 - _spbb[1]),
               _sp_txt, font=_f_sp, fill=(255, 255, 255, 255))
        _sp_bot_sh = _sp_y + 72

    if not _tem_enigma_sh and _eh_conf_sh and not (_eh_constelacao_sh or _eh_geheime_sh or _eh_inside_sh):
        try:
            _st = Image.new("RGBA", (420, 118), (0, 0, 0, 0))
            _sd = ImageDraw.Draw(_st)
            _sd.rounded_rectangle((6, 6, 414, 112), radius=12, fill=(140, 16, 22, 72), outline=(239, 68, 68, 228), width=6)
            _f_st = _get_font_ms(fe, 42, bold=True)
            _st_txt = "CONFIDENCIAL" if _lg_ms.lower().startswith("pt") else "TOP SECRET"
            _sbb = _sd.textbbox((0, 0), _st_txt, font=_f_st)
            _sd.text((210 - (_sbb[2] - _sbb[0]) // 2, 59 - (_sbb[3] - _sbb[1]) // 2 - _sbb[1]), _st_txt, font=_f_st, fill=(255, 85, 85, 238))
            _st_rot = _st.rotate(-14, expand=True, resample=Image.Resampling.BICUBIC)
            canvas.alpha_composite(_st_rot, dest=(W - _st_rot.width - 44, max(_sp_bot_sh + 14, 560)))
            d = ImageDraw.Draw(canvas)
        except Exception:
            pass

    # 4. Busto do apresentador recortado sem fundo na base (compacto quando há enigma para nunca cobrir a pílula/desafio)
    cor_rim_sh = (245, 205, 130) if _eh_constelacao_sh else (
        (115, 150, 185) if _eh_geheime_sh else ((255, 46, 147) if _eh_gta6_sh else (34, 211, 238))
    )
    usar_avatar = os.environ.get("VIDEO_MAKER_USAR_AVATAR", "1") != "0"
    if usar_avatar and avatar_path is not None:
        _tam_av_sh = 610 if _tem_enigma_sh else (1120 if (_eh_geheime_sh or _eh_constelacao_sh) else 940)
        busto = obter_busto_apresentador_rgba(
            avatar_path=avatar_path,
            cor_rim_rgb=cor_rim_sh,
            tamanho=_tam_av_sh,
            usar_rim=not (_eh_geheime_sh or _eh_constelacao_sh),
        )
        if busto is not None:
            bx = (W - busto.width) // 2
            by = H - busto.height + (16 if _tem_enigma_sh else 10)
            glow_sz = 780 if _tem_enigma_sh else 1000
            yy_gl, xx_gl = np.mgrid[0:glow_sz, 0:glow_sz].astype(np.float32)
            r_gl = np.sqrt(((xx_gl - glow_sz * 0.5) / (glow_sz * 0.48)) ** 2 + ((yy_gl - glow_sz * 0.5) / (glow_sz * 0.48)) ** 2)
            a_gl = (np.clip(1.0 - r_gl, 0.0, 1.0) ** 2.0) * (46.0 if (_eh_geheime_sh or _eh_constelacao_sh) else 96.0)
            gl_arr = np.zeros((glow_sz, glow_sz, 4), dtype=np.uint8)
            gl_arr[:, :, 0] = cor_rim_sh[0]
            gl_arr[:, :, 1] = cor_rim_sh[1]
            gl_arr[:, :, 2] = cor_rim_sh[2]
            gl_arr[:, :, 3] = a_gl.astype(np.uint8)
            canvas.alpha_composite(Image.fromarray(gl_arr, "RGBA"), dest=((W - glow_sz) // 2, max(0, by - 28)))
            canvas.alpha_composite(busto, dest=(bx, by))

    # 5. Assinatura discreta dourada @insidehiddentech na base (apenas Inside Hidden Tech, igual às referências)
    if _eh_inside_sh:
        d = ImageDraw.Draw(canvas)
        h_tag = "@insidehiddentech"
        f_ht = _get_font_ms(fe, 34, bold=True)
        bb_ht = d.textbbox((0, 0), h_tag, font=f_ht)
        hw = (bb_ht[2] - bb_ht[0]) + 64
        hx = (W - hw) // 2
        hy1, hy2 = 1664, 1730
        d.rounded_rectangle((hx, hy1, hx + hw, hy2), radius=33, fill=(8, 10, 16, 225), outline=(212, 175, 55, 240), width=3)
        d.text((hx + (hw - (bb_ht[2] - bb_ht[0])) // 2 - bb_ht[0], hy1 + ((hy2 - hy1) - (bb_ht[3] - bb_ht[1])) // 2 - bb_ht[1]),
               h_tag, font=f_ht, fill=(245, 208, 100, 255))

    final_9x16 = canvas.convert("RGB")
    out_png = pasta / "shorts-thumb-frame0.png"
    final_9x16.save(out_png, "PNG")
    out_capa = pasta / "shorts-capa.jpg"
    final_9x16.save(out_capa, "JPEG", quality=96, subsampling=0, optimize=True)
    out_jpg = pasta / "youtube-thumbnail.jpg"
    for q_val in (96, 90, 84):
        final_9x16.save(out_jpg, "JPEG", quality=q_val, subsampling=0, optimize=True)
        if out_jpg.stat().st_size < 1_900_000:
            break

    # 8. Wrapper 16:9 (1920x1080) limpo para `youtube.thumbnails.set` (sem bordas neon laterais)
    try:
        W16, H16 = 1920, 1080
        card_w = int(round(H16 * (W / max(1, H))))  # 608px para 9:16
        card_img = final_9x16.resize((card_w, H16), Image.Resampling.LANCZOS)
        wing_bg = ImageOps.fit(final_9x16, (W16, H16), method=Image.Resampling.BILINEAR, centering=(0.5, 0.5))
        wing_bg = wing_bg.filter(ImageFilter.GaussianBlur(26))
        wing_bg = ImageEnhance.Brightness(wing_bg).enhance(0.30)
        wrap_16 = wing_bg.convert("RGBA")
        wrap_16.paste(card_img, ((W16 - card_w) // 2, 0))

        out_16x9 = pasta / "youtube-thumbnail-16x9.jpg"
        final_16 = wrap_16.convert("RGB")
        for q_val in (94, 88, 82):
            final_16.save(out_16x9, "JPEG", quality=q_val, subsampling=0, optimize=True)
            if out_16x9.stat().st_size < 1_900_000:
                break
    except Exception:
        pass

    return out_png

