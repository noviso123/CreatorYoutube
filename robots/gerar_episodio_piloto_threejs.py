"""
Gerador do Episódio Piloto 3D Completo (Three.js + Lip-Sync + SFX + Legendas ASS + Validador)
"""

import asyncio
import subprocess
import sys
from pathlib import Path

import edge_tts

# Caminhos relativos à raiz do projeto (antes: caminhos fixos de Windows
# "c:\\Users\\Jhonatan\\Documents\\Creator Youtube" e imports soltos
# "from lipsync_audio_3d import ...", que falhavam com ModuleNotFoundError
# em qualquer outra máquina/pasta).
ROOT_DIR = Path(__file__).resolve().parent.parent
ROBOTS_DIR = ROOT_DIR / "robots"
OUT_DIR = ROOT_DIR / "assets" / "episodio_piloto_final"
SFX_IMPACTO = ROOT_DIR / "assets" / "sfx" / "sfx_dramatic_impact.wav"

if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

try:
    from robots.lipsync_audio_3d import extrair_envelope_lipsync, obter_duracao_audio, gerar_legenda_ass_shorts
    from robots.render_threejs_mp4 import exportar_threejs_para_mp4
    from robots.validador_animacao_3d import validar_video_animado
except ImportError:  # execução como script solto dentro de robots/
    if str(ROBOTS_DIR) not in sys.path:
        sys.path.insert(0, str(ROBOTS_DIR))
    from lipsync_audio_3d import extrair_envelope_lipsync, obter_duracao_audio, gerar_legenda_ass_shorts
    from render_threejs_mp4 import exportar_threejs_para_mp4
    from validador_animacao_3d import validar_video_animado

FPS = 24
VOZ = "pt-BR-AntonioNeural"


async def gerar_audios():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    falas = [
        {"id": "f1", "pitch": "+0Hz", "texto": "Cinquenta milhões desviados da holding. Você achou que eu não descobriria?"},
        {"id": "f2", "pitch": "-6Hz", "texto": "Como você conseguiu essa auditoria? Isso estava trancado!"},
        {"id": "f3", "pitch": "+0Hz", "texto": "O seu império acaba hoje. Comente PARTE2."},
    ]

    legenda_itens = []
    cursor = 0.0
    lista_txt = OUT_DIR / "audio_lista.txt"
    with open(lista_txt, "w", encoding="utf-8") as lf:
        for f in falas:
            mp3 = OUT_DIR / f"{f['id']}.mp3"
            comm = edge_tts.Communicate(f["texto"], VOZ, pitch=f["pitch"], rate="+10%")
            await comm.save(str(mp3))
            dur = obter_duracao_audio(str(mp3))
            legenda_itens.append({"inicio": cursor, "fim": cursor + dur, "texto": f["texto"]})
            cursor += dur
            lf.write(f"file '{str(mp3).replace(chr(92), '/')}'\n")
    return lista_txt, legenda_itens


def main():
    lista_txt, legenda_itens = asyncio.run(gerar_audios())

    audio_completo = OUT_DIR / "dialogo_completo.wav"
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lista_txt),
        "-ar", "24000", "-ac", "1", str(audio_completo)
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    audio_mixado = OUT_DIR / "audio_mixado.wav"
    if SFX_IMPACTO.exists():
        delay_ms = int(legenda_itens[1]["inicio"] * 1000)
        subprocess.run([
            "ffmpeg", "-y", "-i", str(audio_completo), "-i", str(SFX_IMPACTO),
            "-filter_complex", f"[1:a]adelay={delay_ms}|{delay_ms},volume=0.4[sfx];[0:a][sfx]amix=inputs=2:duration=first[aout]",
            "-map", "[aout]", str(audio_mixado)
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        audio_mixado = audio_completo

    envelope = extrair_envelope_lipsync(str(audio_completo), fps=FPS)
    ass_path = OUT_DIR / "legendas.ass"
    gerar_legenda_ass_shorts(legenda_itens, str(ass_path))

    out_mp4 = OUT_DIR / "episodio_piloto_3d_completo.mp4"
    exportar_threejs_para_mp4(
        out_mp4=str(out_mp4),
        envelope_lipsync=envelope,
        audio_path=str(audio_mixado),
        ass_path=str(ass_path),
        titulo="O GOLPE DE 50 MILHOES NA HOLDING",
        fps=FPS,
    )

    res = validar_video_animado(str(out_mp4), max_frames_congelados=FPS)
    print("VALIDACAO:", res)
    if not res["aprovado"]:
        raise RuntimeError(res["motivo"])
    print("EPISODIO_PILOTO_CONCLUIDO:", out_mp4)


if __name__ == "__main__":
    main()
