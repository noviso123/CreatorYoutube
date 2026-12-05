#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Orquestrador Central Multi-Agentes para Creator Youtube (Item 22 do Memorando).

SHIM FINO — a implementação real vive em ``robots/agentes/orquestrador.py``
(``OrquestradorCentral``, com os 8 agentes como classes executáveis).
Este módulo existe só para não quebrar imports antigos
(``from robots.orquestrador_agentes import OrquestradorAgentes``).

O esboço antigo (``preparar_plano_producao`` estático e
``diagnosticar_harmonia_sistema`` devolvendo "100% harmonizado" sem checar
nada) foi substituído: o diagnóstico agora checa de fato os agentes
determinísticos (sem API externa), ``content/canais.json`` e o registro
de agentes. O ``OrquestradorCentral`` não recebe mais cliente externo.
"""
from __future__ import annotations

try:
    from robots.agentes.orquestrador import OrquestradorCentral, obter_orquestrador
except ImportError:  # executado a partir de robots/
    from agentes.orquestrador import OrquestradorCentral, obter_orquestrador  # type: ignore

# Alias de compatibilidade com o nome antigo.
OrquestradorAgentes = OrquestradorCentral

__all__ = ["OrquestradorCentral", "OrquestradorAgentes", "obter_orquestrador"]
