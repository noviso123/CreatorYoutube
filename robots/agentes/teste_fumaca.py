"""Teste de fumaça da camada de agentes — 100% determinístico, sem API nem IA.

Roda o OrquestradorCentral sem rede, sem chave e sem variável de ambiente:
  python3 -m robots.agentes.teste_fumaca
  (ou: python3 robots/agentes/teste_fumaca.py)

Valida que executar_pipeline_harmonizado("mistério do farol", "short")
retorna status concluído, com roteiro, visual e thumbnail.
"""
from __future__ import annotations

import os
import sys

# Sem rede, sem chave: garante que nenhuma variável de API/IA influencia o teste.
for var in list(os.environ):
    if "GROQ" in var or "OPENROUTER" in var or "NIM" in var or "AGENTES_API" in var:
        del os.environ[var]

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from robots.agentes import OrquestradorCentral, saude


def main() -> int:
    print("[fumaca] saude:", saude())
    orq = OrquestradorCentral()
    resultado = orq.executar_pipeline_harmonizado("mistério do farol", "short")
    print("[fumaca] status:", resultado.get("status"))
    etapas = resultado.get("etapas") or {}
    print("[fumaca] etapas:", sorted(etapas.keys()))
    assert resultado.get("status") == "concluido", f"status inesperado: {resultado.get('status')!r}"
    assert "roteiro" in etapas, "sem etapa roteiro"
    assert "visual" in etapas, "sem etapa visual"
    assert "thumbnail" in etapas, "sem etapa thumbnail"
    print("[fumaca] OK — pipeline determinístico concluído, sem API, sem IA, sem chave.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
