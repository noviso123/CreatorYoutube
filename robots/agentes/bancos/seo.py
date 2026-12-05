"""Regras de SEO local — 100% determinístico, sem API e sem IA.

Título curto (≤50 caracteres), descrição e tags montados a partir do
tema com regras fixas. Nada aqui faz rede.
"""
from __future__ import annotations

import re

TITULO_MAX_CARACTERES = 50
DESCRICAO_MAX_CARACTERES = 5000
HEADLINE_THUMB_MAX_CARACTERES = 18
TAGS_MAX = 12

_TAGS_FIXAS = ["misterios reais", "arquivos secretos", "fatos ocultos", "curiosidades"]


def _cortar_no_limite(texto: str, limite: int) -> str:
    """Corta no limite sem quebrar palavra no meio (sem reticências)."""
    texto = re.sub(r"\s+", " ", str(texto or "")).strip()
    if len(texto) <= limite:
        return texto
    cortado = texto[:limite].rsplit(" ", 1)[0].strip()
    return cortado or texto[:limite].strip()


def montar_titulo(tema: str, prefixo: str = "") -> str:
    """Título clicável com no máximo 50 caracteres."""
    tema = re.sub(r"\s+", " ", str(tema or "Mistério").strip())
    base = f"{prefixo.strip()} {tema}".strip() if prefixo else tema
    if len(base) <= TITULO_MAX_CARACTERES:
        return base
    return _cortar_no_limite(base, TITULO_MAX_CARACTERES)


def montar_headline_thumb(tema: str) -> str:
    """Headline da thumbnail: tema em caixa alta, até 18 caracteres."""
    tema = re.sub(r"\s+", " ", str(tema or "").strip()).upper()
    if len(tema) <= HEADLINE_THUMB_MAX_CARACTERES:
        return f"{tema} OCULTO"[:HEADLINE_THUMB_MAX_CARACTERES].strip()
    return _cortar_no_limite(tema, HEADLINE_THUMB_MAX_CARACTERES)


def montar_descricao(tema: str, titulo: str = "") -> str:
    """Descrição padrão com o tema e hashtags fixas."""
    tema = str(tema or "este assunto").strip()
    titulo = titulo or montar_titulo(tema)
    return (
        f"{titulo}\n\n"
        f"Análise completa e investigativa sobre {tema}. Descubra os bastidores, "
        f"provas e detalhes ocultos revelados na história.\n\n"
        f"#Misterios #Investigacao #FatosReais"
    )


def montar_tags(tema: str) -> list[str]:
    """Tags: tema + variações + tags fixas (máx. 12, sem duplicar)."""
    tema_limpo = re.sub(r"\s+", " ", str(tema or "").strip().lower())
    tags = [tema_limpo, f"{tema_limpo} historia"] if tema_limpo else []
    tags += [t for t in _TAGS_FIXAS if t not in tags]
    return tags[:TAGS_MAX]


def validar_titulo(titulo: str) -> list[str]:
    """Problemas de SEO do título (vazio se estiver dentro das regras)."""
    problemas: list[str] = []
    titulo = str(titulo or "")
    if not titulo.strip():
        problemas.append("título vazio")
    if len(titulo) > TITULO_MAX_CARACTERES:
        problemas.append(
            f"título com {len(titulo)} caracteres (máximo {TITULO_MAX_CARACTERES})"
        )
    if titulo.strip().endswith((".", ",", ";", ":")):
        problemas.append("título termina com pontuação")
    return problemas


def validar_metadados(titulo: str, descricao: str, tags: list) -> list[str]:
    """Problemas de SEO do pacote título/descrição/tags."""
    problemas = validar_titulo(titulo)
    if not str(descricao or "").strip():
        problemas.append("descrição vazia")
    if len(str(descricao or "")) > DESCRICAO_MAX_CARACTERES:
        problemas.append("descrição acima do limite do YouTube")
    if not tags:
        problemas.append("sem tags")
    if len(tags or []) > TAGS_MAX:
        problemas.append(f"tags demais: {len(tags)} (máximo {TAGS_MAX})")
    return problemas
