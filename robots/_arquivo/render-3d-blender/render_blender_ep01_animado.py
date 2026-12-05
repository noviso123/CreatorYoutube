"""
Executor de Direção de Cena 3D no Blender 5.3
Lê o arquivo JSON de direção (direcao_ep01.json) contendo:
- Personagens (carregados via importador_modelos_3d: .glb/.fbx ou fallback articulado)
- Ações corporais (caminhar, falar_gesticulando, choque, apontar)
- Lip-Sync frame a frame (envelope de áudio -> jawOpen / mandíbula)
- Câmera dinâmica 3D (dolly, pan, plano e contraplano entre falas)
"""

import os
import sys
import json
import math
import bpy

ROBOTS_DIR = os.path.dirname(os.path.abspath(__file__))
if ROBOTS_DIR not in sys.path:
    sys.path.append(ROBOTS_DIR)

from importador_modelos_3d import carregar_personagem, criar_material_pbr


def limpar_cena():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def construir_escritorio_3d():
    """Constrói o ambiente 3D do escritório executivo com móveis e iluminação."""
    m_piso = criar_material_pbr("PisoMadeira", (0.28, 0.17, 0.10, 1.0), roughness=0.22)
    m_parede = criar_material_pbr("Parede", (0.12, 0.16, 0.24, 1.0), roughness=0.6)
    m_mesa = criar_material_pbr("MesaMogno", (0.18, 0.08, 0.05, 1.0), roughness=0.2)
    m_ouro = criar_material_pbr("Ouro", (0.92, 0.72, 0.20, 1.0), roughness=0.2, metallic=0.85)
    m_vidro = criar_material_pbr("Vidro", (0.55, 0.80, 0.98, 1.0), roughness=0.08)
    m_predio = criar_material_pbr("Predio", (0.20, 0.30, 0.45, 1.0), roughness=0.5)

    bpy.ops.mesh.primitive_plane_add(size=16, location=(0, 0, 0))
    bpy.context.active_object.data.materials.append(m_piso)

    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 4.5, 3.2), scale=(12, 0.2, 6.8))
    bpy.context.active_object.data.materials.append(m_parede)

    # Janelão panorâmico
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 4.35, 3.2), scale=(6.8, 0.15, 3.8))
    bpy.context.active_object.data.materials.append(m_vidro)

    # Skyline 3D ao fundo
    for px, py, pz, sx, sz in [(-2.4, 7.5, 3.5, 1.6, 7.0), (0.2, 8.5, 4.0, 2.0, 8.0), (2.5, 7.8, 3.2, 1.7, 6.5)]:
        bpy.ops.mesh.primitive_cube_add(size=1, location=(px, py, pz), scale=(sx, 1.6, sz))
        bpy.context.active_object.data.materials.append(m_predio)

    # Mesa Executiva
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 1.2, 0.85), scale=(3.2, 1.3, 0.10))
    bpy.context.active_object.data.materials.append(m_mesa)
    for lx in [-1.3, 1.3]:
        bpy.ops.mesh.primitive_cylinder_add(radius=0.07, depth=0.85, location=(lx, 1.2, 0.425))
        bpy.context.active_object.data.materials.append(m_ouro)

    # Laptop 3D sobre a mesa
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 1.0, 0.92), scale=(0.55, 0.40, 0.03))
    bpy.context.active_object.data.materials.append(m_ouro)

    # Iluminação 3 pontos
    bpy.ops.object.light_add(type="AREA", location=(2.5, -2.0, 4.2))
    l1 = bpy.context.active_object
    l1.data.energy = 650
    l1.data.size = 3.0
    l1.data.color = (1.0, 0.94, 0.86)

    bpy.ops.object.light_add(type="AREA", location=(-2.8, -1.5, 3.6))
    l2 = bpy.context.active_object
    l2.data.energy = 320
    l2.data.size = 3.2
    l2.data.color = (0.70, 0.85, 1.0)


def aplicar_respiracao_continua(personagem: dict, total_frames: int, fps: int):
    """Aplica ciclo contínuo de respiração no tórax/tronco durante toda a cena."""
    if personagem["tipo"] != "articulado_fallback":
        return
    tronco = personagem.get("tronco")
    if not tronco:
        return
    passo = max(2, fps // 3)
    for f in range(1, total_frames + 1, passo):
        fase = math.sin((f / fps) * math.pi * 0.8)
        tronco.scale = (0.56 + 0.012 * fase, 0.30 + 0.015 * fase, 0.68)
        tronco.keyframe_insert(data_path="scale", frame=f)


def aplicar_piscar_olhos(personagem: dict, total_frames: int, fps: int):
    """Aplica piscar automático de olhos a cada ~3.2 segundos."""
    if personagem["tipo"] != "articulado_fallback":
        return
    cabeca = personagem.get("cabeca")
    if not cabeca:
        return
    olhos = [c for c in cabeca.children if "Olho_" in c.name]
    if not olhos:
        return
    intervalo = int(fps * 3.2)
    for f in range(intervalo, total_frames - 3, intervalo):
        for olho in olhos:
            olho.scale = (1.0, 1.0, 1.0)
            olho.keyframe_insert(data_path="scale", frame=f - 1)
            olho.scale = (1.0, 1.0, 0.1)
            olho.keyframe_insert(data_path="scale", frame=f)
            olho.scale = (1.0, 1.0, 1.0)
            olho.keyframe_insert(data_path="scale", frame=f + 2)


def aplicar_camera_shake(cam, total_frames: int, fps: int):
    """Adiciona tremor sutil de câmera cinematográfica (handheld)."""
    passo = max(2, fps // 4)
    for f in range(1, total_frames + 1, passo):
        dx = 0.008 * math.sin(f * 0.7)
        dz = 0.006 * math.cos(f * 0.5)
        cam.location.x += dx
        cam.location.z += dz
        cam.keyframe_insert(data_path="location", frame=f)


def aplicar_lipsync(personagem: dict, envelope: list[float], frame_inicio: int):
    """Aplica abertura de boca frame a frame (Shape Key externa ou mandíbula articulada)."""
    if personagem["tipo"] == "externo_rigged":
        nomes_boca = ("jawOpen", "mouthOpen", "viseme_aa", "A", "aa")
        for idx, val in enumerate(envelope):
            f = frame_inicio + idx
            for kb in personagem.get("shape_targets", []):
                for nome_k in nomes_boca:
                    if nome_k in kb:
                        kb[nome_k].value = val
                        kb[nome_k].keyframe_insert(data_path="value", frame=f)
                        break
    else:
        mand = personagem.get("mandibula")
        if mand:
            for idx, val in enumerate(envelope):
                f = frame_inicio + idx
                # Abre a mandíbula proporcionalmente ao volume da fala
                mand.scale = (0.11, 0.06, 0.025 + val * 0.075)
                mand.location = (0, -0.185, -0.085 - val * 0.025)
                mand.keyframe_insert(data_path="scale", frame=f)
                mand.keyframe_insert(data_path="location", frame=f)


def aplicar_caminhada(personagem: dict, f_ini: int, f_fim: int, pos_ini, pos_fim):
    root = personagem["root"]
    root.location = pos_ini
    root.keyframe_insert(data_path="location", frame=f_ini)
    root.location = pos_fim
    root.keyframe_insert(data_path="location", frame=f_fim)

    if personagem["tipo"] == "articulado_fallback":
        p_e, p_d = personagem["p_esq"], personagem["p_dir"]
        b_e, b_d = personagem["b_esq"], personagem["b_dir"]
        passo = 6
        for i, f in enumerate(range(f_ini, f_fim + 1, passo)):
            ang = math.radians(24 if i % 2 == 0 else -24)
            p_e.rotation_euler = (ang, 0, 0)
            p_d.rotation_euler = (-ang, 0, 0)
            b_e.rotation_euler = (-ang * 0.65, 0, 0)
            b_d.rotation_euler = (ang * 0.65, 0, 0)
            for obj in (p_e, p_d, b_e, b_d):
                obj.keyframe_insert(data_path="rotation_euler", frame=f)
        # Repouso ao parar
        for obj in (p_e, p_d, b_e, b_d):
            obj.rotation_euler = (0, 0, 0)
            obj.keyframe_insert(data_path="rotation_euler", frame=f_fim)


def aplicar_gesto_fala(personagem: dict, f_ini: int, f_fim: int, modo: str = "firme"):
    if personagem["tipo"] != "articulado_fallback":
        return
    cab = personagem["cabeca"]
    b_d = personagem["b_dir"]
    b_e = personagem["b_esq"]
    tronco = personagem["tronco"]

    for i, f in enumerate(range(f_ini, f_fim + 1, 10)):
        if modo == "choque":
            cab.rotation_euler = (math.radians(-10 if i % 2 == 0 else -4), 0, math.radians(6 if i % 2 == 0 else -6))
            b_d.rotation_euler = (math.radians(-55), 0, math.radians(-18))
            b_e.rotation_euler = (math.radians(-55), 0, math.radians(18))
            tronco.rotation_euler = (math.radians(-8), 0, 0)
        else:
            cab.rotation_euler = (math.radians(4 if i % 2 == 0 else -3), 0, math.radians(4 if i % 3 == 0 else -4))
            b_d.rotation_euler = (math.radians(-38 if i % 2 == 0 else -18), 0, math.radians(-12))
            b_e.rotation_euler = (math.radians(-12), 0, math.radians(8))
            tronco.rotation_euler = (math.radians(2 if i % 2 == 0 else 0), 0, 0)

        for obj in (cab, b_d, b_e, tronco):
            obj.keyframe_insert(data_path="rotation_euler", frame=f)


def executar_direcao(direcao_json_path: str):
    with open(direcao_json_path, "r", encoding="utf-8") as f:
        cfg = json.load(f)

    limpar_cena()
    construir_escritorio_3d()

    modelos_dir = cfg["modelos_dir"]
    p1 = carregar_personagem(
        "Protagonista", modelos_dir,
        localizacao=(0, -3.2, 0), rotacao_z_graus=180,
        cor_terno=(0.08, 0.14, 0.28, 1.0), cor_cabelo=(0.10, 0.07, 0.05, 1.0)
    )
    p2 = carregar_personagem(
        "Antagonista", modelos_dir,
        localizacao=(0.8, 2.0, 0), rotacao_z_graus=0,
        cor_terno=(0.06, 0.06, 0.08, 1.0), cor_cabelo=(0.30, 0.25, 0.22, 1.0)
    )
    personagens = {"Protagonista": p1, "Antagonista": p2}

    scene = bpy.context.scene
    fps = cfg["fps"]
    scene.render.fps = fps
    scene.frame_start = 1
    scene.frame_end = cfg["total_frames"]

    # Câmera dinâmica
    bpy.ops.object.camera_add(location=(0, -5.2, 1.9))
    cam = bpy.context.active_object
    cam.rotation_euler = (math.radians(82), 0, 0)
    scene.camera = cam

    for cena in cfg["cenas"]:
        f_ini = cena["frame_inicio"]
        f_fim = cena["frame_fim"]

        # Movimento de câmera da cena
        cam.location = tuple(cena["cam_pos_ini"])
        cam.rotation_euler = tuple(math.radians(a) for a in cena["cam_rot_ini"])
        cam.keyframe_insert(data_path="location", frame=f_ini)
        cam.keyframe_insert(data_path="rotation_euler", frame=f_ini)

        cam.location = tuple(cena["cam_pos_fim"])
        cam.rotation_euler = tuple(math.radians(a) for a in cena["cam_rot_fim"])
        cam.keyframe_insert(data_path="location", frame=f_fim)
        cam.keyframe_insert(data_path="rotation_euler", frame=f_fim)

        ator = personagens[cena["ator"]]
        acao = cena["acao"]
        if acao == "caminhar":
            aplicar_caminhada(ator, f_ini, f_fim, tuple(cena["pos_ini"]), tuple(cena["pos_fim"]))
        elif acao in ("falar_firme", "falar_choque"):
            modo = "choque" if acao == "falar_choque" else "firme"
            aplicar_gesto_fala(ator, f_ini, f_fim, modo=modo)
            if "envelope" in cena:
                aplicar_lipsync(ator, cena["envelope"], f_ini)

    # Movimento de vida contínuo (Respiração + Piscar de Olhos)
    total_frames = cfg["total_frames"]
    for ator in personagens.values():
        aplicar_respiracao_continua(ator, total_frames, fps)
        aplicar_piscar_olhos(ator, total_frames, fps)
    aplicar_camera_shake(cam, total_frames, fps)

    # Render config (EEVEE 1080x1920)
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"

    frames_dir = cfg["frames_dir"]
    os.makedirs(frames_dir, exist_ok=True)
    scene.render.filepath = os.path.join(frames_dir, "frame_")

    bpy.ops.render.render(animation=True)
    print("RENDER_EP01_3D_ANIMADO_CONCLUIDO")


if __name__ == "__main__":
    json_path = sys.argv[sys.argv.index("--") + 1]
    executar_direcao(json_path)
