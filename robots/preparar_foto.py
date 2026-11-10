#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Prepara a foto do avatar para animação (SEM IA):
1. Remove o fundo cinza liso (preenchimento a partir das bordas por similaridade de cor)
2. Coloca o "estúdio escuro" do canal (azul-noite + spotlight de cima) e contorno ciano suave
3. Ajuste leve de luz/contraste e suavização de pele (filtro bilateral, preserva bordas)

Uso: python robots/preparar_foto.py content/jhonatan-avatar.png content/jhonatan-avatar-preparado.png
"""
import sys

import cv2
import numpy as np
from PIL import Image


def mascara_fundo(img_bgr: np.ndarray) -> np.ndarray:
    """Recorte por GrabCut (algoritmo clássico de grafos do OpenCV, sem IA).
    Sementes: bordas de cima/laterais = fundo certo; rosto/peito central = pessoa certa."""
    h, w = img_bgr.shape[:2]
    m = np.full((h, w), cv2.GC_PR_BGD, np.uint8)
    cv2.rectangle(m, (int(w * 0.12), int(h * 0.02)), (int(w * 0.88), h - 1), cv2.GC_PR_FGD, -1)
    m[: int(h * 0.02), :] = cv2.GC_BGD
    m[: int(h * 0.55), : int(w * 0.04)] = cv2.GC_BGD      # laterais só na parte de cima (ombros vão até a borda)
    m[: int(h * 0.55), -int(w * 0.04):] = cv2.GC_BGD
    m[int(h * 0.72):, :] = cv2.GC_PR_FGD                   # parte de baixo: provavelmente roupa
    cv2.ellipse(m, (w // 2, int(h * 0.45)), (int(w * 0.16), int(h * 0.22)), 0, 0, 360, cv2.GC_FGD, -1)
    cv2.rectangle(m, (int(w * 0.12), int(h * 0.85)), (int(w * 0.88), h - 1), cv2.GC_FGD, -1)
    bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    cv2.grabCut(img_bgr, m, None, bgd, fgd, 6, cv2.GC_INIT_WITH_MASK)
    pessoa = np.isin(m, (cv2.GC_FGD, cv2.GC_PR_FGD)).astype(np.uint8)
    # mantém só o maior bloco (a pessoa) e fecha buracos pequenos
    n, rot, st, _ = cv2.connectedComponentsWithStats(pessoa)
    if n > 1:
        pessoa = (rot == 1 + np.argmax(st[1:, cv2.CC_STAT_AREA])).astype(np.uint8)
    pessoa = cv2.morphologyEx(pessoa, cv2.MORPH_CLOSE, np.ones((11, 11), np.uint8))
    return cv2.GaussianBlur(pessoa.astype(np.float32), (0, 0), 1.8)


def estudio(h: int, w: int) -> np.ndarray:
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    base = np.array([43, 19, 11], np.float32)             # BGR do #0B132B
    spot = np.exp(-(((xx - w / 2) / (w * 0.38)) ** 2) - (((yy - h * 0.15) / (h * 0.55)) ** 2))
    return np.clip(base + spot[..., None] * np.array([70, 48, 22], np.float32), 0, 255)


def main(entrada: str, saida: str):
    with Image.open(entrada) as im:
        img = cv2.cvtColor(np.array(im.convert("RGB")), cv2.COLOR_RGB2BGR)
    h, w = img.shape[:2]
    m = mascara_fundo(img)

    # pele mais suave (sem borrar olhos/óculos/contornos) + leve contraste
    suave = cv2.bilateralFilter(img, 7, 28, 7)
    pessoa = cv2.addWeighted(suave, 0.55, img, 0.45, 0)
    pessoa = cv2.convertScaleAbs(pessoa, alpha=1.06, beta=-6)

    # contorno ciano (rim light) na borda da silhueta
    borda = np.clip(cv2.GaussianBlur(m, (0, 0), 6) - m, 0, 1)[..., None]
    fundo = estudio(h, w) + borda * np.array([238, 211, 34], np.float32) * 1.4

    out = pessoa.astype(np.float32) * m[..., None] + fundo * (1 - m[..., None])
    Image.fromarray(cv2.cvtColor(np.clip(out, 0, 255).astype(np.uint8), cv2.COLOR_BGR2RGB)).save(saida)
    print(f"> [avatar] Foto preparada: {saida}")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Uso: python robots/preparar_foto.py <foto.png> <saida.png>")
        sys.exit(1)
    main(sys.argv[1], sys.argv[2])
