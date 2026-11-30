"""Pipeline único e direto de geração de Vídeo Longo (16:9).

Etapas (linha direta, sem fallbacks, sem revisores, sem aprendizado, sem orquestradores):
  1. Roteiro via Free Claude (ou roteiro manual 100% fiel via --text-file) -> content/content.json
  2. Coleta enxuta de imagens via DuckDuckGo Images (materiais.py / free_engine.py)
  3. Conversão, cards, thumbnail e renderização 16:9 (free_engine.py — layout preservado)
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
ROBOTS_DIR = Path(__file__).resolve().parent
CONTENT_DIR = ROOT_DIR / "content"

if str(ROBOTS_DIR) not in sys.path:
    sys.path.insert(0, str(ROBOTS_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def main():
    ap = argparse.ArgumentParser(description="Gerador direto de Vídeo Longo (Free Claude + DuckDuckGo + Free Engine)")
    ap.add_argument("--term", required=True, help="Tema do vídeo")
    ap.add_argument("--prefix", default="", help="Prefixo/enfoque do vídeo (vazio = automático no idioma do canal)")
    ap.add_argument("--lang", default=os.environ.get("VIDEO_MAKER_LANG", ""), help="Idioma (ex: pt-BR, en-US, de-AT, de-DE)")
    ap.add_argument("--cenas", type=int, default=80, help="Quantidade-alvo de cenas para a faixa obrigatória de 31–46 min")
    ap.add_argument("--text-file", default="", help="Arquivo de roteiro manual do usuário")
    ap.add_argument("--descricao", default="", help="Contexto adicional do usuário")
    ap.add_argument("--sem-avatar", action="store_true", help="Desliga avatar (modo dark/faceless)")
    ap.add_argument("--usar-avatar", "--com-avatar", dest="usar_avatar", action="store_true", help="Ativa avatar")
    ap.add_argument("--output-dir", default="", help="Pasta de saída exclusiva")
    ap.add_argument("--channel", default="", help="ID/slug do canal em content/canais.json")
    ap.add_argument("--tags", default="", help="Tags extras separadas por vírgula")
    ap.add_argument("--max-minutos", type=float, default=46.0, help="Teto do vídeo longo em minutos (mínimo obrigatório: 31; máximo: 46)")
    ap.add_argument("--publish", action="store_true", help="Publica automaticamente no YouTube ao concluir")
    ap.add_argument("--publish-at", default="", help="Agenda publicação no YouTube (ISO 8601, ex: 2026-11-24T08:00:00-03:00)")
    args = ap.parse_args()

    if getattr(args, "channel", "").strip():
        os.environ["VIDEO_MAKER_CHANNEL"] = args.channel.strip()
    if getattr(args, "publish_at", "").strip():
        os.environ["YOUTUBE_PUBLISH_AT"] = args.publish_at.strip()

    try:
        import canais as _CN  # type: ignore
        _cid = os.environ.get("VIDEO_MAKER_CHANNEL", "").strip() or None
        _CN.aplicar_env_canal(_cid, idioma_override=(args.lang or None))
    except Exception:
        pass

    if args.sem_avatar:
        os.environ["VIDEO_MAKER_USAR_AVATAR"] = "0"
    elif args.usar_avatar:
        os.environ["VIDEO_MAKER_USAR_AVATAR"] = "1"
    lang_efetivo = (args.lang or os.environ.get("VIDEO_MAKER_LANG") or "pt-BR").strip()
    os.environ["VIDEO_MAKER_LANG"] = lang_efetivo
    args.lang = lang_efetivo
    if args.output_dir:
        os.environ["VM_EXEC_DIR"] = str(Path(args.output_dir).resolve())

    import roteiro as ROT  # type: ignore
    import free_engine as FE  # type: ignore
    try:
        from robots.hw_accel import TravaEnergiaWindows
    except Exception:
        TravaEnergiaWindows = None

    _trava_ctx = TravaEnergiaWindows() if TravaEnergiaWindows is not None else None
    if _trava_ctx is not None:
        _trava_ctx.__enter__()
    try:
        print(f"PROGRESSO: 5 | Gerando roteiro longo via Free Claude: '{args.term}'", flush=True)
        print(f"> [gerar-video] 1/3 Gerando roteiro via Free Claude: '{args.term}' ({args.lang})...", flush=True)
        _tags_extras = [t.strip() for t in str(getattr(args, "tags", "") or "").split(",") if t.strip()]
        content = ROT.gerar_roteiro_longo(
            termo=args.term,
            prefixo=args.prefix,
            lang=args.lang,
            text_file=args.text_file,
            descricao_extra=args.descricao,
            cenas_alvo=args.cenas,
            destino_json=CONTENT_DIR / "content.json",
            max_minutos=float(getattr(args, "max_minutos", 0.0) or 0.0),
            tags_extras=_tags_extras,
        )
        print(f"> [gerar-video] Roteiro pronto: {len(content.get('sentences', []))} cenas.", flush=True)

        print("PROGRESSO: 15 | Coletando 16 imagens (DuckDuckGo Images)", flush=True)
        print("> [gerar-video] 2/3 Coletando imagens (DuckDuckGo Images) e preparando cards...", flush=True)
        FE.collect_scene_images(content)
        print("PROGRESSO: 26 | Preparando cards e thumbnail", flush=True)
        content = json.loads((CONTENT_DIR / "content.json").read_text(encoding="utf-8"))
        for idx, sent in enumerate(content.get("sentences", [])):
            FE.convert_image_pillow(idx)
            FE.create_sentence_image_pillow(idx, sent.get("text", ""))
        title = content.get("title") or f"{args.prefix} {args.term}".strip()
        FE.create_youtube_thumbnail_pillow(title)

        print("PROGRESSO: 35 | Renderizando vídeo longo 16:9", flush=True)
        print("> [gerar-video] 3/3 Renderizando vídeo longo 16:9...", flush=True)
        saida = FE.render_video_headless(content)

        # Grava metadados SEO completos na pasta do vídeo para publicação direta no YouTube
        try:
            pasta_out = Path(saida).parent
            meta_seo = {
                "title": content.get("title") or title,
                "description": content.get("description") or args.term,
                "tags": content.get("tags") or [],
                "idioma": args.lang,
                "channel": os.environ.get("VIDEO_MAKER_CHANNEL", "jhonatansatiro1"),
                "canal_id": os.environ.get("VIDEO_MAKER_CHANNEL", "jhonatansatiro1"),
                "searchTerm": args.term,
                "tipo": "longo",
                **({"publishAt": args.publish_at.strip()} if getattr(args, "publish_at", "").strip() else {}),
            }
            (pasta_out / "youtube-metadata.json").write_text(
                json.dumps(meta_seo, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            (CONTENT_DIR / "youtube-metadata.json").write_text(
                json.dumps(meta_seo, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        except Exception:
            pass

        print(f"> [gerar-video] ✅ Concluído: {saida}", flush=True)

        if getattr(args, "publish", False) or getattr(args, "publish_at", "").strip():
            pasta_out = Path(saida).parent
            cid_pub = os.environ.get("VIDEO_MAKER_CHANNEL", "jhonatansatiro1")
            cmd_pub = [
                "node",
                str(ROOT_DIR / "publicar_ultimo_video.js"),
                "--dir", str(pasta_out),
                "--channel", cid_pub,
            ]
            if getattr(args, "publish_at", "").strip():
                cmd_pub.extend(["--publish-at", args.publish_at.strip()])
            else:
                cmd_pub.extend(["--privacy", "public"])
            print(f"> [gerar-video] 📤 Enviando vídeo para o YouTube ({cid_pub})...", flush=True)
            res_pub = subprocess.run(cmd_pub, cwd=str(ROOT_DIR))
            if res_pub.returncode != 0:
                raise SystemExit(res_pub.returncode)
    finally:
        if _trava_ctx is not None:
            try:
                _trava_ctx.__exit__(None, None, None)
            except Exception:
                pass


if __name__ == "__main__":
    main()
