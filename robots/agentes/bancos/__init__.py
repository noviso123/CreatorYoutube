"""Bancos locais determinísticos da camada de agentes (sem API, sem IA)."""
from __future__ import annotations

from .anti_repeticao import carregar_usados, hash_tema, ja_usado, normalizar, sugerir_variacao
from .fases_roteiro import ATOS_LONGO, FASES_LONGO, FASES_SHORT, bloco_short, cena_longa
from .ganchos import ANGULOS, GANCHOS, gancho_para, listar_angulos
from .regras_virais import (
    GANCHO_MAX_SEGUNDOS,
    REGRAS_CTA,
    REGRAS_LOOP,
    REGRAS_RETENCAO,
    encurtar_gancho,
    estimar_duracao_segundos,
    gancho_dentro_do_limite,
    validar_roteiro_longo,
    validar_roteiro_short,
)
from .seo import (
    TITULO_MAX_CARACTERES,
    montar_descricao,
    montar_headline_thumb,
    montar_tags,
    montar_titulo,
    validar_metadados,
    validar_titulo,
)
from .traducao_visual import (
    PALAVRAS_PROIBIDAS_GLOBAIS,
    TRADUCAO_PT_EN,
    TRADUCAO_VISUAL,
    palavras_chave_en,
    traduzir_busca_visual,
    traduzir_palavra,
)

__all__ = [
    "ANGULOS",
    "GANCHOS",
    "gancho_para",
    "listar_angulos",
    "ATOS_LONGO",
    "FASES_LONGO",
    "FASES_SHORT",
    "bloco_short",
    "cena_longa",
    "PALAVRAS_PROIBIDAS_GLOBAIS",
    "TRADUCAO_PT_EN",
    "TRADUCAO_VISUAL",
    "palavras_chave_en",
    "traduzir_busca_visual",
    "traduzir_palavra",
    "GANCHO_MAX_SEGUNDOS",
    "REGRAS_CTA",
    "REGRAS_LOOP",
    "REGRAS_RETENCAO",
    "encurtar_gancho",
    "estimar_duracao_segundos",
    "gancho_dentro_do_limite",
    "validar_roteiro_longo",
    "validar_roteiro_short",
    "TITULO_MAX_CARACTERES",
    "montar_descricao",
    "montar_headline_thumb",
    "montar_tags",
    "montar_titulo",
    "validar_metadados",
    "validar_titulo",
    "carregar_usados",
    "hash_tema",
    "ja_usado",
    "normalizar",
    "sugerir_variacao",
]
