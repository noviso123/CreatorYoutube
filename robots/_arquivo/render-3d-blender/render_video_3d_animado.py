"""
Renderizador do Episódio Piloto 3D em Vídeo MP4 (1080x1920)
Gera cena completa animada com 2 personagens 3D contracenando:
- Personagem A (Protagonista / Executivo): Entra andando, chega na mesa e confronta
- Personagem B (Antagonista / Sócio): Já na sala, reage com choque e gesticula
- Câmera 3D em movimento dinâmico (Dolly in / Tracking shot)
- Saída: MP4 direto do Blender ou sequência de frames montada via FFmpeg
"""

import bpy
import math
import sys
import os

sys.path.append(r"c:\Users\Jhonatan\Documents\Creator Youtube\robots")
from motor_animacao_3d_complexa import (
    clean_scene, create_mat, BibliotecaAnimacao3D, setup_camera_dinamica
)

def build_cena_completa_3d(output_mp4):
    clean_scene()

    # --- MATERIAIS ---
    m_piso = create_mat("PisoMadeira", (0.35, 0.22, 0.12, 1.0), roughness=0.2)
    m_parede = create_mat("Parede", (0.12, 0.16, 0.25, 1.0), roughness=0.6)
    m_mesa = create_mat("MesaMogno", (0.20, 0.10, 0.06, 1.0), roughness=0.25)
    m_ouro = create_mat("Ouro", (0.95, 0.75, 0.2, 1.0), roughness=0.2, metallic=0.85)
    m_vidro = create_mat("Vidro", (0.7, 0.88, 1.0, 1.0), roughness=0.1)
    m_predio = create_mat("Predio", (0.3, 0.45, 0.65, 1.0), roughness=0.5)

    # Materiais dos Personagens
    m_pele = create_mat("Pele", (0.92, 0.75, 0.65, 1.0), roughness=0.45)
    m_terno_azul = create_mat("TernoAzul", (0.08, 0.12, 0.25, 1.0), roughness=0.35)
    m_terno_preto = create_mat("TernoPreto", (0.05, 0.05, 0.07, 1.0), roughness=0.35)
    m_cabelo_escuro = create_mat("CabeloEscuro", (0.12, 0.08, 0.06, 1.0), roughness=0.6)
    m_cabelo_castanho = create_mat("CabeloCastanho", (0.35, 0.20, 0.12, 1.0), roughness=0.6)

    # --- CENÁRIO 3D ---
    # Piso
    bpy.ops.mesh.primitive_plane_add(size=14, location=(0, 0, 0))
    piso = bpy.context.active_object
    piso.data.materials.append(m_piso)

    # Paredes e Janelão Panorâmico
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 4.2, 3.2), scale=(10, 0.2, 6.8))
    pw = bpy.context.active_object
    pw.data.materials.append(m_parede)

    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 4.05, 3.2), scale=(6.2, 0.2, 3.8))
    jan = bpy.context.active_object
    jan.data.materials.append(m_vidro)

    # Prédios no horizonte
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-1.8, 7.0, 3.5), scale=(1.8, 1.8, 7.5))
    b1 = bpy.context.active_object
    b1.data.materials.append(m_predio)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(1.8, 8.0, 4.0), scale=(2.2, 1.8, 8.5))
    b2 = bpy.context.active_object
    b2.data.materials.append(m_predio)

    # Mesa de Diretoria
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 1.0, 1.0), scale=(3.4, 1.4, 0.12))
    mesa = bpy.context.active_object
    mesa.data.materials.append(m_mesa)
    for px in [-1.4, 1.4]:
        bpy.ops.mesh.primitive_cylinder_add(radius=0.08, depth=1.0, location=(px, 1.0, 0.5))
        pe = bpy.context.active_object
        pe.data.materials.append(m_ouro)

    # Laptop 3D
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.85, 1.08), scale=(0.6, 0.45, 0.04))
    lap = bpy.context.active_object
    lap.data.materials.append(m_ouro)

    # --- PERSONAGEM 1: PROTAGONISTA (Terno Azul - Entra Andando e Confronta) ---
    def criar_humanoide(nome, pos, mat_terno, mat_cabelo):
        bpy.ops.object.armature_add(location=pos)
        rig = bpy.context.active_object
        rig.name = f"{nome}_Rig"

        bpy.ops.mesh.primitive_cube_add(size=1, location=(pos[0], pos[1], pos[2]+1.4), scale=(0.65, 0.38, 0.75))
        tronco = bpy.context.active_object
        tronco.name = f"{nome}_Tronco"
        tronco.data.materials.append(mat_terno)

        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.24, location=(pos[0], pos[1], pos[2]+2.05))
        cabeca = bpy.context.active_object
        cabeca.name = f"{nome}_Cabeca"
        cabeca.data.materials.append(m_pele)

        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.25, location=(pos[0], pos[1]-0.02, pos[2]+2.12))
        cabelo = bpy.context.active_object
        cabelo.name = f"{nome}_Cabelo"
        cabelo.data.materials.append(mat_cabelo)

        bpy.ops.mesh.primitive_cylinder_add(radius=0.1, depth=0.85, location=(pos[0]-0.2, pos[1], pos[2]+0.6))
        p_esq = bpy.context.active_object
        p_esq.data.materials.append(mat_terno)

        bpy.ops.mesh.primitive_cylinder_add(radius=0.1, depth=0.85, location=(pos[0]+0.2, pos[1], pos[2]+0.6))
        p_dir = bpy.context.active_object
        p_dir.data.materials.append(mat_terno)

        bpy.ops.mesh.primitive_cylinder_add(radius=0.08, depth=0.65, location=(pos[0]-0.42, pos[1], pos[2]+1.35))
        b_esq = bpy.context.active_object
        b_esq.data.materials.append(mat_terno)

        bpy.ops.mesh.primitive_cylinder_add(radius=0.08, depth=0.65, location=(pos[0]+0.42, pos[1], pos[2]+1.35))
        b_dir = bpy.context.active_object
        b_dir.data.materials.append(mat_terno)

        for part in [tronco, cabeca, cabelo, p_esq, p_dir, b_esq, b_dir]:
            part.parent = rig

        return {
            "rig": rig, "tronco": tronco, "cabeca": cabeca, "cabelo": cabelo,
            "p_esq": p_esq, "p_dir": p_dir, "b_esq": b_esq, "b_dir": b_dir
        }

    p1 = criar_humanoide("Protagonista", (0, -3.2, 0), m_terno_azul, m_cabelo_escuro)
    p2 = criar_humanoide("Antagonista", (0.8, 1.8, 0), m_terno_preto, m_cabelo_castanho)

    # Virar Antagonista de frente para a sala
    p2["rig"].rotation_euler = (0, 0, math.radians(180))

    # --- CONFIGURAÇÃO DA TIMELINE E ANIMAÇÕES (15 frames = amostra ultra-rápida a 12fps) ---
    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = 15
    scene.render.fps = 12

    # 1. Protagonista: Caminha do frame 1 ao 8 (de Y=-3.2 até Y=-0.4)
    BibliotecaAnimacao3D.aplicar_caminhada(
        p1["rig"], p1["p_esq"], p1["p_dir"], p1["b_esq"], p1["b_dir"],
        frame_inicio=1, frame_fim=8,
        pos_inicial=(0, -3.2, 0), pos_final=(0, -0.4, 0)
    )

    # 2. Protagonista: Fala e gesticula com autoridade dos frames 8 a 15
    BibliotecaAnimacao3D.aplicar_fala_gesticulada(
        p1["tronco"], p1["cabeca"], p1["b_esq"], p1["b_dir"],
        frame_inicio=8, frame_fim=15
    )

    # 3. Antagonista: Reage com choque e recuo no frame 10
    BibliotecaAnimacao3D.aplicar_choque_revelacao(
        p2["rig"], p2["tronco"], p2["cabeca"], p2["b_esq"], p2["b_dir"],
        frame_impacto=10
    )

    # --- CÂMERA DINÂMICA 3D (Dolly In / Zoom de Tensão Dramática) ---
    bpy.ops.object.camera_add(location=(0, -5.5, 2.2))
    cam = bpy.context.active_object
    cam.rotation_euler = (math.radians(78), 0, 0)
    scene.camera = cam

    # Movimento de aproximação dramática da câmera
    setup_camera_dinamica(
        cam,
        frame_inicio=1, frame_fim=15,
        pos_inicial=(0, -5.8, 2.3), pos_final=(0, -4.2, 1.95),
        rot_inicial=(math.radians(78), 0, 0), rot_final=(math.radians(81), 0, 0)
    )

    # --- ILUMINAÇÃO EXPRESSIVA ---
    bpy.ops.object.light_add(type='AREA', location=(2.5, -1.8, 4.5))
    l1 = bpy.context.active_object
    l1.data.energy = 600
    l1.data.size = 3.0
    l1.data.color = (1.0, 0.95, 0.88)

    bpy.ops.object.light_add(type='AREA', location=(-2.8, -1.2, 3.8))
    l2 = bpy.context.active_object
    l2.data.energy = 280
    l2.data.size = 3.2
    l2.data.color = (0.7, 0.85, 1.0)

    # --- RENDER EM SEQUÊNCIA PNG DE ALTA FIDELIDADE (1080x1920) ---
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    scene.render.resolution_percentage = 100

    scene.render.image_settings.file_format = 'PNG'
    frames_dir = r"c:\Users\Jhonatan\Documents\Creator Youtube\assets\novos_cenarios_3d\frames_piloto"
    os.makedirs(frames_dir, exist_ok=True)
    scene.render.filepath = os.path.join(frames_dir, "frame_")

if __name__ == '__main__':
    out_video = r"c:\Users\Jhonatan\Documents\Creator Youtube\assets\novos_cenarios_3d\episodio_piloto_3d_animado.mp4"
    build_cena_completa_3d(out_video)
    print("INICIANDO_RENDER_ANIMACAO_FRAMES")
    bpy.ops.render.render(animation=True)
    print("RENDER_FRAMES_CONCLUIDO")
