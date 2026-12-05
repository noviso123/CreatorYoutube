"""Templates locais de roteiro por fase — 100% determinísticos, sem API e sem IA.

Short: 4 fases (gancho / desenvolvimento / virada / cta), texto montado a
partir do tema com rotação por índice.
Longo: 6 atos (abertura / contexto / evidência / virada / desfecho / cta),
cada cena com texto, busca visual em inglês e capítulo.
"""
from __future__ import annotations

FASES_SHORT = ["gancho", "desenvolvimento", "virada", "cta"]

TEMPLATES_SHORT: dict[str, list[str]] = {
    "gancho": [
        "O segredo de {tema} finalmente veio à tona. Fica até o fim.",
        "A verdade sobre {tema} é diferente do que te contaram.",
        "O que aconteceu com {tema} ninguém explicou — até agora.",
    ],
    "desenvolvimento": [
        "Tudo começa com um fato simples sobre {tema}: os registros mostram uma história bem diferente da versão oficial.",
        "Quando olhamos os detalhes de {tema}, aparece uma sequência de pistas que muda completamente a interpretação inicial.",
        "Os bastidores de {tema} revelam decisões e números que ficaram fora dos holofotes por muito tempo.",
    ],
    "virada": [
        "E é aqui que tudo vira: a peça que faltava sobre {tema} conecta todos os pontos de uma vez.",
        "Mas o detalhe central de {tema} estava escondido o tempo todo — e quando ele aparece, nada mais faz sentido do mesmo jeito.",
    ],
    "cta": [
        "Agora me conta nos comentários: qual detalhe de {tema} mais te surpreendeu? E se inscreva para o próximo arquivo.",
        "Se {tema} te surpreendeu, deixa o like e se inscreva para não perder o próximo dossiê.",
    ],
}

# Capítulos do vídeo longo, na ordem de exibição.
ATOS_LONGO = [
    "Ato 1: O Caso",
    "Ato 2: Os Registros",
    "Ato 3: As Evidências",
    "Ato 4: A Virada",
    "Ato 5: O Que Ficou Escondido",
    "Ato 6: Conclusão",
]

TEMPLATES_LONGO: dict[str, list[str]] = {
    "abertura": [
        "Quase ninguém percebeu o detalhe central por trás de {tema}, mas os registros oficiais mostram uma história bem diferente do que foi divulgado.",
        "A história de {tema} começa de um jeito e termina de outro — e o ponto de virada estava nos arquivos o tempo todo.",
    ],
    "contexto": [
        "Para entender {tema}, é preciso voltar ao contexto: quem estava envolvido, o que estava em jogo e por que tanta coisa ficou de fora da versão oficial.",
        "O cenário ao redor de {tema} parecia comum, mas cada documento novo revelava uma camada a mais da história.",
    ],
    "evidencia": [
        "Quando pesquisadores analisaram os arquivos relacionados a {tema}, surgiu uma sequência de pistas que mudou completamente a interpretação inicial do público.",
        "As evidências sobre {tema} não apareceram de uma vez: foram surgindo aos poucos, e cada uma apontava para a mesma direção.",
    ],
    "virada": [
        "Nos bastidores desse episódio envolvendo {tema}, decisões estratégicas e números expressivos permaneceram fora dos holofotes por anos antes de virem à tona.",
        "E então veio a virada: um registro esquecido sobre {tema} ligou fatos que pareciam isolados e reescreveu o caso.",
    ],
    "desfecho": [
        "No fim, {tema} deixa uma lição clara: a versão oficial raramente conta a história inteira, e os detalhes esquecidos costumam ser os mais importantes.",
        "O desfecho de {tema} não fecha todas as portas — ele abre perguntas novas, e é por isso que o caso continua sendo debatido.",
    ],
    "cta": [
        "Agora que você conhece os detalhes reais de {tema}, me conta nos comentários qual ponto chamou mais a sua atenção e inscreva-se para o próximo dossiê.",
    ],
}

# Ordem das fases do longo: abertura, contexto, evidência, evidência, virada, desfecho.
# O CTA final vai embutido no desfecho/conclusão do roteiro longo.
FASES_LONGO = ["abertura", "contexto", "evidencia", "evidencia", "virada", "desfecho"]


def bloco_short(fase: str, tema: str, indice: int = 0) -> str:
    """Texto de um bloco do Short para ``fase`` e ``tema`` (rotação por índice)."""
    modelos = TEMPLATES_SHORT.get(fase) or TEMPLATES_SHORT["desenvolvimento"]
    return modelos[indice % len(modelos)].format(tema=(tema or "este assunto").strip())


def cena_longa(fase: str, tema: str, indice: int = 0) -> str:
    """Texto de uma cena do vídeo longo para ``fase`` e ``tema``."""
    modelos = TEMPLATES_LONGO.get(fase) or TEMPLATES_LONGO["contexto"]
    return modelos[indice % len(modelos)].format(tema=(tema or "este assunto").strip())
