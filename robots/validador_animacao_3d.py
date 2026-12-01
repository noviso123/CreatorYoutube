"""
Validador Anti-Congelamento de Animação 3D (OpenCV + NumPy)
Analisa um vídeo MP4 ou pasta de frames e garante que não existem
trechos estáticos/congelados maiores que o limite permitido.
"""

import os
import sys
import cv2
import numpy as np


def validar_video_animado(video_path: str, max_frames_congelados: int = 12, limiar_diff: float = 0.05) -> dict:
    """
    Percorre o vídeo frame a frame e mede a diferença média absoluta.
    Retorna {"aprovado": bool, "total_frames": int, "maior_sequencia_estatica": int, "motivo": str}.
    """
    if not os.path.exists(video_path):
        return {"aprovado": False, "total_frames": 0, "maior_sequencia_estatica": 0, "motivo": "Arquivo não encontrado"}

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        return {"aprovado": False, "total_frames": 0, "maior_sequencia_estatica": 0, "motivo": "Falha ao abrir vídeo"}

    prev_gray = None
    total = 0
    seq_estatica = 0
    maior_seq = 0

    while True:
        ret, frame = cap.read()
        if not ret:
            break
        total += 1
        gray = cv2.cvtColor(cv2.resize(frame, (270, 480)), cv2.COLOR_BGR2GRAY)
        if prev_gray is not None:
            diff = float(np.mean(cv2.absdiff(gray, prev_gray)))
            if diff < limiar_diff:
                seq_estatica += 1
                maior_seq = max(maior_seq, seq_estatica)
            else:
                seq_estatica = 0
        prev_gray = gray

    cap.release()
    aprovado = total > 0 and maior_seq <= max_frames_congelados
    motivo = "OK - Animação contínua verificada" if aprovado else f"REPROVADO: {maior_seq} frames consecutivos estáticos (limite {max_frames_congelados})"
    return {
        "aprovado": aprovado,
        "total_frames": total,
        "maior_sequencia_estatica": maior_seq,
        "motivo": motivo,
    }


if __name__ == "__main__":
    alvo = sys.argv[1] if len(sys.argv) > 1 else r"assets\episodio_01_animado\episodio_01_3d_animado_completo.mp4"
    res = validar_video_animado(alvo)
    print(res)
    sys.exit(0 if res["aprovado"] else 1)
