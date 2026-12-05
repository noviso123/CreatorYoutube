"""Templates locais de roteiro por fase — 100% determinísticos, sem API e sem IA.

Short: 8 fases (gancho / contexto / evidencia_1 / evidencia_2 /
contraponto / virada / consequencia / cta), na progressão pedida por
``robots/roteiro.py`` (gancho, contexto, evidências, contraponto,
consequência e conclusão + CTA final). Texto montado a partir do tema
com rotação por índice (o índice base varia por tema, via hash estável,
para que temas diferentes não usem sempre o mesmo template).

Alvos de duração (medidos com tema de 2 palavras; ver
``validar_roteiro_short`` em regras_virais.py e a calibração de TTS em
``robots/roteiro.py`` — 3,25 palavras/s em pt-BR):
- gancho: 1 frase curta (<=6 palavras com tema de até 3 palavras),
  sempre com gatilho de 2ª pessoa ("você"/"descubra", regra R2 do
  playbook §1) e dentro de 2,6 s de fala;
- Short total: ~244-300 palavras (~85-120 s a 2,5 pal/s; ~75-92 s de
  TTS real a 3,25 pal/s), dentro da faixa do playbook §2 (75-120 s) e
  de ``robots/roteiro.py`` (199-318 palavras);
- CTA final SEM o tema literal: o bloco final precisa ter baixa
  sobreposição de palavras com o gancho, senão ``robots/roteiro.py``
  (loop de truncamento, ``while len(blocos) > 5``) o remove por
  considerá-lo repetição do bloco 0.

Longo: 6 atos (abertura / contexto / evidência / virada / desfecho /
cta), cada cena com 40-90 palavras (faixa de
``validar_roteiro_longo``), texto, busca visual em inglês e capítulo.
"""
from __future__ import annotations

# Ordem das fases do Short (8 blocos progressivos).
FASES_SHORT = [
    "gancho",
    "contexto",
    "evidencia_1",
    "evidencia_2",
    "contraponto",
    "virada",
    "consequencia",
    "cta",
]

TEMPLATES_SHORT: dict[str, list[str]] = {
    "gancho": [
        "Você conhece {tema}?",
        "Descubra {tema} agora.",
        "{tema}: você sabia?",
    ],
    "contexto": [
        "Tudo começa com {tema}. Os registros oficiais contam uma versão dos fatos, mas os documentos que vieram à tona depois mostram detalhes que ficaram fora da história contada até aqui, e é justamente nesses detalhes que tudo muda de figura. Os arquivos estão lá até hoje, esperando quem queira olhar com atenção.",
        "Para entender {tema}, é preciso voltar ao começo. Quem estava envolvido, o que estava em jogo e por que tanta coisa ficou de fora da versão oficial: as respostas estão nos registros, e elas não combinam com o que foi divulgado. Os arquivos guardam a resposta, para quem tiver paciência de procurar.",
        "O caso de {tema} parecia encerrado. Mas quando pesquisadores reviraram os arquivos, encontraram registros e relatos que não apareciam na versão oficial, e cada documento novo revelava uma camada a mais da história. Nenhum deles, sozinho, contava tudo.",
    ],
    "evidencia_1": [
        "A primeira pista sobre {tema} está nos documentos. Um registro esquecido mostra uma sequência de fatos que não bate com a versão oficial, e quem comparou as datas percebeu que a história contada escondia uma parte importante do que aconteceu.",
        "Os arquivos relacionados a {tema} guardam a primeira evidência. Um documento específico, ignorado por anos, aponta para uma direção que ninguém tinha considerado, e os detalhes dele mudam completamente a leitura inicial do caso.",
        "Quando os registros de {tema} foram analisados com calma, surgiu a primeira evidência forte. Números, datas e nomes que pareciam soltos formaram uma sequência, e essa sequência aponta para uma explicação bem diferente da oficial.",
    ],
    "evidencia_2": [
        "A segunda evidência de {tema} veio de outro lugar. Um relato independente confirma os mesmos detalhes do primeiro documento, e quando duas fontes que não se conhecem contam a mesma história, fica difícil tratar tudo como coincidência.",
        "Depois veio a segunda peça de {tema}. Outro arquivo, de origem diferente, traz os mesmos nomes e as mesmas datas, e a coincidência entre fontes independentes é o que transforma uma suspeita em um fato difícil de ignorar.",
        "A segunda pista sobre {tema} fecha o cerco. Um novo documento reforça o que o primeiro já dizia, e juntos eles mostram um padrão: os mesmos fatos, contados por fontes diferentes, sempre na mesma direção.",
    ],
    "contraponto": [
        "Mas nem tudo é tão simples em {tema}. Existe uma leitura diferente, que diz que parte desses registros pode ter outra explicação, e é preciso ouvir esse outro lado antes de fechar qualquer conclusão sobre o caso.",
        "Só que {tema} também tem um contraponto. Há quem diga que os documentos foram interpretados com exagero, e essa dúvida é legítima: nem todo registro prova o que parece provar à primeira vista.",
        "Antes de concluir qualquer coisa sobre {tema}, vale olhar o outro lado. Os mesmos fatos já foram lidos de outro jeito, e essa segunda leitura existe por um motivo: alguns detalhes ainda não têm explicação fechada.",
    ],
    "virada": [
        "E é aqui que tudo vira em {tema}. Um registro esquecido, que quase ninguém tinha notado, liga fatos que pareciam isolados, e quando essa peça entra no lugar, a história inteira passa a fazer sentido de um jeito novo.",
        "Mas o detalhe central de {tema} estava escondido o tempo todo. Quando ele aparece, nada mais faz sentido do mesmo jeito: as peças se encaixam, as datas batem e a versão oficial fica sem resposta para a pergunta principal.",
        "A virada de {tema} está em um detalhe que quase ninguém percebeu. Ele estava nos arquivos desde o começo, e quando alguém finalmente o notou, todos os pontos se conectaram de uma vez só.",
    ],
    "consequencia": [
        "Depois dessa virada, {tema} nunca mais foi o mesmo. O caso voltou a ser debatido, novos documentos foram pedidos e a pergunta que ficou é simples: se isso estava nos arquivos, por que ninguém tinha olhado para eles antes?",
        "A consequência de {tema} foi imediata. O assunto voltou ao debate público, especialistas pediram acesso aos arquivos completos e a história, que parecia encerrada, ganhou um capítulo novo que ainda está sendo escrito.",
        "O desdobramento de {tema} continua até hoje. Cada documento novo reacende o debate, e o caso segue aberto justamente porque as perguntas mais importantes ainda não têm uma resposta oficial convincente.",
    ],
    # CTA final sem o tema literal (ver docstring do módulo: o loop de
    # truncamento de robots/roteiro.py remove o último bloco quando ele
    # repete >=50% das palavras do gancho).
    "cta": [
        "Agora me conta nos comentários: qual detalhe mais te surpreendeu? Deixa o like e se inscreva para não perder o próximo arquivo.",
        "E você, já conhecia esse lado da história? Comenta aqui embaixo e se inscreva no canal para o próximo dossiê.",
        "Qual foi o detalhe que mais te pegou de surpresa? Escreve nos comentários e segue o canal para mais arquivos como este.",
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
        "Quase ninguém percebeu o detalhe central por trás de {tema}, mas os registros oficiais mostram uma história bem diferente do que foi divulgado. A investigação começa justamente por esse detalhe, que passou despercebido por anos e hoje é a chave para entender tudo o que aconteceu, do primeiro registro ao último.",
        "A história de {tema} começa de um jeito e termina de outro, e o ponto de virada estava nos arquivos o tempo todo. Neste vídeo, vamos reconstruir o caso do começo ao fim, com os documentos, as datas e os relatos que ficaram fora da versão oficial, esperando alguém juntar as peças.",
    ],
    "contexto": [
        "Para entender {tema}, é preciso voltar ao contexto: quem estava envolvido, o que estava em jogo e por que tanta coisa ficou de fora da versão oficial. O cenário parecia comum, mas cada documento novo revelava uma camada a mais de uma história que ninguém tinha contado por inteiro, e que muda o sentido do caso.",
        "O cenário ao redor de {tema} parecia comum, mas cada documento novo revelava uma camada a mais da história. Antes de olhar as evidências, vale entender o momento em que tudo aconteceu, porque o contexto explica por que tantos detalhes foram ignorados na época, quando ninguém prestava atenção neles.",
    ],
    "evidencia": [
        "Quando pesquisadores analisaram os arquivos relacionados a {tema}, surgiu uma sequência de pistas que mudou completamente a interpretação inicial do público. As evidências não apareceram de uma vez: foram surgindo aos poucos, e cada uma apontava para a mesma direção, sem deixar margem para dúvida.",
        "As evidências sobre {tema} não apareceram de uma só vez. Elas foram surgindo aos poucos, em documentos diferentes, e cada uma apontava para a mesma direção, até que o conjunto ficou grande demais para ser tratado como coincidência, e o conjunto não deixa dúvida.",
    ],
    "virada": [
        "Nos bastidores desse episódio envolvendo {tema}, decisões estratégicas e números expressivos permaneceram fora dos holofotes por anos antes de virem à tona. E então veio a virada: um registro esquecido ligou fatos que pareciam isolados e reescreveu o caso, e nada voltou a ser como antes.",
        "E então veio a virada: um registro esquecido sobre {tema} ligou fatos que pareciam isolados e reescreveu o caso. O que parecia uma sequência de coincidências se revelou um padrão, e o padrão mudou a forma como todos passaram a olhar para o episódio, e o episódio ganhou outro sentido.",
    ],
    "desfecho": [
        "No fim, {tema} deixa uma lição clara: a versão oficial raramente conta a história inteira, e os detalhes esquecidos costumam ser os mais importantes. O caso continua sendo debatido justamente porque as perguntas centrais ainda não têm resposta oficial, e o debate continua aberto.",
        "O desfecho de {tema} não fecha todas as portas: ele abre perguntas novas, e é por isso que o caso continua sendo debatido. O que fica é a lição de que os arquivos guardam mais do que a versão oficial jamais contou, e os arquivos seguem guardando respostas.",
    ],
    "cta": [
        "Agora que você conhece os detalhes reais de {tema}, me conta nos comentários qual ponto chamou mais a sua atenção e inscreva-se para o próximo dossiê. A investigação continua, e o próximo arquivo já está sendo preparado.",
        "Se {tema} te surpreendeu, deixa nos comentários qual detalhe mais chamou a sua atenção e se inscreva para não perder o próximo vídeo. Tem muito arquivo ainda por abrir, e o próximo caso é ainda mais estranho.",
    ],
}

# Ordem das fases do longo: abertura, contexto, evidência, evidência, virada, desfecho.
# O CTA final vai embutido no desfecho/conclusão do roteiro longo.
FASES_LONGO = ["abertura", "contexto", "evidencia", "evidencia", "virada", "desfecho"]


def _tema_gancho(tema: str) -> str:
    """Tema curto para o gancho: no máximo as 3 primeiras palavras.

    O gancho precisa caber em 2,6 s de fala (<=6 palavras); com temas
    longos ("o arquivo secreto da CIA") o tema inteiro estouraria o
    limite, então o gancho usa só o começo do tema.
    """
    palavras = str(tema or "este assunto").strip().split()
    return " ".join(palavras[:3]) if palavras else "este assunto"


def bloco_short(fase: str, tema: str, indice: int = 0) -> str:
    """Texto de um bloco do Short para ``fase`` e ``tema`` (rotação por índice)."""
    modelos = TEMPLATES_SHORT.get(fase) or TEMPLATES_SHORT["contexto"]
    tema_usado = _tema_gancho(tema) if fase == "gancho" else (tema or "este assunto").strip()
    return modelos[indice % len(modelos)].format(tema=tema_usado)


def cena_longa(fase: str, tema: str, indice: int = 0) -> str:
    """Texto de uma cena do vídeo longo para ``fase`` e ``tema``."""
    modelos = TEMPLATES_LONGO.get(fase) or TEMPLATES_LONGO["contexto"]
    return modelos[indice % len(modelos)].format(tema=(tema or "este assunto").strip())
