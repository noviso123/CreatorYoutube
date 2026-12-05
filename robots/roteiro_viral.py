#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Módulo de Roteiro Viral e Curadoria de Engajamento para Creator Youtube.

Compatibilidade com o motor de roteirização viral (Item 18 do memorando).
"""
from __future__ import annotations

import hashlib
import re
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


def _aparar_titulo_cortado(titulo_formatado: str, titulo_original: str) -> str:
    """Remove palavra(s) pendurada(s) quando formatar_titulo_viral_shorts_50chars
    cortou o título no meio da frase (ex.: "... da familia for", "... Helena
    finalmente"). Só age quando houve corte e o resultado não termina com ?/!.
    A função de corte vive em novela_regras_3d.py (fora do escopo desta frente).
    """
    t = str(titulo_formatado or "").strip()
    if not t or len(str(titulo_original or "")) <= len(t) or t[-1] in "?!":
        return t
    _penduradas = {"for", "de", "do", "da", "dos", "das", "em", "que", "se", "o", "a", "e", "finalmente", "veio", "toda", "todo"}
    for _ in range(3):
        partes = t.split()
        if len(partes) > 3 and partes[-1].lower().rstrip(".,") in _penduradas:
            t = " ".join(partes[:-1]).strip()
        else:
            break
    return t


def _escolher_viral(lista: list, semente: str):
    return lista[int(hashlib.md5(str(semente or "").encode("utf-8")).hexdigest(), 16) % len(lista)]


def _limpar_tema_viral(tema: str) -> str:
    """Tema sem artigo inicial e sem espaços duplos, para os moldes não gerarem
    "E se o segredo de o testamento..." nem duplicar a palavra SEGREDO."""
    t = re.sub(r"\s+", " ", str(tema or "")).strip()
    t = re.sub(r"^(o|a|os|as|um|uma)\s+", "", t, flags=re.I)
    return t


# Palavras-âncora de CTA por palavra-chave do tema. O gerador base
# (novela_regras_3d.gerar_cta_palavra_unica) só conhece MÃE / HERANÇA /
# SEGREDO / ACORDO e cai em SIM para todo o resto; aqui ampliamos o mapa
# antes de delegar a ele, sem tocar no arquivo dele.
_PALAVRAS_CTA_TEMA = (
    ("trai", "TRAIÇÃO"),
    ("cofre", "COFRE"),
    ("testamento", "TESTAMENTO"),
    ("vingan", "VINGANÇA"),
    ("herdeiro", "HERDEIRO"),
    ("casamento", "CASAMENTO"),
    ("pai", "PAI"),
    ("mae", "MÃE"),
    ("mãe", "MÃE"),
    ("heran", "HERANÇA"),
    ("dinheiro", "HERANÇA"),
    ("segredo", "SEGREDO"),
    ("acordo", "ACORDO"),
    ("contrato", "ACORDO"),
    ("perd", "PERDÃO"),
    ("justi", "JUSTIÇA"),
    ("verdade", "VERDADE"),
)


def _palavra_cta_tema(tema: str) -> str:
    t = str(tema or "").lower()
    for chave, palavra in _PALAVRAS_CTA_TEMA:
        if chave in t:
            return palavra
    return "SIM"


def gerar_roteiro_viral(tema: str, canal_id: str = "jhonatansatiro1", tipo: str = "short") -> dict:
    """Encapsulador de compatibilidade para geração de roteiros virais."""
    tema_limpo = _limpar_tema_viral(tema)
    cta_viral = gerar_cta_palavra_unica(tema, palavra_chave=_palavra_cta_tema(tema))
    # Antes: 1 único molde de gancho e 1 único molde de título para todos os
    # temas ("Você não vai acreditar..." / "E se o segredo de {tema} for
    # revelado?"), que ainda gerava "de o ..." e duplicava SEGREDO. Agora a
    # variação é determinística por semente do tema. Ganchos usam o tema com
    # artigo ("sobre o testamento"); títulos usam o tema limpo e evitam
    # repetir "segredo" quando o tema já o contém.
    ganchos = [
        f"Você não vai acreditar no que foi descoberto sobre {tema}!",
        f"Ninguém te contou a verdade sobre {tema} — até agora.",
        f"O que aconteceu com {tema} muda tudo o que você achava que sabia.",
        f"Parece impossível, mas {tema} esconde algo que quase ninguém viu.",
    ]
    titulos_moldes = [
        "E se o segredo de {t} for revelado?",
        "O que {t} esconde de todo mundo?",
        "A verdade sobre {t} finalmente veio à tona",
        "{t}: o detalhe que ninguém percebeu",
    ]
    if "segredo" in tema_limpo.lower():
        # Evita "E se o SEGREDO de SEGREDO do cofre...": descarta só os moldes
        # que já trazem a palavra segredo (o tema em si pode contê-la).
        titulos_moldes = [m for m in titulos_moldes if "segredo" not in m.lower()]
    titulos = [m.format(t=tema_limpo) for m in titulos_moldes]
    titulo_base = _escolher_viral(titulos, tema)
    titulo_50 = _aparar_titulo_cortado(formatar_titulo_viral_shorts_50chars(titulo_base), titulo_base)
    return {
        "tema": tema,
        "canal_id": canal_id,
        "tipo": tipo,
        "status": "pronto",
        "titulo_50_chars": titulo_50,
        "gancho_inicial": _escolher_viral(ganchos, tema),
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
    cta_final = gerar_cta_palavra_unica(tema, palavra_chave=_palavra_cta_tema(tema))
    tema_limpo = _limpar_tema_viral(tema)
    titulo_base = _escolher_viral([
        f"E se {tema_limpo} for um golpe?",
        f"{tema_limpo}: a reviravolta que ninguém viu",
        f"O segredo de {tema_limpo} finalmente revelado",
        f"Por que {tema_limpo} mudou tudo?",
    ], tema)
    if "segredo" in tema_limpo.lower():
        titulo_base = f"{tema_limpo}: a reviravolta que ninguém viu"
    titulo_50 = _aparar_titulo_cortado(formatar_titulo_viral_shorts_50chars(titulo_base), titulo_base)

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

