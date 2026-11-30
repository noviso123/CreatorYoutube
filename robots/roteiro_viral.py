#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Módulo de Roteiro Viral e Curadoria de Engajamento para Creator Youtube.

Compatibilidade com o motor de roteirização viral (Item 18 do memorando).
"""
from __future__ import annotations

import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from robots.roteiro import *
from robots.novela_regras_3d import (
    MotorNovelaVisual3D,
    REGRAS_ESTILO_3D,
    EXPRESSOES_FACIAIS_CANONICAS,
    CENARIOS_MAQUETE_MODULARES,
    obter_maquete_cenario,
    gerar_gancho_antitese_dramatica,
    formatar_titulo_viral_shorts_50chars,
    gerar_cta_palavra_unica,
)


def gerar_roteiro_viral(tema: str, canal_id: str = "jhonatansatiro1", tipo: str = "short") -> dict:
    """Encapsulador de compatibilidade para geração de roteiros virais."""
    cta_viral = gerar_cta_palavra_unica(tema)
    titulo_50 = formatar_titulo_viral_shorts_50chars(f"E se o segredo de {tema} for revelado?")
    return {
        "tema": tema,
        "canal_id": canal_id,
        "tipo": tipo,
        "status": "pronto",
        "titulo_50_chars": titulo_50,
        "gancho_inicial": f"Você não vai acreditar no que foi descoberto sobre {tema}!",
        "desenvolvimento": "Informações confidenciais reveladas recentemente mudam completamente essa narrativa.",
        "cta": cta_viral
    }


def gerar_roteiro_novela_3d(tema: str, canal_id: str = "drama-shorts-play", duracao_s: float = 85.0, cenario_id: str = "sala_mansao_confronto") -> dict:
    """Gera roteiro de novela/drama estruturado rigorosamente nas regras visuais e maquetes modulares:
    
    1. Primeira frase é gancho de antítese provocativa ('Para subir, primeiro precisa descer').
    2. Narrativa em 2ª pessoa ('Imagine que você...').
    3. Cada frase é um plano visual executável em maquete pré-construída (sem desperdício de tokens).
    4. CTA final com comentário de uma palavra só ('Comenta X') sem interrupção de 'se inscreve' no meio.
    """
    maquete = obter_maquete_cenario(cenario_id)
    gancho = gerar_gancho_antitese_dramatica(tema, protagonista="você")
    cta_final = gerar_cta_palavra_unica(tema)
    titulo_50 = formatar_titulo_viral_shorts_50chars(f"E se {tema} for um golpe?")

    frases_exemplo = [
        gancho,
        f"Você corre até a {maquete['objetos_base'][1].replace('_', ' ')} e um documento lacrado é arremessado na sua direção.",
        "O homem aponta para um número em vermelho na tela: sua dívida acaba de dobrar.",
        f"Naquele instante, sob a luz de {maquete['iluminacao'].replace('_', ' ')}, a porta dos fundos se abre lentamente.",
        "Você empurra a cadeira para trás, as mãos trêmulas e o coração disparado.",
        f"No centro da sala, ao lado de {maquete['objetos_base'][0].replace('_', ' ')}, uma figura misteriosa dá um passo à frente.",
        "O envelope é rasgado e a assinatura que aparece na última página é a do seu próprio pai.",
        "A verdade que ficou enterrada por trinta anos agora está nas suas mãos.",
        cta_final
    ]

    motor = MotorNovelaVisual3D(canal_nicho=canal_id)
    validacao = motor.validar_regras_roteiro(frases_exemplo)
    storyboard = motor.gerar_storyboard_novela(frases_exemplo, duracao_total_s=duracao_s)

    return {
        "tema": tema,
        "canal_id": canal_id,
        "tipo": "novela_episodica_3d",
        "titulo_50_chars": titulo_50,
        "cta_palavra_unica": cta_final,
        "duracao_alvo": duracao_s,
        "validacao_regras": validacao,
        "storyboard": [asdict(c) for c in storyboard],
        "regras_estilo": REGRAS_ESTILO_3D,
        "status": "pronto"
    }

