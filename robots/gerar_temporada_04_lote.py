"""
Fábrica Automatizada de Renderização + Avaliação Episódio a Episódio da Temporada 4 (FINAL):
"A Vingança de Helena | Temporada 4 - Guerra em Tóquio (O Desfecho Final)"

Melhorias de Qualidade 2D & Retenção:
- Novos cenários 2D ultra-detalhados: Tóquio Neon (Tokyo Tower + chuva neon), Trem-Bala Shinkansen, Bunker Yakuza.
- Novo personagem: Kenji (Líder do Cartel em Tóquio).
- Selo cinematográfico superior ("TEMPORADA FINAL • EP XX/10").
- Áudio 48kHz Stereo com BGM dramática, Dramatic Boom e Whoosh nas transições.
- Avaliação automática de qualidade técnica e narrativa ao final de cada episódio.
"""

import asyncio
import json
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
    desenhar_cenario_toquio_neon,
    desenhar_cenario_shinkansen,
    desenhar_cenario_bunker_yakuza,
    desenhar_festa_elenco,
    desenhar_badge_temporada,
    desenhar_personagem,
    desenhar_legenda,
    desenhar_legenda_karaoke,
    aplicar_punch_in_zoom,
    obter_fonte,
)
from robots.roteiros_temporada_04_completa import ROTEIROS_T04_COMPLETA
from robots import hw_accel
from robots.motion_editorial import (
    _ease_out_cubic,
    detect_avatar_head_fx,
    render_avatar_head_fx,
    overlay_floating_profile_card,
)
from robots.gerar_temporada_03_lote import (
    FPS,
    sintetizar_sfx_se_necessario,
    sintetizar_fala,
    extrair_rms_e_duracao,
)

VOZES_T04 = {
    "gabriel": "pt-BR-AntonioNeural",
    "henrique": "pt-BR-AntonioNeural",
    "kenji": "pt-BR-AntonioNeural",
    "helena": "pt-BR-FranciscaNeural",
    "camille": "pt-BR-ThalitaMultilingualNeural",
    "clara": "pt-BR-FranciscaNeural",
    "beatriz": "pt-BR-ThalitaMultilingualNeural",
}


def avaliar_episodio(ep_num: int, out_mp4: str, ep_data: dict) -> dict:
    """Avalia tecnicamente e editorialmente cada episódio gerado."""
    cap = cv2.VideoCapture(out_mp4)
    if not cap.isOpened():
        return {"ep": ep_num, "aprovado": False, "nota": 0.0, "motivo": "Falha ao abrir MP4"}

    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    dur = frames / fps if fps > 0 else 0.0

    # Amostra 3 frames (início, meio, fim) para verificar brilho/não-preto
    brilhos = []
    for pos in [10, max(10, frames // 2), max(10, frames - 15)]:
        cap.set(cv2.CAP_PROP_POS_FRAMES, pos)
        ok, frm = cap.read()
        if ok and frm is not None:
            brilhos.append(float(np.mean(frm)))
    cap.release()

    tamanho_mb = os.path.getsize(out_mp4) / (1024 * 1024) if os.path.exists(out_mp4) else 0.0

    # Critérios de aprovação
    res_ok = (w == 1080 and h == 1920)
    dur_ok = (30.0 <= dur <= 65.0)
    vis_ok = len(brilhos) >= 2 and min(brilhos) > 12.0
    size_ok = tamanho_mb > 2.0

    nota = 10.0
    if not res_ok:
        nota -= 3.0
    if not dur_ok:
        nota -= 2.0
    if not vis_ok:
        nota -= 3.0
    if not size_ok:
        nota -= 2.0

    aprovado = res_ok and dur_ok and vis_ok and size_ok
    return {
        "ep": ep_num,
        "titulo": ep_data.get("titulo_display", f"EP {ep_num:02d}"),
        "aprovado": aprovado,
        "nota": round(nota, 1),
        "resolucao": f"{w}x{h}",
        "fps": round(fps, 1),
        "frames": frames,
        "duracao_s": round(dur, 2),
        "tamanho_mb": round(tamanho_mb, 2),
        "brilho_medio": round(sum(brilhos) / max(1, len(brilhos)), 1),
    }


def renderizar_episodio_t04(ep_num: int, ep_data: dict, out_mp4: str) -> dict:
    print(f"\n=======================================================", flush=True)
    print(f"🎬 RENDERIZANDO T04 EP {ep_num:02d}/10: {ep_data['titulo_display']}", flush=True)
    print(f"=======================================================", flush=True)
    t0 = time.time()

    work_dir = Path(tempfile.mkdtemp(prefix=f"novela_t04_ep{ep_num:02d}_"))
    cenas = ep_data["cenas"]
    badge_topo = ep_data.get("titulo_display", f"TEMPORADA FINAL • EP {ep_num:02d}/10")

    proc = None
    try:
        # 1. Gerar áudios TTS para cada cena (sem silêncios artificiais)
        audios_info = []
        tempo_acumulado = 0.0
        for idx, c in enumerate(cenas):
            wav_p = work_dir / f"cena_{idx}.wav"
            voz = VOZES_T04.get(c["char"], "pt-BR-FranciscaNeural")
            asyncio.run(sintetizar_fala(c["texto_fala"], voz, wav_p))
            rms_list, dur = extrair_rms_e_duracao(wav_p)
            pausa = 0.05
            audios_info.append({
                "idx": idx,
                "wav": str(wav_p),
                "dur_fala": dur,
                "dur_total": dur + pausa,
                "start_t": tempo_acumulado,
                "rms": rms_list,
            })
            tempo_acumulado += dur + pausa

        fator_velocidade = 1.0
        duracao_real = max(10.0, tempo_acumulado)
        total_frames_alvo = int(round(duracao_real * FPS))

        # 2. Mixagem de Áudio Master 48kHz Stereo
        master_audio_wav = str(work_dir / "master_audio.wav")
        bgm_path = str(_ROOT / "robots" / "assets_audio_tensao.wav")
        sfx_boom_path = str(_ROOT / "robots" / "assets_sfx_boom.wav")
        sfx_whoosh_path = str(_ROOT / "robots" / "assets_sfx_whoosh.wav")

        filter_inputs = ["-i", bgm_path, "-i", sfx_boom_path, "-i", sfx_whoosh_path]
        filter_complex = [f"[0:a]aloop=loop=-1:size=2400000,atrim=0:{duracao_real:.3f},volume=0.22[bgm];"]

        mix_labels = ["[bgm]"]
        t_cursor = 0.0
        boom_count = 0
        whoosh_count = 0

        for idx, info in enumerate(audios_info):
            filter_inputs.extend(["-i", info["wav"]])
            inp_idx = 3 + idx
            delay_ms = int(t_cursor * 1000)

            atempo_str = f"atempo={fator_velocidade:.4f}," if abs(fator_velocidade - 1.0) > 0.01 else ""
            filter_complex.append(
                f"[{inp_idx}:a]{atempo_str}volume=1.90,adelay={delay_ms}|{delay_ms}[v{idx}];"
            )
            mix_labels.append(f"[v{idx}]")

            # SFX imersivos em TODA transição de cena + impacto nos momentos de zoom
            if idx > 0:
                whoosh_delay = max(0, delay_ms - 180)
                filter_complex.append(f"[2:a]volume=0.55,adelay={whoosh_delay}|{whoosh_delay}[whoosh{whoosh_count}];")
                mix_labels.append(f"[whoosh{whoosh_count}]")
                whoosh_count += 1

            if cenas[idx].get("zoom", 1.0) > 1.05:
                filter_complex.append(f"[1:a]volume=0.85,adelay={delay_ms}|{delay_ms}[boom{boom_count}];")
                mix_labels.append(f"[boom{boom_count}]")
                boom_count += 1

            t_cursor += info["dur_total"] / fator_velocidade

        n_mix = len(mix_labels)
        filter_complex.append(
            f"{''.join(mix_labels)}amix=inputs={n_mix}:duration=first:dropout_transition=0:normalize=0,"
            f"acompressor=threshold=-14dB:ratio=3:attack=5:release=60,alimiter=limit=0.95[aout]"
        )

        cmd_audio = [
            "ffmpeg", "-y", *filter_inputs,
            "-filter_complex", "".join(filter_complex),
            "-map", "[aout]", "-t", f"{duracao_real:.3f}", "-ar", "48000", "-ac", "2", master_audio_wav
        ]
        creation = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        subprocess.run(cmd_audio, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True, creationflags=creation)

        # 3. Renderização Visual Full HD 1080x1920 @ 30fps (duração real sem silêncios)
        total_frames_cenas = [max(1, int(round((info["dur_total"] / fator_velocidade) * FPS))) for info in audios_info]
        diff = total_frames_alvo - sum(total_frames_cenas)
        total_frames_cenas[-1] = max(1, total_frames_cenas[-1] + diff)

        enc_args = hw_accel.args_encoder_rapido("ffmpeg")
        cmd_video = [
            "ffmpeg", "-y",
            "-f", "rawvideo", "-vcodec", "rawvideo",
            "-s", f"{W}x{H}", "-pix_fmt", "bgr24", "-r", str(FPS),
            "-i", "-",
            "-i", master_audio_wav,
            *enc_args,
            "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
            "-t", f"{duracao_real:.3f}",
            out_mp4
        ]
        proc = subprocess.Popen(cmd_video, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=creation)
        feeder = hw_accel.AsyncPipeFeeder(proc.stdin, max_queue=16)

        global_f = 0
        frame_bgr = None
        prev_scene_last_bgr = None
        for idx, c in enumerate(cenas):
            n_f = total_frames_cenas[idx]
            rms_list = audios_info[idx]["rms"]
            cenario_tipo = c["cenario"]
            char_id = c["char"]
            pos_x = c["pos_x"]
            emocao = c["emocao"]
            zoom_cena = c.get("zoom", 1.0)
            texto_legenda = c["legenda"]
            destaque = c.get("destaque", "")
            fx_kind = detect_avatar_head_fx(c["texto_fala"])
            perfis_char = {
                "helena": ("Helena", "A Herdeira"),
                "camille": ("Camille", "Irmã Gêmea"),
                "clara": ("Clara", "Estrategista"),
                "kenji": ("Kenji", "Líder do Cartel"),
                "beatriz": ("Beatriz", "A Infiltrada"),
                "gabriel": ("Gabriel", "Ex-Aliado"),
            }
            char_nome, char_papel = perfis_char.get(char_id, (char_id.title(), "Personagem"))

            for f_idx in range(n_f):
                if cenario_tipo == "festa_elenco":
                    frame_pil = desenhar_festa_elenco(frame_idx=global_f)
                else:
                    if cenario_tipo == "toquio_neon":
                        bg = desenhar_cenario_toquio_neon(frame_idx=global_f)
                    elif cenario_tipo == "shinkansen":
                        bg = desenhar_cenario_shinkansen(frame_idx=global_f)
                    elif cenario_tipo == "bunker_yakuza":
                        bg = desenhar_cenario_bunker_yakuza(frame_idx=global_f)
                    elif cenario_tipo == "paris":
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

                    mouth_open = rms_list[f_idx] if f_idx < len(rms_list) else 0.0
                    pisca_agora = ((global_f % 85) < 3)

                    pers = desenhar_personagem(
                        char_id=char_id,
                        abertura_boca=mouth_open,
                        emocao=emocao,
                        pos_x=pos_x,
                        pos_y=1540,
                        piscar=pisca_agora,
                        respira_offset=0.0,
                        inclinacao_deg=0.0,
                        segurando_bebe=c.get("segurando_bebe", False)
                    )

                    # Profundidade 2.5D: sombra suave atrás do personagem
                    sombra_alpha = pers.split()[3].point(lambda a: int(a * 0.40))
                    sombra_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                    sombra_layer.paste((0, 0, 0), (14, 14), mask=sombra_alpha)
                    frame_pil = Image.alpha_composite(bg.convert("RGBA"), sombra_layer)
                    frame_pil = Image.alpha_composite(frame_pil, pers)

                shake_x, shake_y = 0, 0
                has_flare = False
                if zoom_cena > 1.01 and f_idx < 6:
                    decay = (6 - f_idx) / 6.0
                    shake_x = int((math.sin(f_idx * 2.8) * 9) * decay)
                    shake_y = int((math.cos(f_idx * 3.2) * 7) * decay)
                    has_flare = (f_idx < 3)

                if zoom_cena > 1.01:
                    t_z = min(1.0, f_idx / 12.0)
                    zoom_atual = 1.0 + (zoom_cena - 1.0) * _ease_out_cubic(t_z)
                    frame_pil = aplicar_punch_in_zoom(
                        frame_pil,
                        zoom_factor=zoom_atual,
                        shake_x=shake_x,
                        shake_y=shake_y,
                        anamorphic_flare=has_flare
                    )

                # Motion Studio: FX animado na cabeça na entrada da cena
                if fx_kind and f_idx < 45:
                    fx_img = render_avatar_head_fx(fx_kind, min(1.0, f_idx / 18.0))
                    if fx_img is not None:
                        if frame_pil.mode != "RGBA":
                            frame_pil = frame_pil.convert("RGBA")
                        frame_pil.alpha_composite(fx_img.convert("RGBA"), ((W - fx_img.width) // 2, 760))

                desenhar_badge_temporada(frame_pil, badge_topo)
                desenhar_legenda_karaoke(frame_pil, c["texto_fala"], f_idx / max(1, n_f))

                frame_bgr = cv2.cvtColor(np.array(frame_pil.convert("RGB")), cv2.COLOR_RGB2BGR)
                if f_idx < 50:
                    frame_bgr = overlay_floating_profile_card(
                        frame_bgr,
                        char_nome,
                        char_papel,
                        [("TEMPORADA", "FINAL")],
                        [f"Cena {idx + 1}/4"],
                        min(1.0, f_idx / 15.0),
                        lambda tam, bold=False: obter_fonte(tam),
                    )
                # Transição suave (crossfade 4 frames) entre cenas
                if idx > 0 and prev_scene_last_bgr is not None and f_idx < 4:
                    alpha_cf = (f_idx + 1) / 4.0
                    frame_bgr = cv2.addWeighted(prev_scene_last_bgr, 1.0 - alpha_cf, frame_bgr, alpha_cf, 0)
                # Barra de progresso dourada de retenção no topo
                prog_w = max(1, int(W * (global_f / max(1, total_frames_alvo))))
                cv2.rectangle(frame_bgr, (0, 0), (prog_w, 6), (55, 215, 255), -1)

                feeder.write(frame_bgr.tobytes())
                global_f += 1

            prev_scene_last_bgr = frame_bgr.copy() if frame_bgr is not None else None

            if global_f >= total_frames_alvo:
                break

        while global_f < total_frames_alvo:
            feeder.write(frame_bgr.tobytes())
            global_f += 1

        feeder.close()
        proc.wait()
        proc = None

        avaliacao = avaliar_episodio(ep_num, out_mp4, ep_data)
        status_str = "APROVADO ✅" if avaliacao["aprovado"] else "REPROVADO ❌"
        print(
            f"[{ep_num:02d}] {status_str} | Nota: {avaliacao['nota']}/10 | "
            f"{avaliacao['resolucao']} | {avaliacao['duracao_s']}s | "
            f"{avaliacao['tamanho_mb']} MB | Tempo: {time.time() - t0:.1f}s",
            flush=True,
        )
        return avaliacao

    finally:
        if proc is not None:
            try:
                proc.kill()
            except Exception:
                pass
        import shutil
        shutil.rmtree(work_dir, ignore_errors=True)


def renderizar_temporada_04_completa():
    hw_accel.configurar_hardware_notebook()
    print(f"🖥️ {hw_accel.resumo_telemetria_hardware()}", flush=True)
    sintetizar_sfx_se_necessario()
    print("🚀 Iniciando geração e avaliação da Temporada 4 FINAL (Episódios 01 ao 10)...", flush=True)
    out_dir = _ROOT / "saida" / "temporada_04_final"
    out_dir.mkdir(parents=True, exist_ok=True)

    relatorio = []
    for ep_num in range(1, 11):
        ep_data = ROTEIROS_T04_COMPLETA.get(ep_num)
        if not ep_data:
            continue
        out_mp4 = str(out_dir / f"novela_t04_ep{ep_num:02d}.mp4")
        av = renderizar_episodio_t04(ep_num, ep_data, out_mp4)
        relatorio.append(av)

    relatorio_path = out_dir / "avaliacao_temporada_04.json"
    relatorio_path.write_text(json.dumps(relatorio, ensure_ascii=False, indent=2), encoding="utf-8")
    aprovados = sum(1 for r in relatorio if r.get("aprovado"))
    print(f"\n🎉 TEMPORADA 4 FINAL CONCLUÍDA! Aprovados: {aprovados}/{len(relatorio)}", flush=True)
    print(f"📊 Relatório salvo em: {relatorio_path}", flush=True)


if __name__ == "__main__":
    renderizar_temporada_04_completa()
