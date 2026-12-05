"""
Wrapper oficial do Rhubarb Lip Sync para análise de fonemas quadro a quadro em Português (A, B, C, D, E, F, G, H, X).

Usa o binário `tools/rhubarb/rhubarb.exe` (Windows) / `tools/rhubarb/rhubarb`
(Linux/macOS) com `-r phonetic` (reconhecimento fonético independente de
idioma, ideal para PT-BR) e cache em JSON ao lado do áudio para velocidade máxima.

O binário NÃO está no repositório (gitignorado: `*.exe`). Baixe-o no setup com:

    python tools/rhubarb/baixar_rhubarb.py

Sem o binário, `analisar_fonemas_wav` levanta `RuntimeError` com a instrução
de download — o fallback acústico por energia/ZCR só é usado quando pedido
explicitamente (`permitir_fallback=True`).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import wave

import numpy as np

ROOT_DIR = Path(__file__).resolve().parent.parent
# O binário não está no repositório (gitignorado): baixe-o no setup com
# `python tools/rhubarb/baixar_rhubarb.py` (release oficial v1.14.0,
# DanielSWolf/rhubarb-lip-sync). Nome do executável por sistema.
RHUBARB_VERSAO = "1.14.0"
RHUBARB_BIN = ROOT_DIR / "tools" / "rhubarb" / ("rhubarb.exe" if sys.platform.startswith("win") else "rhubarb")
RHUBARB_MSG_AUSENTE = (
    f"Rhubarb Lip Sync não encontrado em {RHUBARB_BIN} nem no PATH.\n"
    "Baixe o binário oficial com:\n"
    "  python tools/rhubarb/baixar_rhubarb.py\n"
    f"(baixa o Rhubarb Lip Sync v{RHUBARB_VERSAO} de "
    "github.com/DanielSWolf/rhubarb-lip-sync para tools/rhubarb/)"
)

FONEMAS_VALIDOS = ("A", "B", "C", "D", "E", "F", "G", "H", "X")


def localizar_rhubarb() -> Path | None:
    if RHUBARB_BIN.is_file():
        return RHUBARB_BIN
    sys_bin = shutil.which("rhubarb")
    return Path(sys_bin) if sys_bin else None


def exigir_rhubarb() -> Path:
    """Retorna o binário do Rhubarb ou levanta RuntimeError dizendo como baixar."""
    exe = localizar_rhubarb()
    if exe is None:
        raise RuntimeError(RHUBARB_MSG_AUSENTE)
    return exe


def _duracao_wav(wav_path: Path) -> float:
    with wave.open(str(wav_path), "rb") as wf:
        sr = wf.getframerate() or 44100
        return wf.getnframes() / float(sr)


def _ler_amostras_mono(wav_path: Path) -> tuple[np.ndarray, int]:
    """Lê um WAV (8/16/24/32-bit, mono ou multi-canal) e retorna
    (amostras float32 mono em [-1, 1], sample_rate).

    Antes, o fallback acústico fazia ``np.frombuffer(raw, dtype=np.int16)``
    sem olhar canais/sampwidth: num WAV estéreo, as amostras intercaladas
    dobravam o comprimento aparente e cada frame cobria metade do tempo
    real — a 2ª metade do áudio nunca era lida (todos os fonemas "X").
    """
    with wave.open(str(wav_path), "rb") as wf:
        n_channels = wf.getnchannels() or 1
        sampwidth = wf.getsampwidth() or 2
        sr = wf.getframerate() or 44100
        raw = wf.readframes(wf.getnframes())
    if sampwidth == 1:
        data = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    elif sampwidth == 2:
        data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    elif sampwidth == 3:
        arr = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        vals = arr[:, 0] | (arr[:, 1] << 8) | (arr[:, 2] << 16)
        vals = np.where(vals >= (1 << 23), vals - (1 << 24), vals)
        data = vals.astype(np.float32) / float(1 << 23)
    elif sampwidth == 4:
        data = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648.0
    else:
        raise ValueError(f"sampwidth não suportado: {sampwidth}")
    if n_channels > 1:
        data = data[: len(data) // n_channels * n_channels].reshape(-1, n_channels).mean(axis=1)
    return np.ascontiguousarray(data, dtype=np.float32), sr


def _fallback_fonemas_acustico(wav_path: Path, fps: int = 30, n_frames: int | None = None) -> list[str]:
    """Fallback acústico simples por amplitude RMS e taxa de cruzamento por zero."""
    samples, sr = _ler_amostras_mono(wav_path)
    total = n_frames or max(1, int(round((len(samples) / sr) * fps)))
    spf = max(1, sr // fps)
    rms_list = []
    zcr_list = []
    for f in range(total):
        a = f * spf
        b = min(len(samples), a + spf)
        if a < len(samples) and b > a + 1:
            seg = samples[a:b]
            rms_list.append(float(np.sqrt(np.mean(seg ** 2))))
            zcr = float(np.mean((seg[:-1] * seg[1:]) < 0))
            zcr_list.append(zcr)
        else:
            rms_list.append(0.0)
            zcr_list.append(0.0)
    mx = max(rms_list) if rms_list and max(rms_list) > 0 else 1.0
    out: list[str] = []
    for f, (r, z) in enumerate(zip(rms_list, zcr_list)):
        rn = r / mx
        if rn < 0.08:
            out.append("X")
        elif rn < 0.18:
            out.append("A" if (f % 3 == 0) else "B")
        elif z > 0.16:
            out.append("G" if rn < 0.45 else "H")
        elif rn > 0.65:
            out.append("D")
        elif rn > 0.42:
            out.append("C" if (f % 2 == 0) else "E")
        else:
            out.append("F" if (f % 4 == 0) else "B")
    return out


def _mapear_cues_para_frames(cues: list[dict], n_frames: int, fps: int) -> list[str]:
    if not cues:
        return ["X"] * n_frames
    frames: list[str] = []
    ci = 0
    n_cues = len(cues)
    for f in range(n_frames):
        t = (f + 0.5) / float(fps)
        while ci + 1 < n_cues and t >= float(cues[ci].get("end", 0.0)):
            ci += 1
        cue = cues[ci]
        if float(cue.get("start", 0.0)) <= t <= float(cue.get("end", 1e9)) + 1e-4:
            val = str(cue.get("value", "X")).upper()
            frames.append(val if val in FONEMAS_VALIDOS else "X")
        else:
            frames.append("X")
    return frames


def analisar_fonemas_wav(
    wav_path: str | Path,
    fps: int = 30,
    cache_dir: str | Path | None = None,
    n_frames: int | None = None,
    permitir_fallback: bool = False,
) -> list[str]:
    """
    Analisa um arquivo WAV via Rhubarb Lip Sync (`-r phonetic`) e retorna uma lista de fonemas
    (`A..H, X`) com exatamente `n_frames` (ou duração * fps).

    Sem o binário do Rhubarb, levanta `RuntimeError` com a instrução de download,
    salvo se `permitir_fallback=True` (nesse caso usa o fallback acústico).
    """
    wp = Path(wav_path)
    if not wp.is_file():
        return ["X"] * max(1, n_frames or 1)

    dur = _duracao_wav(wp)
    total_frames = n_frames or max(1, int(round(dur * fps)))

    if cache_dir is not None:
        cdir = Path(cache_dir)
        cdir.mkdir(parents=True, exist_ok=True)
        stat = wp.stat()
        key = hashlib.md5(f"{wp.resolve()}|{stat.st_size}|{stat.st_mtime_ns}".encode("utf-8")).hexdigest()[:12]
        json_path = cdir / f"{wp.stem}_{key}.rhubarb.json"
    else:
        json_path = wp.with_suffix(".rhubarb.json")

    cues: list[dict] | None = None
    if json_path.is_file() and json_path.stat().st_size > 20:
        try:
            data = json.loads(json_path.read_text(encoding="utf-8"))
            cues = data.get("mouthCues")
        except Exception:
            cues = None

    if cues is None:
        exe = localizar_rhubarb()
        if exe is None:
            if not permitir_fallback:
                raise RuntimeError(RHUBARB_MSG_AUSENTE)
        else:
            try:
                res = subprocess.run(
                    [str(exe), "-f", "json", "-r", "phonetic", "--quiet", str(wp)],
                    capture_output=True,
                    text=True,
                    timeout=30,
                    check=True,
                )
                data = json.loads(res.stdout)
                cues = data.get("mouthCues", [])
                try:
                    json_path.write_text(res.stdout, encoding="utf-8")
                except Exception:
                    pass
            except Exception as e:
                if not permitir_fallback:
                    raise RuntimeError(
                        f"Rhubarb falhou ao analisar {wp.name}: {e}\n"
                        "Reinstale o binário com: python tools/rhubarb/baixar_rhubarb.py"
                    ) from e
                cues = None

    if cues is not None:
        return _mapear_cues_para_frames(cues, total_frames, fps)
    return _fallback_fonemas_acustico(wp, fps=fps, n_frames=total_frames)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python robots/rhubarb_lipsync.py <arquivo.wav>")
        raise SystemExit(1)
    try:
        seq = analisar_fonemas_wav(sys.argv[1], fps=30)
    except RuntimeError as e:
        print(f"ERRO: {e}", file=sys.stderr)
        raise SystemExit(2)
    print(f"Frames ({len(seq)}):", "".join(seq))
