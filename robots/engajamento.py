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
import os as _os_mod
try:
    from idioma_textos import T as _IT, rotulo as _rotulo
except ImportError:
    from robots.idioma_textos import T as _IT, rotulo as _rotulo


def _os_env(nome: str) -> str:
    return _os_mod.environ.get(nome) or "pt-BR"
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
    import os as _os
    if not str(_os.environ.get("VIDEO_MAKER_LANG") or "pt-BR").lower().startswith("pt"):
        return None  # perguntas/rótulos do quiz nascem em português: em outro idioma o quiz é omitido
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
    """Quadro BGR do Quiz no padrão Bento Studio (Navy + Ciano 3px + Ouro): pergunta, 3 opções, contagem 3-2-1 e resposta."""
    import cv2
    from PIL import Image, ImageDraw, ImageFilter
    CIANO = (56, 189, 248)
    OURO = (255, 196, 0)
    if fundo is not None:
        base = Image.fromarray(cv2.cvtColor(fundo, cv2.COLOR_BGR2RGB)).resize((W, H)).filter(ImageFilter.GaussianBlur(30))
        base = Image.eval(base, lambda v: int(v * 0.25))
    else:
        base = Image.new("RGB", (W, H), (10, 16, 30))
    d = ImageDraw.Draw(base)
    f = lambda s: fe.get_font(s, bold=True)
    vert = H > W
    mx = 54 if vert else 44
    topo = int(H * (0.12 if vert else 0.06))
    painel_fim = int(H * (0.46 if vert else 0.94))
    d.rounded_rectangle((mx + 6, topo + 10, W - mx + 6, painel_fim + 10), radius=28, fill=(4, 8, 18))
    d.rounded_rectangle((mx, topo, W - mx, painel_fim), radius=28, fill=(14, 23, 44), outline=CIANO, width=3)
    d.rounded_rectangle((mx + 3, topo + 3, W - mx - 3, topo + 54), radius=24, fill=(18, 30, 58))
    d.line([(mx + 4, topo + 54), (W - mx - 4, topo + 54)], fill=CIANO, width=2)
    d.ellipse((mx + 24, topo + 21, mx + 36, topo + 33), fill=OURO)
    _qt = _IT("quiz_titulo", _os_env("VIDEO_MAKER_LANG"))
    d.text((mx + 48, topo + 15), _qt, font=f(20), fill=CIANO)
    fp = f(48 if vert else 42)
    perg = c["pergunta"]
    while fp.getbbox(perg)[2] > W - 2 * mx - 70 and fp.size > 26:
        fp = f(fp.size - 3)
    d.text(((W - fp.getbbox(perg)[2]) // 2, topo + 70), perg, font=fp, fill=BRANCO, stroke_width=2, stroke_fill=PRETO)
    y = topo + 148
    if c.get("contexto"):
        fc = f(26)
        ctx = c["contexto"]
        while fc.getbbox(ctx)[2] > W - 2 * mx - 80 and len(ctx) > 10:
            ctx = "…" + ctx[2:]
        d.text(((W - fc.getbbox(ctx)[2]) // 2, topo + 132), ctx, font=fc, fill=(186, 204, 230))
        y += 28
    revela = p >= 0.78
    letras = "ABC"
    for i, op in enumerate(c["opcoes"]):
        vis = min(1.0, max(0.0, (p - 0.04 - i * 0.05) / 0.08))
        if vis <= 0:
            continue
        x0 = int(mx + 38 + (1 - vis) * 60)
        certa = i == c["certa"]
        if revela:
            cor_f, cor_b = ((20, 96, 56), VERDE) if certa else ((18, 26, 44), (64, 80, 108))
        else:
            cor_f, cor_b = (20, 34, 64), CIANO
        d.rounded_rectangle((x0, y, W - mx - 38, y + 72), radius=20, fill=cor_f, outline=cor_b, width=3)
        d.rounded_rectangle((x0 + 14, y + 12, x0 + 64, y + 60), radius=12, fill=OURO if (not revela or certa) else cor_b)
        d.text((x0 + 39 - f(32).getbbox(letras[i])[2] // 2, y + 17), letras[i], font=f(32), fill=(10, 16, 30))
        cor_t = BRANCO if (not revela or certa) else (130, 144, 166)
        d.text((x0 + 84, y + 14), op, font=f(40), fill=cor_t)
        if revela and certa:
            cx, cy = W - mx - 86, y + 36
            d.line((cx - 18, cy, cx - 4, cy + 14, cx + 22, cy - 16), fill=BRANCO, width=7, joint="curve")
        y += 84
    if 0.20 <= p < 0.78:
        k = (p - 0.20) / 0.58
        n = 3 - int(k * 3)
        cx, cy, r = W - mx - 76, min(painel_fim - 50, y + 36), 38
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(18, 30, 58), outline=(44, 64, 104), width=6)
        d.arc((cx - r, cy - r, cx + r, cy + r), -90, -90 + int(360 * (1 - (k * 3) % 1)), fill=OURO, width=6)
        d.text((cx - f(44).getbbox(str(n))[2] // 2, cy - 28), str(max(1, n)), font=f(44), fill=OURO)
    elif revela:
        txt = _IT("quiz_acertou", _os_env("VIDEO_MAKER_LANG"))
        d.text(((W - f(30).getbbox(txt)[2]) // 2, min(painel_fim - 48, y + 12)), txt, font=f(30), fill=VERDE)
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
def figurinha(fe, texto: str, fundo=AMARELO, cor=PRETO, tam: int = 32, angulo: float = 0.0):
    """Pílula de destaque moderna no padrão Bento Studio (Navy + Borda Ciano/Ouro + Bolinha Dourada)."""
    from PIL import Image, ImageDraw
    texto = _rotulo(texto, _os_env("VIDEO_MAKER_LANG"))
    f = fe.get_font(min(32, max(22, int(tam * 0.85))), bold=True)
    tw = f.getbbox(texto)[2]
    w, h = tw + 68, max(54, int(f.size * 1.85))
    img = Image.new("RGBA", (w + 16, h + 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    eh_ouro = (fundo == AMARELO)
    borda_col = (255, 196, 0, 245) if eh_ouro else (56, 189, 248, 245)
    d.rounded_rectangle((10, 12, w + 10, h + 12), radius=h // 2, fill=(0, 0, 0, 110))
    d.rounded_rectangle((6, 6, w + 6, h + 6), radius=h // 2, fill=(14, 23, 44, 248), outline=borda_col, width=3)
    d.ellipse((24, 6 + h // 2 - 6, 36, 6 + h // 2 + 6), fill=(255, 196, 0, 255))
    d.text((46, 6 + (h - f.size) // 2 - 2), texto, font=f, fill=(248, 250, 252, 255))
    return img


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
    import os as _os
    try:
        from idioma_textos import T as _IT
    except ImportError:
        from robots.idioma_textos import T as _IT
    _lg = _os.environ.get("VIDEO_MAKER_LANG") or "pt-BR"
    txt = _IT("btn_inscrito", _lg) if clicado else _IT("btn_inscreva", _lg)
    w, h = max(f.getbbox(_IT("btn_inscreva", _lg))[2], f.getbbox(_IT("btn_inscrito", _lg))[2]) + 150, 104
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
    elif nome == "hook_drop":
        t = np.arange(int(SR * 0.65)) / SR
        freq = 95.0 * np.exp(-3.2 * t) + 34.0
        phase = 2.0 * np.pi * np.cumsum(freq) / SR
        x = np.sin(phase) * np.exp(-4.5 * t) * np.minimum(1.0, t / 0.015)
    elif nome == "riser":
        t = np.arange(int(SR * 0.78)) / SR
        dur_r = 0.78
        freq = 155.0 + 390.0 * (t / dur_r) ** 2
        phase = 2.0 * np.pi * np.cumsum(freq) / SR
        env = (t / dur_r) ** 1.8 * np.maximum(0.0, 1.0 - np.maximum(0.0, t - 0.70) / 0.08)
        air = rng.standard_normal(len(t)) * (t / dur_r) ** 2 * 0.25
        x = (np.sin(phase) + air) * env
    elif nome == "boom":
        t = np.arange(int(SR * 0.60)) / SR
        freq = 115.0 * np.exp(-5.0 * t) + 38.0
        phase = 2.0 * np.pi * np.cumsum(freq) / SR
        punch = np.sin(phase) * np.exp(-5.2 * t) * np.minimum(1.0, t / 0.008)
        trans = rng.standard_normal(len(t)) * np.exp(-28.0 * t) * 0.28
        x = punch + trans
    elif nome == "suspense_swell":
        t = np.arange(int(SR * 1.45)) / SR
        env = np.maximum(0.0, np.sin(np.pi * (t / 1.45))) ** 1.4
        # Intervalo menor sombrio (110 Hz + 130.81 Hz + 155.56 Hz) para clima de mistério
        x = (
            0.55 * np.sin(2.0 * np.pi * 110.0 * t)
            + 0.30 * np.sin(2.0 * np.pi * 130.81 * t)
            + 0.15 * np.sin(2.0 * np.pi * 155.56 * t)
        ) * env
    elif nome == "heartbeat":
        t = np.arange(int(SR * 0.62)) / SR
        p1 = np.exp(-((t - 0.08) / 0.045) ** 2) * np.sin(2.0 * np.pi * 56.0 * t)
        p2 = 0.75 * np.exp(-((t - 0.26) / 0.045) ** 2) * np.sin(2.0 * np.pi * 50.0 * t)
        x = p1 + p2
    elif nome == "ui_pop":
        t = np.arange(int(SR * 0.22)) / SR
        env = np.exp(-16.0 * t) * np.minimum(1.0, t / 0.008)
        x = (0.65 * np.sin(2.0 * np.pi * 880.0 * t) + 0.35 * np.sin(2.0 * np.pi * 1320.0 * t)) * env
    elif nome == "reveal_chime":
        t = np.arange(int(SR * 0.45)) / SR
        env = np.exp(-7.0 * t) * np.minimum(1.0, t / 0.015)
        x = (0.62 * np.sin(2.0 * np.pi * 528.0 * t) + 0.38 * np.sin(2.0 * np.pi * 792.0 * t)) * env
    elif nome == "star_fill":
        t = np.arange(int(SR * 0.24)) / SR
        env = np.exp(-14.0 * t) * np.minimum(1.0, t / 0.006)
        x = (0.6 * np.sin(2.0 * np.pi * 987.77 * t) + 0.4 * np.sin(2.0 * np.pi * 1480.0 * t)) * env
    elif nome == "camera_shutter":
        n = int(SR * 0.08)
        t = np.arange(n) / SR
        click1 = rng.standard_normal(n) * np.exp(-55.0 * t)
        click2 = rng.standard_normal(n) * np.exp(-55.0 * np.maximum(0.0, t - 0.032)) * (t >= 0.032)
        x = click1 + 0.7 * click2
    elif nome == "cyber_glitch":
        # Telemetria / pulso digital cristalino para dados, IA, chips e tecnologia
        t = np.arange(int(SR * 0.18)) / SR
        f1 = np.where(t < 0.06, 1240.0, np.where(t < 0.12, 1860.0, 2480.0))
        ph = 2.0 * np.pi * np.cumsum(f1) / SR
        env = np.exp(-16.0 * t) * (0.65 + 0.35 * np.sin(2.0 * np.pi * 55.0 * t))
        x = (0.75 * np.sin(ph) + 0.25 * np.sin(2.0 * ph)) * env
    elif nome == "bass_pulse":
        # Sub-grave cinematográfico profundo (48 Hz -> 29 Hz) para manter tensão e retenção física
        t = np.arange(int(SR * 0.85)) / SR
        freq = 48.0 * np.exp(-2.2 * t) + 29.0
        ph = 2.0 * np.pi * np.cumsum(freq) / SR
        env = np.maximum(0.0, np.sin(np.pi * (t / 0.85))) ** 1.3
        x = np.tanh((np.sin(ph) + 0.25 * np.sin(2.0 * ph)) * 1.2) * env
    elif nome == "notification_bell":
        # Sino harmônico cristalino sincronizado com o botão INSCRITO / ATIVE O SININHO
        t = np.arange(int(SR * 0.62)) / SR
        env = np.exp(-6.2 * t) * np.minimum(1.0, t / 0.004)
        x = (
            0.58 * np.sin(2.0 * np.pi * 1046.50 * t)
            + 0.28 * np.sin(2.0 * np.pi * 1567.98 * t)
            + 0.14 * np.sin(2.0 * np.pi * 2093.00 * t)
        ) * env
    elif nome == "cinematic_braam":
        # Impacto documental estilo trailer (acorde grave saturado suave) para viradas e revelações
        t = np.arange(int(SR * 1.15)) / SR
        env = np.minimum(1.0, t / 0.04) * np.exp(-2.8 * t)
        raw = (
            0.50 * np.sin(2.0 * np.pi * 65.41 * t)
            + 0.32 * np.sin(2.0 * np.pi * 130.81 * t)
            + 0.18 * np.sin(2.0 * np.pi * 196.00 * t)
        )
        x = np.tanh(raw * 1.45) * env
    elif nome == "social_swipe":
        # Deslizamento rápido de card para entrada de provas sociais X / Reddit
        n = int(SR * 0.22)
        t = np.arange(n) / SR
        ruido = rng.standard_normal(n)
        espec = np.fft.rfft(ruido)
        fr = np.fft.rfftfreq(n, 1 / SR)
        espec *= np.exp(-((fr - 2600.0) / 1200.0) ** 2)
        sw = np.fft.irfft(espec, n)
        tone = 0.35 * np.sin(2.0 * np.pi * (420.0 + 1800.0 * (t / 0.22)) * t)
        x = (sw + tone) * (np.sin(np.linspace(0, np.pi, n)) ** 1.4)
    elif nome == "sub_click_combo":
        # Clique tátil + micro-chime de confirmação do botão Inscrever-se
        n = int(SR * 0.28)
        t = np.arange(n) / SR
        ck = rng.standard_normal(n) * np.minimum(1.0, t / 0.0005) * np.exp(-t / 0.006)
        t2 = np.maximum(0.0, t - 0.035)
        ch = (t >= 0.035) * (0.65 * np.sin(2.0 * np.pi * 880.0 * t2) + 0.35 * np.sin(2.0 * np.pi * 1318.5 * t2)) * np.exp(-14.0 * t2)
        x = ck * 0.55 + ch * 0.75
    elif nome == "dopamine_spark":
        # Micro-recompensa harmônica cristalina (arpejo rápido de quinta + oitava para números/revelações)
        t = np.arange(int(SR * 0.34)) / SR
        env1 = np.exp(-13.0 * t) * np.minimum(1.0, t / 0.004)
        t2 = np.maximum(0.0, t - 0.055)
        env2 = (t >= 0.055) * np.exp(-11.0 * t2) * np.minimum(1.0, t2 / 0.004)
        x = (
            (0.60 * np.sin(2.0 * np.pi * 1174.66 * t) + 0.30 * np.sin(2.0 * np.pi * 1760.0 * t)) * env1
            + (0.65 * np.sin(2.0 * np.pi * 1567.98 * t2) + 0.35 * np.sin(2.0 * np.pi * 2349.32 * t2)) * env2
        )
    elif nome == "neuro_pulse":
        # Pulso sub-grave focado + transiente sutil para pattern interrupt visual sem abafar a voz
        t = np.arange(int(SR * 0.42)) / SR
        freq = 64.0 * np.exp(-3.4 * t) + 34.0
        ph = 2.0 * np.pi * np.cumsum(freq) / SR
        env = np.minimum(1.0, t / 0.008) * np.exp(-6.2 * t)
        click = np.sin(2.0 * np.pi * 320.0 * t) * np.exp(-38.0 * t) * 0.22
        x = np.tanh(np.sin(ph) * 1.25) * env + click
    elif nome == "curiosity_tick":
        # Duplo tique cognitivo de relógio de alta precisão para abrir loops Zeigarnik e perguntas (?)
        n = int(SR * 0.19)
        t = np.arange(n) / SR
        tk1 = np.sin(2.0 * np.pi * 2150.0 * t) * np.exp(-65.0 * t) * np.minimum(1.0, t / 0.0008)
        t2 = np.maximum(0.0, t - 0.085)
        tk2 = (t >= 0.085) * np.sin(2.0 * np.pi * 2680.0 * t2) * np.exp(-60.0 * t2) * np.minimum(1.0, t2 / 0.0008)
        x = tk1 * 0.72 + tk2 * 0.95
    elif nome == "loop_bridge":
        # Ponte psicoacústica ascendente (196 Hz -> 392 Hz -> 784 Hz) que prepara o cérebro para o hook_drop do frame 0
        dur_lb = 0.44
        t = np.arange(int(SR * dur_lb)) / SR
        u = t / dur_lb
        freq = 196.0 * (2.0 ** (2.0 * (u ** 1.65)))
        ph = 2.0 * np.pi * np.cumsum(freq) / SR
        env = (u ** 1.75) * np.sin(np.pi * np.minimum(1.0, (1.0 - u) / 0.12 + 0.15))
        air = rng.standard_normal(len(t)) * (u ** 2.1) * 0.18
        x = (0.72 * np.sin(ph) + 0.28 * np.sin(1.5 * ph) + air) * env
    elif nome == "dopamine_chime":
        # Acorde cristalino de recompensa cerebral (528 Hz + 660 Hz + 792 Hz + 1056 Hz) para entrega de valor/descoberta
        t = np.arange(int(SR * 0.48)) / SR
        env1 = np.exp(-9.5 * t) * np.minimum(1.0, t / 0.005)
        t2 = np.maximum(0.0, t - 0.045)
        env2 = (t >= 0.045) * np.exp(-7.8 * t2) * np.minimum(1.0, t2 / 0.005)
        x = (
            (0.52 * np.sin(2.0 * np.pi * 528.0 * t) + 0.34 * np.sin(2.0 * np.pi * 660.0 * t)) * env1
            + (0.55 * np.sin(2.0 * np.pi * 792.0 * t2) + 0.35 * np.sin(2.0 * np.pi * 1056.0 * t2)) * env2
        )
    elif nome == "focus_whoosh":
        # Transiente curto aveludado binaural para micro-cortes de atenção plena (sem cansar o ouvido)
        n = int(SR * 0.21)
        t = np.arange(n) / SR
        ruido = rng.standard_normal(n)
        espec = np.fft.rfft(ruido)
        fr = np.fft.rfftfreq(n, 1.0 / SR)
        espec *= np.exp(-((fr - 1450.0) / 820.0) ** 2)
        air = np.fft.irfft(espec, n)
        sub = 0.35 * np.sin(2.0 * np.pi * (95.0 + 180.0 * (t / 0.21)) * t)
        env = np.maximum(0.0, np.sin(np.linspace(0.0, np.pi, n))) ** 1.65
        x = (air + sub) * env
    elif nome == "tension_drop":
        # Queda súbita de gravidade (140 Hz -> 32 Hz) antes da frase-chave para prender a respiração do espectador
        t = np.arange(int(SR * 0.52)) / SR
        freq = 140.0 * np.exp(-5.8 * t) + 32.0
        ph = 2.0 * np.pi * np.cumsum(freq) / SR
        env = np.minimum(1.0, t / 0.006) * np.exp(-4.8 * t)
        x = np.tanh((np.sin(ph) + 0.30 * np.sin(2.0 * ph)) * 1.35) * env
    elif nome == "mystery_whisper":
        # Textura aérea binaural filtrada (formantes de sopro misterioso 680 Hz + 1420 Hz) para segredos e bastidores
        n = int(SR * 0.58)
        t = np.arange(n) / SR
        ruido = rng.standard_normal(n)
        espec = np.fft.rfft(ruido)
        fr = np.fft.rfftfreq(n, 1.0 / SR)
        filtro = np.exp(-((fr - 680.0) / 210.0) ** 2) + 0.65 * np.exp(-((fr - 1420.0) / 340.0) ** 2)
        air = np.fft.irfft(espec * filtro, n)
        sub_m = 0.28 * np.sin(2.0 * np.pi * 82.41 * t)
        env = np.maximum(0.0, np.sin(np.linspace(0.0, np.pi, n))) ** 1.5
        x = (air + sub_m) * env
    elif nome == "oxytocin_warmth":
        # Acorde quente acolhedor (Fmaj9: 174.61 + 220 + 261.63 + 392 Hz) para empatia, validação emocional e conexão humana
        t = np.arange(int(SR * 0.72)) / SR
        env = np.maximum(0.0, np.sin(np.pi * (t / 0.72))) ** 1.3 * np.exp(-1.4 * t)
        x = (
            0.42 * np.sin(2.0 * np.pi * 174.61 * t)
            + 0.30 * np.sin(2.0 * np.pi * 220.00 * t)
            + 0.18 * np.sin(2.0 * np.pi * 261.63 * t)
            + 0.10 * np.sin(2.0 * np.pi * 392.00 * t)
        ) * env
    elif nome == "data_stream":
        # Rajada rítmica de 4 micro-pulsos harmônicos de alta precisão para números, estatísticas e fatos concretos
        t = np.arange(int(SR * 0.28)) / SR
        freqs = np.where(t < 0.07, 1318.5, np.where(t < 0.14, 1567.98, np.where(t < 0.21, 1975.5, 2349.32)))
        ph = 2.0 * np.pi * np.cumsum(freqs) / SR
        gate = 0.55 + 0.45 * np.sin(2.0 * np.pi * (1.0 / 0.07) * t)
        env = np.minimum(1.0, t / 0.004) * np.exp(-9.0 * t) * gate
        x = (0.72 * np.sin(ph) + 0.28 * np.sin(0.5 * ph)) * env
    elif nome == "adrenaline_riser":
        # Subida rápida de adrenalina (0.48s) com batimento acelerado para anteceder cortes de clímax
        dur_ad = 0.48
        t = np.arange(int(SR * dur_ad)) / SR
        u = t / dur_ad
        freq = 110.0 + 520.0 * (u ** 2.1)
        ph = 2.0 * np.pi * np.cumsum(freq) / SR
        pulse = 0.65 + 0.35 * np.sin(2.0 * np.pi * (12.0 + 18.0 * u) * t)
        env = (u ** 1.5) * np.sin(np.pi * np.minimum(1.0, (1.0 - u) / 0.09 + 0.12))
        x = np.tanh(np.sin(ph) * 1.25) * pulse * env
    elif nome == "brand_jhonatan":
        t = np.arange(int(SR * 0.45)) / SR
        sub = np.sin(2.0 * np.pi * (68.0 * np.exp(-9.0 * t) + 46.0) * t) * np.exp(-7.5 * t)
        n1 = np.sin(2.0 * np.pi * 587.33 * t) * np.exp(-9.5 * t) * np.minimum(1.0, t / 0.004)
        t2 = np.maximum(0.0, t - 0.085)
        n2 = (t >= 0.085) * (0.65 * np.sin(2.0 * np.pi * 880.0 * t2) + 0.35 * np.sin(2.0 * np.pi * 1760.0 * t2)) * np.exp(-6.8 * t2) * np.minimum(1.0, t2 / 0.004)
        x = np.tanh((sub * 0.50 + n1 * 0.45 + n2 * 0.58) * 1.15)
    elif nome == "brand_gta6":
        t = np.arange(int(SR * 0.52)) / SR
        env = np.minimum(1.0, t / 0.012) * np.exp(-3.8 * t)
        syn = (
            0.42 * np.sin(2.0 * np.pi * 220.0 * t)
            + 0.30 * np.sin(2.0 * np.pi * 330.0 * t + 0.15 * np.sin(2.0 * np.pi * 4.5 * t))
            + 0.22 * np.sin(2.0 * np.pi * 442.2 * t)
            + 0.12 * np.sin(2.0 * np.pi * 659.25 * t)
        )
        swp = rng.standard_normal(len(t)) * np.exp(-14.0 * t) * 0.14
        x = np.tanh((syn + swp) * 1.35) * env
    elif nome == "brand_inside_tech":
        t = np.arange(int(SR * 0.44)) / SR
        sub = np.sin(2.0 * np.pi * 55.0 * t) * np.exp(-6.0 * t) * 0.55
        p1 = np.sin(2.0 * np.pi * 659.25 * t) * np.exp(-11.0 * t) * np.minimum(1.0, t / 0.003)
        t2 = np.maximum(0.0, t - 0.075)
        p2 = (t >= 0.075) * np.sin(2.0 * np.pi * 987.77 * t2) * np.exp(-7.5 * t2) * np.minimum(1.0, t2 / 0.003)
        x = np.tanh((sub + 0.42 * p1 + 0.55 * p2) * 1.15)
    elif nome == "brand_geheime":
        t = np.arange(int(SR * 0.50)) / SR
        tk = np.sin(2.0 * np.pi * 1950.0 * t) * np.exp(-75.0 * t) * np.minimum(1.0, t / 0.001) * 0.45
        cel = (0.58 * np.sin(2.0 * np.pi * 146.83 * t) + 0.34 * np.sin(2.0 * np.pi * 220.0 * t) + 0.14 * np.sin(2.0 * np.pi * 293.66 * t)) * np.minimum(1.0, t / 0.025) * np.exp(-3.6 * t)
        x = np.tanh((tk + cel) * 1.2)
    elif nome == "brand_constelacao":
        t = np.arange(int(SR * 0.55)) / SR
        env = np.minimum(1.0, t / 0.028) * np.exp(-3.2 * t)
        x = (
            0.52 * np.sin(2.0 * np.pi * 432.0 * t)
            + 0.30 * np.sin(2.0 * np.pi * 540.0 * t)
            + 0.18 * np.sin(2.0 * np.pi * 648.0 * t)
        ) * env
    else:
        return np.zeros(1)
    return (x / (np.abs(x).max() + 1e-9)).astype(np.float32)


VOLUME = {
    "whoosh": 0.16,
    "pop": 0.28,
    "ding": 0.30,
    "tique": 0.22,
    "clique": 0.34,
    "hook_drop": 0.34,
    "riser": 0.20,
    "boom": 0.32,
    "suspense_swell": 0.19,
    "heartbeat": 0.26,
    "ui_pop": 0.26,
    "reveal_chime": 0.24,
    "star_fill": 0.25,
    "camera_shutter": 0.24,
    "cyber_glitch": 0.22,
    "bass_pulse": 0.28,
    "notification_bell": 0.26,
    "cinematic_braam": 0.28,
    "social_swipe": 0.22,
    "sub_click_combo": 0.30,
    "dopamine_spark": 0.22,
    "neuro_pulse": 0.25,
    "curiosity_tick": 0.20,
    "loop_bridge": 0.23,
    "dopamine_chime": 0.23,
    "focus_whoosh": 0.18,
    "tension_drop": 0.27,
    "mystery_whisper": 0.21,
    "oxytocin_warmth": 0.22,
    "data_stream": 0.20,
    "adrenaline_riser": 0.24,
    "brand_jhonatan": 0.26,
    "brand_gta6": 0.26,
    "brand_inside_tech": 0.26,
    "brand_geheime": 0.26,
    "brand_constelacao": 0.25,
}


def faixa_efeitos(eventos: list[tuple[float, str]], duracao: float, saida: Path) -> Path | None:
    """Sintetiza faixa de efeitos sonoros em ESTÉREO 44.1 kHz com espacialização L/R e efeito Haas (14ms)."""
    if not eventos:
        return None
    n_tot = int(SR * (duracao + 1.0))
    tot_l = np.zeros(n_tot, np.float32)
    tot_r = np.zeros(n_tot, np.float32)
    cache = {}
    pan_idx = 0
    for t, nome in eventos:
        if nome not in cache:
            cache[nome] = som(nome) * VOLUME.get(nome, 0.22)
        x = cache[nome]
        i = int(max(0.0, t) * SR)
        j = min(n_tot, i + len(x))
        if j <= i:
            continue
        seg = x[: j - i]
        if nome in (
            "suspense_swell", "cinematic_braam", "bass_pulse", "neuro_pulse",
            "loop_bridge", "tension_drop", "mystery_whisper", "oxytocin_warmth", "adrenaline_riser",
            "brand_jhonatan", "brand_gta6", "brand_inside_tech", "brand_geheime", "brand_constelacao",
        ):
            # Abertura estéreo binaural (efeito Haas de 14ms) para imersão física
            dly = min(int(0.014 * SR), max(1, seg.size // 4))
            seg_r = np.concatenate([np.zeros(dly, dtype=np.float32), seg[:-dly]])
            tot_l[i:j] += seg * 0.86
            tot_r[i:j] += seg_r * 0.86
        elif nome in ("whoosh", "focus_whoosh", "social_swipe", "ui_pop", "cyber_glitch", "star_fill", "reveal_chime", "dopamine_spark", "dopamine_chime", "curiosity_tick", "data_stream"):
            pan_l = 0.88 if (pan_idx % 2 == 0) else 0.56
            pan_r = 0.56 if (pan_idx % 2 == 0) else 0.88
            pan_idx += 1
            tot_l[i:j] += seg * pan_l
            tot_r[i:j] += seg * pan_r
        else:
            tot_l[i:j] += seg * 0.84
            tot_r[i:j] += seg * 0.84
    stereo = np.empty((n_tot, 2), dtype=np.int16)
    stereo[:, 0] = (np.clip(tot_l, -0.95, 0.95) * 32767).astype(np.int16)
    stereo[:, 1] = (np.clip(tot_r, -0.95, 0.95) * 32767).astype(np.int16)
    with wave.open(str(saida), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(stereo.tobytes())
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
