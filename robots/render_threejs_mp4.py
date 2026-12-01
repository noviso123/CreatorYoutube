"""
Exportador Rápido Three.js -> MP4 (1080x1920 Shorts) via Playwright + FFmpeg
- Usa window.seekToFrame(frame, fps, mouthOpen) determinístico (zero drift).
- Usa Intel QuickSync (h264_qsv) quando disponível na GPU Intel Iris Xe,
  com fallback automático para libx264 -preset veryfast.
"""

import os
import subprocess
from playwright.sync_api import sync_playwright

BASE_DIR = r"c:\Users\Jhonatan\Documents\Creator Youtube"
HTML_PATH = os.path.join(BASE_DIR, "web_3d_engine", "cena_3d_threejs.html")


def _suporta_qsv() -> bool:
    res = subprocess.run(["ffmpeg", "-encoders"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    return "h264_qsv" in res.stdout


def exportar_threejs_para_mp4(out_mp4: str, envelope_lipsync: list[float] | None = None, duracao_seg: float = 5.0, fps: int = 24):
    frames_dir = os.path.join(os.path.dirname(out_mp4), "frames_threejs")
    os.makedirs(frames_dir, exist_ok=True)

    total_frames = len(envelope_lipsync) if envelope_lipsync else int(duracao_seg * fps)
    file_url = "file:///" + HTML_PATH.replace("\\", "/")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--use-gl=angle", "--use-angle=swiftshader"])
        page = browser.new_page(viewport={"width": 1080, "height": 1920})
        page.goto(file_url)
        page.wait_for_function("() => window.__MODEL_LOADED === true", timeout=5000)

        for i in range(total_frames):
            mouth = envelope_lipsync[i] if envelope_lipsync and i < len(envelope_lipsync) else 0.0
            page.evaluate(f"window.seekToFrame({i}, {fps}, {mouth})")
            frame_path = os.path.join(frames_dir, f"frame_{i + 1:04d}.png")
            page.locator("#viewport").screenshot(path=frame_path)

        browser.close()

    codec_args = ["-c:v", "h264_qsv", "-global_quality", "20"] if _suporta_qsv() else ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20"]
    subprocess.run([
        "ffmpeg", "-y",
        "-framerate", str(fps),
        "-i", os.path.join(frames_dir, "frame_%04d.png"),
        *codec_args, "-pix_fmt", "yuv420p",
        out_mp4
    ], check=True)
    print(f"THREEJS_MP4_EXPORTADO: {out_mp4}")
    return out_mp4
