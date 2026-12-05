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
- ``roteiro_short`` -> ``{"blocos": [{fase, texto}]}`` (gancho/desenvolvimento/virada/cta)
- ``roteiro_longo`` -> ``{"title", "description", "tags", "headlineThumb", "sentences": [...]}``
- ``visual``        -> ``{"cenas": [{indice, busca_visual, tipo_preferido, ...}]}``
- ``padrao``        -> ``{"temas": [...], "cenas": [...], "queries": [...], "palavras_proibidas": [...]}``
"""
from __future__ import annotations

import json
import re

from .bancos import (
    ATOS_LONGO,
    FASES_LONGO,
    FASES_SHORT,
    PALAVRAS_PROIBIDAS_GLOBAIS,
    bloco_short,
    cena_longa,
    gancho_para,
    listar_angulos,
    palavras_chave_en,
    traduzir_busca_visual,
)
from .texto import normalizar_texto_fala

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


def _extrair_tendencias(prompt: str) -> list[dict[str, str]]:
    """Extrai tendências citadas no prompt: [{tema, fonte}]."""
    texto = str(prompt or "")
    tendencias: list[dict[str, str]] = []

    def _adicionar(tema: str, fonte: str = "Tendências") -> None:
        tema = _limpar_texto_basico(tema)
        tema = re.sub(r"^\[[A-Z ]+\]\s*", "", tema).strip()
        if len(tema) >= 3 and all(t["tema"].lower() != tema.lower() for t in tendencias):
            tendencias.append({"tema": tema, "fonte": fonte})

    # 1) Linha "Tendências atuais: a, b, c" / "Tendências gerais atuais ...: a, b, c".
    m = re.search(r"Tendências[^:\n]*:\s*([^\n]+)", texto, flags=re.I)
    if m:
        lista = m.group(1)
        lista = re.sub(r"\s*(e retorne|selecione|transforme|gere)\b.*$", "", lista, flags=re.I)
        for parte in re.split(r"\s*[,;]\s*", lista):
            _adicionar(parte)

    # 2) Linhas de lista ("- [FONTE] tema" / "- tema" / "• tema").
    for linha in texto.splitlines():
        m = re.match(r"\s*[-•*]\s*(?:\[([A-Z][A-Z ]+)\]\s*)?(.+)$", linha)
        if not m:
            continue
        fonte_raw = (m.group(1) or "").strip().upper()
        fonte = _FONTES_NOMES.get(fonte_raw, "Tendências")
        _adicionar(m.group(2), fonte)

    return tendencias[:12]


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
    ]


def _gerar_radar(prompt: str, tema: str) -> dict:
    quantidade = _extrair_quantidade(prompt, 10)
    tendencias = _extrair_tendencias(prompt)
    angulos = listar_angulos()
    itens: list[dict] = []

    for i, tend in enumerate(tendencias):
        if len(itens) >= quantidade:
            break
        angulo = angulos[i % len(angulos)]
        t = tend["tema"]
        itens.append(
            {
                "tema": t,
                "prefixo": _PREFIXOS_ANGULO[angulo].format(tema=t),
                "gancho": gancho_para(t, angulo, i),
                "angulo": angulo,
                "fonte": tend["fonte"],
            }
        )

    for j, variacao in enumerate(_variacoes_tema(tema)):
        if len(itens) >= quantidade:
            break
        i = len(itens)
        angulo = angulos[i % len(angulos)]
        itens.append(
            {
                "tema": variacao,
                "prefixo": _PREFIXOS_ANGULO[angulo].format(tema=variacao),
                "gancho": gancho_para(variacao, angulo, i),
                "angulo": angulo,
                "fonte": "Tendências",
            }
        )

    return {"temas": itens[:quantidade]}


def _gerar_roteiro_short(prompt: str, tema: str) -> dict:
    blocos = [
        {"fase": fase, "texto": bloco_short(fase, tema, i)}
        for i, fase in enumerate(FASES_SHORT)
    ]
    return {"blocos": blocos}


def _gerar_roteiro_longo(prompt: str, tema: str) -> dict:
    # Extensão de roteiro existente: só as cenas novas pedidas.
    if re.search(r"Acrescente exatamente \d+ cenas|Continue aprofundando", prompt, flags=re.I):
        quantidade = _extrair_quantidade(prompt, 4)
        sentences = []
        for i in range(quantidade):
            fase = FASES_LONGO[i % len(FASES_LONGO)]
            sentences.append(
                {
                    "text": cena_longa(fase, tema, i),
                    "visual_query": traduzir_busca_visual(f"{tema} {fase}", 6),
                    "chapter": ATOS_LONGO[i % len(ATOS_LONGO)],
                }
            )
        return {"sentences": sentences}

    sentences = []
    for i, fase in enumerate(FASES_LONGO):
        sentences.append(
            {
                "text": cena_longa(fase, tema, i),
                "visual_query": traduzir_busca_visual(f"{tema} {fase}", 6),
                "chapter": ATOS_LONGO[i % len(ATOS_LONGO)],
            }
        )
    return {
        "title": f"{tema}: Os Documentos e Detalhes Que Quase Ninguém Viu",
        "description": (
            f"Análise completa e investigativa sobre {tema}. Descubra os bastidores, "
            f"provas e detalhes ocultos revelados na história.\n\n"
            f"#Misterios #Investigacao #FatosReais"
        ),
        "tags": [
            tema.lower(),
            f"{tema.lower()} historia",
            "misterios reais",
            "arquivos secretos",
            "fatos ocultos",
            "curiosidades",
        ],
        "headlineThumb": f"{tema.upper()[:18]} OCULTO",
        "sentences": sentences,
    }


def _gerar_visual(prompt: str, tema: str) -> dict:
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


def _gerar_padrao(prompt: str, tema: str) -> dict:
    """Perfil genérico: superconjunto usado pelos chamadores antigos.

    Contém ``temas`` (app_gui/radar), ``cenas`` + ``palavras_proibidas``
    (diretor_visual) e ``queries`` (materiais) — cada chamador lê a
    chave que precisa.
    """
    radar = _gerar_radar(prompt, tema)
    visual = _gerar_visual(prompt, tema)
    queries = [c["busca_visual"] for c in visual["cenas"]]
    return {
        "temas": radar["temas"][:5],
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
    **kwargs,
) -> dict | list:
    """Gera a estrutura do perfil pedido, 100% local e determinística.

    ``max_tokens``/``temperature``/``top_p``/``timeout``/
    ``max_tentativas_json``/``forcar_fallback`` (e quaisquer kwargs
    extras) são aceitos e ignorados — existem só para compatibilidade
    com chamadores antigos. Nunca há chamada de rede nem exceção por
    falta de serviço externo.
    """
    tema = _extrair_tema(prompt)
    gerador = _GERADORES.get((perfil or "padrao").strip().lower(), _gerar_padrao)
    return gerador(str(prompt or ""), tema)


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
