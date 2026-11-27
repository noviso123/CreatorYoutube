"""HUD cirúrgico de impacto estilo GTA (Dinheiro Equivalente + até 6 Estrelas, tempo exato e gate contextual)."""
from __future__ import annotations

import math
import os
import re
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont

# Fontes preferenciais no Windows para visual GTA / bold de alto impacto
_FONT_CANDIDATES = [
    r"C:\Windows\Fonts\pricedown.ttf",
    r"C:\Windows\Fonts\impact.ttf",
    r"C:\Windows\Fonts\ariblk.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
    r"C:\Windows\Fonts\segoeuib.ttf",
]

_FONT_CACHE: dict[tuple[str, int], ImageFont.FreeTypeFont | ImageFont.ImageFont] = {}
_HUD_OV_CACHE: dict[tuple, tuple[int, int, int, int, np.ndarray, np.ndarray]] = {}
_EXTRA_OV_CACHE: dict[tuple, tuple[int, int, int, int, np.ndarray, np.ndarray]] = {}

_RE_HUMOR_QUEBRA_GELO = re.compile(
    r"\b(sem\s+roubar|sem\s+colar|duvido|confessa|fala\s+a\s+verdade|valendo|n[aã]o\s+pisque|sem\s+pausar|no\s+chute)\b",
    re.IGNORECASE,
)
_RE_CONQ_DESAFIO = re.compile(r"\b(acertei|achei|passa|passou|desafio|challenge|venceu|test|teste)\b", re.IGNORECASE)
_RE_CONQ_ARQUIVO = re.compile(r"\b(arquivo|dossi[eê]|desclassificad|pent[aá]gono|cia|nsa|fbi|patente|file|memo)\b", re.IGNORECASE)
_RE_LIKE_GATILHO = re.compile(
    r"(sem\s+roubar|duvido|confessa|comenta|acertei|achei|vi\s+ou\s+perdi|valeu\s+ou\s+n[aã]o|milh[õo]es|d[oó]lares|\$)",
    re.IGNORECASE,
)

_PALAVRAS_ESTRELAS_6 = (
    "ultra secreto", "ultra secreta", "ultrassecreto", "ultrassecreta", "top secret", "pentágono", "pentagon",
    "operação militar", "operacao militar", "arquivo militar", "forças armadas", "forcas armadas",
    "exército", "exercito", "projeto stargate", "mkultra", "mk-ultra",
    "área 51", "area 51", "6 estrelas",
)
_PALAVRAS_ESTRELAS_5 = (
    "cia", "fbi", "nsa", "desclassificado", "declassified", "arquivo confidencial",
    "censurado", "conspiração", "conspiracao", "proibido", "cover-up", "espionagem",
)
_PALAVRAS_ESTRELAS_4 = (
    "fraude", "roubo", "assalto", "crime", "hack", "vazou", "desapareceu",
    "perseguição", "perseguicao", "polícia", "policia", "confiscado", "confiscada",
    "bilhões", "bilhoes", "billion", "golpe", "traição", "traicao", "herança", "heranca",
)
_PALAVRAS_ESTRELAS_3 = (
    "secreto", "confidencial", "esconderam", "ocultaram", "patente", "milhões",
    "milhoes", "million", "investigação", "investigacao", "alerta", "glitch", "anomalia",
)

_RE_CTA_PURO = re.compile(
    r"(inscreva-se|se inscreva|subscribe|ative o sininho|deixe o like|curta esse v[íi]deo|compartilhe com)",
    re.IGNORECASE,
)

_RE_TEMA_INADEQUADO_HUD = re.compile(
    r"\b(terapia|constela[çc][ãa]o|luto|depress[ãa]o|ansiedade|medita[çc][ãa]o|ora[çc][ãa]o|"
    r"espiritual|receita|culin[áa]ria|rotina\s+matinal|autocuidado|homenagem|sa[úu]de\s+mental|"
    r"morte\s+tr[áa]gica|desastre\s+natural|relaxamento|dormir\s+melhor|caf[ée]\s+da\s+manh[ãa])\b",
    re.IGNORECASE,
)

_EXTENSO_NUM = {
    "um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "três": 3, "quatro": 4, "cinco": 5,
    "seis": 6, "sete": 7, "oito": 8, "nove": 9, "dez": 10, "quinze": 15, "vinte": 20,
    "trinta": 30, "quarenta": 40, "cinquenta": 50, "cem": 100, "duzentos": 200, "quinhentos": 500,
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "ten": 10, "twenty": 20,
    "thirty": 30, "fifty": 50, "hundred": 100,
}

_RE_VALOR_EXTENSO = re.compile(
    r"\b(?P<palavra>" + "|".join(sorted(_EXTENSO_NUM.keys(), key=len, reverse=True)) + r")"
    r"\s+(?P<escala>bilh[õo]es|bilh[ãa]o|billions?|milh[õo]es|milh[ãa]o|millions?|mil|thousands?)"
    r"(?:\s+de)?\s*(?P<moeda>d[oó]lares|dollars?|reais|real|euros?|bucks|usd|brl|eur)?\b",
    re.IGNORECASE,
)

_RE_VALOR_ESCALA = re.compile(
    r"(?P<prefixo>R\$\s*|US\$\s*|\$\s*|€\s*)?"
    r"(?P<num>\d{1,3}(?:[.,]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?)"
    r"\s*(?P<escala>(?:bilh[õo]es|bilh[ãa]o|billions?|milh[õo]es|milh[ãa]o|millions?|thousands?|mil|[kmb]|mi|bi)\b)?"
    r"(?:\s+de)?\s*(?P<moeda>(?:d[oó]lares|dollars?|reais|real|euros?|bucks|usd|brl|eur)\b)?",
    re.IGNORECASE,
)


def _carregar_fonte(tamanho: int, preferir_impacto: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Carrega fonte bold com cache para desenho rápido por frame."""
    chave = ("imp" if preferir_impacto else "std", int(tamanho))
    if chave in _FONT_CACHE:
        return _FONT_CACHE[chave]
    candidatos = _FONT_CANDIDATES if preferir_impacto else list(reversed(_FONT_CANDIDATES))
    for path in candidatos:
        if os.path.exists(path):
            try:
                f = ImageFont.truetype(path, int(tamanho))
                _FONT_CACHE[chave] = f
                return f
            except Exception:
                continue
    f = ImageFont.load_default()
    _FONT_CACHE[chave] = f
    return f


def _canal_sem_hud(canal_id: str | None) -> bool:
    """Canais terapêuticos/calmos ou flag VIDEO_MAKER_HUD_GTA=0 não exibem HUD de GTA."""
    if os.environ.get("VIDEO_MAKER_HUD_GTA", "1").strip() == "0":
        return True
    cid = str(canal_id or os.environ.get("VIDEO_MAKER_CHANNEL") or "").strip().lower()
    return "constelacao" in cid


def _parse_num_local(num_str: str) -> float:
    """Converte número com vírgula ou ponto (incluindo múltiplos separadores de milhar) para float."""
    s = num_str.strip()
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        partes = s.split(",")
        if len(partes[-1]) == 3 and len(partes) > 1:
            s = "".join(partes)
        else:
            s = s.replace(",", ".")
    elif "." in s:
        partes = s.split(".")
        if len(partes[-1]) == 3 and len(partes) > 1:
            s = "".join(partes)
    return float(s)


def _formatar_moeda(valor: float, moeda: str) -> tuple[str, str]:
    """Formata contador cheio estilo GTA e badge delta resumida."""
    v = max(0, int(round(valor)))
    if moeda == "BRL":
        cheio = f"R$ {v:,}".replace(",", ".")
        if v >= 1_000_000_000:
            curto = f"+R$ {v / 1_000_000_000:.1f}B".replace(".0B", "B")
        elif v >= 1_000_000:
            curto = f"+R$ {v / 1_000_000:.1f}M".replace(".0M", "M")
        elif v >= 1_000:
            curto = f"+R$ {int(round(v / 1_000))} MIL"
        else:
            curto = f"+R$ {v}"
        return cheio, curto
    if moeda == "EUR":
        cheio = f"€{v:,}"
        simb = "€"
    else:
        cheio = f"${v:,}"
        simb = "$"

    if v >= 1_000_000_000:
        curto = f"+{simb}{v / 1_000_000_000:.1f}B".replace(".0B", "B")
    elif v >= 1_000_000:
        curto = f"+{simb}{v / 1_000_000:.1f}M".replace(".0M", "M")
    elif v >= 1_000:
        curto = f"+{simb}{int(round(v / 1_000))}K"
    else:
        curto = f"+{simb}{v}"
    return cheio, curto


def extrair_valor_monetario(texto: str) -> dict[str, Any] | None:
    """Extrai o maior valor monetário explícito falado no texto com moeda equivalente."""
    if not texto:
        return None
    melhor: dict[str, Any] | None = None
    for m in _RE_VALOR_ESCALA.finditer(texto):
        prefixo = (m.group("prefixo") or "").strip().upper()
        escala = (m.group("escala") or "").strip().lower()
        moeda_txt = (m.group("moeda") or "").strip().lower()

        if not prefixo and not moeda_txt:
            continue

        try:
            base = _parse_num_local(m.group("num"))
        except Exception:
            continue
        if base <= 0:
            continue

        mult = 1.0
        if escala in ("b", "bi") or escala.startswith("bilh") or escala.startswith("billion"):
            mult = 1_000_000_000.0
        elif escala in ("m", "mi") or escala.startswith("milh") or escala.startswith("million"):
            mult = 1_000_000.0
        elif escala in ("k", "mil") or escala.startswith("thousand"):
            mult = 1_000.0

        valor = base * mult
        if valor < 10:
            continue

        if "R$" in prefixo or moeda_txt in ("brl", "real", "reais"):
            moeda = "BRL"
        elif "€" in prefixo or moeda_txt in ("eur", "euro", "euros"):
            moeda = "EUR"
        else:
            moeda = "USD"

        cheio, curto = _formatar_moeda(valor, moeda)
        if melhor is None or valor > melhor["valor"]:
            melhor = {
                "valor": int(round(valor)),
                "moeda": moeda,
                "texto_counter": cheio,
                "badge": curto,
                "trecho": m.group(0).strip(),
            }
    for m_ex in _RE_VALOR_EXTENSO.finditer(texto):
        pal = (m_ex.group("palavra") or "").strip().lower()
        esc = (m_ex.group("escala") or "").strip().lower()
        moeda_txt = (m_ex.group("moeda") or "").strip().lower()
        base_n = _EXTENSO_NUM.get(pal, 0)
        if base_n <= 0:
            continue
        if esc.startswith("bilh") or esc.startswith("billion"):
            mult_e = 1_000_000_000.0
        elif esc.startswith("milh") or esc.startswith("million"):
            mult_e = 1_000_000.0
        else:
            mult_e = 1_000.0
        valor_e = float(base_n) * mult_e
        if not moeda_txt and valor_e < 1_000_000:
            continue
        if moeda_txt in ("brl", "real", "reais"):
            moeda_e = "BRL"
        elif moeda_txt in ("eur", "euro", "euros"):
            moeda_e = "EUR"
        else:
            moeda_e = "USD"
        cheio_e, curto_e = _formatar_moeda(valor_e, moeda_e)
        if melhor is None or valor_e > melhor["valor"]:
            melhor = {
                "valor": int(round(valor_e)),
                "moeda": moeda_e,
                "texto_counter": cheio_e,
                "badge": curto_e,
                "trecho": m_ex.group(0).strip(),
            }
    return melhor


def _match_palavra_chave(txt: str, termos: tuple[str, ...]) -> str:
    """Retorna o termo encontrado com fronteira de palavra para evitar falsos positivos em substrings."""
    for kw in termos:
        if re.search(rf"\b{re.escape(kw)}\b", txt, re.IGNORECASE):
            return kw
    return ""


def _encontrar_nivel_e_gatilho(texto: str, idx: int = 0, total_cenas: int = 1) -> tuple[int, str]:
    """Calcula nivel de 0 a 6 estrelas e a palavra-chave exata do momento de tensão."""
    txt = str(texto or "").lower().strip()
    if not txt:
        return 0, ""

    if _RE_CTA_PURO.search(txt) and extrair_valor_monetario(texto) is None:
        return 0, ""

    estrelas = 0
    gatilho = ""
    for nivel, lista in (
        (6, _PALAVRAS_ESTRELAS_6),
        (5, _PALAVRAS_ESTRELAS_5),
        (4, _PALAVRAS_ESTRELAS_4),
        (3, _PALAVRAS_ESTRELAS_3),
    ):
        hit = _match_palavra_chave(txt, lista)
        if hit:
            estrelas = nivel
            gatilho = hit
            break

    if estrelas == 0:
        return 0, ""

    total = max(1, int(total_cenas))
    if idx == 0 and total >= 4 and estrelas > 4:
        estrelas = 4
    return int(max(0, min(6, estrelas))), gatilho


def calcular_nivel_estrelas(
    texto: str,
    idx: int = 0,
    total_cenas: int = 1,
    contexto_tema: str = "",
) -> int:
    """Calcula de 0 a 6 estrelas GTA estritamente pelo texto da cena em momentos convincentes."""
    del contexto_tema
    n, _ = _encontrar_nivel_e_gatilho(texto, idx=idx, total_cenas=total_cenas)
    return n


def video_comporta_hud_gta(
    canal_id: str = "",
    tema: str = "",
    textos: list[str] | None = None,
) -> bool:
    """Define se o vídeo inteiro realmente comporta elementos GTA sem quebrar o tom editorial."""
    cid = str(canal_id or os.environ.get("VIDEO_MAKER_CHANNEL") or "").strip().lower()
    if _canal_sem_hud(cid):
        return False
    if tema and _RE_TEMA_INADEQUADO_HUD.search(tema):
        return False

    amostras = [str(t or "") for t in (textos or []) if str(t or "").strip()]
    if tema:
        amostras.append(str(tema))

    max_stars = 0
    max_valor = 0
    tem_din = False
    tot = max(1, len(amostras))
    for i, t in enumerate(amostras):
        din = extrair_valor_monetario(t)
        if din:
            tem_din = True
            max_valor = max(max_valor, int(din["valor"]))
        s, _ = _encontrar_nivel_e_gatilho(t, idx=i, total_cenas=tot)
        if s > max_stars:
            max_stars = s

    if cid == "jhonatan-diaadia":
        return (max_valor >= 1000) or (max_stars >= 4)
    return tem_din or (max_stars >= 3)


def estimar_momento_gatilho(
    texto: str,
    trecho_ou_palavras: str | list[str],
    dur_cena: float,
    word_timings: list[dict[str, Any]] | None = None,
    t_base_cena: float = 0.0,
) -> float:
    """Calcula o segundo exato relativo à cena em que o valor ou gatilho de tensão é falado."""
    dur = max(0.5, float(dur_cena or 3.0))
    if isinstance(trecho_ou_palavras, str):
        raw_toks = re.findall(r"[\wÀ-ÿ]{2,}|\d+", trecho_ou_palavras.lower())
    else:
        raw_toks = [
            tok for item in (trecho_ou_palavras or [])
            for tok in re.findall(r"[\wÀ-ÿ]{2,}|\d+", str(item or "").lower())
        ]
    alvos = [t for t in raw_toks if t not in {"de", "do", "da", "em", "no", "na", "rs", "us"}]
    if not alvos and isinstance(trecho_ou_palavras, str):
        alvos = re.findall(r"[\wÀ-ÿ]+", trecho_ou_palavras.lower())

    if word_timings and alvos:
        for wt in word_timings:
            w_raw = str(wt.get("word") or "").lower()
            w_clean = re.sub(r"[^\wÀ-ÿ]", "", w_raw)
            if not w_clean:
                continue
            bateu = any(
                w_clean == alv or (len(alv) >= 4 and len(w_clean) >= 4 and (alv in w_clean or w_clean in alv))
                for alv in alvos
            )
            if bateu:
                t_rel = float(wt.get("start", 0.0)) - float(t_base_cena) - 0.12
                return round(max(0.0, min(max(0.0, dur - 0.8), t_rel)), 3)

    low_txt = str(texto or "").lower()
    melhor_pos = -1
    if isinstance(trecho_ou_palavras, str) and trecho_ou_palavras.strip():
        melhor_pos = low_txt.find(trecho_ou_palavras.strip().lower())
    if melhor_pos < 0:
        for alv in alvos:
            p = low_txt.find(alv)
            if p >= 0 and (melhor_pos < 0 or p < melhor_pos):
                melhor_pos = p

    if melhor_pos <= 0 or not low_txt:
        return 0.04
    t_prop = (float(melhor_pos) / float(max(1, len(low_txt)))) * dur * 0.90
    t_max = max(0.04, dur - 1.4)
    return round(max(0.04, min(t_max, t_prop)), 3)


def planejar_momentos_hud_gta(
    cenas: list[dict[str, Any]],
    canal_id: str = "",
    tema: str = "",
    formato: str = "16:9",
) -> list[dict[str, Any]]:
    """Planeja exatamente ONDE e QUANDO entram dinheiro, estrelas (0..6★), conquista +XP e micro-pulso de Like."""
    planos: list[dict[str, Any]] = []
    for c in (cenas or []):
        planos.append({
            "dinheiro": None,
            "t_dinheiro": 0.0,
            "dur_dinheiro": 3.2,
            "estrelas": 0,
            "t_estrelas": 0.0,
            "dur_estrelas": 0.0,
            "conquista": None,
            "t_conquista": 0.0,
            "dur_conquista": 2.2,
            "like_pulso": False,
            "t_like": 0.0,
            "dur_like": 1.6,
            "playful_sfx_t": 0.0,
            "ocultar_hud": bool(c.get("ocultar_hud")),
        })
    if not cenas:
        return planos

    textos = [str(c.get("texto") or c.get("text") or "").strip() for c in cenas]
    if not video_comporta_hud_gta(canal_id=canal_id, tema=tema, textos=textos):
        return planos

    total = len(cenas)
    vertical = str(formato).strip() == "9:16"
    lang_hud = str(os.environ.get("VIDEO_MAKER_LANG") or "pt-BR").strip().lower()
    eh_en_hud = lang_hud.startswith("en")
    cands: list[dict[str, Any]] = []

    for i, c in enumerate(cenas):
        txt = textos[i]
        t_ini = float(c.get("t_inicio") if c.get("t_inicio") is not None else (c.get("start") or 0.0))
        dur = max(0.8, float(c.get("duracao") or c.get("dur") or 4.0))
        wts = c.get("word_timings")
        t_base_wt = float(c.get("t_base_wt") if c.get("t_base_wt") is not None else 0.0)
        ocultar = bool(c.get("ocultar_hud"))

        din = None if ocultar else extrair_valor_monetario(txt)
        n_st, gat_st = (0, "") if ocultar else _encontrar_nivel_e_gatilho(txt, idx=i, total_cenas=total)

        t_din = estimar_momento_gatilho(txt, din["trecho"], dur, wts, t_base_wt) if din else 0.0
        t_est = estimar_momento_gatilho(txt, gat_st, dur, wts, t_base_wt) if n_st > 0 else 0.0
        m_humor = None if ocultar else _RE_HUMOR_QUEBRA_GELO.search(txt)
        t_humor = (
            estimar_momento_gatilho(txt, m_humor.group(0), dur, wts, t_base_wt)
            if m_humor
            else 0.0
        )

        cands.append({
            "idx": i,
            "txt": txt,
            "t_ini": t_ini,
            "dur": dur,
            "wts": wts,
            "t_base_wt": t_base_wt,
            "ocultar": ocultar,
            "din": din,
            "t_din": t_din,
            "n_st": n_st,
            "t_est": t_est,
            "humor_hit": bool(m_humor),
            "t_humor": t_humor,
        })

    # 1) Seleção anti-poluição de DINHEIRO (só entra quando há valor claro e sem flood)
    din_cands = [x for x in cands if x["din"] is not None]
    if vertical:
        din_cands_ord = sorted(din_cands, key=lambda x: (-int(x["din"]["valor"]), x["idx"]))
        usados_din_idx: list[int] = []
        for dc in din_cands_ord:
            if len(usados_din_idx) >= 2:
                break
            if any(abs(dc["idx"] - u) == 1 for u in usados_din_idx) and len(din_cands) > 2:
                continue
            usados_din_idx.append(dc["idx"])
    else:
        usados_din_idx = []
        last_t_din = -99.0
        prev_val = 0
        for dc in din_cands:
            t_abs = dc["t_ini"] + dc["t_din"]
            val_cur = int(dc["din"]["valor"])
            if (t_abs - last_t_din) >= 12.0 or (val_cur != prev_val and (t_abs - last_t_din) >= 7.0 and val_cur >= prev_val * 2):
                usados_din_idx.append(dc["idx"])
                last_t_din = t_abs
                prev_val = val_cur

    for idx_ok in usados_din_idx:
        dc = cands[idx_ok]
        planos[idx_ok]["dinheiro"] = dc["din"]
        planos[idx_ok]["t_dinheiro"] = dc["t_din"]
        planos[idx_ok]["dur_dinheiro"] = round(min(3.2, max(1.8, dc["dur"] - dc["t_din"])), 3)

    # 2) Seleção anti-poluição de ESTRELAS (1..6★, apenas clímax reais com espaçamento longo)
    st_cands = [x for x in cands if x["n_st"] >= 3]
    if vertical:
        st_cands_ord = sorted(st_cands, key=lambda x: (-x["n_st"], -x["idx"] if x["idx"] > 0 else -1))
        usados_st_idx: list[int] = []
        for sc in st_cands_ord:
            if len(usados_st_idx) >= 2:
                break
            if any(abs(sc["idx"] - u) == 1 for u in usados_st_idx) and len(st_cands) > 2:
                continue
            usados_st_idx.append(sc["idx"])
    else:
        max_st_cenas = max(1, min(int(round(total * 0.25)), max(2, total // 4))) if total >= 5 else 2
        st_cands_ord = sorted(st_cands, key=lambda x: (-x["n_st"], x["idx"]))
        selecionados_st: list[dict[str, Any]] = []
        for sc in st_cands_ord:
            if len(selecionados_st) >= max_st_cenas:
                break
            if total > 5 and sc["n_st"] < 4 and len(selecionados_st) >= 1:
                continue
            t_abs = sc["t_ini"] + sc["t_est"]
            if all(abs(t_abs - (s["t_ini"] + s["t_est"])) >= 20.0 for s in selecionados_st):
                selecionados_st.append(sc)
        usados_st_idx = [s["idx"] for s in selecionados_st]

    for idx_ok in usados_st_idx:
        sc = cands[idx_ok]
        n_s = int(sc["n_st"])
        dur_st = min(max(2.2, sc["dur"] - sc["t_est"]), n_s * 0.22 + 2.4)
        planos[idx_ok]["estrelas"] = n_s
        planos[idx_ok]["t_estrelas"] = sc["t_est"]
        planos[idx_ok]["dur_estrelas"] = round(max(1.8, dur_st), 3)

    # 3) Conquista estilo Game / +XP (assinatura visual exclusiva sem colisão com HUD da direita)
    conq_cands = [
        x for x in cands
        if (not x["ocultar"]) and x["idx"] > 0
        and not (_RE_CTA_PURO.search(x["txt"]) and x["din"] is None)
    ]
    max_conq = 1 if vertical else 3
    conq_selecionadas: list[dict[str, Any]] = []
    conq_ord = sorted(
        conq_cands,
        key=lambda x: (
            -(1 if x["din"] else 0) - (1 if x["n_st"] >= 4 else 0) - (1 if _RE_CONQ_DESAFIO.search(x["txt"]) else 0),
            -x["idx"] if vertical else x["idx"],
        ),
    )
    for cc in conq_ord:
        if len(conq_selecionadas) >= max_conq:
            break
        if all(abs(cc["t_ini"] - prev_c["t_ini"]) >= 45.0 for prev_c in conq_selecionadas):
            conq_selecionadas.append(cc)

    for cc in conq_selecionadas:
        i_c = cc["idx"]
        txt_c = cc["txt"]
        if _RE_CONQ_DESAFIO.search(txt_c):
            tit_c = "CHALLENGE CLEARED" if eh_en_hud else "DESAFIO CONCLUÍDO"
            sub_c = "+1000 XP"
        elif _RE_CONQ_ARQUIVO.search(txt_c):
            tit_c = "FILE UNLOCKED" if eh_en_hud else "ARQUIVO DESBLOQUEADO"
            sub_c = "+500 XP"
        else:
            tit_c = "SECRET REVEALED" if eh_en_hud else "SEGREDO REVELADO"
            sub_c = "+750 XP"
        planos[i_c]["conquista"] = {"titulo": tit_c, "sub": sub_c}
        planos[i_c]["t_conquista"] = 0.12 if vertical else 0.25
        planos[i_c]["dur_conquista"] = round(min(2.35, max(1.4, cc["dur"] - planos[i_c]["t_conquista"])), 3)

    # 4) Micro-pulso subliminar de Like + momento de humor quebra-gelo
    like_cands = [
        x for x in cands
        if (not x["ocultar"]) and x["idx"] > 0
        and (_RE_LIKE_GATILHO.search(x["txt"]) or x["humor_hit"] or x["din"] is not None or "like" in x["txt"].lower())
    ]
    if not like_cands and conq_selecionadas:
        like_cands = [conq_selecionadas[0]]
    max_like = 1 if vertical else 2
    like_selecionadas: list[dict[str, Any]] = []
    like_ord = sorted(
        like_cands,
        key=lambda x: (-(1 if x["humor_hit"] else 0) - (1 if x["din"] else 0), -x["idx"] if vertical else x["idx"]),
    )
    for lc in like_ord:
        if len(like_selecionadas) >= max_like:
            break
        if all(abs(lc["t_ini"] - prev_l["t_ini"]) >= 90.0 for prev_l in like_selecionadas):
            like_selecionadas.append(lc)

    for lc in like_selecionadas:
        i_l = lc["idx"]
        t_lk = 0.45
        m_lk = _RE_LIKE_GATILHO.search(lc["txt"])
        if m_lk:
            t_lk = max(0.35, min(max(0.45, lc["dur"] - 1.75), estimar_momento_gatilho(lc["txt"], m_lk.group(0), lc["dur"], lc["wts"], lc["t_base_wt"])))
        planos[i_l]["like_pulso"] = True
        planos[i_l]["t_like"] = round(t_lk, 3)
        planos[i_l]["dur_like"] = round(min(1.65, max(1.1, lc["dur"] - t_lk)), 3)

    last_hum_t = -99.0
    for cc in cands:
        if cc["humor_hit"]:
            t_abs_h = cc["t_ini"] + cc["t_humor"]
            if (t_abs_h - last_hum_t) >= (20.0 if vertical else 45.0):
                planos[cc["idx"]]["playful_sfx_t"] = round(max(0.05, cc["t_humor"]), 3)
                last_hum_t = t_abs_h

    return planos


def _desenhar_estrela_pil(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    raio_ext: float,
    ativa: bool,
    progresso_pop: float = 1.0,
) -> None:
    """Desenha uma estrela de 5 pontas estilo GTA com brilho dourado/branco quando ativa."""
    escala = 1.0 + (0.28 * math.sin(min(1.0, max(0.0, progresso_pop)) * math.pi) if ativa and progresso_pop < 1.0 else 0.0)
    r_ext = raio_ext * escala
    r_int = r_ext * 0.44
    pontos: list[tuple[float, float]] = []
    for k in range(10):
        ang = math.radians(-90 + k * 36)
        r = r_ext if k % 2 == 0 else r_int
        pontos.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))

    sombra = [(px + 2.0, py + 2.5) for px, py in pontos]
    draw.polygon(sombra, fill=(0, 0, 0, 210))
    if ativa:
        draw.polygon(pontos, fill=(250, 204, 21, 255), outline=(15, 23, 42, 255))
        pontos_miolo = [
            (cx + (px - cx) * 0.62, cy + (py - cy) * 0.62) for px, py in pontos
        ]
        draw.polygon(pontos_miolo, fill=(254, 240, 138, 235))
    else:
        draw.polygon(pontos, fill=(24, 24, 27, 155), outline=(212, 212, 216, 130))


def _fator_fade_janela(t_loc: float, dur_jan: float) -> float:
    """Entrada rápida (0.12s) e saída suave (0.35s) ao terminar a janela do HUD."""
    if t_loc < 0.0 or t_loc > dur_jan:
        return 0.0
    fi = min(1.0, t_loc / 0.12) if t_loc < 0.12 else 1.0
    fo = min(1.0, max(0.0, (dur_jan - t_loc) / 0.35)) if (dur_jan - t_loc) < 0.35 else 1.0
    return float(max(0.0, min(1.0, fi * fo)))


def _aplicar_blend_roi(out: np.ndarray, entry: tuple[int, int, int, int, np.ndarray, np.ndarray]) -> None:
    """Mescla overlay RGBA pré-multiplicado diretamente no recorte ROI da imagem BGR."""
    c_x1, c_x2, c_y1, c_y2, ov_bgr, alpha_mask = entry
    if c_y2 <= c_y1 or c_x2 <= c_x1 or c_y2 > out.shape[0] or c_x2 > out.shape[1]:
        return
    roi_bgr = out[c_y1:c_y2, c_x1:c_x2].astype(np.float32)
    out[c_y1:c_y2, c_x1:c_x2] = (roi_bgr * (1.0 - alpha_mask) + ov_bgr).astype(np.uint8)


def _obter_toast_conquista_roi(
    w: int,
    h: int,
    vertical: bool,
    titulo: str,
    sub: str,
    op_q: int,
    pop_q: int,
) -> tuple[int, int, int, int, np.ndarray, np.ndarray] | None:
    """Renderiza e cacheia pílula de conquista/XP no topo esquerdo sem colidir com dinheiro/estrelas."""
    ck = ("conq", w, h, vertical, titulo, sub, op_q, pop_q)
    if ck in _EXTRA_OV_CACHE:
        return _EXTRA_OV_CACHE[ck]

    f_tit = _carregar_fonte(21 if vertical else 19, preferir_impacto=False)
    f_sub = _carregar_fonte(23 if vertical else 21, preferir_impacto=True)
    tmp_d = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    tw_t = int(tmp_d.textlength(titulo, font=f_tit))
    tw_s = int(tmp_d.textlength(sub, font=f_sub))
    pill_w = min(465 if vertical else 420, max(220, max(tw_t, tw_s) + 92))
    pill_h = 68 if vertical else 62

    x1 = 36 if vertical else 56
    y1 = 148 if vertical else 66
    scale = 1.0 + (0.06 * math.sin((pop_q / 4.0) * math.pi) if pop_q < 4 else 0.0)
    pw_s = max(60, int(round(pill_w * scale)))
    ph_s = max(40, int(round(pill_h * scale)))

    ov = Image.new("RGBA", (pw_s + 8, ph_s + 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    d.rounded_rectangle([2, 2, pw_s + 2, ph_s + 2], radius=16, fill=(11, 18, 34, 215), outline=(250, 204, 21, 230), width=2)
    # Medalha dourada vetorial à esquerda
    cx_m, cy_m, rm = 32, 2 + ph_s // 2, 16
    d.ellipse([cx_m - rm, cy_m - rm, cx_m + rm, cy_m + rm], fill=(250, 204, 21, 245), outline=(254, 240, 138, 255), width=2)
    d.line([(cx_m - 6, cy_m), (cx_m - 1, cy_m + 5), (cx_m + 7, cy_m - 6)], fill=(15, 23, 42, 255), width=3)
    d.text((58, 9), titulo, font=f_tit, fill=(248, 250, 252, 255))
    d.text((58, 34 if vertical else 31), sub, font=f_sub, fill=(34, 197, 94, 255))

    ov_np = np.asarray(ov, dtype=np.uint8).copy()
    if op_q < 6:
        ov_np[:, :, 3] = (ov_np[:, :, 3].astype(np.float32) * (op_q / 6.0)).astype(np.uint8)
    nz_y, nz_x = np.where(ov_np[:, :, 3] > 0)
    if nz_y.size == 0:
        return None
    my0, my1 = int(nz_y.min()), int(nz_y.max()) + 1
    mx0, mx1 = int(nz_x.min()), int(nz_x.max()) + 1
    crop = ov_np[my0:my1, mx0:mx1]
    c_x1 = min(w - 1, x1 + mx0)
    c_x2 = min(w, x1 + mx1)
    c_y1 = min(h - 1, y1 + my0)
    c_y2 = min(h, y1 + my1)
    crop = crop[: max(0, c_y2 - c_y1), : max(0, c_x2 - c_x1)]
    alpha_mask = crop[:, :, 3:4].astype(np.float32) * (1.0 / 255.0)
    ov_bgr = crop[:, :, [2, 1, 0]].astype(np.float32) * alpha_mask
    if len(_EXTRA_OV_CACHE) >= 96:
        _EXTRA_OV_CACHE.clear()
    entry = (c_x1, c_x2, c_y1, c_y2, ov_bgr, alpha_mask)
    _EXTRA_OV_CACHE[ck] = entry
    return entry


def _obter_like_pulso_roi(
    w: int,
    h: int,
    vertical: bool,
    prog_q: int,
    op_q: int,
) -> tuple[int, int, int, int, np.ndarray, np.ndarray] | None:
    """Renderiza e cacheia micro-pulso subliminar de Like (+1 coração) flutuando sem bloquear textos."""
    ck = ("like", w, h, vertical, prog_q, op_q)
    if ck in _EXTRA_OV_CACHE:
        return _EXTRA_OV_CACHE[ck]

    tam = 76 if vertical else 68
    ov = Image.new("RGBA", (tam + 44, tam + 24), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    scale = 1.0 + (0.14 * math.sin((min(4, prog_q) / 4.0) * math.pi) if prog_q < 4 else 0.0)
    r_c = int(round((28 if vertical else 24) * scale))
    cx, cy = 36, (tam // 2) + 8
    d.ellipse([cx - r_c, cy - r_c, cx + r_c, cy + r_c], fill=(15, 23, 42, 210), outline=(239, 68, 68, 240), width=3)
    # Coração vetorial limpo
    hr = max(8, int(round(r_c * 0.44)))
    d.ellipse([cx - hr, cy - hr + 1, cx + 1, cy + 2], fill=(239, 68, 68, 255))
    d.ellipse([cx - 1, cy - hr + 1, cx + hr, cy + 2], fill=(239, 68, 68, 255))
    d.polygon([(cx - hr, cy - 1), (cx + hr, cy - 1), (cx, cy + hr + 3)], fill=(239, 68, 68, 255))
    f_plus = _carregar_fonte(24 if vertical else 21, preferir_impacto=True)
    d.text((cx + r_c + 6, cy - 14), "+1", font=f_plus, fill=(250, 204, 21, 255), stroke_width=2, stroke_fill=(10, 14, 24, 255))

    ov_np = np.asarray(ov, dtype=np.uint8).copy()
    if op_q < 6:
        ov_np[:, :, 3] = (ov_np[:, :, 3].astype(np.float32) * (op_q / 6.0)).astype(np.uint8)
    nz_y, nz_x = np.where(ov_np[:, :, 3] > 0)
    if nz_y.size == 0:
        return None
    my0, my1 = int(nz_y.min()), int(nz_y.max()) + 1
    mx0, mx1 = int(nz_x.min()), int(nz_x.max()) + 1
    crop = ov_np[my0:my1, mx0:mx1]

    y_float = int(round(22.0 * (prog_q / 8.0)))
    x_base = (w - 144) if vertical else (w - 178)
    y_base = (int(h * 0.44) - y_float) if vertical else (int(h * 0.74) - y_float)
    c_x1 = max(0, min(w - 1, x_base + mx0))
    c_x2 = min(w, x_base + mx1)
    c_y1 = max(0, min(h - 1, y_base + my0))
    c_y2 = min(h, y_base + my1)
    crop = crop[: max(0, c_y2 - c_y1), : max(0, c_x2 - c_x1)]
    alpha_mask = crop[:, :, 3:4].astype(np.float32) * (1.0 / 255.0)
    ov_bgr = crop[:, :, [2, 1, 0]].astype(np.float32) * alpha_mask
    if len(_EXTRA_OV_CACHE) >= 96:
        _EXTRA_OV_CACHE.clear()
    entry = (c_x1, c_x2, c_y1, c_y2, ov_bgr, alpha_mask)
    _EXTRA_OV_CACHE[ck] = entry
    return entry


def aplicar_hud_gta_frame(
    frame_bgr: np.ndarray,
    t_cena: float,
    dur_cena: float,
    texto: str = "",
    canal_id: str = "",
    formato: str = "16:9",
    ocultar: bool = False,
    dinheiro_cfg: dict[str, Any] | None = None,
    estrelas_alvo: int = 0,
    contexto_tema: str = "",
    cena_idx: int = 0,
    total_cenas: int = 1,
    plano_cena: dict[str, Any] | None = None,
) -> np.ndarray:
    """Desenha HUD estilo GTA (dinheiro verde + até 6 estrelas + conquista +XP + micro-pulso Like) na janela certa."""
    if frame_bgr is None or frame_bgr.size == 0 or ocultar or _canal_sem_hud(canal_id):
        return frame_bgr

    conq_cfg = None
    t_conq, dur_conq = 0.0, 2.2
    like_ativo = False
    t_like, dur_like = 0.0, 1.6

    if isinstance(plano_cena, dict):
        if plano_cena.get("ocultar_hud"):
            return frame_bgr
        din = plano_cena.get("dinheiro")
        t_din = float(plano_cena.get("t_dinheiro") or 0.0)
        dur_din = float(plano_cena.get("dur_dinheiro") or 3.2)
        n_stars = int(plano_cena.get("estrelas") or 0)
        t_est = float(plano_cena.get("t_estrelas") or 0.0)
        dur_est = float(plano_cena.get("dur_estrelas") or (n_stars * 0.22 + 2.4))
        conq_cfg = plano_cena.get("conquista")
        t_conq = float(plano_cena.get("t_conquista") or 0.0)
        dur_conq = float(plano_cena.get("dur_conquista") or 2.2)
        like_ativo = bool(plano_cena.get("like_pulso"))
        t_like = float(plano_cena.get("t_like") or 0.0)
        dur_like = float(plano_cena.get("dur_like") or 1.6)
    else:
        din = dinheiro_cfg if isinstance(dinheiro_cfg, dict) and dinheiro_cfg.get("valor") else extrair_valor_monetario(texto)
        t_din = 0.0
        dur_din = max(3.2, float(dur_cena or 3.2))
        n_stars = int(estrelas_alvo) if int(estrelas_alvo or 0) > 0 else calcular_nivel_estrelas(
            texto, idx=cena_idx, total_cenas=total_cenas, contexto_tema=contexto_tema
        )
        t_est = 0.0
        dur_est = max(3.5, float(dur_cena or 3.5))

    show_din = bool(din and (t_din <= t_cena <= (t_din + dur_din)))
    show_stars = bool(n_stars > 0 and (t_est <= t_cena <= (t_est + dur_est)))
    show_conq = bool(isinstance(conq_cfg, dict) and conq_cfg.get("titulo") and (t_conq <= t_cena <= (t_conq + dur_conq)))
    show_like = bool(like_ativo and (t_like <= t_cena <= (t_like + dur_like)))
    if not show_din and not show_stars and not show_conq and not show_like:
        return frame_bgr

    t_loc_din = max(0.0, t_cena - t_din) if show_din else 0.0
    t_loc_est = max(0.0, t_cena - t_est) if show_stars else 0.0
    t_loc_conq = max(0.0, t_cena - t_conq) if show_conq else 0.0
    t_loc_like = max(0.0, t_cena - t_like) if show_like else 0.0
    op_din = _fator_fade_janela(t_loc_din, dur_din) if show_din else 0.0
    op_est = _fator_fade_janela(t_loc_est, dur_est) if show_stars else 0.0
    op_conq = _fator_fade_janela(t_loc_conq, dur_conq) if show_conq else 0.0
    op_like = _fator_fade_janela(t_loc_like, dur_like) if show_like else 0.0
    op_global = max(op_din, op_est, op_conq, op_like)
    if op_global <= 0.03:
        return frame_bgr
    op_din_q = int(round(op_din * 6))
    op_est_q = int(round(op_est * 6))
    op_conq_q = int(round(op_conq * 6))
    op_like_q = int(round(op_like * 6))

    h, w = frame_bgr.shape[:2]
    vertical = str(formato).strip() == "9:16" or h > w

    cached = None
    if (show_din and op_din_q > 0) or (show_stars and op_est_q > 0):
        right_margin = 42 if vertical else 56
        start_y = 250 if vertical else 66
        roi_w = min(w, 680 if vertical else 740)
        roi_x1 = max(0, w - roi_w)
        roi_y1 = max(0, start_y - 16)
        roi_y2 = min(h, start_y + (310 if vertical else 260))
        if roi_y2 > roi_y1 and w > roi_x1:
            star_states: tuple[tuple[bool, int], ...] = ()
            if show_stars and op_est_q > 0:
                st_list: list[tuple[bool, int]] = []
                for i in range(6):
                    t_on = i * 0.22
                    ativa = i < n_stars and t_loc_est >= t_on
                    pop_q = min(4, max(0, int(round(((t_loc_est - t_on) / 0.16) * 4)))) if ativa else 0
                    st_list.append((ativa, pop_q))
                star_states = tuple(st_list)

            txt_counter = ""
            badge_txt = ""
            show_badge = False
            alpha_b = 0
            if show_din and op_din_q > 0 and din:
                valor_alvo = int(din["valor"])
                moeda = str(din.get("moeda") or "USD")
                prog = min(1.0, max(0.0, t_loc_din / 0.80))
                eased = 1.0 - (1.0 - prog) ** 3
                valor_atual = max(1, int(round(valor_alvo * (0.12 + 0.88 * eased)))) if prog < 1.0 else valor_alvo
                txt_counter, badge_curto = _formatar_moeda(valor_atual, moeda)
                badge_txt = str(din.get("badge") or badge_curto)
                show_badge = t_loc_din <= min(max(1.6, dur_din * 0.65), 2.5)
                if show_badge:
                    pulso = 0.8 + 0.2 * math.sin(t_loc_din * 8.0)
                    alpha_b = int(round(255 * min(1.0, pulso) / 24.0)) * 24

            cache_key = (
                w, h, vertical,
                n_stars if show_stars else 0, star_states, op_est_q,
                txt_counter, badge_txt if show_badge else "", alpha_b, op_din_q,
            )
            cached = _HUD_OV_CACHE.get(cache_key)
            if cached is None:
                overlay = Image.new("RGBA", (w - roi_x1, roi_y2 - roi_y1), (0, 0, 0, 0))
                lx_right = (w - roi_x1) - right_margin
                cur_y = start_y - roi_y1

                if show_stars and star_states:
                    ov_st = Image.new("RGBA", overlay.size, (0, 0, 0, 0))
                    d_st = ImageDraw.Draw(ov_st)
                    star_r = 19 if vertical else 16
                    gap = 42 if vertical else 38
                    total_w = gap * 5 + star_r * 2 + 32
                    pill_x1 = max(8, lx_right - total_w)
                    pill_x2 = lx_right
                    pill_y1 = cur_y
                    pill_y2 = cur_y + (star_r * 2 + 16)
                    d_st.rounded_rectangle(
                        [pill_x1, pill_y1, pill_x2, pill_y2],
                        radius=15,
                        fill=(10, 12, 18, 168),
                        outline=(250, 204, 21, 115),
                        width=2,
                    )
                    start_cx = pill_x1 + 16 + star_r
                    cy = (pill_y1 + pill_y2) * 0.5
                    for i in range(6):
                        ativa, pop_q = star_states[i]
                        _desenhar_estrela_pil(d_st, start_cx + i * gap, cy, star_r, ativa=ativa, progresso_pop=pop_q / 4.0)
                    if op_est_q < 6:
                        arr_s = np.asarray(ov_st, dtype=np.uint8).copy()
                        arr_s[:, :, 3] = (arr_s[:, :, 3].astype(np.float32) * (op_est_q / 6.0)).astype(np.uint8)
                        ov_st = Image.fromarray(arr_s, "RGBA")
                    overlay = Image.alpha_composite(overlay, ov_st)
                    cur_y = pill_y2 + 10

                if show_din and txt_counter:
                    ov_dn = Image.new("RGBA", overlay.size, (0, 0, 0, 0))
                    d_dn = ImageDraw.Draw(ov_dn)
                    fonte_cash = _carregar_fonte(54 if vertical else 44, preferir_impacto=True)
                    fonte_badge = _carregar_fonte(28 if vertical else 23, preferir_impacto=False)

                    bbox = d_dn.textbbox((0, 0), txt_counter, font=fonte_cash, stroke_width=4)
                    tw = bbox[2] - bbox[0]
                    th = bbox[3] - bbox[1]

                    box_x1 = max(8, lx_right - tw - 28)
                    box_x2 = lx_right
                    box_y1 = cur_y
                    box_y2 = cur_y + th + 20

                    d_dn.rounded_rectangle(
                        [box_x1, box_y1, box_x2, box_y2],
                        radius=14,
                        fill=(8, 22, 14, 175),
                        outline=(34, 197, 94, 170),
                        width=2,
                    )
                    d_dn.text(
                        (box_x2 - 14 - tw, box_y1 + 6),
                        txt_counter,
                        font=fonte_cash,
                        fill=(34, 197, 94, 255),
                        stroke_width=4,
                        stroke_fill=(5, 10, 8, 255),
                    )

                    if show_badge:
                        b_box = d_dn.textbbox((0, 0), badge_txt, font=fonte_badge, stroke_width=2)
                        bw = b_box[2] - b_box[0]
                        bh = b_box[3] - b_box[1]
                        bx1 = max(8, lx_right - bw - 22)
                        by1 = box_y2 + 8
                        d_dn.rounded_rectangle(
                            [bx1, by1, lx_right, by1 + bh + 12],
                            radius=10,
                            fill=(22, 163, 74, min(230, alpha_b)),
                            outline=(187, 247, 208, 220),
                            width=2,
                        )
                        d_dn.text(
                            (bx1 + 11, by1 + 4),
                            badge_txt,
                            font=fonte_badge,
                            fill=(240, 253, 244, alpha_b),
                            stroke_width=2,
                            stroke_fill=(5, 46, 22, 255),
                        )
                    if op_din_q < 6:
                        arr_d = np.asarray(ov_dn, dtype=np.uint8).copy()
                        arr_d[:, :, 3] = (arr_d[:, :, 3].astype(np.float32) * (op_din_q / 6.0)).astype(np.uint8)
                        ov_dn = Image.fromarray(arr_d, "RGBA")
                    overlay = Image.alpha_composite(overlay, ov_dn)

                ov_np = np.asarray(overlay, dtype=np.uint8)
                nz_y, nz_x = np.where(ov_np[:, :, 3] > 0)
                if nz_y.size > 0:
                    my0, my1 = int(nz_y.min()), int(nz_y.max()) + 1
                    mx0, mx1 = int(nz_x.min()), int(nz_x.max()) + 1
                    crop = ov_np[my0:my1, mx0:mx1]
                    c_x1 = roi_x1 + mx0
                    c_x2 = roi_x1 + mx1
                    c_y1 = roi_y1 + my0
                    c_y2 = roi_y1 + my1
                    alpha_mask = crop[:, :, 3:4].astype(np.float32) * (1.0 / 255.0)
                    ov_bgr = crop[:, :, [2, 1, 0]].astype(np.float32) * alpha_mask
                    if len(_HUD_OV_CACHE) >= 192:
                        _HUD_OV_CACHE.clear()
                    cached = (c_x1, c_x2, c_y1, c_y2, ov_bgr, alpha_mask)
                    _HUD_OV_CACHE[cache_key] = cached

    conq_entry = None
    if show_conq and op_conq_q > 0 and isinstance(conq_cfg, dict):
        pop_cq = min(4, max(0, int(round((t_loc_conq / 0.24) * 4))))
        conq_entry = _obter_toast_conquista_roi(
            w, h, vertical, str(conq_cfg.get("titulo") or ""), str(conq_cfg.get("sub") or "+500 XP"), op_conq_q, pop_cq
        )

    like_entry = None
    if show_like and op_like_q > 0:
        prog_lk_q = min(8, max(0, int(round((t_loc_like / max(0.4, dur_like)) * 8))))
        like_entry = _obter_like_pulso_roi(w, h, vertical, prog_lk_q, op_like_q)

    if cached is None and conq_entry is None and like_entry is None:
        return frame_bgr

    out = frame_bgr.copy()
    if cached is not None:
        _aplicar_blend_roi(out, cached)
    if conq_entry is not None:
        _aplicar_blend_roi(out, conq_entry)
    if like_entry is not None:
        _aplicar_blend_roi(out, like_entry)
    return out


def gerar_eventos_sfx_hud_gta(
    cenas: list[dict[str, Any]],
    canal_id: str = "",
    contexto_tema: str = "",
    formato: str = "16:9",
    planos_hud: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Agenda SFX (cash_hit, star_fill 0.22s, wanted_secret, xp_level_up, mission_passed, like_pop, playful_wink)."""
    if not cenas or _canal_sem_hud(canal_id):
        return []

    planos = planos_hud if (isinstance(planos_hud, list) and len(planos_hud) == len(cenas)) else planejar_momentos_hud_gta(
        cenas, canal_id=canal_id, tema=contexto_tema, formato=formato
    )

    eventos: list[dict[str, Any]] = []
    ultimo_wanted_t = -99.0
    mission_usado = False

    for cena, pl in zip(cenas, planos):
        if pl.get("ocultar_hud"):
            continue
        t0 = float(
            cena.get("t_inicio")
            if cena.get("t_inicio") is not None
            else (cena.get("start") if cena.get("start") is not None else 0.0)
        )

        if pl.get("dinheiro"):
            t_abs_din = t0 + float(pl.get("t_dinheiro") or 0.0)
            eventos.append({"t": round(max(0.02, t_abs_din + 0.02), 3), "sfx": "cash_hit", "vol": 0.44})

        n_stars = int(pl.get("estrelas") or 0)
        if n_stars > 0:
            t_abs_est = t0 + float(pl.get("t_estrelas") or 0.0)
            for si in range(n_stars):
                eventos.append({
                    "t": round(max(0.02, t_abs_est + si * 0.22), 3),
                    "sfx": "star_fill",
                    "vol": round(min(0.40, 0.24 + si * 0.025), 3),
                })
            if n_stars >= 4 and (t_abs_est - ultimo_wanted_t) >= 8.0:
                eventos.append({"t": round(max(0.02, t_abs_est + 0.12), 3), "sfx": "wanted_secret", "vol": 0.28})
                ultimo_wanted_t = t_abs_est

        if pl.get("conquista"):
            t_abs_conq = t0 + float(pl.get("t_conquista") or 0.0)
            eventos.append({"t": round(max(0.02, t_abs_conq + 0.02), 3), "sfx": "xp_level_up", "vol": 0.36})
            if not mission_usado and (n_stars >= 4 or pl.get("dinheiro")):
                eventos.append({"t": round(max(0.02, t_abs_conq + 0.18), 3), "sfx": "mission_passed", "vol": 0.32})
                mission_usado = True

        if pl.get("like_pulso"):
            t_abs_lk = t0 + float(pl.get("t_like") or 0.0)
            eventos.append({"t": round(max(0.02, t_abs_lk + 0.02), 3), "sfx": "like_pop", "vol": 0.34})

        t_pl = float(pl.get("playful_sfx_t") or 0.0)
        if t_pl > 0.0:
            eventos.append({"t": round(max(0.02, t0 + t_pl), 3), "sfx": "playful_wink", "vol": 0.34})

    return eventos
