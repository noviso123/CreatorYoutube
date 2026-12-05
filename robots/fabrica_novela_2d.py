"""
Motor da Fabrica de Novelas 2D Cartoon (Episodios Longos / Shorts Vertical 1080x1920 @ 30fps).
Recursos:
- Sintese assincrona em cache via edge-tts com vozes distintas e pausas dramaticas
- Mixagem cinematografica via FFmpeg (vozes + trilha dramatica + SFX procedurais)
- Animacao 2.5D de camera (zoom_in, zoom_out, pan, closes por personagem, shake de impacto)
- Atmosfera dinamica em tempo real (chuva, particulas douradas, sirenes policiais, vinheta)
- HUD de local/ato, indicador vocal RMS sincronizado com o audio real e legendas paginadas em zona segura
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import math
import re
import subprocess
import sys
import time
import unicodedata
import wave
from pathlib import Path

import cv2
import edge_tts
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

try:
    from robots.rhubarb_lipsync import analisar_fonemas_wav
except Exception:
    analisar_fonemas_wav = None

try:
    from robots.roteiro_t02_canonico import VOZES_ELENCO
except Exception:
    VOZES_ELENCO = {
        "gabriel": "pt-BR-AntonioNeural",
        "helena": "pt-BR-FranciscaNeural",
        "beatriz": "pt-BR-ThalitaMultilingualNeural",
        "clara": "pt-BR-FranciscaNeural",
        "camille": "pt-BR-FranciscaNeural",
        "henrique": "pt-BR-AntonioNeural"
    }

try:
    from robots.roteiros_temporadas_1_2 import ASSETS_PRO as _ASSETS_PRO, obter_temporada_1 as _obter_temporada_1
except Exception:
    _ASSETS_PRO = None
    _obter_temporada_1 = None

# Assets 2D cartoon usados pela fábrica (mesmos 8 de robots.roteiros_temporadas_1_2).
# Antes: ASSETS = {} — produzir_episodio_completo() quebrava com KeyError em
# imgs_hr["confronto"] / imgs_hr[item["asset"]] mesmo se o roteiro existisse.
ASSETS = dict(_ASSETS_PRO) if _ASSETS_PRO else {
    "elevador": "assets/novela_2d_pro/prova_elevador_helena.png",
    "beijo": "assets/novela_2d_pro/prova_casal_beijo.png",
    "cama": "assets/novela_2d_pro/prova_quarto_flagrante.png",
    "porta": "assets/novela_2d_pro/cena_porta_flagrante.png",
    "confronto": "assets/novela_2d_pro/cena_confronto_quarto.png",
    "carro": "assets/novela_2d_pro/cena_carro_chuva.png",
    "acidente": "assets/novela_2d_pro/cena_acidente_estrada.png",
    "hospital": "assets/novela_2d_pro/cena_hospital_quarto.png",
}


def obter_roteiro_ep01() -> list[dict]:
    """Roteiro do EP 01 (T01, "O Salto Perdido"): as falas do primeiro
    episódio de robots.roteiros_temporadas_1_2.obter_temporada_1().

    Antes, produzir_episodio_completo() chamava obter_roteiro_ep01() mas a
    função não existia em nenhum arquivo do projeto (NameError) — a
    fábrica nunca chegou a rodar por esse entry point.
    """
    if _obter_temporada_1 is None:
        raise RuntimeError(
            "obter_roteiro_ep01 indisponível: robots.roteiros_temporadas_1_2 não pôde ser importado"
        )
    eps = _obter_temporada_1()
    if not eps or not eps[0].get("falas"):
        raise RuntimeError("obter_roteiro_ep01 indisponível: temporada 1 sem EP 01")
    return list(eps[0]["falas"])
GANCHO_FINAL = "CONTINUA NO PRÓXIMO EPISÓDIO..."
TITULO_EPISODIO = "A VINGANÇA DE HELENA"
TITULO_SERIE = "NOVELAS DRAMA SHORTS"

W, H = 1080, 1920
FPS = 30
SAMPLE_RATE = 44100

# Palavras-chave para destaque em dourado nas legendas
HIGHLIGHT_KEYWORDS = {
    "TRAICAO", "SALTO", "ROXO", "ELEVADOR", "CAMA", "BEATRIZ", "GABRIEL",
    "HELENA", "SOFIA", "MENTIRA", "EMPRESA", "PROCURACAO", "HERANCA",
    "FREIO", "FREIOS", "CORTADO", "ACIDENTE", "GRAVIDA", "BEBE", "FILHO",
    "VINGANCA", "POLICIA", "JUSTICA", "SEGREDO", "VERDADE", "MORTOS",
    "DOIS", "ANOS", "MONSTROS", "PERIGO", "SABOTAR", "FATAL",
}


def _carregar_fonte(tamanho: int, impact: bool = False) -> ImageFont.FreeTypeFont:
    fonts_dir = Path(r"C:\Windows\Fonts")
    candidatos = ["impact.ttf", "segoeuib.ttf", "arialbd.ttf"] if impact else ["segoeuib.ttf", "arialbd.ttf", "verdanab.ttf"]
    for nome in candidatos:
        p = fonts_dir / nome
        if p.exists():
            return ImageFont.truetype(str(p), tamanho)
    return ImageFont.load_default()


FONT_TITLE = _carregar_fonte(68, impact=True)
FONT_SUBTITLE_CARD = _carregar_fonte(44, impact=False)
FONT_BADGE = _carregar_fonte(28, impact=False)
FONT_SPEAKER = _carregar_fonte(34, impact=False)
FONT_CAPTION = _carregar_fonte(46, impact=False)


def _strip_accents_upper(word: str) -> str:
    clean = re.sub(r"[^A-Za-z0-9À-ÿ]", "", word)
    nfkd = unicodedata.normalize("NFKD", clean)
    return "".join(c for c in nfkd if not unicodedata.combining(c)).upper()


async def _synth_single_line(idx: int, item: dict, cache_dir: Path, sem: asyncio.Semaphore) -> Path:
    cfg = VOZES_ELENCO.get(item["char"]) or VOZES_ELENCO.get("narrador") or next(iter(VOZES_ELENCO.values()))
    if isinstance(cfg, str):
        cfg = {"voice": cfg, "pitch": "+0Hz"}
    key_str = f"{item['char']}|{cfg['voice']}|{cfg['pitch']}|{item.get('rate','+0%')}|{item['text']}"
    digest = hashlib.md5(key_str.encode("utf-8")).hexdigest()[:12]
    wav_path = cache_dir / f"speech_{digest}.wav"
    words_json_path = cache_dir / f"words_{digest}.json"
    if wav_path.exists() and wav_path.stat().st_size > 2000 and words_json_path.exists():
        return wav_path

    mp3_path = cache_dir / f"speech_{digest}.mp3"
    async with sem:
        _female_chars = (
            "helena", "beatriz", "sofia", "medica",
            "clarice", "advogada", "executiva_eu", "jornalista", "modelo_paris",
        )
        fallback = "pt-BR-FranciscaNeural" if item["char"] in _female_chars else "pt-BR-AntonioNeural"
        words_timing = []
        for attempt in range(4):
            voice = cfg["voice"] if attempt < 2 else fallback
            pitch = cfg["pitch"] if attempt < 2 else "+0Hz"
            try:
                comm = edge_tts.Communicate(
                    item["text"], voice,
                    rate=item.get("rate", "+0%"),
                    pitch=pitch,
                    boundary="WordBoundary"
                )
                audio_data = bytearray()
                words_timing = []
                async for chunk in comm.stream():
                    if chunk["type"] == "WordBoundary":
                        words_timing.append({
                            "word": chunk["text"],
                            "start": chunk["offset"] / 10_000_000,
                            "end": (chunk["offset"] + chunk["duration"]) / 10_000_000,
                        })
                    elif chunk["type"] == "audio":
                        audio_data.extend(chunk["data"])
                
                if audio_data:
                    with open(str(mp3_path), "wb") as f_mp3:
                        f_mp3.write(audio_data)
                    with open(str(words_json_path), "w", encoding="utf-8") as f_json:
                        json.dump(words_timing, f_json, ensure_ascii=False, indent=2)
                    break
            except Exception:
                if attempt == 3:
                    raise
                await asyncio.sleep(1.2 * (attempt + 1))

    subprocess.run(
        ["ffmpeg", "-y", "-i", str(mp3_path), "-ar", str(SAMPLE_RATE), "-ac", "1", str(wav_path)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
    )
    if mp3_path.exists():
        mp3_path.unlink()
    return wav_path


async def sintetizar_todo_audio(roteiro: list[dict], cache_dir: Path) -> list[Path]:
    cache_dir.mkdir(parents=True, exist_ok=True)
    sem = asyncio.Semaphore(5)
    tasks = [_synth_single_line(i, item, cache_dir, sem) for i, item in enumerate(roteiro)]
    return await asyncio.gather(*tasks)


def _read_wav_int16(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as wf:
        raw = wf.readframes(wf.getnframes())
    return np.frombuffer(raw, dtype=np.int16)


def _write_wav_int16(path: Path, samples: np.ndarray) -> None:
    samples_clipped = np.clip(samples, -32767, 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(samples_clipped.tobytes())


def _gerar_sfx_procedural(tipo: str, dur: float = 0.8) -> np.ndarray:
    """Gera SFX sutis e dramaticos em 44.1kHz mono float32 (-1..1)."""
    n = int(SAMPLE_RATE * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    if tipo == "boom":
        freq = 90 * np.exp(-t * 3.5) + 32
        sig = np.sin(2 * np.pi * np.cumsum(freq) / SAMPLE_RATE) * np.exp(-t * 4.0) * 0.55
        return sig
    if tipo == "chime":
        sig = (np.sin(2 * np.pi * 880 * t) * 0.4 + np.sin(2 * np.pi * 1318.5 * t) * 0.25) * np.exp(-t * 3.2) * 0.30
        return sig
    if tipo == "heartbeat":
        b1 = np.sin(2 * np.pi * 55 * t) * np.exp(-((t - 0.08) ** 2) / 0.002)
        b2 = np.sin(2 * np.pi * 50 * t) * np.exp(-((t - 0.28) ** 2) / 0.002)
        return (b1 + 0.75 * b2) * 0.50
    if tipo == "thunder":
        rng = np.random.default_rng(42)
        noise = rng.normal(0, 1, n)
        kernel = np.ones(180) / 180.0
        rumble = np.convolve(noise, kernel, mode="same")
        env = np.exp(-t * 1.8) * (1.0 - np.exp(-t * 25.0))
        return rumble * env * 0.65
    if tipo == "crash":
        rng = np.random.default_rng(7)
        noise = rng.normal(0, 1, n)
        boom = np.sin(2 * np.pi * 65 * t) * np.exp(-t * 4.0)
        crash = (noise * np.exp(-t * 3.2) * 0.45 + boom * 0.55)
        return np.clip(crash, -0.7, 0.7)
    return np.zeros(n, dtype=np.float32)


def _gerar_trilha_tensao(dur_sec: float, out_wav: Path) -> None:
    """Cria cama sonora dramatica continua (acordes menores graves + pulso sutil) sem competir com a voz."""
    total_samples = int(math.ceil(dur_sec * SAMPLE_RATE))
    # Sintetizar bloco em loop de 16 segundos para eficiencia e leveza
    loop_sec = 16.0
    n_loop = int(loop_sec * SAMPLE_RATE)
    t = np.linspace(0, loop_sec, n_loop, endpoint=False)
    # Progressao menor dramatica (Am -> F -> Dm -> E) suave
    freqs = np.where(t < 4.0, 110.0, np.where(t < 8.0, 87.31, np.where(t < 12.0, 73.42, 82.41)))
    phase = 2 * np.pi * np.cumsum(freqs) / SAMPLE_RATE
    pad = (
        0.45 * np.sin(phase)
        + 0.25 * np.sin(phase * 1.5)
        + 0.15 * np.sin(phase * 2.0 + 0.4)
    )
    # Pulso suave de cinema a cada 1.0s
    pulse = 0.25 * np.sin(2 * np.pi * 55.0 * t) * np.exp(-((t % 1.0) ** 2) / 0.008)
    bar = (pad * 0.085 + pulse * 0.055).astype(np.float32)
    # Crossfade nos extremos do loop
    fade = int(SAMPLE_RATE * 0.25)
    ramp = np.linspace(0, 1, fade, dtype=np.float32)
    bar[:fade] *= ramp
    bar[-fade:] *= ramp[::-1]

    reps = int(math.ceil(total_samples / n_loop))
    full = np.tile(bar, reps)[:total_samples]
    _write_wav_int16(out_wav, full * 32767.0)


def montar_timeline_audio(roteiro: list[dict], wav_paths: list[Path], out_dir: Path, intro_sec: float = 0.0, outro_sec: float = 5.0):
    """
    Concatena falas + pausas + SFX em trilha unica, computa envelope RMS por frame e mixa trilha de fundo.
    Retorna: (final_audio_wav, timeline_cenas, total_frames)
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    chunks = []
    cursor_sample = 0
    if intro_sec > 0.0:
        n_intro = int(intro_sec * SAMPLE_RATE)
        chunks.append(np.zeros(n_intro, dtype=np.float32))
        cursor_sample = n_intro

    timeline = []
    for i, (item, wp) in enumerate(zip(roteiro, wav_paths)):
        speech_i16 = _read_wav_int16(wp).astype(np.float32) / 32768.0
        pause_samples = int(item.get("pause", 0.40) * SAMPLE_RATE)

        # Remover silencio excessivo nas pontas da fala sintetica mantendo naturalidade
        trim_s0 = 0
        mag = np.abs(speech_i16)
        nz = np.where(mag > 0.012)[0]
        if len(nz) > 2000:
            trim_s0 = max(0, int(nz[0]) - int(0.05 * SAMPLE_RATE))
            s1 = min(len(speech_i16), int(nz[-1]) + int(0.12 * SAMPLE_RATE))
            speech_i16 = speech_i16[trim_s0:s1]

        seg_samples = len(speech_i16) + pause_samples
        seg = np.zeros(seg_samples, dtype=np.float32)
        seg[:len(speech_i16)] = speech_i16

        # Mixar SFX se especificado
        sfx_name = item.get("sfx", "none")
        if sfx_name != "none":
            sfx_wave = _gerar_sfx_procedural(sfx_name, dur=min(1.0, len(seg) / SAMPLE_RATE))
            n_sfx = min(len(sfx_wave), len(seg))
            seg[:n_sfx] = np.clip(seg[:n_sfx] + sfx_wave[:n_sfx] * 0.45, -0.98, 0.98)

        # Calcular envelope RMS por frame de 30fps para este segmento
        start_frame = int(round(cursor_sample / SAMPLE_RATE * FPS))
        n_frames = max(1, int(round((cursor_sample + seg_samples) / SAMPLE_RATE * FPS)) - start_frame)
        spf = SAMPLE_RATE // FPS
        rms_env = []
        for f in range(n_frames):
            a = f * spf
            b = min(len(speech_i16), a + spf)
            if a < len(speech_i16) and b > a:
                rms_env.append(float(np.sqrt(np.mean(speech_i16[a:b] ** 2))))
            else:
                rms_env.append(0.0)
        max_r = max(rms_env) if rms_env and max(rms_env) > 0 else 1.0
        rms_norm = [min(1.0, r / (max_r * 0.75)) for r in rms_env]

        raw_phonemes = analisar_fonemas_wav(wp, fps=FPS)
        off_f = int(round((trim_s0 / float(SAMPLE_RATE)) * FPS))
        speech_f = max(1, int(round(len(speech_i16) / float(SAMPLE_RATE) * FPS)))
        seg_phonemes = raw_phonemes[off_f : off_f + speech_f]
        if len(seg_phonemes) < n_frames:
            seg_phonemes = seg_phonemes + ["X"] * (n_frames - len(seg_phonemes))
        else:
            seg_phonemes = seg_phonemes[:n_frames]

        # Carregar timestamps palavra por palavra gerados pelo Edge-TTS
        words_timing = []
        words_json_path = wp.parent / wp.name.replace("speech_", "words_").replace(".wav", ".json")
        if words_json_path.exists():
            try:
                words_timing = json.loads(words_json_path.read_text(encoding="utf-8"))
            except Exception:
                words_timing = []

        trim_offset_s = trim_s0 / float(SAMPLE_RATE)

        timeline.append({
            **item,
            "idx": i,
            "start_frame": start_frame,
            "n_frames": n_frames,
            "speech_frames": max(1, int(len(speech_i16) / SAMPLE_RATE * FPS)),
            "rms": rms_norm,
            "phonemes": seg_phonemes,
            "words_timing": words_timing,
            "trim_offset_s": trim_offset_s,
        })
        chunks.append(seg)
        cursor_sample += seg_samples

    # Outro silence
    outro_samples = int(outro_sec * SAMPLE_RATE)
    chunks.append(np.zeros(outro_samples, dtype=np.float32))
    cursor_sample += outro_samples

    voice_full = np.concatenate(chunks)
    voice_wav = out_dir / "voice_master.wav"
    _write_wav_int16(voice_wav, voice_full * 32767.0)

    total_sec = len(voice_full) / SAMPLE_RATE
    bgm_wav = out_dir / "bgm_tension.wav"
    _gerar_trilha_tensao(total_sec, bgm_wav)

    final_wav = out_dir / "audio_mix_final.wav"
    # Mixar voz nitida reforçada + trilha ambiente + normalizacao YouTube (-14 LUFS para nunca soar baixo)
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(voice_wav),
            "-i", str(bgm_wav),
            "-filter_complex", "[0:a]volume=1.75[v];[1:a]volume=0.45[b];[v][b]amix=inputs=2:duration=first:dropout_transition=2,loudnorm=I=-14:LRA=7:TP=-1.0[out]",
            "-map", "[out]", "-ar", str(SAMPLE_RATE), "-ac", "1", str(final_wav),
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
    )

    total_frames = int(round(total_sec * FPS))
    return final_wav, timeline, total_frames


def _wrap_text_lines(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    words = text.split()
    lines, cur = [], ""
    for w in words:
        test = f"{cur} {w}".strip()
        bbox = draw.textbbox((0, 0), test, font=font)
        if bbox[2] - bbox[0] <= max_width:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _paginar_legenda(text: str, max_chars_per_page: int = 64) -> list[str]:
    """Divide frases longas em paginas curtas de ate 2 linhas para leitura perfeita no celular."""
    words = text.split()
    pages, cur = [], []
    cur_len = 0
    for w in words:
        if cur_len + len(w) + 1 > max_chars_per_page and cur:
            pages.append(" ".join(cur))
            cur = [w]
            cur_len = len(w)
        else:
            cur.append(w)
            cur_len += len(w) + 1
    if cur:
        pages.append(" ".join(cur))
    return pages


def _empacotar_roi(canvas: Image.Image, box: tuple[int, int, int, int]):
    """Empacota apenas a regiao [x0, y0, x1, y1] em uint16 premultiplicado e inv_alpha para blend instantaneo."""
    x0, y0, x1, y1 = box
    arr = np.array(canvas.crop((x0, y0, x1, y1)))  # RGBA uint8
    bgr = arr[:, :, [2, 1, 0]].astype(np.uint16)
    alpha = arr[:, :, 3:4].astype(np.uint16)
    premult = bgr * alpha
    inv_alpha = (255 - alpha)
    return (x0, y0, x1, y1, premult, inv_alpha)


def _criar_overlay_legenda(page_text: str, speaker_key: str, active_word_idx: int = -1):
    """Pre-renderiza legenda na zona segura inferior (ROI uint16 premultiplicado).
    
    Posicionamento calibrado na faixa y=1560..1760 para NUNCA cobrir rostos nem botões da UI do Shorts.
    """
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(canvas)
    lines = _wrap_text_lines(d, page_text, FONT_CAPTION, max_width=860)

    line_h = 56
    block_h = len(lines) * line_h + 30
    base_y = 1580  # Faixa inferior ultra-segura (abaixo dos ombros/peito e acima dos botões da UI)
    box_w = 940
    x0 = (W - box_w) // 2
    y_box0 = base_y - 14
    y_box1 = y_box0 + block_h
    d.rounded_rectangle(
        [x0, y_box0, x0 + box_w, y_box1],
        radius=20,
        fill=(10, 12, 18, 195),
        outline=(235, 190, 75, 140),
        width=2,
    )

    y = base_y
    global_word_count = 0
    for ln in lines:
        words = ln.split()
        space_w = d.textbbox((0, 0), " ", font=FONT_CAPTION)[2]
        word_widths = [d.textbbox((0, 0), w, font=FONT_CAPTION)[2] for w in words]
        total_w = sum(word_widths) + space_w * max(0, len(words) - 1)
        cx = (W - total_w) // 2

        for w, ww in zip(words, word_widths):
            clean_u = _strip_accents_upper(w)
            is_active = (global_word_count == active_word_idx)
            is_spoken = (active_word_idx >= 0 and global_word_count < active_word_idx)

            if is_active:
                color = (255, 225, 45, 255)  # Dourado vívido (karaokê na palavra exata falada)
                stroke_col = (140, 60, 0, 255)
                strk_w = 6
                # Cápsula de brilho na palavra ativa
                cap_x0 = max(x0 + 4, cx - 6)
                cap_y0 = y - 4
                cap_x1 = min(x0 + box_w - 4, cx + ww + 6)
                cap_y1 = y + line_h - 10
                d.rounded_rectangle([cap_x0, cap_y0, cap_x1, cap_y1], radius=8, fill=(255, 215, 0, 55), outline=(255, 215, 0, 160), width=2)
            elif is_spoken:
                color = (255, 255, 255, 255)  # Branco nítido para palavras já cantadas
                stroke_col = (0, 0, 0, 255)
                strk_w = 4
            elif clean_u in HIGHLIGHT_KEYWORDS:
                color = (255, 214, 68, 255)  # Palavra-chave de drama
                stroke_col = (0, 0, 0, 255)
                strk_w = 5
            else:
                color = (215, 222, 235, 230)  # Texto pendente legível e suave
                stroke_col = (0, 0, 0, 255)
                strk_w = 4

            d.text((cx, y), w, font=FONT_CAPTION, fill=color, stroke_width=strk_w, stroke_fill=stroke_col)
            cx += ww + space_w
            global_word_count += 1
        y += line_h

    return _empacotar_roi(canvas, (x0 - 4, y_box0 - 4, x0 + box_w + 4, y_box1 + 4))


def _estruturar_legenda_karaoke(text: str, speaker_key: str, words_timing: list[dict], trim_offset_s: float = 0.0, max_chars_per_page: int = 64):
    """Estrutura as páginas e pré-computa os estados de karaokê palavra por palavra com timing exato."""
    pages = _paginar_legenda(text, max_chars_per_page=max_chars_per_page)
    pages_data = []
    idx_wt = 0

    for pg_idx, pg_text in enumerate(pages):
        raw_words = pg_text.split()
        page_words = []
        for rw in raw_words:
            clean_rw = re.sub(r"[^A-Za-z0-9À-ÿ]", "", rw).lower()
            timing = None
            if idx_wt < len(words_timing):
                wt = words_timing[idx_wt]
                clean_wt = re.sub(r"[^A-Za-z0-9À-ÿ]", "", wt.get("word", "")).lower()
                if clean_rw == clean_wt or clean_rw.startswith(clean_wt) or clean_wt.startswith(clean_rw):
                    timing = wt
                    idx_wt += 1
                else:
                    for j in range(idx_wt, min(len(words_timing), idx_wt + 4)):
                        if re.sub(r"[^A-Za-z0-9À-ÿ]", "", words_timing[j].get("word", "")).lower() == clean_rw:
                            timing = words_timing[j]
                            idx_wt = j + 1
                            break
            w_start = max(0.0, timing["start"] - trim_offset_s) if timing else 0.0
            w_end = max(w_start + 0.12, timing["end"] - trim_offset_s) if timing else 0.0
            page_words.append({
                "word": rw,
                "clean": clean_rw,
                "start": w_start,
                "end": w_end,
                "has_timing": timing is not None,
            })

        # Pré-computar os overlays da página:
        # Estado -1: nenhum destaque ativo
        # Estado i: palavra de índice i destacada
        n_w = len(page_words)
        overlays_by_state = {
            -1: _criar_overlay_legenda(pg_text, speaker_key, active_word_idx=-1)
        }
        for w_i in range(n_w):
            overlays_by_state[w_i] = _criar_overlay_legenda(pg_text, speaker_key, active_word_idx=w_i)

        pages_data.append({
            "page_idx": pg_idx,
            "text": pg_text,
            "words": page_words,
            "overlays": overlays_by_state,
        })

    return pages_data


def _criar_overlay_hud(act: str, local: str, speaker_key: str):
    """Pre-renderiza badge de local/ato no topo e placa do falante como 2 ROIs uint16 rapidos."""
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(canvas)

    # Top-left: badge do local e ato
    d.rounded_rectangle([42, 54, 710, 144], radius=18, fill=(12, 15, 24, 205), outline=(225, 185, 75, 180), width=2)
    d.text((64, 66), act, font=_carregar_fonte(23), fill=(255, 214, 75, 255))
    d.text((64, 98), local, font=FONT_BADGE, fill=(245, 245, 250, 255))

    # Placa do falante acima da legenda (posicionada em y=1510 para harmonia e visibilidade total do tronco/rosto)
    cfg = VOZES_ELENCO.get(speaker_key) or VOZES_ELENCO.get("narrador") or next(iter(VOZES_ELENCO.values()))
    if isinstance(cfg, str):
        cfg = {"voice": cfg, "pitch": "+0Hz", "label": speaker_key.upper(), "color": (56, 189, 248)}
    lbl = cfg["label"]
    col = cfg["color"]
    pill_w = 390
    px0 = (W - pill_w) // 2
    py0 = 1510
    d.rounded_rectangle([px0, py0, px0 + pill_w, py0 + 50], radius=15, fill=(15, 18, 28, 225), outline=(*col, 255), width=3)
    d.ellipse([px0 + 18, py0 + 15, px0 + 36, py0 + 33], fill=(*col, 255))
    d.text((px0 + 50, py0 + 6), lbl, font=FONT_SPEAKER, fill=(255, 255, 255, 255))

    roi_top = _empacotar_roi(canvas, (40, 52, 714, 148))
    roi_spk = _empacotar_roi(canvas, (px0 - 2, py0 - 2, px0 + pill_w + 2, py0 + 52))
    return roi_top, roi_spk


def _criar_card_tela(titulo: str, subtitulo: str, bg_bgr: np.ndarray, rodape: str) -> np.ndarray:
    """Gera frame base para Card de Abertura ou Card Final sobre fundo escurecido."""
    dark = (bg_bgr.astype(np.float32) * 0.25).astype(np.uint8)
    pil_bg = Image.fromarray(cv2.cvtColor(dark, cv2.COLOR_BGR2RGB)).convert("RGBA")
    d = ImageDraw.Draw(pil_bg)

    # Moldura dourada de estúdio
    d.rounded_rectangle([60, 420, W - 60, 1480], radius=34, fill=(14, 16, 26, 220), outline=(235, 195, 85, 255), width=5)
    d.rounded_rectangle([80, 440, W - 80, 1460], radius=24, outline=(235, 195, 85, 90), width=2)

    # Tag superior
    d.text((W // 2, 540), "DRAMA SHORTS PLAY • PRODUÇÃO 2D", font=_carregar_fonte(30), fill=(255, 214, 75, 255), anchor="mm")
    d.line([(200, 600), (W - 200, 600)], fill=(235, 195, 85, 160), width=3)

    # Titulo principal com quebra
    title_lines = _wrap_text_lines(d, titulo, FONT_TITLE, 840)
    ty = 760
    for tl in title_lines:
        d.text((W // 2, ty), tl, font=FONT_TITLE, fill=(255, 255, 255, 255), stroke_width=4, stroke_fill=(0, 0, 0, 255), anchor="mm")
        ty += 86

    sub_lines = _wrap_text_lines(d, subtitulo, FONT_SUBTITLE_CARD, 820)
    sy = ty + 70
    for sl in sub_lines:
        d.text((W // 2, sy), sl, font=FONT_SUBTITLE_CARD, fill=(255, 214, 75, 255), anchor="mm")
        sy += 60

    d.line([(240, 1280), (W - 240, 1280)], fill=(235, 195, 85, 120), width=2)
    d.text((W // 2, 1360), rodape, font=_carregar_fonte(32), fill=(220, 225, 235, 255), anchor="mm")

    return cv2.cvtColor(np.array(pil_bg.convert("RGB")), cv2.COLOR_RGB2BGR)


def _blend_roi(frame_bgr: np.ndarray, roi_tuple) -> None:
    """Alpha blend ultra-rapido fixed-point uint16 in-place apenas no retangulo exato."""
    x0, y0, x1, y1, premult, inv_a = roi_tuple
    bg = frame_bgr[y0:y1, x0:x1].astype(np.uint16)
    frame_bgr[y0:y1, x0:x1] = ((bg * inv_a + premult) >> 8).astype(np.uint8)


def _recorte_camera_25d(img_hr: np.ndarray, preset: str, prog: float, frame_idx: int) -> np.ndarray:
    """Aplica zoom/pan/close/shake cinematografico em C++ OpenCV preservando rostos e pes completos."""
    ih, iw = img_hr.shape[:2]  # 2560 x 1440
    scale = 1.02
    fx, fy = 0.50, 0.50
    dx, dy = 0, 0

    if preset == "zoom_in":
        scale = 1.00 + 0.12 * prog
        fx, fy = 0.50, 0.48
    elif preset == "zoom_out":
        scale = 1.10 - 0.10 * prog
        fx, fy = 0.50, 0.50
    elif preset == "pan_left":
        scale = 1.12
        fx = 0.60 - 0.20 * prog
        fy = 0.46
    elif preset == "pan_right":
        scale = 1.12
        fx = 0.40 + 0.20 * prog
        fy = 0.46
    elif preset == "close_left":
        scale = 1.18 + 0.04 * prog
        fx, fy = 0.40, 0.44
    elif preset == "close_right":
        scale = 1.18 + 0.04 * prog
        fx, fy = 0.60, 0.44
    elif preset == "close_center":
        scale = 1.22 + 0.05 * prog
        fx, fy = 0.50, 0.36
    elif preset == "close_bottom":
        scale = 1.00 + 0.04 * prog
        fx, fy = 0.50, 0.54
    elif preset == "shake":
        scale = 1.08
        fx, fy = 0.50, 0.48
        decay = max(0.0, 1.0 - prog * 1.4)
        k_s = iw / 1440.0
        dx = int(math.sin(frame_idx * 1.9) * 18 * k_s * decay)
        dy = int(math.cos(frame_idx * 2.4) * 12 * k_s * decay)

    cw = int(iw / scale)
    ch = int(ih / scale)
    cx = int(fx * iw) + dx
    cy = int(fy * ih) + dy

    x0 = max(0, min(iw - cw, cx - cw // 2))
    y0 = max(0, min(ih - ch, cy - ch // 2))
    crop = img_hr[y0 : y0 + ch, x0 : x0 + cw]
    return cv2.resize(crop, (W, H), interpolation=cv2.INTER_LINEAR)


_SIREN_GRAD_L = ((np.linspace(1.0, 0.0, 360, dtype=np.float32) ** 2)[None, :])
_SIREN_GRAD_R = _SIREN_GRAD_L[:, ::-1]


def _aplicar_atmosfera(frame: np.ndarray, weather: str, global_frame: int, asset_key: str = "") -> None:
    """Aplica chuva dispersa natural (ou restrita ao vidro no carro), poeira dourada e sirene suave."""
    if weather == "rain":
        # No interior do carro, restringir gotas finas apenas a faixa do para-brisa/janelas
        y_min, y_max = (320, 760) if asset_key == "carro" else (0, H)
        span_y = max(1, y_max - y_min)
        n_drops = 24 if asset_key == "carro" else 48
        for r in range(n_drops):
            rx = ((r * 4999 + r * r * 137 + global_frame * 17) % W)
            ry = y_min + ((r * 7919 + global_frame * (32 + (r % 9))) % span_y)
            cv2.line(frame, (rx, ry), (rx - 10, min(y_max, ry + 34)), (175, 195, 220), 1, cv2.LINE_AA)
    elif weather == "gold_dust":
        for p in range(24):
            px = (p * 439 + int(math.sin(global_frame * 0.04 + p) * 35)) % W
            py = (H - ((p * 773 + global_frame * 3) % H))
            cv2.circle(frame, (px, py), (p % 3) + 2, (110, 215, 255), -1, cv2.LINE_AA)
    elif weather == "siren":
        for r in range(44):
            rx = ((r * 5231 + r * r * 113 + global_frame * 15) % W)
            ry = ((r * 8191 + global_frame * (36 + (r % 7))) % H)
            cv2.line(frame, (rx, ry), (rx - 12, ry + 40), (185, 205, 230), 1, cv2.LINE_AA)
        pulse = 85.0 * (0.5 + 0.5 * math.sin(global_frame * 0.45))
        if int(global_frame / 7) % 2 == 0:
            strip = np.broadcast_to((_SIREN_GRAD_L * pulse).astype(np.uint8), (H, 360))
            frame[:, :360, 2] = cv2.add(frame[:, :360, 2], strip)
        else:
            strip = np.broadcast_to((_SIREN_GRAD_R * pulse).astype(np.uint8), (H, 360))
            frame[:, W - 360 :, 0] = cv2.add(frame[:, W - 360 :, 0], strip)


def _desenhar_onda_vocal(frame: np.ndarray, char_key: str, rms_val: float) -> None:
    """Desenha equalizador vocal vivo dentro da borda direita da placa do falante."""
    cfg = VOZES_ELENCO.get(char_key) or VOZES_ELENCO.get("narrador") or next(iter(VOZES_ELENCO.values()))
    if isinstance(cfg, str):
        cfg = {"voice": cfg, "pitch": "+0Hz", "label": char_key.upper(), "color": (56, 189, 248)}
    col_bgr = (cfg["color"][2], cfg["color"][1], cfg["color"][0])
    # Placa fica em x=345..735, y=1510..1560 -> equalizador em x=662..710
    base_x = 662
    mid_y = 1535
    multipliers = [0.4, 0.85, 1.0, 0.75, 0.45]
    for i, m in enumerate(multipliers):
        h = max(3, int(3 + rms_val * 16 * m))
        x = base_x + i * 9
        cv2.rectangle(frame, (x, mid_y - h), (x + 5, mid_y + h), col_bgr, -1)


def produzir_episodio_completo(out_mp4: Path | None = None) -> Path:
    t0 = time.time()
    out_dir = ROOT_DIR / "saida" / "ep01_10min"
    cache_dir = out_dir / "audio_cache"
    out_dir.mkdir(parents=True, exist_ok=True)
    if out_mp4 is None:
        out_mp4 = out_dir / "episodio_01_completo_10min.mp4"

    roteiro = obter_roteiro_ep01()
    print(f"[1/4] Sintetizando {len(roteiro)} falas via edge-tts (cache: {cache_dir})...")
    wav_paths = asyncio.run(sintetizar_todo_audio(roteiro, cache_dir))

    print("[2/4] Montando timeline de audio + trilha dramatica + SFX...")
    outro_sec = 5.0
    final_wav, timeline, total_frames = montar_timeline_audio(roteiro, wav_paths, out_dir, intro_sec=0.0, outro_sec=outro_sec)
    total_sec = total_frames / FPS
    print(f"      Duracao exata do episodio: {total_sec:.2f}s ({total_sec/60:.2f} min) | {total_frames} frames @ {FPS}fps")

    print("[3/4] Carregando 8 assets 2D cartoon e pre-computando overlays...")
    imgs_hr = {}
    # Vinheta pre-calculada nas imagens base HR (custo zero por frame)
    yy_hr, xx_hr = np.ogrid[:2560, :1440]
    dist_hr = np.sqrt(((xx_hr - 720) / 720.0) ** 2 + ((yy_hr - 1280) / 1280.0) ** 2)
    vig_hr = np.clip(1.04 - 0.16 * (dist_hr ** 2), 0.78, 1.0).astype(np.float32)[:, :, None]

    for key, rel in ASSETS.items():
        full_p = ROOT_DIR / rel
        bgr = cv2.imread(str(full_p), cv2.IMREAD_COLOR)
        if bgr is None:
            raise FileNotFoundError(f"Asset nao encontrado: {full_p}")
        hr = cv2.resize(bgr, (1440, 2560), interpolation=cv2.INTER_CUBIC)
        imgs_hr[key] = (hr.astype(np.float32) * vig_hr).astype(np.uint8)

    # Pre-render HUDs e legendas em modo karaokê sincronizado
    hud_cache = {}
    cap_cache = {}
    for item in timeline:
        hk = (item["act"], item["local"], item["char"])
        if hk not in hud_cache:
            hud_cache[hk] = _criar_overlay_hud(item["act"], item["local"], item["char"])
        cap_cache[item["idx"]] = _estruturar_legenda_karaoke(
            text=item["text"],
            speaker_key=item["char"],
            words_timing=item.get("words_timing", []),
            trim_offset_s=item.get("trim_offset_s", 0.0),
            max_chars_per_page=64,
        )

    # Card de encerramento
    outro_card_base = _criar_card_tela("FIM DO EPISÓDIO 01", GANCHO_FINAL, cv2.resize(imgs_hr["confronto"], (W, H)), "DRAMA SHORTS PLAY • INSCREVA-SE")

    print(f"[4/4] Renderizando {total_frames} frames para {out_mp4} via FFmpeg pipe...", flush=True)
    ffmpeg_log = open(out_dir / "ffmpeg_render.log", "wb")
    from robots.hw_accel import qsv_disponivel
    if qsv_disponivel("ffmpeg"):
        v_enc = ["-c:v", "h264_qsv", "-preset", "veryfast", "-b:v", "8M", "-pix_fmt", "nv12"]
    else:
        v_enc = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p"]

    ffmpeg_cmd = [
        "ffmpeg", "-y", "-loglevel", "warning",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-s", f"{W}x{H}", "-pix_fmt", "bgr24", "-r", str(FPS), "-i", "-",
        "-i", str(final_wav),
        *v_enc,
        "-c:a", "aac", "-b:a", "192k", "-shortest",
        str(out_mp4),
    ]
    proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=ffmpeg_log)

    global_frame = 0

    # 2. Renderizar todas as cenas da timeline
    for item in timeline:
        img_hr = imgs_hr[item["asset"]]
        nf = item["n_frames"]
        sf = item["speech_frames"]
        pages_ov = cap_cache[item["idx"]]
        n_pages = len(pages_ov)
        roi_top, roi_spk = hud_cache[(item["act"], item["local"], item["char"])]
        rms_list = item["rms"]

        for f in range(nf):
            prog = f / max(1, nf - 1)
            fr = _recorte_camera_25d(img_hr, item["camera"], prog, f)
            _aplicar_atmosfera(fr, item.get("weather", "none"), global_frame, item["asset"])

            if f < 5:
                cv2.convertScaleAbs(fr, fr, alpha=0.5 + 0.5 * (f / 5.0))

            # HUD no topo e placa do falante (blend uint16 ultra-rapido)
            _blend_roi(fr, roi_top)
            _blend_roi(fr, roi_spk)

            # Equalizador vocal vivo dentro da placa
            rms_v = rms_list[f] if f < len(rms_list) else 0.0
            _desenhar_onda_vocal(fr, item["char"], rms_v)

            # Legenda em modo Karaokê sincronizada frame a frame no tempo exato
            t_frame_s = f / float(FPS)
            pg_idx = min(n_pages - 1, int((f / max(1, sf)) * n_pages))
            pg_info = pages_ov[pg_idx]
            # Determinar a palavra ativa no frame exato
            active_w = -1
            for w_i, pw in enumerate(pg_info["words"]):
                if pw["has_timing"] and (pw["start"] <= t_frame_s <= pw["end"]):
                    active_w = w_i
                    break
            roi_legenda = pg_info["overlays"].get(active_w) or pg_info["overlays"][-1]
            _blend_roi(fr, roi_legenda)

            proc.stdin.write(fr.tobytes())
            global_frame += 1

        if (item["idx"] + 1) % 10 == 0:
            pct = 100.0 * global_frame / max(1, total_frames)
            print(f"      Progresso: {item['idx']+1}/{len(timeline)} cenas ({pct:.1f}%) | {time.time()-t0:.1f}s", flush=True)

    # 3. Outro Card
    outro_frames = max(1, total_frames - global_frame)
    for f in range(outro_frames):
        fr = outro_card_base.copy()
        _aplicar_atmosfera(fr, "gold_dust", global_frame)
        if f < 18:
            cv2.convertScaleAbs(fr, fr, alpha=f / 18.0)
        elif f > outro_frames - 24:
            cv2.convertScaleAbs(fr, fr, alpha=(outro_frames - f) / 24.0)
        proc.stdin.write(fr.tobytes())
        global_frame += 1

    proc.stdin.close()
    rc = proc.wait()
    ffmpeg_log.close()
    if rc != 0:
        err_txt = (out_dir / "ffmpeg_render.log").read_text(errors="ignore")
        raise RuntimeError(f"FFmpeg falhou (code={rc}): {err_txt}")

    print(f"Episodio finalizado em {time.time()-t0:.1f}s -> {out_mp4}")
    return out_mp4


if __name__ == "__main__":
    produzir_episodio_completo()
