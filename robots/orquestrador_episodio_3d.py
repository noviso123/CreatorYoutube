"""
Orquestrador Completo de Episódio 3D Animado (Shorts 1080x1920)
Integra:
1. edge-tts (pt-BR-AntonioNeural) para gerar falas reais
2. lipsync_audio_3d.py para extrair envelope labial frame-a-frame e legendas .ass
3. Direção de Cena JSON (caminhada -> plano fechado com lip-sync -> contraplano choque -> gancho)
4. Blender 5.3 (render_blender_ep01_animado.py)
5. FFmpeg pós-produção (mixagem com SFX de impacto + legendas dinâmicas + metadados 5 estrelas)
"""

import os
import sys
import json
import asyncio
import subprocess
import edge_tts

BASE_DIR = r"c:\Users\Jhonatan\Documents\Creator Youtube"
ROBOTS_DIR = os.path.join(BASE_DIR, "robots")
EP_DIR = os.path.join(BASE_DIR, "assets", "episodio_01_animado")
MODELOS_DIR = os.path.join(BASE_DIR, "assets", "modelos_3d", "personagens")
BLENDER_EXE = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
SFX_IMPACTO = os.path.join(BASE_DIR, "assets", "sfx", "sfx_dramatic_impact.wav")

if ROBOTS_DIR not in sys.path:
    sys.path.append(ROBOTS_DIR)

from lipsync_audio_3d import extrair_envelope_lipsync, obter_duracao_audio, gerar_legenda_ass_shorts
from novela_regras_3d import injetar_metadados_5_estrelas_mp4

FPS = 12
VOZ_PADRAO = "pt-BR-AntonioNeural"


async def gerar_falas_audio():
    falas = [
        {
            "id": "fala_1",
            "ator": "Protagonista",
            "acao": "falar_firme",
            "pitch": "+0Hz",
            "texto": "Cinquenta milhões desviados da holding. Você achou que eu não descobriria?",
        },
        {
            "id": "fala_2",
            "ator": "Antagonista",
            "acao": "falar_choque",
            "pitch": "-6Hz",
            "texto": "Como você conseguiu essa auditoria? Isso estava trancado!",
        },
        {
            "id": "fala_3",
            "ator": "Protagonista",
            "acao": "falar_firme",
            "pitch": "+0Hz",
            "texto": "O seu império acaba hoje. Comente PARTE2.",
        },
    ]

    for f in falas:
        mp3_path = os.path.join(EP_DIR, f"{f['id']}.mp3")
        comm = edge_tts.Communicate(f["texto"], VOZ_PADRAO, pitch=f["pitch"], rate="+10%")
        await comm.save(mp3_path)
        f["audio_path"] = mp3_path
        f["duracao"] = obter_duracao_audio(mp3_path)
        f["envelope"] = extrair_envelope_lipsync(mp3_path, fps=FPS)
    return falas


def montar_direcao_json(falas: list[dict]) -> tuple[str, list[dict], float]:
    cenas = []
    legenda_itens = []

    # Cena 0: Entrada caminhando (2.0s = 24 frames)
    dur_walk = 2.0
    frames_walk = int(dur_walk * FPS)
    cenas.append({
        "nome": "entrada_caminhada",
        "ator": "Protagonista",
        "acao": "caminhar",
        "frame_inicio": 1,
        "frame_fim": frames_walk,
        "pos_ini": [0.0, -3.2, 0.0],
        "pos_fim": [0.0, -0.3, 0.0],
        "cam_pos_ini": [0.0, -5.6, 2.1],
        "cam_rot_ini": [80.0, 0.0, 0.0],
        "cam_pos_fim": [0.0, -3.5, 1.75],
        "cam_rot_fim": [84.0, 0.0, 0.0],
    })

    cursor_frame = frames_walk + 1
    cursor_tempo = dur_walk
    tempo_choque = None

    for idx, f in enumerate(falas):
        n_frames = max(12, len(f["envelope"]))
        f_ini = cursor_frame
        f_fim = cursor_frame + n_frames - 1

        if f["ator"] == "Protagonista":
            cam_ini = [0.2, -2.4, 1.65]
            cam_fim = [0.0, -2.1, 1.68]
            rot_ini = [87.0, 0.0, 4.0]
            rot_fim = [88.0, 0.0, 0.0]
        else:
            # Contraplano no Antagonista em choque
            cam_ini = [-0.4, 0.2, 1.70]
            cam_fim = [0.2, 0.5, 1.68]
            rot_ini = [86.0, 0.0, -160.0]
            rot_fim = [88.0, 0.0, -165.0]
            if tempo_choque is None:
                tempo_choque = cursor_tempo

        cenas.append({
            "nome": f["id"],
            "ator": f["ator"],
            "acao": f["acao"],
            "frame_inicio": f_ini,
            "frame_fim": f_fim,
            "envelope": f["envelope"],
            "cam_pos_ini": cam_ini,
            "cam_rot_ini": rot_ini,
            "cam_pos_fim": cam_fim,
            "cam_rot_fim": rot_fim,
        })

        legenda_itens.append({
            "inicio": cursor_tempo,
            "fim": cursor_tempo + f["duracao"],
            "texto": f["texto"],
        })

        cursor_frame = f_fim + 1
        cursor_tempo += f["duracao"]

    direcao = {
        "fps": FPS,
        "total_frames": cursor_frame - 1,
        "modelos_dir": MODELOS_DIR,
        "frames_dir": os.path.join(EP_DIR, "frames"),
        "cenas": cenas,
        "tempo_choque": tempo_choque or 5.0,
    }

    json_path = os.path.join(EP_DIR, "direcao_ep01.json")
    with open(json_path, "w", encoding="utf-8") as jf:
        json.dump(direcao, jf, indent=2, ensure_ascii=False)

    return json_path, legenda_itens, dur_walk


def pos_producao_ffmpeg(falas: list[dict], legenda_itens: list[dict], dur_walk: float, tempo_choque: float):
    frames_pattern = os.path.join(EP_DIR, "frames", "frame_%04d.png")
    ass_path = os.path.join(EP_DIR, "legendas_ep01.ass")
    gerar_legenda_ass_shorts(legenda_itens, ass_path)

    # Concatenar falas com silêncio inicial de caminhada
    silencio_wav = os.path.join(EP_DIR, "silencio_inicial.wav")
    subprocess.run([
        "ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono",
        "-t", str(dur_walk), silencio_wav
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    lista_audio = os.path.join(EP_DIR, "audio_concat.txt")
    with open(lista_audio, "w", encoding="utf-8") as lf:
        lf.write(f"file '{silencio_wav.replace('\\', '/')}'\n")
        for f in falas:
            lf.write(f"file '{f['audio_path'].replace('\\', '/')}'\n")

    dialogo_completo = os.path.join(EP_DIR, "dialogo_completo.wav")
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lista_audio,
        "-ar", "24000", "-ac", "1", dialogo_completo
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # Mixar diálogo + SFX de impacto no momento do choque
    audio_final = os.path.join(EP_DIR, "audio_mixado.wav")
    if os.path.exists(SFX_IMPACTO):
        delay_ms = int(tempo_choque * 1000)
        subprocess.run([
            "ffmpeg", "-y",
            "-i", dialogo_completo,
            "-i", SFX_IMPACTO,
            "-filter_complex", f"[1:a]adelay={delay_ms}|{delay_ms},volume=0.45[sfx];[0:a][sfx]amix=inputs=2:duration=first[aout]",
            "-map", "[aout]", audio_final
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        audio_final = dialogo_completo

    # Render final MP4 com legendas ASS
    ass_escaped = ass_path.replace("\\", "/").replace(":", "\\:")
    out_mp4 = os.path.join(EP_DIR, "episodio_01_3d_animado_completo.mp4")
    subprocess.run([
        "ffmpeg", "-y",
        "-framerate", str(FPS),
        "-i", frames_pattern,
        "-i", audio_final,
        "-vf", f"ass='{ass_escaped}'",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest", out_mp4
    ], check=True)

    injetar_metadados_5_estrelas_mp4(out_mp4, "O GOLPE DE 50 MILHOES NA HOLDING")
    print(f"EPISODIO_01_ANIMADO_FINALIZADO: {out_mp4}")
    return out_mp4


async def main():
    os.makedirs(EP_DIR, exist_ok=True)
    print("1/4 Gerando falas neurais e extraindo envelopes de lip-sync...")
    falas = await gerar_falas_audio()

    print("2/4 Gerando roteiro de direcao JSON...")
    json_path, legenda_itens, dur_walk = montar_direcao_json(falas)
    with open(json_path, "r", encoding="utf-8") as jf:
        tempo_choque = json.load(jf)["tempo_choque"]

    print("3/4 Renderizando cena 3D animada no Blender 5.3...")
    blender_script = os.path.join(ROBOTS_DIR, "render_blender_ep01_animado.py")
    subprocess.run([
        BLENDER_EXE, "-b", "-P", blender_script, "--", json_path
    ], check=True)

    print("4/4 Executando pos-producao FFmpeg (SFX + Legendas Shorts + Metadados 5 Estrelas)...")
    pos_producao_ffmpeg(falas, legenda_itens, dur_walk, tempo_choque)


if __name__ == "__main__":
    asyncio.run(main())
