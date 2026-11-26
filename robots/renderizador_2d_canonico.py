"""
Motor Canônico 2D Procedural da Novela "A Vingança de Helena"
Fidelidade 100% pixel-a-pixel ao estilo original publicado no YouTube (canal Drama Shorts Play):
- Fundo: Cobertura noturna com janela panorâmica de 4 vidros (vigas finas escuras), chuva fina caindo,
         grande lua circular azulada centralizada, arranha-céus pretos com janelas amarelas e azuis,
         peitoril de madeira nobre escura na base.
- Personagens: Vetores geométricos estilizados (estilo avatar/fantoche limpo):
               Cabeça oval simétrica, cabelo tigela escuro com franja curvada e costeletas,
               olhos amendoados brancos com íris azul, pupila preta e brilho branco,
               sobrancelhas pretas (uma ligeiramente arqueada de desdém), nariz em traço angular,
               boca viva avermelhada com sincronia labial (abertura proporcional à voz),
               ombros e peito masculinos em terno azul escuro, camisa branca e gravata vermelha,
               versões equivalentes para Helena (cabelo castanho/vermelho, vestido carmim) e Beatriz.
- Botão/badge oval amarelo na esquerda.
- Legenda idêntica ao print com palavras-chave destacadas em amarelo vivo.
"""

import math
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920

PALETA_CANONICA = {
    "gabriel": {
        "pele": (231, 190, 160),
        "pele_sombra": (195, 154, 124),
        "cabelo": (29, 27, 27),
        "olhos": (55, 75, 115),
        "terno": (28, 35, 52),
        "terno_gola": (20, 24, 38),
        "camisa": (245, 248, 252),
        "gravata": (155, 30, 40),
        "tipo": "masculino",
    },
    "helena": {
        "pele": (244, 205, 180),
        "pele_sombra": (214, 168, 142),
        "cabelo": (52, 28, 20),
        "olhos": (40, 135, 90),
        "vestido": (185, 24, 45),
        "vestido_detalhe": (135, 16, 32),
        "tipo": "feminino",
    },
    "beatriz": {
        "pele": (238, 198, 172),
        "pele_sombra": (208, 162, 134),
        "cabelo": (175, 50, 24),
        "olhos": (145, 85, 35),
        "vestido": (75, 22, 105),
        "vestido_detalhe": (52, 14, 75),
        "tipo": "feminino",
    },
    "clara": {
        "pele": (236, 196, 170),
        "pele_sombra": (205, 160, 132),
        "cabelo": (50, 36, 30),
        "olhos": (50, 85, 110),
        "vestido": (240, 245, 250), # Jaleco médico
        "vestido_detalhe": (200, 215, 225),
        "camisa": (45, 140, 160),
        "tipo": "feminino",
    },
    "camille": { # Irmã Gêmea de Helena em Paris (alta costura parisiense)
        "pele": (244, 205, 180),
        "pele_sombra": (214, 168, 142),
        "cabelo": (28, 25, 28), # Morena chic parisiense
        "olhos": (40, 135, 90), # Mesmos olhos verdes de Helena
        "vestido": (25, 28, 38), # Haute couture preto elegante
        "vestido_detalhe": (215, 175, 75), # Detalhes em ouro
        "tipo": "feminino",
    },
    "henrique": { # O Magnata francês / aliado sombrio
        "pele": (230, 188, 158),
        "pele_sombra": (200, 155, 126),
        "cabelo": (120, 125, 135), # Grisalho de poder
        "olhos": (45, 70, 95),
        "terno": (35, 42, 54),
        "terno_gola": (24, 28, 38),
        "camisa": (245, 248, 252),
        "gravata": (195, 155, 55), # Gravata dourada champagne
        "tipo": "masculino",
    }
}

def obter_fonte(tam: int):
    candidatos = [
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\tahomabd.ttf",
    ]
    for c in candidatos:
        if os.path.exists(c):
            try:
                return ImageFont.truetype(c, tam)
            except Exception:
                pass
    return ImageFont.load_default()

def desenhar_cenario_cobertura(frame_idx: int = 0) -> Image.Image:
    """Desenha a cobertura de luxo noturna fiel ao print."""
    bg = Image.new("RGB", (W, H), (14, 18, 28))
    d = ImageDraw.Draw(bg)

    # 1. Céu noturno escuro com gradiente suave
    for y in range(0, 1080, 10):
        t = y / 1080.0
        r = int(9 + 8 * t)
        g = int(13 + 10 * t)
        b = int(25 + 14 * t)
        d.rectangle([0, y, W, y + 10], fill=(r, g, b))

    # 2. Grande Lua Circular Azulada (Centro X=535, Y=560, Raio=320) com halo atmosférico duplo
    d.ellipse([195, 220, 875, 900], fill=(22, 34, 62))
    d.ellipse([215, 240, 855, 880], fill=(36, 52, 90))
    d.ellipse([240, 265, 830, 855], fill=(48, 68, 115))

    # 3. Arranha-céus iluminados no skyline com antenas e faróis de topo
    rng = np.random.default_rng(101)
    predios = [
        (0, 720, 110),
        (105, 800, 130),
        (230, 680, 140),
        (365, 760, 125),
        (485, 710, 150),
        (630, 670, 135),
        (760, 750, 140),
        (895, 700, 120),
        (1010, 780, 100),
    ]

    for px, py, pw in predios:
        # Antena no topo de arranha-céus selecionados com beacon de alerta aéreo
        if pw > 125:
            ax = px + pw // 2
            d.line([(ax, py - 40), (ax, py)], fill=(90, 100, 120), width=3)
            cor_topo = (255, 50, 50) if ((frame_idx // 20) % 2 == 0) else (140, 30, 30)
            d.ellipse([ax - 4, py - 46, ax + 4, py - 38], fill=cor_topo)

        d.rectangle([px, py, px + pw, 1080], fill=(12, 14, 20), outline=(28, 32, 44), width=1)
        for wy in range(py + 25, 1060, 40):
            for wx in range(px + 14, px + pw - 14, 26):
                rand_val = rng.random()
                if rand_val > 0.38:
                    col = (252, 208, 95) if rand_val > 0.45 else (140, 205, 255)
                    d.rectangle([wx, wy, wx + 13, wy + 18], fill=col)

    # 4. Tráfego urbano e viaduto noturno iluminado na base dos prédios
    d.line([(0, 1045), (W, 1045)], fill=(255, 200, 90, 160), width=3)
    d.line([(0, 1055), (W, 1055)], fill=(255, 60, 60, 160), width=3)

    # 5. Vigas verticais finas da janela panorâmica com frisos metálicos
    vigas_x = [15, 240, 540, 840, 1065]
    for vx in vigas_x:
        d.rectangle([vx - 6, 0, vx + 6, 1080], fill=(16, 18, 24))
        d.line([(vx, 0), (vx, 1080)], fill=(45, 52, 68), width=2)

    # 6. Gotas e filetes de chuva contínua escorrendo pelo vidro panorâmico
    rng_chuva = np.random.default_rng(200 + (frame_idx % 30))
    for _ in range(75):
        rx = int(rng_chuva.integers(0, W))
        ry = int((rng_chuva.integers(0, 1080) + frame_idx * 34) % 1080)
        comp = int(rng_chuva.integers(24, 52))
        d.line([(rx, ry), (rx - 4, ry + comp)], fill=(160, 195, 240, 125), width=2)

    # 7. Peitoril de madeira nobre escura com reflexo suave da chuva
    d.rectangle([0, 1065, W, H], fill=(20, 18, 22))
    d.line([(0, 1065), (W, 1065)], fill=(195, 160, 85), width=5)
    d.line([(0, 1072), (W, 1072)], fill=(48, 42, 50), width=2)

    # 7. Botão oval amarelo (do print)
    d.ellipse([45, 1240, 205, 1325], fill=(251, 194, 80))

    return bg

def desenhar_cenario_hospital_procedural(frame_idx: int = 0) -> Image.Image:
    """Desenha o quarto de hospital VIP noturno em estilo 2D procedural limpo."""
    bg = Image.new("RGB", (W, H), (18, 24, 32))
    d = ImageDraw.Draw(bg)

    # Paredes do hospital em tom azulado sóbrio
    for y in range(0, 1120, 10):
        t = y / 1120.0
        r = int(18 + 12 * t)
        g = int(28 + 14 * t)
        b = int(40 + 16 * t)
        d.rectangle([0, y, W, y + 10], fill=(r, g, b))

    # Janela panorâmica noturna com vista da cidade
    d.rectangle([180, 200, 900, 850], fill=(12, 18, 30), outline=(45, 60, 80), width=6)
    # Prédios iluminados na janela
    rng = np.random.default_rng(77)
    for bx in range(200, 880, 90):
        bh = int(rng.integers(240, 520))
        by = 850 - bh
        d.rectangle([bx, by, bx + 75, 850], fill=(10, 14, 22))
        for wy in range(by + 18, 830, 32):
            for wx in range(bx + 10, bx + 65, 20):
                if rng.random() > 0.4:
                    col = (250, 215, 110) if rng.random() > 0.35 else (135, 205, 255)
                    d.rectangle([wx, wy, wx + 10, wy + 14], fill=col)

    # Monitor cardíaco ECG tecnológico na parede com traço dinâmico e display numérico
    d.rectangle([910, 360, 1075, 590], fill=(8, 12, 18), outline=(65, 95, 130), width=5)
    d.rectangle([918, 368, 1067, 582], fill=(4, 8, 14))
    # Valores vitais no visor (BPM 78, O2 99%)
    d.rectangle([926, 376, 960, 395], fill=(45, 245, 120))
    d.rectangle([1020, 376, 1055, 395], fill=(60, 180, 255))
    # Pulso animado do ECG percorrendo a tela
    pts = [(925, 480), (955, 480), (970, 420), (985, 540), (1000, 480), (1060, 480)]
    for i in range(len(pts) - 1):
        d.line([pts[i], pts[i + 1]], fill=(45, 245, 120), width=4)
    # Ponto luminoso de varredura do ECG
    px_scan = 925 + (frame_idx * 6) % 135
    d.ellipse([px_scan - 3, 477, px_scan + 3, 483], fill=(200, 255, 220))

    # Soro / suporte hospitalar metálico à esquerda com câmara de gotejamento
    d.line([(100, 240), (100, 1100)], fill=(175, 190, 205), width=6)
    d.line([(60, 240), (140, 240)], fill=(175, 190, 205), width=5) # Gancho superior
    # Bolsa de soro com nível de líquido visível
    d.rounded_rectangle([75, 260, 125, 390], radius=15, fill=(225, 242, 255, 190), outline=(150, 180, 210), width=3)
    d.rectangle([80, 310, 120, 385], fill=(160, 215, 255, 160))
    # Tubo flexível com clamp azul
    d.line([(100, 390), (100, 680)], fill=(210, 235, 255), width=3)
    d.rectangle([94, 460, 106, 480], fill=(40, 110, 220))

    # Piso vinílico de hospital
    d.rectangle([0, 1080, W, H], fill=(28, 36, 46))
    d.line([(0, 1080), (W, 1080)], fill=(45, 58, 72), width=5)

    # Botão oval amarelo (identidade visual consistente)
    d.ellipse([45, 1240, 205, 1325], fill=(251, 194, 80))

    return bg

def desenhar_cenario_diretoria(frame_idx: int = 0) -> Image.Image:
    """Desenha a Sala da Diretoria da Holding no mesmo estilo 2D noturno."""
    bg = Image.new("RGB", (W, H), (16, 20, 30))
    d = ImageDraw.Draw(bg)

    # Paredes em boiserie cinza escuro corporativo com frisos dourados
    for y in range(0, 1100, 10):
        t = y / 1100.0
        d.rectangle([0, y, W, y + 10], fill=(int(14 + 10 * t), int(18 + 12 * t), int(26 + 16 * t)))

    # Janela panorâmica central de reunião
    d.rectangle([140, 180, 940, 880], fill=(10, 14, 24), outline=(40, 52, 70), width=6)
    rng = np.random.default_rng(88)
    for bx in range(160, 920, 85):
        bh = int(rng.integers(300, 620))
        by = 880 - bh
        d.rectangle([bx, by, bx + 70, 880], fill=(8, 12, 18))
        for wy in range(by + 20, 860, 36):
            for wx in range(bx + 12, bx + 60, 22):
                if rng.random() > 0.4:
                    col = (252, 210, 105) if rng.random() > 0.35 else (130, 195, 255)
                    d.rectangle([wx, wy, wx + 11, wy + 16], fill=col)

    # Molduras nobres com linhas finas douradas nas paredes laterais
    for mx in [30, 980]:
        d.rounded_rectangle([mx, 260, mx + 70, 860], radius=8, outline=(185, 150, 75), width=4)
        d.rounded_rectangle([mx + 10, 280, mx + 60, 840], radius=6, outline=(110, 85, 40), width=2)

    # Lustre monumental de cristal suspenso no teto
    cx = 540
    d.line([(cx, 0), (cx, 90)], fill=(215, 175, 80), width=4)
    d.ellipse([cx - 80, 85, cx + 80, 115], fill=(35, 28, 24), outline=(235, 195, 95), width=3)
    for lx in range(cx - 70, cx + 75, 20):
        # Cristais pendentes brilhantes
        d.line([(lx, 115), (lx, 150)], fill=(225, 240, 255), width=2)
        d.polygon([(lx - 5, 150), (lx + 5, 150), (lx, 168)], fill=(245, 250, 255), outline=(255, 220, 110), width=1)

    # Mesa de diretoria em madeira de lei escura com laptop corporativo e caneta dourada
    d.rectangle([0, 1075, W, H], fill=(24, 16, 14))
    d.line([(0, 1075), (W, 1075)], fill=(225, 185, 85), width=5)
    # Notebook corporativo fechado de titânio na lateral direita
    d.polygon([(920, 1070), (990, 1070), (980, 1045), (930, 1045)], fill=(80, 88, 105), outline=(170, 180, 200), width=2)
    d.line([(922, 1070), (988, 1070)], fill=(215, 225, 240), width=2)

    # Botão oval amarelo (marca canônica)
    d.ellipse([45, 1240, 205, 1325], fill=(251, 194, 80))
    return bg

def desenhar_cenario_cofre(frame_idx: int = 0) -> Image.Image:
    """Desenha a Sala do Cofre Secreto do Fundador no estilo 2D canônico."""
    bg = Image.new("RGB", (W, H), (12, 14, 20))
    d = ImageDraw.Draw(bg)

    # Paredes de aço escovado e concreto blindado
    for y in range(0, 1100, 10):
        t = y / 1100.0
        v = int(18 + 14 * t)
        d.rectangle([0, y, W, y + 10], fill=(v, v + 2, v + 6))

    # Grande Porta Redonda de Cofre de Alta Segurança no fundo
    cx, cy = 540, 560
    # Aro externo
    d.ellipse([cx - 360, cy - 360, cx + 360, cy + 360], fill=(28, 34, 44), outline=(195, 165, 80), width=12)
    d.ellipse([cx - 290, cy - 290, cx + 290, cy + 290], fill=(20, 24, 32), outline=(90, 110, 135), width=8)
    # Travas radiais do cofre
    for ang in range(0, 360, 45):
        rad = math.radians(ang)
        x1 = cx + int(210 * math.cos(rad))
        y1 = cy + int(210 * math.sin(rad))
        x2 = cx + int(340 * math.cos(rad))
        y2 = cy + int(340 * math.sin(rad))
        d.line([(x1, y1), (x2, y2)], fill=(195, 165, 80), width=10)
    # Manivela central do cofre
    d.ellipse([cx - 100, cy - 100, cx + 100, cy + 100], fill=(45, 55, 70), outline=(235, 200, 95), width=6)
    d.ellipse([cx - 35, cy - 35, cx + 35, cy + 35], fill=(215, 180, 85))

    # Feixe de luz dramático sobre o centro
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d_ov = ImageDraw.Draw(overlay)
    d_ov.polygon([(cx - 120, 0), (cx + 120, 0), (cx + 380, 1100), (cx - 380, 1100)], fill=(255, 235, 160, 22))
    bg = Image.alpha_composite(bg.convert("RGBA"), overlay).convert("RGB")
    d = ImageDraw.Draw(bg)

    # Piso blindado de alta resistência
    d.rectangle([0, 1080, W, H], fill=(20, 22, 28))
    d.line([(0, 1080), (W, 1080)], fill=(185, 150, 70), width=5)

    # Botão oval amarelo
    d.ellipse([45, 1240, 205, 1325], fill=(251, 194, 80))
    return bg

def desenhar_cenario_paris_noturno(frame_idx: int = 0) -> Image.Image:
    """Desenha a sacada monumental de um palacete em Paris com a Torre Eiffel detalhada com treliças, cidade iluminada e farol dinâmico."""
    bg = Image.new("RGB", (W, H), (10, 12, 22))
    d = ImageDraw.Draw(bg)

    # 1. Céu parisiense crepuscular noturno com degradê elegante
    for y in range(0, 1100, 8):
        t = y / 1100.0
        r = int(8 + 14 * t)
        g = int(10 + 16 * t)
        b = int(24 + 22 * t)
        d.rectangle([0, y, W, y + 8], fill=(r, g, b))

    # 2. Lua cheia de Paris com halo atmosférico triplo
    d.ellipse([680, 190, 980, 490], fill=(24, 34, 60))
    d.ellipse([700, 210, 960, 470], fill=(38, 52, 88))
    d.ellipse([720, 230, 940, 450], fill=(54, 72, 115))
    d.ellipse([740, 250, 920, 430], fill=(85, 105, 145))

    # 3. Estrelas cintilantes nos céus de Paris
    rng_est = np.random.default_rng(42)
    for _ in range(45):
        ex = int(rng_est.integers(15, W - 15))
        ey = int(rng_est.integers(30, 680))
        brilho = int(185 + 70 * math.sin((frame_idx * 0.12) + ex))
        d.ellipse([ex - 2, ey - 2, ex + 2, ey + 2], fill=(brilho, brilho, min(255, brilho + 25)))

    # 4. Farol giratório da Torre Eiffel (feixe volumétrico com alcance visual realista)
    cx = 540
    ang_farol = (frame_idx * 0.045) % (2 * math.pi)
    x_feixe = cx + int(520 * math.cos(ang_farol))
    y_feixe = 270 + int(140 * math.sin(ang_farol))
    overlay_luz = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d_luz = ImageDraw.Draw(overlay_luz)
    d_luz.polygon([(cx, 260), (x_feixe - 85, y_feixe), (x_feixe + 85, y_feixe)], fill=(255, 245, 190, 28))
    bg = Image.alpha_composite(bg.convert("RGBA"), overlay_luz).convert("RGB")
    d = ImageDraw.Draw(bg)

    # 5. TORRE EIFFEL DETALHADA COM TRELIÇAS VETORIAIS E ILUMINAÇÃO DOURADA
    # Cúpula e farol no topo
    d.line([(cx, 230), (cx, 310)], fill=(255, 235, 145), width=5)
    d.ellipse([cx - 8, 305, cx + 8, 321], fill=(255, 240, 160))

    # Nível superior (Coluna piramidal com treliças em X)
    d.polygon([(cx - 16, 320), (cx + 16, 320), (cx + 50, 580), (cx - 50, 580)], fill=(22, 20, 32), outline=(255, 215, 100), width=3)
    for ty in range(350, 560, 45):
        # Plataformas intermediárias e travessas em X
        w_top = int(16 + (ty - 320) * 0.13)
        w_bot = int(16 + (ty + 45 - 320) * 0.13)
        d.line([(cx - w_top, ty), (cx + w_bot, ty + 45)], fill=(235, 195, 85), width=2)
        d.line([(cx + w_top, ty), (cx - w_bot, ty + 45)], fill=(235, 195, 85), width=2)
        d.line([(cx - w_top, ty), (cx + w_top, ty)], fill=(255, 220, 110), width=2)

    # Primeira grande plataforma de observação
    d.rectangle([cx - 65, 580, cx + 65, 608], fill=(255, 215, 95), outline=(180, 140, 50), width=2)

    # Nível intermediário (corpo central)
    d.polygon([(cx - 58, 608), (cx + 58, 608), (cx + 105, 780), (cx - 105, 780)], fill=(18, 16, 26), outline=(255, 215, 100), width=3)
    for ty in range(630, 760, 50):
        w_top = int(58 + (ty - 608) * 0.27)
        w_bot = int(58 + (ty + 50 - 608) * 0.27)
        d.line([(cx - w_top, ty), (cx + w_bot, ty + 50)], fill=(235, 195, 85), width=2)
        d.line([(cx + w_top, ty), (cx - w_bot, ty + 50)], fill=(235, 195, 85), width=2)

    # Segunda plataforma iluminada
    d.rectangle([cx - 115, 780, cx + 115, 810], fill=(255, 215, 95), outline=(180, 140, 50), width=2)

    # Base dos 4 pilares monumentais em arco
    d.polygon([(cx - 110, 810), (cx + 110, 810), (cx + 215, 1080), (cx - 215, 1080)], fill=(14, 12, 20), outline=(255, 210, 95), width=4)
    # Arco monumental inferior
    d.arc([cx - 130, 860, cx + 130, 1090], 180, 360, fill=(255, 225, 115), width=6)
    # Treliças dos pilares da base
    for py in range(830, 1060, 60):
        d.line([(cx - 110 - (py - 810) * 0.38, py), (cx - 70 - (py - 810) * 0.20, py + 50)], fill=(235, 195, 85), width=2)
        d.line([(cx + 110 + (py - 810) * 0.38, py), (cx + 70 + (py - 810) * 0.20, py + 50)], fill=(235, 195, 85), width=2)

    # 6. SKYLINE DE PARIS COM EDIFÍCIOS HAUSSMANNIANOS, TELHADOS DE ZINCO E JANELAS ILUMINADAS
    rng = np.random.default_rng(88)
    for bx in range(0, W, 85):
        bh = int(rng.integers(230, 420))
        by = 1060 - bh
        # Corpo do edifício em pedra calcária parisiense escura
        d.rectangle([bx, by, bx + 78, 1060], fill=(12, 14, 22), outline=(35, 42, 58), width=2)
        # Telhado clássico de mansarda haussmanniano em zinco azulado
        d.polygon([(bx - 4, by), (bx + 82, by), (bx + 68, by - 35), (bx + 10, by - 35)], fill=(26, 34, 52), outline=(45, 58, 80), width=2)
        # Chaminés parisienses nos telhados
        d.rectangle([bx + 18, by - 52, bx + 28, by - 35], fill=(55, 40, 36))
        d.rectangle([bx + 50, by - 48, bx + 58, by - 35], fill=(55, 40, 36))
        # Janelas francesas iluminadas com cortinas e persianas
        for wy in range(by + 20, 1040, 38):
            for wx in range(bx + 12, bx + 65, 24):
                if rng.random() > 0.35:
                    col = (255, 228, 130) if rng.random() > 0.3 else (140, 205, 255)
                    d.rectangle([wx, wy, wx + 13, wy + 20], fill=col)
                    d.line([(wx + 6, wy), (wx + 6, wy + 20)], fill=(30, 25, 20), width=1) # Divisória de janela

    # Luz suave no horizonte do Rio Sena
    d.line([(0, 1058), (W, 1058)], fill=(75, 110, 160, 120), width=3)

    # 7. SACADA MONUMENTAL DE PALACETE COM CORRIMÃO DOURADO E GUARDA-CORPO DE FERRO FORJADO
    d.rectangle([0, 1055, W, H], fill=(18, 16, 22))
    # Peitoril em pedra nobre com friso duplo dourado
    d.line([(0, 1055), (W, 1055)], fill=(235, 195, 90), width=7)
    d.line([(0, 1065), (W, 1065)], fill=(130, 105, 45), width=3)
    # Balústres e arabescos barrocos de ferro forjado
    for fx in range(25, W, 42):
        d.line([(fx, 1065), (fx, H)], fill=(48, 44, 58), width=5)
        d.line([(fx + 2, 1065), (fx + 2, H)], fill=(215, 180, 85), width=2) # Friso dourado nos balústres
        # Detalhe ornamental em anel
        d.ellipse([fx - 12, 1100, fx + 12, 1135], outline=(225, 185, 85), width=2)
        d.ellipse([fx - 8, 1170, fx + 8, 1200], outline=(225, 185, 85), width=2)

    # 8. Botão oval amarelo (identidade visual canônica consistente com a série)
    d.ellipse([45, 1240, 205, 1325], fill=(251, 194, 80))

    return bg

def desenhar_cenario_jato_luxo(frame_idx: int = 0) -> Image.Image:
    """Desenha a cabine ultra-luxuosa de um jato executivo com poltronas VIP completas, estofamento em capitonê e iluminação envolvente."""
    bg = Image.new("RGB", (W, H), (14, 16, 24))
    d = ImageDraw.Draw(bg)

    # 1. Teto e fuselagem curva aerodinâmica com degradê nobre de cabine privada
    for y in range(0, 1100, 8):
        t = y / 1100.0
        r = int(22 + 18 * t)
        g = int(20 + 16 * t)
        b = int(30 + 22 * t)
        d.rectangle([0, y, W, y + 8], fill=(r, g, b))

    # 2. Sanca de teto elíptica com iluminação indireta âmbar/dourada suave
    d.line([(0, 145), (W, 145)], fill=(255, 215, 120), width=5)
    d.line([(0, 152), (W, 152)], fill=(140, 110, 50), width=3)
    # Spots de leitura embutidos no teto em aço escovado
    for lx in range(100, W, 160):
        d.ellipse([lx - 18, 126, lx + 18, 142], fill=(255, 245, 205), outline=(215, 175, 80), width=2)
        d.ellipse([lx - 8, 131, lx + 8, 137], fill=(255, 255, 255))

    # 3. Janelas ovais aeronáuticas com corte realista, chanfro duplo cromado e horizonte
    for jx in [160, 540, 920]:
        # Guarnição externa em madeira nobre e cromo polido
        d.ellipse([jx - 110, 215, jx + 110, 625], fill=(225, 228, 238), outline=(185, 150, 75), width=9)
        d.ellipse([jx - 98, 230, jx + 98, 610], fill=(32, 38, 50), outline=(100, 115, 135), width=5)
        # Vidro cósmico noturno
        d.ellipse([jx - 88, 242, jx + 88, 598], fill=(6, 10, 24))

        # Estrelas no horizonte da janela
        for sx, sy in [(jx - 45, 280), (jx + 38, 305), (jx - 20, 335), (jx + 58, 360), (jx - 35, 410)]:
            d.ellipse([sx - 2, sy - 2, sx + 2, sy + 2], fill=(255, 255, 255))

        # Asa com perspectiva e farol de navegação piscante
        if jx == 160:
            d.polygon([(jx - 85, 490), (jx + 45, 470), (jx - 85, 535)], fill=(140, 150, 165), outline=(95, 105, 120), width=2)
            d.line([(jx - 85, 510), (jx + 45, 470)], fill=(200, 210, 225), width=2)
            cor_beacon = (255, 40, 40) if ((frame_idx // 15) % 2 == 0) else (150, 20, 20)
            d.ellipse([jx + 38, 467, jx + 50, 479], fill=cor_beacon) # Beacon vermelho
        elif jx == 920:
            d.polygon([(jx + 85, 490), (jx - 45, 470), (jx + 85, 535)], fill=(140, 150, 165), outline=(95, 105, 120), width=2)
            d.line([(jx + 85, 510), (jx - 45, 470)], fill=(200, 210, 225), width=2)
            cor_beacon = (40, 255, 80) if ((frame_idx // 15) % 2 == 0) else (20, 140, 40)
            d.ellipse([jx - 50, 467, jx - 38, 479], fill=cor_beacon) # Beacon verde

        # Nuvens noturnas densas sob luar
        d.ellipse([jx - 85, 470, jx + 40, 585], fill=(22, 30, 56))
        d.ellipse([jx - 35, 490, jx + 85, 595], fill=(30, 40, 72))
        d.ellipse([jx - 75, 525, jx + 75, 598], fill=(44, 58, 92))

        # Reflexo suave do vidro curvo
        d.line([(jx - 50, 260), (jx - 15, 580)], fill=(255, 255, 255, 40), width=4)

    # 4. POLTRONAS VIP DE PRIMEIRA CLASSE (Couro Bege/Caramelo de Alto Luxo com Costuras e Apoio de Cabeça)
    # --- Poltrona Esquerda ---
    # Encosto principal estruturado
    d.rounded_rectangle([-90, 420, 150, 1080], radius=45, fill=(48, 38, 32), outline=(195, 160, 85), width=5)
    # Almofada interna ergonômica em couro nobre caramelo
    d.rounded_rectangle([-70, 445, 130, 820], radius=32, fill=(82, 64, 52), outline=(145, 115, 80), width=3)
    # Apoio de cabeça VIP almofadado com costuras horizontais
    d.rounded_rectangle([-60, 460, 120, 600], radius=22, fill=(110, 88, 70), outline=(210, 175, 95), width=3)
    d.line([(-45, 505), (105, 505)], fill=(75, 58, 45), width=2)
    d.line([(-45, 550), (105, 550)], fill=(75, 58, 45), width=2)
    # Braço da poltrona com acabamento em nogueira e couro
    d.rounded_rectangle([-20, 780, 160, 1060], radius=25, fill=(40, 30, 26), outline=(215, 175, 85), width=4)
    d.line([(-10, 810), (150, 810)], fill=(215, 175, 85), width=3)

    # --- Poltrona Direita ---
    # Encosto principal estruturado
    d.rounded_rectangle([930, 420, 1170, 1080], radius=45, fill=(48, 38, 32), outline=(195, 160, 85), width=5)
    # Almofada interna ergonômica
    d.rounded_rectangle([950, 445, 1150, 820], radius=32, fill=(82, 64, 52), outline=(145, 115, 80), width=3)
    # Apoio de cabeça VIP almofadado
    d.rounded_rectangle([960, 460, 1140, 600], radius=22, fill=(110, 88, 70), outline=(210, 175, 95), width=3)
    d.line([(975, 505), (1125, 505)], fill=(75, 58, 45), width=2)
    d.line([(975, 550), (1125, 550)], fill=(75, 58, 45), width=2)
    # Braço da poltrona com nogueira e couro
    d.rounded_rectangle([920, 780, 1100, 1060], radius=25, fill=(40, 30, 26), outline=(215, 175, 85), width=4)
    d.line([(930, 810), (1090, 810)], fill=(215, 175, 85), width=3)

    # 5. Boiserie de nogueira escura e frisos dourados duplos ao fundo
    d.rectangle([0, 730, W, 785], fill=(36, 22, 18))
    d.line([(0, 730), (W, 730)], fill=(225, 185, 85), width=5)
    d.line([(0, 785), (W, 785)], fill=(225, 185, 85), width=4)

    # 6. Mesa executiva central de mogno polido com taças e garrafa de champanhe
    d.rectangle([0, 1055, W, H], fill=(22, 12, 10))
    d.line([(0, 1055), (W, 1055)], fill=(235, 195, 90), width=6)
    # Balde de gelo e champanheira dourada
    d.polygon([(920, 1055), (965, 1055), (960, 995), (925, 995)], fill=(195, 160, 75), outline=(245, 215, 110), width=2)
    d.ellipse([925, 988, 960, 1002], fill=(245, 215, 110))
    # Gargalo da garrafa de champanhe
    d.rectangle([938, 955, 948, 990], fill=(30, 50, 35), outline=(215, 180, 80), width=2)
    d.rectangle([938, 950, 948, 962], fill=(235, 195, 85)) # Lacre dourado
    # Duas taças de cristal refinadas
    for tx in [985, 1015]:
        d.line([(tx, 1018), (tx, 1054)], fill=(210, 230, 255), width=3)
        d.line([(tx - 12, 1054), (tx + 12, 1054)], fill=(210, 230, 255), width=3)
        d.polygon([(tx - 10, 992), (tx + 10, 992), (tx, 1018)], fill=(225, 240, 255, 180), outline=(255, 225, 120), width=2)

    # 7. Botão oval amarelo (identidade visual canônica consistente com a série)
    d.ellipse([45, 1240, 205, 1325], fill=(251, 194, 80))

    return bg

def aplicar_punch_in_zoom(
    img_pil: Image.Image,
    zoom_factor: float = 1.25,
    shake_x: int = 0,
    shake_y: int = 0,
    anamorphic_flare: bool = False
) -> Image.Image:
    """Aplica Punch-In Zoom focado no rosto com Camera Shake e Efeitos Visuais Cinematográficos (Flare Anamórfico e Vinheta de Tensão)."""
    zf = max(1.0, zoom_factor)
    if zf <= 1.01 and shake_x == 0 and shake_y == 0 and not anamorphic_flare:
        return img_pil

    w_crop = int(W / zf)
    h_crop = int(H / zf)
    x1 = (W - w_crop) // 2 + shake_x
    y1 = int((H - h_crop) * 0.38) + shake_y

    x1 = max(0, min(W - w_crop, x1))
    y1 = max(0, min(H - h_crop, y1))

    cropped = img_pil.crop((x1, y1, x1 + w_crop, y1 + h_crop))
    out_img = cropped.resize((W, H), Image.Resampling.LANCZOS)

    # Efeito Especial: Flare Anamórfico Dourado/Azul nos Clímax de Tensão
    if anamorphic_flare:
        flare_ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d_fl = ImageDraw.Draw(flare_ov)
        cy_flare = int(H * 0.42)
        # Linha horizontal de feixe óptico anamórfico
        d_fl.line([(0, cy_flare), (W, cy_flare)], fill=(255, 230, 140, 75), width=3)
        d_fl.line([(0, cy_flare + 1), (W, cy_flare + 1)], fill=(120, 200, 255, 45), width=2)
        # Ponto focal central de difração
        d_fl.ellipse([W // 2 - 120, cy_flare - 8, W // 2 + 120, cy_flare + 8], fill=(255, 255, 240, 95))
        d_fl.ellipse([W // 2 - 40, cy_flare - 16, W // 2 + 40, cy_flare + 16], fill=(255, 240, 180, 120))
        out_img = Image.alpha_composite(out_img.convert("RGBA"), flare_ov).convert("RGB")

    return out_img

def desenhar_personagem(
    char_id: str,
    abertura_boca: float = 0.0,
    emocao: str = "neutro",
    olhar_x: float = 0.0,
    pos_x: int = 540,
    pos_y: int = 1530,
    piscar: bool = False,
    respira_offset: float = 0.0,
    inclinacao_deg: float = 0.0
) -> Image.Image:
    """Desenha o personagem 2D fiel ao print com piscar, respiração e rotação/inclinação sutil da cabeça."""
    cfg = PALETA_CANONICA.get(char_id, PALETA_CANONICA["gabriel"])
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Offset sutil de respiração
    cx = pos_x
    cy = int(pos_y - 430 + respira_offset)

    # 1. Corpo e Ombros (Terno ou Vestido)
    if cfg["tipo"] == "masculino":
        ombro_y = cy + 285
        # Tronco
        d.polygon([
            (cx - 380, H),
            (cx - 275, ombro_y),
            (cx + 275, ombro_y),
            (cx + 380, H)
        ], fill=cfg["terno"])

        # Camisa branca central (V)
        d.polygon([
            (cx - 85, ombro_y),
            (cx + 85, ombro_y),
            (cx, ombro_y + 265)
        ], fill=cfg["camisa"])

        # Lapelas do paletó
        d.polygon([(cx - 275, ombro_y), (cx - 85, ombro_y), (cx - 32, ombro_y + 265), (cx - 220, H)], fill=cfg["terno_gola"])
        d.polygon([(cx + 275, ombro_y), (cx + 85, ombro_y), (cx + 32, ombro_y + 265), (cx + 220, H)], fill=cfg["terno_gola"])

        # Gravata vermelha
        d.polygon([
            (cx - 18, ombro_y + 28),
            (cx + 18, ombro_y + 28),
            (cx + 24, ombro_y + 275),
            (cx, ombro_y + 325),
            (cx - 24, ombro_y + 275)
        ], fill=cfg["gravata"])

    else:
        ombro_y = cy + 285
        d.ellipse([cx - 240, cy - 100, cx + 240, cy + 420], fill=cfg["cabelo"])
        d.polygon([
            (cx - 330, H),
            (cx - 235, ombro_y),
            (cx + 235, ombro_y),
            (cx + 330, H)
        ], fill=cfg["vestido"])
        d.polygon([
            (cx - 80, ombro_y),
            (cx + 80, ombro_y),
            (cx, ombro_y + 180)
        ], fill=cfg["pele"])

    # 2. Pescoço
    d.rectangle([cx - 60, cy + 155, cx + 60, cy + 295], fill=cfg["pele"])
    d.polygon([(cx - 60, cy + 265), (cx + 60, cy + 265), (cx, cy + 298)], fill=cfg["pele_sombra"])

    # 3. Cabeça (Oval simétrico clássico do print)
    d.ellipse([cx - 150, cy - 195, cx + 150, cy + 220], fill=cfg["pele"])

    # 4. Olhos (Esclera branca, íris azulada, pupila preta e reflexo OU piscar natural)
    olho_y = cy - 22
    for ex in [cx - 68, cx + 68]:
        if piscar:
            # Traço suave de olho fechado / piscando
            d.arc([ex - 22, olho_y - 10, ex + 22, olho_y + 14], 15, 165, fill=(30, 25, 25), width=4)
        else:
            d.ellipse([ex - 24, olho_y - 18, ex + 24, olho_y + 18], fill=(255, 255, 255), outline=(35, 30, 30), width=2)
            ix = ex + int(olhar_x * 6)
            d.ellipse([ix - 13, olho_y - 13, ix + 13, olho_y + 13], fill=cfg["olhos"])
            d.ellipse([ix - 6, olho_y - 6, ix + 6, olho_y + 6], fill=(15, 18, 22))
            d.ellipse([ix + 3, olho_y - 8, ix + 8, olho_y - 3], fill=(255, 255, 255))

    # 5. Sobrancelhas Pretas Expressivas (Totalmente dinâmicas para emoções virais)
    sb_y = cy - 65
    if emocao == "raiva" or emocao == "furia":
        # Sobrancelhas arqueadas agressivas apontando para baixo no centro (tensão máxima)
        d.line([(cx - 96, sb_y - 8), (cx - 36, sb_y + 12)], fill=(20, 20, 22), width=6)
        d.line([(cx + 36, sb_y + 12), (cx + 96, sb_y - 8)], fill=(20, 20, 22), width=6)
    elif emocao == "choque" or emocao == "surpresa":
        # Sobrancelhas bem erguidas e olhos arregalados de revelação
        d.line([(cx - 96, sb_y - 18), (cx - 40, sb_y - 16)], fill=(20, 20, 22), width=5)
        d.line([(cx + 40, sb_y - 16), (cx + 96, sb_y - 18)], fill=(20, 20, 22), width=5)
    elif emocao == "desafio" or cfg["tipo"] == "masculino":
        # Arqueada sarcástica clássica do print original
        d.line([(cx - 96, sb_y + 6), (cx - 40, sb_y)], fill=(20, 20, 22), width=6)
        d.line([(cx + 40, sb_y), (cx + 96, sb_y - 12)], fill=(20, 20, 22), width=6)
    else:
        d.line([(cx - 96, sb_y), (cx - 40, sb_y + 3)], fill=(20, 20, 22), width=5)
        d.line([(cx + 40, sb_y + 3), (cx + 96, sb_y)], fill=(20, 20, 22), width=5)

    # 6. Nariz em traço angular minimalista (como no print)
    d.line([(cx - 4, cy - 8), (cx - 10, cy + 62), (cx + 4, cy + 66)], fill=cfg["pele_sombra"], width=4)

    # 7. Boca Animada Suave (Lip-sync e sorriso)
    my = cy + 124
    h_boca = int(abertura_boca * 34)
    if h_boca > 5:
        d.chord([cx - 42, my - h_boca // 2, cx + 42, my + h_boca], 0, 180, fill=(125, 32, 38), outline=(175, 45, 50), width=3)
        d.rectangle([cx - 30, my - h_boca // 2 + 2, cx + 30, my + 3], fill=(250, 250, 252))
    else:
        # Sorriso sarcástico suave de canto
        d.arc([cx - 38, my - 10, cx + 38, my + 16], 15, 165, fill=(165, 45, 50), width=5)

    # 8. Cabelo Frontal
    if cfg["tipo"] == "masculino":
        # Tigela geométrica moderna exatamente como no print
        d.chord([cx - 150, cy - 215, cx + 150, cy - 25], 180, 360, fill=cfg["cabelo"])
        d.rounded_rectangle([cx - 135, cy - 145, cx + 135, cy - 65], radius=16, fill=cfg["cabelo"])
    else:
        d.chord([cx - 155, cy - 225, cx + 155, cy + 45], 180, 360, fill=cfg["cabelo"])
        d.polygon([(cx - 150, cy - 100), (cx, cy - 30), (cx + 150, cy - 100), (cx + 120, cy - 170), (cx - 120, cy - 170)], fill=cfg["cabelo"])

    # 9. Rotação sutil da cabeça / inclinação dramática
    if abs(inclinacao_deg) > 0.05:
        img = img.rotate(inclinacao_deg, resample=Image.Resampling.BILINEAR, center=(cx, cy + 180))

    return img

def desenhar_legenda(img_base: Image.Image, texto: str, palavra_chave: str = "") -> Image.Image:
    """Desenha a legenda centralizada com destaque amarelo e sombra preta."""
    d = ImageDraw.Draw(img_base)
    fonte = obter_fonte(56)
    linhas = texto.split("\n")
    y_atual = 1380

    for linha in linhas:
        bbox = d.textbbox((0, 0), linha, font=fonte)
        tw = bbox[2] - bbox[0]
        x_inicio = (W - tw) // 2

        if palavra_chave and palavra_chave in linha:
            partes = linha.split(palavra_chave)
            cx = x_inicio
            for idx_p, parte in enumerate(partes):
                if parte:
                    for ox, oy in [(-3, -3), (-3, 3), (3, -3), (3, 3), (0, 4), (0, -4), (4, 0), (-4, 0)]:
                        d.text((cx + ox, y_atual + oy), parte, font=fonte, fill=(0, 0, 0))
                    d.text((cx, y_atual), parte, font=fonte, fill=(255, 255, 255))
                    pb = d.textbbox((0, 0), parte, font=fonte)
                    cx += pb[2] - pb[0]

                if idx_p < len(partes) - 1:
                    for ox, oy in [(-3, -3), (-3, 3), (3, -3), (3, 3), (0, 4), (0, -4), (4, 0), (-4, 0)]:
                        d.text((cx + ox, y_atual + oy), palavra_chave, font=fonte, fill=(0, 0, 0))
                    d.text((cx, y_atual), palavra_chave, font=fonte, fill=(254, 218, 55))
                    hb = d.textbbox((0, 0), palavra_chave, font=fonte)
                    cx += hb[2] - hb[0]
        else:
            for ox, oy in [(-3, -3), (-3, 3), (3, -3), (3, 3), (0, 4), (0, -4), (4, 0), (-4, 0)]:
                d.text((x_inicio + ox, y_atual + oy), linha, font=fonte, fill=(0, 0, 0))
            d.text((x_inicio, y_atual), linha, font=fonte, fill=(255, 255, 255))

        y_atual += 70

    return img_base
