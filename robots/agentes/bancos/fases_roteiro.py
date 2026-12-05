"""Templates locais de roteiro por fase — 100% determinísticos, sem API e sem IA.

Short: 8 fases (gancho / contexto / evidencia_1 / evidencia_2 /
contraponto / virada / consequencia / cta), na progressão pedida por
``robots/roteiro.py`` (gancho, contexto, evidências, contraponto,
consequência e conclusão + CTA final). Texto montado a partir do tema
com rotação por índice (o índice base varia por tema e por canal, via
hash estável, para que temas e canais diferentes não usem sempre o
mesmo template).

Variedade (expansão 2026-12-05): cada fase tem 5-6 templates
(42 no Short, 18 no longo) em vez de 3, e a fase do gancho é montada
por composição (``bancos.ganchos.compor_gancho``: abertura × núcleo ×
fecho, dentro de 2,6 s de fala). Os templates de uma mesma fase variam
o sujeito (documentos, relatos, fotos, números, testemunhas) para o
texto não soar igual de um vídeo para o outro.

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
    # Gancho: frases curtas (<=6 palavras com tema de até 3 palavras).
    # É o pool de fallback — o caminho normal compõe o gancho por
    # peças (ver bloco_short), que varia abertura e fecho por hash.
    "gancho": [
        "Você conhece {tema}?",
        "Descubra {tema} agora.",
        "{tema}: você sabia?",
        "{tema}: o segredo?",
        "A verdade sobre {tema}?",
        "{tema} vai te surpreender.",
    ],
    "contexto": [
        "Tudo começa com {tema}. Os registros oficiais contam uma versão dos fatos, mas os documentos que vieram à tona depois mostram detalhes que ficaram fora da história contada até aqui, e é justamente nesses detalhes que tudo muda de figura. Os arquivos estão lá até hoje, esperando quem queira olhar com atenção.",
        "Para entender {tema}, é preciso voltar ao começo. Quem estava envolvido, o que estava em jogo e por que tanta coisa ficou de fora da versão oficial: as respostas estão nos registros, e elas não combinam com o que foi divulgado. Os arquivos guardam a resposta, para quem tiver paciência de procurar.",
        "O caso parecia encerrado. Mas quando pesquisadores reviraram os arquivos, encontraram registros e relatos sobre {tema} que não apareciam na versão oficial, e cada documento novo revelava uma camada a mais da história. Nenhum deles, sozinho, contava tudo.",
        "O ponto de partida é um arquivo sobre {tema} que quase ninguém leu até o fim. Quem leu com atenção encontrou nomes e datas que não aparecem em nenhum resumo do caso, e a diferença entre o resumo e o arquivo é exatamente onde a história real começa a aparecer.",
        "Antes de qualquer conclusão sobre {tema}, vale entender o cenário: o lugar, a época e as pessoas envolvidas. Cada um desses elementos parecia comum, mas juntos eles formam um quadro que a versão oficial nunca mostrou por inteiro.",
    ],
    "evidencia_1": [
        "A primeira pista sobre {tema} está nos documentos. Um registro esquecido mostra uma sequência de fatos que não bate com a versão oficial, e quem comparou as datas percebeu que a história contada escondia uma parte importante do que aconteceu.",
        "Os arquivos sobre {tema} guardam a primeira evidência. Um documento específico, ignorado por anos, aponta para uma direção que ninguém tinha considerado, e os detalhes dele mudam completamente a leitura inicial do caso.",
        "Quando os registros sobre {tema} foram analisados com calma, surgiu a primeira evidência forte. Números, datas e nomes que pareciam soltos formaram uma sequência, e essa sequência aponta para uma explicação bem diferente da oficial.",
        "A primeira evidência sobre {tema} não veio de um documento, e sim de um relato. Uma testemunha contou detalhes que só quem estava lá poderia saber, e quando esses detalhes foram conferidos, bateram com registros que estavam guardados há anos.",
        "O primeiro sinal de que {tema} escondia mais do que parecia foi um número que não fechava. Uma conta simples, feita com os dados oficiais, mostrou uma diferença que ninguém tinha notado — e essa diferença virou a primeira pista do caso.",
    ],
    "evidencia_2": [
        "A segunda evidência sobre {tema} veio de outro lugar. Um relato independente confirma os mesmos detalhes do primeiro documento, e quando duas fontes que não se conhecem contam a mesma história, fica difícil tratar tudo como coincidência.",
        "Depois veio a segunda peça: outro arquivo sobre {tema}, de origem diferente, traz os mesmos nomes e as mesmas datas, e a coincidência entre fontes independentes é o que transforma uma suspeita em um fato difícil de ignorar.",
        "A segunda pista sobre {tema} fecha o cerco. Um novo documento reforça o que o primeiro já dizia, e juntos eles mostram um padrão: os mesmos fatos, contados por fontes diferentes, sempre na mesma direção.",
        "A segunda evidência veio de uma foto sobre {tema}. Uma imagem antiga, analisada com calma, mostra um detalhe no fundo que ninguém tinha percebido, e esse detalhe confirma o que o primeiro documento já sugeria.",
        "Depois do primeiro documento, veio o segundo: um registro de outra cidade, com outros nomes, contando a mesma sequência de fatos sobre {tema}. Duas fontes independentes, a mesma história — e a coincidência começou a parecer improvável demais.",
    ],
    "contraponto": [
        "Mas nem tudo é tão simples quando o assunto é {tema}. Existe uma leitura diferente, que diz que parte desses registros pode ter outra explicação, e é preciso ouvir esse outro lado antes de fechar qualquer conclusão sobre o caso.",
        "Só que {tema} também tem um contraponto. Há quem diga que os documentos foram interpretados com exagero, e essa dúvida é legítima: nem todo registro prova o que parece provar à primeira vista.",
        "Antes de concluir qualquer coisa sobre {tema}, vale olhar o outro lado. Os mesmos fatos já foram lidos de outro jeito, e essa segunda leitura existe por um motivo: alguns detalhes ainda não têm explicação fechada.",
        "Mas há quem olhe para {tema} e veja outra coisa. Para essas pessoas, os registros provam menos do que parecem provar, e a cautela é válida: uma história bem contada pode parecer mais sólida do que os fatos que a sustentam.",
        "O contraponto é simples: e se tudo sobre {tema} for coincidência? A pergunta é incômoda, mas precisa ser feita, porque é ela que separa uma investigação séria de uma história que só quer impressionar.",
    ],
    "virada": [
        "E é aqui que tudo vira quando o assunto é {tema}. Um registro esquecido, que quase ninguém tinha notado, liga fatos que pareciam isolados, e quando essa peça entra no lugar, a história inteira passa a fazer sentido de um jeito novo.",
        "Mas o detalhe central estava escondido o tempo todo. Quando ele aparece, nada mais faz sentido do mesmo jeito: as peças se encaixam, as datas batem e a versão oficial fica sem resposta para a pergunta principal.",
        "A virada está em um detalhe que quase ninguém percebeu. Ele estava nos arquivos desde o começo, e quando alguém finalmente o notou, todos os pontos se conectaram de uma vez só.",
        "A virada veio de uma pergunta que ninguém tinha feito sobre {tema}. Quando alguém finalmente perguntou por que um nome aparecia em dois arquivos sem nenhuma ligação aparente, a resposta ligou as duas pontas do caso de uma vez só.",
        "E então, no meio dos arquivos sobre {tema}, apareceu um registro com uma data errada. Não era um erro de digitação: era a prova de que alguém tinha mexido na história, e a partir daí tudo passou a fazer sentido.",
    ],
    "consequencia": [
        "Depois dessa virada, {tema} nunca mais foi o mesmo. O caso voltou a ser debatido, novos documentos foram pedidos e a pergunta que ficou é simples: se isso estava nos arquivos, por que ninguém tinha olhado para eles antes?",
        "A consequência foi imediata. O assunto voltou ao debate público, especialistas pediram acesso aos arquivos completos e a história, que parecia encerrada, ganhou um capítulo novo que ainda está sendo escrito.",
        "O desdobramento continua até hoje. Cada documento novo sobre {tema} reacende o debate, e o caso segue aberto justamente porque as perguntas mais importantes ainda não têm uma resposta oficial convincente.",
        "A consequência mais estranha é que o caso nunca foi oficialmente encerrado. Sem uma resposta final, {tema} volta sempre que um documento novo aparece, e cada retorno traz uma pergunta que a versão oficial ainda não respondeu.",
        "Depois de tudo, {tema} virou um caso de estudo. Pesquisadores usam os arquivos para mostrar como uma história pode ser contada de dois jeitos — e como os detalhes esquecidos costumam ser os mais importantes.",
    ],
    # CTA final sem o tema literal (ver docstring do módulo: o loop de
    # truncamento de robots/roteiro.py remove o último bloco quando ele
    # repete >=50% das palavras do gancho).
    "cta": [
        "Agora me conta nos comentários: qual detalhe mais te surpreendeu? Deixa o like e se inscreva para não perder o próximo arquivo.",
        "E você, já conhecia esse lado da história? Comenta aqui embaixo e se inscreva no canal para o próximo dossiê.",
        "Qual foi o detalhe que mais te pegou de surpresa? Escreve nos comentários e segue o canal para mais arquivos como este.",
        "Se esse arquivo te surpreendeu, comenta qual parte mais te pegou e segue o canal — o próximo documento é ainda mais estranho.",
        "Qual evidência te convenceu mais? Escreve nos comentários e se inscreva para não perder o próximo caso.",
        "Comenta aqui embaixo o que você achou do desfecho e segue o canal pra mais arquivos como este.",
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
        "Quase ninguém percebeu o detalhe central por trás dessa história, mas os registros oficiais sobre {tema} mostram uma versão bem diferente do que foi divulgado. A investigação começa justamente por esse detalhe, que passou despercebido por anos e hoje é a chave para entender tudo o que aconteceu, do primeiro registro ao último.",
        "A história começa de um jeito e termina de outro, e o ponto de virada estava nos arquivos o tempo todo. Neste vídeo, vamos reconstruir {tema} do começo ao fim, com os documentos, as datas e os relatos que ficaram fora da versão oficial, esperando alguém juntar as peças.",
        "Pouca gente sabe, mas {tema} tem um começo que quase ninguém conta. Antes dos arquivos, antes dos registros, havia uma história simples — e foi justamente essa simplicidade que fez todo mundo olhar para o lado errado por tanto tempo.",
    ],
    "contexto": [
        "Para entender {tema}, é preciso voltar ao contexto: quem estava envolvido, o que estava em jogo e por que tanta coisa ficou de fora da versão oficial. O cenário parecia comum, mas cada documento novo revelava uma camada a mais de uma história que ninguém tinha contado por inteiro, e que muda o sentido do caso.",
        "O cenário ao redor do caso parecia comum, mas cada documento novo sobre {tema} revelava uma camada a mais da história. Antes de olhar as evidências, vale entender o momento em que tudo aconteceu, porque o contexto explica por que tantos detalhes foram ignorados na época, quando ninguém prestava atenção neles.",
        "O contexto é o que quase ninguém estuda, e é justamente ele que explica tudo sobre {tema}. A época, o lugar e as pessoas envolvidas formam um cenário que a versão oficial resumiu em poucas linhas — e o resumo esconde mais do que revela.",
    ],
    "evidencia": [
        "Quando pesquisadores analisaram os arquivos sobre {tema}, surgiu uma sequência de pistas que mudou completamente a interpretação inicial do público. As evidências não apareceram de uma vez: foram surgindo aos poucos, e cada uma apontava para a mesma direção, sem deixar margem para dúvida.",
        "As evidências sobre {tema} não apareceram de uma só vez. Elas foram surgindo aos poucos, em documentos diferentes, e cada uma apontava para a mesma direção, até que o conjunto ficou grande demais para ser tratado como coincidência, e o conjunto não deixa dúvida.",
        "A evidência mais forte sobre {tema} não está num único documento, e sim na soma deles. Cada arquivo, sozinho, parece pequeno; juntos, eles formam uma sequência que aponta sempre para a mesma direção, sem espaço para dúvida.",
    ],
    "virada": [
        "Nos bastidores desse episódio envolvendo {tema}, decisões estratégicas e números expressivos permaneceram fora dos holofotes por anos antes de virem à tona. E então veio a virada: um registro esquecido ligou fatos que pareciam isolados e reescreveu o caso, e nada voltou a ser como antes.",
        "E então veio a virada: um registro esquecido sobre {tema} ligou fatos que pareciam isolados e reescreveu o caso. O que parecia uma sequência de coincidências se revelou um padrão, e o padrão mudou a forma como todos passaram a olhar para o episódio, e o episódio ganhou outro sentido.",
        "A virada não veio de uma revelação bombástica, e sim de um detalhe pequeno. Uma data, um nome, uma assinatura fora do lugar — e de repente o caso inteiro sobre {tema} precisou ser contado de novo, do começo.",
    ],
    "desfecho": [
        "No fim, {tema} deixa uma lição clara: a versão oficial raramente conta a história inteira, e os detalhes esquecidos costumam ser os mais importantes. O caso continua sendo debatido justamente porque as perguntas centrais ainda não têm resposta oficial, e o debate continua aberto.",
        "O desfecho não fecha todas as portas: ele abre perguntas novas, e é por isso que o caso continua sendo debatido. O que fica é a lição de que os arquivos guardam mais do que a versão oficial jamais contou sobre {tema}, e os arquivos seguem guardando respostas.",
        "O desfecho é um lembrete: histórias bem contadas escondem perguntas, e as perguntas certas valem mais do que as respostas rápidas. {tema} segue em aberto, e os arquivos continuam lá, esperando quem queira olhar.",
    ],
    "cta": [
        "Agora que você conhece os detalhes reais sobre {tema}, me conta nos comentários qual ponto chamou mais a sua atenção e inscreva-se para o próximo dossiê. A investigação continua, e o próximo arquivo já está sendo preparado.",
        "Se {tema} te surpreendeu, deixa nos comentários qual detalhe mais chamou a sua atenção e se inscreva para não perder o próximo vídeo. Tem muito arquivo ainda por abrir, e o próximo caso é ainda mais estranho.",
        "Se {tema} te fez repensar o que você sabia, deixa nos comentários o detalhe que mais te marcou e inscreva-se para o próximo dossiê. A investigação continua, e o próximo arquivo já está na mesa.",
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
    palavras = [p.strip(".,;:!?()[]{}\"'") for p in palavras]
    palavras = [p for p in palavras if p]
    return " ".join(palavras[:3]) if palavras else "este assunto"


def bloco_short(fase: str, tema: str, indice: int = 0, semente: int = 0, canal: str = "", fatos: dict | None = None) -> str:
    """Texto de um bloco do Short para ``fase`` e ``tema``.

    Rotação por índice: ``(indice + semente) % len(modelos)`` — a
    ``semente`` (hash do canal, por exemplo) faz canais diferentes
    usarem templates diferentes para o mesmo tema. Sem semente, o
    comportamento é idêntico ao anterior (só ``indice``).

    A fase ``gancho`` é montada por composição
    (``bancos.ganchos.compor_gancho``: abertura × núcleo × fecho,
    dentro de 2,6 s); os 6 templates de ``TEMPLATES_SHORT["gancho"]``
    ficam como fallback caso a composição não esteja disponível.
    """
    fase = str(fase or "contexto").strip().lower()
    tema = (tema or "este assunto").strip()
    if fase == "gancho":
        try:
            from .ganchos import compor_gancho as _compor

            return _compor(tema, semente=int(indice) + int(semente or 0), canal=canal or None, fatos=fatos)
        except Exception:
            pass
    modelos = TEMPLATES_SHORT.get(fase) or TEMPLATES_SHORT["contexto"]
    idx = (int(indice) + int(semente or 0)) % len(modelos)
    tema_usado = _tema_gancho(tema) if fase == "gancho" else tema
    return modelos[idx].format(tema=tema_usado)


def cena_longa(fase: str, tema: str, indice: int = 0, semente: int = 0, canal: str = "") -> str:
    """Texto de uma cena do vídeo longo para ``fase`` e ``tema``.

    Mesma rotação de ``bloco_short``: ``(indice + semente) % len``.
    """
    modelos = TEMPLATES_LONGO.get(fase) or TEMPLATES_LONGO["contexto"]
    idx = (int(indice) + int(semente or 0)) % len(modelos)
    return modelos[idx].format(tema=(tema or "este assunto").strip())
