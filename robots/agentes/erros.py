"""Erros da camada de agentes locais (robots/agentes).

Camada 100% determinística, sem API e sem IA: não existe mais serviço
externo, portanto não existe mais erro de serviço externo. Qualquer
falha na geração local levanta :class:`AgenteErro` (ou uma de suas
subclasses).
"""
from __future__ import annotations


class AgenteErro(Exception):
    """Erro genérico da camada de agentes locais."""


class ConfigInvalida(AgenteErro):
    """Configuração local rejeitada (ex.: caminho de banco inválido)."""


class RespostaInvalida(AgenteErro):
    """A geração local produziu uma estrutura que não pôde ser aproveitada."""


class AgenteExecucaoFalhou(AgenteErro):
    """Um agente falhou durante a execução local.

    Atributo ``agente`` indica qual agente falhou, quando conhecido.
    """

    def __init__(self, mensagem: str, agente: str | None = None):
        super().__init__(mensagem)
        self.agente = agente


# Alias de compatibilidade com o nome antigo da base de erros.
ErroAgentes = AgenteErro
