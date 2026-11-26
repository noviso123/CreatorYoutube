"""
Roteiro Canônico de Alto Impacto e Tensão Dramática:
A Vingança de Helena | Temporada 2 - Episódio 01: O RETORNO DO FUNDADOR

Estrutura de Retenção Absoluta (Gatilhos Psicológicos de Novela Vertical):
1. GANCHO INICIAL (0-3s): Quebra de expectativa e choque imediato.
2. CONFLITO & CELEBRAÇÃO DOS VILÕES (3-12s): Gabriel e Beatriz na cobertura olhando a chuva pela janela panorâmica, acreditando na vitória total.
3. VIRADA DE MESA E REVELAÇÃO (12-22s): O corte dramático para Helena viva no hospital descobrindo o álibi e o testamento lacrado.
4. GANCHO FINAL / CLIFFHANGER (22-28s): Gancho explosivo que obriga a assistir o Episódio 02.
"""

from typing import List, Dict, Any

ROTEIRO_T02_EP01_IMPACTANTE = {
    "temporada": 2,
    "episodio": 1,
    "titulo": "A Vingança de Helena | Temporada 2 - Episódio 01 #Shorts",
    "titulo_display": "EPISÓDIO 01: O RETORNO DO FUNDADOR",
    "gancho_final": "CONTINUA NO EPISÓDIO 02: O COFRE DO FUNDADOR...",
    "cenas": [
        # Cena 1: Gancho Inicial - Gabriel na Cobertura
        {
            "char": "gabriel",
            "cenario": "cobertura",
            "pos_x": 540,
            "emocao": "desafio",
            "texto_fala": "A ribanceira acabou com a Helena! Os freios falharam exatamente como planejei. Agora, todo o império do Fundador está em minhas mãos!",
            "legenda": "Os freios falharam...\nO império agora é MEU!",
            "destaque": "MEU!",
            "pausa_pos": 0.22,
        },
        # Cena 2: Celebração & O print icônico do usuário (Punch-In Zoom focado em Gabriel)
        {
            "char": "gabriel",
            "cenario": "cobertura",
            "pos_x": 540,
            "emocao": "desafio",
            "zoom": 1.25,
            "texto_fala": "Ninguém no conselho pode me derrubar. O verdadeiro jogo só está começando!",
            "legenda": "O verdadeiro JOGO\nsó está começando!",
            "destaque": "JOGO",
            "pausa_pos": 0.25,
        },
        # Cena 3: Beatriz entra com a cumplicidade venenosa
        {
            "char": "beatriz",
            "cenario": "cobertura",
            "pos_x": 540,
            "emocao": "desafio",
            "texto_fala": "Um brinde ao novo dono da holding! Com a esposa fora do testamento, nós temos o controle absoluto de cada bilhão!",
            "legenda": "Um brinde ao NOVO DONO\nde cada bilhão!",
            "destaque": "NOVO DONO",
            "pausa_pos": 0.22,
        },
        # Cena 4: A Reviravolta Chocante - Helena no Hospital
        {
            "char": "helena",
            "cenario": "hospital",
            "pos_x": 540,
            "emocao": "desafio",
            "texto_fala": "Eles acham que me mataram naquela curva... Mas eu sobrevivi, estou grávida do herdeiro legítimo, e a chave do cofre secreto do meu pai está comigo!",
            "legenda": "Eles acham que me MATARAM...\nmas o HERDEIRO está vivo!",
            "destaque": "HERDEIRO",
            "pausa_pos": 0.25,
        },
        # Cena 5: Gancho Final Explosivo (Punch-In Zoom em Helena jurando vingança)
        {
            "char": "helena",
            "cenario": "hospital",
            "pos_x": 540,
            "emocao": "desafio",
            "zoom": 1.25,
            "texto_fala": "Gabriel... aproveite seu último brinde. A vingança vai começar de dentro da sua própria casa!",
            "legenda": "A VINGANÇA vai começar\nde dentro da sua própria casa!",
            "destaque": "VINGANÇA",
            "pausa_pos": 0.35,
        },
    ]
}
