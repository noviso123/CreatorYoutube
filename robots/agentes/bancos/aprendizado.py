"""Banco de aprendizado: preferências aprendidas com o desempenho real.

Lê ``content/aprendizado-canais.json`` (gerado por
``robots/aprendizado_roteiro.py`` a partir do YouTube Analytics) e expõe as
regras do canal para os agentes — sem rede, sem API, sem IA: o arquivo já
é DADO local quando chega aqui.

FALHA GRACIOSA É REGRA: arquivo ausente, inválido ou sem o canal devolve a
estrutura vazia (``APRENDIZADO_VAZIO``); os agentes NUNCA quebram por falta
de aprendizado — apenas não aplicam preferências. A validade é informativa
(``desatualizado`` quando gerado há mais de 30 dias); dados antigos
continuam valendo, porque um aprendizado velho ainda é melhor que nenhum.
"""
from __future__ import annotations

import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

# Raiz do projeto (este arquivo vive em robots/agentes/bancos/).
ROOT = Path(__file__).resolve().parent.parent.parent.parent
APRENDIZADO_PATH = ROOT / "content" / "aprendizado-canais.json"

# Validade informativa do aprendizado (dias); acima disso, "desatualizado".
VALIDADE_DIAS = 30

# Duração padrão (playbook) quando não há aprendizado.
DURACAO_PADRAO = {"short": [75, 120], "longo": [1860, 2760]}

APRENDIZADO_VAZIO: dict = {
    "canal_id": "",
    "videos_analisados": 0,
    "videos_com_views": 0,
    "mediana_views": 0.0,
    "dados_insuficientes": True,
    "temas_vencedores": [],
    "temas_fracos": [],
    "evitar_temas": [],
    "angulos_vencedores": [],
    "ganchos_vencedores": [],
    "titulos_modelo": [],
    "headlines_modelo": [],
    "duracao_ideal_seg": dict(DURACAO_PADRAO),
    "melhores_dias_semana": [],
    "horarios_sugeridos": [],
    "regras": [],
}

# Cache por (canal_id, mtime do arquivo): o arquivo só é relido quando muda.
_CACHE: dict = {}


def _normalizar(texto: str) -> str:
    base = unicodedata.normalize("NFD", str(texto or "").lower())
    base = "".join(c for c in base if unicodedata.category(c) != "Mn")
    base = re.sub(r"[^a-z0-9]+", " ", base)
    return re.sub(r"\s+", " ", base).strip()


def _documento() -> tuple[dict, str, float]:
    """Lê o documento de aprendizado; (doc, gerado_em, mtime) — vazio se falhar."""
    try:
        mtime = APRENDIZADO_PATH.stat().st_mtime
        dados = json.loads(APRENDIZADO_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}, "", 0.0
    if not isinstance(dados, dict) or not isinstance(dados.get("canais"), dict):
        return {}, "", 0.0
    return dados, str(dados.get("gerado_em") or ""), mtime


def carregar_aprendizado(canal_id: str | None = None) -> dict:
    """Regras aprendidas do canal (cópia da estrutura vazia quando não há dados).

    Nunca levanta exceção e nunca devolve o dicionário interno (o chamador
    pode alterar o retorno sem corromper o cache).
    """
    canal_id = str(canal_id or "").strip()
    dados, gerado_em, mtime = _documento()
    chave = (canal_id, mtime)
    if chave in _CACHE:
        import copy

        return copy.deepcopy(_CACHE[chave])

    base = json.loads(json.dumps(APRENDIZADO_VAZIO))  # cópia profunda
    base["canal_id"] = canal_id
    entrada = (dados.get("canais") or {}).get(canal_id) if canal_id else None
    if isinstance(entrada, dict):
        for chave_campo in (
            "videos_analisados", "videos_com_views", "mediana_views",
            "dados_insuficientes", "temas_vencedores", "temas_fracos",
            "evitar_temas", "angulos_vencedores", "ganchos_vencedores",
            "titulos_modelo", "headlines_modelo", "duracao_ideal_seg",
            "melhores_dias_semana", "horarios_sugeridos", "regras",
        ):
            if chave_campo in entrada:
                base[chave_campo] = entrada[chave_campo]
        base["gerado_em"] = gerado_em
        base["fonte"] = "content/aprendizado-canais.json"
        base["desatualizado"] = _desatualizado(gerado_em)
    else:
        base["gerado_em"] = gerado_em
        base["fonte"] = "nenhuma (sem aprendizado em disco)"
        base["desatualizado"] = True
    _CACHE.clear()
    _CACHE[chave] = json.loads(json.dumps(base))
    return json.loads(json.dumps(base))


def _desatualizado(gerado_em: str) -> bool:
    if not gerado_em:
        return True
    try:
        data = datetime.fromisoformat(str(gerado_em).replace("Z", "+00:00"))
    except ValueError:
        return True
    if data.tzinfo is None:
        data = data.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - data).days > VALIDADE_DIAS


def carregar_aprendizado_geral() -> tuple[dict, str]:
    """(documento completo, gerado_em) — vazio quando não há arquivo."""
    dados, gerado_em, _mtime = _documento()
    return dados, gerado_em


# -- Acessores (todos toleram entrada ausente/inválida) ----------------------

def temas_a_evitar(aprendizado: dict | None) -> list[str]:
    if not isinstance(aprendizado, dict):
        return []
    return [str(t) for t in (aprendizado.get("evitar_temas") or []) if str(t).strip()]


def angulos_preferidos(aprendizado: dict | None) -> list[str]:
    if not isinstance(aprendizado, dict):
        return []
    return [str(a) for a in (aprendizado.get("angulos_vencedores") or []) if str(a).strip()]


def ganchos_preferidos(aprendizado: dict | None) -> list[str]:
    """Modelos de gancho aprendidos (com ``{tema}``); só os curtos (<= 12 palavras)."""
    if not isinstance(aprendizado, dict):
        return []
    out = []
    for modelo in (aprendizado.get("ganchos_vencedores") or []):
        modelo = str(modelo or "").strip()
        if "{tema}" in modelo and 4 <= len(modelo.replace("{tema}", "tema").split()) <= 12:
            out.append(modelo)
    return out


def titulos_modelo(aprendizado: dict | None) -> list[str]:
    """Modelos de título aprendidos (com ``{tema}``)."""
    if not isinstance(aprendizado, dict):
        return []
    return [str(m).strip() for m in (aprendizado.get("titulos_modelo") or [])
            if "{tema}" in str(m or "")]


def headlines_modelo(aprendizado: dict | None) -> list[str]:
    """Modelos de headline aprendidos (com ``{curto}`` — formatar com as
    primeiras palavras de conteúdo do tema, em maiúsculas)."""
    if not isinstance(aprendizado, dict):
        return []
    return [str(m).strip() for m in (aprendizado.get("headlines_modelo") or []) if str(m).strip()]


def duracao_ideal_seg(aprendizado: dict | None, tipo: str = "short") -> list[int]:
    """[min, max] em segundos da duração ideal observada (playbook quando sem dados)."""
    if isinstance(aprendizado, dict):
        faixa = (aprendizado.get("duracao_ideal_seg") or {}).get(tipo)
        if isinstance(faixa, (list, tuple)) and len(faixa) == 2:
            try:
                return [int(faixa[0]), int(faixa[1])]
            except (TypeError, ValueError):
                pass
    padrao = DURACAO_PADRAO.get(tipo) or DURACAO_PADRAO["short"]
    return list(padrao)


def tema_proibido_pelo_aprendizado(tema: str, aprendizado: dict | None) -> str | None:
    """Devolve o termo evitado que casa com ``tema`` (ou None)."""
    norm = _normalizar(tema)
    if not norm:
        return None
    for termo in temas_a_evitar(aprendizado):
        termo_n = _normalizar(termo)
        if termo_n and (termo_n in norm or norm in termo_n):
            return termo
    return None
