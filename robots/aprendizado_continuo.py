#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==============================================================================
   MOTOR DE APRENDIZADO CONTÍNUO & MEMÓRIA EVOLUTIVA DO SISTEMA (V7)
==============================================================================
Centraliza o aprendizado por reforço empírico de todas as auditorias:
  1. Persistência atômica e segura em `content/memoria-aprendizado.json`.
  2. Ajuste fino automático de diretivas de roteiro (ritmo, taxa, palavras).
  3. Bloqueio progressivo de falsos positivos visuais (UI, homônimos).
  4. Histórico anti-repetição de enigmas (posições, tipos, níveis de dificuldade).
  5. Sincronização retroativa com avaliações gravadas no disco.
==============================================================================
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
CONTENT_DIR = BASE_DIR / "content"
VIDEOS_DIR = BASE_DIR / "videos"
MEMORIA_PATH = CONTENT_DIR / "memoria-aprendizado.json"


def _schema_padrao() -> dict[str, Any]:
    return {
        "versao": 7,
        "atualizado_em": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "global": {
            "total_avaliacoes": 0,
            "nota_media": 0.0,
            "hook_3s_medio": 0.0,
            "taxa_ouro_pct": 0.0,
            "motivos_contagem": {},
            "forbid_visuais_aprendidos": [],
            "parametros_otimos": {
                "rate_short": "+6%",
                "bloco1_palavras_min": 6,
                "bloco1_palavras_max": 8,
                "duracao_enigma_min_s": 18.0,
                "duracao_enigma_max_s": 24.5,
                "nivel_enigma_sugerido": "normal",
            },
        },
        "canais": {},
        "historico_avaliacoes": [],
    }


def carregar_memoria() -> dict[str, Any]:
    """Carrega o banco de memória de aprendizado com fallback resiliente."""
    if not MEMORIA_PATH.exists():
        return _schema_padrao()
    try:
        dados = json.loads(MEMORIA_PATH.read_text(encoding="utf-8-sig"))
        if not isinstance(dados, dict) or dados.get("versao") != 7:
            padrao = _schema_padrao()
            if isinstance(dados, dict):
                padrao["canais"] = dados.get("canais") or {}
                padrao["historico_avaliacoes"] = dados.get("historico_avaliacoes") or []
            return padrao
        return dados
    except Exception:
        return _schema_padrao()


def salvar_memoria(mem: dict[str, Any]) -> None:
    """Salva o arquivo de memória atomicamente para evitar corrupção por concorrência."""
    CONTENT_DIR.mkdir(parents=True, exist_ok=True)
    mem["atualizado_em"] = _dt.datetime.now(_dt.timezone.utc).isoformat()
    raw = json.dumps(mem, ensure_ascii=False, indent=2)
    with tempfile.NamedTemporaryFile("w", dir=str(CONTENT_DIR), delete=False, encoding="utf-8") as tf:
        tf.write(raw)
        tmp_name = tf.name
    try:
        shutil.move(tmp_name, str(MEMORIA_PATH))
    except Exception:
        # Fallback para Windows caso rename atômico falhe
        if Path(tmp_name).exists():
            MEMORIA_PATH.write_text(raw, encoding="utf-8")
            try:
                Path(tmp_name).unlink()
            except Exception:
                pass


def limpar_memoria() -> dict[str, Any]:
    """Reinicia o banco de memória mantendo o esquema V7."""
    mem = _schema_padrao()
    salvar_memoria(mem)
    return mem


def _recalcular_metricas(sub_lista: list[dict[str, Any]]) -> tuple[int, float, float, float]:
    """Calcula total, nota_media, hook_3s_medio e taxa_ouro_pct a partir de histórico."""
    if not sub_lista:
        return 0, 0.0, 0.0, 0.0
    tot = len(sub_lista)
    soma_nota = sum(float(x.get("nota_total") or 0.0) for x in sub_lista)
    soma_hook = sum(float(x.get("hook_3s") or 0.0) for x in sub_lista)
    qtd_ouro = sum(1 for x in sub_lista if str(x.get("status") or "").upper() == "OURO" or float(x.get("nota_total") or 0.0) >= 94.0)
    return tot, round(soma_nota / tot, 1), round(soma_hook / tot, 1), round((qtd_ouro / tot) * 100.0, 1)


def registrar_uso_enigma(canal_id: str, tema: str, enigma_info: dict[str, Any]) -> None:
    """Registra uso prévio de um enigma para anti-repetição imediata."""
    if os.environ.get("VIDEO_MAKER_APRENDIZADO", "1") == "0":
        return
    cid = (canal_id or "jhonatan-satiro").strip()
    mem = carregar_memoria()
    c_data = mem.setdefault("canais", {}).setdefault(
        cid,
        {
            "total_avaliacoes": 0,
            "nota_media": 0.0,
            "hook_3s_medio": 0.0,
            "taxa_ouro_pct": 0.0,
            "motivos_contagem": {},
            "forbid_visuais_aprendidos": [],
            "nivel_enigma_atual": "normal",
            "enigma_historico": [],
        },
    )
    hist_e = c_data.setdefault("enigma_historico", [])
    reg = {
        "ts": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "tema": tema,
        "tipo": enigma_info.get("enigma_tipo") or "auto",
        "posicao": enigma_info.get("enigma_pos") or "",
        "dificuldade": enigma_info.get("enigma_dificuldade") or "normal",
    }
    # Deduplica se já for o último
    if not (hist_e and hist_e[-1].get("posicao") == reg["posicao"] and hist_e[-1].get("tipo") == reg["tipo"]):
        hist_e.append(reg)
        if len(hist_e) > 30:
            c_data["enigma_historico"] = hist_e[-30:]
        salvar_memoria(mem)


def registrar_avaliacao(
    canal_id: str,
    tema: str,
    avaliacao: dict[str, Any],
    pasta: str = "",
    meta_extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Registra um boletim de avaliação e atualiza métricas e aprendizado contínuo."""
    if os.environ.get("VIDEO_MAKER_APRENDIZADO", "1") == "0":
        return carregar_memoria()

    cid = (canal_id or "jhonatan-satiro").strip()
    mem = carregar_memoria()

    nota_tot = float(avaliacao.get("nota_total") or 0.0)
    status = str(avaliacao.get("status") or ("OURO" if nota_tot >= 94.0 else "BOM"))
    det = avaliacao.get("detalhes") or {}
    hook_3s = float(det.get("hook_3s") or 0.0)
    metr = avaliacao.get("metricas_tecnicas") or {}
    dur_s = float(metr.get("duracao_s") or 0.0)
    b1_dur = float(metr.get("bloco1_dur_s") or 0.0)
    b1_pal = int(metr.get("bloco1_palavras") or 0)
    falhas = list(avaliacao.get("falhas_criticas") or [])
    motivos = list(avaliacao.get("motivos_ajuste") or [])

    m_extra = meta_extra or {}
    e_tipo = m_extra.get("enigma_tipo") or ""
    e_pos = m_extra.get("enigma_pos") or ""
    e_dif = m_extra.get("enigma_dificuldade") or ""

    # Se meta_extra não veio, tenta ler de controle.json da pasta
    if (not e_tipo or not e_pos) and pasta:
        try:
            ctrl_p = Path(pasta) / "controle.json"
            if ctrl_p.exists():
                c_json = json.loads(ctrl_p.read_text(encoding="utf-8-sig"))
                e_tipo = e_tipo or c_json.get("enigma_tipo") or ""
                e_pos = e_pos or c_json.get("enigma_pos") or ""
                e_dif = e_dif or c_json.get("enigma_dificuldade") or ""
        except Exception:
            pass

    item_hist = {
        "ts": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "canal_id": cid,
        "tema": tema,
        "pasta": pasta,
        "nota_total": nota_tot,
        "status": status,
        "hook_3s": hook_3s,
        "duracao_s": dur_s,
        "bloco1_dur_s": b1_dur,
        "bloco1_palavras": b1_pal,
        "falhas_criticas": falhas,
        "motivos_ajuste": motivos,
        "enigma_tipo": e_tipo,
        "enigma_pos": e_pos,
        "enigma_dificuldade": e_dif,
    }

    # Deduplicação por pasta no histórico global
    h_glob = mem.setdefault("historico_avaliacoes", [])
    idx_exist = -1
    if pasta:
        for idx, h in enumerate(h_glob):
            if h.get("pasta") == pasta:
                idx_exist = idx
                break
    if idx_exist >= 0:
        h_glob[idx_exist] = item_hist
    else:
        h_glob.append(item_hist)
    if len(h_glob) > 100:
        mem["historico_avaliacoes"] = h_glob[-100:]

    # Atualiza canal específico
    c_dict = mem.setdefault("canais", {}).setdefault(
        cid,
        {
            "total_avaliacoes": 0,
            "nota_media": 0.0,
            "hook_3s_medio": 0.0,
            "taxa_ouro_pct": 0.0,
            "motivos_contagem": {},
            "forbid_visuais_aprendidos": [],
            "nivel_enigma_atual": "normal",
            "enigma_historico": [],
        },
    )

    # Registro de enigma no canal
    if e_tipo or e_pos:
        e_hist = c_dict.setdefault("enigma_historico", [])
        e_reg = {
            "ts": item_hist["ts"],
            "tema": tema,
            "tipo": e_tipo,
            "posicao": e_pos,
            "dificuldade": e_dif,
            "nota": nota_tot,
        }
        # Substitui se mesma pasta/tema ou adiciona
        if not any(x.get("posicao") == e_pos and x.get("tipo") == e_tipo and x.get("tema") == tema for x in e_hist):
            e_hist.append(e_reg)
        if len(e_hist) > 30:
            c_dict["enigma_historico"] = e_hist[-30:]

    # Contabilização de motivos
    for m in motivos + falhas:
        m_limpo = re.sub(r"\(.*?\)", "", m).strip()
        if m_limpo:
            c_dict.setdefault("motivos_contagem", {})
            c_dict["motivos_contagem"][m_limpo] = c_dict["motivos_contagem"].get(m_limpo, 0) + 1
            mem["global"].setdefault("motivos_contagem", {})
            mem["global"]["motivos_contagem"][m_limpo] = mem["global"]["motivos_contagem"].get(m_limpo, 0) + 1

    # Aprendizado de bloqueios visuais (se detectou UI/branco/homônimo)
    tem_falha_ui = any("UI" in x or "white" in x.lower() or "subscribe" in x.lower() for x in falhas + motivos)
    if tem_falha_ui and pasta:
        try:
            plano_p = Path(pasta) / "plano_visual.json"
            if plano_p.exists():
                pl = json.loads(plano_p.read_text(encoding="utf-8-sig"))
                for c in pl.get("cenas") or []:
                    q = str(c.get("busca_visual") or "").lower()
                    for token in q.split():
                        if token in ("subscribe", "button", "screen", "website", "player", "vscode", "template"):
                            if token not in mem["global"]["forbid_visuais_aprendidos"]:
                                mem["global"]["forbid_visuais_aprendidos"].append(token)
                            if token not in c_dict["forbid_visuais_aprendidos"]:
                                c_dict["forbid_visuais_aprendidos"].append(token)
        except Exception:
            pass

    # Recalcula médias do canal
    h_canal = [x for x in mem["historico_avaliacoes"] if x.get("canal_id") == cid]
    tot_c, nm_c, hk_c, ouro_c = _recalcular_metricas(h_canal)
    c_dict["total_avaliacoes"] = tot_c
    c_dict["nota_media"] = nm_c
    c_dict["hook_3s_medio"] = hk_c
    c_dict["taxa_ouro_pct"] = ouro_c

    # Progride nível do enigma do canal:
    total_e = len(c_dict.get("enigma_historico") or [])
    ultimas_notas = [x.get("nota_total", 0.0) for x in h_canal[-3:] if x.get("nota_total")]
    altas_notas = len(ultimas_notas) >= 2 and all(n >= 93.0 for n in ultimas_notas)

    if total_e >= 6 or (altas_notas and total_e >= 4):
        c_dict["nivel_enigma_atual"] = "impossivel"
    elif total_e >= 3 or (altas_notas and total_e >= 2):
        c_dict["nivel_enigma_atual"] = "extremo"
    elif total_e >= 1 or altas_notas:
        c_dict["nivel_enigma_atual"] = "dificil"
    else:
        c_dict["nivel_enigma_atual"] = "normal"

    # Recalcula médias globais
    tot_g, nm_g, hk_g, ouro_g = _recalcular_metricas(mem["historico_avaliacoes"])
    mem["global"]["total_avaliacoes"] = tot_g
    mem["global"]["nota_media"] = nm_g
    mem["global"]["hook_3s_medio"] = hk_g
    mem["global"]["taxa_ouro_pct"] = ouro_g
    mem["global"]["parametros_otimos"]["nivel_enigma_sugerido"] = c_dict["nivel_enigma_atual"]

    # Calibração fina de parâmetros ótimos
    ultimos_h = mem["historico_avaliacoes"][-5:]
    if sum(1 for x in ultimos_h if float(x.get("bloco1_dur_s") or 0.0) > 2.65) >= 2:
        mem["global"]["parametros_otimos"]["bloco1_palavras_max"] = 8
        mem["global"]["parametros_otimos"]["rate_short"] = "+7%"
    if sum(1 for x in ultimos_h if 0 < float(x.get("duracao_s") or 0.0) < 17.8) >= 2:
        mem["global"]["parametros_otimos"]["duracao_enigma_min_s"] = 18.5

    salvar_memoria(mem)
    return mem


def obter_diretivas_aprendizado(canal_id: str = "", formato: str = "short") -> str:
    """Gera diretivas concisas para alimentar o gerador de roteiro com lições aprendidas."""
    if os.environ.get("VIDEO_MAKER_APRENDIZADO", "1") == "0":
        return ""
    mem = carregar_memoria()
    cid = (canal_id or "jhonatan-satiro").strip()
    c_dict = mem.get("canais", {}).get(cid) or {}
    p_opt = mem.get("global", {}).get("parametros_otimos") or {}

    b1_max = p_opt.get("bloco1_palavras_max", 8)
    rate_sug = p_opt.get("rate_short", "+6%")
    dif_sug = c_dict.get("nivel_enigma_atual") or p_opt.get("nivel_enigma_sugerido", "dificil")

    linhas = [
        f"\n[MEMÓRIA DE QUALIDADE APRENDIDA V7 - CANAL: {cid}]",
        f"- Bloco 1 (Gancho Zero): limite rigoroso de 6 a {b1_max} palavras corridas para duração < 2.5s (rate {rate_sug}).",
    ]
    if formato == "short":
        linhas.append("- Duração ideal comprovada: 18.0s a 24.0s (total de 66 a 82 palavras nos 5 blocos).")
        linhas.append(f"- Complexidade do enigma visual ativa: nível '{dif_sug}' (percepção de alta exigência).")
        linhas.append("- Fechamento: gancho do próximo episódio amanhã + indução semântica sem repetir fala inicial.")
    else:
        linhas.append("- Retenção de longo: manter ganchos Zeigarnik a cada 25s e evitar encerramentos lentos.")
    return "\n".join(linhas) + "\n"


def obter_forbid_aprendidos(canal_id: str = "") -> list[str]:
    """Retorna lista consolidada de termos proibidos aprendidos contra contaminação visual."""
    mem = carregar_memoria()
    cid = (canal_id or "jhonatan-satiro").strip()
    c_forbid = mem.get("canais", {}).get(cid, {}).get("forbid_visuais_aprendidos") or []
    g_forbid = mem.get("global", {}).get("forbid_visuais_aprendidos") or []
    return list(dict.fromkeys(g_forbid + c_forbid))


def obter_contexto_enigma(canal_id: str = "") -> dict[str, Any]:
    """Retorna dados de enigmas recentes para garantir anti-repetição e escalonamento."""
    mem = carregar_memoria()
    cid = (canal_id or "jhonatan-satiro").strip()
    c_dict = mem.get("canais", {}).get(cid) or {}
    hist_e = c_dict.get("enigma_historico") or []
    tipos_rec = [x.get("tipo") for x in reversed(hist_e) if x.get("tipo")]
    pos_rec = [x.get("posicao") for x in reversed(hist_e) if x.get("posicao")]

    dif_sug = c_dict.get("nivel_enigma_atual") or "normal"
    return {
        "tipos_recentes": list(dict.fromkeys(tipos_rec))[:6],
        "posicoes_recentes": list(dict.fromkeys(pos_rec))[:8],
        "dificuldade_sugerida": dif_sug,
        "total_enigmas": len(hist_e),
    }


def sincronizar_avaliacoes_disco(videos_dir: Path | str | None = None) -> dict[str, Any]:
    """Varre todas as pastas de vídeos procurando `avaliacao_qualidade.json` e popula a memória."""
    v_dir = Path(videos_dir) if videos_dir else VIDEOS_DIR
    if not v_dir.exists():
        return {"importados": 0, "total_memoria": 0}

    importados = 0
    for av_p in sorted(v_dir.rglob("avaliacao_qualidade.json")):
        pasta = av_p.parent
        try:
            av_data = json.loads(av_p.read_text(encoding="utf-8-sig"))
            if not isinstance(av_data, dict) or not av_data.get("nota_total"):
                continue

            # Descobre canal e tema
            cid = "jhonatan-satiro"
            tema = pasta.name
            rel_parts = pasta.relative_to(v_dir).parts
            if len(rel_parts) > 1 and rel_parts[0] in ("jhonatansatiro1", "jhonatan-diaadia", "spot-the-glitch", "constelacao-sistemica-terapia", "drama-shorts-play"):
                cid = rel_parts[0]
                tema = rel_parts[1]
            elif len(rel_parts) > 0:
                tema = rel_parts[0]

            meta_p = pasta / "youtube-metadata.json"
            if meta_p.exists():
                try:
                    m_data = json.loads(meta_p.read_text(encoding="utf-8-sig"))
                    tema = m_data.get("title") or m_data.get("titulo") or tema
                except Exception:
                    pass

            registrar_avaliacao(cid, str(tema), av_data, pasta=str(pasta))
            importados += 1
        except Exception:
            continue

    mem_atual = carregar_memoria()
    return {"importados": importados, "total_memoria": len(mem_atual.get("historico_avaliacoes") or [])}


def resumo_painel_aprendizado(canal_id: str = "") -> dict[str, Any]:
    """Retorna dados consolidados para alimentar o painel visual na interface gráfica GUI."""
    mem = carregar_memoria()
    cid = (canal_id or "jhonatan-satiro").strip()
    c_dict = mem.get("canais", {}).get(cid) or {}
    g_dict = mem.get("global") or {}

    tot = c_dict.get("total_avaliacoes", g_dict.get("total_avaliacoes", 0))
    nota_m = c_dict.get("nota_media", g_dict.get("nota_media", 0.0))
    hk_m = c_dict.get("hook_3s_medio", g_dict.get("hook_3s_medio", 0.0))
    ouro_pct = c_dict.get("taxa_ouro_pct", g_dict.get("taxa_ouro_pct", 0.0))
    nivel_e = c_dict.get("nivel_enigma_atual", "normal")

    motivos_top = sorted(
        (c_dict.get("motivos_contagem") or g_dict.get("motivos_contagem") or {}).items(),
        key=lambda kv: kv[1],
        reverse=True,
    )[:5]

    hist_recente = [x for x in reversed(mem.get("historico_avaliacoes") or []) if not cid or x.get("canal_id") == cid][:15]

    return {
        "canal_id": cid,
        "total_avaliacoes": tot,
        "nota_media": nota_m,
        "hook_3s_medio": hk_m,
        "taxa_ouro_pct": ouro_pct,
        "nivel_enigma_atual": nivel_e,
        "diretivas_ativas": obter_diretivas_aprendizado(cid, formato="short").strip(),
        "forbid_aprendidos": obter_forbid_aprendidos(cid),
        "enigmas_recentes": (c_dict.get("enigma_historico") or [])[-10:],
        "historico_recente": hist_recente,
        "motivos_top": motivos_top,
    }


if __name__ == "__main__":
    print("> [aprendizado_continuo] Sincronizando avaliações existentes no disco...")
    res = sincronizar_avaliacoes_disco()
    print(f"> [aprendizado_continuo] Sincronização concluída: {res['importados']} importadas, total {res['total_memoria']}")
    resumo = resumo_painel_aprendizado("jhonatansatiro1")
    print(f"> [aprendizado_continuo] Nota Média: {resumo['nota_media']} | Hook 3s: {resumo['hook_3s_medio']} | Ouro: {resumo['taxa_ouro_pct']}% | Nível: {resumo['nivel_enigma_atual']}")
