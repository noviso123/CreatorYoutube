"""Regras de SEO local — 100% determinístico, sem API e sem IA.

Título curto (≤50 caracteres), descrição e tags montados a partir do
tema com regras fixas. Nada aqui faz rede.

Variedade (expansão 2026-12-05): em vez de um único molde, há 15
modelos de título, 15 headlines de thumbnail e 5 modelos de descrição,
escolhidos por hash estável de (tema + semente) — temas diferentes
geram títulos diferentes, e o mesmo tema gera o mesmo título (o
determinismo é preservado). Com ``canal`` informado, os títulos e
headlines usados recentemente naquele canal são pulados (memória em
``anti_repeticao``), então dois vídeos seguidos do mesmo canal não
repetem o mesmo título. Os slots ``{fato}`` e ``{ano}`` são preenchidos
com os fatos extraídos do tema (ver ``robots/agentes/texto.py``:
``extrair_fatos``); sem fato, o modelo que precisa dele é pulado.
"""
from __future__ import annotations

import hashlib
import re

TITULO_MAX_CARACTERES = 50
DESCRICAO_MAX_CARACTERES = 5000
HEADLINE_THUMB_MAX_CARACTERES = 18
TAGS_MAX = 12

_TAGS_FIXAS = ["misterios reais", "arquivos secretos", "fatos ocultos", "curiosidades"]

# Modelos de título (sempre com {tema}; {fato} = nome próprio dos fatos,
# {ano} = ano extraído dos fatos — modelos com slot ausente são pulados).
MODELOS_TITULO: list[str] = [
    "{tema} — A Verdade Que Esconderam",
    "O Segredo de {tema} Finalmente Revelado",
    "{tema}: O Que Ninguém Te Contou",
    "A História Real Por Trás de {tema}",
    "{tema} Vai Te Deixar Sem Palavras",
    "Em {ano}, {tema} Mudou Tudo",
    "{fato}: O Detalhe Que Faltava em {tema}",
    "{tema}: A Prova Que Ninguém Viu",
    "O Arquivo Secreto de {tema}",
    "{tema} — O Caso Que Continua Aberto",
    "A Reviravolta de {tema} Que Ninguém Esperava",
    "{tema}: Verdade ou Invenção?",
    "Os Bastidores de {tema} Revelados",
    "{tema} — O Que Os Registros Mostram",
    "Descubra {tema} Antes Que Apaguem",
]

# Headlines de thumbnail (slot {curto} = tema curto em maiúsculas).
HEADLINES_THUMB: list[str] = [
    "{curto} REVELADO",
    "A VERDADE SOBRE {curto}",
    "{curto}: NINGUÉM TE CONTOU",
    "O SEGREDO DE {curto}",
    "{curto} — IMPOSSÍVEL IGNORAR",
    "{curto} EXPOSTO",
    "O CASO {curto}",
    "{curto} É REAL?",
    "A PROVA DE {curto}",
    "{curto} CHOCA",
    "NINGUÉM EXPLICA {curto}",
    "{curto}: A PROVA",
    "O ARQUIVO {curto}",
    "{curto} FINALMENTE",
    "DESCOBERTO: {curto}",
]

# Modelos de descrição (abertura variada; o resto é fixo por canal).
MODELOS_DESCRICAO: list[str] = [
    "Neste vídeo, investigamos {tema} — um assunto que intriga milhares de pessoas e esconde detalhes que quase ninguém conhece.\n\nVocê vai descobrir os fatos mais surpreendentes sobre {tema}, com contexto, evidências e uma conclusão que muda tudo.\n\nSe inscreva no canal e ative o sininho para não perder o próximo vídeo.",
    "O que realmente aconteceu com {tema}? Neste vídeo, reunimos os documentos, os relatos e as evidências que ficaram fora da versão oficial — e o resultado vai te surpreender.\n\nAssista até o fim e conta nos comentários qual detalhe mais chamou a sua atenção.",
    "Arquivos, datas e relatos: {tema} é um daqueles casos que parecem encerrados, mas cada documento novo reabre a discussão. Hoje, a gente junta as peças.\n\nSe inscreva para não perder o próximo dossiê.",
    "Pouca gente conhece o lado real de {tema}. Neste vídeo, a investigação vai do primeiro registro ao detalhe que mudou tudo — sem enrolação, direto aos fatos.\n\nDeixa o like se o caso te pegou de surpresa.",
    "A versão oficial de {tema} deixa perguntas sem resposta. Aqui, a gente abre os arquivos e mostra o que ficou de fora — com fontes, datas e contexto.\n\nComenta aqui embaixo: qual detalhe mais te surpreendeu?",
]

# Tags extras por nicho (somadas às fixas; no máximo 12 no total).
TAGS_POR_NICHO: dict[str, list[str]] = {
    "misterio": ["mistérios reais", "arquivos secretos", "fatos ocultos", "casos sem resposta"],
    "drama": ["mininovela", "drama", "reviravolta", "novela curta"],
    "terapia": ["constelação familiar", "terapia", "cura emocional", "psicologia"],
    "diaadia": ["vlog", "dia a dia", "rotina", "bastidores"],
    "games": ["glitch", "matrix", "mistérios", "ilusão de ótica"],
    "geral": ["curiosidades", "você sabia", "fatos chocantes"],
}

_STOPWORDS_TITULO = {
    "o", "a", "os", "as", "um", "uma", "de", "do", "da", "dos", "das",
    "em", "no", "na", "nos", "nas", "para", "por", "com", "sem", "que",
    "se", "e", "ou", "como", "sobre", "entre", "ao", "aos",
    # Verbos auxiliares: "a carta que nunca foi enviada" vira
    # "carta nunca enviada", e não "carta nunca foi".
    "foi", "são", "sao", "é", "era", "eram", "ser", "está", "esta",
    "estava", "tem", "tinha", "vai", "será", "sera", "foram",
}


def _indice_estavel(texto: str, modulo: int) -> int:
    """Índice determinístico (hash MD5 estável entre execuções)."""
    if modulo <= 1:
        return 0
    return int(hashlib.md5(str(texto or "").encode("utf-8")).hexdigest(), 16) % modulo


def _cortar_no_limite(texto: str, limite: int) -> str:
    """Corta no limite sem quebrar palavra no meio (sem reticências)."""
    texto = re.sub(r"\s+", " ", str(texto or "")).strip()
    if len(texto) <= limite:
        return texto
    cortado = texto[:limite].rsplit(" ", 1)[0].strip()
    return cortado or texto[:limite].strip()


def _tema_curto(tema: str, max_palavras: int = 3) -> str:
    """Tema curto (até N palavras de conteúdo) para headline/título."""
    palavras = [
        p for p in re.findall(r"[\wÀ-ÿ-]+", str(tema or ""))
        if p.lower() not in _STOPWORDS_TITULO
    ]
    return " ".join(palavras[:max_palavras]).upper() or "MISTÉRIO"


def _recentes(canal: str | None, tipo: str, n: int = 5) -> list[str]:
    """Títulos/headlines usados recentemente no canal (memória; vazio se falhar)."""
    if not canal:
        return []
    try:
        from .anti_repeticao import usados_recentes

        return usados_recentes(canal, tipo, n=n)
    except Exception:
        return []


_ARTIGOS_INICIAIS = {"o", "a", "os", "as", "um", "uma"}


def _preencher_slots(modelo: str, tema: str, fatos: dict | None) -> str | None:
    """Preenche {tema}/{fato}/{ano}; None se o modelo não serve para o tema.

    Não serve quando pede um slot ausente ({fato} sem nome próprio,
    {ano} sem ano) ou quando o modelo tem preposição contraível
    ("de/em/a/por {tema}") e o tema começa com artigo — "O Segredo
    de a carta..." soaria errado; esses modelos são pulados e outro
    modelo é escolhido.
    """
    fatos = fatos if isinstance(fatos, dict) else {}
    if "{ano}" in modelo and not str(fatos.get("ano") or "").strip():
        return None
    if "{fato}" in modelo and not str(fatos.get("nome") or "").strip():
        return None
    tema_limpo = str(tema or "Mistério").strip()
    primeira = tema_limpo.split()[0].lower().strip(".,;:!?") if tema_limpo.split() else ""
    if primeira in _ARTIGOS_INICIAIS and re.search(r"\b(de|em|a|por|do|no|na|ao)\s+\{tema\}", modelo):
        return None
    texto = modelo.replace("{tema}", tema_limpo)
    texto = texto.replace("{fato}", str(fatos.get("nome") or tema).strip())
    texto = texto.replace("{ano}", str(fatos.get("ano") or "").strip())
    return texto


def _capitalizar_inicio(texto: str) -> str:
    """Primeira letra em maiúscula (temas costumam vir em minúsculas)."""
    texto = str(texto or "")
    return texto[:1].upper() + texto[1:] if texto else texto


def _sem_acento(texto: str) -> str:
    """Texto sem acentos, para comparar tags sem duplicar quase-iguais."""
    import unicodedata

    return "".join(
        c for c in unicodedata.normalize("NFKD", str(texto or "").lower())
        if not unicodedata.combining(c)
    )


def montar_titulo(tema: str, prefixo: str = "") -> str:
    """Título clicável com no máximo 50 caracteres."""
    tema = re.sub(r"\s+", " ", str(tema or "Mistério").strip())
    base = f"{prefixo.strip()} {tema}".strip() if prefixo else tema
    base = _capitalizar_inicio(base)
    if len(base) <= TITULO_MAX_CARACTERES:
        return base
    return _cortar_no_limite(base, TITULO_MAX_CARACTERES)


def _modelo_titulo_redundante(modelo: str, tema: str) -> bool:
    """True quando o início fixo do modelo repete o começo do tema.

    Ex.: modelo "O Arquivo Secreto de {tema}" com tema
    "o arquivo secreto de 1969" geraria "O Arquivo Secreto de o
    arquivo secreto..." — esse modelo é pulado para esse tema.
    """
    prefixo = modelo.split("{tema}")[0]
    fixas = [p.lower() for p in re.findall(r"[\wÀ-ÿ-]+", prefixo)
             if p.lower() not in _STOPWORDS_TITULO]
    if not fixas:
        return False
    tema_conteudo = [p.lower() for p in re.findall(r"[\wÀ-ÿ-]+", str(tema or ""))
                     if p.lower() not in _STOPWORDS_TITULO][:3]
    return bool(fixas) and all(f in tema_conteudo for f in fixas)


def _tema_curto_titulo(tema: str, n_palavras: int) -> str:
    """Tema encurtado para o título: até N palavras de conteúdo.

    "a carta que nunca foi enviada" vira "carta nunca enviada" —
    permite que um modelo caiba inteiro quando o tema completo é
    longo demais, sem cortar a frase no meio. "para trás" é mantido
    junto como uma unidade (nunca vira "andava trás").
    """
    palavras = re.findall(r"[\wÀ-ÿ-]+", str(tema or ""))
    unidades: list[str] = []
    i = 0
    while i < len(palavras):
        p = palavras[i]
        baixo = p.lower()
        if (
            baixo == "para"
            and i + 1 < len(palavras)
            and palavras[i + 1].lower() in {"trás", "tras", "frente", "dentro", "fora", "cima", "baixo"}
        ):
            unidades.append(f"{p} {palavras[i + 1]}")
            i += 2
            continue
        if baixo not in _STOPWORDS_TITULO:
            unidades.append(p)
        i += 1
    return " ".join(unidades[:max(1, n_palavras)])


def montar_titulo_variado(
    tema: str,
    semente: int = 0,
    nicho: str | None = None,
    fatos: dict | None = None,
    canal: str | None = None,
    preferencias: dict | None = None,
) -> str:
    """Título por modelo variado (15 modelos, hash estável, com memória).

    Escolhe o modelo por hash de (tema + semente) e pula modelos
    usados recentemente no canal (cooldown 5), modelos cujos slots
    (``{fato}``/``{ano}``) não podem ser preenchidos e modelos cujo
    início fixo repete o começo do tema. Prefere modelos que cabem
    inteiros (≤50 caracteres); só corta quando nenhum modelo cabe
    inteiro. ``preferencias`` é o hook do ciclo de aprendizado: ex.
    ``{"modelos_preferidos": [0, 3]}`` prioriza esses modelos.
    Sempre devolve um título válido (≤50 caracteres).
    """
    tema = re.sub(r"\s+", " ", str(tema or "Mistério").strip())
    recentes = _recentes(canal, "titulo")
    ordem = list(range(len(MODELOS_TITULO)))
    if preferencias:
        preferidos = [i for i in (preferencias.get("modelos_preferidos") or []) if 0 <= int(i) < len(ordem)]
        if preferidos:
            ordem = preferidos + [i for i in ordem if i not in preferidos]
    base = _indice_estavel(f"{tema}|{canal}|{semente}", len(ordem))
    rotacionada = [ordem[(base + tentativa) % len(ordem)] for tentativa in range(len(ordem))]
    # 1ª passada: modelos que cabem inteiros, sem corte.
    for idx in rotacionada:
        modelo = MODELOS_TITULO[idx]
        if _modelo_titulo_redundante(modelo, tema):
            continue
        preenchido = _preencher_slots(modelo, tema, fatos)
        if preenchido is None or len(preenchido) > TITULO_MAX_CARACTERES:
            continue
        preenchido = _capitalizar_inicio(preenchido)
        if preenchido and preenchido not in recentes:
            return preenchido
    # 2ª passada: tema encurtado (palavras de conteúdo), cabendo inteiro.
    # Evita cortar o título no meio da frase quando o tema é longo.
    for n_palavras in (3, 2):
        tema_curto = _tema_curto_titulo(tema, n_palavras)
        if not tema_curto or tema_curto.lower() == tema.lower():
            continue
        for idx in rotacionada:
            modelo = MODELOS_TITULO[idx]
            if _modelo_titulo_redundante(modelo, tema_curto):
                continue
            preenchido = _preencher_slots(modelo, tema_curto, fatos)
            if preenchido is None or len(preenchido) > TITULO_MAX_CARACTERES:
                continue
            preenchido = _capitalizar_inicio(preenchido)
            if preenchido and preenchido not in recentes:
                return preenchido
    # 3ª passada: aceita cortar (mesmo que repita um título recente).
    for idx in rotacionada:
        modelo = MODELOS_TITULO[idx]
        if _modelo_titulo_redundante(modelo, tema):
            continue
        preenchido = _preencher_slots(modelo, tema, fatos)
        if preenchido:
            return _capitalizar_inicio(_cortar_no_limite(preenchido, TITULO_MAX_CARACTERES))
    # Fallback: primeiro modelo válido, mesmo que repetido.
    for modelo in MODELOS_TITULO:
        preenchido = _preencher_slots(modelo, tema, fatos)
        if preenchido:
            return _capitalizar_inicio(_cortar_no_limite(preenchido, TITULO_MAX_CARACTERES))
    return montar_titulo(tema)


def montar_headline_thumb(tema: str) -> str:
    """Headline da thumbnail: tema em caixa alta, até 18 caracteres."""
    tema = re.sub(r"\s+", " ", str(tema or "").strip()).upper()
    if len(tema) <= HEADLINE_THUMB_MAX_CARACTERES:
        return f"{tema} OCULTO"[:HEADLINE_THUMB_MAX_CARACTERES].strip()
    return _cortar_no_limite(tema, HEADLINE_THUMB_MAX_CARACTERES)


def montar_headline_thumb_variada(
    tema: str,
    semente: int = 0,
    nicho: str | None = None,
    canal: str | None = None,
) -> str:
    """Headline por modelo variado (15 modelos, hash estável, com memória).

    Tenta o tema curto com 3, 2 e 1 palavras de conteúdo, nesta ordem,
    e prefere modelos que cabem inteiros (≤18 caracteres) — uma
    headline cortada no meio perderia o tema. Pula modelos usados
    recentemente no canal e modelos cujo texto fixo repete a primeira
    palavra do curto (ex.: "O ARQUIVO ARQUIVO").
    """
    recentes = _recentes(canal, "headline")
    base = _indice_estavel(f"{tema}|{canal}|{semente}", len(HEADLINES_THUMB))
    rotacionados = [HEADLINES_THUMB[(base + t) % len(HEADLINES_THUMB)] for t in range(len(HEADLINES_THUMB))]
    for n_palavras in (3, 2, 1):
        curto = _tema_curto(tema, n_palavras)
        primeira = curto.split()[0].lower() if curto.split() else ""
        for modelo in rotacionados:
            fixo = modelo.replace("{curto}", "").lower()
            if primeira and primeira in re.findall(r"[\wÀ-ÿ-]+", fixo):
                continue
            headline = modelo.format(curto=curto)
            if len(headline) <= HEADLINE_THUMB_MAX_CARACTERES and headline not in recentes:
                return headline
    for modelo in rotacionados:
        curto = _tema_curto(tema, 2)
        headline = _cortar_no_limite(modelo.format(curto=curto), HEADLINE_THUMB_MAX_CARACTERES)
        if headline:
            return headline
    return montar_headline_thumb(tema)


def montar_descricao(tema: str, titulo: str = "") -> str:
    """Descrição padrão com o tema e hashtags fixas."""
    tema = str(tema or "este assunto").strip()
    titulo = titulo or montar_titulo(tema)
    return (
        f"{titulo}\n\n"
        f"Análise completa e investigativa sobre {tema}. Descubra os bastidores, "
        f"provas e detalhes ocultos revelados na história.\n\n"
        f"#Misterios #Investigacao #FatosReais"
    )


def montar_descricao_variada(
    tema: str,
    titulo: str = "",
    semente: int = 0,
    nicho: str | None = None,
    canal: str | None = None,
) -> str:
    """Descrição por modelo variado (5 aberturas, hash estável de tema+canal)."""
    tema = str(tema or "este assunto").strip()
    titulo = (titulo or "").strip() or montar_titulo(tema)
    idx = _indice_estavel(f"{tema}|{canal}|{semente}", len(MODELOS_DESCRICAO))
    corpo = MODELOS_DESCRICAO[idx].format(tema=tema)
    return f"{titulo}\n\n{corpo}"


def montar_tags(tema: str, nicho: str | None = None) -> list[str]:
    """Tags: tema + variações + tags do nicho (máx. 12, sem duplicar).

    A comparação ignora acentos ("mistérios reais" e "misterios reais"
    contam como a mesma tag).
    """
    tema_limpo = re.sub(r"\s+", " ", str(tema or "").strip().lower())
    candidatas = [tema_limpo, f"{tema_limpo} historia"] if tema_limpo else []
    extras = TAGS_POR_NICHO.get(str(nicho or "geral").strip().lower(), _TAGS_FIXAS)
    candidatas += list(extras) + list(_TAGS_FIXAS)
    tags: list[str] = []
    vistas: set[str] = set()
    for tag in candidatas:
        chave = _sem_acento(tag)
        if tag and chave not in vistas:
            vistas.add(chave)
            tags.append(tag)
    return tags[:TAGS_MAX]


def validar_titulo(titulo: str) -> list[str]:
    """Problemas de SEO do título (vazio se estiver dentro das regras)."""
    problemas: list[str] = []
    titulo = str(titulo or "")
    if not titulo.strip():
        problemas.append("título vazio")
    if len(titulo) > TITULO_MAX_CARACTERES:
        problemas.append(
            f"título com {len(titulo)} caracteres (máximo {TITULO_MAX_CARACTERES})"
        )
    if titulo.strip().endswith((".", ",", ";", ":")):
        problemas.append("título termina com pontuação")
    return problemas


def validar_metadados(titulo: str, descricao: str, tags: list) -> list[str]:
    """Problemas de SEO do pacote título/descrição/tags."""
    problemas = validar_titulo(titulo)
    if not str(descricao or "").strip():
        problemas.append("descrição vazia")
    if len(str(descricao or "")) > DESCRICAO_MAX_CARACTERES:
        problemas.append("descrição acima do limite do YouTube")
    if not tags:
        problemas.append("sem tags")
    if len(tags or []) > TAGS_MAX:
        problemas.append(f"tags demais: {len(tags)} (máximo {TAGS_MAX})")
    return problemas
