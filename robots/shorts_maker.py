#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==============================================================================
SISTEMA DE CRIAÇÃO E PUBLICAÇÃO AUTOMÁTICA DE YOUTUBE SHORTS (1080x1920)
COM APRESENTADOR FALANTE (JHONATAN SATIRO), LEGENDAS DINÂMICAS E B-ROLL
100% GRATUITO, LOCAL E INTEGRADO À API DO YOUTUBE
==============================================================================
"""

from __future__ import annotations

import argparse
try:
    from idioma_textos import T as _IT, localizar_ctas as _loc_cta, localizar_rotulo as _loc_rot
except ImportError:
    from robots.idioma_textos import T as _IT, localizar_ctas as _loc_cta, localizar_rotulo as _loc_rot
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

# Força UTF-8 na saída do console do Windows (evita erro de charmap em emojis e acentos)
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
        sys.stderr.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    except Exception:
        pass

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import imageio_ffmpeg
import numpy as np
from PIL import ImageDraw, ImageFont

from robots.avatar_falante import main as animar_avatar_falante
from robots.free_engine import get_avatar_path

_ORQ = None

ROOT_DIR = Path(__file__).resolve().parent.parent
CONTENT_DIR = ROOT_DIR / "content"
# Pasta da execução atual: campanha_maker define VM_EXEC_DIR. Sem a variável, é content/ (comportamento antigo).
EXEC_DIR = Path(os.environ["VM_EXEC_DIR"]) if os.environ.get("VM_EXEC_DIR") else CONTENT_DIR
TEMAS_DIR = CONTENT_DIR / "temas"
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()


def slugify(text: str, lang: str = "pt") -> str:
    norm = "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")
    clean = re.sub(r"[^a-zA-Z0-9]+", "-", norm.lower()).strip("-")
    return clean[:50] or "video"


def wrap_text_pil(text: str, font: ImageFont.ImageFont, max_w: int, draw: ImageDraw.ImageDraw) -> list[str]:
    """Quebra texto em linhas respeitando a largura máxima em pixels."""
    words = text.split()
    lines = []
    cur = []
    for w in words:
        cand = " ".join(cur + [w])
        bb = draw.textbbox((0, 0), cand, font=font)
        if (bb[2] - bb[0]) <= max_w:
            cur.append(w)
        else:
            if cur:
                lines.append(" ".join(cur))
            cur = [w]
    if cur:
        lines.append(" ".join(cur))
    return lines


def get_material_info(p: Path | str | None) -> tuple[str, str]:
    """Retorna o ícone e categoria documental do material no idioma do canal ativo."""
    lang_r = (os.environ.get("VIDEO_MAKER_LANG") or "pt-BR").strip().split("-")[0].lower()
    tab = {
        "pt": {
            "foto": ("📸 REGISTRO FOTOGRÁFICO", "ACERVO VISUAL"),
            "manchete": ("📰 MANCHETE & DOCUMENTO", "IMPRENSA OFICIAL"),
            "estatistica": ("📊 ESTATÍSTICA & MARCO", "DADOS COMPROVADOS"),
            "cronologia": ("🏛️ CRONOLOGIA HISTÓRICA", "LINHA DO TEMPO"),
            "conquista": ("🏆 CONQUISTA & IMPACTO", "IMPACTO GLOBAL"),
            "dossie": ("🔍 DOSSIÊ & INVESTIGAÇÃO", "EVIDÊNCIA FACTUAL"),
            "close": ("🔍 DETALHE EM CLOSE", "ÂNGULO EXCLUSIVO"),
        },
        "en": {
            "foto": ("📸 PHOTO ARCHIVE", "VISUAL RECORD"),
            "manchete": ("📰 HEADLINE & REPORT", "OFFICIAL PRESS"),
            "estatistica": ("📊 DATA & MILESTONE", "VERIFIED METRICS"),
            "cronologia": ("🏛️ HISTORICAL TIMELINE", "TIMELINE"),
            "conquista": ("🏆 IMPACT & MILESTONE", "GLOBAL IMPACT"),
            "dossie": ("🔍 DOSSIER & CASE", "FACTUAL EVIDENCE"),
            "close": ("🔍 CLOSE-UP DETAIL", "EXCLUSIVE ANGLE"),
        },
        "de": {
            "foto": ("📸 FOTOARCHIV", "BILDDOKUMENT"),
            "manchete": ("📰 SCHLAGZEILE & BERICHT", "PRESSEBERICHT"),
            "estatistica": ("📊 DATEN & MEILENSTEIN", "BELEGTE FAKTEN"),
            "cronologia": ("🏛️ ZEITLINIE", "CHRONOLOGIE"),
            "conquista": ("🏆 ERFOLG & WIRKUNG", "GLOBALE WIRKUNG"),
            "dossie": ("🔍 DOSSIER & ANALYSE", "FAKTENLAGE"),
            "close": ("🔍 DETAILANSICHT", "EXKLUSIVER BLICK"),
        },
        "es": {
            "foto": ("📸 REGISTRO FOTOGRÁFICO", "ARCHIVO VISUAL"),
            "manchete": ("📰 TITULAR & DOCUMENTO", "PRENSA OFICIAL"),
            "estatistica": ("📊 DATOS & HITO", "DATOS VERIFICADOS"),
            "cronologia": ("🏛️ CRONOLOGÍA HISTÓRICA", "LÍNEA DE TIEMPO"),
            "conquista": ("🏆 IMPACTO & LOGRO", "IMPACTO GLOBAL"),
            "dossie": ("🔍 DOSIER & ANÁLISIS", "EVIDENCIA FACTUAL"),
            "close": ("🔍 DETALLE EN CLOSE-UP", "ÁNGULO EXCLUSIVO"),
        },
        "fr": {
            "foto": ("📸 ARCHIVE PHOTO", "DOCUMENT VISUEL"),
            "manchete": ("📰 TITRE & DOCUMENT", "PRESSE OFFICIELLE"),
            "estatistica": ("📊 DONNÉES & REPÈRE", "CHIFFRES CLÉS"),
            "cronologia": ("🏛️ CHRONOLOGIE", "LIGNE DU TEMPS"),
            "conquista": ("🏆 IMPACT & SUCCÈS", "IMPACT MONDIAL"),
            "dossie": ("🔍 DOSSIER & ENQUÊTE", "PREUVE FACTUELLE"),
            "close": ("🔍 DÉTAIL GROS PLAN", "ANGLE EXCLUSIF"),
        },
    }
    t = tab.get(lang_r, tab["en"])
    if not p:
        return t["foto"]
    name = Path(p).name.lower()
    if "manchete" in name:
        return t["manchete"]
    elif "estatistica" in name:
        return t["estatistica"]
    elif "cronologia" in name:
        return t["cronologia"]
    elif "conquista" in name:
        return t["conquista"]
    elif "dossie" in name:
        return t["dossie"]
    elif "crop" in name or "close" in name:
        return t["close"]
    return t["foto"]


def extrair_envelope_audio(ffmpeg_bin: str, mp3_path: Path, n_frames: int) -> np.ndarray:
    """Extrai envelope RMS suavizado de energia da voz para animação áudio-reativa."""
    try:
        raw = subprocess.run([ffmpeg_bin, "-loglevel", "error", "-i", str(mp3_path), "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                             capture_output=True, timeout=45).stdout
        if not raw:
            return np.zeros(n_frames, dtype=np.float32)
        a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0
        hop = 16000 // 30
        env = np.array([np.sqrt(np.mean(a[i:i + hop] ** 2)) if i < len(a) else 0.0 for i in range(0, n_frames * hop, hop)])
        p95 = np.percentile(env, 95) if len(env) > 0 else 1.0
        env = env / (p95 + 1e-6)
        return np.clip(np.convolve(env, np.ones(4) / 4.0, mode="same"), 0.0, 1.0)
    except Exception:
        return np.zeros(n_frames, dtype=np.float32)


def publicar_shorts_no_youtube(
    saida_final_mp4: Path,
    termo: str,
    topic_dir: Path,
    privacy: str = "public",
    titulo: str = "",
    descricao: str = "",
    tags_custom: list[str] = None,
    part: int = 0,
    total_parts: int = 3,
) -> dict:
    """Publica o Short vertical diretamente no canal do YouTube com metadados e tags #Shorts."""
    canal_h = (os.environ.get("VIDEO_MAKER_CHANNEL_HANDLE", "@jhonatan.satiro") or "@jhonatan.satiro").strip()
    canal_id = (os.environ.get("VIDEO_MAKER_CHANNEL", "jhonatan-satiro") or "jhonatan-satiro").strip()
    canal_tag = re.sub(r"[^0-9A-Za-zÀ-ÿ]", "", canal_h.lstrip("@").title()) or "Canal"
    print("\n" + "=" * 70)
    print(f"   PUBLICANDO YOUTUBE SHORTS AUTOMATICAMENTE NO CANAL {canal_h.upper()}")
    print("=" * 70)

    from robots import shorts_regras as R
    lang_pub = (os.environ.get("VIDEO_MAKER_LANG") or "pt-BR").strip() or "pt-BR"
    tag_tema_pub, tag_nicho_pub, _ = R.curar_hashtags_tema(termo, idioma=lang_pub)
    _lr_pub = lang_pub.split("-")[0].lower()
    if titulo:
        title = str(titulo).strip()[:95]
    else:
        _tit_fb = {
            "pt": f"Por que todo mundo está falando de {termo}?",
            "en": f"Why everyone is talking about {termo}",
            "de": f"Warum gerade alle über {termo} sprechen",
            "es": f"Por qué todos hablan de {termo}",
            "fr": f"Pourquoi tout le monde parle de {termo}",
        }
        title = _tit_fb.get(_lr_pub, _tit_fb["en"])[:95]

    if descricao:
        desc = descricao[:4900]
    else:
        _tag_t = re.sub(r"[^0-9A-Za-zÀ-ÿ]", "", termo.title())
        _desc_fb = {
            "pt": f"{termo} — deixe sua opinião nos comentários!\n\nInscreva-se em {canal_h}!\n\n#Shorts #{_tag_t} #{canal_tag}",
            "en": f"{termo} — drop your thoughts in the comments!\n\nSubscribe to {canal_h}!\n\n#Shorts #{_tag_t} #{canal_tag}",
            "de": f"{termo} — schreib deine Meinung in die Kommentare!\n\nAbonniere {canal_h}!\n\n#Shorts #{_tag_t} #{canal_tag}",
            "es": f"{termo} — ¡deja tu opinión en los comentarios!\n\nSuscríbete a {canal_h}!\n\n#Shorts #{_tag_t} #{canal_tag}",
            "fr": f"{termo} — donnez votre avis en commentaire !\n\nAbonnez-vous à {canal_h} !\n\n#Shorts #{_tag_t} #{canal_tag}",
        }
        desc = _desc_fb.get(_lr_pub, _desc_fb["en"])

    if tags_custom:
        tags = tags_custom
    else:
        tags = [termo, "shorts", canal_h]
        if part > 0:
            tags.append(f"part {part}")

    # Remove qualquer thumbnail antiga 16:9 de vídeo longo para não misturar no Short
    old_thumb = CONTENT_DIR / "youtube-thumbnail.jpg"
    if old_thumb.exists():
        try:
            old_thumb.unlink(missing_ok=True)
        except Exception:
            pass

    # Verifica se já existe documentário longo correspondente no canal para linkar no topo da descrição (Funil Shorts -> Longo)
    long_video_url = ""
    hist_json = CONTENT_DIR / "historico-temas.json"
    if hist_json.exists():
        try:
            hdata = json.loads(hist_json.read_text(encoding="utf-8"))
            for v in hdata:
                if (
                    v.get("tipo") == "longo"
                    and v.get("tema", "").lower() == termo.lower()
                    and v.get("url")
                    and (v.get("canal_id") or "jhonatan-satiro") == canal_id
                ):
                    long_video_url = v["url"]
                    break
        except Exception:
            pass

    if long_video_url:
        _fnl_map = {
            "pt": f"🎬 ASSISTA AO DOCUMENTÁRIO COMPLETO: {long_video_url}\n\n",
            "en": f"🎬 WATCH THE FULL DOCUMENTARY: {long_video_url}\n\n",
            "de": f"🎬 GANZE DOKUMENTATION ANSEHEN: {long_video_url}\n\n",
            "es": f"🎬 MIRA EL DOCUMENTAL COMPLETO: {long_video_url}\n\n",
            "fr": f"🎬 REGARDEZ LE DOCUMENTAIRE COMPLET : {long_video_url}\n\n",
        }
        funnel_cta = _fnl_map.get(_lr_pub, _fnl_map["en"])
        if funnel_cta not in desc:
            desc = funnel_cta + desc

    # Registra o diretório ativo do tema e metadados base para rastreamento e limpeza
    (CONTENT_DIR / "current-topic-dir.txt").write_text(str(topic_dir), encoding="utf-8")
    (EXEC_DIR / "current-topic-dir.txt").write_text(str(topic_dir), encoding="utf-8")
    content_meta = {
        "searchTerm": termo,
        "prefix": "Quem é",
        "title": title,
        "tipo": "shorts",
        "part": part,
        "totalParts": total_parts
    }
    (topic_dir / "content.json").write_text(json.dumps(content_meta, ensure_ascii=False, indent=2), encoding="utf-8")

    # Cria script Node temporário usando a infraestrutura autenticada já existente em robots/youtube.js
    pub_script = topic_dir / "publicar_shorts.js"
    pub_code = f"""
    const path = require('path')
    const fs = require('fs')
    const youtubeRobot = require('{ROOT_DIR.as_posix()}/robots/youtube.js')

    async function run() {{
      const customContent = {{
        searchTerm: {json.dumps(termo)},
        prefix: 'Quem é',
        privacyStatus: {json.dumps(privacy)},
        lang: {json.dumps(lang_pub)}
      }}
      const contentDir = path.resolve('{CONTENT_DIR.as_posix()}')

      // Sobrescreve metadados no youtube-override.json
      const overridePath = path.join(contentDir, 'youtube-override.json')
      fs.writeFileSync(overridePath, JSON.stringify({{
        title: {json.dumps(title)},
        description: {json.dumps(desc)},
        tags: {json.dumps(tags)}
      }}, null, 2), 'utf-8')

      const publishAtVal = {json.dumps((os.environ.get("YOUTUBE_PUBLISH_AT") or "").strip())}
      console.log(`> [youtube-robot] Enviando Short vertical (Full HD 1080x1920) para o canal...`)
      await youtubeRobot({{
        channel: {json.dumps(os.environ.get("VIDEO_MAKER_CHANNEL") or "jhonatan-satiro")},
        privacyStatus: {json.dumps(privacy)},
        ...(publishAtVal ? {{ publishAt: publishAtVal }} : {{}}),
        dir: {json.dumps(topic_dir.as_posix())},
        videoFile: {json.dumps(saida_final_mp4.as_posix())},
        title: {json.dumps(title)},
        description: {json.dumps(desc)},
        tags: {json.dumps(tags)}
      }})
      console.log('> [youtube-robot] ✅ SHORT PUBLICADO COM SUCESSO NO YOUTUBE!')
    }}
    run().catch(err => {{
      console.error('> [youtube-robot] Erro no envio do Short:', err)
      process.exit(1)
    }})
    """
    pub_script.write_text(pub_code, encoding="utf-8")

    try:
        creation = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        subprocess.run(["node", str(pub_script)], check=True, timeout=300, creationflags=creation)
        # Recupera o recibo do upload
        recibo_path = EXEC_DIR / "ultimo-upload.json"
        if recibo_path.exists():
            recibo = json.loads(recibo_path.read_text(encoding="utf-8"))
            if topic_dir.exists():
                try:
                    (topic_dir / "youtube-publicado.json").write_text(json.dumps(recibo, indent=2), encoding="utf-8")
                except Exception:
                    pass
            print(f"> [shorts-maker] Link Oficial do Short: {recibo.get('url')}")
            try:
                from robots import shorts_regras
                shorts_regras.registrar_publicacao(termo, recibo, tipo="shorts",
                                                   origem=os.environ.get("SHORTS_ORIGEM", "manual"), titulo=title)
            except Exception as hist_err:
                print(f"> [shorts-maker] Aviso ao gravar histórico: {hist_err}")
            # Exclusão automática somente após publicação confirmada (nunca por temporizador)
            if (recibo.get("url") or recibo.get("videoId")) and os.environ.get("VIDEO_MAKER_SEM_LIMPEZA") != "1":
                try:
                    from robots import pasta_video as _PV
                    _t_res = topic_dir.resolve()
                    _em_temas_ou_videos = (
                        (CONTENT_DIR / "temas").resolve() in _t_res.parents
                        or (ROOT_DIR / "videos").resolve() in _t_res.parents
                    )
                    if _em_temas_ou_videos and _t_res.exists() and _PV._apagar_forcado(_t_res):
                        print(f"> [shorts-maker] 🗑️ Pasta do Short apagada após publicação confirmada: {_t_res}")
                        _videos_raiz = (ROOT_DIR / "videos").resolve()
                        _pai = _t_res.parent
                        while _pai != _videos_raiz and _videos_raiz in _pai.parents:
                            try:
                                if _pai.exists() and not any(_pai.iterdir()):
                                    _pai.rmdir()
                                else:
                                    break
                            except Exception:
                                break
                            _pai = _pai.parent
                except Exception as del_err:
                    print(f"> [shorts-maker] Aviso ao limpar pasta publicada do Short: {del_err}")
            return recibo
    except Exception as e:
        print(f"> [shorts-maker] Aviso na publicação: {e}")
    finally:
        try:
            pub_script.unlink(missing_ok=True)
        except Exception:
            pass
    return {}


MATERIAIS_DO_SHORT = (
    "mat_*.png", "short_img_*.png", "clipe_*.mp4", "clipe_bruto_*", "bandeira.*", "mapa.*", "short_bruto.mp4",
    "efeitos.wav", "trilha.wav", "avatar_falando.mp4", "shorts-voice*.mp3", "*.sapi.wav", "temp_*.mp4", "*.tmp",
)


def preparar_pasta_do_short(t_dir: Path) -> None:
    """Antes de gerar: tira o resultado e os recibos de uma geração anterior desta mesma pasta
    (um shorts.mp4 velho nunca mais passa por 'gerado agora' se a geração nova falhar)."""
    for nome in ("shorts.mp4", "short_bruto.mp4", "youtube-publicado.json", "controle.json", "youtube-override.json",
                 "youtube-metadata.json", "youtube-thumbnail.jpg", "shorts-capa.jpg", "shorts-thumb-frame0.png"):
        try:
            (t_dir / nome).unlink(missing_ok=True)
        except Exception:
            pass
    for velho in t_dir.glob("short_parte*.mp4"):
        try:
            velho.unlink()
        except Exception:
            pass
    for sub_limpar in ("materiais", "extra_midia", "web_prints", "clipes_extra", "dub_clipes", "clipes", "fotos"):
        shutil.rmtree(t_dir / sub_limpar, ignore_errors=True)
    (t_dir / "materiais").mkdir(parents=True, exist_ok=True)


def organizar_materiais_do_short(t_dir: Path) -> int:
    """Depois de pronto: na raiz da pasta ficam só o vídeo, a capa e os metadados;
    fotos, clipes, voz, avatar e trilhas usados vão para `materiais/` deste Short."""
    mat = t_dir / "materiais"
    mat.mkdir(parents=True, exist_ok=True)
    n = 0
    for padrao in MATERIAIS_DO_SHORT:
        for arq in t_dir.glob(padrao):
            if arq.is_file():
                try:
                    os.replace(arq, mat / arq.name)
                    n += 1
                except Exception:
                    pass
    return n


def _tema_reserva(R) -> str:
    arq = CONTENT_DIR / "temas-reserva.txt"
    if arq.exists():
        for linha in arq.read_text(encoding="utf-8").splitlines():
            tema = linha.split(";", 1)[0].strip()
            if tema and not tema.startswith("#") and not R.ja_publicado(tema):
                return tema
    return ""


def main():
    import atexit
    try:
        from robots.hw_accel import TravaEnergiaWindows
        _trava_sm = TravaEnergiaWindows()
        _trava_sm.__enter__()
        atexit.register(lambda: _trava_sm.__exit__(None, None, None))
    except Exception:
        pass
    from robots import shorts_regras as R
    import robots.free_engine as fe

    ap = argparse.ArgumentParser(description="YouTube Shorts vertical de 75 a 120 s com apresentador falante")
    ap.add_argument("--term", default="", help="Tema (vazio = TOP 1 do radar ainda não usado)")
    ap.add_argument("--privacy", default="public", choices=["public", "unlisted", "private"])
    ap.add_argument("--no-publish", action="store_true", help="Só gera (para revisar/aprovar no app)")
    ap.add_argument("--publish-at", default="", help="Agendar: ISO 8601, ex. 2026-11-09T12:00:00-03:00")
    ap.add_argument("--forcar", action="store_true", help="Gera mesmo se o tema já foi publicado nos últimos 60 dias")
    ap.add_argument("--max-duration", type=float, default=120.0)
    ap.add_argument("--min-duration", type=float, default=75.0)
    ap.add_argument("--rate", default="", help="Velocidade da voz natural de narração (padrão do canal ou +2%%)")
    ap.add_argument("--voz", default="", help="Voz neural Edge-TTS (padrão do canal ou pt-BR-AntonioNeural)")
    ap.add_argument("--channel", default="", help="ID/slug do canal cadastrado em content/canais.json")
    ap.add_argument("--lang", default="", help="Idioma do Short (pt-BR, pt-AO, en-US, es-ES, fr-FR, de-AT, de-DE)")
    ap.add_argument("--title", default="")
    ap.add_argument("--desc", default="")
    ap.add_argument("--tags", default="")
    ap.add_argument("--part", type=int, default=0, help="Número da parte na série de Shorts (1 a 5)")
    ap.add_argument("--total-parts", type=int, default=5,
                    help="Máximo de partes da série (padrão 5). A série é dinâmica: encolhe se faltar material em alta")
    ap.add_argument("--trilogia", "--serie", dest="trilogia", action="store_true",
                    help="Gera a série completa de Shorts (até 5 partes de 85+ s cada, conforme o material em alta)")
    ap.add_argument("--min-duration-serie", type=float, default=85.0, help="Duração mínima de cada parte da série (padrão 85 s)")
    ap.add_argument("--max-duration-serie", type=float, default=120.0, help="Duração máxima de cada parte da série (padrão 120 s)")
    ap.add_argument("--sem-radar", action="store_true",
                    help="Roteiro antigo, só com a história da Wikipédia (sem buscar o que está em alta)")
    ap.add_argument("--contar-partes", action="store_true",
                    help="Só informa quantas partes a série terá com o material em alta de agora e sai")
    ap.add_argument("--url-longo", default="", help="Link do vídeo longo para incluir no CTA da Parte 3")
    ap.add_argument("--output-dir", default="", help="Pasta de saída isolada para este vídeo")
    ap.add_argument("--usar-avatar", action="store_true", help="Força renderização com avatar falante")
    ap.add_argument("--sem-avatar", action="store_true", help="Gera em modo faceless/dark sem avatar")
    ap.add_argument("--enigma-tipo", default="", help="Força o arquétipo do teste visual (ex: radar_tatico, grade_relogios, etc.)")
    ap.add_argument("--enigma-dif", default="", help="Força a dificuldade do teste visual (normal, dificil, extremo, impossivel)")
    ap.add_argument("--text-file", default="", help="Arquivo .txt com roteiro personalizado para seguir fielmente")
    ap.add_argument("--descricao", default="", help="Descrição personalizada do tema para orientar/narrar o Short")
    ap.add_argument("--nota-minima", type=float, default=95.0, help="Nota mínima do Quality Gate V6 (0-100)")
    ap.add_argument("--sem-auto-melhorar", action="store_true", help="Desativa auto-cura do Quality Gate V6")
    args = ap.parse_args()
    if getattr(args, "publish_at", ""):
        os.environ["YOUTUBE_PUBLISH_AT"] = str(args.publish_at).strip()

    CANAIS = None
    try:
        from robots import canais as CANAIS
        if args.channel or args.lang:
            CANAIS.aplicar_env_canal(args.channel or None, idioma_override=(args.lang or None))
        elif not os.environ.get("VIDEO_MAKER_CHANNEL"):
            CANAIS.aplicar_env_canal(None, idioma_override=(args.lang or None))
    except Exception:
        pass
    lang_ativo = (args.lang or os.environ.get("VIDEO_MAKER_LANG") or "pt-BR").strip() or "pt-BR"
    os.environ["VIDEO_MAKER_LANG"] = lang_ativo
    args.voz = (args.voz or os.environ.get("VIDEO_MAKER_VOICE") or "pt-BR-AntonioNeural").strip()
    if CANAIS is not None and hasattr(CANAIS, "voz_para_idioma"):
        args.voz = CANAIS.voz_para_idioma(lang_ativo, args.voz)
    args.rate = (args.rate or os.environ.get("VIDEO_MAKER_RATE") or "+5%").strip()
    videos_base = Path(os.environ["VIDEO_MAKER_VIDEOS_DIR"]) if os.environ.get("VIDEO_MAKER_VIDEOS_DIR") else (ROOT_DIR / "videos")
    canal_ativo_id = os.environ.get("VIDEO_MAKER_CHANNEL", "jhonatan-satiro")
    if args.sem_avatar:
        usar_avatar = False
    elif args.usar_avatar:
        usar_avatar = True
    elif os.environ.get("VIDEO_MAKER_USAR_AVATAR") in ("0", "1"):
        usar_avatar = (os.environ.get("VIDEO_MAKER_USAR_AVATAR") == "1")
    else:
        try:
            from robots import canais as CANAIS
            usar_avatar = CANAIS.usar_avatar_ativo(canal_ativo_id)
        except Exception:
            usar_avatar = True
    os.environ["VIDEO_MAKER_USAR_AVATAR"] = "1" if usar_avatar else "0"
    canal_handle_ativo = os.environ.get("VIDEO_MAKER_CHANNEL_HANDLE", "@jhonatan.satiro").strip() or "@jhonatan.satiro"
    canal_id_yt_ativo = os.environ.get("VIDEO_MAKER_CHANNEL_ID_YT", "").strip() or (
        "UCrtwJqjr28ewq25vgwFKBCA" if canal_ativo_id == "jhonatan-satiro" else ""
    )

    hist = R.carregar_historico()
    pergunta = os.environ.get("VIRAL_PERGUNTA", "").strip()
    manchete = os.environ.get("VIRAL_MANCHETE", "").strip()
    termo = args.term.strip()
    if not termo:
        s = R.tema_do_radar(hist)
        if s:
            termo = s["tema"]
            pergunta = pergunta or s.get("pergunta", "")
            manchete = manchete or s.get("manchete", "")
            print(f"> [radar] TOP do radar ainda não usado: {termo}")
        else:
            termo = _tema_reserva(R)
    if not termo:
        print("> [shorts-maker] ❌ Nenhum tema novo disponível (radar vazio e reserva toda usada). Use --term.")
        sys.exit(2)
    usado = R.ja_publicado(termo, hist=hist)
    if usado and not args.forcar and not args.part and not args.trilogia:
        print(f"> [shorts-maker] ❌ TEMA REPETIDO: '{termo}' já foi publicado ({usado.get('url') or usado.get('titulo', '')}).")
        print("> [shorts-maker]    Escolha outro tema ou rode com --forcar.")
        sys.exit(3)

    if _ORQ is not None:
        try:
            _plano_s = _ORQ.preparar_plano_producao(
                tema=termo,
                canal_id=canal_ativo_id,
                idioma=lang_ativo,
                modo="shorts",
                arquivo_roteiro=getattr(args, "text_file", "") or "",
                descricao=getattr(args, "descricao", "") or "",
                usar_avatar=usar_avatar,
            )
            _e3_s = _plano_s.get("etapas", {}).get("agente_3_roteiro_continuidade", {})
            _e5_s = _plano_s.get("etapas", {}).get("agente_5_audio_edicao", {})
            print(
                f"> [orquestrador] 🤖 8 Agentes alinhados para Shorts ({canal_handle_ativo} | {lang_ativo}): "
                f"roteiro={_e3_s.get('modo_roteiro', 'padrao')} | voz={_e5_s.get('voz_principal', args.voz)} | "
                f"avatar={'Sim' if usar_avatar else 'Dark'}",
                flush=True,
            )
        except Exception as _err_orq_s:
            print(f"> [orquestrador] Aviso no planejamento de Shorts: {_err_orq_s}", flush=True)

    # Tema vindo do radar pode ser um ÂNGULO ("GTA 6 lançamento"): as notícias seguem o ângulo; a Wikipédia e as
    # fotos seguem o tema-mãe ("GTA 6" / "Grand Theft Auto VI"); a fala usa o tema-mãe.
    info_radar = R.info_tema_radar(termo)
    tema_base = (info_radar.get("tema_base") or "").strip()
    pergunta = pergunta or info_radar.get("pergunta", "")
    manchete = manchete or info_radar.get("manchete", "")
    fatos = {"titulo": termo, "texto": "", "frases": []}
    termo_fala = tema_base or termo
    termo_midia = termo
    texto_custom = ""
    if getattr(args, "text_file", "") and Path(args.text_file).exists():
        _tf_txt = Path(args.text_file).read_text(encoding="utf-8-sig", errors="ignore").lstrip("\ufeff").strip()
        if _tf_txt:
            texto_custom = _tf_txt
    elif getattr(args, "descricao", "").strip():
        manchete = manchete or args.descricao.strip()

    RV, contexto_alta = None, {}
    fatos_rv = {**fatos, "frases": []}
    modo_historia_local = False

    def partes_da_serie(maximo: int) -> int:
        return min(3, max(1, maximo))

    if args.contar_partes:
        n_partes = partes_da_serie(args.total_parts)
        (EXEC_DIR / "serie-partes.json").write_text(json.dumps({"tema": termo, "partes": n_partes}, ensure_ascii=False),
                                                     encoding="utf-8")
        print(f"> [shorts-maker] Série: {n_partes} parte(s) para '{termo}'")
        print(f"SERIE_PARTES={n_partes}")
        return

    def _traduzir_blocos_short(lista_blocos: list[dict]) -> list[dict]:
        """Traduz blocos de fala, badge e destaque em paralelo com retentativas para o idioma do canal."""
        if not lang_ativo:
            return lista_blocos
        if lang_ativo.lower().startswith("pt"):
            if not CANAIS:
                return lista_blocos
            for _b in lista_blocos:
                for _campo in ("texto", "destaque"):
                    _val = str(_b.get(_campo) or "").strip()
                    if _val:
                        try:
                            _trad = CANAIS.traduzir_texto_livre(_val, "pt-BR", "auto")
                            if _trad and _trad.strip():
                                _b[_campo] = _trad.strip()
                                if _campo == "texto" and "text" in _b:
                                    _b["text"] = _trad.strip()
                        except Exception:
                            pass
            return lista_blocos
        if not CANAIS:
            # Sem tradutor: ao menos nenhum CTA/rótulo pode ficar em português.
            for _b in lista_blocos:
                _b["texto"] = _loc_cta(str(_b.get("texto") or ""), lang_ativo)
                for _c in ("badge", "destaque"):
                    if _b.get(_c):
                        _b[_c] = _loc_rot(str(_b[_c]), lang_ativo)
            return lista_blocos

        _lang_root = lang_ativo.split("-")[0].lower()
        _badge_map = {
            "en": {
                "EM ALTA MULTI-FONTE": "TRENDING MULTI-SOURCE",
                "EM ALTA AGORA": "TRENDING NOW",
                "E VOCÊ?": "AND YOU?",
                "NO YOUTUBE HOJE": "ON YOUTUBE TODAY",
                "O IMPACTO REAL": "THE REAL IMPACT",
                "POR TRÁS DO DEBATE": "BEHIND THE DEBATE",
                "O QUE OBSERVAR": "WHAT TO OBSERVE",
                "VISÃO GERAL": "OVERVIEW",
                "VIRADA DE CHAVE": "KEY TURN",
                "FATO OCULTO": "HIDDEN FACT",
                "RETA FINAL": "FINAL STRETCH",
                "ATUALIZAÇÃO": "UPDATE",
                "MAIS PROCURADO": "MOST SEARCHED",
                "INTERESSE EM ALTA": "RISING INTEREST",
                "REPERCUSSÃO ONLINE": "ONLINE BUZZ",
                "DEBATE NA COMUNIDADE": "COMMUNITY DEBATE",
                "O CONTEXTO": "THE CONTEXT",
            },
            "es": {
                "EM ALTA MULTI-FONTE": "TENDENCIA MULTI-FUENTE",
                "EM ALTA AGORA": "TENDENCIA AHORA",
                "E VOCÊ?": "¿Y TÚ?",
                "NO YOUTUBE HOJE": "EN YOUTUBE HOY",
                "VIRADA DE CHAVE": "GIRO CLAVE",
                "FATO OCULTO": "DATO OCULTO",
                "RETA FINAL": "RECTA FINAL",
                "ATUALIZAÇÃO": "ACTUALIZACIÓN",
                "MAIS PROCURADO": "MÁS BUSCADO",
            },
            "fr": {
                "EM ALTA MULTI-FONTE": "TENDANCE MULTI-SOURCE",
                "EM ALTA AGORA": "TENDANCE ACTUELLE",
                "E VOCÊ?": "ET VOUS ?",
                "NO YOUTUBE HOJE": "SUR YOUTUBE AUJOURD'HUI",
                "VIRADA DE CHAVE": "TOURNANT CLÉ",
                "FATO OCULTO": "FAIT CACHÉ",
                "RETA FINAL": "DERNIÈRE LIGNE DROITE",
                "ATUALIZAÇÃO": "MISE À JOUR",
                "MAIS PROCURADO": "PLUS RECHERCHÉ",
            },
            "de": {
                "EM ALTA MULTI-FONTE": "TREND MULTI-QUELLE",
                "EM ALTA AGORA": "JETZT IM TREND",
                "E VOCÊ?": "UND DU?",
                "NO YOUTUBE HOJE": "HEUTE AUF YOUTUBE",
                "O IMPACTO REAL": "DIE ECHTE WIRKUNG",
                "POR TRÁS DO DEBATE": "HINTER DER DEBATTE",
                "O QUE OBSERVAR": "WORAUF ACHTEN",
                "VISÃO GERAL": "ÜBERBLICK",
                "VIRADA DE CHAVE": "WENDEPUNKT",
                "FATO OCULTO": "VERSTECKTER FAKT",
                "RETA FINAL": "ENDSPURT",
                "ATUALIZAÇÃO": "UPDATE",
                "MAIS PROCURADO": "MEISTGESUCHT",
            },
            "it": {
                "EM ALTA MULTI-FONTE": "TENDENZA MULTI-FONTE",
                "EM ALTA AGORA": "DI TENDENZA ORA",
                "E VOCÊ?": "E TU?",
                "NO YOUTUBE HOJE": "SU YOUTUBE OGGI",
                "VIRADA DE CHAVE": "SVOLTA CHIAVE",
                "FATO OCULTO": "FATTO NASCOSTO",
                "RETA FINAL": "RUSH FINALE",
                "ATUALIZAÇÃO": "AGGIORNAMENTO",
                "MAIS PROCURADO": "PIÙ CERCATO",
            },
        }.get(_lang_root, {})

        def _trad_com_retry(txt_in: str) -> tuple[str, bool]:
            t_in = str(txt_in or "").strip()
            if not t_in:
                return t_in, True
            for _tent in range(3):
                try:
                    res = CANAIS.traduzir_texto_livre(t_in, lang_ativo, "pt")
                    if res and res.strip():
                        return res.strip(), (res.strip().lower() != t_in.lower())
                except Exception:
                    pass
                time.sleep(0.25 * (_tent + 1))
            return t_in, False

        _pt_markers_sh_re = re.compile(
            r"[ãõçáéíóúâêôà]|(?:\b(?:não|você|para|sobre|como|mais|também|entre|história|verdade|"
            r"neste|nesse|momento|assunto|aparece|alta|plataformas|mesmo|tempo|agora|ainda|isso|isto|"
            r"esse|essa|esta|este|aquele|aquela|com|sem|por|dos|das|nos|nas|aos|pelo|pela|uma|uns|umas|"
            r"que|onde|quando|porque|muito|pouco|antes|depois|sempre|nunca|pode|fazer|tudo|cada|"
            r"últimas|novidades)\b)",
            re.I,
        )

        def _precisa_trad_sh(b_it: dict) -> bool:
            if b_it.get("_traduzido_para") != lang_ativo:
                return True
            return bool(_pt_markers_sh_re.search(str(b_it.get("texto") or "")))

        def _trad_item(b_it: dict) -> None:
            if not _precisa_trad_sh(b_it):
                return
            ok_all = True
            for campo in ("texto", "badge", "destaque"):
                val_orig = str(b_it.get(campo) or "").strip()
                if not val_orig:
                    continue
                if campo == "badge" and val_orig.upper() in _badge_map:
                    b_it[campo] = _badge_map[val_orig.upper()]
                    continue
                traduzido, mudou = _trad_com_retry(val_orig)
                if campo == "texto" and (not mudou and _pt_markers_sh_re.search(val_orig)):
                    ok_all = False
                b_it[campo] = traduzido.upper() if campo == "destaque" else traduzido
                if campo == "texto" and "text" in b_it:
                    b_it["text"] = b_it[campo]
            # Rede de segurança: CTA/rótulo em PT que sobrou vira o equivalente no idioma do canal
            b_it["texto"] = _loc_cta(str(b_it.get("texto") or ""), lang_ativo)
            for _c in ("badge", "destaque"):
                if b_it.get(_c):
                    b_it[_c] = _loc_rot(str(b_it[_c]), lang_ativo)
            if b_it.get("texto"):
                try:
                    b_it["destaques"] = R.destaque_de(b_it["texto"], termo_fala)
                except Exception:
                    pass
            if ok_all:
                b_it["_traduzido_para"] = lang_ativo

        pendentes = [b for b in lista_blocos if _precisa_trad_sh(b)]
        if len(pendentes) > 1:
            try:
                from concurrent.futures import ThreadPoolExecutor as _ShTrPool
                with _ShTrPool(max_workers=6) as _stp:
                    list(_stp.map(_trad_item, pendentes))
            except Exception:
                for b_it in pendentes:
                    _trad_item(b_it)
        else:
            for b_it in pendentes:
                _trad_item(b_it)
        return lista_blocos

    def gerar_um_short(p_num: int, total_p: int = 5, info_viral_pronto: dict | None = None):
        info_viral = info_viral_pronto
        min_dur = max(75.0, float(args.min_duration))
        max_dur = min(120.0, float(args.max_duration))
        if p_num > 0:
            min_dur = max(min_dur, 85.0, float(args.min_duration_serie))
            max_dur = min(max_dur, float(args.max_duration_serie))
        if min_dur > max_dur:
            raise ValueError(
                f"Intervalo de duração inválido para Short: mínimo {min_dur:.0f}s > máximo {max_dur:.0f}s."
            )
        tag_parte = f" (Parte {p_num} de {total_p})" if p_num > 0 and total_p > 1 else ""
        print("\n" + "=" * 70)
        print(f"   YOUTUBE SHORT Full HD 1080x1920 | Tema: {termo}{tag_parte} | agentes Direto")
        print("=" * 70)
        parte_nome = f"parte_{p_num}" if p_num > 0 else "parte_1"
        if getattr(args, "output_dir", None):
            t_dir = Path(args.output_dir)
        else:
            slug_tema_lang = slugify(termo) if lang_ativo == "pt-BR" else f"{slugify(termo)}_{slugify(lang_ativo)}"
            t_dir = videos_base / slug_tema_lang / "shorts" / parte_nome
        t_dir.mkdir(parents=True, exist_ok=True)
        preparar_pasta_do_short(t_dir)
        try:
            (CONTENT_DIR / "current-topic-dir.txt").write_text(str(t_dir), encoding="utf-8")
            (EXEC_DIR / "current-topic-dir.txt").write_text(str(t_dir), encoding="utf-8")
        except Exception:
            pass

        a_path = t_dir / "shorts-voice.mp3"

        # CAMINHO ÚNICO E DIRETO: agentes gera o roteiro (ou usa --text-file fielmente)
        try:
            from robots import roteiro as _ROT_DIRECT
        except ImportError:
            import roteiro as _ROT_DIRECT  # type: ignore

        _desc_extra_sh = getattr(args, "descricao", "") or ""
        try:
            try:
                from robots.gerador_enigma_visual import eh_tema_teste_visual as _eh_tv_sm, preparar_enigma_para_tema as _prep_tv_sm
            except ImportError:
                from gerador_enigma_visual import eh_tema_teste_visual as _eh_tv_sm, preparar_enigma_para_tema as _prep_tv_sm  # type: ignore
            _tipo_en_env = getattr(args, "enigma_tipo", "") or os.environ.get("VIDEO_MAKER_ENIGMA_TIPO") or None
            _dif_en_env = getattr(args, "enigma_dif", "") or os.environ.get("VIDEO_MAKER_ENIGMA_DIFICULDADE") or None
            _txt_full_check = f"{termo} {texto_custom or ''}".lower()
            if not _tipo_en_env and ("radar" in _txt_full_check):
                # Se o canal for jhonatansatiro1, trava para NÃO forçar radar automaticamente se não foi solicitado
                if os.environ.get("VIDEO_MAKER_CHANNEL") != "jhonatansatiro1":
                    _tipo_en_env = "radar_tatico"

            if _eh_tv_sm(termo) or _tipo_en_env or ("radar" in _txt_full_check):
                if not os.environ.get("VIDEO_MAKER_ENIGMA_IMG"):
                    _enigma_info = _prep_tv_sm(
                        termo, t_dir,
                        tipo_forcado=_tipo_en_env,
                        dificuldade_forcada=_dif_en_env,
                        canal_id=os.environ.get("VIDEO_MAKER_CHANNEL", "")
                    )
                    if _enigma_info:
                        os.environ["VIDEO_MAKER_ENIGMA_IMG"] = _enigma_info["enigma_img"]
                        os.environ["VIDEO_MAKER_REVEAL_IMG"] = _enigma_info["reveal_img"]
                        _pista = _enigma_info["pista_exata"]
                        _desc_extra_sh = f"{_desc_extra_sh}\nREVELACAO EXATA DA IMAGEM DO TESTE (OBRIGATORIO USAR NO BLOCO 3): {_pista}".strip()
                        print(f"> [shorts-maker] 🧩 Enigma visual gerado para o tema ({_enigma_info.get('enigma_tipo')} / {_enigma_info.get('enigma_pos')}) -> pista: {_pista}", flush=True)
            else:
                os.environ.pop("VIDEO_MAKER_ENIGMA_IMG", None)
                os.environ.pop("VIDEO_MAKER_REVEAL_IMG", None)
        except Exception as _err_ev:
            print(f"> [shorts-maker] Aviso gerador de enigma: {_err_ev}", flush=True)

        if texto_custom:
            print("PROGRESSO: 8 | Usando roteiro literal (--text-file) sem IA", flush=True)
            _linhas_lit = [ln.strip() for ln in texto_custom.splitlines() if ln.strip()]
            pacote_rot = {
                "titulo": termo_fala or termo,
                "blocos": [{"texto": ln, "narracao": ln, "fala": ln, "titulo_card": ""} for ln in _linhas_lit],
                "consultas_visuais": [],
            }
        else:
            print("PROGRESSO: 8 | Gerando roteiro Short (agentes)", flush=True)
            # Aprendizado (VIDEO_MAKER_APRENDIZADO=1, padrão ligado — mesmo
            # padrão do checkbox da GUI): carrega as regras aprendidas do
            # canal e passa ao roteiro (só o gancho do Bloco 1). "0" ignora.
            _apr_short = None
            if os.environ.get("VIDEO_MAKER_APRENDIZADO", "1") != "0":
                try:
                    from robots.agentes.bancos.aprendizado import carregar_aprendizado as _carregar_apr
                    _canal_apr = str(os.environ.get("VIDEO_MAKER_CHANNEL") or "").strip()
                    if _canal_apr:
                        _apr_short = _carregar_apr(_canal_apr)
                        if not _apr_short.get("dados_insuficientes"):
                            print(f"> [shorts-maker] Aprendizado do canal {_canal_apr} carregado.", flush=True)
                except Exception as _err_apr:
                    print(f"> [shorts-maker] Aviso: aprendizado indisponível ({_err_apr}); seguindo sem ele.", flush=True)
                    _apr_short = None
            pacote_rot = _ROT_DIRECT.gerar_roteiro_short(
                termo=termo_fala or termo,
                lang=lang_ativo or "pt-BR",
                parte=p_num,
                total_partes=total_p,
                text_file=getattr(args, "text_file", "") or "",
                descricao_extra=_desc_extra_sh,
                aprendizado=_apr_short,
            )
        blocos = []
        consultas_visuais_rot = []
        raw_blocos = pacote_rot.get("blocos") or []
        _l_fb_b = (lang_ativo or "pt-BR").split("-")[0].lower()
        _fb_dest, _fb_fato = {
            "en": ("HIGHLIGHT", "FACT"),
            "de": ("HIGHLIGHT", "FAKT"),
            "es": ("DESTACADO", "DATO"),
            "fr": ("POINT CLÉ", "FAIT"),
        }.get(_l_fb_b, ("DESTAQUE", "FATO"))
        for idx_b, b in enumerate(raw_blocos):
            tipo_b = "gancho" if idx_b == 0 else ("cta" if idx_b == len(raw_blocos) - 1 else "fato")
            badge_b = (b.get("titulo_card") or "").strip().upper() or (_fb_dest if idx_b == 0 else _fb_fato)
            txt_b = str(b.get("texto") or "").strip()
            if idx_b == 0 and txt_b:
                # Regra Gancho Zero (0.0s–3.0s): remove pontuações que causam pausas/silêncios no Edge-TTS
                _final_ponto = txt_b.endswith(".")
                _corpo_g = re.sub(r"(\.\.\.|…|[!?,;:—–]|(?<!\d)\.(?!\d))", " ", txt_b)
                txt_b = re.sub(r"\s{2,}", " ", _corpo_g).strip()
                if _final_ponto and txt_b and not txt_b.endswith("."):
                    txt_b += "."
            vq_b = str(b.get("busca_visual") or termo).strip()
            if vq_b and vq_b not in consultas_visuais_rot:
                consultas_visuais_rot.append(vq_b)
            blocos.append({
                "id": idx_b,
                "tipo": tipo_b,
                "badge": badge_b,
                "texto": txt_b,
                "text": txt_b,
                "destaque": badge_b,
                "busca_visual": vq_b,
            })
        plano_vis_sh = None
        try:
            from robots import diretor_visual as _DV_SH
            plano_vis_sh = _DV_SH.gerar_plano_visual(
                termo_midia,
                blocos,
                canal_id=os.environ.get("VIDEO_MAKER_CHANNEL", ""),
                out_path=t_dir / "plano_visual.json",
                formato="9:16",
            )
            _cenas_pv_sh = {
                int(c.get("indice")): c
                for c in (plano_vis_sh.get("cenas") or [])
                if isinstance(c, dict) and c.get("indice") is not None
            }
            consultas_visuais_rot.clear()
            for _bi_pv, _blk_pv in enumerate(blocos):
                _cpv = _cenas_pv_sh.get(_bi_pv)
                if _cpv and _cpv.get("busca_visual"):
                    _blk_pv["busca_visual"] = str(_cpv["busca_visual"]).strip()
                _vqp = str(_blk_pv.get("busca_visual") or "").strip()
                if _vqp and _vqp not in consultas_visuais_rot:
                    consultas_visuais_rot.append(_vqp)
            print(f"> [diretor-visual] Plano visual 9:16 gerado ({len(consultas_visuais_rot)} queries desambiguadas).", flush=True)
        except Exception as _err_dv_sh:
            print(f"> [diretor-visual] Aviso no plano 9:16 ({_err_dv_sh}); seguindo com queries do roteiro.", flush=True)
        info_viral = {
            "titulo_viral": pacote_rot.get("titulo") or termo,
            "descricao": pacote_rot.get("descricao") or "",
            "tags": pacote_rot.get("tags") or [],
            "headline_thumb": pacote_rot.get("headline_thumb") or termo.upper(),
            "comentario_fixado": pacote_rot.get("comentario_fixado") or "",
            "capitulo": f"Parte {p_num}/{total_p}" if p_num > 0 and total_p > 1 else "Short Direto",
            "blocos": blocos,
            "total": total_p,
            "parte": p_num,
        }
        if (not texto_custom) and blocos:
            # Pré-otimização de Gancho 3s (<= 9 palavras, sem stopwords pendentes) antes do 1º TTS
            if len(blocos[0]["texto"].split()) > 9:
                _b0_pre = re.sub(r"\s+em\s+(5|cinco)\s+segundos\b", "", blocos[0]["texto"], flags=re.I).strip()
                _b0_ws_pre = _b0_pre.split()[:9]
                _stops_pre = {"da", "do", "de", "na", "no", "em", "para", "com", "por", "a", "o", "e", "que", "um", "uma", "das", "dos", "the", "of", "in", "on", "at", "to", "for", "an"}
                while len(_b0_ws_pre) > 5 and _b0_ws_pre[-1].lower().strip(",.;:!?") in _stops_pre:
                    _b0_ws_pre.pop()
                blocos[0]["texto"] = " ".join(_b0_ws_pre).rstrip(",.;:!?")
                blocos[0]["text"] = blocos[0]["texto"]
            # Pré-otimização de CTA e gatilho específico de comentário antes do 1º TTS
            _txt_cta_pre = " ".join(str(b.get("texto") or "") for b in blocos).lower()
            _adds_pre = []
            if not any(k in _txt_cta_pre for k in ("like", "gostei", "curte", "curtida")):
                _adds_pre.append("Bate no like agora")
            if not any(k in _txt_cta_pre for k in ("inscrev", "segue", "seguir", "subscribe")):
                _adds_pre.append("se inscreve no canal para o próximo desafio")
            if not any(k in _txt_cta_pre for k in ("coment", "responda", "escreve", "diz aí", "confessa")):
                _adds_pre.append("e comenta onde você viu o erro")
            elif not any(k in _txt_cta_pre for k in ("topo", "base", "esquerda", "direita", "onde", "qual", "local", "antes do um")):
                _adds_pre.append("e diz onde estava o erro")
            if _adds_pre:
                _ult_pre = str(blocos[-1].get("texto") or "").strip().rstrip(".!")
                _novo_ult_pre = f"{_ult_pre} {', '.join(_adds_pre)}.".strip()
                blocos[-1]["texto"] = _novo_ult_pre
                blocos[-1]["text"] = _novo_ult_pre

        texto = " ".join(b["texto"] for b in blocos)
        print(f"> [shorts-maker] Roteiro agentes em {len(blocos)} blocos ({len(texto.split())} palavras)")

        # Paralelismo I/O: inicia a coleta de fotos/clipes em background ENQUANTO o TTS neural gera o áudio!
        from concurrent.futures import ThreadPoolExecutor as _PrepShPool
        from robots import materiais as MAT
        _dur_est_pre = min(float(max_dur), max(float(min_dur), len(texto.split()) / 2.75))
        cenas_est_pre = max(len(blocos), int(_dur_est_pre / 2.6) + 1)
        mix_sh = MAT.planejar_mix_proporcional(cenas_est_pre, termo=termo)
        meta_fotos = mix_sh["fotos"]
        _textos_mat_pre = [b["texto"] for b in blocos]
        _mat_pool = _PrepShPool(max_workers=1)
        _fut_mat = _mat_pool.submit(
            MAT.coletar,
            termo_midia,
            t_dir,
            fe,
            FFMPEG,
            _textos_mat_pre,
            total_fotos=meta_fotos,
            n_clipes=mix_sh["clipes"],
            vertical=True,
            consultas_visuais=consultas_visuais_rot,
            plano_visual=plano_vis_sh,
        )

        print("PROGRESSO: 20 | Gerando narração neural (TTS) + coletando mídia em paralelo", flush=True)
        print("> [shorts-maker] Gerando narração neural (enquanto coleta fotos/clipes em paralelo)...")
        try:
            dur, tempos = R.gerar_voz(texto, a_path, FFMPEG, fe, voz=args.voz, rate=args.rate, blocos=blocos)
        except Exception:
            _mat_pool.shutdown(wait=False, cancel_futures=True)
            raise
        if dur > max_dur:
            if texto_custom:
                raise RuntimeError(
                    f"Roteiro manual tem {dur:.1f}s, acima do máximo de {max_dur:.0f}s. "
                    "O texto do autor não será cortado nem acelerado automaticamente."
                )
            for _tent_corte in range(max(1, len(blocos) - 4)):
                if dur <= max_dur or len(blocos) <= 5:
                    break
                # Remove somente um bloco de desenvolvimento; preserva gancho e CTA final.
                _idx_corte = max(1, len(blocos) - 2)
                blocos.pop(_idx_corte)
                for _i_r, _b_r in enumerate(blocos):
                    _b_r["id"] = _i_r
                texto = " ".join(b["texto"] for b in blocos)
                print(
                    f"> [shorts-maker] Áudio em {dur:.1f}s (> {max_dur:.0f}s); "
                    f"reduzindo bloco gerado sem acelerar a fala ({len(blocos)} blocos)...",
                    flush=True,
                )
                dur, tempos = R.gerar_voz(texto, a_path, FFMPEG, fe, voz=args.voz, rate=args.rate, blocos=blocos)
            if dur > max_dur:
                raise RuntimeError(
                    f"Roteiro gerado continua acima do máximo ({dur:.1f}s > {max_dur:.0f}s); render bloqueado."
                )
        if dur < min_dur:
            origem = "manual" if texto_custom else "gerado"
            raise RuntimeError(
                f"Roteiro {origem} tem {dur:.1f}s, abaixo do mínimo de {min_dur:.0f}s. "
                "Amplie o conteúdo; o sistema não vai repetir nem esticar artificialmente a fala."
            )
        if not a_path.exists() or a_path.stat().st_size < 1000:
            print(f"> [shorts-maker] ⚠️ Áudio {a_path.name} ausente ou corrompido pós-TTS ({a_path}). Regenerando com voz limpa...", flush=True)
            dur, tempos = R.gerar_voz(texto, a_path, FFMPEG, fe, voz=args.voz, rate=args.rate, blocos=blocos)
        print(f"> [shorts-maker] Narração concluída: {dur:.1f}s (arquivo verificado: {a_path.exists()}, {a_path.stat().st_size if a_path.exists() else 0} bytes)")

        for b in blocos:
            print(f"  [{b['badge']}] {b['texto']}")
        legendas = R.montar_legendas(tempos, blocos)
        inicios = R.tempos_dos_blocos(tempos, blocos)
        try:
            R.exportar_legendas_srt(legendas, t_dir / "legendas.srt")
            R.exportar_legendas_srt(legendas, t_dir / f"captions_{lang_ativo}.srt")
            R.exportar_legendas_srt(legendas, t_dir / "materiais" / f"captions_{lang_ativo}.srt")
        except Exception:
            pass

        # 2. avatar falante (opcional: apenas quando o canal ou vídeo usa personagem)
        avatar_src = None
        avatar_video = None
        if usar_avatar:
            os.environ.setdefault("AVATAR_ABERTURA", "34")
            avatar_src = get_avatar_path()
            _av3d_ok_sh = False
            try:
                from robots import avatar_3d as _AV3D_SM
                _av3d_ok_sh = bool(_AV3D_SM.avatar_3d_disponivel())
            except Exception:
                _av3d_ok_sh = False
            if _av3d_ok_sh:
                avatar_video = None
                print(
                    "\n> [shorts-maker] ✨ Avatar 3D MetaHuman ativo (11 poses + perspectiva 3D) "
                    "— pulando pré-render 2D legado.",
                    flush=True,
                )
            else:
                avatar_video = t_dir / "avatar_falando.mp4"
                print(f"\n> [shorts-maker] Animando avatar falante do apresentador ({avatar_src.name})...")
                try:
                    animar_avatar_falante(str(avatar_src), str(a_path), str(avatar_video))
                except Exception as e_av:
                    print(f"⚠️ [shorts-maker] Aviso no avatar ({e_av}). Gerando apresentação estática suave...")
                    try:
                        from robots import hw_accel as _HWA_SH_AV
                        _enc_sh_av = _HWA_SH_AV.args_encoder_rapido(FFMPEG, qualidade=20)
                    except Exception:
                        _enc_sh_av = ["-c:v", "libx264", "-tune", "stillimage", "-preset", "superfast", "-crf", "19", "-profile:v", "high", "-level", "4.2", "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv"]
                    cmd_fb = [
                        FFMPEG, "-y", "-loop", "1", "-i", str(avatar_src), "-i", str(a_path),
                        "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2",
                        *_enc_sh_av,
                        "-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "192k", "-movflags", "+faststart", "-shortest", str(avatar_video)
                    ]
                    subprocess.run(cmd_fb, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            print("\n> [shorts-maker] Modo faceless/dark ativo — pulando animação de avatar.")

        # 3. imagens e materiais (já em execução paralela desde o início do TTS!)
        cenas_est_sh = max(len(blocos), int(dur / 2.6) + 1)
        anchor = ""
        print(f"PROGRESSO: 34 | Finalizando coleta paralela ({mix_sh['fotos']} fotos, {mix_sh['clipes']} clipes, {mix_sh['sociais_por_rede']}x2 social)", flush=True)
        print(f"\n> [shorts-maker] Mix proporcional ({cenas_est_sh} cenas): ~75% fotos ({meta_fotos}), ~20% clipes ({mix_sh['clipes']}), ~5% cards ({mix_sh['cards']})...")
        pacote = {"fotos": [], "clipes": [], "cartoes": [], "creditos": []}
        try:
            pacote = _fut_mat.result()
        except Exception as err:
            print(f"> [shorts-maker] Aviso na coleta de imagens: {err}")
        finally:
            _mat_pool.shutdown(wait=False)

        imagens = []
        creditos = pacote.get("creditos", [])
        print(f"> [shorts-maker] Imagens coletadas: {len(pacote.get('fotos', []))} fotos + {len(pacote.get('cartoes', []))} cartões.")

        pacote["plano_visual"] = plano_vis_sh
        pacote["parte"] = p_num if total_p > 1 else 0
        pacote["total_partes"] = total_p if p_num > 0 and total_p > 1 else 0
        _hook_b0 = str((blocos[0].get("texto") if blocos else "") or "").strip()
        _txt_todos_sh = " ".join(str(b.get("texto") or "") for b in (blocos or []))
        _enigma_env_sh = str(os.environ.get("VIDEO_MAKER_ENIGMA_IMG") or "").strip()
        _hook_curto = str(info_viral.get("headline_thumb") or "").strip()

        def _nucleo_entidade_sh(t_raw: str) -> str:
            _base = re.split(r"[:—–|]", str(t_raw or "").strip())[0].strip()
            _ign = {"o", "a", "os", "as", "um", "uma", "de", "da", "do", "das", "dos", "que", "em", "no", "na", "teste", "visual", "desafio", "encontre", "ache"}
            _ws_n = [re.sub(r"[^\wÀ-ÿ]", "", w) for w in _base.split()]
            _ws_f = [w for w in _ws_n if len(w) >= 2 and w.lower() not in _ign]
            return (" ".join(_ws_f[:2]) if _ws_f else "SEGREDO").upper()

        _prova_sh = ""
        _m_money = re.search(r"((?:US\$|R\$|\$)?\s*\d+(?:[.,]\d+)?\s*(?:milh[õo]es|bilh[õo]es|trilh[õo]es|mil))", _txt_todos_sh, re.I)
        _m_ano = re.search(r"\b(19\d\d|20[0-2]\d)\b", f"{termo} {_txt_todos_sh}")
        if _m_money:
            _prova_sh = _m_money.group(1).strip().upper()
            if _m_ano:
                _prova_sh = f"{_prova_sh} • {_m_ano.group(1)}"
        elif _enigma_env_sh and Path(_enigma_env_sh).exists():
            _prova_sh = "5 SEGUNDOS • SÓ 3% ACERTAM"
        elif _m_ano:
            _prova_sh = f"ARQUIVO REAL • {_m_ano.group(1)}"
        elif re.search(r"\b(cia|fbi|nasa|pent[áa]gono|desclassificad|secreto)\b", f"{termo} {_txt_todos_sh}", re.I):
            _prova_sh = "DOCUMENTO OFICIAL"
        pacote["subtitulo_prova"] = _prova_sh

        if _enigma_env_sh and Path(_enigma_env_sh).exists():
            _nuc_en = _nucleo_entidade_sh(termo)
            if "cia" in f"{termo} {_txt_todos_sh}".lower():
                _hook_curto = "TESTE DA CIA|ACHE O ERRO!"
            elif _nuc_en and _nuc_en not in ("TESTE", "VISUAL", "ENIGMA"):
                _hook_curto = f"{_nuc_en}|VOCÊ VÊ O ERRO?"
            else:
                _hook_curto = "TESTE VISUAL|ACHE O ERRO!"
        elif _hook_b0:
            _stop_th = {"qual", "quais", "por", "que", "todo", "mundo", "está", "falando", "sobre", "agora", "neste", "episódio", "como", "para", "com", "uma", "uns", "das", "dos", "nos", "nas", "o", "a", "os", "as", "um"}
            _pals_h = [p.strip(",;:!?") for p in _hook_b0.split() if p.strip(",;:!?")]
            _fortes = [p for p in _pals_h if p.lower() not in _stop_th and len(p) >= 2]
            _nuc_t = _nucleo_entidade_sh(termo)
            if len(_fortes) >= 4:
                _hook_curto = f"{' '.join(_fortes[:2])}|{' '.join(_fortes[2:4])}"
            elif len(_fortes) >= 2:
                _l2 = " ".join(_fortes[:2]).upper()
                if _nuc_t and _nuc_t.split()[0] not in _l2:
                    _hook_curto = f"{_nuc_t}|{_l2}"
                else:
                    _hook_curto = " ".join(_pals_h[:4])
            else:
                _hook_curto = " ".join(_pals_h[:4])
        _gancho_raw = _hook_curto or (info_viral or {}).get("capa") or (manchete if 0 < len(manchete.split()) <= 9 else termo)
        try:
            from robots.idioma_textos import rotulo as _rot_capa
            _gancho_ok = _rot_capa(str(_gancho_raw), lang_ativo)
        except Exception:
            _gancho_ok = _gancho_raw
        pacote["gancho_capa"] = str(_gancho_ok).upper()
        pacote["avatar"] = str(avatar_src) if (usar_avatar and avatar_src) else ""
        pacote["usar_avatar"] = usar_avatar
        pacote["layout"] = contexto_alta.get("layout_viral") or {}
        try:
            from robots import midia_segura as MS
            antes = len(pacote["fotos"]) + len(imagens)
            pacote["fotos"] = MS.filtrar_fotos_seguras(pacote["fotos"])
            imagens = [im_p for im_p in imagens if MS.verificar_imagem_segura(im_p)[0]]
            depois = len(pacote["fotos"]) + len(imagens)
            if depois < antes:
                print(f"> [shorts-maker] 🛡️ Filtro de segurança visual: {antes - depois} foto(s) bloqueada(s); {depois} seguras seguem no vídeo")
            _cl_antes = len(pacote.get("clipes") or [])
            if _cl_antes and hasattr(MS, "filtrar_clipes_seguros"):
                pacote["clipes"] = MS.filtrar_clipes_seguros(pacote.get("clipes") or [])
                _cl_depois = len(pacote.get("clipes") or [])
                if _cl_depois < _cl_antes:
                    print(f"> [shorts-maker] 🛡️ Filtro de segurança vídeo: {_cl_antes - _cl_depois} clipe(s) bloqueado(s); {_cl_depois} seguros seguem no vídeo")
            if contexto_alta is not None:
                base_tema = videos_base / slugify(termo)
                _qs_sociais = []
                try:
                    from robots.materiais import _consultas_por_roteiro
                    _qs_sociais = [q for q, _ in _consultas_por_roteiro(termo, [b.get("texto", "") for b in blocos], max_queries=3)]
                except Exception:
                    pass
                provas = MS.coletar_provas_sociais(
                    termo, base_tema, contexto_alta,
                    consultas_extras=_qs_sociais, ffmpeg_exe=FFMPEG,
                )
                giro = max(0, p_num - 1)                      # cada parte da série abre com um print diferente
                for chave_p in ("prints_x", "prints_reddit"):
                    lista_p = provas.get(chave_p) or []
                    pacote[chave_p] = lista_p[giro % len(lista_p):] + lista_p[:giro % len(lista_p)] if lista_p else []
                for vx in (provas.get("videos_x") or []):
                    if Path(str(vx.get("arquivo") or "")).exists():
                        pacote.setdefault("clipes", []).insert(0, {
                            "arquivo": Path(vx["arquivo"]),
                            "legenda": vx.get("legenda", termo),
                            "title": vx.get("legenda", termo),
                            "source": vx.get("source", ""),
                            "author": vx.get("author", "X"),
                            "license": vx.get("license", "X Video B-Roll"),
                        })
                for det in provas.get("detalhes", []):
                    if det.get("url"):
                        creditos.append({"source": det["url"], "author": det.get("handle") or det.get("subreddit") or "",
                                         "license": "Post público citado (comentário/crítica)"})
            if len(pacote.get("clipes", [])) < 3 and re.search(r"\b(game|jogo|gta|gameplay|playstation|xbox|nintendo)\b", termo, re.I):
                extras_clip = MS.coletar_clipes_gameplay_seguros(termo, t_dir / "clipes_extra", FFMPEG,
                                                                  n_clipes=4 - len(pacote.get("clipes", [])))
                pacote["clipes"] = list(pacote.get("clipes", [])) + extras_clip
        except Exception as err_ms:
            print(f"> [shorts-maker] (mídia segura indisponível: {err_ms})")

        # 3c. Mix proporcional rigoroso (fotos reais + clipes + X/Reddit predominantes; cards limitados a ~15% das cenas)
        try:
            _cenas_nec = max(len(blocos), int(dur / 4.0) + 1)
            _mix_sh = MAT.planejar_mix_proporcional(max(8, len(blocos)), termo=termo) if hasattr(MAT, "planejar_mix_proporcional") else {"cards": 2}
            _max_cards_orcamento = max(1, min(1, int(_mix_sh.get("cards", 1))))
            _lac_dir_clean = t_dir / "extra_midia"
            if _lac_dir_clean.exists():
                for _pat_old in ("card_cena_*.png", "grafico_lacuna_*.png", "ilustracao_lacuna_*.png"):
                    for _old_c in _lac_dir_clean.glob(_pat_old):
                        try:
                            _old_c.unlink()
                        except Exception:
                            pass
                imagens = [
                    p_im for p_im in imagens
                    if not re.search(r"(?:^|[\\/])(card_cena_|grafico_lacuna_|ilustracao_lacuna_)", str(p_im), re.I)
                ]
            _n_fotos_seg = len(pacote.get("fotos", []) or []) + len(imagens)
            # Só gera no máximo `_max_cards_orcamento` cards (~15%, ex.: 1 a 2 cards num Short de 12 blocos),
            # priorizando blocos com dados/números reais — NUNCA inunda o vídeo de cards!
            if hasattr(fe, "gerar_imagem_lacuna_ou_grafico"):
                _lac_dir = t_dir / "extra_midia"
                _lac_dir.mkdir(parents=True, exist_ok=True)
                _teto_cards = _max_cards_orcamento if _n_fotos_seg >= 4 else max(_max_cards_orcamento, 2)
                _candidatos_card = [
                    (idx_b, bl_b) for idx_b, bl_b in enumerate(blocos)
                    if idx_b > 0
                    and (bl_b.get("tipo") or "").lower() not in ("cta", "engajamento")
                    and re.search(r"\b\d+(?:[.,]\d+)?\s*(?:%|milh[õo]es|bilh[õo]es|trilh[õo]es|million|billion|mil\b|x\b|vezes\b)", str(bl_b.get("texto") or ""), re.I)
                ]
                # Se não houver fotos suficientes (< 4), completa com no máximo 1 card contextual; caso contrário, só gera card quando há dado numérico real!
                if not _candidatos_card and _n_fotos_seg < 4:
                    for idx_b, bl_b in enumerate(blocos):
                        if idx_b > 0 and (bl_b.get("tipo") or "").lower() not in ("cta", "engajamento"):
                            _candidatos_card.append((idx_b, bl_b))
                            break
                _g_idx = 0
                for _bi_c, _bl_ref in _candidatos_card[:_teto_cards]:
                    _g_idx += 1
                    _txt_c = str(_bl_ref.get("texto") or termo)
                    _tem_num = bool(re.search(r"\b\d+(?:[.,]\d+)?\s*(?:%|milh|bilh|trilh|mil|x|vezes|anos|years)\b", _txt_c, re.I))
                    _fn_sh = fe.gerar_imagem_lacuna_ou_grafico if _tem_num else getattr(fe, "gerar_card_editorial_viral", fe.gerar_imagem_lacuna_ou_grafico)
                    _g_img = _fn_sh(
                        texto_cena=_txt_c,
                        tema=termo,
                        keywords=fatos.get("keywords") or [termo],
                        idioma=lang_ativo,
                        canal_id=os.environ.get("VIDEO_MAKER_CHANNEL") or "",
                        shot_num=_g_idx,
                        w=920,
                        h=520,
                    )
                    _g_path = _lac_dir / f"grafico_lacuna_{_g_idx:02d}.png"
                    _g_img.save(_g_path)
                    imagens.append(str(_g_path))
                    pacote.setdefault("fotos_extras_legendas", {})[str(_g_path)] = _txt_c
                print(f"> [shorts-maker] 🧩 Mix aplicado: fotos_reais={_n_fotos_seg} | clipes={len(pacote.get('clipes', []))} | sociais={len(pacote.get('cartoes', []))} | cards={_g_idx} (teto {_teto_cards})")
            # Se precisar completar cenas restantes, reaproveita FOTOS REAIS (nunca cards sintéticos extras)
            _pool_fotos_reais = [
                str(f.get("path") if isinstance(f, dict) else f) for f in (pacote.get("fotos") or [])
            ] + [
                p for p in imagens if not re.search(r"(?:^|[\\/])(card_cena_|grafico_lacuna_|ilustracao_lacuna_)", str(p), re.I)
            ]
            _pool_fotos_reais = [p for p in _pool_fotos_reais if p and Path(p).exists()]
            _disp = len(pacote.get("fotos", []) or []) + len(imagens) + len(pacote.get("clipes", []) or []) + len(pacote.get("cartoes", []) or [])
            _r_idx = 0
            while _disp < _cenas_nec and _pool_fotos_reais:
                imagens.append(_pool_fotos_reais[_r_idx % len(_pool_fotos_reais)])
                _disp += 1
                _r_idx += 1
            print(f"> [shorts-maker] Material do Short garantido pré-render: {_disp} mídia(s) para {_cenas_nec} cena(s) (~2,7s/cena)"
                  + (f" ({_r_idx} reaproveitada(s))" if _r_idx else ""))
            try:
                (t_dir / "materiais").mkdir(parents=True, exist_ok=True)
                (t_dir / "materiais" / "suficiencia.json").write_text(json.dumps({
                    "duracao_s": round(float(dur), 1), "palavras": sum(len(b["texto"].split()) for b in blocos),
                    "blocos": len(blocos), "cenas_necessarias": _cenas_nec, "midias_disponiveis": _disp,
                    "folga_midias": _disp - _cenas_nec, "faltou_material": _disp < _cenas_nec,
                    "narracao_completa": bool(locals().get("_narr_ok", True)),
                    "faixa_short_s": [35, 60], "faixa_ok": 30.0 <= float(dur) <= 60.5}, ensure_ascii=False, indent=1), encoding="utf-8")
            except Exception:
                pass
        except Exception as err_suf:
            print(f"> [shorts-maker] (checagem de material pulada: {err_suf})")

        # 4. trilha contínua garantida do início ao fim com curadoria adaptativa
        trilha = None
        try:
            mood = fe.select_soundtrack_mood({"searchTerm": termo, "sentences": [{"text": fatos.get("texto", "")}]})
            _sc_s = [{"text": b.get("texto", ""), "badge": b.get("badge", "")} for b in (blocos or [])]
            if inicios and len(inicios) == len(_sc_s):
                _d_s = [
                    max(2.0, (float(inicios[i + 1]) if i + 1 < len(inicios) else float(dur)) - float(inicios[i]))
                    for i in range(len(_sc_s))
                ]
            else:
                _d_s = [max(2.0, float(dur) / max(1, len(_sc_s))) for _ in _sc_s]
            _tl_s = fe.detectar_mood_por_cenas(_sc_s, _d_s, 0.0, mood, min_seg_s=5.0, max_seg_s=13.0) if (_sc_s and hasattr(fe, "detectar_mood_por_cenas")) else None
            trilha = fe.generate_adaptive_soundtrack(dur + 1.5, mood, t_dir / "trilha.wav", timeline_moods=_tl_s)
        except Exception as err:
            print(f"> [shorts-maker] (fallback trilha de fundo garantida: {err})")
            try:
                _fb_mp3 = ROOT_DIR / "templates" / "1" / "newsroom.mp3"
                trilha = _fb_mp3 if _fb_mp3.exists() else fe.generate_adaptive_soundtrack(dur + 1.5, "investigative", t_dir / "trilha.wav")
            except Exception:
                trilha = None

        # 4b. Gera e valida a thumbnail ANTES da renderização para já entrar no 1º frame do vídeo
        try:
            from robots import midia_segura as _MS_TH
            _fotos_th = [Path(m["arquivo"]) for m in (pacote.get("fotos") or []) if m.get("arquivo") and Path(m["arquivo"]).exists()]
            if not _fotos_th:
                _fotos_th = [Path(p) for p in imagens if p and Path(p).exists()]
            _prints_th = [Path(p) for p in list(pacote.get("prints_x") or []) + list(pacote.get("prints_reddit") or []) if p and Path(p).exists()]
            _foto_escolhida_th = None
            if _fotos_th:
                try:
                    import cv2 as _cv_th, numpy as _np_th
                    from PIL import Image as _PIL_TH
                    _best_sc_th = -1e9
                    for _cand_th in _fotos_th:
                        with _PIL_TH.open(_cand_th) as _im_th:
                            _sm_th = _np_th.asarray(_im_th.convert("RGB").resize((160, 90)))
                        _g_th = _cv_th.cvtColor(_sm_th, _cv_th.COLOR_RGB2GRAY)
                        _wh_th = float(_np_th.mean(_g_th > 235))
                        _sc_th = float(_np_th.std(_g_th)) - (_wh_th * 180.0)
                        if _sc_th > _best_sc_th:
                            _best_sc_th = _sc_th
                            _foto_escolhida_th = _cand_th
                except Exception:
                    _th_idx = (max(1, int(p_num or 1)) - 1) % len(_fotos_th)
                    _foto_escolhida_th = _fotos_th[_th_idx]
            _enigma_env_th = str(os.environ.get("VIDEO_MAKER_ENIGMA_IMG") or "").strip()
            _enigma_p_th = Path(_enigma_env_th) if (_enigma_env_th and Path(_enigma_env_th).exists()) else None
            _th_p = _MS_TH.gerar_thumbnail_viral(
                termo=termo,
                parte=int(pacote.get("parte") or 0),
                total_partes=int(pacote.get("total_partes") or 0),
                headline=str(pacote.get("gancho_capa") or termo),
                pasta=t_dir,
                fe=fe,
                avatar_path=Path(avatar_src) if (usar_avatar and avatar_src and Path(avatar_src).exists()) else None,
                fundo_path=_foto_escolhida_th,
                print_social_path=_prints_th[0] if _prints_th else None,
                enigma_path=_enigma_p_th,
                subtitulo_prova=str(pacote.get("subtitulo_prova") or ""),
            )
            if _th_p and Path(_th_p).exists():
                pacote["thumbnail_frame0"] = str(_th_p)
                print(f"> [shorts-maker] Thumbnail gerada antes da renderização ({Path(_th_p).name}) -> será embutida no 1º frame.")
        except Exception as _err_th:
            print(f"> [shorts-maker] (pré-geração de thumbnail: {_err_th})")

        # 4.5. Barreira de Validação Pré-Render (poupa CPU/GPU garantindo material coerente antes do render)
        try:
            try:
                from robots.validador_pre_render import validar_material_pre_render
            except ImportError:
                from validador_pre_render import validar_material_pre_render  # type: ignore

            _res_pre = validar_material_pre_render(
                termo=termo,
                blocos=blocos,
                pasta_trabalho=t_dir,
                midias=pacote,
                auto_corrigir=True,
            )
            for _cor in _res_pre.get("correcoes", []):
                print(f"> [validador-pre-render] 🛠️ Auto-correção aplicada: {_cor}", flush=True)
            for _av in _res_pre.get("avisos", []):
                print(f"> [validador-pre-render] ⚠️ Aviso: {_av}", flush=True)
            if not _res_pre.get("aprovado"):
                for _er in _res_pre.get("erros", []):
                    print(f"> [validador-pre-render] ❌ BLOQUEIO PRÉ-RENDER: {_er}", flush=True)
                sys.exit(4)
            print(
                f"> [validador-pre-render] ✅ Material 100% aprovado antes do render "
                f"(enigma={_res_pre.get('tipo_enigma_esperado') or 'N/A'}, "
                f"fotos={_res_pre.get('fotos_validas')}, clipes={_res_pre.get('clipes_validos')}).",
                flush=True,
            )
        except SystemExit:
            raise
        except Exception as _err_pre:
            print(f"> [validador-pre-render] Aviso não-bloqueante: {_err_pre}", flush=True)

        # 5. render + Quality Gate científico V6 (com auto-cura quando abaixo da meta)
        saida = t_dir / "shorts.mp4"
        if not a_path.exists() or a_path.stat().st_size < 1000:
            print(f"> [shorts-maker] ⚠️ Áudio {a_path.name} ausente antes do render! Regenerando...", flush=True)
            R.gerar_voz(texto, a_path, FFMPEG, fe, voz=args.voz, rate=args.rate, blocos=blocos)
        print(f"\n> [shorts-maker] Renderizando vídeo vertical{tag_parte}...")
        R.renderizar_short(fe, FFMPEG, t_dir, termo, blocos, legendas, inicios, imagens, avatar_video,
                           a_path, dur, saida, trilha, midias=pacote)
        if not saida.exists() or saida.stat().st_size < 50_000:
            print(f"> [shorts-maker] ❌ O vídeo do Short{tag_parte} não foi gerado ({saida}). Veja o erro acima.")
            sys.exit(5)

        av_qg = None
        try:
            from robots import avaliador_shorts as _AV_QG
            _en_qg = str(os.environ.get("VIDEO_MAKER_ENIGMA_IMG") or "").strip()
            _rv_qg = str(os.environ.get("VIDEO_MAKER_REVEAL_IMG") or "").strip()
            av_qg = _AV_QG.avaliar_short(t_dir, enigma_ref_path=_en_qg, reveal_ref_path=_rv_qg)
            _nota_min_qg = float(getattr(args, "nota_minima", 95.0) or 95.0)
            _hk_pts = float((av_qg.get("detalhes") or {}).get("hook_3s") or 0.0)
            _fc_qg = list(av_qg.get("falhas_criticas") or [])
            print(
                f"> [quality-gate] Nota: {av_qg.get('nota_total')}/100 ({av_qg.get('status')}) | "
                f"Hook 3s: {_hk_pts}/25 | críticas={_fc_qg} | motivos={av_qg.get('motivos_ajuste')}",
                flush=True,
            )
            if (not getattr(args, "sem_auto_melhorar", False)) and (
                float(av_qg.get("nota_total") or 0.0) < _nota_min_qg or bool(_fc_qg)
            ):
                _re_render_qg = False
                _mt_qg = av_qg.get("metricas_tecnicas") or {}
                # Cura 1: Hook 3s acima de 2.75s -> acelera rate e enxuga Bloco 0 se IA
                if _hk_pts < 23.0 or float(_mt_qg.get("bloco1_dur_s") or 0.0) > 2.75:
                    _m_rt = re.match(r"([+-]?\d+)%", str(args.rate or "+5%").strip())
                    _r_num = int(_m_rt.group(1)) if _m_rt else 5
                    _rate_cura = f"+{min(10, _r_num + 3)}%"
                    if (not texto_custom) and blocos and len(blocos[0]["texto"].split()) > 9:
                        _b0_clean = re.sub(r"\s+em\s+(5|cinco)\s+segundos\b", "", blocos[0]["texto"], flags=re.I).strip()
                        _b0_ws = _b0_clean.split()[:9]
                        _stops_fim = {"da", "do", "de", "na", "no", "em", "para", "com", "por", "a", "o", "e", "que", "um", "uma", "das", "dos", "the", "of", "in", "on", "at", "to", "for", "an"}
                        while len(_b0_ws) > 5 and _b0_ws[-1].lower().strip(",.;:!?") in _stops_fim:
                            _b0_ws.pop()
                        blocos[0]["texto"] = " ".join(_b0_ws).rstrip(",.;:!?")
                        blocos[0]["text"] = blocos[0]["texto"]
                    texto = " ".join(b["texto"] for b in blocos)
                    print(f"> [quality-gate] 🔧 Auto-cura Hook 3s: rate {_rate_cura}, re-gerando narração...", flush=True)
                    dur, tempos = R.gerar_voz(texto, a_path, FFMPEG, fe, voz=args.voz, rate=_rate_cura, blocos=blocos)
                    legendas = R.montar_legendas(tempos, blocos)
                    inicios = R.tempos_dos_blocos(tempos, blocos)
                    _re_render_qg = True
                # Cura 2: Contaminação visual branca / UI -> re-sanitiza plano_visual e re-coleta mídias
                if int(_mt_qg.get("white_ui_frames") or 0) > 0 or any("UI" in x for x in _fc_qg):
                    print("> [quality-gate] 🔧 Auto-cura visual: re-sanitizando plano_visual e mídias...", flush=True)
                    from robots import diretor_visual as _DV_CURA
                    plano_vis_sh = _DV_CURA.gerar_plano_visual(
                        termo_midia, blocos, canal_id=os.environ.get("VIDEO_MAKER_CHANNEL", ""),
                        out_path=t_dir / "plano_visual.json", formato="9:16",
                    )
                    consultas_visuais_rot = [str(c.get("busca_visual") or termo).strip() for c in (plano_vis_sh.get("cenas") or [])]
                    pacote = MAT.coletar(
                        termo_midia, t_dir, fe, FFMPEG, [b["texto"] for b in blocos],
                        total_fotos=meta_fotos, n_clipes=mix_sh["clipes"], vertical=True,
                        consultas_visuais=consultas_visuais_rot, plano_visual=plano_vis_sh,
                    )
                    imagens = [str(m.get("arquivo")) for m in (pacote.get("fotos") or []) if m.get("arquivo")]
                    _re_render_qg = True
                if _re_render_qg:
                    R.renderizar_short(fe, FFMPEG, t_dir, termo, blocos, legendas, inicios, imagens, avatar_video,
                                       a_path, dur, saida, trilha, midias=pacote)
                    av_qg2 = _AV_QG.avaliar_short(t_dir, enigma_ref_path=_en_qg, reveal_ref_path=_rv_qg)
                    print(
                        f"> [quality-gate] Pós-cura: {av_qg2.get('nota_total')}/100 ({av_qg2.get('status')}) | "
                        f"Hook 3s: {(av_qg2.get('detalhes') or {}).get('hook_3s')}/25",
                        flush=True,
                    )
                    if float(av_qg2.get("nota_total") or 0.0) >= float(av_qg.get("nota_total") or 0.0):
                        av_qg = av_qg2
            if isinstance(av_qg, dict):
                (t_dir / "avaliacao_qualidade.json").write_text(json.dumps(av_qg, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception as _err_qg:
            print(f"> [quality-gate] Aviso na auditoria automática: {_err_qg}", flush=True)

        # 6. metadados
        url_longo = args.url_longo or next((h.get("url", "") for h in reversed(hist) if h.get("tipo") == "longo"
                                            and R.chave(h.get("tema", "")) == R.chave(termo)), "")
        tag_tema, tag_nicho, _ = R.curar_hashtags_tema(termo, fatos.get("texto", ""), idioma=lang_ativo)
        _l_root_meta = (lang_ativo or "pt-BR").split("-")[0].lower()
        ht_shorts = " ".join(dict.fromkeys(t for t in [tag_tema, tag_nicho, "#Shorts"] if t)).strip()
        if _l_root_meta == "en":
            aviso_ia = (
                "Synthetic narration (AI-generated voice) and virtual presenter (avatar)."
                if usar_avatar else
                "Synthetic narration (AI-generated voice)."
            )
        elif _l_root_meta == "es":
            aviso_ia = (
                "Narración sintética (voz generada por IA) y presentador virtual (avatar)."
                if usar_avatar else
                "Narración sintética (voz generata da IA)."
            )
        elif _l_root_meta == "fr":
            aviso_ia = (
                "Narration synthétique (voix générée par IA) et présentateur virtuel (avatar)."
                if usar_avatar else
                "Narration synthétique (voix générée par IA)."
            )
        elif _l_root_meta == "de":
            aviso_ia = (
                "Synthetische Erzählung (KI-generierte Stimme) und virtueller Moderator (Avatar)."
                if usar_avatar else
                "Synthetische Erzählung (KI-generierte Stimme)."
            )
        elif _l_root_meta == "it":
            aviso_ia = (
                "Narrazione sintetica (voce generata da IA) e presentatore virtuale (avatar)."
                if usar_avatar else
                "Narrazione sintetica (voce generata da IA)."
            )
        else:
            aviso_ia = (
                "Narração sintética (voz gerada por IA) e apresentador virtual (avatar)."
                if usar_avatar else
                "Narração sintética (voz gerada por IA)."
            )
        if info_viral is not None:
            tot_v = int(info_viral.get("total") or 1)
            em_serie = p_num > 0 and tot_v > 1
            base_tit = str(info_viral.get("titulo_viral") or termo).strip()
            titulo = args.title or base_tit[:95]
            if em_serie and p_num < tot_v:
                continua = f"\n\n👉 Continua na Parte {p_num + 1} de {tot_v}."
            elif em_serie:
                link_doc = url_longo or f"nos vídeos recentes do canal {canal_handle_ativo}"
                continua = f"\n\n🎬 Parte final da série. VÍDEO COMPLETO: {link_doc}"
            else:
                continua = ""
            desc_fc = str(info_viral.get("descricao") or termo).strip()
            desc = args.desc or (
                f"{desc_fc}{continua}\n\n"
                f"{aviso_ia}\n\n"
                f"{_IT('short_subscribe', lang_ativo, handle=canal_handle_ativo)}"
            )[:4900]
            tags_fc = [str(t).strip() for t in (info_viral.get("tags") or []) if str(t).strip()]
            base_tags = [t.strip() for t in args.tags.split(",") if t.strip()] or tags_fc or [termo, "shorts"]
            tags = list(dict.fromkeys([*base_tags, "shorts"]))
        elif p_num == 1:
            base_tit = f"{termo} (Parte 1): a origem"
            titulo = args.title or R.formatar_titulo_com_hashtags(base_tit, tag_tema, tag_nicho, formato="shorts")
            desc = args.desc or (
                f"{tag_tema} {tag_nicho} #Shorts\n\n"
                f"Esta é a Parte 1 da impressionante trajetória de {termo}!\n\n"
                f"Neste primeiro episódio, veja a origem e os primeiros passos.\n\n"
                f"👉 Continua na Parte 2.\n\n"
                f"{aviso_ia}\n\n"
                f"{_IT('short_subscribe', lang_ativo, handle=canal_handle_ativo)}\n\n"
                f"{ht_shorts}"
            )
            base_tags = [t.strip() for t in args.tags.split(",") if t.strip()] or R.tags_short(termo, fatos)
            tags = list(dict.fromkeys([f"{termo} parte 1", f"{termo} inicio", f"{termo} origem", f"{termo} shorts", "parte 1", "origem", "shorts", *base_tags]))
        elif p_num == 2:
            base_tit = f"{termo} (Parte 2): o desenvolvimento"
            titulo = args.title or R.formatar_titulo_com_hashtags(base_tit, tag_tema, tag_nicho, formato="shorts")
            desc = args.desc or (
                f"{tag_tema} {tag_nicho} #Shorts\n\n"
                f"Esta é a Parte 2 sobre {termo}. Se você acompanhou a Parte 1, veja o que aconteceu em seguida.\n\n"
                f"Veja os desafios enfrentados nesta fase.\n\n"
                f"👉 Continua na Parte 3.\n\n"
                f"{aviso_ia}\n\n"
                f"{_IT('short_subscribe', lang_ativo, handle=canal_handle_ativo)}\n\n"
                f"{ht_shorts}"
            )
            base_tags = [t.strip() for t in args.tags.split(",") if t.strip()] or R.tags_short(termo, fatos)
            tags = list(dict.fromkeys([f"{termo} parte 2", f"{termo} reviravolta", f"{termo} segredo", f"{termo} shorts", "parte 2", "reviravolta", "shorts", *base_tags]))
        elif p_num == 3:
            base_tit = f"{termo} (Parte 3): O Desfecho Épico 🔥"
            titulo = args.title or R.formatar_titulo_com_hashtags(base_tit, tag_tema, tag_nicho, formato="shorts")
            link_doc = url_longo or f"nos vídeos recentes do canal {canal_handle_ativo}"
            desc = args.desc or (
                f"{tag_tema} {tag_nicho} #Shorts\n\n"
                f"Esta é a Parte 3 final da saga de {termo}!\n\n"
                f"O clímax e o legado que marcaram a história para sempre.\n\n"
                f"🎬 QUER ASSISTIR À HISTÓRIA COMPLETA EM DETALHES? Confira agora o nosso VÍDEO COMPLETO: {link_doc}\n\n"
                f"{aviso_ia}\n\n"
                f"{_IT('short_like_sub', lang_ativo, handle=canal_handle_ativo)}\n\n"
                f"{ht_shorts}"
            )
            base_tags = [t.strip() for t in args.tags.split(",") if t.strip()] or R.tags_short(termo, fatos)
            tags = list(dict.fromkeys([f"{termo} parte 3", f"{termo} final", f"{termo} desfecho", f"{termo} video completo", "parte 3", "shorts", *base_tags]))
        else:
            titulo = args.title or R.titulo_short(termo, blocos, fatos, pergunta, manchete, R.titulos_recentes())
            desc = args.desc or R.descricao_short(termo, titulo, blocos, fatos, manchete, creditos, url_longo)
            tags = [t.strip() for t in args.tags.split(",") if t.strip()] or R.tags_short(termo, fatos)

        # Preserva 100% o Título, Descrição e Tags SEO limpos gerados pelo agentes (NUNCA usar # em títulos)
        titulo = re.sub(r"\s*#[^\s#]+", "", str(titulo or termo)).replace("#", "")
        titulo = re.sub(r"\s+", " ", titulo).strip()[:95]
        print(f"\n> [shorts-maker] Título{tag_parte}: {titulo}")
        meta = {
            "channelId": canal_id_yt_ativo,
            "channelHandle": canal_handle_ativo,
            "canal_id": canal_ativo_id,
            "idioma": lang_ativo,
            "lang": lang_ativo,
            "useAvatar": usar_avatar,
            "gcpProjectId": "meta-shape-513011-v5",
            "title": titulo,
            "description": desc,
            "tags": tags,
            "tipo": "shorts",
            "searchTerm": termo,
            "part": p_num,
            "totalParts": total_p if p_num > 0 else 0,
            "roteiro": "agentes",
            "duracao": round(dur, 1),
            "avaliacao_qualidade": av_qg,
        }
        (t_dir / "youtube-metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        (t_dir / "content.json").write_text(json.dumps({"searchTerm": termo, "prefix": "Quem é", "tipo": "shorts",
                                                        "title": titulo, "part": p_num}, ensure_ascii=False, indent=2), encoding="utf-8")
        def _vincular_ou_copiar_sh(src_p: Path, dst_p: Path) -> None:
            try:
                if dst_p.exists():
                    dst_p.unlink(missing_ok=True)
                os.link(src_p, dst_p)
            except OSError:
                shutil.copyfile(src_p, dst_p)

        _vincular_ou_copiar_sh(saida, CONTENT_DIR / "output.mp4")
        (CONTENT_DIR / "youtube-metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        (CONTENT_DIR / "current-topic-dir.txt").write_text(str(t_dir), encoding="utf-8")
        (EXEC_DIR / "current-topic-dir.txt").write_text(str(t_dir), encoding="utf-8")
        if not (t_dir / "youtube-thumbnail.jpg").exists() and (t_dir / "shorts-capa.jpg").exists():
            shutil.copyfile(t_dir / "shorts-capa.jpg", t_dir / "youtube-thumbnail.jpg")
        (t_dir / "controle.json").write_text(json.dumps({"tema": termo, "tipo": "shorts", "parte": p_num, "status": "gerado",
                                                         "criadoEm": dt.datetime.now().isoformat()},
                                                        ensure_ascii=False, indent=2), encoding="utf-8")
        n_mat = organizar_materiais_do_short(t_dir)
        print(f"> [shorts-maker] 📁 Materiais deste Short organizados em: {t_dir / 'materiais'} ({n_mat} itens)")

        if _ORQ is not None:
            try:
                _ORQ.registrar_checkpoint_agente(
                    1, "Estratégia & Canal",
                    f"Canal={canal_handle_ativo} | Idioma={lang_ativo} | Avatar={'Sim' if usar_avatar else 'Dark'}",
                    pasta=t_dir,
                )
                _ORQ.registrar_checkpoint_agente(
                    2, "Radar Viral",
                    f"Tema='{termo}' | Origem={'viral' if info_viral is not None else 'curadoria'}",
                    pasta=t_dir,
                )
                _ORQ.registrar_checkpoint_agente(
                    3, "Roteiro Short",
                    f"Parte {p_num or 1}/{total_p or 1} ({len(blocos)} blocos)",
                    pasta=t_dir,
                )
                _ORQ.registrar_checkpoint_agente(
                    4, "Mídia & B-Roll",
                    f"{n_mat} itens de mídia organizados em materiais/",
                    pasta=t_dir,
                )
                _ORQ.registrar_checkpoint_agente(
                    5, "Áudio & Karaokê",
                    f"Voz={args.voz} | Duração={dur:.1f}s | Legendas karaokê sincronizadas",
                    pasta=t_dir,
                )
                _val_s = _ORQ.validar_entrega_item_a_item(
                    [{
                        "id": f"short_{p_num or 1}",
                        "parte": p_num or 1,
                        "tipo": "short",
                        "tema": termo,
                        "rotulo": f"Short Parte {p_num or 1}: {titulo}",
                        "canal_id": canal_ativo_id,
                        "idioma": lang_ativo,
                        "pasta": str(t_dir),
                        "arquivo": str(saida),
                        "thumbnail": str(t_dir / "youtube-thumbnail.jpg"),
                        "titulo": titulo,
                        "descricao": desc,
                        "tags": tags,
                        "duracao": round(dur, 1),
                    }],
                    auto_corrigir=True,
                )
                if _val_s.get("corrigidos", 0) > 0 and saida.exists():
                    _vincular_ou_copiar_sh(saida, CONTENT_DIR / "output.mp4")
                _ORQ.registrar_checkpoint_agente(
                    8, "Isolamento & Prontidão",
                    f"Pasta isolada={t_dir.name} | Aprovado={_val_s.get('ok')} | Limpeza 1h desativada",
                    pasta=t_dir,
                    ok=bool(_val_s.get("ok")),
                )
            except Exception as _err_val_s:
                print(f"> [orquestrador] Aviso na validação do Short: {_err_val_s}", flush=True)

        print(f"> [shorts-maker] ✅ Short{tag_parte} pronto em: {saida} ({dur:.1f}s)")

        # 7. Publicação automática no canal do YouTube (se não foi passado --no-publish)
        if not args.no_publish:
            recibo = publicar_shorts_no_youtube(
                saida_final_mp4=saida,
                termo=termo,
                topic_dir=t_dir,
                privacy=args.privacy,
                titulo=titulo,
                descricao=desc,
                tags_custom=tags,
                part=p_num,
                total_parts=total_p,
            )
            if recibo:
                meta["youtube"] = recibo

        return saida, meta

    # Execução: Trilogia Completa (1, 2 e 3) ou Short Individual
    if args.trilogia:
        slug = slugify(termo) if lang_ativo == "pt-BR" else f"{slugify(termo)}_{slugify(lang_ativo)}"
        tema_dir = videos_base / slug
        tema_dir.mkdir(parents=True, exist_ok=True)
        shorts_raiz = tema_dir / "shorts"
        shorts_raiz.mkdir(parents=True, exist_ok=True)
        itens = []

        print("\n" + "=" * 70)
        serie_planejada = None
        if not modo_historia_local and RV is not None and not texto_custom:
            _alvo_pal_s = int(max(args.min_duration, args.min_duration_serie) * RV.PALAVRAS_POR_SEGUNDO) + 20
            serie_planejada = RV.planejar_serie(termo_fala, fatos_rv, contexto_alta, max(1, args.total_parts), _alvo_pal_s, idioma=lang_ativo)
            n_serie = len(serie_planejada) if serie_planejada else partes_da_serie(args.total_parts)
        else:
            n_serie = partes_da_serie(args.total_parts)
        print(f"   🚀 INICIANDO GERAÇÃO DA SÉRIE DE SHORTS: {n_serie} PARTE(S) (máximo pedido: {args.total_parts}) | {lang_ativo}")
        print(f"   Tema: {termo} | {n_serie} vídeo(s) de {args.min_duration_serie:.0f}+ segundos em sequência")
        print(f"   Pasta da série: videos/{slug}/shorts/")
        print("=" * 70)

        falhas_trilogia: list[int] = []
        for p in range(1, n_serie + 1):
            # Cada Short é independente: se um falhar (erro ou sys.exit), registra e segue para o próximo.
            try:
                _info_p = serie_planejada[p - 1] if (serie_planejada and p - 1 < len(serie_planejada)) else None
                saida_p, meta_p = gerar_um_short(p, n_serie, info_viral_pronto=_info_p)
            except (Exception, SystemExit) as err:
                print(f"> [shorts-maker] ❌ Short Parte {p} falhou ({err!r}). Seguindo para a próxima parte.", flush=True)
                falhas_trilogia.append(p)
                continue
            p_dir = saida_p.parent
            dest_p = saida_p

            thumb_p = p_dir / "youtube-thumbnail.jpg"
            orig_thumb = p_dir / "youtube-thumbnail.jpg"
            if not orig_thumb.exists() and dest_p.exists():
                try:
                    subprocess.run([
                        FFMPEG, "-y", "-ss", "00:00:01", "-i", str(dest_p),
                        "-vframes", "1", "-q:v", "2", str(thumb_p)
                    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                except Exception:
                    pass

            meta_p_path = p_dir / "youtube-metadata.json"
            if p_dir.exists():
                meta_p_path.write_text(json.dumps(meta_p, ensure_ascii=False, indent=2), encoding="utf-8")

            itens.append({
                "id": f"short_{p}",
                "parte": p,
                "tipo": "short",
                "tema": termo,
                "canal_id": canal_ativo_id,
                "idioma": lang_ativo,
                "pasta": str(p_dir),
                "nome": f"📱 Short Parte {p} (de {n_serie}): {meta_p.get('title', termo)}",
                "arquivo": str(dest_p if dest_p.exists() else saida_p),
                "thumbnail": str(thumb_p) if thumb_p.exists() else "",
                "titulo": meta_p.get("title", f"{termo} (Parte {p})"),
                "descricao": meta_p.get("description", ""),
                "tags": meta_p.get("tags", []),
                "duracao": meta_p.get("duracao", 60.0),
                "status": "publicado" if meta_p.get("youtube") else "pendente",
                "url": meta_p.get("youtube", {}).get("url", "")
            })

        # Salva o dossiê da trilogia e mescla na fila de revisão (sem sobrescrever vídeos anteriores)
        trilogia_dados = {
            "tipo": "trilogia_shorts",
            "tema": termo,
            "canal_id": canal_ativo_id,
            "idioma": lang_ativo,
            "geradoEm": dt.datetime.now().isoformat(),
            "pasta": str(tema_dir),
            "itens": itens
        }
        tema_dir.mkdir(parents=True, exist_ok=True)
        (tema_dir / "campanha.json").write_text(json.dumps(trilogia_dados, ensure_ascii=False, indent=2), encoding="utf-8")
        trilogia_dados["falhas"] = [f"Short Parte {p}" for p in falhas_trilogia]
        if CANAIS is not None and hasattr(CANAIS, "mesclar_fila_revisao"):
            CANAIS.mesclar_fila_revisao(
                itens, tema=termo, tipo="trilogia_shorts",
                canal_id=canal_ativo_id, pasta=str(tema_dir), idioma=lang_ativo, manter_pendentes=True
            )
        else:
            CONTENT_DIR.mkdir(parents=True, exist_ok=True)
            (CONTENT_DIR / "fila-revisao.json").write_text(json.dumps(trilogia_dados, ensure_ascii=False, indent=2), encoding="utf-8")

        print("\n" + "=" * 70)
        if not falhas_trilogia:
            print(f"   🎉 SÉRIE DE SHORTS CONCLUÍDA COM SUCESSO! ({n_serie} parte(s))")
            print(f"   Fila com os {n_serie} vídeo(s) adicionada para aprovação e publicação!")
        else:
            print(f"   ⚠️ SÉRIE PARCIAL: {len(itens)} de {n_serie} Shorts gerados. Falharam: "
                  f"{', '.join(f'Parte {p}' for p in falhas_trilogia)} (veja o motivo acima).")
            print("   Os que ficaram prontos estão na fila de revisão do app.")
        print(f"   Arquivos salvos em: videos/{slug}/shorts/parte_1 ... parte_{n_serie}")
        print("=" * 70 + "\n")
        if not itens:
            sys.exit(1)
        if falhas_trilogia:
            sys.exit(5)
    else:
        saida_s, meta_s = gerar_um_short(args.part, args.total_parts)
        thumb_s = saida_s.parent / "youtube-thumbnail.jpg"
        video_dest = saida_s
        if video_dest.exists():
            print(f"> [shorts-maker] 📁 Arquivo salvo em: {video_dest}")
        else:
            _url_limpo = (meta_s.get("youtube") or {}).get("url") or ""
            print(f"> [shorts-maker] ✅ Short publicado e limpo do disco{(' — ' + _url_limpo) if _url_limpo else ''}")
        cur_id = f"short_{args.part or 1}"

        novo_item = {
            "id": cur_id,
            "parte": args.part or 1,
            "tipo": "short",
            "tema": termo,
            "canal_id": canal_ativo_id,
            "idioma": lang_ativo,
            "pasta": str(saida_s.parent),
            "nome": f"\U0001f4f1 YouTube Short: {meta_s.get('title', termo)}",
            "arquivo": str(video_dest if video_dest.exists() else saida_s),
            "thumbnail": str(thumb_s) if thumb_s.exists() else "",
            "titulo": meta_s.get("title", termo),
            "descricao": meta_s.get("description", ""),
            "tags": meta_s.get("tags", []),
            "duracao": meta_s.get("duracao", 60.0),
            "status": "publicado" if meta_s.get("youtube") else "pendente",
            "url": meta_s.get("youtube", {}).get("url", "")
        }

        # Grava youtube-metadata.json, content.json e current-topic-dir.txt para publicação direta com 1 clique
        try:
            _meta_pub = {
                "title": meta_s.get("title") or termo,
                "description": meta_s.get("description") or termo,
                "tags": meta_s.get("tags") or [],
                "idioma": lang_ativo,
                "channel": canal_ativo_id,
                "tipo": "shorts",
                "searchTerm": termo,
            }
            _cnt_pub = {
                "searchTerm": termo,
                "prefix": "",
                "lang": lang_ativo.split("-")[0].lower(),
                "langFull": lang_ativo,
                "title": _meta_pub["title"],
                "description": _meta_pub["description"],
                "tags": _meta_pub["tags"],
                "tipo": "shorts",
            }
            (saida_s.parent / "youtube-metadata.json").write_text(json.dumps(_meta_pub, ensure_ascii=False, indent=2), encoding="utf-8")
            (saida_s.parent / "content.json").write_text(json.dumps(_cnt_pub, ensure_ascii=False, indent=2), encoding="utf-8")
            (CONTENT_DIR / "youtube-metadata.json").write_text(json.dumps(_meta_pub, ensure_ascii=False, indent=2), encoding="utf-8")
            (CONTENT_DIR / "content.json").write_text(json.dumps(_cnt_pub, ensure_ascii=False, indent=2), encoding="utf-8")
            (CONTENT_DIR / "current-topic-dir.txt").write_text(str(saida_s.parent), encoding="utf-8")
        except Exception:
            pass

        if CANAIS is not None and hasattr(CANAIS, "mesclar_fila_revisao"):
            CANAIS.mesclar_fila_revisao(
                [novo_item], tema=termo, tipo="short_individual",
                canal_id=canal_ativo_id, pasta=str(saida_s.parent), idioma=lang_ativo, manter_pendentes=True
            )
        else:
            fila_path = CONTENT_DIR / "fila-revisao.json"
            fila_path.write_text(json.dumps({
                "tipo": "short_individual",
                "tema": termo,
                "canal_id": canal_ativo_id,
                "idioma": lang_ativo,
                "itens": [novo_item]
            }, ensure_ascii=False, indent=2), encoding="utf-8")

    # Se modo série contínua estiver ativo e não for parte intermediária de um mesmo lote, registra avanço
    if (
        CANAIS is not None
        and hasattr(CANAIS, "registrar_episodio_serie_canal")
        and (os.environ.get("VIDEO_MAKER_SERIE_CONTINUA") == "1"
             or os.environ.get("VIDEO_MAKER_SEGMENTO") == "infantil_historias")
        and (args.trilogia or args.part in (0, 1))
    ):
        try:
            CANAIS.registrar_episodio_serie_canal(
                canal_ativo_id,
                termo,
                f"nossos heróis exploraram o capítulo de {termo}",
                f"Uma nova pista ligada a {termo} aguarda o próximo episódio",
            )
        except Exception:
            pass


if __name__ == "__main__":
    main()
