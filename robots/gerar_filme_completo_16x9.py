"""
Gerador do Filme Completo em 16:9 Full HD (1920x1080) — "A Vingança de Helena: O Filme Completo (Temporadas 1 a 4)"
Unifica todas as temporadas em um único longa-metragem horizontal com:
- Personagens de corpo inteiro (cabeça, orelhas, cabelo, braços, mãos, pernas, pés, gêmeos no colo)
- Múltiplos ângulos de câmera (3ª pessoa mostrando empresa/prédios/mesas/cadeiras + 2 personagens, dois planos, close-up)
- Legendas Karaokê na zona segura inferior (y=950)
- Áudio 48kHz Stereo com BGM contínua, Whoosh e Dramatic Boom
- Aceleração 100% Hardware (Intel Quick Sync QSV + AsyncPipeFeeder)
"""

import asyncio
import math
import os
from pathlib import Path
import subprocess
import tempfile
import time
import cv2
import numpy as np
from PIL import Image

_ROOT = Path(__file__).resolve().parent.parent
import sys
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import edge_tts
from robots import hw_accel
from robots.motion_editorial import _ease_out_cubic
from robots.renderizador_filme_16x9 import (
    W16, H16,
    desenhar_personagem_completo,
    desenhar_ambiente_16x9,
    desenhar_legenda_karaoke_16x9,
    desenhar_cartao_ato,
)
from robots.gerar_temporada_03_lote import sintetizar_sfx_se_necessario, extrair_rms_e_duracao
from robots.roteiros_temporadas_1_2 import obter_temporada_1, obter_temporada_2
from robots.roteiros_temporada_03_completa import ROTEIROS_T03_COMPLETA
from robots.roteiros_temporada_04_completa import ROTEIROS_T04_COMPLETA

FPS = 30

VOZES_UNICAS = {
    "helena": ("pt-BR-FranciscaNeural", "+0Hz", "+0%"),
    "camille": ("pt-PT-RaquelNeural", "+2Hz", "+3%"),
    "clara": ("pt-BR-ThalitaMultilingualNeural", "+8Hz", "+5%"),
    "beatriz": ("pt-ThalitaMultilingualNeural".replace("pt-", "pt-BR-"), "-10Hz", "-3%"),
    "gabriel": ("pt-BR-AntonioNeural", "+4Hz", "+4%"),
    "ricardo": ("pt-BR-AntonioNeural", "-10Hz", "-4%"),
    "henrique": ("pt-PT-DuarteNeural", "-4Hz", "+0%"),
    "kenji": ("pt-BR-AntonioNeural", "-16Hz", "-5%"),
}


async def sintetizar_fala_unica(texto: str, char_id: str, out_wav: Path):
    voz, pitch, rate = VOZES_UNICAS.get(char_id, ("pt-BR-FranciscaNeural", "+0Hz", "+0%"))
    temp_mp3 = out_wav.with_suffix(".mp3")
    try:
        comm = edge_tts.Communicate(texto, voz, pitch=pitch, rate=rate)
        await comm.save(str(temp_mp3))
    except Exception:
        try:
            comm = edge_tts.Communicate(texto, voz)
            await comm.save(str(temp_mp3))
        except Exception:
            voz_fb = "pt-BR-AntonioNeural" if char_id in ("gabriel", "ricardo", "henri", "henrique", "kenji") else "pt-BR-FranciscaNeural"
            comm = edge_tts.Communicate(texto, voz_fb)
            await comm.save(str(temp_mp3))
    creation = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(temp_mp3), "-ar", "48000", "-ac", "2", str(out_wav)],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, creationflags=creation,
    )
    temp_mp3.unlink(missing_ok=True)


def coletar_cenas_filme_completo() -> list[dict]:
    """Coleta e organiza todas as cenas das 4 temporadas em ordem cronológica, fechando todas as lacunas."""
    cenas_filme = [
        # Prólogo Flashback: Ricardo (Pai Fundador)
        {
            "tipo": "cena", "char": "ricardo", "parceiro": "helena", "cenario": "cofre",
            "emocao": "neutro", "angulo": "dois_planos",
            "texto_fala": "Helena, minha filha... Se algo acontecer comigo, esta chave abre o cofre central da nossa família. Nunca confie cegamente em quem sorri ao seu lado na diretoria!",
        },
    ]
    atos = [
        ("ATO I: A TRAIÇÃO", "Temporada 1 — O Golpe na Cobertura", obter_temporada_1()),
        ("ATO II: A RECONQUISTA", "Temporada 2 — O Retorno do Fundador", obter_temporada_2()),
        ("ATO III: SEGREDOS EM PARIS", "Temporada 3 — O Encontro das Gêmeas", ROTEIROS_T03_COMPLETA),
        ("ATO IV: GUERRA EM TÓQUIO", "Temporada 4 — O Desfecho Final", ROTEIROS_T04_COMPLETA),
    ]
    angulos = ["terceira_pessoa", "dois_planos", "closeup"]

    for ato_idx, (ato_tit, ato_sub, dados_temp) in enumerate(atos):
        eps = dados_temp.values() if isinstance(dados_temp, dict) else dados_temp
        for ep_idx, ep in enumerate(eps):
            for c_idx, c in enumerate(ep.get("cenas", [])):
                c_copia = dict(c)
                c_copia["tipo"] = "cena"
                c_copia["angulo"] = angulos[(ep_idx + c_idx) % len(angulos)]
                char_main = c_copia.get("char", "helena")
                parceiro = "camille" if char_main == "helena" else "helena"
                if char_main == "gabriel":
                    parceiro = "beatriz"
                elif char_main == "kenji":
                    parceiro = "helena"
                c_copia["parceiro"] = parceiro
                cenas_filme.append(c_copia)
        # Ponte de ação entre Temporada 1 e Temporada 2: Carro em movimento + Batida/Atentado
        if ato_idx == 0:
            cenas_filme.extend([
                {
                    "tipo": "cena", "char": "helena", "parceiro": "gabriel", "cenario": "carro_movimento",
                    "emocao": "choque", "angulo": "closeup",
                    "texto_fala": "Estou dirigindo na chuva tentando escapar... Tem um carro preto colado na minha traseira! Eles estão tentando me tirar da pista!",
                },
                {
                    "tipo": "cena", "char": "gabriel", "parceiro": "beatriz", "cenario": "batida_carro",
                    "emocao": "raiva", "angulo": "dois_planos",
                    "texto_fala": "O carro dela bateu na mureta! Ninguém sobrevive a um impacto desses. Agora o império é totalmente nosso!",
                },
            ])
    return cenas_filme


def gerar_filme_completo():
    hw_accel.configurar_hardware_notebook()
    print(f"🖥️ {hw_accel.resumo_telemetria_hardware()}", flush=True)
    sintetizar_sfx_se_necessario()

    out_dir = _ROOT / "saida" / "filme_completo_16x9"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_mp4 = str(out_dir / "a_vinganca_de_helena_filme_completo.mp4")

    cenas = coletar_cenas_filme_completo()
    print(f"🎬 Total de blocos no Filme Completo (T1 a T4): {len(cenas)}", flush=True)

    work_dir = Path(tempfile.mkdtemp(prefix="filme_helena_16x9_"))
    t0 = time.time()
    proc = None
    try:
        # 1. Gerar áudios TTS de todas as cenas faladas
        timeline = []
        tempo_total = 0.0
        for idx, item in enumerate(cenas):
            if item["tipo"] == "cartao_ato":
                dur = item["duracao"]
                timeline.append({"item": item, "dur": dur, "start": tempo_total, "wav": None, "rms": []})
                tempo_total += dur
            else:
                wav_p = work_dir / f"fala_{idx:04d}.wav"
                asyncio.run(sintetizar_fala_unica(item["texto_fala"], item.get("char", "helena"), wav_p))
                rms_list, dur = extrair_rms_e_duracao(wav_p)
                dur_tot = dur + 0.05
                timeline.append({"item": item, "dur": dur_tot, "start": tempo_total, "wav": str(wav_p), "rms": rms_list})
                tempo_total += dur_tot

        print(f"⏱️ Duração total do Filme Completo: {tempo_total / 60:.1f} minutos ({tempo_total:.1f}s)", flush=True)

        # 2. Mixagem de Áudio Master em blocos (BGM + Vozes + SFX)
        master_wav = str(work_dir / "filme_master.wav")
        bgm_path = str(_ROOT / "robots" / "assets_audio_tensao.wav")
        sfx_whoosh = str(_ROOT / "robots" / "assets_sfx_whoosh.wav")

        # Concatena falas com pequenos gaps via ffmpeg concat para evitar limite de inputs
        concat_txt = work_dir / "concat_falas.txt"
        sil_25 = work_dir / "sil_25.wav"
        sil_05 = work_dir / "sil_05.wav"
        creation = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", "2.5", str(sil_25)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, creationflags=creation)
        subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", "0.05", str(sil_05)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, creationflags=creation)

        with open(concat_txt, "w", encoding="utf-8") as cf:
            for t_item in timeline:
                if t_item["wav"] is None:
                    cf.write(f"file '{sil_25.as_posix()}'\n")
                else:
                    cf.write(f"file '{Path(t_item['wav']).as_posix()}'\n")
                    cf.write(f"file '{sil_05.as_posix()}'\n")

        falas_concat = str(work_dir / "falas_concat.wav")
        subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-ar", "48000", "-ac", "2", falas_concat], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, creationflags=creation)

        # Mixa falas + BGM contínua
        subprocess.run([
            "ffmpeg", "-y", "-i", falas_concat, "-i", bgm_path,
            "-filter_complex", f"[1:a]aloop=loop=-1:size=2400000,atrim=0:{tempo_total:.3f},volume=0.18[bgm];[0:a]volume=1.85[voz];[voz][bgm]amix=inputs=2:duration=first:normalize=0,acompressor=threshold=-14dB:ratio=3,alimiter=limit=0.95[aout]",
            "-map", "[aout]", "-t", f"{tempo_total:.3f}", "-ar", "48000", "-ac", "2", master_wav
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, creationflags=creation)

        # 3. Renderização Visual 1920x1080 @ 30fps via QSV GPU + AsyncPipeFeeder
        enc_args = hw_accel.args_encoder_rapido("ffmpeg")
        cmd_video = [
            "ffmpeg", "-y",
            "-f", "rawvideo", "-vcodec", "rawvideo",
            "-s", f"{W16}x{H16}", "-pix_fmt", "bgr24", "-r", str(FPS),
            "-i", "-", "-i", master_wav,
            *enc_args, "-movflags", "+faststart",
            "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
            "-t", f"{tempo_total:.3f}",
            out_mp4
        ]
        proc = subprocess.Popen(cmd_video, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=creation)
        feeder = hw_accel.AsyncPipeFeeder(proc.stdin, max_queue=16)

        global_f = 0
        prev_bgr = None
        for idx, t_item in enumerate(timeline):
            item = t_item["item"]
            n_f = max(1, int(round(t_item["dur"] * FPS)))

            if item["tipo"] == "cartao_ato":
                card_pil = desenhar_cartao_ato(item["titulo_ato"], item["subtitulo"])
                card_bgr = cv2.cvtColor(np.array(card_pil), cv2.COLOR_RGB2BGR)
                for _ in range(n_f):
                    feeder.write(card_bgr.tobytes())
                    global_f += 1
                prev_bgr = card_bgr
                continue

            cenario = item.get("cenario", "cobertura")
            char_id = item.get("char", "helena")
            parceiro = item.get("parceiro", "camille")
            emocao = item.get("emocao", "neutro")
            angulo = item.get("angulo", "terceira_pessoa")
            seg_bebe = item.get("segurando_bebe", False)
            gravida = ("grávida" in item["texto_fala"].lower() or "gravida" in item["texto_fala"].lower() or cenario in ("paris", "jato"))
            abracando = ("irmã" in item["texto_fala"].lower() and cenario == "paris")
            andando = (angulo == "terceira_pessoa" and cenario not in ("carro_movimento", "batida_carro"))
            rms_list = t_item["rms"]

            # Cache de fundo estático para cenários sem movimento contínuo (2x mais rápido!)
            bg_cache = None
            if cenario not in ("toquio_neon", "carro_movimento", "batida_carro", "festa_elenco", "hospital"):
                bg_cache = desenhar_ambiente_16x9(cenario, frame_idx=0).convert("RGBA")

            for f_idx in range(n_f):
                mouth = rms_list[f_idx] if f_idx < len(rms_list) else 0.0
                pisca = ((global_f % 85) < 3)

                bg = bg_cache.copy() if bg_cache is not None else desenhar_ambiente_16x9(cenario, frame_idx=global_f).convert("RGBA")

                if cenario == "festa_elenco":
                    for cid, px, fase in [("camille", 480, 0), ("helena", 960, 2), ("clara", 1440, 4)]:
                        pulo = int(abs(math.sin((global_f + fase * 5) * 0.25)) * 22.0)
                        p_img = desenhar_personagem_completo(cid, abertura_boca=mouth, emocao="choque", escala=0.95, piscar=pisca, andando=True, frame_idx=global_f)
                        bg.alpha_composite(p_img, (px - p_img.width // 2, 220 - pulo))
                elif angulo == "terceira_pessoa":
                    walk_dx = int(math.sin(f_idx * 0.04) * 35) if andando else 0
                    p1 = desenhar_personagem_completo(char_id, abertura_boca=mouth, emocao=emocao, escala=0.84, piscar=pisca, segurando_bebe=seg_bebe, olhar_dir=1, andando=andando, gravida=gravida, frame_idx=global_f)
                    p2 = desenhar_personagem_completo(parceiro, abertura_boca=0.0, emocao="neutro", escala=0.84, piscar=((global_f + 30) % 85 < 3), olhar_dir=-1, abracando=abracando)
                    terceiro = "clara" if char_id not in ("clara",) and parceiro not in ("clara",) else "camille"
                    p3 = desenhar_personagem_completo(terceiro, abertura_boca=0.0, emocao="neutro", escala=0.82, piscar=((global_f + 55) % 85 < 3), olhar_dir=-1)
                    bg.alpha_composite(p1, (430 + walk_dx - p1.width // 2, 250))
                    bg.alpha_composite(p2, (980 - p2.width // 2, 250))
                    bg.alpha_composite(p3, (1490 - p3.width // 2, 250))
                elif angulo == "dois_planos":
                    p1 = desenhar_personagem_completo(char_id, abertura_boca=mouth, emocao=emocao, escala=1.05, piscar=pisca, segurando_bebe=seg_bebe, olhar_dir=1, gravida=gravida, abracando=abracando)
                    p2 = desenhar_personagem_completo(parceiro, abertura_boca=0.0, emocao="neutro", escala=1.05, piscar=((global_f + 30) % 85 < 3), olhar_dir=-1, abracando=abracando)
                    bg.alpha_composite(p1, (620 - p1.width // 2, 160))
                    bg.alpha_composite(p2, (1300 - p2.width // 2, 160))
                else:
                    p1 = desenhar_personagem_completo(char_id, abertura_boca=mouth, emocao=emocao, escala=1.22, piscar=pisca, segurando_bebe=seg_bebe, gravida=gravida)
                    bg.alpha_composite(p1, (W16 // 2 - p1.width // 2, 110))

                desenhar_legenda_karaoke_16x9(bg, item["texto_fala"], f_idx / max(1, n_f))
                frame_bgr = cv2.cvtColor(np.array(bg.convert("RGB")), cv2.COLOR_RGB2BGR)

                if prev_bgr is not None and f_idx < 4:
                    a = (f_idx + 1) / 4.0
                    frame_bgr = cv2.addWeighted(prev_bgr, 1.0 - a, frame_bgr, a, 0)

                try:
                    feeder.write(frame_bgr.tobytes())
                except (RuntimeError, BrokenPipeError, OSError):
                    break
                global_f += 1
            prev_bgr = frame_bgr.copy()

        feeder.close()
        proc.wait()
        proc = None
        tam_mb = os.path.getsize(out_mp4) / (1024 * 1024)
        print(f"\n🎉 FILME COMPLETO 16:9 GERADO COM SUCESSO! ({tam_mb:.2f} MB | Tempo: {time.time() - t0:.1f}s)", flush=True)
        print(f"📁 Arquivo: {out_mp4}", flush=True)

    finally:
        if proc is not None:
            try:
                proc.kill()
            except Exception:
                pass
        import shutil
        shutil.rmtree(work_dir, ignore_errors=True)


if __name__ == "__main__":
    gerar_filme_completo()
