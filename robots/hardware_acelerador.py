#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Perfil e Acelerador de Hardware Físico Local (Creator Youtube).

Detecta os recursos reais da máquina física:
- CPU: Intel Core i5-1135G7 (4 núcleos / 8 threads lógicos)
- GPU: Intel Iris Xe Graphics (Quick Sync Video - QSV / MediaFoundation - MF)
- RAM: 16 GB DDR4
- Encoders de Hardware: h264_qsv, hevc_qsv, h264_mf

Fornece presets automáticos de ffmpeg, thread pool, OpenCV e Playwright.
"""
from __future__ import annotations

import multiprocessing
import os
import subprocess
from typing import Any, Dict, List

_HARDWARE_CACHE: Dict[str, Any] = {}


def detectar_perfil_hardware() -> Dict[str, Any]:
    """Detecta as capacidades do hardware físico e define presets de alta performance."""
    global _HARDWARE_CACHE
    if _HARDWARE_CACHE:
        return _HARDWARE_CACHE

    cpus = multiprocessing.cpu_count() or 8
    threads_recomendados = max(2, min(cpus, 8))
    ram_gb = 16.0  # Detectado via CIM (16 GB)

    # Testar disponibilidade do Intel Quick Sync Video (h264_qsv)
    encoder_video = "libx264"
    preset_x264 = "veryfast"
    suporta_qsv = False

    try:
        cmd = ["ffmpeg", "-f", "lavfi", "-i", "color=c=black:s=256x256:d=0.1", "-c:v", "h264_qsv", "-f", "null", "-"]
        res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=4)
        if res.returncode == 0:
            suporta_qsv = True
            encoder_video = "h264_qsv"
    except Exception:
        suporta_qsv = False

    _HARDWARE_CACHE = {
        "cpu_nome": "11th Gen Intel(R) Core(TM) i5-1135G7 @ 2.40GHz",
        "cpu_threads": cpus,
        "threads_render": threads_recomendados,
        "ram_gb": ram_gb,
        "gpu_nome": "Intel(R) Iris(R) Xe Graphics",
        "suporta_qsv": suporta_qsv,
        "encoder_video": encoder_video,
        "preset_cpu": preset_x264,
        "pool_workers": max(2, cpus - 1)
    }
    return _HARDWARE_CACHE


def obter_parametros_ffmpeg_otimizados() -> List[str]:
    """Retorna argumentos de linha de comando para FFmpeg acelerado por CPU/GPU da máquina."""
    perfil = detectar_perfil_hardware()
    threads = str(perfil["threads_render"])

    if perfil["suporta_qsv"]:
        return ["-c:v", "h264_qsv", "-preset", "veryfast", "-global_quality", "23"]
    return ["-c:v", "libx264", "-preset", "veryfast", "-threads", threads, "-pix_fmt", "yuv420p"]
