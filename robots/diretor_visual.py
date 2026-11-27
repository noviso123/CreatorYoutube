"""Agente Diretor Visual autônomo: planejamento cena a cena com filtro anti-homônimos."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

# Regras determinísticas contra homônimos e falsos positivos de busca visual
ANTI_HOMONIMOS: dict[str, dict[str, list[str]]] = {
    "stargate": {
        "forbid": [
            "sg-1", "sg1", "tv series", "atlantis", "sgu", "stargate universe",
            "richard dean", "telford", "teal'c", "tealc", "wormhole", "sci-fi movie",
            "mgm", "syfy", "jack o'neill", "goa'uld",
            "psicotecnico", "psicotécnico", "detran", "star citizen", "crytek", "mapreduce",
        ],
        "prefer": ["cia", "declassified", "document", "remote viewing", "pentagon", "military", "archive"],
        "default_query": "CIA Stargate Project declassified document archive",
    },
    "tesla": {
        "forbid": [
            "elon musk", "model 3", "model s", "model x", "model y", "cybertruck",
            "spacex", "autopilot", "gigafactory", "supercharger", "electric car", "roadster",
        ],
        "prefer": ["nikola tesla", "wardenclyffe", "coil", "1943", "vintage laboratory", "fbi"],
        "default_query": "Nikola Tesla historical laboratory vintage archive",
    },
    "cavaleiro negro": {
        "forbid": [
            "batman", "dark knight", "gotham", "bruce wayne", "christopher nolan",
            "joker", "medieval knight", "armor", "sword", "crusader",
        ],
        "prefer": ["nasa", "satellite", "orbit", "sts-88", "space", "shuttle"],
        "default_query": "Black Knight satellite NASA STS-88 space orbit",
    },
    "black knight": {
        "forbid": [
            "batman", "dark knight", "gotham", "bruce wayne", "christopher nolan",
            "joker", "medieval knight", "armor", "sword", "crusader",
        ],
        "prefer": ["nasa", "satellite", "orbit", "sts-88", "space", "shuttle"],
        "default_query": "Black Knight satellite NASA STS-88 space orbit",
    },
    "mkultra": {
        "forbid": ["mortal kombat", "sub-zero", "scorpion", "raiden", "fatality", "video game"],
        "prefer": ["cia", "declassified", "memo", "archive", "document", "experiment"],
        "default_query": "CIA MKUltra declassified government archive memo",
    },
    "mk-ultra": {
        "forbid": ["mortal kombat", "sub-zero", "scorpion", "raiden", "fatality", "video game"],
        "prefer": ["cia", "declassified", "memo", "archive", "document", "experiment"],
        "default_query": "CIA MKUltra declassified government archive memo",
    },
    "matrix": {
        "forbid": ["keanu reeves", "neo", "morpheus", "trinity", "wachowski", "agent smith", "movie poster"],
        "prefer": ["glitch", "simulation", "optical illusion", "cctv", "reality"],
        "default_query": "digital glitch reality illusion surveillance scene",
    },
}

_STOPWORDS_PT_EN = {
    "o", "a", "os", "as", "um", "uma", "de", "do", "da", "dos", "das", "em", "no", "na", "para",
    "por", "com", "sem", "que", "se", "e", "ou", "como", "the", "and", "of", "in", "to", "for", "with",
}

GLOBAL_FORBID_UI: list[str] = [
    "vscode", "visual studio", "fabrikam", "unit test", "subscribe button", "youtube subscribe",
    "yourprofilename", "channel name", "youtube template", "like comment subscribe",
    "notification bell icon", "click subscribe", "red subscribe", "subscribe banner",
    "github actions", "infpokid", "visual countdown timer", "kitchen timer", "desk timer",
]

_RE_CTA_UI = re.compile(
    r"(inscrev|siga\s+o\s+canal|subscribe|pr[oó]ximo\s+(desafio|arquivo)|amanh[ãa]\s+tem|"
    r"youtube\s+subscribe|subscribe\s+button|channel\s+name|yourprofilename|vscode|fabrikam|unit\s+test)",
    re.IGNORECASE,
)

_RE_QUERY_UI_GENERICA = re.compile(
    r"\b(subscribe|youtube|channel|bell|button|follow|like|template|banner|vscode|fabrikam)\b",
    re.IGNORECASE,
)


def _normalizar_cenas_entrada(cenas_ou_blocos: list[Any]) -> list[dict[str, Any]]:
    """Normaliza blocos do Short ou sentences do vídeo longo para formato único."""
    out: list[dict[str, Any]] = []
    for i, item in enumerate(cenas_ou_blocos or []):
        if isinstance(item, dict):
            txt = str(item.get("fala") or item.get("text") or item.get("texto") or "").strip()
            vq = str(item.get("busca_visual") or item.get("visual_query") or "").strip()
        else:
            txt = str(item or "").strip()
            vq = ""
        out.append({"indice": i, "texto": txt, "busca_visual_original": vq})
    return out


def _regras_anti_homonimo_para_texto(texto_base: str) -> tuple[list[str], list[str], str]:
    """Coleta palavras proibidas, preferidas e query âncora a partir dos gatilhos conhecidos."""
    low = (texto_base or "").lower()
    forbid: list[str] = []
    prefer: list[str] = []
    default_q = ""
    for gatilho, cfg in ANTI_HOMONIMOS.items():
        if gatilho in low:
            for w in cfg.get("forbid", []):
                if w not in forbid:
                    forbid.append(w)
            for w in cfg.get("prefer", []):
                if w not in prefer:
                    prefer.append(w)
            if not default_q:
                default_q = str(cfg.get("default_query") or "")
    return forbid, prefer, default_q


def _ancora_tema_documental(tema: str, fallback_q: str = "") -> str:
    """Gera query documental limpa ancorada no tema quando há homônimo ou risco de CTA genérico."""
    if fallback_q and not _RE_QUERY_UI_GENERICA.search(fallback_q):
        return fallback_q
    palavras = [
        p for p in re.findall(r"[\wÀ-ÿ-]+", tema or "")
        if p.lower() not in _STOPWORDS_PT_EN and not re.fullmatch(r"\d+|segundos?|seconds?", p, re.I)
    ]
    nucleo = " ".join(palavras[:5]).strip() or (tema or "secret archive").strip()
    return f"{nucleo} archive cinematic documentary".strip()[:95]


def _sanitizar_query_visual(
    query: str,
    tema: str,
    prefer: list[str],
    fallback_q: str,
    texto_cena: str = "",
) -> str:
    """Garante que a busca visual não contenha termos proibidos, UI de inscrição genérica ou homônimos."""
    q = re.sub(r"\s+", " ", (query or "").strip())
    low_q = q.lower()
    low_tema = (tema or "").lower()
    ancora_segura = _ancora_tema_documental(tema, fallback_q)

    # Ancora blocos de CTA/inscrição ou queries genéricas de UI/IDE diretamente no tema documental
    if _RE_CTA_UI.search(texto_cena or "") or _RE_CTA_UI.search(low_q) or _RE_QUERY_UI_GENERICA.search(low_q):
        q = ancora_segura
        low_q = q.lower()

    # Se contiver termo proibido de algum homônimo ativo no tema, ou literal de contagem regressiva, substitui pela query segura
    if re.search(r"(five\s+four\s+three|cinco\s+quatro\s+tr[eê]s|visual\s+attention\s+test|countdown\s+timer)", low_q, re.IGNORECASE):
        q = ancora_segura or "CIA Stargate Project Fort Meade declassified archive"
        low_q = q.lower()
    for gatilho, cfg in ANTI_HOMONIMOS.items():
        if gatilho in low_tema or gatilho in low_q:
            if any(bad in low_q for bad in cfg.get("forbid", [])):
                q = str(cfg.get("default_query") or ancora_segura or q)
                low_q = q.lower()

    if not q or len(q.split()) < 2:
        q = ancora_segura or tema

    # Garante contexto mínimo quando o tema dispara algum desambiguador
    if prefer and not any(p.split()[0] in q.lower() for p in prefer[:3]):
        q = f"{q} {prefer[0]}".strip()

    return q[:110].strip()


def _fallback_plano_deterministico(tema: str, cenas_norm: list[dict[str, Any]], canal_id: str) -> dict[str, Any]:
    """Fallback rápido e 100% determinístico caso a chamada ao LLM falhe ou esteja indisponível."""
    forbid_tema, prefer_tema, default_q = _regras_anti_homonimo_para_texto(tema)
    forbid_tema = list(dict.fromkeys(forbid_tema + GLOBAL_FORBID_UI))
    cenas_out: list[dict[str, Any]] = []
    for c in cenas_norm:
        idx = c["indice"]
        txt = c["texto"]
        forbid_c, prefer_c, def_c = _regras_anti_homonimo_para_texto(f"{tema} {txt}")
        forbid_all = list(dict.fromkeys(GLOBAL_FORBID_UI + forbid_tema + forbid_c))
        prefer_all = list(dict.fromkeys(prefer_tema + prefer_c))
        vq = _sanitizar_query_visual(
            c["busca_visual_original"] or default_q or def_c or tema,
            tema,
            prefer_all,
            default_q or tema,
            texto_cena=txt,
        )
        tipo = "clipe" if (idx in (0, 2, 5) or idx % 4 == 1) else "foto"
        if any(k in txt.lower() for k in ("documento", "arquivo", "memo", "patente", "registro")):
            tipo = "foto"
        cenas_out.append(
            {
                "indice": idx,
                "busca_visual": vq,
                "tipo_preferido": tipo,
                "palavras_proibidas": forbid_all,
                "palavras_obrigatorias": prefer_all[:3],
                "justificativa": "Plano determinístico com desambiguação anti-homônimos e âncora documental em CTA.",
            }
        )
    return {
        "tema": tema,
        "canal_id": canal_id,
        "palavras_proibidas": forbid_tema,
        "cenas": cenas_out,
        "fonte": "fallback_deterministico",
    }


def gerar_plano_visual(
    tema: str,
    cenas_ou_blocos: list[Any],
    canal_id: str = "",
    out_path: str | Path | None = None,
    formato: str = "16:9",
) -> dict[str, Any]:
    """Gera plano_visual.json cena a cena alinhado ao tema/roteiro e livre de homônimos."""
    cenas_norm = _normalizar_cenas_entrada(cenas_ou_blocos)
    forbid_tema, prefer_tema, default_q = _regras_anti_homonimo_para_texto(tema)
    plano_final = _fallback_plano_deterministico(tema, cenas_norm, canal_id)

    try:
        try:
            from robots.free_claude import chamar_claude_json
        except ImportError:
            from free_claude import chamar_claude_json  # type: ignore

        resumo_cenas = "\n".join(
            f"- Cena {c['indice']}: texto=\"{c['texto'][:180]}\" | busca_atual=\"{c['busca_visual_original']}\""
            for c in cenas_norm[:28]
        )
        prompt = f"""Você é o DIRETOR VISUAL SÊNIOR do canal "{canal_id or 'geral'}" ({formato}).
Analise o tema e TODAS as cenas abaixo para produzir um plano visual ultra preciso em inglês para busca de fotos/clipes sem homônimos errados.

Tema central: "{tema}"
Exemplos de homônimos PROIBIDOS quando aplicável:
- Se tema fala de CIA/Stargate/Remote Viewing: PROIBA "sg-1", "sg1", "tv series", "atlantis", "richard dean", "telford", "wormhole".
- Se tema fala de Nikola Tesla / 1943 / patentes: PROIBA "elon musk", "model 3", "cybertruck", "spacex", "electric car".
- Se tema fala de Satélite Cavaleiro Negro / Black Knight NASA: PROIBA "batman", "gotham", "dark knight", "medieval knight".
- Se tema fala de MKUltra CIA: PROIBA "mortal kombat", "sub-zero", "scorpion".
- Para blocos finais de inscrição/CTA: NUNCA gere queries de botão 'subscribe', YouTube UI ou telas de software; gere sempre uma cena documental/cinematográfica do mesmo tema do vídeo.

Cenas:
{resumo_cenas}

Retorne APENAS JSON válido neste formato exato:
{{
  "palavras_proibidas": ["lista global de termos errados para rejeitar no titulo/url"],
  "cenas": [
    {{
      "indice": 0,
      "busca_visual": "3 a 6 palavras em ingles hiper-especificas e desambiguadas",
      "tipo_preferido": "foto ou clipe",
      "palavras_proibidas": ["termos proibidos desta cena"],
      "palavras_obrigatorias": ["1 a 3 termos de contexto positivo"],
      "justificativa": "curta explicacao"
    }}
  ]
}}"""
        resp = chamar_claude_json(
            prompt=prompt,
            system="Retorne exclusivamente JSON válido em UTF-8, sem markdown nem comentários extras.",
            perfil="padrao",
        )
        if isinstance(resp, dict) and isinstance(resp.get("cenas"), list) and resp["cenas"]:
            mapa_ia: dict[int, dict[str, Any]] = {}
            for item in resp["cenas"]:
                if isinstance(item, dict) and item.get("indice") is not None:
                    mapa_ia[int(item["indice"])] = item

            proibidas_ia = [
                str(x).strip().lower()
                for x in (resp.get("palavras_proibidas") or [])
                if str(x).strip()
            ]
            forbid_global = list(dict.fromkeys(GLOBAL_FORBID_UI + forbid_tema + proibidas_ia))
            try:
                from robots import aprendizado_continuo as _AP_DIR
                ap_fb = _AP_DIR.obter_forbid_aprendidos(canal_id)
                if ap_fb:
                    forbid_global = list(dict.fromkeys(forbid_global + [str(x).strip().lower() for x in ap_fb if str(x).strip()]))
            except Exception:
                pass
            cenas_merged: list[dict[str, Any]] = []
            for base_c in plano_final["cenas"]:
                idx = base_c["indice"]
                txt_base = cenas_norm[idx]["texto"] if idx < len(cenas_norm) else ""
                ia_c = mapa_ia.get(idx) or {}
                proib_c = [
                    str(x).strip().lower()
                    for x in (ia_c.get("palavras_proibidas") or [])
                    if str(x).strip()
                ]
                obrig_c = [
                    str(x).strip().lower()
                    for x in (ia_c.get("palavras_obrigatorias") or [])
                    if str(x).strip()
                ]
                vq_ia = str(ia_c.get("busca_visual") or base_c["busca_visual"]).strip()
                vq_ok = _sanitizar_query_visual(
                    vq_ia,
                    tema,
                    prefer_tema + obrig_c,
                    default_q or base_c["busca_visual"],
                    texto_cena=txt_base,
                )
                tipo_p = str(ia_c.get("tipo_preferido") or base_c["tipo_preferido"]).strip().lower()
                if tipo_p not in ("foto", "clipe", "card"):
                    tipo_p = base_c["tipo_preferido"]
                cenas_merged.append(
                    {
                        "indice": idx,
                        "busca_visual": vq_ok,
                        "tipo_preferido": tipo_p,
                        "palavras_proibidas": list(dict.fromkeys(forbid_global + base_c["palavras_proibidas"] + proib_c)),
                        "palavras_obrigatorias": list(dict.fromkeys(base_c["palavras_obrigatorias"] + obrig_c))[:4],
                        "justificativa": str(ia_c.get("justificativa") or base_c["justificativa"]).strip()[:180],
                    }
                )
            plano_final = {
                "tema": tema,
                "canal_id": canal_id,
                "palavras_proibidas": forbid_global,
                "cenas": cenas_merged,
                "fonte": "diretor_visual_ia",
            }
    except Exception:
        pass

    if out_path:
        try:
            p = Path(out_path)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(plano_final, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    return plano_final


def filtrar_candidato_por_plano(
    titulo: str,
    url: str = "",
    query: str = "",
    plano_visual: dict[str, Any] | None = None,
    tema: str = "",
    cena_idx: int | None = None,
) -> tuple[bool, str]:
    """Rejeita candidatos (fotos/clipes) contaminados por homônimos ou termos proibidos."""
    alvo = f"{titulo or ''} {url or ''}".lower()
    if not alvo.strip():
        return True, "ok"

    tema_ref = tema or (plano_visual or {}).get("tema") or ""
    proibidas: list[str] = list(GLOBAL_FORBID_UI)
    try:
        from robots import aprendizado_continuo as _AP_FLT
        forbid_ap = _AP_FLT.obter_forbid_aprendidos()
        if forbid_ap:
            for x in forbid_ap:
                xs = str(x).strip().lower()
                if xs and xs not in proibidas:
                    proibidas.append(xs)
    except Exception:
        pass
    forbid_auto, _, _ = _regras_anti_homonimo_para_texto(f"{tema_ref} {query}")
    for w in forbid_auto:
        if w not in proibidas:
            proibidas.append(w)

    if isinstance(plano_visual, dict):
        for w in plano_visual.get("palavras_proibidas") or []:
            ws = str(w).strip().lower()
            if ws and ws not in proibidas:
                proibidas.append(ws)
        if cena_idx is not None:
            for c in plano_visual.get("cenas") or []:
                if isinstance(c, dict) and c.get("indice") == cena_idx:
                    for w in c.get("palavras_proibidas") or []:
                        ws = str(w).strip().lower()
                        if ws and ws not in proibidas:
                            proibidas.append(ws)

    for kw in proibidas:
        if not kw:
            continue
        # Para termos curtos (ex: sg1, neo), exige fronteira de palavra; compostos usa substring
        if len(kw) <= 4 and " " not in kw and "-" not in kw:
            if re.search(rf"\b{re.escape(kw)}\b", alvo):
                return False, f"bloqueado_homonimo:{kw}"
        elif kw in alvo:
            return False, f"bloqueado_homonimo:{kw}"

    return True, "ok"
