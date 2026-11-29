#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==============================================================================
   GERADOR PROCEDURAL DE ENIGMAS & TESTES VISUAIS COMPLEXOS V7 (1080x1920)
==============================================================================
Arquitetura dinâmica de testes de alta cognição e percepção militar:
  1. 9 Arquétipos Procedurais Ricos em Dados (Matriz Confusão, Dossiê Erro Lógico,
     Radar Tático Satelital, Grade Relógios Sincronizados, Câmeras CCTV Anomalia,
     Código Cripto Espelho, Cadeados Monocromáticos, Bunker 4 Portas, Ilusões).
  2. Anti-Repetição Estrita: NUNCA repete a posição (linha, coluna ou quadrante)
     nem o arquétipo utilizado nos últimos vídeos (rotação dinâmica permanente).
  3. Dificuldade Progressiva (normal -> dificil -> extremo -> impossivel) com grades
     até 10x9, micro-ruído tático, telemetria detalhada e alvos quase imperceptíveis.
  4. 100% Full HD Vertical (1080x1920) nítido, frame 0 garantido e revelação exata.
==============================================================================
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import random
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT_DIR = Path(__file__).resolve().parent.parent
CONTENT_DIR = ROOT_DIR / "content"

W, H = 1080, 1920

ENIGMA_TIPOS = (
    "auto",
    "matriz_confusao",
    "dossie_erro_logico",
    "radar_tatico",
    "grade_relogios",
    "cameras_cctv",
    "codigo_cripto",
    "cadeados_biometria",
    "portas_bunker",
    "relogio_reflexo",
    "ilusao_linhas",
)

ENIGMA_DIFICULDADES = ("auto", "normal", "dificil", "extremo", "impossivel")

_RE_TEMA_ENIGMA = re.compile(
    r"(teste visual|teste de qi|teste de foco|teste de aten[çc][ãa]o|teste psicol[oó]gico|"
    r"desafio visual|desafio de percep|desafio cognitivo|desafio dos 1%|desafio final|desafio do erro|"
    r"enigma|enigmas|charada|ver o erro|qual o erro|erro nessa|erro nesta|erro oculto|"
    r"o que h[aá] de errado|o que tem de errado|"
    r"encontre|ache o|descubra o que|ilus[ãa]o|erro no rel[oó]gio|sombra que n[ãa]o faz|"
    r"letra escondida|n[uú]mero diferente|n[uú]mero.*invertid|porta leva|objeto est[aá] fora|"
    r"s[ií]mbolo repetido|spot the|can spot|find the|what is wrong|glitch in|spot what|optical illusion|iq test|"
    r"radar|dossi[eê]|planilha|tabela|ficha|c[aâ]mera|camera|cctv|vigil[aâ]ncia|c[oó]digo|codigo|criptograf|cifra|"
    r"anomalia|rel[oó]gios|relogio|cadeado|bunker|sat[eé]lite|satelite|imposs[ií]vel|dif[ií]cil|g[eê]nio|detetive|"
    r"laser|feixe|paralelo|linhas|linha|curva|[oó]ptico|[oó]ptica|espelho|reflexo|vis[aã]o|percep[çc][aã]o)",
    re.I,
)


def eh_tema_teste_visual(termo: str) -> bool:
    return bool(_RE_TEMA_ENIGMA.search(str(termo or "")))


def _font(sz: int, bold: bool = True, mono: bool = False):
    cands = (
        [r"C:\Windows\Fonts\courbd.ttf", r"C:\Windows\Fonts\consolab.ttf", r"C:\Windows\Fonts\arialbd.ttf"]
        if mono
        else [r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\seguibd.ttf"]
    )
    for p in cands:
        try:
            return ImageFont.truetype(p, sz)
        except Exception:
            pass
    return ImageFont.load_default()


def _base_dossier(header: str, sub: str, stamp_txt: str = "TOP SECRET", stamp_cor: tuple = (185, 25, 25, 220)) -> tuple[Image.Image, ImageDraw.ImageDraw, tuple[int, int, int, int]]:
    img = Image.new("RGBA", (W, H), (10, 14, 22, 255))
    drw = ImageDraw.Draw(img)
    px0, py0, px1, py1 = 44, 340, W - 44, 1680
    drw.rounded_rectangle((px0, py0, px1, py1), radius=20, fill=(216, 206, 184, 255), outline=(6, 182, 212, 220), width=4)
    for ly in range(py0 + 130, py1 - 60, 48):
        drw.line([(px0 + 28, ly), (px1 - 28, ly)], fill=(185, 174, 152, 160), width=2)
    drw.text((px0 + 36, py0 + 26), header, font=_font(32, True, mono=True), fill=(22, 26, 34, 255))
    drw.text((px0 + 36, py0 + 72), sub, font=_font(20, True, mono=True), fill=(65, 60, 50, 240))

    stamp = Image.new("RGBA", (380, 110), (0, 0, 0, 0))
    sd = ImageDraw.Draw(stamp)
    sd.rounded_rectangle((6, 6, 374, 104), radius=10, outline=stamp_cor, width=6)
    sd.text((28, 26), stamp_txt, font=_font(46, True), fill=stamp_cor)
    stamp = stamp.rotate(-12, expand=True, resample=Image.Resampling.BICUBIC)
    img.paste(stamp, (px1 - 380, py0 + 14), stamp)
    drw = ImageDraw.Draw(img)
    drw.text((px0 + 36, py1 - 56), "DEPT OF DEFENSE // PERCEPTION UNIT  |  CLASSIFICATION LEVEL 5", font=_font(20, True, mono=True), fill=(140, 28, 28, 230))
    return img, drw, (px0 + 36, py0 + 135, px1 - 36, py1 - 85)


def _badge_revelacao(drw: ImageDraw.ImageDraw, txt: str) -> None:
    bx0, by0, bx1, by1 = W // 2 - 430, 140, W // 2 + 430, 275
    drw.rounded_rectangle((bx0, by0, bx1, by1), radius=24, fill=(10, 16, 28, 245), outline=(6, 182, 212, 255), width=5)
    f = _font(40, True)
    bb = drw.textbbox((0, 0), txt, font=f)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    drw.text((W // 2 - tw // 2, by0 + (by1 - by0 - th) // 2 - 4), txt, font=f, fill=(245, 158, 11, 255))


def _sortear_posicao_grade(rows: int, cols: int, pos_bloqueadas: list[str]) -> tuple[int, int, str]:
    """Sorteia linha e coluna evitando repetições imediatas e o centro óbvio."""
    rng = random.SystemRandom()
    candidatos = []
    for r in range(rows):
        for c in range(cols):
            codigo = f"L{r+1}C{c+1}"
            if codigo not in pos_bloqueadas:
                candidatos.append((r, c, codigo))
    if not candidatos:
        candidatos = [(r, c, f"L{r+1}C{c+1}") for r in range(rows) for c in range(cols)]
    pesos = []
    for r, c, _ in candidatos:
        dist_centro = abs(r - rows / 2) + abs(c - cols / 2)
        pesos.append(1.0 + dist_centro * 0.4)
    escolhido = rng.choices(candidatos, weights=pesos, k=1)[0]
    return escolhido


# ------------------------------------------------------------------------------
# 1. ARQUÉTIPO: MATRIZ DE CONFUSÃO COGNITIVA (Densa, até 10x9)
# ------------------------------------------------------------------------------
def _render_matriz_confusao(
    dificuldade: str,
    pos_bloqueadas: list[str],
    par_forçado: tuple[str, str, int] | None = None,
    reveal: bool = False,
    pos_alvo_fixa: tuple[int, int, str] | None = None,
) -> tuple[Image.Image, str, str, str]:
    dif_map = {
        "normal": (7, 7, 76),
        "dificil": (8, 8, 68),
        "extremo": (9, 9, 60),
        "impossivel": (10, 9, 54),
    }
    rows, cols, f_size = dif_map.get(dificuldade, (8, 8, 68))
    pares = [
        ("O", "Q", 0, "LETRA"),
        ("8", "B", 0, "CARACTERE"),
        ("5", "S", 0, "SÍMBOLO"),
        ("E", "F", 0, "LETRA"),
        ("M", "N", 0, "LETRA"),
        ("6", "9", 180, "NÚMERO"),
        ("0", "O", 0, "CÓDIGO"),
        ("7", "7", 180, "NÚMERO"),
    ]
    if par_forçado:
        norm_ch, targ_ch, rot_ch = par_forçado
        cat_nome = "SÍMBOLO"
    else:
        norm_ch, targ_ch, rot_ch, cat_nome = random.SystemRandom().choice(pares)

    if pos_alvo_fixa:
        tr, tc, pos_cod = pos_alvo_fixa
    else:
        tr, tc, pos_cod = _sortear_posicao_grade(rows, cols, pos_bloqueadas)

    header = f"CIA TACTICAL CIPHER // {rows}x{cols} DENSE MATRIX"
    sub = f"GRADE COGNITIVA NÍVEL {dificuldade.upper()} — ENCONTRE A DISCREPÂNCIA"
    img, drw, (gx0, gy0, gx1, gy1) = _base_dossier(header, sub)
    drw.rounded_rectangle((gx0, gy0, gx1, gy1), radius=16, fill=(18, 24, 34, 255), outline=(55, 70, 92, 255), width=4)

    cw = (gx1 - gx0 - 30) // cols
    ch = (gy1 - gy0 - 30) // rows
    f_num = _font(f_size, True)
    t_center = None

    for r in range(rows):
        for c in range(cols):
            cx = gx0 + 15 + c * cw + cw // 2
            cy = gy0 + 15 + r * ch + ch // 2
            xa, ya = gx0 + 15 + c * cw + 4, gy0 + 15 + r * ch + 4
            xb, yb = gx0 + 15 + (c + 1) * cw - 4, gy0 + 15 + (r + 1) * ch - 4

            var_cor = (r * 7 + c * 11) % 8
            bg_cell = (22 + var_cor, 30 + var_cor, 44 + var_cor, 255)
            drw.rounded_rectangle((xa, ya, xb, yb), radius=8, fill=bg_cell, outline=(38, 52, 74, 255), width=1)

            sym = targ_ch if (r, c) == (tr, tc) else norm_ch
            if (r, c) == (tr, tc):
                t_center = (cx, cy)

            if (r, c) == (tr, tc) and rot_ch != 0:
                gl = Image.new("RGBA", (140, 140), (0, 0, 0, 0))
                gd = ImageDraw.Draw(gl)
                bb = gd.textbbox((0, 0), sym, font=f_num)
                gd.text((70 - (bb[2] - bb[0]) // 2 - bb[0], 70 - (bb[3] - bb[1]) // 2 - bb[1]), sym, font=f_num, fill=(235, 244, 255, 255))
                gl = gl.rotate(rot_ch)
                img.paste(gl, (cx - 70, cy - 70), gl)
                drw = ImageDraw.Draw(img)
            else:
                bb = drw.textbbox((0, 0), sym, font=f_num)
                drw.text((cx - (bb[2] - bb[0]) // 2 - bb[0], cy - (bb[3] - bb[1]) // 2 - bb[1]), sym, font=f_num, fill=(235, 244, 255, 255))

    badge_txt = f"LINHA {tr+1} • COLUNA {tc+1}!"
    if reveal and t_center:
        cx, cy = t_center
        drw.ellipse((cx - cw // 2 - 12, cy - ch // 2 - 12, cx + cw // 2 + 12, cy + ch // 2 + 12), outline=(6, 182, 212, 255), width=10)
        drw.ellipse((cx - cw // 2 - 20, cy - ch // 2 - 20, cx + cw // 2 + 20, cy + ch // 2 + 20), outline=(245, 158, 11, 240), width=4)
        _badge_revelacao(drw, badge_txt)

    pista = f"Na matriz densa de {rows} por {cols} símbolos, o único {cat_nome.lower()} anômalo '{targ_ch}' está camuflado exatamente na linha {tr+1}, coluna {tc+1}."
    return img.convert("RGB"), pista, badge_txt, pos_cod


# ------------------------------------------------------------------------------
# 2. ARQUÉTIPO: DOSSIÊ SEGRETO COM ERRO LÓGICO / NUMÉRICO OCULTO
# ------------------------------------------------------------------------------
def _render_dossie_erro_logico(
    dificuldade: str,
    pos_bloqueadas: list[str],
    reveal: bool = False,
    pos_alvo_fixa: tuple[int, str] | None = None,
) -> tuple[Image.Image, str, str, str]:
    n_linhas = {"normal": 8, "dificil": 10, "extremo": 11, "impossivel": 12}.get(dificuldade, 10)
    rng = random.SystemRandom()

    if pos_alvo_fixa:
        tr, pos_cod = pos_alvo_fixa
    else:
        cands = [r for r in range(n_linhas) if f"L{r+1}" not in pos_bloqueadas]
        tr = rng.choice(cands if cands else list(range(n_linhas)))
        pos_cod = f"L{tr+1}"

    tipo_erro = rng.choice(["data_impossivel", "hora_invalida", "soma_errada"])

    header = "CIA CLASSIFIED EXPENDITURE & TIME RECORD"
    sub = f"OPERATIONAL AUDIT // ENCONTRE O ERRO DE SEGURANÇA OCULTO"
    img, drw, (gx0, gy0, gx1, gy1) = _base_dossier(header, sub, stamp_txt="RESTRICTED", stamp_cor=(217, 119, 6, 220))
    drw.rounded_rectangle((gx0, gy0, gx1, gy1), radius=16, fill=(18, 24, 34, 255), outline=(55, 70, 92, 255), width=4)

    f_th = _font(22, True, mono=True)
    f_td = _font(20, True, mono=True)
    col_x = [gx0 + 20, gx0 + 170, gx0 + 380, gx0 + 560, gx0 + 740]
    headers_tb = ["REGISTRO", "DATA OPER.", "HORA UTC", "SETOR", "STATUS"]

    drw.rounded_rectangle((gx0 + 12, gy0 + 16, gx1 - 12, gy0 + 58), radius=6, fill=(30, 41, 59, 255))
    for i, h_txt in enumerate(headers_tb):
        drw.text((col_x[i], gy0 + 24), h_txt, font=f_th, fill=(148, 163, 184, 255))

    row_h = (gy1 - gy0 - 90) // n_linhas
    t_box = None
    erro_detalhe = ""

    dias_base = [12, 14, 18, 22, 25, 27, 28, 15, 19, 21, 23, 26]
    for r in range(n_linhas):
        ry = gy0 + 70 + r * row_h
        bg_r = (24, 32, 46, 255) if r % 2 == 0 else (19, 26, 38, 255)
        drw.rounded_rectangle((gx0 + 12, ry + 2, gx1 - 12, ry + row_h - 4), radius=6, fill=bg_r, outline=(33, 45, 64, 255), width=1)

        cod_op = f"MK-{1970 + r*2:04d}"
        mes = "02" if tipo_erro == "data_impossivel" else "08"
        ano = "1978"

        if r == tr:
            t_box = (gx0 + 12, ry + 2, gx1 - 12, ry + row_h - 4)
            if tipo_erro == "data_impossivel":
                data_str = f"31/{mes}/{ano}"
                hora_str = f"{14 + r%8:02d}:30"
                erro_detalhe = f"data inexistente {data_str} (fevereiro nunca tem dia 31)"
            elif tipo_erro == "hora_invalida":
                data_str = f"{dias_base[r%len(dias_base)]:02d}/11/{ano}"
                hora_str = f"25:{15 + r%40:02d}"
                erro_detalhe = f"horário impossível {hora_str} (o dia tem apenas 24 horas)"
            else:
                data_str = f"{dias_base[r%len(dias_base)]:02d}/11/{ano}"
                hora_str = f"{12 + r%10:02d}:45"
                cod_op = "ERR-9999"
                erro_detalhe = f"código de protocolo fraudado {cod_op}"
        else:
            data_str = f"{dias_base[r%len(dias_base)]:02d}/{mes}/{ano}"
            hora_str = f"{10 + (r * 3) % 13:02d}:{(r * 12) % 60:02d}"

        setor = f"SEC-{chr(65 + r % 6)}"
        status = "CLEAR" if r != tr or not reveal else "ALERT"

        drw.text((col_x[0], ry + row_h // 2 - 12), cod_op, font=f_td, fill=(241, 245, 249, 255))
        drw.text((col_x[1], ry + row_h // 2 - 12), data_str, font=f_td, fill=(226, 232, 240, 255))
        drw.text((col_x[2], ry + row_h // 2 - 12), hora_str, font=f_td, fill=(226, 232, 240, 255))
        drw.text((col_x[3], ry + row_h // 2 - 12), setor, font=f_td, fill=(148, 163, 184, 255))
        drw.text((col_x[4], ry + row_h // 2 - 12), status, font=f_td, fill=(34, 197, 94, 255) if status == "CLEAR" else (239, 68, 68, 255))

    badge_txt = f"FALHA NA LINHA {tr+1}!"
    if reveal and t_box:
        drw.rounded_rectangle(t_box, radius=8, outline=(6, 182, 212, 255), width=6)
        drw.rounded_rectangle((t_box[0] - 4, t_box[1] - 4, t_box[2] + 4, t_box[3] + 4), radius=10, outline=(245, 158, 11, 255), width=3)
        _badge_revelacao(drw, badge_txt)

    pista = f"O erro crítico escondido no dossiê está exatamente na linha {tr+1}, que apresenta um registro com {erro_detalhe}."
    return img.convert("RGB"), pista, badge_txt, pos_cod


# ------------------------------------------------------------------------------
# 3. ARQUÉTIPO: RADAR TÁTICO MILITAR COM ALVO INVERTIDO / ANÔMALO
# ------------------------------------------------------------------------------
def _render_radar_tatico(
    dificuldade: str,
    pos_bloqueadas: list[str],
    reveal: bool = False,
    pos_alvo_fixa: tuple[int, int, str] | None = None,
) -> tuple[Image.Image, str, str, str]:
    n_alvos = {"normal": 22, "dificil": 30, "extremo": 38, "impossivel": 46}.get(dificuldade, 32)
    rng = random.SystemRandom()

    img = Image.new("RGBA", (W, H), (8, 14, 24, 255))
    drw = ImageDraw.Draw(img)

    drw.text((64, 330), "AIR DEFENSE SYSTEM // SECTOR RADAR 360", font=_font(28, True, mono=True), fill=(56, 189, 248, 255))
    drw.text((64, 370), f"SCAN FREQ: 9.4 GHz | DIFICULDADE: {dificuldade.upper()}", font=_font(20, True, mono=True), fill=(148, 163, 184, 220))

    cx, cy, r_max = W // 2, 980, 480
    for r in range(120, r_max + 1, 90):
        drw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(14, 116, 144, 180), width=2)
    drw.line([(cx - r_max, cy), (cx + r_max, cy)], fill=(14, 116, 144, 200), width=2)
    drw.line([(cx, cy - r_max), (cx, cy + r_max)], fill=(14, 116, 144, 200), width=2)
    drw.text((cx - 10, cy - r_max - 36), "N", font=_font(24, True), fill=(34, 211, 238, 255))
    drw.text((cx - 10, cy + r_max + 12), "S", font=_font(24, True), fill=(34, 211, 238, 255))
    drw.text((cx + r_max + 14, cy - 14), "L", font=_font(24, True), fill=(34, 211, 238, 255))
    drw.text((cx - r_max - 32, cy - 14), "O", font=_font(24, True), fill=(34, 211, 238, 255))

    ang_padrao = rng.choice([35, 45, 60, 120, 215, 305])

    if pos_alvo_fixa:
        idx_alvo, ang_alvo, pos_cod = pos_alvo_fixa
    else:
        cands = [i for i in range(n_alvos) if f"ALVO_{i+1}" not in pos_bloqueadas]
        idx_alvo = rng.choice(cands if cands else list(range(n_alvos)))
        ang_alvo = (ang_padrao + 180) % 360
        pos_cod = f"ALVO_{idx_alvo+1}"

    alvo_pt = None
    quad_alvo = "NE"

    for i in range(n_alvos):
        dist = 110 + ((i * 37) % (r_max - 140))
        ang = (i * (360.0 / n_alvos) + (i % 3) * 11) % 360
        rad = math.radians(ang)
        ax = cx + int(dist * math.cos(rad))
        ay = cy + int(dist * math.sin(rad))

        eh_alvo = i == idx_alvo
        direc = ang_alvo if eh_alvo else ang_padrao
        if eh_alvo:
            alvo_pt = (ax, ay)
            if ax >= cx and ay <= cy:
                quad_alvo = "NE"
            elif ax >= cx and ay > cy:
                quad_alvo = "SE"
            elif ax < cx and ay > cy:
                quad_alvo = "SO"
            else:
                quad_alvo = "NO"

        rad_d = math.radians(direc)
        p1 = (ax + int(14 * math.cos(rad_d)), ay + int(14 * math.sin(rad_d)))
        p2 = (ax + int(9 * math.cos(rad_d + 2.5)), ay + int(9 * math.sin(rad_d + 2.5)))
        p3 = (ax + int(9 * math.cos(rad_d - 2.5)), ay + int(9 * math.sin(rad_d - 2.5)))

        drw.polygon([p1, p2, p3], fill=(34, 197, 94, 255), outline=(187, 247, 208, 255))
        drw.text((ax + 12, ay - 8), f"T{i+1:02d}", font=_font(14, True, mono=True), fill=(100, 116, 139, 230))

    badge_txt = f"ALVO T{idx_alvo+1:02d} INVERTIDO NO SETOR {quad_alvo}!"
    if reveal and alvo_pt:
        rx, ry = alvo_pt
        drw.ellipse((rx - 48, ry - 48, rx + 48, ry + 48), outline=(6, 182, 212, 255), width=8)
        drw.ellipse((rx - 60, ry - 60, rx + 60, ry + 60), outline=(245, 158, 11, 240), width=4)
        _badge_revelacao(drw, badge_txt)

    pista = f"Entre todos os vetores do radar militar voando alinhados, existe exatamente um único alvo rebelde (T{idx_alvo+1:02d}) voando no sentido oposto no setor {quad_alvo}."
    return img.convert("RGB"), pista, badge_txt, pos_cod


# ------------------------------------------------------------------------------
# 4. ARQUÉTIPO: GRADE DE RELÓGIOS ANALÓGICOS SINCRONIZADOS
# ------------------------------------------------------------------------------
def _render_grade_relogios(
    dificuldade: str,
    pos_bloqueadas: list[str],
    reveal: bool = False,
    pos_alvo_fixa: tuple[int, int, str] | None = None,
) -> tuple[Image.Image, str, str, str]:
    dif_cfg = {"normal": (4, 5, 42), "dificil": (5, 5, 38), "extremo": (6, 5, 34), "impossivel": (6, 6, 30)}
    rows, cols, r_clk = dif_cfg.get(dificuldade, (5, 5, 38))

    if pos_alvo_fixa:
        tr, tc, pos_cod = pos_alvo_fixa
    else:
        tr, tc, pos_cod = _sortear_posicao_grade(rows, cols, pos_bloqueadas)

    header = "CIA // SYNCHRONIZED TIME GRID TEST"
    sub = f"GRADE COGNITIVA {rows}x{cols} — ENCONTRE O RELÓGIO DESSINCRONIZADO"
    img, drw, (gx0, gy0, gx1, gy1) = _base_dossier(header, sub, stamp_txt="CONFIDENTIAL")
    drw.rounded_rectangle((gx0, gy0, gx1, gy1), radius=16, fill=(18, 24, 34, 255), outline=(55, 70, 92, 255), width=4)

    cw = (gx1 - gx0 - 24) // cols
    ch = (gy1 - gy0 - 24) // rows
    t_center = None

    hora_ang = -120
    min_ang = 60

    for r in range(rows):
        for c in range(cols):
            cx = gx0 + 12 + c * cw + cw // 2
            cy = gy0 + 12 + r * ch + ch // 2

            drw.ellipse((cx - r_clk, cy - r_clk, cx + r_clk, cy + r_clk), fill=(241, 245, 249, 255), outline=(51, 65, 85, 255), width=3)
            drw.ellipse((cx - 3, cy - 3, cx + 3, cy + 3), fill=(15, 23, 42, 255))

            if (r, c) == (tr, tc):
                t_center = (cx, cy)
                h_a = hora_ang
                m_a = (min_ang + 180) % 360
            else:
                h_a = hora_ang
                m_a = min_ang

            rad_h = math.radians(h_a)
            drw.line([(cx, cy), (cx + int((r_clk - 14) * math.cos(rad_h)), cy + int((r_clk - 14) * math.sin(rad_h)))], fill=(15, 23, 42, 255), width=5)
            rad_m = math.radians(m_a)
            drw.line([(cx, cy), (cx + int((r_clk - 7) * math.cos(rad_m)), cy + int((r_clk - 7) * math.sin(rad_m)))], fill=(220, 38, 38, 255), width=3)

    badge_txt = f"RELÓGIO NA LINHA {tr+1} • COLUNA {tc+1}!"
    if reveal and t_center:
        cx, cy = t_center
        drw.ellipse((cx - r_clk - 16, cy - r_clk - 16, cx + r_clk + 16, cy + r_clk + 16), outline=(6, 182, 212, 255), width=8)
        drw.ellipse((cx - r_clk - 24, cy - r_clk - 24, cx + r_clk + 24, cy + r_clk + 24), outline=(245, 158, 11, 240), width=4)
        _badge_revelacao(drw, badge_txt)

    pista = f"Na grade de relógios sincronizados da CIA, existe apenas um relógio com o horário incorreto na linha {tr+1}, coluna {tc+1}."
    return img.convert("RGB"), pista, badge_txt, pos_cod


# ------------------------------------------------------------------------------
# 5. ARQUÉTIPO: CÂMERAS CCTV (4 Câmeras com Anomalia Física)
# ------------------------------------------------------------------------------
def _render_cameras_cctv(
    dificuldade: str,
    pos_bloqueadas: list[str],
    reveal: bool = False,
    pos_alvo_fixa: tuple[int, str] | None = None,
) -> tuple[Image.Image, str, str, str]:
    rng = random.SystemRandom()
    if pos_alvo_fixa:
        cam_anomala, pos_cod = pos_alvo_fixa
    else:
        cands = [i + 1 for i in range(4) if f"CAM_{i+1}" not in pos_bloqueadas]
        cam_anomala = rng.choice(cands if cands else [1, 2, 3, 4])
        pos_cod = f"CAM_{cam_anomala}"

    img = Image.new("RGBA", (W, H), (10, 15, 26, 255))
    drw = ImageDraw.Draw(img)

    drw.text((54, 330), "SECURITY CCTV MULTI-FEED // FACILITY 09", font=_font(28, True, mono=True), fill=(244, 63, 94, 255))
    drw.text((54, 370), "MONITORAMENTO INTEGRADO — ENCONTRE A VIOLAÇÃO FÍSICA", font=_font(20, True, mono=True), fill=(148, 163, 184, 230))

    gw, gh = 470, 580
    cams_pos = [
        (1, 54, 430),
        (2, 556, 430),
        (3, 54, 1040),
        (4, 556, 1040),
    ]

    t_box = None
    for cid, x0, y0 in cams_pos:
        x1, y1 = x0 + gw, y0 + gh
        drw.rectangle((x0, y0, x1, y1), fill=(20, 28, 42, 255), outline=(51, 65, 85, 255), width=4)

        drw.ellipse((x0 + 16, y0 + 16, x0 + 32, y0 + 32), fill=(239, 68, 68, 255))
        drw.text((x0 + 40, y0 + 14), f"CAM {cid:02d} • REC", font=_font(18, True, mono=True), fill=(241, 245, 249, 255))

        drw.line([(x0, y1 - 180), (x1, y1 - 180)], fill=(30, 41, 59, 255), width=3)
        drw.polygon([(x0 + gw // 2 - 25, y0 + 70), (x0 + gw // 2 + 25, y0 + 70), (x0 + gw // 2 + 50, y0 + 130), (x0 + gw // 2 - 50, y0 + 130)], fill=(203, 213, 225, 255))
        ox, oy = x0 + gw // 2, y1 - 210
        drw.rectangle((ox - 30, oy - 60, ox + 30, oy), fill=(56, 189, 248, 255))

        if cid == cam_anomala:
            t_box = (x0, y0, x1, y1)
            drw.polygon([(ox - 30, oy), (ox + 30, oy), (ox + 140, oy - 40), (ox + 90, oy - 70)], fill=(10, 15, 24, 230))
        else:
            drw.polygon([(ox - 30, oy), (ox + 30, oy), (ox + 110, oy + 45), (ox + 50, oy + 45)], fill=(10, 15, 24, 230))

        drw.text((x0 + 16, y1 - 36), f"1984-11-04  23:14:{10 + cid*4:02d}", font=_font(16, True, mono=True), fill=(148, 163, 184, 255))

    badge_txt = f"ANOMALIA FÍSICA NA CÂMERA {cam_anomala:02d}!"
    if reveal and t_box:
        drw.rectangle(t_box, outline=(6, 182, 212, 255), width=8)
        _badge_revelacao(drw, badge_txt)

    pista = f"No painel de vigilância de quatro câmeras, a câmera número {cam_anomala:02d} apresenta uma violação das leis da física onde a sombra do objeto está projetada na direção errada da luz."
    return img.convert("RGB"), pista, badge_txt, pos_cod


# ------------------------------------------------------------------------------
# 6. ARQUÉTIPO: CÓDIGO CRIPTOGRÁFICO DE REGRA ESPELHADA
# ------------------------------------------------------------------------------
def _render_codigo_cripto(
    dificuldade: str,
    pos_bloqueadas: list[str],
    reveal: bool = False,
    pos_alvo_fixa: tuple[int, str] | None = None,
) -> tuple[Image.Image, str, str, str]:
    n_linhas = {"normal": 8, "dificil": 9, "extremo": 10, "impossivel": 11}.get(dificuldade, 9)
    rng = random.SystemRandom()

    if pos_alvo_fixa:
        tr, pos_cod = pos_alvo_fixa
    else:
        cands = [r for r in range(n_linhas) if f"L{r+1}" not in pos_bloqueadas]
        tr = rng.choice(cands if cands else list(range(n_linhas)))
        pos_cod = f"L{tr+1}"

    header = "PROJECT STARGATE // CIPHER MIRROR MATRIX"
    sub = "TESTE DE SIMETRIA CRIPTOGRÁFICA — ENCONTRE A QUEBRA DE REGRA"
    img, drw, (gx0, gy0, gx1, gy1) = _base_dossier(header, sub, stamp_txt="TOP SECRET")
    drw.rounded_rectangle((gx0, gy0, gx1, gy1), radius=16, fill=(18, 24, 34, 255), outline=(55, 70, 92, 255), width=4)

    row_h = (gy1 - gy0 - 40) // n_linhas
    f_code = _font(34, True, mono=True)
    t_box = None

    pares_letras = ["A7", "K4", "M9", "R2", "X8", "P3", "B5", "Z1", "W6", "D8", "T5"]

    for r in range(n_linhas):
        ry = gy0 + 20 + r * row_h
        drw.rounded_rectangle((gx0 + 20, ry + 4, gx1 - 20, ry + row_h - 6), radius=8, fill=(24, 32, 46, 255), outline=(45, 58, 80, 255), width=2)

        p1 = pares_letras[r % len(pares_letras)]
        p2 = pares_letras[(r + 2) % len(pares_letras)]

        bloco_esq = f"{p1}-{p2}"
        if r == tr:
            t_box = (gx0 + 20, ry + 4, gx1 - 20, ry + row_h - 6)
            bloco_dir = f"{p2[::-1]}-9Z"
        else:
            bloco_dir = f"{p2[::-1]}-{p1[::-1]}"

        linha_txt = f"[{r+1:02d}]   {bloco_esq}   ◄════►   {bloco_dir}"
        drw.text((gx0 + 60, ry + row_h // 2 - 18), linha_txt, font=f_code, fill=(241, 245, 249, 255))

    badge_txt = f"CIFRA QUEBRADA NA LINHA {tr+1}!"
    if reveal and t_box:
        drw.rounded_rectangle(t_box, radius=10, outline=(6, 182, 212, 255), width=6)
        drw.rounded_rectangle((t_box[0] - 4, t_box[1] - 4, t_box[2] + 4, t_box[3] + 4), radius=12, outline=(245, 158, 11, 255), width=3)
        _badge_revelacao(drw, badge_txt)

    pista = f"Na matriz criptográfica de simetria espelhada, a linha {tr+1} é a única que quebra o código matemático de espelhamento."
    return img.convert("RGB"), pista, badge_txt, pos_cod


# ------------------------------------------------------------------------------
# 7. ARQUÉTIPO: CADEADOS DE SEGURANÇA MONOCROMÁTICOS (SEM cor amarela fácil!)
# ------------------------------------------------------------------------------
def _render_cadeados_biometria(
    dificuldade: str,
    pos_bloqueadas: list[str],
    reveal: bool = False,
    pos_alvo_fixa: tuple[int, int, str] | None = None,
) -> tuple[Image.Image, str, str, str]:
    rows, cols = {"normal": (6, 6), "dificil": (7, 7), "extremo": (8, 8), "impossivel": (8, 8)}.get(dificuldade, (7, 7))

    if pos_alvo_fixa:
        tr, tc, pos_cod = pos_alvo_fixa
    else:
        tr, tc, pos_cod = _sortear_posicao_grade(rows, cols, pos_bloqueadas)

    header = "CIA // MONOCHROME VAULT LOCK MATRIX"
    sub = f"GRADE {rows}x{cols} — IDENTIFIQUE O ÚNICO LACRE DESTRAVADO"
    img, drw, (gx0, gy0, gx1, gy1) = _base_dossier(header, sub)
    drw.rounded_rectangle((gx0, gy0, gx1, gy1), radius=16, fill=(18, 24, 34, 255), outline=(55, 70, 92, 255), width=4)

    cw = (gx1 - gx0 - 24) // cols
    ch = (gy1 - gy0 - 24) // rows
    t_center = None

    for r in range(rows):
        for c in range(cols):
            cx = gx0 + 12 + c * cw + cw // 2
            cy = gy0 + 12 + r * ch + ch // 2

            cor_haste = (203, 213, 225, 255)
            cor_corpo = (100, 116, 139, 255)

            if (r, c) == (tr, tc):
                t_center = (cx, cy)
                drw.arc((cx - 16, cy - 36, cx + 22, cy - 4), 180, 0, fill=cor_haste, width=6)
            else:
                drw.arc((cx - 16, cy - 26, cx + 16, cy + 6), 180, 0, fill=cor_haste, width=6)

            drw.rounded_rectangle((cx - 20, cy - 4, cx + 20, cy + 30), radius=6, fill=cor_corpo, outline=(226, 232, 240, 255), width=1)
            drw.ellipse((cx - 4, cy + 6, cx + 4, cy + 16), fill=(15, 23, 42, 255))

    badge_txt = f"CADEADO ABERTO NA LINHA {tr+1} • COLUNA {tc+1}!"
    if reveal and t_center:
        cx, cy = t_center
        drw.ellipse((cx - 44, cy - 44, cx + 44, cy + 44), outline=(6, 182, 212, 255), width=8)
        drw.ellipse((cx - 52, cy - 52, cx + 52, cy + 52), outline=(245, 158, 11, 240), width=4)
        _badge_revelacao(drw, badge_txt)

    pista = f"Na matriz rigorosamente monocromática de {rows}x{cols} cadeados fechados, existe apenas um único cadeado com a haste destravada na linha {tr+1}, coluna {tc+1}."
    return img.convert("RGB"), pista, badge_txt, pos_cod


# ------------------------------------------------------------------------------
# 8. ARQUÉTIPO: BUNKER 4 PORTAS (Aleatoriedade Real)
# ------------------------------------------------------------------------------
def _render_portas_bunker(
    dificuldade: str,
    pos_bloqueadas: list[str],
    reveal: bool = False,
    pos_alvo_fixa: tuple[int, str] | None = None,
) -> tuple[Image.Image, str, str, str]:
    rng = random.SystemRandom()
    if pos_alvo_fixa:
        porta_certa, pos_cod = pos_alvo_fixa
    else:
        cands = [i + 1 for i in range(4) if f"PORTA_{i+1}" not in pos_bloqueadas]
        porta_certa = rng.choice(cands if cands else [1, 2, 3, 4])
        pos_cod = f"PORTA_{porta_certa}"

    header = "BUNKER AIRLOCK // SECTOR 04 EVACUATION"
    sub = "IDENTIFIQUE A ÚNICA PORTA DE ESCAPE DESTRAVADA"
    img, drw, (gx0, gy0, gx1, gy1) = _base_dossier(header, sub)
    drw.rounded_rectangle((gx0, gy0, gx1, gy1), radius=16, fill=(18, 24, 34, 255), outline=(55, 70, 92, 255), width=4)

    porta_w = 200
    gap = (gx1 - gx0 - 4 * porta_w) // 5
    f_num = _font(72, True)

    t_box = None
    for idx in range(4):
        p_num = idx + 1
        px0 = gx0 + gap + idx * (porta_w + gap)
        py0, py1 = gy0 + 160, gy1 - 120
        drw.rounded_rectangle((px0, py0, px0 + porta_w, py1), radius=12, fill=(42, 54, 74, 255), outline=(148, 163, 184, 255), width=5)
        drw.text((px0 + porta_w // 2 - 20, py0 + 60), str(p_num), font=f_num, fill=(255, 255, 255, 255))

        if p_num == porta_certa:
            t_box = (px0 - 10, py0 - 10, px0 + porta_w + 10, py1 + 10)
            drw.polygon([(px0 + 10, py1), (px0 + porta_w - 10, py1), (px0 + porta_w + 25, py1 + 45), (px0 - 25, py1 + 45)], fill=(250, 204, 21, 190))
            drw.ellipse((px0 + porta_w - 42, (py0 + py1) // 2, px0 + porta_w - 18, (py0 + py1) // 2 + 24), fill=(34, 197, 94, 255))
        else:
            drw.ellipse((px0 + porta_w - 42, (py0 + py1) // 2, px0 + porta_w - 18, (py0 + py1) // 2 + 24), fill=(239, 68, 68, 255))

    badge_txt = f"PORTA {porta_certa} É A ÚNICA SEGURA!"
    if reveal and t_box:
        drw.rounded_rectangle(t_box, radius=16, outline=(6, 182, 212, 255), width=10)
        _badge_revelacao(drw, badge_txt)

    pista = f"A única saída segura do bunker é a porta número {porta_certa}, identificada pelo feixe de iluminação ativo sob a vedação e o indicador biométrico verde."
    return img.convert("RGB"), pista, badge_txt, pos_cod


# ------------------------------------------------------------------------------
# 9. ARQUÉTIPO: ESPELHO / RELÓGIO REFLEXO E ILUSÃO DE ÓTICA
# ------------------------------------------------------------------------------
def _render_relogio_reflexo(
    reveal: bool = False,
    seed_cfg: dict[str, Any] | None = None,
) -> tuple[Image.Image, str, str, str]:
    cfg = seed_cfg or {}
    rng = random.SystemRandom()
    ang_h = cfg.get("ang_h", rng.choice([-150, -120, -90, -60, -30, 30, 60]))
    ang_m = cfg.get("ang_m", rng.choice([0, 45, 90, 135, 180, -45]))
    shadow_invert_dir = cfg.get("shadow_dir", rng.choice([-1, 1]))
    variant_id = cfg.get("variant_id", f"H{ang_h}_M{ang_m}_S{shadow_invert_dir}")

    img = Image.new("RGBA", (W, H), (14, 18, 28, 255))
    drw = ImageDraw.Draw(img)
    for y in range(0, 1280):
        t = y / 1280.0
        drw.line([(0, y), (W, y)], fill=(int(18 + 18 * t), int(24 + 22 * t), int(38 + 26 * t), 255))
    drw.rectangle((0, 1220, W, H), fill=(42, 30, 22, 255))
    drw.line([(0, 1220), (W, 1220)], fill=(90, 68, 48, 255), width=6)

    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    if shadow_invert_dir == -1:
        gd.ellipse((-80, 320, 420, 820), fill=(255, 220, 120, 130))
    else:
        gd.ellipse((W - 420, 320, W + 80, 820), fill=(255, 220, 120, 130))
    glow = glow.filter(ImageFilter.GaussianBlur(70))
    img = Image.alpha_composite(img, glow)
    drw = ImageDraw.Draw(img)

    mx0, my0, mx1, my1 = 520, 440, 1010, 1140
    drw.rounded_rectangle((mx0 - 12, my0 - 12, mx1 + 12, my1 + 12), radius=18, fill=(55, 65, 82, 255), outline=(140, 160, 185, 255), width=4)
    drw.rounded_rectangle((mx0, my0, mx1, my1), radius=12, fill=(28, 42, 62, 255))

    rcx, rcy, rr = 290, 740, 145
    drw.ellipse((rcx - rr, rcy - rr, rcx + rr, rcy + rr), fill=(242, 240, 232, 255), outline=(35, 42, 55, 255), width=12)
    rad_h = math.radians(ang_h)
    rad_m = math.radians(ang_m)
    drw.line([(rcx, rcy), (rcx + int(92 * math.cos(rad_h)), rcy + int(92 * math.sin(rad_h)))], fill=(20, 25, 35, 255), width=9)
    drw.line([(rcx, rcy), (rcx + int(76 * math.cos(rad_m)), rcy + int(76 * math.sin(rad_m)))], fill=(185, 30, 30, 255), width=11)

    mcx, mcy, mrr = 765, 740, 135
    drw.ellipse((mcx - mrr, mcy - mrr, mcx + mrr, mcy + mrr), fill=(200, 218, 232, 255), outline=(65, 85, 110, 255), width=10)
    # Reflexo anômalo invertido no espelho
    rad_mh = math.radians((ang_h + 180) % 360)
    rad_mm = math.radians((ang_m + 180) % 360)
    drw.line([(mcx, mcy), (mcx + int(88 * math.cos(rad_mh)), mcy + int(88 * math.sin(rad_mh)))], fill=(35, 48, 65, 255), width=9)
    drw.line([(mcx, mcy), (mcx + int(72 * math.cos(rad_mm)), mcy + int(72 * math.sin(rad_mm)))], fill=(190, 45, 45, 255), width=11)

    ox, oy = 540, 1340
    if shadow_invert_dir == -1:
        drw.polygon([(ox - 35, oy + 70), (ox + 35, oy + 70), (ox - 290, oy + 135), (ox - 330, oy + 95)], fill=(8, 10, 14, 215))
        sh_box = (195, 1345, 545, 1525)
    else:
        drw.polygon([(ox - 35, oy + 70), (ox + 35, oy + 70), (ox + 290, oy + 135), (ox + 330, oy + 95)], fill=(8, 10, 14, 215))
        sh_box = (535, 1345, 885, 1525)
    drw.rounded_rectangle((ox - 48, oy - 120, ox + 48, oy + 75), radius=14, fill=(175, 185, 200, 255), outline=(240, 245, 255, 255), width=3)

    badge_txt = "REFLEXO E SOMBRA INVERTIDOS!"
    if reveal:
        drw.ellipse((mcx - 165, mcy - 165, mcx + 165, mcy + 165), outline=(6, 182, 212, 255), width=12)
        drw.ellipse(sh_box, outline=(245, 158, 11, 255), width=12)
        _badge_revelacao(drw, badge_txt)

    pista = "O erro escondido na imagem é que o reflexo do relógio no espelho mostra os ponteiros invertidos e a sombra do objeto está apontando para o lado errado da luz."
    return img.convert("RGB"), pista, badge_txt, f"REFLEXO_{variant_id}"


def _render_ilusao_linhas(
    reveal: bool = False,
    seed_cfg: dict[str, Any] | None = None,
) -> tuple[Image.Image, str, str, str]:
    cfg = seed_cfg or {}
    rng = random.SystemRandom()
    header_txt = cfg.get("header", rng.choice([
        "OPTICAL LAB // MULLER-LYER TEST",
        "PERCEPTION UNIT // GEOMETRIC ILLUSION",
        "AIR FORCE OPTICS // PARALLEL CHECK",
        "CIA COGNITIVE LAB // LINE LENGTH TEST",
    ]))
    lbl_pair = cfg.get("labels", rng.choice([
        ("LINHA A", "LINHA B"),
        ("FEIXE 1", "FEIXE 2"),
        ("VETOR X", "VETOR Y"),
        ("TRAÇO ALFA", "TRAÇO BETA"),
    ]))
    x_margin = cfg.get("x_margin", rng.choice([150, 175, 200, 220]))
    y_off_top = cfg.get("y_off_top", rng.choice([250, 285, 315]))
    y_gap = cfg.get("y_gap", rng.choice([310, 340, 370]))
    swap_arrows = cfg.get("swap_arrows", rng.choice([False, True]))
    cor1 = cfg.get("cor1", rng.choice([(245, 158, 11, 255), (239, 68, 68, 255), (168, 85, 247, 255)]))
    cor2 = cfg.get("cor2", rng.choice([(6, 182, 212, 255), (34, 197, 94, 255), (56, 189, 248, 255)]))
    variant_id = cfg.get("variant_id", f"M{x_margin}_G{y_gap}_S{int(swap_arrows)}_{lbl_pair[0].replace(' ', '')}")

    img, drw, (gx0, gy0, gx1, gy1) = _base_dossier(header_txt, "QUAL LINHA É FISICAMENTE MAIOR?")
    drw.rounded_rectangle((gx0, gy0, gx1, gy1), radius=16, fill=(18, 24, 34, 255), outline=(55, 70, 92, 255), width=4)
    x_a, x_b = gx0 + x_margin, gx1 - x_margin
    y_top = gy0 + y_off_top
    y_bot = y_top + y_gap

    dir_top = -1 if swap_arrows else 1
    dir_bot = -dir_top

    drw.line([(x_a, y_top), (x_b, y_top)], fill=(255, 255, 255, 255), width=14)
    drw.line([(x_a, y_top), (x_a + 65 * dir_top, y_top - 55)], fill=cor1, width=10)
    drw.line([(x_a, y_top), (x_a + 65 * dir_top, y_top + 55)], fill=cor1, width=10)
    drw.line([(x_b, y_top), (x_b - 65 * dir_top, y_top - 55)], fill=cor1, width=10)
    drw.line([(x_b, y_top), (x_b - 65 * dir_top, y_top + 55)], fill=cor1, width=10)
    drw.text((W // 2 - 70, y_top - 105), lbl_pair[0], font=_font(30, True), fill=cor1)

    drw.line([(x_a, y_bot), (x_b, y_bot)], fill=(255, 255, 255, 255), width=14)
    drw.line([(x_a, y_bot), (x_a + 65 * dir_bot, y_bot - 55)], fill=cor2, width=10)
    drw.line([(x_a, y_bot), (x_a + 65 * dir_bot, y_bot + 55)], fill=cor2, width=10)
    drw.line([(x_b, y_bot), (x_b - 65 * dir_bot, y_bot - 55)], fill=cor2, width=10)
    drw.line([(x_b, y_bot), (x_b - 65 * dir_bot, y_bot + 55)], fill=cor2, width=10)
    drw.text((W // 2 - 70, y_bot - 105), lbl_pair[1], font=_font(30, True), fill=cor2)

    badge_txt = "TAMANHO 100% IDÊNTICO!"
    if reveal:
        for yy in range(y_top - 40, y_bot + 50, 28):
            drw.line([(x_a, yy), (x_a, yy + 14)], fill=(34, 211, 238, 255), width=6)
            drw.line([(x_b, yy), (x_b, yy + 14)], fill=(34, 211, 238, 255), width=6)
        _badge_revelacao(drw, badge_txt)

    pista = f"As duas linhas horizontais ({lbl_pair[0]} e {lbl_pair[1]}) têm exatamente o mesmo comprimento e o cérebro só enxerga diferença por causa da ilusão de ótica das setas nas pontas."
    return img.convert("RGB"), pista, badge_txt, f"MULLER_{variant_id}"


def _carregar_historico_enigmas(canal_id: str) -> list[dict[str, Any]]:
    cid = re.sub(r"[^a-zA-Z0-9_-]", "", str(canal_id or "default")) or "default"
    p = CONTENT_DIR / f"historico-enigmas-{cid}.json"
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return data
        except Exception:
            pass
    return []


def _registrar_enigma_historico(canal_id: str, entry: dict[str, Any]) -> None:
    cid = re.sub(r"[^a-zA-Z0-9_-]", "", str(canal_id or "default")) or "default"
    CONTENT_DIR.mkdir(parents=True, exist_ok=True)
    p = CONTENT_DIR / f"historico-enigmas-{cid}.json"
    hist = _carregar_historico_enigmas(cid)
    hist.append(entry)
    p.write_text(json.dumps(hist[-200:], ensure_ascii=False, indent=2), encoding="utf-8")


# ------------------------------------------------------------------------------
# ORQUESTRADOR PRINCIPAL COM RESOLUÇÃO DE DIFICULDADE E ANTI-REPETIÇÃO
# ------------------------------------------------------------------------------
def preparar_enigma_para_tema(
    termo: str,
    pasta_saida: Path | str,
    tipo_forcado: str | None = None,
    dificuldade_forcada: str | None = None,
    canal_id: str | None = None,
    registrar_aprendizado: bool = True,
) -> dict[str, Any] | None:
    """
    Gera o par de imagens (enigma_teste_tema.png, enigma_revelacao_tema.png) em 1080x1920
    com anti-repetição ativa e escalonamento de dificuldade.
    """
    if not tipo_forcado and not eh_tema_teste_visual(termo):
        return None

    p_saida = Path(pasta_saida)
    p_saida.mkdir(parents=True, exist_ok=True)
    p_teste = p_saida / "enigma_teste_tema.png"
    p_rev = p_saida / "enigma_revelacao_tema.png"

    cid = (canal_id or os.environ.get("VIDEO_MAKER_CHANNEL") or "jhonatansatiro1").strip()
    historico_en = _carregar_historico_enigmas(cid)
    tipos_recentes: list[str] = [str(h.get("enigma_tipo")) for h in historico_en[-10:] if h.get("enigma_tipo")]
    pos_bloqueadas: list[str] = [str(h.get("enigma_pos")) for h in historico_en[-20:] if h.get("enigma_pos")]
    hashes_usados: set[str] = {str(h.get("hash_img")) for h in historico_en if h.get("hash_img")}
    dif_sugerida = "extremo"

    env_dif = os.environ.get("VIDEO_MAKER_ENIGMA_DIFICULDADE", "").strip().lower()
    dif_ativa = dificuldade_forcada or env_dif or dif_sugerida
    if dif_ativa not in ("normal", "dificil", "extremo", "impossivel"):
        dif_ativa = "extremo"

    env_tipo = os.environ.get("VIDEO_MAKER_ENIGMA_TIPO", "").strip().lower()
    tipo_ativo = tipo_forcado or env_tipo or "auto"
    t_low = str(termo or "").lower()

    if tipo_ativo == "auto":
        if any(k in t_low for k in ("espelho", "sombra", "reflexo")):
            tipo_ativo = "relogio_reflexo"
        elif any(k in t_low for k in ("ilusão", "ilusao", "linhas", "laser", "feixe", "paralelo")):
            tipo_ativo = "ilusao_linhas"
        elif cid != "jhonatansatiro1" and any(k in t_low for k in ("radar", "satélite", "satelite", "vetor")):
            tipo_ativo = "radar_tatico"
        elif any(k in t_low for k in ("câmera", "camera", "cctv", "vigilância", "vigilancia")):
            tipo_ativo = "cameras_cctv"
        elif any(k in t_low for k in ("dossiê", "dossie", "planilha", "tabela", "ficha", "orçamento", "gasto")):
            tipo_ativo = "dossie_erro_logico"
        elif any(k in t_low for k in ("código", "codigo", "criptograf", "cifra")):
            tipo_ativo = "codigo_cripto"
        elif any(k in t_low for k in ("relógios", "relogios", "sincroniz")):
            tipo_ativo = "grade_relogios"
        elif any(k in t_low for k in ("cadeado", "lacre")):
            tipo_ativo = "cadeados_biometria"
        elif any(k in t_low for k in ("porta", "bunker", "escape")):
            tipo_ativo = "portas_bunker"
        elif any(k in t_low for k in ("letra", "número", "numero", "matriz", "stargate", "7 invertido")):
            tipo_ativo = "matriz_confusao"
        else:
            pool_rotacao = [
                "dossie_erro_logico",
                "grade_relogios",
                "cameras_cctv",
                "codigo_cripto",
                "matriz_confusao",
                "cadeados_biometria",
                "portas_bunker",
                "relogio_reflexo",
                "ilusao_linhas",
            ]
            if cid != "jhonatansatiro1":
                pool_rotacao.append("radar_tatico")
            tipos_ja_usados_all = {str(h.get("enigma_tipo")) for h in historico_en if h.get("enigma_tipo")}
            cands_tipo = [t for t in pool_rotacao if t not in tipos_ja_usados_all]
            if not cands_tipo:
                cands_tipo = [t for t in pool_rotacao if t not in tipos_recentes[:4]]
            tipo_ativo = random.SystemRandom().choice(cands_tipo if cands_tipo else pool_rotacao)

    pos_cod_usado = ""
    badge_txt_usado = ""
    pista_exata = ""
    img_hash = ""
    im_t = None
    im_r = None
    rng_loop = random.SystemRandom()

    for _tentativa in range(5):
        if tipo_ativo == "radar_tatico":
            n_alvos = {"normal": 22, "dificil": 30, "extremo": 38, "impossivel": 46}.get(dif_ativa, 32)
            idx_alvo = rng_loop.choice([i for i in range(n_alvos) if f"ALVO_{i+1}" not in pos_bloqueadas] or list(range(n_alvos)))
            ang_alvo = rng_loop.choice([45, 90, 135, 180, 225, 270, 315])
            pos_fixa_r = (idx_alvo, ang_alvo, f"ALVO_{idx_alvo+1}")
            im_t, _, _, _ = _render_radar_tatico(dif_ativa, pos_bloqueadas, reveal=False, pos_alvo_fixa=pos_fixa_r)
            im_r, pista_exata, badge_txt_usado, pos_cod_usado = _render_radar_tatico(dif_ativa, pos_bloqueadas, reveal=True, pos_alvo_fixa=pos_fixa_r)

        elif tipo_ativo == "dossie_erro_logico":
            n_lin = {"normal": 8, "dificil": 10, "extremo": 11, "impossivel": 12}.get(dif_ativa, 10)
            cands_l = [r for r in range(n_lin) if f"L{r+1}" not in pos_bloqueadas]
            tr_fixo = rng_loop.choice(cands_l if cands_l else list(range(n_lin)))
            pos_fixa_d = (tr_fixo, f"L{tr_fixo+1}")
            im_t, _, _, _ = _render_dossie_erro_logico(dif_ativa, pos_bloqueadas, reveal=False, pos_alvo_fixa=pos_fixa_d)
            im_r, pista_exata, badge_txt_usado, pos_cod_usado = _render_dossie_erro_logico(dif_ativa, pos_bloqueadas, reveal=True, pos_alvo_fixa=pos_fixa_d)

        elif tipo_ativo == "grade_relogios":
            rows, cols = {"normal": (4, 5), "dificil": (5, 5), "extremo": (6, 5), "impossivel": (6, 6)}.get(dif_ativa, (5, 5))
            pos_clk = _sortear_posicao_grade(rows, cols, pos_bloqueadas)
            im_t, _, _, _ = _render_grade_relogios(dif_ativa, pos_bloqueadas, reveal=False, pos_alvo_fixa=pos_clk)
            im_r, pista_exata, badge_txt_usado, pos_cod_usado = _render_grade_relogios(dif_ativa, pos_bloqueadas, reveal=True, pos_alvo_fixa=pos_clk)

        elif tipo_ativo == "cameras_cctv":
            cands_c = [i + 1 for i in range(4) if f"CAM_{i+1}" not in pos_bloqueadas]
            cam_f = rng_loop.choice(cands_c if cands_c else [1, 2, 3, 4])
            pos_fixa_c = (cam_f, f"CAM_{cam_f}")
            im_t, _, _, _ = _render_cameras_cctv(dif_ativa, pos_bloqueadas, reveal=False, pos_alvo_fixa=pos_fixa_c)
            im_r, pista_exata, badge_txt_usado, pos_cod_usado = _render_cameras_cctv(dif_ativa, pos_bloqueadas, reveal=True, pos_alvo_fixa=pos_fixa_c)

        elif tipo_ativo == "codigo_cripto":
            n_lin_c = {"normal": 8, "dificil": 9, "extremo": 10, "impossivel": 11}.get(dif_ativa, 9)
            cands_cc = [r for r in range(n_lin_c) if f"L{r+1}" not in pos_bloqueadas]
            tr_c = rng_loop.choice(cands_cc if cands_cc else list(range(n_lin_c)))
            pos_fixa_cr = (tr_c, f"L{tr_c+1}")
            im_t, _, _, _ = _render_codigo_cripto(dif_ativa, pos_bloqueadas, reveal=False, pos_alvo_fixa=pos_fixa_cr)
            im_r, pista_exata, badge_txt_usado, pos_cod_usado = _render_codigo_cripto(dif_ativa, pos_bloqueadas, reveal=True, pos_alvo_fixa=pos_fixa_cr)

        elif tipo_ativo == "cadeados_biometria":
            rows, cols = {"normal": (6, 6), "dificil": (7, 7), "extremo": (8, 8), "impossivel": (8, 8)}.get(dif_ativa, (7, 7))
            pos_cad = _sortear_posicao_grade(rows, cols, pos_bloqueadas)
            im_t, _, _, _ = _render_cadeados_biometria(dif_ativa, pos_bloqueadas, reveal=False, pos_alvo_fixa=pos_cad)
            im_r, pista_exata, badge_txt_usado, pos_cod_usado = _render_cadeados_biometria(dif_ativa, pos_bloqueadas, reveal=True, pos_alvo_fixa=pos_cad)

        elif tipo_ativo == "portas_bunker":
            cands_p = [i + 1 for i in range(4) if f"PORTA_{i+1}" not in pos_bloqueadas]
            p_certa = rng_loop.choice(cands_p if cands_p else [1, 2, 3, 4])
            pos_fixa_p = (p_certa, f"PORTA_{p_certa}")
            im_t, _, _, _ = _render_portas_bunker(dif_ativa, pos_bloqueadas, reveal=False, pos_alvo_fixa=pos_fixa_p)
            im_r, pista_exata, badge_txt_usado, pos_cod_usado = _render_portas_bunker(dif_ativa, pos_bloqueadas, reveal=True, pos_alvo_fixa=pos_fixa_p)

        elif tipo_ativo == "relogio_reflexo":
            ang_h_cfg = rng_loop.choice([-150, -120, -90, -60, -30, 30, 60])
            ang_m_cfg = rng_loop.choice([0, 45, 90, 135, 180, -45])
            sh_dir_cfg = rng_loop.choice([-1, 1])
            seed_ref = {
                "ang_h": ang_h_cfg,
                "ang_m": ang_m_cfg,
                "shadow_dir": sh_dir_cfg,
                "variant_id": f"H{ang_h_cfg}_M{ang_m_cfg}_S{sh_dir_cfg}",
            }
            im_t, _, _, _ = _render_relogio_reflexo(reveal=False, seed_cfg=seed_ref)
            im_r, pista_exata, badge_txt_usado, pos_cod_usado = _render_relogio_reflexo(reveal=True, seed_cfg=seed_ref)

        elif tipo_ativo == "ilusao_linhas":
            lbl_cfg = rng_loop.choice([("LINHA A", "LINHA B"), ("FEIXE 1", "FEIXE 2"), ("VETOR X", "VETOR Y"), ("TRAÇO ALFA", "TRAÇO BETA")])
            xm_cfg = rng_loop.choice([150, 175, 200, 220])
            yt_cfg = rng_loop.choice([250, 285, 315])
            yg_cfg = rng_loop.choice([310, 340, 370])
            sw_cfg = rng_loop.choice([False, True])
            c1_cfg = rng_loop.choice([(245, 158, 11, 255), (239, 68, 68, 255), (168, 85, 247, 255)])
            c2_cfg = rng_loop.choice([(6, 182, 212, 255), (34, 197, 94, 255), (56, 189, 248, 255)])
            hdr_cfg = rng_loop.choice([
                "OPTICAL LAB // MULLER-LYER TEST",
                "PERCEPTION UNIT // GEOMETRIC ILLUSION",
                "AIR FORCE OPTICS // PARALLEL CHECK",
                "CIA COGNITIVE LAB // LINE LENGTH TEST",
            ])
            seed_ilu = {
                "header": hdr_cfg,
                "labels": lbl_cfg,
                "x_margin": xm_cfg,
                "y_off_top": yt_cfg,
                "y_gap": yg_cfg,
                "swap_arrows": sw_cfg,
                "cor1": c1_cfg,
                "cor2": c2_cfg,
                "variant_id": f"M{xm_cfg}_G{yg_cfg}_S{int(sw_cfg)}_{lbl_cfg[0].replace(' ', '')}",
            }
            im_t, _, _, _ = _render_ilusao_linhas(reveal=False, seed_cfg=seed_ilu)
            im_r, pista_exata, badge_txt_usado, pos_cod_usado = _render_ilusao_linhas(reveal=True, seed_cfg=seed_ilu)

        else:
            rows, cols = {"normal": (7, 7), "dificil": (8, 8), "extremo": (9, 9), "impossivel": (10, 9)}.get(dif_ativa, (8, 8))
            pos_mat = _sortear_posicao_grade(rows, cols, pos_bloqueadas)
            par_custom = None
            if "7" in t_low or "stargate" in t_low:
                par_custom = ("7", "7", 180)
            elif "letra" in t_low or "letra o" in t_low:
                par_custom = ("O", "Q", 0)

            im_t, _, _, _ = _render_matriz_confusao(dif_ativa, pos_bloqueadas, par_forçado=par_custom, reveal=False, pos_alvo_fixa=pos_mat)
            im_r, pista_exata, badge_txt_usado, pos_cod_usado = _render_matriz_confusao(dif_ativa, pos_bloqueadas, par_forçado=par_custom, reveal=True, pos_alvo_fixa=pos_mat)

        img_hash = hashlib.md5(im_t.tobytes()).hexdigest()
        if img_hash not in hashes_usados:
            break
        if pos_cod_usado:
            pos_bloqueadas.append(pos_cod_usado)

    im_t.save(p_teste, quality=96)
    im_r.save(p_rev, quality=96)

    if registrar_aprendizado:
        _registrar_enigma_historico(cid, {
            "enigma_tipo": tipo_ativo,
            "enigma_pos": pos_cod_usado,
            "tema": termo,
            "hash_img": img_hash,
            "criado_em": datetime.now().isoformat(timespec="seconds"),
        })

    res_info = {
        "enigma_img": str(p_teste),
        "reveal_img": str(p_rev),
        "pista_exata": pista_exata,
        "enigma_tipo": tipo_ativo,
        "enigma_pos": pos_cod_usado,
        "enigma_dificuldade": dif_ativa,
        "badge_txt": badge_txt_usado,
        "hash_img": img_hash,
    }

    return res_info
