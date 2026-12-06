#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Backend de narração local Kokoro-82M (100% offline, sem API, sem chave).

O Kokoro é APENAS um sintetizador de voz local: recebe o texto já gerado pelos
agentes determinísticos do projeto e devolve o áudio + marcas de palavra. Ele não
decide conteúdo, não chama nenhuma API e não usa nenhuma chave — por isso pode
ser usado aqui sem violar a regra do projeto (nada de IA/API na decisão).

Seleção: variável de ambiente VIDEO_MAKER_TTS=kokoro (o padrão continua sendo
o Edge-TTS; o Edge-TTS NÃO foi removido — ele continua existindo para o
notebook, onde a rede dele funciona).

Instalação (ambiente próprio, separado do venv antigo):
    python3 -m venv ~/.venv-kokoro
    ~/.venv-kokoro/bin/pip install torch --index-url https://download.pytorch.org/whl/cpu
    ~/.venv-kokoro/bin/pip install kokoro
    sudo apt-get install -y espeak-ng        # fonemização dos idiomas não-ingleses
    ~/.venv-kokoro/bin/pip install -r requirements.txt   # deps do projeto (edge-tts, cv2, ...)
Na primeira execução o modelo Kokoro-82M (~310 MB) é baixado do Hugging Face
(hexgrad/Kokoro-82M) e guardado em cache; depois disso a narração é 100% offline.

Vozes (Kokoro v1.0): pt-BR = pf_dora (fem.), pm_alex / pm_santa (masc.);
en-US = af_heart / af_bella / af_nicole / af_sarah / af_sky (fem.),
am_adam / am_michael (masc.). O mapa abaixo traduz os nomes de voz do
Edge-TTS usados pelo projeto para as vozes equivalentes do Kokoro.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import threading
import wave
from pathlib import Path

# Edge-TTS (usado pelo projeto) -> Kokoro (voz equivalente, mesmo gênero/idioma).
_MAPA_VOZ_KOKORO: dict[str, str] = {
    # pt-BR masculinas
    "pt-BR-AntonioNeural": "pm_alex",
    "pt-BR-FabioNeural": "pm_santa",
    "pt-BR-HumbertoNeural": "pm_alex",
    "pt-BR-JulioNeural": "pm_santa",
    "pt-BR-DonatoNeural": "pm_alex",
    "pt-BR-NicolauNeural": "pm_santa",
    # pt-BR femininas
    "pt-BR-FranciscaNeural": "pf_dora",
    "pt-BR-ThalitaNeural": "pf_dora",
    "pt-BR-BrendaNeural": "pf_dora",
    "pt-BR-GiovannaNeural": "pf_dora",
    "pt-BR-LeilaNeural": "pf_dora",
    "pt-BR-ManuelaNeural": "pf_dora",
    "pt-BR-LeticiaNeural": "pf_dora",
    # en-US masculinas
    "en-US-ChristopherNeural": "am_michael",
    "en-US-GuyNeural": "am_adam",
    "en-US-EricNeural": "am_michael",
    "en-US-RogerNeural": "am_adam",
    "en-US-SteffanNeural": "am_michael",
    # en-US femininas
    "en-US-AriaNeural": "af_heart",
    "en-US-JennyNeural": "af_bella",
    "en-US-MichelleNeural": "af_nicole",
    "en-US-EmmaNeural": "af_sky",
    "en-US-AnaNeural": "af_sarah",
    # es-ES / es-MX
    "es-MX-JorgeNeural": "em_alex",
    "es-ES-AlvaroNeural": "em_alex",
    "es-AR-TomasNeural": "em_santa",
    "es-MX-DaliaNeural": "ef_dora",
    "es-ES-ElviraNeural": "ef_dora",
    "es-CO-SalomeNeural": "ef_dora",
    "es-MX-MarinaNeural": "ef_dora",
    # fr-FR
    "fr-FR-HenriNeural": "ff_siwis",
    "fr-FR-AlainNeural": "ff_siwis",
    "fr-FR-JeromeNeural": "ff_siwis",
    "fr-FR-DeniseNeural": "ff_siwis",
    "fr-FR-EloiseNeural": "ff_siwis",
    "fr-FR-BrigitteNeural": "ff_siwis",
}

# idioma (pt/en/es/fr/it) -> (voz Kokoro padrão, código de idioma do Kokoro)
_FALLBACK_IDIOMA: dict[str, tuple[str, str]] = {
    "pt": ("pm_alex", "p"),
    "en": ("am_michael", "a"),
    "es": ("em_alex", "e"),
    "fr": ("ff_siwis", "f"),
    "it": ("im_nicola", "i"),
}

# prefixo da voz Kokoro -> código de idioma do Kokoro
_PREFIXO_IDIOMA: dict[str, str] = {
    "pf": "p", "pm": "p",
    "af": "a", "am": "a",
    "bf": "b", "bm": "b",
    "ef": "e", "em": "e",
    "ff": "f",
    "if": "i", "im": "i",
    "hf": "h", "hm": "h",
    "jf": "j", "jm": "j",
    "zf": "z", "zm": "z",
}

_TAXA_AMOSTRAGEM = 24000  # Kokoro gera áudio mono a 24 kHz
_LOCK = threading.RLock()
_PIPELINES: dict[str, object] = {}
_MODELO = None


def voz_kokoro_para(voz_edge: str = "", lang: str = "") -> tuple[str, str]:
    """Traduz uma voz do Edge-TTS (ou do idioma) para (voz Kokoro, código de idioma).

    Aceita também um nome de voz Kokoro direto (ex.: 'pm_alex') e devolve ele mesmo.
    Idiomas sem voz no Kokoro v1.0 (ex.: alemão) levantam ValueError.
    """
    v = (voz_edge or "").strip()
    if v in _MAPA_VOZ_KOKORO:
        kv = _MAPA_VOZ_KOKORO[v]
        return kv, _PREFIXO_IDIOMA[kv[:2]]
    if re.match(r"^[a-z]{2}_[a-z]+$", v) and v[:2] in _PREFIXO_IDIOMA:
        return v, _PREFIXO_IDIOMA[v[:2]]
    base = (lang or "").strip().lower().replace("_", "-").split("-")[0]
    if base in _FALLBACK_IDIOMA:
        return _FALLBACK_IDIOMA[base]
    raise ValueError(f"Kokoro sem voz para idioma/voz '{voz_edge}' (lang='{lang}')")


def _rate_para_speed(rate: str = "+5%") -> float:
    """Converte o rate do Edge-TTS ('+5%') em velocidade do Kokoro (1.05)."""
    m = re.match(r"\s*([+-]?\d+(?:\.\d+)?)\s*%\s*$", str(rate or "+5%"))
    pct = float(m.group(1)) if m else 5.0
    return max(0.5, min(2.0, 1.0 + pct / 100.0))


def _obter_pipeline(lang_code: str):
    """Devolve o KPipeline do idioma, criando-o (e o modelo, uma única vez) se preciso."""
    import torch
    from kokoro import KModel, KPipeline

    global _MODELO
    with _LOCK:
        if lang_code in _PIPELINES:
            return _PIPELINES[lang_code]
        torch.set_num_threads(max(1, min(2, os.cpu_count() or 1)))
        if _MODELO is None:
            # Baixa o modelo Kokoro-82M (~310 MB) na primeira vez; depois é só cache local.
            _MODELO = KModel(repo_id="hexgrad/Kokoro-82M").to("cpu").eval()
        pipe = KPipeline(lang_code=lang_code, model=_MODELO)
        _PIPELINES[lang_code] = pipe
        return pipe


def _escrever_wav_16bits(caminho: Path, audio, sr: int = _TAXA_AMOSTRAGEM) -> None:
    import numpy as np

    pcm = (np.clip(np.asarray(audio, dtype=np.float32), -1.0, 1.0) * 32767).astype(np.int16)
    with wave.open(str(caminho), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def _ffmpeg_exe(ffmpeg_exe: str | None = None) -> str:
    if ffmpeg_exe:
        return ffmpeg_exe
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        pass
    return shutil.which("ffmpeg") or "ffmpeg"


def sintetizar_kokoro(
    texto: str,
    voz_edge: str,
    out_mp3,
    rate: str = "+5%",
    pitch: str = "+0Hz",
    lang: str = "",
    ffmpeg_exe: str | None = None,
) -> list[dict]:
    """Sintetiza o texto com o Kokoro e grava o MP3; devolve as marcas de palavra.

    Mesmo contrato de `_save_edge_tts_with_boundaries` / `shorts_regras._tts`:
    grava o áudio em `out_mp3` e retorna [{"text", "start", "duration"}] em segundos.
    O Kokoro não tem controle de pitch (o parâmetro é aceito e ignorado).
    Em inglês as marcas vêm dos timestamps reais do modelo; em português (o
    pipeline do Kokoro não devolve timestamps) elas são estimadas pelo tamanho
    das palavras dentro de cada trecho — o `build_word_timings` do projeto já
    interpola os intervalos que faltam.
    """
    import numpy as np

    texto = (texto or "").strip()
    if not texto:
        raise ValueError("texto vazio para Kokoro")
    voz_k, lang_code = voz_kokoro_para(voz_edge, lang)
    speed = _rate_para_speed(rate)
    out_mp3 = Path(out_mp3)

    with _LOCK:
        pipe = _obter_pipeline(lang_code)
        audios: list = []
        marcas: list[dict] = []
        offset = 0.0
        for res in pipe(texto, voice=voz_k, speed=speed):
            audio = getattr(res, "audio", None)
            if audio is None:
                continue
            arr = np.asarray(audio.detach().cpu().numpy(), dtype=np.float32).ravel()
            if arr.size == 0:
                continue
            dur = len(arr) / float(_TAXA_AMOSTRAGEM)
            audios.append(arr)
            tokens = getattr(res, "tokens", None)
            if tokens:
                for t in tokens:
                    txt = getattr(t, "text", "") or ""
                    st = getattr(t, "start_ts", None)
                    en = getattr(t, "end_ts", None)
                    if not txt.strip() or st is None or en is None:
                        continue
                    marcas.append({
                        "text": txt,
                        "start": round(offset + float(st), 4),
                        "duration": round(max(0.05, float(en) - float(st)), 4),
                    })
            else:
                # Sem timestamps do modelo: distribui as palavras do trecho
                # proporcionalmente ao tamanho de cada uma.
                palavras = [w for w in re.split(r"\s+", (res.graphemes or "").strip()) if w]
                total = sum(len(w) for w in palavras) or 1
                cur = offset
                for w in palavras:
                    wd = max(0.05, dur * len(w) / total)
                    marcas.append({"text": w, "start": round(cur, 4), "duration": round(wd, 4)})
                    cur += wd
            offset += dur

    if not audios:
        raise RuntimeError("Kokoro não gerou áudio para o texto")
    audio_total = np.concatenate(audios)

    tmp_wav = out_mp3.with_suffix(".kokoro.wav")
    try:
        _escrever_wav_16bits(tmp_wav, audio_total)
        ff = _ffmpeg_exe(ffmpeg_exe)
        r = subprocess.run(
            [ff, "-y", "-loglevel", "error", "-i", str(tmp_wav),
             "-c:a", "libmp3lame", "-q:a", "2", "-ar", "24000", "-ac", "1", str(out_mp3)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60,
        )
        if r.returncode != 0 or not out_mp3.exists() or out_mp3.stat().st_size <= 2500:
            raise RuntimeError("falha ao converter o áudio Kokoro para MP3")
    finally:
        tmp_wav.unlink(missing_ok=True)
    return marcas
