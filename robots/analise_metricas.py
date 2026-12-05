#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Análise de métricas LOCAIS do CreatorYoutube (frente E — auditoria).

Lê SOMENTE os históricos já existentes em ``content/`` e gera um relatório
determinístico em JSON com contagens, cadência, cobertura de grade, erros de
rodada e recomendações derivadas desses números.

NÃO lê a API do YouTube nem o YouTube Analytics: não há nenhuma métrica de
desempenho real (views, CTR, retenção, inscritos) registrada em disco, e este
módulo não inventa nenhuma. A seção ``limites`` do relatório deixa isso
explícito. A leitura real de analytics (escopos yt-analytics já pedidos em
``robots/youtube.js``) é uma pendência, não algo que este módulo simule.

Fontes lidas (todas opcionais — arquivo ausente vira contagem zero + aviso):
  - content/historico-temas.json ......... publicações (tema, tipo, canal, status, data)
  - content/historico-enigmas-*.json ..... enigmas gerados (tipo, posição, hash da imagem)
  - content/historico_midias_*.json ...... mídias reutilizadas (video_ids, clip_dhashes, photo_urls)
  - content/rodada-*-ultima.json ........ recibos da última rodada por tipo
  - content/grade-*-*.json ............... slots da grade de publicação
  - content/integracao-status.json ....... status de conexão dos canais (sem métricas)

Uso:
    python robots/analise_metricas.py [--content-dir content] [--saida content/analise-metricas.json]
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

VERSAO = "1.0.0"

# Campos que seriam métricas de desempenho reais. Se algum dia aparecerem nos
# históricos, este módulo passa a agregá-los; hoje nenhum existe em disco.
CAMPOS_METRICA = ("views", "viewcount", "ctr", "retencao", "retention",
                  "inscritos", "likes", "comentarios", "watch_time",
                  "averageviewduration")


def _carregar_json(caminho: Path):
    """Lê um JSON; devolve None quando ausente ou inválido (nunca levanta)."""
    try:
        return json.loads(caminho.read_text(encoding="utf-8"))
    except Exception:
        return None


def _quando(valor):
    """Converte os formatos de data usados nos históricos; None se inválido."""
    if not valor:
        return None
    try:
        d = datetime.fromisoformat(str(valor).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _contar(lista, chave, padrao=""):
    return Counter(str(x.get(chave) or padrao) for x in lista if isinstance(x, dict))


def analisar_historico_temas(registros):
    """Agrega o histórico de publicações. Só contagens e datas — sem métricas."""
    registros = [r for r in (registros or []) if isinstance(r, dict)]
    datas = sorted(d for r in registros for d in (_quando(r.get("data") or r.get("publicadoEm")),) if d)
    por_canal = _contar(registros, "canal_id", "sem_canal")
    por_tipo = _contar(registros, "tipo", "sem_tipo")
    por_status = _contar(registros, "status", "sem_status")
    chaves = [r.get("chave") or "" for r in registros]
    com_metrica = [k for r in registros for k in r if str(k).lower() in CAMPOS_METRICA]

    # Cadência por canal: publicações por dia no intervalo coberto pelos dados.
    cadencia = {}
    for canal in por_canal:
        ds = sorted(d for r in registros if (r.get("canal_id") or "sem_canal") == canal
                    for d in (_quando(r.get("data") or r.get("publicadoEm")),) if d)
        if len(ds) >= 2:
            dias = max(1, (ds[-1] - ds[0]).days + 1)
            cadencia[canal] = {"publicacoes": len(ds), "dias_cobertos": dias,
                               "por_dia": round(len(ds) / dias, 2),
                               "primeira": ds[0].isoformat(), "ultima": ds[-1].isoformat()}
        elif ds:
            cadencia[canal] = {"publicacoes": 1, "dias_cobertos": 1, "por_dia": 1.0,
                               "primeira": ds[0].isoformat(), "ultima": ds[0].isoformat()}
    # Maior intervalo sem publicar, por canal (em dias, entre publicações consecutivas).
    maior_gap = {}
    for canal in por_canal:
        ds = sorted(d for r in registros if (r.get("canal_id") or "sem_canal") == canal
                    for d in (_quando(r.get("data") or r.get("publicadoEm")),) if d)
        gaps = [(ds[i + 1] - ds[i]).total_seconds() / 86400 for i in range(len(ds) - 1)]
        maior_gap[canal] = round(max(gaps), 1) if gaps else 0.0

    return {
        "total": len(registros),
        "por_canal": dict(por_canal),
        "por_tipo": dict(por_tipo),
        "por_status": dict(por_status),
        "por_canal_tipo": {c: dict(_contar([r for r in registros if (r.get("canal_id") or "sem_canal") == c], "tipo", "sem_tipo"))
                           for c in por_canal},
        "primeira_publicacao": datas[0].isoformat() if datas else None,
        "ultima_publicacao": datas[-1].isoformat() if datas else None,
        "sem_video_id": sum(1 for r in registros if not r.get("videoId")),
        "chaves_duplicadas": len(chaves) - len(set(chaves)),
        "campos_de_metrica_encontrados": sorted(set(com_metrica)),
        "cadencia_por_canal": cadencia,
        "maior_gap_dias_por_canal": maior_gap,
    }


def analisar_enigmas(registros):
    """Agrega o histórico de enigmas (anti-repetição de tipo/posição/imagem)."""
    registros = [r for r in (registros or []) if isinstance(r, dict)]
    tipos = _contar(registros, "enigma_tipo", "sem_tipo")
    posicoes = _contar(registros, "enigma_pos", "sem_pos")
    hashes = [r.get("hash_img") for r in registros if r.get("hash_img")]
    return {
        "total": len(registros),
        "por_tipo": dict(tipos),
        "tipo_mais_usado": tipos.most_common(1)[0] if tipos else None,
        "posicoes_distintas": len(posicoes),
        "imagens_distintas": len(set(hashes)),
        "imagens_repetidas": len(hashes) - len(set(hashes)),
    }


def analisar_midias(dados):
    """Agrega um historico_midias_*.json (listas de reuso de mídia)."""
    if not isinstance(dados, dict):
        return {"total_video_ids": 0, "total_clip_dhashes": 0, "total_photo_urls": 0}
    return {
        "total_video_ids": len(dados.get("video_ids") or []),
        "total_clip_dhashes": len(dados.get("clip_dhashes") or []),
        "total_photo_urls": len(dados.get("photo_urls") or []),
    }


def analisar_rodadas(arquivos):
    """Agrega os recibos rodada-*-ultima.json (status de execução)."""
    resumo = {"arquivos_lidos": 0, "total_resultados": 0, "por_status": {}, "por_arquivo": {}}
    for caminho in arquivos:
        dados = _carregar_json(caminho)
        if not isinstance(dados, dict):
            continue
        resultados = dados.get("resultados") or []
        contagem = dict(_contar(resultados, "status", "sem_status"))
        resumo["arquivos_lidos"] += 1
        resumo["total_resultados"] += len(resultados)
        resumo["por_arquivo"][caminho.name] = {
            "tipo": dados.get("tipo"), "executado_em": dados.get("executadoEm"),
            "total": len(resultados), "por_status": contagem,
        }
        for k, v in contagem.items():
            resumo["por_status"][k] = resumo["por_status"].get(k, 0) + v
    return resumo


def analisar_grades(arquivos):
    """Agrega os arquivos de grade (slots agendados x pendentes x sem vídeo)."""
    resumo = {"arquivos_lidos": 0, "total_slots": 0, "por_status": {}, "por_arquivo": {}}
    for caminho in arquivos:
        dados = _carregar_json(caminho)
        if not isinstance(dados, dict):
            continue
        slots = dados.get("slots") or []
        contagem = dict(_contar(slots, "status", "sem_status"))
        sem_video = sum(1 for s in slots if isinstance(s, dict) and not s.get("video_id"))
        resumo["arquivos_lidos"] += 1
        resumo["total_slots"] += len(slots)
        resumo["por_arquivo"][caminho.name] = {
            "canal_id": dados.get("canal_id"), "total_slots": len(slots),
            "por_status": contagem, "slots_sem_video_id": sem_video,
        }
        for k, v in contagem.items():
            resumo["por_status"][k] = resumo["por_status"].get(k, 0) + v
    resumo["slots_sem_video_id"] = sum(v["slots_sem_video_id"] for v in resumo["por_arquivo"].values())
    return resumo


def gerar_recomendacoes(analise, referencia=None):
    """Recomendações determinísticas, cada uma com a evidência numérica que a gerou.

    Regras (nenhuma usa dado de desempenho, porque não existe nenhum em disco):
      R1  canal sem vídeo longo no histórico           -> diversificar formato
      R2  canal com maior gap >= 3 dias entre posts    -> risco de cadência
      R3  última publicação há >= 7 dias da referência -> produção parada
      R4  slots de grade pendentes sem video_id        -> grade incompleta
      R5  rodada com erro (qualquer status != ok)      -> investigar falha
      R6  um tipo de enigma >= 50% do total            -> variar enigma
      R7  nenhum registro de desempenho em disco       -> fechar o ciclo (sempre presente)
    """
    recs = []
    hist = analise["historico_temas"]
    ref = referencia or datetime.now(timezone.utc)

    for canal, tipos in hist["por_canal_tipo"].items():
        if tipos.get("longo", 0) == 0 and tipos.get("shorts", 0) > 0:
            recs.append({"regra": "R1", "severidade": "media", "canal": canal,
                         "texto": f"Canal {canal} tem {tipos.get('shorts', 0)} shorts e 0 vídeos longos no histórico; "
                                  "avaliar ao menos 1 longo por semana para diversificar o formato.",
                         "evidencia": {"shorts": tipos.get("shorts", 0), "longos": 0}})
    for canal, gap in hist["maior_gap_dias_por_canal"].items():
        if gap >= 3:
            recs.append({"regra": "R2", "severidade": "media", "canal": canal,
                         "texto": f"Canal {canal} teve um intervalo de {gap} dias sem publicar entre duas "
                                  "publicações consecutivas; manter cadência mínima para não perder ritmo.",
                         "evidencia": {"maior_gap_dias": gap}})
    ultima = _quando(hist["ultima_publicacao"])
    if ultima is not None:
        parado = (ref - ultima).days
        if parado >= 7:
            recs.append({"regra": "R3", "severidade": "alta", "canal": None,
                         "texto": f"Nenhuma publicação registrada há {parado} dias (última em "
                                  f"{hist['ultima_publicacao']}); produção parada — verificar pipeline.",
                         "evidencia": {"dias_sem_publicar": parado,
                                       "ultima_publicacao": hist["ultima_publicacao"]}})
    grades = analise["grades"]
    if grades["slots_sem_video_id"]:
        recs.append({"regra": "R4", "severidade": "media", "canal": None,
                     "texto": f"{grades['slots_sem_video_id']} de {grades['total_slots']} slots da grade "
                              "estão sem video_id (pendentes de geração/publicação); concluir a grade antes de criar novos slots.",
                     "evidencia": {"slots_sem_video_id": grades["slots_sem_video_id"],
                                   "total_slots": grades["total_slots"]}})
    rodadas = analise["rodadas"]
    erros = {k: v for k, v in rodadas["por_status"].items() if k not in ("ok", "publicado", "concluido", "sucesso")}
    if erros:
        recs.append({"regra": "R5", "severidade": "alta", "canal": None,
                     "texto": f"Últimas rodadas registraram falhas: {erros}. Investigar a causa antes da próxima rodada.",
                     "evidencia": {"por_status": rodadas["por_status"]}})
    for canal, en in analise["enigmas"].items():
        top = en.get("tipo_mais_usado")
        if top and en["total"] and top[1] / en["total"] >= 0.5:
            recs.append({"regra": "R6", "severidade": "baixa", "canal": canal,
                         "texto": f"Enigmas do canal {canal} concentrados em '{top[0]}' "
                                  f"({top[1]} de {en['total']}); variar o tipo para evitar monotonia.",
                         "evidencia": {"tipo_mais_usado": top, "total": en["total"]}})
    recs.append({"regra": "R7", "severidade": "alta", "canal": None,
                 "texto": "Não existe nenhuma métrica de desempenho (views, CTR, retenção, inscritos) "
                          "registrada em disco. Sem ela, nenhuma recomendação de CONTEÚDO pode ser baseada "
                          "em resultado real; implementar a leitura do YouTube Analytics "
                          "(escopos yt-analytics.readonly já solicitados no OAuth de robots/youtube.js) "
                          "e gravar os resultados em content/desempenho-canais.json para fechar o ciclo.",
                 "evidencia": {"campos_de_metrica_encontrados": hist["campos_de_metrica_encontrados"]}})
    return recs


def analisar(content_dir, referencia=None):
    """Roda a análise completa sobre um diretório content/ e devolve o relatório."""
    content_dir = Path(content_dir)
    hist = analisar_historico_temas(_carregar_json(content_dir / "historico-temas.json"))

    enigmas = {}
    for caminho in sorted(content_dir.glob("historico-enigmas-*.json")):
        canal = re.sub(r"^historico-enigmas-|\.json$", "", caminho.name)
        enigmas[canal] = analisar_enigmas(_carregar_json(caminho))
    midias = {}
    for caminho in sorted(content_dir.glob("historico_midias_*.json")):
        canal = re.sub(r"^historico_midias_|\.json$", "", caminho.name)
        midias[canal] = analisar_midias(_carregar_json(caminho))

    rodadas = analisar_rodadas(sorted(content_dir.glob("rodada-*-ultima.json")))
    grades = analisar_grades(sorted(content_dir.glob("grade-*.json")))
    integracao = _carregar_json(content_dir / "integracao-status.json")
    canais_conectados = 0
    if isinstance(integracao, dict):
        canais_conectados = sum(1 for r in (integracao.get("resultados") or [])
                                if isinstance(r, dict) and r.get("status") == "OK")

    analise = {
        "versao": VERSAO,
        "gerado_em": datetime.now(timezone.utc).isoformat(),
        "fonte": str(content_dir),
        "historico_temas": hist,
        "enigmas": enigmas,
        "midias": midias,
        "rodadas": rodadas,
        "grades": grades,
        "canais_conectados_integracao_status": canais_conectados,
        "limites": {
            "sem_dados_de_desempenho": True,
            "descricao": "Nenhum arquivo em content/ registra views, CTR, retenção, "
                         "inscritos ou horas de exibição. As recomendações abaixo derivam "
                         "apenas de volume, cadência, cobertura de grade e erros de execução. "
                         "Nada aqui mede se um tema, gancho ou formato FUNCIONOU com a audiência.",
        },
    }
    analise["recomendacoes"] = gerar_recomendacoes(analise, referencia=referencia)
    return analise


def main():
    parser = argparse.ArgumentParser(description="Análise determinística de métricas locais (sem API).")
    parser.add_argument("--content-dir", default="content", help="Diretório content/ a analisar.")
    parser.add_argument("--saida", default=None, help="Caminho do JSON de saída (padrão: <content-dir>/analise-metricas.json).")
    args = parser.parse_args()
    content_dir = Path(args.content_dir)
    relatorio = analisar(content_dir)
    saida = Path(args.saida) if args.saida else content_dir / "analise-metricas.json"
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_text(json.dumps(relatorio, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[analise-metricas] {relatorio['historico_temas']['total']} publicações analisadas; "
          f"{len(relatorio['recomendacoes'])} recomendações; saída em {saida}")
    for r in relatorio["recomendacoes"]:
        print(f"  [{r['severidade'].upper()}] {r['regra']}: {r['texto']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
