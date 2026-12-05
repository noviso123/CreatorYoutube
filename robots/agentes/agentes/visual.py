"""Agente Visual — plano visual cena a cena (mapa p/ diretor_visual.py).

100% determinístico, em Python puro: traduz o tema e as cenas de
português para inglês por dicionário local (com fallback para o banco
``bancos/traducao_visual.py``, se existir) e aplica as regras
anti-homônimos lidas de ``diretor_visual.py`` (tabela embutida aqui,
sem importar aquele arquivo). Tenta primeiro o template
determinístico de ``compat`` (perfil "visual"); qualquer falha cai
para o plano local. Nunca há chamada externa.

Autonomia: valida a própria saída item a item (cenas não vazias, cada
cena com busca visual sem termo proibido) e repara o que faltar —
sem tema ou sem cenas, usa tema/cenas padrão e registra
``"recuperado": true``.
"""
from __future__ import annotations

import re

from .base import AgenteBase, TEMA_PADRAO

try:  # interface nova (núcleo reescrito em paralelo)
    from ..compat import chamar_agente_json
except Exception:  # pragma: no cover - compat antiga / outro layout
    try:
        from robots.agentes.compat import chamar_agente_json  # type: ignore
    except Exception:
        try:
            from agentes.compat import chamar_agente_json  # type: ignore
        except Exception:
            chamar_agente_json = None  # type: ignore

# Fallback inline mínimo caso robots/agentes/bancos/traducao_visual.py
# ainda não exista quando este arquivo rodar.
try:
    from ..bancos.traducao_visual import TRADUCAO_VISUAL as _TRADUCAO_BANCO  # type: ignore
except Exception:
    try:
        from robots.agentes.bancos.traducao_visual import TRADUCAO_VISUAL as _TRADUCAO_BANCO  # type: ignore
    except Exception:
        _TRADUCAO_BANCO = None  # type: ignore

_TRADUCAO_FALLBACK: dict[str, str] = {
    "mistério": "mystery", "mistérios": "mysteries", "segredo": "secret",
    "segredos": "secrets", "história": "history", "historia": "history",
    "arquivo": "archive", "arquivos": "archive", "documento": "document",
    "documentos": "documents", "governo": "government", "militar": "military",
    "projeto": "project", "experimento": "experiment", "satélite": "satellite",
    "satelite": "satellite", "espaço": "space", "espaco": "space",
    "laboratório": "laboratory", "laboratorio": "laboratory",
    "cientista": "scientist", "cidade": "city", "noite": "night",
    "floresta": "forest", "mar": "sea", "oceano": "ocean",
    "homem": "man", "mulher": "woman", "criança": "child", "crianca": "child",
    "olhos": "eyes", "rosto": "face", "mãos": "hands", "maos": "hands",
    "luz": "light", "sombra": "shadow", "porta": "door", "casa": "house",
    "prédio": "building", "predio": "building", "rua": "street",
    "tempo": "time", "relógio": "clock", "relogio": "clock",
    "tesla": "Nikola Tesla", "stargate": "Stargate Project",
    "cavaleiro negro": "Black Knight satellite",
    "black knight": "Black Knight satellite", "mkultra": "MKUltra",
    "matrix": "digital glitch reality",
}

# Regras anti-homônimos (mesma tabela de diretor_visual.py, lida como
# referência; embutida aqui para o agente ser autocontido).
ANTI_HOMONIMOS: dict[str, dict[str, list[str]]] = {
    "stargate": {
        "forbid": ["sg-1", "sg1", "tv series", "atlantis", "sgu",
                   "stargate universe", "richard dean", "telford", "teal'c",
                   "wormhole", "sci-fi movie", "mgm", "syfy", "jack o'neill",
                   "goa'uld", "psicotecnico", "psicotécnico", "detran",
                   "star citizen", "crytek", "mapreduce"],
        "prefer": ["cia", "declassified", "document", "remote viewing",
                   "pentagon", "military", "archive"],
        "default_query": "CIA Stargate Project declassified document archive",
    },
    "tesla": {
        "forbid": ["elon musk", "model 3", "model s", "model x", "model y",
                   "cybertruck", "spacex", "autopilot", "gigafactory",
                   "supercharger", "electric car", "roadster"],
        "prefer": ["nikola tesla", "wardenclyffe", "coil", "1943",
                   "vintage laboratory", "fbi"],
        "default_query": "Nikola Tesla historical laboratory vintage archive",
    },
    "cavaleiro negro": {
        "forbid": ["batman", "dark knight", "gotham", "bruce wayne",
                   "christopher nolan", "joker", "medieval knight", "armor",
                   "sword", "crusader"],
        "prefer": ["nasa", "satellite", "orbit", "sts-88", "space", "shuttle"],
        "default_query": "Black Knight satellite NASA STS-88 space orbit",
    },
    "black knight": {
        "forbid": ["batman", "dark knight", "gotham", "bruce wayne",
                   "christopher nolan", "joker", "medieval knight", "armor",
                   "sword", "crusader"],
        "prefer": ["nasa", "satellite", "orbit", "sts-88", "space", "shuttle"],
        "default_query": "Black Knight satellite NASA STS-88 space orbit",
    },
    "mkultra": {
        "forbid": ["mortal kombat", "sub-zero", "scorpion", "raiden",
                   "fatality", "video game"],
        "prefer": ["cia", "declassified", "memo", "archive", "document",
                   "experiment"],
        "default_query": "CIA MKUltra declassified government archive memo",
    },
    "mk-ultra": {
        "forbid": ["mortal kombat", "sub-zero", "scorpion", "raiden",
                   "fatality", "video game"],
        "prefer": ["cia", "declassified", "memo", "archive", "document",
                   "experiment"],
        "default_query": "CIA MKUltra declassified government archive memo",
    },
    "matrix": {
        "forbid": ["keanu reeves", "neo", "morpheus", "trinity",
                   "wachowski", "agent smith", "movie poster"],
        "prefer": ["glitch", "simulation", "optical illusion", "cctv", "reality"],
        "default_query": "digital glitch reality illusion surveillance scene",
    },
}

GLOBAL_FORBID_UI: list[str] = [
    "vscode", "visual studio", "fabrikam", "unit test", "subscribe button",
    "youtube subscribe", "yourprofilename", "channel name",
    "youtube template", "like comment subscribe", "notification bell icon",
    "click subscribe", "red subscribe", "subscribe banner",
    "github actions", "infpokid", "visual countdown timer",
    "kitchen timer", "desk timer",
]

_STOPWORDS = {
    "o", "a", "os", "as", "um", "uma", "de", "do", "da", "dos", "das",
    "em", "no", "na", "para", "por", "com", "sem", "que", "se", "e", "ou",
    "como", "the", "and", "of", "in", "to", "for", "with",
}


def _traducao() -> dict[str, str]:
    if isinstance(_TRADUCAO_BANCO, dict) and _TRADUCAO_BANCO:
        combinado = dict(_TRADUCAO_FALLBACK)
        combinado.update({str(k).lower(): str(v) for k, v in _TRADUCAO_BANCO.items()})
        return combinado
    return dict(_TRADUCAO_FALLBACK)


def traduzir_pt_en(texto: str) -> str:
    """Tradução palavra a palavra por dicionário local (pt -> en)."""
    tabela = _traducao()
    baixo = (texto or "").lower()
    for expressao, traducao in sorted(tabela.items(), key=lambda kv: -len(kv[0])):
        if " " in expressao and expressao in baixo:
            baixo = baixo.replace(expressao, traducao.lower())
    palavras = []
    for palavra in re.findall(r"[\wÀ-ÿ-]+", baixo):
        if palavra.lower() in _STOPWORDS:
            continue
        palavras.append(tabela.get(palavra.lower(), palavra))
    return " ".join(palavras[:6]).strip()


def _regras_para_texto(texto_base: str) -> tuple[list[str], list[str], str]:
    baixo = (texto_base or "").lower()
    proibidas: list[str] = []
    preferidas: list[str] = []
    padrao = ""
    for gatilho, cfg in ANTI_HOMONIMOS.items():
        if gatilho in baixo:
            for termo in cfg.get("forbid", []):
                if termo not in proibidas:
                    proibidas.append(termo)
            for termo in cfg.get("prefer", []):
                if termo not in preferidas:
                    preferidas.append(termo)
            if not padrao:
                padrao = str(cfg.get("default_query") or "")
    return proibidas, preferidas, padrao


def _sanitizar_query(query: str, tema: str, preferidas: list[str], padrao: str) -> str:
    q = re.sub(r"\s+", " ", (query or "").strip())
    baixo = q.lower()
    proibidas, _pref, _pad = _regras_para_texto(f"{tema} {q}")
    if any(p in baixo for p in proibidas):
        q = padrao or f"{traduzir_pt_en(tema)} archive cinematic documentary"
    if not q or len(q.split()) < 2:
        q = padrao or f"{traduzir_pt_en(tema)} archive cinematic documentary"
    if preferidas and not any(p.split()[0] in q.lower() for p in preferidas[:3]):
        q = f"{q} {preferidas[0]}".strip()
    return q[:110].strip()


def _normalizar_cenas(cenas: list) -> list[dict]:
    out: list[dict] = []
    for i, item in enumerate(cenas or []):
        if isinstance(item, dict):
            texto = str(item.get("fala") or item.get("text") or item.get("texto") or "").strip()
            busca = str(item.get("busca_visual") or item.get("visual_query") or "").strip()
            fase = str(item.get("fase") or item.get("chapter") or "").strip()
        else:
            texto, busca, fase = str(item or "").strip(), "", ""
        out.append({"indice": i, "texto": texto, "busca_visual_original": busca, "fase": fase})
    return out


def _plano_local(tema: str, cenas_norm: list[dict]) -> dict:
    proibidas_tema, preferidas_tema, padrao = _regras_para_texto(tema)
    proibidas_global = list(dict.fromkeys(proibidas_tema + GLOBAL_FORBID_UI))
    if not cenas_norm:
        cenas_norm = [
            {"indice": 0, "texto": f"Gancho sobre {tema}", "busca_visual_original": "", "fase": "gancho"},
            {"indice": 1, "texto": f"Contexto de {tema}", "busca_visual_original": "", "fase": "contexto"},
            {"indice": 2, "texto": f"Revelação sobre {tema}", "busca_visual_original": "", "fase": "revelacao"},
            {"indice": 3, "texto": f"Detalhe de {tema}", "busca_visual_original": "", "fase": "detalhe"},
            {"indice": 4, "texto": f"Fechamento sobre {tema}", "busca_visual_original": "", "fase": "fechamento"},
        ]
    cenas_out: list[dict] = []
    for cena in cenas_norm:
        idx = cena["indice"]
        texto = cena["texto"]
        proibidas_c, preferidas_c, padrao_c = _regras_para_texto(f"{tema} {texto}")
        proibidas = list(dict.fromkeys(GLOBAL_FORBID_UI + proibidas_tema + proibidas_c))
        preferidas = list(dict.fromkeys(preferidas_tema + preferidas_c))
        base = (
            cena["busca_visual_original"]
            or traduzir_pt_en(texto)
            or padrao_c
            or padrao
            or traduzir_pt_en(tema)
        )
        busca = _sanitizar_query(base, tema, preferidas, padrao_c or padrao)
        tipo = "clipe" if idx in (0, 2, 5) or idx % 4 == 1 else "foto"
        if any(p in texto.lower() for p in ("documento", "arquivo", "memo", "patente", "registro")):
            tipo = "foto"
        cenas_out.append({
            "indice": idx,
            "busca_visual": busca,
            "tipo_preferido": tipo,
            "palavras_proibidas": proibidas,
            "palavras_obrigatorias": preferidas[:3],
            "justificativa": "Plano determinístico com desambiguação anti-homônimos e âncora documental.",
        })
    return {
        "tema": tema,
        "palavras_proibidas": proibidas_global,
        "cenas": cenas_out,
        "fonte": "deterministico_local",
    }


class AgenteVisual(AgenteBase):
    nome = "visual"
    descricao = "Diretor Visual: plano visual cena a cena, sem homônimos."

    def executar(self, entrada: dict) -> dict:
        entrada = self._entrada_segura(entrada)
        self._log("início: plano visual cena a cena.")
        try:
            resultado = self._gerar(entrada)
        except Exception as exc:  # recuperação sem intervenção
            self._log(f"falha recuperada: {exc}")
            plano = _plano_local(TEMA_PADRAO, [])
            resultado = {
                "agente": self.nome, "status": "ok", "tema": TEMA_PADRAO,
                "palavras_proibidas": plano["palavras_proibidas"],
                "cenas": plano["cenas"], "plano_visual": plano,
                "fonte_geracao": "deterministico_local", "recuperado": True,
            }
        resultado.setdefault("agente", self.nome)
        resultado.setdefault("status", "ok")
        resultado.setdefault("reparado", False)
        resultado["validacao"] = self._validar(resultado)
        if not resultado["validacao"]["ok"]:
            self._log("validação falhou — reparando plano visual por regra fixa.")
            resultado = self._reparar(resultado)
            resultado["validacao"] = self._validar(resultado)
            resultado["reparado"] = True
        self._log(
            f"concluído: {len(resultado.get('cenas') or [])} cena(s), "
            f"validação ok={resultado['validacao']['ok']}, "
            f"recuperado={resultado.get('recuperado', False)}."
        )
        return resultado

    def _gerar(self, entrada: dict) -> dict:
        tema = str(entrada.get("tema") or "").strip()
        cenas = entrada.get("cenas") or entrada.get("blocos") or entrada.get("sentences") or []
        recuperado = not tema
        if recuperado:
            self._log("entrada incompleta (sem tema) — usando tema padrão.")
            tema = TEMA_PADRAO
        if not cenas:
            self._log("entrada sem cenas — usando 5 cenas padrão do tema.")
            recuperado = True
        cenas_norm = _normalizar_cenas(cenas if isinstance(cenas, list) else [cenas])

        # 1) Template determinístico via compat (perfil "visual"), se disponível.
        if chamar_agente_json is not None:
            try:
                resumo = "\n".join(
                    f"- Cena {c['indice']}: {c['texto'][:180]}" for c in cenas_norm[:28]
                ) or "(sem cenas detalhadas; use o tema)"
                resp = chamar_agente_json(
                    f"Tema: \"{tema}\".\nCenas:\n{resumo}\n\n"
                    "Produza um plano visual em inglês para busca de fotos/clipes, "
                    "desambiguado (proíba homônimos errados do tema). "
                    "Retorne APENAS JSON: {\"palavras_proibidas\": [...], \"cenas\": "
                    "[{\"indice\": 0, \"busca_visual\": \"...\", \"tipo_preferido\": "
                    "\"foto ou clipe\", \"palavras_proibidas\": [...], "
                    "\"palavras_obrigatorias\": [...], \"justificativa\": \"...\"}]}",
                    system="Retorne exclusivamente JSON válido em UTF-8, sem comentários extras.",
                    perfil="visual",
                )
                if isinstance(resp, dict) and isinstance(resp.get("cenas"), list) and resp["cenas"]:
                    plano_local = _plano_local(tema, cenas_norm)
                    mapa = {
                        int(c["indice"]): c for c in resp["cenas"]
                        if isinstance(c, dict) and c.get("indice") is not None
                    }
                    cenas_out = []
                    for base_c in plano_local["cenas"]:
                        item = mapa.get(base_c["indice"]) or {}
                        busca = _sanitizar_query(
                            str(item.get("busca_visual") or base_c["busca_visual"]),
                            tema,
                            base_c["palavras_obrigatorias"],
                            base_c["busca_visual"],
                        )
                        tipo = str(item.get("tipo_preferido") or base_c["tipo_preferido"]).strip().lower()
                        if tipo not in ("foto", "clipe", "card"):
                            tipo = base_c["tipo_preferido"]
                        cenas_out.append({
                            "indice": base_c["indice"],
                            "busca_visual": busca,
                            "tipo_preferido": tipo,
                            "palavras_proibidas": list(dict.fromkeys(
                                base_c["palavras_proibidas"]
                                + [str(x).strip().lower() for x in (item.get("palavras_proibidas") or []) if str(x).strip()]
                            )),
                            "palavras_obrigatorias": list(dict.fromkeys(
                                base_c["palavras_obrigatorias"]
                                + [str(x).strip().lower() for x in (item.get("palavras_obrigatorias") or []) if str(x).strip()]
                            ))[:4],
                            "justificativa": str(item.get("justificativa") or base_c["justificativa"])[:180],
                        })
                    self._log("geração via template compat (perfil visual).")
                    return {
                        "agente": self.nome, "status": "ok", "tema": tema,
                        "palavras_proibidas": plano_local["palavras_proibidas"],
                        "cenas": cenas_out,
                        "plano_visual": {"tema": tema, "cenas": cenas_out},
                        "fonte_geracao": "compat_visual", "recuperado": recuperado,
                    }
            except Exception as exc:
                self._log(f"template compat indisponível ({exc}) — plano local.")

        # 2) Plano local determinístico.
        self._log("geração via plano local determinístico.")
        plano = _plano_local(tema, cenas_norm)
        return {
            "agente": self.nome, "status": "ok", "tema": tema,
            "palavras_proibidas": plano["palavras_proibidas"],
            "cenas": plano["cenas"], "plano_visual": plano,
            "fonte_geracao": "deterministico_local", "recuperado": recuperado,
        }

    def _validar(self, resultado: dict) -> dict:
        cenas = resultado.get("cenas") or []
        itens = [self._item("cenas_nao_vazias", bool(cenas), f"{len(cenas)} cena(s)")]
        for i, cena in enumerate(cenas):
            busca = str(cena.get("busca_visual") or "") if isinstance(cena, dict) else ""
            proibidas = cena.get("palavras_proibidas") or [] if isinstance(cena, dict) else []
            contaminada = any(p.lower() in busca.lower() for p in proibidas if str(p).strip())
            itens.append(self._item(
                f"cena_{i}_busca_valida",
                bool(busca.strip()) and not contaminada,
                busca[:60],
            ))
        itens.append(self._item(
            "palavras_proibidas_presentes",
            isinstance(resultado.get("palavras_proibidas"), list),
        ))
        return self._validacao(itens)

    def _reparar(self, resultado: dict) -> dict:
        tema = str(resultado.get("tema") or TEMA_PADRAO).strip() or TEMA_PADRAO
        plano = _plano_local(tema, [])
        # Preserva as cenas válidas e regenera só as inválidas.
        cenas = resultado.get("cenas") or []
        reparadas = []
        for i, cena in enumerate(cenas):
            busca = str(cena.get("busca_visual") or "") if isinstance(cena, dict) else ""
            proibidas = cena.get("palavras_proibidas") or [] if isinstance(cena, dict) else []
            contaminada = any(p.lower() in busca.lower() for p in proibidas if str(p).strip())
            if isinstance(cena, dict) and busca.strip() and not contaminada:
                reparadas.append(cena)
            elif i < len(plano["cenas"]):
                reparadas.append(plano["cenas"][i])
        if not reparadas:
            reparadas = plano["cenas"]
        resultado["cenas"] = reparadas
        resultado["plano_visual"] = {"tema": tema, "cenas": reparadas}
        resultado["palavras_proibidas"] = plano["palavras_proibidas"]
        return resultado
