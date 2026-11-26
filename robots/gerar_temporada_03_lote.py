"""
Fábrica Automatizada de Renderização e Publicação da Temporada 3:
"A Vingança de Helena | Temporada 3 - Segredos em Paris"
Playlist: PLbBXXUX3xR-w

Melhorias Aplicadas:
- Áudio: Volume turbinado (1.85x), BGM contínua de tensão, SFX Dramatic Boom nos clímax.
- Câmera: Punch-in Zoom nos momentos de maior tensão.
- Novos Cenários: Sacada em Paris noturna (com Torre Eiffel), Jato Executivo e Sala de Diretoria.
- Animações: Piscar biológico, respiração contínua e lip-sync proporcional ao áudio RMS.
"""

import asyncio
import math
import os
from pathlib import Path
import subprocess
import tempfile
import time
import wave
import cv2
import edge_tts
import numpy as np
from PIL import Image

_ROOT = Path(__file__).resolve().parent.parent
import sys
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from robots.renderizador_2d_canonico import (
    W, H,
    desenhar_cenario_cobertura,
    desenhar_cenario_hospital_procedural,
    desenhar_cenario_diretoria,
    desenhar_cenario_cofre,
    desenhar_cenario_paris_noturno,
    desenhar_cenario_jato_luxo,
    desenhar_personagem,
    desenhar_legenda,
    aplicar_punch_in_zoom,
    PALETA_CANONICA
)
from robots.roteiros_temporada_03_completa import ROTEIROS_T03_COMPLETA

FPS = 30

VOZES = {
    "gabriel": "pt-BR-AntonioNeural",
    "helena": "pt-BR-FranciscaNeural",
    "camille": "pt-BR-FranciscaNeural",
    "beatriz": "pt-BR-ThalitaMultilingualNeural",
    "clara": "pt-BR-FranciscaNeural",
    "henrique": "pt-BR-AntonioNeural",
}

def sintetizar_sfx_se_necessario():
    bgm_path = _ROOT / "robots" / "assets_audio_tensao.wav"
    sfx_path = _ROOT / "robots" / "assets_sfx_boom.wav"
    whoosh_path = _ROOT / "robots" / "assets_sfx_whoosh.wav"

    sr = 48000

    # 1. BGM Cinemática Dramática e Tensa (Sub-grave, pulso cardíaco e textura atmosférica)
    if not bgm_path.exists():
        dur = 45.0
        t = np.linspace(0, dur, int(sr * dur), endpoint=False)
        # Camada subgrave profunda (44Hz a 55Hz)
        bass = 0.32 * np.sin(2 * np.pi * 50 * t) * (0.85 + 0.15 * np.sin(2 * np.pi * 0.15 * t))
        # Harmônico tenso menor (Dó menor / Fá sustenido)
        harm1 = 0.14 * np.sin(2 * np.pi * 105 * t)
        harm2 = 0.09 * np.sin(2 * np.pi * 158 * t + np.sin(2 * np.pi * 0.08 * t))
        # Batimento cardíaco binaural compassado de alta imersão
        heart_pulse_L = np.zeros_like(t)
        heart_pulse_R = np.zeros_like(t)
        for beat_time in np.arange(0.4, dur, 1.15):
            idx_start = int(beat_time * sr)
            idx_end = min(len(t), idx_start + int(0.20 * sr))
            t_pulse = np.linspace(0, 1, idx_end - idx_start)
            env = np.sin(np.pi * t_pulse) ** 2
            pulse = 0.38 * np.sin(2 * np.pi * 48 * t_pulse) * env
            heart_pulse_L[idx_start:idx_end] += pulse * 0.95
            heart_pulse_R[idx_start:idx_end] += pulse * 1.05
        # Textura aérea e névoa sônica suave
        noise = np.random.normal(0, 0.04, len(t))
        kernel = np.ones(48) / 48
        air_texture = np.convolve(noise, kernel, mode='same') * 0.25

        bgm_L = bass + harm1 + harm2 + heart_pulse_L + air_texture
        bgm_R = bass + harm1 + harm2 + heart_pulse_R + air_texture
        peak = max(np.max(np.abs(bgm_L)), np.max(np.abs(bgm_R))) + 1e-5
        bgm_L = (bgm_L / peak * 0.36 * 32767).astype(np.int16)
        bgm_R = (bgm_R / peak * 0.36 * 32767).astype(np.int16)
        stereo_data = np.stack([bgm_L, bgm_R], axis=-1)
        with wave.open(str(bgm_path), 'wb') as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(stereo_data.tobytes())

    # 2. SFX Dramatic Sub-Bass Boom (Impacto cinematográfico nos momentos de revelação)
    if not sfx_path.exists():
        dur = 2.4
        t = np.linspace(0, dur, int(sr * dur), endpoint=False)
        decay = np.exp(-3.2 * t)
        freq = 30 + 95 * np.exp(-9.0 * t)
        phase = 2 * np.pi * np.cumsum(freq) / sr
        sub = 0.90 * np.sin(phase) * decay
        punch = 0.40 * np.sin(2 * np.pi * 58 * t) * np.exp(-15.0 * t)
        sfx = np.clip(sub + punch, -1.0, 1.0) * 0.98
        sfx_int16 = (sfx * 32767).astype(np.int16)
        stereo_data = np.stack([sfx_int16, sfx_int16], axis=-1)
        with wave.open(str(sfx_path), 'wb') as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(stereo_data.tobytes())

    # 3. SFX Whoosh / Riser de Transição de Câmera (Para transições dramáticas de Zoom)
    if not whoosh_path.exists():
        dur = 0.8
        t = np.linspace(0, dur, int(sr * dur), endpoint=False)
        env = np.sin(np.pi * (t / dur)) ** 3
        freq = 120 + 750 * (t / dur) ** 2
        phase = 2 * np.pi * np.cumsum(freq) / sr
        whoosh_noise = np.random.normal(0, 0.25, len(t))
        whoosh = (0.5 * np.sin(phase) + 0.5 * whoosh_noise) * env
        whoosh = np.clip(whoosh, -1.0, 1.0) * 0.75
        w_int16 = (whoosh * 32767).astype(np.int16)
        stereo_data = np.stack([w_int16, w_int16], axis=-1)
        with wave.open(str(whoosh_path), 'wb') as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(stereo_data.tobytes())

async def sintetizar_fala(texto: str, voz: str, out_wav: Path):
    temp_mp3 = out_wav.with_suffix(".mp3")
    comm = edge_tts.Communicate(texto, voz, rate="+4%")
    await comm.save(str(temp_mp3))
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", str(temp_mp3),
        "-ar", "48000", "-ac", "1",
        str(out_wav)
    ]
    subprocess.run(cmd, check=True)
    if temp_mp3.exists():
        temp_mp3.unlink()

def extrair_rms_e_duracao(wav_path: Path):
    with wave.open(str(wav_path), "rb") as wf:
        n_channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        framerate = wf.getframerate()
        n_frames = wf.getnframes()
        raw_data = wf.readframes(n_frames)

    dtype = np.int16 if sampwidth == 2 else np.int32
    samples = np.frombuffer(raw_data, dtype=dtype).astype(np.float32)
    if n_channels > 1:
        samples = samples.reshape(-1, n_channels).mean(axis=1)

    dur_sec = n_frames / framerate
    total_video_frames = max(1, int(math.ceil(dur_sec * FPS)))
    samples_per_vframe = int(framerate / FPS)

    rms_per_frame = []
    for f in range(total_video_frames):
        start = f * samples_per_vframe
        end = min(len(samples), (f + 1) * samples_per_vframe)
        if start >= len(samples):
            rms_per_frame.append(0.0)
        else:
            chunk = samples[start:end]
            val = np.sqrt(np.mean(chunk ** 2)) if len(chunk) > 0 else 0.0
            rms_per_frame.append(val)

    max_val = max(rms_per_frame) if (len(rms_per_frame) > 0 and max(rms_per_frame) > 0) else 1.0
    norm_rms = [min(1.0, (v / max_val) * 1.5) for v in rms_per_frame]
    return norm_rms, dur_sec

def renderizar_episodio_t03(ep_num: int, ep_data: dict, out_mp4: str):
    t0 = time.time()
    out_path = Path(out_mp4)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    proc = None

    work_dir = tempfile.mkdtemp(prefix=f"t03_ep{ep_num:02d}_")
    try:
        work = Path(work_dir)
        cenas_info = []

        print(f"\n=======================================================", flush=True)
        print(f"🎬 [T03 EP {ep_num:02d}] {ep_data['titulo_display']}", flush=True)
        print(f"=======================================================", flush=True)

        for idx, cena in enumerate(ep_data["cenas"]):
            c_char = cena["char"]
            c_voz = VOZES.get(c_char, "pt-BR-FranciscaNeural")
            c_wav = work / f"cena_{idx:02d}.wav"
            asyncio.run(sintetizar_fala(cena["texto_fala"], c_voz, c_wav))
            rms_list, dur = extrair_rms_e_duracao(c_wav)

            pausa_frames = int(cena["pausa_pos"] * FPS)
            cenas_info.append({
                "cena": cena,
                "wav": c_wav,
                "rms": rms_list + [0.0] * pausa_frames,
                "n_frames": len(rms_list) + pausa_frames,
                "dur": dur + cena["pausa_pos"]
            })

        # Ajuste de cadência para cravar EXATAMENTE 60.0 segundos (1800 frames @ 30 FPS)
        TARGET_FRAMES = 1800
        total_raw_frames = sum(c["n_frames"] for c in cenas_info)

        if total_raw_frames != TARGET_FRAMES and len(cenas_info) > 0:
            diff = TARGET_FRAMES - total_raw_frames
            # Distribui a diferença proporcionalmente nas pausas finais de cada cena
            per_cena = diff // len(cenas_info)
            sobra = diff % len(cenas_info)

            for i, c in enumerate(cenas_info):
                extra = per_cena + (sobra if i == len(cenas_info) - 1 else 0)
                if extra > 0:
                    c["rms"].extend([0.0] * extra)
                    c["n_frames"] += extra
                elif extra < 0:
                    # Remove excesso de pausa mantendo fala
                    corte = min(abs(extra), max(0, c["n_frames"] - 30))
                    c["rms"] = c["rms"][:c["n_frames"] - corte]
                    c["n_frames"] -= corte

        # Garante exatamente 1800 frames no somatório final
        cur_total = sum(c["n_frames"] for c in cenas_info)
        if cur_total != TARGET_FRAMES:
            ajuste_final = TARGET_FRAMES - cur_total
            if ajuste_final > 0:
                cenas_info[-1]["rms"].extend([0.0] * ajuste_final)
                cenas_info[-1]["n_frames"] += ajuste_final
            elif ajuste_final < 0:
                cenas_info[-1]["rms"] = cenas_info[-1]["rms"][:cenas_info[-1]["n_frames"] + ajuste_final]
                cenas_info[-1]["n_frames"] += ajuste_final

        total_frames = sum(c["n_frames"] for c in cenas_info)
        print(f"[{ep_num:02d}] ⏱️ Duração cravada: {total_frames} frames ({total_frames/FPS:.2f}s cravados)", flush=True)

        concat_list = work / "concat_audio.txt"
        with open(concat_list, "w", encoding="utf-8") as f:
            for c in cenas_info:
                f.write(f"file '{c['wav'].name}'\n")

        voice_concat = work / "voice_concat.wav"
        subprocess.run([
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "concat", "-safe", "0",
            "-i", str(concat_list),
            "-c", "copy",
            str(voice_concat)
        ], check=True)

        final_audio = work / "audio_final_boosted.wav"
        bgm_path = _ROOT / "robots" / "assets_audio_tensao.wav"
        sfx_path = _ROOT / "robots" / "assets_sfx_boom.wav"
        whoosh_path = _ROOT / "robots" / "assets_sfx_whoosh.wav"

        # Detecta momento exato em ms onde ocorre a transição de punch-in zoom ou clímax
        tempo_zoom_ms = 7000
        cur_t = 0.0
        for c in cenas_info:
            if c["cena"].get("zoom", 1.0) > 1.01:
                tempo_zoom_ms = int(cur_t * 1000)
                break
            cur_t += (c["n_frames"] / FPS)

        # Mixagem broadcast estéreo com duração cravada exatamente em 60.00 segundos (-t 60.0)
        if bgm_path.exists() and sfx_path.exists() and whoosh_path.exists():
            subprocess.run([
                "ffmpeg", "-y", "-loglevel", "error",
                "-i", str(voice_concat),
                "-stream_loop", "-1", "-i", str(bgm_path),
                "-i", str(sfx_path),
                "-i", str(whoosh_path),
                "-filter_complex",
                "[0:a]volume=1.90,equalizer=f=300:t=q:w=1:g=2,equalizer=f=3200:t=q:w=1:g=3,apad=pad_dur=20[a_voice];"
                "[1:a]volume=0.20[a_bgm];"
                f"[2:a]adelay={tempo_zoom_ms}|{tempo_zoom_ms},volume=0.90[sfx_boom];"
                f"[3:a]adelay={max(0, tempo_zoom_ms - 300)}|{max(0, tempo_zoom_ms - 300)},volume=0.65[sfx_whoosh];"
                "[a_bgm][sfx_boom]amix=inputs=2:duration=first[a_amb1];"
                "[a_amb1][sfx_whoosh]amix=inputs=2:duration=first[a_ambience];"
                "[a_voice][a_ambience]amix=inputs=2:duration=first:dropout_transition=2,loudnorm=I=-14:LRA=7:TP=-1.0[a_out]",
                "-map", "[a_out]",
                "-t", "60.0",
                "-ar", "48000", "-ac", "2",
                str(final_audio)
            ], check=True)
        else:
            subprocess.run([
                "ffmpeg", "-y", "-loglevel", "error",
                "-i", str(voice_concat),
                "-af", "volume=1.90,apad=pad_dur=20,loudnorm=I=-14:LRA=7:TP=-1.0",
                "-t", "60.0",
                "-ar", "48000", "-ac", "2",
                str(final_audio)
            ], check=True)

        total_frames = sum(c["n_frames"] for c in cenas_info)
        print(f"[{ep_num:02d}] Renderizando {total_frames} frames ({total_frames/FPS:.1f}s)...", flush=True)

        ffmpeg_cmd = [
            "ffmpeg", "-y", "-loglevel", "warning",
            "-f", "rawvideo", "-vcodec", "rawvideo",
            "-s", f"{W}x{H}", "-pix_fmt", "bgr24", "-r", str(FPS),
            "-i", "-",
            "-i", str(final_audio),
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "19",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k",
            str(out_path)
        ]

        proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)
        global_f = 0

        for c_data in cenas_info:
            c = c_data["cena"]
            rms_list = c_data["rms"]
            n_frames = c_data["n_frames"]
            char_id = c["char"]
            texto_legenda = c["legenda"]
            destaque = c["destaque"]
            emocao = c["emocao"]
            pos_x = c["pos_x"]
            cenario_tipo = c.get("cenario", "paris")
            zoom_cena = c.get("zoom", 1.0)

            for f_idx in range(n_frames):
                if global_f >= 1800:
                    break

                if cenario_tipo == "paris":
                    bg = desenhar_cenario_paris_noturno(frame_idx=global_f)
                elif cenario_tipo == "jato":
                    bg = desenhar_cenario_jato_luxo(frame_idx=global_f)
                elif cenario_tipo == "diretoria":
                    bg = desenhar_cenario_diretoria(frame_idx=global_f)
                elif cenario_tipo == "cofre":
                    bg = desenhar_cenario_cofre(frame_idx=global_f)
                elif cenario_tipo == "hospital":
                    bg = desenhar_cenario_hospital_procedural(frame_idx=global_f)
                else:
                    bg = desenhar_cenario_cobertura(frame_idx=global_f)

                # Micro-animação biológica e emocional
                mouth_open = rms_list[f_idx] if f_idx < len(rms_list) else 0.0
                pisca_agora = ((global_f % 85) < 3)
                respira = math.sin(global_f * 0.08) * 3.5

                # Inclinação sutil e humana da cabeça (leve balanço com base na intensidade da fala)
                inclinacao_cabeca = math.sin(global_f * 0.06) * 1.5 + (mouth_open * 1.2 if (global_f % 60 < 30) else -mouth_open * 1.2)

                pers = desenhar_personagem(
                    char_id=char_id,
                    abertura_boca=mouth_open,
                    emocao=emocao,
                    pos_x=pos_x,
                    pos_y=1540,
                    piscar=pisca_agora,
                    respira_offset=respira,
                    inclinacao_deg=inclinacao_cabeca
                )

                frame_pil = Image.alpha_composite(bg.convert("RGBA"), pers)

                # Camera Shake e Flare Anamórfico nos primeiros 6 frames de um Punch-In Zoom
                shake_x, shake_y = 0, 0
                has_flare = False
                if zoom_cena > 1.01 and f_idx < 6:
                    decay = (6 - f_idx) / 6.0
                    shake_x = int((math.sin(f_idx * 2.8) * 9) * decay)
                    shake_y = int((math.cos(f_idx * 3.2) * 7) * decay)
                    has_flare = (f_idx < 3)

                if zoom_cena > 1.01:
                    frame_pil = aplicar_punch_in_zoom(
                        frame_pil,
                        zoom_factor=zoom_cena,
                        shake_x=shake_x,
                        shake_y=shake_y,
                        anamorphic_flare=has_flare
                    )

                desenhar_legenda(frame_pil, texto_legenda, destaque)

                frame_bgr = cv2.cvtColor(np.array(frame_pil.convert("RGB")), cv2.COLOR_RGB2BGR)
                try:
                    proc.stdin.write(frame_bgr.tobytes())
                except (BrokenPipeError, OSError):
                    break
                global_f += 1

            if global_f >= 1800:
                break

        # Garante exatos 1800 frames gravados
        while global_f < 1800:
            try:
                proc.stdin.write(frame_bgr.tobytes())
            except (BrokenPipeError, OSError):
                break
            global_f += 1

        try:
            proc.stdin.close()
        except Exception:
            pass
        proc.wait()
        proc = None
        print(f"[{ep_num:02d}] ✅ Concluído com sucesso em {time.time() - t0:.1f}s!", flush=True)

    finally:
        if proc is not None:
            try:
                proc.kill()
            except Exception:
                pass
        import shutil
        shutil.rmtree(work_dir, ignore_errors=True)

def renderizar_temporada_03_completa():
    sintetizar_sfx_se_necessario()
    print("Iniciando geração em lote da Temporada 3 (Episódios 01 ao 10)...", flush=True)
    out_dir = _ROOT / "saida" / "temporada_03_animada"
    out_dir.mkdir(parents=True, exist_ok=True)

    for ep_num in range(1, 11):
        ep_data = ROTEIROS_T03_COMPLETA.get(ep_num)
        if not ep_data:
            continue
        out_mp4 = str(out_dir / f"novela_t03_ep{ep_num:02d}.mp4")
        renderizar_episodio_t03(ep_num, ep_data, out_mp4)

    print("\n🎉 TEMPORADA 3 COMPLETA RENDERIZADA COM SUCESSO!", flush=True)

if __name__ == "__main__":
    renderizar_temporada_03_completa()
