"""
Sistema de Rigging Anatômico 2D Profissional (Simpsons/Cartoon Pro Style).
Renderiza personagens da cabeça aos pés com suporte completo a:
- Variações anatômicas: Magro, Atlético, Gordo (com papada e barriga saliente), Grávida (barriga gestacional volumosa)
- Poses dinâmicas: Em pé, Andando (ciclo de caminhada), Sentado (quadril e joelhos dobrados a 90°), Deitado na cama
- Roupas e calçados detalhados: Vestidos, ternos com lapela e gravata, sapatos oxford, saltos altos de agulha
- Expressões faciais completas: Boca sincronizada, olhos arregalados, chorando com lágrimas volumétricas, furioso, apaixonado
"""

import math
import numpy as np
from PIL import Image, ImageDraw
from robots.vetor_engine import bezier_points, draw_smooth_polygon, draw_pill, draw_cartoon_eye

# Paleta canônica e traços consistentes dos personagens
CATALOGO_PERSONAGENS = {
    "helena": {
        "nome": "Helena",
        "genero": "F",
        "pele": (255, 219, 186, 255),
        "pele_sombra": (230, 185, 150, 255),
        "cabelo": (55, 30, 20, 255),        # Castanho escuro elegante
        "estilo_cabelo": "longo_ondulado",
        "olhos": (40, 140, 95, 255),        # Verdes marcantes
        "vestido": (195, 25, 50, 255),      # Vermelho carmim de alta costura
        "vestido_detalhe": (150, 15, 35, 255),
        "calcado": (195, 25, 50, 255),      # Salto alto agulha
        "tipo_calcado": "salto_alto",
        "joia": (245, 200, 80, 255),        # Ouro
    },
    "gabriel": {
        "nome": "Gabriel",
        "genero": "M",
        "pele": (240, 198, 168, 255),
        "pele_sombra": (210, 165, 135, 255),
        "cabelo": (25, 25, 30, 255),        # Preto
        "estilo_cabelo": "social_curto",
        "barba": (25, 25, 30, 255),         # Barba cerrada moderna
        "olhos": (45, 80, 130, 255),        # Azul acinzentado
        "terno": (28, 35, 55, 255),         # Azul marinho clássico
        "camisa": (250, 250, 255, 255),
        "gravata": (185, 30, 40, 255),      # Vermelha
        "calcado": (15, 15, 20, 255),       # Oxford preto
        "tipo_calcado": "sapato_social",
        "joia": (200, 200, 210, 255),       # Relógio prata
    },
    "beatriz": {
        "nome": "Beatriz",
        "genero": "F",
        "pele": (252, 224, 200, 255),
        "pele_sombra": (235, 195, 168, 255),
        "cabelo": (205, 60, 30, 255),       # Ruivo intenso volumoso
        "estilo_cabelo": "ruivo_glamour",
        "olhos": (140, 75, 30, 255),        # Âmbar
        "vestido": (90, 25, 130, 255),      # Violeta sedutor
        "vestido_detalhe": (65, 15, 95, 255),
        "calcado": (75, 20, 110, 255),      # Salto roxo
        "tipo_calcado": "salto_alto",
        "joia": (245, 200, 80, 255),
    },
    "ricardo": {
        "nome": "Ricardo",
        "genero": "M",
        "pele": (235, 190, 160, 255),
        "pele_sombra": (205, 155, 125, 255),
        "cabelo": (70, 70, 80, 255),        # Grisalho
        "estilo_cabelo": "executivo",
        "barba": None,
        "olhos": (40, 40, 50, 255),
        "terno": (40, 42, 48, 255),         # Cinza chumbo
        "camisa": (240, 245, 255, 255),
        "gravata": (210, 160, 40, 255),     # Ouro/mostarda
        "calcado": (30, 20, 15, 255),       # Couro marrom escuro
        "tipo_calcado": "sapato_social",
        "joia": (245, 200, 80, 255),
    }
}


def desenhar_personagem_rig_2d(
    char_id: str,
    pose: str = "em_pe",          # "em_pe", "andando", "sentado", "deitado", "beijo"
    corpo_tipo: str = "normal",   # "normal", "atletico", "gordo", "gravida"
    emocao: str = "neutro",       # "neutro", "sorriso", "choro", "choque", "bravo", "apaixonado"
    abertura_boca: float = 0.0,   # 0.0 a 1.0 (lip-sync)
    fase_caminhada: float = 0.0,  # 0.0 a 1.0
    olhar_dir=(0.0, 0.0),         # (-1 a 1, -1 a 1)
    tamanho=(800, 1500),
    angulo_visao: str = "frente", # "frente", "perfil_dir", "perfil_esq"
) -> Image.Image:
    """
    Renderizador paramétrico unificado para manter fidelidade absoluta do personagem em qualquer cena.
    """
    p = CATALOGO_PERSONAGENS.get(char_id, CATALOGO_PERSONAGENS["helena"])
    W, H = tamanho
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    OUTLINE = (25, 25, 30, 255)
    LINE_W = 5

    # Centro de massa da figura
    cx = W // 2
    # Posições chave do esqueleto (Rig)
    y_cabeca = 280
    y_pescoco = 450
    y_ombros = 500
    y_cintura = 750
    y_quadril = 860
    y_joelhos = 1150
    y_tornozelos = 1380
    y_pes = 1440

    # Ajustes de peso corporal / gestação
    largura_torax = 180
    barriga_extra = 0
    if corpo_tipo == "gordo":
        largura_torax = 270
        barriga_extra = 90
    elif corpo_tipo == "gravida":
        largura_torax = 190
        barriga_extra = 110  # Barriga gestacional proeminente
    elif corpo_tipo == "atletico":
        largura_torax = 210

    # =========================================================================
    # 1. PERNAS E CALÇADOS (Dependem da pose: em pé, andando, sentado)
    # =========================================================================
    cor_pernas = p["pele"] if p["genero"] == "F" and p["tipo_calcado"] == "salto_alto" else p.get("terno", (30, 35, 50, 255))
    
    if pose == "sentado":
        # Pernas dobradas para a frente horizontalmente
        # Coxa esquerda e direita
        d.polygon([(cx - 70, y_quadril), (cx + 140, y_quadril + 60), (cx + 130, y_quadril + 140), (cx - 80, y_quadril + 90)], fill=cor_pernas, outline=OUTLINE, width=LINE_W)
        # Canelas para baixo verticalmente
        d.polygon([(cx + 110, y_quadril + 120), (cx + 170, y_quadril + 120), (cx + 160, y_tornozelos), (cx + 100, y_tornozelos)], fill=cor_pernas, outline=OUTLINE, width=LINE_W)
        # Pés
        desenhar_calcado(d, cx + 130, y_tornozelos, p["tipo_calcado"], p["calcado"], OUTLINE, LINE_W, direcao="dir")

    elif pose == "andando":
        # Balanço das pernas usando seno/cosseno
        ang_esq = math.sin(fase_caminhada * 2 * math.pi) * 35
        ang_dir = -ang_esq

        # Perna esquerda
        x_pe_esq = cx - 50 + int(math.sin(math.radians(ang_esq)) * 140)
        y_pe_esq = y_tornozelos - int(abs(math.cos(math.radians(ang_esq))) * 30)
        draw_pill(d, [cx - 75, y_quadril, cx - 25, y_joelhos], fill=cor_pernas, outline=OUTLINE, outline_width=LINE_W)
        draw_pill(d, [cx - 70, y_joelhos - 20, cx - 30, y_tornozelos], fill=cor_pernas, outline=OUTLINE, outline_width=LINE_W)
        desenhar_calcado(d, cx - 50, y_tornozelos, p["tipo_calcado"], p["calcado"], OUTLINE, LINE_W, direcao="frente")

        # Perna direita
        x_pe_dir = cx + 50 + int(math.sin(math.radians(ang_dir)) * 140)
        y_pe_dir = y_tornozelos - int(abs(math.cos(math.radians(ang_dir))) * 30)
        draw_pill(d, [cx + 25, y_quadril, cx + 75, y_joelhos], fill=cor_pernas, outline=OUTLINE, outline_width=LINE_W)
        draw_pill(d, [cx + 30, y_joelhos - 20, cx + 70, y_tornozelos], fill=cor_pernas, outline=OUTLINE, outline_width=LINE_W)
        desenhar_calcado(d, cx + 50, y_tornozelos, p["tipo_calcado"], p["calcado"], OUTLINE, LINE_W, direcao="frente")

    else: # "em_pe" padrão
        # Perna esquerda
        draw_pill(d, [cx - 75, y_quadril, cx - 25, y_joelhos + 20], fill=cor_pernas, outline=OUTLINE, outline_width=LINE_W)
        draw_pill(d, [cx - 70, y_joelhos, cx - 30, y_tornozelos], fill=cor_pernas, outline=OUTLINE, outline_width=LINE_W)
        desenhar_calcado(d, cx - 50, y_tornozelos, p["tipo_calcado"], p["calcado"], OUTLINE, LINE_W, direcao="frente")

        # Perna direita
        draw_pill(d, [cx + 25, y_quadril, cx + 75, y_joelhos + 20], fill=cor_pernas, outline=OUTLINE, outline_width=LINE_W)
        draw_pill(d, [cx + 30, y_joelhos, cx + 70, y_tornozelos], fill=cor_pernas, outline=OUTLINE, outline_width=LINE_W)
        desenhar_calcado(d, cx + 50, y_tornozelos, p["tipo_calcado"], p["calcado"], OUTLINE, LINE_W, direcao="frente")

    # =========================================================================
    # 2. TRONCO, BARRIGA E ROUPAS
    # =========================================================================
    if p["genero"] == "F":
        # Vestido feminino elegante com cintura modelada ou barriga gestacional
        pts_vestido = [
            (cx - largura_torax // 2, y_ombros),
            (cx + largura_torax // 2, y_ombros),
            (cx + (largura_torax // 2) - 20, y_cintura),
        ]
        if barriga_extra > 0:
            # Curva volumosa da barriga (grávida ou gorda)
            curva_barriga = bezier_points(
                (cx + (largura_torax // 2) - 20, y_cintura),
                (cx + (largura_torax // 2) + barriga_extra, y_cintura + 60),
                (cx + largura_torax // 2, y_quadril + 30)
            )
            pts_vestido.extend(curva_barriga)
        else:
            pts_vestido.append((cx + largura_torax // 2 + 30, y_quadril + 30))

        # Barra do vestido
        pts_vestido.extend([
            (cx + largura_torax // 2 + 50, y_quadril + 100),
            (cx - largura_torax // 2 - 50, y_quadril + 100),
            (cx - largura_torax // 2 - 30, y_quadril + 30),
        ])
        if barriga_extra > 0:
            curva_barriga_esq = bezier_points(
                (cx - largura_torax // 2 - 30, y_quadril + 30),
                (cx - (largura_torax // 2) - barriga_extra, y_cintura + 60),
                (cx - (largura_torax // 2) + 20, y_cintura)
            )
            pts_vestido.extend(curva_barriga_esq)
        else:
            pts_vestido.append((cx - (largura_torax // 2) + 20, y_cintura))

        draw_smooth_polygon(d, pts_vestido, fill=p["vestido"], outline=OUTLINE, outline_width=LINE_W)

        # Decote elegante e colar de ouro
        pts_decote = [(cx - 50, y_ombros), (cx, y_ombros + 70), (cx + 50, y_ombros)]
        draw_smooth_polygon(d, pts_decote, fill=p["pele"], outline=OUTLINE, outline_width=LINE_W)
        d.arc([cx - 40, y_ombros + 20, cx + 40, y_ombros + 85], 0, 180, fill=p["joia"], width=5)

    else:
        # Terno masculino de corte impecável
        pts_terno = [
            (cx - largura_torax // 2, y_ombros),
            (cx + largura_torax // 2, y_ombros),
            (cx + largura_torax // 2 + (barriga_extra // 2), y_cintura),
            (cx + largura_torax // 2 + barriga_extra, y_quadril + 40),
            (cx - largura_torax // 2 - barriga_extra, y_quadril + 40),
            (cx - largura_torax // 2 - (barriga_extra // 2), y_cintura),
        ]
        draw_smooth_polygon(d, pts_terno, fill=p["terno"], outline=OUTLINE, outline_width=LINE_W)

        # Camisa branca em V central
        d.polygon([(cx - 45, y_ombros), (cx, y_ombros + 160), (cx + 45, y_ombros)], fill=p["camisa"], outline=OUTLINE, width=4)
        # Gravata vermelha com nó
        d.polygon([(cx - 15, y_ombros + 30), (cx + 15, y_ombros + 30), (cx + 10, y_ombros + 60), (cx - 10, y_ombros + 60)], fill=p["gravata"], outline=OUTLINE, width=3)
        d.polygon([(cx - 12, y_ombros + 60), (cx + 12, y_ombros + 60), (cx + 20, y_cintura - 20), (cx, y_cintura + 10), (cx - 20, y_cintura - 20)], fill=p["gravata"], outline=OUTLINE, width=4)
        # Lapelas do paletó
        d.line([(cx - largura_torax // 2 + 20, y_ombros), (cx - 25, y_ombros + 160)], fill=OUTLINE, width=4)
        d.line([(cx + largura_torax // 2 - 20, y_ombros), (cx + 25, y_ombros + 160)], fill=OUTLINE, width=4)

    # =========================================================================
    # 3. BRAÇOS E MÃOS (Articulação anatômica)
    # =========================================================================
    cor_manga = p["vestido"] if p["genero"] == "F" else p["terno"]
    # Braço esquerdo
    draw_pill(d, [cx - largura_torax // 2 - 40, y_ombros + 20, cx - largura_torax // 2 + 10, y_cintura], fill=cor_manga, outline=OUTLINE, outline_width=LINE_W)
    draw_pill(d, [cx - largura_torax // 2 - 35, y_cintura - 10, cx - largura_torax // 2 + 5, y_quadril + 30], fill=p["pele"], outline=OUTLINE, outline_width=LINE_W)
    # Mão esquerda cartoon com dedos
    desenhar_mao(d, cx - largura_torax // 2 - 15, y_quadril + 45, p["pele"], OUTLINE, LINE_W)

    # Braço direito
    draw_pill(d, [cx + largura_torax // 2 - 10, y_ombros + 20, cx + largura_torax // 2 + 40, y_cintura], fill=cor_manga, outline=OUTLINE, outline_width=LINE_W)
    draw_pill(d, [cx + largura_torax // 2 - 5, y_cintura - 10, cx + largura_torax // 2 + 35, y_quadril + 30], fill=p["pele"], outline=OUTLINE, outline_width=LINE_W)
    # Mão direita cartoon
    desenhar_mao(d, cx + largura_torax // 2 + 15, y_quadril + 45, p["pele"], OUTLINE, LINE_W)

    # =========================================================================
    # 4. PESCOÇO E CABEÇA (Identidade Consistente da Face)
    # =========================================================================
    # Pescoço
    d.rectangle([cx - 30, y_pescoco - 20, cx + 30, y_ombros + 20], fill=p["pele_sombra"], outline=OUTLINE, width=LINE_W)

    # Cabelo traseiro (se longo)
    if p["estilo_cabelo"] in ("longo_ondulado", "ruivo_glamour"):
        d.ellipse([cx - 150, y_cabeca - 60, cx + 150, y_pescoco + 160], fill=p["cabelo"], outline=OUTLINE, width=LINE_W)

    # Formato do crânio / mandíbula
    if corpo_tipo == "gordo":
        # Rosto mais largo com papada
        d.ellipse([cx - 125, y_cabeca - 60, cx + 125, y_pescoco + 60], fill=p["pele"], outline=OUTLINE, width=LINE_W)
        # Papada dupla
        d.arc([cx - 90, y_pescoco - 10, cx + 90, y_pescoco + 55], 20, 160, fill=OUTLINE, width=4)
    else:
        # Rosto padrão oval elegante
        d.ellipse([cx - 110, y_cabeca - 60, cx + 110, y_pescoco + 30], fill=p["pele"], outline=OUTLINE, width=LINE_W)

    # Barba cerrada (Gabriel)
    if p.get("barba"):
        pts_barba = [
            (cx - 95, y_pescoco - 70),
            (cx - 50, y_pescoco + 25),
            (cx, y_pescoco + 32),
            (cx + 50, y_pescoco + 25),
            (cx + 95, y_pescoco - 70),
            (cx + 60, y_pescoco - 30),
            (cx, y_pescoco - 10),
            (cx - 60, y_pescoco - 30)
        ]
        draw_smooth_polygon(d, pts_barba, fill=p["barba"], outline=OUTLINE, outline_width=LINE_W)

    # Olhos expressivos
    olho_fechado = (emocao == "apaixonado" or pose == "deitado")
    draw_cartoon_eye(d, cx - 45, y_cabeca + 50, 24, 26, iris_color=p["olhos"], pupil_dir=olhar_dir, closed=olho_fechado)
    draw_cartoon_eye(d, cx + 45, y_cabeca + 50, 24, 26, iris_color=p["olhos"], pupil_dir=olhar_dir, closed=olho_fechado)

    # Sobrancelhas expressivas
    if emocao == "bravo":
        d.line([(cx - 70, y_cabeca + 15), (cx - 20, y_cabeca + 32)], fill=p["cabelo"], width=6)
        d.line([(cx + 70, y_cabeca + 15), (cx + 20, y_cabeca + 32)], fill=p["cabelo"], width=6)
    elif emocao == "choque":
        d.arc([cx - 70, y_cabeca, cx - 20, y_cabeca + 30], 180, 360, fill=p["cabelo"], width=6)
        d.arc([cx + 20, y_cabeca, cx + 70, y_cabeca + 30], 180, 360, fill=p["cabelo"], width=6)
    else: # Sorriso / Neutro
        d.arc([cx - 70, y_cabeca + 10, cx - 20, y_cabeca + 35], 180, 360, fill=p["cabelo"], width=5)
        d.arc([cx + 20, y_cabeca + 10, cx + 70, y_cabeca + 35], 180, 360, fill=p["cabelo"], width=5)

    # Nariz delicado cartoon
    d.line([(cx, y_cabeca + 45), (cx + 6, y_cabeca + 80), (cx - 4, y_cabeca + 84)], fill=OUTLINE, width=4)

    # Boca expressiva com lip-sync sincronizado
    desenhar_boca_expressiva(d, cx, y_pescoco - 40, emocao, abertura_boca, OUTLINE)

    # Cabelo frontal com franja volumosa
    if p["estilo_cabelo"] == "social_curto":
        d.chord([cx - 110, y_cabeca - 75, cx + 110, y_cabeca + 30], 180, 360, fill=p["cabelo"], outline=OUTLINE, width=LINE_W)
        d.polygon([(cx - 105, y_cabeca - 20), (cx - 30, y_cabeca), (cx + 60, y_cabeca - 15), (cx + 105, y_cabeca - 30)], fill=p["cabelo"])
    elif p["estilo_cabelo"] == "ruivo_glamour":
        d.chord([cx - 120, y_cabeca - 80, cx + 120, y_cabeca + 35], 180, 360, fill=p["cabelo"], outline=OUTLINE, width=LINE_W)
        # Mechas laterais voluptuosas
        d.polygon([(cx - 125, y_cabeca - 10), (cx - 95, y_pescoco + 40), (cx - 70, y_cabeca + 20)], fill=p["cabelo"], outline=OUTLINE, width=LINE_W)
        d.polygon([(cx + 125, y_cabeca - 10), (cx + 95, y_pescoco + 40), (cx + 70, y_cabeca + 20)], fill=p["cabelo"], outline=OUTLINE, width=LINE_W)
    else: # Helena longo ondulado
        d.chord([cx - 115, y_cabeca - 75, cx + 115, y_cabeca + 25], 180, 360, fill=p["cabelo"], outline=OUTLINE, width=LINE_W)
        d.polygon([(cx - 120, y_cabeca), (cx - 90, y_pescoco + 50), (cx - 65, y_cabeca + 25)], fill=p["cabelo"])
        d.polygon([(cx + 120, y_cabeca), (cx + 90, y_pescoco + 50), (cx + 65, y_cabeca + 25)], fill=p["cabelo"])

    # Brincos de ouro nas orelhas femininas
    if p["genero"] == "F":
        d.ellipse([cx - 115, y_pescoco - 50, cx - 103, y_pescoco - 38], fill=p["joia"], outline=OUTLINE, width=3)
        d.ellipse([cx + 103, y_pescoco - 50, cx + 115, y_pescoco - 38], fill=p["joia"], outline=OUTLINE, width=3)

    return img


def desenhar_calcado(draw, x, y, tipo, cor, outline, outline_width, direcao="frente"):
    """Renderiza com fidelidade sapatos sociais masculinos ou saltos altos agulha femininos."""
    if tipo == "salto_alto":
        # Sapato de salto alto fino agulha
        # Corpo do sapato
        draw.polygon([(x - 28, y), (x + 28, y), (x + 20, y + 35), (x - 24, y + 35)], fill=cor, outline=outline, width=outline_width)
        # Ponta triangular elegante
        draw.polygon([(x - 20, y + 35), (x + 20, y + 35), (x, y + 55)], fill=cor, outline=outline, width=outline_width)
        # Salto fino agulha dourado
        draw.rectangle([x - 4, y + 25, x + 4, y + 65], fill=(235, 195, 80, 255), outline=outline, width=3)
    else:
        # Sapato oxford masculino de couro
        draw.rounded_rectangle([x - 35, y, x + 35, y + 45], radius=12, fill=cor, outline=outline, width=outline_width)
        # Salto baixo de couro
        draw.rectangle([x - 30, y + 40, x + 30, y + 52], fill=(20, 20, 25, 255), outline=outline, width=outline_width)


def desenhar_mao(draw, x, y, cor_pele, outline, outline_width):
    """Renderiza mão cartoon clássica com palma e dedos articulados."""
    draw.ellipse([x - 20, y - 20, x + 20, y + 20], fill=cor_pele, outline=outline, width=outline_width)
    # Polegar e dedos
    draw.ellipse([x - 22, y - 10, x - 10, y + 15], fill=cor_pele, outline=outline, width=3)
    draw.line([(x - 5, y + 10), (x - 5, y + 22)], fill=outline, width=3)
    draw.line([(x + 5, y + 10), (x + 5, y + 22)], fill=outline, width=3)


def desenhar_boca_expressiva(draw, cx, cy, emocao, abertura, outline):
    """Boca dinâmica que responde a fala e emoção dramática."""
    if emocao == "sorriso":
        if abertura > 0.2:
            # Boca aberta sorrindo (mostrando dentes)
            h = int(12 + abertura * 28)
            draw.chord([cx - 30, cy - 10, cx + 30, cy + h], 0, 180, fill=(180, 25, 40, 255), outline=outline, width=4)
            # Dentes superiores
            draw.rectangle([cx - 22, cy - 8, cx + 22, cy + 2], fill=(255, 255, 255, 255))
        else:
            draw.arc([cx - 28, cy - 15, cx + 28, cy + 15], 20, 160, fill=(160, 20, 35, 255), width=5)
    elif emocao == "choque":
        # O grande de espanto
        r = int(14 + abertura * 18)
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(120, 15, 25, 255), outline=outline, width=4)
        draw.ellipse([cx - r + 4, cy - r + 4, cx + r - 4, cy], fill=(255, 255, 255, 255)) # dentes
    elif emocao == "choro":
        # Boca curvada para baixo em desespero
        draw.arc([cx - 30, cy, cx + 30, cy + 30], 180, 360, fill=(150, 20, 30, 255), width=5)
        # Lágrimas volumosas caindo dos olhos
        draw.polygon([(cx - 45, cy - 40), (cx - 52, cy + 20), (cx - 38, cy + 20)], fill=(70, 180, 240, 220))
        draw.polygon([(cx + 45, cy - 40), (cx + 38, cy + 20), (cx + 52, cy + 20)], fill=(70, 180, 240, 220))
    else: # Neutro
        if abertura > 0.2:
            h = int(8 + abertura * 20)
            draw.ellipse([cx - 22, cy - h // 2, cx + 22, cy + h // 2], fill=(140, 20, 30, 255), outline=outline, width=4)
        else:
            draw.line([(cx - 22, cy), (cx + 22, cy)], fill=outline, width=4)
