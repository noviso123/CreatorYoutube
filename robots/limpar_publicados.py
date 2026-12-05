#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==============================================================================
LIMPEZA AUTOMÁTICA PÓS-PUBLICAÇÃO (LIBERAÇÃO TOTAL DE ESPAÇO)
Deleta completamente todos os lixos, arquivos temporários pesados e mídias de
temas já publicados no YouTube, preservando o histórico oficial em JSON,
os ativos permanentes em assets/ (logos, banners e avatares) e credenciais.
==============================================================================
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
CONTENT_DIR = ROOT_DIR / "content"
TEMAS_DIR = CONTENT_DIR / "temas"
HISTORICO_JSON = CONTENT_DIR / "historico-temas.json"
ULTIMO_UPLOAD_JSON = CONTENT_DIR / "ultimo-upload.json"
ASSETS_DIR = ROOT_DIR / "assets"
SEM_JANELA = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# Força UTF-8 no Windows
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def carregar_historico() -> list[dict]:
    if HISTORICO_JSON.exists():
        try:
            return json.loads(HISTORICO_JSON.read_text(encoding="utf-8"))
        except Exception:
            return []
    return []


def salvar_historico(historico: list[dict]):
    HISTORICO_JSON.write_text(json.dumps(historico, ensure_ascii=False, indent=2), encoding="utf-8")


def registrar_tema_no_historico(dados_tema: dict):
    """Garante que qualquer vídeo publicado tenha seu registro permanente preservado."""
    historico = carregar_historico()
    vid = dados_tema.get("videoId") or dados_tema.get("id")
    url = dados_tema.get("url")
    if not url and vid:
        url = f"https://youtu.be/{vid}"

    # Evita duplicatas pelo URL ou videoId
    for item in historico:
        if (vid and item.get("videoId") == vid) or (url and item.get("url") == url):
            return

    titulo_limpo = str(dados_tema.get("title") or dados_tema.get("titulo") or "").lower()
    tipo_decl = str(dados_tema.get("tipo") or "").lower()
    registro = {
        "tema": dados_tema.get("tema") or dados_tema.get("searchTerm") or "Tema Publicado",
        "prefixo": dados_tema.get("prefixo") or dados_tema.get("prefix") or "",
        "titulo": dados_tema.get("title") or dados_tema.get("titulo") or "",
        "videoId": vid,
        "url": url,
        "publicadoEm": dados_tema.get("enviadoEm") or dados_tema.get("publicadoEm") or "",
        "status": "agendado" if dados_tema.get("publishAt") else (dados_tema.get("privacyStatus") or "public"),
        "publishAt": dados_tema.get("publishAt"),
        "canal_id": dados_tema.get("canal_id") or os.environ.get("VIDEO_MAKER_CHANNEL") or "jhonatan-satiro",
        "tipo": "shorts" if ("shorts" in tipo_decl or "#shorts" in titulo_limpo) else "longo"
    }
    historico.append(registro)
    salvar_historico(historico)
    print(f"> [limpeza] 📝 Histórico atualizado: {registro['titulo']} ({registro['url']})")


def calcular_tamanho_pasta(pasta: Path) -> int:
    total = 0
    if pasta.exists():
        for root, dirs, files in os.walk(pasta):
            for f in files:
                fp = Path(root) / f
                try:
                    total += fp.stat().st_size
                except Exception:
                    pass
    return total


MIDIA_PESADA = ("*.mp4", "*.mov", "*-original.png", "*-converted.png", "*-sentence.png", "*-sub*.png",
                "mat_*.png", "short_img_*.png", "*-voice.mp3", "shorts-voice*.mp3", "*.wav")


def _ler_json(p: Path) -> dict:
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def arquivos_em_revisao() -> set[str]:
    """Vídeos que estão na fila de revisão do app e AINDA NÃO foram publicados: nunca podem ser apagados."""
    protegidos: set[str] = set()
    for it in _ler_json(CONTENT_DIR / "fila-revisao.json").get("itens", []) or []:
        if it.get("arquivo") and not (it.get("status") == "publicado" and it.get("url")):
            try:
                protegidos.add(str(Path(it["arquivo"]).resolve()).lower())
            except Exception:
                pass
    return protegidos


def pasta_realmente_publicada(pasta: Path) -> bool:
    """Só vale o recibo gravado pelo upload DAQUELA pasta: youtube-publicado.json + controle.json com o
    mesmo videoId. (Um recibo copiado de outro vídeo não tem o controle.json correspondente.)"""
    recibo = _ler_json(pasta / "youtube-publicado.json")
    ctrl = _ler_json(pasta / "controle.json")
    vid = recibo.get("videoId")
    return bool(vid) and ctrl.get("status") == "publicado" and ctrl.get("videoId") == vid


def _tema_casa_pasta(tema: str, pasta: Path) -> bool:
    """Casa um tema com uma pasta de trabalho sem falsos positivos de substring.

    CORRIGIDO (frente C, 05/12/2026): o casamento antigo era `tema in nome_da_pasta`
    — um tema curto (ou prefixo de outro tema) casava com qualquer pasta cujo nome
    o contivesse e marcava a pasta como publicada. Agora exige que o slug do tema
    seja prefixo do nome da pasta OU que o searchTerm do content.json da pasta
    seja exatamente o tema.
    """
    t_norm = (tema or "").strip().lower().replace(" ", "-")
    if not t_norm:
        return False
    nome = pasta.name.lower()
    if nome.startswith(t_norm) or nome == t_norm:
        return True
    cf = pasta / "content.json"
    if cf.exists():
        try:
            st = json.loads(cf.read_text(encoding="utf-8")).get("searchTerm") or ""
            if st.strip().lower().replace(" ", "-") == t_norm:
                return True
        except Exception:
            pass
    return False


def publicacao_confirmada(pasta: Path) -> bool:
    """Publicação confirmada por recibo+controle casados OU pelo videoId do recibo
    presente no histórico oficial. CORRIGIDO (frente C, 05/12/2026): antes, a etapa 1
    de content/temas/ confiava só no youtube-publicado.json — e o próprio youtube.js
    já documentou recibos copiados para a pasta do vídeo errado; uma pasta podia ser
    apagada sem nunca ter sido publicada."""
    if pasta_realmente_publicada(pasta):
        return True
    recibo = _ler_json(pasta / "youtube-publicado.json")
    vid = recibo.get("videoId")
    if not vid:
        return False
    try:
        return any(h.get("videoId") == vid for h in carregar_historico())
    except Exception:
        return False


def limpar_midia_da_pasta(pasta: Path, protegidos: set[str]) -> tuple[int, int]:
    """Apaga a mídia pesada de UMA pasta de vídeo já publicada (metadados, thumbnail e recibos ficam)."""
    liberado = removidos = 0
    for padrao in MIDIA_PESADA:
        for arq in pasta.rglob(padrao):
            try:
                if str(arq.resolve()).lower() in protegidos:
                    continue
                tam = arq.stat().st_size
                arq.unlink()
                liberado += tam
                removidos += 1
            except Exception:
                pass
    return liberado, removidos


def _tem_arquivo_protegido(pasta: Path, protegidos: set[str]) -> bool:
    # Alguma coisa desta pasta é vídeo ainda na fila de revisão (não publicado)
    return any(str(f.resolve()).lower() in protegidos for f in pasta.rglob("*") if f.is_file())


def limpar_tudo_pos_publicacao():
    print("\n" + "=" * 70)
    print("   LIMPEZA AUTOMÁTICA DE LIXO E TEMAS JÁ PUBLICADOS NO YOUTUBE")
    print("=" * 70)

    bytes_liberados = 0
    pastas_removidas = 0
    arquivos_removidos = 0
    protegidos = arquivos_em_revisao()

    # 1. Verifica e limpa pastas de trabalho em content/temas/
    if TEMAS_DIR.exists():
        for item in list(TEMAS_DIR.iterdir()):
            if not item.is_dir():
                continue

            pub_file = item / "youtube-publicado.json"
            content_file = item / "content.json"
            deve_apagar = False
            dados_pub = {}

            if pub_file.exists():
                try:
                    dados_pub = json.loads(pub_file.read_text(encoding="utf-8"))
                    # CORRIGIDO (frente C, 05/12/2026): recibo isolado não prova
                    # publicação (recibos já foram copiados para pastas erradas).
                    if publicacao_confirmada(item):
                        deve_apagar = True
                except Exception:
                    pass

            if not deve_apagar and ULTIMO_UPLOAD_JSON.exists():
                try:
                    ult = json.loads(ULTIMO_UPLOAD_JSON.read_text(encoding="utf-8"))
                    if content_file.exists():
                        cf = json.loads(content_file.read_text(encoding="utf-8"))
                        if cf.get("searchTerm") and _tema_casa_pasta(cf["searchTerm"], item):
                            dados_pub = ult
                            dados_pub["tema"] = cf["searchTerm"]
                            deve_apagar = True
                except Exception:
                    pass

            if not deve_apagar:
                historico = carregar_historico()
                for h in historico:
                    t_norm = h.get("tema", "").lower().replace(" ", "-")
                    if t_norm and _tema_casa_pasta(h.get("tema", ""), item) and h.get("status") in ("public", "agendado"):
                        deve_apagar = True
                        dados_pub = h
                        break

            if deve_apagar:
                if content_file.exists():
                    try:
                        cf = json.loads(content_file.read_text(encoding="utf-8"))
                        dados_pub["tema"] = dados_pub.get("tema") or cf.get("searchTerm")
                        dados_pub["prefixo"] = dados_pub.get("prefixo") or cf.get("prefix")
                    except Exception:
                        pass
                registrar_tema_no_historico(dados_pub)

                # Se a pasta é de trabalho de shorts temporário, remove por completo
                if "_shorts_" in item.name:
                    tam = calcular_tamanho_pasta(item)
                    bytes_liberados += tam
                    shutil.rmtree(item, ignore_errors=True)
                    pastas_removidas += 1
                    print(f"> [limpeza] 🗑️ Pasta temporária de shorts excluída: {item.name}")
                else:
                    # Limpa mídias pesadas dentro da pasta do tema
                    for m in item.glob("*.mp4"):
                        try:
                            tam = m.stat().st_size
                            m.unlink()
                            bytes_liberados += tam
                            arquivos_removidos += 1
                        except Exception:
                            pass
                    print(f"> [limpeza] 📁 Pasta do tema limpa e preservada: {item.name}")

    # 2. Limpeza de resíduos e mídias pesadas na raiz de content/
    padroes_lixo_content = [
        "temp-visual.mp4", "temp-muxed.mp4",
        "temp_shorts_raw.mp4", "temp_shorts_*.mp4", "soundtrack*.wav", "soundtrack*.mp3",
        "*.tmp", "*.sapi.wav", "bgm*.wav", "*-avatar.mp4", "*-broll.mp4",
        "*-original.png", "*-converted.png", "*-sentence.png", "*-sub*.png",
        "*-voice.mp3", "*-timings.json", "intro-voice.mp3", "outro-voice.mp3",
        "intro-timings.json", "outro-timings.json", "youtube-override.json"
    ]
    for padrao in padroes_lixo_content:
        for p in CONTENT_DIR.glob(padrao):
            try:
                tam = p.stat().st_size
                p.unlink()
                bytes_liberados += tam
                arquivos_removidos += 1
            except Exception:
                pass

    # Se não há vídeo aguardando revisão pelo usuário, limpa output.mp4 residual em content/
    fila_rev = CONTENT_DIR / "fila-revisao.json"
    tem_revisao_pendente = False
    if fila_rev.exists():
        try:
            d_rev = json.loads(fila_rev.read_text(encoding="utf-8"))
            # CORRIGIDO (frente C, 05/12/2026): antes, QUALQUER item na fila (mesmo
            # todos já publicados) bloqueava a limpeza para sempre. Só itens ainda
            # não publicados contam como revisão pendente.
            tem_revisao_pendente = any(
                not (it.get("status") == "publicado" and it.get("url"))
                for it in (d_rev.get("itens") or [])
            )
        except Exception:
            pass

    if not tem_revisao_pendente:
        for arq_saida in ("output.mp4", "output.mov"):
            p_out = CONTENT_DIR / arq_saida
            if p_out.exists():
                try:
                    tam = p_out.stat().st_size
                    p_out.unlink()
                    bytes_liberados += tam
                    arquivos_removidos += 1
                except Exception:
                    pass

    # Subpasta unique_shots residual na raiz
    shots_root = CONTENT_DIR / "unique_shots"
    if shots_root.exists():
        tam = calcular_tamanho_pasta(shots_root)
        bytes_liberados += tam
        shutil.rmtree(shots_root, ignore_errors=True)

    # 3. Limpeza de mídias pesadas em pastas de campanhas/vídeos já publicados em videos/ (suporta multi-canal)
    videos_dir = ROOT_DIR / "videos"
    if videos_dir.exists():
        historico = carregar_historico()
        alvos_videos = _listar_pastas_temas_raiz(videos_dir)

        for p in alvos_videos:
            if not p.is_dir():
                continue

            camp_file = p / "campanha.json"
            ctrl_file = p / "controle.json"

            # Pasta de tema/campanha: apaga à força apenas subpastas cuja publicação já foi confirmada.
            if camp_file.exists() or p.name.endswith("_campanha") or (p / "video_longo").exists() or (p / "shorts").exists():
                subpastas = [d for d in p.rglob("*") if d.is_dir() and (d / "youtube-publicado.json").exists()]
                for sub in subpastas:
                    if pasta_realmente_publicada(sub) and not _tem_arquivo_protegido(sub, protegidos):
                        tam_sub = _apagar(sub)
                        if tam_sub > 0:
                            bytes_liberados += tam_sub
                            pastas_removidas += 1
                            print(f"> [limpeza] 🗑️ Vídeo já publicado removido: {sub.relative_to(videos_dir)}")
                if p.exists() and not any(p.rglob("*.mp4")) and not any(p.rglob("youtube-publicado.json")) and not _tem_arquivo_protegido(p, protegidos):
                    tam_p = _apagar(p)
                    if tam_p > 0:
                        bytes_liberados += tam_p
                        pastas_removidas += 1
                continue

            # Pastas sem confirmação de publicação nunca são removidas automaticamente por tempo.
            if _tem_arquivo_protegido(p, protegidos):
                print(f"> [limpeza] ⏭ Mantida (em revisão): videos/{p.name}")
                continue
            if not pasta_realmente_publicada(p):
                ctrl_ok = False
                if ctrl_file.exists():
                    c_data = _ler_json(ctrl_file)
                    ctrl_ok = bool(c_data.get("status") == "publicado" and (c_data.get("videoId") or c_data.get("url")))
                if not ctrl_ok:
                    continue

            tam = _apagar(p)
            bytes_liberados += tam
            pastas_removidas += 1

        # Remove pastas pai que ficaram vazias após exclusão dos vídeos publicados (preserva videos/)
        for d_vazio in sorted([x for x in videos_dir.rglob("*") if x.is_dir()], key=lambda x: len(x.parts), reverse=True):
            try:
                if d_vazio.exists() and not any(d_vazio.iterdir()):
                    d_vazio.rmdir()
            except Exception:
                pass

    # 4. Limpeza de logs de teste na raiz do projeto
    for p in ROOT_DIR.glob("scratch_*.log"):
        try:
            p.unlink()
            arquivos_removidos += 1
        except Exception:
            pass
    for p in ROOT_DIR.glob("scratch_*.py"):
        try:
            p.unlink()
            arquivos_removidos += 1
        except Exception:
            pass

    mb_total = round(bytes_liberados / (1024 * 1024), 2)
    print("\n" + "=" * 70)
    print("   ✅ LIMPEZA CONCLUÍDA COM SUCESSO!")
    print(f"   Pastas de temas publicados excluídas: {pastas_removidas}")
    print(f"   Arquivos residuais removidos: {arquivos_removidos}")
    print(f"   Espaço total liberado no disco: {mb_total} MB")
    print("   Ativos oficiais em assets/ preservados 100% intactos.")
    print("=" * 70 + "\n")


# ==============================================================================
# LIMPEZA FORÇADA DE MANUTENÇÃO (botão único "Limpeza Forçada (Force)" do app)
#   python robots/limpar_publicados.py --force   -> apaga à força via PowerShell
#       (Remove-Item -Recurse -Force) item a item TODO o conteúdo e material gerado
#       (videos/, content/temas/, temporários, fila de revisão e content.json).
#       Mantém histórico, canais, auditoria, configurações, radar, reserva,
#       credenciais e assets/.
# ==============================================================================
PRESERVAR_EM_CONTENT = {
    "app-config.json", "historico-temas.json", "radar-temas.json", "radar-temas.md", "temas-reserva.txt",
    "temas-ignorados.json", "avatar_colab_config.json", "readme.md", "fila-revisao.json", "campanha-ativa.json",
    "ultimo-upload.json", "canais.json", "historico-auditoria-ia.json", "cache_traducoes.json",
    "series_continuidade", "monetization-audit.json", "relatorio-orquestrador.json",
    "orquestrador-memoria.json", "aprendizado-canais.json", "desempenho-canais.json",
    "desempenho-historico.json", "analytics-canais.json", "plano-15-dias.json",
    "agentes-por-canal.json", "integracao-status.json", "playlists-cache.json",
    "rodada-canais-ultima.json", "rodada-longos-ultima.json", "rodada-campanhas-ultima.json",
}
LIXO_EM_QUALQUER_PASTA = (
    "temp-visual.mp4", "temp-muxed.mp4", "temp_shorts_*.mp4", "temp_raw_*", "*.ffmpeg.log", "narracao-mix.wav",
    "soundtrack-original.wav", "publicar_shorts.js", "*.tmp", "*.sapi.wav", "clipe_bruto_*", "short_bruto.mp4",
    "output.mov",
)
VIDEO_FINAL = ("output.mp4", "shorts.mp4")
EM_USO_HA_MENOS_DE = 30 * 60          # mantido apenas para compatibilidade legada


def _apagar_powershell_force(alvos: list[Path]):
    """Deleta arquivos ou pastas à força usando PowerShell Remove-Item -Recurse -Force."""
    if os.name != "nt" or not alvos:
        return
    existentes = [str(a).replace("'", "''") for a in alvos if a.exists()]
    if not existentes:
        return
    lista_ps = "@(" + ", ".join(f"'{p}'" for p in existentes) + ")"
    cmd_ps = (
        f"foreach ($p in {lista_ps}) {{ "
        "if (Test-Path -LiteralPath $p) { "
        "Remove-Item -LiteralPath $p -Recurse -Force -ErrorAction SilentlyContinue "
        "} }"
    )
    try:
        subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", cmd_ps],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=SEM_JANELA,
            timeout=45,
        )
    except Exception:
        pass


def _apagar(alvo: Path) -> int:
    """Apaga arquivo ou pasta à força (PowerShell -Force + remoção somente-leitura). Devolve bytes liberados."""
    import stat
    if not alvo.exists():
        return 0
    tam = calcular_tamanho_pasta(alvo) if alvo.is_dir() else alvo.stat().st_size

    _apagar_powershell_force([alvo])
    if not alvo.exists():
        return tam

    def forcar(func, caminho, _exc):
        try:
            os.chmod(caminho, stat.S_IWRITE)
            func(caminho)
        except Exception:
            pass
    try:
        if alvo.is_dir():
            shutil.rmtree(alvo, onerror=forcar)
        else:
            try:
                alvo.unlink()
            except PermissionError:
                os.chmod(alvo, stat.S_IWRITE)
                alvo.unlink()
    except Exception:
        pass
    return 0 if alvo.exists() else tam


def _mexida_ha_pouco(pasta: Path) -> bool:
    import time
    try:
        ultima = max((f.stat().st_mtime for f in pasta.rglob("*") if f.is_file()), default=pasta.stat().st_mtime)
        return (time.time() - ultima) < EM_USO_HA_MENOS_DE
    except Exception:
        return True


def _listar_pastas_temas_raiz(videos_dir: Path) -> list[Path]:
    """Lista pastas de tema em videos/<tema>, videos/<canal>/<tema> e videos/canais/<cid>/<tema>."""
    if not videos_dir.exists():
        return []
    out: list[Path] = []

    def _eh_pasta_tema(p: Path) -> bool:
        return (
            (p / "campanha.json").exists()
            or (p / "controle.json").exists()
            or (p / "youtube-publicado.json").exists()
            or (p / "video_longo").is_dir()
            or (p / "shorts").is_dir()
        )

    for d in sorted(videos_dir.iterdir()):
        if not d.is_dir():
            continue
        if d.name == "canais":
            for ch_dir in sorted(d.iterdir()):
                if ch_dir.is_dir():
                    out.extend([t for t in sorted(ch_dir.iterdir()) if t.is_dir()])
        elif _eh_pasta_tema(d):
            out.append(d)
        else:
            subs = [t for t in sorted(d.iterdir()) if t.is_dir()]
            if subs and any(_eh_pasta_tema(t) for t in subs):
                out.extend(subs)
            else:
                out.append(d)
    return out


def _pastas_de_video(videos_dir: Path) -> list[Path]:
    """Toda pasta individual de vídeo: .../video_longo e .../shorts/parte_N (+ formatos antigos numerados)."""
    achadas = []
    for tema in _listar_pastas_temas_raiz(videos_dir):
        if not tema.is_dir():
            continue
        for d in [tema / "video_longo", *sorted((tema / "shorts").glob("parte_*"))]:
            if d.is_dir():
                achadas.append(d)
    return achadas


def limpeza_bruta(total: bool = True) -> dict:
    """Executa a limpeza única e forçada (PowerShell Remove-Item -Recurse -Force) item a item."""
    print("\n" + "=" * 70)
    print("   🔥 LIMPEZA FORÇADA DE MANUTENÇÃO (PowerShell Remove-Item -Force)")
    print("=" * 70)
    liberado = 0
    feitos: list[str] = []

    def nota(txt: str, n_bytes: int):
        nonlocal liberado
        if n_bytes > 0:
            liberado += n_bytes
            feitos.append(txt)
            print(f"> [limpeza-force] 🗑️ Apagado à força: {txt} ({n_bytes / 1_048_576:.2f} MB)")

    videos_dir = ROOT_DIR / "videos"
    if total:
        for nome in ("fila-revisao.json", "campanha-ativa.json", "ultimo-upload.json", "youtube-override.json"):
            nota(f"content/{nome}", _apagar(CONTENT_DIR / nome))
    protegidos = set() if total else arquivos_em_revisao()

    # 1) Registra/limpa residuais publicados confirmados
    try:
        limpar_tudo_pos_publicacao()
    except Exception as err:
        print(f"> [limpeza-force] aviso na etapa de publicados: {err}")

    # 2) content/: remove à força TODOS os materiais gerados (sem pular pastas recentes)
    if CONTENT_DIR.exists():
        for item in sorted(list(CONTENT_DIR.iterdir()), key=lambda x: x.name.lower()):
            nome = item.name.lower()
            if nome in PRESERVAR_EM_CONTENT or nome.startswith(("jhonatan-avatar", "banner-", "temas-reserva-", "comentario-canal", "historico_midias_")):
                continue
            if not total and item.name == "output.mp4" and protegidos:
                continue
            nota(f"content/{item.name}", _apagar(item))

    # 3) videos/: remove à força item a item TODO o conteúdo gerado (suporta videos/<tema>, videos/<canal>/<tema> e videos/canais/<cid>/<tema>)
    if videos_dir.exists():
        if total:
            for item in sorted(list(videos_dir.iterdir()), key=lambda x: x.name.lower()):
                if item.is_dir():
                    for sub in sorted(list(item.iterdir()), key=lambda x: x.name.lower()):
                        nota(f"videos/{item.name}/{sub.name}", _apagar(sub))
                    nota(f"videos/{item.name}", _apagar(item))
                else:
                    nota(f"videos/{item.name}", _apagar(item))
        else:
            for padrao in LIXO_EM_QUALQUER_PASTA:
                for arq in videos_dir.rglob(padrao):
                    nota(f"temporário {arq.relative_to(videos_dir)}", _apagar(arq))
        for d in sorted([p for p in videos_dir.rglob("*") if p.is_dir()], key=lambda p: len(p.parts), reverse=True):
            _apagar_powershell_force([d]) if not any(d.iterdir()) else None
            try:
                if d.exists() and not any(d.iterdir()):
                    d.rmdir()
            except Exception:
                pass

    # 4) raiz do projeto, output/, temp/: content.json do último vídeo, mídias geradas soltas, __pycache__ e logs
    if total:
        nota("content.json (estado do último vídeo)", _apagar(ROOT_DIR / "content.json"))
        for extra_dir in ("output", "temp"):
            ed = ROOT_DIR / extra_dir
            if ed.exists():
                nota(f"{extra_dir}/", _apagar(ed))
        for padrao_mid in ("*.mp4", "*.mov", "*.wav", "*.mp3", "*.srt", "*.png", "*.jpg"):
            for arq_m in ROOT_DIR.glob(padrao_mid):
                if arq_m.name.lower().startswith(("avatar", "logo", "banner")):
                    continue
                nota(arq_m.name, _apagar(arq_m))
    for cache in ROOT_DIR.rglob("__pycache__"):
        if "node_modules" not in cache.parts:
            nota(f"cache {cache.relative_to(ROOT_DIR)}", _apagar(cache))
    for padrao in ("scratch_*.log", "scratch_*.py", "*.tmp"):
        for arq in ROOT_DIR.glob(padrao):
            nota(arq.name, _apagar(arq))
    logs = ROOT_DIR / "logs"
    if logs.exists():
        for arq in sorted(list(logs.glob("*.log"))):
            nota(f"logs/{arq.name}", _apagar(arq))

    mb = round(liberado / 1_048_576, 1)
    print("\n" + "=" * 70)
    print(f"   ✅ LIMPEZA FORÇADA CONCLUÍDA: {len(feitos)} itens removidos, {mb} MB liberados nesta etapa")
    print("   Preservados: histórico, canais, auditoria, configurações, radar, temas de reserva, credenciais e assets/.")
    print("=" * 70 + "\n")
    return {"itens": len(feitos), "mb": mb}


def limpeza_forcada_completa() -> dict:
    return limpeza_bruta(total=True)


if __name__ == "__main__":
    if "--force" in sys.argv or "--total" in sys.argv or "--bruta" in sys.argv:
        limpeza_bruta(total=True)
    else:
        limpar_tudo_pos_publicacao()
