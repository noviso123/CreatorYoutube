"""Funções puras de texto — sem nenhuma chamada de IA.

``normalizar_texto_fala`` foi copiada VERBATIM de ``robots/agentes/``
(função pura de regex, sem dependência de IA local ou remota), assim como
``_reparar_json_incompleto`` e ``_extrair_json_robusto`` (reparo/extração
de JSON retornado pelos provedores remotos).
"""
from __future__ import annotations

import json
import re


def _reparar_json_incompleto(texto: str) -> dict | list | None:
    """Tenta reparar estruturas JSON truncadas (fechando aspas, chaves e colchetes abertos)."""
    s = texto.strip()
    if not s:
        return None

    # Tenta parsing direto
    try:
        return json.loads(s)
    except Exception:
        pass

    # Se faltar fechar aspas
    if s.count('"') % 2 != 0:
        s += '"'

    # Se for lista
    if s.startswith("["):
        # Fecha chaves abertas
        abertas_chaves = s.count("{") - s.count("}")
        if abertas_chaves > 0:
            s += "}" * abertas_chaves
        if not s.endswith("]"):
            s += "]"
        try:
            return json.loads(s)
        except Exception:
            pass

    # Se for objeto
    if s.startswith("{"):
        for tentativa in range(15):
            curr = s.rstrip()
            if curr.count('"') % 2 != 0:
                curr += '"'
            abertos_colch = curr.count("[") - curr.count("]")
            abertas_chaves = curr.count("{") - curr.count("}")
            fechado = curr + ("]" * max(0, abertos_colch)) + ("}" * max(0, abertas_chaves))
            try:
                return json.loads(fechado)
            except Exception:
                last_comma = s.rfind(",")
                if last_comma > 0:
                    s = s[:last_comma].rstrip()
                else:
                    break

    return None


def _extrair_json_robusto(texto: str) -> dict | list:
    """Extrai e faz parse de JSON mesmo com markdown, texto extra ou tokens cortados."""
    limpo = re.sub(r"<think>.*?</think>", "", str(texto or ""), flags=re.S).strip()
    limpo = re.sub(r"^```(?:json)?\s*|\s*```$", "", limpo, flags=re.I | re.S).strip()

    candidatos = [limpo]
    m = re.search(r"(\{.*\}|\[.*\])", limpo, flags=re.S)
    if m and m.group(1) != limpo:
        candidatos.append(m.group(1))

    # Tenta também capturar a partir do primeiro '{' ou '[' até o final
    p_ch = limpo.find("{")
    p_co = limpo.find("[")
    p_ini = -1
    if p_ch != -1 and p_co != -1:
        p_ini = min(p_ch, p_co)
    elif p_ch != -1:
        p_ini = p_ch
    elif p_co != -1:
        p_ini = p_co

    if p_ini > 0:
        candidatos.append(limpo[p_ini:])

    for cand in candidatos:
        try:
            return json.loads(cand)
        except json.JSONDecodeError:
            corrigido = re.sub(r",\s*([\]}])", r"\1", cand)
            corrigido = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", corrigido)
            try:
                return json.loads(corrigido)
            except json.JSONDecodeError:
                rep = _reparar_json_incompleto(corrigido)
                if rep is not None:
                    return rep

    # Recupera objetos completos de array JSON truncado
    pos_arr = limpo.find("[")
    if pos_arr != -1:
        dec = json.JSONDecoder()
        objs: list[dict] = []
        idx = pos_arr + 1
        n = len(limpo)
        while idx < n:
            while idx < n and limpo[idx] in " \t\r\n,":
                idx += 1
            if idx >= n or limpo[idx] == "]":
                break
            if limpo[idx] != "{":
                idx = limpo.find("{", idx)
                if idx == -1:
                    break
            try:
                obj, end_idx = dec.raw_decode(limpo, idx)
                if isinstance(obj, dict):
                    objs.append(obj)
                idx = end_idx
            except json.JSONDecodeError:
                break
        if objs:
            return objs

    raise RuntimeError(f"IA não retornou JSON válido: {limpo[:200]}")


_ARTIGOS_POS_DOIS_PONTOS = {
    "o", "a", "os", "as", "um", "uma", "ele", "ela", "isso", "isto", "este", "esta",
    "esse", "essa", "mas", "porém", "porque", "como", "quando", "onde", "se", "que",
    "não", "sim", "the", "this", "that", "it", "they", "we", "he", "she", "but",
    "and", "or", "how", "why", "when", "where", "if", "not", "der", "die", "das",
    "ein", "eine", "man", "es", "sie", "er", "wir", "doch", "aber", "und", "oder",
    "wie", "warum", "wann", "wenn", "nicht", "el", "la", "los", "las", "pero",
    "le", "les", "mais",
}


def _colon_para_virgula_nf(m: re.Match) -> str:
    prox = m.group(1) or ""
    if not prox:
        return ", "
    if prox.lower() in _ARTIGOS_POS_DOIS_PONTOS and (len(prox) == 1 or not prox.isupper()):
        return ", " + prox[0].lower() + prox[1:]
    return ", " + prox


def normalizar_texto_fala(texto: str, lang: str = "") -> str:
    """Limpeza e fluidificação natural de texto para narração TTS humanizada."""
    import os as _os_nf
    s = str(texto or "")
    s = re.sub(r"https?://\S+|www\.\S+", "", s)
    s = re.sub(r"[*_`#~^]+", "", s)
    s = re.sub(r"\.{2,}|…", ", ", s)
    s = re.sub(r"\s*[—–]\s*", ", ", s)
    s = re.sub(r"(?<!\d)\s*[:;]\s*(?!\d)([A-ZÀ-Ý][a-zà-ÿ]+|[AO](?=\s))?", _colon_para_virgula_nf, s)
    s = re.sub(r"\s*\(([^()]{1,80})\)\s*", r", \1, ", s)
    lg = (lang or _os_nf.environ.get("VIDEO_MAKER_LANG") or "pt-BR").split("-")[0].lower()
    conj_ou = {"en": " or ", "de": " oder ", "fr": " ou ", "es": " o "}.get(lg, " ou ")
    s = re.sub(r"\b([A-Za-zÀ-ÿ]{2,})\s*/\s*([A-Za-zÀ-ÿ]{2,})\b", lambda m: f"{m.group(1)}{conj_ou}{m.group(2)}", s)
    s = re.sub(r"\bGTA\s+VI\b", "GTA 6", s, flags=re.I)
    s = re.sub(r"\b(\d+)\s*GB\b", r"\1 gigabytes", s, flags=re.I)
    s = re.sub(r"\b(\d+)\s*TB\b", r"\1 terabytes", s, flags=re.I)
    s = re.sub(r"\s+([,.;!?])", r"\1", s)
    s = re.sub(r"[,]{2,}", ",", s)
    s = re.sub(r",\s*\.", ".", s)
    s = re.sub(r"\s+", " ", s).strip(" ,;")
    return s


# ---------------------------------------------------------------------------
# Extração de fatos concretos (slot-filling dos ganchos/títulos)
# ---------------------------------------------------------------------------

_PALAVRAS_IGNORADAS_NOME = {
    "o", "a", "os", "as", "um", "uma", "em", "de", "do", "da", "dos", "das",
    "para", "por", "com", "sem", "que", "se", "e", "ou", "como", "sobre",
    "este", "esta", "esse", "essa", "isto", "isso", "não", "nao", "sim",
    "você", "voce", "nós", "nos", "ele", "ela", "eles", "elas", "quando",
    "onde", "porque", "mas", "então", "entao", "agora", "hoje", "ontem",
    "janeiro", "fevereiro", "março", "marco", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
    "segunda", "terça", "terca", "quarta", "quinta", "sexta", "sábado",
    "sabado", "domingo", "brasil", "youtube", "google", "cia", "fbi",
}


def extrair_fatos(texto: str) -> dict:
    """Extrai fatos concretos de um texto (ano, número, nome, documento).

    Puro regex, sem rede e sem IA. Devolve só as chaves encontradas:
    ``{"ano": "1969", "numero": "7", "nome": "Nikola Tesla",
    "documento": "arquivo secreto"}``. Usado para preencher os slots
    ``{fato}``/``{ano}`` dos ganchos e títulos — quando não há fato,
    o gerador usa o texto genérico com o tema.
    """
    s = str(texto or "")
    fatos: dict[str, str] = {}
    if not s.strip():
        return fatos

    # Ano: 1900-2099.
    m_ano = re.search(r"\b(19\d{2}|20\d{2})\b", s)
    if m_ano:
        fatos["ano"] = m_ano.group(1)

    # Número: inteiro de 2-4 dígitos que não seja o ano encontrado.
    for m in re.finditer(r"\b(\d{2,4})\b", s):
        if m.group(1) != fatos.get("ano"):
            fatos["numero"] = m.group(1)
            break

    # Documento: palavra-chave + qualificador opcional.
    m_doc = re.search(
        r"(?i)\b(arquivo|documento|registro|carta|foto|memo|relat[óo]rio|patente|grava[çc][ãa]o)\b"
        r"(?:\s+(secreto|secreta|oficial|esquecido|esquecida|perdido|perdida|confidencial))?",
        s,
    )
    if m_doc:
        fatos["documento"] = m_doc.group(0).strip().lower()

    # Nome próprio: sequência de 2-3 palavras capitalizadas, fora do
    # início da frase, sem palavras ignoradas.
    melhor = ""
    for frase in re.split(r"[.!?;\n]", s):
        palavras = re.findall(r"[A-Za-zÀ-ÿ][\wÀ-ÿ\-]*", frase)
        seq: list[str] = []
        for i, p in enumerate(palavras):
            if i == 0:
                continue  # primeira palavra da frase não conta
            if p[:1].isupper() and p.lower() not in _PALAVRAS_IGNORADAS_NOME:
                seq.append(p)
                if len(seq) == 3:
                    break
            else:
                if len(seq) >= 2:
                    break
                seq = []
        if len(seq) >= 2:
            candidato = " ".join(seq)
            if len(candidato) > len(melhor):
                melhor = candidato
        if melhor and len(melhor.split()) >= 3:
            break
    if melhor:
        fatos["nome"] = melhor
    return fatos
