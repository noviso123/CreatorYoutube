"""
Otimizador Máximo de Hardware — Intel Core i5-1135G7 (4C/8T) + Intel Iris Xe Quick Sync.

Reutiliza os utilitários de aceleração em `robots/hw_accel.py` e expõe uma API simples
para o estúdio 2D:
- Configura OpenCV com SIMD AVX2/AVX-512 e threads físicos ideais (`configurar_opencv_maximo`).
- Detecta e valida com segurança (timeout + cache) o encoder GPU `h264_qsv`, com fallback
  multi-thread `libx264` (`detectar_melhor_encoder_ffmpeg` / `obter_args_ffmpeg_video`).
- Fornece pipe assíncrono YUV420p zero-copy (`criar_pipe_assincrono`) para renderizar
  frames em paralelo à codificação GPU/CPU no FFmpeg.
"""

from __future__ import annotations

import os
from typing import Any

try:
    import cv2
except Exception:  # OpenCV ausente: só as funções que usam cv2 ficam indisponíveis
    cv2 = None  # type: ignore

try:
    from robots.native_rs import rust_disponivel
except Exception:
    try:
        from native_rs import rust_disponivel  # type: ignore
    except Exception:
        rust_disponivel = None  # type: ignore

from robots.hw_accel import (
    AsyncPipeFeeder,
    args_encoder_rapido,
    configurar_hardware_notebook,
    nucleos_fisicos_otimos,
    qsv_disponivel,
)


def _rust_ok() -> bool:
    try:
        return bool(rust_disponivel()) if rust_disponivel is not None else False
    except Exception:
        return False


def _cv2_ocl_disponivel() -> bool:
    try:
        return bool(cv2 is not None and cv2.ocl.haveOpenCL())
    except Exception:
        return False


_DIRECT_QSV_TEST: dict[str, bool] = {}


def configurar_opencv_maximo() -> dict[str, Any]:
    """Ativa otimizações SIMD do OpenCV e alinha threads ao hardware disponível."""
    configurar_hardware_notebook()
    if cv2 is not None:
        try:
            cv2.setUseOptimized(True)
        except Exception:
            pass
    n_threads = nucleos_fisicos_otimos()
    return {
        "cpu_logicos": int(os.cpu_count() or 8),
        "threads_fisicos": int(n_threads),
        "cv2_optimized": bool(cv2.useOptimized()) if cv2 is not None else False,
        "cv2_disponivel": bool(cv2 is not None),
        "rust_simd": bool(_rust_ok()),
    }


def detectar_melhor_encoder_ffmpeg(ffmpeg_exe: str = "ffmpeg") -> str:
    """Detecta se `h264_qsv` (Intel Iris Xe) codifica de fato com teste real de 1 frame; senão usa `libx264`.

    Delega para `qsv_disponivel()` (robots/hw_accel.py), que já faz o probe
    real de encode com cache em memória e em disco. A versão anterior rodava
    um SEGUNDO probe idêntico aqui (mesmo lavfi, mesmo encoder), dobrando
    o custo de cada detecção sem validar nada a mais.
    """
    exe = str(ffmpeg_exe or "ffmpeg")
    if exe in _DIRECT_QSV_TEST:
        return "h264_qsv" if _DIRECT_QSV_TEST[exe] else "libx264"

    try:
        ok = bool(qsv_disponivel(exe))
    except Exception:
        ok = False

    _DIRECT_QSV_TEST[exe] = ok
    return "h264_qsv" if ok else "libx264"


def obter_args_ffmpeg_video(ffmpeg_exe: str = "ffmpeg", qualidade: int = 19) -> dict[str, Any]:
    """Retorna dicionário `{encoder, args, pix_fmt_in}` pronto para o comando FFmpeg em Full HD.

    O fallback libx264 agora delega para `args_encoder_rapido()` (o builder
    canônico de robots/hw_accel.py). Antes este arquivo montava seu próprio
    fallback (`-preset fast`, sem profile/level/GOP/BT.709), divergindo do
    fallback usado pelo resto do projeto (`-preset superfast` + high/4.2/
    g15/bf2/BT.709) — mesma máquina, dois "padrões" diferentes.
    """
    enc = detectar_melhor_encoder_ffmpeg(ffmpeg_exe)
    args = args_encoder_rapido(ffmpeg_exe, qualidade=qualidade)
    return {
        "encoder": enc,
        "args": args,
        "pix_fmt_in": "yuv420p",
    }


def criar_pipe_render(pipe_stdin, convert_yuv420: bool = True) -> AsyncPipeFeeder:
    """Cria fila assíncrona não-bloqueante para enviar frames BGR->YUV420p direto ao FFmpeg."""
    return AsyncPipeFeeder(pipe_stdin, max_queue=18, convert_yuv420=convert_yuv420)


def resumo_hardware_ativo(ffmpeg_exe: str = "ffmpeg") -> dict[str, Any]:
    """Coleta diagnóstico completo do ambiente de renderização ativo."""
    info = configurar_opencv_maximo()
    enc_cfg = obter_args_ffmpeg_video(ffmpeg_exe)
    info["ffmpeg_encoder"] = enc_cfg["encoder"]
    info["ffmpeg_args"] = enc_cfg["args"]
    info["opencl_disponivel"] = bool(_cv2_ocl_disponivel())
    return info
