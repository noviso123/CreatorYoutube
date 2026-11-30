"""
Motor de Personagens 2D Vetoriais de Alta Definição (Estilo Cut-Out / Puppet Rigging).
Inspirado na arquitetura do open-source `reeleehq/cutan`.
"""

import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 1080, 1920

def desenhar_personagem_vetorial_2d(
    char_id: str,
    emocao: str = "neutro",
    abertura_boca: float = 0.0,
    piscar: bool = False,
    traje: str = "padrao",
    machucado: bool = False,
    oculos: bool = False,
    joias: bool = True,
    tamanho=(900, 1300)
) -> Image.Image:
    cw, ch = tamanho
    img = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    paletas = {
        "helena": {
            "pele": (244, 208, 185, 255),
            "pele_sombra": (222, 178, 150, 255),
            "cabelo": (56, 28, 18, 255),
            "olhos": (35, 125, 85, 255),
            "vestido": (185, 24, 48, 255),
            "vestido_detalhe": (145, 18, 38, 255),
            "feminino": True,
        },
        "beatriz": {
            "pele": (240, 200, 175, 255),
            "pele_sombra": (218, 172, 142, 255),
            "cabelo": (185, 52, 24, 255), # Ruiva luxo
            "olhos": (145, 85, 35, 255),
            "vestido": (78, 24, 110, 255), # Roxo
            "vestido_detalhe": (58, 16, 85, 255),
            "feminino": True,
        },
        "sofia": {
            "pele": (242, 204, 180, 255),
            "pele_sombra": (220, 176, 146, 255),
            "cabelo": (26, 24, 28, 255),
            "olhos": (30, 110, 80, 255),
            "vestido": (22, 115, 80, 255),
            "vestido_detalhe": (16, 85, 58, 255),
            "feminino": True,
        },
        "gabriel": {
            "pele": (228, 186, 158, 255),
            "pele_sombra": (202, 156, 126, 255),
            "cabelo": (30, 24, 22, 255),
            "olhos": (42, 75, 115, 255),
            "terno": (24, 30, 46, 255), # Azul marinho
            "terno_detalhe": (16, 20, 32, 255),
            "camisa": (245, 246, 250, 255),
            "gravata": (185, 28, 38, 255),
            "barba": True,
            "feminino": False,
        },
        "ricardo": {
            "pele": (220, 178, 150, 255),
            "pele_sombra": (195, 150, 120, 255),
            "cabelo": (115, 118, 128, 255),
            "olhos": (55, 60, 70, 255),
            "terno": (42, 45, 52, 255),
            "terno_detalhe": (30, 32, 38, 255),
            "camisa": (240, 242, 248, 255),
            "gravata": (195, 155, 55, 255),
            "barba": False,
            "feminino": False,
        },
        # Personagens Infantis (Menino e Menina com proporções infantis fofas)
        "leo_crianca": {
            "pele": (246, 212, 190, 255),
            "pele_sombra": (225, 180, 155, 255),
            "cabelo": (55, 38, 28, 255),
            "olhos": (45, 85, 130, 255),
            "terno": (35, 75, 145, 255), # Jaquetinha azul
            "terno_detalhe": (25, 55, 115, 255),
            "camisa": (250, 250, 255, 255),
            "gravata": (225, 65, 45, 255), # Gravatinha borboleta ou camiseta
            "barba": False,
            "feminino": False,
            "crianca": True,
        },
        "nina_crianca": {
            "pele": (248, 215, 195, 255),
            "pele_sombra": (228, 185, 160, 255),
            "cabelo": (195, 145, 65, 255), # Cabelinho loiro/castanho claro
            "olhos": (35, 120, 85, 255),
            "vestido": (235, 75, 130, 255), # Vestidinho rosa/cereja
            "vestido_detalhe": (195, 45, 95, 255),
            "feminino": True,
            "crianca": True,
        },
    }

    p = paletas.get(char_id, paletas["gabriel"])

    # 1. CAMADA POSTERIOR: Cabelo Longo (Feminino)
    if p["feminino"]:
        d.ellipse([190, 260, 710, 960], fill=p["cabelo"])

    # 2. CAMADA DO CORPO: Ombros anatômicos em trapézio suave e Tronco
    if p["feminino"]:
        cor_vestido = p["vestido"]
        cor_sombra = p["vestido_detalhe"]
        # Braços com mangas e ombros naturais
        d.polygon([(90, 860), (220, 810), (180, 1300), (70, 1300)], fill=cor_sombra)
        d.polygon([(680, 810), (810, 860), (830, 1300), (720, 1300)], fill=cor_sombra)
        # Tronco
        d.polygon([(160, 1300), (210, 810), (690, 810), (740, 1300)], fill=cor_vestido)
        # Decote elegante
        d.polygon([(340, 810), (560, 810), (450, 960)], fill=p["pele"])
        d.polygon([(340, 810), (450, 960), (430, 975), (320, 825)], fill=cor_sombra)
        d.polygon([(560, 810), (450, 960), (470, 975), (580, 825)], fill=cor_sombra)
        if joias:
            d.arc([365, 820, 535, 940], 0, 180, fill=(245, 215, 85, 255), width=5)
            d.ellipse([440, 932, 460, 956], fill=(225, 25, 45, 255), outline=(255, 225, 110, 255), width=2)
    else:
        cor_terno = p["terno"]
        cor_sombra = p["terno_detalhe"]
        # Ombros masculinos estruturados naturais
        d.polygon([(70, 850), (200, 800), (170, 1300), (50, 1300)], fill=cor_sombra)
        d.polygon([(700, 800), (830, 850), (850, 1300), (730, 1300)], fill=cor_sombra)
        # Tronco
        d.polygon([(140, 1300), (200, 800), (700, 800), (760, 1300)], fill=cor_terno)
        # Lapelas chanfradas do paletó
        d.polygon([(240, 800), (350, 800), (410, 1030), (280, 950)], fill=cor_sombra)
        d.polygon([(660, 800), (550, 800), (490, 1030), (620, 950)], fill=cor_sombra)
        # Camisa social
        d.polygon([(350, 800), (550, 800), (450, 1050)], fill=p["camisa"])
        # Colarinho engomado
        d.polygon([(350, 800), (405, 845), (450, 830), (395, 800)], fill=(225, 228, 235, 255))
        d.polygon([(550, 800), (495, 845), (450, 830), (505, 800)], fill=(225, 228, 235, 255))
        # Gravata de seda
        d.polygon([(435, 825), (465, 825), (472, 1025), (450, 1060), (428, 1025)], fill=p["gravata"])

    # 3. PESCOÇO E CABEÇA
    d.rectangle([395, 650, 505, 820], fill=p["pele"])
    d.polygon([(395, 785), (505, 785), (450, 820)], fill=p["pele_sombra"])
    d.ellipse([290, 270, 610, 710], fill=p["pele"])

    # Brincos de ouro
    if p["feminino"] and joias:
        d.ellipse([275, 510, 295, 550], fill=(255, 215, 80, 255), outline=(215, 175, 50, 255), width=2)
        d.ellipse([605, 510, 625, 550], fill=(255, 215, 80, 255), outline=(215, 175, 50, 255), width=2)

    # 4. OLHOS, EXPRESSÕES E VISÃO
    eye_y = 475
    for ex in [385, 515]:
        if piscar or emocao == "dormindo":
            d.line([(ex - 30, eye_y), (ex + 30, eye_y)], fill=(32, 22, 22, 255), width=6)
        else:
            d.ellipse([ex - 32, eye_y - 20, ex + 32, eye_y + 20], fill=(252, 252, 254, 255))
            d.ellipse([ex - 16, eye_y - 16, ex + 16, eye_y + 16], fill=p["olhos"])
            d.ellipse([ex - 7, eye_y - 7, ex + 7, eye_y + 7], fill=(15, 16, 20, 255))
            d.ellipse([ex + 4, eye_y - 12, ex + 12, eye_y - 4], fill=(255, 255, 255, 255))

    # Sobrancelhas expressivas
    cor_sb = (30, 20, 20, 255)
    if emocao == "choro":
        d.line([(345, 445), (415, 425)], fill=cor_sb, width=9)
        d.line([(555, 445), (485, 425)], fill=cor_sb, width=9)
        d.line([(385, 500), (378, 610)], fill=(120, 200, 255, 230), width=8)
        d.line([(515, 500), (522, 610)], fill=(120, 200, 255, 230), width=8)
    elif emocao == "raiva":
        d.line([(345, 425), (415, 450)], fill=cor_sb, width=10)
        d.line([(555, 425), (485, 450)], fill=cor_sb, width=10)
    elif emocao == "choque":
        d.arc([345, 405, 420, 445], 180, 360, fill=cor_sb, width=9)
        d.arc([480, 405, 555, 445], 180, 360, fill=cor_sb, width=9)
    else:
        d.line([(350, 435), (415, 440)], fill=cor_sb, width=8)
        d.line([(550, 435), (485, 440)], fill=cor_sb, width=8)

    # Nariz sutil
    d.line([(450, 475), (442, 545), (458, 552)], fill=p["pele_sombra"], width=5)

    # Boca sincronizada
    my = 605
    h_boca = int(6 + abertura_boca * 30)
    if abertura_boca > 0.15:
        d.chord([405, my - h_boca // 2, 495, my + h_boca], 0, 180, fill=(95, 20, 25, 255), outline=(160, 40, 50, 255), width=3)
        d.rectangle([415, my - h_boca // 2 + 2, 485, my + 4], fill=(250, 250, 252, 255))
    else:
        if emocao == "choro":
            d.arc([405, my, 495, my + 30], 180, 360, fill=(145, 45, 50, 255), width=6)
        elif emocao == "sorriso":
            d.arc([405, my - 12, 495, my + 18], 10, 170, fill=(160, 40, 50, 255), width=6)
        else:
            d.line([(410, my), (490, my)], fill=(145, 45, 50, 255), width=6)

    # Barba alinhada
    if not p["feminino"] and p.get("barba"):
        d.chord([305, 535, 595, 715], 0, 180, fill=p["cabelo"])
        d.ellipse([395, 585, 505, 635], fill=p["pele"])
        if abertura_boca > 0.15:
            d.chord([405, my - h_boca // 2, 495, my + h_boca], 0, 180, fill=(95, 20, 25, 255))
        else:
            d.line([(415, my), (485, my)], fill=(120, 30, 35, 255), width=5)

    # Óculos
    if oculos or char_id == "beatriz":
        cor_oculos = (215, 175, 75, 255)
        d.rounded_rectangle([335, 445, 435, 510], radius=14, outline=cor_oculos, width=5)
        d.rounded_rectangle([465, 445, 565, 510], radius=14, outline=cor_oculos, width=5)
        d.line([(435, 475), (465, 475)], fill=cor_oculos, width=5)

    # 5. CABELO FRONTAL: Volume e Encaixe Perfeito
    if p["feminino"]:
        d.chord([275, 220, 625, 450], 180, 360, fill=p["cabelo"])
        d.polygon([(275, 330), (335, 370), (450, 350), (565, 370), (625, 330), (615, 290), (450, 275), (285, 290)], fill=p["cabelo"])
        d.chord([255, 330, 335, 670], 90, 270, fill=p["cabelo"])
        d.chord([565, 330, 645, 670], 270, 90, fill=p["cabelo"])
    else:
        d.chord([275, 210, 625, 440], 180, 360, fill=p["cabelo"])
        d.polygon([(275, 330), (325, 365), (450, 340), (575, 365), (625, 330), (615, 290), (450, 275), (285, 290)], fill=p["cabelo"])
        d.polygon([(275, 330), (298, 330), (292, 470), (278, 460)], fill=p["cabelo"])
        d.polygon([(625, 330), (602, 330), (608, 470), (622, 460)], fill=p["cabelo"])

    return img
