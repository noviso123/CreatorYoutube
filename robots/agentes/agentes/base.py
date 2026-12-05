"""Base dos 8 agentes executáveis — 100% determinística, sem chamada externa.

Nova interface: ``executar(self, entrada: dict) -> dict`` — um único
argumento. Tudo o que os agentes fazem é regra, template e banco
local em Python puro.

Autonomia total: cada agente valida a própria saída item a item,
repara o que for inválido por regra fixa e nunca interrompe o
pipeline por entrada incompleta — usa o tema ou valores padrão
sensatos, registra ``"recuperado": true`` e registra o passo em log
simples (``print`` com o prefixo do agente).
"""
from __future__ import annotations

from abc import ABC, abstractmethod

TEMA_PADRAO = "Mistérios não resolvidos da história"
TEXTO_PADRAO = (
    "Você sabia que mistérios não resolvidos da história escondem "
    "segredos que quase ninguém conhece? Fica até o fim."
)


class AgenteBase(ABC):
    """Um agente especializado: ``executar(entrada) -> dict``.

    A saída sempre é um dict com ao menos ``agente``, ``status``,
    ``recuperado`` (bool) e ``validacao`` (itens verificados um a um).
    Nenhum agente faz chamada externa, usa modelo remoto ou lê
    credencial: a entrada é só dados (tema, canal, texto, cenas).
    """

    nome: str = "?"
    descricao: str = ""

    @abstractmethod
    def executar(self, entrada: dict) -> dict:
        """Executa o agente e devolve um dict com ao menos ``status``."""

    def __repr__(self) -> str:  # pragma: no cover - depuração
        return f"{type(self).__name__}(nome={self.nome!r})"

    # -- autonomia: log, validação e recuperação -----------------------
    def _log(self, mensagem: str) -> None:
        """Log simples de cada etapa, com o prefixo do agente."""
        print(f"[{self.nome}] {mensagem}", flush=True)

    @staticmethod
    def _validacao(itens: list[dict]) -> dict:
        """Monta o bloco de validação item a item da própria saída."""
        ok = all(bool(item.get("ok")) for item in itens) if itens else False
        return {"ok": ok, "itens": itens}

    @staticmethod
    def _item(nome: str, ok: bool, detalhe: str = "") -> dict:
        return {"item": nome, "ok": bool(ok), "detalhe": detalhe}

    @staticmethod
    def _entrada_segura(entrada) -> dict:
        """Garante um dict de entrada mesmo se vier None ou outro tipo."""
        if isinstance(entrada, dict):
            return dict(entrada)
        return {}
