"""
Motor de Lip-Sync por Análise de Áudio & Gerador de Legendas Dinâmicas (Shorts)
- Extrai envelope de amplitude por frame (PCM 16-bit via FFmpeg) para sincronizar
  Shape Keys (jawOpen / mouthOpen) ou rotação de mandíbula no Blender 5.3.
- Gera legendas dinâmicas ASS estilo YouTube Shorts (destaque palavra por palavra).
"""

import os
import subprocess
import struct
import math
import json


def extrair_envelope_lipsync(audio_path: str, fps: int = 24) -> list[float]:
    """
    Converte áudio (.mp3/.wav) em PCM mono 16kHz via FFmpeg e calcula
    a abertura da boca [0.0 .. 1.0] para cada frame no FPS especificado.
    """
    sample_rate = 16000
    cmd = [
        "ffmpeg", "-y", "-i", audio_path,
        "-ac", "1", "-ar", str(sample_rate),
        "-f", "s16le", "-"
    ]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True)
    raw = proc.stdout
    total_samples = len(raw) // 2
    if total_samples == 0:
        return [0.0]

    samples = struct.unpack(f"<{total_samples}h", raw)
    samples_per_frame = max(1, sample_rate // fps)
    envelope = []

    for i in range(0, total_samples, samples_per_frame):
        chunk = samples[i:i + samples_per_frame]
        if not chunk:
            break
        rms = math.sqrt(sum(s * s for s in chunk) / len(chunk))
        # Normalização perceptual para fala humana (RMS típico 500..9000)
        norm = min(1.0, max(0.0, (rms - 350.0) / 6500.0))
        envelope.append(round(norm, 3))

    # Suavização temporal leve (evita tremedeira)
    suave = []
    for idx, val in enumerate(envelope):
        prev_v = envelope[idx - 1] if idx > 0 else val
        next_v = envelope[idx + 1] if idx + 1 < len(envelope) else val
        suave.append(round(0.25 * prev_v + 0.5 * val + 0.25 * next_v, 3))

    return suave


def obter_duracao_audio(audio_path: str) -> float:
    """Retorna a duração exata do áudio em segundos via ffprobe."""
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        audio_path
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, check=True)
    return float(res.stdout.strip())


def formatar_tempo_ass(segundos: float) -> str:
    h = int(segundos // 3600)
    m = int((segundos % 3600) // 60)
    s = int(segundos % 60)
    cs = int(round((segundos - int(segundos)) * 100))
    if cs >= 100:
        cs = 99
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def gerar_legenda_ass_shorts(falas_com_tempos: list[dict], out_ass_path: str):
    """
    Gera arquivo .ass com legendas dinâmicas estilo YouTube Shorts
    (centralizadas na zona segura inferior, fonte bold, borda preta e destaque).
    falas_com_tempos: [{"inicio": float, "fim": float, "texto": str, "cor": "&H00FFFFFF"}]
    """
    header = """[Script Info]
Title: Novela 3D Shorts
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: ShortsMain,Arial,68,&H0000FFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,5,2,2,60,60,260,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    linhas = [header]
    for item in falas_com_tempos:
        t_ini = item["inicio"]
        t_fim = item["fim"]
        palavras = item["texto"].split()
        if not palavras:
            continue
        dur = max(0.2, t_fim - t_ini)
        # Agrupa em blocos de 3-4 palavras para leitura rápida em Shorts
        blocos = [palavras[i:i + 4] for i in range(0, len(palavras), 4)]
        dur_bloco = dur / len(blocos)
        for b_idx, bloco in enumerate(blocos):
            b_ini = t_ini + b_idx * dur_bloco
            b_fim = b_ini + dur_bloco
            txt = " ".join(bloco).upper()
            linhas.append(
                f"Dialogue: 0,{formatar_tempo_ass(b_ini)},{formatar_tempo_ass(b_fim)},ShortsMain,,0,0,0,,{txt}"
            )

    with open(out_ass_path, "w", encoding="utf-8") as f:
        f.write("\n".join(linhas) + "\n")
    return out_ass_path
