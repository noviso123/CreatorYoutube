"""Registro dos 8 agentes executáveis do OrquestradorCentral.

Autonomia total: ``executar_pipeline()`` roda o pipeline inteiro
sozinho, sem intervenção — radar -> roteiro -> estrategia -> visual
-> midia -> audio -> thumbnail -> publicacao -> validação —, com log
simples em cada etapa e validação item a item no final. Cada agente
já valida e repara a própria saída; o pipeline só encadeia as
entradas/saídas e nunca levanta exceção por entrada incompleta.
"""
from __future__ import annotations

from .audio import AgenteAudio
from .base import AgenteBase, TEMA_PADRAO
from .estrategia import AgenteEstrategia
from .midia import AgenteMidia
from .publicacao import AgentePublicacao
from .radar import AgenteRadar
from .roteiro import AgenteRoteiro
from .thumbnail import AgenteThumbnail
from .visual import AgenteVisual

__all__ = [
    "AgenteBase",
    "AgenteAudio",
    "AgenteEstrategia",
    "AgenteMidia",
    "AgentePublicacao",
    "AgenteRadar",
    "AgenteRoteiro",
    "AgenteThumbnail",
    "AgenteVisual",
    "REGISTRO_AGENTES",
    "CADEIA_PIPELINE",
    "listar_agentes",
    "executar_pipeline",
]

# Os 8 agentes (ordem do orquestrador antigo; "publicacao" cobre
# Monetização & YPP + Publicação & Limpeza).
REGISTRO_AGENTES: dict[str, type[AgenteBase]] = {
    "estrategia": AgenteEstrategia,
    "radar": AgenteRadar,
    "roteiro": AgenteRoteiro,
    "midia": AgenteMidia,
    "audio": AgenteAudio,
    "visual": AgenteVisual,
    "thumbnail": AgenteThumbnail,
    "publicacao": AgentePublicacao,
}

# Cadeia completa do pipeline autônomo (a validação é a etapa final).
CADEIA_PIPELINE: list[str] = [
    "radar",
    "roteiro",
    "estrategia",
    "visual",
    "midia",
    "audio",
    "thumbnail",
    "publicacao",
]


def listar_agentes() -> list[str]:
    return list(REGISTRO_AGENTES)


def executar_pipeline(
    tema: str = "",
    tipo: str = "short",
    canal: str = "jhonatansatiro1",
    entrada: dict | None = None,
) -> dict:
    """Executa o pipeline inteiro sozinho e devolve o relatório.

    Entrada incompleta não interrompe: usa o tema padrão (ou o tema
    informado) e cada agente registra ``"recuperado": true`` quando
    precisou completar a entrada. A saída traz ``resultados`` por
    agente e ``validacao`` item a item do pipeline todo.

    ``entrada`` pode trazer ``"tendencias"`` (lista de str ou dicts
    com tema/fonte): tendências reais que alimentam só a etapa radar.
    """
    base = dict(entrada or {})
    tema_informado = str(base.get("tema") or tema or "").strip()
    recuperado_entrada = not bool(tema_informado)
    tema = tema_informado or TEMA_PADRAO
    tipo = str(base.get("tipo") or tipo or "short").lower()
    canal = str(base.get("canal") or base.get("canal_id") or canal or "jhonatansatiro1").strip()
    print(f"[pipeline] início: tema={tema!r}, tipo={tipo}, canal={canal}.", flush=True)

    entrada_base: dict = {
        "tema": tema,
        "tipo": tipo,
        "canal": canal,
        "canal_id": canal,
    }
    entrada_base.update({k: v for k, v in base.items() if k not in entrada_base})
    entrada_base["tema"] = tema
    entrada_base["tipo"] = tipo
    entrada_base["canal"] = canal

    resultados: dict[str, dict] = {}
    for nome in CADEIA_PIPELINE:
        cls = REGISTRO_AGENTES[nome]
        entrada_agente = dict(entrada_base)
        # Radar recebe tendências reais quando o chamador as injeta
        # (entrada["tendencias"]); sem elas, usa variações do tema.
        if nome == "radar" and base.get("tendencias"):
            entrada_agente["tendencias"] = base["tendencias"]
        # Encadeia saídas: roteiro alimenta visual/áudio; estratégia
        # alimenta thumbnail/publicação; radar alimenta roteiro.
        if nome == "roteiro" and isinstance(resultados.get("radar"), dict):
            temas_radar = resultados["radar"].get("temas") or []
            if temas_radar and not base.get("tema"):
                entrada_agente["tema"] = str(temas_radar[0].get("tema") or tema)
        if nome == "visual" and isinstance(resultados.get("roteiro"), dict):
            rot = resultados["roteiro"].get("roteiro") or {}
            entrada_agente["cenas"] = rot.get("blocos") or rot.get("sentences") or []
        if nome == "audio" and isinstance(resultados.get("roteiro"), dict):
            rot = resultados["roteiro"].get("roteiro") or {}
            blocos = rot.get("blocos") or rot.get("sentences") or []
            entrada_agente["texto"] = " ".join(
                str(b.get("texto") or b.get("text") or "") for b in blocos
            )
        if nome in ("thumbnail", "publicacao") and isinstance(resultados.get("estrategia"), dict):
            titulo = resultados["estrategia"].get("titulo") or ""
            if titulo:
                entrada_agente["titulo"] = titulo
        print(f"[pipeline] etapa: {nome}.", flush=True)
        try:
            resultados[nome] = cls().executar(entrada_agente)
        except Exception as exc:  # nunca interrompe o pipeline
            print(f"[pipeline] etapa {nome} falhou e foi recuperada: {exc}", flush=True)
            try:
                resultados[nome] = cls().executar({"tema": tema, "tipo": tipo, "canal": canal})
            except Exception:
                resultados[nome] = {
                    "agente": nome, "status": "erro", "erro": str(exc),
                    "recuperado": True,
                    "validacao": {"ok": False, "itens": [{"item": "execucao", "ok": False, "detalhe": str(exc)}]},
                }

    # Validação final item a item do pipeline todo.
    itens = []
    for nome in CADEIA_PIPELINE:
        res = resultados.get(nome) or {}
        validacao = res.get("validacao") or {}
        itens.append({
            "item": f"agente_{nome}",
            "ok": bool(res.get("status") == "ok" and validacao.get("ok", True)),
            "detalhe": f"status={res.get('status')}, recuperado={res.get('recuperado', False)}",
        })
    itens.append({
        "item": "publicacao_token",
        "ok": isinstance((resultados.get("publicacao") or {}).get("token_presente"), bool),
        "detalhe": f"token_presente={(resultados.get('publicacao') or {}).get('token_presente')}",
    })
    validacao_final = {"ok": all(i["ok"] for i in itens), "itens": itens}
    ok = sum(1 for r in resultados.values() if r.get("status") == "ok")
    status = "concluido" if ok == len(resultados) and validacao_final["ok"] else "parcial"
    print(
        f"[pipeline] fim: status={status}, agentes ok={ok}/{len(resultados)}, "
        f"validação ok={validacao_final['ok']}.",
        flush=True,
    )
    return {
        "status": status,
        "tema": tema,
        "tipo": tipo,
        "canal": canal,
        "agentes_ok": f"{ok}/{len(resultados)}",
        "recuperado": bool(recuperado_entrada or any(r.get("recuperado") for r in resultados.values())),
        "resultados": resultados,
        "validacao": validacao_final,
    }
