"""Regras do playbook viral — 100% determinístico, sem API e sem IA.

Regras de retenção, gancho, loops e CTA usadas para validar (nunca
para inventar) roteiros gerados localmente. Nada aqui faz rede.
"""
from __future__ import annotations

import re

# Gancho de abertura: no máximo 2,6 s de fala (~6 palavras a 2,5 pal/s).
GANCHO_MAX_SEGUNDOS = 2.6
PALAVRAS_POR_SEGUNDO = 2.5
GANCHO_MAX_PALAVRAS = int(GANCHO_MAX_SEGUNDOS * PALAVRAS_POR_SEGUNDO)  # 6

# Retenção: uma virada/revelação a cada ~30 s de vídeo longo.
VIRADA_INTERVALO_SEGUNDOS = 30

# Short: duração alvo 85–120 s; longo: alvo mínimo de palavras por cena.
SHORT_DURACAO_MIN_SEGUNDOS = 85
SHORT_DURACAO_MAX_SEGUNDOS = 120
LONGO_PALAVRAS_MIN_POR_CENA = 40
LONGO_PALAVRAS_MAX_POR_CENA = 90

REGRAS_RETENCAO = [
    "Abrir com o gancho em até 2,6 s, sem introdução nem saudação.",
    "Reabrir um loop de curiosidade antes de fechar o anterior (loop aberto).",
    "Uma virada ou revelação a cada ~30 s no vídeo longo.",
    "Nunca repetir a mesma informação em dois blocos seguidos.",
    "Fechar cada bloco com uma frase que empurra para o próximo.",
]

REGRAS_LOOP = [
    "Apresentar a pergunta central no gancho e só respondê-la na virada.",
    "Deixar um detalhe sem explicar até o bloco seguinte.",
    "Usar 'mas', 'só que' e 'e então' para reabrir a curiosidade.",
]

REGRAS_CTA = [
    "CTA só no bloco final, nunca no meio do roteiro.",
    "CTA com pergunta concreta sobre o tema (não 'se inscreva' seco).",
    "CTA em uma frase, sem repetir o gancho.",
]


def estimar_duracao_segundos(texto: str) -> float:
    """Duração estimada de fala (palavras / 2,5 pal/s)."""
    palavras = len(str(texto or "").split())
    return round(palavras / PALAVRAS_POR_SEGUNDO, 1)


def gancho_dentro_do_limite(texto: str) -> bool:
    """True se o gancho cabe em 2,6 s de fala."""
    return estimar_duracao_segundos(texto) <= GANCHO_MAX_SEGUNDOS


def encurtar_gancho(texto: str) -> str:
    """Corta o gancho para caber em 2,6 s (primeira frase, até 6 palavras)."""
    texto = str(texto or "").strip()
    primeira = re.split(r"[.!?]", texto, maxsplit=1)[0].strip()
    palavras = primeira.split()
    if len(palavras) <= GANCHO_MAX_PALAVRAS:
        return primeira
    return " ".join(palavras[:GANCHO_MAX_PALAVRAS]) + "?"


def validar_roteiro_short(blocos: list) -> list[str]:
    """Valida blocos de Short contra o playbook; devolve lista de avisos."""
    avisos: list[str] = []
    if not blocos:
        return ["roteiro short sem blocos"]
    fases = [str(b.get("fase") or "").lower() for b in blocos if isinstance(b, dict)]
    if "gancho" not in fases:
        avisos.append("falta a fase 'gancho'")
    if "cta" not in fases:
        avisos.append("falta a fase 'cta'")
    if fases and fases[0] != "gancho":
        avisos.append("primeiro bloco não é o gancho")
    if fases and fases[-1] != "cta":
        avisos.append("último bloco não é o CTA")
    for b in blocos:
        if not isinstance(b, dict):
            continue
        texto = str(b.get("texto") or b.get("text") or "")
        if str(b.get("fase") or "").lower() == "gancho" and not gancho_dentro_do_limite(texto):
            avisos.append(
                f"gancho com {estimar_duracao_segundos(texto)}s "
                f"(limite {GANCHO_MAX_SEGUNDOS}s)"
            )
        if not texto.strip():
            avisos.append(f"bloco '{b.get('fase')}' com texto vazio")
    duracao = sum(estimar_duracao_segundos(b.get("texto") or b.get("text") or "") for b in blocos if isinstance(b, dict))
    if duracao < SHORT_DURACAO_MIN_SEGUNDOS:
        avisos.append(f"short curto demais: ~{duracao:.0f}s (mínimo {SHORT_DURACAO_MIN_SEGUNDOS}s)")
    if duracao > SHORT_DURACAO_MAX_SEGUNDOS:
        avisos.append(f"short longo demais: ~{duracao:.0f}s (máximo {SHORT_DURACAO_MAX_SEGUNDOS}s)")
    return avisos


def validar_roteiro_longo(sentences: list) -> list[str]:
    """Valida cenas do vídeo longo contra o playbook; devolve avisos."""
    avisos: list[str] = []
    if not sentences:
        return ["roteiro longo sem cenas"]
    for i, s in enumerate(sentences):
        if not isinstance(s, dict):
            continue
        texto = str(s.get("text") or s.get("texto") or "")
        n = len(texto.split())
        if n < LONGO_PALAVRAS_MIN_POR_CENA:
            avisos.append(f"cena {i} curta demais: {n} palavras (mínimo {LONGO_PALAVRAS_MIN_POR_CENA})")
        if n > LONGO_PALAVRAS_MAX_POR_CENA:
            avisos.append(f"cena {i} longa demais: {n} palavras (máximo {LONGO_PALAVRAS_MAX_POR_CENA})")
        if not str(s.get("visual_query") or s.get("busca_visual") or "").strip():
            avisos.append(f"cena {i} sem busca visual")
    return avisos
