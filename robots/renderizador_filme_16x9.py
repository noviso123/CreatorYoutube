"""
Motor Cinematográfico 16:9 Full HD (1920x1080) — "A Vingança de Helena: O Filme Completo"
- Personagens de corpo inteiro: cabeça, orelhas, cabelo, olhos, boca lip-sync, tronco,
  braços, antebraços, mãos, pernas, pés/sapatos e casal de gêmeos no colo.
- Múltiplos ângulos de câmera:
  * 'terceira_pessoa': plano aberto mostrando prédios/empresa, mesa executiva, cadeiras e 2+ personagens.
  * 'dois_planos': dois personagens em diálogo frente a frente.
  * 'closeup': zoom suave com _ease_out_cubic no falante.
- Legendas dinâmicas estilo Karaokê na zona segura inferior (y=950).
"""

import math
import numpy as np
from PIL import Image, ImageDraw

from robots.renderizador_2d_canonico import PALETA_CANONICA, obter_fonte
from robots.motion_editorial import _ease_out_cubic

W16, H16 = 1920, 1080


def desenhar_personagem_completo(
    char_id: str,
    abertura_boca: float = 0.0,
    emocao: str = "neutro",
    escala: float = 1.0,
    piscar: bool = False,
    segurando_bebe: bool = False,
    olhar_dir: int = 1,
    andando: bool = False,
    gravida: bool = False,
    abracando: bool = False,
    frame_idx: int = 0,
) -> Image.Image:
    """
    Desenha personagem 2D de corpo inteiro (cabeça, orelhas, cabelo, tronco, braços, mãos, pernas e pés)
    com suporte a caminhada (andando), barriga de grávida (gravida), abraço (abracando) e roupas detalhadas.
    """
    cw, ch = 520, 920
    img = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(img, "RGBA")

    cfg = PALETA_CANONICA.get(char_id, PALETA_CANONICA["helena"])
    cx, cy = cw // 2, 190
    gy = int(abertura_boca * 5.0)
    passo = int(math.sin(frame_idx * 0.28) * 24) if andando else 0

    # 1. Pernas e Pés/Sapatos (com ciclo de caminhada quando andando=True)
    cor_calca = cfg.get("terno") or cfg.get("vestido_detalhe") or (30, 34, 46)
    cor_sapato = (18, 18, 22)
    d.rounded_rectangle([cx - 68 + passo, cy + 430, cx - 18 + passo, cy + 680], radius=16, fill=cor_calca)
    d.rounded_rectangle([cx + 18 - passo, cy + 430, cx + 68 - passo, cy + 680], radius=16, fill=cor_calca)
    d.rounded_rectangle([cx - 80 + passo, cy + 668, cx - 14 + passo, cy + 706], radius=14, fill=cor_sapato)
    d.rounded_rectangle([cx + 14 - passo, cy + 668, cx + 80 - passo, cy + 706], radius=14, fill=cor_sapato)

    # 2. Cabelo traseiro (feminino)
    if cfg["tipo"] == "feminino":
        d.ellipse([cx - 125, cy - 120, cx + 125, cy + 165], fill=cfg["cabelo"])

    # 3. Tronco / Terno / Vestido (com detalhes de lapela, botões, cinto e barriga de grávida)
    if cfg["tipo"] == "masculino":
        d.rounded_rectangle([cx - 125, cy + 155, cx + 125, cy + 465], radius=36, fill=cfg["terno"], outline=cfg["terno_gola"], width=3)
        d.polygon([(cx - 48, cy + 155), (cx + 48, cy + 155), (cx, cy + 315)], fill=cfg["camisa"])
        d.polygon([(cx - 14, cy + 165), (cx + 14, cy + 165), (cx + 18, cy + 305), (cx, cy + 325), (cx - 18, cy + 305)], fill=cfg["gravata"])
        # Botões e bolso do paletó
        for by_btn in [cy + 345, cy + 390, cy + 435]:
            d.ellipse([cx - 6, by_btn, cx + 6, by_btn + 12], fill=(200, 175, 95))
        d.rectangle([cx + 42, cy + 235, cx + 88, cy + 245], fill=(245, 245, 250))
    else:
        d.polygon([(cx - 115, cy + 155), (cx + 115, cy + 155), (cx + 145, cy + 485), (cx - 145, cy + 485)], fill=cfg["vestido"], outline=cfg["vestido_detalhe"], width=3)
        d.polygon([(cx - 40, cy + 155), (cx + 40, cy + 155), (cx, cy + 235)], fill=cfg["pele"])
        # Cinto elegante na cintura
        d.rectangle([cx - 126, cy + 315, cx + 126, cy + 332], fill=cfg["vestido_detalhe"])
        if gravida:
            # Barriga de grávida arredondada e visível
            d.ellipse([cx - 88, cy + 295, cx + 88, cy + 445], fill=cfg["vestido"], outline=cfg["vestido_detalhe"], width=3)

    # 4. Braços, Antebraços e Mãos
    cor_manga = cfg.get("terno") or cfg.get("vestido") or cfg["pele"]
    if abracando:
        # Braços estendidos para abraçar o outro personagem
        d.line([(cx - 115, cy + 180), (cx - 40, cy + 235), (cx + 120 * olhar_dir, cy + 225)], fill=cor_manga, width=28)
        d.ellipse([cx + 110 * olhar_dir - 16, cy + 210, cx + 110 * olhar_dir + 16, cy + 242], fill=cfg["pele"], outline=cfg["pele_sombra"], width=2)
    elif segurando_bebe:
        by = cy + 275
        d.line([(cx - 115, cy + 185), (cx - 135, by), (cx - 60, by + 30)], fill=cfg["pele"], width=28)
        d.line([(cx + 115, cy + 185), (cx + 135, by), (cx + 60, by + 30)], fill=cfg["pele"], width=28)
        # Casal de Gêmeos no colo
        for bx, cm, cb, fem in [(cx - 58, (125, 190, 240), (80, 145, 200), False), (cx + 58, (245, 165, 195), (205, 115, 150), True)]:
            d.rounded_rectangle([bx - 52, by - 25, bx + 52, by + 42], radius=26, fill=cm, outline=cb, width=3)
            d.ellipse([bx - 30, by - 48, bx + 30, by + 10], fill=(248, 214, 190), outline=(215, 175, 150), width=2)
            d.arc([bx - 18, by - 25, bx - 6, by - 14], 0, 180, fill=(45, 35, 35), width=2)
            d.arc([bx + 6, by - 25, bx + 18, by - 14], 0, 180, fill=(45, 35, 35), width=2)
            if fem:
                d.ellipse([bx - 8, by - 50, bx + 8, by - 40], fill=(245, 95, 145))
        d.ellipse([cx - 75, by + 12, cx - 40, by + 40], fill=cfg["pele"], outline=cfg["pele_sombra"], width=2)
        d.ellipse([cx + 40, by + 12, cx + 75, by + 40], fill=cfg["pele"], outline=cfg["pele_sombra"], width=2)
    elif emocao == "choque":
        d.line([(cx - 115, cy + 180), (cx - 135, cy + 265), (cx - 70, cy + 240 - gy)], fill=cor_manga, width=28)
        d.line([(cx + 115, cy + 180), (cx + 135, cy + 265), (cx + 70, cy + 240 - gy)], fill=cor_manga, width=28)
        d.ellipse([cx - 86, cy + 224 - gy, cx - 54, cy + 256 - gy], fill=cfg["pele"], outline=cfg["pele_sombra"], width=2)
        d.ellipse([cx + 54, cy + 224 - gy, cx + 86, cy + 256 - gy], fill=cfg["pele"], outline=cfg["pele_sombra"], width=2)
    elif emocao == "raiva":
        d.line([(cx - 115, cy + 180), (cx - 135, cy + 285), (cx - 90, cy + 320 - gy)], fill=cor_manga, width=28)
        d.line([(cx + 115, cy + 180), (cx + 145, cy + 250), (cx + 95, cy + 245 - gy)], fill=cor_manga, width=28)
        d.ellipse([cx - 105, cy + 305 - gy, cx - 75, cy + 335 - gy], fill=cfg["pele"], outline=cfg["pele_sombra"], width=2)
        d.rounded_rectangle([cx + 80, cy + 230 - gy, cx + 112, cy + 262 - gy], radius=8, fill=cfg["pele"], outline=cfg["pele_sombra"], width=2)
    else:
        d.line([(cx - 115, cy + 180), (cx - 135, cy + 290), (cx - 105, cy + 355 - gy)], fill=cor_manga, width=28)
        d.line([(cx + 115, cy + 180), (cx + 135, cy + 290), (cx + 105, cy + 355 - gy)], fill=cor_manga, width=28)
        d.ellipse([cx - 122, cy + 340 - gy, cx - 90, cy + 372 - gy], fill=cfg["pele"], outline=cfg["pele_sombra"], width=2)
        d.ellipse([cx + 90, cy + 340 - gy, cx + 122, cy + 372 - gy], fill=cfg["pele"], outline=cfg["pele_sombra"], width=2)

    # 5. Pescoço e Orelhas
    d.rectangle([cx - 32, cy + 95, cx + 32, cy + 170], fill=cfg["pele_sombra"])
    d.ellipse([cx - 112, cy - 18, cx - 84, cy + 34], fill=cfg["pele"], outline=cfg["pele_sombra"], width=2)
    d.ellipse([cx + 84, cy - 18, cx + 112, cy + 34], fill=cfg["pele"], outline=cfg["pele_sombra"], width=2)

    # 6. Cabeça
    d.ellipse([cx - 96, cy - 122, cx + 96, cy + 116], fill=cfg["pele"], outline=cfg["pele_sombra"], width=2)

    # 7. Olhos & Sobrancelhas
    eye_y = cy - 12
    for ex in [cx - 42, cx + 42]:
        if piscar:
            d.line([(ex - 20, eye_y), (ex + 20, eye_y)], fill=(25, 25, 28), width=4)
        else:
            d.ellipse([ex - 22, eye_y - 13, ex + 22, eye_y + 13], fill=(250, 252, 255), outline=(45, 45, 50), width=2)
            ox = 4 * olhar_dir
            d.ellipse([ex - 11 + ox, eye_y - 11, ex + 11 + ox, eye_y + 11], fill=cfg["olhos"])
            d.ellipse([ex - 5 + ox, eye_y - 5, ex + 5 + ox, eye_y + 5], fill=(15, 15, 18))
            d.ellipse([ex - 2 + ox, eye_y - 7, ex + 3 + ox, eye_y - 2], fill=(255, 255, 255))

    sb_y = eye_y - 26
    if emocao == "raiva":
        d.line([(cx - 64, sb_y - 6), (cx - 22, sb_y + 6)], fill=(20, 20, 22), width=4)
        d.line([(cx + 22, sb_y + 6), (cx + 64, sb_y - 6)], fill=(20, 20, 22), width=4)
    elif emocao == "choque":
        d.line([(cx - 64, sb_y - 12), (cx - 22, sb_y - 10)], fill=(20, 20, 22), width=4)
        d.line([(cx + 22, sb_y - 10), (cx + 64, sb_y - 12)], fill=(20, 20, 22), width=4)
    else:
        d.line([(cx - 64, sb_y), (cx - 22, sb_y + 2)], fill=(20, 20, 22), width=4)
        d.line([(cx + 22, sb_y + 2), (cx + 64, sb_y - 4)], fill=(20, 20, 22), width=4)

    # 8. Nariz & Boca Lip-Sync
    d.line([(cx - 2, cy - 4), (cx - 6, cy + 36), (cx + 3, cy + 39)], fill=cfg["pele_sombra"], width=3)
    my = cy + 72
    hb = int(abertura_boca * 22)
    if hb > 4:
        d.chord([cx - 26, my - hb // 2, cx + 26, my + hb], 0, 180, fill=(125, 32, 38), outline=(175, 45, 50), width=2)
        d.rectangle([cx - 18, my - hb // 2 + 1, cx + 18, my + 2], fill=(250, 250, 252))
    else:
        d.arc([cx - 24, my - 6, cx + 24, my + 10], 15, 165, fill=(165, 45, 50), width=4)

    # 9. Cabelo Frontal
    if cfg["tipo"] == "masculino":
        d.chord([cx - 100, cy - 138, cx + 100, cy - 18], 180, 360, fill=cfg["cabelo"])
        d.rounded_rectangle([cx - 90, cy - 95, cx + 90, cy - 42], radius=12, fill=cfg["cabelo"])
    else:
        d.chord([cx - 104, cy - 144, cx + 104, cy + 25], 180, 360, fill=cfg["cabelo"])
        d.polygon([(cx - 98, cy - 62), (cx, cy - 18), (cx + 98, cy - 62), (cx + 80, cy - 108), (cx - 80, cy - 108)], fill=cfg["cabelo"])

    if abs(escala - 1.0) > 0.01:
        nw, nh = max(1, int(cw * escala)), max(1, int(ch * escala))
        img = img.resize((nw, nh), Image.Resampling.BILINEAR)
    return img


def desenhar_ambiente_16x9(cenario: str, frame_idx: int = 0) -> Image.Image:
    """
    Desenha cenário horizontal 1920x1080 rico em detalhes (prédios, empresa, mesas, cadeiras,
    hospital, cofre, Paris, Tóquio Neon, Trem-Bala, Bunker Yakuza, Festa).
    """
    bg = Image.new("RGB", (W16, H16), (12, 16, 28))
    d = ImageDraw.Draw(bg, "RGBA")

    # 1. Fundo panorâmico com prédios/cidade
    if cenario == "toquio_neon":
        for y in range(0, 740, 10):
            t = y / 740.0
            d.rectangle([0, y, W16, y + 10], fill=(int(8 + 30 * t), int(10 + 18 * t), int(24 + 46 * t)))
        # Tokyo Tower ao fundo
        d.polygon([(380, 90), (320, 680), (440, 680)], outline=(255, 110, 45, 220), width=4)
        for px in range(0, W16, 175):
            bh = 240 + ((px * 13) % 320)
            d.rectangle([px, 740 - bh, px + 160, 740], fill=(14, 16, 30))
            d.rectangle([px + 10, 740 - bh + 20, px + 18, 740 - 40], fill=(0, 220, 255, 180) if (px // 175) % 2 == 0 else (255, 50, 120, 180))
    elif cenario == "paris":
        d.ellipse([1350, 90, 1550, 290], fill=(230, 240, 255, 220))
        d.polygon([(960, 110), (880, 720), (1040, 720)], outline=(255, 210, 110, 230), width=4)
        for px in range(0, W16, 200):
            if abs(px - 900) < 160:
                continue
            d.rectangle([px, 420 + (px % 150), px + 185, 740], fill=(16, 18, 30))
    elif cenario == "hospital":
        bg = Image.new("RGB", (W16, H16), (26, 36, 48))
        d = ImageDraw.Draw(bg, "RGBA")
        # Janela noturna + monitor cardíaco
        d.rectangle([120, 110, 720, 560], fill=(10, 16, 28), outline=(70, 90, 115), width=8)
        d.rectangle([1420, 150, 1760, 400], fill=(12, 24, 30), outline=(60, 180, 140), width=4)
        pts = [(1440 + i * 30, 275 + int(math.sin(i * 1.6 + frame_idx * 0.25) * 45)) for i in range(10)]
        d.line(pts, fill=(40, 255, 130), width=4)
        # Berço/maca hospitalar ao fundo
        d.rounded_rectangle([1280, 560, 1800, 730], radius=20, fill=(220, 230, 240), outline=(140, 160, 180), width=4)
    elif cenario == "carro_movimento":
        bg = Image.new("RGB", (W16, H16), (10, 14, 24))
        d = ImageDraw.Draw(bg, "RGBA")
        # Estrada noturna com postes de luz passando em velocidade
        for i in range(12):
            lx = (W16 - ((frame_idx * 45 + i * 180) % (W16 + 200)))
            d.ellipse([lx - 24, 160, lx + 24, 208], fill=(255, 220, 130, 190))
            d.line([(lx, 208), (lx, 740)], fill=(45, 50, 65), width=8)
        # Interior / capô do carro de luxo em movimento
        d.polygon([(0, 740), (W16, 740), (W16, H16), (0, H16)], fill=(18, 20, 28))
        d.rounded_rectangle([240, 620, W16 - 240, 760], radius=30, fill=(28, 32, 42), outline=(80, 95, 120), width=4)
    elif cenario == "batida_carro":
        bg = Image.new("RGB", (W16, H16), (18, 10, 14))
        d = ImageDraw.Draw(bg, "RGBA")
        # Luzes de emergência (vermelho e azul) pulsando + faíscas de impacto
        flash_col = (255, 40, 60, 120) if (frame_idx % 10 < 5) else (40, 140, 255, 120)
        d.rectangle([0, 0, W16, 740], fill=flash_col)
        for i in range(25):
            sx = (i * 137 + frame_idx * 19) % W16
            sy = 350 + ((i * 89 + frame_idx * 23) % 380)
            d.line([(sx, sy), (sx + 22, sy - 14)], fill=(255, 200, 70, 230), width=4)
        d.polygon([(0, 740), (W16, 740), (W16, H16), (0, H16)], fill=(22, 18, 22))
    elif cenario == "bunker_yakuza":
        bg = Image.new("RGB", (W16, H16), (12, 12, 16))
        d = ImageDraw.Draw(bg, "RGBA")
        d.ellipse([760, 120, 1160, 520], fill=(26, 28, 36), outline=(90, 98, 115), width=12)
        d.rectangle([120, 180, 520, 460], fill=(10, 28, 42), outline=(0, 210, 255), width=3)
        d.rectangle([1400, 180, 1800, 460], fill=(38, 12, 18), outline=(255, 50, 70), width=3)
    else:
        # Empresa / Cobertura / Diretoria com grandes arranha-céus iluminados
        d.ellipse([1420, 80, 1600, 260], fill=(220, 235, 255, 210))
        for px in range(0, W16, 160):
            bh = 260 + ((px * 19) % 340)
            d.rectangle([px, 740 - bh, px + 145, 740], fill=(15, 19, 32))
            for wy in range(740 - bh + 25, 710, 34):
                for wx in range(px + 20, px + 125, 28):
                    if (wx + wy) % 3 != 0:
                        d.rectangle([wx, wy, wx + 12, wy + 16], fill=(255, 220, 130, 170))

    # 2. Piso de mármore escuro + Mesa Executiva + Cadeiras (profundidade 3ª pessoa)
    d.rectangle([0, 740, W16, H16], fill=(22, 24, 34))
    d.line([(0, 740), (W16, 740)], fill=(215, 175, 75), width=5)

    if cenario in ("cobertura", "diretoria", "empresa", "bunker_yakuza"):
        # Cadeiras executivas de couro
        for cx_ch in [420, 1500]:
            d.rounded_rectangle([cx_ch - 75, 560, cx_ch + 75, 760], radius=24, fill=(38, 28, 26), outline=(85, 65, 55), width=3)
        # Mesa executiva central de mogno
        d.rounded_rectangle([580, 690, 1340, 810], radius=16, fill=(58, 30, 20), outline=(215, 175, 75), width=4)
        # Laptop / dossiê sobre a mesa
        d.polygon([(890, 690), (1030, 690), (1050, 645), (870, 645)], fill=(180, 195, 215), outline=(90, 100, 120), width=2)

    if cenario == "festa_elenco":
        cores_confete = [(255, 215, 65, 230), (255, 85, 135, 230), (85, 225, 255, 230), (140, 255, 140, 230)]
        for i in range(60):
            cx_c = (i * 97 + frame_idx * 9) % W16
            cy_c = (i * 61 + frame_idx * 14) % H16
            d.rectangle([cx_c, cy_c, cx_c + 14, cy_c + 20], fill=cores_confete[i % len(cores_confete)])

    return bg


def desenhar_legenda_karaoke_16x9(img_base: Image.Image, texto_fala: str, progresso: float) -> Image.Image:
    """Legenda Karaokê 16:9 posicionada na zona segura inferior (y=940), longe dos rostos."""
    palavras = str(texto_fala or "").strip().split()
    if not palavras:
        return img_base

    progresso = max(0.0, min(0.999, float(progresso)))
    idx_ativa = min(len(palavras) - 1, int(progresso * len(palavras)))

    tam_bloco = 6
    bloco_idx = idx_ativa // tam_bloco
    ini = bloco_idx * tam_bloco
    fim = min(len(palavras), ini + tam_bloco)
    bloco = palavras[ini:fim]
    ativa_no_bloco = idx_ativa - ini

    d = ImageDraw.Draw(img_base, "RGBA")
    fonte = obter_fonte(46)
    espaco = 16

    larguras = [d.textbbox((0, 0), p, font=fonte)[2] - d.textbbox((0, 0), p, font=fonte)[0] for p in bloco]
    total_w = sum(larguras) + espaco * (len(bloco) - 1)
    x_cur = (W16 - total_w) // 2
    y_pos = 950

    d.rounded_rectangle([x_cur - 30, y_pos - 14, x_cur + total_w + 30, y_pos + 62], radius=18, fill=(8, 10, 18, 185))
    for i, p in enumerate(bloco):
        cor = (254, 222, 45) if i == ativa_no_bloco else (255, 255, 255)
        for ox, oy in [(-2, -2), (-2, 2), (2, -2), (2, 2)]:
            d.text((x_cur + ox, y_pos + oy), p, font=fonte, fill=(0, 0, 0))
        d.text((x_cur, y_pos), p, font=fonte, fill=cor)
        x_cur += larguras[i] + espaco
    return img_base


def desenhar_cartao_ato(titulo_ato: str, subtitulo: str) -> Image.Image:
    """Cartão cinematográfico de abertura de Ato/Temporada em 1920x1080."""
    img = Image.new("RGB", (W16, H16), (10, 12, 20))
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle([120, 120, W16 - 120, H16 - 120], outline=(215, 175, 75, 200), width=4)
    f_tit = obter_fonte(74)
    f_sub = obter_fonte(40)
    bw = d.textbbox((0, 0), titulo_ato, font=f_tit)[2]
    sw = d.textbbox((0, 0), subtitulo, font=f_sub)[2]
    d.text(((W16 - bw) // 2, 420), titulo_ato, font=f_tit, fill=(255, 220, 110))
    d.text(((W16 - sw) // 2, 540), subtitulo, font=f_sub, fill=(235, 240, 250))
    return img
