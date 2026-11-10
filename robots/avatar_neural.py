import subprocess
#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Módulo Integrador de Avatar Neural (Google Colab / Local Neural / Fallback)

Conecta o pipeline do gerador de vídeos ao modelo de IA Neural rodando no Google Colab
(SadTalker / LivePortrait com aceleração GPU T4).

Recursos Neurais:
- Fonemas labiais reais via Wav2Vec2 (não apenas decibéis de volume)
- Micro-expressões faciais orgânicas (sobrancelhas, sorriso e bochechas)
- Movimentação 3D da cabeça (Head Pose) sincronizada com a fala
- Olhar focado e piscadas estocásticas naturais
- Fallback automático para o motor local caso o Colab esteja desconectado
"""

import json
import os
import shutil
import sys
import time
from pathlib import Path
import urllib.request
import urllib.parse

from robots.avatar_falante import main as animar_local_fallback

ROOT_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT_DIR / "content" / "avatar_colab_config.json"


def carregar_config_colab() -> dict:
    """Lê as configurações de URL do Colab se disponíveis."""
    config = {
        "colab_url": os.environ.get("COLAB_AVATAR_URL", "").strip(),
        "modo": os.environ.get("AVATAR_ENGINE", "auto").strip().lower() # 'auto', 'neural', 'local'
    }
    if CONFIG_PATH.exists():
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                dados = json.load(f)
                if not config["colab_url"] and dados.get("colab_url"):
                    config["colab_url"] = dados.get("colab_url").strip()
                if dados.get("modo"):
                    config["modo"] = dados.get("modo").strip().lower()
        except Exception:
            pass
    return config


def gerar_avatar_via_colab(foto_path: str, mp3_path: str, saida_path: str, colab_url: str) -> bool:
    """Envia a foto e áudio para a API do Colab e baixa o vídeo hiper-realista gerado."""
    try:
        colab_url = colab_url.rstrip("/")
        endpoint = f"{colab_url}/api/predict" if not colab_url.endswith("/api/predict") else colab_url

        print(f"\n> [avatar-neural] Conectando ao Google Colab GPU ({colab_url})...")
        print(f"> [avatar-neural] Enviando foto ({Path(foto_path).name}) e áudio ({Path(mp3_path).name})...")

        # Verifica se o endpoint está respondendo
        req_ping = urllib.request.Request(colab_url, headers={"User-Agent": "Creator-Youtube/1.0"})
        with urllib.request.urlopen(req_ping, timeout=10) as resp:
            if resp.status not in (200, 301, 302):
                print(f"! [avatar-neural] Servidor Colab retornou status {resp.status}. Usando fallback local.")
                return False

        # Prepara requisição para a API Gradio do SadTalker / LivePortrait
        # Na interface Gradio, as chamadas /api/predict recebem data em JSON
        import base64
        with open(foto_path, "rb") as f_img:
            img_b64 = "data:image/png;base64," + base64.b64encode(f_img.read()).decode("utf-8")
        with open(mp3_path, "rb") as f_aud:
            aud_b64 = "data:audio/mp3;base64," + base64.b64encode(f_aud.read()).decode("utf-8")

        payload = {
            "data": [
                img_b64,     # source_image
                aud_b64,     # driven_audio
                "crop",      # preprocess (crop ou full)
                True,        # still mode (para estabilidade de shorts)
                True,        # use enhancer (GFPGAN para olhos e dentes perfeitos)
                1,           # batch size
                1.3          # expression scale (mais expressividade humana)
            ]
        }

        data_bytes = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            endpoint,
            data=data_bytes,
            headers={
                "Content-Type": "application/json",
                "User-Agent": "Creator-Youtube/1.0"
            }
        )

        print("> [avatar-neural] IA Neural do Colab renderizando sincronia labial e expressões humanas...")
        t0 = time.time()
        with urllib.request.urlopen(req, timeout=300) as response:
            res_json = json.loads(response.read().decode("utf-8"))
            video_url = None
            if "data" in res_json and len(res_json["data"]) > 0:
                item = res_json["data"][0]
                if isinstance(item, dict) and "name" in item:
                    video_url = f"{colab_url}/file={item['name']}"
                elif isinstance(item, str) and (item.startswith("http") or "/file=" in item):
                    video_url = item if item.startswith("http") else f"{colab_url}{item}"

            if not video_url:
                print("! [avatar-neural] Resposta da API do Colab não continha a URL do vídeo gerado.")
                return False

            print(f"> [avatar-neural] Baixando vídeo hiper-humanizado gerado em {time.time() - t0:.1f}s...")
            req_dl = urllib.request.Request(video_url, headers={"User-Agent": "Creator-Youtube/1.0"})
            with urllib.request.urlopen(req_dl, timeout=60) as dl, open(saida_path, "wb") as out_f:
                shutil.copyfileobj(dl, out_f)

            if os.path.exists(saida_path) and os.path.getsize(saida_path) > 1000:
                print(f"✓ [avatar-neural] Sucesso! Avatar com expressão humana gerado: {saida_path}")
                return True
            return False

    except Exception as e:
        print(f"! [avatar-neural] Falha ao comunicar com Colab ({e}). Alternando para o gerador local...")
        return False


def main(foto: str, mp3: str, saida: str):
    """
    Ponto de entrada único compatível com shorts_maker.py.
    Tenta primeiro gerar com IA Neural via Colab (se configurado).
    Se indisponível ou offline, usa a renderização local.
    """
    config = carregar_config_colab()
    colab_url = config.get("colab_url")
    modo = config.get("modo", "auto")

    sucesso = False
    if modo != "local" and colab_url:
        sucesso = gerar_avatar_via_colab(foto, mp3, saida, colab_url)

    if not sucesso:
        if colab_url:
            print("> [avatar] Colab offline. Usando Motor Ultra-Humanizado Local (v4)...")
        else:
            print("> [avatar] Motor Ultra-Humanizado Local (v4 - Fisiológico & 3D) em execução...")
        try:
            animar_local_fallback(foto, mp3, saida)
        except Exception as err:
            print(f"! [avatar] Erro no gerador local ({err}). Gerando apresentação estática profissional...")
            import imageio_ffmpeg
            ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
            cmd_fb = [
                ffmpeg, "-y", "-loop", "1", "-i", str(foto), "-i", str(mp3),
                "-c:v", "libx264", "-tune", "stillimage", "-preset", "ultrafast", "-crf", "20",
                "-c:a", "aac", "-b:a", "128k", "-pix_fmt", "yuv420p", "-shortest", str(saida)
            ]
            subprocess.run(cmd_fb, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


if __name__ == "__main__":
    if len(sys.argv) < 4:
        print("Uso: python robots/avatar_neural.py <foto.png> <voz.mp3> <saida.mp4>")
        sys.exit(1)
    main(*sys.argv[1:4])
