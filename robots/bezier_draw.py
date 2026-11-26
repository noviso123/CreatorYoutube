"""
Script de curvas anatômicas Bezier suaves para Pillow/NumPy.
Permite desenhar perfis humanos realistas em 2D: narizes curvados, lábios anatômicos,
queixo, cílios e dobras de roupas.
"""
import numpy as np
from PIL import Image, ImageDraw

def bezier_curve(p0, p1, p2, p3=None, num_points=25):
    """Gera pontos de curva Bézier quadrática ou cúbica."""
    t = np.linspace(0, 1, num_points)
    if p3 is None:
        # Quadrática: B(t) = (1-t)^2 P0 + 2(1-t)t P1 + t^2 P2
        x = (1 - t)**2 * p0[0] + 2 * (1 - t) * t * p1[0] + t**2 * p2[0]
        y = (1 - t)**2 * p0[1] + 2 * (1 - t) * t * p1[1] + t**2 * p2[1]
    else:
        # Cúbica: B(t) = (1-t)^3 P0 + 3(1-t)^2 t P1 + 3(1-t)t^2 P2 + t^3 P3
        x = (1 - t)**3 * p0[0] + 3 * (1 - t)**2 * t * p1[0] + 3 * (1 - t) * t**2 * p2[0] + t**3 * p3[0]
        y = (1 - t)**3 * p0[1] + 3 * (1 - t)**2 * t * p1[1] + 3 * (1 - t) * t**2 * p2[1] + t**3 * p3[1]
    return list(zip(x, y))

def draw_bezier_polygon(draw, control_pts_loop, fill, outline=None, width=1):
    """
    Desenha um polígono preenchido onde cada aresta pode ser uma curva Bézier suave.
    control_pts_loop: lista de segmentos de curvas ou pontos.
    """
    all_points = []
    for seg in control_pts_loop:
        if len(seg) == 3:
            pts = bezier_curve(seg[0], seg[1], seg[2])
            all_points.extend(pts[:-1])
        elif len(seg) == 4:
            pts = bezier_curve(seg[0], seg[1], seg[2], seg[3])
            all_points.extend(pts[:-1])
        else:
            all_points.append(seg[0])
    draw.polygon(all_points, fill=fill, outline=outline, width=width)
