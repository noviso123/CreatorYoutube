#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==============================================================================
   ORQUESTRADOR MULTI-CANAL DE PROGRAMAÇÃO EM MASSA (SHORTS 2x/DIA ATÉ 10/12)
==============================================================================
Modos de operação:
  1. --dry-run       : Constrói/atualiza a grade JSON persistente e lista todos os slots
  2. --somente-gerar : Renderiza localmente os Shorts pendentes (sem consumir cota da API)
  3. --publicar-fila : Faz upload agendado dos Shorts já gerados via YouTube API v3
  4. Padrão (sem flag): Checa cota, gera e agenda diretamente um a um
==============================================================================
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta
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
LOCK_FILE = CONTENT_DIR / ".agendador_grade.lock"

# Ordem oficial dos 5 canais ativos
CANAIS_ORDEM = [
    "jhonatansatiro1",
    "jhonatan-diaadia",
    "spot-the-glitch",
    "constelacao-sistemica-terapia",
    "drama-shorts-play",
]

# Canais bloqueados da automação em massa padrão (curadoria manual)
CANAIS_BLOQUEADOS = {"drama-shorts-play"}

# Horários em BRT (-03:00): jhonatansatiro1 com 2 Shorts/dia (12:00 e 18:15)
HORARIOS_POR_CANAL = {
    "jhonatansatiro1": ["12:00:00", "18:15:00"],
    "jhonatan-diaadia": ["19:30:00"],
    "spot-the-glitch": ["14:00:00", "20:00:00"],
    "constelacao-sistemica-terapia": ["08:30:00"],
    "drama-shorts-play": ["21:00:00"],
}

# Já agendados anteriormente (evita duplicação no mesmo slot)
SLOTS_PRE_AGENDADOS = {
    "jhonatansatiro1": {
        "2026-11-27T18:15:00-03:00": {
            "video_id": "3pZ_zdJc4_A",
            "tema": "O Teste Visual do Projeto Stargate: Encontre o Número 7 Invertido em 5 Segundos",
            "title": "Teste do Projeto Stargate da CIA Reprova 99% em 5 Segundos! 😱 #shorts",
            "video_path": str(VIDEOS_DIR / "jhonatansatiro1" / "stargate-teste-amanha-27-11" / "shorts" / "parte_1" / "shorts.mp4"),
        }
    }
}

# 28 temas virais únicos e 100% seguros para jhonatansatiro1 (27/11 a 10/12 — 2/dia)
TEMAS_CANAL = {
    "jhonatansatiro1": [
        "O Teste Visual de QI que Apenas 1% Passa em 5 Segundos (O Erro no Relógio)",
        "A Patente Secreta de Energia Infinita que o Governo Confiscou em 1943",
        "O Teste da CIA de 1962: Encontre a Letra Escondida Antes do Tempo Acabar",
        "O Que Acontece com o Seu Cérebro Após 45 Minutos em Silêncio Absoluto",
        "O Arquivo Desclassificado da NASA Sobre o Satélite Cavaleiro Negro",
        "Desafio Visual Nível Impossível: Qual Objeto Está Fora de Lugar em 5 Segundos",
        "O Experimento Secreto de MKUltra com Ondas Sonoras Que Foi Vazado",
        "Teste Psicológico da CIA: O Que Você Vê Primeiro Revela Como Pensa",
        "A Cidade Subterrânea Descoberta por Acidente que Ninguém Pode Visitar",
        "Desafio de Percepção: Encontre a Sombra Que Não Faz Sentido em 5 Segundos",
        "O Projeto Secreto do Pentágono Sobre Sinais de Rádio Vindos do Oceano",
        "A Ilusão de Ótica que Prova Como Seu Cérebro Engana Seus Próprios Olhos",
        "O Dispositivo de Nikola Tesla que Sumiu do Cofre Logo Após 1943",
        "Teste de Foco Extremo: Ache o Número Diferente na Matriz em 5 Segundos",
        "Por Que Aviões São Proibidos de Sobrevoar Esta Ilha Misteriosa até Hoje",
        "O Teste Visual de Memória Fotográfica Aplicado em Pilotos de Caça",
        "A Anomalia no Mapa da Antártida que a NASA Tentou Explicar em 2024",
        "Desafio Cognitivo: Qual Porta Leva à Saída Certa em Apenas 5 Segundos",
        "O Bunker Secreto Sob o Aeroporto que Continua Fechado ao Público",
        "Teste de Atenção da CIA: Quantos Erros Ocultos Você Encontra Nesta Cena",
        "A Tecnologia Antiga de 2000 Anos Que Funcionava Como Computador Mecânico",
        "Desafio dos 1%: Descubra O Que Está Invertido Nesta Foto em 5 Segundos",
        "O Código Indecifrável Deixado no Memorial da Sede da CIA em Langley",
        "Teste de QI Rápido: Qual Linha É Maior Nesta Ilusão Clássica",
        "Os 3 Segundos Que Separaram a Terra de Um Apagão Solar Global",
        "Desafio Visual Final: Encontre o Símbolo Repetido Antes do Relógio Zerar",
        "A Patente Militar de Camuflagem Óptica Que Deixa Objetos Invisíveis",
        "O Enigma da Câmara Ressonante de 5 Mil Anos que Amplifica a Voz",
    ],
    "jhonatan-diaadia": [
        "Bastidores Reais da Minha Rotina Criando Canais com Inteligência Artificial",
        "O Que Aprendi Analisando Retenção nos Primeiros 3 Segundos de Shorts",
        "Como Organizo Meu Fluxo Diário de Roteiro, Áudio e Edição Automática",
        "Erros Que Me Fizeram Perder Views no Começo e Como Corrigi Cada Um",
        "Um Dia Testando Novas Ideias e Otimizando Scripts para Escalar no YouTube",
    ],
    "spot-the-glitch": [
        "Stop Scrolling Only 1 Percent Spot What Is Wrong Here in 5 Seconds",
        "The Declassified CIA Visual Matrix Test 99 Percent Fail Under Pressure",
        "Spot the Hidden Inverted Symbol Before the 5 Second Timer Ends",
        "Why This 1978 Stargate Coordinate Sheet Confuses the Human Brain",
        "Find the Impossible Shadow Detail in This Photo in 5 Seconds",
        "This Optical Illusion Proves Your Brain Auto Corrects Reality",
    ],
    "constelacao-sistemica-terapia": [
        "As 3 Leis do Amor de Bert Hellinger na Vida Prática",
        "Lealdades Familiares Invisíveis: Por Que Repetimos Padrões",
        "Como a Relação com a Mãe Influencia o Sucesso Profissional",
        "Emaranhamentos e Dificuldade nos Relacionamentos Amorosos",
        "A Criança Interior Ferida: Como Reconhecer e Acolher",
        "O Peso de Carregar Dores Que Não São Suas na Família",
        "Hierarquia Familiar: O Que Acontece Quando os Filhos Invertem Papéis",
        "Frases de Solução Sistêmica Para Desatar Nós Emocionais",
        "Prosperidade e Dinheiro Sob a Visão da Terapia Sistêmica",
        "Como Estabelecer Limites Saudáveis Sem Culpa na Família",
        "O Perdão Sistêmico: Como Deixar o Passado Onde Ele Pertence",
    ],
    "drama-shorts-play": [
        "Mininovela Episódio 1: O Testamento Que Dividiu a Família",
        "Mininovela Episódio 2: A Mensagem Que Revelou Toda a Traição",
        "Mininovela Episódio 3: O Retorno de Quem Todos Julgavam Culpado",
    ],
}


def _grade_json_path(canal_id: str, data_fim: str) -> Path:
    suf = data_fim.replace("-", "")[-4:]
    return CONTENT_DIR / f"grade-shorts-{canal_id}-{suf}.json"


def _carregar_ou_criar_grade(canal_id: str, data_inicio: str, data_fim: str) -> tuple[Path, dict]:
    gp = _grade_json_path(canal_id, data_fim)
    grade = {"canal_id": canal_id, "data_inicio": data_inicio, "data_fim": data_fim, "slots": []}
    existentes: dict[str, dict] = {}
    if gp.exists():
        try:
            grade_lida = json.loads(gp.read_text(encoding="utf-8"))
            for s in grade_lida.get("slots", []):
                existentes[str(s.get("publish_at") or "")] = s
        except Exception:
            pass

    horarios = HORARIOS_POR_CANAL.get(canal_id, ["12:00:00"])
    temas = list(TEMAS_CANAL.get(canal_id, []))
    pre = SLOTS_PRE_AGENDADOS.get(canal_id, {})

    dt_cur = datetime.strptime(data_inicio, "%Y-%m-%d")
    dt_end = datetime.strptime(data_fim, "%Y-%m-%d")
    novos_slots = []
    idx_tema = 0

    while dt_cur <= dt_end:
        ds = dt_cur.strftime("%Y-%m-%d")
        for h in horarios:
            pub_at = f"{ds}T{h}-03:00"
            if pub_at in pre:
                p_info = pre[pub_at]
                novos_slots.append({
                    "slot": f"{ds}_{h[:5].replace(':', '')}",
                    "data": ds,
                    "hora_brt": h[:5],
                    "publish_at": pub_at,
                    "tema": p_info["tema"],
                    "title": p_info.get("title", p_info["tema"]),
                    "status": "agendado",
                    "video_id": p_info["video_id"],
                    "video_path": p_info["video_path"],
                })
                continue

            if pub_at in existentes:
                novos_slots.append(existentes[pub_at])
                idx_tema += 1
            else:
                tema = temas[idx_tema % len(temas)] if temas else f"Mistério {ds} {h[:5]}"
                idx_tema += 1
                novos_slots.append({
                    "slot": f"{ds}_{h[:5].replace(':', '')}",
                    "data": ds,
                    "hora_brt": h[:5],
                    "publish_at": pub_at,
                    "tema": tema,
                    "title": "",
                    "status": "pendente",
                    "video_id": "",
                    "video_path": "",
                })
        dt_cur += timedelta(days=1)

    grade["slots"] = novos_slots
    grade["atualizado_em"] = datetime.now().isoformat(timespec="seconds")
    gp.parent.mkdir(parents=True, exist_ok=True)
    gp.write_text(json.dumps(grade, indent=2, ensure_ascii=False), encoding="utf-8")
    return gp, grade


def _salvar_grade(gp: Path, grade: dict) -> None:
    grade["atualizado_em"] = datetime.now().isoformat(timespec="seconds")
    gp.write_text(json.dumps(grade, indent=2, ensure_ascii=False), encoding="utf-8")


def checar_cota(canal_id: str) -> bool:
    try:
        go_bin = ROOT_DIR / "native_go" / "youtube_fast.exe"
        cmd = [str(go_bin), "checar-cota", canal_id] if go_bin.exists() else ["node", str(ROOT_DIR / "robots" / "checar_cota_canal.js"), canal_id]
        res = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=15,
            cwd=str(ROOT_DIR),
            creationflags=(subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0),
        )
        data = json.loads(res.stdout.strip())
        return bool(data.get("disponivel"))
    except Exception as e:
        print(f"> [orquestrador] Erro ao checar cota para {canal_id}: {e}")
        return False


def _gerar_short_slot(canal_id: str, slot: dict) -> tuple[bool, str]:
    out_dir = VIDEOS_DIR / canal_id / "grade_2711_1012" / slot["slot"]
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        sys.executable, "-u", "-m", "robots.shorts_maker",
        "--channel", canal_id,
        "--term", slot["tema"],
        "--forcar",
        "--no-publish",
        "--privacy", "unlisted",
        "--min-duration", "28",
        "--max-duration", "34",
        "--output-dir", str(out_dir),
    ]
    if canal_id == "jhonatansatiro1":
        cmd.append("--usar-avatar")
    else:
        cmd.append("--sem-avatar")

    print("\n=======================================================", flush=True)
    print(f"🎬 GERANDO SHORT: {canal_id} | {slot['publish_at']}", flush=True)
    print(f"   Tema: '{slot['tema']}'", flush=True)
    print("=======================================================", flush=True)

    titulo_det = slot["tema"]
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
                    if ls.startswith("> [shorts-maker] Título:"):
                        titulo_det = ls.split("Título:", 1)[-1].strip() or titulo_det
        proc.wait(timeout=600)
        mp4 = out_dir / "shorts.mp4"
        if proc.returncode == 0 and mp4.exists() and mp4.stat().st_size > 200_000:
            slot["video_path"] = str(mp4)
            slot["title"] = titulo_det
            return True, str(mp4)
        return False, ""
    except subprocess.TimeoutExpired:
        proc.kill()
        print(f"> [orquestrador] ❌ Timeout ao gerar {slot['slot']}", flush=True)
        return False, ""
    except Exception as e:
        print(f"> [orquestrador] ❌ Erro ao gerar {slot['slot']}: {e}", flush=True)
        return False, ""


def _publicar_slot_agendado(canal_id: str, slot: dict) -> tuple[str, str]:
    mp4 = Path(str(slot.get("video_path") or ""))
    if not mp4.exists() or mp4.stat().st_size < 200_000:
        return "", "sem_arquivo"

    meta_p = mp4.parent / "youtube-metadata.json"
    meta_lida = {}
    if meta_p.exists():
        try:
            meta_lida = json.loads(meta_p.read_text(encoding="utf-8"))
        except Exception:
            meta_lida = {}

    title = str(meta_lida.get("title") or slot.get("title") or slot["tema"])[:92]
    if "#shorts" not in title.lower():
        title = f"{title[:84].strip()} #shorts"
    desc = str(meta_lida.get("description") or f"{slot['tema']}\n\n⏱️ Comente SIM ou NÃO!\n🔔 Inscreva-se em @jhonatansatiro1\n\n#shorts #misterios #curiosidades")
    tags = list(meta_lida.get("tags") or ["shorts", "misterios", "curiosidades", "teste visual", "jhonatan satiro"])

    payload = {
        "videoPath": str(mp4),
        "title": title,
        "description": desc,
        "tags": tags[:15],
        "categoryId": "24",
        "publishAt": slot["publish_at"],
        "tokensPath": str(ROOT_DIR / "credentials" / f"youtube-tokens-{canal_id}.json"),
        "credPath": str(ROOT_DIR / "credentials" / "google-youtube.json"),
    }
    tmp_p = CONTENT_DIR / f".tmp_pub_{slot['slot']}.json"
    tmp_p.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    js = """
const fs = require('fs');
const { google } = require('googleapis');
(async () => {
  const p = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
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
  console.log('UPLOAD_OK:' + res.data.id);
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
            timeout=120,
            cwd=str(ROOT_DIR),
            creationflags=(subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0),
        )
        out = (res.stdout or "") + "\n" + (res.stderr or "")
        for ln in out.splitlines():
            if ln.startswith("UPLOAD_OK:"):
                return ln.split("UPLOAD_OK:", 1)[1].strip(), "ok"
        if "quota" in out.lower():
            return "", "quota"
        return "", out.strip()[:240]
    finally:
        tmp_p.unlink(missing_ok=True)


def _pid_vivo(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        if os.name == "nt":
            out = subprocess.check_output(["tasklist", "/FI", f"PID eq {pid}", "/NH"], stderr=subprocess.DEVNULL, text=True, timeout=5)
            return str(pid) in out
        os.kill(pid, 0)
        return True
    except Exception:
        return False


def _adquirir_lock() -> bool:
    CONTENT_DIR.mkdir(parents=True, exist_ok=True)
    if LOCK_FILE.exists():
        try:
            pid_antigo = int(LOCK_FILE.read_text(encoding="utf-8").strip() or "0")
            if pid_antigo and pid_antigo != os.getpid() and _pid_vivo(pid_antigo):
                print(f"> [orquestrador] ⚠️ Outra instância ativa (PID {pid_antigo}). Abortando.", flush=True)
                return False
        except Exception:
            pass
    try:
        LOCK_FILE.write_text(str(os.getpid()), encoding="utf-8")
    except Exception:
        pass
    return True


def _liberar_lock() -> None:
    try:
        if LOCK_FILE.exists():
            if int(LOCK_FILE.read_text(encoding="utf-8").strip() or "0") == os.getpid():
                LOCK_FILE.unlink(missing_ok=True)
    except Exception:
        pass


def executar_rodada_completa(
    canais_alvo: list[str] | None = None,
    data_inicio: str = "2026-11-27",
    data_fim: str = "2026-12-10",
    limite_por_canal: int = 0,
    dry_run: bool = False,
    somente_gerar: bool = False,
    publicar_fila: bool = False,
):
    if not _adquirir_lock():
        sys.exit(2)

    try:
        from robots.hw_accel import TravaEnergiaWindows
    except ImportError:
        try:
            from hw_accel import TravaEnergiaWindows  # type: ignore
        except ImportError:
            TravaEnergiaWindows = None

    trava_ctx = TravaEnergiaWindows() if TravaEnergiaWindows is not None else None
    if trava_ctx is not None:
        trava_ctx.__enter__()

    try:
        lista_canais = [c for c in (canais_alvo or CANAIS_ORDEM) if c not in CANAIS_BLOQUEADOS]
        print(f"=== GRADE MULTI-CANAL ({data_inicio} até {data_fim}) ===", flush=True)

        total_sucesso = 0
        total_falhas = 0

        for canal in lista_canais:
            gp, grade = _carregar_ou_criar_grade(canal, data_inicio, data_fim)
            slots = grade["slots"]
            pendentes_gerar = [s for s in slots if s["status"] == "pendente"]
            prontos_subir = [s for s in slots if s["status"] == "gerado"]
            ja_agendados = [s for s in slots if s["status"] == "agendado"]

            print(
                f"\n>>> {canal} | Total={len(slots)} | Agendados={len(ja_agendados)} | Gerados={len(prontos_subir)} | Pendentes={len(pendentes_gerar)} ({gp.name})",
                flush=True,
            )

            if dry_run:
                for s in slots:
                    print(f"  [DRY-RUN] {s['publish_at']} | {s['status'].upper():8s} | {s['tema']}", flush=True)
                continue

            if somente_gerar:
                alvos = pendentes_gerar[:limite_por_canal] if limite_por_canal > 0 else pendentes_gerar
                for s in alvos:
                    ok, mp4_p = _gerar_short_slot(canal, s)
                    if ok:
                        s["status"] = "gerado"
                        _salvar_grade(gp, grade)
                        total_sucesso += 1
                        print(f"> ✅ Short gerado e salvo para {s['publish_at']}: {mp4_p}", flush=True)
                    else:
                        total_falhas += 1
                        print(f"> ❌ Falha ao gerar slot {s['publish_at']}", flush=True)
                continue

            if publicar_fila:
                alvos = prontos_subir[:limite_por_canal] if limite_por_canal > 0 else prontos_subir
                for s in alvos:
                    vid, st = _publicar_slot_agendado(canal, s)
                    if vid:
                        s["status"] = "agendado"
                        s["video_id"] = vid
                        _salvar_grade(gp, grade)
                        total_sucesso += 1
                        print(f"> ✅ Agendado na API: {s['publish_at']} -> https://youtube.com/shorts/{vid}", flush=True)
                    else:
                        total_falhas += 1
                        print(f"> ⚠️ Upload interrompido em {s['publish_at']} (motivo={st}). Retome amanhã após 04:00 BRT.", flush=True)
                        if st == "quota":
                            break
                continue

            # Fluxo padrão: gera e agenda direto (respeitando cota prévia)
            if not checar_cota(canal):
                print(f"> ⚠️ Cota do canal {canal} esgotada no momento. Use --somente-gerar para preparar os arquivos offline.", flush=True)
                continue
            alvos = pendentes_gerar[:limite_por_canal] if limite_por_canal > 0 else pendentes_gerar
            for idx_a, s in enumerate(alvos):
                if idx_a > 0 and not checar_cota(canal):
                    print(f"> ⚠️ Cota atingida durante o lote de {canal}.", flush=True)
                    break
                ok, _ = _gerar_short_slot(canal, s)
                if not ok:
                    total_falhas += 1
                    continue
                s["status"] = "gerado"
                _salvar_grade(gp, grade)
                vid, st = _publicar_slot_agendado(canal, s)
                if vid:
                    s["status"] = "agendado"
                    s["video_id"] = vid
                    _salvar_grade(gp, grade)
                    total_sucesso += 1
                    print(f"> ✅ Gerado e agendado: {s['publish_at']} -> https://youtube.com/shorts/{vid}", flush=True)
                else:
                    total_falhas += 1
                    print(f"> ⚠️ Gerado localmente, mas upload parou ({st}).", flush=True)
                    if st == "quota":
                        break
                time.sleep(2)

        print(f"\n=== ESTEIRA FINALIZADA | Sucessos: {total_sucesso} | Falhas: {total_falhas} ===", flush=True)
    finally:
        if trava_ctx is not None:
            try:
                trava_ctx.__exit__(None, None, None)
            except Exception:
                pass
        _liberar_lock()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Orquestrador Multi-Canal de Programação em Massa (Shorts 2x/dia)")
    ap.add_argument("--canais", nargs="*", default=None, help="Lista de IDs de canais")
    ap.add_argument("--inicio", default="2026-11-27", help="Data inicial YYYY-MM-DD")
    ap.add_argument("--fim", default="2026-12-10", help="Data final YYYY-MM-DD")
    ap.add_argument("--limite-por-canal", type=int, default=0, help="Máximo de vídeos por canal nesta rodada (0 = todos)")
    ap.add_argument("--dry-run", action="store_true", help="Simula e grava a grade JSON sem renderizar/subir")
    ap.add_argument("--somente-gerar", action="store_true", help="Gera os MP4s da grade localmente (sem subir na API)")
    ap.add_argument("--publicar-fila", action="store_true", help="Publica e agenda os Shorts com status 'gerado'")
    args = ap.parse_args()
    executar_rodada_completa(
        canais_alvo=args.canais,
        data_inicio=args.inicio,
        data_fim=args.fim,
        limite_por_canal=args.limite_por_canal,
        dry_run=args.dry_run,
        somente_gerar=args.somente_gerar,
        publicar_fila=args.publicar_fila,
    )
