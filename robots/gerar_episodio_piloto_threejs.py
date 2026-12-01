"""
Gerador do Episódio Piloto 3D Completo (Three.js + Lip-Sync + SFX + Legendas ASS + Validador)
"""

import os
import sys
import asyncio
import subprocess
import edge_tts

BASE_DIR = r"c:\Users\Jhonatan\Documents\Creator Youtube"
ROBOTS_DIR = os.path.join(BASE_DIR, "robots")
OUT_DIR = os.path.join(BASE_DIR, "assets", "episodio_piloto_final")
SFX_IMPACTO = os.path.join(BASE_DIR, "assets", "sfx", "sfx_dramatic_impact.wav")

if ROBOTS_DIR not in sys.path:
    sys.path.append(ROBOTS_DIR)

from lipsync_audio_3d import extrair_envelope_lipsync, obter_duracao_audio, gerar_legenda_ass_shorts
from render_threejs_mp4 import exportar_threejs_para_mp4
from validador_animacao_3d import validar_video_animado

FPS = 24
VOZ = "pt-BR-AntonioNeural"


async def gerar_audios():
    os.makedirs(OUT_DIR, exist_ok=True)
    falas = [
        {"id": "f1", "pitch": "+0Hz", "texto": "Cinquenta milhões desviados da holding. Você achou que eu não descobriria?"},
        {"id": "f2", "pitch": "-6Hz", "texto": "Como você conseguiu essa auditoria? Isso estava trancado!"},
        {"id": "f3", "pitch": "+0Hz", "texto": "O seu império acaba hoje. Comente PARTE2."},
    ]

    legenda_itens = []
    cursor = 0.0
    lista_txt = os.path.join(OUT_DIR, "audio_lista.txt")
    with open(lista_txt, "w", encoding="utf-8") as lf:
        for f in falas:
            mp3 = os.path.join(OUT_DIR, f"{f['id']}.mp3")
            comm = edge_tts.Communicate(f["texto"], VOZ, pitch=f["pitch"], rate="+10%")
            await comm.save(mp3)
            dur = obter_duracao_audio(mp3)
            legenda_itens.append({"inicio": cursor, "fim": cursor + dur, "texto": f["texto"]})
            cursor += dur
            lf.write(f"file '{mp3.replace('\\', '/')}'\n")
    return lista_txt, legenda_itens


def main():
    lista_txt, legenda_itens = asyncio.run(gerar_audios())

    audio_completo = os.path.join(OUT_DIR, "dialogo_completo.wav")
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lista_txt,
        "-ar", "24000", "-ac", "1", audio_completo
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    audio_mixado = os.path.join(OUT_DIR, "audio_mixado.wav")
    if os.path.exists(SFX_IMPACTO):
        delay_ms = int(legenda_itens[1]["inicio"] * 1000)
        subprocess.run([
            "ffmpeg", "-y", "-i", audio_completo, "-i", SFX_IMPACTO,
            "-filter_complex", f"[1:a]adelay={delay_ms}|{delay_ms},volume=0.4[sfx];[0:a][sfx]amix=inputs=2:duration=first[aout]",
            "-map", "[aout]", audio_mixado
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        audio_mixado = audio_completo

    envelope = extrair_envelope_lipsync(audio_completo, fps=FPS)
    ass_path = os.path.join(OUT_DIR, "legendas.ass")
    gerar_legenda_ass_shorts(legenda_itens, ass_path)

    out_mp4 = os.path.join(OUT_DIR, "episodio_piloto_3d_completo.mp4")
    exportar_threejs_para_mp4(
        out_mp4=out_mp4,
        envelope_lipsync=envelope,
        audio_path=audio_mixado,
        ass_path=ass_path,
        titulo="O GOLPE DE 50 MILHOES NA HOLDING",
        fps=FPS,
    )

    res = validar_video_animado(out_mp4, max_frames_congelados=FPS)
    print("VALIDACAO:", res)
    if not res["aprovado"]:
        raise RuntimeError(res["motivo"])
    print("EPISODIO_PILOTO_CONCLUIDO:", out_mp4)


if __name__ == "__main__":
    main()
