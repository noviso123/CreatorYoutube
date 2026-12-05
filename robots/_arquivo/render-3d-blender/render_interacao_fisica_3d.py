"""
Demonstrador de Interação Física e Ações Humanas 3D no Blender 5.3:
Cena:
1. Protagonista entra caminhando no escritório 3D (Walk).
2. Puxa a Cadeira 3D para trás (Interação com o objeto da cena).
3. Senta-se na cadeira com dobra anatômica das pernas e apoia na mesa.
4. Pega o copo de cristal sobre a mesa, bebe um gole e devolve à mesa (Drink).
5. Tudo renderizado em resolução vertical 1080x1920 (Shorts 9:16).
"""

import bpy
import math
import sys
import os

sys.path.append(r"c:\Users\Jhonatan\Documents\Creator Youtube\robots")
from motor_acoes_humanas_3d import AcoesHumanas3DUniversais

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

def render_interacao_fisica_completa(out_video_frames):
    clean_scene()

    # --- MATERIAIS NOBRES ---
    m_piso = create_mat("PisoMadeiraChevron", (0.32, 0.20, 0.12, 1.0), roughness=0.22)
    m_parede = create_mat("ParedeBoiserie", (0.10, 0.14, 0.22, 1.0), roughness=0.55)
    m_mesa = create_mat("MesaMognoNobre", (0.18, 0.08, 0.05, 1.0), roughness=0.18)
    m_couro_cadeira = create_mat("CouroCadeira", (0.05, 0.05, 0.06, 1.0), roughness=0.3)
    m_ouro = create_mat("OuroMetal", (0.95, 0.75, 0.2, 1.0), roughness=0.2, metallic=0.85)
    m_cristal = create_mat("CopoCristal", (0.85, 0.92, 1.0, 1.0), roughness=0.05)
    m_whisky = create_mat("WhiskyLiquido", (0.85, 0.45, 0.1, 1.0), roughness=0.1)
    m_pele = create_mat("PeleHumana", (0.92, 0.75, 0.65, 1.0), roughness=0.45)
    m_terno = create_mat("TernoItaliano", (0.08, 0.12, 0.25, 1.0), roughness=0.35)
    m_cabelo = create_mat("Cabelo", (0.12, 0.08, 0.06, 1.0), roughness=0.6)

    # 1. Piso e Parede do Escritório
    bpy.ops.mesh.primitive_plane_add(size=14, location=(0, 0, 0))
    piso = bpy.context.active_object
    piso.data.materials.append(m_piso)

    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 4.2, 3.2), scale=(10, 0.2, 6.8))
    pw = bpy.context.active_object
    pw.data.materials.append(m_parede)

    # Janelão Panorâmico
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 4.05, 3.2), scale=(6.2, 0.2, 3.8))
    jan = bpy.context.active_object
    jan.data.materials.append(m_cristal)

    # Prédios skyline
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-1.8, 7.0, 3.5), scale=(1.8, 1.8, 7.5))
    b1 = bpy.context.active_object
    b1.data.materials.append(create_mat("P1", (0.3, 0.45, 0.65, 1.0)))

    # 2. Grande Mesa Executiva
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 1.0, 1.0), scale=(3.4, 1.4, 0.12))
    mesa = bpy.context.active_object
    mesa.data.materials.append(m_mesa)
    for px in [-1.4, 1.4]:
        bpy.ops.mesh.primitive_cylinder_add(radius=0.08, depth=1.0, location=(px, 1.0, 0.5))
        pe = bpy.context.active_object
        pe.data.materials.append(m_ouro)

    # 3. CADEIRA 3D MÓVEL E SENTÁVEL (PROP INTERATIVO DO CENÁRIO)
    # Criamos a cadeira como um objeto independente e animável
    bpy.ops.object.empty_add(type='PLAIN_AXES', location=(0, 0.1, 0))
    cadeira_root = bpy.context.active_object
    cadeira_root.name = "Cadeira_Movel_3D"

    # Assento da Cadeira
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.1, 0.55), scale=(0.85, 0.85, 0.12))
    c_ass = bpy.context.active_object
    c_ass.data.materials.append(m_couro_cadeira)
    c_ass.parent = cadeira_root

    # Encosto da Cadeira
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -0.3, 1.1), scale=(0.85, 0.12, 1.0))
    c_enc = bpy.context.active_object
    c_enc.data.materials.append(m_couro_cadeira)
    c_enc.parent = cadeira_root

    # Pé central giratório da Cadeira
    bpy.ops.mesh.primitive_cylinder_add(radius=0.06, depth=0.55, location=(0, 0.1, 0.275))
    c_pe = bpy.context.active_object
    c_pe.data.materials.append(m_ouro)
    c_pe.parent = cadeira_root

    # 4. COPO DE CRISTAL INTERATIVO (PROP PEGÁVEL)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.07, depth=0.18, location=(0.4, 0.7, 1.15))
    copo = bpy.context.active_object
    copo.name = "Copo_Whisky_3D"
    copo.data.materials.append(m_cristal)

    # 5. PERSONAGEM HUMANOIDE 3D (PROTAGONISTA)
    bpy.ops.object.armature_add(location=(0, -3.0, 0))
    rig = bpy.context.active_object
    rig.name = "Protagonista_Rig"

    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -3.0, 1.4), scale=(0.65, 0.38, 0.75))
    tronco = bpy.context.active_object
    tronco.name = "Tronco"
    tronco.data.materials.append(m_terno)

    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.24, location=(0, -3.0, 2.05))
    cabeca = bpy.context.active_object
    cabeca.name = "Cabeca"
    cabeca.data.materials.append(m_pele)

    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.25, location=(0, -3.02, 2.12))
    cabelo = bpy.context.active_object
    cabelo.name = "Cabelo"
    cabelo.data.materials.append(m_cabelo)

    bpy.ops.mesh.primitive_cylinder_add(radius=0.1, depth=0.85, location=(-0.2, -3.0, 0.6))
    p_esq = bpy.context.active_object
    p_esq.data.materials.append(m_terno)

    bpy.ops.mesh.primitive_cylinder_add(radius=0.1, depth=0.85, location=(0.2, -3.0, 0.6))
    p_dir = bpy.context.active_object
    p_dir.data.materials.append(m_terno)

    bpy.ops.mesh.primitive_cylinder_add(radius=0.08, depth=0.65, location=(-0.42, -3.0, 1.35))
    b_esq = bpy.context.active_object
    b_esq.data.materials.append(m_terno)

    bpy.ops.mesh.primitive_cylinder_add(radius=0.08, depth=0.65, location=(0.42, -3.0, 1.35))
    b_dir = bpy.context.active_object
    b_dir.data.materials.append(m_terno)

    for part in [tronco, cabeca, cabelo, p_esq, p_dir, b_esq, b_dir]:
        part.parent = rig

    # --- CONFIGURAÇÃO DA TIMELINE E DAS ANIMAÇÕES COMPLETAS ---
    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = 20 # Sequência de alta velocidade para validação instantânea
    scene.render.fps = 12

    # Ação 1: Caminhada de Y=-3.0 até a cadeira Y=-0.5 (Frames 1 a 6)
    AcoesHumanas3DUniversais.animar_caminhada(
        rig, p_esq, p_dir, b_esq, b_dir, tronco,
        f_ini=1, f_fim=6,
        pos_ini=(0, -3.0, 0), pos_fim=(0, -0.5, 0)
    )

    # Ação 2: Puxar Cadeira 3D para trás e Sentar com flexão de pernas (Frames 6 a 12)
    AcoesHumanas3DUniversais.animar_sentar_e_mover_cadeira(
        rig, p_esq, p_dir, b_esq, b_dir, tronco, cadeira_root,
        f_ini=6, f_fim=12,
        pos_em_pe=(0, -0.5, 0),
        pos_sentado=(0, 0.1, -0.35), # Quadril rebaixado na altura do assento
        cadeira_puxada=(0, -0.2, 0),   # Cadeira arrastada para trás
        cadeira_encaixada=(0, 0.1, 0)  # Cadeira encaixada rente à mesa
    )

    # Ação 3: Pegar o copo sobre a mesa e beber (Frames 12 a 20)
    AcoesHumanas3DUniversais.animar_beber_comer(
        b_dir, cabeca, copo,
        f_ini=12, f_fim=20,
        pos_copo_mesa=(0.4, 0.7, 1.15),
        pos_copo_boca=(0.0, 0.1, 1.85) # Levado aos lábios do personagem sentado
    )

    # --- CÂMERA DINÂMICA 3D ---
    bpy.ops.object.camera_add(location=(0, -5.2, 2.1))
    cam = bpy.context.active_object
    cam.rotation_euler = (math.radians(78), 0, 0)
    scene.camera = cam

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

    # Configuração de Render Vertical 9:16
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'

    os.makedirs(out_video_frames, exist_ok=True)
    scene.render.filepath = os.path.join(out_video_frames, "frame_")

if __name__ == '__main__':
    frames_dir = r"c:\Users\Jhonatan\Documents\Creator Youtube\assets\novos_cenarios_3d\frames_interacao_fisica"
    render_interacao_fisica_completa(frames_dir)
    print("INICIANDO_RENDER_INTERACAO_3D")
    bpy.ops.render.render(animation=True)
    print("RENDER_INTERACAO_3D_CONCLUIDO")
