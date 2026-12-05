#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Camada de DADOS de desempenho (YouTube Analytics + históricos locais).

Lê ``content/desempenho-canais.json`` (gerado por ``robots/analytics_youtube.js
--atualizar``) e junta cada vídeo com o histórico local
(``content/historico-temas.json``, por ``videoId``) para expor tema/tipo.

Não chama nenhuma API e não inventa métricas: sem o arquivo de desempenho,
tudo devolve estrutura vazia (o aprendizado fica desligado, sem quebrar nada).
Nenhum valor de credencial passa por aqui — só métricas públicas do canal.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from statistics import median

VERSAO = "1.0.0"

DESEMPENHO_ARQUIVO = "desempenho-canais.json"
HISTORICO_ARQUIVO = "historico-temas.json"


def _carregar_json(caminho: Path):
    """Lê um JSON; devolve None quando ausente ou inválido (nunca levanta)."""
    try:
        return json.loads(caminho.read_text(encoding="utf-8"))
    except Exception:
        return None


def normalizar_tema(texto: str) -> str:
    """Normaliza um tema para comparação (minúsculas, sem acento, só [a-z0-9 ])."""
    base = unicodedata.normalize("NFD", str(texto or "").lower())
    base = "".join(c for c in base if unicodedata.category(c) != "Mn")
    base = re.sub(r"[^a-z0-9]+", " ", base)
    return re.sub(r"\s+", " ", base).strip()


def carregar_desempenho(content_dir: str | Path) -> dict | None:
    """Devolve o documento de desempenho ou None quando não existe/válido."""
    dados = _carregar_json(Path(content_dir) / DESEMPENHO_ARQUIVO)
    if not isinstance(dados, dict) or not isinstance(dados.get("canais"), dict):
        return None
    return dados


def carregar_historico(content_dir: str | Path) -> list[dict]:
    """Devolve o histórico de publicações (lista; vazia quando ausente)."""
    dados = _carregar_json(Path(content_dir) / HISTORICO_ARQUIVO)
    if isinstance(dados, list):
        return [r for r in dados if isinstance(r, dict)]
    return []


def videos_com_desempenho(desempenho: dict | None, historico: list[dict] | None = None) -> list[dict]:
    """Junta vídeos do Analytics com o histórico local (por videoId).

    Cada item traz as métricas do Analytics + tema/tipo/título do histórico.
    Vídeos sem correspondência local entram com tema/tipo vazios (nunca são
    descartados: o desempenho deles ainda conta nos totais do canal).
    """
    if not isinstance(desempenho, dict):
        return []
    por_video: dict[str, dict] = {}
    for reg in (historico or []):
        vid = str(reg.get("videoId") or "").strip()
        if vid and vid not in por_video:
            por_video[vid] = reg
    out: list[dict] = []
    for canal_id, info in (desempenho.get("canais") or {}).items():
        if not isinstance(info, dict) or info.get("status") != "OK":
            continue
        for v in (info.get("videos") or []):
            if not isinstance(v, dict) or not v.get("videoId"):
                continue
            vid = str(v["videoId"])
            hist = por_video.get(vid) or {}
            views = float(v.get("views") or 0)
            out.append({
                "videoId": vid,
                "canal_id": str(canal_id),
                "titulo": str(v.get("titulo") or hist.get("titulo") or hist.get("title") or ""),
                "tema": str(v.get("tema") or hist.get("tema") or ""),
                "tipo": str(v.get("tipo") or hist.get("tipo") or ""),
                "prefixo": str(hist.get("prefixo") or ""),
                "publicado_em": str(v.get("publicado_em") or hist.get("publicadoEm") or hist.get("data") or ""),
                "duracao_seg": v.get("duracao_seg"),
                "views": views,
                "minutos_assistidos": float(v.get("minutos_assistidos") or 0),
                "duracao_media_s": float(v.get("duracao_media_s") or 0),
                "retencao_pct": float(v.get("retencao_pct") or 0),
                "likes": float(v.get("likes") or 0),
                "comentarios": float(v.get("comentarios") or 0),
                "compartilhamentos": float(v.get("compartilhamentos") or 0),
                "engajamento": float(v.get("engajamento") or 0),
                "inscritos_ganhos": float(v.get("inscritos_ganhos") or 0),
            })
    return out


def resumo_canal(desempenho: dict | None, canal_id: str) -> dict:
    """Totais + mediana de views do canal (zeros quando sem dados)."""
    vazio = {"canal_id": canal_id, "status": "sem_dados", "videos": 0,
             "views_90d": 0, "mediana_views": 0.0, "totais_90d": {}}
    if not isinstance(desempenho, dict):
        return vazio
    info = (desempenho.get("canais") or {}).get(canal_id)
    if not isinstance(info, dict):
        return vazio
    videos = [v for v in (info.get("videos") or []) if isinstance(v, dict)]
    views = sorted(float(v.get("views") or 0) for v in videos)
    return {
        "canal_id": canal_id,
        "status": str(info.get("status") or "sem_dados"),
        "videos": len(videos),
        "views_90d": float((info.get("totais_90d") or {}).get("views") or 0),
        "mediana_views": float(median(views)) if views else 0.0,
        "totais_90d": dict(info.get("totais_90d") or {}),
        "atualizado_em": str(info.get("atualizado_em") or desempenho.get("atualizado_em") or ""),
    }


def mediana(valores) -> float:
    """Mediana de uma lista numérica (0.0 quando vazia)."""
    vals = sorted(float(v) for v in (valores or []) if v is not None)
    return float(median(vals)) if vals else 0.0
