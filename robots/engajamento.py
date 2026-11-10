#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ENGAJAMENTO E DINÂMICA dos Shorts (100% original, sem IA, sem música/efeito de terceiros)

  - QUIZ na tela: "QUANTAS VITÓRIAS?" A) 4  B) 6  C) 9  -> contagem 3-2-1 -> resposta certa acende
    (aparece ANTES de a narração falar o número: o espectador tenta adivinhar e fica até a resposta)
  - FIGURINHAS: "FICA ATÉ O FINAL" no gancho, botão "INSCREVA-SE" que é clicado, enquete nos comentários
  - EFEITOS SONOROS sintetizados aqui (whoosh nos cortes, pop nos cartões, tique na contagem, ding na resposta)
  - TRANSIÇÃO "chicote" (whip pan com desfoque de movimento), PUNCH-IN na palavra-chave, DESTAQUE NO ROSTO
  - FINAL EM LOOP: o último instante funde no primeiro quadro (Shorts que dão a volta são reassistidos)
"""
from __future__ import annotations

import hashlib
import re
import wave
from pathlib import Path

import numpy as np

SR = 44100
AMARELO, VERDE, VERMELHO, BRANCO, PRETO = (255, 221, 0), (46, 204, 113), (230, 57, 70), (255, 255, 255), (0, 0, 0)


# ==============================================================================
# 1. QUIZ (sempre com a resposta REAL do artigo; as outras opções são claramente alternativas)
# ==============================================================================
FEMININOS = ("vitórias", "vitorias", "corridas", "medalhas", "vezes", "horas", "cópias", "copias", "espécies",
             "temporadas", "partidas", "visualizações", "lojas", "línguas", "pole", "poles")


def montar_quiz(numero: dict, semente: str) -> dict | None:
    """De um cartão de número ('6', 'VITÓRIAS') cria o quiz com 3 opções."""
    bruto = numero["valor"].replace(".", "").replace(" ", "")
    if "," in bruto or not bruto.isdigit():
        return None
    v = int(bruto)
    if v < 3 or v > 100_000:
        return None
    cands = []
    for fator in (0.5, 0.67, 1.5, 2.0, 1.3, 0.8):
        x = int(round(v * fator))
        if v >= 20:
            x = int(round(x, -1)) if x >= 50 else x
        if x != v and x > 0 and x not in cands:
            cands.append(x)
    if len(cands) < 2:                                            # número pequeno demais: sem alternativas suficientes
        return None
    n = len(cands)
    h = int(hashlib.md5(semente.encode()).hexdigest(), 16)
    erradas = [cands[h % 2 % n], cands[(2 + (h // 2) % 2) % n]]  # uma menor e uma maior (índice nunca passa do fim)
    opcoes = sorted({v, *erradas})
    if len(opcoes) < 3:
        return None
    fmt = lambda x: f"{x:,}".replace(",", ".")
    rot = numero["rotulo"]
    primeira = rot.split()[0].lower()
    pergunta = ("QUANTAS " if primeira in FEMININOS or (primeira.endswith("as") and primeira not in ("dias",)) else
                "QUANTOS ") + rot + "?"
    # contexto: o trecho do próprio fato com o número escondido ("campeão da Fórmula 3 com ? pontos")
    contexto = ""
    pal = re.sub(r"^[^:]{0,25}:\s*", "", numero.get("frase", "")).split()
    idx = next((i for i, w in enumerate(pal) if numero["valor"] in w), None)
    if idx is not None:
        trecho = pal[max(0, idx - 6): idx + 3]
        trecho = ["?" if numero["valor"] in w else w for w in trecho]
        contexto = " ".join(trecho).strip(" ,.;")
        if idx - 6 > 0:
            contexto = "…" + contexto
    return {"tipo": "quiz", "pergunta": pergunta, "opcoes": [fmt(x) for x in opcoes], "certa": opcoes.index(v),
            "valor": numero["valor"], "contexto": contexto}


def desenhar_quiz(c: dict, fe, p: float, W: int, H: int, fundo=None):
    """Quadro BGR: pergunta, 3 opções, contagem 3-2-1 (p 0.20–0.75) e resposta (p >= 0.78)."""
    import cv2
    from PIL import Image, ImageDraw, ImageFilter
    if fundo is not None:
        base = Image.fromarray(cv2.cvtColor(fundo, cv2.COLOR_BGR2RGB)).resize((W, H)).filter(ImageFilter.GaussianBlur(30))
        base = Image.eval(base, lambda v: int(v * 0.30))
    else:
        base = Image.new("RGB", (W, H), (12, 14, 30))
    d = ImageDraw.Draw(base)
    f = lambda s: fe.get_font(s, bold=True)
    topo = int(H * 0.13)
    d.rounded_rectangle((60, topo, W - 60, int(H * 0.50)), radius=36, fill=(16, 20, 42), outline=AMARELO, width=5)
    d.text(((W - f(34).getbbox("QUIZ RÁPIDO • PAUSE E RESPONDA")[2]) // 2, topo + 28), "QUIZ RÁPIDO • PAUSE E RESPONDA",
           font=f(34), fill=AMARELO)
    fp = f(68)
    perg = c["pergunta"]
    while fp.getbbox(perg)[2] > W - 180 and fp.size > 40:
        fp = f(fp.size - 4)
    d.text(((W - fp.getbbox(perg)[2]) // 2, topo + 90), perg, font=fp, fill=BRANCO, stroke_width=3, stroke_fill=PRETO)
    y = topo + 200
    if c.get("contexto"):
        fc = f(34)
        ctx = c["contexto"]
        while fc.getbbox(ctx)[2] > W - 200 and len(ctx) > 10:
            ctx = "…" + ctx[2:]
        d.text(((W - fc.getbbox(ctx)[2]) // 2, topo + 178), ctx, font=fc, fill=(190, 200, 225))
        y += 40
    revela = p >= 0.78
    letras = "ABC"
    for i, op in enumerate(c["opcoes"]):
        vis = min(1.0, max(0.0, (p - 0.04 - i * 0.05) / 0.08))
        if vis <= 0:
            continue
        x0 = int(110 + (1 - vis) * 80)
        certa = i == c["certa"]
        if revela:
            cor_f, cor_b = ((30, 120, 70), VERDE) if certa else ((40, 30, 40), (90, 80, 90))
        else:
            cor_f, cor_b = (28, 34, 64), (120, 140, 200)
        d.rounded_rectangle((x0, y, W - 110, y + 92), radius=46, fill=cor_f, outline=cor_b, width=4)
        d.ellipse((x0 + 14, y + 12, x0 + 82, y + 80), fill=cor_b)
        d.text((x0 + 48 - f(44).getbbox(letras[i])[2] // 2, y + 18), letras[i], font=f(44), fill=PRETO)
        cor_t = BRANCO if (not revela or certa) else (140, 130, 140)
        d.text((x0 + 110, y + 14), op, font=f(56), fill=cor_t)
        if revela and certa:                                   # "check" desenhado (sem emoji)
            cx, cy = W - 170, y + 46
            d.line((cx - 22, cy, cx - 6, cy + 18, cx + 26, cy - 20), fill=BRANCO, width=9, joint="curve")
        y += 112
    if 0.20 <= p < 0.78:                                       # contagem regressiva com anel
        k = (p - 0.20) / 0.58
        n = 3 - int(k * 3)
        cx, cy, r = W - 170, y + 60, 56                         # dentro do painel, acima da legenda
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(16, 20, 42), outline=(60, 70, 110), width=8)
        d.arc((cx - r, cy - r, cx + r, cy + r), -90, -90 + int(360 * (1 - (k * 3) % 1)), fill=AMARELO, width=8)
        d.text((cx - f(64).getbbox(str(n))[2] // 2, cy - 42), str(max(1, n)), font=f(64), fill=AMARELO)
    elif revela:
        txt = "ACERTOU? COMENTA AÍ!"
        d.text(((W - f(40).getbbox(txt)[2]) // 2, y + 30), txt, font=f(40), fill=VERDE)
    return cv2.cvtColor(np.asarray(base), cv2.COLOR_RGB2BGR)


def tempos_quiz(ini: float, fim: float) -> list[tuple[float, str]]:
    dur = fim - ini
    ev = [(ini, "pop")]
    for i in range(3):
        ev.append((ini + dur * (0.20 + i * 0.58 / 3), "tique"))
    ev.append((ini + dur * 0.78, "ding"))
    return ev


# ==============================================================================
# 2. FIGURINHAS (RGBA, desenhadas uma vez e animadas com escala/rotação)
# ==============================================================================
def figurinha(fe, texto: str, fundo=AMARELO, cor=PRETO, tam: int = 40, angulo: float = -4.0):
    from PIL import Image, ImageDraw
    f = fe.get_font(tam, bold=True)
    w, h = f.getbbox(texto)[2] + 60, int(tam * 1.9)
    img = Image.new("RGBA", (w + 20, h + 20), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((14, 14, w + 14, h + 14), radius=h // 2, fill=(0, 0, 0, 120))      # sombra
    d.rounded_rectangle((6, 6, w + 6, h + 6), radius=h // 2, fill=fundo + (255,), outline=PRETO + (255,), width=4)
    d.text((36, 6 + (h - tam) // 2 - 4), texto, font=f, fill=cor)
    return img.rotate(angulo, expand=True, resample=Image.Resampling.BICUBIC)


def escala_pop(img, t_local: float):
    """Entra com 'pulo' (0 -> 112% -> 100%) em 0,35 s."""
    from PIL import Image
    if t_local <= 0:
        return None
    k = min(1.0, t_local / 0.35)
    s = 1.12 * np.sin(k * np.pi / 2) if k < 0.7 else 1.12 - 0.12 * (k - 0.7) / 0.3
    s = max(0.05, float(s))
    return img.resize((max(1, int(img.width * s)), max(1, int(img.height * s))), Image.Resampling.BILINEAR)


def botao_inscreva(fe, clicado: bool):
    """Botão genérico (sem logotipo de terceiros) que vira 'INSCRITO' quando o cursor clica."""
    from PIL import Image, ImageDraw
    f = fe.get_font(46, bold=True)
    txt = "INSCRITO" if clicado else "INSCREVA-SE"
    w, h = f.getbbox("INSCREVA-SE")[2] + 150, 104
    img = Image.new("RGBA", (w + 80, h + 90), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    fundo = (90, 96, 110, 255) if clicado else (220, 38, 38, 255)
    d.rounded_rectangle((6, 6, w, h), radius=h // 2, fill=fundo, outline=(255, 255, 255, 255), width=4)
    # sininho simples desenhado
    d.ellipse((34, 30, 76, 74), outline=(255, 255, 255, 255), width=6)
    d.rectangle((50, 22, 60, 30), fill=(255, 255, 255, 255))
    d.text((96, (h - 46) // 2 - 4), txt, font=f, fill=(255, 255, 255, 255))
    return img


def cursor_mao(escala: float = 1.0):
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (90, 110), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    seta = [(10, 6), (10, 86), (32, 66), (46, 100), (60, 94), (46, 60), (76, 60)]
    d.polygon(seta, fill=(255, 255, 255, 255), outline=(0, 0, 0, 255))
    d.line(seta + [seta[0]], fill=(0, 0, 0, 255), width=4)
    return img.resize((int(90 * escala), int(110 * escala)))


# ==============================================================================
# 3. EFEITOS SONOROS ORIGINAIS (sintetizados -> sem Content ID)
# ==============================================================================
def _env(n, ataque=0.01, queda=0.2):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(ataque, 1e-4)) * np.exp(-t / max(queda, 1e-4))


def som(nome: str) -> np.ndarray:
    rng = np.random.default_rng(abs(hash(nome)) % (2 ** 32))
    if nome == "whoosh":
        n = int(SR * 0.38)
        ruido = rng.standard_normal(n)
        # filtro passa-banda que sobe (sensação de movimento)
        espec = np.fft.rfft(ruido)
        fr = np.fft.rfftfreq(n, 1 / SR)
        espec *= np.exp(-((fr - 1800) / 1400) ** 2)
        x = np.fft.irfft(espec, n)
        env = np.sin(np.linspace(0, np.pi, n)) ** 1.5
        x = x * env
    elif nome == "pop":
        n = int(SR * 0.09)
        t = np.arange(n) / SR
        x = np.sin(2 * np.pi * (500 + 9000 * t) * t) * _env(n, 0.002, 0.025)
    elif nome == "ding":
        n = int(SR * 0.9)
        t = np.arange(n) / SR
        x = (np.sin(2 * np.pi * 1318.5 * t) + 0.6 * np.sin(2 * np.pi * 1975.5 * t) + 0.25 * np.sin(2 * np.pi * 2637 * t))
        x *= _env(n, 0.003, 0.28)
    elif nome == "tique":
        n = int(SR * 0.05)
        t = np.arange(n) / SR
        x = np.sin(2 * np.pi * 1700 * t) * _env(n, 0.001, 0.012)
    elif nome == "clique":
        n = int(SR * 0.04)
        x = rng.standard_normal(n) * _env(n, 0.0005, 0.006)
    else:
        return np.zeros(1)
    return (x / (np.abs(x).max() + 1e-9)).astype(np.float32)


VOLUME = {"whoosh": 0.16, "pop": 0.30, "ding": 0.32, "tique": 0.22, "clique": 0.35}


def faixa_efeitos(eventos: list[tuple[float, str]], duracao: float, saida: Path) -> Path | None:
    if not eventos:
        return None
    total = np.zeros(int(SR * (duracao + 1.0)), np.float32)
    cache = {}
    for t, nome in eventos:
        if nome not in cache:
            cache[nome] = som(nome) * VOLUME.get(nome, 0.2)
        x = cache[nome]
        i = int(max(0.0, t) * SR)
        j = min(len(total), i + len(x))
        if j > i:
            total[i:j] += x[: j - i]
    total = np.clip(total, -0.95, 0.95)
    with wave.open(str(saida), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((total * 32767).astype(np.int16).tobytes())
    return saida


# ==============================================================================
# 4. TRANSIÇÕES E MOVIMENTO
# ==============================================================================
def whip(anterior, atual, a: float, direcao: int = 1):
    """Transição elegante e natural: deslizamento suave com leve desfoque cinemático (sem tremor)."""
    import cv2
    if direcao < 0:
        return whip(anterior[:, ::-1], atual[:, ::-1], a, 1)[:, ::-1].copy()
    H, W = atual.shape[:2]
    e = a * a * (3.0 - 2.0 * a)
    dx = int(W * e)
    tela = np.empty_like(atual)
    if dx < W:
        tela[:, : W - dx] = anterior[:, dx:]
    if dx > 0:
        tela[:, W - dx:] = atual[:, :dx]
    k = int(14 * np.sin(np.pi * a))
    if k % 2 == 0:
        k += 1
    k = max(1, min(k, W - 1 if (W - 1) % 2 != 0 else max(1, W - 2)))
    if k > 2:
        tela = cv2.GaussianBlur(tela, (k, 1), 0)
    # Suave fusão com crossfade para efeito cinemático contínuo e orgânico
    dissolve = cv2.addWeighted(atual, float(a), anterior, float(1.0 - a), 0)
    return cv2.addWeighted(tela, 0.65, dissolve, 0.35, 0)


def punch(quadro, intensidade: float):
    """Zoom sutil e cinemático (punch-in natural de até ~1.2%) sem tremer ou desestabilizar a imagem."""
    import cv2
    if intensidade <= 0.001:
        return quadro
    H, W = quadro.shape[:2]
    # Curva senoidal suave: sobe e desce de forma orgânica sem tranco
    fator = 1.0 + 0.012 * float(np.sin(np.pi * np.clip(intensidade, 0.0, 1.0)))
    M = cv2.getRotationMatrix2D((W / 2.0, H * 0.42), 0, fator)
    return cv2.warpAffine(quadro, M, (W, H), borderMode=cv2.BORDER_REFLECT)


def destaque_rosto(tela, centro: tuple[int, int], raio: int, p: float, rotulo: str, fe):
    """Círculo que 'desenha' em volta do rosto + etiqueta com o nome (efeito de documentário)."""
    from PIL import ImageDraw
    d = ImageDraw.Draw(tela)
    k = min(1.0, max(0.0, (p - 0.08) / 0.35))
    if k <= 0:
        return
    cx, cy = centro
    r = int(raio * (1.25 - 0.1 * k))
    d.arc((cx - r, cy - r, cx + r, cy + r), -200, -200 + int(360 * k), fill=AMARELO, width=10)
    if k >= 1 and rotulo:
        f = fe.get_font(40, bold=True)
        tx, ty = cx + int(r * 0.7), cy + r + 10
        w = f.getbbox(rotulo)[2]
        tx = min(max(30, tx - w // 2), tela.width - w - 60)
        d.line((cx + int(r * 0.6), cy + int(r * 0.8), tx + 20, ty + 4), fill=AMARELO, width=6)
        d.rounded_rectangle((tx, ty, tx + w + 40, ty + 64), radius=14, fill=AMARELO)
        d.text((tx + 20, ty + 8), rotulo, font=f, fill=PRETO)


def rosto(img_bgr) -> tuple[float, float, float] | None:
    """(cx, cy, raio) relativos do maior rosto, se o OpenCV tiver o detector."""
    import os
    import cv2
    try:
        xml = os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml")
        if not os.path.exists(xml):
            return None
        h, w = img_bgr.shape[:2]
        esc = 640 / max(w, h)
        peq = cv2.cvtColor(cv2.resize(img_bgr, (int(w * esc), int(h * esc))), cv2.COLOR_BGR2GRAY)
        rs = cv2.CascadeClassifier(xml).detectMultiScale(peq, 1.1, 6, minSize=(36, 36))
        if not len(rs):
            return None
        x, y, rw, rh = max(rs, key=lambda r: r[2] * r[3])
        return (x + rw / 2) / esc / w, (y + rh / 2) / esc / h, max(rw, rh) / esc / w * 0.62
    except Exception:
        return None
