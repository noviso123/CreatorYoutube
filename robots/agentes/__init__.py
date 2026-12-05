"""Camada de agentes locais — 100% determinística, sem API e sem IA.

Geração em Python puro a partir de regras, templates e bancos locais
(``robots/agentes/bancos/``). Nenhuma chamada de rede, nenhuma chave,
nenhum serviço externo.
"""
from __future__ import annotations

from .compat import chamar_agente, chamar_agente_json, normalizar_texto_fala, saude
from .erros import AgenteErro, AgenteExecucaoFalhou, ConfigInvalida, RespostaInvalida
from .orquestrador import OrquestradorCentral, obter_orquestrador

__all__ = [
    "OrquestradorCentral",
    "obter_orquestrador",
    "AgenteErro",
    "AgenteExecucaoFalhou",
    "ConfigInvalida",
    "RespostaInvalida",
    "chamar_agente",
    "chamar_agente_json",
    "normalizar_texto_fala",
    "saude",
]
