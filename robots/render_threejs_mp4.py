"""
Exportador Rápido Three.js -> MP4 (1080x1920 Shorts) via Playwright + FFmpeg
- Usa window.seekToFrame(frame, fps, mouthOpen) determinístico (zero drift).
- Usa Intel QuickSync (h264_qsv) quando disponível na GPU Intel Iris Xe,
  com fallback automático para libx264 -preset veryfast.
- Suporta mixagem de áudio (edge-tts), legendas dinâmicas (.ass) e metadados 5 estrelas.
"""

import os
import subprocess
import sys
from pathlib import Path

# Caminhos relativos à raiz do projeto (antes: caminhos fixos de Windows
# "c:\\Users\\Jhonatan\\Documents\\Creator Youtube", que quebravam o import
# e a execução em qualquer outra máquina/pasta).
ROOT_DIR = Path(__file__).resolve().parent.parent
HTML_PATH = ROOT_DIR / "web_3d_engine" / "cena_3d_threejs.html"

if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

try:
    from robots.novela_regras_3d import injetar_metadados_5_estrelas_mp4
except ImportError:  # execução como script solto dentro de robots/
    if str(ROOT_DIR / "robots") not in sys.path:
        sys.path.insert(0, str(ROOT_DIR / "robots"))
    from novela_regras_3d import injetar_metadados_5_estrelas_mp4


def _suporta_qsv() -> bool:
    # Probe real de encode via hw_accel (o encoder pode estar listado em
    # -encoders e mesmo assim falhar sem driver; o export quebraria no meio).
    # Fallback para a checagem de -encoders se hw_accel não importar.
    try:
        from robots import hw_accel as _HWA_QSV
        return bool(_HWA_QSV.qsv_disponivel("ffmpeg"))
    except Exception:
        pass
    try:
        import hw_accel as _HWA_QSV2  # execução como script solto dentro de robots/
        return bool(_HWA_QSV2.qsv_disponivel("ffmpeg"))
    except Exception:
        pass
    res = subprocess.run(["ffmpeg", "-encoders"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    return "h264_qsv" in res.stdout


def _args_encoder_rapido() -> list[str]:
    """Encoder no padrão YouTube High via hw_accel (QSV ou libx264 com
    profile/level/GOP/BT.709); fallback para as listas manuais antigas."""
    try:
        from robots import hw_accel as _HWA_ENC
        return list(_HWA_ENC.args_encoder_rapido("ffmpeg", qualidade=20))
    except Exception:
        pass
    try:
        import hw_accel as _HWA_ENC2  # execução como script solto dentro de robots/
        return list(_HWA_ENC2.args_encoder_rapido("ffmpeg", qualidade=20))
    except Exception:
        pass
    return (["-c:v", "h264_qsv", "-global_quality", "20"] if _suporta_qsv()
            else ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20"])


def exportar_threejs_para_mp4(
    out_mp4: str,
    envelope_lipsync: list[float] | None = None,
    audio_path: str | None = None,
    ass_path: str | None = None,
    titulo: str = "NOVELA 3D SHORTS",
    duracao_seg: float = 5.0,
    fps: int = 30,
):
    # Import tardio: o módulo pode ser importado sem Playwright instalado
    # (ex.: só para reutilizar injetar_metadados_5_estrelas_mp4); o erro
    # claro aparece apenas ao tentar exportar de fato.
    from playwright.sync_api import sync_playwright

    frames_dir = os.path.join(os.path.dirname(out_mp4), "frames_threejs")
    os.makedirs(frames_dir, exist_ok=True)

    total_frames = len(envelope_lipsync) if envelope_lipsync else int(duracao_seg * fps)
    file_url = HTML_PATH.as_uri()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--use-gl=angle", "--use-angle=swiftshader"])
        page = browser.new_page(viewport={"width": 1080, "height": 1920})
        page.goto(file_url)
        page.wait_for_function("() => window.__MODEL_LOADED === true", timeout=8000)

        for i in range(total_frames):
            mouth = envelope_lipsync[i] if envelope_lipsync and i < len(envelope_lipsync) else 0.0
            page.evaluate(f"window.seekToFrame({i}, {fps}, {mouth})")
            frame_path = os.path.join(frames_dir, f"frame_{i + 1:04d}.png")
            page.locator("#viewport").screenshot(path=frame_path)

        browser.close()

    codec_args = _args_encoder_rapido()
    cmd = [
        "ffmpeg", "-y",
        "-framerate", str(fps),
        "-i", os.path.join(frames_dir, "frame_%04d.png"),
    ]
    if audio_path and os.path.exists(audio_path):
        cmd.extend(["-i", audio_path])
    if ass_path and os.path.exists(ass_path):
        ass_esc = ass_path.replace("\\", "/").replace(":", "\\:")
        cmd.extend(["-vf", f"ass='{ass_esc}'"])

    cmd.extend([*codec_args, "-pix_fmt", "yuv420p"])
    if audio_path and os.path.exists(audio_path):
        cmd.extend(["-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "192k", "-movflags", "+faststart", "-shortest"])
    cmd.append(out_mp4)

    subprocess.run(cmd, check=True)
    injetar_metadados_5_estrelas_mp4(out_mp4, titulo)
    print(f"THREEJS_MP4_EXPORTADO: {out_mp4}")
    return out_mp4
