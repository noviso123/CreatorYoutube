"""Banco local de ganchos virais — 100% determinístico, sem API e sem IA.

Cada ângulo tem templates curtos (gancho de até ~2,6 s de fala, ou seja,
cerca de 8–12 palavras), com o placeholder ``{tema}``. O gerador
determinístico de ``robots/agentes/compat.py`` escolhe o template por
índice (rotação), nunca por sorteio aleatório sem semente.
"""
from __future__ import annotations

# Ângulos do playbook viral, na ordem de rotação usada pelos geradores.
ANGULOS = ["pergunta", "revelacao", "contraste", "misterio", "desafio"]

GANCHOS: dict[str, list[str]] = {
    "pergunta": [
        "O que {tema} esconde de você?",
        "Você conhece o segredo de {tema}?",
        "Por que esconderam {tema} de você?",
        "O que há por trás de {tema}?",
        "Será que {tema} é o que parece?",
    ],
    "revelacao": [
        "A verdade sobre {tema} veio à tona.",
        "O detalhe de {tema} que muda tudo.",
        "Revelado: o lado oculto de {tema}.",
        "O arquivo secreto de {tema} foi aberto.",
        "Isso sobre {tema} quase ninguém viu.",
    ],
    "contraste": [
        "Todo mundo errou sobre {tema}.",
        "{tema}: o que contaram versus a verdade.",
        "{tema} parece simples. Não é.",
        "O outro lado de {tema}.",
    ],
    "misterio": [
        "O mistério de {tema} sem resposta.",
        "Algo estranho ronda {tema}.",
        "O caso de {tema} continua aberto.",
        "Ninguém explica {tema}.",
    ],
    "desafio": [
        "Explique {tema} sem se surpreender.",
        "Só 1% conhece o fim de {tema}.",
        "Adivinhe o segredo de {tema}.",
        "Assista até o fim: {tema} surpreende.",
    ],
}


def gancho_para(tema: str, angulo: str = "pergunta", indice: int = 0) -> str:
    """Devolve um gancho do banco para ``tema``/``angulo`` (rotação por índice)."""
    modelos = GANCHOS.get(angulo) or GANCHOS["pergunta"]
    modelo = modelos[indice % len(modelos)]
    return modelo.format(tema=(tema or "este assunto").strip())


def listar_angulos() -> list[str]:
    """Ângulos disponíveis no playbook, em ordem de rotação."""
    return list(ANGULOS)
