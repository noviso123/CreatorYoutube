"""
Gerador de Lote de 500 Cenários 3D Estilizados para Blender 5.3
Categorias completas para novelas verticais (Shorts 9:16):
- Mansões e Residências de Luxo (Quartos, Salas, Cozinhas, Varandas, Closets, Banheiros)
- Mundo Corporativo e Negócios (Diretorias, Escritórios, Salas de Reunião, Recepções)
- Conflitos, Lei e Ação (Tribunais, Delegacias, Prisões, Becos, Galpões, Ruas Noturnas)
- Saúde e Emergências (Hospitais, UTIs, Quartos VIP, Clínicas, Corredores)
- Transportes e Viagens (Jatos, Limousines, Metrôs, Aeroportos, Garagens)
- Entretenimento e Encontros (Restaurantes, Cafés, Bares de Hotel, Jardins)
"""

import sys
import os
import math
import random
import bpy

# Paletas de cores estilizadas (Blender sRGB floats 0-1)
PALETAS = {
    "luxo_dourado": [(0.12, 0.14, 0.22, 1.0), (0.95, 0.94, 0.90, 1.0), (0.95, 0.75, 0.2, 1.0), (0.85, 0.75, 0.65, 1.0)],
    "corporativo_azul": [(0.10, 0.18, 0.32, 1.0), (0.92, 0.94, 0.98, 1.0), (0.20, 0.50, 0.85, 1.0), (0.75, 0.82, 0.90, 1.0)],
    "mansao_quente": [(0.92, 0.88, 0.82, 1.0), (0.45, 0.28, 0.16, 1.0), (0.85, 0.35, 0.25, 1.0), (0.98, 0.85, 0.35, 1.0)],
    "noturno_neon": [(0.06, 0.08, 0.14, 1.0), (0.15, 0.18, 0.25, 1.0), (0.95, 0.15, 0.45, 1.0), (0.15, 0.85, 0.95, 1.0)],
    "clinico_hospital": [(0.92, 0.95, 0.98, 1.0), (0.75, 0.88, 0.92, 1.0), (0.20, 0.75, 0.70, 1.0), (0.85, 0.90, 0.95, 1.0)],
    "tribunal_solene": [(0.22, 0.24, 0.28, 1.0), (0.35, 0.18, 0.10, 1.0), (0.95, 0.75, 0.20, 1.0), (0.75, 0.12, 0.15, 1.0)],
    "galpao_misterio": [(0.12, 0.13, 0.15, 1.0), (0.28, 0.30, 0.32, 1.0), (0.85, 0.55, 0.15, 1.0), (0.05, 0.05, 0.07, 1.0)],
}

ARQUETIPOS = [
    # 1. Corporativo & Diretoria
    {"tipo": "escritorio", "paleta": "corporativo_azul", "tema": "Escritorio Executivo Presidencial", "props": ["mesa", "laptop", "poltrona", "janela_panoramica", "planta", "luminaria"]},
    {"tipo": "sala_reuniao", "paleta": "corporativo_azul", "tema": "Sala de Deliberacao da Holding", "props": ["mesa_longa", "cadeiras_reuniao", "painel_graficos", "janela_panoramica"]},
    {"tipo": "recepcao_holding", "paleta": "luxo_dourado", "tema": "Recepcao Imponente do Grupo Empresarial", "props": ["balcao_recepcao", "logo_parede", "poltronas_espera", "colunas"]},
    
    # 2. Mansões & Residências
    {"tipo": "mansao_sala", "paleta": "mansao_quente", "tema": "Sala de Estar de Mansao", "props": ["sofa_curvo", "almofadas", "mesa_centro", "lareira", "tapete", "luminaria_arco"]},
    {"tipo": "mansao_quarto", "paleta": "luxo_dourado", "tema": "Suite Master de Bilionario", "props": ["cama_king", "cabeceira_veludo", "abajures", "janela_cidade", "tapete_macio"]},
    {"tipo": "mansao_varanda", "paleta": "luxo_dourado", "tema": "Penthouse com Varanda Panoramica", "props": ["guarda_corpo_vidro", "poltrona_descanso", "vista_arranhaceus", "luminaria_piso"]},
    {"tipo": "mansao_closet", "paleta": "luxo_dourado", "tema": "Closet Privativo de Luxo", "props": ["armarios_espelho", "banco_estofado", "iluminacao_nicho", "vitrine_joias"]},
    
    # 3. Lei, Julgamento & Conflito
    {"tipo": "tribunal", "paleta": "tribunal_solene", "tema": "Tribunal de Grande Instancia", "props": ["bancada_juiz", "martelo_gavel", "colunas", "brasao", "bandeiras"]},
    {"tipo": "sala_interrogatorio", "paleta": "tribunal_solene", "tema": "Sala de Interrogatorio Policial", "props": ["mesa_metal", "duas_cadeiras", "lampada_suspensa", "espelho_falso"]},
    {"tipo": "prisao_visita", "paleta": "tribunal_solene", "tema": "Salao de Visitacao Penitenciaria", "props": ["divisoria_vidro", "telefones_interfone", "bancos_metal", "grade"]},
    
    # 4. Saude & Hospital
    {"tipo": "hospital_quarto", "paleta": "clinico_hospital", "tema": "Quarto de Hospital VIP Particular", "props": ["leito_moderno", "monitor_cardiaco", "suporte_soro", "janela_persiana"]},
    {"tipo": "hospital_cirurgia", "paleta": "clinico_hospital", "tema": "Centro Cirurgico de Alta Tecnologia", "props": ["maca_cirurgica", "foco_cirurgico_teto", "paineis_digitais", "armario_inoxidavel"]},
    {"tipo": "hospital_corredor", "paleta": "clinico_hospital", "tema": "Corredor Noturno Hospitalar", "props": ["portas_duplas", "bancos_espera", "luminarias_lineares", "placa_emergencia"]},
    
    # 5. Urbano, Noite & Ação
    {"tipo": "beco_noturno", "paleta": "noturno_neon", "tema": "Beco Urbano sob Chuva e Neon", "props": ["parede_tijolos", "letreiro_neon", "lixeira_metal", "luz_poste"]},
    {"tipo": "galpao_clandestino", "paleta": "galpao_misterio", "tema": "Galpao Portuario Misterioso", "props": ["conteineres", "vigas_metal", "holofote_feixe", "paletes_madeira"]},
    {"tipo": "restaurante_luxo", "paleta": "mansao_quente", "tema": "Restaurante Bistro de Encontro Romantico", "props": ["mesas_redondas", "toalhas_brancas", "velas", "cortinas_veludo"]},
    {"tipo": "bar_lounge", "paleta": "noturno_neon", "tema": "Lounge Bar de Cobertura", "props": ["balcao_iluminado", "prateleira_garrafas", "banquetas_altas", "neons_suaves"]},
    {"tipo": "estacionamento_subsolo", "paleta": "galpao_misterio", "tema": "Garagem Subterranea Blindada", "props": ["pilares_concreto", "vagas_demarcadas", "luminarias_tubulares", "portao_seguranca"]},
    {"tipo": "elevador_luxo", "paleta": "luxo_dourado", "tema": "Interior de Elevador Panoramico Espelhado", "props": ["portas_douradas", "espelho_fundo", "botoeira_digital", "corrimão_metal"]},
    {"tipo": "jato_privativo", "paleta": "luxo_dourado", "tema": "Cabine de Jato Executivo Particular", "props": ["poltronas_reclinaveis", "janelas_ovais", "mesa_dobravel", "luz_teto_led"]},
]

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

def setup_render_engine(output_path):
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.filepath = output_path

def build_scene_procedural(seed_id, arq, out_file):
    random.seed(seed_id)
    clean_scene()
    
    pal = PALETAS[arq["paleta"]]
    # Variações sutis de tom baseada na seed
    c_wall = tuple(min(1.0, max(0.0, c + random.uniform(-0.04, 0.04))) for c in pal[0][:3]) + (1.0,)
    c_floor = tuple(min(1.0, max(0.0, c + random.uniform(-0.04, 0.04))) for c in pal[1][:3]) + (1.0,)
    c_accent = tuple(min(1.0, max(0.0, c + random.uniform(-0.04, 0.04))) for c in pal[2][:3]) + (1.0,)
    c_detail = tuple(min(1.0, max(0.0, c + random.uniform(-0.04, 0.04))) for c in pal[3][:3]) + (1.0,)
    
    mat_wall = create_mat(f"Wall_{seed_id}", c_wall, roughness=0.55)
    mat_floor = create_mat(f"Floor_{seed_id}", c_floor, roughness=0.25)
    mat_accent = create_mat(f"Accent_{seed_id}", c_accent, roughness=0.35)
    mat_detail = create_mat(f"Detail_{seed_id}", c_detail, roughness=0.2, metallic=0.7)
    mat_glass = create_mat(f"Glass_{seed_id}", (0.7, 0.88, 1.0, 1.0), roughness=0.1)

    # 1. Piso & Paredes
    bpy.ops.mesh.primitive_plane_add(size=14, location=(0, 0, 0))
    piso = bpy.context.active_object
    piso.data.materials.append(mat_floor)

    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 4.2, 3.2), scale=(10, 0.2, 6.8))
    par_fundo = bpy.context.active_object
    par_fundo.data.materials.append(mat_wall)

    # Parede lateral esquerda/direita para profundidade
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-4.8, 0, 3.2), scale=(0.2, 8.5, 6.8))
    par_esq = bpy.context.active_object
    par_esq.data.materials.append(mat_wall)

    # 2. Props estilizados com base nos requisitos do arquétipo
    props = arq["props"]
    
    if "janela_panoramica" in props or "janela_cidade" in props or "vista_arranhaceus" in props:
        # Janelão Panorâmico
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 4.05, 3.2), scale=(6.2, 0.25, 3.8))
        jan = bpy.context.active_object
        jan.data.materials.append(mat_glass)
        # Molduras douradas/metálicas
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 4.0, 3.2), scale=(6.4, 0.15, 0.1))
        m1 = bpy.context.active_object
        m1.data.materials.append(mat_detail)
        # Prédios externos estilizados 3D
        bpy.ops.mesh.primitive_cube_add(size=1, location=(-2.0, 7.5, 3.5), scale=(1.8, 1.8, 7.5))
        b1 = bpy.context.active_object
        b1.data.materials.append(mat_accent)
        bpy.ops.mesh.primitive_cube_add(size=1, location=(1.8, 8.5, 4.0), scale=(2.2, 1.8, 8.5))
        b2 = bpy.context.active_object
        b2.data.materials.append(mat_wall)

    if "mesa" in props or "mesa_longa" in props:
        largura = 4.2 if "mesa_longa" in props else 3.2
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.6, 1.1), scale=(largura, 1.5, 0.12))
        tampo = bpy.context.active_object
        tampo.data.materials.append(mat_accent)
        for px in [-largura*0.4, largura*0.4]:
            bpy.ops.mesh.primitive_cylinder_add(radius=0.1, depth=1.1, location=(px, 0.6, 0.55))
            pe = bpy.context.active_object
            pe.data.materials.append(mat_detail)

    if "poltrona" in props:
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 1.9, 1.2), scale=(1.3, 1.1, 0.22))
        ass = bpy.context.active_object
        ass.data.materials.append(mat_accent)
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 2.3, 2.0), scale=(1.3, 0.22, 1.4))
        enc = bpy.context.active_object
        enc.data.materials.append(mat_accent)

    if "laptop" in props:
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.45, 1.2), scale=(0.65, 0.45, 0.04))
        lb = bpy.context.active_object
        lb.data.materials.append(mat_detail)
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.68, 1.44), scale=(0.65, 0.04, 0.44))
        ls = bpy.context.active_object
        ls.rotation_euler = (math.radians(-18), 0, 0)
        ls.data.materials.append(mat_glass)

    if "sofa_curvo" in props or "poltronas_espera" in props:
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.5, 0.45), scale=(3.6, 1.2, 0.45))
        s_ass = bpy.context.active_object
        s_ass.data.materials.append(mat_accent)
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 1.05, 0.95), scale=(3.6, 0.35, 0.75))
        s_enc = bpy.context.active_object
        s_enc.data.materials.append(mat_accent)

    if "cama_king" in props:
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 1.2, 0.5), scale=(2.8, 3.2, 0.6))
        cama = bpy.context.active_object
        cama.data.materials.append(mat_accent)
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 2.7, 1.4), scale=(3.0, 0.25, 1.4))
        cab = bpy.context.active_object
        cab.data.materials.append(mat_detail)

    if "leito_moderno" in props or "maca_cirurgica" in props:
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 1.0, 0.7), scale=(1.8, 3.2, 0.5))
        leito = bpy.context.active_object
        leito.data.materials.append(mat_floor)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.08, depth=2.4, location=(1.2, 0.5, 1.2))
        soro = bpy.context.active_object
        soro.data.materials.append(mat_detail)

    if "monitor_cardiaco" in props:
        bpy.ops.mesh.primitive_cube_add(size=1, location=(-1.2, 1.0, 1.5), scale=(0.7, 0.1, 0.5))
        mon = bpy.context.active_object
        mon.data.materials.append(mat_accent)

    if "bancada_juiz" in props:
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 1.8, 1.0), scale=(4.2, 1.2, 2.0))
        bj = bpy.context.active_object
        bj.data.materials.append(mat_accent)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.18, depth=0.06, location=(0.7, 1.4, 2.05))
        gm = bpy.context.active_object
        gm.data.materials.append(mat_detail)

    if "colunas" in props:
        for cx in [-2.6, 2.6]:
            bpy.ops.mesh.primitive_cylinder_add(radius=0.25, depth=6.5, location=(cx, 3.9, 3.25))
            col = bpy.context.active_object
            col.data.materials.append(mat_detail)

    # 3. Iluminação Estilizada Acolhedora
    bpy.ops.object.light_add(type='AREA', location=(2.4, -1.8, 4.5))
    l_key = bpy.context.active_object
    l_key.data.energy = 450
    l_key.data.size = 3.0
    l_key.data.color = (1.0, 0.95, 0.88)

    bpy.ops.object.light_add(type='AREA', location=(-2.6, -1.2, 3.8))
    l_fill = bpy.context.active_object
    l_fill.data.energy = 220
    l_fill.data.size = 3.2
    l_fill.data.color = (0.75, 0.85, 1.0)

    # 4. Câmera Vertical Shorts 9:16
    bpy.ops.object.camera_add(location=(0, -4.5, 2.3))
    cam = bpy.context.active_object
    cam.rotation_euler = (math.radians(78), 0, 0)
    bpy.context.scene.camera = cam

    # Render e salvamento
    setup_render_engine(out_file)
    bpy.ops.render.render(write_still=True)

if __name__ == '__main__':
    # Argumentos passados via CLI: -- start_idx end_idx out_dir
    args = sys.argv
    start_idx = 1
    end_idx = 500
    out_dir = r"c:\Users\Jhonatan\Documents\Creator Youtube\assets\novos_cenarios_3d"
    
    if "--" in args:
        sub_args = args[args.index("--") + 1:]
        if len(sub_args) >= 1:
            start_idx = int(sub_args[0])
        if len(sub_args) >= 2:
            end_idx = int(sub_args[1])
        if len(sub_args) >= 3:
            out_dir = sub_args[2]

    os.makedirs(out_dir, exist_ok=True)
    num_arquetipos = len(ARQUETIPOS)

    print(f"INICIANDO_RENDER_LOTE: {start_idx} ate {end_idx}")
    for idx in range(start_idx, end_idx + 1):
        arq = ARQUETIPOS[(idx - 1) % num_arquetipos]
        nome_arq = f"cenario_3d_{idx:03d}_{arq['tipo']}.png"
        out_file = os.path.join(out_dir, nome_arq)
        
        # Pular se ja existir e for valido
        if os.path.exists(out_file) and os.path.getsize(out_file) > 100000:
            print(f"PULANDO_{idx:03d}_JA_EXISTE")
            continue
            
        build_scene_procedural(idx, arq, out_file)
        print(f"CENARIO_{idx:03d}_OK: {nome_arq}")

    print("CONCLUSAO_TOTAL_LOTE_3D")
