#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==============================================================================
   RODADA MULTI-CANAIS: RADAR TOP 1 + 1 SHORT + PUBLICAÇÃO EM CADA CANAL
==============================================================================
Percorre automaticamente todos os canais configurados em content/canais.json:
  1. Carrega o perfil completo do canal (nicho, país, idioma, voz, local, IA, OAuth)
  2. Executa o Radar de Temas (YouTube, Google Trends, Reddit, X + Free Claude)
  3. Escolhe o TOP 1 inédito (ignorando temas já publicados naquele canal)
  4. Gera 1 único Short vertical 9:16 seguindo o pipeline aprovado (shorts_maker.py)
  5. Publica imediatamente no canal correspondente (se --publish) e avança ao próximo
==============================================================================
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ROOT_DIR = Path(__file__).resolve().parent.parent
ROBOTS_DIR = ROOT_DIR / "robots"
CONTENT_DIR = ROOT_DIR / "content"
PYTHON = sys.executable.replace("pythonw.exe", "python.exe")

if str(ROBOTS_DIR) not in sys.path:
    sys.path.insert(0, str(ROBOTS_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import canais as CANAIS  # type: ignore
import radar_temas as RADAR  # type: ignore


def _norm_chave(txt: str) -> str:
    s = unicodedata.normalize("NFKD", str(txt or "")).encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", "", s)


def _carregar_historico_canal(cid: str) -> set[str]:
    hist_path = CONTENT_DIR / "historico-temas.json"
    chaves: set[str] = set()
    if not hist_path.exists():
        return chaves
    try:
        dados = json.loads(hist_path.read_text(encoding="utf-8"))
        if isinstance(dados, list):
            for it in dados:
                if str(it.get("canal_id") or "").strip() == cid:
                    for campo in ("tema", "titulo"):
                        c = _norm_chave(it.get(campo) or "")
                        if len(c) >= 6:
                            chaves.add(c)
    except Exception:
        pass
    return chaves


def _escolher_top1_inedito(temas: list[dict], usados: set[str]) -> dict | None:
    if not temas:
        return None
    for t in temas:
        nome = str(t.get("tema") or "").strip()
        if not nome:
            continue
        ck = _norm_chave(nome)
        if ck and not any((ck in u or u in ck) for u in usados if len(u) >= 6):
            return t
    return temas[0]


def _ler_ultimo_upload() -> dict:
    for p in (CONTENT_DIR / "ultimo-upload.json", CONTENT_DIR / "youtube-publicado.json"):
        if p.exists():
            try:
                return json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                pass
    return {}


def executar_rodada(
    canais_ids: list[str] | None = None,
    publicar: bool = True,
    privacy: str = "public",
    usar_avatar: bool | None = None,
) -> list[dict]:
    try:
        from robots.hw_accel import TravaEnergiaWindows
    except ImportError:
        try:
            from hw_accel import TravaEnergiaWindows  # type: ignore
        except ImportError:
            TravaEnergiaWindows = None

    _trava_rodada = TravaEnergiaWindows() if TravaEnergiaWindows is not None else None
    if _trava_rodada is not None:
        _trava_rodada.__enter__()

    try:
        return _executar_rodada_core(
            canais_ids=canais_ids,
            publicar=publicar,
            privacy=privacy,
            usar_avatar=usar_avatar,
        )
    finally:
        if _trava_rodada is not None:
            try:
                _trava_rodada.__exit__(None, None, None)
            except Exception:
                pass


def _executar_rodada_core(
    canais_ids: list[str] | None = None,
    publicar: bool = True,
    privacy: str = "public",
    usar_avatar: bool | None = None,
) -> list[dict]:
    reg = CANAIS.carregar_registro()
    todos_ids = list((reg.get("canais") or {}).keys())
    if canais_ids:
        alvo_ids = [c for c in canais_ids if c in todos_ids]
    else:
        alvo_ids = todos_ids

    if not alvo_ids:
        print("> [rodada-canais] ❌ Nenhum canal configurado em content/canais.json.", flush=True)
        return []

    print("\n" + "=" * 74, flush=True)
    print(f"   ⚡ RODADA MULTI-CANAIS: {len(alvo_ids)} CANAL(IS) | 1 SHORT TOP 1 POR CANAL", flush=True)
    print(f"   Canais: {', '.join(alvo_ids)}", flush=True)
    print(f"   Publicação: {'SIM (' + privacy.upper() + ')' if publicar else 'NÃO (somente gerar)'}", flush=True)
    print("=" * 74 + "\n", flush=True)

    resultados: list[dict] = []
    total = len(alvo_ids)

    for idx, cid in enumerate(alvo_ids, start=1):
        ch = CANAIS.obter_canal(cid) or {}
        handle = str(ch.get("handle") or f"@{cid}")
        idioma = str(ch.get("idioma") or "pt-BR")
        pais = str(ch.get("pais") or "BR")
        nicho = str(ch.get("nicho") or "")
        av_flag = "--usar-avatar" if (ch.get("usar_avatar", True) if usar_avatar is None else usar_avatar) else "--sem-avatar"

        pct_base = int(((idx - 1) / float(max(1, total))) * 100)
        print(f"PROGRESSO: {max(2, pct_base)} | Canal {idx}/{total}: {handle} ({idioma}/{pais}) — Radar em alta", flush=True)
        print("\n" + "=" * 74, flush=True)
        print(f"   🎯 [{idx}/{total}] CANAL: {ch.get('nome', cid)} ({handle})", flush=True)
        print(f"   Idioma: {idioma} | País: {pais} | Nicho: {nicho}", flush=True)
        print("=" * 74, flush=True)

        # 1. Aplica 100% do ambiente do canal (idioma, voz, país, tokens, pasta, avatar)
        CANAIS.aplicar_env_canal(cid, idioma_override=idioma)
        os.environ["VIDEO_MAKER_CHANNEL"] = cid
        os.environ["VIDEO_MAKER_LANG"] = idioma
        os.environ["YOUTUBE_PRIVACY"] = privacy

        # 2. Roda o Radar de Temas específico do canal (YouTube + Google Trends + Reddit + X + Free Claude)
        top1 = None
        try:
            res_radar = RADAR.buscar_temas(canal_id=cid, quantidade=10)
            temas_radar = res_radar.get("temas") or []
            cf = res_radar.get("contagem_fontes") or {}
            print(
                f"> [rodada-canais] Radar {handle}: {len(temas_radar)} tema(s) "
                f"(YT={cf.get('youtube', 0)} | GT={cf.get('google_trends', 0)} | RD={cf.get('reddit', 0)} | X={cf.get('x', 0)})",
                flush=True,
            )
            usados = _carregar_historico_canal(cid)
            top1 = _escolher_top1_inedito(temas_radar, usados)
        except Exception as err_r:
            print(f"> [rodada-canais] ⚠️ Erro no Radar para {handle}: {err_r}", flush=True)

        if not top1 or not str(top1.get("tema") or "").strip():
            # Fallback para temas_foco do próprio canal caso o radar oscile
            focos = ch.get("temas_foco") or []
            tema_fb = str(focos[0]).strip() if focos else ""
            if not tema_fb:
                print(f"> [rodada-canais] ❌ Sem tema disponível para {handle}; avançando para o próximo canal.", flush=True)
                resultados.append({"canal_id": cid, "handle": handle, "idioma": idioma, "pais": pais, "status": "sem_tema", "tema": "", "url": ""})
                continue
            top1 = {"tema": tema_fb, "gancho": "", "angulo": "", "fonte": "temas_foco"}

        tema = str(top1.get("tema") or "").strip()
        gancho = str(top1.get("gancho") or "").strip()
        angulo = str(top1.get("angulo") or "").strip()
        desc_extra = " — ".join(p for p in (gancho, angulo) if p)[:260]
        print(f"> [rodada-canais] 🏆 TOP 1 selecionado para {handle}: '{tema}' (fonte: {top1.get('fonte', 'radar')})", flush=True)
        if desc_extra:
            print(f"> [rodada-canais]    Ângulo/Gancho: {desc_extra}", flush=True)

        # Limpa recibos antigos antes da execução deste canal
        for old_r in (CONTENT_DIR / "ultimo-upload.json", CONTENT_DIR / "youtube-publicado.json", CONTENT_DIR / "ultimo-erro-upload.json"):
            old_r.unlink(missing_ok=True)

        # 3. Gera (e publica se --publish) 1 único Short pelo pipeline aprovado shorts_maker.py
        cmd = [
            PYTHON,
            str(ROBOTS_DIR / "shorts_maker.py"),
            "--term", tema,
            "--channel", cid,
            "--lang", idioma,
            "--forcar",
            av_flag,
        ]
        if publicar:
            cmd += ["--privacy", privacy]
        else:
            cmd += ["--no-publish"]
        if desc_extra:
            cmd += ["--descricao", desc_extra]

        env_sub = {**os.environ, "VIDEO_MAKER_CHANNEL": cid, "VIDEO_MAKER_LANG": idioma, "YOUTUBE_PRIVACY": privacy}
        print(f"> [rodada-canais] 🎬 Iniciando Short para {handle} ({idioma}/{pais})...", flush=True)
        proc = subprocess.run(cmd, cwd=ROOT_DIR, env=env_sub)
        if proc.returncode != 0:
            _nao_retentar = False
            _err_f_chk = CONTENT_DIR / "ultimo-erro-upload.json"
            if _err_f_chk.exists():
                try:
                    _ed_chk = json.loads(_err_f_chk.read_text(encoding="utf-8"))
                    if str(_ed_chk.get("tipo") or "") in ("cota_excedida", "auth_expirada"):
                        _nao_retentar = True
                except Exception:
                    pass
            if not _nao_retentar:
                print(f"> [rodada-canais] ⚠️ 1ª tentativa falhou em {handle} (código {proc.returncode}); retentando 1x...", flush=True)
                proc = subprocess.run(cmd, cwd=ROOT_DIR, env=env_sub)

        url_pub = ""
        status_item = "erro"
        if proc.returncode == 0:
            if publicar:
                rec = _ler_ultimo_upload()
                url_pub = str(rec.get("url") or (f"https://youtu.be/{rec['videoId']}" if rec.get("videoId") else ""))
                status_item = "publicado" if url_pub else "gerado_sem_url"
            else:
                status_item = "gerado"
        else:
            err_f = CONTENT_DIR / "ultimo-erro-upload.json"
            if err_f.exists():
                try:
                    ed = json.loads(err_f.read_text(encoding="utf-8"))
                    status_item = str(ed.get("tipo") or "erro")
                except Exception:
                    pass

        item_res = {
            "canal_id": cid,
            "handle": handle,
            "idioma": idioma,
            "pais": pais,
            "tema": tema,
            "status": status_item,
            "url": url_pub,
            "concluidoEm": dt.datetime.now().isoformat(),
        }
        resultados.append(item_res)
        print(f"> [rodada-canais] {'✅' if status_item in ('publicado', 'gerado') else '❌'} {handle} -> {status_item} {url_pub}", flush=True)

    resumo = {
        "tipo": "rodada_shorts_canais",
        "executadoEm": dt.datetime.now().isoformat(),
        "publicar": publicar,
        "privacy": privacy,
        "resultados": resultados,
    }
    (CONTENT_DIR / "rodada-canais-ultima.json").write_text(
        json.dumps(resumo, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print("\n" + "=" * 74, flush=True)
    print("   🏁 RESUMO DA RODADA MULTI-CANAIS", flush=True)
    print("=" * 74, flush=True)
    for r in resultados:
        icone = "✅" if r["status"] in ("publicado", "gerado") else "❌"
        print(f"   {icone} {r['handle']} ({r['idioma']}/{r['pais']}) | {r['status']} | {r['tema']} | {r['url']}", flush=True)
    print("=" * 74 + "\n", flush=True)
    return resultados


def main():
    ap = argparse.ArgumentParser(description="Rodada automática: Radar TOP 1 + 1 Short + Publicação em cada canal configurado")
    ap.add_argument("--channels", default="", help="Lista opcional de IDs separados por vírgula (vazio = todos os canais)")
    ap.add_argument("--publish", action="store_true", help="Publica automaticamente cada Short no YouTube")
    ap.add_argument("--no-publish", action="store_true", help="Apenas gera os Shorts sem publicar")
    ap.add_argument("--privacy", default="public", choices=["public", "unlisted", "private"], help="Visibilidade no YouTube (padrão: public)")
    ap.add_argument("--usar-avatar", action="store_true", help="Força avatar em todos os canais")
    ap.add_argument("--sem-avatar", action="store_true", help="Desliga avatar em todos os canais")
    args = ap.parse_args()

    cids = [c.strip() for c in args.channels.split(",") if c.strip() and c.strip() != "drama-shorts-play"] if args.channels else None
    publicar = False if args.no_publish else True
    if args.publish:
        publicar = True
    usar_av = True if args.usar_avatar else (False if args.sem_avatar else None)

    res = executar_rodada(canais_ids=cids, publicar=publicar, privacy=args.privacy, usar_avatar=usar_av)
    if not res or all(r["status"] not in ("publicado", "gerado") for r in res):
        sys.exit(1)


if __name__ == "__main__":
    main()
