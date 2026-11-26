#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Wrapper Python (ctypes) para o micro-módulo nativo opcional em Rust (`creator_native_rs.dll`).

Características:
  - 100% opcional: se a DLL não existir, estiver corrompida ou incompatível, `rust_disponivel()`
    retorna `False` e todo o pipeline segue automaticamente pelo fallback OpenCV/NumPy sem erro.
  - Zero-copy via ponteiros diretos `ndarray.ctypes.data` (libera o GIL durante a chamada C).
  - Respeita `VIDEO_MAKER_DISABLE_RUST=1` para desativar manualmente (A/B benchmark / diagnóstico).
"""

from __future__ import annotations

import ctypes
import os
from pathlib import Path
from typing import Optional

import numpy as np

_DLL = None
_DLL_VERSION = 0
_DLL_LOADED = False
_N_THREADS = max(2, min(4, (os.cpu_count() or 8) // 2))

_c_u8_p = ctypes.c_void_p


def _carregar_dll():
    global _DLL, _DLL_VERSION, _DLL_LOADED
    if _DLL_LOADED:
        return _DLL
    _DLL_LOADED = True

    if os.environ.get("VIDEO_MAKER_DISABLE_RUST", "").strip().lower() in ("1", "true", "yes", "on"):
        _DLL = None
        return None

    ext = ".dll" if os.name == "nt" else (".dylib" if os.uname().sysname == "Darwin" else ".so")  # type: ignore[attr-defined]
    here = Path(__file__).resolve().parent
    raiz = here.parent
    candidatos = [
        here / f"creator_native_rs{ext}",
        raiz / "native_rs" / "target" / "release" / f"creator_native_rs{ext}",
        raiz / "native_rs" / "target" / "release" / f"libcreator_native_rs{ext}",
    ]
    for cand in candidatos:
        if not cand.exists():
            continue
        try:
            lib = ctypes.CDLL(str(cand))

            lib.rs_version.argtypes = []
            lib.rs_version.restype = ctypes.c_uint32
            ver = int(lib.rs_version())
            if ver < 100:
                continue

            lib.rs_fused_vig_lut_add_bgr.argtypes = [
                _c_u8_p, _c_u8_p, _c_u8_p, _c_u8_p, _c_u8_p,
                ctypes.c_size_t, ctypes.c_size_t, ctypes.c_size_t,
            ]
            lib.rs_fused_vig_lut_add_bgr.restype = ctypes.c_int32

            lib.rs_bgr_to_yuv420.argtypes = [
                _c_u8_p, _c_u8_p,
                ctypes.c_size_t, ctypes.c_size_t, ctypes.c_size_t,
            ]
            lib.rs_bgr_to_yuv420.restype = ctypes.c_int32

            lib.rs_blend_linear_bgr.argtypes = [
                _c_u8_p, _c_u8_p, _c_u8_p, _c_u8_p,
                ctypes.c_size_t, ctypes.c_size_t, ctypes.c_size_t,
            ]
            lib.rs_blend_linear_bgr.restype = ctypes.c_int32

            if ver >= 200:
                lib.rs_alpha_over_rgba_roi.argtypes = [
                    _c_u8_p, ctypes.c_size_t, ctypes.c_size_t,
                    _c_u8_p, ctypes.c_size_t, ctypes.c_size_t,
                    ctypes.c_ssize_t, ctypes.c_ssize_t, ctypes.c_size_t,
                ]
                lib.rs_alpha_over_rgba_roi.restype = ctypes.c_int32

                lib.rs_paste_bgr_masked_into_rgba.argtypes = [
                    _c_u8_p, ctypes.c_size_t, ctypes.c_size_t,
                    _c_u8_p, ctypes.c_size_t, ctypes.c_size_t,
                    _c_u8_p,
                    ctypes.c_ssize_t, ctypes.c_ssize_t,
                    ctypes.c_int32, ctypes.c_size_t,
                ]
                lib.rs_paste_bgr_masked_into_rgba.restype = ctypes.c_int32

                lib.rs_avatar_head_maps.argtypes = [
                    _c_u8_p, _c_u8_p, _c_u8_p, _c_u8_p, _c_u8_p,
                    ctypes.c_size_t,
                    ctypes.c_float, ctypes.c_float, ctypes.c_float,
                    ctypes.c_float, ctypes.c_float, ctypes.c_float,
                ]
                lib.rs_avatar_head_maps.restype = ctypes.c_int32

                lib.rs_avatar_arm_maps.argtypes = [
                    _c_u8_p, _c_u8_p, _c_u8_p, _c_u8_p,
                    _c_u8_p, _c_u8_p, _c_u8_p, _c_u8_p, _c_u8_p,
                    ctypes.c_size_t,
                    ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_float,
                    ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_float,
                    ctypes.c_float, ctypes.c_float, ctypes.c_float,
                ]
                lib.rs_avatar_arm_maps.restype = ctypes.c_int32

            if ver >= 300:
                lib.rs_fused_vig_lut_add_bgr_low.argtypes = [
                    _c_u8_p, _c_u8_p, _c_u8_p, _c_u8_p, _c_u8_p,
                    ctypes.c_size_t, ctypes.c_size_t,
                    ctypes.c_size_t, ctypes.c_size_t,
                    ctypes.c_size_t,
                ]
                lib.rs_fused_vig_lut_add_bgr_low.restype = ctypes.c_int32

            if hasattr(lib, "rs_draw_rounded_rect_mask"):
                lib.rs_draw_rounded_rect_mask.argtypes = [
                    _c_u8_p, ctypes.c_size_t, ctypes.c_size_t,
                    ctypes.c_int32, ctypes.c_int32, ctypes.c_int32, ctypes.c_int32,
                    ctypes.c_int32, ctypes.c_uint8
                ]
                lib.rs_draw_rounded_rect_mask.restype = ctypes.c_int32

            if hasattr(lib, "rs_render_card_shadow_fill_rgba"):
                lib.rs_render_card_shadow_fill_rgba.argtypes = [
                    _c_u8_p, ctypes.c_size_t, ctypes.c_size_t,
                    ctypes.c_int32, ctypes.c_int32, ctypes.c_int32, ctypes.c_int32,
                    ctypes.c_int32, ctypes.c_uint8, ctypes.c_uint8, ctypes.c_uint8, ctypes.c_uint8,
                    ctypes.c_int32, ctypes.c_uint8
                ]
                lib.rs_render_card_shadow_fill_rgba.restype = ctypes.c_int32

            if hasattr(lib, "rs_composite_viewport_bgr_into_rgba"):
                lib.rs_composite_viewport_bgr_into_rgba.argtypes = [
                    _c_u8_p, ctypes.c_size_t, ctypes.c_size_t,
                    _c_u8_p, ctypes.c_size_t, ctypes.c_size_t,
                    _c_u8_p, ctypes.c_int32, ctypes.c_int32,
                    ctypes.c_uint8, ctypes.c_uint8, ctypes.c_uint8, ctypes.c_int32
                ]
                lib.rs_composite_viewport_bgr_into_rgba.restype = ctypes.c_int32

            if hasattr(lib, "rs_fast_cross_dissolve_rgba"):
                lib.rs_fast_cross_dissolve_rgba.argtypes = [
                    _c_u8_p, _c_u8_p, _c_u8_p, ctypes.c_size_t, ctypes.c_uint8
                ]
                lib.rs_fast_cross_dissolve_rgba.restype = ctypes.c_int32

            _DLL = lib
            _DLL_VERSION = ver
            return _DLL
        except Exception:
            continue
    _DLL = None
    return None


def rust_disponivel() -> bool:
    """Retorna True se a biblioteca nativa Rust SIMD estiver carregada e validada."""
    return _carregar_dll() is not None


def versao_rust() -> int:
    """Retorna a versão da ABI carregada (0 se indisponível)."""
    _carregar_dll()
    return _DLL_VERSION


def _validar_lut(lut: Optional[np.ndarray]) -> tuple[Optional[np.ndarray], int]:
    if lut is None:
        return None, 0
    arr = lut
    if not (isinstance(arr, np.ndarray) and arr.dtype == np.uint8 and arr.flags["C_CONTIGUOUS"]):
        arr = np.ascontiguousarray(arr, dtype=np.uint8)
    if arr.size != 768:
        return None, 0
    return arr, int(arr.ctypes.data)


def fused_vig_lut_add_bgr(
    frame_bgr: np.ndarray,
    vig_1ch: np.ndarray,
    overlay_bgr: np.ndarray,
    lut_pre: Optional[np.ndarray] = None,
    lut_post: Optional[np.ndarray] = None,
    n_threads: int = 0,
) -> np.ndarray:
    """
    Executa em 1 passada multi-thread SIMD in-place sobre `frame_bgr`:
      `lut_pre (opcional) -> * vig_1ch/255 -> lut_post (opcional) -> + overlay_bgr`.
    """
    lib = _carregar_dll()
    if lib is None:
        raise RuntimeError("creator_native_rs não disponível")

    if not (frame_bgr.dtype == np.uint8 and frame_bgr.ndim == 3 and frame_bgr.shape[2] == 3 and frame_bgr.flags["C_CONTIGUOUS"]):
        raise ValueError("frame_bgr deve ser (H, W, 3) uint8 C-contíguo")
    h, w = frame_bgr.shape[:2]

    vig = vig_1ch if (vig_1ch.dtype == np.uint8 and vig_1ch.flags["C_CONTIGUOUS"]) else np.ascontiguousarray(vig_1ch, dtype=np.uint8)
    ov = overlay_bgr if (overlay_bgr.dtype == np.uint8 and overlay_bgr.flags["C_CONTIGUOUS"]) else np.ascontiguousarray(overlay_bgr, dtype=np.uint8)
    if vig.shape != (h, w) or ov.shape != (h, w, 3):
        raise ValueError("Dimensões incompatíveis em fused_vig_lut_add_bgr")

    _lp_ref, lp_ptr = _validar_lut(lut_pre)
    _lq_ref, lq_ptr = _validar_lut(lut_post)

    nt = int(n_threads) if n_threads > 0 else _N_THREADS
    rc = lib.rs_fused_vig_lut_add_bgr(
        int(frame_bgr.ctypes.data),
        int(vig.ctypes.data),
        int(ov.ctypes.data),
        lp_ptr,
        lq_ptr,
        h,
        w,
        nt,
    )
    if rc != 0:
        raise RuntimeError(f"rs_fused_vig_lut_add_bgr retornou erro {rc}")
    return frame_bgr


def bgr_para_yuv420_into(
    bgr: np.ndarray,
    yuv_out: np.ndarray,
    n_threads: int = 0,
) -> np.ndarray:
    """Converte `bgr` (H, W, 3) uint8 em `yuv_out` ((H*3)//2, W) uint8 I420 (BT.601 studio-swing)."""
    lib = _carregar_dll()
    if lib is None:
        raise RuntimeError("creator_native_rs não disponível")

    src = bgr if (bgr.dtype == np.uint8 and bgr.flags["C_CONTIGUOUS"]) else np.ascontiguousarray(bgr, dtype=np.uint8)
    h, w = src.shape[:2]
    if (h & 1) != 0 or (w & 1) != 0:
        raise ValueError("Altura e largura devem ser pares para YUV420p")
    if not (yuv_out.dtype == np.uint8 and yuv_out.flags["C_CONTIGUOUS"] and yuv_out.size == (h * w * 3) // 2):
        raise ValueError("yuv_out deve ser ((H*3)//2, W) uint8 C-contíguo")

    nt = int(n_threads) if n_threads > 0 else _N_THREADS
    rc = lib.rs_bgr_to_yuv420(int(src.ctypes.data), int(yuv_out.ctypes.data), h, w, nt)
    if rc != 0:
        raise RuntimeError(f"rs_bgr_to_yuv420 retornou erro {rc}")
    return yuv_out


def blend_linear_bgr(
    a: np.ndarray,
    b: np.ndarray,
    mask_u8: np.ndarray,
    out: Optional[np.ndarray] = None,
    n_threads: int = 0,
) -> np.ndarray:
    """Mistura linear `out = a*(1-m) + b*m` com máscara `mask_u8` `(H, W)` uint8."""
    lib = _carregar_dll()
    if lib is None:
        raise RuntimeError("creator_native_rs não disponível")

    aa = a if (a.dtype == np.uint8 and a.flags["C_CONTIGUOUS"]) else np.ascontiguousarray(a, dtype=np.uint8)
    bb = b if (b.dtype == np.uint8 and b.flags["C_CONTIGUOUS"]) else np.ascontiguousarray(b, dtype=np.uint8)
    mm = mask_u8 if (mask_u8.dtype == np.uint8 and mask_u8.flags["C_CONTIGUOUS"]) else np.ascontiguousarray(mask_u8, dtype=np.uint8)
    h, w = aa.shape[:2]
    dst = out if (out is not None and out.shape == aa.shape and out.dtype == np.uint8 and out.flags["C_CONTIGUOUS"]) else np.empty_like(aa)

    nt = int(n_threads) if n_threads > 0 else _N_THREADS
    rc = lib.rs_blend_linear_bgr(
        int(aa.ctypes.data),
        int(bb.ctypes.data),
        int(mm.ctypes.data),
        int(dst.ctypes.data),
        h,
        w,
        nt,
    )
    if rc != 0:
        raise RuntimeError(f"rs_blend_linear_bgr retornou erro {rc}")
    return dst


def rust_v2_disponivel() -> bool:
    """Retorna True se os kernels Fase 2 (v200+) estiverem disponíveis na DLL."""
    return _carregar_dll() is not None and _DLL_VERSION >= 200


def alpha_over_rgba_roi(
    dst_rgba: np.ndarray,
    src_rgba: np.ndarray,
    pos_x: int,
    pos_y: int,
    n_threads: int = 0,
) -> None:
    """Compõe `src_rgba` (Hs, Ws, 4) sobre `dst_rgba` (Hd, Wd, 4) in-place em `(pos_x, pos_y)`."""
    lib = _carregar_dll()
    if lib is None or _DLL_VERSION < 200:
        raise RuntimeError("creator_native_rs v2 não disponível")
    dh, dw = dst_rgba.shape[:2]
    src = src_rgba if (src_rgba.dtype == np.uint8 and src_rgba.flags["C_CONTIGUOUS"]) else np.ascontiguousarray(src_rgba, dtype=np.uint8)
    sh, sw = src.shape[:2]
    nt = int(n_threads) if n_threads > 0 else _N_THREADS
    rc = lib.rs_alpha_over_rgba_roi(
        int(dst_rgba.ctypes.data), dh, dw,
        int(src.ctypes.data), sh, sw,
        int(pos_x), int(pos_y), nt,
    )
    if rc != 0:
        raise RuntimeError(f"rs_alpha_over_rgba_roi retornou erro {rc}")


def paste_bgr_masked_into_rgba(
    dst_rgba: np.ndarray,
    src_3ch: np.ndarray,
    mask_l8: np.ndarray,
    pos_x: int,
    pos_y: int,
    src_is_bgr: bool = True,
    n_threads: int = 0,
) -> None:
    """Cola painel BGR (ou RGB) direto no canvas RGBA com máscara L8 (fast-path opaco)."""
    lib = _carregar_dll()
    if lib is None or _DLL_VERSION < 200:
        raise RuntimeError("creator_native_rs v2 não disponível")
    dh, dw = dst_rgba.shape[:2]
    src = src_3ch if (src_3ch.dtype == np.uint8 and src_3ch.flags["C_CONTIGUOUS"]) else np.ascontiguousarray(src_3ch, dtype=np.uint8)
    msk = mask_l8 if (mask_l8.dtype == np.uint8 and mask_l8.flags["C_CONTIGUOUS"]) else np.ascontiguousarray(mask_l8, dtype=np.uint8)
    sh, sw = src.shape[:2]
    nt = int(n_threads) if n_threads > 0 else _N_THREADS
    rc = lib.rs_paste_bgr_masked_into_rgba(
        int(dst_rgba.ctypes.data), dh, dw,
        int(src.ctypes.data), sh, sw,
        int(msk.ctypes.data),
        int(pos_x), int(pos_y),
        1 if src_is_bgr else 0,
        nt,
    )
    if rc != 0:
        raise RuntimeError(f"rs_paste_bgr_masked_into_rgba retornou erro {rc}")


def avatar_head_maps_into(
    xg: np.ndarray,
    yg: np.ndarray,
    w_head: np.ndarray,
    mx_out: np.ndarray,
    my_out: np.ndarray,
    piv_x: float,
    piv_y: float,
    cos_r: float,
    sin_r: float,
    sway_x: float,
    nod_y: float,
) -> None:
    """Preenche `mx_out`, `my_out` (float32) de rotação/sway/aceno cervical em 1 passe SIMD."""
    lib = _carregar_dll()
    if lib is None or _DLL_VERSION < 200:
        raise RuntimeError("creator_native_rs v2 não disponível")
    n = int(xg.size)
    rc = lib.rs_avatar_head_maps(
        int(xg.ctypes.data), int(yg.ctypes.data), int(w_head.ctypes.data),
        int(mx_out.ctypes.data), int(my_out.ctypes.data),
        n,
        float(piv_x), float(piv_y), float(cos_r), float(sin_r), float(sway_x), float(nod_y),
    )
    if rc != 0:
        raise RuntimeError(f"rs_avatar_head_maps retornou erro {rc}")


def avatar_arm_maps_into(
    xg: np.ndarray,
    yg: np.ndarray,
    wl: np.ndarray,
    wr: np.ndarray,
    fl: np.ndarray,
    fr: np.ndarray,
    w_chest: Optional[np.ndarray],
    mx_out: np.ndarray,
    my_out: np.ndarray,
    dx_l: float,
    dy_l: float,
    dx_r: float,
    dy_r: float,
    f_dx_l: float,
    f_dy_l: float,
    f_dx_r: float,
    f_dy_r: float,
    chest_exp_4: float,
    half_lw: float,
    dy_chest_k: float,
) -> None:
    """Preenche `mx_out`, `my_out` (float32) de braços/dedos/tórax em 1 passe SIMD (0 alocações)."""
    lib = _carregar_dll()
    if lib is None or _DLL_VERSION < 200:
        raise RuntimeError("creator_native_rs v2 não disponível")
    n = int(xg.size)
    wc_ptr = int(w_chest.ctypes.data) if (w_chest is not None and w_chest.size == n) else 0
    rc = lib.rs_avatar_arm_maps(
        int(xg.ctypes.data), int(yg.ctypes.data),
        int(wl.ctypes.data), int(wr.ctypes.data),
        int(fl.ctypes.data), int(fr.ctypes.data),
        wc_ptr,
        int(mx_out.ctypes.data), int(my_out.ctypes.data),
        n,
        float(dx_l), float(dy_l), float(dx_r), float(dy_r),
        float(f_dx_l), float(f_dy_l), float(f_dx_r), float(f_dy_r),
        float(chest_exp_4), float(half_lw), float(dy_chest_k),
    )
    if rc != 0:
        raise RuntimeError(f"rs_avatar_arm_maps retornou erro {rc}")


def rust_v3_disponivel() -> bool:
    """Retorna True se os kernels Fase 3 (v300+: pool persistente + fusão 1/4->Full) estiverem disponíveis."""
    return _carregar_dll() is not None and _DLL_VERSION >= 300


def fused_vig_lut_add_bgr_low(
    frame_bgr: np.ndarray,
    vig_low_1ch: np.ndarray,
    overlay_low_bgr: np.ndarray,
    lut_pre: Optional[np.ndarray] = None,
    lut_post: Optional[np.ndarray] = None,
    n_threads: int = 0,
) -> np.ndarray:
    """
    Fusão in-place sobre `frame_bgr` (H, W, 3) lendo `vig_low_1ch` (sh, sw) e `overlay_low_bgr` (sh, sw, 3)
    diretamente do cache L2 com upscale bilinear separável on-the-fly (zero `cv2.resize` Full HD!).
    """
    lib = _carregar_dll()
    if lib is None or _DLL_VERSION < 300:
        raise RuntimeError("creator_native_rs v3 não disponível")

    if not (frame_bgr.dtype == np.uint8 and frame_bgr.ndim == 3 and frame_bgr.shape[2] == 3 and frame_bgr.flags["C_CONTIGUOUS"]):
        raise ValueError("frame_bgr deve ser (H, W, 3) uint8 C-contíguo")
    h, w = frame_bgr.shape[:2]

    vig = vig_low_1ch if (vig_low_1ch.dtype == np.uint8 and vig_low_1ch.flags["C_CONTIGUOUS"]) else np.ascontiguousarray(vig_low_1ch, dtype=np.uint8)
    ov = overlay_low_bgr if (overlay_low_bgr.dtype == np.uint8 and overlay_low_bgr.flags["C_CONTIGUOUS"]) else np.ascontiguousarray(overlay_low_bgr, dtype=np.uint8)
    sh, sw = vig.shape[:2]
    if ov.shape != (sh, sw, 3):
        raise ValueError("Dimensões incompatíveis entre vig_low e overlay_low")

    _lp_ref, lp_ptr = _validar_lut(lut_pre)
    _lq_ref, lq_ptr = _validar_lut(lut_post)

    nt = int(n_threads) if n_threads > 0 else _N_THREADS
    rc = lib.rs_fused_vig_lut_add_bgr_low(
        int(frame_bgr.ctypes.data),
        int(vig.ctypes.data),
        int(ov.ctypes.data),
        lp_ptr,
        lq_ptr,
        h,
        w,
        sh,
        sw,
        nt,
    )
    if rc != 0:
        raise RuntimeError(f"rs_fused_vig_lut_add_bgr_low retornou erro {rc}")
    return frame_bgr


# ==============================================================================
# v4.0.0: BINDINGS PARA CARDS, SOMBRAS E CAIXAS ARREDONDADAS
# ==============================================================================

def draw_rounded_rect_mask(
    w: int,
    h: int,
    x0: int,
    y0: int,
    x1: int,
    y1: int,
    radius: int,
    alpha: int = 255,
) -> np.ndarray:
    """Gera máscara uint8 L8 de retângulo arredondado 100% em Rust SIMD."""
    lib = _carregar_dll()
    mask = np.zeros((h, w), dtype=np.uint8)
    if lib is not None and hasattr(lib, "rs_draw_rounded_rect_mask"):
        rc = lib.rs_draw_rounded_rect_mask(
            int(mask.ctypes.data),
            int(w),
            int(h),
            int(x0),
            int(y0),
            int(x1),
            int(y1),
            int(radius),
            int(alpha),
        )
        if rc == 0:
            return mask
    # Fallback OpenCV
    import cv2
    cv2.rectangle(mask, (x0 + radius, y0), (x1 - radius, y1), int(alpha), -1)
    cv2.rectangle(mask, (x0, y0 + radius), (x1, y1 - radius), int(alpha), -1)
    for cx, cy in [(x0 + radius, y0 + radius), (x1 - radius, y0 + radius),
                   (x0 + radius, y1 - radius), (x1 - radius, y1 - radius)]:
        cv2.circle(mask, (cx, cy), radius, int(alpha), -1)
    return mask


def render_card_shadow_fill_rgba(
    rgba_canvas: np.ndarray,
    cx0: int,
    cy0: int,
    cx1: int,
    cy1: int,
    radius: int,
    fill_rgba: tuple[int, int, int, int] = (255, 255, 255, 235),
    shadow_offset_y: int = 12,
    shadow_alpha: int = 75,
) -> np.ndarray:
    """Renderiza card com cantos arredondados + sombra projetada direto no canvas RGBA em Rust nativo."""
    lib = _carregar_dll()
    h, w = rgba_canvas.shape[:2]
    if lib is not None and hasattr(lib, "rs_render_card_shadow_fill_rgba"):
        rc = lib.rs_render_card_shadow_fill_rgba(
            int(rgba_canvas.ctypes.data),
            int(w),
            int(h),
            int(cx0),
            int(cy0),
            int(cx1),
            int(cy1),
            int(radius),
            int(fill_rgba[0]),
            int(fill_rgba[1]),
            int(fill_rgba[2]),
            int(fill_rgba[3]),
            int(shadow_offset_y),
            int(shadow_alpha),
        )
        if rc == 0:
            return rgba_canvas
    return rgba_canvas


def composite_viewport_bgr_into_rgba(
    dst_rgba: np.ndarray,
    src_bgr: np.ndarray,
    mask_l8: Optional[np.ndarray],
    dst_x: int,
    dst_y: int,
    border_rgb: tuple[int, int, int] = (0, 229, 255),
    border_width: int = 2,
) -> np.ndarray:
    """
    Compõe quadro BGR cortado/redimensionado diretamente sobre o canvas RGBA (e.g. 4K vertical),
    com máscara opcional (cantos arredondados) e borda de acento na mesma passada em Rust SIMD.
    """
    lib = _carregar_dll()
    dh, dw = dst_rgba.shape[:2]
    sh, sw = src_bgr.shape[:2]
    mask_ptr = int(mask_l8.ctypes.data) if (mask_l8 is not None and mask_l8.size > 0) else 0

    if lib is not None and hasattr(lib, "rs_composite_viewport_bgr_into_rgba"):
        rc = lib.rs_composite_viewport_bgr_into_rgba(
            int(dst_rgba.ctypes.data),
            int(dw),
            int(dh),
            int(src_bgr.ctypes.data),
            int(sw),
            int(sh),
            mask_ptr,
            int(dst_x),
            int(dst_y),
            int(border_rgb[0]),
            int(border_rgb[1]),
            int(border_rgb[2]),
            int(border_width),
        )
        if rc == 0:
            return dst_rgba

    # Fallback OpenCV/NumPy
    import cv2
    src_rgb = cv2.cvtColor(src_bgr, cv2.COLOR_BGR2RGBA)
    x0 = max(0, dst_x)
    y0 = max(0, dst_y)
    x1 = min(dw, dst_x + sw)
    y1 = min(dh, dst_y + sh)
    if x1 <= x0 or y1 <= y0:
        return dst_rgba

    sx0 = x0 - dst_x
    sy0 = y0 - dst_y
    sx1 = sx0 + (x1 - x0)
    sy1 = sy0 + (y1 - y0)

    patch_rgb = src_rgb[sy0:sy1, sx0:sx1]
    if mask_l8 is not None and mask_l8.size > 0:
        patch_mask = mask_l8[sy0:sy1, sx0:sx1].astype(np.float32) / 255.0
        for c in range(3):
            dst_rgba[y0:y1, x0:x1, c] = (
                patch_rgb[:, :, c] * patch_mask + dst_rgba[y0:y1, x0:x1, c] * (1.0 - patch_mask)
            ).astype(np.uint8)
        dst_rgba[y0:y1, x0:x1, 3] = np.maximum(dst_rgba[y0:y1, x0:x1, 3], (patch_mask * 255).astype(np.uint8))
    else:
        dst_rgba[y0:y1, x0:x1, :3] = patch_rgb[:, :, :3]
        dst_rgba[y0:y1, x0:x1, 3] = 255

    if border_width > 0:
        cv2.rectangle(
            dst_rgba,
            (x0, y0),
            (x1 - 1, y1 - 1),
            (int(border_rgb[0]), int(border_rgb[1]), int(border_rgb[2]), 255),
            int(border_width),
        )
    return dst_rgba


def fast_cross_dissolve_rgba(
    dst_rgba: np.ndarray,
    src_a_rgba: np.ndarray,
    src_b_rgba: np.ndarray,
    alpha_255: int,
) -> np.ndarray:
    """
    Transição Cross-Dissolve instantânea de buffer RGBA 4K usando Rust AVX2/Rayon multi-thread.
    """
    lib = _carregar_dll()
    if lib is not None and hasattr(lib, "rs_fast_cross_dissolve_rgba"):
        total_pixels = dst_rgba.shape[0] * dst_rgba.shape[1]
        rc = lib.rs_fast_cross_dissolve_rgba(
            int(dst_rgba.ctypes.data),
            int(src_a_rgba.ctypes.data),
            int(src_b_rgba.ctypes.data),
            int(total_pixels),
            int(max(0, min(255, alpha_255))),
        )
        if rc == 0:
            return dst_rgba

    # Fallback NumPy
    alpha = max(0.0, min(1.0, alpha_255 / 255.0))
    np.add(src_a_rgba * (1.0 - alpha), src_b_rgba * alpha, out=dst_rgba, casting="unsafe")
    return dst_rgba

