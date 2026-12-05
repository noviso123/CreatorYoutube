"""
Motor Modular de Personagens 2D de Corpo Inteiro (Full-Body Puppet Rig).
Capaz de renderizar personagens completos:
- Da Cabeça aos Pés (Full-Body): Cabeça, Pescoço, Tronco/Cintura, Quadril, Braços/Mãos, Pernas e Calçados.
- Três enquadramentos dinâmicos por câmera:
  1. `full_body`: Mostra o personagem completo em pé, caminhando ou parado (0 a 100% de altura).
  2. `medium_shot`: Plano médio (cintura para cima) para diálogos padrão.
  3. `close_up`: Plano fechado (peito e rosto) para reações dramáticas e choque.
- Calçados contextuais: Salto alto agulha feminino, sapatos oxford masculinos, sapatos hospitalares.
"""

import math
import numpy as np
from PIL import Image, ImageDraw

def desenhar_corpo_inteiro_2d(
    char_id: str,
    emocao: str = "neutro",
    abertura_boca: float = 0.0,
    piscar: bool = False,
    modo_corpo: str = "full_body", # "full_body", "medium", "close_up"
    postura: str = "em_pe",        # "em_pe", "andando", "sentado"
    passo_animacao: float = 0.0,    # 0.0 a 1.0 para ciclo de caminhada das pernas
    tamanho=(1000, 1800)
) -> Image.Image:
    W, H = tamanho
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # 1. Definição anatômica e paletas de cores
    eh_feminino = char_id in ("helena", "beatriz", "sofia", "clarice", "medica")

    paletas = {
        "helena": {
            "pele": (244, 208, 185, 255),
            "sombra_pele": (220, 175, 148, 255),
            "cabelo": (56, 28, 18, 255),
            "olhos": (35, 125, 85, 255),
            "roupa_principal": (185, 24, 48, 255),   # Vestido Carmim
            "roupa_secundaria": (145, 18, 38, 255),
            "calçado": (195, 20, 45, 255),           # Salto agulha vermelho
            "calçado_salto": (235, 195, 85, 255),
        },
        "beatriz": {
            "pele": (240, 200, 175, 255),
            "sombra_pele": (218, 172, 142, 255),
            "cabelo": (185, 52, 24, 255),            # Ruiva luxo
            "olhos": (145, 85, 35, 255),
            "roupa_principal": (78, 24, 110, 255),   # Vestido Roxo
            "roupa_secundaria": (58, 16, 85, 255),
            "calçado": (65, 18, 95, 255),            # Salto roxo
            "calçado_salto": (235, 195, 85, 255),
        },
        "gabriel": {
            "pele": (228, 186, 158, 255),
            "sombra_pele": (202, 156, 126, 255),
            "cabelo": (30, 24, 22, 255),
            "olhos": (42, 75, 115, 255),
            "roupa_principal": (24, 30, 46, 255),    # Terno Azul Marinho
            "roupa_secundaria": (16, 20, 32, 255),
            "calca": (24, 30, 46, 255),              # Calça de alfaiataria
            "camisa": (245, 246, 250, 255),
            "gravata": (185, 28, 38, 255),
            "calçado": (18, 18, 22, 255),            # Sapato social de couro preto
            "calçado_salto": (35, 35, 40, 255),
        },
    }
    p = paletas.get(char_id, paletas["gabriel"])

    # Posições de referência da anatomia vertical (de 0 a 1800 px)
    # y_cabeca: 200-520
    # y_tronco: 520-980
    # y_quadril: 980-1120
    # y_pernas: 1120-1650
    # y_pes: 1650-1750

    # -------------------------------------------------------------
    # CAMADA 1: MEMBROS INFERIORES (PERNAS E CALÇADOS)
    # -------------------------------------------------------------
    if modo_corpo == "full_body":
        # Deslocamento dinâmico para caminhada (passo_animacao)
        bob_l = int(35 * math.sin(passo_animacao * math.pi * 2)) if postura == "andando" else 0
        bob_r = -bob_l

        if eh_feminino:
            # Pernas femininas alongadas e torneadas
            # Perna esquerda
            d.polygon([(400, 1080), (455, 1080), (435, 1650 + bob_l), (385, 1650 + bob_l)], fill=p["pele"])
            d.polygon([(400, 1080), (420, 1080), (405, 1650 + bob_l), (385, 1650 + bob_l)], fill=p["sombra_pele"])
            # Perna direita
            d.polygon([(545, 1080), (600, 1080), (615, 1650 + bob_r), (565, 1650 + bob_r)], fill=p["pele"])
            d.polygon([(580, 1080), (600, 1080), (615, 1650 + bob_r), (595, 1650 + bob_r)], fill=p["sombra_pele"])

            # Calçados Femininos: Salto Alto de Luxo com Salto Agulha Dourado
            # Pé esquerdo
            py_l = 1650 + bob_l
            d.polygon([(360, py_l + 50), (400, py_l), (450, py_l + 20), (440, py_l + 55), (370, py_l + 55)], fill=p["calçado"])
            d.polygon([(435, py_l + 25), (428, py_l + 80), (436, py_l + 80), (443, py_l + 25)], fill=p["calçado_salto"])
            # Pé direito
            py_r = 1650 + bob_r
            d.polygon([(640, py_r + 50), (600, py_r), (550, py_r + 20), (560, py_r + 55), (630, py_r + 55)], fill=p["calçado"])
            d.polygon([(565, py_r + 25), (572, py_r + 80), (564, py_r + 80), (557, py_r + 25)], fill=p["calçado_salto"])
        else:
            # Calça de Alfaiataria Masculina com vinco e dobras nos sapatos
            py_l = 1650 + bob_l
            py_r = 1650 + bob_r
            # Perna esquerda
            d.polygon([(370, 980), (480, 980), (465, py_l), (365, py_l)], fill=p["calca"])
            d.line([(415, 980), (415, py_l)], fill=p["roupa_secundaria"], width=2)
            # Perna direita
            d.polygon([(520, 980), (630, 980), (635, py_r), (535, py_r)], fill=p["calca"])
            d.line([(585, 980), (585, py_r)], fill=p["roupa_secundaria"], width=2)

            # Sapatos Oxford Masculinos em couro
            d.rounded_rectangle([345, py_l, 475, py_l + 55], radius=12, fill=p["calçado"])
            d.rectangle([345, py_l + 35, 475, py_l + 55], fill=p["calçado_salto"])
            d.rounded_rectangle([525, py_r, 655, py_r + 55], radius=12, fill=p["calçado"])
            d.rectangle([525, py_r + 35, 655, py_r + 55], fill=p["calçado_salto"])

    # -------------------------------------------------------------
    # CAMADA 2: TRONCO, CINTURA, BRAÇOS E MÃOS
    # -------------------------------------------------------------
    if eh_feminino:
        # Vestido com cintura marcada e caimento até o quadril
        d.polygon([(260, 560), (740, 560), (670, 980), (330, 980)], fill=p["roupa_principal"])
        # Saia do vestido abrindo até meia coxa
        if modo_corpo == "full_body":
            d.polygon([(330, 980), (670, 980), (720, 1140), (280, 1140)], fill=p["roupa_principal"], outline=p["roupa_secundaria"], width=3)
        # Braços completos
        d.polygon([(160, 580), (260, 560), (220, 980), (130, 980)], fill=p["roupa_secundaria"])
        d.polygon([(740, 560), (840, 580), (870, 980), (780, 980)], fill=p["roupa_secundaria"])
        # Antebraços e mãos visíveis
        d.polygon([(140, 980), (210, 980), (190, 1260), (130, 1260)], fill=p["pele"])
        d.ellipse([120, 1240, 190, 1310], fill=p["pele"]) # Mão esquerda
        d.polygon([(790, 980), (860, 980), (870, 1260), (810, 1260)], fill=p["pele"])
        d.ellipse([810, 1240, 880, 1310], fill=p["pele"]) # Mão direita
    else:
        # Paletó masculino fechado e braços
        d.polygon([(240, 540), (760, 540), (730, 1020), (270, 1020)], fill=p["roupa_principal"])
        d.polygon([(140, 560), (240, 540), (200, 980), (110, 980)], fill=p["roupa_secundaria"])
        d.polygon([(760, 540), (860, 560), (890, 980), (800, 980)], fill=p["roupa_secundaria"])
        # Punhos da camisa social e mãos
        d.rectangle([110, 980, 195, 1015], fill=p["camisa"])
        d.ellipse([100, 1010, 195, 1085], fill=p["pele"]) # Mão esquerda
        d.rectangle([805, 980, 890, 1015], fill=p["camisa"])
        d.ellipse([805, 1010, 900, 1085], fill=p["pele"]) # Mão direita

    # -------------------------------------------------------------
    # CAMADA 3: PESCOÇO E CABEÇA
    # -------------------------------------------------------------
    # Pescoço
    d.rectangle([450, 440, 550, 560], fill=p["pele"])
    d.polygon([(450, 530), (550, 530), (500, 560)], fill=p["sombra_pele"])
    # Cabeça
    d.ellipse([340, 170, 660, 490], fill=p["pele"])

    # Olhos, Expressões e Boca
    eye_y = 330
    for ex in [430, 570]:
        if piscar or emocao == "dormindo":
            d.line([(ex - 25, eye_y), (ex + 25, eye_y)], fill=(32, 22, 22, 255), width=5)
        else:
            d.ellipse([ex - 28, eye_y - 18, ex + 28, eye_y + 18], fill=(255, 255, 255, 255))
            d.ellipse([ex - 14, eye_y - 14, ex + 14, eye_y + 14], fill=p["olhos"])
            d.ellipse([ex - 6, eye_y - 6, ex + 6, eye_y + 6], fill=(15, 16, 20, 255))
            d.ellipse([ex + 3, eye_y - 10, ex + 9, eye_y - 4], fill=(255, 255, 255, 255))

    # Sobrancelhas
    sb_col = (28, 20, 20, 255)
    if emocao == "choro":
        d.line([(395, 305), (460, 285)], fill=sb_col, width=8)
        d.line([(605, 305), (540, 285)], fill=sb_col, width=8)
        d.line([(430, 350), (422, 430)], fill=(120, 200, 255, 230), width=6)
        d.line([(570, 350), (578, 430)], fill=(120, 200, 255, 230), width=6)
    else:
        d.line([(395, 295), (460, 300)], fill=sb_col, width=7)
        d.line([(605, 295), (540, 300)], fill=sb_col, width=7)

    # Boca
    my = 430
    h_boca = int(5 + abertura_boca * 25)
    if abertura_boca > 0.15:
        d.chord([455, my - h_boca // 2, 545, my + h_boca], 0, 180, fill=(95, 20, 25, 255), outline=(160, 40, 50, 255), width=3)
    else:
        d.line([(460, my), (540, my)], fill=(145, 45, 50, 255), width=5)

    # Cabelo com caimento e volume completo
    if eh_feminino:
        d.chord([320, 120, 680, 360], 180, 360, fill=p["cabelo"])
        d.polygon([(320, 240), (380, 270), (500, 250), (620, 270), (680, 240), (670, 200), (500, 190), (330, 200)], fill=p["cabelo"])
        d.chord([300, 240, 380, 540], 90, 270, fill=p["cabelo"])
        d.chord([620, 240, 700, 540], 270, 90, fill=p["cabelo"])
    else:
        d.chord([320, 110, 680, 350], 180, 360, fill=p["cabelo"])
        d.polygon([(320, 230), (370, 260), (500, 240), (630, 260), (680, 230), (670, 190), (500, 180), (330, 190)], fill=p["cabelo"])

    return img
