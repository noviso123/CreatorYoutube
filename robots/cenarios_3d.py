"""
Módulo de Cenários Arquiteturais e 3D em Perspectiva para Novelas Verticais (1080x1920).
Renderiza cenários com:
- Ponto de fuga e profundidade de perspectiva realista
- Objetos de cena detalhados (lustres de cristal, escadarias, mesas de diretoria, carros, macas, celas, sofás)
- Janelas e skylines com prédios iluminados e pôr do sol
"""

import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 1080, 1920

def desenhar_cenario_3d(cenario="escritorio"):
    bg = Image.new("RGB", (W + 160, H + 160), (14, 16, 24))
    draw = ImageDraw.Draw(bg)
    BW = W + 160
    BH = H + 160

    # Roteamento direto para o motor vetorial 2D canônico refinado
    try:
        from robots.renderizador_2d_canonico import (
            desenhar_cenario_cobertura,
            desenhar_cenario_hospital_procedural,
            desenhar_cenario_diretoria,
            desenhar_cenario_cofre,
            desenhar_cenario_paris_noturno,
            desenhar_cenario_jato_luxo
        )
        c_low = cenario.lower()
        if c_low in ("paris", "palacete", "franca"):
            return desenhar_cenario_paris_noturno(0).resize((BW, BH), Image.Resampling.LANCZOS)
        elif c_low in ("jato", "aviao", "voo", "primeira_classe"):
            return desenhar_cenario_jato_luxo(0).resize((BW, BH), Image.Resampling.LANCZOS)
        elif c_low in ("cobertura", "escritorio", "mansao"):
            return desenhar_cenario_cobertura(0).resize((BW, BH), Image.Resampling.LANCZOS)
        elif c_low in ("hospital", "quarto_hospital", "cirurgia"):
            return desenhar_cenario_hospital_procedural(0).resize((BW, BH), Image.Resampling.LANCZOS)
        elif c_low in ("diretoria", "sala_reuniao", "holding"):
            return desenhar_cenario_diretoria(0).resize((BW, BH), Image.Resampling.LANCZOS)
        elif c_low in ("cofre", "banco", "segredo"):
            return desenhar_cenario_cofre(0).resize((BW, BH), Image.Resampling.LANCZOS)
    except Exception:
        pass

    if cenario == "escritorio":
        # Parede corporativa azul marinho com boiserie e molduras
        draw.rectangle([0, 0, BW, 1420], fill=(24, 30, 44))
        for bx in [80, 440, 800]:
            draw.rounded_rectangle([bx, 180, bx + 280, 920], radius=16, outline=(42, 54, 76), width=6)
            draw.rounded_rectangle([bx + 18, 198, bx + 262, 902], radius=10, outline=(34, 44, 64), width=3)
        # Janela panorâmica central com vista de arranha-céus 3D iluminados
        draw.rectangle([180, 200, 1060, 880], fill=(10, 15, 28), outline=(65, 82, 110), width=8)
        predios = [(200, 480, 130, 400), (350, 380, 160, 500), (530, 320, 180, 560), (730, 420, 160, 460), (910, 500, 130, 380)]
        for px, py, pw, ph in predios:
            draw.rectangle([px, py, px + pw, py + ph], fill=(16, 24, 42), outline=(38, 52, 80), width=2)
            for wy in range(py + 25, py + ph - 20, 38):
                for wx in range(px + 14, px + pw - 14, 26):
                    col = (255, 220, 125) if ((wx + wy) % 5 != 0) else (140, 210, 255)
                    draw.rectangle([wx, wy, wx + 12, wy + 18], fill=col)
        # Piso de madeira nobre em perspectiva 3D
        draw.rectangle([0, 1320, BW, BH], fill=(42, 26, 20))
        for fx in range(-400, BW + 600, 160):
            draw.line([(BW // 2, 900), (fx, BH)], fill=(28, 16, 12), width=4)
        for fy in [1400, 1520, 1680, 1860]:
            draw.line([(0, fy), (BW, fy)], fill=(28, 16, 12), width=4)
        return bg

    if cenario == "mansao":
        # Mansão clássica: paredes douradas, colunas de mármore e grande escadaria
        draw.rectangle([0, 0, BW, BH], fill=(28, 20, 22))
        # Colunas coríntias com capitel e caneluras
        for cx in [40, BW - 150]:
            draw.rectangle([cx, 0, cx + 110, 1300], fill=(72, 52, 44), outline=(215, 175, 85), width=6)
            for lx in range(cx + 15, cx + 100, 18):
                draw.line([(lx, 20), (lx, 1280)], fill=(98, 74, 62), width=3)
            draw.rectangle([cx - 15, 0, cx + 125, 50], fill=(225, 185, 95))
            draw.rectangle([cx - 15, 1260, cx + 125, 1310], fill=(225, 185, 95))
        # Grande lustre de cristal 3D no teto
        draw.line([(BW // 2, 0), (BW // 2, 180)], fill=(215, 175, 85), width=6)
        draw.ellipse([BW // 2 - 180, 180, BW // 2 + 180, 360], fill=(245, 220, 135), outline=(215, 175, 85), width=6)
        for k in range(11):
            lx = BW // 2 - 150 + k * 30
            draw.polygon([(lx, 340), (lx + 14, 340), (lx + 7, 460)], fill=(255, 250, 225), outline=(215, 180, 85), width=2)
        # Escadaria imperial com tapete vermelho em perspectiva 3D
        draw.polygon([(160, 1280), (BW - 160, 1280), (BW + 60, BH), (-60, BH)], fill=(45, 30, 24))
        draw.polygon([(BW // 2 - 200, 1280), (BW // 2 + 200, 1280), (BW // 2 + 380, BH), (BW // 2 - 380, BH)], fill=(160, 22, 44), outline=(225, 185, 85), width=6)
        for sy in range(1320, BH, 70):
            draw.line([(0, sy), (BW, sy)], fill=(195, 155, 80), width=4)
        return bg

    if cenario == "quarto":
        # Suite Master de Luxo em Perspectiva 3D Completa
        draw.rectangle([0, 0, BW, BH], fill=(24, 18, 26))
        # Boiserie e papel de parede requintado
        for mx in [80, 480, 880]:
            draw.rounded_rectangle([mx, 180, mx + 280, 820], radius=16, outline=(48, 34, 52), width=5)
            draw.rounded_rectangle([mx + 18, 198, mx + 262, 802], radius=10, outline=(38, 26, 42), width=2)
        # Paredes laterais em perspectiva convergente
        draw.polygon([(0, 0), (140, 180), (140, 1420), (0, BH)], fill=(18, 14, 22))
        draw.polygon([(BW, 0), (BW - 140, 180), (BW - 140, 1420), (BW, BH)], fill=(18, 14, 22))
        # Piso de madeira nobre encerada
        draw.polygon([(0, 1380), (BW, 1380), (BW, BH), (0, BH)], fill=(45, 26, 18))
        for fx in range(-200, BW + 400, 140):
            draw.line([(BW // 2, 920), (fx, BH)], fill=(28, 16, 10), width=3)
        # Mesinhas de cabeceira e abajures luminosos
        for ax in [180, BW - 180]:
            draw.rounded_rectangle([ax - 90, 880, ax + 90, 1420], radius=14, fill=(52, 28, 22), outline=(180, 130, 70), width=4)
            draw.ellipse([ax - 100, 600, ax + 100, 800], fill=(245, 215, 110))
            draw.polygon([(ax - 65, 780), (ax + 65, 780), (ax + 40, 680), (ax - 40, 680)], fill=(255, 245, 225), outline=(215, 175, 80), width=3)
            draw.rectangle([ax - 8, 780, ax + 8, 890], fill=(215, 175, 80))
        # Cabeceira King Size em capitonê bordô e ouro
        draw.rounded_rectangle([240, 520, BW - 240, 1260], radius=28, fill=(62, 22, 34), outline=(225, 185, 95), width=8)
        for kx in range(320, BW - 300, 105):
            draw.line([(kx, 530), (kx, 1250)], fill=(82, 32, 45), width=3)
        for ky in range(600, 1240, 105):
            draw.line([(250, ky), (BW - 250, ky)], fill=(82, 32, 45), width=3)
        # Travesseiros volumosos no leito
        draw.rounded_rectangle([280, 780, 560, 1020], radius=22, fill=(245, 240, 235), outline=(210, 200, 190), width=4)
        draw.rounded_rectangle([BW - 560, 780, BW - 280, 1020], radius=22, fill=(245, 240, 235), outline=(210, 200, 190), width=4)
        # Lençol do leito
        draw.rectangle([220, 1020, BW - 220, 1380], fill=(235, 230, 225))
        return bg

    if cenario == "sala_reuniao":
        # Sala de Diretoria 3D com telão de gráficos corporativos e skyline
        draw.rectangle([0, 0, BW, 1200], fill=(20, 24, 36))
        # Telão central com balanço financeiro e ações subindo
        draw.rectangle([220, 180, BW - 220, 720], fill=(12, 18, 30), outline=(75, 120, 175), width=8)
        draw.line([(260, 620), (420, 540), (580, 570), (760, 390), (960, 310)], fill=(50, 225, 140), width=6)
        # Piso corporativo e mesa de diretoria em perspectiva 3D
        draw.rectangle([0, 1200, BW, BH], fill=(24, 28, 38))
        for lx in range(-300, BW + 500, 160):
            draw.line([(BW // 2, 850), (lx, BH)], fill=(38, 44, 58), width=3)
        # Mesa de diretoria com tampo chanfrado
        draw.polygon([(60, 1680), (BW - 60, 1680), (BW - 220, 1200), (220, 1200)], fill=(65, 34, 22), outline=(210, 165, 85), width=6)
        draw.polygon([(260, 1200), (BW - 260, 1200), (BW - 120, 1680), (120, 1680)], fill=(45, 24, 16))
        draw.polygon([(60, 1680), (BW - 60, 1680), (BW - 60, 1760), (60, 1760)], fill=(35, 16, 10), outline=(160, 115, 55), width=3)
        return bg

    if cenario == "carro":
        # Interior do carro: cockpit 3D com para-brisa, bancos de couro esportivos, volante e multimídia
        draw.polygon([(140, 280), (BW - 140, 280), (BW - 20, 1120), (20, 1120)], fill=(22, 28, 42))
        # Estrada noturna passando
        draw.polygon([(BW // 2 - 80, 440), (BW // 2 + 80, 440), (BW + 60, 1120), (-60, 1120)], fill=(32, 36, 48))
        draw.polygon([(BW // 2 - 6, 440), (BW // 2 + 6, 440), (BW // 2 + 30, 1120), (BW // 2 - 10, 1120)], fill=(245, 205, 55))
        # Retrovisor central
        draw.rounded_rectangle([BW // 2 - 120, 300, BW // 2 + 120, 375], radius=14, fill=(18, 22, 30), outline=(130, 140, 155), width=4)
        draw.rounded_rectangle([BW // 2 - 114, 306, BW // 2 + 114, 369], radius=10, fill=(35, 45, 62))
        # Bancos de couro (passageiro à esquerda e motorista à direita)
        draw.rounded_rectangle([70, 740, 410, 1300], radius=45, fill=(45, 20, 24), outline=(145, 35, 45), width=6)
        draw.rounded_rectangle([150, 640, 330, 760], radius=24, fill=(38, 18, 22), outline=(145, 35, 45), width=4)
        draw.rounded_rectangle([BW - 410, 740, BW - 70, 1300], radius=45, fill=(45, 20, 24), outline=(145, 35, 45), width=6)
        draw.rounded_rectangle([BW - 330, 640, BW - 150, 760], radius=24, fill=(38, 18, 22), outline=(145, 35, 45), width=4)
        # Painel em perspectiva 3D
        draw.polygon([(0, 1120), (BW, 1120), (BW, BH), (0, BH)], fill=(20, 22, 28), outline=(65, 72, 85), width=5)
        # Volante esportivo (lado direito)
        draw.ellipse([BW - 420, 1150, BW - 70, 1500], outline=(42, 45, 54), width=32)
        draw.ellipse([BW - 400, 1170, BW - 90, 1480], outline=(180, 140, 70), width=4)
        draw.ellipse([BW - 290, 1270, BW - 200, 1360], fill=(24, 26, 32), outline=(210, 175, 80), width=5)
        # Central multimídia digital com mapa GPS
        draw.rounded_rectangle([BW // 2 - 130, 1180, BW // 2 + 130, 1400], radius=18, fill=(10, 24, 45), outline=(55, 145, 245), width=6)
        draw.line([(BW // 2 - 100, 1360), (BW // 2 - 30, 1290), (BW // 2 + 10, 1320), (BW // 2 + 90, 1220)], fill=(245, 65, 85), width=6)
        return bg

    if cenario == "acidente":
        # Estrada noturna com pista molhada, ambulância/polícia com giroflex 3D
        draw.polygon([(0, 680), (BW, 680), (BW, BH), (0, BH)], fill=(22, 24, 30))
        draw.polygon([(BW // 2 - 100, 680), (BW // 2 + 100, 680), (BW + 180, BH), (-180, BH)], fill=(32, 34, 42))
        draw.polygon([(BW // 2 - 8, 680), (BW // 2 + 8, 680), (BW // 2 + 30, BH), (BW // 2 - 10, BH)], fill=(245, 195, 45))
        # Carro colidido e faixas de fumaça
        draw.polygon([(260, 1080), (840, 1060), (910, 1280), (200, 1300)], fill=(25, 30, 40), outline=(180, 45, 45), width=6)
        draw.polygon([(200, 1300), (270, 1260), (-120, BH), (150, BH)], fill=(255, 240, 160))
        # Ambulância / Viaduto ao fundo
        draw.rounded_rectangle([760, 920, 1050, 1130], radius=16, fill=(235, 240, 248), outline=(30, 60, 140), width=4)
        draw.rounded_rectangle([820, 890, 885, 920], radius=6, fill=(245, 25, 35))
        draw.rounded_rectangle([915, 890, 980, 920], radius=6, fill=(25, 85, 245))
        return bg

    if cenario == "cirurgia":
        # Centro Cirúrgico de alta tecnologia com foco e monitor multiparamétrico
        draw.rectangle([0, 0, BW, BH], fill=(18, 30, 38))
        for lx in [200, BW // 2, BW - 200]:
            draw.rounded_rectangle([lx - 90, 30, lx + 90, 100], radius=10, fill=(245, 250, 255))
        # Azulejos cirúrgicos
        for y in range(200, 1100, 90):
            draw.line([(0, y), (BW, y)], fill=(26, 44, 56), width=2)
        # Foco cirúrgico de teto
        draw.ellipse([BW // 2 - 200, 180, BW // 2 + 200, 420], fill=(220, 230, 240), outline=(145, 165, 185), width=8)
        draw.ellipse([BW // 2 - 120, 240, BW // 2 + 120, 360], fill=(255, 255, 255))
        # Monitor multiparamétrico com ECG
        draw.rounded_rectangle([BW - 300, 460, BW - 50, 780], radius=16, fill=(14, 20, 26), outline=(90, 130, 145), width=5)
        draw.line([(BW - 280, 560), (BW - 230, 560), (BW - 210, 500), (BW - 190, 620), (BW - 170, 560), (BW - 70, 560)], fill=(45, 245, 125), width=4)
        # Suporte de soro com bolsas
        draw.line([(180, 580), (180, 1450)], fill=(180, 190, 200), width=6)
        draw.rounded_rectangle([155, 600, 205, 700], radius=10, fill=(185, 35, 45), outline=(235, 235, 235), width=2)
        # Mesa cirúrgica em perspectiva 3D
        draw.polygon([(160, 1450), (BW - 160, 1450), (BW - 260, 1120), (260, 1120)], fill=(55, 130, 140), outline=(160, 220, 230), width=6)
        return bg

    if cenario == "hospital":
        # Quarto hospitalar: janela, cama articulada com grades e monitor de cabeceira
        draw.rectangle([0, 0, BW, BH], fill=(20, 32, 44))
        draw.rounded_rectangle([180, 200, BW - 180, 820], radius=20, fill=(30, 48, 64), outline=(145, 185, 205), width=6)
        # Cortina médica
        draw.polygon([(180, 200), (280, 200), (320, 1200), (140, 1200)], fill=(65, 95, 115), outline=(110, 145, 170), width=4)
        # Monitor de cabeceira grande e de alta visibilidade
        draw.rounded_rectangle([BW - 380, 360, BW - 60, 760], radius=18, fill=(10, 18, 28), outline=(90, 160, 195), width=6)
        draw.rectangle([BW - 360, 380, BW - 80, 580], fill=(6, 12, 18), outline=(45, 85, 110), width=3)
        draw.line([(BW - 350, 480), (BW - 300, 480), (BW - 275, 410), (BW - 250, 550), (BW - 225, 480), (BW - 90, 480)], fill=(45, 255, 135), width=5)
        # Display numérico BPM e O2
        draw.rectangle([BW - 350, 600, BW - 230, 730], fill=(14, 25, 36))
        draw.rectangle([BW - 210, 600, BW - 90, 730], fill=(14, 25, 36))
        # Suporte com soro
        draw.line([(150, 500), (150, 1450)], fill=(160, 175, 190), width=6)
        draw.rounded_rectangle([125, 520, 175, 620], radius=8, fill=(235, 245, 255), outline=(120, 150, 180), width=2)
        # Cama hospitalar articulada
        draw.rounded_rectangle([200, 960, BW - 120, 1460], radius=24, fill=(45, 65, 78), outline=(180, 205, 220), width=6)
        draw.rounded_rectangle([240, 1000, 560, 1180], radius=18, fill=(245, 250, 255), outline=(190, 205, 220), width=3)
        for gx in range(280, BW - 180, 95):
            draw.line([(gx, 1220), (gx, 1380)], fill=(190, 210, 225), width=6)
        draw.line([(260, 1220), (BW - 160, 1220)], fill=(190, 210, 225), width=8)
        return bg

    if cenario == "cadeia":
        # Presídio de segurança máxima: bloco de celas, grades metálicas volumosas e feixe de luz
        draw.rectangle([0, 0, BW, BH], fill=(18, 16, 20))
        for y in range(0, BH, 140):
            draw.line([(0, y), (BW, y)], fill=(32, 28, 32), width=3)
        # Janela alta com barras e feixe de luar
        draw.rounded_rectangle([BW // 2 - 180, 200, BW // 2 + 180, 500], radius=16, fill=(18, 38, 65), outline=(55, 60, 70), width=8)
        for bx in [BW // 2 - 110, BW // 2 - 40, BW // 2 + 30, BW // 2 + 100]:
            draw.line([(bx, 200), (bx, 500)], fill=(35, 40, 48), width=8)
        draw.polygon([(BW // 2 - 180, 500), (BW // 2 + 180, 500), (BW - 50, 1500), (50, 1500)], fill=(30, 55, 95))
        # Grades da cela
        for gx in range(50, BW, 125):
            draw.line([(gx, 0), (gx, BH)], fill=(45, 48, 56), width=24)
            draw.line([(gx - 3, 0), (gx - 3, BH)], fill=(85, 92, 105), width=6)
            draw.line([(gx + 6, 0), (gx + 6, BH)], fill=(22, 24, 28), width=8)
        for ty in [560, 1320]:
            draw.rectangle([0, ty, BW, ty + 42], fill=(42, 45, 52), outline=(22, 24, 28), width=4)
        return bg

    if cenario == "bar":
        # Bar noturno de luxo: prateleiras de cristal iluminadas com garrafas de whisky e balcão mogno
        draw.rectangle([0, 0, BW, BH], fill=(18, 12, 16))
        for sy in [320, 600, 880]:
            draw.rectangle([80, sy, BW - 80, sy + 18], fill=(185, 145, 65), outline=(245, 215, 110), width=3)
            for bx in range(120, BW - 100, 85):
                h_garrafa = 95 + (bx * 13) % 40
                cor_liquido = (220, 130, 35) if (bx // 85) % 2 == 0 else (180, 45, 45)
                draw.rounded_rectangle([bx, sy - h_garrafa, bx + 42, sy], radius=6, fill=cor_liquido, outline=(245, 240, 220), width=2)
                draw.rectangle([bx + 14, sy - h_garrafa - 28, bx + 28, sy - h_garrafa], fill=cor_liquido)
                draw.rectangle([bx + 12, sy - h_garrafa - 34, bx + 30, sy - h_garrafa - 28], fill=(215, 180, 85))
        # Balcão do bar em perspectiva 3D rebaixado para encaixar personagem
        draw.polygon([(0, 1460), (BW, 1460), (BW, 1800), (0, 1800)], fill=(55, 30, 20), outline=(215, 170, 75), width=6)
        draw.polygon([(0, 1460), (BW, 1460), (BW, 1500), (0, 1500)], fill=(85, 48, 30))
        # Banqueta e taça de cristal lapidada
        draw.polygon([(BW // 2 + 180, 1370), (BW // 2 + 250, 1370), (BW // 2 + 230, 1460), (BW // 2 + 200, 1460)], fill=(235, 145, 45), outline=(245, 250, 255), width=4)
        draw.line([(BW // 2 + 215, 1460), (BW // 2 + 215, 1495)], fill=(245, 250, 255), width=4)
        draw.line([(BW // 2 + 200, 1495), (BW // 2 + 230, 1495)], fill=(245, 250, 255), width=5)
        return bg

    if cenario == "provador":
        # Provador de loja de alta costura: espelho vitoriano, araras e puff de veludo
        draw.rectangle([0, 0, BW, BH], fill=(24, 16, 20))
        draw.rounded_rectangle([BW // 2 - 260, 100, BW // 2 + 260, 1360], radius=180, fill=(38, 30, 36), outline=(235, 195, 95), width=18)
        draw.polygon([(BW // 2 - 160, 120), (BW // 2 - 60, 120), (BW // 2 + 160, 1340), (BW // 2 + 60, 1340)], fill=(65, 52, 62))
        for ax, col in [(80, (190, 35, 55)), (160, (25, 45, 95)), (BW - 240, (215, 175, 65)), (BW - 160, (25, 95, 75))]:
            draw.line([(ax, 400), (ax + 60, 400)], fill=(185, 150, 75), width=6)
            draw.polygon([(ax + 5, 420), (ax + 55, 420), (ax + 75, 1160), (ax - 15, 1160)], fill=col, outline=(30, 20, 24), width=4)
        draw.rounded_rectangle([BW // 2 - 210, 1440, BW // 2 + 210, 1620], radius=32, fill=(135, 24, 45), outline=(215, 175, 85), width=6)
        # Bolsa de grife de luxo
        draw.rounded_rectangle([BW // 2 - 95, 1360, BW // 2 + 95, 1500], radius=18, fill=(35, 22, 18), outline=(225, 185, 85), width=5)
        draw.arc([BW // 2 - 55, 1300, BW // 2 + 55, 1390], 180, 360, fill=(225, 185, 85), width=6)
        return bg

    if cenario == "elevador":
        # Elevador Executivo de Luxo em Aço Escovado e Espelho Dourado
        draw.rectangle([0, 0, BW, BH], fill=(26, 28, 34))
        # Painéis de espelho bisotado com reflexos laterais
        draw.polygon([(0, 0), (160, 140), (160, 1540), (0, BH)], fill=(34, 38, 48), outline=(215, 175, 80), width=4)
        draw.polygon([(BW, 0), (BW - 160, 140), (BW - 160, 1540), (BW, BH)], fill=(34, 38, 48), outline=(215, 175, 80), width=4)
        # Portas duplas de aço escovado centralizadas
        draw.rectangle([160, 140, BW // 2 - 8, 1540], fill=(48, 52, 62), outline=(95, 105, 120), width=4)
        draw.rectangle([BW // 2 + 8, 140, BW - 160, 1540], fill=(48, 52, 62), outline=(95, 105, 120), width=4)
        # Frisos dourados verticais de design italiano
        for fx in [260, 420, BW - 420, BW - 260]:
            draw.line([(fx, 140), (fx, 1540)], fill=(195, 160, 75), width=3)
        # Corrimão tubular de latão polido
        draw.line([(100, 1120), (BW - 100, 1120)], fill=(245, 210, 85), width=16)
        draw.line([(100, 1126), (BW - 100, 1126)], fill=(255, 245, 180), width=4)
        # Painel digital de andares (lado direito)
        draw.rounded_rectangle([BW - 240, 520, BW - 120, 920], radius=18, fill=(14, 16, 22), outline=(215, 175, 80), width=4)
        draw.rounded_rectangle([BW - 225, 545, BW - 135, 625], radius=8, fill=(8, 10, 14), outline=(245, 45, 65), width=2)
        for by in range(655, 890, 48):
            draw.ellipse([BW - 195, by, BW - 165, by + 30], fill=(225, 185, 85), outline=(255, 235, 140), width=2)
        # Piso de granito polido com iluminação convergente
        draw.polygon([(0, 1540), (BW, 1540), (BW, BH), (0, BH)], fill=(22, 24, 28))
        draw.polygon([(160, 1540), (BW - 160, 1540), (BW - 40, BH), (40, BH)], fill=(38, 42, 50), outline=(215, 175, 80), width=6)
        return bg

    if cenario == "cobertura":
        # Cobertura penthouse com pôr do sol dourado e vista da metrópole
        draw.rectangle([0, 0, BW, BH], fill=(28, 18, 16))
        draw.rectangle([60, 100, BW - 60, 860], fill=(18, 22, 38), outline=(65, 75, 95), width=8)
        draw.ellipse([BW // 2 - 280, 240, BW // 2 + 280, 800], fill=(245, 145, 60))
        for px in range(100, BW - 80, 105):
            ph = 250 + (px * 31) % 420
            draw.rectangle([px, 860 - ph, px + 80, 860], fill=(16, 20, 32), outline=(42, 52, 70), width=2)
            for wy in range(860 - ph + 25, 840, 36):
                for wx in range(px + 10, px + 70, 20):
                    draw.rectangle([wx, wy, wx + 8, wy + 14], fill=(255, 215, 120))
        draw.rectangle([0, 860, BW, BH], fill=(42, 24, 18))
        for lx in range(-300, BW + 500, 160):
            draw.line([(BW // 2, 860), (lx, BH)], fill=(28, 14, 10), width=4)
        draw.rectangle([30, 820, BW - 30, 960], fill=(45, 65, 85), outline=(215, 185, 95), width=6)
        return bg


    if cenario in ("porta_quarto", "corredor_quarto"):
        # Corredor escuro da mansão olhando para a porta aberta iluminada do quarto
        draw.rectangle([0, 0, BW, BH], fill=(20, 16, 26))
        for x in range(0, BW, 110):
            draw.line([(x, 0), (x, BH)], fill=(28, 22, 38), width=2)
        # Portal da porta dupla aberto em perspectiva 3D
        draw.polygon([(180, 220), (BW - 180, 220), (BW - 110, BH), (110, BH)], fill=(45, 30, 20), outline=(210, 175, 80), width=6)
        # Interior do quarto iluminado visto através da porta aberta
        draw.polygon([(240, 280), (BW - 240, 280), (BW - 170, BH), (170, BH)], fill=(55, 30, 40))
        # Piso de madeira nobre do quarto refletindo luz dourada
        draw.polygon([(170, 1250), (BW - 170, 1250), (BW - 110, BH), (110, BH)], fill=(75, 42, 28), outline=(125, 75, 45), width=3)
        # Cama ao fundo dentro do quarto
        draw.rounded_rectangle([BW // 2 - 220, 750, BW // 2 + 220, 1180], radius=15, fill=(90, 20, 35), outline=(215, 175, 80), width=4)
        draw.rounded_rectangle([BW // 2 - 190, 820, BW // 2 - 30, 920], radius=8, fill=(240, 235, 225))
        draw.rounded_rectangle([BW // 2 + 30, 820, BW // 2 + 190, 920], radius=8, fill=(240, 235, 225))
        # Batentes da porta abertos para os lados
        draw.polygon([(180, 220), (240, 280), (170, BH), (110, BH)], fill=(32, 20, 14), outline=(180, 140, 60), width=3)
        draw.polygon([(BW - 180, 220), (BW - 240, 280), (BW - 170, BH), (BW - 110, BH)], fill=(32, 20, 14), outline=(180, 140, 60), width=3)
        return bg

    # Fallback genérico elegante
    draw.rectangle([0, 0, BW, BH], fill=(18, 22, 32))
    draw.rectangle([80, 120, BW - 80, BH - 120], outline=(65, 80, 110), width=6)
    return bg
