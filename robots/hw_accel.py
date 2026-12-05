#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==============================================================================
   ACELERAÇÃO MÁXIMA DE HARDWARE — CORE i5-1135G7 (4C/8T) + IRIS Xe (QSV VPP)
==============================================================================
Centraliza otimizações de CPU, GPU e I/O paralelo (sem perda de qualidade):
  1. `configurar_hardware_notebook()`: ajusta threads OpenCV/OMP/BLAS aos
     núcleos físicos (evita oversubscription e throttling térmico em 4C/8T),
     reserva a iGPU Iris Xe 100% para Intel Quick Sync (sem contenção OpenCL)
     e eleva prioridade do processo sem travar o Windows.
  2. `qsv_disponivel()` / `args_encoder_rapido()` / `args_master_4k_hw()`:
     valida (com cache persistente em disco) o pipeline 100% GPU via DXVA2 +
     `vpp_qsv` (`scale_mode=hq:detail=25`) + `h264_qsv`/`hevc_qsv`, com
     fallback AVX2 `unsharp@1080p + zscale=lanczos` e `libx264`.
  3. `AsyncPipeFeeder`: fila assíncrona com ring-buffer pré-alocado (zero
     churn de `tobytes()`), conversão opcional `BGR -> YUV420p` (corta 50% da
     banda do pipe no Windows) e escrita em blocos de 4 MB alinhados ao L3.

  Nota (Frente G, 05/12/2026): o OpenCV é importado de forma preguiçosa
  (`cv2 = None` quando ausente). As funções puras de FFmpeg (probes QSV,
  args de encoder, trava de energia) funcionam sem OpenCV; só a conversão
  BGR->YUV420p usa fallback NumPy e a detecção de GPU via OpenCL fica
  indisponível.
==============================================================================
"""
from __future__ import annotations

import gc
import json
import os
import queue
import shutil
import subprocess
import sys
import threading
from pathlib import Path
from typing import IO, Any

try:
    import cv2
except Exception:  # OpenCV ausente: só as funções que usam cv2 ficam indisponíveis
    cv2 = None  # type: ignore

import numpy as np

_CONFIGURADO = False
_QSV_PROBE_CACHE: dict[str, str] = {}
_QSV_4K_CACHE: dict[str, bool] = {}
_QSV_VPP_4K_CACHE: dict[tuple[str, int, int], bool] = {}
_QSV_HDR10_CACHE: dict[str, bool] = {}
_QSV_VPP_HDR10_CACHE: dict[tuple[str, int, int], bool] = {}
_PERFIL_HW_CACHE: dict[str, Any] | None = None
_PROBE_LOCK = threading.Lock()
_DISK_CACHE_LOADED = False
_DISK_CACHE_DATA: dict[str, Any] = {}

_ROOT_DIR = Path(__file__).resolve().parent.parent
_PROBE_CACHE_FILE = _ROOT_DIR / "content" / ".hw_probe_cache.json"


def _exe_fingerprint(ffmpeg_exe: str) -> str:
    exe = str(ffmpeg_exe or "ffmpeg")
    # Nome nu ("ffmpeg") não tem stat: resolve para o caminho real, senão
    # duas versões diferentes do FFmpeg no PATH compartilhariam a mesma
    # chave de cache e o probe ficaria obsoleto após upgrade/troca.
    if os.sep not in exe and "/" not in exe:
        exe = shutil.which(exe) or exe
    try:
        st = os.stat(exe)
        return f"{exe}|{st.st_size}|{int(st.st_mtime)}"
    except Exception:
        return exe


def _load_disk_probe_cache() -> dict[str, Any]:
    global _DISK_CACHE_LOADED, _DISK_CACHE_DATA
    if _DISK_CACHE_LOADED:
        return _DISK_CACHE_DATA
    _DISK_CACHE_LOADED = True
    try:
        if _PROBE_CACHE_FILE.exists():
            raw = json.loads(_PROBE_CACHE_FILE.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                _DISK_CACHE_DATA = raw
    except Exception:
        _DISK_CACHE_DATA = {}
    return _DISK_CACHE_DATA


def _save_disk_probe_cache() -> None:
    try:
        _PROBE_CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
        _PROBE_CACHE_FILE.write_text(
            json.dumps(_DISK_CACHE_DATA, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except Exception:
        pass


def _ram_total_livre_gb() -> tuple[float, float]:
    """Lê memória RAM total e livre (GB). Windows via Win32, Linux via /proc/meminfo,
    macOS via sysctl (só total). Retorna (0.0, 0.0) quando não for possível detectar."""
    if os.name == "nt":
        return _ram_windows_gb()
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
    if sys.platform == "darwin":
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


def _ram_windows_gb() -> tuple[float, float]:
    """Lê memória RAM total e livre (GB) via Win32 `GlobalMemoryStatusEx`."""
    if os.name != "nt":
        return 0.0, 0.0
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
        pass
    return 0.0, 0.0


# Constantes oficiais da Win32 Power Management API
ES_CONTINUOUS: int = 0x80000000
ES_SYSTEM_REQUIRED: int = 0x00000001
ES_DISPLAY_REQUIRED: int = 0x00000002
ES_AWAYMODE_REQUIRED: int = 0x00000040
ABOVE_NORMAL_PRIORITY_CLASS: int = 0x00008000


def ativar_modo_alto_desempenho_windows(manter_display: bool = False) -> bool:
    """
    Impede suspensão do sistema, corte de clock de CPU/GPU e economia de energia ociosa do Windows
    durante a renderização e processamento dos vídeos em notebooks e PCs Windows 11.
    Utiliza SetThreadExecutionState com ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_AWAYMODE_REQUIRED
    e eleva a classe de prioridade do processo para ABOVE_NORMAL.
    """
    if os.name != "nt":
        return False
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        kernel32.SetThreadExecutionState.argtypes = [ctypes.c_uint32]
        kernel32.SetThreadExecutionState.restype = ctypes.c_uint32

        flags = ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_AWAYMODE_REQUIRED
        if manter_display:
            flags |= ES_DISPLAY_REQUIRED

        res = kernel32.SetThreadExecutionState(flags)

        # Ajusta prioridade do processo para evitar throttling em segundo plano
        try:
            kernel32.GetCurrentProcess.restype = ctypes.c_void_p
            kernel32.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
            kernel32.SetPriorityClass.restype = ctypes.c_bool
            kernel32.SetPriorityClass(kernel32.GetCurrentProcess(), ABOVE_NORMAL_PRIORITY_CLASS)
        except Exception:
            pass

        return bool(res)
    except Exception:
        return False


def desativar_modo_alto_desempenho_windows() -> bool:
    """
    Restaura o estado normal de gerenciamento de energia do Windows após o término das renderizações.
    """
    if os.name != "nt":
        return False
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        kernel32.SetThreadExecutionState.argtypes = [ctypes.c_uint32]
        kernel32.SetThreadExecutionState.restype = ctypes.c_uint32

        res = kernel32.SetThreadExecutionState(ES_CONTINUOUS)

        # Restaura prioridade NORMAL_PRIORITY_CLASS = 0x00000020
        try:
            kernel32.GetCurrentProcess.restype = ctypes.c_void_p
            kernel32.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
            kernel32.SetPriorityClass.restype = ctypes.c_bool
            kernel32.SetPriorityClass(kernel32.GetCurrentProcess(), 0x00000020)
        except Exception:
            pass

        return bool(res)
    except Exception:
        return False


class TravaEnergiaWindows:
    """
    Context manager seguro para garantir que a trava de energia do Windows
    fique ativa durante toda a execução de um bloco de renderização e seja
    restaurada automaticamente ao final (mesmo em caso de erro).
    """

    def __init__(self, manter_display: bool = False):
        self.manter_display = manter_display

    def __enter__(self):
        ativar_modo_alto_desempenho_windows(manter_display=self.manter_display)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        desativar_modo_alto_desempenho_windows()


def liberar_memoria_entre_etapas() -> None:
    """Coleta objetos Python temporários entre etapas pesadas para evitar swap em SSD."""
    try:
        if cv2 is not None and cv2.ocl.haveOpenCL() and cv2.ocl.useOpenCL():
            cv2.ocl.finish()
    except Exception:
        pass
    try:
        gc.collect()
    except Exception:
        pass


def _nucleos_fisicos() -> int:
    """Estima núcleos físicos: pares (physical id, core id) no Linux; senão lógicos//2.

    A regra antiga (lógicos // 2) subestima máquinas sem Hyper-Threading
    (ex.: VM com 4 vCPUs sem HT virava "2 núcleos físicos").
    """
    try:
        pares: set[tuple[str, str]] = set()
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
    return max(1, (int(os.cpu_count() or 2)) // 2)


def nucleos_fisicos_otimos() -> int:
    """Retorna contagem ótima de threads alinhada aos núcleos físicos (evita contenção HT/TDP)."""
    cpu_log = max(2, int(os.cpu_count() or 8))
    fisicos = _nucleos_fisicos()
    return max(2, min(fisicos, cpu_log)) if cpu_log >= 4 else cpu_log


def configurar_hardware_notebook() -> None:
    """
    Configura OpenCV (AVX2/AVX-512 em núcleos físicos), runtime OpenMP/BLAS e prioridade.
    Mantém OpenCL desativado no OpenCV para dedicar 100% da Iris Xe ao Quick Sync (`vpp_qsv`/`h264_qsv`).
    """
    global _CONFIGURADO
    if _CONFIGURADO:
        return
    _CONFIGURADO = True
    n_phys = nucleos_fisicos_otimos()
    os.environ.setdefault("OMP_NUM_THREADS", str(n_phys))
    os.environ.setdefault("OPENBLAS_NUM_THREADS", str(n_phys))
    os.environ.setdefault("MKL_NUM_THREADS", str(n_phys))
    os.environ.setdefault("NUMEXPR_NUM_THREADS", str(n_phys))
    os.environ.setdefault("OMP_PROC_BIND", "true")
    os.environ.setdefault("OMP_WAIT_POLICY", "PASSIVE")
    if cv2 is not None:
        try:
            cv2.setUseOptimized(True)
        except Exception:
            pass
        try:
            cv2.setNumThreads(n_phys)
        except Exception:
            pass
        try:
            # Nenhum módulo usa cv2.UMat; desligar OpenCL evita competição de VRAM/filas com Intel QSV
            if cv2.ocl.haveOpenCL():
                cv2.ocl.setUseOpenCL(False)
        except Exception:
            pass
    if os.name == "nt":
        try:
            import ctypes

            # ABOVE_NORMAL_PRIORITY_CLASS (0x00008000): prioridade sem travar responsividade do SO
            h_proc = ctypes.windll.kernel32.GetCurrentProcess()
            ctypes.windll.kernel32.SetPriorityClass(h_proc, 0x00008000)
        except Exception:
            pass
    ativar_modo_alto_desempenho_windows()


# zscale com colorspace de entrada/saída EXPLÍCITO (BT.709).
# Motivo (Frente G, 05/12/2026): o pipe do projeto alimenta o FFmpeg com rawvideo,
# cujos frames não carregam metadados de colorspace. Um `zscale=w=..:h=..:filter=lanczos`
# sem parâmetros falha nesse caso com "no path between colorspaces" (erro 3074 do
# zimg) e derruba o render 4K inteiro no fallback sem QSV. Com os parâmetros
# explícitos o upscale funciona com qualquer entrada. O HDR10 usa o mesmo
# zscale 709->709 e só marca BT.2020/HLG depois (format=p010le + setparams),
# preservando o comportamento original do projeto.
_ZSCALE_709 = (
    "zscale=w={w}:h={h}:filter=lanczos"
    ":matrixin=709:primariesin=709:transferin=709:rangein=tv"
    ":matrix=709:primaries=709:transfer=709:range=tv"
)


def _vf_upscale_4k(out_w: int, out_h: int, hdr10: bool = False) -> str:
    vf = f"unsharp=3:3:0.32:3:3:0.0,{_ZSCALE_709.format(w=out_w, h=out_h)}"
    if hdr10:
        vf += ",format=p010le,setparams=color_primaries=bt2020:color_trc=arib-std-b67:colorspace=bt2020nc"
    return vf


def _probe_qsv_profile(ffmpeg_exe: str) -> str:
    """Retorna 'fast', 'basic' ou '' conforme suporte real do driver Intel QSV (com cache em disco)."""
    exe = str(ffmpeg_exe or "ffmpeg")
    with _PROBE_LOCK:
        cached = _QSV_PROBE_CACHE.get(exe)
        if cached is not None:
            return cached
        fp = _exe_fingerprint(exe)
        disk = _load_disk_probe_cache()
        entry = disk.get(fp)
        if isinstance(entry, dict) and "qsv_profile" in entry:
            val = str(entry["qsv_profile"])
            _QSV_PROBE_CACHE[exe] = val
            return val

        creation = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        res_profile = ""
        for profile, extra in (
            ("fast", ["-preset", "veryfast", "-global_quality", "21", "-async_depth", "4", "-look_ahead", "0", "-pix_fmt", "nv12"]),
            ("basic", ["-preset", "veryfast", "-global_quality", "21", "-pix_fmt", "nv12"]),
        ):
            try:
                r = subprocess.run(
                    [exe, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=640x360:d=0.1",
                     "-c:v", "h264_qsv", *extra, "-f", "null", "-"],
                    capture_output=True,
                    timeout=6,
                    creationflags=creation,
                )
                if r.returncode == 0:
                    res_profile = profile
                    break
            except Exception:
                pass

        _QSV_PROBE_CACHE[exe] = res_profile
        disk.setdefault(fp, {})["qsv_profile"] = res_profile
        _save_disk_probe_cache()
        return res_profile


def qsv_disponivel(ffmpeg_exe: str) -> bool:
    """Retorna True se o encoder GPU Intel Quick Sync (h264_qsv) estiver operacional."""
    return bool(_probe_qsv_profile(ffmpeg_exe))


def args_audio_youtube_master(bitrate: str = "384k") -> list[str]:
    """Especificação oficial YouTube Studio: AAC-LC 48 kHz Estéreo 384 kbps."""
    return ["-c:a", "aac", "-profile:a", "aac_low", "-ar", "48000", "-ac", "2", "-b:a", str(bitrate)]


def args_mp4_youtube_flags() -> list[str]:
    """Contêiner MP4 padrão YouTube: sem listas de edição (`-use_editlist 0`) e átomo moov no início."""
    return ["-use_editlist", "0", "-movflags", "+faststart"]


def args_h264_bt709_bsf() -> list[str]:
    """Bitstream filter H.264 para fixar metadados completos BT.709 (tv) sem reencodar vídeo (`-c:v copy`)."""
    return ["-bsf:v", "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0"]


def args_encoder_rapido(ffmpeg_exe: str, qualidade: int = 17) -> list[str]:
    """Monta argumentos otimizados de vídeo (`h264_qsv` GPU ou `libx264` multi-thread) no padrão YouTube High."""
    q = max(16, min(28, int(qualidade)))
    profile = _probe_qsv_profile(ffmpeg_exe)
    bt709 = ["-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv"]
    if profile == "fast":
        return [
            "-c:v", "h264_qsv",
            "-preset", "veryfast",
            "-global_quality", str(q),
            "-profile:v", "high",
            "-level", "4.2",
            "-g", "15",
            "-bf", "2",
            "-async_depth", "4",
            "-look_ahead", "0",
            "-pix_fmt", "nv12",
            *bt709,
        ]
    if profile == "basic":
        return [
            "-c:v", "h264_qsv",
            "-preset", "veryfast",
            "-global_quality", str(q),
            "-profile:v", "high",
            "-level", "4.2",
            "-g", "15",
            "-bf", "2",
            "-pix_fmt", "nv12",
            *bt709,
        ]
    n_threads = nucleos_fisicos_otimos()
    return [
        "-c:v", "libx264",
        "-preset", "superfast",
        "-crf", str(max(16, q - 1)),
        "-profile:v", "high",
        "-level", "4.2",
        "-g", "15",
        "-bf", "2",
        "-flags", "+cgop",
        "-coder", "1",
        "-threads", str(n_threads),
        "-pix_fmt", "yuv420p",
        *bt709,
    ]


def _probe_qsv_4k(ffmpeg_exe: str) -> bool:
    """Valida se o encoder Intel Quick Sync (`h264_qsv`) suporta masterização 4K (3840x2160)."""
    exe = str(ffmpeg_exe or "ffmpeg")
    with _PROBE_LOCK:
        if exe in _QSV_4K_CACHE:
            return _QSV_4K_CACHE[exe]
        fp = _exe_fingerprint(exe)
        disk = _load_disk_probe_cache()
        entry = disk.get(fp)
        if isinstance(entry, dict) and "qsv_4k" in entry:
            ok = bool(entry["qsv_4k"])
            _QSV_4K_CACHE[exe] = ok
            return ok
        creation = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        ok = False
        try:
            r = subprocess.run(
                [
                    exe, "-y", "-loglevel", "error", "-f", "lavfi",
                    "-i", "color=c=black:s=3840x2160:d=0.1:r=30",
                    "-c:v", "h264_qsv", "-preset", "veryfast", "-global_quality", "18",
                    "-async_depth", "4", "-look_ahead", "0", "-pix_fmt", "nv12",
                    "-f", "null", "-",
                ],
                capture_output=True,
                timeout=8,
                creationflags=creation,
            )
            ok = r.returncode == 0
        except Exception:
            ok = False
        _QSV_4K_CACHE[exe] = ok
        disk.setdefault(fp, {})["qsv_4k"] = ok
        _save_disk_probe_cache()
        return ok


def _probe_qsv_vpp_4k(ffmpeg_exe: str, out_w: int = 3840, out_h: int = 2160) -> bool:
    """Valida upscale + nitidez 100% em GPU fixa (`dxva2` + `vpp_qsv` -> `h264_qsv`)."""
    exe = str(ffmpeg_exe or "ffmpeg")
    key = (exe, int(out_w), int(out_h))
    with _PROBE_LOCK:
        if key in _QSV_VPP_4K_CACHE:
            return _QSV_VPP_4K_CACHE[key]
        fp = _exe_fingerprint(exe)
        dkey = f"qsv_vpp_{out_w}x{out_h}"
        disk = _load_disk_probe_cache()
        entry = disk.get(fp)
        if isinstance(entry, dict) and dkey in entry:
            ok = bool(entry[dkey])
            _QSV_VPP_4K_CACHE[key] = ok
            return ok
        in_w, in_h = (1920, 1080) if out_w >= out_h else (1080, 1920)
        creation = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        ok = False
        try:
            r = subprocess.run(
                [
                    exe, "-y", "-loglevel", "error",
                    "-init_hw_device", "qsv=qs:hw,child_device_type=dxva2",
                    "-filter_hw_device", "qs",
                    "-f", "lavfi", "-i", f"color=c=black:s={in_w}x{in_h}:d=0.1:r=30,format=yuv420p",
                    "-vf", f"format=nv12,hwupload=extra_hw_frames=16,vpp_qsv=w={out_w}:h={out_h}:scale_mode=hq:detail=25",
                    "-c:v", "h264_qsv", "-preset", "veryfast", "-global_quality", "18",
                    "-async_depth", "6", "-look_ahead", "0",
                    "-f", "null", "-",
                ],
                capture_output=True,
                timeout=8,
                creationflags=creation,
            )
            ok = r.returncode == 0
        except Exception:
            ok = False
        _QSV_VPP_4K_CACHE[key] = ok
        disk.setdefault(fp, {})[dkey] = ok
        _save_disk_probe_cache()
        return ok


def _probe_hevc_qsv_hdr10(ffmpeg_exe: str) -> bool:
    """Valida se o encoder Intel Quick Sync HEVC suporta 4K 10-bit (`main10` + `p010le`) para HDR HLG."""
    exe = str(ffmpeg_exe or "ffmpeg")
    with _PROBE_LOCK:
        if exe in _QSV_HDR10_CACHE:
            return _QSV_HDR10_CACHE[exe]
        fp = _exe_fingerprint(exe)
        disk = _load_disk_probe_cache()
        entry = disk.get(fp)
        if isinstance(entry, dict) and "qsv_hdr10" in entry:
            ok = bool(entry["qsv_hdr10"])
            _QSV_HDR10_CACHE[exe] = ok
            return ok
        creation = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        ok = False
        try:
            # IMPORTANTE: o probe usa EXATAMENTE a cadeia de filtros do comando real
            # (unsharp + zscale com colorspace explícito + format=p010le + setparams).
            # Antes usava `scale=`, então um FFmpeg sem libzimg — ou com o zscale
            # quebrado por falta de metadados de colorspace — passava no probe
            # e falhava no render HDR10.
            r = subprocess.run(
                [
                    exe, "-y", "-loglevel", "error", "-f", "lavfi",
                    "-i", "color=c=black:s=1920x1080:d=0.1:r=30,format=bgr24",
                    "-vf", _vf_upscale_4k(3840, 2160, hdr10=True),
                    "-c:v", "hevc_qsv", "-profile:v", "main10", "-preset", "veryfast",
                    "-global_quality", "18", "-pix_fmt", "p010le",
                    "-f", "null", "-",
                ],
                capture_output=True,
                timeout=8,
                creationflags=creation,
            )
            ok = r.returncode == 0
        except Exception:
            ok = False
        _QSV_HDR10_CACHE[exe] = ok
        disk.setdefault(fp, {})["qsv_hdr10"] = ok
        _save_disk_probe_cache()
        return ok


def _probe_qsv_vpp_hdr10(ffmpeg_exe: str, out_w: int = 3840, out_h: int = 2160) -> bool:
    """Valida pipeline 100% GPU `dxva2` + `vpp_qsv` (p010le) -> `hevc_qsv` main10."""
    exe = str(ffmpeg_exe or "ffmpeg")
    key = (exe, int(out_w), int(out_h))
    with _PROBE_LOCK:
        if key in _QSV_VPP_HDR10_CACHE:
            return _QSV_VPP_HDR10_CACHE[key]
        fp = _exe_fingerprint(exe)
        dkey = f"qsv_vpp_hdr10_{out_w}x{out_h}"
        disk = _load_disk_probe_cache()
        entry = disk.get(fp)
        if isinstance(entry, dict) and dkey in entry:
            ok = bool(entry[dkey])
            _QSV_VPP_HDR10_CACHE[key] = ok
            return ok
        in_w, in_h = (1920, 1080) if out_w >= out_h else (1080, 1920)
        creation = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        ok = False
        try:
            r = subprocess.run(
                [
                    exe, "-y", "-loglevel", "error",
                    "-init_hw_device", "qsv=qs:hw,child_device_type=dxva2",
                    "-filter_hw_device", "qs",
                    "-f", "lavfi", "-i", f"color=c=black:s={in_w}x{in_h}:d=0.1:r=30,format=yuv420p",
                    "-vf", f"format=nv12,hwupload=extra_hw_frames=32,vpp_qsv=w={out_w}:h={out_h}:format=p010le:scale_mode=hq:detail=25",
                    "-c:v", "hevc_qsv", "-profile:v", "main10", "-preset", "veryfast",
                    "-global_quality", "18", "-async_depth", "6", "-look_ahead", "0",
                    "-f", "null", "-",
                ],
                capture_output=True,
                timeout=8,
                creationflags=creation,
            )
            ok = r.returncode == 0
        except Exception:
            ok = False
        _QSV_VPP_HDR10_CACHE[key] = ok
        disk.setdefault(fp, {})[dkey] = ok
        _save_disk_probe_cache()
        return ok


def args_master_4k_hw(
    ffmpeg_exe: str,
    largura: int,
    altura: int,
    qualidade: int = 18,
    ativar_4k: bool | None = None,
) -> tuple[list[str], list[str], list[str], tuple[int, int], bool]:
    """
    Retorna `(pre_input_args, vf_args, encoder_args, (out_w, out_h), usar_yuv420_pipe)`
    para masterização 4K UHD com aceleração total em GPU (`dxva2` + `vpp_qsv`) quando disponível.
    - Quando `usar_yuv420_pipe` é True, o chamador deve passar `-pix_fmt yuv420p` no `-i -`
      e `AsyncPipeFeeder(..., convert_yuv420=True)`, reduzindo em 50% a banda do pipe.
    """
    if ativar_4k is None:
        ativar_4k = os.environ.get("VIDEO_MAKER_4K_MASTER", "0").strip() == "1"

    q = max(16, min(28, int(qualidade)))
    if not ativar_4k:
        return ([], [], args_encoder_rapido(ffmpeg_exe, qualidade=q), (int(largura), int(altura)), True)

    out_w, out_h = (3840, 2160) if int(largura) >= int(altura) else (2160, 3840)
    usar_hdr10 = os.environ.get("VIDEO_MAKER_HDR10_YOUTUBE", "0").strip() == "1"
    usar_vpp_env = os.environ.get("VIDEO_MAKER_QSV_VPP", "1").strip() != "0"

    if usar_hdr10:
        if usar_vpp_env and _probe_qsv_vpp_hdr10(ffmpeg_exe, out_w, out_h):
            pre_args = ["-init_hw_device", "qsv=qs:hw,child_device_type=dxva2", "-filter_hw_device", "qs"]
            vf_args = [
                "-vf",
                f"format=nv12,hwupload=extra_hw_frames=32,vpp_qsv=w={out_w}:h={out_h}:format=p010le:scale_mode=hq:detail=25",
            ]
            v_args = [
                "-c:v", "hevc_qsv",
                "-profile:v", "main10",
                "-preset", "veryfast",
                "-global_quality", str(q),
                "-async_depth", "6",
                "-look_ahead", "0",
                "-tag:v", "hvc1",
                "-color_primaries", "bt2020",
                "-color_trc", "arib-std-b67",
                "-colorspace", "bt2020nc",
            ]
            return (pre_args, vf_args, v_args, (out_w, out_h), True)
        if _probe_hevc_qsv_hdr10(ffmpeg_exe):
            filter_threads = nucleos_fisicos_otimos()
            vf_args = [
                "-filter_threads", str(filter_threads),
                "-vf",
                _vf_upscale_4k(out_w, out_h, hdr10=True),
            ]
            v_args = [
                "-c:v", "hevc_qsv",
                "-profile:v", "main10",
                "-preset", "veryfast",
                "-global_quality", str(q),
                "-async_depth", "6",
                "-look_ahead", "0",
                "-pix_fmt", "p010le",
                "-tag:v", "hvc1",
                "-color_primaries", "bt2020",
                "-color_trc", "arib-std-b67",
                "-colorspace", "bt2020nc",
            ]
            return ([], vf_args, v_args, (out_w, out_h), True)

    bt709 = ["-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv"]
    if usar_vpp_env and _probe_qsv_vpp_4k(ffmpeg_exe, out_w, out_h):
        pre_args = ["-init_hw_device", "qsv=qs:hw,child_device_type=dxva2", "-filter_hw_device", "qs"]
        vf_args = [
            "-vf",
            f"format=nv12,hwupload=extra_hw_frames=16,vpp_qsv=w={out_w}:h={out_h}:scale_mode=hq:detail=25",
        ]
        v_args = [
            "-c:v", "h264_qsv",
            "-preset", "veryfast",
            "-global_quality", str(q),
            "-profile:v", "high",
            "-level", "5.1",
            "-g", "15",
            "-bf", "2",
            "-async_depth", "4",
            "-look_ahead", "0",
            *bt709,
        ]
        return (pre_args, vf_args, v_args, (out_w, out_h), True)

    # Fallback otimizado sem vpp_qsv: unsharp@1080p antes de zscale=lanczos (2.7x mais rápido que swscale+unsharp@4K)
    filter_threads = nucleos_fisicos_otimos()
    vf_args = [
        "-filter_threads", str(filter_threads),
        "-vf",
        _vf_upscale_4k(out_w, out_h),
    ]
    if _probe_qsv_4k(ffmpeg_exe):
        v_args = [
            "-c:v", "h264_qsv",
            "-preset", "veryfast",
            "-global_quality", str(q),
            "-profile:v", "high",
            "-level", "5.1",
            "-g", "15",
            "-bf", "2",
            "-async_depth", "6",
            "-look_ahead", "0",
            "-pix_fmt", "nv12",
            *bt709,
        ]
    else:
        n_threads = nucleos_fisicos_otimos()
        v_args = [
            "-c:v", "libx264",
            "-preset", "superfast",
            "-crf", str(max(16, q - 1)),
            "-profile:v", "high",
            "-level", "5.1",
            "-g", "15",
            "-bf", "2",
            "-flags", "+cgop",
            "-coder", "1",
            "-threads", str(n_threads),
            "-pix_fmt", "yuv420p",
            *bt709,
        ]
    return ([], vf_args, v_args, (out_w, out_h), True)


def args_master_4k(
    ffmpeg_exe: str,
    largura: int,
    altura: int,
    qualidade: int = 18,
    ativar_4k: bool | None = None,
) -> tuple[list[str], list[str], tuple[int, int]]:
    """
    Compatibilidade retroativa: retorna `(vf_args, encoder_args, (out_w, out_h))`
    sem depender de argumentos pré-input (usa `unsharp@1080p + zscale=lanczos` + QSV).
    """
    if ativar_4k is None:
        ativar_4k = os.environ.get("VIDEO_MAKER_4K_MASTER", "0").strip() == "1"

    q = max(16, min(28, int(qualidade)))
    if not ativar_4k:
        return ([], args_encoder_rapido(ffmpeg_exe, qualidade=q), (int(largura), int(altura)))

    out_w, out_h = (3840, 2160) if int(largura) >= int(altura) else (2160, 3840)
    filter_threads = nucleos_fisicos_otimos()
    usar_hdr10 = os.environ.get("VIDEO_MAKER_HDR10_YOUTUBE", "0").strip() == "1"

    if usar_hdr10 and _probe_hevc_qsv_hdr10(ffmpeg_exe):
        vf_args = [
            "-filter_threads", str(filter_threads),
            "-vf",
            _vf_upscale_4k(out_w, out_h, hdr10=True),
        ]
        v_args = [
            "-c:v", "hevc_qsv",
            "-profile:v", "main10",
            "-preset", "veryfast",
            "-global_quality", str(q),
            "-async_depth", "6",
            "-look_ahead", "0",
            "-pix_fmt", "p010le",
            "-tag:v", "hvc1",
            "-color_primaries", "bt2020",
            "-color_trc", "arib-std-b67",
            "-colorspace", "bt2020nc",
        ]
        return (vf_args, v_args, (out_w, out_h))

    vf_args = [
        "-filter_threads", str(filter_threads),
        "-vf",
        _vf_upscale_4k(out_w, out_h),
    ]
    bt709 = ["-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv"]
    if _probe_qsv_4k(ffmpeg_exe):
        v_args = [
            "-c:v", "h264_qsv",
            "-preset", "veryfast",
            "-global_quality", str(q),
            "-profile:v", "high",
            "-level", "5.1",
            "-g", "15",
            "-bf", "2",
            "-async_depth", "6",
            "-look_ahead", "0",
            "-pix_fmt", "nv12",
            *bt709,
        ]
    else:
        n_threads = nucleos_fisicos_otimos()
        v_args = [
            "-c:v", "libx264",
            "-preset", "superfast",
            "-crf", str(max(16, q - 1)),
            "-profile:v", "high",
            "-level", "5.1",
            "-g", "15",
            "-bf", "2",
            "-flags", "+cgop",
            "-coder", "1",
            "-threads", str(n_threads),
            "-pix_fmt", "yuv420p",
            *bt709,
        ]
    return (vf_args, v_args, (out_w, out_h))


def detectar_perfil_hardware(ffmpeg_exe: str = "") -> dict[str, Any]:
    """Detecta e cacheia perfil completo de CPU, iGPU QSV/VPP e RAM."""
    global _PERFIL_HW_CACHE
    with _PROBE_LOCK:
        if _PERFIL_HW_CACHE is not None:
            return dict(_PERFIL_HW_CACHE)

    configurar_hardware_notebook()
    cpu_log = max(1, int(os.cpu_count() or 8))
    cpu_fis = _nucleos_fisicos()
    gpu_nome = "Intel Iris Xe / CPU"
    gpu_cu = 0
    try:
        if cv2 is not None and cv2.ocl.haveOpenCL():
            dev = cv2.ocl.Device.getDefault()
            gpu_nome = str(dev.name() or gpu_nome).strip()
            gpu_cu = int(dev.maxComputeUnits() or 0)
    except Exception:
        pass

    ram_tot, ram_free = _ram_total_livre_gb()
    exe = str(ffmpeg_exe or "").strip()
    if not exe:
        try:
            import imageio_ffmpeg

            exe = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            exe = shutil.which("ffmpeg") or "ffmpeg"

    qsv_ok = qsv_disponivel(exe)
    qsv_4k_ok = _probe_qsv_4k(exe) if qsv_ok else False
    qsv_vpp_ok = _probe_qsv_vpp_4k(exe, 3840, 2160) if qsv_ok else False
    rust_ok = False
    try:
        try:
            from robots import native_rs as _NRS
        except ImportError:
            import native_rs as _NRS  # type: ignore
        rust_ok = bool(_NRS.rust_disponivel())
    except Exception:
        rust_ok = False

    perfil = {
        "cpu_logicos": cpu_log,
        "cpu_fisicos": cpu_fis,
        "opencl_ativo": False,
        "gpu_nome": gpu_nome,
        "gpu_cu": gpu_cu,
        "ram_total_gb": ram_tot,
        "ram_livre_gb": ram_free,
        "qsv_ok": qsv_ok,
        "qsv_4k_ok": qsv_4k_ok,
        "qsv_vpp_ok": qsv_vpp_ok,
        "rust_native_ok": rust_ok,
    }
    with _PROBE_LOCK:
        _PERFIL_HW_CACHE = perfil
    return dict(perfil)


def resumo_telemetria_hardware(ffmpeg_exe: str = "") -> str:
    """Retorna resumo em 1 linha com CPU, GPU/QSV/VPP, Rust nativo e RAM para log do pipeline."""
    p = detectar_perfil_hardware(ffmpeg_exe)
    if p["ram_total_gb"] > 0 and p["ram_livre_gb"] > 0:
        ram_txt = f"{p['ram_livre_gb']:.1f}/{p['ram_total_gb']:.1f} GB RAM"
    elif p["ram_total_gb"] > 0:
        ram_txt = f"{p['ram_total_gb']:.1f} GB RAM total (livre n/d)"
    else:
        ram_txt = "RAM n/d"
    qsv_txt = (
        "QSV-VPP-4K GPU ON"
        if p.get("qsv_vpp_ok")
        else ("QSV-4K ON" if p["qsv_4k_ok"] else ("QSV ON" if p["qsv_ok"] else "CPU-x264"))
    )
    rs_txt = " + Rust-SIMD" if p.get("rust_native_ok") else ""
    return f"HW: {p['cpu_fisicos']}C/{p['cpu_logicos']}T | {p['gpu_nome']} ({qsv_txt}{rs_txt}) | {ram_txt}"


def _bgr_para_yuv420_numpy(arr_bgr: np.ndarray, slot: np.ndarray) -> None:
    """Conversão BGR24 -> YUV420p (I420) em NumPy puro, BT.601 limited-range.

    Fallback quando o OpenCV não está instalado (o caminho normal usa
    cv2.COLOR_BGR2YUV_I420, com o mesmo padrão BT.601). Mais lento que o
    AVX2 do OpenCV, mas correto — evita que o pipe quebre sem cv2.
    `slot` tem shape ((h*3)//2, w); h e w devem ser pares.
    """
    h, w = arr_bgr.shape[:2]
    b = arr_bgr[:, :, 0].astype(np.float32)
    g = arr_bgr[:, :, 1].astype(np.float32)
    r = arr_bgr[:, :, 2].astype(np.float32)
    y = 16.0 + 0.257 * r + 0.504 * g + 0.098 * b
    u_full = 128.0 - 0.148 * r - 0.291 * g + 0.439 * b
    v_full = 128.0 + 0.439 * r - 0.368 * g - 0.071 * b
    np.clip(y, 0, 255, out=y)
    # Subamostragem 2x2 (média do bloco) para os planos de croma
    u_sub = u_full.reshape(h // 2, 2, w // 2, 2).mean(axis=(1, 3))
    v_sub = v_full.reshape(h // 2, 2, w // 2, 2).mean(axis=(1, 3))
    np.clip(u_sub, 0, 255, out=u_sub)
    np.clip(v_sub, 0, 255, out=v_sub)
    # Layout I420 no buffer plano: Y (h*w) | U (h*w/4) | V (h*w/4).
    # O slot 2D ((h*3)//2, w) é só uma vista desse buffer — os planos U/V
    # NÃO ocupam linhas inteiras de largura w; vão por offsets planos.
    flat = slot.reshape(-1)
    flat[: h * w] = y.astype(np.uint8).reshape(-1)
    flat[h * w : h * w + (h * w) // 4] = u_sub.astype(np.uint8).reshape(-1)
    flat[h * w + (h * w) // 4 :] = v_sub.astype(np.uint8).reshape(-1)


class AsyncPipeFeeder:
    """
    Escritor assíncrono não-bloqueante para `stdin` do FFmpeg com ring-buffer pré-alocado:
      - Zero alocações `tobytes()` por quadro (elimina GC churn de ~370 GB/vídeo).
      - Quando `convert_yuv420=True`, converte BGR24 -> YUV420p (I420) via AVX2
        (OpenCV) ou via fallback NumPy puro quando o OpenCV não está instalado,
        reduzindo em 50% a largura de banda do pipe (3.11 MB vs 6.22 MB em 1080p).
      - Escreve em blocos de 4 MB alinhados ao cache L3, sobrepondo 100% CPU e QSV.
    """

    _CHUNK_BYTES = 4 * 1024 * 1024

    def __init__(
        self,
        pipe_stdin: IO[bytes],
        max_queue: int = 18,
        close_pipe: bool = True,
        convert_yuv420: bool = False,
    ):
        self._pipe = pipe_stdin
        self._close_pipe = bool(close_pipe)
        self._convert_yuv420 = bool(convert_yuv420)
        self._max_q = max(2, int(max_queue))
        self._q: queue.Queue[Any] = queue.Queue(maxsize=self._max_q)
        self._free_pool: queue.Queue[np.ndarray] = queue.Queue(maxsize=self._max_q + 4)
        self._pool_shape: tuple[int, ...] | None = None
        self._err: BaseException | None = None
        self._closed = False
        # OpenCV cv2.COLOR_BGR2YUV_I420 usa assembly AVX2 dedicado (~0.8 ms/quadro em 1080p)
        self._thread = threading.Thread(target=self._worker, name="hw-pipe-feeder", daemon=True)
        self._thread.start()

    def _acquire_slot(self, shape: tuple[int, ...]) -> np.ndarray:
        if self._pool_shape != shape:
            # Limpa slots antigos se a resolução mudou
            while not self._free_pool.empty():
                try:
                    self._free_pool.get_nowait()
                except Exception:
                    break
            self._pool_shape = shape
        try:
            slot = self._free_pool.get_nowait()
            if slot.shape == shape:
                return slot
        except queue.Empty:
            pass
        return np.empty(shape, dtype=np.uint8)

    def _release_slot(self, item: Any) -> None:
        if isinstance(item, np.ndarray) and item.shape == self._pool_shape:
            try:
                self._free_pool.put_nowait(item)
            except queue.Full:
                pass

    def _worker(self) -> None:
        chunk = self._CHUNK_BYTES
        try:
            while True:
                item = self._q.get()
                if item is None:
                    break
                try:
                    mv = memoryview(item).cast("B")
                    n = len(mv)
                    for off in range(0, n, chunk):
                        self._pipe.write(mv[off : off + chunk])
                    mv.release()
                finally:
                    self._release_slot(item)
        except BaseException as exc:
            self._err = exc
        finally:
            if self._close_pipe:
                try:
                    self._pipe.flush()
                except Exception:
                    pass
                try:
                    self._pipe.close()
                except Exception:
                    pass

    def _enqueue(self, item: Any) -> None:
        if self._err is not None:
            raise RuntimeError(f"Falha assíncrona no pipe do FFmpeg: {self._err}") from self._err
        if self._closed:
            raise RuntimeError("AsyncPipeFeeder já encerrado")
        while True:
            if self._err is not None:
                raise RuntimeError(f"Falha assíncrona no pipe do FFmpeg: {self._err}") from self._err
            try:
                self._q.put(item, timeout=0.25)
                return
            except queue.Full:
                continue

    def write_bytes(self, raw_bytes: bytes) -> None:
        self._enqueue(raw_bytes)

    def write(self, frame_bytes_or_arr) -> None:
        """Aceita `bytes` pronto ou `numpy.ndarray` com pool zero-copy e conversão YUV420p opcional."""
        if isinstance(frame_bytes_or_arr, (bytes, bytearray, memoryview)):
            self._enqueue(bytes(frame_bytes_or_arr))
            return

        arr = frame_bytes_or_arr
        if not (isinstance(arr, np.ndarray) and arr.dtype == np.uint8 and arr.flags["C_CONTIGUOUS"]):
            arr = np.ascontiguousarray(arr, dtype=np.uint8)

        if self._convert_yuv420 and arr.ndim == 3 and arr.shape[2] == 3:
            h, w = arr.shape[:2]
            if (h & 1) or (w & 1):
                # Dimensão ímpar não tem YUV420p válido: antes o código caía no
                # ramo BGR e injetava bytes BGR num pipe yuv420p (vídeo corrompido
                # sem erro). Falhar alto é melhor que corromper silenciosamente.
                raise ValueError(
                    f"AsyncPipeFeeder: frame {w}x{h} tem dimensão ímpar e não pode "
                    "ser convertido para YUV420p; use dimensões pares ou convert_yuv420=False"
                )
            yuv_shape = ((h * 3) // 2, w)
            slot = self._acquire_slot(yuv_shape)
            if cv2 is not None:
                cv2.cvtColor(arr, cv2.COLOR_BGR2YUV_I420, dst=slot)
            else:
                _bgr_para_yuv420_numpy(arr, slot)
            self._enqueue(slot)
            return

        slot = self._acquire_slot(arr.shape)
        np.copyto(slot, arr)
        self._enqueue(slot)

    def close(self, timeout: float = 30.0) -> None:
        if self._closed:
            return
        self._closed = True
        while True:
            if not self._thread.is_alive():
                break
            try:
                self._q.put(None, timeout=0.25)
                break
            except queue.Full:
                if self._err is not None:
                    break
        self._thread.join(timeout=timeout)
        while not self._free_pool.empty():
            try:
                self._free_pool.get_nowait()
            except Exception:
                break
        if self._err is not None:
            raise RuntimeError(f"Erro ao drenar pipe do FFmpeg: {self._err}") from self._err

    def abort(self) -> None:
        """Interrompe rapidamente a thread de alimentação após falha/cancelamento."""
        self._closed = True
        try:
            while not self._q.empty():
                self._q.get_nowait()
        except Exception:
            pass
        try:
            self._q.put_nowait(None)
        except Exception:
            pass
        try:
            self._thread.join(timeout=2.0)
        except Exception:
            pass
