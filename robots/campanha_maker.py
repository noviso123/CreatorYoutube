#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==============================================================================
   GERADOR DE CAMPANHA COMPLETA: VÍDEO LONGO (12+ MIN) + TRILOGIA DE SHORTS
==============================================================================
Orquestra a produção do pacote completo sobre um tema:
1. Vídeo Longo Documental 16:9 (>= 12 minutos) com arcos e missões
2. Trilogia de YouTube Shorts Verticais 9:16 (Parte 1, Parte 2 e Parte 3 >= 60s cada)
3. A Parte 3 e as descrições dos Shorts direcionam diretamente ao Documentário Longo!

UMA PASTA POR VÍDEO (sem cópias duplicadas):
    videos/<tema>/video_longo/        output.mp4, youtube-thumbnail.jpg, youtube-metadata.json, content.json
    videos/<tema>/video_longo/materiais/   fotos, ângulos extras, cartões, vozes, tempos e tomadas DESTE vídeo
    videos/<tema>/shorts/parte_1/     shorts.mp4, shorts-capa.jpg, youtube-metadata.json
    videos/<tema>/shorts/parte_1/materiais/   fotos, clipes, voz, avatar e trilhas DESTE Short
    videos/<tema>/shorts/parte_2/ ...  videos/<tema>/shorts/parte_3/ ...
    videos/<tema>/campanha.json       resumo dos 4 vídeos (fila de revisão do app)

Códigos de saída: 0 = tudo certo | 1 = sem tema | 2 = vídeo longo falhou |
                  5 = campanha parcial (algum Short falhou) | 6 = geração ok, mas alguma publicação não confirmou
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

# UTF-8 no Windows
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ROOT_DIR = Path(__file__).resolve().parent.parent
CONTENT_DIR = ROOT_DIR / "content"
VIDEOS_DIR = ROOT_DIR / "videos"
PYTHON = sys.executable.replace("pythonw.exe", "python.exe")
SEM_JANELA = 0x08000000 if os.name == "nt" else 0
TAMANHO_MINIMO_VIDEO = 200_000          # bytes: menor que isso não é um vídeo de verdade

try:
    import imageio_ffmpeg
    FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    FFMPEG = "ffmpeg"


def slugify(text: str) -> str:
    """Mesmo formato de pasta usado pelo renderizador (robots/state.js e free_engine.topic_dir)."""
    s = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-") or "sem-tema"


def ler_json(p: Path, padrao=None):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {} if padrao is None else padrao


def gravar_json(p: Path, dados) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")


def video_ok(p: Path) -> bool:
    return p.exists() and p.stat().st_size >= TAMANHO_MINIMO_VIDEO


def duracao_video(p: Path) -> float:
    try:
        r = subprocess.run([FFMPEG, "-i", str(p)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                           encoding="utf-8", errors="ignore", creationflags=SEM_JANELA)
        m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", r.stderr)
        if m:
            return round(int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)), 1)
    except Exception:
        pass
    return 0.0


def limpar_ponteiros_de_content() -> None:
    """Zera os arquivos 'do último vídeo' em content/ para um vídeo não herdar nada do anterior."""
    for nome in ("output.mp4", "output.mov", "current-topic-dir.txt", "youtube-metadata.json",
                 "youtube-override.json", "youtube-thumbnail.jpg"):
        try:
            (CONTENT_DIR / nome).unlink(missing_ok=True)
        except Exception:
            pass


def gerar_video_longo(termo: str, prefixo: str, vl_dir: Path) -> bool:
    limpar_ponteiros_de_content()
    cmd = ["node", "index.js", "--term", termo, "--prefix", prefixo, "--lang", "pt", "--tts", "auto", "--skip-upload"]
    res = subprocess.run(cmd, cwd=ROOT_DIR, env={**os.environ, "SKIP_YOUTUBE_UPLOAD": "1"})
    saida = vl_dir / "output.mp4"
    if res.returncode != 0:
        print(f"> [campanha] ❌ Falha na geração do vídeo longo (código {res.returncode}).")
        return False
    if not video_ok(saida):
        print(f"> [campanha] ❌ O renderizador terminou sem erro, mas o vídeo não está em: {saida}")
        return False
    # metadados gerados pelo youtube.js (--skip-upload) ficam na pasta do próprio vídeo
    meta_local = vl_dir / "youtube-metadata.json"
    if not meta_local.exists() and (CONTENT_DIR / "youtube-metadata.json").exists():
        gravar_json(meta_local, ler_json(CONTENT_DIR / "youtube-metadata.json"))
    gravar_json(vl_dir / "controle.json", {"tema": termo, "tipo": "longo", "status": "gerado",
                                           "criadoEm": dt.datetime.now().isoformat()})
    return True


def gerar_short(termo: str, parte: int, p_dir: Path) -> bool:
    limpar_ponteiros_de_content()
    cmd = [PYTHON, str(ROOT_DIR / "robots" / "shorts_maker.py"), "--term", termo, "--part", str(parte),
           "--forcar", "--no-publish", "--output-dir", str(p_dir)]
    res = subprocess.run(cmd, cwd=ROOT_DIR)
    saida = p_dir / "shorts.mp4"
    if res.returncode != 0:
        print(f"> [campanha] ❌ Short Parte {parte} falhou (código {res.returncode}).")
    if not video_ok(saida):
        print(f"> [campanha] ❌ Short Parte {parte} não foi gerado em: {saida}")
        return False
    thumb = p_dir / "youtube-thumbnail.jpg"
    if not thumb.exists():
        try:
            subprocess.run([FFMPEG, "-y", "-ss", "00:00:01", "-i", str(saida), "-vframes", "1", "-q:v", "2", str(thumb)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=SEM_JANELA, timeout=30)
        except Exception:
            pass
    return True


def publicar_item(item: dict, privacidade: str) -> tuple[str, str]:
    """Envia UM vídeo a partir da pasta dele. Devolve (url, tipo_de_erro)."""
    pasta = Path(item["pasta"])
    arquivo = Path(item["arquivo"])
    rotulo = item["rotulo"]
    if not video_ok(arquivo):
        print(f"> [campanha] ❌ Arquivo não encontrado para upload: {arquivo}")
        return "", "sem_arquivo"

    print(f"\n> [campanha] 🚀 Publicando {rotulo} no YouTube (@jhonatan.satiro)...")
    print(f"   Pasta: {pasta}")
    print(f"   Título: {item.get('titulo', '')}")

    # Os metadados usados no upload são os da pasta do vídeo (título/descrição/tags exclusivos)
    meta = ler_json(pasta / "youtube-metadata.json")
    meta.update(title=item.get("titulo", "").strip(), description=item.get("descricao", "").strip(),
                tags=item.get("tags", []))
    meta.setdefault("searchTerm", item.get("tema", ""))
    gravar_json(pasta / "youtube-metadata.json", meta)

    # Nada de recibo antigo: o link confirmado tem de ser o deste envio
    for alvo in (pasta / "youtube-publicado.json", CONTENT_DIR / "ultimo-upload.json",
                 CONTENT_DIR / "ultimo-erro-upload.json", CONTENT_DIR / "youtube-override.json"):
        alvo.unlink(missing_ok=True)

    cmd = ["node", "publicar_ultimo_video.js", "--dir", str(pasta), "--file", str(arquivo), "--privacy", privacidade]
    # VIDEO_MAKER_SEM_LIMPEZA: a limpeza de espaço roda UMA vez no fim do lote, nunca entre um envio e outro
    res = subprocess.run(cmd, cwd=ROOT_DIR, env={**os.environ, "VIDEO_MAKER_SEM_LIMPEZA": "1"})

    recibo = ler_json(pasta / "youtube-publicado.json")
    url = recibo.get("url", "") if recibo.get("videoId") else ""
    if url:
        print(f"> [campanha] 🌐 URL do {rotulo} publicado no YouTube: {url}")
        return url, ""
    erro = ler_json(CONTENT_DIR / "ultimo-erro-upload.json").get("tipo", "erro_upload")
    print(f"> [campanha] ⚠️ {rotulo}: upload não confirmado (código {res.returncode}, motivo: {erro}).")
    return "", erro


def main():
    parser = argparse.ArgumentParser(description="Gerador de Campanha Completa: Vídeo Longo 12+ min + Trilogia de 3 Shorts")
    parser.add_argument("--term", default="", help="Tema da campanha (ex: Santos Dumont, Vinicius Junior, Cafe)")
    parser.add_argument("--prefix", default="A história de", help="Prefixo do título longo")
    parser.add_argument("--skip-long", action="store_true", help="Pula a geração do vídeo longo se já existir")
    parser.add_argument("--publish", action="store_true", help="Publica automaticamente o vídeo longo e a trilogia de shorts no canal do YouTube")
    parser.add_argument("--privacy", default="public", choices=["public", "unlisted", "private"], help="Status de privacidade no YouTube")
    args = parser.parse_args()

    termo = args.term.strip()
    if not termo:
        print("> [campanha] ❌ Nenhum tema informado. Use --term <tema>.")
        sys.exit(1)

    slug = slugify(termo)
    campanha_dir = VIDEOS_DIR / slug
    vl_dir = campanha_dir / "video_longo"
    shorts_raiz = campanha_dir / "shorts"
    vl_dir.mkdir(parents=True, exist_ok=True)
    CONTENT_DIR.mkdir(parents=True, exist_ok=True)

    print("\n" + "=" * 74)
    print(f"   🚀 INICIANDO CAMPANHA COMPLETA PARA: {termo.upper()}")
    print("   1 Vídeo Longo (12+ min) + Trilogia de 3 Shorts Verticais (60+ s cada)")
    print(f"   Pasta da campanha: videos/{campanha_dir.name}  (uma pasta por vídeo, com materiais/ próprio)")
    print("=" * 74 + "\n")

    itens: list[dict] = []
    falhas: list[str] = []

    # ==========================================================================
    # FASE 1: GERAÇÃO DE TODOS OS VÍDEOS PRIMEIRO (SEM PUBLICAR NADA AINDA)
    # ==========================================================================
    longo_mp4 = vl_dir / "output.mp4"
    if args.skip_long and video_ok(longo_mp4):
        print(f"> [campanha] [1/4] Vídeo longo já existente encontrado: {longo_mp4}")
    else:
        print("=" * 74)
        print(f"> [campanha] [1/4] GERANDO VÍDEO LONGO DOCUMENTAL (12+ MINUTOS): {termo}...")
        print("=" * 74)
        if not gerar_video_longo(termo, args.prefix, vl_dir):
            print("> [campanha] ❌ Campanha interrompida: sem o vídeo longo não há para onde os Shorts direcionarem.")
            sys.exit(2)
        print(f"> [campanha] ✅ Vídeo Longo de 12+ min salvo com sucesso na pasta: {vl_dir}")

    meta_longo = ler_json(vl_dir / "youtube-metadata.json")
    thumb_l = vl_dir / "youtube-thumbnail.jpg"
    itens.append({
        "id": "longo", "tipo": "longo", "tema": termo, "rotulo": "Vídeo Longo",
        "pasta": str(vl_dir), "arquivo": str(longo_mp4),
        "nome": f"🎬 Vídeo Longo Documental (12+ min): {termo}",
        "thumbnail": str(thumb_l) if thumb_l.exists() else "",
        "titulo": meta_longo.get("title", f"{args.prefix} {termo}"),
        "descricao": meta_longo.get("description", ""),
        "tags": meta_longo.get("tags", []),
        "duracao": duracao_video(longo_mp4),
        "status": "pendente", "url": "",
    })

    partes_shorts = [
        (1, "Parte 1: A Origem e o Enigma Inicial"),
        (2, "Parte 2: A Crise e a Grande Reviravolta"),
        (3, "Parte 3: O Clímax e o Direcionamento para o Vídeo Longo"),
    ]
    for p_num, p_nome in partes_shorts:
        print("\n" + "=" * 74)
        print(f"> [campanha] [{p_num + 1}/4] GERANDO SHORT ({p_nome})...")
        print("=" * 74)
        p_dir = shorts_raiz / f"parte_{p_num}"
        p_dir.mkdir(parents=True, exist_ok=True)
        if not gerar_short(termo, p_num, p_dir):
            falhas.append(f"Short Parte {p_num}")
            continue
        meta_s = ler_json(p_dir / "youtube-metadata.json")
        thumb_s = p_dir / "youtube-thumbnail.jpg"
        titulo_s = meta_s.get("title", f"{termo} (Parte {p_num})")
        itens.append({
            "id": f"short_{p_num}", "parte": p_num, "tipo": "short", "tema": termo, "rotulo": f"Short Parte {p_num}",
            "pasta": str(p_dir), "arquivo": str(p_dir / "shorts.mp4"),
            "nome": f"📱 Short {p_num} (de 3): {titulo_s}",
            "thumbnail": str(thumb_s) if thumb_s.exists() else "",
            "titulo": titulo_s,
            "descricao": meta_s.get("description", ""),
            "tags": meta_s.get("tags", []),
            "duracao": meta_s.get("duracao") or duracao_video(p_dir / "shorts.mp4"),
            "status": "pendente", "url": "",
        })
        print(f"> [campanha] ✅ Short Parte {p_num} salvo na pasta individual: {p_dir}")

    print("\n" + "=" * 74)
    if not falhas:
        print("   ✅ TODOS OS 4 VÍDEOS FORAM GERADOS COM SUCESSO!")
    else:
        print(f"   ⚠️ {len(itens)} DE 4 VÍDEOS GERADOS — falharam: {', '.join(falhas)}")
    for it in itens:
        print(f"   • {it['rotulo']}: {it['arquivo']} ({it['duracao']:.0f}s)")
    print("   Cada um na sua pasta, com título, descrição, tags e materiais próprios.")
    print("=" * 74 + "\n")

    def salvar_fila():
        dados = {
            "tipo": "campanha", "tema": termo, "geradoEm": dt.datetime.now().isoformat(),
            "pasta": str(campanha_dir), "falhas": falhas, "itens": itens,
        }
        gravar_json(campanha_dir / "campanha.json", dados)
        gravar_json(CONTENT_DIR / "campanha-ativa.json", dados)
        gravar_json(CONTENT_DIR / "fila-revisao.json", dados)

    salvar_fila()        # a fila já fica gravada: se a publicação cair no meio, os vídeos gerados não se perdem

    # ==========================================================================
    # FASE 2: PUBLICAÇÃO SEQUENCIAL (SE --publish)
    # ==========================================================================
    nao_publicados: list[str] = []
    if args.publish:
        print("\n" + "=" * 74)
        print("   🚀 INICIANDO PUBLICAÇÃO SEQUENCIAL NO YOUTUBE (1 A 1)")
        print("=" * 74)
        cota_estourou = False
        url_longo = ""
        for it in itens:
            if cota_estourou:
                it["status"], it["motivo_erro"] = "cota_excedida", "Cota diária da API atingida"
                nao_publicados.append(it["rotulo"])
                continue
            # A Parte 3 leva o link REAL do documentário (gravado na pasta do próprio Short 3)
            if it.get("parte") == 3 and url_longo:
                desc = it.get("descricao", "")
                if "DOCUMENTÁRIO COMPLETO DE MAIS DE 12 MINUTOS:" in desc:
                    desc = re.sub(r"DOCUMENTÁRIO COMPLETO DE MAIS DE 12 MINUTOS:.*",
                                  f"DOCUMENTÁRIO COMPLETO DE MAIS DE 12 MINUTOS: {url_longo}", desc)
                else:
                    desc += f"\n\n🎬 DOCUMENTÁRIO COMPLETO: {url_longo}"
                it["descricao"] = desc
            url, erro = publicar_item(it, args.privacy)
            if url:
                it["status"], it["url"] = "publicado", url
                if it["tipo"] == "longo":
                    url_longo = url
            else:
                it["status"] = "cota_excedida" if erro == "cota_excedida" else "erro"
                it["motivo_erro"] = erro
                nao_publicados.append(it["rotulo"])
                cota_estourou = (erro == "cota_excedida")
            salvar_fila()
        salvar_fila()

        # Limpeza de espaço UMA vez, só depois de todos os envios (apaga apenas a mídia do que foi publicado)
        try:
            subprocess.run([PYTHON, str(ROOT_DIR / "robots" / "limpar_publicados.py")], cwd=ROOT_DIR, timeout=300)
        except Exception as err:
            print(f"> [campanha] Aviso na limpeza pós-publicação: {err}")

    # ==========================================================================
    # FASE 3: REVISÃO DE PUBLICAÇÃO E CONFIRMAÇÃO
    # ==========================================================================
    if args.publish:
        print("\n" + "=" * 74)
        print("   🔍 REVISANDO SE TODOS OS VÍDEOS FORAM PUBLICADOS NO YOUTUBE...")
        print("=" * 74)
        for it in itens:
            if it.get("status") == "publicado" and it.get("url"):
                print(f"   ✅ [CONFIRMADO] {it['nome']}: {it['url']}")
            else:
                print(f"   ❌ [PENDENTE/FALHA] {it['nome']}: URL não confirmada ({it.get('motivo_erro', 'sem recibo')}).")
        if not nao_publicados and not falhas:
            print("\n" + "=" * 74)
            print("   🎉🎉 CONFIRMAÇÃO: TODOS OS 4 VÍDEOS FORAM PUBLICADOS COM SUCESSO! 🎉🎉")
            print(f"   Tema: {termo} | Canal: @jhonatan.satiro | Privacidade: {args.privacy.upper()}")
            print("   Total publicado: 4 de 4 vídeos (1 Longo + 3 Shorts)")
            print("=" * 74 + "\n")
        else:
            pendentes = ", ".join(nao_publicados + [f"{f} (não gerado)" for f in falhas])
            print(f"\n> [campanha] ⚠️ Atenção: nem tudo foi publicado — pendentes: {pendentes}.")
            print("> [campanha]    Os vídeos gerados continuam salvos e estão na fila de revisão do app para reenviar.")
    elif not falhas:
        print("\n" + "=" * 74)
        print("   🎉🎉 CAMPANHA COMPLETA GERADA COM SUCESSO! 🎉🎉")
        print(f"   Tema: {termo}")
        print(f"   📁 1 Vídeo Longo Documental 16:9 (12+ min): {longo_mp4}")
        print("   📱 3 YouTube Shorts Verticais 9:16 (60+ s cada)")
        print(f"   Fila de aprovação gerada com {len(itens)} vídeos individuais!")
        print(f"   Arquivos salvos em: videos/{campanha_dir.name}")
        print("=" * 74 + "\n")

    if falhas:
        sys.exit(5)
    if nao_publicados:
        sys.exit(6)


if __name__ == "__main__":
    main()
