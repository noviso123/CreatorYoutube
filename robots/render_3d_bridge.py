"""robots/render_3d_bridge.py — Ponte de renderização 3D via Node.js e Three.js.

Permite gerar imagens 3D estáticas e cenários fotorealistas de maquete
sem depender de Blender ou APIs pagas de IA, utilizando aceleração por hardware local
(Chromium Headless Playwright + Three.js WebGL).
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Optional

_ROOT = Path(__file__).resolve().parent.parent
_VIRALSTICK_DIR = _ROOT / "viralstick"
_RENDER_SCRIPT = _VIRALSTICK_DIR / "renderizar_cena_3d.mjs"


def renderizar_imagem_3d(
    tipo: str = "sala",
    caminho_saida: str | Path = "saida/render_3d.png",
    largura: int = 1080,
    altura: int = 1920,
    mood: str = "dusk",
    timeout: int = 45,
) -> bool:
    """Gera uma imagem 3D nativa utilizando Three.js e Playwright Headless."""
    out_p = Path(caminho_saida).resolve()
    out_p.parent.mkdir(parents=True, exist_ok=True)

    if not _RENDER_SCRIPT.exists():
        print(f"[render_3d_bridge] Script não encontrado: {_RENDER_SCRIPT}")
        return False

    cmd = [
        "node",
        str(_RENDER_SCRIPT),
        "--tipo", str(tipo),
        "--out", str(out_p),
        "--largura", str(largura),
        "--altura", str(altura),
        "--mood", str(mood),
    ]

    try:
        env = os.environ.copy()
        proc = subprocess.run(
            cmd,
            cwd=str(_VIRALSTICK_DIR),
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
        )
        if proc.returncode == 0 and out_p.exists() and out_p.stat().st_size > 1000:
            return True
        else:
            print(f"[render_3d_bridge] Falha no render. Erro: {proc.stderr}")
            return False
    except Exception as exc:
        print(f"[render_3d_bridge] Exceção ao executar render: {exc}")
        return False
