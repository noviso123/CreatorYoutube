"""Banco local de ganchos virais — 100% determinístico, sem API e sem IA.

Como funciona a variedade (3 camadas, todas por hash estável — o mesmo
tema + canal sempre gera o mesmo gancho, mas temas e canais diferentes
geram ganchos diferentes):

1. **Banco fixo** (``GANCHOS``): 12 ângulos × 4-6 templates = 58 ganchos
   prontos. ``gancho_para()`` mantém a API antiga (rotação por índice).
2. **Composição** (``compor_gancho()``): o gancho é montado por peças —
   abertura × núcleo (tema curto ou nome próprio extraído dos fatos) ×
   fecho — com enquadramento no limite do playbook (gancho de até 2,6 s
   de fala, ~6 palavras). Só as combinações geram centenas de ganchos
   distintos a partir de poucas dezenas de peças.
3. **Memória** (``anti_repeticao.usados_recentes``): com ``canal``
   informado, a composição pula ganchos já usados recentemente naquele
   canal (cooldown de 5) e o agente registra o uso depois de gerar.

**Voz por canal**: ``FAMILIAS_NICHO`` ordena os ângulos e acrescenta
aberturas por nicho (mistério, drama, terapia, dia a dia, games).
``nicho_do_canal()`` resolve o nicho pelo ``canal_id`` (mapa dos 5
canais + heurística por palavra-chave).

**Hook de aprendizado** (ponto de integração com o ciclo de
métricas/aprendizado, implementado por outro agente): ``compor_gancho``
aceita ``preferencias={"angulos_preferidos": [...]}`` para priorizar
ângulos vencedores do canal. Sem preferências, o comportamento é o
padrão deste arquivo — o aprendizado nunca é obrigatório.
"""
from __future__ import annotations

import hashlib

# Ângulos do playbook viral, na ordem de rotação usada pelos geradores.
# Os 5 primeiros são os ângulos originais (ordem preservada); os 7
# seguintes foram acrescentados na expansão de 2026-12-05.
ANGULOS = [
    "pergunta",
    "revelacao",
    "contraste",
    "misterio",
    "desafio",
    "evidencia",
    "alerta",
    "arquivo",
    "curiosidade",
    "emocao",
    "conspiracao",
    "teste",
]

# Gancho de abertura: no máximo 2,6 s de fala (~6 palavras a 2,5 pal/s).
GANCHO_MAX_PALAVRAS = 6

GANCHOS: dict[str, list[str]] = {
    "pergunta": [
        "O que {tema} esconde de você?",
        "Você conhece o segredo de {tema}?",
        "Por que esconderam {tema} de você?",
        "O que há por trás de {tema}?",
        "Será que {tema} é o que parece?",
        "Você sabe o que realmente é {tema}?",
    ],
    "revelacao": [
        "A verdade sobre {tema} veio à tona.",
        "O detalhe de {tema} que muda tudo.",
        "Revelado: o lado oculto de {tema}.",
        "O arquivo secreto de {tema} foi aberto.",
        "Isso sobre {tema} quase ninguém viu.",
        "A prova de {tema} que ninguém esperava.",
    ],
    "contraste": [
        "Todo mundo errou sobre {tema}.",
        "{tema}: o que contaram versus a verdade.",
        "{tema} parece simples. Não é.",
        "O outro lado de {tema}.",
        "Esquece o que te contaram sobre {tema}.",
        "{tema} não é o que você pensa.",
    ],
    "misterio": [
        "O mistério de {tema} sem resposta.",
        "Algo estranho ronda {tema}.",
        "O caso de {tema} continua aberto.",
        "Ninguém explica {tema}.",
        "O enigma de {tema} desafia todo mundo.",
        "Tem algo errado com {tema}.",
    ],
    "desafio": [
        "Explique {tema} sem se surpreender.",
        "Só 1% conhece o fim de {tema}.",
        "Adivinhe o segredo de {tema}.",
        "Assista até o fim: {tema} surpreende.",
        "Você consegue explicar {tema}?",
        "Duvido você acertar sobre {tema}.",
    ],
    "evidencia": [
        "Os documentos de {tema} não mentem.",
        "A prova de {tema} estava nos arquivos.",
        "Os registros de {tema} contam outra história.",
        "A evidência de {tema} mudou o caso.",
    ],
    "alerta": [
        "Cuidado com o que te contaram sobre {tema}.",
        "Antes de acreditar em {tema}, veja isto.",
        "O alerta sobre {tema} que ninguém deu.",
        "Não ignore o que {tema} esconde.",
    ],
    "arquivo": [
        "O arquivo de {tema} voltou a ser aberto.",
        "Nos arquivos, {tema} tem outra versão.",
        "O documento esquecido de {tema} reapareceu.",
        "Os arquivos guardam {tema} até hoje.",
    ],
    "curiosidade": [
        "O detalhe curioso de {tema} que viralizou.",
        "Você não vai acreditar no detalhe de {tema}.",
        "A curiosidade sobre {tema} que ninguém contou.",
        "O fato estranho de {tema} que poucos sabem.",
    ],
    "emocao": [
        "A história de {tema} que emociona até hoje.",
        "O lado humano de {tema} que ninguém mostrou.",
        "{tema} marcou quem viveu — e quem ouviu.",
        "A reviravolta de {tema} que ninguém esperava.",
    ],
    "conspiracao": [
        "O que tentaram esconder sobre {tema}.",
        "A versão oficial de {tema} não fecha.",
        "Quem lucra com o silêncio sobre {tema}?",
        "O segredo de {tema} que não queriam revelar.",
    ],
    "teste": [
        "Teste: o que você sabe sobre {tema}?",
        "Você passaria no teste de {tema}?",
        "Responda rápido: o que é {tema} de verdade?",
        "Só quem conhece {tema} acerta essa.",
    ],
}

# Peças da composição: cada abertura recebe o núcleo (tema curto ou
# nome próprio) diretamente. Fechos de pontuação não contam como
# palavra; fechos de palavra somam 1-2 palavras ao total.
ABERTURAS_GANCHO: dict[str, list[str]] = {
    "pergunta": [
        "Você conhece",
        "Você sabia",
        "Será que",
        "O que há em",
        "Já ouviu falar de",
        "Você sabe o que é",
    ],
    "revelacao": [
        "A verdade sobre",
        "O segredo de",
        "Revelado:",
        "O lado oculto de",
        "A prova de",
        "O que esconderam em",
    ],
    "contraste": [
        "Todo mundo errou sobre",
        "O outro lado de",
        "Não é o que parece:",
        "A versão real de",
    ],
    "misterio": [
        "O mistério de",
        "Algo estranho em",
        "Ninguém explica",
        "O caso de",
        "O enigma de",
    ],
    "desafio": [
        "Explique",
        "Adivinhe o segredo de",
        "Só 1% conhece",
        "Duvido você acertar",
        "Você consegue explicar",
    ],
    "evidencia": [
        "Os documentos de",
        "A prova de",
        "Os registros de",
        "A evidência de",
    ],
    "alerta": [
        "Cuidado com",
        "Antes de acreditar em",
        "Não ignore",
        "O alerta sobre",
    ],
    "arquivo": [
        "O arquivo de",
        "O documento esquecido de",
        "Nos arquivos de",
        "O registro de",
    ],
    "curiosidade": [
        "O detalhe de",
        "Você não vai acreditar em",
        "A curiosidade sobre",
        "O fato estranho de",
    ],
    "emocao": [
        "A história de",
        "O lado humano de",
        "A reviravolta de",
        "A emoção de",
    ],
    "conspiracao": [
        "O que tentaram esconder em",
        "A versão oficial de",
        "Quem lucra com",
        "O segredo que esconderam em",
    ],
    "teste": [
        "Teste:",
        "Você passaria no teste de",
        "Responda rápido:",
        "Só quem conhece",
    ],
}

FECHOS_GANCHO: list[str] = [
    "?",
    "!",
    " agora.",
    " de verdade.",
    " até hoje.",
    " por anos.",
    " sem explicação.",
    ".",
]

# Famílias por nicho: ordem de ângulos preferida + aberturas extras.
# "geral" usa a ordem padrão dos 12 ângulos.
FAMILIAS_NICHO: dict[str, dict] = {
    "misterio": {
        "angulos": ["misterio", "revelacao", "pergunta", "evidencia", "arquivo",
                    "contraste", "conspiracao", "curiosidade", "alerta",
                    "desafio", "emocao", "teste"],
        "aberturas_extras": ["O arquivo secreto de", "Os registros mostram"],
    },
    "drama": {
        "angulos": ["emocao", "revelacao", "contraste", "pergunta", "misterio",
                    "evidencia", "curiosidade", "alerta", "desafio", "arquivo",
                    "conspiracao", "teste"],
        "aberturas_extras": ["A reviravolta de", "Ninguém esperava"],
    },
    "terapia": {
        "angulos": ["emocao", "pergunta", "curiosidade", "revelacao",
                    "contraste", "misterio", "evidencia", "alerta", "arquivo",
                    "desafio", "conspiracao", "teste"],
        "aberturas_extras": ["O que a terapia revela sobre", "A verdade que liberta em"],
    },
    "diaadia": {
        "angulos": ["curiosidade", "pergunta", "emocao", "teste", "contraste",
                    "revelacao", "misterio", "evidencia", "arquivo", "alerta",
                    "desafio", "conspiracao"],
        "aberturas_extras": ["Você já viveu", "O dia a dia de"],
    },
    "games": {
        "angulos": ["teste", "curiosidade", "desafio", "misterio", "pergunta",
                    "revelacao", "contraste", "evidencia", "arquivo", "alerta",
                    "emocao", "conspiracao"],
        "aberturas_extras": ["O glitch de", "Você consegue explicar"],
    },
    "geral": {
        "angulos": list(ANGULOS),
        "aberturas_extras": [],
    },
}

# Mapa fixo canal -> nicho (os 5 canais do projeto).
CANAIS_NICHO: dict[str, str] = {
    "jhonatansatiro1": "misterio",
    "jhonatan-diaadia": "diaadia",
    "spot-the-glitch": "games",
    "constelacao-sistemica-terapia": "terapia",
    "drama-shorts-play": "drama",
}


def _indice_estavel(texto: str, modulo: int) -> int:
    """Índice determinístico (hash MD5 estável entre execuções)."""
    if modulo <= 1:
        return 0
    return int(hashlib.md5(str(texto or "").encode("utf-8")).hexdigest(), 16) % modulo


def nicho_do_canal(canal_id: str | None, texto_nicho: str | None = None) -> str:
    """Nicho de um canal: mapa fixo dos 5 canais, senão heurística.

    A heurística lê palavras-chave do id / texto do nicho. Sem
    nenhuma pista, devolve "geral".
    """
    cid = str(canal_id or "").strip().lower()
    if cid in CANAIS_NICHO:
        return CANAIS_NICHO[cid]
    texto = f"{cid} {texto_nicho or ''}".lower()
    if any(k in texto for k in ("terapia", "constelacao", "constelação", "cura", "sistemica", "sistêmica")):
        return "terapia"
    if any(k in texto for k in ("drama", "novela")):
        return "drama"
    if any(k in texto for k in ("glitch", "games", "game", "spot")):
        return "games"
    if any(k in texto for k in ("diaadia", "dia a dia", "vlog", "rotina")):
        return "diaadia"
    if any(k in texto for k in ("misterio", "mistério", "enigma", "curiosidade", "investigacao", "investigação")):
        return "misterio"
    return "geral"


def angulos_para_nicho(nicho: str | None) -> list[str]:
    """Ângulos na ordem preferida do nicho (família primeiro)."""
    familia = FAMILIAS_NICHO.get(str(nicho or "geral").strip().lower())
    if not familia:
        return list(ANGULOS)
    ordem = [a for a in familia.get("angulos", []) if a in ANGULOS]
    for a in ANGULOS:
        if a not in ordem:
            ordem.append(a)
    return ordem


def _tema_curto(tema: str, max_palavras: int = 3) -> str:
    """Tema encurtado para caber no gancho: até N palavras de conteúdo.

    Artigos e preposições são descartados ("o arquivo secreto de 1969"
    vira "arquivo secreto 1969"), porque o gancho é montado como título
    ("O enigma de arquivo secreto 1969?") e o artigo no meio da frase
    soaria errado ("O enigma de o arquivo secreto?").
    """
    stop = {
        "o", "a", "os", "as", "um", "uma", "de", "do", "da", "dos", "das",
        "em", "no", "na", "nos", "nas", "para", "por", "com", "sem", "que",
        "se", "e", "ou", "como", "sobre", "entre", "ao", "aos", "à", "às",
    }
    palavras = [
        p.strip(".,;:!?()[]{}\"'")
        for p in str(tema or "este assunto").strip().split()
    ]
    palavras = [
        p for p in palavras
        if p and p.lower() not in stop
    ]
    if not palavras:
        palavras = str(tema or "este assunto").strip().split()
    return " ".join(palavras[:max_palavras]) if palavras else "este assunto"


def _enquadrar_gancho(abertura: str, nucleo: str, fecho: str) -> str:
    """Monta abertura + núcleo + fecho dentro de 6 palavras.

    Palavras do núcleo que já estão na abertura são descartadas
    ("O arquivo secreto de" + "arquivo secreto 1969" vira
    "O arquivo secreto de 1969?", e não "...de arquivo secreto?").
    Estratégia de corte, nesta ordem: fecho vira "?" (ou some),
    núcleo encolhe de 3 para 2 e depois 1 palavra. Se nem assim
    couber, devolve a montagem mais curta possível.
    """
    palavras_abertura = {
        p.lower().strip(".,;:!?") for p in str(abertura or "").split()
    }
    palavras_nucleo = [
        p for p in str(nucleo or "").strip().split()
        if p.lower().strip(".,;:!?") not in palavras_abertura
    ] or (str(nucleo or "").strip().split() or ["assunto"])
    for n_nucleo in (3, 2, 1):
        nuc = " ".join(palavras_nucleo[:n_nucleo])
        for f in (fecho, "?", ""):
            if f in ("?", "!"):
                texto = f"{abertura} {nuc}{f}"
            elif f:
                texto = f"{abertura} {nuc}{f}"
            else:
                texto = f"{abertura} {nuc}."
            if len(texto.split()) <= GANCHO_MAX_PALAVRAS:
                return texto
    return f"{abertura} {palavras_nucleo[0]}?"


def compor_gancho(
    tema: str,
    angulo: str | None = None,
    semente: int = 0,
    nicho: str | None = None,
    fatos: dict | None = None,
    canal: str | None = None,
    preferencias: dict | None = None,
    caminho_uso=None,
) -> str:
    """Monta um gancho por composição (abertura × núcleo × fecho).

    Determinístico: a mesma (tema, semente, canal) sempre devolve o
    mesmo gancho — exceto quando a memória de uso força a troca (o
    registro muda entre as gerações, e é isso que impede a repetição
    de um vídeo para o outro no mesmo canal).

    - ``angulo``: se vazio, é sorteado por hash dentro da ordem do nicho.
    - ``fatos``: dict de ``extrair_fatos``; o nome próprio vira núcleo
      em 1 de cada 3 sementes (quando tem até 3 palavras).
    - ``canal``: com canal, os ganchos usados recentemente (cooldown 5)
      são pulados — até 10 tentativas de outra combinação.
    - ``preferencias``: hook do ciclo de aprendizado, ex.
      ``{"angulos_preferidos": ["evidencia", "arquivo"]}`` — os ângulos
      preferidos passam para o começo da ordem. Sem preferências, o
      comportamento é o padrão deste arquivo.
    """
    tema = str(tema or "este assunto").strip()
    angulos = angulos_para_nicho(nicho)
    if preferencias:
        preferidos = [
            a for a in (preferencias.get("angulos_preferidos") or [])
            if a in angulos
        ]
        if preferidos:
            angulos = preferidos + [a for a in angulos if a not in preferidos]
    ang = (angulo or "").strip().lower()
    if ang not in ANGULOS:
        # Ângulo por hash de (tema + canal + semente): o mesmo tema em
        # canais diferentes começa em ângulos diferentes.
        ang = angulos[_indice_estavel(f"{tema}|{canal}|{semente}", len(angulos))]
    aberturas = list(ABERTURAS_GANCHO.get(ang, []))
    familia = FAMILIAS_NICHO.get(str(nicho or "geral").strip().lower(), {})
    for extra in familia.get("aberturas_extras", []):
        if extra not in aberturas:
            aberturas.append(extra)
    if preferencias:
        for extra in (preferencias.get("aberturas_preferidas") or []):
            if extra and extra not in aberturas:
                aberturas.append(str(extra))
    if not aberturas:
        aberturas = ABERTURAS_GANCHO["pergunta"]

    # Núcleo: nome próprio dos fatos (1 em cada 3 sementes) ou tema curto.
    fatos = fatos if isinstance(fatos, dict) else {}
    nome_fato = str(fatos.get("nome") or "").strip()
    if nome_fato and len(nome_fato.split()) <= 3 and (int(semente) % 3 == 0):
        nucleo = nome_fato
    else:
        nucleo = _tema_curto(tema, 3)

    recentes: list[str] = []
    if canal:
        try:
            from .anti_repeticao import usados_recentes as _recentes

            recentes = _recentes(canal, "gancho", n=5, caminho=caminho_uso)
        except Exception:
            recentes = []

    base_ab = _indice_estavel(f"{tema}|{canal}|{ang}|{semente}", len(aberturas))
    base_fe = _indice_estavel(f"{tema}|{canal}|{ang}|{semente}|fecho", len(FECHOS_GANCHO))
    primeiro = ""
    for tentativa in range(10):
        abertura = aberturas[(base_ab + tentativa) % len(aberturas)]
        fecho = FECHOS_GANCHO[(base_fe + tentativa) % len(FECHOS_GANCHO)]
        candidato = _enquadrar_gancho(abertura, nucleo, fecho)
        if not primeiro:
            primeiro = candidato
        if candidato not in recentes:
            return candidato
    return primeiro or _enquadrar_gancho(aberturas[base_ab], nucleo, "?")


def gancho_para(tema: str, angulo: str = "pergunta", indice: int = 0) -> str:
    """Devolve um gancho do banco para ``tema``/``angulo`` (rotação por índice)."""
    modelos = GANCHOS.get(angulo) or GANCHOS["pergunta"]
    modelo = modelos[indice % len(modelos)]
    return modelo.format(tema=(tema or "este assunto").strip())


def listar_angulos() -> list[str]:
    """Ângulos disponíveis no playbook, em ordem de rotação."""
    return list(ANGULOS)
