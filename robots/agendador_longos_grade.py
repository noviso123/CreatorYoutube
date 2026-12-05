#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==============================================================================
   ORQUESTRADOR DE PROGRAMAÇÃO DE VÍDEOS LONGOS (16:9) ATÉ 10/12
==============================================================================
Agenda 1 Vídeo Longo a cada 2 dias às 18:00 BRT (-03:00) no canal jhonatansatiro1
(7 episódios de 27/11/2026 até 09/12/2026), 100% sincronizado aos Shorts:
  1. --dry-run       : Cria/atualiza content/grade-longos-jhonatansatiro1-1210.json
  2. --somente-gerar : Renderiza localmente com gerar_video.py (fotos 100% estáticas)
  3. --publicar-fila : Faz upload agendado via YouTube API v3 + thumbnail (para limpo se cota acabar)
==============================================================================
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ROOT_DIR = Path(__file__).resolve().parent.parent
CONTENT_DIR = ROOT_DIR / "content"
VIDEOS_DIR = ROOT_DIR / "videos"
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

try:
    from robots.hw_accel import TravaEnergiaWindows
except Exception:
    TravaEnergiaWindows = None

try:
    from robots.agendador_grade_completa import (
        _cooldown_path,
        _handle_canal,
        _registrar_cooldown_upload,
        _verificar_cooldown_upload,
    )
except Exception:
    def _handle_canal(canal_id: str) -> str:
        return f"@{canal_id}"

    def _cooldown_path(canal_id: str) -> Path:
        return CONTENT_DIR / f".upload_cooldown_{canal_id}.json"

    def _verificar_cooldown_upload(canal_id: str) -> tuple[bool, str]:
        return False, ""

    def _registrar_cooldown_upload(canal_id: str, motivo: str, horas: float = 2.0) -> None:
        pass

GRADE_PADRAO_LONGO = [
    {
        "slot": "2026-11-27_1800",
        "data": "2026-11-27",
        "hora_brt": "18:00",
        "publish_at": "2026-11-27T18:00:00-03:00",
        "tema": "O Projeto Secreto da CIA que Tentou Ler Mentes (Projeto Stargate)",
        "title": "CIA Tentou Ler Mentes: Os Arquivos Reais do Projeto Stargate",
        "status": "agendado",
        "video_id": "xT6btUyJrF0",
        "video_path": str(VIDEOS_DIR / "jhonatansatiro1" / "projeto-stargate-longo-27-11" / "video_longo" / "output.mp4"),
        "thumb_path": str(VIDEOS_DIR / "jhonatansatiro1" / "projeto-stargate-longo-27-11" / "video_longo" / "youtube-thumbnail.jpg"),
    },
    {
        "slot": "2026-11-29_1800",
        "data": "2026-11-29",
        "hora_brt": "18:00",
        "publish_at": "2026-11-29T18:00:00-03:00",
        "tema": "A Patente Secreta de Energia Infinita Confiscada Pelo Governo em 1943",
        "title": "A Patente Secreta de Energia Infinita Confiscada Pelo Governo em 1943",
        "status": "pendente",
        "video_id": "",
        "video_path": "",
        "thumb_path": "",
    },
    {
        "slot": "2026-12-01_1800",
        "data": "2026-12-01",
        "hora_brt": "18:00",
        "publish_at": "2026-12-01T18:00:00-03:00",
        "tema": "O Que Acontece com o Seu Cérebro Após 45 Minutos na Câmara de Silêncio Absoluto",
        "title": "O Que Acontece com o Seu Cérebro Após 45 Minutos em Silêncio Absoluto",
        "status": "pendente",
        "video_id": "",
        "video_path": "",
        "thumb_path": "",
    },
    {
        "slot": "2026-12-03_1800",
        "data": "2026-12-03",
        "hora_brt": "18:00",
        "publish_at": "2026-12-03T18:00:00-03:00",
        "tema": "O Arquivo Desclassificado da NASA Sobre o Satélite Cavaleiro Negro",
        "title": "O Arquivo Desclassificado da NASA Sobre o Satélite Cavaleiro Negro",
        "status": "pendente",
        "video_id": "",
        "video_path": "",
        "thumb_path": "",
    },
    {
        "slot": "2026-12-05_1800",
        "data": "2026-12-05",
        "hora_brt": "18:00",
        "publish_at": "2026-12-05T18:00:00-03:00",
        "tema": "O Experimento Secreto de MKUltra com Ondas Sonoras Que Foi Vazado",
        "title": "O Experimento Secreto de MKUltra com Ondas Sonoras Que Foi Vazado",
        "status": "pendente",
        "video_id": "",
        "video_path": "",
        "thumb_path": "",
    },
    {
        "slot": "2026-12-07_1800",
        "data": "2026-12-07",
        "hora_brt": "18:00",
        "publish_at": "2026-12-07T18:00:00-03:00",
        "tema": "A Anomalia no Mapa da Antártida e os Documentos Que a NASA Tentou Explicar",
        "title": "A Anomalia no Mapa da Antártida e os Documentos Que a NASA Tentou Explicar",
        "status": "pendente",
        "video_id": "",
        "video_path": "",
        "thumb_path": "",
    },
    {
        "slot": "2026-12-09_1800",
        "data": "2026-12-09",
        "hora_brt": "18:00",
        "publish_at": "2026-12-09T18:00:00-03:00",
        "tema": "Os Projetos Confiscados de Nikola Tesla e o Mistério do Cofre de 1943",
        "title": "Os Projetos Confiscados de Nikola Tesla e o Mistério do Cofre de 1943",
        "status": "pendente",
        "video_id": "",
        "video_path": "",
        "thumb_path": "",
    },
]


def _grade_path(canal_id: str) -> Path:
    return CONTENT_DIR / f"grade-longos-{canal_id}-1210.json"


def _carregar_ou_criar_grade(canal_id: str = "jhonatansatiro1") -> tuple[Path, dict]:
    gp = _grade_path(canal_id)
    existentes: dict[str, dict] = {}
    if gp.exists():
        try:
            lida = json.loads(gp.read_text(encoding="utf-8"))
            for s in lida.get("slots", []):
                existentes[str(s.get("publish_at") or "")] = s
        except Exception:
            pass

    slots = []
    for base in GRADE_PADRAO_LONGO:
        pub_at = base["publish_at"]
        if pub_at in existentes:
            slots.append(existentes[pub_at])
        else:
            slots.append(dict(base))

    grade = {
        "canal_id": canal_id,
        "formato": "longo_16x9",
        "slots": slots,
        "atualizado_em": datetime.now().isoformat(timespec="seconds"),
    }
    gp.parent.mkdir(parents=True, exist_ok=True)
    gp.write_text(json.dumps(grade, indent=2, ensure_ascii=False), encoding="utf-8")
    return gp, grade


def _salvar_grade(gp: Path, grade: dict) -> None:
    grade["atualizado_em"] = datetime.now().isoformat(timespec="seconds")
    gp.write_text(json.dumps(grade, indent=2, ensure_ascii=False), encoding="utf-8")


def _gerar_longo_slot(canal_id: str, slot: dict, max_minutos: int = 46, cenas: int = 80) -> bool:
    out_dir = VIDEOS_DIR / canal_id / "grade_longos_1012" / slot["slot"] / "video_longo"
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        sys.executable, "-u", "-m", "robots.gerar_video",
        "--channel", canal_id,
        "--lang", "pt-BR",
        "--term", slot["tema"],
        "--max-minutos", str(max_minutos),
        "--cenas", str(cenas),
        "--output-dir", str(out_dir),
    ]
    if canal_id == "jhonatansatiro1":
        cmd.append("--usar-avatar")
    else:
        cmd.append("--sem-avatar")

    print("\n=======================================================", flush=True)
    print(f"🎥 GERANDO VÍDEO LONGO: {canal_id} | {slot['publish_at']}", flush=True)
    print(f"   Tema: '{slot['tema']}'", flush=True)
    print("=======================================================", flush=True)

    try:
        proc = subprocess.Popen(
            cmd,
            cwd=str(ROOT_DIR),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            creationflags=(subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0),
        )
        if proc.stdout:
            for line in proc.stdout:
                ls = line.strip()
                if ls:
                    print(ls, flush=True)
        proc.wait(timeout=1800)
        mp4 = out_dir / "output.mp4"
        thumb = out_dir / "youtube-thumbnail.jpg"
        meta_p = out_dir / "youtube-metadata.json"
        if proc.returncode == 0 and mp4.exists() and mp4.stat().st_size > 1_000_000:
            slot["video_path"] = str(mp4)
            slot["thumb_path"] = str(thumb) if thumb.exists() else ""
            if meta_p.exists():
                try:
                    m = json.loads(meta_p.read_text(encoding="utf-8"))
                    if m.get("title"):
                        slot["title"] = str(m["title"])[:95]
                except Exception:
                    pass
            return True
        return False
    except subprocess.TimeoutExpired:
        proc.kill()
        print(f"> [grade-longos] ❌ Timeout ao gerar {slot['slot']}", flush=True)
        return False
    except Exception as e:
        print(f"> [grade-longos] ❌ Erro ao gerar {slot['slot']}: {e}", flush=True)
        return False


def _publicar_longo_agendado(canal_id: str, slot: dict) -> tuple[str, str]:
    mp4 = Path(str(slot.get("video_path") or ""))
    if not mp4.exists() or mp4.stat().st_size < 1_000_000:
        return "", "sem_arquivo"

    meta_p = mp4.parent / "youtube-metadata.json"
    meta_lida = {}
    if meta_p.exists():
        try:
            meta_lida = json.loads(meta_p.read_text(encoding="utf-8"))
        except Exception:
            meta_lida = {}

    title = str(meta_lida.get("title") or slot.get("title") or slot["tema"])[:95]
    desc = str(meta_lida.get("description") or f"{slot['tema']}\n\n👁️ Comente sua opinião!\n🔔 Inscreva-se em {_handle_canal(canal_id)}\n\n#Misterios #TecnologiaProibida #ArquivosSecretos")
    tags = list(meta_lida.get("tags") or ["misterios", "arquivos secretos", "tecnologia proibida", "jhonatan satiro", "documentario"])

    payload = {
        "videoPath": str(mp4),
        "thumbPath": str(slot.get("thumb_path") or ""),
        "title": title,
        "description": desc,
        "tags": tags[:20],
        "categoryId": "24",
        "publishAt": slot["publish_at"],
        "tokensPath": str(ROOT_DIR / "credentials" / f"youtube-tokens-{canal_id}.json"),
        "credPath": str(ROOT_DIR / "credentials" / "google-youtube.json"),
    }
    tmp_p = CONTENT_DIR / f".tmp_pub_longo_{slot['slot']}.json"
    tmp_p.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    js = """
const fs = require('fs');
const { google } = require('googleapis');
(async () => {
  const p = JSON.parse(fs.readFileSync(process.argv[1], 'utf8'));
  const cred = JSON.parse(fs.readFileSync(p.credPath, 'utf8'));
  const tok = JSON.parse(fs.readFileSync(p.tokensPath, 'utf8'));
  const cfg = cred.installed || cred.web;
  const auth = new google.auth.OAuth2(cfg.client_id, cfg.client_secret, (cfg.redirect_uris || ['http://localhost'])[0]);
  auth.setCredentials(tok);
  const yt = google.youtube({ version: 'v3', auth });
  const res = await yt.videos.insert({
    part: ['snippet', 'status'],
    requestBody: {
      snippet: {
        title: p.title,
        description: p.description,
        tags: p.tags,
        categoryId: p.categoryId,
        defaultLanguage: 'pt-BR',
        defaultAudioLanguage: 'pt-BR'
      },
      status: {
        privacyStatus: 'private',
        publishAt: p.publishAt,
        selfDeclaredMadeForKids: false
      }
    },
    media: { body: fs.createReadStream(p.videoPath) }
  });
  const vid = res.data.id;
  console.log('UPLOAD_OK:' + vid);
  if (p.thumbPath && fs.existsSync(p.thumbPath)) {
    try {
      await yt.thumbnails.set({ videoId: vid, media: { body: fs.createReadStream(p.thumbPath) } });
      console.log('THUMB_OK');
    } catch (te) {
      console.log('THUMB_WARN:' + te.message);
    }
  }
})().catch(e => {
  console.error('UPLOAD_ERR:' + e.message);
  process.exit(1);
});
"""
    try:
        res = subprocess.run(
            ["node", "-e", js, str(tmp_p)],
            capture_output=True,
            text=True,
            timeout=300,
            cwd=str(ROOT_DIR),
            creationflags=(subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0),
        )
        out = (res.stdout or "") + "\n" + (res.stderr or "")
        for ln in out.splitlines():
            if ln.startswith("UPLOAD_OK:"):
                _cooldown_path(canal_id).unlink(missing_ok=True)
                return ln.split("UPLOAD_OK:", 1)[1].strip(), "ok"
        if "uploadlimitexceeded" in out.lower() or "exceeded the number of videos they may upload" in out.lower():
            _registrar_cooldown_upload(canal_id, "uploadLimitExceeded", horas=2.0)
            return "", "upload_limit"
        if "quota" in out.lower():
            return "", "quota"
        return "", out.strip()[:240]
    finally:
        tmp_p.unlink(missing_ok=True)


def main():
    ap = argparse.ArgumentParser(description="Programação em Massa de Vídeos Longos até 10/12")
    ap.add_argument("--canal", default="jhonatansatiro1", help="Canal alvo (padrão: jhonatansatiro1)")
    ap.add_argument("--limite", type=int, default=0, help="Máximo de vídeos nesta execução (0 = todos)")
    ap.add_argument("--max-minutos", type=int, default=46, help="Teto de duração em minutos (o motor exige pelo menos 31 min)")
    ap.add_argument("--cenas", type=int, default=80, help="Quantidade-alvo de cenas para alcançar a faixa de 31–46 min")
    ap.add_argument("--dry-run", action="store_true", help="Apenas inicializa/exibe a grade JSON")
    ap.add_argument("--somente-gerar", action="store_true", help="Gera os MP4s localmente sem subir na API")
    ap.add_argument("--publicar-fila", action="store_true", help="Publica e agenda vídeos já gerados")
    args = ap.parse_args()

    gp, grade = _carregar_ou_criar_grade(args.canal)
    slots = grade["slots"]
    pend = [s for s in slots if s["status"] == "pendente"]
    ger = [s for s in slots if s["status"] == "gerado"]
    ag = [s for s in slots if s["status"] == "agendado"]

    print(f"=== GRADE VÍDEOS LONGOS ({args.canal}) | Total={len(slots)} | Agendados={len(ag)} | Gerados={len(ger)} | Pendentes={len(pend)} ===", flush=True)

    if args.dry_run:
        for s in slots:
            print(f"  [DRY-RUN] {s['publish_at']} | {s['status'].upper():8s} | {s['tema']}", flush=True)
        return

    trava_ctx = TravaEnergiaWindows() if TravaEnergiaWindows is not None else None
    if trava_ctx is not None:
        trava_ctx.__enter__()
    try:
        if args.somente_gerar:
            alvos = pend[:args.limite] if args.limite > 0 else pend
            for s in alvos:
                if _gerar_longo_slot(args.canal, s, max_minutos=args.max_minutos, cenas=args.cenas):
                    s["status"] = "gerado"
                    _salvar_grade(gp, grade)
                    print(f"> ✅ Vídeo Longo gerado e salvo para {s['publish_at']}: {s['video_path']}", flush=True)
                else:
                    print(f"> ❌ Falha ao gerar Vídeo Longo {s['publish_at']}", flush=True)
            return

        if args.publicar_fila:
            bloqueado, retry_at = _verificar_cooldown_upload(args.canal)
            if bloqueado:
                print(f"> [grade-longos] ⏳ Upload em cooldown para {args.canal} (uploadLimitExceeded). Retomar após {retry_at}.", flush=True)
                return
            alvos = ger[:args.limite] if args.limite > 0 else ger
            for s in alvos:
                vid, st = _publicar_longo_agendado(args.canal, s)
                if vid:
                    s["status"] = "agendado"
                    s["video_id"] = vid
                    _salvar_grade(gp, grade)
                    print(f"> ✅ Vídeo Longo agendado: {s['publish_at']} -> https://youtu.be/{vid}", flush=True)
                else:
                    print(f"> ⚠️ Upload longo interrompido em {s['publish_at']} (motivo={st}).", flush=True)
                    if st in ("quota", "upload_limit"):
                        break
            return

        # Padrão: verifica cooldown, gera e publica 1 por vez
        bloqueado, retry_at = _verificar_cooldown_upload(args.canal)
        if bloqueado:
            print(f"> [grade-longos] ⏳ Upload em cooldown para {args.canal} (uploadLimitExceeded). Retomar após {retry_at}.", flush=True)
            return

        alvos = pend[:args.limite] if args.limite > 0 else pend
        for s in alvos:
            if _gerar_longo_slot(args.canal, s, max_minutos=args.max_minutos, cenas=args.cenas):
                s["status"] = "gerado"
                _salvar_grade(gp, grade)
                vid, st = _publicar_longo_agendado(args.canal, s)
                if vid:
                    s["status"] = "agendado"
                    s["video_id"] = vid
                    _salvar_grade(gp, grade)
                    print(f"> ✅ Longo gerado e agendado: {s['publish_at']} -> https://youtu.be/{vid}", flush=True)
                else:
                    print(f"> ⚠️ Upload longo parou ({st}). Vídeo salvo localmente para envio após liberação.", flush=True)
                    if st in ("quota", "upload_limit"):
                        break
    finally:
        if trava_ctx is not None:
            try:
                trava_ctx.__exit__(None, None, None)
            except Exception:
                pass


if __name__ == "__main__":
    main()
