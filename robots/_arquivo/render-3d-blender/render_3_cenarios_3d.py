import bpy
import math

def clean_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def create_material(name, color, roughness=0.35, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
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

# ==========================================
# CENÁRIO 1: ESCRITÓRIO EXECUTIVO 3D ESTILIZADO
# ==========================================
def render_escritorio(out_path):
    clean_scene()
    
    mat_parede = create_material("Parede", (0.12, 0.18, 0.28, 1.0), roughness=0.6) # Azul elegante estilizado
    mat_piso = create_material("Piso", (0.85, 0.78, 0.65, 1.0), roughness=0.25) # Parquet madeira clara
    mat_mesa = create_material("Mesa", (0.95, 0.96, 0.98, 1.0), roughness=0.15) # Branco fosco moderno
    mat_ouro = create_material("Ouro", (0.95, 0.75, 0.2, 1.0), roughness=0.25, metallic=0.85)
    mat_poltrona = create_material("Poltrona", (0.08, 0.4, 0.8, 1.0), roughness=0.35) # Azul vibrante
    mat_laptop = create_material("Laptop", (0.2, 0.2, 0.25, 1.0), roughness=0.3, metallic=0.7)
    mat_tela = create_material("Tela", (0.3, 0.7, 1.0, 1.0), roughness=0.1)
    mat_planta = create_material("Planta", (0.15, 0.65, 0.25, 1.0), roughness=0.4)
    mat_vaso = create_material("Vaso", (0.9, 0.4, 0.3, 1.0), roughness=0.3)
    mat_vidro = create_material("Vidro", (0.6, 0.85, 1.0, 1.0), roughness=0.1)

    # Chão
    bpy.ops.mesh.primitive_plane_add(size=14, location=(0, 0, 0))
    piso = bpy.context.active_object
    piso.data.materials.append(mat_piso)

    # Parede do Fundo
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 4.2, 3), scale=(10, 0.2, 6.5))
    par = bpy.context.active_object
    par.data.materials.append(mat_parede)

    # Janelão Panorâmico Estilizado
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 4.05, 3.2), scale=(6.5, 0.25, 3.8))
    jan = bpy.context.active_object
    jan.data.materials.append(mat_vidro)
    # Moldura da janela
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 4.0, 3.2), scale=(6.7, 0.2, 0.1))
    m1 = bpy.context.active_object
    m1.data.materials.append(mat_ouro)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 4.0, 3.2), scale=(0.1, 0.2, 4.0))
    m2 = bpy.context.active_object
    m2.data.materials.append(mat_ouro)

    # Prédios 3D estilizados no horizonte
    mat_p1 = create_material("P1", (0.35, 0.55, 0.8, 1.0), roughness=0.6)
    mat_p2 = create_material("P2", (0.45, 0.65, 0.9, 1.0), roughness=0.6)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-2.2, 7.5, 3.5), scale=(1.8, 1.8, 7.5))
    b1 = bpy.context.active_object
    b1.data.materials.append(mat_p1)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(1.8, 8.5, 4.0), scale=(2.2, 1.8, 8.5))
    b2 = bpy.context.active_object
    b2.data.materials.append(mat_p2)

    # Mesa Executiva Moderna Curvada
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.6, 1.1), scale=(3.4, 1.5, 0.12))
    tampo = bpy.context.active_object
    tampo.data.materials.append(mat_mesa)
    
    # Suportes dourados
    bpy.ops.mesh.primitive_cylinder_add(radius=0.1, depth=1.1, location=(-1.4, 0.6, 0.55))
    p1 = bpy.context.active_object
    p1.data.materials.append(mat_ouro)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.1, depth=1.1, location=(1.4, 0.6, 0.55))
    p2 = bpy.context.active_object
    p2.data.materials.append(mat_ouro)

    # Poltrona 3D Estilizada
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 1.9, 1.2), scale=(1.3, 1.1, 0.22))
    ass = bpy.context.active_object
    ass.data.materials.append(mat_poltrona)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 2.3, 2.0), scale=(1.3, 0.22, 1.4))
    enc = bpy.context.active_object
    enc.data.materials.append(mat_poltrona)

    # Laptop Cartoon Estilizado 3D
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.45, 1.2), scale=(0.65, 0.45, 0.04))
    lb = bpy.context.active_object
    lb.data.materials.append(mat_laptop)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.68, 1.44), scale=(0.65, 0.04, 0.44))
    ls = bpy.context.active_object
    ls.rotation_euler = (math.radians(-18), 0, 0)
    ls.data.materials.append(mat_tela)

    # Planta Decorativa 3D de Escritório
    bpy.ops.mesh.primitive_cylinder_add(radius=0.25, depth=0.5, location=(2.2, 1.2, 0.25))
    vaso = bpy.context.active_object
    vaso.data.materials.append(mat_vaso)
    for ang in [0, 60, 120, 180, 240, 300]:
        bpy.ops.mesh.primitive_cube_add(size=1, location=(2.2, 1.2, 0.7), scale=(0.12, 0.45, 0.05))
        folha = bpy.context.active_object
        folha.rotation_euler = (math.radians(35), 0, math.radians(ang))
        folha.data.materials.append(mat_planta)

    # Luminária Moderna Suspensa Estilizada
    bpy.ops.mesh.primitive_cylinder_add(radius=0.7, depth=0.15, location=(0, 0.6, 3.8))
    lum = bpy.context.active_object
    lum.data.materials.append(mat_ouro)

    # Iluminação Pixar-Style Estilizada
    bpy.ops.object.light_add(type='AREA', location=(2.2, -1.8, 4.5))
    l1 = bpy.context.active_object
    l1.data.energy = 450
    l1.data.size = 2.8
    l1.data.color = (1.0, 0.94, 0.85)

    bpy.ops.object.light_add(type='AREA', location=(-2.5, -1.2, 3.8))
    l2 = bpy.context.active_object
    l2.data.energy = 220
    l2.data.size = 3.2
    l2.data.color = (0.65, 0.8, 1.0)

    bpy.ops.object.light_add(type='SUN', location=(0, 5, 5))
    sun = bpy.context.active_object
    sun.data.energy = 3.8
    sun.data.color = (0.95, 0.97, 1.0)
    sun.rotation_euler = (math.radians(48), 0, math.radians(180))

    # Câmera Vertical 9:16
    bpy.ops.object.camera_add(location=(0, -4.4, 2.25))
    cam = bpy.context.active_object
    cam.rotation_euler = (math.radians(78), 0, 0)
    bpy.context.scene.camera = cam

    setup_render_settings(out_path)
    bpy.ops.render.render(write_still=True)
    print("OK_ESCRITORIO")

# ==========================================
# CENÁRIO 2: SALA DE ESTAR DE MANSÃO 3D ESTILIZADA
# ==========================================
def render_mansao(out_path):
    clean_scene()

    mat_parede = create_material("ParedeMansao", (0.92, 0.88, 0.82, 1.0), roughness=0.5) # Bege suave acolhedor
    mat_piso = create_material("PisoMansao", (0.45, 0.28, 0.16, 1.0), roughness=0.2) # Madeira nobre aquecida
    mat_sofa = create_material("Sofa", (0.85, 0.35, 0.25, 1.0), roughness=0.45) # Coral/terracota vibrante acolhedor
    mat_almofada = create_material("Almofada", (0.98, 0.85, 0.35, 1.0), roughness=0.4) # Amarelo mostarda
    mat_tapete = create_material("Tapete", (0.95, 0.95, 0.92, 1.0), roughness=0.6) # Branco creme macio
    mat_mesa_centro = create_material("MesaCentro", (0.15, 0.15, 0.18, 1.0), roughness=0.15) # Mármore escuro
    mat_lareira = create_material("Lareira", (0.8, 0.8, 0.85, 1.0), roughness=0.3)
    mat_fogo = create_material("Fogo", (1.0, 0.5, 0.1, 1.0), roughness=0.1)
    mat_ouro = create_material("Ouro", (0.95, 0.75, 0.2, 1.0), roughness=0.25, metallic=0.85)

    # Chão
    bpy.ops.mesh.primitive_plane_add(size=14, location=(0, 0, 0))
    piso = bpy.context.active_object
    piso.data.materials.append(mat_piso)

    # Parede Fundo
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 4.2, 3), scale=(10, 0.2, 6.5))
    par = bpy.context.active_object
    par.data.materials.append(mat_parede)

    # Lareira Moderna Embutida no Fundo
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 4.0, 1.5), scale=(3.2, 0.35, 2.5))
    lar = bpy.context.active_object
    lar.data.materials.append(mat_lareira)
    # Nicho do fogo
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 3.9, 1.1), scale=(2.2, 0.2, 1.0))
    fogo = bpy.context.active_object
    fogo.data.materials.append(mat_fogo)

    # Tapete Macio Redondo
    bpy.ops.mesh.primitive_cylinder_add(radius=2.0, depth=0.04, location=(0, 0.8, 0.02))
    tap = bpy.context.active_object
    tap.data.materials.append(mat_tapete)

    # Sofá 3D Estilizado Curvo
    # Assento
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.4, 0.45), scale=(3.6, 1.2, 0.45))
    ass_sofa = bpy.context.active_object
    ass_sofa.data.materials.append(mat_sofa)
    # Encosto
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.95, 0.95), scale=(3.6, 0.35, 0.75))
    enc_sofa = bpy.context.active_object
    enc_sofa.data.materials.append(mat_sofa)
    # Braços do sofá
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-1.8, 0.4, 0.75), scale=(0.35, 1.2, 0.55))
    b_esq = bpy.context.active_object
    b_esq.data.materials.append(mat_sofa)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(1.8, 0.4, 0.75), scale=(0.35, 1.2, 0.55))
    b_dir = bpy.context.active_object
    b_dir.data.materials.append(mat_sofa)

    # Almofadas Estilizadas
    for pos_x in [-1.1, 1.1]:
        bpy.ops.mesh.primitive_cube_add(size=1, location=(pos_x, 0.7, 0.85), scale=(0.45, 0.25, 0.45))
        alm = bpy.context.active_object
        alm.rotation_euler = (math.radians(-15), 0, math.radians(10 if pos_x>0 else -10))
        alm.data.materials.append(mat_almofada)

    # Mesa de Centro Oval/Moderna
    bpy.ops.mesh.primitive_cylinder_add(radius=0.75, depth=0.08, location=(0, -0.6, 0.35))
    mc = bpy.context.active_object
    mc.data.materials.append(mat_mesa_centro)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.06, depth=0.35, location=(0, -0.6, 0.18))
    pe_mc = bpy.context.active_object
    pe_mc.data.materials.append(mat_ouro)

    # Luminária de Chão (Arco Moderno Dourado)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.04, depth=3.2, location=(-2.4, 1.2, 1.6))
    arc = bpy.context.active_object
    arc.data.materials.append(mat_ouro)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.35, depth=0.3, location=(-2.0, 0.8, 3.1))
    cup = bpy.context.active_object
    cup.data.materials.append(mat_ouro)

    # Iluminação Quente Acolhedora
    bpy.ops.object.light_add(type='POINT', location=(0, 3.6, 1.2))
    l_fogo = bpy.context.active_object
    l_fogo.data.energy = 280
    l_fogo.data.color = (1.0, 0.55, 0.15)

    bpy.ops.object.light_add(type='AREA', location=(2.2, -1.8, 4.0))
    l_amb = bpy.context.active_object
    l_amb.data.energy = 400
    l_amb.data.size = 3.0
    l_amb.data.color = (1.0, 0.95, 0.88)

    bpy.ops.object.light_add(type='AREA', location=(-2.2, -1.0, 3.5))
    l_fill = bpy.context.active_object
    l_fill.data.energy = 200
    l_fill.data.size = 2.5
    l_fill.data.color = (0.9, 0.85, 0.8)

    # Câmera Vertical 9:16
    bpy.ops.object.camera_add(location=(0, -4.5, 2.3))
    cam = bpy.context.active_object
    cam.rotation_euler = (math.radians(78), 0, 0)
    bpy.context.scene.camera = cam

    setup_render_settings(out_path)
    bpy.ops.render.render(write_still=True)
    print("OK_MANSAO")

# ==========================================
# CENÁRIO 3: TRIBUNAL DE JUSTIÇA 3D ESTILIZADO
# ==========================================
def render_tribunal(out_path):
    clean_scene()

    mat_parede = create_material("ParedeTribunal", (0.2, 0.25, 0.28, 1.0), roughness=0.55) # Cinza nobre institucional
    mat_piso = create_material("PisoTribunal", (0.85, 0.85, 0.88, 1.0), roughness=0.3) # Mármore claro
    mat_madeira_nobre = create_material("MadeiraJuiz", (0.35, 0.18, 0.1, 1.0), roughness=0.3) # Mogno escuro
    mat_ouro = create_material("Ouro", (0.95, 0.75, 0.2, 1.0), roughness=0.25, metallic=0.85)
    mat_vermelho = create_material("Vermelho", (0.75, 0.12, 0.15, 1.0), roughness=0.4) # Bandeira/detalhes
    mat_verde = create_material("Verde", (0.1, 0.5, 0.2, 1.0), roughness=0.4)

    # Chão
    bpy.ops.mesh.primitive_plane_add(size=14, location=(0, 0, 0))
    piso = bpy.context.active_object
    piso.data.materials.append(mat_piso)

    # Parede do Fundo Imponente com Colunas
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 4.2, 3.5), scale=(10, 0.2, 7.0))
    par = bpy.context.active_object
    par.data.materials.append(mat_parede)

    # Colunas Clássicas Estilizadas 3D
    for col_x in [-2.8, -1.2, 1.2, 2.8]:
        bpy.ops.mesh.primitive_cylinder_add(radius=0.28, depth=6.5, location=(col_x, 4.0, 3.25))
        col = bpy.context.active_object
        col.data.materials.append(mat_piso)

    # Símbolo da Justiça (Balança / Brasão Dourado) no Fundo Central
    bpy.ops.mesh.primitive_cylinder_add(radius=0.7, depth=0.1, location=(0, 3.9, 4.5))
    brasao = bpy.context.active_object
    brasao.rotation_euler = (math.radians(90), 0, 0)
    brasao.data.materials.append(mat_ouro)

    # Bancada Alta Elevada do Juiz (Tribunal)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 1.8, 1.0), scale=(4.2, 1.2, 2.0))
    bancada = bpy.context.active_object
    bancada.data.materials.append(mat_madeira_nobre)

    # Moldura Dourada da Bancada
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 1.15, 1.0), scale=(3.8, 0.1, 1.6))
    mold = bpy.context.active_object
    mold.data.materials.append(mat_ouro)

    # Cadeira Alta do Juiz
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 2.8, 2.8), scale=(1.2, 0.25, 1.8))
    enc_juiz = bpy.context.active_object
    enc_juiz.data.materials.append(mat_madeira_nobre)

    # Martelo do Juiz (Gavel) em Destaque 3D sobre a Bancada
    bpy.ops.mesh.primitive_cylinder_add(radius=0.22, depth=0.08, location=(0.7, 1.4, 2.05))
    base_m = bpy.context.active_object
    base_m.data.materials.append(mat_madeira_nobre)
    # Cabeça do martelo
    bpy.ops.mesh.primitive_cylinder_add(radius=0.08, depth=0.3, location=(0.7, 1.4, 2.15))
    cab_m = bpy.context.active_object
    cab_m.rotation_euler = (0, math.radians(90), 0)
    cab_m.data.materials.append(mat_madeira_nobre)
    # Cabo do martelo
    bpy.ops.mesh.primitive_cylinder_add(radius=0.03, depth=0.45, location=(0.7, 1.4, 2.15))
    cabo_m = bpy.context.active_object
    cabo_m.rotation_euler = (math.radians(90), 0, 0)
    cabo_m.data.materials.append(mat_ouro)

    # Bandeiras Oficiais Estilizadas ao Fundo
    bpy.ops.mesh.primitive_cylinder_add(radius=0.04, depth=4.5, location=(-2.0, 3.2, 2.25))
    haste1 = bpy.context.active_object
    haste1.data.materials.append(mat_ouro)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-1.7, 3.2, 3.5), scale=(0.7, 0.05, 1.1))
    band1 = bpy.context.active_object
    band1.data.materials.append(mat_verde)

    bpy.ops.mesh.primitive_cylinder_add(radius=0.04, depth=4.5, location=(2.0, 3.2, 2.25))
    haste2 = bpy.context.active_object
    haste2.data.materials.append(mat_ouro)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(1.7, 3.2, 3.5), scale=(0.7, 0.05, 1.1))
    band2 = bpy.context.active_object
    band2.data.materials.append(mat_vermelho)

    # Iluminação Dramática Estilizada
    bpy.ops.object.light_add(type='SPOT', location=(0, 0.5, 5.5))
    spot = bpy.context.active_object
    spot.data.energy = 700
    spot.data.spot_size = math.radians(45)
    spot.data.color = (1.0, 0.96, 0.9)
    spot.rotation_euler = (math.radians(20), 0, 0)

    bpy.ops.object.light_add(type='AREA', location=(-3.0, -1.0, 4.0))
    l_fill = bpy.context.active_object
    l_fill.data.energy = 250
    l_fill.data.size = 3.5
    l_fill.data.color = (0.7, 0.85, 1.0)

    # Câmera Vertical 9:16
    bpy.ops.object.camera_add(location=(0, -4.5, 2.3))
    cam = bpy.context.active_object
    cam.rotation_euler = (math.radians(78), 0, 0)
    bpy.context.scene.camera = cam

    setup_render_settings(out_path)
    bpy.ops.render.render(write_still=True)
    print("OK_TRIBUNAL")

if __name__ == '__main__':
    base_dir = r"c:\Users\Jhonatan\Documents\Creator Youtube\assets\novos_cenarios_3d"
    render_escritorio(f"{base_dir}\\cenario_3d_1_escritorio_executivo.png")
    render_mansao(f"{base_dir}\\cenario_3d_2_mansao_sala_estar.png")
    render_tribunal(f"{base_dir}\\cenario_3d_3_tribunal_julgamento.png")
    print("TODOS_OS_3_CENARIOS_RENDERIZADOS_COM_SUCESSO")
