#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==============================================================================
   GERADOR DE CAMPANHA COMPLETA: VÍDEO LONGO (15–40 MIN) + SÉRIE DE SHORTS
==============================================================================
Orquestra a produção do pacote completo sobre um tema:
1. Vídeo Longo 16:9 (faixa 15 a 40 min, ideal ~20 min)
2. Série de 3 YouTube Shorts Verticais 9:16 (faixa 30 a 180 s, ideal ~60 s cada)
3. Os Shorts direcionam diretamente ao Vídeo Longo (com link real quando publicado)

UMA PASTA POR VÍDEO (sem cópias duplicadas):
    videos/<tema>/video_longo/        output.mp4, youtube-thumbnail.jpg, youtube-metadata.json, content.json
    videos/<tema>/video_longo/materiais/   fotos, cards, vozes, tempos e tomadas DESTE vídeo
    videos/<tema>/shorts/parte_1/     shorts.mp4, shorts-capa.jpg, youtube-metadata.json
    videos/<tema>/shorts/parte_1/materiais/   fotos, clipes, voz, avatar e trilhas DESTE Short
    videos/<tema>/shorts/parte_2/ ...  videos/<tema>/shorts/parte_3/ ...
    videos/<tema>/campanha.json       resumo dos vídeos da campanha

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
import shutil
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

try:
    from robots import canais as CANAIS
except Exception:
    try:
        import canais as CANAIS  # type: ignore
    except Exception:
        CANAIS = None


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
                           encoding="utf-8", errors="ignore", creationflags=SEM_JANELA, timeout=30)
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


def _flag_avatar() -> str:
    return "--sem-avatar" if os.environ.get("VIDEO_MAKER_USAR_AVATAR", "1") == "0" else "--usar-avatar"


def gerar_video_longo(termo: str, prefixo: str, vl_dir: Path, text_file: str = "", descricao: str = "") -> bool:
    limpar_ponteiros_de_content()
    lang_full = os.environ.get("VIDEO_MAKER_LANG", "pt-BR").strip() or "pt-BR"
    pref_use = (prefixo or "").strip()
    cenas_longo = os.environ.get("VIDEO_MAKER_LONGO_CENAS", "48").strip() or "48"
    cmd = [PYTHON, str(ROOT_DIR / "robots" / "gerar_video.py"), "--term", termo, "--prefix", pref_use,
           "--lang", lang_full, "--cenas", cenas_longo, "--output-dir", str(vl_dir), _flag_avatar()]
    if text_file:
        cmd += ["--text-file", text_file]
    if descricao:
        cmd += ["--descricao", descricao]
    res = subprocess.run(cmd, cwd=ROOT_DIR, env={**os.environ, "SKIP_YOUTUBE_UPLOAD": "1", "VM_EXEC_DIR": str(vl_dir)})
    saida = vl_dir / "output.mp4"
    if not video_ok(saida):
        # Fallback: caso o motor tenha gravado no ponteiro current-topic-dir.txt, resgata para vl_dir
        for ptr in (vl_dir / "current-topic-dir.txt", CONTENT_DIR / "current-topic-dir.txt"):
            if ptr.exists():
                try:
                    alt_dir = Path(ptr.read_text(encoding="utf-8").strip())
                    alt_mp4 = alt_dir / "output.mp4"
                    if alt_dir != vl_dir and video_ok(alt_mp4):
                        vl_dir.mkdir(parents=True, exist_ok=True)
                        try:
                            if saida.exists():
                                saida.unlink(missing_ok=True)
                            os.link(alt_mp4, saida)
                        except OSError:
                            shutil.copy2(alt_mp4, saida)
                        for extra in ("youtube-thumbnail.jpg", "youtube-metadata.json", "orquestrador-check.json", "legendas.srt"):
                            if (alt_dir / extra).exists():
                                shutil.copy2(alt_dir / extra, vl_dir / extra)
                        for srt_f in alt_dir.glob("captions_*.srt"):
                            shutil.copy2(srt_f, vl_dir / srt_f.name)
                        print(f"> [campanha] 📦 Vídeo longo resgatado de {alt_dir} para {vl_dir}")
                        break
                except Exception:
                    pass
    if res.returncode != 0 and not video_ok(saida):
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


MAX_PARTES_SERIE = 3


def contar_partes_da_serie(
    termo: str,
    maximo: int = MAX_PARTES_SERIE,
    vl_dir: Path | None = None,
    duracao_longo_s: float = 0.0,
) -> int:
    """Define dinamicamente de 1 a 3 Shorts de altíssima retenção (80%–90%+ APV) com base na profundidade do roteiro."""
    teto = max(1, min(MAX_PARTES_SERIE, int(maximo or MAX_PARTES_SERIE)))
    n_cenas = 0
    n_palavras = 0
    if vl_dir is not None:
        cj = ler_json(vl_dir / "content.json")
        sents = cj.get("sentences") or []
        n_cenas = len(sents)
        n_palavras = sum(len(str(s.get("text") or "").split()) for s in sents if isinstance(s, dict))

    dur_min = float(duracao_longo_s or 0.0) / 60.0
    if n_cenas == 0 and dur_min <= 0.0:
        partes = 3 if len(str(termo or "").split()) >= 3 else 2
        return max(1, min(teto, partes))

    # Faixa focada em qualidade máxima: 1 a 3 Shorts por campanha (vídeo longo padrão >= 5.5 min ou >= 26 cenas gera 3 Shorts)
    if (dur_min >= 5.5) or (n_cenas >= 26) or (n_palavras >= 700):
        partes = 3
    elif (dur_min >= 3.0) or (n_cenas >= 14) or (n_palavras >= 380):
        partes = 2
    else:
        partes = 1
    return max(1, min(teto, partes))


def gerar_short(termo: str, parte: int, p_dir: Path, total: int = MAX_PARTES_SERIE,
                text_file: str = "", descricao: str = "", url_longo: str = "") -> bool:
    limpar_ponteiros_de_content()
    lang_full = os.environ.get("VIDEO_MAKER_LANG", "pt-BR").strip() or "pt-BR"
    cid_env = os.environ.get("VIDEO_MAKER_CHANNEL", "").strip()
    cmd = [
        PYTHON, str(ROOT_DIR / "robots" / "shorts_maker.py"),
        "--term", termo,
        "--lang", lang_full,
        "--part", str(parte),
        "--total-parts", str(total),
        "--forcar", "--no-publish",
        "--output-dir", str(p_dir),
        _flag_avatar(),
    ]
    if cid_env:
        cmd += ["--channel", cid_env]
    if url_longo:
        cmd += ["--url-longo", url_longo]
    if text_file:
        cmd += ["--text-file", text_file]
    if descricao:
        cmd += ["--descricao", descricao]
    res = subprocess.run(cmd, cwd=ROOT_DIR, env={**os.environ, "VM_EXEC_DIR": str(p_dir)})
    saida = p_dir / "shorts.mp4"
    if res.returncode != 0:
        print(f"> [campanha] ❌ Short Parte {parte} falhou (código {res.returncode}).")
    if not video_ok(saida):
        print(f"> [campanha] ❌ Short Parte {parte} não foi gerado em: {saida}")
        return False
    thumb = p_dir / "youtube-thumbnail.jpg"
    if not thumb.exists():
        capa_alt = p_dir / "shorts-capa.jpg"
        if capa_alt.exists():
            try:
                shutil.copy2(capa_alt, thumb)
            except Exception:
                pass
    if not thumb.exists():
        try:
            subprocess.run([FFMPEG, "-y", "-ss", "00:00:00", "-i", str(saida), "-vframes", "1", "-q:v", "2", str(thumb)],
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

    canal_h = os.environ.get("VIDEO_MAKER_CHANNEL_HANDLE", "@jhonatan.satiro").strip() or "@jhonatan.satiro"
    print(f"\n> [campanha] 🚀 Publicando {rotulo} no YouTube ({canal_h})...")
    print(f"   Pasta: {pasta}")
    print(f"   Título: {item.get('titulo', '')}")

    # Os metadados usados no upload são os da pasta do vídeo (título/descrição/tags exclusivos)
    meta = ler_json(pasta / "youtube-metadata.json")
    meta.update(title=item.get("titulo", "").strip(), description=item.get("descricao", "").strip(),
                tags=item.get("tags", []))
    meta.setdefault("searchTerm", item.get("tema", ""))
    gravar_json(pasta / "youtube-metadata.json", meta)

    # Nada de recibo antigo: o link confirmado tem de ser o deste envio
    for alvo in (pasta / "youtube-publicado.json", pasta / "ultimo-upload.json",
                 pasta / "ultimo-erro-upload.json", pasta / "youtube-override.json",
                 CONTENT_DIR / "ultimo-upload.json", CONTENT_DIR / "youtube-publicado.json",
                 CONTENT_DIR / "ultimo-erro-upload.json"):
        alvo.unlink(missing_ok=True)

    cid_pub = str(item.get("canal_id") or os.environ.get("VIDEO_MAKER_CHANNEL") or "jhonatan-satiro").strip()
    tok_pub = str(CANAIS.caminho_tokens(cid_pub)) if (CANAIS is not None and hasattr(CANAIS, "caminho_tokens")) else os.environ.get("VIDEO_MAKER_TOKENS", "")
    lang_pub = str(item.get("idioma") or os.environ.get("VIDEO_MAKER_LANG") or "pt-BR").strip()
    if CANAIS is not None and hasattr(CANAIS, "obter_canal"):
        _ch_pub = CANAIS.obter_canal(cid_pub)
        if _ch_pub and _ch_pub.get("idioma"):
            lang_pub = str(_ch_pub["idioma"]).strip()
    cmd = ["node", "publicar_ultimo_video.js", "--dir", str(pasta), "--file", str(arquivo), "--privacy", privacidade, "--channel", cid_pub]
    if tok_pub:
        cmd += ["--tokens", tok_pub]
    # VIDEO_MAKER_SEM_LIMPEZA: a limpeza de espaço roda UMA vez no fim do lote, nunca entre um envio e outro
    env_pub = {
        **os.environ,
        "VIDEO_MAKER_SEM_LIMPEZA": "1",
        "VM_EXEC_DIR": str(pasta),
        "VIDEO_MAKER_CHANNEL": cid_pub,
        "VIDEO_MAKER_LANG": lang_pub,
        "PUBLICAR_COM_POUCO_MATERIAL": "1",
    }
    if tok_pub:
        env_pub["VIDEO_MAKER_TOKENS"] = tok_pub
    res = subprocess.run(cmd, cwd=ROOT_DIR, env=env_pub)

    recibo = ler_json(pasta / "youtube-publicado.json")
    if res.returncode == 0 and not recibo.get("videoId"):
        recibo = ler_json(CONTENT_DIR / "ultimo-upload.json")
    if res.returncode == 0 and not recibo.get("videoId"):
        recibo = ler_json(CONTENT_DIR / "youtube-publicado.json")
    url = (recibo.get("url", "") or (f"https://youtu.be/{recibo['videoId']}" if recibo.get("videoId") else "")) if res.returncode == 0 else ""
    if url:
        print(f"> [campanha] 🌐 URL do {rotulo} publicado no YouTube: {url}")
        return url, ""
    err_info = ler_json(pasta / "ultimo-erro-upload.json") or ler_json(CONTENT_DIR / "ultimo-erro-upload.json")
    erro = err_info.get("tipo", "erro_upload")
    motivo_det = err_info.get("motivo", "")
    print(f"> [campanha] ⚠️ {rotulo}: upload não confirmado (código {res.returncode}, motivo: {erro}{' — ' + motivo_det if motivo_det else ''}).")
    return "", erro


def _garantir_hashtags_seo(descricao: str, termo: str, tags: list[str] | None = None, eh_short: bool = False, idioma: str | None = None) -> str:
    """Garante bloco de hashtags (#shorts / #viral / #tema) na descrição no idioma correto quando ainda não houver."""
    desc = (descricao or "").strip()
    if re.search(r"#\w{3,}", desc):
        return desc
    lang_p = (idioma or os.environ.get("VIDEO_MAKER_LANG") or "pt-BR").strip().lower().split("-")[0]
    slug_t = re.sub(r"[^a-zA-Z0-9]", "", slugify(termo))
    _hs_short_map = {
        "en": ["#shorts", "#viral", "#facts"],
        "es": ["#shorts", "#viral", "#curiosidades"],
        "fr": ["#shorts", "#viral", "#faits"],
        "de": ["#shorts", "#viral", "#fakten"],
        "it": ["#shorts", "#viral", "#curiosità"],
    }
    _hs_longo_map = {
        "en": ["#documentary", "#history", "#facts"],
        "es": ["#documental", "#historia", "#curiosidades"],
        "fr": ["#documentaire", "#histoire", "#faits"],
        "de": ["#doku", "#geschichte", "#fakten"],
        "it": ["#documentario", "#storia", "#curiosità"],
    }
    base_hs = list(_hs_short_map.get(lang_p, ["#curiosidades", "#shorts"]) if eh_short else _hs_longo_map.get(lang_p, ["#historia", "#curiosidades", "#documentario"]))
    hs = []
    if slug_t:
        hs.append(f"#{slug_t}")
    for h_it in base_hs:
        if h_it not in hs:
            hs.append(h_it)
    for tg in (tags or [])[:3]:
        tk = re.sub(r"[^a-zA-Z0-9]", "", slugify(str(tg)))
        if tk and len(tk) >= 3 and f"#{tk}" not in hs:
            hs.append(f"#{tk}")
    bloco = f"\n\n{' '.join(hs[:4])}"
    return (desc + bloco).strip()


def preflight_item(item: dict, comentario_usado: bool) -> list[str]:
    """Verifica apenas se o arquivo de vídeo foi gerado corretamente."""
    problemas: list[str] = []
    if not video_ok(Path(item["arquivo"])):
        problemas.append("arquivo de vídeo ausente ou inválido")
    return problemas


def _injetar_link_longo_desc(desc: str, url_longo: str, idioma: str, canal_h_ativo: str) -> str:
    """Insere o link real do vídeo longo e localiza linhas de continuação da série no idioma do canal."""
    d = desc or ""
    lang2 = (idioma or "pt-BR").strip().lower().split("-")[0]
    if lang2 == "en":
        d = re.sub(r"👉 Continua na Parte (\d+) de (\d+)\.", r"👉 Continues in Part \1 of \2.", d)
        d = d.replace("🎬 Parte final da série. VÍDEO COMPLETO:", "🎬 Final part of the series. FULL VIDEO:")
        d = d.replace(f"nos vídeos recentes do canal {canal_h_ativo}", f"in the recent videos on {canal_h_ativo}")
    elif lang2 == "de":
        d = re.sub(r"👉 Continua na Parte (\d+) de (\d+)\.", r"👉 Weiter geht es in Teil \1 von \2.", d)
        d = d.replace("🎬 Parte final da série. VÍDEO COMPLETO:", "🎬 Letzter Teil der Serie. VOLLSTÄNDIGES VIDEO:")
        d = d.replace(f"nos vídeos recentes do canal {canal_h_ativo}", f"in den neuesten Videos auf {canal_h_ativo}")
    if not url_longo or url_longo in d:
        return d
    cta_map = {
        "pt": f"\n\n🎬 VÍDEO COMPLETO: {url_longo}",
        "en": f"\n\n🎬 FULL VIDEO: {url_longo}",
        "de": f"\n\n🎬 VOLLSTÄNDIGES VIDEO: {url_longo}",
        "es": f"\n\n🎬 VIDEO COMPLETO: {url_longo}",
        "fr": f"\n\n🎬 VIDÉO COMPLÈTE : {url_longo}",
        "it": f"\n\n🎬 VIDEO COMPLETO: {url_longo}",
    }
    if "DOCUMENTÁRIO COMPLETO DE MAIS DE 12 MINUTOS:" in d:
        return re.sub(
            r"DOCUMENTÁRIO COMPLETO DE MAIS DE 12 MINUTOS:.*",
            cta_map.get(lang2, cta_map["pt"]).strip(),
            d,
        )
    if "VÍDEO COMPLETO: nos vídeos recentes" in d:
        return d.replace(f"nos vídeos recentes do canal {canal_h_ativo}", url_longo).replace(
            "nos vídeos recentes do canal @jhonatan.satiro", url_longo
        )
    return (d.rstrip() + cta_map.get(lang2, cta_map["pt"])).strip()


def main():
    try:
        from robots.hw_accel import TravaEnergiaWindows
    except ImportError:
        try:
            from hw_accel import TravaEnergiaWindows  # type: ignore
        except ImportError:
            TravaEnergiaWindows = None

    _trava_camp = TravaEnergiaWindows() if TravaEnergiaWindows is not None else None
    if _trava_camp is not None:
        _trava_camp.__enter__()

    try:
        _main_exec()
    finally:
        if _trava_camp is not None:
            try:
                _trava_camp.__exit__(None, None, None)
            except Exception:
                pass


def _main_exec():
    parser = argparse.ArgumentParser(description="Gerador de Campanha Completa: Vídeo Longo (15-40 min) + Série de Shorts")
    parser.add_argument("--term", default="", help="Tema da campanha (ex: Dólar Alto e IA no Brasil)")
    parser.add_argument("--prefix", default="", help="Prefixo do título longo (vazio = automático no idioma do canal)")
    parser.add_argument("--skip-long", action="store_true", help="Pula a geração do vídeo longo se já existir")
    parser.add_argument("--publish", action="store_true", help="Publica automaticamente o vídeo longo e a trilogia de shorts no canal do YouTube")
    parser.add_argument("--privacy", default="public", choices=["public", "unlisted", "private"], help="Status de privacidade no YouTube")
    parser.add_argument("--channel", default="", help="ID/slug do canal cadastrado em content/canais.json")
    parser.add_argument("--lang", default="", help="Idioma da campanha (ex: pt-BR, en-US, de-AT)")
    parser.add_argument("--usar-avatar", action="store_true", help="Força renderização com avatar/personagem")
    parser.add_argument("--sem-avatar", action="store_true", help="Gera em modo faceless/dark sem avatar")
    parser.add_argument("--text-file", default="", help="Arquivo .txt com roteiro personalizado para seguir fielmente")
    parser.add_argument("--descricao", default="", help="Descrição personalizada do tema para orientar o roteiro")
    parser.add_argument("--resiliente", action="store_true", help="Ativa fallbacks automáticos e continua campanha mesmo se uma etapa não crítica falhar")
    args = parser.parse_args()

    resiliente = bool(args.resiliente or os.environ.get("ORQUESTRADOR_RESILIENTE") == "1")
    if resiliente:
        os.environ["ORQUESTRADOR_RESILIENTE"] = "1"
        os.environ["VIDEO_MAKER_AUTONOMO"] = "1"
        os.environ["VIDEO_MAKER_ORQUESTRADOR"] = "1"

    try:
        from robots import canais as _CN_MOD
        _CN_MOD.aplicar_env_canal(args.channel or None, idioma_override=(args.lang or None))
        CANAIS_LOCAL = _CN_MOD
    except Exception:
        try:
            import canais as _CN_MOD  # type: ignore
            _CN_MOD.aplicar_env_canal(args.channel or None, idioma_override=(args.lang or None))
            CANAIS_LOCAL = _CN_MOD
        except Exception:
            CANAIS_LOCAL = CANAIS
    if args.sem_avatar:
        os.environ["VIDEO_MAKER_USAR_AVATAR"] = "0"
    elif args.usar_avatar:
        os.environ["VIDEO_MAKER_USAR_AVATAR"] = "1"
    lang_ativo = os.environ.get("VIDEO_MAKER_LANG", "pt-BR").strip() or "pt-BR"
    _cid_env = os.environ.get("VIDEO_MAKER_CHANNEL", "").strip()
    if CANAIS_LOCAL is not None and _cid_env and hasattr(CANAIS_LOCAL, "obter_canal") and not args.lang:
        _ch_env = CANAIS_LOCAL.obter_canal(_cid_env)
        if _ch_env and _ch_env.get("idioma"):
            lang_ativo = str(_ch_env["idioma"]).strip()
            os.environ["VIDEO_MAKER_LANG"] = lang_ativo
    canal_h_ativo = os.environ.get("VIDEO_MAKER_CHANNEL_HANDLE", "@jhonatan.satiro").strip() or "@jhonatan.satiro"
    videos_base = Path(os.environ["VIDEO_MAKER_VIDEOS_DIR"]) if os.environ.get("VIDEO_MAKER_VIDEOS_DIR") else VIDEOS_DIR

    termo = args.term.strip()
    if not termo:
        print("> [campanha] ❌ Nenhum tema informado. Use --term <tema>.")
        sys.exit(1)

    slug = slugify(termo)
    if lang_ativo != "pt-BR":
        slug = f"{slug}_{slugify(lang_ativo)}"
    campanha_dir = videos_base / slug
    vl_dir = campanha_dir / "video_longo"
    shorts_raiz = campanha_dir / "shorts"
    vl_dir.mkdir(parents=True, exist_ok=True)
    CONTENT_DIR.mkdir(parents=True, exist_ok=True)

    print("\n" + "=" * 74)
    print(f"   🚀 INICIANDO CAMPANHA COMPLETA PARA: {termo.upper()}")
    print(f"   Canal: {canal_h_ativo} | Idioma: {lang_ativo} | Publicação automática: {'SIM (' + args.privacy.upper() + ')' if args.publish else 'NÃO'}")
    print("   1 Vídeo Longo 16:9 (15–40 min, ideal ~20 min) + 3 Shorts Verticais 9:16 (fixo ~60 s)")
    print(f"   Pasta da campanha: videos/{campanha_dir.name}  (uma pasta por vídeo, com materiais/ próprio)")
    print("=" * 74 + "\n")

    itens: list[dict] = []
    falhas: list[str] = []

    # ==========================================================================
    # FASE 1: GERAÇÃO DE TODOS OS VÍDEOS PRIMEIRO (SEM PUBLICAR NADA AINDA)
    # ==========================================================================
    longo_mp4 = vl_dir / "output.mp4"
    longo_ok = False
    if args.skip_long and video_ok(longo_mp4):
        print(f"> [campanha] [1] Vídeo longo já existente encontrado: {longo_mp4}")
        longo_ok = True
    else:
        print("=" * 74)
        print(f"> [campanha] [1] GERANDO VÍDEO LONGO 16:9 (15–40 MIN, IDEAL ~20 MIN): {termo}...")
        print("=" * 74)
        longo_ok = gerar_video_longo(
            termo, args.prefix, vl_dir,
            text_file=args.text_file.strip(), descricao=args.descricao.strip(),
        )
        if not longo_ok and resiliente:
            print("> [campanha-resiliencia] ⚠️ 1ª tentativa do vídeo longo falhou; retentando...")
            longo_ok = gerar_video_longo(
                termo, args.prefix, vl_dir,
                text_file=args.text_file.strip(), descricao=args.descricao.strip(),
            )
        if not longo_ok:
            if resiliente:
                print("> [campanha-resiliencia] ⚠️ Vídeo longo indisponível após retentativa; seguindo para a Série de Shorts.")
                falhas.append("Vídeo Longo")
            else:
                print("> [campanha] ❌ Campanha interrompida: sem o vídeo longo não há para onde os Shorts direcionarem.")
                sys.exit(2)
        else:
            print(f"> [campanha] ✅ Vídeo Longo salvo com sucesso na pasta: {vl_dir}")

    def salvar_fila_parcial():
        cid = os.environ.get("VIDEO_MAKER_CHANNEL", "jhonatan-satiro")
        for it_c in itens:
            it_c.setdefault("canal_id", cid)
            it_c.setdefault("idioma", lang_ativo)
        dados = {
            "tipo": "campanha", "tema": termo, "canal_id": cid, "idioma": lang_ativo,
            "geradoEm": dt.datetime.now().isoformat(),
            "pasta": str(campanha_dir), "falhas": falhas, "itens": itens,
        }
        gravar_json(campanha_dir / "campanha.json", dados)
        gravar_json(CONTENT_DIR / "campanha-ativa.json", dados)
        if CANAIS is not None and hasattr(CANAIS, "mesclar_fila_revisao"):
            CANAIS.mesclar_fila_revisao(itens, tema=termo, tipo="campanha", canal_id=cid,
                                        pasta=str(campanha_dir), idioma=lang_ativo, manter_pendentes=True)
        else:
            gravar_json(CONTENT_DIR / "fila-revisao.json", dados)

    pub_state = {"cota_estourou": False, "url_longo": "", "nao_publicados": []}

    def _publicar_imediato_se_ativo(it: dict, total_partes_s: int = 1) -> None:
        if not args.publish:
            return
        salvar_fila_parcial()
        if pub_state["cota_estourou"]:
            it["status"], it["motivo_erro"] = "cota_excedida", "Cota diária da API atingida"
            pub_state["nao_publicados"].append(it["rotulo"])
            salvar_fila_parcial()
            return
        if it.get("tipo") == "short" and pub_state["url_longo"]:
            it["descricao"] = _injetar_link_longo_desc(
                it.get("descricao", ""), pub_state["url_longo"], lang_ativo, canal_h_ativo
            )
        print(f"> [campanha] 🚀 Publicando imediatamente após conclusão: {it['rotulo']}...")
        url, erro = publicar_item(it, args.privacy)
        if not url and erro not in ("cota_excedida", "sem_arquivo"):
            print(f"> [campanha-resiliencia] ↻ Retentando publicação de {it['rotulo']} antes de seguir para o próximo...")
            url, erro = publicar_item(it, args.privacy)
        if url:
            it["status"], it["url"] = "publicado", url
            if it["tipo"] == "longo":
                pub_state["url_longo"] = url
        else:
            it["status"] = "cota_excedida" if erro == "cota_excedida" else "erro"
            it["motivo_erro"] = erro
            pub_state["nao_publicados"].append(it["rotulo"])
            if erro == "cota_excedida":
                pub_state["cota_estourou"] = True
        salvar_fila_parcial()

    if longo_ok:
        meta_longo = ler_json(vl_dir / "youtube-metadata.json")
        thumb_l = vl_dir / "youtube-thumbnail.jpg"
        desc_longo_seo = _garantir_hashtags_seo(meta_longo.get("description", ""), termo, meta_longo.get("tags", []), eh_short=False, idioma=lang_ativo)
        titulo_fallback_l = f"{args.prefix} {termo}".strip() if args.prefix.strip() else termo
        item_longo = {
            "id": "longo", "tipo": "longo", "tema": termo, "rotulo": "Vídeo Longo",
            "pasta": str(vl_dir), "arquivo": str(longo_mp4),
            "nome": f"🎬 Vídeo Longo 16:9: {termo}",
            "thumbnail": str(thumb_l) if thumb_l.exists() else "",
            "titulo": meta_longo.get("title") or titulo_fallback_l,
            "descricao": desc_longo_seo,
            "tags": meta_longo.get("tags", []),
            "duracao": duracao_video(longo_mp4),
            "status": "pendente", "url": "",
        }
        itens.append(item_longo)
        dur_l_ref = float(item_longo["duracao"])
        n_partes = contar_partes_da_serie(termo, vl_dir=vl_dir, duracao_longo_s=dur_l_ref)
        _publicar_imediato_se_ativo(item_longo)
    else:
        dur_l_ref = 0.0
        n_partes = contar_partes_da_serie(termo, vl_dir=vl_dir, duracao_longo_s=dur_l_ref)
    total_videos = n_partes + 1
    print(f"\n> [campanha] Série de Alta Retenção (1–3 Shorts, teto 3): definidos {n_partes} Short(s) 9:16 com base no roteiro/tema ({dur_l_ref/60.0:.1f} min no Longo).")
    partes_shorts = [(k, f"Parte {k} de {n_partes}") for k in range(1, n_partes + 1)]
    _parte_word = {"pt": "Parte", "en": "Part", "de": "Teil", "es": "Parte", "fr": "Partie", "it": "Parte"}.get(
        lang_ativo.lower().split("-")[0], "Parte"
    )
    titulos_shorts_usados: set[str] = set()
    for p_num, p_nome in partes_shorts:
        print("\n" + "=" * 74)
        print(f"> [campanha] [{p_num + 1}/{total_videos}] GERANDO SHORT ({p_nome})...")
        print("=" * 74)
        p_dir = shorts_raiz / f"parte_{p_num}"
        p_dir.mkdir(parents=True, exist_ok=True)
        short_ok = gerar_short(
            termo, p_num, p_dir, n_partes,
            text_file=args.text_file.strip(), descricao=args.descricao.strip(),
            url_longo=pub_state["url_longo"],
        )
        if not short_ok and resiliente:
            print(f"> [campanha-resiliencia] ⚠️ Short Parte {p_num} falhou na 1ª tentativa; retentando...")
            short_ok = gerar_short(
                termo, p_num, p_dir, n_partes,
                text_file=args.text_file.strip(), descricao=args.descricao.strip(),
                url_longo=pub_state["url_longo"],
            )
        if not short_ok:
            falhas.append(f"Short Parte {p_num}")
            continue
        meta_s = ler_json(p_dir / "youtube-metadata.json")
        thumb_s = p_dir / "youtube-thumbnail.jpg"
        titulo_s = str(meta_s.get("title") or termo).strip()
        titulo_base_norm = re.sub(r"\s*\((?:parte|part|teil|partie)\s*\d+(?:/\d+)?\)\s*$", "", titulo_s, flags=re.I).strip().lower()
        if titulo_base_norm in titulos_shorts_usados:
            # Diferencia o título usando o gancho/subtítulo próprio deste corte
            _cand_rot = ler_json(p_dir / "roteiro.json") or ler_json(p_dir / "shorts-metadata.json")
            _blocos_r = _cand_rot.get("blocos") if isinstance(_cand_rot, dict) else []
            _gancho_dif = ""
            if isinstance(_blocos_r, list) and len(_blocos_r) >= 2:
                _gancho_dif = str((_blocos_r[1] or {}).get("titulo_card") or (_blocos_r[0] or {}).get("titulo_card") or "").strip().title()
            if _gancho_dif and _gancho_dif.lower() not in titulo_base_norm:
                titulo_s = f"{termo}: {_gancho_dif}"
            else:
                titulo_s = f"{termo} — Episódio {p_num}"
        titulos_shorts_usados.add(re.sub(r"\s*\((?:parte|part|teil|partie)\s*\d+(?:/\d+)?\)\s*$", "", titulo_s, flags=re.I).strip().lower())
        if n_partes > 1 and not re.search(rf"\b(?:{_parte_word}|part|parte|teil|partie)\s*{p_num}\b", titulo_s, re.I):
            suf_p = f" ({_parte_word} {p_num}/{n_partes})"
            titulo_s = f"{titulo_s[:98 - len(suf_p)].rstrip()}{suf_p}"
            if isinstance(meta_s, dict) and meta_s:
                meta_s["title"] = titulo_s
                gravar_json(p_dir / "youtube-metadata.json", meta_s)
        desc_s_seo = _injetar_link_longo_desc(
            _garantir_hashtags_seo(meta_s.get("description", ""), termo, meta_s.get("tags", []), eh_short=True, idioma=lang_ativo),
            pub_state["url_longo"],
            lang_ativo,
            canal_h_ativo,
        )
        item_short = {
            "id": f"short_{p_num}", "parte": p_num, "tipo": "short", "tema": termo, "rotulo": f"Short Parte {p_num}",
            "pasta": str(p_dir), "arquivo": str(p_dir / "shorts.mp4"),
            "nome": f"📱 Short {p_num} (de {n_partes}): {titulo_s}",
            "thumbnail": str(thumb_s) if thumb_s.exists() else "",
            "titulo": titulo_s,
            "descricao": desc_s_seo,
            "tags": meta_s.get("tags", []),
            "duracao": meta_s.get("duracao") or duracao_video(p_dir / "shorts.mp4"),
            "status": "pendente", "url": "",
        }
        itens.append(item_short)
        print(f"> [campanha] ✅ Short Parte {p_num} salvo na pasta individual: {p_dir}")
        _publicar_imediato_se_ativo(item_short, total_partes_s=n_partes)

    # Verificação antes da publicação: mostra o que bloquearia cada vídeo, antes de qualquer envio
    comentario_usado = bool(ler_json(CONTENT_DIR / "comentario-status.json").get("usado"))
    print("\n" + "=" * 74)
    print("   VERIFICAÇÃO ANTES DA PUBLICAÇÃO")
    print("=" * 74)
    for it in itens:
        problemas = preflight_item(it, comentario_usado)
        it["preflight"] = {"pronto": not problemas, "problemas": problemas}
        gravar_json(Path(it["pasta"]) / "preflight.json", it["preflight"])
        if problemas:
            print(f"   ❌ {it['rotulo']}: BLOQUEADO")
            for pr in problemas:
                print(f"      - {pr}")
        else:
            print(f"   ✅ {it['rotulo']}: pronto para publicar")
    print("\n" + "=" * 74)
    if not falhas:
        print(f"   ✅ TODOS OS {total_videos} VÍDEOS FORAM GERADOS COM SUCESSO!")
    else:
        print(f"   ⚠️ {len(itens)} DE {total_videos} VÍDEOS GERADOS — falharam: {', '.join(falhas)}")
    for it in itens:
        print(f"   • {it['rotulo']}: {it['arquivo']} ({it['duracao']:.0f}s)")
    print("   Cada um na sua pasta, com título, descrição, tags e materiais próprios.")
    print("=" * 74 + "\n")

    def salvar_fila():
        cid = os.environ.get("VIDEO_MAKER_CHANNEL", "jhonatan-satiro")
        for it_c in itens:
            it_c.setdefault("canal_id", cid)
            it_c.setdefault("idioma", lang_ativo)
        dados = {
            "tipo": "campanha", "tema": termo, "canal_id": cid, "idioma": lang_ativo,
            "geradoEm": dt.datetime.now().isoformat(),
            "pasta": str(campanha_dir), "falhas": falhas, "itens": itens,
        }
        gravar_json(campanha_dir / "campanha.json", dados)
        gravar_json(CONTENT_DIR / "campanha-ativa.json", dados)
        if CANAIS is not None and hasattr(CANAIS, "mesclar_fila_revisao"):
            CANAIS.mesclar_fila_revisao(itens, tema=termo, tipo="campanha", canal_id=cid,
                                        pasta=str(campanha_dir), idioma=lang_ativo, manter_pendentes=True)
        else:
            gravar_json(CONTENT_DIR / "fila-revisao.json", dados)

    salvar_fila()        # a fila já fica gravada: se a publicação cair no meio, os vídeos gerados não se perdem

    # ==========================================================================
    # FASE 2: PUBLICAÇÃO SEQUENCIAL DE EVENTUAIS PENDENTES (SE --publish)
    # ==========================================================================
    nao_publicados: list[str] = list(pub_state["nao_publicados"])
    if args.publish:
        pendentes_f2 = [it for it in itens if it.get("status") == "pendente"]
        if pendentes_f2:
            print("\n" + "=" * 74)
            print("   🚀 PUBLICANDO ITENS RESTANTES NO YOUTUBE (1 A 1)")
            print("=" * 74)
        cota_estourou = pub_state["cota_estourou"]
        url_longo = pub_state["url_longo"]
        for it in pendentes_f2:
            if cota_estourou:
                it["status"], it["motivo_erro"] = "cota_excedida", "Cota diária da API atingida"
                nao_publicados.append(it["rotulo"])
                continue
            # Insere o link REAL do vídeo longo na descrição do Short (no idioma do canal)
            if it.get("tipo") == "short" and url_longo:
                it["descricao"] = _injetar_link_longo_desc(
                    it.get("descricao", ""), url_longo, lang_ativo, canal_h_ativo
                )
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

        # Interligação automática da série no YouTube: cria Playlist da Série na ordem + links cruzados nas descrições
        try:
            script_vinc = ROOT_DIR / "robots" / "vincular_serie_youtube.js"
            arq_camp_vinc = (campanha_dir / "campanha.json") if (campanha_dir / "campanha.json").exists() else (CONTENT_DIR / "campanha-ativa.json")
            if script_vinc.exists() and arq_camp_vinc.exists():
                print("\n> [campanha] 🔗 Criando Playlist exclusiva da série e interligando todos os vídeos via API...")
                subprocess.run(
                    [
                        "node",
                        str(script_vinc),
                        "--campanha-json", str(arq_camp_vinc),
                        "--channel", os.environ.get("VIDEO_MAKER_CHANNEL", "jhonatan-satiro"),
                        "--privacy", args.privacy,
                    ],
                    cwd=ROOT_DIR,
                    timeout=180,
                )
        except Exception as err_vinc:
            print(f"> [campanha] Aviso ao interligar série/playlist no YouTube: {err_vinc}")

        # Limpeza de espaço UMA vez, só depois de todos os envios (apaga apenas a mídia do que foi publicado)
        try:
            subprocess.run([PYTHON, str(ROOT_DIR / "robots" / "limpar_publicados.py")], cwd=ROOT_DIR, timeout=300)
        except Exception as err:
            print(f"> [campanha] Aviso na limpeza pós-publicação: {err}")

    # ==========================================================================
    # FASE 3: REVISÃO DE PUBLICAÇÃO E CONFIRMAÇÃO
    # ==========================================================================
    total_videos_camp = len(itens) or (1 + n_partes)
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
            print(f"   🎉🎉 CONFIRMAÇÃO: TODOS OS {total_videos_camp} VÍDEOS FORAM PUBLICADOS COM SUCESSO! 🎉🎉")
            print(f"   Tema: {termo} | Canal: {canal_h_ativo} | Privacidade: {args.privacy.upper()}")
            print(f"   Total publicado: {total_videos_camp} de {total_videos_camp} vídeos (1 Longo + {n_partes} Shorts)")
            print("=" * 74 + "\n")
        else:
            pendentes = ", ".join(nao_publicados + [f"{f} (não gerado)" for f in falhas])
            print(f"\n> [campanha] ⚠️ Atenção: nem tudo foi publicado — pendentes: {pendentes}.")
            print("> [campanha]    Os vídeos gerados continuam salvos e estão na fila de revisão do app para reenviar.")
    elif not falhas:
        print("\n" + "=" * 74)
        print("   🎉🎉 CAMPANHA COMPLETA GERADA COM SUCESSO! 🎉🎉")
        print(f"   Tema: {termo} | Canal: {canal_h_ativo}")
        print(f"   📁 1 Vídeo Longo 16:9 (15–40 min): {longo_mp4}")
        print(f"   📱 {n_partes} YouTube Shorts Verticais 9:16 (fixo ~60 s)")
        print(f"   Fila de aprovação gerada com {len(itens)} vídeos individuais!")
        print(f"   Arquivos salvos em: {campanha_dir}")
        print("=" * 74 + "\n")

    if not itens:
        sys.exit(2)
    if falhas:
        sys.exit(5)
    if nao_publicados:
        sys.exit(6)


if __name__ == "__main__":
    main()
