"""Anti-repetição local — 100% determinístico, sem API e sem IA.

Bloqueia a reutilização de tema/título já publicado, lendo SOMENTE
``content/historico-temas.json`` quando ele existe. Nunca escreve
nesse arquivo (a escrita continua sendo responsabilidade do robô de
publicação). Se o histórico não existir, nada é considerado repetido.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent.parent
HISTORICO_TEMAS = ROOT / "content" / "historico-temas.json"

_VARIACOES_ANTI_REPETICAO = [
    "{tema}: o detalhe que ninguém percebeu",
    "{tema}: a verdade por trás da história",
    "{tema}: as evidências que mudam tudo",
    "{tema}: o que tentaram esconder",
    "{tema}: o caso que continua sem resposta",
    "{tema}: os arquivos que vieram à tona",
]


def normalizar(texto: str) -> str:
    """Normaliza para comparação: minúsculo, sem acento, só [a-z0-9-]."""
    texto = unicodedata.normalize("NFD", str(texto or "").lower())
    texto = "".join(c for c in texto if unicodedata.category(c) != "Mn")
    texto = re.sub(r"[^a-z0-9]+", "-", texto).strip("-")
    return texto


def hash_tema(tema: str) -> str:
    """Hash estável do tema normalizado (comparação sem guardar o texto)."""
    return hashlib.sha256(normalizar(tema).encode("utf-8")).hexdigest()[:16]


def carregar_usados(caminho: Path | str | None = None) -> dict[str, set[str]]:
    """Lê o histórico (só leitura) e devolve chaves e hashes já usados.

    Retorna ``{"chaves": {...}, "hashes_tema": {...}, "hashes_titulo": {...}}``.
    Arquivo ausente ou inválido -> conjuntos vazios.
    """
    caminho = Path(caminho) if caminho else HISTORICO_TEMAS
    usados: dict[str, set[str]] = {"chaves": set(), "hashes_tema": set(), "hashes_titulo": set()}
    if not caminho.exists():
        return usados
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except Exception:
        return usados
    itens = dados if isinstance(dados, list) else (dados.get("temas") or dados.get("itens") or [])
    if not isinstance(itens, list):
        return usados
    for item in itens:
        if not isinstance(item, dict):
            continue
        chave = str(item.get("chave") or "").strip()
        if chave:
            usados["chaves"].add(chave)
        tema = str(item.get("tema") or "").strip()
        if tema:
            usados["hashes_tema"].add(hash_tema(tema))
            if not chave:
                usados["chaves"].add(normalizar(tema))
        titulo = str(item.get("titulo") or item.get("title") or "").strip()
        if titulo:
            usados["hashes_titulo"].add(hash_tema(titulo))
    return usados


def ja_usado(tema: str, titulo: str | None = None, usados: dict | None = None) -> bool:
    """True se o tema (ou o título) já aparece no histórico."""
    usados = usados if usados is not None else carregar_usados()
    if hash_tema(tema) in usados["hashes_tema"]:
        return True
    if normalizar(tema) in usados["chaves"]:
        return True
    if titulo and hash_tema(titulo) in usados["hashes_titulo"]:
        return True
    return False


def sugerir_variacao(tema: str, usados: dict | None = None) -> str | None:
    """Sugere uma variação do tema ainda não usada, ou None se esgotar."""
    usados = usados if usados is not None else carregar_usados()
    for modelo in _VARIACOES_ANTI_REPETICAO:
        variacao = modelo.format(tema=(tema or "").strip())
        if not ja_usado(variacao, usados=usados):
            return variacao
    return None
