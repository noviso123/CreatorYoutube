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
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
CONTENT_DIR = ROOT_DIR / "content"
TEMAS_DIR = CONTENT_DIR / "temas"
HISTORICO_JSON = CONTENT_DIR / "historico-temas.json"
ULTIMO_UPLOAD_JSON = CONTENT_DIR / "ultimo-upload.json"
ASSETS_DIR = ROOT_DIR / "assets"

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
                    if dados_pub.get("videoId") or dados_pub.get("url"):
                        deve_apagar = True
                except Exception:
                    pass

            if not deve_apagar and ULTIMO_UPLOAD_JSON.exists():
                try:
                    ult = json.loads(ULTIMO_UPLOAD_JSON.read_text(encoding="utf-8"))
                    if content_file.exists():
                        cf = json.loads(content_file.read_text(encoding="utf-8"))
                        if cf.get("searchTerm") and (cf["searchTerm"].lower() in item.name.lower()):
                            dados_pub = ult
                            dados_pub["tema"] = cf["searchTerm"]
                            deve_apagar = True
                except Exception:
                    pass

            if not deve_apagar:
                historico = carregar_historico()
                for h in historico:
                    t_norm = h.get("tema", "").lower().replace(" ", "-")
                    if t_norm and t_norm in item.name.lower() and h.get("status") in ("public", "agendado"):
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
            if d_rev.get("itens"):
                tem_revisao_pendente = True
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

    # 3. Limpeza de mídias pesadas em pastas de campanhas/vídeos já publicados em videos/
    videos_dir = ROOT_DIR / "videos"
    if videos_dir.exists():
        historico = carregar_historico()
        for p in list(videos_dir.iterdir()):
            if not p.is_dir():
                continue

            camp_file = p / "campanha.json"
            ctrl_file = p / "controle.json"

            # Pasta de tema/campanha: limpa SÓ a mídia das subpastas cujo vídeo foi realmente publicado.
            # Antes: bastava UM vídeo do tema estar no histórico para apagar todos os .mp4 da campanha —
            # ao publicar o 1º vídeo, os outros 3 (ainda na fila) eram apagados e nunca subiam.
            if camp_file.exists() or p.name.endswith("_campanha") or (p / "video_longo").exists() or (p / "shorts").exists():
                subpastas = [d for d in p.rglob("*") if d.is_dir() and (d / "youtube-publicado.json").exists()]
                for sub in subpastas:
                    if pasta_realmente_publicada(sub):
                        lib, rem = limpar_midia_da_pasta(sub, protegidos)
                        bytes_liberados += lib
                        arquivos_removidos += rem
                        if rem:
                            print(f"> [limpeza] 🧹 Mídia do vídeo já publicado removida: {sub.relative_to(videos_dir)} ({rem} arquivos)")
                continue

            # Pastas permanentes organizadas de temas NUNCA são apagadas pela limpeza pós-publicação
            if (p / "video_longo").exists() or (p / "shorts").exists() or camp_file.exists() or any(p.glob("*short*")) or any(p.glob("*.mp4")):
                continue

            # Sem controle.json não dá para saber se é produção em andamento: mantém
            if not ctrl_file.exists():
                print(f"> [limpeza] ⏭ Mantida (sem controle.json): videos/{p.name}")
                continue
            # Produção em andamento, pasta mexida há pouco ou vídeo ainda na fila de revisão: mantém
            if _mexida_ha_pouco(p) or _tem_arquivo_protegido(p, protegidos):
                print(f"> [limpeza] ⏭ Mantida (em uso ou em revisão): videos/{p.name}")
                continue
            # regra do pasta_video.py (1 h após público / 24 h sem publicar):
            try:
                import datetime as _dt
                c = json.loads(ctrl_file.read_text(encoding="utf-8"))
                limite_str = c.get("excluirApos")
                if limite_str and _dt.datetime.now(_dt.timezone.utc) < _dt.datetime.fromisoformat(limite_str):
                    continue
            except Exception:
                continue

            tam = calcular_tamanho_pasta(p)
            bytes_liberados += tam
            shutil.rmtree(p, ignore_errors=True)
            pastas_removidas += 1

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
    print(f"   ✅ LIMPEZA CONCLUÍDA COM SUCESSO!")
    print(f"   Pastas de temas publicados excluídas: {pastas_removidas}")
    print(f"   Arquivos residuais removidos: {arquivos_removidos}")
    print(f"   Espaço total liberado no disco: {mb_total} MB")
    print(f"   Ativos oficiais em assets/ preservados 100% intactos.")
    print("=" * 70 + "\n")


# ==============================================================================
# LIMPEZA BRUTA (botão "Limpar Lixos e Espaço" do app)
#   python robots/limpar_publicados.py --bruta   -> lixo, temporários, duplicatas antigas, gerações que falharam,
#                                                   mídia de vídeos já publicados. NÃO apaga vídeo pronto não publicado.
#   python robots/limpar_publicados.py --total   -> tudo acima + TODOS os vídeos gerados (publicados ou não) e a fila
#                                                   de revisão. Mantém histórico, configurações, radar, reserva,
#                                                   credenciais e assets.
# ==============================================================================
PRESERVAR_EM_CONTENT = {
    "app-config.json", "historico-temas.json", "radar-temas.json", "radar-temas.md", "temas-reserva.txt",
    "temas-ignorados.json", "avatar_colab_config.json", "readme.md", "fila-revisao.json", "campanha-ativa.json",
    "ultimo-upload.json",
}
LIXO_EM_QUALQUER_PASTA = (
    "temp-visual.mp4", "temp-muxed.mp4", "temp_shorts_*.mp4", "temp_raw_*", "*.ffmpeg.log", "narracao-mix.wav",
    "soundtrack-original.wav", "publicar_shorts.js", "*.tmp", "*.sapi.wav", "clipe_bruto_*", "short_bruto.mp4",
    "output.mov",
)
VIDEO_FINAL = ("output.mp4", "shorts.mp4")
EM_USO_HA_MENOS_DE = 30 * 60          # s: pasta mexida há menos de 30 min pode ser de uma geração em andamento


def _apagar(alvo: Path) -> int:
    """Apaga arquivo ou pasta à força (tira somente-leitura). Devolve os bytes liberados."""
    import stat
    if not alvo.exists():
        return 0
    tam = calcular_tamanho_pasta(alvo) if alvo.is_dir() else alvo.stat().st_size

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


def _pastas_de_video(videos_dir: Path) -> list[Path]:
    """Toda pasta individual de vídeo: .../video_longo e .../shorts/parte_N (+ formatos antigos numerados)."""
    achadas = []
    for tema in videos_dir.iterdir() if videos_dir.exists() else []:
        if not tema.is_dir():
            continue
        for d in [tema / "video_longo", *sorted((tema / "shorts").glob("parte_*"))]:
            if d.is_dir():
                achadas.append(d)
    return achadas


def limpeza_bruta(total: bool = False) -> dict:
    import time
    print("\n" + "=" * 70)
    print("   LIMPEZA TOTAL (apaga também os vídeos gerados)" if total else "   LIMPEZA BRUTA DE LIXO E ESPAÇO")
    print("=" * 70)
    liberado = 0
    feitos: list[str] = []

    def nota(txt: str, n_bytes: int):
        nonlocal liberado
        if n_bytes > 0:
            liberado += n_bytes
            feitos.append(txt)
            print(f"> [limpeza] 🗑️ {txt} ({n_bytes / 1_048_576:.1f} MB)")

    videos_dir = ROOT_DIR / "videos"
    if total:
        for nome in ("fila-revisao.json", "campanha-ativa.json"):
            _apagar(CONTENT_DIR / nome)
    protegidos = arquivos_em_revisao()

    # 1) o que a limpeza pós-publicação já faz (mídia de vídeos publicados, sobras em content/)
    try:
        limpar_tudo_pos_publicacao()
    except Exception as err:
        print(f"> [limpeza] aviso na etapa de publicados: {err}")

    # 2) content/: tudo que não for configuração/histórico é material de trabalho de vídeos antigos
    if CONTENT_DIR.exists():
        for item in list(CONTENT_DIR.iterdir()):
            nome = item.name.lower()
            if nome in PRESERVAR_EM_CONTENT or nome.startswith(("jhonatan-avatar", "banner-")):
                continue
            if item.name == "output.mp4" and protegidos and not total:
                continue                                    # há vídeo em revisão: mantém a cópia de visualização
            if _mexida_ha_pouco(item):
                print(f"> [limpeza] ⏭ Mantido (mexido há pouco, pode ser geração em andamento): content/{item.name}")
                continue
            nota(f"content/{item.name}", _apagar(item))

    # 3) videos/: temporários, duplicatas do formato antigo, gerações que falharam e pastas vazias
    if videos_dir.exists():
        if total:
            for item in list(videos_dir.iterdir()):
                if _mexida_ha_pouco(item):
                    print(f"> [limpeza] ⏭ Mantido (mexido há pouco, pode ser geração em andamento): videos/{item.name}")
                    continue
                nota(f"videos/{item.name}", _apagar(item))
        else:
            for padrao in LIXO_EM_QUALQUER_PASTA:
                for arq in videos_dir.rglob(padrao):
                    if not _mexida_ha_pouco(arq.parent):
                        nota(f"temporário {arq.relative_to(videos_dir)}", _apagar(arq))
            for tema in [d for d in videos_dir.iterdir() if d.is_dir()]:
                # duplicatas do formato antigo (0_documentario_longo, 1_short_parte1...) e _fila_imagens
                for velha in [*tema.glob("0_documentario_longo"), *tema.glob("[1-9]_short_parte*"), *tema.rglob("_fila_imagens")]:
                    tem_video_em_fila = any(str(m.resolve()).lower() in protegidos for m in velha.rglob("*.mp4"))
                    if velha.is_dir() and not tem_video_em_fila and not _mexida_ha_pouco(velha):
                        nota(f"duplicata antiga videos/{velha.relative_to(videos_dir)}", _apagar(velha))
            for pasta in _pastas_de_video(videos_dir):
                tem_final = any((pasta / v).exists() and (pasta / v).stat().st_size > 200_000 for v in VIDEO_FINAL)
                if tem_final or pasta_realmente_publicada(pasta) or _mexida_ha_pouco(pasta):
                    continue
                # geração que falhou/foi interrompida: sobrou só material sem vídeo final
                nota(f"geração incompleta videos/{pasta.relative_to(videos_dir)}", _apagar(pasta))
            # vídeos soltos na raiz de videos/ (formato antigo: videos/short_<tema>.mp4)
            for solto in videos_dir.glob("*.mp4"):
                if str(solto.resolve()).lower() not in protegidos and (time.time() - solto.stat().st_mtime) > EM_USO_HA_MENOS_DE:
                    nota(f"vídeo solto videos/{solto.name}", _apagar(solto))
        # pastas vazias (de baixo para cima)
        for d in sorted([p for p in videos_dir.rglob("*") if p.is_dir()], key=lambda p: len(p.parts), reverse=True):
            try:
                if not any(d.iterdir()):
                    d.rmdir()
            except Exception:
                pass

    # 4) raiz do projeto: caches, rascunhos e logs velhos
    if total:
        nota("content.json (estado do último vídeo)", _apagar(ROOT_DIR / "content.json"))
    for cache in ROOT_DIR.rglob("__pycache__"):
        if "node_modules" not in cache.parts:
            nota(f"cache {cache.relative_to(ROOT_DIR)}", _apagar(cache))
    for padrao in ("scratch_*.log", "scratch_*.py", "*.tmp"):
        for arq in ROOT_DIR.glob(padrao):
            nota(arq.name, _apagar(arq))
    logs = ROOT_DIR / "logs"
    if logs.exists():
        limite = time.time() - 14 * 86400
        for arq in logs.glob("*.log"):
            if total or arq.stat().st_mtime < limite:
                nota(f"logs/{arq.name}", _apagar(arq))

    mb = round(liberado / 1_048_576, 1)
    print("\n" + "=" * 70)
    print(f"   ✅ LIMPEZA {'TOTAL' if total else 'BRUTA'} CONCLUÍDA: {len(feitos)} itens removidos, {mb} MB liberados nesta etapa")
    print("   Preservados: histórico, configurações, radar, temas de reserva, credenciais e assets/."
          + ("" if total else " Vídeos prontos ainda não publicados também."))
    print("=" * 70 + "\n")
    return {"itens": len(feitos), "mb": mb}


if __name__ == "__main__":
    if "--total" in sys.argv:
        limpeza_bruta(total=True)
    elif "--bruta" in sys.argv:
        limpeza_bruta(total=False)
    else:
        limpar_tudo_pos_publicacao()
