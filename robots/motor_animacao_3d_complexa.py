"""
Motor de Animação 3D Completa para Novelas e Séries Verticais (Shorts 9:16)
Blender 5.3 + BPY Scripting Automatizado

Biblioteca de Ações & Poses 3D:
1. Walk Cycle (Caminhada fluida com balanço de tronco, pernas e braços)
2. Talking / Speech Gestures (Gesticulação expressiva de diálogo executivo)
3. Sitting Down (Sentar na poltrona executiva com dobra de joelhos)
4. Shock / Reveal (Passo para trás, mãos levantadas, rotação de cabeça)
5. Gavel Strike (Bater o martelo no tribunal com impacto na bancada)
6. Camera Motion (Dolly in dramático, pan vertical e corte dinâmico)
"""

import bpy
import math

def clean_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def create_mat(name, color, roughness=0.35, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
        bsdf.inputs['Metallic'].default_value = metallic
    return mat

class BibliotecaAnimacao3D:
    """Gerencia a criação e aplicação de ações complexas nos personagens 3D."""

    @staticmethod
    def aplicar_caminhada(armature, perna_esq, perna_dir, braco_esq, braco_dir, frame_inicio, frame_fim, pos_inicial, pos_final):
        """Aplica ciclo de caminhada com interpolação suave e deslocamento no eixo Y/X."""
        armature.location = pos_inicial
        armature.keyframe_insert(data_path="location", frame=frame_inicio)
        armature.location = pos_final
        armature.keyframe_insert(data_path="location", frame=frame_fim)

        passos = (frame_fim - frame_inicio) // 10
        for i in range(passos + 1):
            f = frame_inicio + i * 10
            angulo = math.radians(28 if i % 2 == 0 else -28)
            perna_esq.rotation_euler = (angulo, 0, 0)
            perna_esq.keyframe_insert(data_path="rotation_euler", frame=f)
            perna_dir.rotation_euler = (-angulo, 0, 0)
            perna_dir.keyframe_insert(data_path="rotation_euler", frame=f)
            braco_esq.rotation_euler = (-angulo * 0.75, 0, math.radians(5))
            braco_esq.keyframe_insert(data_path="rotation_euler", frame=f)
            braco_dir.rotation_euler = (angulo * 0.75, 0, math.radians(-5))
            braco_dir.keyframe_insert(data_path="rotation_euler", frame=f)

        # Repouso no final
        perna_esq.rotation_euler = (0, 0, 0)
        perna_esq.keyframe_insert(data_path="rotation_euler", frame=frame_fim)
        perna_dir.rotation_euler = (0, 0, 0)
        perna_dir.keyframe_insert(data_path="rotation_euler", frame=frame_fim)

    @staticmethod
    def aplicar_fala_gesticulada(tronco, cabeca, braco_esq, braco_dir, frame_inicio, frame_fim):
        """Aplica gestos corporais dinâmicos simulando conversa ou confronto sério."""
        duracao = frame_fim - frame_inicio
        intervalo = 12
        for step in range(0, duracao, intervalo):
            f = frame_inicio + step
            # Balanço suave de cabeça e tronco
            cabeca.rotation_euler = (math.radians(-5 if step % 24 == 0 else 5), 0, math.radians(3 if step % 36 == 0 else -3))
            cabeca.keyframe_insert(data_path="rotation_euler", frame=f)
            tronco.rotation_euler = (math.radians(2 if step % 24 == 0 else -1), 0, 0)
            tronco.keyframe_insert(data_path="rotation_euler", frame=f)

            # Gesto da mão direita explicando ou enfatizando
            rot_braco_d = math.radians(-40 if step % 24 == 0 else -15)
            braco_dir.rotation_euler = (rot_braco_d, 0, math.radians(-15))
            braco_dir.keyframe_insert(data_path="rotation_euler", frame=f)

            # Braço esquerdo de suporte
            braco_esq.rotation_euler = (math.radians(-10), 0, math.radians(8))
            braco_esq.keyframe_insert(data_path="rotation_euler", frame=f)

    @staticmethod
    def aplicar_choque_revelacao(armature, tronco, cabeca, braco_esq, braco_dir, frame_impacto):
        """Recuo físico repentino simulando surpresa dramática / plot twist."""
        # Frame antes do choque
        f_pre = frame_impacto - 5
        # Frame do impacto
        f_pos = frame_impacto + 8
        cabeca.rotation_euler = (math.radians(-18), 0, math.radians(8)) # Cabeça recua
        cabeca.keyframe_insert(data_path="rotation_euler", frame=f_pos)
        tronco.rotation_euler = (math.radians(-12), 0, 0) # Tronco inclina para trás
        tronco.keyframe_insert(data_path="rotation_euler", frame=f_pos)
        # Braços sobem em guarda
        braco_esq.rotation_euler = (math.radians(-65), 0, math.radians(25))
        braco_esq.keyframe_insert(data_path="rotation_euler", frame=f_pos)
        braco_dir.rotation_euler = (math.radians(-65), 0, math.radians(-25))
        braco_dir.keyframe_insert(data_path="rotation_euler", frame=f_pos)

def setup_camera_dinamica(cam, frame_inicio, frame_fim, pos_inicial, pos_final, rot_inicial, rot_final):
    """Cria movimento fluido de câmera cinematográfica (Dolly / Zoom Dramático)."""
    cam.location = pos_inicial
    cam.rotation_euler = rot_inicial
    cam.keyframe_insert(data_path="location", frame=frame_inicio)
    cam.keyframe_insert(data_path="rotation_euler", frame=frame_inicio)

    cam.location = pos_final
    cam.rotation_euler = rot_final
    cam.keyframe_insert(data_path="location", frame=frame_fim)
    cam.keyframe_insert(data_path="rotation_euler", frame=frame_fim)
