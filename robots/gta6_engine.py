#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==============================================================================
   MOTOR ISOLADO — CANAL DOSSIÊS GTA 6 (@dossiesgta6)
==============================================================================
Módulo 100% isolado para as particularidades exclusivas do canal `dossies-gta-6`
sem alterar absolutamente nada nos demais canais do sistema:
  1. Filtro estrito 100% GTA 6 (bloqueia GTA 5, San Andreas, GTA 4, FiveM, mods)
  2. Mix exclusivo: ~70% Vídeos reais de GTA 6 (Trailers, Gameplay, X/Twitter)
     + ~20% Imagens GTA 6 + ~10% Cards/Provas sociais
  3. Mapeamento semântico fala -> clipe GTA 6 real (polícia, Lucia/Jason,
     Vice City, pântanos de Leonida, física, NPCs, redes sociais)
  4. Descoberta de vídeos de GTA 6 no X (Twitter) via yt-dlp + fallback YouTube
  5. HUD cinematográfico de Estrelas de Procurado (★★★★★) + pulso de sirene
     nas cenas de polícia/perseguição/assalto/crime
  6. Pacote de SFX procedurais estilo GTA 6 (`assets/sfx_gta6/*.wav`)
  7. Motor Global Multi-Idioma: gera `captions_<lang>.srt` + `youtube-localizations.json`
     em 10+ idiomas automaticamente para alcance mundial no YouTube
==============================================================================
"""
from __future__ import annotations

import concurrent.futures
import json
import math
import os
import re
import struct
import urllib.parse
import urllib.request
import wave
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SFX_GTA6_DIR = ROOT_DIR / "assets" / "sfx_gta6"

IDIOMAS_GLOBAIS_GTA6 = [
    "en-US", "es-ES", "fr-FR", "de-DE", "it-IT",
    "ja-JP", "ko-KR", "ru-RU", "hi-IN", "ar-SA",
]

# Blacklist rigorosa contra versões antigas do GTA / mods falsos / vídeos de comentário com facecam ou jogos aleatórios
_RE_OLD_GTA = re.compile(
    r"\b(gta\s*5|gta\s*v\b|gtav|san\s+andreas|gta\s*sa\b|gta\s*4|gta\s*iv\b|gta\s*3|gta\s*iii|"
    r"vice\s+city\s+(2002|definitive|remaster)|fivem|lspdfr|mod\s+menu|gta\s+online\s+20[12][0-4]|"
    r"unreal\s+engine\s+5|fan\s*made|concept\s+trailer|minecraft|roblox|fortnite|nba\s*2k|table\s+tennis|"
    r"before\s+you\s+buy|overanalyzing|developer'?s?\s+reaction|i\s+stole|i\s+flew|i\s+explored|"
    r"can\s+he\s+escape|99%|arthur\s+morgan|red\s+dead|facecam|stream\s+highlights|mod\s+showcase)\b",
    re.IGNORECASE,
)

# Blacklist rigorosa de segurança YouTube (ZERO nudez, biquíni, boate, twerk, strip club, gore ou cenas +18)
_RE_NSFW_GTA6 = re.compile(
    r"(?:\b(?:nude|nudity|naked|nsfw|porn|xxx|sexy|sex|erotic|explicit|onlyfans|"
    r"stripper|strip\s*club|stripclub|nightclub|pole\s*dance|lap\s*dance|brothel|"
    r"bikini|swimsuit|swimwear|lingerie|underwear|panties|thong|topless|cleavage|boobs|booty|"
    r"twerk|twerking|mud\s*girl|mud\s*club|beach\s*girl|beach\s*babe|hot\s*girl|jiggle\s*physics|"
    r"romance\s*scene|bed\s*scene|kissing|hot\s*coffee|lucia\s*bikini|lucia\s*hot|lucia\s*sexy|"
    r"nudez|biqu[ií]ni|pelad[oa]|boate|sensual|gore|bloodbath|brutal\s*kill)\b|(?<!\d)18\+(?!\d))",
    re.IGNORECASE,
)

# Sinais positivos obrigatórios de GTA 6 real
_RE_GTA6_OK = re.compile(
    r"\b(gta\s*6|gta\s*vi\b|gtavi|grand\s+theft\s+auto\s*(6|vi\b)|leonida|lucia|jason|"
    r"grassrivers|port\s+gellhorn|rockstar\s+games\s+trailer)\b",
    re.IGNORECASE,
)

# Palavras que ativam o HUD de Estrelas de Procurado (★★★★★) + pulso de sirene
_RE_POLICIA_GTA6 = re.compile(
    r"\b(pol[ií]cia|procurad[oa]|persegui[cç][aã]o|estrelas?|assalt[oa]|crime|fuga|"
    r"pris[aã]o|viatura|swat|tiroteio|gangue|cartel|bandid|roub[oa]|delegacia|"
    r"police|wanted|chase|heist|robbery|arrest|stars)\b",
    re.IGNORECASE,
)
_RE_ACAO_GTA6 = re.compile(
    r"\b(velocidade|turbo|corrida|persegui|explos|segredo|vazament|caos|n[ií]vel|"
    r"procurado|wanted|heist|chase|adrenalina|insan[oa]|blindad|fuga|tiro|"
    r"pol[ií]cia|crime|roubo|assalto)\b",
    re.IGNORECASE,
)


def eh_canal_gta6(canal_id: str | None = None) -> bool:
    cid = str(canal_id or os.environ.get("VIDEO_MAKER_CHANNEL") or "").strip().lower()
    return cid == "dossies-gta-6" or "dossies-gta" in cid


def eh_midia_estritamente_gta6(titulo: str, url: str = "") -> bool:
    """Garante 100% foco em GTA 6 + segurança estrita YouTube (zero GTA 5/mods e zero nudez/biquíni/boate)."""
    blob = f"{titulo or ''} {url or ''}".strip()
    if not blob:
        return False
    if _RE_OLD_GTA.search(blob):
        return False
    if _RE_NSFW_GTA6.search(blob):
        return False
    return bool(_RE_GTA6_OK.search(blob))


# Banco diversificado de consultas 100% seguras para YouTube (puro visual cinematográfico/gameplay sem facecam, sem biquíni/boate/twerk!)
_POOL_QUERIES_SEGURAS_GTA6: list[tuple[str, str, int]] = [
    ("skyline", "GTA 6 Vice City skyline sunset aerial cinematic 4K no commentary", 8),
    ("trailer2", "Grand Theft Auto VI Trailer 2 official Rockstar Games 4K", 12),
    ("policia", "GTA 6 police chase patrol cars highway no commentary 4K", 56),
    ("carros", "GTA 6 cars driving street highway Vice City 4K no commentary", 62),
    ("mapa", "GTA 6 Leonida Vice City map locations cinematic tour 4K", 18),
    ("fisica", "GTA 6 graphics water weather clouds cinematic showcase 4K", 22),
    ("pantano", "GTA 6 Grassrivers Everglades airboat swamp showcase 4K", 10),
    ("npcs", "GTA 6 Vice City street traffic pedestrians cinematic 4K", 28),
    ("lucia_jason", "GTA 6 Lucia Jason car getaway official trailer 4K", 68),
    ("neon", "GTA 6 Vice City night neon streets cars driving 4K", 14),
    ("veiculos", "GTA 6 helicopters boats planes vehicles cinematic 4K", 24),
    ("port_gellhorn", "GTA 6 Port Gellhorn highway bridge Leonida Keys 4K", 16),
    ("rockstar_t2", "GTA 6 Trailer 2 scenes cars city night 4K 60fps", 42),
    ("interiores", "GTA 6 Vice City buildings stores interiors showcase 4K", 26),
    ("trailer1_safe", "Grand Theft Auto VI Trailer 1 Rockstar Games opening cityscape", 4),
    ("nextgen_ps5", "GTA 6 PS5 Pro 4K 60fps graphics lighting showcase no commentary", 36),
]


def construir_query_cena_gta6(texto_cena: str) -> tuple[str, int]:
    """
    Mapeia o que o narrador está falando para uma busca cirúrgica 100% SEGURA de vídeo real de GTA 6
    (evitando completamente segundos 21..50 do Trailer 1 — praia/biquíni/boate/twerk).
    """
    low = (texto_cena or "").lower()
    if _RE_POLICIA_GTA6.search(low):
        return "GTA 6 police chase patrol cars Vice City Leonida", 56
    if any(k in low for k in ("lucia", "jason", "casal", "história", "protagonista", "prisão", "tornozeleira")):
        return "GTA 6 Lucia Jason driving heist car getaway official trailer", 68
    if any(k in low for k in ("pântano", "jacaré", "everglades", "grassrivers", "selvagem", "animais", "barco")):
        return "GTA 6 Grassrivers swamp Everglades airboat wildlife Leonida", 10
    if any(k in low for k in ("npc", "multidão", "memória", "rotina", "inteligência artificial", "ia", "patente")):
        return "GTA 6 AI NPC system Rockstar patent city traffic details", 28
    if any(k in low for k in ("carro", "corrida", "drift", "moto", "tuning", "porta-malas", "veículo")):
        return "GTA 6 cars muscle drift street racing Vice City highway", 62
    if any(k in low for k in ("mapa", "ilha", "leonida keys", "port gellhorn", "tamanho", "distrito")):
        return "GTA 6 map size comparison Leonida Vice City aerial analysis", 18
    if any(k in low for k in ("cidade", "skyline", "noite", "neon", "prédio", "interior")):
        return "GTA 6 Vice City night neon streets buildings reflection 4K", 14
    if any(k in low for k in ("física", "água", "furacão", "clima", "rage", "gráfico", "iluminação")):
        return "GTA 6 RAGE 9 engine graphics water weather physics breakdown", 22
    return "GTA 6 Trailer 2 official Rockstar Games Vice City 4K", 12


def construir_queries_diversas_gta6(textos_blocos: list[str], termo: str = "", n_alvo: int = 12) -> list[tuple[int, str, int]]:
    """
    Monta uma fila altamente DIVERSIFICADA de `(bloco_idx, query_segura, offset_s)` para `dossies-gta-6`,
    garantindo que cada bloco busque um vídeo diferente (sem repetir o mesmo Trailer 1 em várias cenas!)
    e evitando 100% qualquer cena sugestiva, biquíni ou boate.
    """
    alvos: list[tuple[int, str, int]] = []
    queries_usadas: set[str] = set()
    n_blocos = max(1, len(textos_blocos or []))

    # 1) Primeiro mapeia cada bloco da fala para uma query distinta e contextualmente casada
    pool_idx = 0
    for bi, txt in enumerate(textos_blocos or []):
        if bi == n_blocos - 1 and n_blocos > 2:
            continue  # reserva o último bloco (CTA) para foto/finalização limpa
        q_c, ss_c = construir_query_cena_gta6(txt)
        if q_c.lower() in queries_usadas:
            # Gira para outra consulta segura distinta do banco para nunca buscar o mesmo vídeo duas vezes!
            for _ in range(len(_POOL_QUERIES_SEGURAS_GTA6)):
                _, q_alt, ss_alt = _POOL_QUERIES_SEGURAS_GTA6[pool_idx % len(_POOL_QUERIES_SEGURAS_GTA6)]
                pool_idx += 1
                if q_alt.lower() not in queries_usadas:
                    q_c, ss_c = q_alt, ss_alt
                    break
        queries_usadas.add(q_c.lower())
        alvos.append((bi, q_c, ss_c))

    # 2) Completa até `n_alvo` com consultas extras variadas de vídeos diferentes para ter folga de sobra
    #    mesmo se o filtro anti-NSFW descartar algum vídeo!
    extra_bi = 0
    for _, q_p, ss_p in _POOL_QUERIES_SEGURAS_GTA6:
        if len(alvos) >= max(n_alvo, 12):
            break
        if q_p.lower() not in queries_usadas:
            queries_usadas.add(q_p.lower())
            b_dest = extra_bi % max(1, n_blocos - 1) if n_blocos > 1 else 0
            alvos.append((b_dest, q_p, ss_p))
            extra_bi += 1
    return alvos


def buscar_urls_video_x_gta6(query: str, max_urls: int = 4) -> list[str]:
    """
    Descobre posts reais com vídeo SEGURO de GTA 6 no X (Twitter) via DuckDuckGo HTML
    para posterior extração limpa via yt-dlp.
    """
    urls: list[str] = []
    try:
        q_ddg = f'site:x.com/i/status OR site:x.com "GTA 6" {query} -bikini -strip -twerk -nsfw -nude'
        req = urllib.request.Request(
            "https://html.duckduckgo.com/html/?q=" + urllib.parse.quote_plus(q_ddg),
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
        )
        with urllib.request.urlopen(req, timeout=7) as resp:
            html = resp.read().decode("utf-8", errors="ignore")
        for m in re.finditer(r"https?://(?:x\.com|twitter\.com)/[A-Za-z0-9_]+/status/\d+", html):
            u = m.group(0).replace("twitter.com", "x.com")
            if u not in urls and not _RE_NSFW_GTA6.search(u):
                urls.append(u)
            if len(urls) >= max_urls:
                break
    except Exception:
        pass
    return urls


def garantir_gta6_na_manchete(headline: str) -> str:
    """Garante que toda thumbnail do canal Dossiês GTA 6 destaque explicitamente 'GTA 6'."""
    h = str(headline or "").strip()
    if not h:
        return "GTA 6|SEGREDO REVELADO"
    if re.search(r"\bgta\s*(6|vi)\b", h, flags=re.I):
        return h
    if "|" in h:
        p1, p2 = h.split("|", 1)
        return f"GTA 6: {p1.strip()}|{p2.strip()}"
    return f"GTA 6|{h}"


_RE_DINHEIRO_GTA6 = re.compile(
    r"\b(dinheiro|bilh[õo]es|milh[õo]es|custo|economia|cripto|assalto|roubo|banco|fortuna|lucro|pre[çc]o|d[óo]lar)\b",
    re.IGNORECASE,
)
_RE_CELULAR_GTA6 = re.compile(
    r"\b(celular|rede\s+social|redes\s+sociais|vazamento|vazou|v[ií]deo\s+viral|tiktok|mensagem|notifica[çc][aã]o)\b",
    re.IGNORECASE,
)
_RE_ARMAS_GTA6 = re.compile(
    r"\b(arma|armas|tiroteio|combate|porta-malas|invent[áa]rio|rifle|pistola|muni[çc][aã]o|blindado)\b",
    re.IGNORECASE,
)
_RE_RADIO_GTA6 = re.compile(
    r"\b(r[áa]dio|trilha\s+sonora|m[úu]sica|esta[çc][ãa]o|carro|carros|drift|noite|festa|vice\s+fm)\b",
    re.IGNORECASE,
)


def _distrito_leonida_para_fala(texto_cena: str) -> str:
    low = (texto_cena or "").lower()
    if any(k in low for k in ("pântano", "jacaré", "grassrivers", "everglades", "selvagem", "barco")):
        return "GRASSRIVERS // LEONIDA"
    if any(k in low for k in ("praia", "npc", "multidão", "festa", "verão")):
        return "VICE BEACH // LEONIDA"
    if any(k in low for k in ("prisão", "lucia", "tornozeleira", "delegacia", "cadeia")):
        return "LEONIDA CORRECTIONS"
    if any(k in low for k in ("ilha", "oceano", "mar", "triângulo", "keys")):
        return "LEONIDA KEYS"
    if any(k in low for k in ("porto", "gangue", "cartel", "subúrbio")):
        return "PORT GELLHORN"
    return "VICE CITY // LEONIDA"


# Estado cumulativo de estrelas de procurado durante a renderização de um vídeo GTA 6
# (começa em 0/6 e vai preenchendo 1 a 1 de forma fixa conforme a narração cita roubo/polícia/crime/fuga!)
_GTA6_STAR_TRACK: dict[str, object] = {
    "estrelas": 0,
    "ultimo_t": -999.0,
    "ultimo_ganho_t": -999.0,
    "ultima_cena": "",
}


# ==============================================================================
# HUD IMERSIVO GTA 6: RADAR VICE CITY + BARRAS VIDA/COLETE + DISTRITO +
# 6 ESTRELAS FIXAS PROGRESSIVAS (☆☆☆☆☆☆ -> ★★★★★★) ACIMA DO AVATAR + CASH
# ==============================================================================
_SOLID_PATCH_CACHE: dict[tuple, object] = {}


def _blend_rect_roi(img, x1: int, y1: int, x2: int, y2: int, bgr: tuple[int, int, int], alpha: float) -> None:
    """Mistura cor sólida apenas no retângulo ROI usando C++ SIMD (cv2.addWeighted sem copiar o frame inteiro)."""
    import cv2 as _cv2
    import numpy as _np
    h, w = img.shape[:2]
    rx1, ry1 = max(0, int(x1)), max(0, int(y1))
    rx2, ry2 = min(w, int(x2)), min(h, int(y2))
    rw, rh = rx2 - rx1, ry2 - ry1
    if rw <= 0 or rh <= 0:
        return
    a = max(0.0, min(1.0, float(alpha)))
    col = (int(bgr[0]), int(bgr[1]), int(bgr[2]))
    ck = (rh, rw, col)
    patch = _SOLID_PATCH_CACHE.get(ck)
    if patch is None:
        patch = _np.empty((rh, rw, 3), dtype=_np.uint8)
        patch[:] = col
        if len(_SOLID_PATCH_CACHE) >= 32:
            _SOLID_PATCH_CACHE.clear()
        _SOLID_PATCH_CACHE[ck] = patch
    roi = img[ry1:ry2, rx1:rx2]
    _cv2.addWeighted(patch, a, roi, 1.0 - a, 0.0, dst=roi)


def _poly_estrela(cx: float, cy: float, r_ext: float, off_y: float = 0.0):
    import numpy as _np
    pts = []
    for k in range(10):
        ang = math.radians(-90 + k * 36)
        r_use = r_ext if k % 2 == 0 else r_ext * 0.42
        pts.append((int(round(cx + r_use * math.cos(ang))), int(round(cy + off_y + r_use * math.sin(ang)))))
    return _np.array([pts], dtype=_np.int32)


def _blend_star_fx_roi(out, bx1: int, by1: int, bx2: int, by2: int, draw_fn, alpha: float) -> None:
    """Desenha efeito (glow ou shockwave) confinado rigorosamente dentro da caixa HUD para nunca invadir a legenda."""
    import cv2 as _cv2
    rx1, ry1 = max(0, bx1 + 2), max(0, by1 + 2)
    rx2, ry2 = min(out.shape[1], bx2 - 2), min(out.shape[0], by2 - 2)
    if rx2 <= rx1 or ry2 <= ry1:
        return
    roi = out[ry1:ry2, rx1:rx2]
    layer = roi.copy()
    draw_fn(layer, rx1, ry1)
    a = max(0.0, min(1.0, float(alpha)))
    _cv2.addWeighted(layer, a, roi, 1.0 - a, 0.0, dst=roi)


def aplicar_hud_estrelas_gta6(frame_bgr, texto_cena: str, t_sec: float, nivel_estrelas: int = -1, min_y_estrelas: int = 0):
    """
    Aplica a camada de imersão visual completa exclusiva do canal Dossiês GTA 6:
      - As 6 Estrelas de Procurado (☆☆☆☆☆☆ -> ★★★★★★) ficam FIXAS acima da cabeça
        do avatar (16:9 e 9:16) durante todo o vídeo e vão preenchendo +1 estrela
        cumulativamente a cada cena de roubo, assalto, polícia, crime ou fuga
        (exatamente como numa jogatina real de GTA!).
      - Em 16:9: Mini-Radar Vice City + 3 barras (Vida/Colete/Especial) + Distrito Leonida
        + VICE FM 98.3 + GTA Cash + Protagonista Lucia/Jason + Leonida Social + Mission Passed.
      - Em 9:16: 6 Estrelas fixas acima do avatar + tags compactas (Lucia/Jason, Cash, Social).
    """
    if frame_bgr is None:
        return frame_bgr

    import cv2
    import numpy as np

    h, w = frame_bgr.shape[:2]
    eh_16x9 = w > h

    # Reinicia contador cumulativo quando começa um novo vídeo (t_sec voltou para perto de 0)
    if t_sec < float(_GTA6_STAR_TRACK["ultimo_t"]) - 1.0 or t_sec < 0.25:
        _GTA6_STAR_TRACK["estrelas"] = 0
        _GTA6_STAR_TRACK["ultimo_ganho_t"] = -999.0
        _GTA6_STAR_TRACK["ultima_cena"] = ""
    _GTA6_STAR_TRACK["ultimo_t"] = float(t_sec)

    tem_policia = bool(_RE_POLICIA_GTA6.search(texto_cena or ""))
    tem_acao = tem_policia or bool(_RE_ACAO_GTA6.search(texto_cena or ""))
    if nivel_estrelas >= 0:
        estrelas_atual = min(6, int(nivel_estrelas))
        dt_ganho = 999.0
        recem_ganhou = False
    else:
        estrelas_atual = int(_GTA6_STAR_TRACK["estrelas"])
        # Sobe +1 estrela fixa sempre que entra numa nova cena de crime/polícia/ação/mistério (cooldown >= 4.0s)
        if tem_acao and estrelas_atual < 6:
            cena_key = (texto_cena or "").strip()[:60]
            if (t_sec - float(_GTA6_STAR_TRACK["ultimo_ganho_t"])) >= 4.0 and cena_key != str(_GTA6_STAR_TRACK["ultima_cena"]):
                estrelas_atual += 1
                _GTA6_STAR_TRACK["estrelas"] = estrelas_atual
                _GTA6_STAR_TRACK["ultimo_ganho_t"] = float(t_sec)
                _GTA6_STAR_TRACK["ultima_cena"] = cena_key
        dt_ganho = max(0.0, float(t_sec) - float(_GTA6_STAR_TRACK["ultimo_ganho_t"]))
        recem_ganhou = dt_ganho <= 1.35

    tem_dinheiro = bool(_RE_DINHEIRO_GTA6.search(texto_cena or ""))
    low_p_all = (texto_cena or "").lower()
    tem_cel = bool(_RE_CELULAR_GTA6.search(texto_cena or ""))
    tem_prot = ("lucia" in low_p_all) or ("jason" in low_p_all)

    out = frame_bgr.copy()

    # 0. Camada imersiva compacta para Shorts 9:16 (distrito + protagonista + cash, fora da área de legenda/avatar)
    if not eh_16x9:
        if tem_prot:
            p_sh = "LUCIA & JASON" if ("lucia" in low_p_all and "jason" in low_p_all) else ("LUCIA" if "lucia" in low_p_all else "JASON")
            cor_ps = (147, 46, 255) if "lucia" in low_p_all else (238, 211, 34)
            lbl_ps = f"GTA 6 // {p_sh}"
            (pw_s, _), _ = cv2.getTextSize(lbl_ps, cv2.FONT_HERSHEY_SIMPLEX, 0.62, 2)
            _blend_rect_roi(out, 32, 130, 58 + pw_s, 170, (20, 10, 34), 0.58)
            cv2.rectangle(out, (32, 130), (58 + pw_s, 170), cor_ps, 2)
            cv2.putText(out, lbl_ps, (44, 158), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (255, 255, 255), 2, cv2.LINE_AA)
        elif tem_cel:
            lbl_cs = "LEONIDA SOCIAL // +1"
            (cw_s, _), _ = cv2.getTextSize(lbl_cs, cv2.FONT_HERSHEY_SIMPLEX, 0.58, 2)
            _blend_rect_roi(out, 32, 130, 58 + cw_s, 168, (18, 22, 42), 0.60)
            cv2.rectangle(out, (32, 130), (58 + cw_s, 168), (238, 211, 34), 2)
            cv2.putText(out, lbl_cs, (44, 156), cv2.FONT_HERSHEY_SIMPLEX, 0.58, (238, 211, 34), 2, cv2.LINE_AA)
        if tem_dinheiro:
            cash_val_s = 1_250_000 + int((t_sec * 18500) % 750_000)
            cash_txt_s = f"${cash_val_s:,}"
            (cw_m, _), _ = cv2.getTextSize(cash_txt_s, cv2.FONT_HERSHEY_DUPLEX, 0.86, 2)
            cx_m = w - cw_m - 36
            cy_m = 278 if tem_policia else 210
            cv2.putText(out, cash_txt_s, (cx_m + 2, cy_m + 2), cv2.FONT_HERSHEY_DUPLEX, 0.86, (8, 18, 8), 4, cv2.LINE_AA)
            cv2.putText(out, cash_txt_s, (cx_m, cy_m), cv2.FONT_HERSHEY_DUPLEX, 0.86, (110, 235, 110), 2, cv2.LINE_AA)

    # 1. Camada imersiva fixa sutil em 16:9 (Radar Vice City + Barras Vida/Colete/Especial + Distrito Leonida)
    if eh_16x9:
        rx1, ry1, rx2, ry2 = 34, h - 208, 232, h - 76
        rad_roi = out[ry1:ry2, rx1:rx2].copy()
        rw_r, rh_r = rx2 - rx1, ry2 - ry1
        cv2.rectangle(rad_roi, (0, 0), (rw_r, rh_r), (22, 10, 34), -1)
        # Ruas estilizadas do radar de Vice City (inclui avenida costeira)
        for gx in range(26, rw_r, 34):
            cv2.line(rad_roi, (gx, 6), (gx, rh_r - 6), (68, 40, 88), 1)
        for gy in range(22, rh_r, 26):
            cv2.line(rad_roi, (6, gy), (rw_r - 6, gy), (68, 40, 88), 1)
        # Faixa costeira ciano suave à direita do radar (Ocean Beach)
        cv2.rectangle(rad_roi, (rw_r - 28, 2), (rw_r - 2, rh_r - 2), (110, 75, 25), -1)
        cv2.addWeighted(rad_roi, 0.56, out[ry1:ry2, rx1:rx2], 0.44, 0, out[ry1:ry2, rx1:rx2])
        cv2.rectangle(out, (rx1, ry1), (rx2, ry2), (147, 46, 255), 2)

        # Seta do jogador + blip pulsante de objetivo / viatura
        rcx, rcy = (rx1 + rx2) // 2 - 8, (ry1 + ry2) // 2
        seta = np.array([[(rcx, rcy - 10), (rcx - 8, rcy + 8), (rcx, rcy + 4), (rcx + 8, rcy + 8)]], dtype=np.int32)
        cv2.fillPoly(out, seta, (255, 255, 255), lineType=cv2.LINE_AA)
        bx_blip = int(rcx + 48 * math.cos(t_sec * 0.7))
        by_blip = int(rcy + 24 * math.sin(t_sec * 0.5))
        cor_blip = (20, 20, 240) if (tem_policia and int(t_sec * 6) % 2 == 0) else (21, 204, 250)
        cv2.circle(out, (bx_blip, by_blip), 6, cor_blip, -1, lineType=cv2.LINE_AA)
        cv2.circle(out, (bx_blip, by_blip), 9, (255, 255, 255), 1, lineType=cv2.LINE_AA)

        # 3 Barras clássicas GTA logo abaixo do minimapa: slice direto em BGR
        by1, by2 = ry2 + 6, ry2 + 16
        bw_tot = rx2 - rx1
        w_vida = int(bw_tot * 0.48)
        w_col = int(bw_tot * 0.25)
        w_esp = bw_tot - w_vida - w_col - 8
        out[by1:by2, rx1 : rx1 + w_vida] = (24, 48, 28)
        out[by1:by2, rx1 : rx1 + int(w_vida * 0.92)] = (94, 197, 34)
        x_col = rx1 + w_vida + 4
        out[by1:by2, x_col : x_col + w_col] = (55, 38, 18)
        out[by1:by2, x_col : x_col + int(w_col * 0.85)] = (248, 189, 56)
        x_esp = x_col + w_col + 4
        out[by1:by2, x_esp : x_esp + w_esp] = (18, 42, 52)
        esp_fill = 0.55 + 0.35 * abs(math.sin(t_sec * 0.9))
        out[by1:by2, x_esp : x_esp + int(w_esp * esp_fill)] = (21, 204, 250)

        # Rótulo dinâmico do distrito de Leonida acima do minimapa
        distrito = _distrito_leonida_para_fala(texto_cena)
        cv2.putText(out, distrito, (rx1 + 2, ry1 - 9), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (10, 6, 16), 3, cv2.LINE_AA)
        cv2.putText(out, distrito, (rx1, ry1 - 11), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (21, 204, 250), 1, cv2.LINE_AA)

        # Selo tático discreto abaixo da pílula de capítulo da topbar (zero sobreposição em y=20..62)
        rec_on = (int(t_sec * 2.0) % 2) == 0
        _blend_rect_roi(out, 36, 72, 310, 104, (22, 10, 34), 0.56)
        cv2.rectangle(out, (36, 72), (310, 104), (147, 46, 255), 1)
        if rec_on:
            cv2.circle(out, (54, 88), 6, (40, 40, 245), -1, lineType=cv2.LINE_AA)
        cv2.putText(out, "DOSSIE GTA 6 // LEONIDA", (68, 94), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (245, 245, 255), 1, cv2.LINE_AA)

        low_p = (texto_cena or "").lower()
        if "lucia" in low_p or "jason" in low_p:
            prot_lbl = "PROTAGONISTA // LUCIA & JASON" if ("lucia" in low_p and "jason" in low_p) else ("PROTAGONISTA // LUCIA" if "lucia" in low_p else "PROTAGONISTA // JASON")
            cor_prot = (147, 46, 255) if "lucia" in low_p else (238, 211, 34)
            (pw_p, _), _ = cv2.getTextSize(prot_lbl, cv2.FONT_HERSHEY_SIMPLEX, 0.48, 1)
            _blend_rect_roi(out, 36, 110, 56 + pw_p, 138, (20, 10, 32), 0.58)
            cv2.rectangle(out, (36, 110), (56 + pw_p, 138), cor_prot, 1)
            cv2.putText(out, prot_lbl, (46, 129), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (255, 255, 255), 1, cv2.LINE_AA)

        # Alerta tático de Celular / Leonida Social quando fala de vazamento/celular/redes sociais
        if _RE_CELULAR_GTA6.search(texto_cena or ""):
            soc_lbl = "LEONIDA SOCIAL // +1 ALERTA"
            (sw_s, _), _ = cv2.getTextSize(soc_lbl, cv2.FONT_HERSHEY_SIMPLEX, 0.46, 1)
            sy_s = 144 if ("lucia" in low_p or "jason" in low_p) else 110
            _blend_rect_roi(out, 36, sy_s, 56 + sw_s, sy_s + 28, (18, 22, 42), 0.62)
            cv2.rectangle(out, (36, sy_s), (56 + sw_s, sy_s + 28), (238, 211, 34), 1)
            cv2.putText(out, soc_lbl, (46, sy_s + 19), cv2.FONT_HERSHEY_SIMPLEX, 0.46, (238, 211, 34), 1, cv2.LINE_AA)

        # Banner de conclusão estilo Mission Passed quando entra no fechamento/CTA
        if any(k in low_p for k in ("inscreva", "se inscreve", "comenta", "dossiê concluído", "próximo dossiê")):
            m_txt = "DOSSIE CONCLUIDO  //  +RESPEITO"
            (mw, mh), _ = cv2.getTextSize(m_txt, cv2.FONT_HERSHEY_DUPLEX, 0.85, 2)
            mx = (w - mw) // 2
            my = 104
            _blend_rect_roi(out, mx - 24, my - mh - 14, mx + mw + 24, my + 14, (20, 8, 34), 0.68)
            cv2.rectangle(out, (mx - 24, my - mh - 14), (mx + mw + 24, my + 14), (21, 204, 250), 2)
            cv2.putText(out, m_txt, (mx, my), cv2.FONT_HERSHEY_DUPLEX, 0.85, (21, 204, 250), 2, cv2.LINE_AA)

        # Rádio Vice City FM no canto superior direito (16:9) quando fala de música/rádio/carros/noite
        if _RE_RADIO_GTA6.search(texto_cena or ""):
            rad_lbl = "VICE FM 98.3 // LEONIDA"
            (rw_r, _), _ = cv2.getTextSize(rad_lbl, cv2.FONT_HERSHEY_SIMPLEX, 0.50, 1)
            rx_r = w - rw_r - int(w * 0.035)
            ry_r = 46
            _blend_rect_roi(out, rx_r - 14, ry_r - 22, rx_r + rw_r + 14, ry_r + 10, (22, 10, 36), 0.58)
            cv2.rectangle(out, (rx_r - 14, ry_r - 22), (rx_r + rw_r + 14, ry_r + 10), (147, 46, 255), 1)
            cv2.putText(out, rad_lbl, (rx_r, ry_r), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (21, 204, 250), 1, cv2.LINE_AA)

        # Contador verde GTA Cash quando a narração fala de dinheiro / custo / economia / assalto
        if tem_dinheiro:
            cash_val = 1_250_000 + int((t_sec * 18500) % 750_000)
            cash_txt = f"${cash_val:,}"
            (cw, ch_t), _ = cv2.getTextSize(cash_txt, cv2.FONT_HERSHEY_DUPLEX, 0.92, 2)
            cx_c = w - cw - int(w * 0.035)
            cy_c = int(h * 0.115) if _RE_RADIO_GTA6.search(texto_cena or "") else int(h * 0.082)
            cv2.putText(out, cash_txt, (cx_c + 2, cy_c + 2), cv2.FONT_HERSHEY_DUPLEX, 0.92, (8, 18, 8), 4, cv2.LINE_AA)
            cv2.putText(out, cash_txt, (cx_c, cy_c), cv2.FONT_HERSHEY_DUPLEX, 0.92, (110, 235, 110), 2, cv2.LINE_AA)

    # 2. Pulso sutil de sirene policial nas bordas (apenas quando há estrelas ativas ou ação policial)
    fase = int(t_sec * 4.5) % 2
    if tem_policia or recem_ganhou:
        siren_alpha = 0.16 if recem_ganhou else (0.12 if (int(t_sec * 9.0) % 2 == 0) else 0.04)
        borda_w = max(24, int(w * 0.035))
        cor_esq = (20, 20, 235) if fase == 0 else (235, 70, 20)   # BGR
        cor_dir = (235, 70, 20) if fase == 0 else (20, 20, 235)
        _blend_rect_roi(out, 0, 0, borda_w, h, cor_esq, siren_alpha)
        _blend_rect_roi(out, w - borda_w, 0, w, h, cor_dir, siren_alpha)

    # 3. 6 Estrelas de Procurado GTA 6 FIXAS ACIMA DA CABEÇA DO AVATAR (16:9 e 9:16!)
    # Ficam sempre visíveis (☆☆☆☆☆☆) e vão preenchendo cumulativamente (★ -> ★★★★★★) conforme o vídeo avança!
    if eh_16x9:
        star_r, gap, cx_av, y0 = 16, 40, 218, 356
    else:
        star_r, gap, cx_av, y0 = 20, 52, w // 2, 1142
    try:
        try:
            from robots import studio_layouts as _SL_HUD
        except ImportError:
            import studio_layouts as _SL_HUD  # type: ignore
        _anc = getattr(_SL_HUD, "_AVATAR_STAR_ANCHOR", {}).get("16x9" if eh_16x9 else "9x16")
        if _anc and len(_anc) == 4:
            cx_av, y0, star_r, gap = int(_anc[0]), int(_anc[1]), int(_anc[2]), int(_anc[3])
    except Exception:
        pass
    x0 = cx_av - int(2.5 * gap)

    pad_x, pad_y = int(star_r * 1.30), int(star_r * 1.25)
    if not eh_16x9 and min_y_estrelas > 0:
        y0 = max(y0, int(min_y_estrelas) + pad_y + 3)
    bx1 = max(8, x0 - pad_x)
    by1 = max(8, y0 - pad_y)
    bx2 = min(w - 8, x0 + 5 * gap + pad_x)
    by2 = min(h - 8, y0 + pad_y)
    _blend_rect_roi(out, bx1, by1, bx2, by2, (16, 8, 28), 0.58 if estrelas_atual == 0 else 0.70)
    if recem_ganhou or tem_policia:
        cor_aura = (30, 30, 245) if fase == 0 else (245, 90, 30)
    elif estrelas_atual > 0:
        cor_aura = (147, 46, 255)   # Magenta Vice City quando já tem estrelas fixas
    else:
        cor_aura = (85, 65, 105)    # Borda discreta quando ainda em 0/6
    cv2.rectangle(out, (bx1, by1), (bx2, by2), cor_aura, 2, lineType=cv2.LINE_AA)

    piscar = (int(t_sec * 5.0) % 2) == 0
    for idx in range(6):
        cx = x0 + idx * gap
        cy = y0
        ativa = idx < estrelas_atual
        eh_nova = recem_ganhou and (idx == estrelas_atual - 1)
        if eh_nova and dt_ganho <= 0.38:
            u_pop = dt_ganho / 0.38
            if u_pop <= 0.45:
                p_h = u_pop / 0.45
                pop_scale = 0.55 + 0.75 * (p_h * p_h * (3.0 - 2.0 * p_h))
            else:
                p_h = (u_pop - 0.45) / 0.55
                pop_scale = 1.30 - 0.30 * (p_h * p_h * (3.0 - 2.0 * p_h))
        elif eh_nova:
            pop_scale = 1.0 + 0.14 * (0.5 + 0.5 * math.sin((dt_ganho - 0.38) * 14.0))
        else:
            pop_scale = 1.0
        r_base = max(4.0, float(star_r) * pop_scale)

        if eh_nova and dt_ganho <= 0.45:
            u_sw = dt_ganho / 0.45
            ring_r = max(3, int(round(star_r * (0.60 + 0.90 * u_sw))))
            sw_alpha = 0.60 * (1.0 - u_sw)
            cor_sw = (255, 245, 190) if u_sw < 0.45 else (40, 215, 255)
            _blend_star_fx_roi(
                out, bx1, by1, bx2, by2,
                lambda layer, ox, oy, ccx=cx, ccy=cy, rr=ring_r, cc=cor_sw: cv2.circle(
                    layer, (ccx - ox, ccy - oy), rr, cc, 2, lineType=cv2.LINE_AA
                ),
                sw_alpha,
            )

        if ativa:
            cor_glow = (95, 225, 255) if (eh_nova or tem_policia) else (160, 175, 255)
            _blend_star_fx_roi(
                out, bx1, by1, bx2, by2,
                lambda layer, ox, oy, ccx=cx, ccy=cy, rb=r_base, cg=cor_glow: cv2.fillPoly(
                    layer, _poly_estrela(ccx - ox, ccy - oy, rb * 1.18), cg, lineType=cv2.LINE_AA
                ),
                0.34 if eh_nova else 0.24,
            )
            if eh_nova:
                cor_fill = (255, 255, 255) if (dt_ganho < 0.16 or piscar) else (21, 204, 250)
                cor_borda = (255, 255, 255) if not piscar else (147, 46, 255)
            elif tem_policia:
                cor_fill = (255, 255, 255) if piscar else (21, 204, 250)
                cor_borda = (147, 46, 255)
            else:
                cor_fill = (21, 204, 250)
                cor_borda = (147, 46, 255)
        else:
            cor_fill = (55, 48, 66)
            cor_borda = (95, 82, 115)

        poly_main = _poly_estrela(cx, cy, min(float(pad_y - 2), r_base) if (not eh_16x9 and min_y_estrelas > 0) else r_base)
        cv2.fillPoly(out, poly_main, cor_fill, lineType=cv2.LINE_AA)
        cv2.polylines(out, poly_main, True, cor_borda, 2, lineType=cv2.LINE_AA)

        if ativa:
            # Brilho interno metálico 3D para relevo acima do preenchimento base
            r_in = min(float(pad_y - 4), r_base) * 0.52 if (not eh_16x9 and min_y_estrelas > 0) else r_base * 0.52
            poly_hi = _poly_estrela(cx, cy, r_in, off_y=-1.0)
            cor_hi = (255, 255, 255) if eh_nova else (175, 244, 255)
            cv2.fillPoly(out, poly_hi, cor_hi, lineType=cv2.LINE_AA)

    return out


def mixar_sfx_gta6_em_mp4(ffmpeg: str, video_mp4: Path, cenas_texto_tempo: list[tuple[float, str]], duracao: float) -> bool:
    """
    Mixa os efeitos sonoros temáticos GTA 6 (carimbo dossiê no gancho, chime de estrela +
    sirene tática nas falas de polícia/crime e acorde Vice City no desfecho) diretamente na
    faixa de áudio do vídeo final, com volume calibrado para nunca abafar a narração.
    """
    import subprocess
    video_mp4 = Path(video_mp4)
    if not video_mp4.exists() or video_mp4.stat().st_size < 10_000:
        return False
    sfxs = garantir_sfx_gta6()
    eventos: list[tuple[Path, int, float]] = [
        (sfxs["dossier_stamp"], 80, 0.34),
    ]
    ultimo_pol = -15.0
    estrelas_sfx = 0
    ultimo_cash = -20.0
    ultimo_cel = -18.0
    ultimo_arm = -18.0
    for t_ev, txt_ev in (cenas_texto_tempo or []):
        if _RE_POLICIA_GTA6.search(txt_ev or "") and estrelas_sfx < 6 and (t_ev - ultimo_pol) >= 4.5 and t_ev < max(1.0, duracao - 2.5):
            estrelas_sfx += 1
            ms = max(200, int(t_ev * 1000))
            # Som exato de +1 estrela preenchendo acima do avatar (1 -> 6 cumulativo!)
            eventos.append((sfxs["wanted_star"], ms, 0.34))
            if estrelas_sfx in (2, 4, 6):
                eventos.append((sfxs["police_chirp"], ms + 360, 0.24))
            ultimo_pol = t_ev
        elif _RE_DINHEIRO_GTA6.search(txt_ev or "") and (t_ev - ultimo_cash) >= 18.0 and t_ev < max(1.0, duracao - 3.0):
            ms = max(200, int(t_ev * 1000))
            eventos.append((sfxs["cash_gain"], ms, 0.28))
            ultimo_cash = t_ev
        elif _RE_CELULAR_GTA6.search(txt_ev or "") and (t_ev - ultimo_cel) >= 18.0 and t_ev < max(1.0, duracao - 3.0):
            ms = max(200, int(t_ev * 1000))
            eventos.append((sfxs["phone_ping"], ms, 0.26))
            ultimo_cel = t_ev
        elif _RE_ARMAS_GTA6.search(txt_ev or "") and (t_ev - ultimo_arm) >= 18.0 and t_ev < max(1.0, duracao - 3.0):
            ms = max(200, int(t_ev * 1000))
            eventos.append((sfxs["weapon_click"], ms, 0.28))
            ultimo_arm = t_ev
        if len(eventos) >= 15:
            break
    if duracao >= 10.0:
        eventos.append((sfxs["mission_passed"], int(max(1.0, duracao - 2.2) * 1000), 0.28))

    tmp_out = video_mp4.with_suffix(".gta6sfx.mp4")
    cmd = [ffmpeg, "-y", "-loglevel", "error", "-i", str(video_mp4)]
    filtros = []
    labels = ["[0:a]"]
    for idx_e, (p_wav, delay_ms, vol_e) in enumerate(eventos, start=1):
        cmd += ["-i", str(p_wav)]
        filtros.append(f"[{idx_e}:a]adelay={delay_ms}|{delay_ms},volume={vol_e:.2f}[g6e{idx_e}]")
        labels.append(f"[g6e{idx_e}]")
    filtros.append(f"{''.join(labels)}amix=inputs={len(labels)}:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.95[a_g6]")
    cmd += ["-filter_complex", ";".join(filtros), "-map", "0:v:0", "-map", "[a_g6]", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", str(tmp_out)]
    try:
        fl = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        r = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=fl, timeout=90)
        if r.returncode == 0 and tmp_out.exists() and tmp_out.stat().st_size > 10_000:
            os.replace(tmp_out, video_mp4)
            return True
        tmp_out.unlink(missing_ok=True)
    except Exception:
        tmp_out.unlink(missing_ok=True)
    return False


# ==============================================================================
# SFX PROCEDURAIS ESTILO GTA 6 (100% LIVRES DE DIREITOS AUTORAIS)
# ==============================================================================
def garantir_sfx_gta6() -> dict[str, Path]:
    """Gera efeitos sonoros estilo GTA 6 (estrelas, missão, sirene, carimbo dossiê)."""
    SFX_GTA6_DIR.mkdir(parents=True, exist_ok=True)
    sr = 44100

    def _salvar_wav(path: Path, samples: list[float]) -> Path:
        if path.exists() and path.stat().st_size > 1000:
            return path
        with wave.open(str(path), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            raw = bytearray()
            for s in samples:
                v = max(-1.0, min(1.0, s))
                raw.extend(struct.pack("<h", int(v * 32767)))
            wf.writeframes(bytes(raw))
        return path

    # 1. wanted_star.wav — chime duplo ascendente de estrela de procurado
    p_star = SFX_GTA6_DIR / "wanted_star.wav"
    if not p_star.exists():
        n = int(sr * 0.45)
        smps = []
        for i in range(n):
            t = i / sr
            freq = 660.0 if t < 0.16 else 990.0
            env = math.exp(-t * 6.5) * min(1.0, t / 0.015)
            smps.append(0.42 * env * (math.sin(2 * math.pi * freq * t) + 0.35 * math.sin(4 * math.pi * freq * t)))
        _salvar_wav(p_star, smps)

    # 2. police_chirp.wav — toque curto de sirene tática (chirp)
    p_chirp = SFX_GTA6_DIR / "police_chirp.wav"
    if not p_chirp.exists():
        n = int(sr * 0.55)
        smps = []
        for i in range(n):
            t = i / sr
            freq = 620.0 + 780.0 * math.sin(math.pi * min(1.0, t / 0.27))
            env = math.sin(math.pi * (t / 0.55)) ** 0.7
            smps.append(0.28 * env * math.sin(2 * math.pi * freq * t))
        _salvar_wav(p_chirp, smps)

    # 3. mission_passed.wav — acorde sintetizador Vice City (respeito+)
    p_mission = SFX_GTA6_DIR / "mission_passed.wav"
    if not p_mission.exists():
        n = int(sr * 1.10)
        smps = []
        freqs = (261.63, 329.63, 392.00, 523.25)
        for i in range(n):
            t = i / sr
            env = min(1.0, t / 0.05) * math.exp(-max(0.0, t - 0.25) * 2.8)
            val = sum(math.sin(2 * math.pi * f * t) for f in freqs) / len(freqs)
            smps.append(0.38 * env * val)
        _salvar_wav(p_mission, smps)

    # 4. dossier_stamp.wav — batida seca de carimbo confidencial
    p_stamp = SFX_GTA6_DIR / "dossier_stamp.wav"
    if not p_stamp.exists():
        n = int(sr * 0.24)
        smps = []
        for i in range(n):
            t = i / sr
            freq = 150.0 * math.exp(-t * 14.0) + 48.0
            env = math.exp(-t * 18.0)
            smps.append(0.55 * env * math.sin(2 * math.pi * freq * t))
        _salvar_wav(p_stamp, smps)

    # 5. cash_gain.wav — brilho metálico de ganho de dinheiro ($ GTA Cash)
    p_cash = SFX_GTA6_DIR / "cash_gain.wav"
    if not p_cash.exists():
        n = int(sr * 0.36)
        smps = []
        for i in range(n):
            t = i / sr
            freq = 1174.66 if t < 0.11 else 1567.98
            env = math.exp(-t * 9.5) * min(1.0, t / 0.008)
            smps.append(0.36 * env * (math.sin(2 * math.pi * freq * t) + 0.4 * math.sin(4 * math.pi * freq * t)))
        _salvar_wav(p_cash, smps)

    # 6. phone_ping.wav — notificação moderna estilo celular / Leonida Social
    p_phone = SFX_GTA6_DIR / "phone_ping.wav"
    if not p_phone.exists():
        n = int(sr * 0.32)
        smps = []
        for i in range(n):
            t = i / sr
            freq = 1046.50 if t < 0.09 else 1318.51
            env = math.exp(-t * 11.0) * min(1.0, t / 0.006)
            smps.append(0.34 * env * math.sin(2 * math.pi * freq * t))
        _salvar_wav(p_phone, smps)

    # 7. weapon_click.wav — clique tático estilo roda de armas GTA
    p_weap = SFX_GTA6_DIR / "weapon_click.wav"
    if not p_weap.exists():
        n = int(sr * 0.14)
        smps = []
        for i in range(n):
            t = i / sr
            freq = 420.0 * math.exp(-t * 28.0) + 120.0
            env = math.exp(-t * 26.0)
            smps.append(0.45 * env * (math.sin(2 * math.pi * freq * t) + 0.5 * math.sin(6 * math.pi * freq * t)))
        _salvar_wav(p_weap, smps)

    return {
        "wanted_star": p_star,
        "police_chirp": p_chirp,
        "mission_passed": p_mission,
        "dossier_stamp": p_stamp,
        "cash_gain": p_cash,
        "phone_ping": p_phone,
        "weapon_click": p_weap,
    }


# ==============================================================================
# MOTOR GLOBAL MULTI-IDIOMA (LEGENDAS CC .SRT + LOCALIZATIONS YOUTUBE)
# ==============================================================================
def _traduzir_texto_gratis(texto: str, target_lang: str, source_lang: str = "pt") -> str:
    """Tradução rápida gratuita via endpoint público Google Translate (sem consumir cota YouTube)."""
    t = (texto or "").strip()
    if not t:
        return ""
    tl = target_lang.split("-")[0].lower()
    sl = source_lang.split("-")[0].lower()
    if tl == sl:
        return t
    try:
        url = (
            "https://translate.googleapis.com/translate_a/single"
            f"?client=gtx&sl={urllib.parse.quote(sl)}&tl={urllib.parse.quote(tl)}&dt=t&q="
            + urllib.parse.quote(t)
        )
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
        partes = [seg[0] for seg in (data[0] or []) if seg and seg[0]]
        return "".join(partes).strip() or t
    except Exception:
        return t


def _traduzir_srt_para_idioma(srt_texto: str, target_lang: str, source_lang: str = "pt") -> str:
    """Traduz um arquivo .srt preservando 100% dos timecodes exatos em blocos em lote."""
    blocos = [b.strip() for b in re.split(r"\r?\n\r?\n+", srt_texto.strip()) if b.strip()]
    if not blocos:
        return srt_texto

    estruturados: list[tuple[str, str, str]] = []
    for b in blocos:
        linhas = b.splitlines()
        if len(linhas) >= 3:
            estruturados.append((linhas[0], linhas[1], " ".join(linhas[2:]).strip()))

    if not estruturados:
        return srt_texto

    # Traduz em lotes de 18 legendas separadas por marcador único para ser super rápido
    sep = "\n§§§\n"
    textos_trad: list[str] = []
    for i in range(0, len(estruturados), 18):
        lote = [e[2] for e in estruturados[i : i + 18]]
        res = _traduzir_texto_gratis(sep.join(lote), target_lang, source_lang)
        partes = [p.strip() for p in re.split(r"\s*§§§\s*", res)]
        if len(partes) == len(lote):
            textos_trad.extend(partes)
        else:
            for item in lote:
                textos_trad.append(_traduzir_texto_gratis(item, target_lang, source_lang))

    out_blocos = []
    for (idx_s, tc_s, _), txt_t in zip(estruturados, textos_trad):
        out_blocos.append(f"{idx_s}\n{tc_s}\n{txt_t}")
    return "\n\n".join(out_blocos) + "\n"


def gerar_pacote_multi_idioma_gta6(
    pasta: Path,
    srt_origem: Path | None = None,
    titulo: str = "",
    descricao: str = "",
    idiomas_extras: list[str] | None = None,
    source_lang: str = "pt-BR",
) -> dict:
    """
    Gera em paralelo:
      1. `captions_<lang>.srt` para todos os idiomas globais (YouTube Closed Captions CC)
      2. `youtube-localizations.json` com Título + Descrição traduzidos nativamente
         (aplicado automaticamente pelo `robots/youtube.js`).
    """
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    idiomas = [lg for lg in (idiomas_extras or IDIOMAS_GLOBAIS_GTA6) if lg and not lg.lower().startswith(source_lang.split("-")[0].lower())]

    srt_txt = ""
    if srt_origem and Path(srt_origem).exists():
        srt_txt = Path(srt_origem).read_text(encoding="utf-8", errors="ignore")

    localizations: dict[str, dict[str, str]] = {}
    srts_gerados: list[str] = []

    def _processar_idioma(lg: str) -> tuple[str, str | None, dict[str, str] | None]:
        iso = lg.split("-")[0].lower()
        srt_path_out: str | None = None
        if srt_txt:
            trad_srt = _traduzir_srt_para_idioma(srt_txt, lg, source_lang)
            if trad_srt.strip():
                dest = pasta / f"captions_{lg}.srt"
                dest.write_text(trad_srt, encoding="utf-8")
                srt_path_out = str(dest)
        loc_obj: dict[str, str] | None = None
        if titulo:
            t_trad = _traduzir_texto_gratis(titulo, lg, source_lang)
            if "gta 6" not in t_trad.lower() and "gta vi" not in t_trad.lower():
                t_trad = f"GTA 6 — {t_trad}"
            t_trad = t_trad[:98].strip()
            d_trad = _traduzir_texto_gratis(descricao[:2500], lg, source_lang) if descricao else t_trad
            loc_obj = {"title": t_trad, "description": d_trad[:4800]}
        return iso, srt_path_out, loc_obj

    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
        futs = [ex.submit(_processar_idioma, lg) for lg in idiomas]
        for fut in concurrent.futures.as_completed(futs):
            try:
                iso, srt_out, loc_obj = fut.result()
                if srt_out:
                    srts_gerados.append(srt_out)
                if loc_obj:
                    localizations[iso] = loc_obj
            except Exception:
                pass

    if localizations:
        loc_file = pasta / "youtube-localizations.json"
        loc_file.write_text(json.dumps(localizations, ensure_ascii=False, indent=2), encoding="utf-8")

    return {"srts": srts_gerados, "localizations": list(localizations.keys())}
