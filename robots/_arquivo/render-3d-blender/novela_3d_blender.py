#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==============================================================================
   MOTOR DE NOVELA 3D COMPLETA (BLENDER 5.3 EEVEE + VOZ NEURAL + KARAOKÊ)
==============================================================================
Gera episódios completos 1080x1920 usando Blender 5.3 EEVEE para cenários 3D,
personagens 3D estilizados animados, iluminação cinematográfica e legenda karaokê
palavra por palavra sincronizada com a fala neural.
==============================================================================
"""
from __future__ import annotations

import asyncio
import math
import os
import subprocess
import tempfile
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from robots.blender_eevee_bridge import render_cena_3d_eevee


def _font(sz: int):
    for p in (r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\seguibd.ttf"):
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, sz)
            except Exception:
                pass
    return ImageFont.load_default()


ELENCO_VOZES_3D: dict[str, dict[str, str]] = {
    "Helena": {"voice": "pt-BR-FranciscaNeural", "rate": "+0%", "pitch": "+0Hz"},
    "Ricardo": {"voice": "pt-BR-AntonioNeural", "rate": "+0%", "pitch": "-4Hz"},
    "Beatriz": {"voice": "pt-BR-ThalitaMultilingualNeural", "rate": "+4%", "pitch": "+4Hz"},
    "Gabriel": {"voice": "pt-BR-AntonioNeural", "rate": "+4%", "pitch": "+6Hz"},
    "Narrador": {"voice": "pt-BR-AntonioNeural", "rate": "-2%", "pitch": "-8Hz"},
}


def _script_cena_3d(
    char_nome: str,
    cam_tipo: str,
    frames: int,
    cor_roupa: tuple[float, float, float],
    cor_cabelo: tuple[float, float, float],
    cenario: str = "cobertura",
) -> str:
    """Gera script Blender Python (bpy) com cenário 3D completo + personagem 3D animado."""
    c_r, c_g, c_b = cor_roupa
    h_r, h_g, h_b = cor_cabelo
    return f"""
import math
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

# Mundo noturno azulado
world = bpy.context.scene.world
if world and world.use_nodes:
    bg = world.node_tree.nodes.get('Background')
    if bg:
        bg.inputs[0].default_value = (0.015, 0.025, 0.06, 1.0)
        bg.inputs[1].default_value = 0.9

def make_mat(name, col, rough=0.4, emit=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if b is None:
        b = m.node_tree.nodes.new('ShaderNodeBsdfPrincipled')
    b.inputs['Base Color'].default_value = (*col, 1.0)
    b.inputs['Roughness'].default_value = rough
    if emit > 0 and 'Emission Color' in b.inputs:
        b.inputs['Emission Color'].default_value = (*col, 1.0)
        b.inputs['Emission Strength'].default_value = emit
    return m

# Piso de madeira nobre
bpy.ops.mesh.primitive_plane_add(size=24, location=(0, 0, 0))
bpy.context.active_object.data.materials.append(make_mat('Piso', (0.07, 0.035, 0.02), 0.25))

# Cenário 3D dinâmico conforme ambiente da cena
if '{cenario}' == 'escritorio':
    # Mesa executiva de mogno + luminária
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -1.2, 0.45))
    mesa = bpy.context.active_object
    mesa.scale = (2.6, 1.1, 0.9)
    mesa.data.materials.append(make_mat('Mogno', (0.14, 0.05, 0.02), 0.28))
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.9, -1.1, 1.05))
    mon = bpy.context.active_object
    mon.scale = (0.7, 0.06, 0.45)
    mon.data.materials.append(make_mat('Tela', (0.15, 0.45, 0.85), 0.1, emit=1.8))
elif '{cenario}' == 'mansao':
    # Colunas de mármore clássicas
    for cx in (-2.4, 2.4):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.35, depth=6.0, location=(cx, 3.8, 3.0))
        bpy.context.active_object.data.materials.append(make_mat('Marmore', (0.78, 0.76, 0.72), 0.2))
elif '{cenario}' == 'hospital':
    # Parede clínica clara + faixa azul
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 4.5, 2.5))
    par = bpy.context.active_object
    par.scale = (10.0, 0.2, 5.0)
    par.data.materials.append(make_mat('Clinica', (0.75, 0.82, 0.88), 0.5))
else:
    # Cobertura noturna: vigas panorâmicas + arranha-céus + lua
    for vx in (-3.2, 0.0, 3.2):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(vx, 6.0, 3.0))
        v = bpy.context.active_object
        v.scale = (0.12, 0.15, 6.0)
        v.data.materials.append(make_mat('Viga', (0.02, 0.02, 0.025), 0.3))
    for i, (bx, by, bh) in enumerate([(-6, 15, 13), (-2.5, 17, 17), (2.2, 16, 15), (6.0, 14, 12)]):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(bx, by, bh/2))
        bld = bpy.context.active_object
        bld.scale = (2.8, 2.8, bh)
        bld.data.materials.append(make_mat(f'Predio_{{i}}', (0.02, 0.03, 0.05), 0.6))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.7, location=(2.2, 22, 9.5))
    bpy.context.active_object.data.materials.append(make_mat('Lua', (0.75, 0.88, 1.0), 0.2, emit=4.5))

# Personagem 3D estilizado (Corpo, Cabeça, Cabelo, Olhos, Braços)
mat_pele = make_mat('Pele', (0.85, 0.66, 0.54), 0.45)
mat_roupa = make_mat('Roupa', ({c_r}, {c_g}, {c_b}), 0.5)
mat_cabelo = make_mat('Cabelo', ({h_r}, {h_g}, {h_b}), 0.4)
mat_olho = make_mat('Olho', (0.03, 0.04, 0.06), 0.1)

# Torso
bpy.ops.mesh.primitive_cylinder_add(radius=0.38, depth=0.95, location=(0, 0, 1.15))
torso = bpy.context.active_object
torso.scale = (1.15, 0.65, 1.0)
torso.data.materials.append(mat_roupa)

# Cabeça
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.28, location=(0, 0, 1.92))
cabeca = bpy.context.active_object
cabeca.scale = (0.92, 0.95, 1.08)
cabeca.data.materials.append(mat_pele)

# Cabelo
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.295, location=(0, 0.03, 2.02))
cabelo = bpy.context.active_object
cabelo.scale = (0.96, 1.0, 0.85)
cabelo.data.materials.append(mat_cabelo)

# Olhos
for ex in (-0.10, 0.10):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.038, location=(ex, -0.24, 1.95))
    bpy.context.active_object.data.materials.append(mat_olho)

# Braços expressivos
for sx in (-0.48, 0.48):
    bpy.ops.mesh.primitive_cylinder_add(radius=0.10, depth=0.75, location=(sx, -0.05, 1.15), rotation=(math.radians(15), 0, math.radians(-10 if sx < 0 else 10)))
    br = bpy.context.active_object
    br.data.materials.append(mat_roupa)
    br.keyframe_insert(data_path='rotation_euler', frame=1)
    br.rotation_euler = (math.radians(32), 0, math.radians(-14 if sx < 0 else 14))
    br.keyframe_insert(data_path='rotation_euler', frame=max(2, {frames}//2))
    br.rotation_euler = (math.radians(15), 0, math.radians(-10 if sx < 0 else 10))
    br.keyframe_insert(data_path='rotation_euler', frame={frames})

# Animação sutil de respiração/fala na cabeça
cabeca.keyframe_insert(data_path='rotation_euler', frame=1)
cabeca.rotation_euler = (math.radians(4), 0, math.radians(5))
cabeca.keyframe_insert(data_path='rotation_euler', frame=max(2, {frames}//2))
cabeca.rotation_euler = (math.radians(-2), 0, math.radians(-4))
cabeca.keyframe_insert(data_path='rotation_euler', frame={frames})

# Iluminação cinematográfica (Key quente + Rim azul lua)
bpy.ops.object.light_add(type='AREA', location=(-2.2, -2.5, 3.0))
l1 = bpy.context.active_object
l1.data.energy = 180
l1.data.color = (1.0, 0.82, 0.68)
l1.data.size = 2.5

bpy.ops.object.light_add(type='AREA', location=(1.8, 3.0, 3.5))
l2 = bpy.context.active_object
l2.data.energy = 260
l2.data.color = (0.35, 0.62, 1.0)
l2.data.size = 3.0

# Câmera cinematográfica
bpy.ops.object.camera_add(location=(0, -3.1, 1.85), rotation=(math.radians(86), 0, 0))
cam = bpy.context.active_object
bpy.context.scene.camera = cam
cam.keyframe_insert(data_path='location', frame=1)
if '{cam_tipo}' == 'dolly_in':
    cam.location = (0.0, -2.35, 1.90)
elif '{cam_tipo}' == 'closeup':
    cam.location = (0.15, -2.10, 1.92)
else:
    cam.location = (-0.25, -2.65, 1.88)
cam.keyframe_insert(data_path='location', frame={frames})
"""


async def _sintetizar_fala_edge(texto: str, voz: str, mp3_out: Path) -> list[dict]:
    import edge_tts
    comm = edge_tts.Communicate(texto, voz)
    tempos = []
    with open(mp3_out, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                tempos.append({
                    "word": chunk["text"],
                    "start": chunk["offset"] / 10_000_000.0,
                    "end": (chunk["offset"] + chunk["duration"]) / 10_000_000.0,
                })
    return tempos


def _desenhar_karaoke(frame_bgr: np.ndarray, tempos: list[dict], t_atual: float, nome_char: str) -> np.ndarray:
    pil = Image.fromarray(cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB))
    drw = ImageDraw.Draw(pil)
    f_nome = _font(34)
    f_sub = _font(54)

    # Badge do personagem
    drw.rounded_rectangle((60, 1340, 380, 1400), radius=16, fill=(15, 23, 42, 220), outline=(56, 189, 248, 255), width=3)
    drw.text((85, 1352), nome_char.upper(), font=f_nome, fill=(56, 189, 248))

    if not tempos:
        return cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)

    # Janela de até 5 palavras ao redor do tempo atual
    idx_ativo = 0
    for i, w in enumerate(tempos):
        if w["start"] <= t_atual <= w["end"] + 0.15:
            idx_ativo = i
            break
        if w["start"] > t_atual:
            idx_ativo = max(0, i - 1)
            break
    else:
        idx_ativo = len(tempos) - 1

    blk_start = (idx_ativo // 5) * 5
    janela = tempos[blk_start : blk_start + 5]
    palavras_txt = [w["word"] for w in janela]
    linha = " ".join(palavras_txt)

    bb = drw.textbbox((0, 0), linha, font=f_sub)
    tw = bb[2] - bb[0]
    x_cur = max(40, (1080 - tw) // 2)
    y_pos = 1440

    for j, w in enumerate(janela):
        word_s = w["word"] + " "
        eh_ativa = (blk_start + j) == idx_ativo
        cor = (245, 158, 11) if eh_ativa else (255, 255, 255)
        # Contorno preto nítido
        for dx, dy in ((-3, -3), (3, -3), (-3, 3), (3, 3)):
            drw.text((x_cur + dx, y_pos + dy), word_s, font=f_sub, fill=(0, 0, 0))
        drw.text((x_cur, y_pos), word_s, font=f_sub, fill=cor)
        wb = drw.textbbox((0, 0), word_s, font=f_sub)
        x_cur += wb[2] - wb[0]

    return cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)


def gerar_episodio_3d_completo(out_mp4: str | Path) -> Path:
    out_p = Path(out_mp4).resolve()
    out_p.parent.mkdir(parents=True, exist_ok=True)
    ff = imageio_ffmpeg.get_ffmpeg_exe()

    cenas = [
        {
            "char": "Helena",
            "voz": ELENCO_VOZES_3D["Helena"]["voice"],
            "texto": "Você achou mesmo que eu não ia descobrir a sua traição hoje?",
            "cam": "dolly_in",
            "cenario": "cobertura",
            "cor_roupa": (0.55, 0.08, 0.15),
            "cor_cabelo": (0.08, 0.04, 0.03),
        },
        {
            "char": "Ricardo",
            "voz": ELENCO_VOZES_3D["Ricardo"]["voice"],
            "texto": "Helena, abaixa essa pasta, isso não é o que você está pensando!",
            "cam": "closeup",
            "cenario": "escritorio",
            "cor_roupa": (0.06, 0.12, 0.25),
            "cor_cabelo": (0.05, 0.05, 0.06),
        },
        {
            "char": "Beatriz",
            "voz": ELENCO_VOZES_3D["Beatriz"]["voice"],
            "texto": "Eu avisei que ela ia descobrir tudo antes da reunião da diretoria!",
            "cam": "pan",
            "cenario": "mansao",
            "cor_roupa": (0.12, 0.42, 0.35),
            "cor_cabelo": (0.35, 0.22, 0.10),
        },
        {
            "char": "Helena",
            "voz": ELENCO_VOZES_3D["Helena"]["voice"],
            "texto": "Tarde demais, Ricardo. A cobertura e toda a empresa agora são minhas.",
            "cam": "dolly_in",
            "cenario": "cobertura",
            "cor_roupa": (0.55, 0.08, 0.15),
            "cor_cabelo": (0.08, 0.04, 0.03),
        },
    ]

    tmp_dir = Path(tempfile.mkdtemp(prefix="novela3d_"))
    clips_finais = []

    for idx, c in enumerate(cenas, 1):
        print(f"> [novela-3d] Cena {idx}/{len(cenas)}: {c['char']} — sintetizando voz neural...", flush=True)
        mp3_p = tmp_dir / f"fala_{idx}.mp3"
        tempos = asyncio.run(_sintetizar_fala_edge(c["texto"], c["voz"], mp3_p))
        dur = max(2.5, (tempos[-1]["end"] + 0.4) if tempos else 3.5)
        n_frames = int(math.ceil(dur * 30))

        print(f"> [novela-3d] Cena {idx}/{len(cenas)}: renderizando 3D EEVEE ({n_frames} frames, 1080x1920)...", flush=True)
        raw_mp4 = tmp_dir / f"raw_{idx}.mp4"
        bpy_code = _script_cena_3d(c["char"], c["cam"], n_frames, c["cor_roupa"], c["cor_cabelo"], cenario=c.get("cenario", "cobertura"))
        ok = render_cena_3d_eevee(bpy_code, raw_mp4, largura=1080, altura=1920, fps=30, frames=n_frames, samples=8, timeout=240)
        if not ok:
            raise RuntimeError(f"Falha no render EEVEE da cena {idx}")

        print(f"> [novela-3d] Cena {idx}/{len(cenas)}: aplicando legenda karaokê + áudio...", flush=True)
        kar_mp4 = tmp_dir / f"kar_{idx}.mp4"
        cap = cv2.VideoCapture(str(raw_mp4))
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        vw = cv2.VideoWriter(str(kar_mp4), fourcc, 30.0, (1080, 1920))
        f_idx = 0
        while True:
            ret, fr = cap.read()
            if not ret:
                break
            fr_k = _desenhar_karaoke(fr, tempos, f_idx / 30.0, c["char"])
            vw.write(fr_k)
            f_idx += 1
        cap.release()
        vw.release()

        mux_mp4 = tmp_dir / f"cena_{idx}.mp4"
        from robots.hw_accel import qsv_disponivel
        if qsv_disponivel(ff):
            mux_v_args = ["-c:v", "h264_qsv", "-preset", "veryfast", "-b:v", "8M", "-pix_fmt", "nv12"]
        else:
            mux_v_args = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p"]

        subprocess.run(
            [
                ff, "-y", "-i", str(kar_mp4), "-i", str(mp3_p),
                *mux_v_args,
                "-c:a", "aac", "-b:a", "192k", "-shortest",
                str(mux_mp4),
            ],
            capture_output=True,
            check=True,
        )
        clips_finais.append(mux_mp4)

    concat_txt = tmp_dir / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in clips_finais), encoding="utf-8")
    subprocess.run(
        [ff, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(out_p)],
        capture_output=True,
        check=True,
    )
    print(f"> [novela-3d] ✅ Episódio 3D EEVEE + Karaokê concluído: {out_p}", flush=True)
    return out_p


if __name__ == "__main__":
    gerar_episodio_3d_completo("videos/drama-shorts-play/novela_3d_eevee/ep01_completo.mp4")
