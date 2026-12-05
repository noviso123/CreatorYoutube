#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==============================================================================
   PONTE ESTRATÉGICA BLENDER 3D (EEVEE) PARA SHORTS 9:16 E VÍDEOS LONGOS 16:9
==============================================================================
Permite gerar cenários 3D reais, câmeras em movimento e iluminação volumétrica
em modo headless (sem abrir janela) usando o motor EEVEE otimizado para
Intel Iris Xe Graphics, exportando MP4/PNG pronto para o FFmpeg/QSV.
==============================================================================
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path


def localizar_blender() -> str:
    """Localiza o executável do Blender instalado no sistema."""
    cmd = shutil.which("blender")
    if cmd:
        return cmd
    base = Path(r"C:\Program Files\Blender Foundation")
    if base.exists():
        cands = sorted(base.glob("Blender */blender.exe"), reverse=True)
        if cands:
            return str(cands[0])
    return ""


def render_cena_3d_eevee(
    script_bpy: str,
    saida_arquivo: str | Path,
    largura: int = 1080,
    altura: int = 1920,
    fps: int = 30,
    frames: int = 150,
    samples: int = 16,
    timeout: int = 180,
) -> bool:
    """Executa um script bpy no Blender headless usando EEVEE otimizado para Intel Iris Xe."""
    blender_exe = localizar_blender()
    if not blender_exe:
        raise FileNotFoundError("Blender não encontrado no sistema.")

    out_p = Path(saida_arquivo).resolve()
    out_p.parent.mkdir(parents=True, exist_ok=True)
    eh_video = out_p.suffix.lower() in (".mp4", ".mov", ".mkv")

    header_bpy = f"""import bpy
scene = bpy.context.scene
# Compatibilidade EEVEE (Blender 4.x/5.x)
for eng in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE'):
    try:
        scene.render.engine = eng
        break
    except Exception:
        pass
if hasattr(scene, 'eevee') and hasattr(scene.eevee, 'taa_render_samples'):
    scene.eevee.taa_render_samples = {int(samples)}
scene.render.resolution_x = {int(largura)}
scene.render.resolution_y = {int(altura)}
scene.render.resolution_percentage = 100
scene.render.fps = {int(fps)}
scene.frame_start = 1
scene.frame_end = {int(frames)}
scene.render.filepath = r"{str(out_p)}"
"""
    if eh_video:
        tmp_frames_dir = Path(tempfile.mkdtemp(prefix="blender_frames_"))
        header_bpy += f"""scene.render.filepath = r"{str(tmp_frames_dir / 'frame_')}"
scene.render.image_settings.file_format = 'JPEG'
scene.render.image_settings.quality = 92
"""
    else:
        header_bpy += """scene.render.image_settings.file_format = 'PNG'
"""

    full_script = header_bpy + "\n" + script_bpy + "\n"
    if eh_video:
        full_script += "\nbpy.ops.render.render(animation=True)\n"
    else:
        full_script += "\nbpy.ops.render.render(write_still=True)\n"

    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as tf:
        tf.write(full_script)
        tmp_py = Path(tf.name)

    try:
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        res = subprocess.run(
            [blender_exe, "--background", "--python", str(tmp_py)],
            capture_output=True,
            text=True,
            timeout=timeout,
            creationflags=flags,
        )
        if res.returncode != 0:
            return False
        if eh_video:
            from robots.hw_accel import args_encoder_rapido, qsv_disponivel
            import imageio_ffmpeg
            ff = imageio_ffmpeg.get_ffmpeg_exe()
            
            # Utiliza aceleração máxima de hardware Intel Iris Xe QSV se disponível
            if qsv_disponivel(ff):
                codec_args = ["-c:v", "h264_qsv", "-preset", "veryfast", "-b:v", "8M"]
            else:
                codec_args = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18"]

            r_mux = subprocess.run(
                [
                    ff, "-y", "-framerate", str(int(fps)),
                    "-i", str(tmp_frames_dir / "frame_%04d.jpg"),
                    *codec_args, "-pix_fmt", "nv12" if "qsv" in codec_args[1] else "yuv420p",
                    str(out_p),
                ],
                capture_output=True,
                timeout=60,
                creationflags=flags,
            )
            shutil.rmtree(tmp_frames_dir, ignore_errors=True)
            return r_mux.returncode == 0 and out_p.exists() and out_p.stat().st_size > 10_000
        return out_p.exists() and out_p.stat().st_size > 10_000
    finally:
        tmp_py.unlink(missing_ok=True)
        if eh_video:
            shutil.rmtree(tmp_frames_dir, ignore_errors=True)
