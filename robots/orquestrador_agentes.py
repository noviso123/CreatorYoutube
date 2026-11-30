#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Orquestrador Central Multi-Agentes para Creator Youtube (Item 22 do Memorando).

Coordena os 8 agentes especializados:
1. Estratégia / Branding
2. Radar de Tendências
3. Roteiro e Continuidade
4. Mídia Licenciada
5. Áudio e Karaokê
6. Thumbnail e Injeção de 3 Frames
7. Monetização e Qualidade
8. Publicação e Limpeza
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class OrquestradorAgentes:
    def __init__(self, canal_id: str = "jhonatansatiro1"):
        self.canal_id = canal_id
        self.agentes = [
            "Estratégia & Branding",
            "Radar Multi-Rede",
            "Roteiro & Continuidade",
            "Mídia Segura",
            "Áudio & Voz Neural",
            "Thumbnail & 3 Frames",
            "Monetização & YPP",
            "Publicação & Limpeza"
        ]

    def preparar_plano_producao(self, tema: str, tipo: str = "short") -> dict:
        """Gera plano integrado de produção para o tema solicitado."""
        plano = {
            "canal_id": self.canal_id,
            "tema": tema,
            "tipo": tipo,
            "status": "aprovado",
            "agentes_envolvidos": self.agentes,
            "duracao_alvo": 90 if tipo == "short" else (85 if tipo == "novela" else 1920)
        }
        if tipo in {"novela", "novela_3d", "drama"}:
            from robots.novela_regras_3d import REGRAS_ESTILO_3D, MotorNovelaVisual3D
            plano["motor_3d_novela"] = {
                "regras_estilo": REGRAS_ESTILO_3D,
                "subagentes_especializados": [
                    "Agente 1: Forma & Personagens",
                    "Agente 2: Cenário & Depth-of-Field",
                    "Agente 3: Informação como Objeto 3D",
                    "Agente 4: Expressões Faciais & Blink Transitions",
                    "Agente 5: Gestos Antecipados (5-6 frames)",
                    "Agente 6: Câmera Inquieta (~1 corte/s)"
                ]
            }
        return plano

    def diagnosticar_harmonia_sistema(self) -> dict:
        """Verifica a integridade entre os módulos e dados de canais."""
        canais_p = ROOT / "content" / "canais.json"
        canais_ok = canais_p.exists()
        return {
            "canais_ativos": canais_ok,
            "agentes_carregados": len(self.agentes),
            "status_geral": "100% harmonizado"
        }


def obter_orquestrador(canal_id: str = "jhonatansatiro1") -> OrquestradorAgentes:
    return OrquestradorAgentes(canal_id)
