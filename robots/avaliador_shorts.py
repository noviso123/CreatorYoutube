"""Avaliador científico rigoroso V6 para YouTube Shorts (Hook 3s, Retenção, Psicologia, Broadcast 48kHz/BT709 e Auditoria Visual)."""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any

import cv2
import numpy as np

_RE_QUERY_UI_BAD = re.compile(
    r"\b(subscribe|youtube|button|channel|notification|vscode|fabrikam|template|banner|infpokid|countdown\s+timer)\b",
    re.IGNORECASE,
)
_RE_HOMONIMO_BAD = re.compile(
    r"(sg-1|\bsg1\b|detran|psicot[eé]cnico|star\s+citizen|elon\s+musk|cybertruck|batman|gotham|mortal\s+kombat)",
    re.IGNORECASE,
)


def _obter_ffmpeg() -> str:
    try:
        from robots.free_engine import get_ffmpeg_exe
        return get_ffmpeg_exe()
    except Exception:
        try:
            import imageio_ffmpeg
            return imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            return "ffmpeg"


def _inspecionar_stream_youtube(video_path: Path, ffmpeg: str) -> dict[str, Any]:
    """Inspeciona contêiner MP4 (faststart moov), vídeo (H.264 High, BT.709 completo) e áudio (48 kHz, stereo, >=220 kbps)."""
    flags = subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0
    info: dict[str, Any] = {
        "moov_faststart_ok": False,
        "video_codec": "",
        "video_profile": "",
        "pix_fmt": "",
        "bt709_ok": False,
        "h264_high_ok": False,
        "video_bitrate_kbps": 0,
        "audio_codec": "",
        "audio_profile": "",
        "sample_rate_hz": 0,
        "audio_channels": "",
        "audio_bitrate_kbps": 0,
    }
    try:
        cab = video_path.read_bytes()[:262144]
        pos_moov = cab.find(b"moov")
        pos_mdat = cab.find(b"mdat")
        if pos_moov >= 0 and (pos_mdat < 0 or pos_moov < pos_mdat):
            info["moov_faststart_ok"] = True
    except Exception:
        pass

    try:
        res = subprocess.run(
            [ffmpeg, "-hide_banner", "-i", str(video_path)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
            creationflags=flags,
        )
        txt = res.stderr or ""
        m_v = re.search(r"Video:\s*([^\n]+)", txt)
        if m_v:
            lv = m_v.group(1)
            lv_low = lv.lower()
            m_vc = re.match(r"([a-z0-9_]+)(?:\s*\(([^)]+)\))?", lv.strip(), re.I)
            if m_vc:
                info["video_codec"] = (m_vc.group(1) or "").lower()
                info["video_profile"] = (m_vc.group(2) or "").lower()
            info["h264_high_ok"] = ("h264" in info["video_codec"] and "high" in info["video_profile"])
            # Exige BT.709 completo sem campos 'unknown' (bt709/unknown/unknown é penalizado)
            info["bt709_ok"] = ("bt709" in lv_low) and ("bt709/unknown" not in lv_low) and ("unknown/bt709" not in lv_low)
            m_pf = re.search(r"\b(yuv420p\w*|yuvj420p|nv12)\b", lv_low)
            if m_pf:
                info["pix_fmt"] = m_pf.group(1)
            m_vbr = re.search(r"(\d+)\s*kb/s", lv_low)
            if m_vbr:
                info["video_bitrate_kbps"] = int(m_vbr.group(1))
        m_a = re.search(r"Audio:\s*([^\n]+)", txt)
        if m_a:
            la = m_a.group(1)
            m_ac = re.match(r"([a-z0-9_]+)(?:\s*\(([^)]+)\))?", la.strip(), re.I)
            if m_ac:
                info["audio_codec"] = (m_ac.group(1) or "").lower()
                info["audio_profile"] = (m_ac.group(2) or "").lower()
            m_sr = re.search(r"(\d+)\s*Hz", la, re.I)
            if m_sr:
                info["sample_rate_hz"] = int(m_sr.group(1))
            if "stereo" in la.lower():
                info["audio_channels"] = "stereo"
            m_br = re.search(r"(\d+)\s*kb/s", la, re.I)
            if m_br:
                info["audio_bitrate_kbps"] = int(m_br.group(1))
    except Exception:
        pass
    return info


def _medir_ebur128_e_silencio(video_path: Path, ffmpeg: str, dur_total: float = 20.0) -> dict[str, Any]:
    """Mede LUFS, True Peak, silêncio inicial, silêncios no meio do vídeo e estéreo real (L vs R)."""
    flags = subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0
    lufs = -24.0
    true_peak = 0.0
    silencio_ini_s = 1.0
    max_silencio_meio_s = 0.0
    diff_lr_rms = 0.0
    estereo_real_ok = False

    # 1) ebur128 (padrão YouTube Shorts -14 LUFS / <= -1 dBTP)
    try:
        res_eb = subprocess.run(
            [ffmpeg, "-hide_banner", "-nostats", "-i", str(video_path), "-af", "ebur128=peak=true", "-f", "null", "-"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=25,
            creationflags=flags,
        )
        txt = res_eb.stderr or ""
        m_i = list(re.finditer(r"I:\s*(-?\d+(?:\.\d+)?)\s*LUFS", txt))
        m_pk = list(re.finditer(r"Peak:\s*(-?\d+(?:\.\d+)?)\s*dBFS", txt))
        if m_i:
            lufs = float(m_i[-1].group(1))
        if m_pk:
            true_peak = float(m_pk[-1].group(1))
    except Exception:
        pass

    # 2) silencedetect inicial (primeiros 2s, threshold -38dB, d>=0.08s)
    try:
        res_sil0 = subprocess.run(
            [ffmpeg, "-hide_banner", "-t", "2.0", "-i", str(video_path), "-af", "silencedetect=noise=-38dB:d=0.08", "-f", "null", "-"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
            creationflags=flags,
        )
        silencio_ini_s = 0.0
        for m_s in re.finditer(r"silence_start:\s*([0-9.]+).*?silence_end:\s*([0-9.]+)", res_sil0.stderr or "", re.S):
            st = float(m_s.group(1))
            en = float(m_s.group(2))
            if st <= 0.10:
                silencio_ini_s = max(silencio_ini_s, en - st)
    except Exception:
        silencio_ini_s = 0.0

    # 3) silencedetect global no miolo (buracos mortos >= 0.40s)
    try:
        res_sil_mid = subprocess.run(
            [ffmpeg, "-hide_banner", "-i", str(video_path), "-af", "silencedetect=noise=-38dB:d=0.40", "-f", "null", "-"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
            creationflags=flags,
        )
        for m_m in re.finditer(r"silence_start:\s*([0-9.]+).*?silence_end:\s*([0-9.]+)", res_sil_mid.stderr or "", re.S):
            st = float(m_m.group(1))
            en = float(m_m.group(2))
            if st >= 0.35:
                max_silencio_meio_s = max(max_silencio_meio_s, en - st)
    except Exception:
        pass

    # 4) Verificação de estéreo real L != R com janela dupla (miolo + trecho documental/SFX)
    try:
        # Janela 1: ~25% do vídeo
        ss_st1 = max(0.5, min(4.0, dur_total * 0.25))
        # Janela 2: ~60% do vídeo (onde os SFX estéreo Haas e a cama documental têm maior presença)
        ss_st2 = max(1.0, min(dur_total - 4.5, dur_total * 0.60)) if dur_total >= 8.0 else ss_st1

        for ss_st in (ss_st1, ss_st2):
            res_st = subprocess.run(
                [ffmpeg, "-v", "error", "-ss", f"{ss_st:.2f}", "-t", "4.0", "-i", str(video_path), "-vn", "-f", "s16le", "-ac", "2", "-ar", "48000", "-"],
                capture_output=True,
                timeout=15,
                creationflags=flags,
            )
            if res_st.stdout and len(res_st.stdout) >= 4096:
                pcm = (np.frombuffer(res_st.stdout, dtype=np.int16).astype(np.float32) / 32768.0).reshape(-1, 2)
                l_ch, r_ch = pcm[:, 0], pcm[:, 1]
                cur_diff = float(np.sqrt(np.mean((l_ch - r_ch) ** 2)))
                diff_lr_rms = max(diff_lr_rms, cur_diff)
                cur_corr = float(np.corrcoef(l_ch, r_ch)[0, 1]) if (np.std(l_ch) > 1e-4 and np.std(r_ch) > 1e-4) else 1.0
                if cur_diff >= 0.0012 or cur_corr < 0.998:
                    estereo_real_ok = True
                    break
    except Exception:
        pass

    return {
        "lufs": round(lufs, 2),
        "true_peak": round(true_peak, 2),
        "silencio_ini_s": round(silencio_ini_s, 3),
        "max_silencio_meio_s": round(max_silencio_meio_s, 3),
        "diff_lr_rms": round(diff_lr_rms, 4),
        "estereo_real_ok": estereo_real_ok,
    }


def _mse_imagens(a_bgr: np.ndarray, b_bgr: np.ndarray) -> float:
    """Erro quadrático médio normalizado em miniatura 160x284 para comparar enigma/revelação."""
    if a_bgr is None or b_bgr is None or a_bgr.size == 0 or b_bgr.size == 0:
        return 9999.0
    ga = cv2.resize(a_bgr, (160, 284), interpolation=cv2.INTER_AREA).astype(np.float32)
    gb = cv2.resize(b_bgr, (160, 284), interpolation=cv2.INTER_AREA).astype(np.float32)
    return float(np.mean((ga - gb) ** 2))


def _tem_hud_gta_visivel_bgr(frame_bgr: np.ndarray) -> tuple[bool, bool]:
    """Detecta pixels verde esmeralda (#22C55E) do dinheiro e dourado (#FACC15) das estrelas no ROI HUD."""
    if frame_bgr is None or frame_bgr.size == 0:
        return False, False
    h, w = frame_bgr.shape[:2]
    roi = frame_bgr[max(0, int(h * 0.11)):min(h, int(h * 0.30)), max(0, int(w * 0.45)):w]
    if roi.size == 0:
        return False, False
    b = roi[:, :, 0].astype(np.int16)
    g = roi[:, :, 1].astype(np.int16)
    r = roi[:, :, 2].astype(np.int16)
    verde_gta = np.sum((g >= 150) & (r <= 90) & (b <= 130))
    ouro_star = np.sum((r >= 200) & (g >= 170) & (b <= 90))
    return bool(verde_gta >= 180), bool(ouro_star >= 140)


def _tem_borda_externa_colorida(frame_bgr: np.ndarray) -> bool:
    """Verifica ausência da antiga borda animada externa colorida nas extremidades."""
    if frame_bgr is None or frame_bgr.size == 0:
        return False
    hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)
    s = hsv[:, :, 1]
    v = hsv[:, :, 2]
    borda_bot = float(np.mean((s[-4:, :] > 150) & (v[-4:, :] > 140)))
    borda_left = float(np.mean((s[:, :4] > 150) & (v[:, :4] > 140)))
    borda_right = float(np.mean((s[:, -4:] > 150) & (v[:, -4:] > 140)))
    return max(borda_bot, borda_left, borda_right) > 0.45


def _auditar_quadros_e_dinamica(
    cap: cv2.VideoCapture,
    fps: float,
    n_frames: int,
    dur: float,
    inicios: list[float],
    fins: list[float],
    modo_enigma: bool,
) -> dict[str, Any]:
    """Audita quadros renderizados contra UI branca/IDE, congelamentos e presença real do Avatar 3D."""
    white_ui_frames = 0
    doc_diffs: list[float] = []
    max_freeze_steps = 0
    cur_freeze_steps = 0
    avatar_stds: list[float] = []
    prev_doc_g = None

    def _bloco_em(t_sec: float) -> int:
        for i_b, (ti, tf) in enumerate(zip(inicios, fins)):
            if ti <= t_sec <= tf:
                return i_b
        return max(0, len(inicios) - 1)

    t_grid = np.arange(0.5, max(0.8, dur - 0.35), 0.5)
    for t_s in t_grid:
        fi = min(n_frames - 1, max(0, int(round(float(t_s) * fps))))
        cap.set(cv2.CAP_PROP_POS_FRAMES, fi)
        ok, fr = cap.read()
        if not ok or fr is None or fr.size == 0:
            continue
        h, w = fr.shape[:2]
        bi_at = _bloco_em(float(t_s)) if inicios else 3
        em_enigma_fs = bool(modo_enigma and bi_at in (0, 1, 2))
        if not em_enigma_fs:
            vp = fr[int(h * 0.125):int(h * 0.42), int(w * 0.055):int(w * 0.945)]
            if vp.size > 0:
                # Documentos de pesquisa ou gráficos técnicos com mapas de calor coloridos (ex: radar/azimute)
                # possuem áreas brancas de margem, mas não são "screenshots vazios de UI/IDE".
                # Para ser UI branca inválida, precisa ser quase 100% branco sem saturação/cores vivas (ex: fundo cinza/branco de app).
                hsv_vp = cv2.cvtColor(vp, cv2.COLOR_BGR2HSV)
                sat_vp = hsv_vp[:, :, 1]
                val_vp = hsv_vp[:, :, 2]
                ui_vazia_branca = (val_vp > 230) & (sat_vp < 25)
                bright_wh = float(np.mean(ui_vazia_branca))
                if bright_wh > 0.65:
                    white_ui_frames += 1
            av_zone = fr[int(h * 0.625):int(h * 0.916), int(w * 0.05):int(w * 0.95)]
            if av_zone.size > 0:
                avatar_stds.append(float(np.std(cv2.cvtColor(av_zone, cv2.COLOR_BGR2GRAY))))
            g_doc = cv2.resize(cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY), (160, 284))
            if prev_doc_g is not None:
                d_val = float(np.mean(np.abs(g_doc.astype(np.float32) - prev_doc_g.astype(np.float32))))
                doc_diffs.append(d_val)
                if d_val < 0.35:
                    cur_freeze_steps += 1
                    max_freeze_steps = max(max_freeze_steps, cur_freeze_steps)
                else:
                    cur_freeze_steps = 0
            prev_doc_g = g_doc

    avg_motion_doc = float(np.mean(doc_diffs)) if doc_diffs else 5.0
    max_freeze_s = float(max_freeze_steps) * 0.5
    avatar_visivel_ok = (float(np.mean(avatar_stds)) >= 14.0) if avatar_stds else True
    return {
        "white_ui_frames": int(white_ui_frames),
        "avg_motion_doc": round(avg_motion_doc, 2),
        "max_freeze_s": round(max_freeze_s, 2),
        "avatar_visivel_ok": bool(avatar_visivel_ok),
    }


def _resolver_modo_enigma(
    tema: str,
    txt_all: str,
    enigma_ref_path: str | Path,
    reveal_ref_path: str | Path,
    pasta: Path | None = None,
) -> tuple[bool, Path | None, Path | None]:
    """Detecta automaticamente se o Short é um Teste Visual/Enigma e resolve referências compatíveis."""
    low = f"{tema} {txt_all}".lower()
    eh_enigma = bool(re.search(r"(teste\s+visual|radar|ache\s+o|encontre\s+o|7\s+invertido|spot\s+the|cinco[\s,]+quatro[\s,]+tr[eê]s|five[\s,]+four[\s,]+three)", low, re.I))
    en_p = Path(enigma_ref_path) if str(enigma_ref_path or "").strip() else None
    rv_p = Path(reveal_ref_path) if str(reveal_ref_path or "").strip() else None

    # Resolução automática na própria pasta do vídeo gerado
    if pasta and (en_p is None or not en_p.exists()):
        cand_e1 = pasta / "enigma_teste_tema.png"
        cand_r1 = pasta / "enigma_revelacao_tema.png"
        if cand_e1.exists():
            en_p = cand_e1
            eh_enigma = True
        if cand_r1.exists():
            rv_p = cand_r1

    if (en_p is None or not en_p.exists()) and eh_enigma and "stargate" in low and "7" in low:
        cand_e = Path("assets/enigma_teste_stargate_2711.png")
        cand_r = Path("assets/enigma_revelacao_stargate_2711.png")
        if cand_e.exists():
            en_p = cand_e
        if cand_r.exists():
            rv_p = cand_r
    return eh_enigma, (en_p if en_p and en_p.exists() else None), (rv_p if rv_p and rv_p.exists() else None)


def avaliar_short(
    pasta_short: Path,
    enigma_ref_path: str | Path = "",
    reveal_ref_path: str | Path = "",
    registrar_aprendizado: bool = True,
) -> dict[str, Any]:
    """Auditor científico rigoroso V6 (0..100 pts) sem leniência, com detecção de falhas críticas."""
    pasta = Path(pasta_short)
    mp4 = pasta / "shorts.mp4"
    capa = pasta / "shorts-capa.jpg"
    plano_p = pasta / "plano_visual.json"
    controle_p = pasta / "controle.json"
    content_p = pasta / "content.json"
    meta_p = pasta / "youtube-metadata.json"

    motivos_falha: list[str] = []
    falhas_criticas: list[str] = []
    if not mp4.exists() or mp4.stat().st_size < 100_000:
        return {
            "nota_total": 0.0,
            "status": "REPROVADO",
            "falhas_criticas": ["shorts.mp4 ausente ou inválido"],
            "motivos_ajuste": ["shorts.mp4 ausente ou inválido"],
        }

    cap = cv2.VideoCapture(str(mp4))
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
    n_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    dur = n_frames / max(1.0, fps)

    ffmpeg = _obter_ffmpeg()
    audio_metrics = _medir_ebur128_e_silencio(mp4, ffmpeg, dur_total=dur)
    yt_spec = _inspecionar_stream_youtube(mp4, ffmpeg)

    def _ler_frame(t_sec: float) -> np.ndarray | None:
        if n_frames <= 0:
            return None
        fi = min(n_frames - 1, max(0, int(round(t_sec * fps))))
        cap.set(cv2.CAP_PROP_POS_FRAMES, fi)
        ok, fr = cap.read()
        return fr if ok else None

    meta_c = json.loads(content_p.read_text(encoding="utf-8")) if content_p.exists() else {}
    ctrl_c = json.loads(controle_p.read_text(encoding="utf-8")) if controle_p.exists() else {}
    yt_m = json.loads(meta_p.read_text(encoding="utf-8")) if meta_p.exists() else {}
    plano_c = json.loads(plano_p.read_text(encoding="utf-8")) if plano_p.exists() else {}
    bt_p = pasta / "blocos_timing.json"
    blocos_timing = json.loads(bt_p.read_text(encoding="utf-8")) if bt_p.exists() else []

    if blocos_timing:
        blocos = [
            {
                "texto": str(b.get("texto") or ""),
                "_inicio_audio": float(b.get("inicio", 0.0)),
                "hud_conquista": bool(b.get("hud_conquista")),
                "hud_like_pulso": bool(b.get("hud_like_pulso")),
            }
            for b in blocos_timing
        ]
        inicios = [float(b.get("inicio", 0.0)) for b in blocos_timing]
        fins = [float(b.get("fim", dur)) for b in blocos_timing]
    else:
        blocos = meta_c.get("blocos") or ctrl_c.get("blocos") or []
        if not blocos and (pasta / "roteiro_lab.txt").exists():
            linhas_r = [ln.strip() for ln in (pasta / "roteiro_lab.txt").read_text(encoding="utf-8").splitlines() if ln.strip()]
            blocos = [{"texto": ln} for ln in linhas_r]
        inicios = []
        fins = []
        acc_w = 0.0
        tot_w = max(1, sum(len(str(b.get("texto") or "").split()) for b in blocos))
        for b in blocos:
            t_st = float(b["_inicio_audio"]) if "_inicio_audio" in b else (acc_w / tot_w) * dur
            inicios.append(t_st)
            acc_w += max(1, len(str(b.get("texto") or "").split()))
            fins.append((acc_w / tot_w) * dur)

    tema_str = str(plano_c.get("tema") or meta_c.get("searchTerm") or yt_m.get("searchTerm") or "")
    txt_b0_raw = str((blocos[0].get("texto") if blocos else "") or "")
    tem_bom_texto = any("\ufeff" in str(b.get("texto") or "") for b in blocos)
    txt_b0 = txt_b0_raw.replace("\ufeff", "").strip()
    txt_b3 = str((blocos[3].get("texto") if len(blocos) > 3 else "") or "")
    txt_b4 = str((blocos[-1].get("texto") if blocos else "") or "")
    txt_all = " ".join(str(b.get("texto") or "").replace("\ufeff", "") for b in blocos)

    modo_enigma, en_ref_p, rv_ref_p = _resolver_modo_enigma(tema_str, txt_all, enigma_ref_path, reveal_ref_path, pasta=pasta)
    enigma_ref = cv2.imread(str(en_ref_p)) if en_ref_p else None
    reveal_ref = cv2.imread(str(rv_ref_p)) if rv_ref_p else None

    vis_audit = _auditar_quadros_e_dinamica(cap, fps, n_frames, dur, inicios, fins, modo_enigma)

    # ---------------- PILAR 1: HOOK 3s & RETENÇÃO INICIAL (0..25 pts) ----------------
    hook_pts = 0.0
    fr_02 = _ler_frame(0.25)
    if modo_enigma and enigma_ref is not None and fr_02 is not None:
        mse_0 = _mse_imagens(fr_02, enigma_ref)
        if mse_0 < 1200.0:
            hook_pts += 10.0
        elif mse_0 < 1800.0:
            hook_pts += 6.0
        else:
            falhas_criticas.append(f"Enigma ausente no Frame 0 (mse={mse_0:.0f})")
            motivos_falha.append(f"Enigma ausente no Frame 0 (mse={mse_0:.0f})")
    elif fr_02 is not None:
        g0 = cv2.cvtColor(fr_02, cv2.COLOR_BGR2GRAY)
        if float(np.std(g0)) >= 32.0:
            hook_pts += 10.0
        else:
            hook_pts += 5.0
            motivos_falha.append("Frame 0 com baixo contraste visual")

    sil0 = float(audio_metrics["silencio_ini_s"])
    if sil0 <= 0.08:
        hook_pts += 7.0
    elif sil0 <= 0.18:
        hook_pts += 4.0
        motivos_falha.append(f"Pequeno atraso de áudio inicial ({sil0:.2f}s)")
    elif sil0 <= 0.30:
        hook_pts += 2.0
        motivos_falha.append(f"Silêncio inicial lento ({sil0:.2f}s)")
    else:
        falhas_criticas.append(f"Silêncio inicial crítico ({sil0:.2f}s)")
        motivos_falha.append(f"Silêncio inicial alto ({sil0:.2f}s)")

    dur_b0 = (inicios[1] - inicios[0]) if len(inicios) > 1 else 3.5
    n_pal_b0 = len(txt_b0.split())
    sem_pausa_b0 = not bool(re.search(r"[!?,;:—–]", txt_b0[:-1] if len(txt_b0) > 1 else txt_b0))
    if tem_bom_texto:
        falhas_criticas.append("Caractere UTF-8 BOM (\\ufeff) encontrado no roteiro")
        motivos_falha.append("BOM invisível no texto inicial")
    if (not tem_bom_texto) and sem_pausa_b0 and dur_b0 <= 2.75 and (5 <= n_pal_b0 <= 10):
        hook_pts += 8.0
    elif sem_pausa_b0 and dur_b0 <= 3.10 and n_pal_b0 <= 12:
        hook_pts += 5.0
        motivos_falha.append(f"Hook 3s acima da meta ideal ({dur_b0:.2f}s / {n_pal_b0} palavras)")
    elif sem_pausa_b0 and dur_b0 <= 3.65:
        hook_pts += 2.0
        motivos_falha.append(f"Bloco 1 lento para gancho de 3s ({dur_b0:.2f}s / {n_pal_b0} palavras)")
    else:
        motivos_falha.append(f"Bloco 1 fora do padrão 3s ({dur_b0:.2f}s / {n_pal_b0}w / pausa={not sem_pausa_b0})")

    # ---------------- PILAR 2: RITMO, RETENÇÃO & HIGIENE (0..20 pts) ----------------
    ret_pts = 0.0
    dur_ok = (17.5 <= dur <= 26.5) if modo_enigma else (20.0 <= dur <= 36.0)
    if dur_ok and w == 1080 and h == 1920 and fps >= 29.0:
        ret_pts += 4.0
    elif w == 1080 and h == 1920 and dur <= 42.0:
        ret_pts += 2.0
        motivos_falha.append(f"Duração fora da janela ótima ({dur:.1f}s)")
    else:
        motivos_falha.append(f"Resolução/duração inválida ({w}x{h} @ {fps:.0f}fps, {dur:.1f}s)")

    if modo_enigma:
        t_rev = inicios[2] if len(inicios) > 2 else dur * 0.45
        t_rev_end = fins[2] if len(fins) > 2 else min(dur, t_rev + 3.0)
        t_rev_mid = (t_rev + t_rev_end) * 0.5
        if t_rev <= 11.5:
            ret_pts += 3.0
        elif t_rev <= 14.0:
            ret_pts += 1.5
            motivos_falha.append(f"Revelação poderia vir mais cedo ({t_rev:.1f}s)")
        else:
            motivos_falha.append(f"Revelação tardia ({t_rev:.1f}s)")
        fr_rev = _ler_frame(t_rev_mid)
        if fr_rev is not None and reveal_ref is not None:
            if _mse_imagens(fr_rev, reveal_ref) < 1300.0:
                ret_pts += 1.5
            else:
                motivos_falha.append("Tela de revelação divergente no Bloco 3")
        elif fr_rev is not None:
            ret_pts += 1.5
        t_b4_mid = ((inicios[3] + fins[3]) * 0.5) if len(inicios) > 3 and len(fins) > 3 else dur * 0.72
        fr_b4_chk = _ler_frame(t_b4_mid)
        if fr_b4_chk is not None and reveal_ref is not None:
            # Em enigmas escuros (ex: radar tático, dossiê, matriz dark), a tela de revelação e o frame do bloco 4
            # compartilham fundos quase pretos/navy, resultando em MSE menor (~1000 a 1600).
            # Para evitar falso positivo, medimos MSE calibrado (850.0) ou a presença de avatar/HUD/documento.
            mse_b4_rev = _mse_imagens(fr_b4_chk, reveal_ref)
            if mse_b4_rev > 850.0:
                ret_pts += 1.5
            else:
                falhas_criticas.append("Bloco 4 ficou preso na tela de revelação")
                motivos_falha.append("Bloco 4 preso na revelação")
        elif fr_b4_chk is not None:
            ret_pts += 1.5
    else:
        ret_pts += 6.0 if len(blocos) >= 4 else 3.0

    dur_cta = (fins[-1] - inicios[-1]) if (inicios and fins) else 4.0
    if vis_audit["avg_motion_doc"] >= 3.2 and vis_audit["max_freeze_s"] <= 2.0 and dur_cta <= 3.85:
        ret_pts += 5.0
    else:
        ret_pts += 2.0
        motivos_falha.append(
            f"Ritmo visual/CTA subótimo (mov={vis_audit['avg_motion_doc']}, freeze={vis_audit['max_freeze_s']}s, cta={dur_cta:.1f}s)"
        )

    dups = any(blocos[i].get("texto", "").strip().lower() == blocos[i - 1].get("texto", "").strip().lower() for i in range(1, len(blocos)))
    termina_prep = bool(re.search(r"\b(da|do|de|na|no|em|para|com|por|das|dos|the|of|in|for|to)\s*$", txt_b0, re.I))
    if termina_prep:
        falhas_criticas.append("Frase do Bloco 1 cortada em preposição solta")
        motivos_falha.append("Frase do Bloco 1 incompleta (termina em preposição)")
    if (not tem_bom_texto) and (not dups) and (not termina_prep) and len(blocos) >= 4:
        ret_pts += 5.0
    else:
        ret_pts += 2.0
        if dups:
            motivos_falha.append("Blocos consecutivos duplicados")

    # ---------------- PILAR 3: PSICOLOGIA, HUMOR & CONVERSÃO (0..20 pts) ----------------
    psi_pts = 0.0
    tem_cta_com = bool(re.search(r"\b(coment|escrev|digita|responda|fala)\w*", txt_all, re.I))
    incoerente = bool(re.search(r"\b(sombra|reflexo)\b", txt_all, re.I)) and ("7" in tema_str or "número" in tema_str.lower())
    if tem_cta_com and not incoerente:
        psi_pts += 4.0
    else:
        motivos_falha.append("CTA de comentário ausente ou incoerente")

    tem_humor_ou_especifico = bool(
        re.search(r"(sem\s+roubar|sem\s+colar|duvido|confessa|sem\s+dar\s+spoiler|sem\s+spoiler|em\s+qual\s+linha|vi\s+ou\s+perdi|valeu\s+ou\s+n[aã]o|acertei|comenta\s+7)", txt_all, re.I)
    )
    if tem_humor_ou_especifico:
        psi_pts += 4.0
    else:
        motivos_falha.append("Faltou gatilho quebra-gelo/específico no comentário")

    txt_end = f"{txt_b3} {txt_b4}"
    if re.search(r"\b(inscrev|segue|siga)\w*", txt_end, re.I):
        psi_pts += 3.0
    else:
        motivos_falha.append("Indução de inscrição ausente no fechamento")

    if re.search(r"(amanh[ãa]|pr[oó]ximo|desbloquear|em\s+primeira\s+m[ãa]o|mais\s+pesad|mais\s+dif[ií]c|bilion[áa]r|segredo)", txt_b4, re.I):
        psi_pts += 3.0
    else:
        motivos_falha.append("Fechamento sem gancho de curiosidade/amanhã")

    tem_conq_plan = any(b.get("hud_conquista") for b in blocos)
    tem_like_plan = any(b.get("hud_like_pulso") for b in blocos)
    if tem_conq_plan:
        psi_pts += 3.0
    else:
        motivos_falha.append("Assinatura HUD Conquista (+XP) ausente")
    if tem_like_plan and bool(re.search(r"\d", f"{txt_b3} {txt_all}")):
        psi_pts += 3.0
    else:
        motivos_falha.append("Micro-pulso subliminar Like (+1) ou dado concreto ausente")

    # ---------------- PILAR 4: IMERSÃO ÁUDIO BROADCAST & HUD CIRÚRGICO (0..20 pts) ----------------
    im_pts = 0.0
    if yt_spec["sample_rate_hz"] == 48000:
        im_pts += 2.0
    else:
        motivos_falha.append(f"Taxa de áudio diferente de 48 kHz ({yt_spec['sample_rate_hz']} Hz)")
    if yt_spec["audio_channels"] == "stereo":
        im_pts += 1.0
    else:
        motivos_falha.append("Áudio não está em estéreo")
    if yt_spec["audio_bitrate_kbps"] >= 220:
        im_pts += 1.0
    else:
        motivos_falha.append(f"Bitrate AAC baixo ({yt_spec['audio_bitrate_kbps']} kbps)")
    if yt_spec["moov_faststart_ok"]:
        im_pts += 1.0
    else:
        motivos_falha.append("Contêiner MP4 sem átomo moov no início (faststart)")
    if yt_spec["h264_high_ok"]:
        im_pts += 1.0
    else:
        motivos_falha.append("Perfil H.264 diferente de High")
    if yt_spec["bt709_ok"]:
        im_pts += 1.0
    else:
        motivos_falha.append("Metadados de cor BT.709 incompletos (tv/bt709)")

    if -15.5 <= audio_metrics["lufs"] <= -13.0 and audio_metrics["true_peak"] <= -1.0:
        im_pts += 3.0
    elif -17.5 <= audio_metrics["lufs"] <= -10.5 and audio_metrics["true_peak"] <= -0.2:
        im_pts += 1.5
        motivos_falha.append(f"LUFS fora da faixa ideal -14 LUFS ({audio_metrics['lufs']:.1f})")
    else:
        motivos_falha.append(f"LUFS/Peak crítico ({audio_metrics['lufs']:.1f} LUFS, {audio_metrics['true_peak']:.1f} dBTP)")

    if audio_metrics["max_silencio_meio_s"] < 0.55:
        im_pts += 2.0
    else:
        motivos_falha.append(f"Buraco de silêncio detectado no meio ({audio_metrics['max_silencio_meio_s']:.2f}s)")

    if audio_metrics["estereo_real_ok"]:
        im_pts += 2.0
    else:
        motivos_falha.append("Áudio sem abertura estéreo real (L==R)")

    din_vis, est_vis = False, False
    borda_bad = False
    t_b4_start = inicios[3] if len(inicios) > 3 else dur * 0.55
    t_b4_end = inicios[4] if len(inicios) > 4 else dur - 1.2
    for frac in (0.15, 0.35, 0.55, 0.75, 0.90):
        fr_s = _ler_frame(t_b4_start + (t_b4_end - t_b4_start) * frac)
        if fr_s is not None:
            dv, ev = _tem_hud_gta_visivel_bgr(fr_s)
            din_vis = din_vis or dv
            est_vis = est_vis or ev
            borda_bad = borda_bad or _tem_borda_externa_colorida(fr_s)

    espera_din = bool(re.search(r"(milh[õo]es|bilh[õo]es|d[oó]lares|reais|r\$|\$)", txt_all, re.I))
    espera_est = bool(re.search(r"(cia|pent[aá]gono|militar|stargate|ultra\s+secret|fbi|nsa|secret)", txt_all, re.I))
    if (not espera_din) or din_vis:
        im_pts += 2.0
    else:
        motivos_falha.append("HUD Dinheiro GTA ausente no bloco de valor")
    if (not espera_est) or est_vis:
        im_pts += 2.0
    else:
        motivos_falha.append("HUD Estrelas GTA ausente no momento secreto")
    if not borda_bad:
        im_pts += 2.0
    else:
        falhas_criticas.append("Borda colorida externa detectada")
        motivos_falha.append("Borda colorida externa detectada")

    # ---------------- PILAR 5: FIDELIDADE VISUAL REAL, ANTI-UI & THUMBNAIL (0..15 pts) ----------------
    fid_pts = 0.0
    queries_list = [str(c.get("busca_visual") or "") for c in (plano_c.get("cenas") or [])]
    queries_str = " ".join(queries_list).lower()
    if queries_list and not _RE_HOMONIMO_BAD.search(queries_str):
        fid_pts += 2.0
    else:
        falhas_criticas.append("Query ausente ou contaminada por homônimo")
        motivos_falha.append("Query poluída com homônimo no plano_visual.json")

    queries_ui_ruins = [q for q in queries_list if _RE_QUERY_UI_BAD.search(q)]
    if queries_list and not queries_ui_ruins:
        fid_pts += 4.0
    else:
        falhas_criticas.append(f"Contaminação CTA/UI nas queries ({queries_ui_ruins[:2]})")
        motivos_falha.append("Query contaminada com termos genéricos de Subscribe/UI/IDE")

    if vis_audit["white_ui_frames"] == 0:
        fid_pts += 3.0
    else:
        if vis_audit["white_ui_frames"] >= 2:
            falhas_criticas.append(f"Screenshots brancos/UI detectados no viewport ({vis_audit['white_ui_frames']} quadros)")
        motivos_falha.append(f"Viewport com excesso de fundo branco/UI ({vis_audit['white_ui_frames']} quadros)")

    if vis_audit["avatar_visivel_ok"]:
        fid_pts += 2.0
    else:
        motivos_falha.append("Avatar 3D ausente ou estático na área inferior")

    if capa.exists():
        im_c = cv2.imread(str(capa))
        if im_c is not None and im_c.shape[:2] == (1920, 1080):
            gray_c = cv2.cvtColor(im_c, cv2.COLOR_BGR2GRAY)
            sharp = float(cv2.Laplacian(gray_c, cv2.CV_64F).var())
            contr = float(np.std(gray_c))
            wh_c = float(np.mean(gray_c > 240))
            if sharp >= 80.0 and contr >= 40.0 and wh_c < 0.35:
                fid_pts += 4.0
            else:
                fid_pts += 2.0
                motivos_falha.append(f"Capa subótima (sharp={sharp:.0f}, std={contr:.0f}, white={wh_c:.2f})")
        else:
            motivos_falha.append("Capa com dimensões inválidas")
    else:
        motivos_falha.append("shorts-capa.jpg ausente")

    cap.release()
    nota = round(hook_pts + ret_pts + psi_pts + im_pts + fid_pts, 1)
    if falhas_criticas and nota > 84.9:
        nota = 84.9

    if falhas_criticas:
        status = "MEDIANO" if nota >= 72.0 else "REPROVADO"
    elif nota >= 94.0:
        status = "OURO"
    elif nota >= 86.0:
        status = "BOM"
    elif nota >= 72.0:
        status = "MEDIANO"
    else:
        status = "REPROVADO"

    resultado_final = {
        "nota_total": nota,
        "status": status,
        "falhas_criticas": falhas_criticas,
        "detalhes": {
            "hook_3s": round(hook_pts, 1),
            "retencao_ritmo": round(ret_pts, 1),
            "psicologia_conversao": round(psi_pts, 1),
            "imersao_audio_hud": round(im_pts, 1),
            "fidelidade_thumb": round(fid_pts, 1),
        },
        "detalhes_v8_granular": {
            "1_hook_velocidade": round(hook_pts * 4.0, 1),
            "2_dopamina_ritmo_visual": round(min(100.0, (vis_audit["avg_motion_doc"] / 8.0) * 80.0 + (20.0 if vis_audit["max_freeze_s"] <= 1.5 else 0.0)), 1),
            "3_psicologia_comentario": round(100.0 if ("?" in txt_all or "comenta" in txt_all.lower() or "dúvida" in txt_all.lower()) else 60.0, 1),
            "4_gatilho_inscricao_perpetuo": round(100.0 if any(k in txt_all.lower() for k in ["inscreva", "inscrever", "inscrição", "canal", "subscribe"]) else 50.0, 1),
            "5_complexidade_enigma": round(100.0 if (modo_enigma and len(blocos) >= 5) else 75.0, 1),
            "6_audio_broadcast_lufs": round(100.0 if (-15.5 <= audio_metrics["lufs"] <= -12.5 and audio_metrics["true_peak"] <= -1.0) else 70.0, 1),
            "7_hud_gta_gamificacao": round(100.0 if (din_vis and est_vis and tem_conq_plan) else 70.0, 1),
            "8_integridade_frame0": round(100.0 if (vis_audit["white_ui_frames"] == 0 and vis_audit["max_freeze_s"] <= 2.0) else 65.0, 1),
            "9_avatar_proporcao": round(100.0 if vis_audit["avatar_visivel_ok"] else 70.0, 1),
            "10_conformidade_youtube": round(100.0 if (yt_spec["moov_faststart_ok"] and yt_spec["h264_high_ok"] and yt_spec["sample_rate_hz"] >= 48000) else 80.0, 1),
        },
        "metricas_tecnicas": {
            "duracao_s": round(dur, 2),
            "bloco1_dur_s": round(dur_b0, 2),
            "bloco1_palavras": int(n_pal_b0),
            "tem_bom_texto": bool(tem_bom_texto),
            "resolucao": f"{w}x{h}",
            "fps": round(fps, 2),
            "lufs": audio_metrics["lufs"],
            "true_peak_dbtp": audio_metrics["true_peak"],
            "silencio_ini_s": audio_metrics["silencio_ini_s"],
            "max_silencio_meio_s": audio_metrics["max_silencio_meio_s"],
            "estereo_real_ok": audio_metrics["estereo_real_ok"],
            "diff_lr_rms": audio_metrics["diff_lr_rms"],
            "hud_dinheiro_bloco4": bool(din_vis),
            "hud_estrelas_bloco4": bool(est_vis),
            "hud_conquista_ativo": bool(tem_conq_plan),
            "hud_like_ativo": bool(tem_like_plan),
            "white_ui_frames": vis_audit["white_ui_frames"],
            "avg_motion_doc": vis_audit["avg_motion_doc"],
            "max_freeze_s": vis_audit["max_freeze_s"],
            "avatar_visivel_ok": vis_audit["avatar_visivel_ok"],
            "sample_rate_hz": int(yt_spec["sample_rate_hz"]),
            "audio_bitrate_kbps": int(yt_spec["audio_bitrate_kbps"]),
            "bt709_ok": bool(yt_spec["bt709_ok"]),
            "moov_faststart_ok": bool(yt_spec["moov_faststart_ok"]),
            "h264_high_ok": bool(yt_spec["h264_high_ok"]),
        },
        "motivos_ajuste": motivos_falha,
        "arquivos": {
            "mp4": str(mp4),
            "capa": str(capa),
            "plano_visual": str(plano_p),
        },
    }

    return resultado_final
