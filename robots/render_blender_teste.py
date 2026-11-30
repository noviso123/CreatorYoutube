import bpy
import math

def clean_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def create_material(name, color, roughness=0.4, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
        bsdf.inputs['Metallic'].default_value = metallic
    return mat

def setup_render_settings(output_path):
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.filepath = output_path

# --- CENÁRIO 1: ESCRITÓRIO EXECUTIVO 3D ESTILIZADO ---
def build_escritorio():
    clean_scene()
    
    # Materiais estilizados vibrantes
    mat_parede = create_material("Parede", (0.15, 0.22, 0.35, 1.0), roughness=0.5) # Azul corporativo suave
    mat_piso = create_material("Piso", (0.8, 0.72, 0.6, 1.0), roughness=0.3) # Madeira clara estilizada
    mat_mesa = create_material("Mesa", (0.95, 0.95, 0.98, 1.0), roughness=0.2) # Branco clean moderno
    mat_detalhe = create_material("Dourado", (0.9, 0.7, 0.2, 1.0), roughness=0.3, metallic=0.8) # Ouro estilizado
    mat_poltrona = create_material("Poltrona", (0.1, 0.45, 0.85, 1.0), roughness=0.4) # Azul vibrante
    mat_livros = create_material("Livros", (0.9, 0.2, 0.25, 1.0), roughness=0.4) # Vermelho estilizado
    mat_vidro = create_material("Vidro", (0.7, 0.9, 1.0, 1.0), roughness=0.1)

    # Piso
    bpy.ops.mesh.primitive_plane_add(size=12, location=(0, 0, 0))
    piso = bpy.context.active_object
    piso.data.materials.append(mat_piso)

    # Parede do fundo com janelão
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 4, 3), scale=(10, 0.2, 6))
    parede = bpy.context.active_object
    parede.data.materials.append(mat_parede)

    # Moldura da Janela Panorâmica
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 3.9, 3.2), scale=(6, 0.3, 3.5))
    janela = bpy.context.active_object
    janela.data.materials.append(mat_vidro)

    # Vista externa estilizada (Prédios simples ao fundo)
    mat_predio1 = create_material("Predio1", (0.4, 0.6, 0.85, 1.0), roughness=0.5)
    mat_predio2 = create_material("Predio2", (0.5, 0.7, 0.95, 1.0), roughness=0.5)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-1.8, 7, 3), scale=(1.5, 1.5, 6))
    b1 = bpy.context.active_object
    b1.data.materials.append(mat_predio1)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(1.5, 8, 3.5), scale=(2.0, 1.5, 7))
    b2 = bpy.context.active_object
    b2.data.materials.append(mat_predio2)

    # Grande Mesa Executiva Curva/Estilizada
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.5, 1.1), scale=(3.4, 1.6, 0.12))
    tampo = bpy.context.active_object
    tampo.data.materials.append(mat_mesa)
    
    # Pés da mesa metálicos dourados
    bpy.ops.mesh.primitive_cylinder_add(radius=0.08, depth=1.1, location=(-1.4, 0.5, 0.55))
    p1 = bpy.context.active_object
    p1.data.materials.append(mat_detalhe)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.08, depth=1.1, location=(1.4, 0.5, 0.55))
    p2 = bpy.context.active_object
    p2.data.materials.append(mat_detalhe)

    # Poltrona Executiva Estilizada
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 1.8, 1.2), scale=(1.2, 1.0, 0.2))
    assento = bpy.context.active_object
    assento.data.materials.append(mat_poltrona)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 2.2, 1.9), scale=(1.2, 0.2, 1.3))
    encosto = bpy.context.active_object
    encosto.data.materials.append(mat_poltrona)

    # Laptop Cartoon Estilizado sobre a mesa
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.3, 1.2), scale=(0.6, 0.45, 0.04))
    lap_base = bpy.context.active_object
    lap_base.data.materials.append(mat_detalhe)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.52, 1.42), scale=(0.6, 0.04, 0.42))
    lap_screen = bpy.context.active_object
    lap_screen.rotation_euler = (math.radians(-15), 0, 0)
    lap_screen.data.materials.append(mat_vidro)

    # Estante de Livros Lateral
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-3.2, 2.5, 2.5), scale=(0.8, 2.5, 4.5))
    estante = bpy.context.active_object
    estante.data.materials.append(mat_mesa)
    for i in range(4):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(-2.9, 1.8 + i*0.4, 2.2), scale=(0.5, 0.15, 0.6))
        livro = bpy.context.active_object
        livro.data.materials.append(mat_livros)

    # Iluminação Estilizada 3 Point Lighting
    # Key Light (Luz quente acolhedora)
    bpy.ops.object.light_add(type='AREA', location=(2.5, -2, 4.5))
    key_light = bpy.context.active_object
    key_light.data.energy = 300
    key_light.data.size = 2.5
    key_light.data.color = (1.0, 0.95, 0.85)

    # Fill Light (Luz azulada de preenchimento)
    bpy.ops.object.light_add(type='AREA', location=(-3, -1, 3.5))
    fill_light = bpy.context.active_object
    fill_light.data.energy = 150
    fill_light.data.size = 3.0
    fill_light.data.color = (0.7, 0.85, 1.0)

    # Sun / Sky Light vindo da janela
    bpy.ops.object.light_add(type='SUN', location=(0, 5, 5))
    sun = bpy.context.active_object
    sun.data.energy = 3.5
    sun.data.color = (0.9, 0.95, 1.0)
    sun.rotation_euler = (math.radians(45), 0, math.radians(180))

    # Câmera Vertical 9:16
    bpy.ops.object.camera_add(location=(0, -4.5, 2.2))
    cam = bpy.context.active_object
    cam.rotation_euler = (math.radians(78), 0, 0)
    bpy.context.scene.camera = cam

if __name__ == '__main__':
    out = r"c:\Users\Jhonatan\Documents\Creator Youtube\assets\novos_cenarios_3d\cenario_3d_1_escritorio_executivo.png"
    build_escritorio()
    setup_render_settings(out)
    bpy.ops.render.render(write_still=True)
    print("RENDER_COMPLETO_SUCESSO")
