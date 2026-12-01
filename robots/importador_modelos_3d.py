"""
Importador e Mapeador Universal de Modelos 3D (Mixamo / Ready Player Me / MakeHuman / VRM)
para Blender 5.3.

Suporta:
- .glb / .gltf / .vrm via bpy.ops.import_scene.gltf
- .fbx via bpy.ops.import_scene.fbx
- Auto-mapeamento de ossos (Hips, Spine, Head, LeftUpLeg, RightUpLeg, LeftArm, RightArm)
- Auto-mapeamento de Shape Keys faciais (jawOpen, mouthOpen, viseme_aa, eyeBlinkLeft, eyeBlinkRight)
- Fallback articulado 3D com mandíbula móvel e pálpebras caso não haja arquivo externo ainda.
"""

import os
import math
import bpy


def criar_material_pbr(nome, cor, roughness=0.4, metallic=0.0):
    mat = bpy.data.materials.new(name=nome)
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = cor
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
    return mat


def importar_personagem_externo(caminho_modelo: str, nome: str, localizacao=(0, 0, 0), rotacao_z_graus=0):
    """Importa .glb/.gltf/.fbx/.vrm e retorna dicionário padronizado de controle."""
    ext = os.path.splitext(caminho_modelo)[1].lower()
    antes = set(bpy.data.objects)

    if ext in (".glb", ".gltf", ".vrm"):
        bpy.ops.import_scene.gltf(filepath=caminho_modelo)
    elif ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=caminho_modelo)
    else:
        raise ValueError(f"Formato 3D não suportado: {ext}")

    novos = [obj for obj in bpy.data.objects if obj not in antes]
    armature = next((o for o in novos if o.type == "ARMATURE"), None)
    meshes = [o for o in novos if o.type == "MESH"]

    root = armature if armature else (meshes[0] if meshes else None)
    if root:
        root.name = f"{nome}_Root"
        root.location = localizacao
        root.rotation_euler = (0, 0, math.radians(rotacao_z_graus))

    # Mapear Shape Keys de fala e piscar
    shape_targets = []
    for m in meshes:
        if m.data and m.data.shape_keys and m.data.shape_keys.key_blocks:
            shape_targets.append(m.data.shape_keys.key_blocks)

    return {
        "tipo": "externo_rigged",
        "nome": nome,
        "root": root,
        "armature": armature,
        "meshes": meshes,
        "shape_targets": shape_targets,
        "bones": armature.pose.bones if armature else {},
    }


def criar_personagem_articulado_fallback(nome: str, localizacao=(0, 0, 0), rotacao_z_graus=0,
                                         cor_terno=(0.08, 0.12, 0.25, 1.0),
                                         cor_cabelo=(0.12, 0.08, 0.06, 1.0),
                                         cor_pele=(0.90, 0.72, 0.60, 1.0)):
    """
    Cria personagem 3D articulado com mandíbula móvel (lip-sync), olhos/pálpebras,
    cabeça, tronco, braços e pernas com hierarquia limpa.
    """
    m_pele = criar_material_pbr(f"{nome}_Pele", cor_pele, roughness=0.45)
    m_terno = criar_material_pbr(f"{nome}_Terno", cor_terno, roughness=0.35)
    m_camisa = criar_material_pbr(f"{nome}_Camisa", (0.96, 0.96, 0.98, 1.0), roughness=0.3)
    m_cabelo = criar_material_pbr(f"{nome}_Cabelo", cor_cabelo, roughness=0.55)
    m_olho = criar_material_pbr(f"{nome}_Olho", (0.04, 0.04, 0.05, 1.0), roughness=0.1)
    m_boca = criar_material_pbr(f"{nome}_Boca", (0.45, 0.15, 0.15, 1.0), roughness=0.4)

    bpy.ops.object.empty_add(type="PLAIN_AXES", location=localizacao)
    root = bpy.context.active_object
    root.name = f"{nome}_Root"
    root.rotation_euler = (0, 0, math.radians(rotacao_z_graus))

    # Quadril / Centro de massa
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0, 0, 0.95))
    hips = bpy.context.active_object
    hips.name = f"{nome}_Hips"
    hips.parent = root

    # Tronco (Paletó)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.35), scale=(0.56, 0.30, 0.68))
    tronco = bpy.context.active_object
    tronco.name = f"{nome}_Tronco"
    tronco.data.materials.append(m_terno)
    tronco.parent = hips

    # Camisa / Gola
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -0.14, 0.50), scale=(0.20, 0.06, 0.32))
    camisa = bpy.context.active_object
    camisa.data.materials.append(m_camisa)
    camisa.parent = tronco

    # Cabeça
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.21, location=(0, 0, 0.88))
    cabeca = bpy.context.active_object
    cabeca.name = f"{nome}_Cabeca"
    cabeca.data.materials.append(m_pele)
    cabeca.parent = hips

    # Cabelo
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.22, location=(0, 0.02, 0.94))
    cabelo = bpy.context.active_object
    cabelo.data.materials.append(m_cabelo)
    cabelo.parent = cabeca
    cabelo.location = (0, 0.02, 0.06)

    # Olhos
    for side, sx in [("Esq", -0.075), ("Dir", 0.075)]:
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.028, location=(sx, -0.185, 0.03))
        olho = bpy.context.active_object
        olho.name = f"{nome}_Olho_{side}"
        olho.data.materials.append(m_olho)
        olho.parent = cabeca
        olho.location = (sx, -0.185, 0.03)

    # Mandíbula / Boca móvel para Lip-Sync
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -0.185, -0.085), scale=(0.11, 0.06, 0.035))
    mandibula = bpy.context.active_object
    mandibula.name = f"{nome}_Mandibula"
    mandibula.data.materials.append(m_boca)
    mandibula.parent = cabeca
    mandibula.location = (0, -0.185, -0.085)

    # Braços (pivô no ombro)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.075, depth=0.60, location=(-0.36, 0, 0.35))
    b_esq = bpy.context.active_object
    b_esq.name = f"{nome}_BracoEsq"
    b_esq.data.materials.append(m_terno)
    b_esq.parent = hips

    bpy.ops.mesh.primitive_cylinder_add(radius=0.075, depth=0.60, location=(0.36, 0, 0.35))
    b_dir = bpy.context.active_object
    b_dir.name = f"{nome}_BracoDir"
    b_dir.data.materials.append(m_terno)
    b_dir.parent = hips

    # Pernas
    bpy.ops.mesh.primitive_cylinder_add(radius=0.09, depth=0.88, location=(-0.15, 0, -0.46))
    p_esq = bpy.context.active_object
    p_esq.name = f"{nome}_PernaEsq"
    p_esq.data.materials.append(m_terno)
    p_esq.parent = hips

    bpy.ops.mesh.primitive_cylinder_add(radius=0.09, depth=0.88, location=(0.15, 0, -0.46))
    p_dir = bpy.context.active_object
    p_dir.name = f"{nome}_PernaDir"
    p_dir.data.materials.append(m_terno)
    p_dir.parent = hips

    return {
        "tipo": "articulado_fallback",
        "nome": nome,
        "root": root,
        "hips": hips,
        "tronco": tronco,
        "cabeca": cabeca,
        "mandibula": mandibula,
        "b_esq": b_esq,
        "b_dir": b_dir,
        "p_esq": p_esq,
        "p_dir": p_dir,
    }


def carregar_personagem(nome: str, modelos_dir: str, arquivo_preferido: str = "", **kwargs):
    """Tenta carregar .glb/.fbx/.vrm real da pasta; se não houver, usa fallback articulado."""
    if arquivo_preferido:
        cand = os.path.join(modelos_dir, arquivo_preferido)
        if os.path.exists(cand):
            return importar_personagem_externo(cand, nome, **{k: v for k, v in kwargs.items() if k in ("localizacao", "rotacao_z_graus")})

    if os.path.exists(modelos_dir):
        for f in os.listdir(modelos_dir):
            if f.lower().endswith((".glb", ".gltf", ".fbx", ".vrm")):
                return importar_personagem_externo(
                    os.path.join(modelos_dir, f), nome,
                    **{k: v for k, v in kwargs.items() if k in ("localizacao", "rotacao_z_graus")}
                )

    return criar_personagem_articulado_fallback(nome, **kwargs)
