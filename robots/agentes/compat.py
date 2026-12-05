"""Gerador determinístico local — MESMAS assinaturas de ``robots/agentes/``.

100% SEM API e SEM IA: nenhuma chamada HTTP, nenhuma chave, nenhum
``.env``. Tudo é gerado em Python puro a partir de regras, templates e
bancos locais (``robots/agentes/bancos/``).

Os chamadores mudam só o import; as assinaturas ``chamar_agente()`` /
``chamar_agente_json()`` / ``normalizar_texto_fala()`` são preservadas.
``chamar_agente_json()`` sempre retorna uma estrutura válida para o
perfil pedido — nunca levanta exceção por falta de serviço externo.

Perfis:
- ``radar``         -> ``{"temas": [{tema, prefixo, gancho, angulo, fonte}]}``
- ``roteiro_short`` -> ``{"blocos": [{fase, texto}]}`` (8 fases: gancho/contexto/evidencia_1/evidencia_2/contraponto/virada/consequencia/cta)
- ``roteiro_longo`` -> ``{"title", "description", "tags", "headlineThumb", "sentences": [...]}``
- ``visual``        -> ``{"cenas": [{indice, busca_visual, tipo_preferido, ...}]}``
- ``padrao``        -> ``{"temas": [...], "cenas": [...], "queries": [...], "palavras_proibidas": [...]}``
"""
from __future__ import annotations

import hashlib
import json
import re

from .bancos import (
    ANGULOS,
    ATOS_LONGO,
    FASES_LONGO,
    FASES_SHORT,
    PALAVRAS_PROIBIDAS_GLOBAIS,
    bloco_short,
    cena_longa,
    compor_gancho,
    listar_angulos,
    montar_descricao_variada,
    montar_headline_thumb_variada,
    montar_tags,
    montar_titulo_variado,
    nicho_do_canal,
    palavras_chave_en,
    registrar_uso,
    traduzir_busca_visual,
)
from .texto import extrair_fatos, normalizar_texto_fala

# Aprendizado (banco robots/agentes/bancos/aprendizado.py, de outro
# worker): ângulos vencedores do canal viram preferência na composição
# do gancho. Ausência do banco não quebra nada.
try:
    from .bancos import angulos_preferidos as _angulos_preferidos_apr  # type: ignore
    from .bancos import carregar_aprendizado as _carregar_aprendizado  # type: ignore
except Exception:
    _angulos_preferidos_apr = None  # type: ignore
    _carregar_aprendizado = None  # type: ignore

__all__ = [
    "chamar_agente",
    "chamar_agente_json",
    "normalizar_texto_fala",
    "saude",
]

# ---------------------------------------------------------------------------
# Extração determinística de tema / tendências / cenas a partir do prompt
# ---------------------------------------------------------------------------

_STOPWORDS_TEMA = {
    "escreva", "gere", "crie", "analise", "selecione", "transforme",
    "retorne", "apenas", "json", "valido", "vídeo", "video", "short",
    "longo", "sobre", "para", "com", "uma", "você", "voce", "são",
    "tema", "temas", "roteiro", "cenas", "cena", "frase", "frases",
}

_FONTES_NOMES = {
    "YOUTUBE": "YouTube",
    "GOOGLE TRENDS": "Google Trends",
    "GOOGLE NEWS": "Google News",
    "REDDIT": "Reddit",
    "X": "X",
}


def _limpar_texto_basico(texto: str) -> str:
    texto = re.sub(r"\s+", " ", str(texto or "")).strip()
    return texto.strip("\"'“”‘’ ")


def _extrair_tema(prompt: str) -> str:
    """Extrai o tema do prompt: aspas, "sobre"/"Tema:", ou 1º termo relevante."""
    texto = str(prompt or "")

    # 1) Marcadores explícitos: Tema central/principal/de interesse / "Tema: X".
    for padrao in (
        r"Tema central:\s*\"([^\"]+)\"",
        r"Tema principal:\s*\"([^\"]+)\"",
        r"Tema de interesse:\s*([^\n,]+)",
        r"Assunto / palavra-chave livre:\s*\"([^\"]+)\"",
        r"\bTema:\s*\"([^\"]+)\"",
        r"\bTema:\s*([^\n,]{3,80})",
        r"\bsobre\s+\"([^\"]+)\"",
    ):
        m = re.search(padrao, texto, flags=re.I)
        if m:
            tema = _limpar_texto_basico(m.group(1))
            if len(tema) >= 2:
                return tema

    # 2) Primeiro trecho entre aspas que pareça um tema (não JSON/instrução).
    for m in re.finditer(r'"([^"\n]{3,80})"', texto):
        cand = _limpar_texto_basico(m.group(1))
        baixo = cand.lower()
        if any(p in baixo for p in ("json", "apenas", "retorne", "http", "{", "}")):
            continue
        if len(cand.split()) <= 8:
            return cand

    # 3) "sobre X" sem aspas (até vírgula / fim de linha).
    m = re.search(r"\bsobre\s+([^\n,;]{3,80})", texto, flags=re.I)
    if m:
        tema = _limpar_texto_basico(m.group(1))
        if tema and tema.lower() not in _STOPWORDS_TEMA:
            return tema

    # 4) Primeiro termo relevante: 2-4 palavras de conteúdo da 1ª linha útil.
    primeira_linha = next((ln for ln in texto.splitlines() if ln.strip()), "")
    palavras = [
        p.strip(".,;:!?()[]{}\"'")
        for p in re.findall(r"[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ\-']+", primeira_linha)
    ]
    relevantes = [p for p in palavras if p.lower() not in _STOPWORDS_TEMA and len(p) >= 3]
    if relevantes:
        return " ".join(relevantes[:4])

    return "Assunto em alta"


def _fonte_de_secao(cabecalho: str) -> str:
    """Fonte da seção ``[CABEÇALHO]`` de um prompt estilo radar_temas.py.

    Ex.: "[YOUTUBE EM ALTA]" -> "YouTube"; "[GOOGLE TRENDS (BR)]" ->
    "Google Trends"; "[X / TWITTER TRENDS (BR)]" -> "X".
    """
    h = (cabecalho or "").upper()
    if "YOUTUBE" in h:
        return "YouTube"
    if "GOOGLE TRENDS" in h:
        return "Google Trends"
    if "REDDIT" in h:
        return "Reddit"
    if "GOOGLE NEWS" in h:
        return "Google News"
    if "TWITTER" in h or h.strip() == "X" or h.strip().startswith("X /"):
        return "X"
    return ""


def _extrair_tendencias(prompt: str) -> list[dict[str, str]]:
    """Extrai tendências citadas no prompt: [{tema, fonte}].

    Entende 3 formatos (todos usados por chamadores reais):
    1. Linha "Tendências atuais: a, b, c" (AgenteRadar, app_gui);
    2. Lista com marcadores "- [FONTE] tema" ou "- tema" (radar_temas.py);
    3. Seções "[YOUTUBE EM ALTA] / [GOOGLE TRENDS (BR)] / ..." — os
       itens da seção herdam a fonte do cabeçalho.

    A coleta PARA na linha "Regras:" (o resto do prompt são instruções,
    não tendências) e ignora placeholders "(vazio)" e linhas de esquema
    JSON ('"tema": ...'). Sem isso, as regras do prompt de
    radar_temas.py viravam "temas" e todas as fontes viravam
    "Tendências" (bugs B1/B2, frente B, 2026-12-05).
    """
    texto = str(prompt or "")
    tendencias: list[dict[str, str]] = []

    def _adicionar(tema: str, fonte: str = "Tendências") -> None:
        tema = _limpar_texto_basico(tema)
        tema = re.sub(r"^\[[A-Z ]+\]\s*", "", tema).strip()
        if len(tema) >= 3 and all(t["tema"].lower() != tema.lower() for t in tendencias):
            tendencias.append({"tema": tema, "fonte": fonte})

    def _eh_lixo(tema: str) -> bool:
        t = (tema or "").strip()
        if not t or t.lower().startswith("(vazio"):
            return True
        if "{" in t or "}" in t:
            return True
        if re.match(r'^"\w+"\s*:', t):  # linha de esquema JSON: "tema": ...
            return True
        if re.match(r"(?i)^principais assuntos em alta\b", t):
            # Placeholder de "sem tendências" (AgenteRadar/app_gui) — não é tema.
            return True
        return False

    # 1) Linha "Tendências atuais: a, b, c" / "Tendências gerais atuais ...: a, b, c".
    #    Só vale quando o conteúdo NÃO é uma lista com marcadores.
    m = re.search(r"Tendências[^:\n]*:\s*([^\n]+)", texto, flags=re.I)
    if m:
        cabeca = m.group(1).strip()
        if not cabeca.startswith(("-", "•", "*")) and not _eh_lixo(cabeca):
            lista = re.sub(r"\s*(e retorne|selecione|transforme|gere)\b.*$", "", cabeca, flags=re.I)
            for parte in re.split(r"\s*[,;]\s*", lista):
                if not _eh_lixo(parte):
                    _adicionar(parte)

    # 2) Linhas de lista ("- [FONTE] tema" / "- tema" / "• tema"),
    #    com fonte herdada do cabeçalho de seção quando houver.
    fonte_secao = ""
    for linha in texto.splitlines():
        s = linha.strip()
        if re.match(r"(?i)^regras\s*:", s):
            break
        m_sec = re.match(r"^\[([^\]]+)\]\s*$", s)
        if m_sec:
            fonte_secao = _fonte_de_secao(m_sec.group(1))
            continue
        m = re.match(r"\s*[-•*]\s*(?:\[([^\]]{1,40})\]\s*)?(.+)$", linha)
        if not m:
            continue
        conteudo = (m.group(2) or "").strip()
        if _eh_lixo(conteudo):
            continue
        fonte_raw = (m.group(1) or "").strip()
        if fonte_raw:
            fonte = _FONTES_NOMES.get(fonte_raw.upper(), fonte_raw)
        else:
            fonte = fonte_secao or "Tendências"
        _adicionar(conteudo, fonte)

    return tendencias[:60]


def _extrair_cenas_prompt(prompt: str) -> list[dict]:
    """Extrai cenas do prompt: "- Cena N: texto=\"...\" | busca_atual=\"...\"."""
    texto = str(prompt or "")
    cenas: list[dict] = []
    for m in re.finditer(
        r"Cena\s+(\d+):\s*texto=\"([^\"]*)\"(?:\s*\|\s*busca_atual=\"([^\"]*)\")?",
        texto,
    ):
        cenas.append(
            {
                "indice": int(m.group(1)),
                "texto": m.group(2).strip(),
                "busca_atual": (m.group(3) or "").strip(),
            }
        )
    if cenas:
        return sorted(cenas, key=lambda c: c["indice"])
    # Frases numeradas ("1. frase") — usadas pelos geradores de queries.
    for m in re.finditer(r"(?m)^\s*\d+[.)]\s+(.+)$", texto):
        frase = m.group(1).strip()
        if len(frase) >= 3 and "json" not in frase.lower():
            cenas.append({"indice": len(cenas), "texto": frase, "busca_atual": ""})
    return cenas[:28]


def _extrair_quantidade(prompt: str, padrao: int) -> int:
    """Quantidade pedida no prompt ("Selecione os N", "Gere N", "até N")."""
    texto = str(prompt or "")
    for padrao_re in (
        r"Selecione os (\d+)",
        r"Gere (\d+)",
        r"até (\d+) opções",
        r"Acrescente exatamente (\d+) cenas",
        r"(\d+) sugestões",
        r"(\d+) melhores temas",
    ):
        m = re.search(padrao_re, texto, flags=re.I)
        if m:
            try:
                return max(1, min(20, int(m.group(1))))
            except ValueError:
                pass
    return padrao


def _extrair_proibidos_prompt(prompt: str) -> list[str]:
    """Termos PROIBA "..." citados no prompt (regras anti-homônimo)."""
    texto = str(prompt or "")
    proibidos: list[str] = []
    for linha in texto.splitlines():
        if "PROIBA" in linha.upper():
            for termo in re.findall(r'"([^"]+)"', linha):
                termo = termo.strip().lower()
                if termo and termo not in proibidos:
                    proibidos.append(termo)
    return proibidos


# ---------------------------------------------------------------------------
# Geradores por perfil (determinísticos)
# ---------------------------------------------------------------------------

_PREFIXOS_ANGULO = {
    "pergunta": "A pergunta por trás de {tema}",
    "revelacao": "A revelação sobre {tema}",
    "contraste": "O outro lado de {tema}",
    "misterio": "O mistério de {tema}",
    "desafio": "O desafio de {tema}",
    "evidencia": "A evidência sobre {tema}",
    "alerta": "O alerta sobre {tema}",
    "arquivo": "O arquivo de {tema}",
    "curiosidade": "A curiosidade sobre {tema}",
    "emocao": "A emoção por trás de {tema}",
    "conspiracao": "O que tentaram esconder sobre {tema}",
    "teste": "O teste sobre {tema}",
}


def _variacoes_tema(tema: str) -> list[str]:
    """Variações editoriais do tema quando o prompt não traz tendências."""
    return [
        tema,
        f"{tema}: o detalhe que ninguém percebeu",
        f"{tema}: a verdade por trás da história",
        f"{tema}: o que tentaram esconder",
        f"{tema}: as evidências que mudam tudo",
        f"{tema}: o caso que continua sem resposta",
        f"{tema}: o arquivo que faltava",
        f"{tema}: o que os registros revelam",
        f"{tema}: a versão que não te contaram",
        f"{tema}: por que voltou a ser debatido",
        f"{tema}: o detalhe que reabre o caso",
        f"{tema}: a pergunta que ninguém respondeu",
    ]


def _indice_base(tema: str, modulo: int) -> int:
    """Índice base estável por tema (hash MD5), para rotacionar templates.

    Temas diferentes usam templates diferentes; o mesmo tema sempre usa
    os mesmos (determinístico, sem sorteio).
    """
    if modulo <= 1:
        return 0
    return int(hashlib.md5(str(tema or "").encode("utf-8")).hexdigest(), 16) % modulo


def _extrair_canal(prompt: str) -> str:
    """Canal a partir do prompt ("Canal: <id>"); "" quando ausente/(geral)."""
    m = re.search(r"Canal:\s*([^\n,]{1,60})", str(prompt or ""), flags=re.I)
    if not m:
        return ""
    canal = m.group(1).strip().strip("\"'")
    return "" if canal.lower() in {"(geral)", "geral", "nenhum"} else canal


def _preferencias_gancho(canal: str) -> dict:
    """Preferências de ângulo do aprendizado do canal (hook, nunca obrigatório).

    Só ângulos que existem no banco de ganchos são repassados; sem
    aprendizado (ou sem ângulos válidos), devolve {} e a composição
    usa a ordem padrão do nicho.
    """
    if not canal or _carregar_aprendizado is None or _angulos_preferidos_apr is None:
        return {}
    try:
        aprend = _carregar_aprendizado(canal)
        preferidos = [a for a in _angulos_preferidos_apr(aprend) if a in ANGULOS]
        return {"angulos_preferidos": preferidos} if preferidos else {}
    except Exception:
        return {}


def _gerar_radar(prompt: str, tema: str, canal: str = "", registrar: bool = True) -> dict:
    quantidade = _extrair_quantidade(prompt, 10)
    tendencias = _extrair_tendencias(prompt)
    angulos = listar_angulos()
    nicho = nicho_do_canal(canal) if canal else "geral"
    preferencias = _preferencias_gancho(canal)

    # Round-robin por fonte (ordem estável de 1ª aparição): todas as
    # fontes do prompt aparecem no resultado — antes, só a primeira
    # seção era vista, porque a lista era cortada nos 12 primeiros.
    por_fonte: dict[str, list[dict]] = {}
    ordem_fontes: list[str] = []
    for tend in tendencias:
        fonte = str(tend.get("fonte") or "Tendências")
        if fonte not in por_fonte:
            por_fonte[fonte] = []
            ordem_fontes.append(fonte)
        por_fonte[fonte].append(tend)
    ordenadas: list[dict] = []
    rodada = 0
    while len(ordenadas) < len(tendencias):
        progrediu = False
        for fonte in ordem_fontes:
            lista_f = por_fonte[fonte]
            if rodada < len(lista_f):
                ordenadas.append(lista_f[rodada])
                progrediu = True
        if not progrediu:
            break
        rodada += 1
    tendencias = ordenadas

    itens: list[dict] = []

    for i, tend in enumerate(tendencias):
        if len(itens) >= quantidade:
            break
        # Ângulo por hash do tema + posição: temas diferentes começam
        # em ângulos diferentes, e os itens da mesma lista se espalham.
        angulo = angulos[(_indice_base(tend["tema"], len(angulos)) + i) % len(angulos)]
        t = tend["tema"]
        gancho = compor_gancho(
            t, angulo=angulo, semente=i, nicho=nicho,
            fatos=extrair_fatos(t), canal=canal or None,
            preferencias=preferencias or None,
        )
        if canal and registrar:
            registrar_uso(canal, "gancho", gancho)
        itens.append(
            {
                "tema": t,
                "prefixo": _PREFIXOS_ANGULO.get(angulo, "A história de {tema}").format(tema=t),
                "gancho": gancho,
                "angulo": angulo,
                "fonte": tend["fonte"],
            }
        )

    # Variações só completam o que faltar — e a base é a 1ª tendência
    # REAL (nunca o tema extraído do prompt, que pode ser o nome do
    # canal e geraria variações sem sentido). Variações que repetem um
    # tema já listado são puladas (a 1ª variação é o próprio tema).
    tema_variacoes = tendencias[0]["tema"] if tendencias else tema
    vistos = {str(it.get("tema") or "").lower() for it in itens}
    for j, variacao in enumerate(_variacoes_tema(tema_variacoes)):
        if len(itens) >= quantidade:
            break
        if variacao.lower() in vistos:
            continue
        vistos.add(variacao.lower())
        i = len(itens)
        angulo = angulos[(_indice_base(variacao, len(angulos)) + i) % len(angulos)]
        gancho = compor_gancho(
            variacao, angulo=angulo, semente=i, nicho=nicho,
            fatos=extrair_fatos(variacao), canal=canal or None,
            preferencias=preferencias or None,
        )
        if canal and registrar:
            registrar_uso(canal, "gancho", gancho)
        itens.append(
            {
                "tema": variacao,
                "prefixo": _PREFIXOS_ANGULO.get(angulo, "A história de {tema}").format(tema=variacao),
                "gancho": gancho,
                "angulo": angulo,
                "fonte": "Tendências",
            }
        )

    return {"temas": itens[:quantidade]}


def _gerar_roteiro_short(prompt: str, tema: str, canal: str = "") -> dict:
    base = _indice_base(tema, 3)
    # Semente do canal: canais diferentes rotacionam os templates de
    # fase de forma diferente para o mesmo tema.
    semente_canal = _indice_base(canal, 3) if canal else 0
    fatos = extrair_fatos(tema)
    blocos = [
        {
            "fase": fase,
            "texto": bloco_short(
                fase, tema, base + i,
                semente=semente_canal, canal=canal, fatos=fatos,
            ),
        }
        for i, fase in enumerate(FASES_SHORT)
    ]
    if canal and blocos:
        registrar_uso(canal, "gancho", str(blocos[0].get("texto") or ""))
    return {"blocos": blocos}


def _gerar_roteiro_longo(prompt: str, tema: str, canal: str = "") -> dict:
    base = _indice_base(tema, 2)
    nicho = nicho_do_canal(canal) if canal else "geral"
    fatos = extrair_fatos(tema)
    # Extensão de roteiro existente: só as cenas novas pedidas.
    if re.search(r"Acrescente exatamente \d+ cenas|Continue aprofundando", prompt, flags=re.I):
        quantidade = _extrair_quantidade(prompt, 4)
        sentences = []
        for i in range(quantidade):
            fase = FASES_LONGO[i % len(FASES_LONGO)]
            sentences.append(
                {
                    "text": cena_longa(fase, tema, base + i),
                    "visual_query": traduzir_busca_visual(f"{tema} {fase}", 6),
                    "chapter": ATOS_LONGO[i % len(ATOS_LONGO)],
                }
            )
        return {"sentences": sentences}

    sentences = []
    for i, fase in enumerate(FASES_LONGO):
        sentences.append(
            {
                "text": cena_longa(fase, tema, base + i),
                "visual_query": traduzir_busca_visual(f"{tema} {fase}", 6),
                "chapter": ATOS_LONGO[i % len(ATOS_LONGO)],
            }
        )
    titulo = montar_titulo_variado(
        tema, semente=base, nicho=nicho, fatos=fatos, canal=canal or None,
    )
    descricao = montar_descricao_variada(tema, titulo, semente=base, nicho=nicho, canal=canal or None)
    tags = montar_tags(tema, nicho=nicho)
    headline = montar_headline_thumb_variada(
        tema, semente=base, nicho=nicho, canal=canal or None,
    )
    if canal:
        registrar_uso(canal, "titulo", titulo)
        registrar_uso(canal, "headline", headline)
    return {
        "title": titulo,
        "description": descricao,
        "tags": tags,
        "headlineThumb": headline,
        "sentences": sentences,
    }


def _gerar_visual(prompt: str, tema: str, canal: str = "") -> dict:
    cenas_entrada = _extrair_cenas_prompt(prompt)
    proibidos_globais = list(
        dict.fromkeys(PALAVRAS_PROIBIDAS_GLOBAIS + _extrair_proibidos_prompt(prompt))
    )
    obrigatorias = palavras_chave_en(tema)
    cenas: list[dict] = []

    if not cenas_entrada:
        cenas_entrada = [
            {"indice": 0, "texto": f"Abertura sobre {tema}", "busca_atual": tema},
            {"indice": 1, "texto": f"Detalhes e evidências de {tema}", "busca_atual": tema},
            {"indice": 2, "texto": f"Conclusão e revelação sobre {tema}", "busca_atual": tema},
        ]

    for c in cenas_entrada:
        idx = int(c["indice"])
        base = (c.get("busca_atual") or "").strip() or c.get("texto") or tema
        busca = traduzir_busca_visual(base, 6)
        cenas.append(
            {
                "indice": idx,
                "busca_visual": busca,
                "tipo_preferido": "foto" if idx % 2 == 0 else "clipe",
                "palavras_proibidas": proibidos_globais,
                "palavras_obrigatorias": obrigatorias,
                "justificativa": f"Cena {idx}: busca literal do texto da cena sobre {tema}.",
            }
        )
    return {"palavras_proibidas": proibidos_globais, "cenas": cenas}


def _gerar_padrao(prompt: str, tema: str, canal: str = "") -> dict:
    """Perfil genérico: superconjunto usado pelos chamadores antigos.

    Contém ``temas`` (app_gui/radar), ``cenas`` + ``palavras_proibidas``
    (diretor_visual) e ``queries`` (materiais) — cada chamador lê a
    chave que precisa. O radar interno roda com ``registrar=False``:
    os temas dele aqui são só um superconjunto para os chamadores, não
    vídeos produzidos — registrar os ganchos deles poluiria a memória
    de uso e empurraria os ganchos reais para fora do cooldown.
    """
    radar = _gerar_radar(prompt, tema, canal, registrar=False)
    visual = _gerar_visual(prompt, tema, canal)
    queries = [c["busca_visual"] for c in visual["cenas"]]
    return {
        "temas": radar["temas"],
        "cenas": visual["cenas"],
        "queries": queries,
        "palavras_proibidas": visual["palavras_proibidas"],
    }


_GERADORES = {
    "radar": _gerar_radar,
    "roteiro_short": _gerar_roteiro_short,
    "roteiro_longo": _gerar_roteiro_longo,
    "visual": _gerar_visual,
    "padrao": _gerar_padrao,
}


# ---------------------------------------------------------------------------
# API pública (mesmas assinaturas de antes; kwargs extras são ignorados)
# ---------------------------------------------------------------------------

def saude() -> dict[str, bool]:
    """Status da camada local: agentes e orquestrador ativos, sem API externa."""
    return {"agentes": True, "orquestrador": True, "api_externa": False}


def chamar_agente_json(
    prompt: str,
    system: str = "",
    max_tokens: int | None = None,
    temperature: float | None = None,
    top_p: float | None = None,
    timeout: int | None = None,
    perfil: str = "padrao",
    max_tentativas_json: int = 2,
    forcar_fallback: bool = False,
    canal: str | None = None,
    **kwargs,
) -> dict | list:
    """Gera a estrutura do perfil pedido, 100% local e determinística.

    ``max_tokens``/``temperature``/``top_p``/``timeout``/
    ``max_tentativas_json``/``forcar_fallback`` (e quaisquer kwargs
    extras) são aceitos e ignorados — existem só para compatibilidade
    com chamadores antigos. ``canal`` (ou a linha ``Canal: <id>`` no
    prompt) define o nicho (voz) e a memória de uso dos bancos, para
    dois vídeos seguidos do mesmo canal não repetirem gancho/título.
    Nunca há chamada de rede nem exceção por falta de serviço externo.
    """
    tema = _extrair_tema(prompt)
    canal_resolvido = str(canal or _extrair_canal(str(prompt or "")) or "").strip()
    gerador = _GERADORES.get((perfil or "padrao").strip().lower(), _gerar_padrao)
    return gerador(str(prompt or ""), tema, canal_resolvido)


def chamar_agente(
    prompt: str,
    system: str = "",
    max_tokens: int | None = None,
    temperature: float | None = None,
    top_p: float | None = None,
    timeout: int | None = None,
    perfil: str = "padrao",
    max_tentativas: int = 3,
    forcar_fallback: bool = False,
    **kwargs,
) -> str:
    """Versão em texto de :func:`chamar_agente_json` (JSON serializado)."""
    resultado = chamar_agente_json(
        prompt,
        system=system,
        perfil=perfil,
        max_tentativas_json=max_tentativas,
        forcar_fallback=forcar_fallback,
    )
    return json.dumps(resultado, ensure_ascii=False, indent=2)
