"""robots/audio_sfx_procedural.py — Ponte direta para geração de SFX e Música Procedural.

Utiliza a biblioteca matemática do ViralStick (NumPy + DSP puro) para gerar:
  - 36 efeitos sonoros (impactos, whooshes, corações batendo, estalos, glitches, etc.)
  - Trilhas sonoras procedurais adaptadas ao clima da cena (mistério, tensão, ação, épico, etc.)
  - Sem necessidade de conexão com a internet ou download de arquivos externos.
  - Zero risco de reivindicação de copyright.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Dict, List, Optional

_ROOT = Path(__file__).resolve().parent.parent
_VIRALSTICK_AUDIO = _ROOT / "viralstick" / "audio"

if str(_VIRALSTICK_AUDIO) not in sys.path:
    sys.path.insert(0, str(_VIRALSTICK_AUDIO))

try:
    import sfx as vs_sfx  # type: ignore
    import music as vs_music  # type: ignore
    import dsp as vs_dsp  # type: ignore
    _TEM_VIRALSTICK_AUDIO = True
except Exception:
    _TEM_VIRALSTICK_AUDIO = False


def sfx_disponiveis() -> List[str]:
    """Retorna a lista de nomes de efeitos sonoros disponíveis."""
    if not _TEM_VIRALSTICK_AUDIO:
        return []
    return sorted(list(vs_sfx.LIB.keys()))


def moods_musica_disponiveis() -> List[str]:
    """Retorna os moods musicais disponíveis (mystery, tension, epic, etc.)."""
    if not _TEM_VIRALSTICK_AUDIO:
        return []
    return sorted(list(vs_music.MOODS.keys()))


def gerar_efeito_sonoro(
    nome: str,
    arquivo_saida: str | Path,
    duracao: Optional[float] = None,
    seed: int = 0,
    ganho_db: float = 0.0,
) -> bool:
    """Gera um arquivo WAV com o efeito sonoro procedural especificado."""
    if not _TEM_VIRALSTICK_AUDIO or nome not in vs_sfx.LIB:
        return False
    try:
        saida_p = Path(arquivo_saida)
        saida_p.parent.mkdir(parents=True, exist_ok=True)
        dur = duracao or vs_sfx.LIB[nome]["dur"]
        fn = vs_sfx.LIB[nome]["fn"]
        x = fn(dur, seed=seed)
        if ganho_db != 0.0:
            x = x * vs_dsp.db(ganho_db)
        vs_dsp.write_wav(str(saida_p), x)
        return True
    except Exception:
        return False


def gerar_trilha_procedural(
    mood: str,
    duracao_segundos: float,
    arquivo_saida: str | Path,
    intensidade: float = 0.5,
    seed: int = 1,
    ganho_db: float = -12.0,
) -> bool:
    """Gera uma trilha sonora procedural completa no mood desejado."""
    if not _TEM_VIRALSTICK_AUDIO or mood not in vs_music.MOODS:
        return False
    try:
        saida_p = Path(arquivo_saida)
        saida_p.parent.mkdir(parents=True, exist_ok=True)
        # Renderiza a seção no mood especificado
        wav_data = vs_music.render_section(mood, float(intensidade), float(duracao_segundos), seed=seed)
        if ganho_db != 0.0:
            wav_data = wav_data * vs_dsp.db(ganho_db)
        vs_dsp.write_wav(str(saida_p), wav_data)
        return True
    except Exception:
        return False
