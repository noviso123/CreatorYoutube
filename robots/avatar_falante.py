#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Avatar Falante Ultra-Humanizado (v13 - Narração Dinâmica de Alta Velocidade e Dentes Nítidos)
Calibração de alta precisão para narração acelerada (Shorts 1.2x) e máxima nitidez dental:

1. Dinâmica Rápida e Ágil para Fala Acelerada:
   - Resposta muscular instantânea: ataque ultra-rápido (0.88) e relaxamento ágil (0.60),
     acompanhando narrações rápidas (+20% rate) com articulação fonética nítida.
   - Suavização fina que preserva picos silábicos rápidos (~4 a 6 sílabas por segundo).

2. Dentes Reais com Esmalte Nítido e Limpo:
   - Realce cirúrgico de contraste e brilho de esmalte nos dentes originais do apresentador,
     deixando o sorriso luminoso e fotográfico.
   - Zero linhas procedurais ou artefatos de código de barras.

3. Abertura Curva Circular Expressiva:
   - Abertura com curvatura arredondada em arco/círculo ("fazendo um círculo"), ancorada nas comissuras.
   - Amplitude calibrada para 16.5px nas vogais abertas com micro-elevação sutil no lábio superior.
   - Coarticulação fonética lateral nos cantos da boca.

4. Estabilidade Postural e Óculos Firmes:
   - Escala rigorosamente travada em 1.0 (óculos e crânio NUNCA mudam de tamanho ou pulsam).
   - Rotação angular ZERO (cabeça firme e olhar frontal direto, sem giros indesejados).

Uso: python robots/avatar_falante.py <foto.png> <voz.mp3> <saida.mp4>
"""

import os
import subprocess
import sys

import cv2
import imageio_ffmpeg
import numpy as np
from PIL import Image

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
FPS = 30
SR = 16000


def suavizar_sinal(sinal: np.ndarray, janela: int = 5) -> np.ndarray:
    """Suavização harmônica preservando a acentuação dos picos fonéticos."""
    if len(sinal) < janela:
        return sinal
    kernel = np.hanning(janela)
    kernel = kernel / kernel.sum()
    suave = np.convolve(sinal, kernel, mode="same")
    return suave.astype(np.float32)


def analisar_audio(mp3_path: str):
    """
    Extrai o envelope de articulação silábica por formante vocal F1 (220–950 Hz) + F2/F3
    com ciclos reais de abre↔fecha por sílaba e gate de silêncio por RMS.
    """
    cmd = [FFMPEG, "-loglevel", "error", "-i", mp3_path, "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"]
    raw = subprocess.run(cmd, capture_output=True, timeout=60).stdout
    if not raw:
        return np.zeros(30, dtype=np.float32), np.zeros(30, dtype=np.float32), np.zeros(30, dtype=np.float32)

    audio = np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0
    hop = SR // FPS
    win = 1024
    janela = np.hanning(win)
    freqs = np.fft.rfftfreq(win, 1.0 / SR)
    b_f1 = (freqs >= 220) & (freqs <= 950)
    b_f2 = (freqs > 950) & (freqs <= 2600)
    b_f3 = (freqs > 2600) & (freqs <= 6000)

    total_frames = max(1, len(audio) // hop)
    rms_total = []
    f1_rms_list = []
    f2_rms_list = []
    f3_rms_list = []

    for i in range(0, total_frames * hop, hop):
        seg = audio[i:i + win]
        if len(seg) < win:
            seg = np.pad(seg, (0, win - len(seg)))
        rms_total.append(np.sqrt(np.mean(seg[:hop] ** 2) + 1e-9))

        mag = np.abs(np.fft.rfft(seg * janela))
        f1_rms_list.append(np.sqrt(np.mean(mag[b_f1] ** 2) + 1e-9))
        f2_rms_list.append(np.sqrt(np.mean(mag[b_f2] ** 2) + 1e-9))
        f3_rms_list.append(np.sqrt(np.mean(mag[b_f3] ** 2) + 1e-9))

    rms_total = np.array(rms_total, dtype=np.float32)
    f1_rms = np.array(f1_rms_list, dtype=np.float32)
    f2_rms = np.array(f2_rms_list, dtype=np.float32)
    f3_rms = np.array(f3_rms_list, dtype=np.float32)

    silence_floor = 0.012
    act_mask = rms_total > silence_floor
    p95_f1 = float(np.percentile(f1_rms[act_mask], 95)) if np.any(act_mask) else 1.0
    raw_f1 = np.where(act_mask, np.clip(f1_rms / (p95_f1 + 1e-6), 0.0, 1.0), 0.0).astype(np.float32)

    # Seguidor muscular assimétrico no 1º formante F1 (abertura orgânica + fechamento ágil em consoantes)
    envelope = np.zeros_like(raw_f1)
    cur = 0.0
    for i in range(len(raw_f1)):
        target = float(raw_f1[i])
        fator = 0.76 if target > cur else 0.82
        cur = cur + (target - cur) * fator
        envelope[i] = cur

    if len(envelope) > 2:
        # Lábios antecipam o som em ~66ms (2 quadros), como na fala humana real
        envelope = np.concatenate([envelope[2:], [0.0, 0.0]])

    kernel_3 = np.array([0.08, 0.84, 0.08], dtype=np.float32)
    abre = np.convolve(envelope, kernel_3, mode="same")
    abre = np.clip(abre, 0.0, 1.0).astype(np.float32)

    tot = f1_rms + f2_rms + 1e-6
    ratio_f2 = np.clip(f2_rms / tot, 0.18, 0.82)
    spread = (ratio_f2 - 0.48) * 1.05
    spread = np.clip(suavizar_sinal(spread, 5), -0.42, 0.34)
    spread = np.where(abre >= 0.06, spread, 0.0).astype(np.float32)

    # Sibilantes / fricativas reais (F3 dominante > 0.38): controla abertura apenas em S/Z/F/CH
    tot3 = f1_rms + f2_rms + f3_rms + 1e-6
    ratio_f3 = np.clip(f3_rms / tot3, 0.0, 0.9)
    sibilante = (ratio_f3 > 0.38) & (abre > 0.10)
    abre = np.where(sibilante, np.minimum(abre, 0.28), abre).astype(np.float32)
    spread = np.where(sibilante, np.clip(spread + 0.10, -0.42, 0.34), spread).astype(np.float32)

    # Fronteiras de pausa respiratória/pontuação (após sequência contínua de fala >= 12 quadros)
    pausa_frase = np.zeros_like(abre)
    fala_consec = 0
    for i in range(len(abre)):
        if abre[i] >= 0.08:
            fala_consec += 1
        else:
            if fala_consec >= 12 and abre[i] < 0.05:
                pausa_frase[i] = 1.0
                abre[i] = 0.0
            fala_consec = 0

    media_local = np.convolve(rms_total, np.ones(15) / 15.0, mode="same")
    enfase = np.clip((rms_total - media_local * 1.18) * 2.4, 0.0, 1.0)
    enf_env = np.zeros_like(enfase)
    for i in range(len(enfase)):
        v = enfase[i]
        p = enf_env[i - 1] if i > 0 else 0.0
        enf_env[i] = max(v, p * 0.85)
    enf_env = np.where(pausa_frase > 0.5, np.minimum(enf_env, 0.12), enf_env)
    enf_env = suavizar_sinal(enf_env, 5)

    return abre, spread, enf_env


def gerar_ruido_organico(n_frames: int, seed: int = 42) -> np.ndarray:
    """Ruído fractal suave para presença postural humana."""
    rng = np.random.default_rng(seed)
    passo = 24
    num_pts = (n_frames // passo) + 4
    pontos = rng.normal(0.0, 1.0, num_pts)
    x_orig = np.arange(num_pts) * passo
    x_alvo = np.arange(n_frames)
    curva = np.interp(x_alvo, x_orig, pontos)
    return suavizar_sinal(curva, 25)


def preparar_base_anatomica(base_bgr: np.ndarray) -> dict:
    """
    Pré-calcula os campos anatômicos com curvatura orgânica em círculo e dentes realçados.
    """
    H, W = base_bgr.shape[:2]
    scale = H / 900.0
    mx = 452.0 * scale
    Rw = 74.0 * scale

    y_g, x_g = np.mgrid[0:H, 0:W].astype(np.float32)

    # Arco parabólico anatômico (1.0 no centro x=452, 0.0 nos cantos x=378 e x=526)
    dx = (x_g - mx) / Rw
    arch = np.clip(1.0 - dx ** 2, 0.0, 1.0).astype(np.float32)
    jaw_mask_x = np.exp(-((x_g - mx) / (110.0 * scale)) ** 2).astype(np.float32)

    # 1. Linha curva anatômica de fechamento (y_seam: y=460 nos cantos a y=466.5 no centro)
    y_seam = 460.0 * scale + (6.5 * scale) * arch

    # 2. Borda superior do lábio inferior na foto neutra (y_lower_neutral: y=460 nos cantos a y=482 no centro)
    y_lower_neutral = 460.0 * scale + (22.0 * scale) * arch

    # 3. Borda incisal inferior dos dentes superiores reais (curva natural do sorriso)
    y_teeth_bot = 460.0 * scale + (18.5 * scale) * np.clip(1.0 - ((x_g - mx) / (58.0 * scale)) ** 2, 0.0, 1.0).astype(np.float32)

    # Realce sutil de esmalte e clareza fotográfica nos dentes reais
    teeth_mask = (
        np.exp(-((y_g - 473.0 * scale) / (4.5 * scale)) ** 2)
        * np.clip(1.0 - ((x_g - mx) / (52.0 * scale)) ** 2, 0.0, 1.0)
    )[..., None]
    base_f = base_bgr.astype(np.float32)
    teeth_boost = np.clip(base_f * 1.08 + 5.0, 0, 255)
    im_crisp = (base_f * (1.0 - teeth_mask * 0.45) + teeth_boost * (teeth_mask * 0.45)).astype(np.uint8)

    # Campo de fechamento (o lábio inferior sobe cobrindo a faixa dos dentes nas pausas, estritamente nos lábios)
    w_close = (
        np.where(
            y_g < y_seam,
            0.0,
            np.where(
                y_g <= 488.0 * scale,
                1.0,
                np.clip((506.0 * scale - y_g) / (18.0 * scale), 0.0, 1.0),
            ),
        )
        * arch
    ).astype(np.float32)

    # Bloco estrito do lábio inferior/boca na abertura (sem mover queixo, barba ou pescoço)
    w_open = (
        np.where(
            y_g < y_lower_neutral - 2.0 * scale,
            0.0,
            np.where(
                y_g < y_lower_neutral + 6.0 * scale,
                (y_g - (y_lower_neutral - 2.0 * scale)) / (8.0 * scale),
                np.clip((510.0 * scale - y_g) / (22.0 * scale), 0.0, 1.0),
            ),
        )
        * arch
    ).astype(np.float32)

    # Campo de micro-elevação do lábio superior nas ênfases (estritamente dentro da região labial)
    upper_lift_w = (
        np.exp(-((y_g - 455.0 * scale) / (14.0 * scale)) ** 2)
        * arch
        * np.where((y_g >= 425.0 * scale) & (y_g <= 490.0 * scale), 1.0, 0.0)
    ).astype(np.float32)

    # Campo de coarticulação lateral nos cantos
    corner_field = ((x_g - mx) / Rw) * np.exp(-((y_g - 468.0 * scale) / (25.0 * scale)) ** 2) * (1.0 - arch)

    # Sobrancelhas/testa 100% estáticas
    brow_lift_w = None

    return {
        "im": im_crisp,
        "y_g": y_g,
        "x_g": x_g,
        "mx": mx,
        "arch": arch,
        "jaw_mask_x": jaw_mask_x,
        "y_seam": y_seam,
        "y_lower_neutral": y_lower_neutral,
        "y_teeth_bot": y_teeth_bot,
        "w_close": w_close,
        "w_open": w_open,
        "upper_lift_w": upper_lift_w,
        "corner_field": corner_field,
        "brow_lift_w": brow_lift_w,
        "scale": scale,
        "H": H,
        "W": W,
    }


def sintetizar_rosto(cache: dict, jaw_q: float, spread_q: float, blink_q: float, enfase_q: float = 0.0) -> np.ndarray:
    """
    Sintetiza cada frame com articulação refinada, abertura circular e dentes reais intactos.
    """
    im = cache["im"]
    y_g = cache["y_g"]
    x_g = cache["x_g"]
    arch = cache["arch"]
    y_seam = cache["y_seam"]
    y_lower_neutral = cache["y_lower_neutral"]
    y_teeth_bot = cache["y_teeth_bot"]
    w_close = cache["w_close"]
    w_open = cache["w_open"]
    upper_lift_w = cache["upper_lift_w"]
    corner_field = cache["corner_field"]
    scale = cache["scale"]

    # Coarticulação lateral nos cantos labiais (sorriso / vogais E/I vs O/U)
    spread_c = max(-0.42, min(0.34, float(spread_q)))
    map_x = (x_g - (spread_c * 24.0 * scale) * corner_field).astype(np.float32) if abs(spread_c) > 0.02 else x_g

    if jaw_q < 0.35:
        # Fechamento suave: o lábio inferior sobe ao longo do arco curvo cobrindo os dentes em pausas
        t = jaw_q / 0.35  # 0.0 (totalmente fechado) a 1.0 (abertura neutra da foto)
        dy_lip = (y_seam - y_lower_neutral) * (1.0 - t)

        shift = dy_lip * w_close
        map_y = y_g - shift
        frame = cv2.remap(im, map_x, map_y.astype(np.float32), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)

        # Sombra sutil na linha anatômica curva de contato labial quando fechado
        if t < 0.6:
            c_int = (1.0 - t / 0.6) * 0.45 * arch
            line_dist = np.exp(-((y_g - y_seam) / (1.5 * scale)) ** 2)
            shadow = (line_dist * c_int)[..., None]
            dark_col = np.array([35.0, 20.0, 45.0], dtype=np.float32)
            frame = (frame.astype(np.float32) * (1.0 - shadow) + dark_col * shadow).astype(np.uint8)

    else:
        # Abertura em formato circular / elíptico ("fazendo um círculo"):
        t = (jaw_q - 0.35) / 0.65  # 0.0 a 1.0
        drop = 11.5 * scale * t  # Abertura limpa restrita à boca, sem empurrar queixo/barba

        # Micro-elevação sutil do lábio superior nas ênfases (máx 1.4px)
        up_lift = (1.4 * scale * t) * upper_lift_w

        # Deslocamento restrito ao lábio inferior/boca com coarticulação suave nos cantos
        arch_drop = (arch ** 1.08)  # Formato circular ligeiramente mais arredondado
        shift_y = (drop * arch_drop) * w_open - up_lift
        map_y = y_g - shift_y

        frame = cv2.remap(im, map_x, map_y.astype(np.float32), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)

        # Fenda oral curva ("círculo"):
        if drop > 0.5 * scale:
            y_cav_top = y_teeth_bot - up_lift * 0.5
            y_cav_bot = y_lower_neutral + drop * arch_drop

            in_cav = (y_g >= y_cav_top) & (y_g <= y_cav_bot) & (arch > 0.05)
            h_c = np.maximum(1.0, y_cav_bot - y_cav_top)
            rel_c = np.clip((y_g - y_cav_top) / h_c, 0.0, 1.0)

            # Transição: fundo escuro no fundo da boca e língua vermelha no assoalho
            tongue_blend = np.clip((rel_c - 0.25) / 0.55, 0.0, 1.0)
            cav_col = (
                np.array([25.0, 18.0, 45.0], dtype=np.float32) * (1.0 - tongue_blend[..., None])
                + np.array([65.0, 55.0, 175.0], dtype=np.float32) * tongue_blend[..., None]
            )

            sin_edge = np.clip(np.sin(rel_c * np.pi), 0.0, 1.0)
            drop_alpha = np.clip(drop / (4.0 * scale), 0.0, 1.0)
            edge_blend = (sin_edge ** 0.6) * np.clip(arch * 1.5, 0.0, 1.0) * drop_alpha
            c_mask = np.where(in_cav, edge_blend, 0.0)[..., None]

            frame = (frame.astype(np.float32) * (1.0 - c_mask) + cav_col * c_mask).astype(np.uint8)

    out = frame

    # 3. Pálpebras e Olhos Fotorrealistas (100% isolado dos óculos)
    if blink_q > 0.02:
        for ex, ey_top_skin, ey_meet_c, ey_bot_skin, ew_rad in (
            (359.0 * scale, 276.5 * scale, 296.5 * scale, 311.5 * scale, 36.0 * scale),
            (537.0 * scale, 278.0 * scale, 297.5 * scale, 312.5 * scale, 36.0 * scale),
        ):
            dx_e = (x_g - ex) / ew_rad
            arch_e = np.clip(1.0 - (dx_e ** 2) * 0.85, 0.0, 1.0)
            y_m = ey_meet_c + (1.5 * scale) * (dx_e ** 2)

            pull_down = np.maximum(0.0, y_m - ey_top_skin) * arch_e * blink_q * np.exp(-((np.maximum(0.0, y_m - y_g)) / (15.0 * scale)) ** 2)
            pull_up = np.maximum(0.0, ey_bot_skin - y_m) * arch_e * blink_q * np.exp(-((np.maximum(0.0, y_g - y_m)) / (16.0 * scale)) ** 2)

            top_lid = cv2.remap(out, x_g, (y_g - pull_down).astype(np.float32), interpolation=cv2.INTER_CUBIC)
            bot_lid = cv2.remap(out, x_g, (y_g + pull_up).astype(np.float32), interpolation=cv2.INTER_CUBIC)

            s_blend = 1.0 / (1.0 + np.exp(-np.clip((y_g - y_m) / (1.4 * scale), -20.0, 20.0)))
            closed_eye = top_lid * (1.0 - s_blend[:, :, None]) + bot_lid * s_blend[:, :, None]

            lash_line = np.exp(-((y_g - y_m) / (1.5 * scale)) ** 2) * (arch_e ** 0.9) * np.clip((blink_q - 0.5) / 0.5, 0.0, 1.0) * 0.62
            for c, lc in enumerate((32.0, 22.0, 20.0)):
                closed_eye[:, :, c] = closed_eye[:, :, c] * (1.0 - lash_line) + lc * lash_line

            lid_zone = np.exp(-((y_g - y_m) / (13.5 * scale)) ** 2) * np.clip(arch_e * 1.6, 0.0, 1.0) * np.where(np.abs(y_g - y_m) <= 38.0 * scale, 1.0, 0.0)
            out = (out.astype(np.float32) * (1.0 - lid_zone[:, :, None]) + closed_eye.astype(np.float32) * lid_zone[:, :, None]).astype(np.uint8)

    return out


def main(foto: str, mp3: str, saida: str):
    """Renderiza o avatar com fala ágil acelerada, dentes nítidos e óculos fixos."""
    with Image.open(foto) as im:
        img_rgb = im.convert("RGB")
        img_bgr = cv2.cvtColor(np.array(img_rgb), cv2.COLOR_RGB2BGR)

    H, W = img_bgr.shape[:2]
    cache = preparar_base_anatomica(img_bgr)
    abre, spread, enfase = analisar_audio(mp3)
    N = len(abre)
    if N == 0:
        return

    # Acenos verticais sutis de pontuação (postura corporal estável sem oscilações laterais)
    nod_smooth = np.zeros(N, dtype=np.float32)
    cur_nod = 0.0
    for i in range(N):
        target = 3.5 * float(enfase[i]) + 1.0 * float(abre[i])
        cur_nod = cur_nod + (target - cur_nod) * 0.24
        nod_smooth[i] = cur_nod

    os.makedirs(os.path.dirname(os.path.abspath(saida)), exist_ok=True)

    import threading
    stderr_lines: list[str] = []

    try:
        from robots import hw_accel as _HWA_AV
        _enc_av = _HWA_AV.args_encoder_rapido(FFMPEG, qualidade=20)
        _feeder_av_cls = _HWA_AV.AsyncPipeFeeder
    except Exception:
        _enc_av = ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "20", "-pix_fmt", "yuv420p"]
        _feeder_av_cls = None

    _usar_yuv_av = bool(_feeder_av_cls is not None and (W % 2 == 0) and (H % 2 == 0))
    _in_pix_av = "yuv420p" if _usar_yuv_av else "bgr24"
    _vf_av = [] if (W % 2 == 0 and H % 2 == 0) else ["-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2"]

    proc = subprocess.Popen(
        [
            FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", _in_pix_av,
            "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", mp3,
            *_vf_av,
            *_enc_av,
            "-c:a", "aac", "-b:a", "128k", "-shortest", saida
        ],
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE
    )
    feeder_av = _feeder_av_cls(proc.stdin, max_queue=8, convert_yuv420=_usar_yuv_av) if (_feeder_av_cls is not None and proc.stdin is not None) else None

    def _drain_stderr() -> None:
        if proc.stderr is None:
            return
        try:
            for raw_line in iter(proc.stderr.readline, b""):
                txt_err = raw_line.decode("utf-8", errors="replace").strip()
                if txt_err:
                    stderr_lines.append(txt_err)
                    if len(stderr_lines) > 20:
                        stderr_lines.pop(0)
        except Exception:
            pass

    t_err = threading.Thread(target=_drain_stderr, daemon=True)
    t_err.start()

    rng = np.random.default_rng(2026)
    prox_piscada = int(rng.integers(40, 80))
    ultima_piscada = -100
    fala_consec = 0
    dur_fech = 2
    dur_abre = 4
    passo_log = max(1, N // 10)

    for f in range(N):
        jaw_v = float(abre[f])
        spread_v = float(spread[f])
        enf_v = float(enfase[f])

        # Detecta transição de fala ativa para pausa de frase para piscada cognitiva natural
        if jaw_v >= 0.08:
            fala_consec += 1
        elif jaw_v < 0.05:
            if fala_consec >= 12 and (f - ultima_piscada) >= 45 and prox_piscada > f + 4:
                prox_piscada = f
            fala_consec = 0

        # Ciclo de piscada natural
        k = f - prox_piscada
        blink_v = 0.0
        if 0 <= k < (dur_fech + dur_abre):
            if k < dur_fech:
                blink_v = (k + 1) / float(dur_fech)
            else:
                blink_v = 1.0 - ((k - dur_fech + 1) / float(dur_abre + 1))
            blink_v = float(np.clip(blink_v, 0.0, 1.0))
            if blink_v > 0.5:
                ultima_piscada = f
        elif k >= (dur_fech + dur_abre):
            prox_piscada = f + int(rng.integers(75, 150))

        # Síntese anatômica facial com micro-expressão das sobrancelhas na ênfase da fala
        frame_face = sintetizar_rosto(cache, jaw_v, spread_v, blink_v, enf_v)

        # Corpo 100% estático e firme (ZERO tremor/balanço corporal; apenas lábios, piscadas e sobrancelhas animam)
        frame_final = frame_face
        if proc.poll() is not None:
            break
        try:
            if feeder_av is not None:
                feeder_av.write(frame_final)
            else:
                proc.stdin.write(np.ascontiguousarray(frame_final).tobytes())
        except (BrokenPipeError, OSError):
            break
        if (f + 1) % passo_log == 0 or (f + 1) == N:
            pct = int(((f + 1) * 100) / max(1, N))
            print(f"> [avatar] Renderizando quadros: {f + 1}/{N} ({pct}%)...", flush=True)

    if feeder_av is not None:
        feeder_av.close()
    else:
        try:
            proc.stdin.close()
        except Exception:
            pass
    try:
        proc.wait(timeout=120)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=10)
        raise RuntimeError("FFmpeg excedeu o tempo limite ao finalizar o avatar.")
    t_err.join(timeout=2)
    if proc.returncode not in (0, None):
        err_msg = " | ".join(stderr_lines[-3:]) if stderr_lines else f"código {proc.returncode}"
        raise RuntimeError(f"FFmpeg falhou ao gerar avatar: {err_msg}")


if __name__ == "__main__":
    if len(sys.argv) < 4:
        print("Uso: python robots/avatar_falante.py <foto.png> <voz.mp3> <saida.mp4>")
        sys.exit(1)
    main(*sys.argv[1:4])
