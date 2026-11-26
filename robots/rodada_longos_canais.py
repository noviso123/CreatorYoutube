#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==============================================================================
   RODADA MULTI-CANAIS: RADAR TOP 1 + 1 VÍDEO LONGO (16:9) + PUBLICAÇÃO
==============================================================================
Percorre automaticamente todos os canais configurados em content/canais.json:
  1. Carrega o perfil completo do canal (nicho, país, idioma, voz, local, IA, OAuth)
  2. Executa o Radar de Temas (YouTube, Google Trends, Reddit, X + Free Claude)
  3. Escolhe o TOP 1 inédito (ignorando temas já publicados naquele canal)
  4. Gera 1 único Vídeo Longo 16:9 (15–40 min, ideal ~20 min) via gerar_video.py
  5. Publica imediatamente no canal correspondente (se --publish) ANTES de seguir
     para o próximo canal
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
VIDEOS_DIR = ROOT_DIR / "videos"
PYTHON = sys.executable.replace("pythonw.exe", "python.exe")

if str(ROBOTS_DIR) not in sys.path:
    sys.path.insert(0, str(ROBOTS_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import canais as CANAIS  # type: ignore
import radar_temas as RADAR  # type: ignore


def _slugify(txt: str) -> str:
    s = unicodedata.normalize("NFKD", str(txt or "")).encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-") or "sem-tema"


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


def _ler_json(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    except Exception:
        return {}


def _publicar_longo(vl_dir: Path, cid: str, idioma: str, privacy: str) -> tuple[str, str]:
    mp4 = vl_dir / "output.mp4"
    if not mp4.exists() or mp4.stat().st_size < 200_000:
        return "", "sem_arquivo"

    for old_r in (
        vl_dir / "youtube-publicado.json",
        vl_dir / "ultimo-upload.json",
        vl_dir / "ultimo-erro-upload.json",
        CONTENT_DIR / "ultimo-upload.json",
        CONTENT_DIR / "youtube-publicado.json",
        CONTENT_DIR / "ultimo-erro-upload.json",
    ):
        old_r.unlink(missing_ok=True)

    tok_pub = str(CANAIS.caminho_tokens(cid)) if hasattr(CANAIS, "caminho_tokens") else ""
    cmd = [
        "node",
        str(ROOT_DIR / "publicar_ultimo_video.js"),
        "--dir", str(vl_dir),
        "--file", str(mp4),
        "--privacy", privacy,
        "--channel", cid,
    ]
    if tok_pub:
        cmd += ["--tokens", tok_pub]

    env_pub = {
        **os.environ,
        "VM_EXEC_DIR": str(vl_dir),
        "VIDEO_MAKER_CHANNEL": cid,
        "VIDEO_MAKER_LANG": idioma,
        "YOUTUBE_PRIVACY": privacy,
        "PUBLICAR_COM_POUCO_MATERIAL": "1",
    }
    if tok_pub:
        env_pub["VIDEO_MAKER_TOKENS"] = tok_pub

    res = subprocess.run(cmd, cwd=ROOT_DIR, env=env_pub)
    if res.returncode != 0:
        err_info = _ler_json(vl_dir / "ultimo-erro-upload.json") or _ler_json(CONTENT_DIR / "ultimo-erro-upload.json")
        return "", str(err_info.get("tipo") or "erro_upload")

    rec = _ler_json(vl_dir / "youtube-publicado.json")
    if not rec.get("videoId"):
        rec = _ler_json(CONTENT_DIR / "ultimo-upload.json")
    if not rec.get("videoId"):
        rec = _ler_json(CONTENT_DIR / "youtube-publicado.json")
    url = str(rec.get("url") or (f"https://youtu.be/{rec['videoId']}" if rec.get("videoId") else ""))
    return (url, "") if url else ("", "sem_recibo")


def executar_rodada_longos(
    canais_ids: list[str] | None = None,
    publicar: bool = True,
    privacy: str = "public",
    usar_avatar: bool | None = None,
    cenas: int = 48,
) -> list[dict]:
    reg = CANAIS.carregar_registro()
    todos_ids = list((reg.get("canais") or {}).keys())
    alvo_ids = [c for c in canais_ids if c in todos_ids] if canais_ids else todos_ids

    if not alvo_ids:
        print("> [rodada-longos] ❌ Nenhum canal configurado em content/canais.json.", flush=True)
        return []

    print("\n" + "=" * 74, flush=True)
    print(f"   🎬 RODADA MULTI-CANAIS: {len(alvo_ids)} CANAL(IS) | 1 VÍDEO LONGO TOP 1 POR CANAL", flush=True)
    print(f"   Canais: {', '.join(alvo_ids)}", flush=True)
    print(f"   Publicação imediata 1 a 1: {'SIM (' + privacy.upper() + ')' if publicar else 'NÃO (somente gerar)'}", flush=True)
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

        # 1. Aplica 100% do perfil do canal (idioma, voz, país, tokens, pasta, avatar)
        CANAIS.aplicar_env_canal(cid, idioma_override=idioma)
        os.environ["VIDEO_MAKER_CHANNEL"] = cid
        os.environ["VIDEO_MAKER_LANG"] = idioma
        os.environ["YOUTUBE_PRIVACY"] = privacy

        # 2. Radar de Temas específico do canal
        top1 = None
        try:
            res_radar = RADAR.buscar_temas(canal_id=cid, quantidade=10)
            temas_radar = res_radar.get("temas") or []
            cf = res_radar.get("contagem_fontes") or {}
            print(
                f"> [rodada-longos] Radar {handle}: {len(temas_radar)} tema(s) "
                f"(YT={cf.get('youtube', 0)} | GT={cf.get('google_trends', 0)} | RD={cf.get('reddit', 0)} | X={cf.get('x', 0)})",
                flush=True,
            )
            usados = _carregar_historico_canal(cid)
            top1 = _escolher_top1_inedito(temas_radar, usados)
        except Exception as err_r:
            print(f"> [rodada-longos] ⚠️ Erro no Radar para {handle}: {err_r}", flush=True)

        if not top1 or not str(top1.get("tema") or "").strip():
            focos = ch.get("temas_foco") or []
            tema_fb = str(focos[0]).strip() if focos else ""
            if not tema_fb:
                print(f"> [rodada-longos] ❌ Sem tema disponível para {handle}; avançando.", flush=True)
                resultados.append({"canal_id": cid, "handle": handle, "idioma": idioma, "pais": pais, "status": "sem_tema", "tema": "", "url": ""})
                continue
            top1 = {"tema": tema_fb, "gancho": "", "angulo": "", "fonte": "temas_foco"}

        tema = str(top1.get("tema") or "").strip()
        gancho = str(top1.get("gancho") or "").strip()
        angulo = str(top1.get("angulo") or "").strip()
        desc_extra = " — ".join(p for p in (gancho, angulo) if p)[:280]
        print(f"> [rodada-longos] 🏆 TOP 1 selecionado para {handle}: '{tema}' (fonte: {top1.get('fonte', 'radar')})", flush=True)
        if desc_extra:
            print(f"> [rodada-longos]    Ângulo/Gancho: {desc_extra}", flush=True)

        # Pasta exclusiva do Vídeo Longo deste canal
        videos_base = Path(os.environ["VIDEO_MAKER_VIDEOS_DIR"]) if os.environ.get("VIDEO_MAKER_VIDEOS_DIR") else VIDEOS_DIR
        slug = _slugify(tema)
        if idioma != "pt-BR":
            slug = f"{slug}_{_slugify(idioma)}"
        vl_dir = videos_base / slug / "video_longo"
        vl_dir.mkdir(parents=True, exist_ok=True)

        # 3. Gera o Vídeo Longo 16:9
        cmd_gen = [
            PYTHON,
            str(ROBOTS_DIR / "gerar_video.py"),
            "--term", tema,
            "--prefix", "",
            "--lang", idioma,
            "--cenas", str(cenas),
            "--output-dir", str(vl_dir),
            av_flag,
        ]
        if desc_extra:
            cmd_gen += ["--descricao", desc_extra]

        env_gen = {
            **os.environ,
            "SKIP_YOUTUBE_UPLOAD": "1",
            "VM_EXEC_DIR": str(vl_dir),
            "VIDEO_MAKER_CHANNEL": cid,
            "VIDEO_MAKER_LANG": idioma,
            "YOUTUBE_PRIVACY": privacy,
        }
        print(f"> [rodada-longos] 🎬 Gerando Vídeo Longo 16:9 para {handle} ({idioma}/{pais})...", flush=True)
        proc = subprocess.run(cmd_gen, cwd=ROOT_DIR, env=env_gen)
        saida_mp4 = vl_dir / "output.mp4"
        if proc.returncode != 0 and (not saida_mp4.exists() or saida_mp4.stat().st_size < 200_000):
            print(f"> [rodada-longos] ⚠️ 1ª tentativa falhou em {handle} (código {proc.returncode}); retentando 1x...", flush=True)
            proc = subprocess.run(cmd_gen, cwd=ROOT_DIR, env=env_gen)

        url_pub = ""
        status_item = "erro"
        if saida_mp4.exists() and saida_mp4.stat().st_size >= 200_000:
            if publicar:
                print(f"> [rodada-longos] 🚀 Publicando Vídeo Longo de {handle} ANTES de ir para o próximo canal...", flush=True)
                url_pub, err_up = _publicar_longo(vl_dir, cid, idioma, privacy)
                if not url_pub and err_up not in ("cota_excedida", "auth_expirada", "sem_arquivo"):
                    print(f"> [rodada-longos] ↻ Retentando upload de {handle}...", flush=True)
                    url_pub, err_up = _publicar_longo(vl_dir, cid, idioma, privacy)
                status_item = "publicado" if url_pub else (err_up or "erro_upload")
            else:
                status_item = "gerado"
        else:
            status_item = "erro_geracao"

        item_res = {
            "canal_id": cid,
            "handle": handle,
            "idioma": idioma,
            "pais": pais,
            "tema": tema,
            "pasta": str(vl_dir),
            "status": status_item,
            "url": url_pub,
            "concluidoEm": dt.datetime.now().isoformat(),
        }
        resultados.append(item_res)
        print(f"> [rodada-longos] {'✅' if status_item in ('publicado', 'gerado') else '❌'} {handle} -> {status_item} {url_pub}", flush=True)

        # Salva progresso parcial após cada canal concluído
        (CONTENT_DIR / "rodada-longos-ultima.json").write_text(
            json.dumps(
                {
                    "tipo": "rodada_longos_canais",
                    "executadoEm": dt.datetime.now().isoformat(),
                    "publicar": publicar,
                    "privacy": privacy,
                    "resultados": resultados,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

    print("\n" + "=" * 74, flush=True)
    print("   🏁 RESUMO DA RODADA MULTI-CANAIS (VÍDEOS LONGOS)", flush=True)
    print("=" * 74, flush=True)
    for r in resultados:
        icone = "✅" if r["status"] in ("publicado", "gerado") else "❌"
        print(f"   {icone} {r['handle']} ({r['idioma']}/{r['pais']}) | {r['status']} | {r['tema']} | {r['url']}", flush=True)
    print("=" * 74 + "\n", flush=True)
    return resultados


def main():
    ap = argparse.ArgumentParser(description="Rodada automática: Radar TOP 1 + 1 Vídeo Longo 16:9 + Publicação em cada canal")
    ap.add_argument("--channels", default="", help="Lista opcional de IDs separados por vírgula (vazio = todos os canais)")
    ap.add_argument("--publish", action="store_true", help="Publica automaticamente cada Vídeo Longo assim que conclui")
    ap.add_argument("--no-publish", action="store_true", help="Apenas gera os Vídeos Longos sem publicar")
    ap.add_argument("--privacy", default="public", choices=["public", "unlisted", "private"], help="Visibilidade no YouTube (padrão: public)")
    ap.add_argument("--cenas", type=int, default=48, help="Quantidade alvo de cenas (~20 min ideal)")
    ap.add_argument("--usar-avatar", action="store_true", help="Força avatar em todos os canais")
    ap.add_argument("--sem-avatar", action="store_true", help="Desliga avatar em todos os canais")
    args = ap.parse_args()

    cids = [c.strip() for c in args.channels.split(",") if c.strip() and c.strip() != "drama-shorts-play"] if args.channels else None
    publicar = False if args.no_publish else True
    if args.publish:
        publicar = True
    usar_av = True if args.usar_avatar else (False if args.sem_avatar else None)

    res = executar_rodada_longos(
        canais_ids=cids,
        publicar=publicar,
        privacy=args.privacy,
        usar_avatar=usar_av,
        cenas=args.cenas,
    )
    if not res or all(r["status"] not in ("publicado", "gerado") for r in res):
        sys.exit(1)


if __name__ == "__main__":
    main()
