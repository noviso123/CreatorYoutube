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


# ---------------------------------------------------------------------------
# Memória de uso dos bancos (rotação sem repetição)
# ---------------------------------------------------------------------------
# Registro local de qual molde foi usado por canal (gancho, título,
# headline, ...), para os geradores pularem os moldes recentes e dois
# vídeos seguidos do mesmo canal não repetirem o mesmo gancho/modelo.
# Arquivo em content/ (gitignorado por content/*.json — é estado de
# execução, não configuração). Leitura tolerante, escrita defensiva:
# nada aqui levanta exceção; sem o arquivo, a rotação cai para o
# hash estável (determinístico, sem memória).
USO_BANCOS = ROOT / "content" / "uso-bancos.json"

# Quantos usos recentes por (canal, tipo) bloqueiam a repetição.
COOLDOWN_PADRAO = 5
# Teto de registros guardados por (canal, tipo) — o arquivo não cresce sem fim.
_MAX_REGISTROS_POR_CHAVE = 200


def carregar_uso_bancos(caminho: Path | str | None = None) -> dict[str, list[dict]]:
    """Lê o registro de uso dos bancos (só leitura; vazio se ausente/inválido)."""
    caminho = Path(caminho) if caminho else USO_BANCOS
    if not caminho.exists():
        return {}
    try:
        dados = json.loads(caminho.read_text(encoding="utf-8"))
    except Exception:
        return {}
    if not isinstance(dados, dict):
        return {}
    limpo: dict[str, list[dict]] = {}
    for chave, itens in dados.items():
        if not isinstance(itens, list):
            continue
        validos = [
            {"chave": str(i.get("chave") or ""), "quando": str(i.get("quando") or "")}
            for i in itens
            if isinstance(i, dict) and str(i.get("chave") or "").strip()
        ]
        if validos:
            limpo[str(chave)] = validos
    return limpo


def _salvar_uso_bancos(registro: dict[str, list[dict]], caminho: Path | None) -> bool:
    """Grava o registro (via arquivo temporário + replace; nunca levanta)."""
    try:
        caminho = Path(caminho) if caminho else USO_BANCOS
        caminho.parent.mkdir(parents=True, exist_ok=True)
        tmp = caminho.with_suffix(".tmp")
        tmp.write_text(json.dumps(registro, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(caminho)
        return True
    except Exception:
        return False


def registrar_uso(canal: str, tipo: str, chave: str, caminho: Path | str | None = None) -> bool:
    """Registra que (canal, tipo) usou ``chave`` (gancho, título, ...).

    Devolve True quando gravou. Nunca levanta exceção. Registros
    consecutivos iguais são ignorados (não poluem o arquivo).
    """
    canal = str(canal or "").strip()
    tipo = str(tipo or "").strip()
    chave = str(chave or "").strip()
    if not canal or not tipo or not chave:
        return False
    try:
        from datetime import datetime

        registro = carregar_uso_bancos(caminho)
        chave_reg = f"{canal}:{tipo}"
        itens = registro.get(chave_reg, [])
        if itens and itens[-1].get("chave") == chave:
            return True
        itens.append({"chave": chave, "quando": datetime.now().isoformat(timespec="seconds")})
        registro[chave_reg] = itens[-_MAX_REGISTROS_POR_CHAVE:]
        return _salvar_uso_bancos(registro, Path(caminho) if caminho else None)
    except Exception:
        return False


def usados_recentes(canal: str, tipo: str, n: int = COOLDOWN_PADRAO, caminho: Path | str | None = None) -> list[str]:
    """Últimas ``n`` chaves usadas por (canal, tipo), da mais recente à mais antiga."""
    canal = str(canal or "").strip()
    tipo = str(tipo or "").strip()
    if not canal or not tipo:
        return []
    registro = carregar_uso_bancos(caminho)
    itens = registro.get(f"{canal}:{tipo}", [])
    return [i["chave"] for i in reversed(itens[-max(1, int(n)):])]


def escolher_sem_repetir(
    candidatos: list,
    canal: str | None,
    tipo: str,
    semente: int = 0,
    cooldown: int = COOLDOWN_PADRAO,
    caminho: Path | str | None = None,
) -> tuple:
    """Escolhe um candidato evitando os usados recentemente no canal.

    Ordem determinística por hash de (semente + candidato); devolve
    (valor_escolhido, indice_original). Se todos os candidatos foram
    usados no cooldown, devolve o menos recentemente usado. Sem canal
    ou sem registro, devolve o primeiro da ordem por hash.
    """
    if not candidatos:
        raise ValueError("escolher_sem_repetir: sem candidatos")
    ordem = sorted(
        range(len(candidatos)),
        key=lambda i: hashlib.md5(f"{semente}|{candidatos[i]}".encode("utf-8")).hexdigest(),
    )
    recentes = usados_recentes(canal, tipo, n=cooldown, caminho=caminho) if canal else []
    if not recentes:
        idx = ordem[0]
        return candidatos[idx], idx
    recentes_set = set(recentes)
    for idx in ordem:
        if str(candidatos[idx]) not in recentes_set:
            return candidatos[idx], idx
    # Todos usados: o menos recente (último da lista de recentes).
    for idx in reversed(ordem):
        if str(candidatos[idx]) == recentes[-1]:
            return candidatos[idx], idx
    idx = ordem[0]
    return candidatos[idx], idx
