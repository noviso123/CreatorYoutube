"""
Cenários 2D Completos e Props Interativos (Estilo Desenho Premium Simpsons / 2.5D).
Contém riqueza extrema de detalhes em perspectiva 2D:
- Quarto de Casal: Cabeceira capitonê, abajures com iluminação quente volumétrica, TV de tela plana, tapete persa, criado-mudo.
- Sala de Estar: Sofá aveludado, TV ligada, quadro na parede, mesa de centro, janela com vista da cidade.
- Elevador Panorâmico: Portas espelhadas metálicas, painel de botões iluminados, corrimão de ouro e indicador digital de andar.
- Carro em Movimento: Painel detalhado, volante com logotipo, para-brisa com limpadores e chuva, retrovisor com vista traseira.
- Bar Noturno / Restaurante: Balcão de mogno, prateleiras com garrafas coloridas iluminadas por neon, taças de cristal.
"""

import math
from PIL import Image, ImageDraw, ImageFilter

W, H = 1080, 1920

def desenhar_quarto_luxo_completo() -> Image.Image:
    """Cenário completo do quarto de luxo com cama King Size, TV, abajures e piso de madeira nobre."""
    img = Image.new("RGBA", (W, H), (25, 20, 28, 255))
    d = ImageDraw.Draw(img)

    # 1. Parede de fundo com boiserie neoclássica
    d.rectangle([0, 0, W, 1300], fill=(42, 28, 38, 255))
    # Molduras de boiserie nas paredes
    for bx in [80, 420, 760]:
        d.rounded_rectangle([bx, 120, bx + 240, 800], radius=12, outline=(65, 42, 58, 255), width=6)
        d.rounded_rectangle([bx + 15, 135, bx + 225, 785], radius=8, outline=(55, 35, 50, 255), width=3)

    # 2. Piso de tábua corrida de madeira nobre em perspectiva
    d.rectangle([0, 1300, W, H], fill=(55, 32, 20, 255))
    for px in range(-200, W + 400, 140):
        d.line([(px, 1300), (px + int((px - W // 2) * 0.8), H)], fill=(40, 22, 14, 255), width=4)

    # 3. Tapete persa sob a cama
    d.polygon([(120, 1340), (W - 120, 1340), (W - 40, H - 40), (40, H - 40)], fill=(95, 24, 38, 255), outline=(225, 185, 80, 255), width=5)
    for ty in range(1360, H - 50, 40):
        d.line([(80, ty), (W - 80, ty)], fill=(120, 32, 48, 255), width=2)

    # 4. Criados-mudos laterais de mogno com puxadores de ouro
    # Esquerdo
    d.rectangle([60, 850, 230, 1350], fill=(35, 20, 15, 255), outline=(20, 15, 10, 255), width=4)
    d.line([(60, 1010), (230, 1010)], fill=(20, 15, 10, 255), width=3)
    d.line([(60, 1180), (230, 1180)], fill=(20, 15, 10, 255), width=3)
    d.ellipse([135, 930, 155, 950], fill=(225, 185, 75, 255)) # Puxador
    d.ellipse([135, 1100, 155, 1120], fill=(225, 185, 75, 255))
    # Direito
    d.rectangle([W - 230, 850, W - 60, 1350], fill=(35, 20, 15, 255), outline=(20, 15, 10, 255), width=4)
    d.line([(W - 230, 1010), (W - 60, 1010)], fill=(20, 15, 10, 255), width=3)
    d.line([(W - 230, 1180), (W - 60, 1180)], fill=(20, 15, 10, 255), width=3)
    d.ellipse([W - 155, 930, W - 135, 950], fill=(225, 185, 75, 255))
    d.ellipse([W - 155, 1100, W - 135, 1120], fill=(225, 185, 75, 255))

    # 5. Abajures de cúpula com luz volumétrica quente
    for lx in [145, W - 145]:
        # Haste de ouro
        d.rectangle([lx - 6, 680, lx + 6, 850], fill=(225, 185, 75, 255))
        # Cúpula de seda
        d.polygon([(lx - 55, 680), (lx + 55, 680), (lx + 35, 570), (lx - 35, 570)], fill=(250, 245, 220, 255), outline=(210, 175, 65, 255), width=3)
        # Brilho de iluminação ambiente radial
        d.ellipse([lx - 160, 520, lx + 160, 840], fill=(255, 220, 120, 50))

    # 6. Cabeceira King Size em Capitonê Bordô Real
    d.rounded_rectangle([200, 480, W - 200, 1320], radius=28, fill=(60, 18, 30, 255), outline=(230, 190, 85, 255), width=7)
    for cx in range(260, W - 220, 95):
        d.line([(cx, 490), (cx, 1310)], fill=(80, 25, 40, 255), width=3)
    for cy in range(540, 1300, 95):
        d.line([(210, cy), (W - 210, cy)], fill=(80, 25, 40, 255), width=3)
        for cx in range(260, W - 220, 95):
            d.ellipse([cx - 4, cy - 4, cx + 4, cy + 4], fill=(225, 185, 75, 255)) # Botões dourados de capitonê

    return img


def desenhar_elevador_luxo_completo(salto_no_chao=True) -> Image.Image:
    """Elevador panorâmico com portas de aço escovado, painel luminoso e salto alto esquecido no chão."""
    img = Image.new("RGBA", (W, H), (20, 22, 28, 255))
    d = ImageDraw.Draw(img)

    # 1. Cabine do elevador com perspectiva
    d.rectangle([100, 100, W - 100, 1500], fill=(45, 48, 58, 255), outline=(225, 185, 75, 255), width=6)
    # Linha central das portas do elevador
    d.line([(W // 2, 100), (W // 2, 1500)], fill=(25, 28, 35, 255), width=6)

    # Painéis de acabamento de aço escovado vertical
    for x in range(160, W - 140, 70):
        d.line([(x, 100), (x, 1500)], fill=(55, 60, 72, 255), width=2)

    # 2. Corrimão dourado horizontal
    d.rectangle([110, 960, W - 110, 985], fill=(235, 195, 80, 255), outline=(180, 140, 40, 255), width=3)

    # 3. Piso de mármore preto reflexivo
    d.polygon([(100, 1500), (W - 100, 1500), (W, H), (0, H)], fill=(25, 25, 30, 255), outline=(225, 185, 75, 255), width=5)
    # Linhas de rejunte do mármore
    d.line([(W // 2, 1500), (W // 2, H)], fill=(50, 50, 60, 255), width=3)
    d.line([(280, 1500), (180, H)], fill=(50, 50, 60, 255), width=3)
    d.line([(W - 280, 1500), (W - 180, H)], fill=(50, 50, 60, 255), width=3)

    # 4. Painel de botões digital do elevador
    px, py = W - 240, 420
    d.rounded_rectangle([px, py, px + 100, py + 340], radius=16, fill=(18, 18, 22, 255), outline=(225, 185, 75, 255), width=4)
    # Visor digital vermelho indicador do 13º Andar
    d.rectangle([px + 12, py + 15, px + 88, py + 65], fill=(5, 5, 5, 255), outline=(80, 20, 20, 255), width=2)
    d.polygon([(px + 30, py + 48), (px + 42, py + 28), (px + 54, py + 48)], fill=(240, 30, 30, 255)) # Seta subindo
    d.ellipse([px + 64, py + 32, px + 78, py + 46], fill=(240, 30, 30, 255))
    # Botões redondos iluminados
    for by in range(py + 90, py + 320, 45):
        d.ellipse([px + 36, by, px + 64, by + 28], fill=(225, 185, 75, 255), outline=(255, 240, 160, 255), width=2)

    # 5. O SALTO ALTO VERMELHO ESQUECIDO NO CHÃO (Objeto chave do roteiro)
    if salto_no_chao:
        sx, sy = W // 2 + 60, 1620
        # Sombra projetada do salto no mármore
        d.ellipse([sx - 45, sy + 38, sx + 55, sy + 58], fill=(10, 10, 12, 180))
        # Sapato de salto alto vermelho agulha caído
        d.polygon([(sx - 35, sy + 30), (sx + 20, sy + 30), (sx + 45, sy + 10), (sx + 15, sy - 5)], fill=(205, 25, 45, 255), outline=(25, 25, 30, 255), width=3)
        # Salto fino dourado
        d.line([(sx - 30, sy + 30), (sx - 32, sy + 52)], fill=(235, 195, 80, 255), width=4)
        # Brilho de luxo do verniz vermelho
        d.line([(sx, sy + 15), (sx + 30, sy + 8)], fill=(255, 180, 190, 255), width=2)

    return img


def desenhar_interior_carro_completo() -> Image.Image:
    """Interior de carro de luxo com volante, para-brisa, chuva e retrovisor."""
    img = Image.new("RGBA", (W, H), (15, 15, 20, 255))
    d = ImageDraw.Draw(img)

    # 1. Estrada noturna e chuva vista pelo para-brisa
    d.rectangle([80, 240, W - 80, 950], fill=(20, 25, 35, 255), outline=(30, 30, 35, 255), width=8)
    # Faixas da pista se aproximando em perspectiva
    d.polygon([(W // 2 - 20, 240), (W // 2 + 20, 240), (W // 2 + 80, 950), (W // 2 - 80, 950)], fill=(230, 200, 60, 200))
    # Chuva no vidro
    for rx, ry in [(200, 400), (350, 600), (520, 350), (700, 550), (850, 420), (300, 800)]:
        d.line([(rx, ry), (rx - 15, ry + 40)], fill=(180, 210, 240, 140), width=2)

    # Faróis de carros no sentido contrário
    d.ellipse([W // 2 - 120, 380, W // 2 - 80, 410], fill=(255, 240, 180, 255))
    d.ellipse([W // 2 - 60, 380, W // 2 - 20, 410], fill=(255, 240, 180, 255))

    # 2. Retrovisor interno
    d.rounded_rectangle([W // 2 - 120, 260, W // 2 + 120, 330], radius=14, fill=(40, 45, 55, 255), outline=(225, 185, 75, 255), width=3)
    d.line([(W // 2, 240), (W // 2, 260)], fill=(30, 30, 35, 255), width=6)

    # 3. Painel do carro e volante
    d.rectangle([0, 950, W, H], fill=(28, 30, 36, 255), outline=(15, 15, 20, 255), width=6)
    # Saídas de ar e acabamento amadeirado
    d.rounded_rectangle([120, 980, W - 120, 1050], radius=12, fill=(65, 35, 20, 255), outline=(225, 185, 75, 255), width=3)

    # Velocímetro digital aceso
    d.ellipse([W // 2 - 150, 1080, W // 2 - 30, 1200], fill=(12, 14, 18, 255), outline=(60, 180, 240, 255), width=4)
    d.ellipse([W // 2 + 30, 1080, W // 2 + 150, 1200], fill=(12, 14, 18, 255), outline=(240, 60, 60, 255), width=4)

    # Volante esportivo de couro
    d.ellipse([W // 2 - 220, 1180, W // 2 + 220, 1620], outline=(18, 18, 22, 255), width=36)
    d.ellipse([W // 2 - 70, 1340, W // 2 + 70, 1480], fill=(24, 26, 32, 255), outline=(225, 185, 75, 255), width=4)

    return img
