#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Perfil e Acelerador de Hardware Físico Local (Creator Youtube).

Detecta os recursos REAIS da máquina onde está rodando (nada de valores fixos):
- CPU: nome lido do sistema + núcleos lógicos e físicos estimados
- GPU: nome lido do sistema quando possível (senão "não detectada")
- RAM: total e livre lidas do sistema (Windows/Linux/macOS, só stdlib)
- Encoders de Hardware: h264_qsv testado de fato com FFmpeg (probe real)

Fornece presets automáticos de ffmpeg, thread pool, OpenCV e Playwright.

Auditoria Frente G (05/12/2026): a versão anterior retornava valores FIXOS
(i5-1135G7, Iris Xe, 16 GB) em qualquer máquina — mentia sobre o hardware
quando rodada fora do notebook do usuário. Esta versão detecta de verdade
e devolve "não detectado" quando não consegue detectar, em vez de inventar.
"""
from __future__ import annotations

import multiprocessing
import os
import platform
import re
import subprocess
from typing import Any, Dict, List, Optional, Tuple

_HARDWARE_CACHE: Dict[str, Any] = {}


def _detectar_ram_gb() -> Tuple[float, float]:
    """Retorna (total_gb, livre_gb) reais; (0.0, 0.0) quando não for possível detectar."""
    # Windows: GlobalMemoryStatusEx (só stdlib, via ctypes)
    if os.name == "nt":
        try:
            import ctypes

            class _MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            st = _MEMORYSTATUSEX()
            st.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)):
                gb = 1024.0 ** 3
                return round(st.ullTotalPhys / gb, 2), round(st.ullAvailPhys / gb, 2)
        except Exception:
            return 0.0, 0.0
    # Linux: /proc/meminfo
    try:
        total_kb = livre_kb = 0
        with open("/proc/meminfo", encoding="utf-8") as fh:
            for linha in fh:
                if linha.startswith("MemTotal:"):
                    total_kb = int(linha.split()[1])
                elif linha.startswith("MemAvailable:"):
                    livre_kb = int(linha.split()[1])
        if total_kb > 0:
            return round(total_kb / 1024.0 ** 2, 2), round(livre_kb / 1024.0 ** 2, 2)
    except Exception:
        pass
    # macOS: sysctl hw.memsize (total; livre não é trivial sem vm_stat)
    if platform.system() == "Darwin":
        try:
            out = subprocess.run(
                ["sysctl", "-n", "hw.memsize"],
                capture_output=True, text=True, timeout=5,
            ).stdout.strip()
            total = int(out)
            if total > 0:
                return round(total / 1024.0 ** 3, 2), 0.0
        except Exception:
            pass
    return 0.0, 0.0


def _detectar_nome_cpu() -> str:
    """Nome real da CPU; 'não detectado' quando o sistema não informa."""
    if os.name == "nt":
        nome = (os.environ.get("PROCESSOR_IDENTIFIER") or "").strip()
        if nome:
            return nome
    try:
        with open("/proc/cpuinfo", encoding="utf-8") as fh:
            for linha in fh:
                if linha.startswith("model name"):
                    nome = linha.split(":", 1)[1].strip()
                    if nome:
                        return nome
    except Exception:
        pass
    nome = (platform.processor() or "").strip()
    return nome or "não detectado"


def _detectar_nome_gpu() -> str:
    """Nome real da GPU (best-effort, timeout curto); 'não detectada' se não der."""
    try:
        if os.name == "nt":
            out = subprocess.run(
                ["wmic", "path", "win32_VideoController", "get", "name"],
                capture_output=True, text=True, timeout=5,
            ).stdout
            nomes = [ln.strip() for ln in out.splitlines() if ln.strip() and ln.strip().lower() != "name"]
            if nomes:
                return nomes[0]
        else:
            out = subprocess.run(
                ["lspci"], capture_output=True, text=True, timeout=5,
            ).stdout
            for linha in out.splitlines():
                if "VGA compatible controller" in linha or "3D controller" in linha:
                    nome = re.sub(r"^.*?:\s*", "", linha).strip()
                    if nome:
                        return nome
    except Exception:
        pass
    return "não detectada"


def _nucleos_fisicos() -> int:
    """Estima núcleos físicos: pares (physical id, core id) no Linux; senão lógicos//2."""
    try:
        pares: set[Tuple[str, str]] = set()
        phys = core = ""
        with open("/proc/cpuinfo", encoding="utf-8") as fh:
            for linha in fh:
                if linha.startswith("physical id"):
                    phys = linha.split(":", 1)[1].strip()
                elif linha.startswith("core id"):
                    core = linha.split(":", 1)[1].strip()
                elif not linha.strip():
                    if phys or core:
                        pares.add((phys, core))
                    phys = core = ""
        if phys or core:
            pares.add((phys, core))
        if len(pares) >= 1:
            return max(1, len(pares))
    except Exception:
        pass
    return max(1, (multiprocessing.cpu_count() or 2) // 2)


def detectar_perfil_hardware() -> Dict[str, Any]:
    """Detecta as capacidades do hardware físico e define presets de alta performance."""
    global _HARDWARE_CACHE
    if _HARDWARE_CACHE:
        return _HARDWARE_CACHE

    cpus = multiprocessing.cpu_count() or 8
    fisicos = _nucleos_fisicos()
    # Threads de render: núcleos físicos (evita oversubscription por Hyper-Threading),
    # mesma regra de robots/hw_accel.py::nucleos_fisicos_otimos.
    threads_recomendados = max(2, min(fisicos, 8))
    ram_total, ram_livre = _detectar_ram_gb()

    # Testar disponibilidade do Intel Quick Sync Video (h264_qsv)
    encoder_video = "libx264"
    preset_x264 = "veryfast"
    suporta_qsv = False

    try:
        creation = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        cmd = ["ffmpeg", "-f", "lavfi", "-i", "color=c=black:s=256x256:d=0.1", "-c:v", "h264_qsv", "-f", "null", "-"]
        res = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=4, creationflags=creation)
        if res.returncode == 0:
            suporta_qsv = True
            encoder_video = "h264_qsv"
    except Exception:
        suporta_qsv = False

    _HARDWARE_CACHE = {
        "cpu_nome": _detectar_nome_cpu(),
        "cpu_threads": cpus,
        "cpu_fisicos": fisicos,
        "threads_render": threads_recomendados,
        "ram_gb": ram_total,
        "ram_livre_gb": ram_livre,
        "gpu_nome": _detectar_nome_gpu(),
        "suporta_qsv": suporta_qsv,
        "encoder_video": encoder_video,
        "preset_cpu": preset_x264,
        "pool_workers": max(2, cpus - 1),
    }
    return _HARDWARE_CACHE


def obter_parametros_ffmpeg_otimizados() -> List[str]:
    """Retorna argumentos de linha de comando para FFmpeg acelerado por CPU/GPU da máquina.

    Alinhado a robots/hw_accel.py::args_encoder_rapido (mesmo perfil/level/GOP,
    mesmas flags BT.709 e pix_fmt) para não haver dois "padrões YouTube High"
    diferentes no projeto. Qualidade 20 = meio-termo entre o 17 do master
    e o 23 que este arquivo usava antes (23 já perdia detalhe visível).
    """
    perfil = detectar_perfil_hardware()
    threads = str(perfil["threads_render"])
    bt709 = ["-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv"]

    if perfil["suporta_qsv"]:
        return [
            "-c:v", "h264_qsv",
            "-preset", "veryfast",
            "-global_quality", "20",
            "-profile:v", "high",
            "-level", "4.2",
            "-g", "15",
            "-bf", "2",
            "-pix_fmt", "nv12",
            *bt709,
        ]
    return [
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "19",
        "-profile:v", "high",
        "-level", "4.2",
        "-g", "15",
        "-bf", "2",
        "-threads", threads,
        "-pix_fmt", "yuv420p",
        *bt709,
    ]
