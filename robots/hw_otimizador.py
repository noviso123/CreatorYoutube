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
import subprocess
from typing import Any

import cv2

from robots.hw_accel import (
    AsyncPipeFeeder,
    args_encoder_rapido,
    configurar_hardware_notebook,
    nucleos_fisicos_otimos,
    qsv_disponivel,
)
from robots.native_rs import rust_disponivel

_DIRECT_QSV_TEST: dict[str, bool] = {}


def configurar_opencv_maximo() -> dict[str, Any]:
    """Ativa otimizações SIMD do OpenCV e alinha threads ao hardware disponível."""
    configurar_hardware_notebook()
    try:
        cv2.setUseOptimized(True)
    except Exception:
        pass
    n_threads = nucleos_fisicos_otimos()
    return {
        "cpu_logicos": int(os.cpu_count() or 8),
        "threads_fisicos": int(n_threads),
        "cv2_optimized": bool(cv2.useOptimized()),
        "rust_simd": bool(rust_disponivel()),
    }


def detectar_melhor_encoder_ffmpeg(ffmpeg_exe: str = "ffmpeg") -> str:
    """Detecta se `h264_qsv` (Intel Iris Xe) codifica de fato com teste real de 1 frame; senão usa `libx264`."""
    exe = str(ffmpeg_exe or "ffmpeg")
    if exe in _DIRECT_QSV_TEST:
        return "h264_qsv" if _DIRECT_QSV_TEST[exe] else "libx264"

    ok = False
    try:
        if qsv_disponivel(exe):
            creation = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            # Valida entrada rawvideo yuv420p real + saída h264_qsv em 5s máx
            res = subprocess.run(
                [
                    exe, "-y", "-loglevel", "error", "-f", "lavfi",
                    "-i", "color=c=black:s=640x360:d=0.1:r=30",
                    "-c:v", "h264_qsv", "-preset", "veryfast", "-global_quality", "20",
                    "-pix_fmt", "nv12", "-f", "null", "-",
                ],
                capture_output=True,
                timeout=5,
                creationflags=creation,
            )
            ok = (res.returncode == 0)
    except Exception:
        ok = False

    _DIRECT_QSV_TEST[exe] = ok
    return "h264_qsv" if ok else "libx264"


def obter_args_ffmpeg_video(ffmpeg_exe: str = "ffmpeg", qualidade: int = 19) -> dict[str, Any]:
    """Retorna dicionário `{encoder, args, pix_fmt_in}` pronto para o comando FFmpeg em Full HD."""
    enc = detectar_melhor_encoder_ffmpeg(ffmpeg_exe)
    if enc == "h264_qsv":
        args = args_encoder_rapido(ffmpeg_exe, qualidade=qualidade)
    else:
        n_threads = nucleos_fisicos_otimos()
        args = [
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", str(max(16, min(28, int(qualidade)))),
            "-threads", str(n_threads),
            "-pix_fmt", "yuv420p",
        ]
    return {
        "encoder": enc,
        "args": args,
        "pix_fmt_in": "yuv420p",
    }


def criar_pipe_render(pipe_stdin, convert_yuv420: bool = True) -> AsyncPipeFeeder:
    """Cria fila assíncrona não-bloqueante para enviar frames BGR->YUV420p direto ao FFmpeg."""
    return AsyncPipeFeeder(pipe_stdin, max_queue=10, convert_yuv420=convert_yuv420)


def resumo_hardware_ativo(ffmpeg_exe: str = "ffmpeg") -> dict[str, Any]:
    """Coleta diagnóstico completo do ambiente de renderização ativo."""
    info = configurar_opencv_maximo()
    enc_cfg = obter_args_ffmpeg_video(ffmpeg_exe)
    info["ffmpeg_encoder"] = enc_cfg["encoder"]
    info["ffmpeg_args"] = enc_cfg["args"]
    info["opencl_disponivel"] = bool(cv2.ocl.haveOpenCL())
    return info
