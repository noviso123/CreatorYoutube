#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==============================================================================
   MOTOR AUTÔNOMO DE ROTEIRIZAÇÃO LOCAL (OFFLINE & SELF-SUSTAINING V1)
==============================================================================
Gera roteiros virais completos, metadados SEO, diretrizes psicológicas e
planos de cena para YouTube Shorts e Vídeos Longos SEM DEPENDÊNCIA de APIs externas.

Projetado para assumir 100% da criação quando o ciclo de aprendizado com IA
for concluído, rodando localmente no hardware físico com custo zero e
máxima fidelidade à fórmula de retenção extrema do canal.
==============================================================================
"""
from __future__ import annotations

import json
import random
import re
from pathlib import Path
from typing import Any

# ==============================================================================
# 1. BANCO DE PADRÕES PSICOLÓGICOS E GATILHOS SUBLIMINARES (V9 - RETENÇÃO EXTREMA)
# Calibrado com dados reais do YouTube Analytics:
# - Gancho imediato em 0s com promessa "O erro que 99% ignoram" (maior largada de views)
# - Duração ultra-direta entre 15s e 20s (92%+ de retenção média)
# - CTA de comentário ANTECIPADO no momento exato do fim do timer (0:10 a 0:13)
# - Comentário específico sobre o local do erro em vez de palavra solta
# ==============================================================================

_GANCHOS_ZERO_SHORT: list[dict[str, str]] = [
    {
        "texto": "O erro que noventa e nove por cento ignora nesta imagem.",
        "titulo_molde": "O erro que 99% das pessoas ignoram 🤯 ({tema})",
        "pergunta_comentario": "Você achou o erro no topo ou na base?",
        "opcao_a": "topo",
        "opcao_b": "base",
        "cta_comentario": "Achou antes do tempo? Comenta CIA sem roubar se você enxergou!",
        "tom": "desafio_urgente",
    },
    {
        "texto": "Apenas um por cento acha a falha oculta neste teste.",
        "titulo_molde": "Apenas 1% Acha a Falha em 5 Segundos! 😱 ({tema})",
        "pergunta_comentario": "O erro estava na esquerda ou na direita?",
        "opcao_a": "esquerda",
        "opcao_b": "direita",
        "cta_comentario": "Viu em três segundos? Comenta BISCOITO quem encontrou sem pausar!",
        "tom": "desafio_intelectual",
    },
    {
        "texto": "Encontre a anomalia secreta antes do alarme soar.",
        "titulo_molde": "Teste de Atenção Extrema: Você Vê o Erro? 👁️ ({tema})",
        "pergunta_comentario": "O detalhe proibido estava no topo ou na base?",
        "opcao_a": "topo",
        "opcao_b": "base",
        "cta_comentario": "Quem achou sem pausar comenta RADAR agora sem dar spoiler!",
        "tom": "tensao_investigativa",
    },
    {
        "texto": "Seu cérebro consegue ver o que foi alterado aqui?",
        "titulo_molde": "O Detalhe Oculto que Quase Ninguém Vê ⚡ ({tema})",
        "pergunta_comentario": "O código falso estava no centro ou no canto?",
        "opcao_a": "centro",
        "opcao_b": "canto",
        "cta_comentario": "Duvido acertar sem roubar: comenta ALVO se você precisou pausar!",
        "tom": "curiosidade_hipnotica",
    },
]

_CONTAGENS_REGRESSIVAS: list[str] = [
    "Foque nos detalhes e já bate no like cinco... quatro... três... dois... um... tempo esgotado comente onde está o erro.",
    "Olhe com atenção máxima cinco... quatro... três... dois... um... tempo esgotado comente onde você viu.",
    "Seus olhos conseguem achar? Deixa o like cinco... quatro... três... dois... um... tempo esgotado comente o local.",
    "Analise cada canto agora cinco... quatro... três... dois... um... tempo esgotado confessa se você achou nos comentários.",
]

_INSCRICOES_PERPETUAS: list[str] = [
    "Deixa o like e se inscreve no canal para o enigma confidencial de amanhã.",
    "Bate no like e se inscreve aqui no canal para o próximo desafio secreto de amanhã.",
    "Já deixa o like e se inscreve no canal para não perder o teste de amanhã.",
]

# ==============================================================================
# 2. GERADOR AUTÔNOMO DE SHORTS (5 BLOCOS VIRAL FORMULA)
# ==============================================================================

def gerar_roteiro_short_autonomo(
    tema: str,
    canal_id: str = "jhonatansatiro1",
    lang: str = "pt-BR",
    enigma_tipo: str = "grade_relogios",
    enigma_pos: str = "SE",
    dificuldade: str = "extremo",
) -> dict[str, Any]:
    """Gera autonomamente um roteiro Short completo e calibrado nos padrões de retenção máxima."""
    tema_clean = str(tema or "Arquivo Confidencial").strip()
    
    # 1. Seleciona arquétipo de gancho e pergunta binária
    template = random.choice(_GANCHOS_ZERO_SHORT)
    contagem = random.choice(_CONTAGENS_REGRESSIVAS)
    sub_cta = random.choice(_INSCRICOES_PERPETUAS)
    
    # 2. Extrai ou gera detalhe de revelação
    pos_desc = {
        "NO": "no canto superior esquerdo",
        "NE": "no canto superior direito",
        "SO": "no canto inferior esquerdo",
        "SE": "no canto inferior direito",
        "CENTRO": "exatamente no centro da tela",
    }.get(str(enigma_pos).upper(), f"na posição {enigma_pos}")
    
    revelacao_txt = (
        f"A anomalia estava bem aqui {pos_desc} oculta sob as linhas de varredura."
        if "radar" in enigma_tipo or "militar" in enigma_tipo
        else f"O erro real estava {pos_desc} camuflado entre os dados originais."
    )
    
    # 3. Monta os 5 blocos com contagem estrita de palavras para respeitar 18s a 24s
    b1_texto = template["texto"]  # 6-9 palavras
    b2_texto = contagem            # 11-13 palavras
    
    # Bloco 3: Revelação com menção implícita de valor ou caso de 6 estrelas da CIA/Stargate
    revelacao_txt = (
        f"A anomalia do radar militar estava bem aqui {pos_desc} oculta sob as linhas de varredura."
        if "radar" in enigma_tipo or "militar" in enigma_tipo
        else f"O erro do arquivo confidencial estava {pos_desc} camuflado entre os dados originais."
    )
    b3_texto = revelacao_txt       # 12-16 palavras
    
    # Bloco 4: Pergunta binária de comentários + indução de like e debate provocativo
    b4_texto = template["cta_comentario"]  # 12-15 palavras
    b5_texto = sub_cta             # 12-16 palavras (contém 'like', 'inscreve no canal' e 'amanhã')
    
    blocos = [
        {
            "id": 1,
            "fase": "gancho_zero",
            "texto": b1_texto,
            "diretiva_visual": f"Exibir tela de teste do enigma '{enigma_tipo}' no frame zero com alta nitidez.",
            "emocao": "gancho_choque",
            "sfx": "impacto_grave_subliminar",
        },
        {
            "id": 2,
            "fase": "desafio_timer",
            "texto": b2_texto,
            "diretiva_visual": "Zoom sutil de 2% para frente, pulsação cardíaca de fundo e HUD tático ativo.",
            "emocao": "tensao_misterio",
            "sfx": "relogio_tique_taque_acelerado",
        },
        {
            "id": 3,
            "fase": "revelacao_dopamina",
            "texto": b3_texto,
            "diretiva_visual": f"Transição flash para tela de revelação com destaque ciano/amarelo em {enigma_pos}.",
            "emocao": "revelacao_dopamina",
            "sfx": "acerto_conquista_dopamina",
        },
        {
            "id": 4,
            "fase": "cta_engajamento_binario",
            "texto": b4_texto,
            "diretiva_visual": "Exibir documento oficial e badge de estrelas de procurado ou pontuação GTA.",
            "emocao": "desafio_provocacao",
            "sfx": "moeda_dinheiro_gta",
        },
        {
            "id": 5,
            "fase": "fechamento_perpetuo",
            "texto": b5_texto,
            "diretiva_visual": "Avatar em primeiro plano com olhar direto na câmera e botão animado de inscrição.",
            "emocao": "autoridade_fechamento",
            "sfx": "whoosh_encerramento_elegante",
        },
    ]
    
    palavras_totais = sum(len(b["texto"].split()) for b in blocos)
    
    # 4. Metadados SEO de Alta Conversão (Variando promessa nos moldes validados de 99% e 1%)
    tags_base = [
        "teste visual",
        "desafio mental",
        "ilusao de otica",
        "enigma",
        "curiosidades",
        "fatos desconhecidos",
        "shorts",
        "viral",
    ]
    
    molde_tit = template.get("titulo_molde") or "O erro que 99% das pessoas ignoram 🤯 ({tema})"
    titulo_otimizado = molde_tit.format(tema=tema_clean[:32])
    descricao_otimizada = (
        f"Você consegue encontrar o erro oculto nesta imagem em 5 segundos? "
        f"Comente exatamente onde você viu a anomalia! Deixe o like e se inscreva no canal para não perder o desafio de amanhã.\n\n"
        f"#shorts #enigma #curiosidades #teste"
    )
    
    return {
        "status": "sucesso",
        "modo": "local_autonomo_v1",
        "tema": tema_clean,
        "canal_id": canal_id,
        "titulo": titulo_otimizado,
        "descricao": descricao_otimizada,
        "tags": tags_base,
        "palavras_totais": palavras_totais,
        "duracao_estimada_s": round(palavras_totais / 3.4, 2),
        "blocos": blocos,
        "enigma": {
            "tipo": enigma_tipo,
            "posicao": enigma_pos,
            "dificuldade": dificuldade,
        },
        "pergunta_binaria": {
            "opcao_a": template["opcao_a"],
            "opcao_b": template["opcao_b"],
        },
    }

# ==============================================================================
# 3. GERADOR AUTÔNOMO DE VÍDEOS LONGOS (8 A 12 MINUTOS EM SEÇÕES)
# ==============================================================================

def gerar_roteiro_longo_autonomo(
    tema: str,
    canal_id: str = "jhonatan-satiro",
    lang: str = "pt-BR",
) -> dict[str, Any]:
    """Gera estrutura narrativa densa de vídeo longo orientada a maratona e retenção contínua."""
    tema_clean = str(tema or "Operação Secreta Desclassificada").strip()
    
    secoes = [
        {
            "id": 1,
            "nome": "Gancho de Choque e Quebra de Padrão (0-30s)",
            "objetivo": "Apresentar a contradição central e o documento proibido que levou ao silenciamento oficial.",
            "palavras_alvo": 75,
        },
        {
            "id": 2,
            "nome": "O Registro Esquecido e a Primeira Evidência (30s-2m)",
            "objetivo": "Detalhamento técnico com patentes reais, cifras financeiras astronômicas e relatórios da época.",
            "palavras_alvo": 280,
        },
        {
            "id": 3,
            "nome": "A Tentativa de Encobrimento e o Erro Fatal (2m-5m)",
            "objetivo": "Introduzir o fator humano, a falha do protocolo e o primeiro enigma documental.",
            "palavras_alvo": 450,
        },
        {
            "id": 4,
            "nome": "O Teste Secreto e a Divisão de Opiniões (5m-7m)",
            "objetivo": "Provocação de debate nos comentários: por que especialistas de alto escalão discordam até hoje?",
            "palavras_alvo": 320,
        },
        {
            "id": 5,
            "nome": "A Revelação Definitiva e a Conexão Futura (7m-9m)",
            "objetivo": "Apresentação da verdade desclassificada e a ponte invisível para o próximo episódio da série.",
            "palavras_alvo": 300,
        },
    ]
    
    return {
        "status": "sucesso",
        "modo": "local_autonomo_v1",
        "tema": tema_clean,
        "canal_id": canal_id,
        "titulo": f"O Documento que a CIA Tentou Apagar da História: {tema_clean}",
        "secoes": secoes,
        "palavras_totais_estimadas": sum(s["palavras_alvo"] for s in secoes),
    }

if __name__ == "__main__":
    res = gerar_roteiro_short_autonomo(
        "Operação Stargate Arquivo Secreto",
        enigma_tipo="radar_tatico",
        enigma_pos="SE",
        dificuldade="extremo",
    )
    print(f"Roteiro Autônomo Gerado com Sucesso!")
    print(f"Título: {res['titulo']}")
    print(f"Total Palavras: {res['palavras_totais']} (Duração Prevista: {res['duracao_estimada_s']}s)")
    for b in res["blocos"]:
        print(f"  [{b['id']}] {b['fase']} -> '{b['texto']}' ({b['sfx']})")
