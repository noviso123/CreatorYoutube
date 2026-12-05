#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Gera as REGRAS APRENDIDAS por canal a partir do desempenho real.

Lê ``content/desempenho-canais.json`` (YouTube Analytics, gerado por
``robots/analytics_youtube.js --atualizar``) + ``content/historico-temas.json``
e escreve ``content/aprendizado-canais.json`` — o arquivo que os agentes
consomem em tempo de execução (ver ``robots/agentes/bancos/aprendizado.py``).

Regras (determinísticas, documentadas — nenhum número é inventado):
  - vencedor: vídeo com views >= 2x a mediana do canal (mín. 3 vídeos);
  - fraco:    vídeo com views <= 0,5x a mediana do canal;
  - evitar:   temas normalizados dos vídeos fracos (o radar filtra esses temas);
  - ganchos/títulos: modelos derivados dos TÍTULOS dos vencedores,
    trocando o tema literal por ``{tema}`` (só quando o tema aparece no
    título; gancho precisa ter 4–12 palavras);
  - headlines: modelos derivados dos títulos dos vencedores, com as
    palavras do tema trocadas por ``{curto}`` (o tema curto do vídeo
    novo) — só vale quando sobra palavra de padrão fora do tema.
  - duração ideal: faixa [mín, máx] da duração dos vencedores por tipo
    (observada no canal — SEM clamp ao playbook: se os vencedores do
    canal têm 22–51 s, é isso que funciona lá; sem dados, vale o padrão
    do playbook). O radar/canal decide se segue o dado ou o playbook.
  - melhores dias: soma de views por dia da semana na série de 28 dias.
  - horários: NÃO vêm do Analytics (a API não tem dimensão de hora) — são
    lidos de ``content/canais.json`` (campo ``horarios`` do canal).

Sem desempenho em disco, gera estrutura vazia por canal (aprendizado
desligado, sem quebrar nada). Uso:
    python robots/aprendizado_roteiro.py [--content-dir content]
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

try:  # executado como script (python robots/aprendizado_roteiro.py)
    from desempenho_canais import (
        carregar_desempenho,
        carregar_historico,
        normalizar_tema,
        videos_com_desempenho,
    )
except ImportError:  # executado como módulo (python -m robots.aprendizado_roteiro)
    from robots.desempenho_canais import (  # type: ignore
        carregar_desempenho,
        carregar_historico,
        normalizar_tema,
        videos_com_desempenho,
    )

VERSAO = "1.0.0"
MIN_VIDEOS = 3
VENCEDOR_FATOR = 2.0
FRACO_FATOR = 0.5

DIAS_SEMANA_PT = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]

_STOPWORDS = {
    "o", "a", "os", "as", "um", "uma", "de", "do", "da", "dos", "das",
    "em", "no", "na", "nos", "nas", "para", "por", "com", "sem", "que",
    "se", "e", "ou", "como", "sobre", "entre", "ao", "aos", "é", "foi",
    "são", "muito", "mais", "não", "nao", "já", "ja", "vai", "vou",
}

# Duração padrão quando não há vencedores com duração conhecida (playbook).
DURACAO_PADRAO = {"short": [75, 120], "longo": [1860, 2760]}


def _carregar_json(caminho: Path):
    try:
        return json.loads(caminho.read_text(encoding="utf-8"))
    except Exception:
        return None


def _palavras_conteudo(texto: str) -> list[str]:
    return [p for p in re.findall(r"[\wÀ-ÿ-]+", str(texto or "").lower())
            if p not in _STOPWORDS and len(p) > 2]


def _modelo_de_titulo(titulo: str, tema: str) -> str | None:
    """Troca o tema literal do título por ``{tema}``; None se não der para modelar."""
    titulo = re.sub(r"\s+", " ", str(titulo or "")).strip()
    titulo = re.sub(r"#\S+", "", titulo).strip()
    tema = str(tema or "").strip()
    if not titulo or not tema:
        return None
    # 1) tema literal no título.
    m = re.search(re.escape(tema), titulo, flags=re.I)
    if m:
        return (titulo[:m.start()] + "{tema}" + titulo[m.end():]).strip(" -–—:|")
    # 2) maior sequência de >= 2 palavras do tema presente no título.
    palavras_tema = _palavras_conteudo(tema)
    melhor = None
    for ini in range(len(palavras_tema)):
        for fim in range(len(palavras_tema), ini + 1, -1):
            trecho = " ".join(palavras_tema[ini:fim])
            mm = re.search(re.escape(trecho), titulo, flags=re.I)
            if mm and (melhor is None or len(trecho) > len(melhor[1])):
                melhor = (mm, trecho)
    if melhor is not None:
        mm, _trecho = melhor
        return (titulo[:mm.start()] + "{tema}" + titulo[mm.end():]).strip(" -–—:|")
    return None


def _headline_de_titulo(titulo: str, tema: str) -> str | None:
    """Modelo de headline a partir do título do vencedor.

    As palavras do tema viram o placeholder ``{curto}`` (primeiras palavras
    de conteúdo do tema, em maiúsculas — mesma regra de
    ``robots/agentes/agentes/thumbnail.py:_curto``); o resto do padrão fica.
    Ex.: título "Dólar Alto: IA vai ficar cara?" + tema "Dólar Alto e Custos
    de IA" -> "{curto} REVELADO" (se o título trouxer "revelado"). Sem
    palavra de padrão fora do tema, não há modelo que transfira (None) —
    copiar a headline literal de outro tema seria errado.
    """
    titulo = re.sub(r"#\S+", "", str(titulo or "")).strip()
    palavras = [p for p in re.findall(r"[\wÀ-ÿ-]+", titulo)
                if p.lower() not in _STOPWORDS and len(p) > 2][:4]
    if len(palavras) < 2:
        return None
    tema_palavras = set(_palavras_conteudo(tema))
    out: list[str] = []
    for p in palavras:
        if p.lower() in tema_palavras:
            if "{curto}" not in out:
                out.append("{curto}")
        else:
            out.append(p.upper())
    if "{curto}" not in out or len(out) < 2:
        return None
    return " ".join(out)


def _mediana(valores) -> float:
    vals = sorted(float(v) for v in (valores or []) if v is not None)
    if not vals:
        return 0.0
    meio = len(vals) // 2
    return float(vals[meio] if len(vals) % 2 else (vals[meio - 1] + vals[meio]) / 2)


def _melhores_dias(serie: list[dict], top_n: int = 3) -> list[str]:
    """Dias da semana com mais views na série diária (nomes em pt-BR)."""
    por_dia: dict[int, float] = {}
    for item in (serie or []):
        if not isinstance(item, dict):
            continue
        try:
            d = datetime.fromisoformat(str(item.get("dia") or "")[:10])
        except ValueError:
            continue
        por_dia[d.weekday()] = por_dia.get(d.weekday(), 0.0) + float(item.get("views") or 0)
    ordenados = sorted(por_dia.items(), key=lambda kv: -kv[1])
    return [DIAS_SEMANA_PT[d] for d, _ in ordenados[:top_n] if _ > 0]


def _horarios_canal(canais_cfg: dict, canal_id: str) -> list[str]:
    """Horários do canal em content/canais.json (a API não fornece hora)."""
    entrada = (canais_cfg or {}).get(canal_id)
    if not isinstance(entrada, dict):
        return []
    horarios = entrada.get("horarios")
    if isinstance(horarios, str):
        # Formato real em content/canais.json: string "09:00,18:00".
        return [h.strip() for h in horarios.split(",") if h.strip()]
    if isinstance(horarios, list):
        return [str(h) for h in horarios if str(h).strip()]
    if isinstance(horarios, dict):
        out = []
        for valor in horarios.values():
            if isinstance(valor, list):
                out.extend(str(h) for h in valor if str(h).strip())
            elif str(valor).strip():
                out.append(str(valor))
        return out
    return []


def gerar_aprendizado_canal(canal_id: str, videos: list[dict], info_canal: dict,
                            canais_cfg: dict) -> dict:
    """Regras aprendidas de UM canal a partir dos seus vídeos com desempenho."""
    com_views = [v for v in videos if v.get("views", 0) > 0]
    views_ord = sorted(v.get("views", 0) for v in com_views)
    mediana = _mediana(views_ord)
    base = {
        "canal_id": canal_id,
        "videos_analisados": len(videos),
        "videos_com_views": len(com_views),
        "mediana_views": mediana,
        "dados_insuficientes": len(com_views) < MIN_VIDEOS,
        "temas_vencedores": [],
        "temas_fracos": [],
        "evitar_temas": [],
        "angulos_vencedores": [],
        "ganchos_vencedores": [],
        "titulos_modelo": [],
        "headlines_modelo": [],
        "duracao_ideal_seg": dict(DURACAO_PADRAO),
        "melhores_dias_semana": [],
        "horarios_sugeridos": _horarios_canal(canais_cfg, canal_id),
        "regras": [],
    }
    if base["dados_insuficientes"]:
        base["regras"].append(
            f"Dados insuficientes: {len(com_views)} vídeo(s) com views "
            f"(mínimo {MIN_VIDEOS}). Atualize o Analytics e gere novamente."
        )
        return base

    vencedores = [v for v in com_views if v["views"] >= VENCEDOR_FATOR * mediana]
    fracos = [v for v in com_views if v["views"] <= FRACO_FATOR * mediana]

    def _resumo_video(v: dict) -> dict:
        return {
            "videoId": v["videoId"], "tema": v.get("tema") or "", "titulo": v.get("titulo") or "",
            "tipo": v.get("tipo") or "", "views": v["views"],
            "retencao_pct": v.get("retencao_pct") or 0, "engajamento": v.get("engajamento") or 0,
            "duracao_media_s": v.get("duracao_media_s") or 0,
        }

    base["temas_vencedores"] = [_resumo_video(v) for v in sorted(vencedores, key=lambda x: -x["views"])]
    base["temas_fracos"] = [_resumo_video(v) for v in sorted(fracos, key=lambda x: x["views"])]

    # Temas a evitar: temas normalizados dos fracos (inteiros, não
    # palavras soltas — "cura" sozinha bloquearia até vídeo bom; o
    # radar já casa por substring, então o tema inteiro basta).
    # Um tema que TAMBÉM produziu vencedor nunca entra aqui: o sinal
    # é ambíguo (o mesmo tema já deu o melhor vídeo do canal) e
    # bloqueá-lo mataria o melhor tema do canal.
    temas_vencedores_norm = {normalizar_tema(v.get("tema") or "") for v in vencedores}
    evitar: list[str] = []
    for v in fracos:
        norm = normalizar_tema(v.get("tema") or "")
        if norm and norm not in evitar and norm not in temas_vencedores_norm:
            evitar.append(norm)
    base["evitar_temas"] = evitar

    # Ângulos vencedores: prefixo mais comum entre os vencedores.
    prefixos = Counter(str(v.get("prefixo") or "").strip() for v in vencedores)
    base["angulos_vencedores"] = [p for p, _ in prefixos.most_common(5) if p]

    # Modelos de gancho/título/headline a partir dos títulos dos vencedores.
    ganchos: list[str] = []
    titulos: list[str] = []
    headlines: list[str] = []
    for v in vencedores:
        modelo = _modelo_de_titulo(v.get("titulo") or "", v.get("tema") or "")
        if modelo:
            n_palavras = len(modelo.replace("{tema}", "tema").split())
            if 4 <= n_palavras <= 12 and modelo not in ganchos:
                ganchos.append(modelo)
            if len(modelo) <= 100 and modelo not in titulos:
                titulos.append(modelo)
        head = _headline_de_titulo(v.get("titulo") or "", v.get("tema") or "")
        if head and head not in headlines:
            headlines.append(head)
    base["ganchos_vencedores"] = ganchos[:10]
    base["titulos_modelo"] = titulos[:10]
    base["headlines_modelo"] = headlines[:10]

    # Duração ideal: faixa [mín, máx] da duração dos vencedores por tipo.
    # Observada no canal, sem clamp ao playbook (ver docstring do módulo).
    for tipo_chave, tipo_valor in (("short", "shorts"), ("longo", "longo")):
        durs = [v["duracao_seg"] for v in vencedores
                if str(v.get("tipo") or "").lower().startswith(tipo_valor[:5])
                and isinstance(v.get("duracao_seg"), (int, float)) and v["duracao_seg"] > 0]
        if durs:
            base["duracao_ideal_seg"][tipo_chave] = [int(min(durs)), int(max(durs))]

    base["melhores_dias_semana"] = _melhores_dias((info_canal or {}).get("serie_diaria_28d") or [])

    regras = []
    if vencedores:
        top = vencedores[0]
        regras.append(
            f"Melhor vídeo: '{top.get('titulo') or top.get('tema')}' com "
            f"{int(top['views'])} views ({top['views'] / mediana:.1f}x a mediana de {int(mediana)})."
        )
    if fracos and evitar:
        regras.append(
            f"Evitar temas como {', '.join(repr(t) for t in evitar[:5])}: "
            f"{len(fracos)} vídeo(s) abaixo de 50% da mediana."
        )
    if base["angulos_vencedores"]:
        regras.append(f"Ângulos que funcionaram: {', '.join(base['angulos_vencedores'])}.")
    if base["melhores_dias_semana"]:
        regras.append(f"Melhores dias para publicar: {', '.join(base['melhores_dias_semana'])}.")
    base["regras"] = regras
    return base


def gerar_aprendizado(content_dir: str | Path, referencia=None) -> dict:
    """Gera o documento completo de aprendizado para todos os canais."""
    content_dir = Path(content_dir)
    desempenho = carregar_desempenho(content_dir)
    historico = carregar_historico(content_dir)
    canais_cfg = _carregar_json(content_dir / "canais.json") or {}
    canais_cfg = canais_cfg.get("canais") or {} if isinstance(canais_cfg, dict) else {}

    todos_videos = videos_com_desempenho(desempenho, historico)
    por_canal: dict[str, list[dict]] = {}
    for v in todos_videos:
        por_canal.setdefault(v["canal_id"], []).append(v)

    canais: dict[str, dict] = {}
    if desempenho is not None:
        for canal_id, info in (desempenho.get("canais") or {}).items():
            if not isinstance(info, dict):
                continue
            if info.get("status") == "OK":
                canais[str(canal_id)] = gerar_aprendizado_canal(
                    str(canal_id), por_canal.get(str(canal_id), []), info, canais_cfg)
            else:
                canais[str(canal_id)] = {
                    "canal_id": str(canal_id), "videos_analisados": 0, "videos_com_views": 0,
                    "mediana_views": 0.0, "dados_insuficientes": True,
                    "temas_vencedores": [], "temas_fracos": [], "evitar_temas": [],
                    "angulos_vencedores": [], "ganchos_vencedores": [], "titulos_modelo": [],
                    "headlines_modelo": [], "duracao_ideal_seg": dict(DURACAO_PADRAO),
                    "melhores_dias_semana": [], "horarios_sugeridos": _horarios_canal(canais_cfg, str(canal_id)),
                    "regras": [f"Sem métricas do Analytics (status: {info.get('status')}). "
                               "Rode: node robots/analytics_youtube.js --atualizar --canal " + str(canal_id)],
                }

    return {
        "versao": VERSAO,
        "gerado_em": datetime.now(timezone.utc).isoformat(),
        "fonte": "content/desempenho-canais.json + content/historico-temas.json",
        "resumo": {
            "canais_com_dados": sum(1 for c in canais.values() if not c["dados_insuficientes"]),
            "canais_sem_dados": sum(1 for c in canais.values() if c["dados_insuficientes"]),
        },
        "canais": canais,
    }


def main():
    parser = argparse.ArgumentParser(description="Gera regras aprendidas por canal a partir do desempenho real (sem API).")
    parser.add_argument("--content-dir", default="content", help="Diretório content/ com desempenho-canais.json.")
    parser.add_argument("--saida", default=None, help="Caminho do JSON de saída (padrão: <content-dir>/aprendizado-canais.json).")
    args = parser.parse_args()
    content_dir = Path(args.content_dir)
    documento = gerar_aprendizado(content_dir)
    saida = Path(args.saida) if args.saida else content_dir / "aprendizado-canais.json"
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_text(json.dumps(documento, ensure_ascii=False, indent=2), encoding="utf-8")
    for canal_id, info in documento["canais"].items():
        print(f"[aprendizado] {canal_id}: {info['videos_analisados']} vídeo(s), "
              f"{len(info['temas_vencedores'])} vencedor(es), {len(info['temas_fracos'])} fraco(s), "
              f"{len(info['ganchos_vencedores'])} gancho(s) aprendido(s)"
              + (" (dados insuficientes)" if info["dados_insuficientes"] else ""))
    print(f"[aprendizado] Regras salvas em {saida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
