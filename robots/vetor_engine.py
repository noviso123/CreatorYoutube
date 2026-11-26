"""
Motor Matemático e Vetorial 2D de Alta Definição (Cartoon Pro / Simpsons Style).
Oferece utilitários de geometria paramétrica, anti-aliasing via supersampling,
traçado de linhas cartoon com contorno escuro espesso e curvas Bézier.
"""

import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

def bezier_points(p0, p1, p2, p3=None, steps=30):
    """Calcula pontos interpolados de curva Bézier quadrática ou cúbica."""
    t = np.linspace(0, 1, steps)
    if p3 is None:
        x = (1 - t)**2 * p0[0] + 2 * (1 - t) * t * p1[0] + t**2 * p2[0]
        y = (1 - t)**2 * p0[1] + 2 * (1 - t) * t * p1[1] + t**2 * p2[1]
    else:
        x = (1 - t)**3 * p0[0] + 3 * (1 - t)**2 * t * p1[0] + 3 * (1 - t) * t**2 * p2[0] + t**3 * p3[0]
        y = (1 - t)**3 * p0[1] + 3 * (1 - t)**2 * t * p1[1] + 3 * (1 - t) * t**2 * p2[1] + t**3 * p3[1]
    return list(zip(x, y))

def draw_smooth_polygon(draw, points, fill, outline=(20, 20, 25, 255), outline_width=4):
    """Desenha polígono preenchido com contorno limpo estilo animação profissional."""
    pts = [(int(p[0]), int(p[1])) for p in points]
    if len(pts) >= 3:
        draw.polygon(pts, fill=fill)
        if outline and outline_width > 0:
            draw.line(pts + [pts[0]], fill=outline, width=outline_width, joint="curve")

def draw_pill(draw, box, fill, outline=(20, 20, 25, 255), outline_width=4):
    """Desenha cápsula/pílula arredondada perfeita para membros e dedos."""
    x0, y0, x1, y1 = box
    r = min(abs(x1 - x0), abs(y1 - y0)) // 2
    draw.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=outline_width)

def draw_cartoon_eye(draw, cx, cy, rx, ry, iris_color=(40, 110, 180, 255), pupil_dir=(0, 0), closed=False, angle=0):
    """
    Desenha olho cartoon expressivo (estilo Simpsons/Rick&Morty/FamilyGuy premium)
    com esclera branca, íris colorida, pupila dilatada, brilho de vida e pálpebra/cílios.
    """
    if closed:
        # Olho fechado (linha de contorno curvada)
        arc_box = [cx - rx, cy - ry, cx + rx, cy + ry]
        draw.arc(arc_box, 0, 180, fill=(20, 20, 25, 255), width=4)
        return

    # Esclera branca grande e redonda
    draw.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(255, 255, 255, 255), outline=(20, 20, 25, 255), width=4)
    
    # Posição da íris baseada no olhar
    px = cx + pupil_dir[0] * (rx * 0.4)
    py = cy + pupil_dir[1] * (ry * 0.4)
    ir = min(rx, ry) * 0.48
    
    # Íris
    draw.ellipse([px - ir, py - ir, px + ir, py + ir], fill=iris_color)
    # Pupila preta
    pr = ir * 0.55
    draw.ellipse([px - pr, py - pr, px + pr, py + pr], fill=(15, 15, 20, 255))
    # Brilho de reflexo specular branco
    br = pr * 0.45
    draw.ellipse([px - pr * 0.4 - br, py - pr * 0.4 - br, px - pr * 0.4 + br, py - pr * 0.4 + br], fill=(255, 255, 255, 255))
