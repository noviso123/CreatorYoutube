#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Regras dos YouTube Shorts (100% sem IA) — usado por robots/shorts_maker.py

Corrige os pontos levantados na análise dos Shorts publicados:
  1. Tema repetido ........ histórico único (lê os 2 formatos antigos) + bloqueio de 60 dias
  2. Títulos .............. específicos, tirados do fato principal, sem repetir o mesmo molde
  3. Ritmo ................ dois regimes (regra 9/19 de docs/padroes-virais.md):
     narração/tutorial/glitch 17–46 cortes/min (cena 1,3–3,4 s); drama/vlog/
     entrevista 2–12 cortes/min (planos longos 20–30 s com push-in lento)
  4. Duração .............. POR FORMATO (decisão C2, 2026-12-06; ver
     FAIXAS_DURACAO_FORMATO): narração/tutorial 47–62 s; drama 48–62 s;
     mistério 60–120 s; vlog 60–120 s. Fim da faixa única 75–120 s.
  5. Legendas ............. 2–3 palavras inteiras, sincronizadas com a voz, palavra-chave colorida —
     SÓ com narração (decisão C3): drama/gag sem legenda grande; mistério sem
     legenda queimada; vlog legenda pequena; constelação amarela; glitch gigante ou nenhuma
  6. Foto em tela cheia ... recorte vertical 9:16 centrado no rosto/assunto + Ken Burns suave
  7. Avatar ............... maior, fora da área coberta pelos botões do YouTube, boca mais aberta
  9. Imagens seguras ...... Wikimedia primeiro; agências/sites oficiais/redes sociais bloqueados

Uso direto (teste):  python robots/shorts_regras.py "Rafael Câmara"   -> mostra roteiro e título
"""
from __future__ import annotations

import asyncio
import datetime as dt
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

try:
    import numpy as np          # só a renderização precisa; o histórico/roteiro funcionam sem
except Exception:               # pragma: no cover
    np = None

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
HIST = CONTENT / "historico-temas.json"
FUSO = dt.timezone(dt.timedelta(hours=-3))
UA = "video-maker-shorts/3.0 (https://github.com/filipedeschamps/video-maker; jhonatan.satiro youtube)"
CANAL = "@jhonatan.satiro"


# ==============================================================================
# FAIXAS DE DURAÇÃO POR FORMATO (decisão C2, 2026-12-06 — docs/padroes-virais.md
# regra 9; fim da faixa única 75–120 s). Fonte única: shorts_maker, validador
# pré-render, roteiro e suficiencia.json leem daqui.
# ==============================================================================
FAIXAS_DURACAO_FORMATO: dict[str, tuple[float, float]] = {
    "narracao": (47.0, 62.0),
    "tutorial": (47.0, 62.0),
    "glitch": (47.0, 62.0),
    "constelacao": (47.0, 62.0),
    "drama": (48.0, 62.0),
    "misterio": (60.0, 120.0),
    "vlog": (60.0, 120.0),
    "enigma": (47.0, 62.0),
    "short": (47.0, 120.0),
}

CANAL_FORMATO: dict[str, str] = {
    "jhonatansatiro1": "misterio",
    "jhonatan-diaadia": "vlog",
    "spot-the-glitch": "glitch",
    "constelacao-sistemica-terapia": "constelacao",
    "drama-shorts-play": "drama",
}


def formato_para_canal(canal_id: str | None = None) -> str:
    """Formato viral do canal (para faixa de duração, ritmo e legenda)."""
    cid = (canal_id or os.environ.get("VIDEO_MAKER_CHANNEL") or "").strip()
    return CANAL_FORMATO.get(cid, "narracao")


def faixa_duracao_para_formato(formato: str | None = None) -> tuple[float, float]:
    return FAIXAS_DURACAO_FORMATO.get((formato or "").strip().lower(), FAIXAS_DURACAO_FORMATO["short"])


def faixa_duracao_para_canal(canal_id: str | None = None) -> tuple[float, float]:
    return faixa_duracao_para_formato(formato_para_canal(canal_id))


# Enigma/teste visual: tela cheia por NO MÁXIMO 5 s (docs/avaliacao-shorts-2026-12-06.md
# §2.2 — o bloco inteiro parado de 16–19 s era o ponto de maior abandono).
ENIGMA_MAX_S = 5.0


def duracao_enigma_fs(inicio_bloco: float, fim_bloco: float) -> float:
    """Duração efetiva da tela cheia do enigma: o bloco, limitada a ENIGMA_MAX_S."""
    return round(min(ENIGMA_MAX_S, max(0.0, float(fim_bloco) - float(inicio_bloco))), 3)


# Palavras que nunca podem fechar um gancho nem um título (frase cortada no meio).
_STOPWORDS_FIM = {
    "da", "do", "de", "na", "no", "em", "para", "com", "por", "a", "o", "e", "que",
    "um", "uma", "das", "dos", "the", "of", "in", "on", "at", "to", "for", "an",
    "e", "ou", "mas", "se", "até", "ate", "sem", "sobre", "não", "nao",
}

_VERBOS_CONFLITO = (
    "humilha", "humilhou", "trai", "traiu", "expõe", "expoe", "expôs", "revela", "revelou",
    "descobre", "descobriu", "esconde", "escondeu", "rouba", "roubou", "mente", "mentiu",
    "ameaça", "ameaca", "ameaçou", "demite", "demitiu", "expulsa", "expulsou", "engana",
    "enganou", "choca", "chocou", "surpreende", "surpreendeu", "finalmente", "segredo",
    "erro", "glitch", "mistério", "misterio", "caught", "humiliates", "exposes", "reveals",
    "secret", "shocking", "banned", "hidden", "real", "verdade", "proibido", "proibida",
)

_RE_PT_MARKERS = re.compile(
    r"[ãõçáéíóúâêôà]|(?:\b(?:não|você|para|sobre|como|mais|também|entre|história|verdade|"
    r"neste|nesse|momento|assunto|aparece|alta|plataformas|mesmo|tempo|agora|ainda|isso|isto|"
    r"esse|essa|esta|este|aquele|aquela|com|sem|por|dos|das|nos|nas|aos|pelo|pela|uma|uns|umas|"
    r"que|onde|quando|porque|muito|pouco|antes|depois|sempre|nunca|pode|fazer|tudo|cada|"
    r"últimas|novidades)\b)",
    re.I,
)


def contem_portugues(texto: str) -> bool:
    """Detecta resto de português num texto que deveria estar em outro idioma."""
    return bool(_RE_PT_MARKERS.search(str(texto or "")))


def verificar_sem_portugues(blocos: list[dict], lang: str) -> None:
    """Trava de idioma (spot-the-glitch): blocos + SRT + título em en-US antes do TTS.

    Levanta ValueError com os blocos ofensores se restar português. Canais
    pt-BR passam direto (nada a verificar).
    """
    lang = (lang or "pt-BR").strip()
    if lang.lower().startswith("pt"):
        return
    ofensores: list[str] = []
    for i, b in enumerate(blocos or []):
        for campo in ("texto", "badge", "destaque"):
            val = str(b.get(campo) or "").strip()
            if val and contem_portugues(val):
                ofensores.append(f"bloco {i} [{campo}]: '{val[:80]}'")
    if ofensores:
        raise ValueError(
            f"TRADUÇÃO INCOMPLETA para {lang}: restou português em {len(ofensores)} campo(s) — "
            + "; ".join(ofensores[:5])
            + ". Traduza os blocos antes do TTS (o spot é en-US)."
        )


def gancho_frase_completa(texto: str, max_palavras: int = 9) -> str:
    """Reescreve o gancho como frase COMPLETA e curta (decisão 2026-12-06).

    Substitui o corte seco em 9 palavras do quality gate (que deixava o bloco 0
    terminado no meio da frase, ex. 'Mistérios não'). Acumula frases completas
    até o limite; se a primeira frase já passar do limite, usa a primeira
    oração (antes da vírgula); nunca devolve frase terminada em preposição ou
    stopword, e nunca corta no meio de uma frase — prefere o gancho inteiro
    (mesmo com 10–12 palavras) a um gancho quebrado.
    """
    t = re.sub(r"\s+", " ", str(texto or "")).strip()
    if not t:
        return t

    def _limpa_fim(frase: str) -> str:
        palavras = frase.strip().split()
        while len(palavras) > 4 and palavras[-1].lower().strip(",.;:!?") in _STOPWORDS_FIM:
            palavras.pop()
        return " ".join(palavras).strip().rstrip(",;:")

    sentencas = [s.strip() for s in re.split(r"(?<=[.!?…])\s+", t) if s.strip()]
    candidata = ""
    for s in sentencas:
        teste = (candidata + " " + s).strip() if candidata else s
        if len(teste.split()) > max_palavras:
            break
        candidata = teste
    if candidata and len(candidata.split()) >= 4:
        return _limpa_fim(candidata)
    # Primeira frase longa demais: tenta a primeira oração (antes da vírgula).
    primeira = sentencas[0] if sentencas else t
    oracao = re.split(r"[,;:—–]", primeira)[0].strip()
    op = oracao.split()
    if 5 <= len(op) <= max_palavras:
        return _limpa_fim(oracao)
    if len(op) > max_palavras:
        cortadas = op[:max_palavras]
        while len(cortadas) > 4 and cortadas[-1].lower().strip(",.;:!?") in _STOPWORDS_FIM:
            cortadas.pop()
        if len(cortadas) >= 5:
            return " ".join(cortadas)
    # Último recurso: a primeira frase inteira — longa, mas completa.
    return _limpa_fim(primeira)


def titulo_escrito_para_video(termo: str, blocos: list[dict] | None = None, fatos: dict | None = None) -> str:
    """Gera um título ESCRITO para o vídeo (≤50 chars, frase completa, verbo de
    conflito ou número) — nunca o tema cortado em 50 caracteres.

    Ordem: gancho (frase completa) → primeira frase de fato com número/conflito
    → tema encurtado na fronteira de frase. Sempre termina com palavra de
    conteúdo e tem 1 palavra em caixa alta (regra do playbook §5).
    """
    blocos = blocos or []
    candidatos: list[str] = []
    if blocos and str(blocos[0].get("texto") or "").strip():
        g = gancho_frase_completa(str(blocos[0]["texto"]), max_palavras=12)
        if 12 <= len(g) <= 50:
            candidatos.append(g)
    for b in (blocos[1:4] if len(blocos) > 1 else []):
        txt = str(b.get("texto") or "").strip()
        if not txt:
            continue
        primeira = re.split(r"[.!?…]", txt)[0].strip()
        oracao = re.split(r"[,;:—–]", primeira)[0].strip()
        if 15 <= len(oracao) <= 50 and (
            re.search(r"\d", oracao) or any(v in oracao.lower() for v in _VERBOS_CONFLITO)
        ):
            candidatos.append(oracao)
    tema = str(termo or "").strip()
    if tema:
        primeira_frase = re.split(r"[.!?…]", tema)[0].strip()
        if len(primeira_frase) <= 50:
            candidatos.append(primeira_frase)
    for cand in candidatos:
        c = re.sub(r"\s+", " ", cand).strip().rstrip(",;:")
        palavras = c.split()
        while len(palavras) > 3 and palavras[-1].lower().strip(",.;:!?") in _STOPWORDS_FIM:
            palavras.pop()
        c = " ".join(palavras)
        if 10 <= len(c) <= 50:
            # 1 palavra em caixa alta (a mais forte, ≥4 letras).
            destaque = next(
                (p for p in palavras if len(p.strip(",.;:!?")) >= 4 and p.lower() not in ("para", "sobre", "como", "onde", "quando")),
                None,
            )
            if destaque:
                c = re.sub(rf"\b{re.escape(destaque.strip(',.;:!?'))}\b", destaque.strip(",.;:!?").upper(), c, count=1, flags=re.I)
            return c[0].upper() + c[1:] if c else c
    return _cortar_titulo_50(tema or "Short")


def embutir_legenda_mov_text(mp4: Path, srt: Path, ffmpeg: str, lang: str = "pt-BR") -> bool:
    """Embute a faixa de legenda (mov_text) no MP4, além da legenda queimada.

    O .srt avulso não é importado sozinho pelo YouTube; sem a faixa embutida
    o espectador só recebe as legendas automáticas. Não re-encoda vídeo/áudio.
    """
    try:
        mp4 = Path(mp4)
        srt = Path(srt)
        if not mp4.exists() or mp4.stat().st_size < 1000:
            return False
        if not srt.exists() or srt.stat().st_size < 10:
            print(f"> [legendas] SRT ausente/pequeno ({srt.name}); faixa mov_text não embutida.")
            return False
        tmp = mp4.with_suffix(".cc.mp4")
        lang2 = (lang or "pt-BR").split("-")[0].lower() or "pt"
        creation = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        r = subprocess.run(
            [ffmpeg, "-y", "-loglevel", "error", "-i", str(mp4), "-i", str(srt),
             "-map", "0:v", "-map", "0:a", "-map", "1:0",
             "-c:v", "copy", "-c:a", "copy", "-c:s", "mov_text",
             "-metadata:s:s:0", f"language={lang2}",
             "-metadata:s:s:0", "title=Legendas",
             "-movflags", "+faststart", str(tmp)],
            capture_output=True, text=True, timeout=120, creationflags=creation,
        )
        if r.returncode == 0 and tmp.exists() and tmp.stat().st_size > 1000:
            os.replace(tmp, mp4)
            print(f"> [legendas] Faixa mov_text embutida em {mp4.name} ({lang2}).")
            return True
        tmp.unlink(missing_ok=True)
        print(f"> [legendas] Aviso: falha ao embutir mov_text ({(r.stderr or '').strip()[-160:]}).")
        return False
    except Exception as e:
        print(f"> [legendas] Aviso ao embutir mov_text: {e}")
        return False


def _normalizar_loudness_16db(ffmpeg: str, audio_path: Path) -> bool:
    """Normaliza a narração para −16 LUFS (±2 dB, regra 4 de docs/padroes-virais.md).

    Não muda a duração (os timings de palavra continuam válidos). Falha
    silenciosa (aviso) se o loudnorm não rodar — nunca trava a geração.
    """
    try:
        audio_path = Path(audio_path)
        if not audio_path.exists() or audio_path.stat().st_size < 1000:
            return False
        tmp = audio_path.with_suffix(".ln.mp3" if audio_path.suffix.lower() != ".wav" else ".ln.wav")
        codec = ["-c:a", "pcm_s16le"] if audio_path.suffix.lower() == ".wav" else ["-c:a", "libmp3lame", "-b:a", "192k"]
        creation = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        r = subprocess.run(
            [ffmpeg, "-y", "-loglevel", "error", "-i", str(audio_path),
             "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", *codec, "-ar", "48000", str(tmp)],
            capture_output=True, text=True, timeout=60, creationflags=creation,
        )
        if r.returncode == 0 and tmp.exists() and tmp.stat().st_size > 1000:
            os.replace(tmp, audio_path)
            return True
        tmp.unlink(missing_ok=True)
        return False
    except Exception:
        return False



def _obter_orquestrador():
    return None


def _orq_checkpoint(ordem: int, etapa: str, detalhe: str, pasta: Path | None = None, ok: bool = True):
    orq = _obter_orquestrador()
    if orq and hasattr(orq, "registrar_checkpoint_agente"):
        try:
            orq.registrar_checkpoint_agente(ordem, etapa, detalhe, pasta=pasta, ok=ok)
        except Exception:
            pass


def canal_handle() -> str:
    return os.environ.get("VIDEO_MAKER_CHANNEL_HANDLE", CANAL).strip() or CANAL


def _canal_id_atual(canal_id: str | None = None) -> str:
    return (canal_id or os.environ.get("VIDEO_MAKER_CHANNEL") or "jhonatan-satiro").strip()


# ==============================================================================
# 1. HISTÓRICO ÚNICO (nunca repetir tema)
# ==============================================================================
def chave(s: str) -> str:
    s = "".join(c for c in unicodedata.normalize("NFD", str(s).lower()) if unicodedata.category(c) != "Mn")
    s = re.sub(r"\b(parte|part)\s*\d+\b", "", s)                 # "Cristiano Ronaldo Parte 2" = mesmo tema
    return re.sub(r"[^a-z0-9]+", "", s)


def carregar_historico() -> list[dict]:
    try:
        dados = json.loads(HIST.read_text(encoding="utf-8"))
        return dados if isinstance(dados, list) else []
    except Exception:
        return []


def _quando(h: dict) -> dt.datetime | None:
    """Aceita os 3 formatos que já existem no arquivo (data / publicadoEm / publishAt)."""
    for campo in ("publicadoEm", "data", "publishAt", "enviadoEm"):
        v = h.get(campo)
        if not v:
            continue
        try:
            d = dt.datetime.fromisoformat(str(v).replace("Z", "+00:00"))
            return d if d.tzinfo else d.replace(tzinfo=FUSO)
        except Exception:
            continue
    return None


def ja_publicado(tema: str, dias: int = 60, hist: list[dict] | None = None, canal_id: str | None = None) -> dict | None:
    """Devolve o registro se o tema já foi publicado no mesmo canal (Short OU vídeo longo) nos últimos `dias`."""
    k = chave(tema)
    if not k:
        return None
    alvo_canal = _canal_id_atual(canal_id) if (canal_id or os.environ.get("VIDEO_MAKER_CHANNEL")) else None
    limite = dt.datetime.now(FUSO) - dt.timedelta(days=dias)
    for h in reversed(hist if hist is not None else carregar_historico()):
        if alvo_canal is not None:
            h_canal = (h.get("canal_id") or "jhonatan-satiro").strip()
            if h_canal != alvo_canal:
                continue
        if (h.get("chave") or chave(h.get("tema", ""))) != k:
            continue
        q = _quando(h)
        if q is None or q >= limite:
            return h
    return None


def registrar_publicacao(tema: str, info: dict, tipo: str = "shorts", origem: str = "manual",
                         prefixo: str = "Quem é", titulo: str = "", canal_id: str | None = None) -> None:
    """Grava no formato único (com canal_id para isolamento multi-canal)."""
    hist = carregar_historico()
    vid = info.get("videoId") or info.get("id")
    if vid and any(h.get("videoId") == vid for h in hist):
        return
    agora = dt.datetime.now(FUSO).isoformat()
    cid = _canal_id_atual(canal_id)
    hist.append({
        "tema": tema, "chave": chave(tema), "prefixo": prefixo, "tipo": tipo, "origem": origem,
        "canal_id": cid, "canal_handle": canal_handle(),
        "titulo": titulo or info.get("title", ""), "videoId": vid,
        "url": info.get("url") or (f"https://youtu.be/{vid}" if vid else ""),
        "data": agora, "publicadoEm": info.get("enviadoEm") or agora,
        "publishAt": info.get("publishAt"), "status": "agendado" if info.get("publishAt") else "public",
    })
    HIST.write_text(json.dumps(hist, ensure_ascii=False, indent=2), encoding="utf-8")


def titulos_recentes(n: int = 12) -> list[str]:
    return [h.get("titulo", "") for h in carregar_historico()[-n:] if h.get("titulo")]


def tema_do_radar(hist: list[dict] | None = None) -> dict | None:
    """1º tema do radar (content/radar-temas.json, chave "tema") ainda não usado e compatível com o canal."""
    try:
        dados = json.loads((CONTENT / "radar-temas.json").read_text(encoding="utf-8"))
    except Exception:
        return None
    canal_cfg = None
    try:
        from robots import canais as CANAIS
        canal_cfg = CANAIS.obter_canal(_canal_id_atual())
    except Exception:
        canal_cfg = None
    hist = hist if hist is not None else carregar_historico()
    for s in dados.get("sugestoes", []):
        tema = (s.get("tema") or s.get("termo") or "").strip()
        if not tema or ja_publicado(tema, hist=hist):
            continue
        if canal_cfg is not None:
            try:
                from robots import canais as CANAIS
                if not CANAIS.eh_canal_generico(canal_cfg) and not CANAIS.tema_pertence_ao_nicho(
                    tema, canal_cfg, s.get("resumo", "")
                ):
                    continue
            except Exception:
                pass
        return {**s, "tema": tema}
    return None


def info_tema_radar(termo: str) -> dict:
    """Linha do radar (content/radar-temas.json) para este tema, com tema_base, tema_wiki, ângulo, pergunta e
    manchete. {} se o tema não veio do radar (digitado à mão)."""
    try:
        dados = json.loads((CONTENT / "radar-temas.json").read_text(encoding="utf-8"))
    except Exception:
        return {}
    k = chave(termo)
    for s in dados.get("sugestoes", []):
        if k and chave(s.get("tema") or "") == k:
            return s
    return {}


# ==============================================================================
# 2. FATOS (Wikipédia) E LIMPEZA DE TEXTO
# ==============================================================================
ABREV = ["Sr.", "Sra.", "Dr.", "Dra.", "Jr.", "Prof.", "St.", "n.º", "nº.", "a.C.", "d.C.", "etc.", "Ltda.", "S.A.", "EUA."]
MESES = {"janeiro": 1, "fevereiro": 2, "março": 3, "abril": 4, "maio": 5, "junho": 6, "julho": 7,
         "agosto": 8, "setembro": 9, "outubro": 10, "novembro": 11, "dezembro": 12}


def _get_json(url: str, timeout: int = 10) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


SECOES_FIM = re.compile(r"^==+\s*(Referências|Ver também|Ligações externas|Bibliografia|Notas)\s*==+", re.I | re.M)


def buscar_fatos(termo: str, texto_extra: str = "") -> dict:
    """Wikipedia removida: retorna estrutura local vazia (roteiro vem 100% dos agentes remotos)."""
    return {"titulo": termo, "url": "", "texto": texto_extra or "", "frases": []}


def frases_do_artigo_completo(texto_completo: str, intro: str = "", limite: int = 70) -> list[str]:
    """Frases do corpo do artigo (sem títulos de seção, sem Referências/Ver também/Links) que ainda não estão
    na introdução. Serve para ter MAIS material do que o Short precisa (75 a 120 s) e escolher só o melhor."""
    t = texto_completo or ""
    m = SECOES_FIM.search(t)
    if m:
        t = t[:m.start()]
    t = re.sub(r"^=+[^=\n]+=+\s*$", " ", t, flags=re.M)
    vistas = {chave(f) for f in dividir_frases(intro)}
    saida: list[str] = []
    for f in dividir_frases(t):
        k = chave(f)
        if k in vistas:
            continue
        vistas.add(k)
        saida.append(f)
        if len(saida) >= limite:
            break
    return saida


def dividir_frases(texto: str) -> list[str]:
    t = re.sub(r"\s+", " ", texto or "").strip()
    for i, a in enumerate(ABREV):
        t = t.replace(a, a.replace(".", f"§{i}§"))
    t = re.sub(r"\b([A-Z])\.\s", r"\1§I§ ", t)                     # iniciais: "J. K. Rowling"
    partes = re.split(r"(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÂÊÔÃÕÇ0-9\"“])", t)
    saida = []
    for p in partes:
        p = p.replace("§I§", ".")
        for i, a in enumerate(ABREV):
            p = p.replace(a.replace(".", f"§{i}§"), a)
        if len(p.split()) >= 5:
            saida.append(p.strip())
    return saida


def limpar_frase(f: str) -> str:
    f = re.sub(r"\[[^\]]{0,40}\]", "", f)                           # [1] [carece de fontes]
    f = re.sub(r"\s*\([^()]*\)", "", f)                             # (Recife, 1 de maio de 2005) / pronúncia
    f = re.sub(r"\s*\([^()]*\)", "", f)
    f = re.sub(r"^(Além disso|No entanto|Contudo|Entretanto|Assim|Dessa forma|Por isso)\s*,\s*", "", f, flags=re.I)
    f = re.sub(r"\s+([,.;:!?])", r"\1", f)
    f = re.sub(r"\s+", " ", f).strip()
    if f and f[0].islower():
        f = f[0].upper() + f[1:]
    return f


ABRE_ORACAO = r"(que|onde|quando|sendo|tendo|com|após|apos|depois|antes|e|mas|porém|enquanto|onde|no|na|em|pelo|pela|como)"


def encurtar(f: str, max_palavras: int = 24) -> str:
    """Corta só em fronteira segura de oração (", que", ", sendo", "; ", " — "). Se não houver, mantém a frase
    inteira até max+8 palavras; acima disso devolve "" (a frase é descartada em vez de sair truncada)."""
    f = f.strip()
    palavras = f.split()
    fim = lambda x: x if x.endswith((".", "!", "?")) else x.rstrip(" ,;:—") + "."
    if len(palavras) <= max_palavras:
        return fim(f)
    melhor = -1
    for m in re.finditer(r"(;\s| — |,\s(?=" + ABRE_ORACAO + r"\b))", f, flags=re.I):
        n = len(f[:m.start()].split())
        if 8 <= n <= max_palavras:
            melhor = m.start()
    if melhor > 0:
        return fim(f[:melhor])
    if len(palavras) <= max_palavras + 8:
        return fim(f)
    return ""


def sujeito_pelo_termo(frase: str, termo: str) -> str:
    """'Vinícius José Paixão de Oliveira Júnior, mais conhecido como Vini Jr., é um futebolista...'
       -> 'Vinícius Júnior é um futebolista...'"""
    m = re.search(r"\s(é|foi|são|era)\s(um|uma|o|a|os|as|considerad[oa])\b", frase[:220])
    if m and m.start() > len(termo) + 6:
        return f"{termo}{frase[m.start():]}"
    return frase


def idade_da_pessoa(texto: str) -> int | None:
    """'(Recife, 1 de maio de 2005)' -> 21. Ignora se houver data de morte."""
    m = re.search(r"\(([^()]{0,120})\)", texto or "")
    if not m:
        return None
    dentro = m.group(1)
    datas = re.findall(r"(\d{1,2})º? de (\w+) de (\d{4})", dentro)
    if len(datas) != 1 or re.search(r"[–—]|†|morreu|falec", dentro):
        return None
    d, mes, ano = datas[0]
    if mes.lower() not in MESES:
        return None
    hoje = dt.date.today()
    nasc = dt.date(int(ano), MESES[mes.lower()], min(int(d), 28))
    idade = hoje.year - nasc.year - ((hoje.month, hoje.day) < (nasc.month, nasc.day))
    return idade if 5 < idade < 110 else None


def faleceu(texto: str) -> bool:
    m = re.search(r"\(([^()]{0,160})\)", texto or "")
    return bool(m and (len(re.findall(r"\d{4}", m.group(1))) >= 2 and re.search(r"[–—-]", m.group(1))))


def eh_pessoa(texto: str) -> bool:
    primeira = (texto or "")[:400].lower()
    return bool(re.search(r"\b(é|foi) (um|uma) [^.]{0,60}(automobilista|piloto|futebolista|jogador|jogadora|ator|atriz|"
                          r"cantor|cantora|político|política|empresário|empresária|escritor|escritora|apresentador|"
                          r"apresentadora|músico|influenciador|influenciadora|atleta|tenista|lutador|treinador|"
                          r"cientista|inventor|aviador|youtuber|rapper|compositor|compositora|modelo|jornalista)", primeira)
                or re.search(r"\(\s*[A-ZÁÉ][^()]{0,60}\d{1,2}º? de \w+ de \d{4}", texto or ""))


def feminino(texto: str) -> bool:
    p = (texto or "")[:300].lower()
    return bool(re.search(r"\b(é|foi) uma\b|\bnascida\b|\b(atriz|cantora|jogadora|apresentadora|escritora|empresária|"
                          r"influenciadora|compositora|política|pilota)\b", p))


CATEGORIAS = [
    ("automobilismo", r"automobilis|fórmula|formula 1|f1\b|piloto|kart|grande prêmio|gp\b|nascar|indy", "🏎️",
     ["automobilismo", "formula 1", "f1"]),
    ("futebol", r"\b(futebol|futebolista|clube|seleção|gols?|atacante|meio-campista|zagueiro|goleiro|copa do mundo)\b", "⚽",
     ["futebol", "esportes"]),
    ("esporte", r"tenista|lutador|ufc|basquete|vôlei|atleta|olímpic|medalha|campeonato", "🏆", ["esportes"]),
    ("games", r"jogo eletrônico|videogame|nintendo|playstation|xbox|franquia de jogos", "🎮", ["games", "videogame"]),
    ("seguranca", r"\b(golpes?|fraudes?|cibersegurança|cybersecurity|malware|phishing|ransomware|vazamento|hackers?|invas[aã]o|senhas?|scams?|alertas?\s+de?\s*golpes?)\b", "🛡️",
     ["segurança", "alertas"]),
    ("financas", r"\b(bancos?|pix|fgts|inss|empr[eé]stimos?|cart[aã]o de cr[eé]dito|bolsa de valores|d[oó]lar|bitcoin|cripto|infla[cç][aã]o|selic|juros|finan[cç]as|financeir[oa]s?|economia)\b", "💰",
     ["finanças", "economia"]),
    ("tecnologia", r"\b(tecnologia|software|aplicativos?|apps?|intelig[eê]ncia artificial|openai|chatgpt|whatsapp|instagram|tiktok|google|apple|microsoft|internet|computador|smartphones?|ia|tech)\b|empresa de",
     "🤖", ["tecnologia"]),
    ("ciencia", r"espaço|nasa|planeta|galáxia|universo|buraco negro|físic|químic|biolog|espécie|vírus", "🚀",
     ["ciência", "espaço"]),
    ("natureza", r"espécie|animal|mamífero|ave\b|réptil|peixe|inseto|planta|floresta|felino|dinossauro", "🐾",
     ["natureza", "animais"]),
    ("musica", r"cantor|cantora|banda|álbum|rapper|música|compositor", "🎤", ["música"]),
    ("cinema_tv", r"ator|atriz|novela|filme|série|televisão|apresentador", "🎬", ["famosos", "tv"]),
    ("empresa", r"empresa|marca|companhia|multinacional|fabricante|startup|refrigerante", "🏢", ["negócios", "empresas"]),
    ("lugar", r"\b(cidade|município|capital|país|ilha|praia|montanha|rio|monumento)\b", "📍", ["lugares", "viagem"]),
    ("historia", r"século|império|guerra|antig|histór|fundad", "📜", ["história"]),
]


def categoria(texto: str) -> tuple[str, str, list[str]]:
    p = (texto or "")[:600].lower()
    for nome, rx, emoji, tags in CATEGORIAS:
        if re.search(rx, p):
            return nome, emoji, tags
    return "geral", "🔥", []


SUPERLATIVO = re.compile(r"\b((?:o|a|os|as) (?:primeir[oa]s?|mais jovem|mais nov[oa]|maior(?:es)?|únic[oa]s?|"
                         r"melhor(?:es)?|mais (?:velh[oa]|rápid[oa]|vendid[oa]|premiad[oa]|caro|cara|famos[oa]|"
                         r"popular|importante|bem-sucedid[oa])))\b([^,.;]{4,90})", re.I)


# verbo de ligação (+ particípio opcional) antes do superlativo: "foi eleito o melhor", "é considerado por muitos o maior"
VERBO_SUP = (r"\b(?:é|foi|tornou-se|se tornou|era|virou|será)\s+"
             r"(?:(?:eleit[oa]|considerad[oa]|apontad[oa]|reconhecid[oa]|chamad[oa])(?:\s+(?:por muitos|como|pela crítica))?\s+)?")


def pontuar_fato(f: str) -> float:
    n = len(f.split())
    s = 1.0 if 8 <= n <= 32 else 0.2
    if re.search(r"\d", f):
        s += 0.8
    if SUPERLATIVO.search(f):
        s += 1.6
    if re.search(r"recorde|campe[ãa]o|título|venceu|conquist|medalha|pódio|histór|estreou|vitória|prêmio", f, re.I):
        s += 1.0
    if re.search(r"^(ele|ela|eles|elas|isso|este|esta)\b", f, re.I):
        s -= 0.3
    if re.search(r"também conhecid|pronúncia|em inglês|ou simplesmente", f, re.I):
        s -= 1.0
    return s


COMUNS = {"antes", "depois", "atualmente", "hoje", "agora", "ele", "ela", "eles", "elas", "deixa", "comenta", "segue",
          "revelado", "revelada", "venceu", "conta", "você", "isso", "e", "em", "the", "of", "de", "da", "do"}


def destaque_de(texto: str, termo: str) -> list[str]:
    """Palavras que ficam coloridas na legenda: números, nomes próprios (fora do início de frase) e superlativos."""
    termo_k = {chave(p) for p in termo.split()}
    out, inicio = [], True
    for w in texto.split():
        limpa = re.sub(r"[^\wÀ-ÿ%-]", "", w)
        k = chave(limpa)
        if limpa and k not in COMUNS:
            if re.search(r"\d", limpa) or limpa.lower() in {"primeiro", "primeira", "maior", "único", "única", "recorde",
                                                          "campeão", "campeã", "melhor", "título", "mundial"}:
                out.append(k)
            elif not inicio and limpa[:1].isupper() and len(limpa) > 2 and k not in termo_k:
                out.append(k)
        inicio = w.endswith((".", "!", "?", ":"))
    return out


# ==============================================================================
# 3. ROTEIRO CURTO (75–120 s; 85–120 s em série)
# ==============================================================================
CTAS = [
    "Você já sabia disso? Comenta aqui e segue o canal pra mais.",
    "Conta nos comentários se você conhecia essa história. E segue o canal!",
    "Segue o canal pra entender os assuntos do momento em menos de um minuto.",
    "E aí, já conhecia? Deixa o like e segue pra mais histórias assim.",
    # Variantes determinísticas (escolha por semente do tema, sempre no bloco final):
    "Comenta o que mais te surpreendeu aqui embaixo e segue o canal pra próxima revelação.",
    "Se isso mudou o que você pensava, deixa o like e segue pra não perder o próximo.",
    "Qual parte te deixou mais curioso? Conta nos comentários e segue o canal.",
    "Você concorda ou discorda? Comenta e segue o canal pra mais fatos assim.",
    "Salva esse vídeo e comenta o que você achou — segue o canal pra próxima história.",
    "Isso é verdade ou exagero? Comenta sua opinião e segue o canal.",
]


def _gancho_variado(termo: str, nome: str, cat: str, semente: str) -> str:
    """Gancho de impacto (primeiros 5 s, sem saudação), variado por semente do tema.

    Antes havia 1 único molde por categoria (todo tema não-pessoa abria com
    "Você sabe o que é X de verdade?..."). A variação é determinística:
    o mesmo tema sempre gera o mesmo gancho.
    """
    if cat == "lugar":
        modelos = [
            f"Você conhece {nome} de verdade? Tem coisa aqui que pouca gente sabe.",
            f"Esse lugar esconde algo que quase ninguém percebe — e fica bem na sua frente.",
            f"Parece um lugar comum, mas o que aconteceu aqui mudou tudo.",
            f"Você passaria por {nome} sem desconfiar de nada — e é exatamente esse o ponto.",
        ]
    elif cat in ("empresa", "games", "cinema_tv", "musica"):
        modelos = [
            f"Você conhece a história {de_nome(termo, [])}? Ela é bem mais surpreendente do que parece.",
            f"A história {de_nome(termo, [])} tem um detalhe que quase ninguém conta.",
            f"Todo mundo conhece {nome}, mas quase ninguém sabe como tudo começou de verdade.",
            f"O que aconteceu {de_nome(termo, [])} ninguém esperava — e mudou o jogo.",
        ]
    else:
        modelos = [
            f"Você sabe o que é {nome} de verdade? Em poucos segundos você vai saber.",
            f"O que é {nome}? A resposta é mais estranha do que parece.",
            f"Ninguém te contou o que é {nome} de verdade — até agora.",
            f"Em poucos segundos você vai entender {nome} como nunca entendeu.",
            f"Isso aqui muda tudo o que você achava que sabia sobre {nome}.",
        ]
    return _escolher(modelos, semente)


def nome_com_artigo(termo: str, frases: list[str]) -> str:
    """'um buraco negro', 'a Coca-Cola', 'a onça-pintada', 'Recife' — como o próprio artigo escreve."""
    padrao = r"^(Um|Uma|O|A|Os|As)\s+(" + r"\s+".join(re.escape(w) for w in termo.split()) + r")\b"
    m = re.match(padrao, (frases or [""])[0], re.I)
    if not m:
        return termo
    return f"{m.group(1).lower()} {m.group(2)}"


def de_nome(termo: str, frases: list[str]) -> str:
    """'da Coca-Cola', 'do Recife', 'de um buraco negro', 'de The Legend of Zelda'."""
    n = nome_com_artigo(termo, frases)
    art, _, resto = n.partition(" ")
    contr = {"o": "do", "a": "da", "os": "dos", "as": "das"}.get(art)
    return f"{contr} {resto}" if contr and resto else f"de {n}"


def _escolher(lista: list, semente: str):
    return lista[int(hashlib.md5(semente.encode("utf-8")).hexdigest(), 16) % len(lista)]


def roteiro_short(termo: str, fatos: dict, pergunta: str = "", manchete: str = "",
                  max_palavras: int = 318, nivel_corte: int = 0, min_palavras: int = 200) -> list[dict]:
    """Formata um roteiro vertical com material suficiente para 75–120 s; falha se faltarem fatos-fonte."""
    texto = fatos.get("texto", "")
    frases = [limpar_frase(f) for f in fatos.get("frases", [])]
    frases = [f for f in frases if len(f.split()) >= 6]
    pessoa, fem, morto = eh_pessoa(texto), feminino(texto), faleceu(texto)
    pron = "ela" if fem else "ele"
    idade = idade_da_pessoa(texto) if pessoa else None
    semente = chave(termo)

    # --- gancho de impacto imediato (primeiros 5s puros, sem saudação lenta)
    if pergunta:
        gancho = pergunta.strip()
        if not gancho.endswith("?"):
            gancho = gancho.rstrip(".!") + "?"
        badge0 = "EM ALTA AGORA"
    elif pessoa:
        gancho = f"{'Quem foi' if morto else 'Quem é'} {termo}, o nome que todo mundo está pesquisando?"
        badge0 = "VOCÊ SABIA?"
    else:
        nome = nome_com_artigo(termo, frases)
        cat = categoria(texto)[0]
        gancho = _gancho_variado(termo, nome, cat, semente)
        badge0 = "VOCÊ SABIA?"
    blocos = [{"tipo": "gancho", "badge": badge0, "texto": gancho}]

    # --- definição (1ª frase) + idade
    if frases:
        defin = encurtar(sujeito_pelo_termo(frases[0], termo), 26) or encurtar(frases[0], 30) or frases[0]
        if idade and idade <= 35:
            defin = defin.rstrip(".") + f", e tem só {idade} anos."
        elif idade:
            defin = defin.rstrip(".") + f". Hoje, {pron} tem {idade} anos."
        blocos.append({"tipo": "definicao", "badge": "QUEM É" if pessoa else "O QUE É", "texto": defin})

    # --- motivo do momento (manchete do Google Trends, sem URLs)
    manchete_limpa_sh = re.sub(r"https?://\S+|www\.\S+", "", (manchete or "").strip().rstrip(".")).strip()
    if manchete_limpa_sh and len(manchete_limpa_sh.split()) <= 18:
        blocos.append({"tipo": "agora", "badge": "POR QUE ESTÁ EM ALTA",
                       "texto": f"E o motivo de estar em alta agora: {manchete_limpa_sh}."})

    # --- fatos mais fortes (na ordem do artigo)
    resto = [(pontuar_fato(f), i, f) for i, f in enumerate(frases[1:], 1)]
    _todos_resto = list(resto)
    resto = [r for r in resto if r[0] >= 0.8]
    if max_palavras >= 200 and len(resto) < 9:                    # Short de 75-120 s: sobra material, relaxa o corte
        resto = [r for r in _todos_resto if r[0] >= 0.4]
    melhores = sorted(sorted(resto, reverse=True)[: max(0, (10 if max_palavras >= 200 else 6) - nivel_corte)], key=lambda r: r[1])
    cta = _escolher(CTAS, semente)
    usados = sum(len(b["texto"].split()) for b in blocos) + len(cta.split())
    conectores = ["E tem mais:", "Agora olha isso:", "E o detalhe:", "Além disso:", "Vale destacar:", ""]
    for n, (sc, _i, f) in enumerate(melhores):
        curto = encurtar(f, 26)
        if not curto or usados + len(curto.split()) > max_palavras:
            continue
        badge = "O RECORDE" if SUPERLATIVO.search(curto) else ("O NÚMERO" if re.search(r"\d", curto) else "O DETALHE")
        con = conectores[n % len(conectores)]
        blocos.append({"tipo": "fato", "badge": badge, "texto": f"{con} {curto}".strip()})
        usados += len(curto.split()) + len(con.split())
    blocos.append({"tipo": "cta", "badge": "E VOCÊ?", "texto": cta})
    if manchete_limpa_sh and max_palavras >= 200 and not os.environ.get("VIDEO_MAKER_ROTEIRO_PROPRIO"):
        _lang_sh_r = (os.environ.get("VIDEO_MAKER_LANG") or "pt-BR").split("-")[0].lower()
        _aviso_sh = {
            "en": "All source links are available in the video description.",
            "es": "Todos los enlaces de las fuentes están disponibles en la descripción del video.",
            "fr": "Tous les liens des sources sont disponibles dans la description de la vidéo.",
            "de": "Alle Quellenlinks findest du in der Videobeschreibung.",
            "it": "Tutti i link delle fonti sono disponibili nella descrizione del video.",
        }.get(_lang_sh_r, "Todos os links das fontes citadas estão na descrição do vídeo.")
        if not any(re.search(r"descri[cç][aã]o|description|descripci|beschreibung|descrizione", b["texto"], re.I) for b in blocos):
            t_u = blocos[-1]["texto"].strip()
            blocos[-1]["texto"] = (t_u if t_u.endswith((".", "!", "?")) else t_u + ".") + f" {_aviso_sh}"
    palavras_final = sum(len(str(b.get("texto") or "").split()) for b in blocos)
    if palavras_final < min_palavras or palavras_final > max_palavras:
        raise ValueError(
            f"Material-fonte insuficiente para um Short de 75–120 s: "
            f"{palavras_final} palavras (faixa configurada {min_palavras}–{max_palavras}). "
            "Busque fatos adicionais; não preencha com repetição."
        )
    for b in blocos:
        b["destaques"] = destaque_de(b["texto"], termo)
    return blocos


# ==============================================================================
# 4. TÍTULO, DESCRIÇÃO E TAGS (variados e específicos)
# ==============================================================================
_MAPA_CAT_HASHTAGS: dict[str, dict[str, str]] = {
    "pt": {
        "automobilismo": "#F1", "futebol": "#Futebol", "esporte": "#Esportes",
        "games": "#Games", "seguranca": "#Segurança", "financas": "#Finanças",
        "tecnologia": "#Tecnologia", "ciencia": "#Ciência",
        "natureza": "#Natureza", "musica": "#Música", "cinema_tv": "#Cinema",
        "empresa": "#Negócios", "lugar": "#Curiosidades", "historia": "#História",
        "_default": "#Curiosidades",
    },
    "en": {
        "automobilismo": "#F1", "futebol": "#Football", "esporte": "#Sports",
        "games": "#Gaming", "seguranca": "#Security", "financas": "#Finance",
        "tecnologia": "#Technology", "ciencia": "#Science",
        "natureza": "#Nature", "musica": "#Music", "cinema_tv": "#Movies",
        "empresa": "#Business", "lugar": "#Facts", "historia": "#History",
        "_default": "#Facts",
    },
    "es": {
        "automobilismo": "#F1", "futebol": "#Fútbol", "esporte": "#Deportes",
        "games": "#Gaming", "seguranca": "#Seguridad", "financas": "#Finanzas",
        "tecnologia": "#Tecnología", "ciencia": "#Ciencia",
        "natureza": "#Naturaleza", "musica": "#Música", "cinema_tv": "#Cine",
        "empresa": "#Negocios", "lugar": "#Curiosidades", "historia": "#Historia",
        "_default": "#Curiosidades",
    },
    "fr": {
        "automobilismo": "#F1", "futebol": "#Football", "esporte": "#Sports",
        "games": "#Gaming", "seguranca": "#Sécurité", "financas": "#Finance",
        "tecnologia": "#Technologie", "ciencia": "#Science",
        "natureza": "#Nature", "musica": "#Musique", "cinema_tv": "#Cinéma",
        "empresa": "#Business", "lugar": "#Faits", "historia": "#Histoire",
        "_default": "#Faits",
    },
    "de": {
        "automobilismo": "#F1", "futebol": "#Fußball", "esporte": "#Sport",
        "games": "#Gaming", "seguranca": "#Sicherheit", "financas": "#Finanzen",
        "tecnologia": "#Technologie", "ciencia": "#Wissenschaft",
        "natureza": "#Natur", "musica": "#Musik", "cinema_tv": "#Kino",
        "empresa": "#Wirtschaft", "lugar": "#Fakten", "historia": "#Geschichte",
        "_default": "#Fakten",
    },
    "it": {
        "automobilismo": "#F1", "futebol": "#Calcio", "esporte": "#Sport",
        "games": "#Gaming", "seguranca": "#Sicurezza", "financas": "#Finanza",
        "tecnologia": "#Tecnologia", "ciencia": "#Scienza",
        "natureza": "#Natura", "musica": "#Musica", "cinema_tv": "#Cinema",
        "empresa": "#Business", "lugar": "#Curiosità", "historia": "#Storia",
        "_default": "#Curiosità",
    },
}

_MAPA_TAG_DOC: dict[str, str] = {
    "pt": "#Documentário",
    "en": "#Documentary",
    "es": "#Documental",
    "fr": "#Documentaire",
    "de": "#Doku",
    "it": "#Documentario",
}

_MAPA_HASHTAGS_CANONICAS: dict[str, dict[str, str]] = {
    "#curiosidades": {"pt": "#Curiosidades", "en": "#Facts", "es": "#Curiosidades", "fr": "#Faits", "de": "#Fakten", "it": "#Curiosità"},
    "#kuriositäten": {"pt": "#Curiosidades", "en": "#Facts", "es": "#Curiosidades", "fr": "#Faits", "de": "#Fakten", "it": "#Curiosità"},
    "#curiosités": {"pt": "#Curiosidades", "en": "#Facts", "es": "#Curiosidades", "fr": "#Faits", "de": "#Fakten", "it": "#Curiosità"},
    "#curiosità": {"pt": "#Curiosidades", "en": "#Facts", "es": "#Curiosidades", "fr": "#Faits", "de": "#Fakten", "it": "#Curiosità"},
    "#curiosities": {"pt": "#Curiosidades", "en": "#Facts", "es": "#Curiosidades", "fr": "#Faits", "de": "#Fakten", "it": "#Curiosità"},
    "#tecnologia": {"pt": "#Tecnologia", "en": "#Technology", "es": "#Tecnología", "fr": "#Technologie", "de": "#Technologie", "it": "#Tecnologia"},
    "#technology": {"pt": "#Tecnologia", "en": "#Technology", "es": "#Tecnología", "fr": "#Technologie", "de": "#Technologie", "it": "#Tecnologia"},
    "#tecnología": {"pt": "#Tecnologia", "en": "#Technology", "es": "#Tecnología", "fr": "#Technologie", "de": "#Technologie", "it": "#Tecnologia"},
    "#technologie": {"pt": "#Tecnologia", "en": "#Technology", "es": "#Tecnología", "fr": "#Technologie", "de": "#Technologie", "it": "#Tecnologia"},
    "#negócios": {"pt": "#Negócios", "en": "#Business", "es": "#Negocios", "fr": "#Business", "de": "#Wirtschaft", "it": "#Business"},
    "#negocios": {"pt": "#Negócios", "en": "#Business", "es": "#Negocios", "fr": "#Business", "de": "#Wirtschaft", "it": "#Business"},
    "#futebol": {"pt": "#Futebol", "en": "#Football", "es": "#Fútbol", "fr": "#Football", "de": "#Fußball", "it": "#Calcio"},
    "#esportes": {"pt": "#Esportes", "en": "#Sports", "es": "#Deportes", "fr": "#Sports", "de": "#Sport", "it": "#Sport"},
    "#ciência": {"pt": "#Ciência", "en": "#Science", "es": "#Ciencia", "fr": "#Science", "de": "#Wissenschaft", "it": "#Scienza"},
    "#ciencia": {"pt": "#Ciência", "en": "#Science", "es": "#Ciencia", "fr": "#Science", "de": "#Wissenschaft", "it": "#Scienza"},
    "#natureza": {"pt": "#Natureza", "en": "#Nature", "es": "#Naturaleza", "fr": "#Nature", "de": "#Natur", "it": "#Natura"},
    "#música": {"pt": "#Música", "en": "#Music", "es": "#Música", "fr": "#Musique", "de": "#Musik", "it": "#Musica"},
    "#história": {"pt": "#História", "en": "#History", "es": "#Historia", "fr": "#Histoire", "de": "#Geschichte", "it": "#Storia"},
    "#historia": {"pt": "#História", "en": "#History", "es": "#Historia", "fr": "#Histoire", "de": "#Geschichte", "it": "#Storia"},
    "#documentário": {"pt": "#Documentário", "en": "#Documentary", "es": "#Documental", "fr": "#Documentaire", "de": "#Doku", "it": "#Documentario"},
    "#documentario": {"pt": "#Documentário", "en": "#Documentary", "es": "#Documental", "fr": "#Documentaire", "de": "#Doku", "it": "#Documentario"},
    "#explicação": {"pt": "#Explicação", "en": "#Explained", "es": "#Explicación", "fr": "#Explication", "de": "#Erklärt", "it": "#Spiegazione"},
    "#explicacao": {"pt": "#Explicação", "en": "#Explained", "es": "#Explicación", "fr": "#Explication", "de": "#Erklärt", "it": "#Spiegazione"},
    "#erklärt": {"pt": "#Explicação", "en": "#Explained", "es": "#Explicación", "fr": "#Explication", "de": "#Erklärt", "it": "#Spiegazione"},
    "#explained": {"pt": "#Explicação", "en": "#Explained", "es": "#Explicación", "fr": "#Explication", "de": "#Erklärt", "it": "#Spiegazione"},
    "#vocêsabia": {"pt": "#VocêSabia", "en": "#DidYouKnow", "es": "#SabiasQue", "fr": "#LeSaviezVous", "de": "#WusstestDu", "it": "#LoSapevi"},
    "#fatoscuriosos": {"pt": "#FatosCuriosos", "en": "#Facts", "es": "#Curiosidades", "fr": "#Faits", "de": "#Fakten", "it": "#Curiosità"},
    "#shortsbrasil": {"pt": "#ShortsBrasil", "en": "#Shorts", "es": "#Shorts", "fr": "#Shorts", "de": "#Shorts", "it": "#Shorts"},
    "#segurança": {"pt": "#Segurança", "en": "#Security", "es": "#Seguridad", "fr": "#Sécurité", "de": "#Sicherheit", "it": "#Sicurezza"},
    "#seguranca": {"pt": "#Segurança", "en": "#Security", "es": "#Seguridad", "fr": "#Sécurité", "de": "#Sicherheit", "it": "#Sicurezza"},
    "#security": {"pt": "#Segurança", "en": "#Security", "es": "#Seguridad", "fr": "#Sécurité", "de": "#Sicherheit", "it": "#Sicurezza"},
    "#finanças": {"pt": "#Finanças", "en": "#Finance", "es": "#Finanzas", "fr": "#Finance", "de": "#Finanzen", "it": "#Finanza"},
    "#financas": {"pt": "#Finanças", "en": "#Finance", "es": "#Finanzas", "fr": "#Finance", "de": "#Finanzen", "it": "#Finanza"},
    "#finance": {"pt": "#Finanças", "en": "#Finance", "es": "#Finanzas", "fr": "#Finance", "de": "#Finanzen", "it": "#Finanza"},
}

_STOPWORDS_TAG_PT_RE = re.compile(
    r"^#(?:OQue|PorQue|Como|QuemE|QuemFoi|AHistoria|HistoriaDe|OQueMudou|TudoSobre|FatosSobre|CuriosidadesSobre)",
    re.I,
)
_SUFIXOS_TAG_MOLDE_RE = re.compile(
    r"(?:PorQueEst[aá]|PorQue|OQueAconteceu|OQueMudou|EmAlta|TudoSobre)$",
    re.I,
)


def _lang_base_curto(idioma: str | None = None) -> str:
    raw = (idioma or os.environ.get("VIDEO_MAKER_LANG") or "pt-BR").strip().lower()
    p = raw.split("-")[0].split("_")[0]
    return p if p in _MAPA_CAT_HASHTAGS else "pt"


def _compactar_tag_tema(termo: str, max_chars: int = 28) -> str:
    termo_limpo = re.sub(r"#[A-Za-z0-9À-ÿ_]*", "", str(termo or "")).strip()
    termo_limpo = re.sub(r"\s*\([^)]*\)", "", termo_limpo).strip()
    # Se recebeu título completo acidentalmente, pega apenas o núcleo antes de ":", "?", "!" ou " - "
    termo_limpo = re.split(r"\s*[:?!]\s*|\s+[–—-]\s+", termo_limpo, maxsplit=1)[0].strip()
    termo_limpo = re.sub(
        r"^(?:a\s+hist[oó]ria\s+d[aeo]s?|o\s+que\s+mudou\s+em|o\s+que\s+aconteceu\s+(?:com|em)|por\s+que|tudo\s+sobre|fatos\s+sobre|curiosidades\s+sobre|quem\s+[eé]|quem\s+foi)\s+",
        "",
        termo_limpo,
        flags=re.I,
    ).strip()
    palavras_raw = re.findall(r"[\wÀ-ÿ]+", termo_limpo)
    stop_ligacao = {"por", "que", "está", "esta", "em", "alta", "de", "da", "do", "das", "dos", "e", "o", "a", "os", "as"}
    palavras = [p for i, p in enumerate(palavras_raw) if i == 0 or p.lower() not in stop_ligacao]
    if not palavras:
        t = re.sub(r"[^\wÀ-ÿ]", "", termo_limpo.title())
        return ("#" + t[:max_chars - 1]) if t else ""
    out = ""
    for p in palavras[:4]:
        cand = out + (p if any(c.isupper() for c in p[1:]) else p.capitalize())
        if len(cand) + 1 <= max_chars or not out:
            out = cand
        else:
            break
    return ("#" + out[:max_chars - 1]) if out else ""


def curar_hashtags_tema(termo: str, texto_contexto: str = "", idioma: str | None = None) -> tuple[str, str, list[str]]:
    """Gera hashtags curadas e limpas para o tema e categoria já no idioma alvo."""
    lang = _lang_base_curto(idioma)
    tag_tema = _compactar_tag_tema(termo)

    contexto_cat = f"{termo or ''} {texto_contexto or ''}".strip()
    cat_nome, _, tags_cat = categoria(contexto_cat)
    mapa_cat = _MAPA_CAT_HASHTAGS.get(lang, _MAPA_CAT_HASHTAGS["pt"])
    tag_nicho = mapa_cat.get(cat_nome, mapa_cat["_default"])
    outras_tags = [tag_nicho] if lang != "pt" else [f"#{re.sub(r'[^\wÀ-ÿ]', '', t.title())}" for t in tags_cat if t]
    return tag_tema, tag_nicho, outras_tags


def sanitizar_titulo_e_hashtags_idioma(
    titulo: str,
    idioma: str | None = None,
    formato: str = "shorts",
    tag_tema: str = "",
    tag_nicho: str = "",
) -> str:
    """Garante que todas as hashtags do título estejam no idioma correto e que o título <= 100 chars sem truncar tags ou '(Part X/Y)'."""
    txt = re.sub(r"\s+", " ", str(titulo or "")).strip()
    if not txt:
        return txt

    base_sem_hash = re.sub(r"\s*#[^\s#]*", "", txt).replace("#", "").strip()
    base_sem_hash = re.sub(r"^[\s:\-–—]+", "", base_sem_hash).strip()
    base_sem_hash = re.sub(r"[\s:\-–—]+$", "", base_sem_hash).strip()
    # Remove parêntese truncado no fim da base (ex: "(Te", "(Part 1/", "(WhatsApp, Pix, Outloo")
    base_sem_hash = re.sub(r"\s*\([^)]{0,50}$", "", base_sem_hash).strip()
    base_sem_hash = re.sub(r"\s{2,}", " ", base_sem_hash).strip()

    # Regra do canal: NUNCA usar hashtags (#) em títulos (hashtags ficam apenas na descrição)
    if len(base_sem_hash) <= 100:
        return base_sem_hash

    disp = 100
    m_parte = re.search(r"(\((?:Part|Parte|Teil|Partie)\s+\d+/\d+\))", base_sem_hash, re.I)
    if m_parte and len(m_parte.group(1)) + 15 < disp:
        tag_parte = m_parte.group(1)
        antes = base_sem_hash[:m_parte.start()].strip()
        depois = base_sem_hash[m_parte.end():].strip()
        espaco_antes = disp - len(tag_parte) - 1
        if len(antes) > espaco_antes:
            corte = antes[:espaco_antes].rsplit(" ", 1)[0].rstrip(" ,;:-")
            return f"{corte or antes[:espaco_antes]} {tag_parte}".strip()
        resto = disp - len(antes) - len(tag_parte) - 2
        depois_c = depois[:max(0, resto)].rsplit(" ", 1)[0].rstrip(" ,;:-") if resto > 4 else ""
        return f"{antes} {tag_parte} {depois_c}".strip()
    corte = base_sem_hash[:disp].rsplit(" ", 1)[0].rstrip(" ,;:-(")
    return corte or base_sem_hash[:disp].rstrip()


def formatar_titulo_com_hashtags(
    base: str,
    tag_tema: str,
    tag_nicho: str = "",
    emoji: str = "",
    formato: str = "shorts",
    idioma: str | None = None,
) -> str:
    """Monta título limpo SEM hashtags (#), respeitando rigorosamente o limite de 100 caracteres do YouTube."""
    lang = _lang_base_curto(idioma)
    base_limpa = re.sub(r"\s*#[^\s#]+", "", str(base or "")).replace("#", "").strip()
    if emoji and emoji not in base_limpa:
        base_limpa = f"{base_limpa} {emoji}".strip()
    return sanitizar_titulo_e_hashtags_idioma(base_limpa, idioma=lang, formato=formato)


def _molde(titulo: str, termo: str) -> str:
    t = titulo.lower().replace(termo.lower(), "X")
    t = re.sub(r"#\w+|[^\w\sX]", " ", t)
    t = re.sub(r"\d+", "N", t)
    return " ".join(t.split()[:4])


def _cortar_titulo_50(titulo: str) -> str:
    """Corta um título de Short no limite do playbook (≤ 50 chars, sem hashtag).

    Prefere cortar no fim de uma frase completa ("O que é X?" em vez de
    "O que é X? Explicado em menos de 1"); sem frase completa dentro do
    limite, corta na fronteira de palavra; se a primeira palavra já passar
    de 50, corta seco.
    """
    t = re.sub(r"\s+", " ", str(titulo or "")).strip()
    if len(t) <= 50:
        return t
    cortado = t[:50]
    # Fim de frase dentro do limite e com tamanho razoável (>= 20 chars)?
    _fim_frase = max(
        (cortado.rfind(p) for p in ("?", "!", ".")),
        default=-1,
    )
    if _fim_frase >= 19:
        return cortado[: _fim_frase + 1].strip()
    # Fronteira de oração (vírgula) antes da fronteira de palavra.
    _fim_oracao = cortado.rfind(",")
    if _fim_oracao >= 19:
        return cortado[:_fim_oracao].strip()
    if " " in cortado:
        cortado = cortado.rsplit(" ", 1)[0]
    # Nunca terminar em preposição/stopword ("...reais da", "...até 60" sem "segundos").
    _palavras = cortado.split()
    while len(_palavras) > 3 and _palavras[-1].lower().strip(",.;:!?") in _STOPWORDS_FIM:
        _palavras.pop()
    return " ".join(_palavras).rstrip(" ,;:-").strip()


def titulo_short(termo: str, blocos: list[dict], fatos: dict, pergunta: str = "", manchete: str = "",
                 recentes: list[str] | None = None) -> str:
    texto = fatos.get("texto", "")
    pessoa, fem, morto = eh_pessoa(texto), feminino(texto), faleceu(texto)
    art = "a" if fem else "o"
    _cat, emoji, _ = categoria(texto)
    cands: list[str] = []

    # a) fato com superlativo cujo SUJEITO é o tema -> "Rafael Câmara: o primeiro brasileiro a ..."
    #    (nunca "o irmão mais velho" nem "o Brasil é o maior produtor")
    partes = [chave(w) for w in termo.split() if len(w) > 2]
    for b in blocos:
        m = re.search(VERBO_SUP + SUPERLATIVO.pattern, b["texto"], re.I)
        if m:
            trecho_antes = re.split(r"[.:!?]\s", b["texto"][:m.start()])[-1]
            antes = [chave(w) for w in trecho_antes.split()[-7:]]
            # sujeito oculto ("Em 2024, foi eleito...") vale; outro nome próprio antes do verbo ("O Brasil é") não
            outro_nome = [w for w in trecho_antes.split()[1:] if w[:1].isupper() and chave(w) not in partes
                          and not re.match(r"^\d", w)]
            if not any(p in antes for p in partes) and not re.search(r"\b(ele|ela)\b", trecho_antes, re.I) \
                    and (outro_nome or re.match(r"^(O|A|Os|As|Um|Uma)\s", trecho_antes.strip())):
                m = None
        if b["tipo"] in ("fato", "definicao") and m:
            pal = (m.group(1) + m.group(2)).split()
            corte = re.compile(r"^(na|no|em|nas|nos|durante|desde|pela|pelo|ao|à|após|com|segundo)$", re.I)
            for j in range(3, len(pal)):                     # corta antes de complemento ("na sua temporada...")
                if j >= 6 and corte.match(pal[j]):
                    pal = pal[:j]
                    break
            pal = pal[:11]
            while pal and re.match(r"^(e|de|da|do|das|dos|em|no|na|que|com|a|o|um|uma|seu|sua)$", pal[-1], re.I):
                pal.pop()
            trecho = " ".join(pal)
            if 3 <= len(pal) <= 11:
                cands.append(f"{termo}: {trecho[0].lower() + trecho[1:]}")
    # b) pergunta viral do radar (já é específica do momento)
    if pergunta and len(pergunta) <= 80:
        cands.append(pergunta.strip())
    # c) definição -> "Quem é Rafael Câmara, o automobilista brasileiro?"
    if fatos.get("frases"):
        m = re.search(r"\b(?:é|foi) (?:um|uma|o|a) ([^,.;]{4,140})", limpar_frase(fatos["frases"][0]))
        if m:
            pal = m.group(1).split()
            for j in range(2, len(pal)):                 # "futebolista brasileiro que atua..." -> "futebolista brasileiro"
                if re.match(r"^(que|onde|cujo|cuja|em|no|na|com|pela|pelo|para|desde|e)$", pal[j], re.I):
                    pal = pal[:j]
                    break
            pal = pal[:6]
            while pal and re.match(r"^(e|de|da|do|das|dos|em|no|na|que|com|a|o)$", pal[-1], re.I):
                pal.pop()
            desc = " ".join(pal)
            if pessoa and desc:
                cands.append(f"{'Quem foi' if morto else 'Quem é'} {termo}, {art} {desc}?")
    if not pessoa:
        # fato com número: "The Legend of Zelda: a série vendeu mais de 150 milhões de cópias"
        try:
            from robots.materiais import achar_numeros
        except Exception:
            try:
                from materiais import achar_numeros
            except Exception:
                achar_numeros = lambda t: []
        for b in blocos:
            if b["tipo"] != "fato" or not achar_numeros([b["texto"]]):
                continue                                     # só número de verdade ("150 milhões de cópias")
            frase = re.sub(r"^[^:]{0,25}:\s*", "", b["texto"]).strip().rstrip(".")
            pal = frase.split()
            if 4 <= len(pal) <= 12 and not re.search(r"\b1\d{3}\b|\b20\d\d\b", frase):
                if pal[0].lower() in {"a", "o", "as", "os", "um", "uma", "ele", "ela", "hoje", "já", "pode", "foi", "é"}:
                    frase = frase[0].lower() + frase[1:]
                cands.append(f"{termo}: {frase}")
                break
        nome = nome_com_artigo(termo, fatos.get("frases") or [])
        cat = categoria(texto)[0]
        if cat == "lugar":
            cands.append(f"{termo}: o que quase ninguém sabe sobre esse lugar")
        elif cat in ("empresa", "games", "cinema_tv", "musica"):
            cands.append(f"A história {de_nome(termo, fatos.get('frases') or [])} em menos de 1 minuto")
        cands.append(f"O que é {nome}? Explicado em menos de 1 minuto")
    # d) idade
    idade = idade_da_pessoa(texto) if pessoa else None
    if idade and idade <= 30:
        cands.append(f"{termo} tem só {idade} anos e já está em todo lugar")
    # e) manchete do momento
    if manchete and len(manchete) <= 70:
        cands.append(f"{termo}: {manchete.rstrip('.')}")
    # f) genéricos (último recurso, variados)
    cands += [f"Por que todo mundo está falando de {termo}?", f"{termo} em 40 segundos: o que você precisa saber",
              f"A história de {termo} que pouca gente conhece"]

    usados = {_molde(t, termo) for t in (recentes or [])}
    proibido = re.compile(r"segredo revelado", re.I)
    lang_alvo = os.environ.get("VIDEO_MAKER_LANG", "pt-BR").strip() or "pt-BR"
    tag_tema, tag_nicho, _ = curar_hashtags_tema(termo, texto, idioma=lang_alvo)
    # Playbook §5/§8: título de Short tem no máximo 50 caracteres. Prefere um
    # candidato que já caiba; se nenhum couber, corta o escolhido na fronteira
    # de palavra (antes aceitava até 75 e o genérico "O que é X? Explicado em
    # menos de 1 minuto" estourava o limite na maioria dos temas).
    _cands_ok = [c for c in cands if _molde(c, termo) not in usados and not proibido.search(c)]
    escolhido = next((c for c in _cands_ok if len(c) <= 50), None)
    if escolhido is None:
        # Nunca cortar o tema em 50 chars: escreve um título para o vídeo
        # (frase completa ≤50, verbo de conflito ou número).
        escolhido = titulo_escrito_para_video(termo, blocos, fatos)
    if escolhido is None or len(escolhido) > 50:
        escolhido = next((c for c in _cands_ok if len(c) <= 75), cands[0])
        escolhido = _cortar_titulo_50(escolhido)
    escolhido = escolhido[0].upper() + escolhido[1:]
    if lang_alvo != "pt-BR":
        try:
            try:
                from robots import canais as _CN
            except ImportError:
                import canais as _CN
            base_sem_hash = re.sub(r"\s*#[A-Za-z0-9À-ÿ_]+", "", escolhido).strip()
            trad_base = _CN.traduzir_texto_livre(base_sem_hash, lang_alvo, "pt")
            # Sem emoji no título do Short: o playbook pede título limpo (≤ 50,
            # sem hashtag, 1 palavra em caixa alta) e o emoji roubava caracteres.
            return _cortar_titulo_50(formatar_titulo_com_hashtags(trad_base, tag_tema, tag_nicho, emoji="", formato="shorts", idioma=lang_alvo))
        except Exception:
            pass
    return _cortar_titulo_50(formatar_titulo_com_hashtags(escolhido, tag_tema, tag_nicho, emoji="", formato="shorts", idioma=lang_alvo))


def descricao_short(termo: str, titulo: str, blocos: list[dict], fatos: dict, manchete: str = "",
                    creditos: list[dict] | None = None, url_longo: str = "") -> str:
    _cat, _e, tags_cat = categoria(fatos.get("texto", ""))
    corpo = " ".join(b["texto"] for b in blocos if b["tipo"] in ("definicao", "fato"))
    linhas = []
    if url_longo:
        linhas += [f"🎬 Documentário completo: {url_longo}", ""]
    linhas += [titulo.replace("#Shorts", "").strip(), "", corpo]
    if manchete:
        linhas += ["", f"📰 Em alta: {manchete}"]
    linhas += ["", f"📚 Fonte: Wikipédia (CC BY-SA 4.0) — {fatos.get('url', '')}"]
    if creditos:
        linhas.append("📷 Imagens:")
        for c in creditos[:12]:
            linhas.append(f"- {c.get('author', 'Web')} — {c.get('license', 'CC')} ({c.get('source', 'Web')})")
    # Hashtags de alta retenção e viralidade no YouTube Shorts (SEO Padrão + Cirúrgico do Tema)
    termo_limpo = re.sub(r"\s*\([^)]*\)", "", termo).strip()
    tag_puro = "#" + re.sub(r"[^\wÀ-ÿ]", "", termo_limpo.title())
    tag_termo = "#" + re.sub(r"[^\wÀ-ÿ]", "", termo.title())
    _lr = (os.environ.get("VIDEO_MAKER_LANG", "pt-BR") or "pt-BR").split("-")[0].lower()
    _ht_fixas = {
        "en": ["#DidYouKnow", "#Facts", "#Documentary"],
        "es": ["#SabiasQue", "#Curiosidades", "#Documental"],
        "fr": ["#LeSaviezVous", "#Faits", "#Documentaire"],
        "de": ["#WusstestDu", "#Fakten", "#Doku"],
    }
    if _lr == "pt":
        hashtags = ["#Shorts", tag_puro, "#ShortsBrasil", tag_termo, "#VocêSabia", "#Curiosidades", "#FatosCuriosos"]
        for t in tags_cat:
            hashtags.append("#" + re.sub(r"[^\wÀ-ÿ]", "", t.title()))
    else:
        # Fora do português: hashtags fixas no idioma do vídeo (sem #ShortsBrasil e sem categorias em PT)
        hashtags = ["#Shorts", tag_puro, tag_termo] + _ht_fixas.get(_lr, _ht_fixas["en"])
    h_canal = canal_handle()
    tag_canal = "#" + re.sub(r"[^\wÀ-ÿ]", "", h_canal.lstrip("@")) if h_canal.lstrip("@") else ("#ShortsBrasil" if _lr == "pt" else "#Shorts")
    hashtags.append(tag_canal)
    aviso_ia = (
        "Narração sintética (voz gerada por IA) e apresentador virtual (avatar)."
        if os.environ.get("VIDEO_MAKER_USAR_AVATAR", "1") != "0" else
        "Narração sintética (voz gerada por IA)."
    )
    linhas += ["", aviso_ia,
               f"👉 Inscreva-se no canal {h_canal} para entender os assuntos do momento em menos de 1 minuto.",
               "", " ".join(dict.fromkeys(hashtags))]
    desc_out = "\n".join(linhas)[:4900]
    lang_alvo = os.environ.get("VIDEO_MAKER_LANG", "pt-BR").strip() or "pt-BR"
    if lang_alvo != "pt-BR":
        try:
            try:
                from robots import canais as _CN
            except ImportError:
                import canais as _CN
            desc_out = _CN.traduzir_texto_livre(desc_out, lang_alvo, "pt")[:4900]
        except Exception:
            pass
    return desc_out


def tags_short(termo: str, fatos: dict) -> list[str]:
    _cat, _e, tags_cat = categoria(fatos.get("texto", ""))
    sem_acento = "".join(c for c in unicodedata.normalize("NFD", termo) if unicodedata.category(c) != "Mn")
    pessoa = eh_pessoa(fatos.get("texto", ""))
    apres_raw = (os.environ.get("VIDEO_MAKER_PRESENTER", "jhonatan satiro") or "jhonatan satiro").strip().lower()
    h_limpo = canal_handle().lstrip("@").lower()
    lang_alvo = os.environ.get("VIDEO_MAKER_LANG", "pt-BR").strip() or "pt-BR"
    eh_pt = lang_alvo.lower().startswith("pt")
    tags = [
        termo,
        sem_acento,
        f"quem é {termo}" if pessoa else f"o que é {termo}",
        f"história de {termo}",
        f"curiosidades sobre {termo}",
        f"fatos sobre {termo}",
        f"{termo} resumo",
        f"{termo} shorts",
        f"você sabia {termo}",
        *tags_cat,
        "curiosidades",
        "shorts",
        *(["shorts brasil"] if eh_pt else ["youtube shorts"]),
        "você sabia",
        "fatos curiosos",
        "fatos desconhecidos",
        "assunto do momento",
        "em alta",
        apres_raw,
        f"canal {apres_raw}",
        h_limpo,
        "educação",
    ]
    if pessoa and len(termo.split()) > 1:
        tags.append(termo.split()[-1])
        tags.append(f"biografia de {termo}")
    vistos, saida, total = set(), [], 0
    for t in tags:
        if lang_alvo != "pt-BR" and t.lower() not in (termo.lower(), sem_acento.lower(), apres_raw, h_limpo):
            try:
                try:
                    from robots import canais as _CN
                except ImportError:
                    import canais as _CN
                t = _CN.traduzir_texto_livre(t, lang_alvo, "pt")
            except Exception:
                pass
        k = t.lower()
        if k in vistos or total + len(t) > 460:
            continue
        vistos.add(k)
        saida.append(t)
        total += len(t) + 1
    return saida


# ==============================================================================
# 5. IMAGENS SEGURAS (sem foto de agência / site oficial / rede social)
# ==============================================================================
FONTES_BLOQUEADAS = [
    # bancos e agências
    "gettyimages", "getty", "istockphoto", "shutterstock", "alamy", "dreamstime", "depositphotos", "123rf",
    "agefotostock", "imago-images", "imago", "sportsfile", "afp.com", "afpforum", "reuters", "apnews", "ap.org",
    "apimages", "epa.eu", "efe.com", "pa-images", "panoramic", "zumapress", "icon-sport", "lapresse", "ansa",
    "fotoarena", "agif", "estadaoconteudo", "folhapress", "agenciabrasil",
    # clubes, ligas, federações e equipes (fotos oficiais com direitos)
    "conmebol", "uefa", "fifa", "cbf.com", "realmadrid", "fcbarcelona", "manutd", "chelseafc", "psg.fr",
    "flamengo.com", "palmeiras.com", "corinthians", "saopaulofc", "santosfc", "nba.com", "nfl.com", "ufc.com",
    "formula1.com", "fia.com", "f1.com", "redbull", "ferrari.com", "mercedesamgf1", "mclaren", "motorsport",
    "autosport", "olympics.com",
    # veículos de mídia
    "globo.com", "glbimg", "uol.com", "terra.com", "estadao", "folha", "r7.com", "band.uol", "sbt.com", "cnn",
    "bbc.", "nytimes", "theguardian", "guim.co.uk", "marca.com", "as.com", "mundodeportivo", "sport.es", "goal.com",
    "espn", "skysports", "eurosport", "lance.com", "gazetaesportiva", "dazn", "tntsports", "ge.globo",
    # redes sociais e agregadores
    "instagram", "cdninstagram", "fbcdn", "facebook", "twimg", "x.com", "twitter", "tiktok", "pinimg", "pinterest",
    "ytimg", "youtube", "wallpaper", "wallpapers", "alphacoders", "pngtree", "freepik", "vecteezy", "redd.it",
]


def fonte_bloqueada(*urls: str) -> bool:
    alvo = " ".join(u.lower() for u in urls if u)
    return any(b in alvo for b in FONTES_BLOQUEADAS)


def _ddgs_licenciadas(consulta: str, maximo: int = 12) -> list[dict]:
    """Só imagens com licença de reuso (filtro do buscador) e fora da lista de bloqueio."""
    try:
        from ddgs import DDGS
    except Exception:
        try:
            from duckduckgo_search import DDGS  # type: ignore
        except Exception:
            return []
    saida = []
    for licenca in ("ShareCommercially", "Share"):
        try:
            with DDGS() as d:
                _kw_img = {"backend": "duckduckgo"} if os.environ.get("VIDEO_MAKER_SEM_BING", "").strip() == "1" else {}
                res = list(d.images(consulta, safesearch="moderate", license_image=licenca, max_results=maximo * 2, **_kw_img))
        except TypeError:
            continue
        except Exception:
            continue
        for r in res:
            img, pag = r.get("image", ""), r.get("url", "")
            if not img.startswith("http") or img.lower().split("?")[0].endswith((".svg", ".gif")):
                continue
            if fonte_bloqueada(img, pag, r.get("source", "")):
                continue
            dom = urllib.parse.urlparse(pag or img).netloc.replace("www.", "")
            saida.append({"url": img, "license": "licença de reuso", "author": dom or "web", "source": pag or img})
        if len(saida) >= maximo:
            break
    return saida[:maximo]


def curar_tags_seo_em_alta(
    termo: str,
    texto: str = "",
    idioma: str = "pt-BR",
    tipo_video: str = "short",
    max_tags: int = 18,
) -> list[str]:
    """Gera tags SEO de alta fidelidade combinando autocomplete real do YouTube, termos do conteúdo e formato do vídeo."""
    import json as _json_tg
    import urllib.parse as _up_tg
    import urllib.request as _ur_tg

    lang_full = (idioma or os.environ.get("VIDEO_MAKER_LANG") or "pt-BR").strip()
    lang_low = lang_full.split("-")[0].lower()
    gl_map = {"pt": "BR", "en": "US", "es": "ES", "fr": "FR", "de": "DE", "it": "IT"}
    gl = (lang_full.split("-")[1].upper() if "-" in lang_full else gl_map.get(lang_low, "BR"))
    termo_clean = re.sub(r"\s+", " ", (termo or "").strip())

    # 1. Sugestões reais em alta nas buscas do YouTube sobre o tema (com filtro de fidelidade ao conteúdo)
    yt_suggests: list[str] = []
    _ctx_low = f"{termo_clean} {texto or ''}".lower()
    _ruido_yt = ("filme", "movie", "trailer", "lyrics", "letra", "musica", "música", "roblox", "minecraft", "concursos", "gratis", "grátis", "drakgamestein")
    if termo_clean:
        try:
            q_enc = _up_tg.quote(termo_clean)
            url = f"https://suggestqueries.google.com/complete/search?client=youtube&ds=yt&hl={lang_low}&gl={gl}&q={q_enc}"
            req = _ur_tg.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with _ur_tg.urlopen(req, timeout=2.5) as resp:
                raw = resp.read().decode("utf-8", errors="ignore")
            m_arr = re.search(r"\[.*\]", raw)
            if m_arr:
                data = _json_tg.loads(m_arr.group(0))
                if isinstance(data, list) and len(data) > 1 and isinstance(data[1], list):
                    for item in data[1]:
                        cand = item[0] if isinstance(item, list) and item else (item if isinstance(item, str) else "")
                        cand = re.sub(r"\s+", " ", str(cand)).strip()
                        c_low = cand.lower()
                        if cand and len(cand) <= 60:
                            if any(r_w in c_low and r_w not in _ctx_low for r_w in _ruido_yt):
                                continue
                            yt_suggests.append(cand)
        except Exception:
            pass

    # 2. Tags base do conteúdo + formato adequado (Short vs Vídeo Longo), sem vazamento de idioma
    base_conteudo_raw = tags_short(termo_clean, {"texto": texto or termo_clean})[:10]
    _pt_leak_re = re.compile(r"\b(o que [eé]|quem foi|curiosidades|em alta|hist[oó]ria|not[ií]cias|fatos sobre|resumo|voc[eê] sabia|hoje)\b", re.I)
    base_conteudo = [
        t for t in base_conteudo_raw
        if (lang_low == "pt" or not _pt_leak_re.search(t))
        and (tipo_video != "longo" or "short" not in t.lower())
    ]
    if tipo_video == "longo":
        fmt_tags_map = {
            "pt": [f"{termo_clean} hoje", f"como funciona {termo_clean}", "análise completa", "documentário", "o que aconteceu", "explicação"],
            "en": [f"{termo_clean} explained", f"{termo_clean} news", "deep dive", "documentary", "full analysis"],
            "es": [f"{termo_clean} hoy", "análisis completo", "documental", "explicación"],
            "de": [f"{termo_clean} erklärt", "analyse", "dokumentation", "hintergründe"],
            "fr": [f"{termo_clean} expliqué", "analyse complète", "documentaire", "explication"],
        }
    else:
        fmt_tags_map = {
            "pt": [f"{termo_clean} hoje", f"{termo_clean} shorts", "shorts", "youtube shorts", "em alta", "curiosidades", "fatos"],
            "en": [f"{termo_clean} news", f"{termo_clean} shorts", "shorts", "youtube shorts", "trending", "facts", "explained"],
            "es": [f"{termo_clean} hoy", f"{termo_clean} shorts", "shorts", "youtube shorts", "tendencias", "curiosidades"],
            "de": [f"{termo_clean} shorts", "shorts", "youtube shorts", "fakten", "trends"],
            "fr": [f"{termo_clean} shorts", "shorts", "youtube shorts", "tendances", "faits"],
        }
    fmt_tags = fmt_tags_map.get(lang_low, fmt_tags_map["pt"])

    # 3. Combina respeitando limite de 480 caracteres do YouTube e sem duplicatas
    combinadas: list[str] = []
    vistas: set[str] = set()
    total_chars = 0
    for tg in ([termo_clean] if termo_clean else []) + yt_suggests[:6] + fmt_tags + base_conteudo:
        t_ok = re.sub(r"[#<>\"']", "", str(tg or "")).strip()
        if not t_ok or len(t_ok) < 2:
            continue
        k_low = t_ok.lower()
        if k_low in vistas:
            continue
        if total_chars + len(t_ok) + 1 > 480:
            break
        vistas.add(k_low)
        combinadas.append(t_ok)
        total_chars += len(t_ok) + 1
        if len(combinadas) >= max_tags:
            break
    return combinadas


def baixar_imagens_seguras(termo: str, pasta: Path, total: int, fe, ancora: str = "") -> tuple[list[Path], list[dict]]:
    """Wikimedia (categoria -> busca) e depois buscador com filtro de licença. Remove duplicadas (dHash)."""
    from PIL import Image
    try:
        from robots import midia_segura as _MS_SR
    except Exception:
        try:
            import midia_segura as _MS_SR
        except Exception:
            _MS_SR = None
    pasta.mkdir(parents=True, exist_ok=True)
    fotos, creditos, vistos, hashes = [], [], set(), set()

    def tentar(item: dict) -> bool:
        u = item.get("url", "")
        if not u or u in vistos or fonte_bloqueada(u, item.get("source", "")):
            return False
        vistos.add(u)
        try:
            if fe.is_homonym_blacklisted(u, item.get("title", "") or item.get("source", ""), topic_term=termo):
                return False
        except Exception:
            pass
        try:
            from robots.materiais import _imagem_compativel_contexto as _img_ctx_ok
            _meta_it = " ".join(str(item.get(c) or "") for c in ("title", "legenda", "url", "source"))
            if not _img_ctx_ok(_meta_it, termo, ancora):
                return False
        except Exception:
            pass
        destino = pasta / f"short_img_{len(fotos):02d}.png"
        try:
            fe.download_and_validate_image(u, str(destino), topic_term=termo)
            with Image.open(destino) as im:
                if im.width < 400 or im.height < 400 or im.width / im.height > 2.6:
                    rejeitar = True
                else:
                    h = fe.compute_dhash_64(im)
                    if fe.is_duplicate_hash(h, hashes, max_hamming=10):
                        rejeitar = True
                    else:
                        rejeitar = False
            if not rejeitar and _MS_SR is not None:
                segura, _motivo = _MS_SR.verificar_imagem_segura(destino)
                if not segura:
                    rejeitar = True
            if not rejeitar:
                hashes.add(h)
            if rejeitar:
                try:
                    destino.unlink(missing_ok=True)
                except Exception:
                    pass
                return False
        except Exception:
            try:
                destino.unlink(missing_ok=True)
            except Exception:
                pass
            return False
        fotos.append(destino)
        creditos.append({k: item.get(k, "") for k in ("author", "license", "source")})
        return True

    etapas = []
    # 2. Busca na Wikimedia e DDGS com âncora contextual prioritária
    if ancora and ancora.lower() not in termo.lower():
        etapas.append(lambda: _ddgs_licenciadas(f'"{termo}" {ancora}'.strip(), 14))
        etapas.append(lambda: _ddgs_licenciadas(f"{termo} {ancora}".strip(), 12))
    # 3. Busca direta só se não for palavra única ambígua OU se não houver âncora
    if len(termo.split()) > 1 or not ancora:
        etapas.append(lambda: _ddgs_licenciadas(termo, 10))
    for etapa in etapas:
        if len(fotos) >= total:
            break
        try:
            itens = etapa() or []
        except Exception as err:
            print(f"> [shorts] aviso na busca de imagens: {err}")
            itens = []
        for it in itens:
            if len(fotos) >= total:
                break
            tentar(it)
    print(f"> [shorts] {len(fotos)} imagens seguras (DuckDuckGo Images); fontes de agência bloqueadas.")
    return fotos, creditos


# ==============================================================================
# 6. VOZ COM TEMPO DE CADA PALAVRA
# ==============================================================================
async def _tts(texto: str, mp3: Path, voz: str, rate: str, pitch: str = "+0Hz") -> list[dict]:
    # Kokoro local/offline (VIDEO_MAKER_TTS=kokoro): sintetiza a voz no PC, sem rede,
    # sem API e sem chave. O Edge-TTS continua sendo o padrão quando a variável não é 'kokoro'.
    if os.environ.get("VIDEO_MAKER_TTS", "auto").strip().lower() == "kokoro":
        try:
            from robots.kokoro_tts import sintetizar_kokoro
        except ImportError:
            from kokoro_tts import sintetizar_kokoro
        return await asyncio.to_thread(sintetizar_kokoro, texto, voz, mp3, rate, pitch)
    import edge_tts
    try:
        com = edge_tts.Communicate(texto, voz, rate=rate, pitch=pitch, boundary="WordBoundary")
    except TypeError:
        try:
            com = edge_tts.Communicate(texto, voz, rate=rate, boundary="WordBoundary")
        except TypeError:
            com = edge_tts.Communicate(texto, voz, rate=rate)
    marcas = []
    with open(mp3, "wb") as f:
        async for ch in com.stream():
            if ch.get("type") == "audio":
                f.write(ch["data"])
            elif ch.get("type") == "WordBoundary":
                marcas.append({"text": ch.get("text", ""), "start": ch.get("offset", 0) / 1e7,
                               "duration": ch.get("duration", 0) / 1e7})
    return marcas


def duracao_audio(ffmpeg: str, arq: Path) -> float:
    creation = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    p = subprocess.run([ffmpeg, "-i", str(arq), "-f", "null", "-"], capture_output=True, text=True, timeout=30, creationflags=creation)
    m = re.findall(r"time=(\d+):(\d+):(\d+\.\d+)", p.stderr) or re.findall(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", p.stderr)
    if not m:
        return 0.0
    h, mi, s = m[-1]
    return int(h) * 3600 + int(mi) * 60 + float(s)


_ARTIGOS_POS_DOIS_PONTOS = {
    "o", "a", "os", "as", "um", "uma", "uns", "umas", "ele", "ela", "eles", "elas",
    "isso", "isto", "este", "esta", "esse", "essa", "mas", "porém", "porque", "como",
    "quando", "onde", "se", "que", "não", "sim", "todo", "toda", "todos", "todas",
    "the", "this", "that", "these", "those", "it", "they", "we", "he", "she", "but",
    "and", "or", "how", "why", "when", "where", "if", "not", "yes", "all", "every",
    "der", "die", "das", "ein", "eine", "einen", "einem", "einer", "man", "es", "sie",
    "er", "wir", "doch", "aber", "und", "oder", "wie", "warum", "wann", "wenn", "nicht",
    "ja", "hier", "dort", "viele", "alle",
    "el", "la", "los", "las", "pero", "porque", "si", "no",
    "le", "les", "mais", "car", "oui", "non",
}


def _colon_para_virgula(m: re.Match) -> str:
    """Converte ':'/';' em ', ' ajustando apenas artigos/pronomes iniciais para minúscula."""
    prox = m.group(1) or ""
    if not prox:
        return ", "
    if prox.lower() in _ARTIGOS_POS_DOIS_PONTOS and (len(prox) == 1 or not prox.isupper()):
        return ", " + prox[0].lower() + prox[1:]
    return ", " + prox


def fluidificar_texto_tts(texto: str, estilo: str = "") -> str:
    """Ajusta pontuação, abreviaturas e pausas suaves para locução neural 100% fluida e humanizada no idioma ativo."""
    t = re.sub(r"\s+", " ", (texto or "").replace("\ufeff", "")).strip()
    # Remove aspas soltas e colchetes/parênteses que criam micro-travadas artificiais no TTS
    t = re.sub(r"[\[\]\(\)]", " ", t)
    t = re.sub(r"[\"“”«»]", "", t)
    t = re.sub(r"(^|\s)'([^']{2,})'", r"\1\2", t)
    t = re.sub(r"\.{2,}|…", ", ", t)
    t = re.sub(r"\s*[—–]\s*", ", ", t)
    t = re.sub(r"\s+-\s+", ", ", t)
    t = re.sub(r"(?<!\d)\s*[:;]\s*(?!\d)([A-ZÀ-Ý][a-zà-ÿ]+|[AO](?=\s))?", _colon_para_virgula, t)
    lang_curto = (os.environ.get("VIDEO_MAKER_LANG") or "pt-BR").split("-")[0].lower()
    if lang_curto == "en":
        t = re.sub(r"\bkm/h\b", "kilometers per hour", t, flags=re.I)
        t = re.sub(r"\bvs\.?\b", "versus", t, flags=re.I)
        t = re.sub(r"\bUSA\b", "United States", t)
        t = re.sub(r"\b(here's the twist|but wait|in reality|the truth is)\b(?!,)", r"\1,", t, flags=re.I)
    elif lang_curto == "es":
        t = re.sub(r"\bkm/h\b", "kilómetros por hora", t, flags=re.I)
        t = re.sub(r"\bvs\.?\b", "contra", t, flags=re.I)
        t = re.sub(r"\bEE\.?\s*UU\.?\b", "Estados Unidos", t)
        t = re.sub(r"\bIA\b", "inteligencia artificial", t)
    elif lang_curto == "fr":
        t = re.sub(r"\bkm/h\b", "kilomètres par heure", t, flags=re.I)
        t = re.sub(r"\bÉ\.-U\.\b", "États-Unis", t)
        t = re.sub(r"\bIA\b", "intelligence artificielle", t)
    elif lang_curto == "de":
        t = re.sub(r"\bkm/h\b", "Kilometer pro Stunde", t, flags=re.I)
        t = re.sub(r"\bvs\.?\b", "gegen", t, flags=re.I)
        t = re.sub(r"\bUSA\b", "Vereinigte Staaten", t)
        t = re.sub(r"\bz\.\s*B\.", "zum Beispiel", t, flags=re.I)
        t = re.sub(r"\bca\.", "circa", t, flags=re.I)
        t = re.sub(r"\bMio\.", "Millionen", t)
        t = re.sub(r"\bMrd\.", "Milliarden", t)
        t = re.sub(r"\bbzw\.", "beziehungsweise", t, flags=re.I)
        t = re.sub(r"\b(doch das Geheimnis|aber Achtung|in Wahrheit)\b(?!,)", r"\1,", t, flags=re.I)
    else:
        t = re.sub(r"\bkm/h\b", "quilômetros por hora", t, flags=re.I)
        t = re.sub(r"\bvs\.?\b", "contra", t, flags=re.I)
        t = re.sub(r"\bEUA\b", "Estados Unidos", t)
        t = re.sub(r"\bIA\b", "inteligência artificial", t)
        t = re.sub(r"\bGTA\s*VI\b", "GTA 6", t, flags=re.I)
        t = re.sub(r"\b24/7\b", "24 horas por dia", t)
    est = (estilo or os.environ.get("VIDEO_MAKER_CARISMA_VOZ", "carismatico")).strip().lower()
    if est in ("carismatico", "energetico"):
        if lang_curto == "pt":
            # Adiciona micro-respiração de suspense antes de conectivos de virada/revelação para prender a atenção na voz
            t = re.sub(r"\b(mas atenção|o detalhe|só que|mas olha|e tem mais|na verdade|o segredo é|o motivo real)(?!,)\b", r"\1,", t, flags=re.I)
        elif lang_curto == "en":
            t = re.sub(r"\b(here is why|the real reason|even worse|what nobody saw)(?!,)\b", r"\1,", t, flags=re.I)
        elif lang_curto == "de":
            t = re.sub(r"\b(der wahre Grund|noch schlimmer|was niemand sah)(?!,)\b", r"\1,", t, flags=re.I)
    # Remove vírgula travada logo após conjunção inicial de frase ("E, ...", "Mas, ...", "And, ...", "Und, ...")
    t = re.sub(r"(^|[.!?]\s+)(E|Mas|Ou|And|But|Or|Und|Aber|Oder),\s+", r"\1\2 ", t)
    t = re.sub(r"\s+([,.;:!?])", r"\1", t)
    t = re.sub(r",{2,}", ",", t)
    t = re.sub(r"\s{2,}", " ", t).strip()
    try:
        try:
            from robots.agentes.texto import normalizar_texto_fala as _norm_fala
        except ImportError:
            from agentes.texto import normalizar_texto_fala as _norm_fala
        t = _norm_fala(t)
    except Exception:
        pass
    return t


def _prosodia_bloco(texto: str, tipo: str = "", badge: str = "", rate_base: str = "+5%", idx_bloco: int = 0, total_blocos: int = 7) -> tuple[str, str]:
    """
    Calcula curva emocional prosódica por bloco (gancho, mistério/confissão, revelação, debate e ponte de loop)
    adaptada à psicologia de voz de cada canal ativo:
      - `constelacao-sistemica-terapia`: tom terapêutico acolhedor, pausado e empático (-1Hz a +1Hz, cadência calma)
      - `geheime-verborgene-geschichte`: gravidade documental histórica europeia (-2Hz a +1Hz)
      - `dossies-gta-6`: energia eletrizante de dossiê gamer (+3Hz nos ganchos/clímax, -2Hz nos vazamentos secretos)
      - `inside-hidden-tech` / `jhonatan-satiro`: contraste dinâmico investigative-tech (-2Hz nos segredos, +2Hz/+3Hz nas viradas)
    """
    t = f"{tipo} {badge} {texto}".lower()
    cid = str(os.environ.get("VIDEO_MAKER_CHANNEL") or "jhonatan-satiro").strip().lower()
    m_rate = re.match(r"([+-]?\d+)%", str(rate_base or "+5%").strip())
    base_pct = int(m_rate.group(1)) if m_rate else 5

    eh_terapia = ("constelacao" in cid or "terapia" in cid)
    eh_geheime = ("geheime" in cid)
    eh_gta = ("gta" in cid)

    # Último bloco (ponte de loop infinito): tom suspenso ascendente e aceleração leve (+3%) para emendar no Bloco 1!
    if total_blocos >= 3 and idx_bloco == total_blocos - 1:
        if eh_terapia:
            return f"{min(5, base_pct + 2):+d}%", "+1Hz"
        return f"{min(11, base_pct + 3):+d}%", "+2Hz"

    # Bloco 0 (gancho de dissonância cognitiva): ataque mais ágil (+6%) para fechar o gancho abaixo de 2.6s (Hook 3s = 25/25)
    if idx_bloco == 0 or str(tipo).lower() == "gancho":
        if eh_terapia:
            return f"{min(5, base_pct + 2):+d}%", "+1Hz"
        if eh_geheime:
            return f"{min(8, base_pct + 3):+d}%", "+1Hz"
        if eh_gta:
            return f"{min(13, base_pct + 6):+d}%", "+3Hz"
        return f"{min(13, base_pct + 6):+d}%", "+2Hz"

    # Contagem regressiva / foco de enigma: SEMPRE ritmo natural e justo (ignora aceleração global de Hook/auto-cura)
    if re.search(r"cinco[\s,]+quatro[\s,]+tr[eê]s|tr[eê]s[\s,]+dois[\s,]+um|olhe\s+fixo|olhe\s+bem|teste\s+visual|5[\s,]+4[\s,]+3|3[\s,]+2[\s,]+1|five[\s,]+four[\s,]+three|three[\s,]+two[\s,]+one", t, re.I):
        return "+0%", "-2Hz"

    # Quebra-gelo bem-humorado / convite ao comentário: tom caloroso, divertido e cúmplice
    if re.search(r"sem\s+roubar|sem\s+colar|duvido|confessa|comenta|acertei|achei|vi\s+ou\s+perdi|valendo", t, re.I):
        return f"{min(10, base_pct + 2):+d}%", "+2Hz"

    # Revelação / virada de dopamina: entonação vibrante e clara
    if re.search(r"invertid|quarta\s+linha|estava|detalhe\s+oculto|solu[çc][ãa]o|virada|revela|cl[ií]max|impacto|alerta|urgente|risco|perigo|choque|cura|liberta|reveal|twist|shock|warning|wendepunkt", t, re.I) or str(tipo).lower() in ("virada", "climax", "revelacao"):
        if eh_terapia:
            return f"{min(4, base_pct + 1):+d}%", "+1Hz"
        if eh_gta:
            return f"{min(10, base_pct + 3):+d}%", "+3Hz"
        return f"{min(10, base_pct + 2):+d}%", "+3Hz"

    if re.search(r"segredo|oculto|mist[eé]rio|armadilha|ningu[eé]m|por tr[aá]s|confidencial|bastidor|lealdade|invis[íi]vel|dor|secret|hidden|mystery|geheim|verborgen", t, re.I):
        if eh_terapia:
            return f"{max(-10, base_pct - 2):+d}%", "-1Hz"
        return f"{max(-10, base_pct - 2):+d}%", "-2Hz"

    if re.search(r"coment|opini[ãa]o|acha|coragem|voc[êe]|comment|meinung|solu[çc][ãa]o|futuro|descoberta|revolu[çc][ãa]o|breakthrough|zukunft|solution", t, re.I):
        return f"{min(7, base_pct + 1):+d}%", "+1Hz"
    if "?" in texto or "!" in texto:
        return f"{min(7, base_pct + 1):+d}%", "+1Hz"
    # Micro-alternância prosódica nos blocos intermediários para nunca soar monótono
    if idx_bloco % 2 == 1:
        return f"{max(-8, base_pct - 1):+d}%", "-1Hz"
    return f"{base_pct:+d}%", "+0Hz"


def _rate_por_estilo(rate_base: str) -> str:
    est = os.environ.get("VIDEO_MAKER_CARISMA_VOZ", "carismatico").strip().lower()
    ritmo = os.environ.get("VIDEO_MAKER_RITMO", "dinamico").strip().lower()
    if rate_base and rate_base not in ("+15%", "+2%", "+5%"):
        return rate_base
    if est == "energetico" or ritmo == "rapido":
        return "+7%"
    if est in ("documental", "narrador_calmo") or ritmo == "cinematografico":
        return "+1%"
    return "+5%"


def _rate_efetivo(rate: str | None) -> str:
    """Rate final da narração: o argumento explícito vence o env."""
    _exp = str(rate).strip() if rate is not None else ""
    return _rate_por_estilo(_exp or os.environ.get("VIDEO_MAKER_RATE", "").strip() or "+5%")


# Curva medida de velocidade do Kokoro (2026-12-06, mesma frase/voz pt-BR,
# venv Kokoro): velocidade -> fator de duração relativo à velocidade 1.05
# (rate +5%). A resposta NÃO é linear: -20% quase não desacelera (×1,05),
# -40% desacelera muito (×1,45). O retry de ritmo interpola nesta curva.
_CURVA_VELOCIDADE_KOKORO: tuple[tuple[float, float], ...] = (
    (1.10, 0.964),
    (1.05, 1.0),
    (0.80, 1.047),
    (0.60, 1.452),
)


def _fator_duracao_kokoro(velocidade: float) -> float:
    """Fator de duração do Kokoro para uma velocidade (interpolação linear)."""
    pts = sorted(_CURVA_VELOCIDADE_KOKORO)
    if velocidade >= pts[-1][0]:
        return pts[-1][1]
    if velocidade <= pts[0][0]:
        (x0, y0), (x1, y1) = pts[0], pts[1]
        slope = (y1 - y0) / (x1 - x0) if x1 != x0 else 0.0
        return y0 + slope * (velocidade - x0)
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x0 <= velocidade <= x1:
            t = (velocidade - x0) / (x1 - x0) if x1 != x0 else 0.0
            return y0 + t * (y1 - y0)
    return 1.0


def _velocidade_para_ppm_alvo(ppm_atual: float, velocidade_atual: float, ppm_alvo: float = 155.0) -> float:
    """Velocidade Kokoro que leva o ritmo medido ao alvo (busca binária na curva)."""
    if ppm_atual <= 0 or ppm_alvo <= 0:
        return velocidade_atual
    fator_necessario = (ppm_atual / ppm_alvo) * _fator_duracao_kokoro(velocidade_atual)
    lo, hi = 0.50, 1.20
    for _ in range(40):
        mid = (lo + hi) / 2.0
        if _fator_duracao_kokoro(mid) < fator_necessario:
            hi = mid
        else:
            lo = mid
    return round((lo + hi) / 2.0, 3)


def gerar_voz(texto: str, mp3: Path, ffmpeg: str, fe, voz: str = "pt-BR-AntonioNeural",
              rate: str = "+5%", blocos: list[dict] | None = None, _retry_ritmo: int = 0) -> tuple[float, list[dict]]:
    """Gera a narração (TTS por bloco) com pausas entre blocos, ritmo 150–160 ppm
    e volume normalizado em −16 LUFS (regras 4 e 8 de docs/padroes-virais.md).

    - Pausa de 0,5 s de silêncio entre blocos (a narração antiga era uma parede
      contínua de 100+ s sem nenhum silêncio ≥0,5 s).
    - Ritmo alvo 150–160 palavras/min: se a 1ª passada sair acima de 162 ppm,
      regenera UMA vez com rate reduzido (_retry_ritmo guarda a tentativa).
    - Loudness final normalizada para −16 LUFS (não muda a duração).
    """
    voz_usar = os.environ.get("VIDEO_MAKER_VOICE", "").strip() or voz
    lang_alvo = os.environ.get("VIDEO_MAKER_LANG", "").strip()
    _CN = None
    try:
        try:
            from robots import canais as _CN
        except ImportError:
            import canais as _CN
    except Exception:
        _CN = None
    if lang_alvo and _CN is not None:
        try:
            voz_usar = _CN.voz_para_idioma(lang_alvo, voz_usar)
        except Exception:
            pass
    # O rate EXPLÍCITO (argumento) vence o env: o retry de ritmo e a cura do
    # gate passam o rate novo aqui — antes o VIDEO_MAKER_RATE do canal
    # (aplicar_env_canal) sempre vencia e o retry não mudava nada (o piloto
    # de 2026-12-06 mediu 183 ppm antes E depois do "retry").
    rate_usar = _rate_efetivo(rate)

    tem_papel_explicito = False
    if blocos:
        for b in blocos:
            raw_b = b.get("texto", "")
            if _CN is not None and hasattr(_CN, "extrair_papel_e_limpar_fala"):
                papel_tag, txt_clean = _CN.extrair_papel_e_limpar_fala(raw_b)
            else:
                papel_tag, txt_clean = "narrador", re.sub(r"^\s*\[VOZ:[^\]]+\]\s*", "", raw_b, flags=re.I).strip()
            b["texto"] = txt_clean
            if papel_tag != "narrador":
                b["voiceRole"] = papel_tag
                tem_papel_explicito = True
            else:
                b.setdefault("voiceRole", "narrador")
                if b["voiceRole"] != "narrador":
                    tem_papel_explicito = True
    else:
        if _CN is not None and hasattr(_CN, "extrair_papel_e_limpar_fala"):
            _, texto = _CN.extrair_papel_e_limpar_fala(texto)
        else:
            texto = re.sub(r"^\s*\[VOZ:[^\]]+\]\s*", "", texto or "", flags=re.I)

    segmento_env = os.environ.get("VIDEO_MAKER_SEGMENTO", "").strip().lower()
    usar_multivoz = (
        os.environ.get("VIDEO_MAKER_MULTIVOZ", "0").strip() == "1"
        or os.environ.get("VIDEO_MAKER_SERIE_CONTINUA", "0").strip() == "1"
        or segmento_env == "infantil_historias"
        or tem_papel_explicito
    )
    tem_outra_voz = bool(blocos and usar_multivoz and any(b.get("voiceRole", "narrador") != "narrador" for b in blocos))

    # Prosódia dinâmica bloco a bloco (tom de voz + velocidade emocional em cada bloco, mesmo em voz única!):
    # Gancho energético (+2Hz), segredo/bastidor confidencial (-2Hz), revelação vibrante (+2Hz) e ponte de loop suspensa (+2Hz).
    usar_prosodia_blocos = bool(blocos and (tem_outra_voz or os.environ.get("VIDEO_MAKER_PROSODIA_BLOCOS", "1") != "0"))
    if usar_prosodia_blocos:
        canal_id_env = os.environ.get("VIDEO_MAKER_CANAL_ID", "").strip() or os.environ.get("VIDEO_MAKER_CHANNEL", "").strip() or None
        if tem_outra_voz and _CN is not None and hasattr(_CN, "resolver_elenco_vozes"):
            elenco = _CN.resolver_elenco_vozes(canal_id_env, lang_alvo or "pt-BR")
            elenco["narrador"] = voz_usar
        else:
            elenco = {"narrador": voz_usar}
        seg_paths: list[Path] = []
        tempos_total: list[dict] = []
        offset_acc = 0.0
        falhou = False
        n_bl_tot = len(blocos)
        _fl_tr_seg = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        # Pausa entre blocos (≥0,5 s de silêncio): um wav de silêncio intercalado
        # no concat; o offset do bloco seguinte já inclui a pausa.
        _PAUSA_ENTRE_BLOCOS_S = 0.5
        _sil_wav = mp3.parent / "_silencio_0500.wav"
        try:
            if not _sil_wav.exists() or _sil_wav.stat().st_size < 1000:
                subprocess.run(
                    [ffmpeg, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono",
                     "-t", f"{_PAUSA_ENTRE_BLOCOS_S}", "-c:a", "pcm_s16le", "-ar", "48000", str(_sil_wav)],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=_fl_tr_seg, timeout=10,
                )
        except Exception:
            _sil_wav = None
        for idx_b, b in enumerate(blocos):
            txt_b = fluidificar_texto_tts(b.get("texto", ""))
            if not txt_b.strip():
                continue
            if idx_b == n_bl_tot - 1 and n_bl_tot >= 2:
                txt_b = txt_b.rstrip(".!;:")
            b["texto"] = txt_b
            txt_tts_b = f"{txt_b}," if (idx_b == n_bl_tot - 1 and n_bl_tot >= 2) else (txt_b if txt_b[-1] in ".!?" else f"{txt_b}.")
            role_b = str(b.get("voiceRole") or "narrador").strip()
            voz_b = elenco.get(role_b) or voz_usar
            rate_b, pitch_b = _prosodia_bloco(txt_b, b.get("tipo", ""), b.get("badge", ""), rate_usar, idx_b, n_bl_tot)
            seg_mp3 = mp3.parent / f"_seg_voz_{idx_b}.mp3"
            seg_wav = mp3.parent / f"_seg_voz_{idx_b}.wav"
            try:
                marcas_b = asyncio.run(_tts(txt_tts_b, seg_mp3, voz_b, rate_b, pitch_b))
                dur_b = duracao_audio(ffmpeg, seg_mp3)
                if not seg_mp3.exists() or dur_b <= 0.05:
                    falhou = True
                    break
                # Decodifica uma única vez para WAV PCM 48 kHz evitando múltiplas recompressões MP3
                r_pcm = subprocess.run(
                    [ffmpeg, "-y", "-loglevel", "error", "-i", str(seg_mp3), "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "1", str(seg_wav)],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=_fl_tr_seg, timeout=12,
                )
                seg_mp3.unlink(missing_ok=True)
                if r_pcm.returncode != 0 or not seg_wav.exists() or seg_wav.stat().st_size <= 1000:
                    falhou = True
                    break
                # Apara micro-silêncio morto inicial/final (<=35ms nas pontas) em PCM sem perdas
                _lim_lead = 0.04 if idx_b in (0, n_bl_tot - 1) else 0.07
                _keep_lead = 0.025 if idx_b in (0, n_bl_tot - 1) else 0.03
                if marcas_b:
                    t0_b = float(marcas_b[0].get("start", 0.0) or 0.0)
                    if t0_b > _lim_lead:
                        cut_b = round(max(0.0, t0_b - _keep_lead), 4)
                        tmp_ld_b = seg_wav.with_suffix(".ld.wav")
                        r_ldb = subprocess.run(
                            [ffmpeg, "-y", "-loglevel", "error", "-ss", f"{cut_b:.4f}", "-i", str(seg_wav), "-c:a", "pcm_s16le", "-ar", "48000", str(tmp_ld_b)],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=_fl_tr_seg, timeout=10,
                        )
                        if r_ldb.returncode == 0 and tmp_ld_b.exists() and tmp_ld_b.stat().st_size > 1000:
                            for _mk_b in marcas_b:
                                if "start" in _mk_b:
                                    _mk_b["start"] = round(max(0.0, float(_mk_b["start"]) - cut_b), 4)
                            os.replace(tmp_ld_b, seg_wav)
                        else:
                            tmp_ld_b.unlink(missing_ok=True)
                tmp_tl_b = seg_wav.with_suffix(".tl.wav")
                r_tlb = subprocess.run(
                    [
                        ffmpeg, "-y", "-loglevel", "error", "-i", str(seg_wav),
                        "-af", "areverse,silenceremove=start_periods=1:start_duration=0.015:start_threshold=-40dB,areverse",
                        "-c:a", "pcm_s16le", "-ar", "48000", str(tmp_tl_b),
                    ],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=_fl_tr_seg, timeout=10,
                )
                if r_tlb.returncode == 0 and tmp_tl_b.exists() and tmp_tl_b.stat().st_size > 1000:
                    os.replace(tmp_tl_b, seg_wav)
                else:
                    tmp_tl_b.unlink(missing_ok=True)
                # Removido adelay=135ms para garantir sincronia A/V cirúrgica (0ms de atraso de áudio)
                dur_b = duracao_audio(ffmpeg, seg_wav)
                seg_paths.append(seg_wav)
                tempos_b = fe.build_word_timings(txt_b, dur_b, marcas_b)
                b["_inicio_audio"] = round(offset_acc, 4)
                b["_n_palavras_tts"] = len(tempos_b)
                limite_t = offset_acc + dur_b
                for w in tempos_b:
                    wc = dict(w)
                    st = min(limite_t, round(float(w.get("start", 0.0)) + offset_acc, 4))
                    en = min(limite_t, max(st + 0.04, round(float(w.get("end", 0.0)) + offset_acc, 4)))
                    wc["start"] = st
                    wc["end"] = en
                    tempos_total.append(wc)
                offset_acc += dur_b
                # Pausa de 0,5 s antes do próximo bloco (respiro dramático, nunca parede contínua).
                if _sil_wav is not None and _sil_wav.exists() and idx_b < n_bl_tot - 1:
                    seg_paths.append(_sil_wav)
                    offset_acc += _PAUSA_ENTRE_BLOCOS_S
            except Exception:
                seg_mp3.unlink(missing_ok=True)
                seg_wav.unlink(missing_ok=True)
                falhou = True
                break
        if not falhou and seg_paths:
            lista_txt = mp3.parent / "_seg_voz_lista.txt"
            try:
                lista_txt.write_text(
                    "\n".join(f"file '{p.resolve().as_posix()}'" for p in seg_paths),
                    encoding="utf-8",
                )
                _fl_tr_seg = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
                _enc_concat = ["-c:a", "pcm_s16le", "-ar", "48000"] if mp3.suffix.lower() == ".wav" else ["-c:a", "libmp3lame", "-b:a", "320k", "-ar", "48000"]
                subprocess.run(
                    [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(lista_txt),
                     *_enc_concat, str(mp3)],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    creationflags=_fl_tr_seg,
                )
                if mp3.exists() and mp3.stat().st_size > 1000:
                    dur_final = duracao_audio(ffmpeg, mp3)
                    _normalizar_loudness_16db(ffmpeg, mp3)
                    dur_final = duracao_audio(ffmpeg, mp3)
                    # Ritmo alvo 150–160 ppm: se saiu acima de 162 ppm, regenera
                    # UMA vez com rate reduzido (a pausa entre blocos já conta na duração).
                    _pal_tot = sum(len(str(b.get("texto") or "").split()) for b in blocos)
                    _ppm = (_pal_tot / dur_final * 60.0) if dur_final > 0 else 0.0
                    if _ppm > 162.0 and _retry_ritmo < 1:
                        _m_rt = re.match(r"([+-]?\d+)%", str(rate_usar or "+5%").strip())
                        _base_rt = int(_m_rt.group(1)) if _m_rt else 5
                        # Calibrado na curva medida do Kokoro (não linear):
                        # 184 ppm a +5% precisa de ~-27%, não de -15%.
                        _vel_atual = max(0.5, min(2.0, 1.0 + _base_rt / 100.0))
                        _vel_nova = _velocidade_para_ppm_alvo(_ppm, _vel_atual)
                        _novo_rt = max(-45, min(20, int(round((_vel_nova - 1.0) * 100.0))))
                        print(f"> [narracao] Ritmo {_ppm:.0f} ppm (>162); regenerando com rate {_novo_rt:+d}% (alvo 150–160 ppm)...", flush=True)
                        return gerar_voz(texto, mp3, ffmpeg, fe, voz=voz, rate=f"{_novo_rt:+d}%",
                                         blocos=blocos, _retry_ritmo=_retry_ritmo + 1)
                    return dur_final, tempos_total
            finally:
                lista_txt.unlink(missing_ok=True)
                for sp in seg_paths:
                    sp.unlink(missing_ok=True)
        else:
            for sp in seg_paths:
                sp.unlink(missing_ok=True)

    if blocos:
        partes_flu: list[str] = []
        n_bl = len(blocos)
        for idx_bf, b in enumerate(blocos):
            if b.get("texto"):
                tb_f = fluidificar_texto_tts(b.get("texto", ""))
                # No último bloco (ponte de loop infinito), usa vírgula em vez de ponto final para manter a voz
                # em entonação suspensa (pitch aberto), ligando diretamente com a primeira palavra do Bloco 1!
                if idx_bf == n_bl - 1 and n_bl >= 2:
                    tb_f = tb_f.rstrip(".!;:")
                b["texto"] = tb_f
                if tb_f:
                    if idx_bf == n_bl - 1 and n_bl >= 2:
                        partes_flu.append(f"{tb_f},")
                    else:
                        partes_flu.append(tb_f if tb_f[-1] in ".!?" else f"{tb_f}.")
        texto_base = " ".join(partes_flu)
    else:
        texto_base = texto
    texto_limpo = fluidificar_texto_tts(texto_base)
    marcas: list[dict] = []
    dur = 0.0
    for tent_tts in range(3):
        try:
            mp3.unlink(missing_ok=True)
            marcas = asyncio.run(_tts(texto_limpo, mp3, voz_usar, rate_usar))
            dur = duracao_audio(ffmpeg, mp3)
            if mp3.exists() and mp3.stat().st_size > 1000 and dur > 0.4:
                break
        except Exception:
            pass
    if not (mp3.exists() and mp3.stat().st_size > 1000 and dur > 0.4):
        lang_fb = (lang_alvo or "pt-BR").split("-")[0].lower()
        if hasattr(fe, "generate_local_sapi_tts") and fe.generate_local_sapi_tts(texto_limpo, mp3, lang=lang_fb):
            dur = duracao_audio(ffmpeg, mp3)
            marcas = []
    # Comprime apenas silêncio excessivo mantendo marcas WordBoundary do Edge-TTS 100% alinhadas ao milissegundo
    if mp3.exists() and mp3.stat().st_size > 1000 and dur > 0.4:
        try:
            _fl_tr = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
            if len(marcas) >= 3:
                t0_edge = float(marcas[0].get("start", 0.0) or 0.0)
                if t0_edge > 0.045:
                    cut_lead = round(max(0.0, t0_edge - 0.03), 4)
                    tmp_lead = mp3.with_suffix(".lead.mp3")
                    r_ld = subprocess.run(
                        [
                            ffmpeg, "-y", "-loglevel", "error", "-ss", f"{cut_lead:.4f}", "-i", str(mp3),
                            "-c:a", "libmp3lame", "-q:a", "2", str(tmp_lead),
                        ],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=_fl_tr, timeout=15,
                    )
                    if r_ld.returncode == 0 and tmp_lead.exists() and tmp_lead.stat().st_size > 1000:
                        dur_lead = duracao_audio(ffmpeg, tmp_lead)
                        if dur_lead > 0.4:
                            for _mk in marcas:
                                if "start" in _mk:
                                    _mk["start"] = round(max(0.0, float(_mk["start"]) - cut_lead), 4)
                            os.replace(tmp_lead, mp3)
                            dur = dur_lead
                        else:
                            tmp_lead.unlink(missing_ok=True)
                    else:
                        tmp_lead.unlink(missing_ok=True)

                tmp_tail = mp3.with_suffix(".tail.mp3")
                r_tl = subprocess.run(
                    [
                        ffmpeg, "-y", "-loglevel", "error", "-i", str(mp3),
                        "-af", "areverse,silenceremove=start_periods=1:start_duration=0.02:start_threshold=-42dB,areverse",
                        "-c:a", "libmp3lame", "-q:a", "2", str(tmp_tail),
                    ],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=_fl_tr, timeout=15,
                )
                if r_tl.returncode == 0 and tmp_tail.exists() and tmp_tail.stat().st_size > 1000:
                    dur_tail = duracao_audio(ffmpeg, tmp_tail)
                    if dur_tail > 0.4:
                        os.replace(tmp_tail, mp3)
                        dur = dur_tail
                    else:
                        tmp_tail.unlink(missing_ok=True)
                else:
                    tmp_tail.unlink(missing_ok=True)
            else:
                tmp_trim = mp3.with_suffix(".trim.mp3")
                r_tr = subprocess.run(
                    [
                        ffmpeg, "-y", "-loglevel", "error", "-i", str(mp3),
                        "-af", "silenceremove=start_periods=1:start_duration=0.01:start_threshold=-36dB:stop_periods=-1:stop_duration=0.26:stop_threshold=-42dB,areverse,silenceremove=start_periods=1:start_duration=0.02:start_threshold=-42dB,areverse",
                        "-c:a", "libmp3lame", "-q:a", "2", str(tmp_trim),
                    ],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=_fl_tr, timeout=15,
                )
                if r_tr.returncode == 0 and tmp_trim.exists() and tmp_trim.stat().st_size > 1000:
                    os.replace(tmp_trim, mp3)
                    dur = duracao_audio(ffmpeg, mp3)
                    marcas = []
                else:
                    tmp_trim.unlink(missing_ok=True)
        except Exception:
            pass
    # Normaliza a narração para −16 LUFS (±2 dB) antes de montar os timings
    # (o loudnorm não muda a duração, então as marcas continuam válidas).
    if mp3.exists() and mp3.stat().st_size > 1000 and dur > 0.4:
        if _normalizar_loudness_16db(ffmpeg, mp3):
            dur = duracao_audio(ffmpeg, mp3)
    tempos = fe.build_word_timings(texto_limpo, dur, marcas)
    # Mapeia o início exato de cada bloco na linha do tempo contínua para sincronia fina de cenas
    if blocos and tempos:
        cursor_w = 0
        for b in blocos:
            n_w = len(str(b.get("texto") or "").split())
            if cursor_w < len(tempos):
                b["_inicio_audio"] = round(float(tempos[cursor_w].get("start", 0.0)), 4)
            b["_n_palavras_tts"] = n_w
            cursor_w += max(1, n_w)
    return dur, tempos


# ==============================================================================
# 7. LEGENDAS (2–3 palavras inteiras, nunca cortando "DA FIA DE")
# ==============================================================================
LIGA = {
    # Português
    "de", "da", "do", "das", "dos", "e", "a", "o", "as", "os", "em", "no", "na", "nos", "nas", "um", "uma",
    "com", "por", "para", "pra", "que", "se", "ao", "à", "seu", "sua", "só", "não",
    # Inglês
    "the", "of", "in", "on", "at", "to", "for", "and", "or", "by", "with", "from", "an", "is", "are", "was",
    # Espanhol
    "el", "la", "los", "las", "del", "al", "y", "con", "sin", "en", "una", "su", "sus",
    # Francês
    "le", "les", "du", "des", "et", "ou", "avec", "dans", "sur", "par", "un", "une",
}


def _fmt_srt_ts(seg: float) -> str:
    ms_total = max(0, int(round(float(seg) * 1000)))
    hh, rem = divmod(ms_total, 3_600_000)
    mm, rem = divmod(rem, 60_000)
    ss, ms = divmod(rem, 1000)
    return f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"


def exportar_legendas_srt(legendas: list[dict], destino: Path) -> Path:
    """Exporta as legendas sincronizadas (grupos de 2–3 palavras) em formato .srt UTF-8."""
    linhas: list[str] = []
    idx = 1
    for g in legendas or []:
        pals = [str(p.get("txt") or "").strip() for p in (g.get("palavras") or []) if str(p.get("txt") or "").strip()]
        if not pals:
            continue
        st = float(g.get("start", 0.0))
        en = max(st + 0.15, float(g.get("fim_tela") or g.get("end") or (st + 0.6)))
        linhas.append(f"{idx}\n{_fmt_srt_ts(st)} --> {_fmt_srt_ts(en)}\n{' '.join(pals)}\n")
        idx += 1
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text("\n".join(linhas), encoding="utf-8")
    return destino


def montar_legendas(tempos: list[dict], blocos: list[dict]) -> list[dict]:
    """Agrupa palavras em blocos de 2–3, quebrando em pontuação, e marca as palavras de destaque."""
    destaques = set()
    for b in blocos:
        destaques.update(b.get("destaques", []))
    grupos, atual = [], []

    def fechar():
        if atual:
            grupos.append({"palavras": list(atual), "start": atual[0]["start"], "end": atual[-1]["end"]})
            atual.clear()

    for i, t in enumerate(tempos):
        w = t["word"]
        limpo = re.sub(r"[^\wÀ-ÿ%-]", "", w)
        atual.append({"txt": w.strip("\"“”()"), "start": t["start"], "end": t["end"],
                      "dest": chave(limpo) in destaques, "liga": limpo.lower() in LIGA})
        chars = sum(len(p["txt"]) for p in atual)
        if w.endswith((".", "!", "?", ",", ";", ":")):
            fechar()
        elif len(atual) >= 3 or chars > 21:
            if atual[-1]["liga"] and len(atual) > 1:      # "DA", "DE"... nunca no fim: vai para o próximo grupo
                soltas = []
                while len(atual) > 1 and atual[-1]["liga"]:
                    soltas.insert(0, atual.pop())
                if all(p["liga"] for p in atual):          # sobraria só "E"/"DE": fecha o grupo inteiro
                    atual.extend(soltas)
                    soltas = []
                fechar()
                atual.extend(soltas)
            else:
                fechar()
    fechar()
    # palavra sozinha ("HOJE?", "ANOS.") junta ao grupo anterior quando cabe
    finais = []
    for g in grupos:
        if finais and len(g["palavras"]) == 1 and len(finais[-1]["palavras"]) <= 3 \
                and not finais[-1]["palavras"][-1]["txt"].endswith((".", "!", "?", ",", ";", ":")) \
                and sum(len(p["txt"]) for p in finais[-1]["palavras"] + g["palavras"]) <= 24:
            finais[-1]["palavras"] += g["palavras"]
            finais[-1]["end"] = g["end"]
        else:
            finais.append(g)
    for i, g in enumerate(finais):                                   # cada grupo fica até o próximo começar
        g["fim_tela"] = finais[i + 1]["start"] if i + 1 < len(finais) else (g["end"] + 0.04)
    return finais


def tempos_dos_blocos(tempos: list[dict], blocos: list[dict]) -> list[float]:
    """Segundo exato em que cada bloco começa (usa timestamp real gravado na síntese quando disponível)."""
    inicios, idx = [], 0
    for b in blocos:
        if isinstance(b, dict) and b.get("_inicio_audio") is not None:
            inicios.append(float(b["_inicio_audio"]))
            idx += int(b.get("_n_palavras_tts") or len(fluidificar_texto_tts(b.get("texto", "")).split()))
        else:
            inicios.append(tempos[idx]["start"] if idx < len(tempos) else (tempos[-1]["end"] if tempos else 0))
            n_w = int(b.get("_n_palavras_tts") or 0) if isinstance(b, dict) else 0
            idx += n_w if n_w > 0 else len(fluidificar_texto_tts(b.get("texto", "")).split())
    return inicios


# ==============================================================================
# 8. RENDERIZAÇÃO VERTICAL 1080x1920
# ==============================================================================
W, H, FPS = 1080, 1920, 30
OURO, CIANO, BRANCO, AMARELO = (255, 196, 0), (0, 229, 255), (255, 255, 255), (255, 221, 0)
AV_TAM = 400                     # diâmetro do avatar (antes 460 com o rosto pequeno; agora rosto recortado)
AV_CX, AV_CY = W // 2, 1395      # fora da faixa de título/canal do YouTube (y > 1600) e dos botões (x > 940)
LEG_Y = 1000                     # centro da legenda (2 linhas não encostam no avatar)
AV_RECORTE = (170, 120, 560)     # x, y, lado do recorte do rosto na foto 900x900 (boca em 452,466)


def _foco(img_bgr) -> tuple[float, float]:
    """Centro de interesse: rosto (se o OpenCV tiver o detector) senão região com mais detalhe (terço superior)."""
    import cv2
    h, w = img_bgr.shape[:2]
    cinza = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    try:
        xml = os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml")
        if os.path.exists(xml):
            det = cv2.CascadeClassifier(xml)
            esc = 640 / max(w, h)
            peq = cv2.resize(cinza, (int(w * esc), int(h * esc)))
            rostos = det.detectMultiScale(peq, 1.1, 5, minSize=(28, 28))
            if len(rostos):
                x, y, rw, rh = max(rostos, key=lambda r: r[2] * r[3])
                return (x + rw / 2) / esc / w, (y + rh / 2) / esc / h
    except Exception:
        pass
    bordas = cv2.Canny(cv2.resize(cinza, (160, int(160 * h / w)) if w >= h else (int(160 * w / h), 160)), 60, 160)
    ys, xs = np.nonzero(bordas)
    if len(xs) < 30:
        return 0.5, 0.42
    bh, bw = bordas.shape
    fx = float(np.median(xs)) / bw
    fy = float(np.percentile(ys, 40)) / bh
    return min(0.8, max(0.2, fx)), min(0.65, max(0.25, fy))


def _planejar_cenas(n_fotos: int, duracao: float, ritmo: float | None = None,
                    inicios: list[float] | None = None) -> list[dict]:
    """Sincroniza cada corte visual EXATAMENTE com o início/fim de cada bloco narrado + micro-cortes anti-swipe (2.4s).

    Dois regimes (docs/padroes-virais.md regra 19, decisão C1): narração/tutorial
    corta rápido (VIDEO_MAKER_RITMO=rapido/dinamico, cena 1,6–2,65 s); drama/vlog/
    entrevista usa planos longos (VIDEO_MAKER_RITMO=drama/lento, 20–30 s com
    push-in lento — nunca micro-cortes em drama). Os movimentos de Ken Burns
    variam por cena (zoom/pan/sobe/desce) para nenhum trecho ficar parado >3 s.
    """
    ritmo_cfg = os.environ.get("VIDEO_MAKER_RITMO", "dinamico").strip().lower()
    _SUB_DUR_POR_RITMO = {"rapido": 1.6, "frenetico": 1.6, "dinamico": 2.65, "cinematografico": 3.2,
                          "lento": 15.0, "suave_contemplativo": 15.0, "vlog": 12.0, "drama": 25.0}
    sub_dur = _SUB_DUR_POR_RITMO.get(ritmo_cfg, 2.65)
    if ritmo:
        sub_dur = max(1.5, min(30.0, float(ritmo)))
    # Movimentos 100% progressivos/lineares: NUNCA alternar zoom_in com zoom_out ou pan esquerdo/direito em vai-e-volta
    if ritmo_cfg in ("drama", "lento"):
        # Planos longos: só push-in lento e pan suave (o rosto carrega a emoção).
        movs = ["zoom_in_suave", "pan_dir", "zoom_in", "sobe"]
    else:
        movs = ["zoom_in", "zoom_in_suave", "pan_dir", "pan_esq", "sobe", "desce", "zoom_out_suave"]

    if not inicios:
        inicios_ok = [0.0]
    else:
        inicios_ok = [max(0.0, float(x)) for x in inicios if float(x) < duracao - 0.15]
        if not inicios_ok or inicios_ok[0] > 0.2:
            inicios_ok.insert(0, 0.0)

    cenas, k = [], 0
    for bi, t_ini in enumerate(inicios_ok):
        t_fim = inicios_ok[bi + 1] if (bi + 1) < len(inicios_ok) else duracao
        span = t_fim - t_ini
        if span <= 0.15:
            continue
        # Gancho inicial (primeiros ~5s): cortes com respiração mínima de ~2.0s para estabilidade e foco
        if t_ini < 4.5 and span > 2.6:
            n_sub = max(2, min(3, int(round(span / 2.0))))
        elif span > sub_dur * 1.35:
            n_sub = max(2, int(round(span / sub_dur)))
        else:
            n_sub = 1
        d_sub = span / n_sub
        for s_idx in range(n_sub):
            c_ini = t_ini + s_idx * d_sub
            c_fim = t_fim if s_idx == n_sub - 1 else (t_ini + (s_idx + 1) * d_sub)
            foto = k % max(1, n_fotos)
            volta = k // max(1, n_fotos)
            cenas.append({
                "ini": round(c_ini, 3),
                "fim": round(c_fim, 3),
                "foto": foto,
                "bloco_idx": bi,
                "inicio_bloco": (s_idx == 0),
                "mov": movs[(k + volta) % len(movs)],
                # Aperto varia por cena (1,00–1,20) para o Ken Burns nunca repetir o mesmo quadro.
                "aperto": round(1.0 + 0.05 * ((k * 7 + volta) % 5), 3),
                "no_gancho": c_ini < 4.9,
            })
            k += 1
    return cenas


def _retangulo(img_w, img_h, foco, aperto, mov, p):
    """Retângulo 9:16 (float) na foto com movimento suave e natural (Ken Burns suave)."""
    asp = W / H
    if img_w / img_h > asp:
        rh = img_h
        rw = rh * asp
    else:
        rw = img_w
        rh = rw / asp
    e = p * p * (3 - 2 * p)                        # ease in-out
    # Movimento sempre progressivo para a frente (sem zoom_out que encolhe a cena de volta)
    zoom = {"zoom_in": 1.0 + 0.08 * e, "zoom_out": 1.02 + 0.06 * e, "zoom_in_suave": 1.02 + 0.06 * e}.get(mov, 1.02 + 0.05 * e)
    zoom *= aperto
    cw, ch = rw / zoom, rh / zoom
    fx, fy = foco[0] * img_w, foco[1] * img_h
    dx = dy = 0.0
    folga_x, folga_y = (img_w - cw) / 2, (img_h - ch) / 2
    if mov in ("pan_dir", "pan_esq"):
        # Drift horizontal suave unidirecional, sem oscilações bruscas
        dx = (-0.5 + e) * min(folga_x, cw * 0.05) * 2
    elif mov == "sobe":
        dy = (0.5 - e) * min(folga_y, ch * 0.04) * 2
    x = min(max(0.0, fx - cw / 2 + dx), img_w - cw)
    y = min(max(0.0, fy - ch * 0.42 + dy), img_h - ch)
    return x, y, cw, ch


def _fonte(fe, tam):
    return fe.get_font(tam, bold=True)


def _texto_borda(draw, xy, txt, fonte, cor, borda=7):
    draw.text(xy, txt, font=fonte, fill=cor, stroke_width=borda, stroke_fill=(0, 0, 0))


def _paleta_canal_short() -> dict:
    """Retorna a paleta visual oficial do canal ativo para legendas, cápsula karaokê, selo e gancho."""
    cid = str(os.environ.get("VIDEO_MAKER_CHANNEL") or "").strip().lower()
    if cid == "inside-hidden-tech" or ("inside" in cid and "tech" in cid):
        return {
            "ativa": (255, 204, 0),
            "dest": (235, 60, 82),
            "cap_bg": (16, 10, 18, 232),
            "cap_borda": (200, 30, 50),
            "cap_prog": (255, 204, 0),
            "gancho": (255, 204, 0),
            "selo_bg": (20, 10, 14, 232),
            "selo_fg": (255, 255, 255),
            "selo_borda": (200, 30, 50),
        }
    if cid == "geheime-verborgene-geschichte" or "geheime" in cid:
        return {
            "ativa": (255, 255, 255),
            "dest": (155, 192, 226),
            "cap_bg": (12, 18, 28, 228),
            "cap_borda": (115, 150, 185),
            "cap_prog": (155, 192, 226),
            "gancho": (255, 255, 255),
            "selo_bg": (14, 20, 30, 230),
            "selo_fg": (240, 245, 250),
            "selo_borda": (115, 150, 185),
        }
    if cid == "constelacao-sistemica-terapia" or "constelacao" in cid or "terapia" in cid:
        return {
            "ativa": (245, 215, 142),
            "dest": (255, 242, 208),
            "cap_bg": (38, 22, 12, 220),
            "cap_borda": (245, 215, 142),
            "cap_prog": (217, 164, 65),
            "gancho": (245, 215, 142),
            "selo_bg": (38, 22, 12, 225),
            "selo_fg": (245, 215, 142),
            "selo_borda": (217, 164, 65),
        }
    if cid == "dossies-gta-6" or "gta" in cid:
        return {
            "ativa": (250, 204, 21),
            "dest": (255, 46, 147),
            "cap_bg": (22, 10, 38, 234),
            "cap_borda": (255, 46, 147),
            "cap_prog": (250, 204, 21),
            "gancho": (250, 204, 21),
            "selo_bg": (22, 10, 38, 236),
            "selo_fg": (250, 204, 21),
            "selo_borda": (255, 46, 147),
        }
    return {
        "ativa": AMARELO,
        "dest": CIANO,
        "cap_bg": (14, 22, 46, 228),
        "cap_borda": OURO,
        "cap_prog": CIANO,
        "gancho": OURO,
        "selo_bg": (12, 14, 20, 225),
        "selo_fg": OURO,
        "selo_borda": OURO,
    }


def _imagem_legenda(fe, grupo, ativa, cache, progresso_palavra: float = 1.0):
    """Renderiza legenda em modo Karaokê (cápsula iluminada + pop dinâmico de dopamina + progresso na palavra ativa)."""
    from PIL import Image, ImageDraw
    pal_sh = _paleta_canal_short()
    karaoke = os.environ.get("VIDEO_MAKER_KARAOKE", "1") != "0"
    prog_step = int(max(0.1, min(1.0, float(progresso_palavra))) * 8) if karaoke else 8
    chave_c = (id(grupo), ativa, prog_step if karaoke else -1, os.environ.get("VIDEO_MAKER_CHANNEL", ""))
    if chave_c in cache:
        return cache[chave_c]
    palavras = [p["txt"].upper().rstrip(",;:") for p in grupo["palavras"]]
    tam = 84
    # Safe zone estrita do YouTube Shorts: máximo 820px de largura centralizada
    # Evita que a coluna de botões da direita (Like, Comentários, Compartilhar) ou as bordas da tela cortem o texto!
    while True:
        f_norm = _fonte(fe, tam)
        f_at = _fonte(fe, int(tam * 1.08))
        esp = f_norm.getbbox(" ")[2] + (14 if karaoke else 0)
        larg_base = [f_norm.getbbox(w)[2] for w in palavras]
        total = sum(larg_base) + esp * (len(palavras) - 1)
        if total <= 820 or tam <= 64:
            break
        tam -= 4
    linhas = [list(range(len(palavras)))]
    if total > 820:                                  # quebra em 2 linhas centralizadas na safe zone
        meio = (len(palavras) + 1) // 2
        linhas = [list(range(meio)), list(range(meio, len(palavras)))]
    alt_linha = int(tam * 1.24)
    img = Image.new("RGBA", (W, alt_linha * len(linhas) + 46), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for li, idxs in enumerate(linhas):
        tl = sum(larg_base[i] for i in idxs) + esp * (len(idxs) - 1)
        x_slot = (W - tl) // 2
        for i in idxs:
            p = grupo["palavras"][i]
            w_txt = palavras[i]
            w_larg = larg_base[i]
            ja_falada = (i < ativa)
            eh_ativa = (i == ativa)
            if eh_ativa:
                cor = pal_sh["ativa"]
            elif p["dest"]:
                cor = pal_sh["dest"]
            elif ja_falada:
                cor = BRANCO
            else:
                cor = (202, 212, 228) if karaoke else BRANCO
            fonte = f_at if eh_ativa else f_norm
            cx = x_slot + w_larg // 2
            bb_real = fonte.getbbox(w_txt)
            w_real = bb_real[2] - bb_real[0]
            pos_x = cx - w_real // 2
            # Micro-elevação cinética de dopamina na palavra ativa (sobe 3px no ataque da palavra)
            pop_dy = -int(round(3.0 * float(np.sin((prog_step / 8.0) * np.pi)))) if (karaoke and eh_ativa) else 0
            pos_y = 20 + li * alt_linha + pop_dy
            if karaoke and eh_ativa:
                # Cápsula estilo Karaokê destacando a palavra cantada no instante exato
                px1 = max(2, pos_x + bb_real[0] - 14)
                py1 = max(2, pos_y + bb_real[1] - 10)
                px2 = min(img.width - 2, pos_x + bb_real[2] + 14)
                py2 = min(img.height - 2, pos_y + bb_real[3] + 22)
                d.rounded_rectangle((px1, py1, px2, py2), radius=16, fill=pal_sh["cap_bg"], outline=pal_sh["cap_borda"], width=3)
                fill_w = max(8, int((px2 - px1 - 16) * (prog_step / 8.0)))
                d.rounded_rectangle((px1 + 8, py2 - 9, px1 + 8 + fill_w, py2 - 4), radius=3, fill=pal_sh["cap_prog"])
            _texto_borda(d, (pos_x, pos_y), w_txt, fonte, cor, borda=max(5, tam // 12))
            x_slot += w_larg + esp
    cache[chave_c] = img
    return img


def _selo(fe, texto, cache):
    from PIL import Image, ImageDraw
    try:
        from idioma_textos import rotulo as _rot
    except ImportError:
        from robots.idioma_textos import rotulo as _rot
    pal_sh = _paleta_canal_short()
    texto = _rot(texto, os.environ.get("VIDEO_MAKER_LANG") or "pt-BR")
    chave_s = (texto, os.environ.get("VIDEO_MAKER_CHANNEL", ""))
    if chave_s in cache:
        return cache[chave_s]
    f = _fonte(fe, 40)
    bb = f.getbbox(texto)
    w, h = bb[2] + 56, bb[3] + 30
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=h // 2, fill=pal_sh["selo_bg"], outline=pal_sh["selo_borda"], width=3)
    d.text((28, 12), texto, font=f, fill=pal_sh["selo_fg"])
    cache[chave_s] = img
    return img


def _titulo_gancho(fe, termo):
    from PIL import Image, ImageDraw
    pal_sh = _paleta_canal_short()
    txt = termo.upper()
    tam = 96
    f = _fonte(fe, tam)
    # Safe zone estrita do YouTube Shorts: largura máxima de 820px
    while f.getbbox(txt)[2] > 820 and tam > 54:
        tam -= 6
        f = _fonte(fe, tam)
    img = Image.new("RGBA", (W, tam + 60), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    _texto_borda(d, ((W - f.getbbox(txt)[2]) // 2, 20), txt, f, pal_sh["gancho"], borda=8)
    return img


def _avatar_quadros(caminho: Path | str | None):
    if not caminho or os.environ.get("VIDEO_MAKER_USAR_AVATAR", "1") == "0":
        return []
    p_av = Path(caminho)
    if not p_av.exists():
        return []
    import cv2
    cap = cv2.VideoCapture(str(p_av))
    quadros = []
    x0, y0, lado = AV_RECORTE
    while True:
        ok, q = cap.read()
        if not ok:
            break
        h, w = q.shape[:2]
        esc = w / 900.0
        xa, ya, la = int(x0 * esc), int(y0 * esc), int(lado * esc)
        rec = q[ya:ya + la, xa:xa + la]
        quadros.append(cv2.resize(rec, (AV_TAM, AV_TAM), interpolation=cv2.INTER_AREA))
    cap.release()
    return quadros


def _avatar_busto_quadros(caminho: Path | str | None, out_dim: int = 460) -> list:
    """
    Carrega os quadros completos do avatar falante (900x900) em RGBA com recorte transparente
    do busto (`assets/jhonatan-busto-recortado.png`) quando disponível, para os layouts H1/H2/H3.
    """
    if not caminho or os.environ.get("VIDEO_MAKER_USAR_AVATAR", "1") == "0":
        return []
    p_av = Path(caminho)
    if not p_av.exists():
        return []
    import cv2
    from PIL import Image, ImageDraw
    alpha_mask = None
    custom_av = os.environ.get("VIDEO_MAKER_AVATAR", "").strip()
    if (not custom_av) or ("jhonatan-avatar" in custom_av.lower()):
        busto_p = Path(__file__).resolve().parent.parent / "assets" / "jhonatan-busto-recortado.png"
        if busto_p.exists():
            try:
                alpha_mask = Image.open(busto_p).convert("RGBA").split()[3].resize((out_dim, out_dim), Image.Resampling.LANCZOS)
            except Exception:
                alpha_mask = None
    if alpha_mask is None:
        alpha_mask = Image.new("L", (out_dim, out_dim), 0)
        ImageDraw.Draw(alpha_mask).rounded_rectangle((0, 0, out_dim - 1, out_dim - 1), radius=out_dim // 6, fill=255)

    cap = cv2.VideoCapture(str(p_av))
    quadros = []
    while True:
        ok, q = cap.read()
        if not ok:
            break
        q_rs = cv2.resize(q, (out_dim, out_dim), interpolation=cv2.INTER_AREA)
        pil_q = Image.fromarray(cv2.cvtColor(q_rs, cv2.COLOR_BGR2RGB)).convert("RGBA")
        pil_q.putalpha(alpha_mask)
        quadros.append(pil_q)
    cap.release()
    return quadros


def _envelope(ffmpeg, mp3: Path, n: int) -> np.ndarray:
    _fl_env = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    raw = subprocess.run([ffmpeg, "-loglevel", "error", "-i", str(mp3), "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                         capture_output=True, timeout=45, creationflags=_fl_env).stdout
    a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    hop = 16000 // FPS
    env = np.array([np.sqrt(np.mean(a[i:i + hop] ** 2)) if i < len(a) else 0 for i in range(0, n * hop, hop)])
    env = env / (np.percentile(env, 95) + 1e-6)
    return np.clip(np.convolve(env, np.array([0.15, 0.70, 0.15], dtype=np.float32), mode="same"), 0, 1)


CENARIO_POR_ATO = {
    "apresentacao": "studio_split", "serie": "studio_split", "definicao": "studio_split", "engajamento": "studio_split",
    "agora": "cine_zoom", "contexto": "cine_zoom", "origem": "cine_zoom", "cta": "cine_zoom",
    "busca": "investigativo_hud", "youtube": "investigativo_hud", "fato": "investigativo_hud",
    "social_x": "studio_split", "social_reddit": "investigativo_hud",
}


def _planejar_cenas_v2(duracao: float, inicios: list[float], blocos: list[dict], fotos: list[dict],
                       n_clipes: int, cartoes: list[dict], quizzes: list[dict] | None = None,
                       n_prints_x: int = 0, n_prints_reddit: int = 0, ritmo: float | None = None,
                       termo: str = "", clipes_meta: list[dict] | None = None) -> list[dict]:
    """Cenas dinâmicas com múltiplos cenários: hook rápido (0-5s), gameplay HUD, prints reais X/Reddit,
    estúdio split, cartões animados e quiz interativo — sem ficar preso em um único cenário."""
    try:
        from robots.materiais import legenda_combina, _imagem_compativel_contexto
    except Exception:
        try:
            from materiais import legenda_combina, _imagem_compativel_contexto
        except Exception:
            legenda_combina = lambda a, b: 0
            _imagem_compativel_contexto = lambda a, b, c="": True
    base = _planejar_cenas(max(1, len(fotos)), duracao, ritmo, inicios=inicios)
    usados_cart, usados_clip, uso_foto = set(), 0, [0] * max(1, len(fotos))
    uso_clip = [0] * max(1, n_clipes)
    usados_x, usados_rd = 0, 0
    ultima_foto = -1
    ultimo_clipe = -1
    bloco_de = lambda t: max([i for i, ini in enumerate(inicios) if t >= ini - 0.05] or [0])
    _re_acao_cena = re.compile(
        r"\b(simula|corre|mostra|lan[çc]a|voa|dirige|ataca|acelera|revela|funciona|acontece|"
        r"treina|joga|explora|constru|rob[ôo]|foguete|est[áa]dio|trailer|gameplay|demo|"
        r"runs|trains|moves|shows|launches|flies|drives|reveals|works|builds|simulates|"
        r"zeigt|beweist|f[äa]hrt|fliegt|startet|enth[üu]llt|entdeckt|bewegt)\b",
        re.I,
    )

    cenarios_foto = ["studio_split", "cine_zoom", "investigativo_hud"]
    ultimo_cenario = ""
    dash_usados_sh: set[str] = set()
    _lang_sh_p = os.environ.get("VIDEO_MAKER_LANG", "pt-BR")
    # Cenário das fotos muda por ATO (bloco do roteiro): cada ato tem o seu, e dois atos seguidos nunca repetem
    cenario_do_ato: dict[int, str] = {}
    for bi_, bl_ in enumerate(blocos):
        cen_ = CENARIO_POR_ATO.get((bl_.get("tipo") or "").lower(), cenarios_foto[bi_ % len(cenarios_foto)])
        if bi_ > 0 and cen_ == cenario_do_ato.get(bi_ - 1):
            cen_ = cenarios_foto[(cenarios_foto.index(cen_) + 1) % len(cenarios_foto)]
        cenario_do_ato[bi_] = cen_
    try:
        try:
            from robots.free_engine import tem_conflito_dominio_visual as _conf_dom_sh
        except ImportError:
            from free_engine import tem_conflito_dominio_visual as _conf_dom_sh
    except Exception:
        _conf_dom_sh = lambda a, b: (False, 0)

    for k, c in enumerate(base):
        b = int(c["bloco_idx"]) if "bloco_idx" in c else bloco_de(c["ini"] + 0.05)
        bl = blocos[b] if b < len(blocos) else {"tipo": "", "texto": ""}
        escolhido = None
        # Regra 70% Fotos Reais / 20% Vídeos Reais / 5% Estratégicos / 5% Cards Gerados (máx. 1 card numérico real por Short)
        if k > 0 and not c.get("no_gancho") and ultimo_cenario != "cartao_animado" and len(usados_cart) < 1:
            for i, ct in enumerate(cartoes):
                if i in usados_cart:
                    continue
                if ct["tipo"] == "numero" and str(ct.get("valor") or "") in bl["texto"]:
                    escolhido = i
                elif ct["tipo"] == "linha" and bl["tipo"] in ("fato", "desenvolvimento", "cronologia", "contexto", "agora") and k >= len(base) // 3:
                    escolhido = i
                if escolhido is not None:
                    break
        if escolhido is not None:
            usados_cart.add(escolhido)
            c.update(kind="cartao", cartao=cartoes[escolhido], cenario="cartao_animado")
            ultimo_cenario = "cartao_animado"
            continue

        # No gancho (0-2.5s), cena 0 já abre com o melhor clipe real alinhado à fala do gancho (sem repetir imediatamente depois!)
        if c.get("no_gancho") and n_clipes and (k == 0 or (k == 1 and n_clipes >= 2)) and usados_clip < n_clipes:
            _ctx_hk = f"{bl.get('texto', '')} {bl.get('busca_visual', '')}"
            if clipes_meta:
                _cands_hk = [
                    ic for ic in range(n_clipes)
                    if uso_clip[ic] < 1 and ic != ultimo_clipe and int(clipes_meta[ic].get("bloco_idx", -1)) <= b
                ]
                if not _cands_hk and k == 0:
                    _cands_hk = [ic for ic in range(n_clipes) if uso_clip[ic] < 1 and ic != ultimo_clipe]
                if _cands_hk:
                    _cl_hk = max(
                        _cands_hk,
                        key=lambda ic: (
                            (500 if clipes_meta[ic].get("bloco_idx") == b else (-220 if clipes_meta[ic].get("bloco_idx", -1) > b else 0))
                            + 10 * legenda_combina(f"{clipes_meta[ic].get('title', '')} {clipes_meta[ic].get('legenda', '')}", _ctx_hk)
                            - 2000 * uso_clip[ic]
                        ),
                    )
                    _hk_txt = f"{clipes_meta[_cl_hk].get('title', '')} {clipes_meta[_cl_hk].get('legenda', '')}"
                    _conf_hk, _ = _conf_dom_sh(bl["texto"], _hk_txt)
                else:
                    _cl_hk, _conf_hk = -1, True
            else:
                _cl_hk = next((ic for ic in range(n_clipes) if uso_clip[ic] < 1 and ic != ultimo_clipe), usados_clip % n_clipes)
                _conf_hk = False
            if _cl_hk >= 0 and not _conf_hk:
                c.update(kind="clipe", clipe=_cl_hk, cenario="hook_cinema")
                uso_clip[_cl_hk] += 1
                usados_clip += 1
                ultimo_clipe = _cl_hk
                ultimo_cenario = "hook_cinema"
                continue

        # Item estratégico (~5% = máx. 1 prova social X/Reddit contextual por Short)
        txt_b = (bl.get("texto") or "").lower()
        tipo_b = (bl.get("tipo") or "").lower()
        _estrategicos_usados = usados_x + usados_rd
        quer_x = n_prints_x and (_estrategicos_usados < 1) and not c.get("no_gancho") and (
            tipo_b in ("x", "social_x") or "no x," in txt_b or "twitter" in txt_b or "viral" in txt_b or (k == 5)
        )
        quer_rd = n_prints_reddit and (_estrategicos_usados < 1) and not c.get("no_gancho") and (
            "reddit" in tipo_b or "reddit" in txt_b or "comunidade" in txt_b or (not n_prints_x and k == 5)
        )
        if quer_x and ultimo_cenario != "prova_social_x":
            c.update(kind="print_x", social_idx=usados_x, cenario="prova_social_x")
            usados_x += 1
            ultimo_cenario = "prova_social_x"
            continue
        if quer_rd and ultimo_cenario != "prova_social_reddit":
            c.update(kind="print_reddit", social_idx=usados_rd, cenario="prova_social_reddit")
            usados_rd += 1
            ultimo_cenario = "prova_social_reddit"
            continue

        # Alterna clipes de vídeo B-roll mudos em momentos exatos de ação/demonstração/revelação (ZERO repetição de clipe!)
        if n_clipes and not c.get("no_gancho") and bl["tipo"] != "cta":
            _eh_g6_sh = os.environ.get("VIDEO_MAKER_CHANNEL", "").strip().lower() == "dossies-gta-6"
            _clip_match_exato = next(
                (
                    i_cl for i_cl, cm_it in enumerate(clipes_meta or [])
                    if cm_it.get("bloco_idx") == b and i_cl != ultimo_clipe and (i_cl < len(uso_clip) and uso_clip[i_cl] == 0)
                ),
                -1,
            )
            _eh_acao_agora = bool(_re_acao_cena.search(txt_b)) or tipo_b in ("virada", "climax", "revelacao", "acao")
            _tem_inedito_cl = any(uso_clip[ic] == 0 for ic in range(n_clipes))
            _tem_match_cl = (_clip_match_exato >= 0) or (
                clipes_meta and any(
                    uso_clip[ic] == 0 and legenda_combina(f"{clipes_meta[ic].get('title', '')} {clipes_meta[ic].get('legenda', '')}", f"{bl.get('texto', '')} {bl.get('busca_visual', '')}") >= 2
                    for ic in range(n_clipes)
                )
            )
            if _eh_g6_sh and _tem_inedito_cl:
                _ritmo_clipe = k >= 1 and (k % 4 != 3)
            else:
                _ritmo_clipe = ultimo_cenario != "gameplay_hud" and k >= 1 and (_tem_match_cl or _eh_acao_agora or (k % 4 == 2))
            if _tem_inedito_cl and (_clip_match_exato >= 0 or _ritmo_clipe):
                if _clip_match_exato >= 0:
                    cl_idx = _clip_match_exato
                elif clipes_meta:
                    _ctx_cl_b = f"{bl.get('texto', '')} {bl.get('busca_visual', '')}"
                    _disp_cl_b: dict[int, int] = {}
                    for _ci_d, _cm_d in enumerate(clipes_meta[:n_clipes]):
                        if uso_clip[_ci_d] == 0:
                            _bc_d = int(_cm_d.get("bloco_idx", -1))
                            if _bc_d >= 0:
                                _disp_cl_b[_bc_d] = _disp_cl_b.get(_bc_d, 0) + 1
                    _ineditos = [ic for ic in range(n_clipes) if uso_clip[ic] == 0 and ic != ultimo_clipe]
                    if _ineditos:
                        cl_idx = max(
                            _ineditos,
                            key=lambda ic: (
                                (500 if clipes_meta[ic].get("bloco_idx") == b else (
                                    (-900 if _disp_cl_b.get(int(clipes_meta[ic].get("bloco_idx", -1)), 0) <= 1 else -180)
                                    if clipes_meta[ic].get("bloco_idx", -1) > b else 0
                                ))
                                + 10 * legenda_combina(f"{clipes_meta[ic].get('title', '')} {clipes_meta[ic].get('legenda', '')}", _ctx_cl_b)
                            ),
                        )
                    else:
                        cl_idx = -1
                else:
                    cl_idx = next((ic for ic in range(n_clipes) if ic != ultimo_clipe and uso_clip[ic] == 0), -1)
                _cl_meta_txt = ""
                _reservado_outro = False
                if cl_idx >= 0 and clipes_meta and cl_idx < len(clipes_meta):
                    _cl_meta_txt = f"{clipes_meta[cl_idx].get('title', '')} {clipes_meta[cl_idx].get('legenda', '')}"
                    _b_res = int(clipes_meta[cl_idx].get("bloco_idx", -1))
                    if _b_res > b and not _eh_g6_sh:
                        _reservado_outro = True
                    elif _b_res > b and _eh_g6_sh:
                        # No modo GTA 6 (70% vídeo), só segura se for o único clipe daquele bloco futuro ainda não usado
                        _n_fut_cl = sum(1 for _j, _m in enumerate(clipes_meta[:n_clipes]) if uso_clip[_j] == 0 and int(_m.get("bloco_idx", -1)) == _b_res)
                        if _n_fut_cl <= 1 and _b_res < len(blocos) - 1:
                            _reservado_outro = True
                _conf_cl, _ = _conf_dom_sh(bl["texto"], _cl_meta_txt) if cl_idx >= 0 else (True, 0)
                _max_uso_cl = 1  # Regra estrita: cada clipe toca NO MÁXIMO 1 vez no Short (zero repetição!)
                _teto_clipes_sh = min(n_clipes, 14) if _eh_g6_sh else (min(n_clipes, 8) if n_clipes >= 4 else n_clipes)
                _ja_usado_cl = cl_idx < 0 or (cl_idx < len(uso_clip) and uso_clip[cl_idx] >= _max_uso_cl)
                _mesmo_seguido = (cl_idx == ultimo_clipe and n_clipes > 1)
                if not _conf_cl and not _ja_usado_cl and not _reservado_outro and not _mesmo_seguido and usados_clip < _teto_clipes_sh:
                    c.update(kind="clipe", clipe=cl_idx, cenario="gameplay_hud")
                    if cl_idx < len(uso_clip):
                        uso_clip[cl_idx] += 1
                    usados_clip += 1
                    ultimo_clipe = cl_idx
                    ultimo_cenario = "gameplay_hud"
                    continue

        # Fallback: se ainda não usou o item estratégico (5% = máx. 1 prova social por Short) perto do meio e bloco não é CTA
        if not c.get("no_gancho") and bl["tipo"] != "cta" and (usados_x + usados_rd) < 1 and k == 6:
            if usados_x < n_prints_x and ultimo_cenario != "prova_social_x":
                c.update(kind="print_x", social_idx=usados_x, cenario="prova_social_x")
                usados_x += 1
                ultimo_cenario = "prova_social_x"
                continue
            if usados_rd < n_prints_reddit and ultimo_cenario != "prova_social_reddit":
                c.update(kind="print_reddit", social_idx=usados_rd, cenario="prova_social_reddit")
                usados_rd += 1
                ultimo_cenario = "prova_social_reddit"
                continue

        # Foto segura sincronizada 1:1 com a fala e busca_visual do bloco atual `b` (protege a última foto dedicada de blocos futuros!)
        melhor, nota_m = 0, -1e9
        _n_nao_card = sum(1 for fo_ in (fotos or []) if not fo_.get("eh_card"))
        _ctx_bloco_full = f"{bl.get('texto', '')} {bl.get('busca_visual', '')} {bl.get('badge', '')}".strip()
        _disp_por_bloco: dict[int, int] = {}
        for _fi_d, _fo_d in enumerate(fotos or []):
            if not _fo_d.get("eh_card") and uso_foto[_fi_d] == 0:
                _bd = int(_fo_d.get("bloco_idx", -1))
                if _bd >= 0:
                    _disp_por_bloco[_bd] = _disp_por_bloco.get(_bd, 0) + 1
        for i, fo in enumerate(fotos or [{}]):
            if c.get("no_gancho") and _n_nao_card >= 1 and fo.get("eh_card"):
                continue
            leg_fo = f"{fo.get('legenda', '')} {fo.get('query_origem', '')}".strip()
            ok_ctx = _imagem_compativel_contexto(leg_fo, termo, _ctx_bloco_full)
            if not ok_ctx:
                sc_sem = -1000.0
            else:
                _b_fo = int(fo.get("bloco_idx", -1))
                if _b_fo == b and not fo.get("eh_card"):
                    _bonus_bloco = 1800.0
                elif _b_fo > b and not fo.get("eh_card"):
                    # Barreira absoluta (-50000) se for a ÚNICA foto dedicada restante daquele bloco futuro; -450 se houver sobra
                    _bonus_bloco = -50000.0 if _disp_por_bloco.get(_b_fo, 0) <= 1 else -450.0
                else:
                    _bonus_bloco = 0.0
                sc_sem = _bonus_bloco + (32.0 * legenda_combina(leg_fo, _ctx_bloco_full))
            _conf_f, _bonus_f = _conf_dom_sh(_ctx_bloco_full, leg_fo)
            _pen_rep = 1200.0 if (i == ultima_foto and len(fotos) > 1) else 0.0
            nota = sc_sem + _bonus_f - 5500.0 * uso_foto[i] - _pen_rep - 0.01 * i
            if nota > nota_m:
                melhor, nota_m = i, nota

        if fotos and melhor < len(fotos) and fotos[melhor].get("eh_card"):
            c.update(
                kind="card_editorial",
                foto=melhor,
                cenario="hook_cinema" if c.get("no_gancho") else "studio_split",
                editorial_text=bl["texto"],
            )
            uso_foto[melhor] += 1
            ultima_foto = melhor
            ultimo_cenario = c["cenario"]
            continue

        _tem_dados_perg_sh = bool(
            re.search(
                r"\b\d+(?:[.,]\d+)?\s*(?:%|percent|prozent|milh[õo]es|bilh[õo]es|trilh[õo]es|"
                r"million(?:en)?|billion|milliarden|trillion|mil\b|x\b|vezes\b|times\b|"
                r"anos\b|years\b|jahre\b|gb\b|tb\b|km\b|mw\b|gw\b)",
                txt_b,
                re.I,
            )
        )
        _cards_tot_usados = len(dash_usados_sh) + len(usados_cart) + sum(1 for c_prev in base[:k] if c_prev.get("kind") in ("card_editorial", "motion_editorial"))
        _precisa_dash_sh = (
            k >= 2
            and not c.get("no_gancho")
            and bl["tipo"] != "cta"
            and ultimo_cenario != "dashboard_tempo_real"
            and _tem_dados_perg_sh
            and _cards_tot_usados < 1
        )
        _dash_ok_spec = None
        if _precisa_dash_sh:
            try:
                try:
                    from robots import free_engine as _FE_SH
                except ImportError:
                    import free_engine as _FE_SH
                if hasattr(_FE_SH, "gerar_spec_dashboard_contextual"):
                    _spec_s = _FE_SH.gerar_spec_dashboard_contextual(
                        bl["texto"],
                        bl["texto"],
                        bl.get("destaques") or [termo],
                        termo,
                        k + 1,
                        lang=_lang_sh_p,
                    )
                    _sig_s = f"{_spec_s.get('dash_type')}:{( _spec_s.get('headline') or '')[:32].lower()}"
                    if _sig_s in dash_usados_sh:
                        _alt_ds = ("metric_bars", "trend_curve", "term_card", "poll_3_opts")[(k + 1) % 4]
                        _spec_s = _FE_SH.gerar_spec_dashboard_contextual(
                            bl["texto"], bl["texto"], bl.get("destaques") or [termo], termo, k + 1, lang=_lang_sh_p, forcar_tipo=_alt_ds
                        )
                        _sig_s = f"{_spec_s.get('dash_type')}:{( _spec_s.get('headline') or '')[:32].lower()}"
                    if _sig_s not in dash_usados_sh:
                        dash_usados_sh.add(_sig_s)
                        _dash_ok_spec = _spec_s
            except Exception:
                _dash_ok_spec = None

        if _dash_ok_spec is not None:
            c.update(kind="dashboard_realtime", dash_spec=_dash_ok_spec, cenario="dashboard_tempo_real")
            ultimo_cenario = "dashboard_tempo_real"
            continue

        _ed_mode = ""
        try:
            try:
                from robots.motion_editorial import escolher_template_editorial as _esc_ed
            except ImportError:
                from motion_editorial import escolher_template_editorial as _esc_ed
            _ed_mode = _esc_ed(bl["texto"], tem_numeros=_tem_dados_perg_sh)
        except Exception:
            _ed_mode = ""

        if (
            not c.get("no_gancho")
            and bl["tipo"] != "cta"
            and ultimo_cenario != "motion_editorial"
            and _ed_mode in ("fan_stack", "tilted_metrics", "status_tabs", "ranking_card")
            and _tem_dados_perg_sh
            and _cards_tot_usados < 1
            and k % 3 == 2
        ):
            c.update(
                kind="motion_editorial",
                foto=melhor,
                editorial_mode=_ed_mode,
                editorial_text=bl["texto"],
                editorial_badge=bl.get("badge") or termo,
                cenario="motion_editorial",
            )
            uso_foto[melhor] += 1
            ultima_foto = melhor
            ultimo_cenario = "motion_editorial"
            continue

        cen = "hook_cinema" if c.get("no_gancho") else cenario_do_ato.get(b, cenarios_foto[k % len(cenarios_foto)])
        c.update(
            kind="foto",
            foto=melhor,
            aperto=1.0 + 0.06 * (uso_foto[melhor] % 3),
            cenario=cen,
            bw_quote=(_ed_mode == "bw_quote" and not c.get("no_gancho")),
            profile_float=(_ed_mode == "profile_float" and not c.get("no_gancho") and k >= 2),
            editorial_text=bl["texto"],
        )
        uso_foto[melhor] += 1
        ultima_foto = melhor
        ultimo_cenario = cen

    # QUIZ: na cena logo ANTES do bloco que fala o número
    for q in quizzes or []:
        bq = next((i for i, b in enumerate(blocos) if q["valor"] in b["texto"] and i >= 1), None)
        if bq is None:
            continue
        alvo = [k for k, c in enumerate(base) if k >= 3 and c["fim"] <= inicios[bq] + 0.4 and c["kind"] not in ("cartao", "print_x", "print_reddit")]
        if alvo:
            base[alvo[-1]].update(kind="quiz", quiz=q, cenario="quiz")
            break

    # LOOP INFINITO VISUAL (Match-Cut): apenas se explicitamente habilitado para evitar que o final repita o início
    if False and len(base) >= 3:
        c0 = base[0]
        c_last = base[-1]
        if c0.get("kind") == "clipe" and c0.get("clipe") is not None:
            c_last.update(kind="clipe", clipe=c0["clipe"], cenario=c0.get("cenario", "hook_cinema"))
        elif c0.get("kind") in ("foto", "card_editorial"):
            c_last.update(
                kind="foto",
                foto=c0.get("foto", 0),
                cenario=c0.get("cenario", "hook_cinema"),
                mov="zoom_in_suave",
                aperto=1.0,
            )
    return base


def _comp_social_ou_split(social_bgr: np.ndarray | None, fundo_bgr: np.ndarray, mode: str,
                          p: float, titulo_topo: str = "", com_avatar: bool = True) -> np.ndarray:
    """Compõe cenário visual distinto para prints de X/Reddit ou tela dividida de estúdio."""
    import cv2
    from PIL import Image, ImageDraw
    # Fundo animado com blur colorido distinto por cenário
    base = cv2.resize(fundo_bgr, (W, H), interpolation=cv2.INTER_AREA)
    base = cv2.GaussianBlur(base, (51, 51), 0)
    if mode == "prova_social_x":
        tint = np.array([34, 20, 10], dtype=np.float32)       # azul X escuro (BGR)
        borda_rgb = (29, 155, 240)
    elif mode == "prova_social_reddit":
        tint = np.array([16, 18, 38], dtype=np.float32)       # laranja/escuro Reddit (BGR)
        borda_rgb = (255, 92, 36)
    else:
        tint = np.array([28, 22, 14], dtype=np.float32)       # estúdio tech
        borda_rgb = (0, 229, 255)
    bg_f = np.clip(base.astype(np.float32) * 0.28 + tint * 0.72, 0, 255).astype(np.uint8)
    pil_bg = Image.fromarray(cv2.cvtColor(bg_f, cv2.COLOR_BGR2RGB))
    dr = ImageDraw.Draw(pil_bg)

    if mode == "studio_split" and social_bgr is None:
        if com_avatar:
            # Painel luminoso na parte superior (y 265..855) e estúdio escuro embaixo para o apresentador
            ratio = min(940 / max(1, fundo_bgr.shape[1]), 590 / max(1, fundo_bgr.shape[0]))
            nw, nh = max(64, int(fundo_bgr.shape[1] * ratio)), max(64, int(fundo_bgr.shape[0] * ratio))
            fg = cv2.resize(fundo_bgr, (nw, nh), interpolation=cv2.INTER_LANCZOS4)
            fg_pil = Image.fromarray(cv2.cvtColor(fg, cv2.COLOR_BGR2RGB))
            px, py = (W - nw) // 2, 265 + max(0, (590 - nh) // 2)
            dr.rounded_rectangle((px - 8, py - 8, px + nw + 8, py + nh + 8), radius=26, fill=(10, 14, 24), outline=borda_rgb, width=5)
            pil_bg.paste(fg_pil, (px, py))
        else:
            # Modo faceless/dark: quadro widescreen compacto e centralizado na janela superior (acima da legenda)
            ratio = min(940 / max(1, fundo_bgr.shape[1]), 590 / max(1, fundo_bgr.shape[0]))
            nw, nh = max(64, int(fundo_bgr.shape[1] * ratio)), max(64, int(fundo_bgr.shape[0] * ratio))
            fg = cv2.resize(fundo_bgr, (nw, nh), interpolation=cv2.INTER_LANCZOS4)
            fg_pil = Image.fromarray(cv2.cvtColor(fg, cv2.COLOR_BGR2RGB))
            px, py = (W - nw) // 2, 265 + max(0, (590 - nh) // 2)
            dr.rounded_rectangle((px - 10, py - 10, px + nw + 10, py + nh + 10), radius=28, fill=(10, 14, 24), outline=borda_rgb, width=5)
            pil_bg.paste(fg_pil, (px, py))
    elif social_bgr is not None:
        # Print real do X / Reddit, card editorial ou painel ao vivo 100% nítido na janela superior (y 265..855)
        sh, sw = social_bgr.shape[:2]
        max_h_soc = 590.0
        escala = min(940.0 / max(1, sw), max_h_soc / max(1, sh))
        tw, th = max(80, int(sw * escala)), max(80, int(sh * escala))
        card = cv2.resize(social_bgr, (tw, th), interpolation=cv2.INTER_LANCZOS4)
        card_pil = Image.fromarray(cv2.cvtColor(card, cv2.COLOR_BGR2RGB))
        cx = (W - tw) // 2
        cy = 265 + max(0, (590 - th) // 2)
        dr.rounded_rectangle((cx - 10, cy - 10, cx + tw + 10, cy + th + 10), radius=30, fill=(8, 12, 22), outline=borda_rgb, width=5)
        pil_bg.paste(card_pil, (cx, cy))
    return cv2.cvtColor(np.asarray(pil_bg), cv2.COLOR_RGB2BGR)


_TINTAS_CENARIO: dict = {}


_SPOTLIGHT_MASKS: dict[tuple[int, int, int], np.ndarray] = {}


def _aplicar_cenario(quadro_bgr: np.ndarray, cenario: str, t: float) -> np.ndarray:
    """Dá uma cara própria a cada cenário: cine_zoom (grade quente + spotlight dinâmico), investigativo_hud
    (grade fria + mira + varredura + spotlight), gameplay_hud (cantoneiras douradas). Devolve quadro novo."""
    import cv2
    import math as _math_sr
    cores = {"cine_zoom": (20, 70, 150), "investigativo_hud": (120, 70, 10), "gameplay_hud": (0, 0, 0)}
    if cenario not in cores:
        return quadro_bgr
    h, w = quadro_bgr.shape[:2]
    chave_t = (cenario, h, w)
    if chave_t not in _TINTAS_CENARIO:
        tinta = np.zeros((h, w, 3), np.uint8)
        tinta[:] = cores[cenario]
        _TINTAS_CENARIO[chave_t] = tinta
    forca = {"cine_zoom": 0.10, "investigativo_hud": 0.14, "gameplay_hud": 0.0}[cenario]
    out = cv2.addWeighted(quadro_bgr, 1.0 - forca, _TINTAS_CENARIO[chave_t], forca, 0) if forca else quadro_bgr.copy()
    if cenario in ("cine_zoom", "investigativo_hud"):
        sp_slot = int(t * 2.5) % 8
        sp_key = (h, w, sp_slot)
        if sp_key not in _SPOTLIGHT_MASKS:
            ang = (sp_slot / 8.0) * 2.0 * _math_sr.pi
            yy, xx = np.ogrid[:h, :w]
            cy_s = h * (0.34 + 0.05 * _math_sr.cos(ang))
            cx_s = w * (0.50 + 0.10 * _math_sr.sin(ang))
            dist2 = ((xx - cx_s) / max(1.0, w * 0.46)) ** 2 + ((yy - cy_s) / max(1.0, h * 0.35)) ** 2
            spot = np.clip(1.10 - 0.26 * np.clip(dist2, 0.0, 1.4), 0.78, 1.10).astype(np.float32)
            _SPOTLIGHT_MASKS[sp_key] = spot[:, :, None]
        out = np.clip(out.astype(np.float32) * _SPOTLIGHT_MASKS[sp_key], 0, 255).astype(np.uint8)
    if cenario in ("investigativo_hud", "gameplay_hud"):
        cor = (255, 229, 0) if cenario == "investigativo_hud" else (0, 196, 255)          # BGR: ciano / ouro
        x0, y0, x1, y1, L = 54, 250, w - 54, 930, 70
        for (cx, cy, dx, dy) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
            cv2.line(out, (cx, cy), (cx + dx * L, cy), cor, 5, cv2.LINE_AA)
            cv2.line(out, (cx, cy), (cx, cy + dy * L), cor, 5, cv2.LINE_AA)
        if cenario == "investigativo_hud":
            ys = y0 + int((t * 230.0) % (y1 - y0))
            cv2.line(out, (x0 + 12, ys), (x1 - 12, ys), cor, 2, cv2.LINE_AA)
    return out


def _preparar_thumb_frame0(midias: dict, pasta: Path, termo: str, lista_fotos: list[dict],
                           cv2, fe=None) -> np.ndarray | None:
    """Garante e carrega a thumbnail viral 1080x1920 para o quadro 0 e salva shorts-capa.jpg."""
    thumb_p = Path(midias["thumbnail_frame0"]) if midias.get("thumbnail_frame0") else (pasta / "shorts-thumb-frame0.png")
    if not thumb_p.exists():
        try:
            try:
                from robots.midia_segura import gerar_thumbnail_viral
            except ImportError:
                from midia_segura import gerar_thumbnail_viral
            foto_ref = None
            _melhor_sc_sh = -1e9
            for _m_f in (lista_fotos or []):
                _fp_c = Path(_m_f["arquivo"])
                if not _fp_c.exists():
                    continue
                try:
                    from PIL import Image
                    with Image.open(_fp_c) as _im_sh:
                        _arr_sh = np.asarray(_im_sh.convert("RGB").resize((160, 90)))
                    _g_sh = cv2.cvtColor(_arr_sh, cv2.COLOR_RGB2GRAY)
                    _wh_r = float(np.mean(_g_sh > 235))
                    _sc_sh = float(np.std(_g_sh)) - (_wh_r * 160.0)
                    if _sc_sh > _melhor_sc_sh:
                        _melhor_sc_sh = _sc_sh
                        foto_ref = _fp_c
                except Exception:
                    if foto_ref is None:
                        foto_ref = _fp_c
            prints_capa = [p for p in list(midias.get("prints_x") or []) + list(midias.get("prints_reddit") or [])
                           if Path(p).exists()]
            avatar_capa = midias.get("avatar")
            usar_av = bool(midias.get("usar_avatar", os.environ.get("VIDEO_MAKER_USAR_AVATAR", "1") != "0"))
            av_p_f0 = Path(avatar_capa) if avatar_capa else (fe.get_avatar_path() if (usar_av and fe and hasattr(fe, "get_avatar_path")) else None)
            _enigma_env_r = str(os.environ.get("VIDEO_MAKER_ENIGMA_IMG") or "").strip()
            _enigma_p_r = Path(_enigma_env_r) if (_enigma_env_r and Path(_enigma_env_r).exists()) else None
            thumb_p = gerar_thumbnail_viral(
                termo=termo,
                parte=int(midias.get("parte") or 0),
                total_partes=int(midias.get("total_partes") or 0),
                headline=str(midias.get("gancho_capa") or termo),
                pasta=pasta,
                fe=fe,
                avatar_path=av_p_f0 if usar_av else None,
                fundo_path=foto_ref,
                print_social_path=Path(prints_capa[0]) if prints_capa else None,
                enigma_path=_enigma_p_r,
                subtitulo_prova=str(midias.get("subtitulo_prova") or ""),
            )
        except Exception as err:
            print(f"> [shorts] thumbnail frame 0 indisponível ({err})")
            return None
    im = cv2.imread(str(thumb_p)) if thumb_p and thumb_p.exists() else None
    if im is None:
        return None
    if im.shape[:2] != (H, W):
        im = cv2.resize(im, (W, H), interpolation=cv2.INTER_LANCZOS4)
    try:
        if not (pasta / "shorts-capa.jpg").exists():
            cv2.imwrite(str(pasta / "shorts-capa.jpg"), im, [cv2.IMWRITE_JPEG_QUALITY, 95])
        if not (pasta / "youtube-thumbnail.jpg").exists():
            cv2.imwrite(str(pasta / "youtube-thumbnail.jpg"), im, [cv2.IMWRITE_JPEG_QUALITY, 95])
    except Exception:
        pass
    return im


def _desenhar_avatar_suave(tela, av: list, env: np.ndarray, aneis: list, mascara, handle,
                           f: int, t: float, cv2, pil_image_mod, inicio_s: float = 0.0) -> None:
    """Mantém o apresentador 100% estático na posição fixa desde o início (ou só o selo do canal no modo dark)."""
    if t < inicio_s:
        return
    if not av:
        tela.paste(handle, (AV_CX - handle.width // 2, H - 155), handle)
        return
    desloc_y = 0
    aq = av[min(f, len(av) - 1)]
    av_pil = pil_image_mod.fromarray(cv2.cvtColor(aq, cv2.COLOR_BGR2RGB))
    anel = aneis[2]
    c_cx, c_cy = AV_CX, AV_CY + desloc_y
    tela.paste(anel, (c_cx - anel.width // 2, c_cy - anel.height // 2), anel)
    tela.paste(av_pil, (c_cx - AV_TAM // 2, c_cy - AV_TAM // 2), mascara)
    tela.paste(handle, (c_cx - handle.width // 2, c_cy + AV_TAM // 2 - 18), handle)


def renderizar_short(fe, ffmpeg: str, pasta: Path, termo: str, blocos: list[dict], legendas: list[dict],
                     inicios_blocos: list[float], fotos: list[Path], avatar_mp4: Path | None, voz_mp3: Path,
                     duracao: float, saida: Path, trilha: Path | None = None, midias: dict | None = None) -> Path:
    """midias (opcional, de robots/materiais.py ou midia_segura.py):
    {"fotos": [...], "clipes": [...], "cartoes": [...], "prints_x": [...], "prints_reddit": [...],
     "thumbnail_frame0": Path, "parte": int, "total_partes": int, "gancho_capa": str,
     "plano_animacao_2d": dict (robots/animacao_2d.py — FASE 1, réplica exata do formato animado)}."""
    # ENCAIXE DO MOTOR 2D (FASE 1): com o motor disponível, o render animado
    # assume a partir do plano; sem motor, segue o caminho legado abaixo.
    _plano_a2d = (midias or {}).get("plano_animacao_2d") or {}
    if isinstance(_plano_a2d, dict) and _plano_a2d.get("motor_disponivel"):
        from robots import animacao_2d as _A2D_R
        print("> [animacao-2d] Motor disponível — render animado frame a frame.", flush=True)
        return _A2D_R.renderizar_short_animado(
            _plano_a2d, voz_mp3, Path(pasta) / "legendas.srt", saida
        )
    try:
        from robots.hw_accel import TravaEnergiaWindows
    except ImportError:
        try:
            from hw_accel import TravaEnergiaWindows  # type: ignore
        except ImportError:
            TravaEnergiaWindows = None

    _trava_sh = TravaEnergiaWindows() if TravaEnergiaWindows is not None else None
    if _trava_sh is not None:
        _trava_sh.__enter__()

    try:
        return _renderizar_short_exec(
            fe, ffmpeg, pasta, termo, blocos, legendas,
            inicios_blocos, fotos, avatar_mp4, voz_mp3,
            duracao, saida, trilha=trilha, midias=midias
        )
    finally:
        if _trava_sh is not None:
            try:
                _trava_sh.__exit__(None, None, None)
            except Exception:
                pass


def _renderizar_short_exec(fe, ffmpeg: str, pasta: Path, termo: str, blocos: list[dict], legendas: list[dict],
                           inicios_blocos: list[float], fotos: list[Path], avatar_mp4: Path | None, voz_mp3: Path,
                           duracao: float, saida: Path, trilha: Path | None = None, midias: dict | None = None) -> Path:
    import cv2
    from PIL import Image, ImageDraw

    midias = midias or {}
    tempos = [pw for lg in (legendas or []) for pw in (lg.get("palavras") or [])]
    _cid_sr = str(os.environ.get("VIDEO_MAKER_CHANNEL") or midias.get("canal_id") or "jhonatan-satiro").strip()
    _lang_sr = str(os.environ.get("VIDEO_MAKER_LANG") or midias.get("idioma") or "pt-BR").strip() or "pt-BR"
    # Modo de legenda por nicho (decisão C3, docs/padroes-virais.md regra 3):
    # grande = karaokê palavra por palavra (narração/tutorial/glitch/constelação);
    # pequena = discreta no rodapé (vlog); nenhuma = drama/mistério/gag.
    _modo_legenda = str(midias.get("modo_legenda") or os.environ.get("VIDEO_MAKER_MODO_LEGENDA") or "grande").strip().lower()
    if _modo_legenda not in ("grande", "pequena", "nenhuma", "gigante"):
        _modo_legenda = "grande"
    _leg_extras = midias.get("fotos_extras_legendas") or {}
    lista_fotos = [m for m in midias.get("fotos", []) if Path(m["arquivo"]).exists()] + \
        [{"arquivo": p, "legenda": _leg_extras.get(str(p), ""), "origem": "busca"} for p in fotos]
    clipes_meta = [m for m in midias.get("clipes", []) if Path(m["arquivo"]).exists()]
    clipes = [m["arquivo"] for m in clipes_meta]
    cartoes = midias.get("cartoes", [])
    if not str(os.environ.get("VIDEO_MAKER_LANG") or "pt-BR").lower().startswith("pt"):
        # Cartões da Wikipédia em PT (ficha, mapa, linha) são omitidos em outros idiomas,
        # mas cartões dinâmicos de NÚMERO extraídos do próprio roteiro no idioma alvo são preservados!
        cartoes = [c for c in cartoes if isinstance(c, dict) and c.get("tipo") == "numero"]
    prints_x_imgs = [im for p in midias.get("prints_x", []) if Path(p).exists() and (im := cv2.imread(str(p))) is not None]
    prints_rd_imgs = [im for p in midias.get("prints_reddit", []) if Path(p).exists() and (im := cv2.imread(str(p))) is not None]
    thumb_frame0_bgr = _preparar_thumb_frame0(midias, pasta, termo, lista_fotos, cv2, fe)
    _orq_checkpoint(
        6,
        "Thumbnail & 3 Primeiros Frames (Short)",
        f"frame0={'OK' if thumb_frame0_bgr is not None else 'Fallback'} | termo='{termo}'",
        pasta=pasta,
        ok=thumb_frame0_bgr is not None,
    )
    layout_v = (midias.get("layout") or {}).get("estrutura_viral") or {}
    cenarios_layout = set(layout_v.get("cenarios_dinamicos") or [])
    if cenarios_layout and "prova_social_x" not in cenarios_layout:
        prints_x_imgs = []
    if cenarios_layout and "prova_social_reddit" not in cenarios_layout:
        prints_rd_imgs = []

    # --- fotos preparadas (BGR) + foco
    imgs = []
    for m in lista_fotos:
        im = cv2.imread(str(m["arquivo"]))
        if im is None:
            continue
        lim = 2200
        if max(im.shape[:2]) > lim:
            e = lim / max(im.shape[:2])
            im = cv2.resize(im, (int(im.shape[1] * e), int(im.shape[0] * e)), interpolation=cv2.INTER_AREA)
        _arq_s = str(m.get("arquivo") or "")
        _eh_card_m = bool(m.get("eh_card")) or bool(re.search(r"(?:^|[\\/])(card_cena_|grafico_lacuna_|cartao_)", _arq_s, re.I))
        imgs.append({
            "img": im,
            "foco": _foco(im),
            "legenda": m.get("legenda", ""),
            "query_origem": m.get("query_origem", ""),
            "bloco_idx": m.get("bloco_idx", -1),
            "origem": m.get("origem", ""),
            "eh_card": _eh_card_m,
        })
    if not imgs:
        fundo = np.zeros((H, W, 3), np.uint8)
        fundo[:] = (40, 25, 20)
        imgs = [{"img": fundo, "foco": (0.5, 0.5), "legenda": "", "origem": "", "eh_card": False}]
    try:
        from robots import engajamento as EG
    except ImportError:
        import engajamento as EG
    quizzes = []
    for ct in cartoes:
        if ct.get("tipo") == "numero":
            q = EG.montar_quiz(ct, termo + ct["valor"])
            if q:
                quizzes.append(q)
    cenas = _planejar_cenas_v2(
        duracao, inicios_blocos, blocos, imgs, len(clipes), cartoes, quizzes,
        n_prints_x=len(prints_x_imgs), n_prints_reddit=len(prints_rd_imgs),
        ritmo=layout_v.get("ritmo_corte_s"), termo=termo, clipes_meta=clipes_meta,
    )
    # Exclusivo dossies-gta-6: eleva a proporção de vídeos reais de GTA 6 usando SOMENTE clipes inéditos (ZERO repetição!)
    if _cid_sr == "dossies-gta-6" and clipes:
        _usados_g6 = {int(c_.get("clipe")) for c_ in cenas if c_.get("kind") == "clipe" and c_.get("clipe") is not None}
        _livres_g6 = [ic for ic in range(len(clipes)) if ic not in _usados_g6]
        for _i_cg, _c_cg in enumerate(cenas):
            if not _livres_g6:
                break
            _b_cg = int(_c_cg.get("bloco_idx", 0))
            _eh_cta_cg = (_b_cg < len(blocos) and str(blocos[_b_cg].get("tipo") or "").lower() == "cta")
            if _c_cg.get("kind") == "foto" and not _eh_cta_cg and (_i_cg % 4 != 3):
                _cl_novo_g6 = _livres_g6.pop(0)
                _c_cg["kind"] = "clipe"
                _c_cg["clipe"] = _cl_novo_g6
                _c_cg["cenario"] = "hook_cinema"
                _usados_g6.add(_cl_novo_g6)
    # --- Clipes demonstrativos estratégicos com áudio original (curtos e rápidos) + narrador 100% calado ---
    clipes_audio_pecas_sh: list[tuple[Path, float, float]] = []
    try:
        for _cm in clipes_meta:
            if "has_audio" not in _cm and hasattr(fe, "probe_audio_clipe"):
                _ha_c, _, _ad_c = fe.probe_audio_clipe(ffmpeg, Path(_cm["arquivo"]))
                _cm["has_audio"] = bool(_ha_c)
                _cm["audio_dur"] = float(_ad_c)
        _tk_termo_aud = {
            w for w in re.findall(r"[a-zA-ZÀ-ÿ0-9]{4,}", str(termo or "").lower())
            if w not in {"sobre", "como", "para", "agora", "hoje", "mais", "mundo"}
        }
        _aud_clip_idxs = []
        for i_cm, _cm in enumerate(clipes_meta):
            if not _cm.get("has_audio") or _cm.get("audio_mudo"):
                continue
            _src_cm = f"{_cm.get('source', '')} {_cm.get('origem_url', '')} {_cm.get('tipo_fonte', '')}".lower()
            if any(sb in _src_cm for sb in ("archive.org", "pexels", "pixabay", "wikimedia", "gameplay_archive", "broll")):
                continue
            _tit_cm = f"{_cm.get('title', '')} {_cm.get('legenda', '')}".lower()
            if _tk_termo_aud and not any(t in _tit_cm for t in _tk_termo_aud):
                continue
            _aud_clip_idxs.append(i_cm)
        if _aud_clip_idxs and len(inicios_blocos) >= 3 and duracao >= 22.0 and hasattr(fe, "montar_faixa_audio_clipes"):
            _re_demo_sh = re.compile(
                r"\b(veja|ou[cç]a|assista|clipe|v[ií]deo|lan[cç]amento|an[uú]ncio|ao vivo|palco|rea[cç][aã]o|"
                r"som|áudio|demo|watch|listen|hear|live|stage|reveal|sound|audio|escucha|mira|schau|h[oö]r)\b",
                re.I,
            )
            _cands_bi = []
            for _bi_s in range(1, len(inicios_blocos) - 1):
                _t_sp = float(inicios_blocos[_bi_s])
                if 10.0 <= _t_sp <= (duracao - 10.0):
                    _txt_adj = f"{blocos[_bi_s - 1].get('texto', '')} {blocos[_bi_s].get('texto', '')}"
                    _score_b = 2 if _re_demo_sh.search(_txt_adj) else 1
                    _cands_bi.append((_score_b, _bi_s, _t_sp))
            _cands_bi.sort(key=lambda x: (-x[0], abs(x[2] - duracao * 0.5)))
            _escolhidos_bi = []
            for _, _bi_s, _t_sp in _cands_bi:
                if len(_escolhidos_bi) >= (2 if (duracao >= 65.0 and len(_aud_clip_idxs) >= 2) else 1):
                    break
                if all(abs(_t_sp - _t_prev) >= 26.0 for _, _t_prev in _escolhidos_bi):
                    _escolhidos_bi.append((_bi_s, _t_sp))
            _escolhidos_bi.sort(key=lambda x: x[0])
            if _escolhidos_bi and Path(voz_mp3).exists():
                import wave as _wave_sh
                _sr_sh = 44100
                _fl_prv = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
                _pr_v = subprocess.run(
                    [ffmpeg, "-v", "error", "-i", str(voz_mp3), "-f", "s16le", "-ac", "1", "-ar", str(_sr_sh), "-"],
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    creationflags=_fl_prv,
                )
                _pcm_v = np.frombuffer(_pr_v.stdout, dtype=np.int16).astype(np.float32) / 32768.0
                if _pcm_v.size > _sr_sh * 4:
                    _shift_acc = 0.0
                    _partes_pcm = []
                    _pos_prev = 0
                    _fade_m = int(0.015 * _sr_sh)
                    for _ord_c, (_bi_s, _t_orig) in enumerate(_escolhidos_bi):
                        _cl_idx = _aud_clip_idxs[_ord_c % len(_aud_clip_idxs)]
                        _cl_meta = clipes_meta[_cl_idx]
                        _pausa_c = round(min(3.4, max(2.4, float(_cl_meta.get("audio_dur") or 2.8))), 2)
                        if duracao + _pausa_c > 119.5:
                            continue
                        _samp_cut = min(_pcm_v.size, max(0, int(_t_orig * _sr_sh)))
                        _seg_a = _pcm_v[_pos_prev:_samp_cut].copy()
                        if _seg_a.size > _fade_m * 2:
                            _seg_a[-_fade_m:] *= np.linspace(1.0, 0.0, _fade_m, dtype=np.float32)
                        _partes_pcm.append(_seg_a)
                        _partes_pcm.append(np.zeros(int(_pausa_c * _sr_sh), dtype=np.float32))
                        _pos_prev = _samp_cut
                        _t_real_c = _t_orig + _shift_acc
                        _cl_audio_use = Path(_cl_meta["arquivo"])
                        _cl_leg_trad = ""
                        if hasattr(fe, "dublar_e_traduzir_clipe_se_necessario"):
                            _cl_audio_use, _cl_leg_trad = fe.dublar_e_traduzir_clipe_se_necessario(
                                ffmpeg, _cl_audio_use,
                                str(_cl_meta.get("title") or _cl_meta.get("legenda") or ""),
                                str(os.environ.get("VIDEO_MAKER_LANG") or "pt-BR"),
                                pasta / "dub_clipes", max_dur=_pausa_c,
                            )
                        clipes_audio_pecas_sh.append((_cl_audio_use, _t_real_c, _pausa_c))
                        # Desloca inicios_blocos, legendas, tempos e cenas após _t_real_c
                        for _j_b in range(_bi_s, len(inicios_blocos)):
                            inicios_blocos[_j_b] += _pausa_c
                        for _lg in legendas or []:
                            if float(_lg.get("start", 0.0)) >= _t_real_c - 0.03:
                                _lg["start"] += _pausa_c
                                _lg["end"] += _pausa_c
                                _lg["fim_tela"] += _pausa_c
                            for _pw in _lg.get("palavras", []):
                                if float(_pw.get("start", 0.0)) >= _t_real_c - 0.03:
                                    _pw["start"] += _pausa_c
                                    _pw["end"] += _pausa_c
                        for _wt in tempos or []:
                            if float(_wt.get("start", 0.0)) >= _t_real_c - 0.03:
                                _wt["start"] += _pausa_c
                                _wt["end"] += _pausa_c
                        _novas_cenas = []
                        _inserida = False
                        for _c_sh in cenas:
                            if not _inserida and float(_c_sh["fim"]) > _t_real_c + 0.05:
                                if float(_c_sh["ini"]) < _t_real_c - 0.15:
                                    _c_pre = dict(_c_sh, fim=_t_real_c)
                                    _c_post = dict(_c_sh, ini=_t_real_c + _pausa_c, fim=float(_c_sh["fim"]) + _pausa_c, inicio_bloco=False)
                                    _novas_cenas.append(_c_pre)
                                    _novas_cenas.append({
                                        "ini": _t_real_c, "fim": _t_real_c + _pausa_c,
                                        "kind": "clipe", "clipe": _cl_idx, "cenario": "hook_cinema",
                                        "audio_ativo": True, "bloco_idx": _bi_s, "legenda_trad": _cl_leg_trad,
                                    })
                                    _novas_cenas.append(_c_post)
                                else:
                                    _novas_cenas.append({
                                        "ini": _t_real_c, "fim": _t_real_c + _pausa_c,
                                        "kind": "clipe", "clipe": _cl_idx, "cenario": "hook_cinema",
                                        "audio_ativo": True, "bloco_idx": _bi_s, "legenda_trad": _cl_leg_trad,
                                    })
                                    _novas_cenas.append(dict(_c_sh, ini=float(_c_sh["ini"]) + _pausa_c, fim=float(_c_sh["fim"]) + _pausa_c))
                                _inserida = True
                            elif _inserida:
                                _novas_cenas.append(dict(_c_sh, ini=float(_c_sh["ini"]) + _pausa_c, fim=float(_c_sh["fim"]) + _pausa_c))
                            else:
                                _novas_cenas.append(_c_sh)
                        cenas = _novas_cenas
                        _shift_acc += _pausa_c
                        duracao += _pausa_c
                    if clipes_audio_pecas_sh:
                        _seg_fim = _pcm_v[_pos_prev:].copy()
                        if _seg_fim.size > _fade_m * 2:
                            _seg_fim[:_fade_m] *= np.linspace(0.0, 1.0, _fade_m, dtype=np.float32)
                        _partes_pcm.append(_seg_fim)
                        _pcm_final = np.clip(np.concatenate(_partes_pcm), -0.97, 0.97)
                        _voz_pausa_wav = pasta / "voz_com_clipes.wav"
                        with _wave_sh.open(str(_voz_pausa_wav), "wb") as _wf_sh:
                            _wf_sh.setnchannels(1)
                            _wf_sh.setsampwidth(2)
                            _wf_sh.setframerate(_sr_sh)
                            _wf_sh.writeframes((_pcm_final * 32767.0).astype(np.int16).tobytes())
                        voz_mp3 = _voz_pausa_wav
                        print(f"> [shorts] 🔊 {len(clipes_audio_pecas_sh)} clipe(s) com áudio original e narrador em silêncio (nova duração={duracao:.1f}s).")
    except Exception as _err_ac_sh:
        print(f"> [shorts] (áudio de clipe desativado: {_err_ac_sh})")
    # Apresentador permanece 100% estático desde o início (sem slide ou entrada tardia)
    av_inicio = 0.0
    tipos = [c["kind"] for c in cenas]
    print(f"> [shorts] {len(cenas)} cenas para {duracao:.1f}s ({duracao / max(1, len(cenas)):.1f}s por cena): "
          f"{tipos.count('foto')} fotos, {tipos.count('clipe')} clipes, {tipos.count('print_x')} X, "
          f"{tipos.count('print_reddit')} Reddit, {tipos.count('cartao')} cartões, {tipos.count('quiz')} quiz ({len(imgs)} fotos)")
    # --- engajamento: efeitos sonoros cinematográficos (assinatura sonora do canal, suspense, riser, boom, heartbeat, ui_pop, reveal_chime), figurinhas, destaque do rosto
    eventos = [(0.05, "hook_drop")]
    if fe is not None and hasattr(fe, "sfx_assinatura_canal"):
        eventos.insert(0, (0.02, fe.sfx_assinatura_canal(_cid_sr)))
    if len(cenas) > 1 and 0.7 <= float(cenas[1].get("ini", 0.0)) <= 2.5:
        eventos.append((max(0.08, float(cenas[1]["ini"]) - 0.03), "whoosh"))
    _re_susp = re.compile(
        r"segredo|oculto|mist[eé]rio|armadilha|ningu[eé]m|por tr[aá]s|"
        r"secret|hidden|mystery|trampa|nadie|geheimnis|verborgen|myst[eè]re|cach[eé]|segreto|nascosto",
        re.I,
    )
    _re_tens = re.compile(
        r"alerta|risco|perigo|urgente|golpe|fraude|falha|"
        r"warning|risk|scam|outage|peligro|estafa|fallo|warnung|risiko|betrug|alerte|risque|arnaca|allarme|rischio|truffa",
        re.I,
    )
    _re_vira = re.compile(
        r"virada|revela|cl[ií]max|impacto|verdade|choque|muda tudo|"
        r"reveal|twist|shock|giro|verdad|cambia todo|wendepunkt|enth[uü]llung|tournant|r[eé]v[eé]lation|svolta|rivelazione",
        re.I,
    )
    for bi, b_cur in enumerate(blocos or []):
        t_b = float(inicios_blocos[bi]) if bi < len(inicios_blocos) else 0.0
        txt_b = f"{b_cur.get('badge', '')} {b_cur.get('tipo', '')} {b_cur.get('texto', '')}"
        tipo_b = str(b_cur.get("tipo", "")).lower()
        if bi > 0 and t_b > 0.9 and (_re_vira.search(txt_b) or tipo_b in ("virada", "climax", "revelacao")):
            eventos.append((max(0.0, t_b - 0.72), "riser"))
            eventos.append((max(0.0, t_b - 0.48), "adrenaline_riser"))
            eventos.append((max(0.0, t_b - 0.14), "tension_drop"))
            eventos.append((t_b + 0.02, "cinematic_braam" if bi % 2 == 1 else "boom"))
        elif _re_susp.search(txt_b):
            eventos.append((t_b + 0.05, "suspense_swell"))
            eventos.append((t_b + 0.22, "mystery_whisper"))
            eventos.append((t_b + 0.48, "bass_pulse"))
        elif _re_tens.search(txt_b):
            eventos.append((t_b + 0.05, "heartbeat"))
            eventos.append((t_b + 0.35, "neuro_pulse"))
        if re.search(r"\b(voc[êe]|sentiu|casa|fam[íi]lia|pais|vida|pessoa|humano|coragem|you|feel|family|human|leben|familie)\b", txt_b, re.I):
            eventos.append((t_b + 0.14, "oxytocin_warmth"))
        if re.search(r"\b(ia|ai|chip|processador|algoritmo|neural|console|ps5|xbox|dados|mem[óo]ria)\b", txt_b, re.I):
            eventos.append((t_b + 0.18, "cyber_glitch"))
        if re.search(r"\b(\d+|%|milh[õo]es|bilh[õo]es|trilh[õo]es|million|billion)\b", txt_b, re.I):
            eventos.append((t_b + 0.16, "data_stream"))
        if re.search(r"\b(prova|número|exato|descoberta|solu[çc][ãa]o|recompensa|fato|real|entende|exact|proof|fact|beweis)\b", txt_b, re.I):
            eventos.append((t_b + 0.24, "dopamine_chime"))
        if bi > 0 and (bi == len(blocos) - 1 or tipo_b in ("cta", "conclusao", "desfecho")):
            eventos.append((t_b + 0.12, "reveal_chime"))
        if re.search(r"\b(gta|grand theft auto|vice city|rockstar|estrelas?|wanted|procurad[oa]|persegui)\b", txt_b, re.I):
            eventos.append((t_b + 0.15, "star_fill"))
            eventos.append((t_b + 0.55, "star_fill"))

    _last_ui_pop = -10.0
    for c_item in cenas:
        if c_item.get("kind") in ("print_x", "print_reddit"):
            t_c = float(c_item.get("ini", c_item.get("t0", 0.0)))
            eventos.append((max(0.0, t_c - 0.04), "social_swipe"))
        elif c_item.get("kind") in ("dashboard_realtime", "motion_editorial", "cartao", "quiz"):
            t_c = float(c_item.get("ini", c_item.get("t0", 0.0)))
            if t_c >= 0.6 and (t_c - _last_ui_pop) >= 3.0:
                eventos.append((t_c + 0.04, "cyber_glitch"))
                _last_ui_pop = t_c
    _re_pal_vira = re.compile(r"^(?:segredo|verdade|revela|alerta|urgente|risco|perigo|choque|oculto|secret|hidden|truth|shock|geheim)$", re.I)
    _re_pal_metric = re.compile(r"^(?:milh[õo]es|bilh[õo]es|trilh[õo]es|primeir[ao]|recorde|nunca|exato|prova|\d+)$", re.I)
    _re_pal_emp = re.compile(r"^(?:voc[êe]|casa|fam[íi]lia|pais|sentiu|certo|coragem|mente|c[ée]rebro)$", re.I)
    _ultimo_sfx_pal = -10.0
    for wt_s in tempos or []:
        t_w = float(wt_s.get("start", 0.0))
        if t_w < 1.0 or (t_w - _ultimo_sfx_pal) < 2.2:
            continue
        w_raw = str(wt_s.get("word") or "")
        w_lim = re.sub(r"[^\wÀ-ÿ]", "", w_raw)
        if not w_lim or any(abs(t_w - float(ev_t)) < 0.65 for ev_t, _ in eventos):
            continue
        if "?" in w_raw:
            eventos.append((max(0.0, t_w - 0.04), "curiosity_tick"))
            _ultimo_sfx_pal = t_w
        elif _re_pal_vira.match(w_lim):
            eventos.append((max(0.0, t_w - 0.08), "neuro_pulse"))
            _ultimo_sfx_pal = t_w
        elif _re_pal_metric.match(w_lim):
            eventos.append((t_w, "dopamine_spark" if int(t_w * 10) % 2 == 0 else "data_stream"))
            _ultimo_sfx_pal = t_w
        elif _re_pal_emp.match(w_lim):
            eventos.append((t_w, "oxytocin_warmth"))
            _ultimo_sfx_pal = t_w
    try:
        try:
            from robots import tratativa_cinema_hdr as _TCH_SH
        except ImportError:
            import tratativa_cinema_hdr as _TCH_SH  # type: ignore
    except Exception:
        _TCH_SH = None
    try:
        try:
            from robots import psicologia_avancada as _PA_SH_TR
        except ImportError:
            import psicologia_avancada as _PA_SH_TR  # type: ignore
    except Exception:
        _PA_SH_TR = None
    for k, c in enumerate(cenas):
        if k == 0:
            continue
        if c["kind"] == "quiz":
            eventos += EG.tempos_quiz(c["ini"], c["fim"])
        elif c["kind"] in ("cartao", "card_editorial", "print_x", "print_reddit"):
            eventos.append((c["ini"], "pop"))
        else:
            eventos.append((max(0.0, c["ini"] - 0.10), "focus_whoosh" if k % 2 == 1 else "whoosh"))
        if c["kind"] in ("cartao", "card_editorial", "print_x", "print_reddit", "quiz"):
            c["transicao"] = "slide_up"
        elif _TCH_SH is not None and _PA_SH_TR is not None and c["kind"] in ("foto", "clipe") and (c.get("inicio_bloco") or k % 2 == 1):
            _bi_tr = min(max(0, int(c.get("bloco_idx", 0))), max(0, len(blocos) - 1)) if blocos else 0
            _txt_tr = str(blocos[_bi_tr].get("texto") or "") if blocos else ""
            _est_tr = _PA_SH_TR.detectar_estado_psicologico(_txt_tr, float(c.get("ini", 0.0)) / max(0.1, duracao), formato="short")
            c["transicao"] = _TCH_SH.escolher_transicao_por_estado(_est_tr, idx_corte=k)
        elif c.get("inicio_bloco") and c["kind"] in ("foto", "clipe"):
            c["transicao"] = "zoom_cross" if k % 2 == 0 else "wipe_suave"
        elif c["kind"] == "clipe" or (k % 4 == 2 and c["kind"] == "foto" and cenas[k - 1]["kind"] in ("foto", "clipe")):
            c["transicao"] = "whip"
        else:
            c["transicao"] = "funde"
    _cid_sh_hdr = os.environ.get("VIDEO_MAKER_CHANNEL", "").strip().lower()
    if _TCH_SH is not None:
        for im in imgs:
            if not im.get("eh_card") and isinstance(im.get("img"), np.ndarray):
                _h_old, _w_old = im["img"].shape[:2]
                _img_hdr = _TCH_SH.aplicar_hdr_color_grade_cinema(
                    _TCH_SH.remover_tarjas_pretas(im["img"]),
                    canal_id=_cid_sh_hdr,
                    intensidade=0.90,
                    modo_rapido=False,
                )
                im["img"] = _img_hdr
                if _img_hdr.shape[:2] != (_h_old, _w_old):
                    try:
                        im["foco"] = _foco(_img_hdr)
                    except Exception:
                        pass
    pessoa = len(blocos) > 1 and blocos[1].get("badge") == "QUEM É"
    for im in imgs:
        im["rosto"] = EG.rosto(im["img"]) if pessoa else None
    spot_cena = next((k for k, c in enumerate(cenas) if k >= 1 and c["kind"] == "foto"
                      and imgs[c["foto"]].get("rosto")), None)
    inicio_def = inicios_blocos[1] if len(inicios_blocos) > 1 else 2.0
    fig_gancho = EG.figurinha(fe, "TEM QUIZ NESTE VÍDEO!" if any(c["kind"] == "quiz" for c in cenas)
                              else "O DETALHE QUE MUDA TUDO!", tam=38, angulo=0)  # figurinha() traduz via idioma_textos
    t_fig = min(1.0, inicio_def * 0.4)
    eventos.append((t_fig, "pop"))
    ini_cta = inicios_blocos[-1] if blocos and blocos[-1].get("tipo") == "cta" else duracao - 4.0
    _txt_ctx_com = " ".join(str(b.get("texto") or "") for b in (blocos or [])).lower()
    if "sombra" in _txt_ctx_com and "reflexo" in _txt_ctx_com:
        _lbl_fig_com = "COMENTA: SOMBRA OU REFLEXO?"
    elif "vi ou perdi" in _txt_ctx_com:
        _lbl_fig_com = "COMENTA AGORA: VI OU PERDI!"
    elif "valeu ou não" in _txt_ctx_com or "valeu ou nao" in _txt_ctx_com:
        _lbl_fig_com = "COMENTA: VALEU OU NÃO?"
    elif "sem roubar" in _txt_ctx_com and "acertei" in _txt_ctx_com:
        _lbl_fig_com = "COMENTA 'ACERTEI' SEM ROUBAR!"
    elif "acertei" in _txt_ctx_com:
        _lbl_fig_com = "COMENTA: ACERTEI!"
    elif "achei" in _txt_ctx_com:
        _lbl_fig_com = "SEM SPOILER: COMENTA 'ACHEI'!"
    elif "qual linha" in _txt_ctx_com:
        _lbl_fig_com = "COMENTA EM QUAL LINHA TRAVOU!"
    elif "comenta 7" in _txt_ctx_com:
        _lbl_fig_com = "ACHOU? COMENTA '7' SEM SPOILER!"
    else:
        _lbl_fig_com = "COMENTA O QUE VOCÊ VIU AGORA!"
    fig_coment = EG.figurinha(fe, _lbl_fig_com, fundo=(255, 255, 255), tam=32, angulo=0)
    # Detecta o instante em que o narrador induz o comentário (ou posiciona no penúltimo bloco, antes do loop final)
    _t_com_falado = next(
        (
            float(p_.get("start", 0.0))
            for g_ in legendas
            for p_ in g_["palavras"]
            if 4.0 <= float(p_.get("start", 0.0)) < (duracao - 1.8)
            and re.search(
                r"(?:coment|comment|kommentar|meinung|opini[ãa]o|escrev|digita|responda|acha)",
                str(p_.get("txt") or p_.get("texto") or p_.get("word") or p_.get("palavra") or "").lower(),
            )
        ),
        None,
    )
    t_coment_ini = max(5.0, (_t_com_falado - 0.35) if _t_com_falado is not None else max(6.0, ini_cta - 4.4))
    t_coment_fim = min(duracao - 1.25, t_coment_ini + 3.4)
    eventos.append((t_coment_ini + 0.05, "dopamine_spark"))
    eventos.append((t_coment_ini + 0.14, "social_swipe"))
    _lg_btn_sh = (os.environ.get("VIDEO_MAKER_LANG") or "pt-BR").split("-")[0].lower()
    if hasattr(fe, "_obter_card_inscricao_branco"):
        btn = fe._obter_card_inscricao_branco(430, 76, False, _lg_btn_sh)
        btn_ok = fe._obter_card_inscricao_branco(430, 76, True, _lg_btn_sh)
    else:
        btn, btn_ok = EG.botao_inscreva(fe, False), EG.botao_inscreva(fe, True)
    mao = EG.cursor_mao(1.1)
    t_clique = min(duracao - 0.8, ini_cta + 1.3)
    destaques_t = sorted(p_["start"] for g_ in legendas for p_ in g_["palavras"] if p_.get("dest"))
    # Detecta o instante exato em que o narrador fala "inscreva-se" no bloco do meio (1º momento estratégico)
    _t_sub_falado_meio = next(
        (
            float(p_.get("start", 0.0))
            for g_ in legendas
            for p_ in g_["palavras"]
            if 3.0 <= float(p_.get("start", 0.0)) < (ini_cta - 2.0)
            and re.search(
                r"(?:inscrev|inscrit|subscribe|suscr|abonn)",
                str(p_.get("txt") or p_.get("texto") or p_.get("word") or p_.get("palavra") or "").lower(),
            )
        ),
        None,
    )
    if _t_sub_falado_meio is not None:
        t_cta_meio = max(4.2, _t_sub_falado_meio - 0.55)
        t_cta_meio_fim = min(ini_cta - 1.5, t_cta_meio + 3.2)
        t_cta_meio_clique = _t_sub_falado_meio + 0.35
        eventos += [
            (t_cta_meio + 0.05, "ui_pop"),
            (t_cta_meio_clique, "sub_click_combo"),
            (t_cta_meio_clique + 0.14, "notification_bell"),
        ]
    else:
        t_cta_meio = -10.0
        t_cta_meio_fim = -10.0
        t_cta_meio_clique = -10.0
    # Combo sonoro sincronizado no penúltimo bloco + Ponte Psicoacústica de Loop Infinito nos últimos 0.45s!
    _t_cta_sfx = max(3.5, ini_cta - 1.55)
    eventos += [
        (_t_cta_sfx, "ui_pop"),
        (_t_cta_sfx + 0.95, "sub_click_combo"),
        (_t_cta_sfx + 1.10, "notification_bell"),
        (max(1.0, duracao - 0.46), "loop_bridge"),
    ]
    primeiro_out = None
    spot = None
    fundo_cartao = next((im_["img"] for im_ in imgs if not im_.get("eh_card")), imgs[0]["img"])
    cap_clipe, cap_ci = None, -1
    _clip_play_count: dict[int, int] = {}

    # --- sobreposições fixas e otimização de hardware (Intel Core i5-1135G7 4C/8T + Iris Xe QSV)
    try:
        cv2.setNumThreads(max(2, (os.cpu_count() or 8) // 2))
    except Exception:
        pass
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None]
    escurece = 1.0 - 0.55 * np.clip((0.16 - yy) / 0.16, 0, 1) - 0.62 * np.clip((yy - 0.48) / 0.30, 0, 1) ** 1.3
    escurece = np.repeat(escurece, W, axis=1)[..., None].astype(np.float32)

    _usar_av_sh = bool(
        midias.get("usar_avatar", os.environ.get("VIDEO_MAKER_USAR_AVATAR", "1") != "0")
        and os.environ.get("VIDEO_MAKER_USAR_AVATAR", "1") != "0"
    )
    try:
        try:
            from robots import avatar_3d as _AV3D_SH
        except ImportError:
            import avatar_3d as _AV3D_SH  # type: ignore
    except Exception:
        _AV3D_SH = None
    if _usar_av_sh and _AV3D_SH is not None and _AV3D_SH.avatar_3d_disponivel():
        av_busto = []
    else:
        av_busto = _avatar_busto_quadros(avatar_mp4, out_dim=460) if _usar_av_sh else []
    av = av_busto
    try:
        _rim_sh = _paleta_canal_short().get("cap_borda", (34, 211, 238))[:3]
    except Exception:
        _rim_sh = (34, 211, 238)
    try:
        try:
            from robots import studio_layouts as _SL_SH
        except ImportError:
            import studio_layouts as _SL_SH  # type: ignore
    except Exception:
        _SL_SH = None
    env = _envelope(ffmpeg, voz_mp3, int(duracao * FPS) + 2)
    _env_list = [float(x) for x in env] if env is not None else []
    _abre_f = np.zeros(0, dtype=np.float32)
    _spread_f = np.zeros(0, dtype=np.float32)
    _enf_f = np.zeros(0, dtype=np.float32)
    try:
        try:
            from robots import avatar_falante as _AF_SH
        except ImportError:
            import avatar_falante as _AF_SH  # type: ignore
        _abre_f, _spread_f, _enf_f = _AF_SH.analisar_audio(str(voz_mp3))
    except Exception:
        pass
    # Máscara circular com antialiasing subpixel supersampled (2x LANCZOS)
    mask_2x = Image.new("L", (AV_TAM * 2, AV_TAM * 2), 0)
    ImageDraw.Draw(mask_2x).ellipse((2, 2, AV_TAM * 2 - 2, AV_TAM * 2 - 2), fill=255)
    mascara = mask_2x.resize((AV_TAM, AV_TAM), Image.Resampling.LANCZOS)
    aneis = []
    for nivel in range(6):                                          # anel "respira" com a voz
        r = Image.new("RGBA", (AV_TAM + 60, AV_TAM + 60), (0, 0, 0, 0))
        d = ImageDraw.Draw(r)
        for k in range(10):
            alfa = int((40 + 30 * nivel) * (1 - k / 10))
            d.ellipse((k * 2, k * 2, AV_TAM + 60 - k * 2, AV_TAM + 60 - k * 2), outline=OURO + (alfa,), width=2)
        d.ellipse((24, 24, AV_TAM + 36, AV_TAM + 36), outline=OURO + (255,), width=6)
        aneis.append(r)
    f_handle = _fonte(fe, 30)
    h_txt = canal_handle()
    h_bbox = f_handle.getbbox(h_txt)
    hw = max(330, (h_bbox[2] - h_bbox[0]) + 56)
    handle = Image.new("RGBA", (hw, 54), (0, 0, 0, 0))
    hd = ImageDraw.Draw(handle)
    hd.rounded_rectangle((0, 0, hw - 1, 53), radius=26, fill=(12, 14, 20, 235), outline=OURO, width=2)
    hd.text(((hw - (h_bbox[2] - h_bbox[0])) // 2, 9), h_txt, font=f_handle, fill=BRANCO)
    _txt_gancho_topo = str(midias.get("gancho_capa") or "").strip()
    if not _txt_gancho_topo or len(_txt_gancho_topo) < 4:
        _b0_txt = str((blocos[0].get("texto") if blocos else "") or "").strip()
        _b0_ws = _b0_txt.split()
        _txt_gancho_topo = " ".join(_b0_ws[:5]).rstrip(",;:") if 3 <= len(_b0_ws) <= 9 else termo
    gancho_img = _titulo_gancho(fe, _txt_gancho_topo)
    cache_leg, cache_selo = {}, {}

    bruto = pasta / "short_bruto.mp4"
    total = int(duracao * FPS)
    t0, t25, t50, t75 = 0, round(duracao * 0.25, 3), round(duracao * 0.50, 3), round(duracao * 0.75, 3)
    f0 = 0
    f25 = min(max(1, total - 1), round(t25 * FPS))
    f50 = min(max(f25 + 1, total - 1), round(t50 * FPS))
    f75 = min(max(f50 + 1, total - 1), round(t75 * FPS))
    kf_frames = set()
    try:
        try:
            from robots import hw_accel as _HW_SH
        except ImportError:
            import hw_accel as _HW_SH  # type: ignore
        _HW_SH.configurar_hardware_notebook()
        _HW_SH.ativar_modo_alto_desempenho_windows()
    except Exception:
        _HW_SH = None
    try:
        try:
            from robots import psicologia_avancada as _PA_SH
        except ImportError:
            import psicologia_avancada as _PA_SH  # type: ignore
    except Exception:
        _PA_SH = None
    _pre_4k_sh: list[str] = []
    _vf_4k_sh: list[str] = []
    _yuv_pipe_sh = False
    if _HW_SH is not None:
        try:
            print(f"> [shorts] 🖥️ {_HW_SH.resumo_telemetria_hardware(ffmpeg)}", flush=True)
        except Exception:
            pass
        # Shorts são renderizados nativamente em Full HD 1080x1920 no padrão YouTube High (qualidade=17)
        # 4K é reservado exclusivamente para vídeos longos 16:9.
        if hasattr(_HW_SH, "args_master_4k_hw"):
            _pre_4k_sh, _vf_4k_sh, _v_enc_sh, (_w_4k_sh, _h_4k_sh), _yuv_pipe_sh = _HW_SH.args_master_4k_hw(
                ffmpeg, W, H, qualidade=17, ativar_4k=False
            )
        else:
            _vf_4k_sh, _v_enc_sh, (_w_4k_sh, _h_4k_sh) = _HW_SH.args_master_4k(
                ffmpeg, W, H, qualidade=17, ativar_4k=False
            )
        print(f"> [shorts] 🎬 Masterização Vertical Full HD {_w_4k_sh}x{_h_4k_sh} Máxima Qualidade ativada!", flush=True)
        if "h264_qsv" in _v_enc_sh or "hevc_qsv" in _v_enc_sh:
            print("> [shorts] ⚡ Aceleração GPU Intel Quick Sync (QSV) + pipeline assíncrono YUV420 ativados no Short!", flush=True)
    else:
        _usar_qsv_sh = bool(fe and hasattr(fe, "_qsv_h264_disponivel") and fe._qsv_h264_disponivel(ffmpeg))
        if _usar_qsv_sh:
            _v_enc_sh = [
                "-c:v", "h264_qsv", "-preset", "veryfast", "-global_quality", "17",
                "-profile:v", "high", "-level", "4.2", "-g", "15", "-bf", "2", "-pix_fmt", "nv12",
                "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv",
            ]
            print("> [shorts] ⚡ Aceleração GPU Intel Quick Sync (h264_qsv) ativada no Short!", flush=True)
        else:
            _v_enc_sh = [
                "-c:v", "libx264", "-preset", "superfast", "-crf", "16",
                "-threads", str(max(2, (os.cpu_count() or 8) // 2)),
                "-profile:v", "high", "-level", "4.2", "-g", "15", "-bf", "2", "-flags", "+cgop", "-coder", "1",
                "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range", "tv",
            ]
    _in_pix_fmt_sh = "yuv420p" if (_HW_SH is not None and _yuv_pipe_sh) else "bgr24"
    _fl_sh_proc = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    proc = subprocess.Popen([ffmpeg, "-y", "-loglevel", "error", *_pre_4k_sh, "-f", "rawvideo", "-pix_fmt", _in_pix_fmt_sh,
                             "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", *_vf_4k_sh, *_v_enc_sh,
                             "-force_key_frames", f"{t0},{t25},{t50},{t75}", str(bruto)],
                            stdin=subprocess.PIPE, bufsize=16 * 1024 * 1024,
                            creationflags=_fl_sh_proc)
    _feeder_sh = (
        _HW_SH.AsyncPipeFeeder(proc.stdin, max_queue=18, close_pipe=True, convert_yuv420=(_in_pix_fmt_sh == "yuv420p"))
        if (_HW_SH is not None and proc.stdin is not None)
        else None
    )
    ci, gi = 0, 0
    anterior = None
    ultimo_da_cena = None
    ultimo_clipe = None
    ultimo_clipe_raw = None
    capa_salva = thumb_frame0_bgr is not None
    _prog_step = max(1, total // 50)
    pontos_enfase = sorted(inicios_blocos[1:]) if inicios_blocos else []
    _lang_h = os.environ.get("VIDEO_MAKER_LANG", "pt-BR")
    _presenter_sh = os.environ.get("VIDEO_MAKER_PRESENTER") or "Jhonatan Satiro"
    _handle_sh = canal_handle()
    _fn_fonte_sh = lambda sz, bold=True: _fonte(fe, sz)
    _av3d_on_sh = bool(_usar_av_sh and _AV3D_SH is not None and _AV3D_SH.avatar_3d_disponivel())
    _re_flow_sh = re.compile(r"\d|segredo|revela|prova|verdade|escondid|ningu[eé]m|secret|reveal|proof|hidden|nobody", re.I)
    _hud_sh_err_logged = False
    _hib_meta_cache: dict[tuple, tuple] = {}
    _ps_bloco_cache: dict[tuple[int, int], tuple[str, bool]] = {}
    _planos_hud_sh: list[dict] = []
    _HUD_SH_MOD = None
    try:
        try:
            from robots import hud_impacto as _HUD_SH_MOD
        except ImportError:
            import hud_impacto as _HUD_SH_MOD  # type: ignore
        _env_en_pl = str(os.environ.get("VIDEO_MAKER_ENIGMA_IMG") or "").strip()
        _env_rev_pl = str(os.environ.get("VIDEO_MAKER_REVEAL_IMG") or "").strip()
        _tem_en_pl = bool(_env_en_pl and Path(_env_en_pl).exists())
        _tem_rev_pl = bool(_env_rev_pl and Path(_env_rev_pl).exists())
        _cenas_hud_sh: list[dict] = []
        for _bi_hp, _b_hp in enumerate(blocos or []):
            _ti_hp = float(inicios_blocos[_bi_hp]) if _bi_hp < len(inicios_blocos) else max(0.0, _bi_hp * 3.5)
            _tf_hp = float(inicios_blocos[_bi_hp + 1]) if (_bi_hp + 1) < len(inicios_blocos) else float(duracao)
            _txt_hp = str(_b_hp.get("texto") or "")
            _eh_cont_hp = bool(_bi_hp > 0 and re.search(
                r"(cinco[\s,]+quatro[\s,]+tr[eê]s|olhe bem para a imagem|encontre o detalhe|o que tem de errado|teste visual|5[\s,]+4[\s,]+3|segundos para|five[\s,]+four[\s,]+three|look closely at the image|spot what is wrong)",
                _txt_hp, re.I,
            ))
            _eh_rev_hp = bool(_tem_rev_pl and _bi_hp == 2 and len(blocos) >= 5)
            # No Bloco 3 (revelação / transição para Bloco 4), permitimos o HUD se houver estrelas militares ou dinheiro
            _oc_hp = bool(
                (_bi_hp == 0 and _tem_en_pl)
                or _eh_cont_hp
                or (_bi_hp == len(blocos) - 1)
            )
            _wt_hp = [
                w_it for w_it in (tempos or [])
                if (_ti_hp - 0.08) <= float(w_it.get("start", 0.0)) <= (_tf_hp + 0.08)
            ]
            _cenas_hud_sh.append({
                "t_inicio": _ti_hp,
                "duracao": max(0.8, _tf_hp - _ti_hp),
                "texto": _txt_hp,
                "word_timings": _wt_hp,
                "t_base_wt": _ti_hp,
                "ocultar_hud": _oc_hp,
            })
        _planos_hud_sh = _HUD_SH_MOD.planejar_momentos_hud_gta(
            _cenas_hud_sh,
            canal_id=os.environ.get("VIDEO_MAKER_CHANNEL", ""),
            tema=termo,
            formato="9:16",
        )
        try:
            _bt_out = []
            for _bi_sv, _c_sv in enumerate(_cenas_hud_sh):
                _pl_sv = _planos_hud_sh[_bi_sv] if _bi_sv < len(_planos_hud_sh) else {}
                _bt_out.append({
                    "indice": _bi_sv,
                    "texto": _c_sv["texto"],
                    "inicio": round(float(_c_sv["t_inicio"]), 3),
                    "fim": round(float(_c_sv["t_inicio"]) + float(_c_sv["duracao"]), 3),
                    "hud_estrelas": int(_pl_sv.get("estrelas") or 0),
                    "hud_dinheiro": bool(_pl_sv.get("dinheiro")),
                    "hud_conquista": bool(_pl_sv.get("conquista")),
                    "hud_like_pulso": bool(_pl_sv.get("like_pulso")),
                    "t_dinheiro": float(_pl_sv.get("t_dinheiro") or 0.0),
                    "t_estrelas": float(_pl_sv.get("t_estrelas") or 0.0),
                    "t_conquista": float(_pl_sv.get("t_conquista") or 0.0),
                    "t_like": float(_pl_sv.get("t_like") or 0.0),
                    "ocultar_hud": bool(_pl_sv.get("ocultar_hud")),
                })
            (Path(pasta) / "blocos_timing.json").write_text(
                json.dumps(_bt_out, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        except Exception:
            pass
    except Exception as _err_hp_sh:
        print(f"> [shorts] Aviso ao planejar HUD GTA: {_err_hp_sh}", flush=True)

    _clip_play_caps: dict[int, cv2.VideoCapture] = {}

    def _avancar_clipe_atual(c_item: dict, cur_ci: int, need_full: bool = False):
        nonlocal ultimo_clipe, ultimo_clipe_raw
        _cl_id_now = int(c_item["clipe"])
        cap_c = _clip_play_caps.get(_cl_id_now)
        if cap_c is None:
            cap_c = cv2.VideoCapture(str(clipes[_cl_id_now]))
            _clip_play_caps[_cl_id_now] = cap_c
        ok, q = cap_c.read()
        if not ok or q is None:
            # Vídeo atingiu o fim natural da sua duração: reinicia suavemente do frame 0
            cap_c.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, q = cap_c.read()
        if ok and q is not None:
            ultimo_clipe_raw = q
            if need_full:
                ultimo_clipe = q if q.shape[:2] == (H, W) else cv2.resize(q, (W, H))

    def _render_motion_editorial_sh(c_item: dict, p_val: float):
        try:
            try:
                from robots import motion_editorial as _ME
            except ImportError:
                import motion_editorial as _ME
            _ed_m = c_item.get("editorial_mode") or "tilted_metrics"
            _ed_txt = str(c_item.get("editorial_text") or termo)
            _ed_title = " ".join(_ed_txt.split()[:7])
            _ed_hl = _ME._extrair_palavra_destaque(_ed_title)
            _nums_ed = re.findall(r"\d+(?:[.,]\d+)?\s*(?:%|x|mil|milh[õo]es|bilh[õo]es|M|K|B)?", _ed_txt, re.I)
            if _ed_m == "fan_stack":
                _cards_p = [
                    Image.fromarray(cv2.cvtColor(imgs[(c_item.get("foto", 0) + off) % max(1, len(imgs))]["img"], cv2.COLOR_BGR2RGB))
                    for off in range(3)
                ]
                _pills_f = [_nums_ed[0] if _nums_ed else termo[:14], _nums_ed[1] if len(_nums_ed) > 1 else (c_item.get("editorial_badge") or termo)[:14], ""]
                return _ME.render_fan_stack_cards(_cards_p, _ed_title, _ed_hl, p_val, W, H, _fn_fonte_sh, winner_idx=1, pills=_pills_f)
            if _ed_m == "status_tabs":
                _tabs_s = [str(bl_.get("badge") or f"#{bi_+1}")[:14] for bi_, bl_ in enumerate(blocos[:4])]
                _act_s = min(max(0, c_item.get("bloco_idx", 1)), max(0, len(_tabs_s) - 1))
                return _ME.render_status_tabs_bar(
                    _ed_title, _ed_hl, _tabs_s, _act_s, str(c_item.get("editorial_badge") or termo)[:22], _ed_txt[:48], p_val, W, H, _fn_fonte_sh
                )
            if _ed_m == "ranking_card":
                _rows_r = [
                    (str(bl_.get("badge") or f"#{bi_+1}")[:24], _nums_ed[bi_] if bi_ < len(_nums_ed) else f"#{bi_+1}")
                    for bi_, bl_ in enumerate(blocos[:5])
                ]
                _tot_r = _nums_ed[0] if _nums_ed else f"{len(blocos)}"
                return _ME.render_animated_ranking_card(
                    _ed_title, _ed_hl, termo[:26], _rows_r, "TOTAL", _tot_r, p_val, W, H, _fn_fonte_sh
                )
            _im_ed = Image.fromarray(cv2.cvtColor(imgs[c_item.get("foto", 0)]["img"], cv2.COLOR_BGR2RGB))
            _pills_t = [(n_v.strip(), ni == 0) for ni, n_v in enumerate(_nums_ed[:2]) if n_v.strip()]
            if not _pills_t:
                _pills_t = [(str(c_item.get("editorial_badge") or termo)[:18], True)]
            return _ME.render_tilted_frame_metrics(_im_ed, _ed_title, _ed_hl, _pills_t, p_val, W, H, _fn_fonte_sh)
        except Exception:
            return None

    for f in range(total):
        if f % _prog_step == 0:
            _pct_f = min(96, 48 + int((f / max(1, total)) * 48))
            print(f"PROGRESSO: {_pct_f} | Renderizando Short ({f}/{total} frames)", flush=True)
        if thumb_frame0_bgr is not None and f < 3:
            # Primeiros 3 frames exatos (0, 1, 2) garantem que o algoritmo do YouTube capture a thumbnail
            if _feeder_sh is not None:
                _feeder_sh.write(thumb_frame0_bgr)
            else:
                proc.stdin.write(thumb_frame0_bgr.tobytes())
            continue
        t = f / FPS
        while ci + 1 < len(cenas) and t >= cenas[ci]["fim"]:
            ci += 1
        c = cenas[ci]
        p = (t - c["ini"]) / max(0.1, c["fim"] - c["ini"])
        bi = max([i for i, ini in enumerate(inicios_blocos) if t >= ini - 0.05] or [0])
        usar_hib = bool(
            _SL_SH is not None and not c.get("audio_ativo")
            and c["kind"] in ("foto", "clipe", "print_x", "print_reddit", "dashboard_realtime", "card_editorial", "cartao", "quiz", "motion_editorial")
        )
        quadro = None
        tela = None
        spot = None
        _eh_enigma_fs = False
        _eh_revelacao_fs = False

        # Caminho rápido: quando layout híbrido está ativo (~98% dos quadros), evita render legado 1080x1920 descartado!
        if usar_hib:
            if c["kind"] == "clipe":
                _avancar_clipe_atual(c, ci, need_full=False)
            elif c["kind"] == "motion_editorial":
                quadro = _render_motion_editorial_sh(c, p)
            elif c["kind"] == "foto" and imgs:
                _ft_chk = imgs[c.get("foto", 0)]
                if "_estatico_leitura" not in _ft_chk:
                    _eh_est_sr = False
                    try:
                        if hasattr(fe, "classificar_modo_movimento_midia"):
                            _pil_f_sr = Image.fromarray(cv2.cvtColor(_ft_chk["img"], cv2.COLOR_BGR2RGB))
                            _eh_est_sr = fe.classificar_modo_movimento_midia(_pil_f_sr, "photo", str(_ft_chk.get("legenda") or "")) == "estatico_leitura"
                    except Exception:
                        _eh_est_sr = False
                    _ft_chk["_estatico_leitura"] = _eh_est_sr
        else:
            if c["kind"] == "print_x" and prints_x_imgs:
                s_img = prints_x_imgs[c.get("social_idx", 0) % len(prints_x_imgs)]
                quadro = _comp_social_ou_split(s_img, fundo_cartao, "prova_social_x", p)
            elif c["kind"] == "print_reddit" and prints_rd_imgs:
                s_img = prints_rd_imgs[c.get("social_idx", 0) % len(prints_rd_imgs)]
                quadro = _comp_social_ou_split(s_img, fundo_cartao, "prova_social_reddit", p)
            elif c["kind"] == "dashboard_realtime":
                try:
                    if hasattr(fe, "render_realtime_dashboard_frame"):
                        _dash_bgr = fe.render_realtime_dashboard_frame(
                            c.get("dash_spec") or {},
                            p,
                            vp_w=920,
                            vp_h=580,
                            lang=_lang_h,
                        )
                        quadro = _comp_social_ou_split(_dash_bgr, fundo_cartao, "studio_split", p, com_avatar=bool(av))
                except Exception:
                    quadro = None
            elif c["kind"] == "card_editorial":
                _card_bgr = imgs[c.get("foto", 0)]["img"]
                if _card_bgr.shape[0] > _card_bgr.shape[1]:
                    quadro = _card_bgr if _card_bgr.shape[:2] == (H, W) else cv2.resize(_card_bgr, (W, H), interpolation=cv2.INTER_LANCZOS4)
                else:
                    quadro = _comp_social_ou_split(_card_bgr, fundo_cartao, "studio_split", p, com_avatar=bool(av))
            elif c["kind"] == "clipe":
                _avancar_clipe_atual(c, ci, need_full=True)
                quadro = ultimo_clipe
                if quadro is not None and c.get("cenario") == "gameplay_hud" and _SL_SH is None:
                    quadro = _aplicar_cenario(quadro, "gameplay_hud", t)
            elif c["kind"] == "motion_editorial":
                quadro = _render_motion_editorial_sh(c, p)
            elif c["kind"] == "quiz":
                quadro = EG.desenhar_quiz(c["quiz"], fe, p, W, H, fundo_cartao)
            elif c["kind"] == "cartao":
                try:
                    try:
                        from robots.materiais import desenhar_cartao
                    except ImportError:
                        from materiais import desenhar_cartao
                    quadro = desenhar_cartao(c["cartao"], fe, p, W, H, fundo_cartao)
                except Exception as err:
                    print(f"> [shorts] cartão {c['cartao'].get('tipo')} falhou: {err}")
                    c.update(kind="foto", foto=0, aperto=1.0)
            if quadro is None:
                foto = imgs[c.get("foto", 0)]
                if "_estatico_leitura" not in foto:
                    _eh_est_sr = False
                    try:
                        if hasattr(fe, "classificar_modo_movimento_midia"):
                            _pil_f_sr = Image.fromarray(cv2.cvtColor(foto["img"], cv2.COLOR_BGR2RGB))
                            _eh_est_sr = fe.classificar_modo_movimento_midia(_pil_f_sr, "photo", str(foto.get("legenda") or "")) == "estatico_leitura"
                    except Exception:
                        _eh_est_sr = False
                    foto["_estatico_leitura"] = _eh_est_sr
                ih, iw = foto["img"].shape[:2]
                if foto.get("_estatico_leitura"):
                    cw, ch = iw, int(iw * (H / float(W)))
                    if ch > ih:
                        ch = ih
                        cw = int(ih * (W / float(H)))
                    x, y = max(0, (iw - cw) // 2), max(0, (ih - ch) // 2)
                else:
                    x, y, cw, ch = _retangulo(iw, ih, foto["foco"], c.get("aperto", 1.0), c["mov"], p)
                s = W / cw
                M = np.float32([[s, 0, -x * s], [0, s, -y * s]])
                quadro = cv2.warpAffine(foto["img"], M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
                if ci == spot_cena and foto.get("rosto"):
                    rx, ry, rr = foto["rosto"]
                    spot = (int((rx * iw - x) * s), int((ry * ih - y) * s), int(rr * iw * s))
                    if not (60 < spot[0] < W - 60 and 200 < spot[1] < 1000):
                        spot = None
                if c.get("cenario") == "studio_split" and not c.get("no_gancho"):
                    quadro = _comp_social_ou_split(None, quadro, "studio_split", p, com_avatar=bool(av))
                    spot = None
                elif c.get("cenario") in ("cine_zoom", "investigativo_hud") and not c.get("no_gancho"):
                    quadro = _aplicar_cenario(quadro, c["cenario"], t)
            q_cena = int((t - c["ini"]) * FPS)
            n_tr = 10
            if anterior is not None and ci > 0 and q_cena < n_tr:
                tr_tipo = c.get("transicao", "funde")
                a = (q_cena + 1) / float(n_tr + 1)
                ease_cos = float(0.5 - 0.5 * np.cos(np.pi * a))
                ease_cub = float(1.0 - (1.0 - a) ** 3)
                if _TCH_SH is not None and tr_tipo in ("iris_glow", "split_curtain", "whip_rgb", "zoom_punch", "slide_parallax", "dissolve_hdr"):
                    quadro = _TCH_SH.aplicar_transicao_avancada(anterior, quadro, a, tipo=tr_tipo)
                elif tr_tipo == "whip":
                    quadro = EG.whip(anterior, quadro, a, 1 if ci % 2 else -1)
                elif tr_tipo == "slide_up":
                    dy = int((1.0 - ease_cub) * (H * 0.18))
                    fundo_tr = cv2.addWeighted(anterior, 1.0 - ease_cos * 0.85, quadro, ease_cos * 0.85, 0)
                    if 0 < dy < H:
                        fundo_tr[dy:H, :] = quadro[:H - dy, :]
                        quadro = cv2.addWeighted(fundo_tr, 0.35 + 0.65 * ease_cub, quadro, 0.65 * (1.0 - ease_cub), 0)
                    else:
                        quadro = cv2.addWeighted(quadro, ease_cos, anterior, 1.0 - ease_cos, 0)
                elif tr_tipo == "zoom_cross":
                    esc_z = 1.0 + 0.055 * (1.0 - ease_cub)
                    zw, zh = int(W * esc_z), int(H * esc_z)
                    z_img = cv2.resize(quadro, (zw, zh), interpolation=cv2.INTER_LINEAR)
                    ox, oy = (zw - W) // 2, (zh - H) // 2
                    z_crop = z_img[oy:oy + H, ox:ox + W]
                    quadro = cv2.addWeighted(z_crop, ease_cos, anterior, 1.0 - ease_cos, 0)
                elif tr_tipo == "wipe_suave":
                    corte_x = int(W * ease_cub)
                    if 20 < corte_x < W - 20:
                        mist = anterior.copy()
                        mist[:, :corte_x] = quadro[:, :corte_x]
                        faixa = 24
                        x0 = max(0, corte_x - faixa)
                        x1 = min(W, corte_x + faixa)
                        alpha_w = np.linspace(1.0, 0.0, x1 - x0, dtype=np.float32)[None, :, None]
                        mist[:, x0:x1] = (quadro[:, x0:x1] * alpha_w + anterior[:, x0:x1] * (1.0 - alpha_w)).astype(np.uint8)
                        quadro = mist
                    else:
                        quadro = cv2.addWeighted(quadro, ease_cos, anterior, 1.0 - ease_cos, 0)
                else:
                    quadro = cv2.addWeighted(quadro, ease_cos, anterior, 1.0 - ease_cos, 0)
            if c["kind"] in ("foto", "clipe") and pontos_enfase:
                ult = max((x_ for x_ in pontos_enfase if x_ <= t), default=-9)
                if t - ult < 0.20:
                    quadro = EG.punch(quadro, 0.4 * (1.0 - (t - ult) / 0.20))
            if q_cena >= 4 or ci == 0:
                ultimo_da_cena = quadro
            quadro = cv2.convertScaleAbs(quadro, alpha=1.06, beta=-3)
            quadro = (quadro.astype(np.float32) * escurece).astype(np.uint8)
            if c.get("bw_quote") and not c.get("audio_ativo"):
                try:
                    try:
                        from robots import motion_editorial as _ME_BW
                    except ImportError:
                        import motion_editorial as _ME_BW
                    quadro = _ME_BW.apply_bw_quote_contrast(
                        quadro, " ".join(str(c.get("editorial_text") or "").split()[:7]), p, _fn_fonte_sh
                    )
                except Exception:
                    pass
            elif c.get("profile_float") and not c.get("audio_ativo"):
                try:
                    try:
                        from robots import motion_editorial as _ME_PF
                    except ImportError:
                        import motion_editorial as _ME_PF
                    quadro = _ME_PF.overlay_floating_profile_card(
                        quadro, _handle_sh, termo[:38], [], [str(c.get("editorial_text") or "")[:48]], p, _fn_fonte_sh
                    )
                except Exception:
                    pass
            tela = Image.fromarray(cv2.cvtColor(quadro, cv2.COLOR_BGR2RGB))

        if usar_hib:
            try:
                if c["kind"] == "clipe" and (ultimo_clipe_raw is not None or quadro is not None):
                    vp_src = ultimo_clipe_raw if ultimo_clipe_raw is not None else quadro
                elif c["kind"] in ("print_x", "print_reddit"):
                    _lst_p = prints_x_imgs if c["kind"] == "print_x" else prints_rd_imgs
                    vp_src = _lst_p[c.get("social_idx", 0) % len(_lst_p)] if _lst_p else imgs[c.get("foto", 0)]["img"]
                elif c["kind"] == "dashboard_realtime" and hasattr(fe, "render_realtime_dashboard_frame"):
                    vp_src = fe.render_realtime_dashboard_frame(c.get("dash_spec") or {}, p, vp_w=968, vp_h=546, lang=_lang_h)
                elif c["kind"] == "cartao":
                    try:
                        from robots.materiais import desenhar_cartao as _dc_h
                    except ImportError:
                        from materiais import desenhar_cartao as _dc_h
                    vp_src = _dc_h(c["cartao"], fe, p, 1280, 720, fundo_cartao)
                elif c["kind"] == "quiz":
                    vp_src = EG.desenhar_quiz(c["quiz"], fe, p, 1280, 720, fundo_cartao)
                elif c["kind"] == "motion_editorial" and quadro is not None:
                    vp_src = quadro[180:940, 44:1036] if quadro.shape[0] >= 1000 else quadro
                else:
                    vp_src = imgs[c.get("foto", 0)]["img"]
                _em_ponte_loop = False
                _bi_vis = bi
                _ci_vis = ci
                _hk = (_bi_vis, _ci_vis, _em_ponte_loop, t < 2.8)
                _h_cached = _hib_meta_cache.get(_hk)
                if _h_cached is None:
                    _txt_b = str(blocos[_bi_vis].get("texto") or "")
                    _tipo_b_vis = "gancho" if (_em_ponte_loop or bi == len(blocos) - 1) else str(blocos[bi].get("tipo") or "")
                    _mode_h = _SL_SH.escolher_modo_hibrido(
                        scene_idx=_bi_vis, cut_idx=_ci_vis, total_scenes=len(blocos),
                        has_numbers=(c["kind"] == "dashboard_realtime" or bool(re.search(r"\d", _txt_b))),
                        bloco_tipo=_tipo_b_vis,
                        formato="9x16",
                    )
                    _badge_b_h = str(blocos[_bi_vis].get("badge") or "").strip()
                    _hero, _msub, _rows = _SL_SH.extrair_metrica_e_pontos(
                        _txt_b, [_badge_b_h] if _badge_b_h else [termo], None, termo, _lang_h
                    )
                    _hl_words = " ".join(_txt_b.split()[:7]) or termo
                    if _bi_vis == 0 or t < 2.8:
                        _anc_hl = str(termo or "").split(":")[0].strip()
                        if len(_anc_hl) > 22:
                            _anc_hl = " ".join(_anc_hl.split()[:3])
                        if _anc_hl and _anc_hl.lower() not in _hl_words.lower():
                            _hl_words = f"{_anc_hl}: {' '.join(_txt_b.split()[:5])}"
                    _h_cached = (_txt_b, _tipo_b_vis, _mode_h, _badge_b_h, _hero, _msub, _rows, _hl_words)
                    _hib_meta_cache[_hk] = _h_cached
                else:
                    _txt_b, _tipo_b_vis, _mode_h, _badge_b_h, _hero, _msub, _rows, _hl_words = _h_cached
                _role_at = str(blocos[bi].get("voiceRole") or "narrador").strip()
                _env_enigma_p = str(os.environ.get("VIDEO_MAKER_ENIGMA_IMG") or "").strip()
                _env_reveal_p = str(os.environ.get("VIDEO_MAKER_REVEAL_IMG") or "").strip()
                _tem_enigma_ativo = bool(
                    (_env_enigma_p and Path(_env_enigma_p).exists())
                    or ("reflexo" in " ".join(str(b.get("texto") or "") for b in blocos).lower() and "sombra" in " ".join(str(b.get("texto") or "") for b in blocos).lower() and Path("assets/enigma_teste_cia.png").exists())
                )
                _eh_revelacao_fs = bool(
                    _bi_vis >= 2 and _bi_vis < len(blocos) - 1 and (
                        (_env_reveal_p and Path(_env_reveal_p).exists() and (
                            _bi_vis == 2
                            if len(blocos) >= 5
                            else (
                                _bi_vis == 2
                                or (
                                    not re.search(r"(coment|inscrev|siga|milh[õo]es|d[oó]lares|custou|\$)", _txt_b, re.I)
                                    and re.search(r"(erro|detalhe|invertid|escondid|notou|percebeu|ocult|falha|n[uú]mero|c[oó]digo|s[ií]mbolo|solu[çc][ãa]o|resposta|glitch|mirror|shadow|wrong)", _txt_b, re.I)
                                )
                            )
                        ))
                        or (
                            re.search(r"(reflexo.*sombra|sombra.*reflexo)", _txt_b, re.I)
                            and Path("assets/enigma_revelacao_cia.png").exists()
                        )
                    )
                )
                _eh_contagem_enigma = bool(
                    _bi_vis > 0 and re.search(
                        r"(cinco[\s,]+quatro[\s,]+tr[eê]s|tr[eê]s[\s,]+dois[\s,]+um|olhe bem para a imagem|encontre o detalhe|o que tem de errado|teste visual|5[\s,]+4[\s,]+3|3[\s,]+2[\s,]+1|segundos para|five[\s,]+four[\s,]+three|three[\s,]+two[\s,]+one|look closely at the image|spot what is wrong)",
                        _txt_b, re.I,
                    )
                )
                # Assim que a palavra "um" (1) termina no bloco de contagem, encerra a tela cheia do cronômetro para o Avatar aparecer na hora!
                if _eh_contagem_enigma:
                    _tb_i = inicios_blocos[_bi_vis] if _bi_vis < len(inicios_blocos) else t
                    _tb_f = inicios_blocos[_bi_vis + 1] if (_bi_vis + 1) < len(inicios_blocos) else duracao
                    _t_fim_um = _tb_f
                    for _pw_c in (tempos or []):
                        _pwt_c = float(_pw_c.get("start") or 0.0)
                        if _tb_i - 0.1 <= _pwt_c <= _tb_f + 0.1:
                            if str(_pw_c.get("txt") or "").lower().strip(",.!?:;") in ("um", "1", "one"):
                                _t_fim_um = float(_pw_c.get("end") or _pwt_c + 0.35)
                    if t >= _t_fim_um:
                        _eh_contagem_enigma = False
                # Abre o enigma já no Frame 0 (_bi_vis == 0) quando o teste visual estiver ativo, antes do deslizamento!
                _eh_enigma_fs = bool(not _eh_revelacao_fs and ((_bi_vis == 0 and _tem_enigma_ativo) or _eh_contagem_enigma))
                if _eh_enigma_fs:
                    # TRAVA (2026-12-06): tela cheia do enigma por NO MÁXIMO 5 s a partir do
                    # início do bloco — o bloco inteiro parado (16–19 s) era o defeito
                    # central do Short reprovado. Depois de 5 s volta ao layout dossiê.
                    _tb_ini_e = inicios_blocos[_bi_vis] if _bi_vis < len(inicios_blocos) else 0.0
                    if t - _tb_ini_e > ENIGMA_MAX_S:
                        _eh_enigma_fs = False
                if _eh_revelacao_fs:
                    _rev_key = f"enigma_rev_{_bi_vis}"
                    _rev_img = _hib_meta_cache.get(_rev_key)
                    if _rev_img is None:
                        _rev_src_p = _env_reveal_p if (_env_reveal_p and Path(_env_reveal_p).exists()) else "assets/enigma_revelacao_cia.png"
                        _rev_img = Image.open(_rev_src_p).convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
                        _hib_meta_cache[_rev_key] = _rev_img
                    tela = _rev_img.copy()
                    # Posiciona o Avatar 3D compacto no lado OPOSTO à resposta para nunca cobrir o setor revelado
                    if _av3d_on_sh and _AV3D_SH is not None:
                        try:
                            _v_en_r = float(env[min(f, len(env) - 1)])
                            _j_r, _s_r, _b_r, _h_r, _e_r = fe.compute_realtime_viseme(t, _env_list, tempos, fps=FPS)
                            _txt_rev_l = _txt_b.lower()
                            # Se a resposta está na esquerda (SO/NO/esquerdo), avatar vai para a direita; caso contrário, esquerda
                            _resp_esq = any(k in _txt_rev_l for k in ("esquerd", "so", "no"))
                            _av_x_r = (W - 334) if _resp_esq else 24
                            _yaw_r = 0.20 if _resp_esq else -0.20
                            _av_rev_pil = _AV3D_SH.renderizar_frame_avatar_3d(
                                jaw=_j_r, smile=_s_r, blink=_b_r, head_yaw=_yaw_r, pitch=0.05,
                                energia=_v_en_r, modo_pose="apontando", largura=300, altura=300
                            )
                            if _av_rev_pil is not None:
                                tela.paste(_av_rev_pil, (_av_x_r, H - 360), _av_rev_pil)
                        except Exception:
                            pass
                elif _eh_enigma_fs:
                    # QUEBRA DE LAYOUT (Enigma/Teste Visual): imagem estática em tela cheia (1080x1920), sem avatar + cronômetro 5s
                    _fs_key = f"enigma_fs_{_bi_vis}"
                    _fs_base = _hib_meta_cache.get(_fs_key)
                    if _fs_base is None:
                        _custom_enigma = Path("assets/enigma_teste_cia.png")
                        _texto_full_sh = " ".join(str(b.get("texto") or "") for b in blocos).lower()
                        if _env_enigma_p and Path(_env_enigma_p).exists():
                            _fs_base = Image.open(_env_enigma_p).convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
                        elif _custom_enigma.exists() and ("reflexo" in _texto_full_sh and "sombra" in _texto_full_sh):
                            _fs_base = Image.open(_custom_enigma).convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
                        else:
                            _src_en = imgs[c.get("foto", 0)]["img"] if (imgs and c.get("kind") == "foto") else vp_src
                            _rgb_en = cv2.cvtColor(_src_en, cv2.COLOR_BGR2RGB)
                            _eh_h, _eh_w = _rgb_en.shape[:2]
                            _bg_en = cv2.resize(_rgb_en, (W, H), interpolation=cv2.INTER_LINEAR)
                            _bg_en = cv2.GaussianBlur(_bg_en, (0, 0), sigmaX=28)
                            _bg_en = (_bg_en.astype(np.float32) * 0.35).astype(np.uint8)
                            _sc_en = max(W / float(max(1, _eh_w)), (H * 0.72) / float(max(1, _eh_h)))
                            _nw = min(W, int(round(_eh_w * _sc_en)))
                            _nh = min(H, int(round(_eh_h * _sc_en)))
                            if _eh_w >= _eh_h:
                                _nw = W
                                _nh = min(H, int(round(_eh_h * (W / float(max(1, _eh_w))))))
                            _fg_en = cv2.resize(_rgb_en, (_nw, _nh), interpolation=cv2.INTER_LANCZOS4)
                            _ox = (W - _nw) // 2
                            _oy = (H - _nh) // 2
                            _bg_en[_oy:_oy + _nh, _ox:_ox + _nw] = _fg_en
                            _fs_base = Image.fromarray(_bg_en)
                        _hib_meta_cache[_fs_key] = _fs_base
                    _canvas_fs = _fs_base.copy()
                    _drw_fs = ImageDraw.Draw(_canvas_fs, "RGBA")
                    try:
                        _fnt_num = _fn_fonte_sh(82, True)
                        _fnt_lbl = _fn_fonte_sh(28 if _eh_contagem_enigma else 34, True)
                    except Exception:
                        from PIL import ImageFont as _IF_SH
                        _fnt_num = _IF_SH.load_default()
                        _fnt_lbl = _IF_SH.load_default()
                    if _eh_contagem_enigma:
                        # Cronômetro regressivo de 5 segundos sincronizado EXATAMENTE com cada número falado (cinco, quatro, três, dois, um)
                        _t_b_ini = inicios_blocos[_bi_vis] if _bi_vis < len(inicios_blocos) else t
                        _t_b_fim = inicios_blocos[_bi_vis + 1] if (_bi_vis + 1) < len(inicios_blocos) else min(duracao, _t_b_ini + 5.5)
                        _ts_nums: dict[int, float] = {}
                        _t_um_fim = _t_b_fim
                        for _pw in (tempos or []):
                            _pw_t = float(_pw.get("start") or 0.0)
                            if _t_b_ini - 0.1 <= _pw_t <= _t_b_fim + 0.1:
                                _w_txt = str(_pw.get("txt") or "").lower().strip(",.!?:;")
                                if _w_txt in ("cinco", "5", "five"):
                                    _ts_nums[5] = _pw_t
                                elif _w_txt in ("quatro", "4", "four"):
                                    _ts_nums[4] = _pw_t
                                elif _w_txt in ("três", "tres", "3", "three"):
                                    _ts_nums[3] = _pw_t
                                elif _w_txt in ("dois", "2", "two"):
                                    _ts_nums[2] = _pw_t
                                elif _w_txt in ("um", "1", "one"):
                                    _ts_nums[1] = _pw_t
                                    _t_um_fim = float(_pw.get("end") or _pw_t + 0.4)
                        _t_inicio_cnt = _ts_nums.get(5, _ts_nums.get(3, _t_b_ini))
                        _max_num_cnt = 5 if 5 in _ts_nums else 3
                        _dur_cnt = max(0.8, _t_um_fim - _t_inicio_cnt)
                        if t < _t_inicio_cnt:
                            _frac_rest = 1.0
                            _seg_disp = _max_num_cnt
                        elif t >= _t_um_fim:
                            _frac_rest = 0.0
                            _seg_disp = 0
                        else:
                            _frac_rest = max(0.0, min(1.0, (_t_um_fim - t) / _dur_cnt))
                            _seg_disp = _max_num_cnt
                            for _n_v in (4, 3, 2, 1):
                                if _n_v <= _max_num_cnt and _n_v in _ts_nums and t >= _ts_nums[_n_v] - 0.08:
                                    _seg_disp = _n_v
                        _cx_t, _cy_t, _r_t = W // 2, 195, 76
                        _drw_fs.ellipse((_cx_t - _r_t - 8, _cy_t - _r_t - 8, _cx_t + _r_t + 8, _cy_t + _r_t + 8), fill=(8, 12, 22, 215), outline=(6, 182, 212, 255), width=6)
                        _drw_fs.arc((_cx_t - _r_t - 8, _cy_t - _r_t - 8, _cx_t + _r_t + 8, _cy_t + _r_t + 8), start=-90, end=-90 + int(360 * _frac_rest), fill=(245, 158, 11, 255), width=9)
                        _txt_num = str(_seg_disp)
                        _nb = _drw_fs.textbbox((0, 0), _txt_num, font=_fnt_num)
                        _drw_fs.text((_cx_t - (_nb[2] - _nb[0]) // 2, _cy_t - (_nb[3] - _nb[1]) // 2 - 8), _txt_num, font=_fnt_num, fill=(255, 255, 255, 255))
                        _lbl_t = "SPOT THE ERROR" if str(os.environ.get("VIDEO_MAKER_LANG") or "pt-BR").lower().startswith("en") else "ENCONTRE O ERRO"
                        _lb = _drw_fs.textbbox((0, 0), _lbl_t, font=_fnt_lbl)
                        _drw_fs.rounded_rectangle((_cx_t - (_lb[2] - _lb[0]) // 2 - 22, _cy_t + _r_t + 18, _cx_t + (_lb[2] - _lb[0]) // 2 + 22, _cy_t + _r_t + 62), radius=14, fill=(8, 12, 22, 215), outline=(245, 158, 11, 255), width=2)
                        _drw_fs.text((_cx_t - (_lb[2] - _lb[0]) // 2, _cy_t + _r_t + 24), _lbl_t, font=_fnt_lbl, fill=(245, 158, 11, 255))
                    else:
                        # Frame 0: banner superior enxuto de comando imediato sem cobrir o enigma
                        _lbl_t0 = "SPOT THE ERROR IN 5S" if str(os.environ.get("VIDEO_MAKER_LANG") or "pt-BR").lower().startswith("en") else "ACHE O ERRO EM 5S"
                        _lb0 = _drw_fs.textbbox((0, 0), _lbl_t0, font=_fnt_lbl)
                        _cx_0 = W // 2
                        _drw_fs.rounded_rectangle((_cx_0 - (_lb0[2] - _lb0[0]) // 2 - 28, 108, _cx_0 + (_lb0[2] - _lb0[0]) // 2 + 28, 174), radius=16, fill=(8, 12, 22, 230), outline=(245, 158, 11, 255), width=3)
                        _drw_fs.text((_cx_0 - (_lb0[2] - _lb0[0]) // 2, 121), _lbl_t0, font=_fnt_lbl, fill=(250, 204, 21, 255))
                    tela = _canvas_fs
                else:
                    _mostrar_av_agora = bool((av_busto or _av3d_on_sh) and t >= av_inicio and _role_at == "narrador")
                    _av_fr = None
                    if _mostrar_av_agora:
                        if _av3d_on_sh:
                            _v_en_sh = float(env[min(f, len(env) - 1)])
                            _j_vis, _s_vis, _b_vis, _h_vis, _e_vis = fe.compute_realtime_viseme(
                                t, _env_list, tempos, fps=FPS
                            )
                            _ab_val = _sp_val = _en_val = None
                            if len(_abre_f) > 0:
                                _idx_af = min(f, len(_abre_f) - 1)
                                _ab_val = float(_abre_f[_idx_af])
                                _sp_val = float(_spread_f[_idx_af])
                                _en_val = float(_enf_f[_idx_af])
                            if hasattr(_AV3D_SH, "combinar_sinal_fala"):
                                _jaw_sh, _spr_sh, _ve_sh, _enf_sh = _AV3D_SH.combinar_sinal_fala(
                                    _j_vis, _s_vis, max(_v_en_sh, _e_vis), _ab_val, _sp_val, _en_val
                                )
                            else:
                                _jaw_sh, _spr_sh, _ve_sh = float(_j_vis), float(_s_vis), max(_v_en_sh, _e_vis)
                                _enf_sh = max(0.0, (_ve_sh - 0.45) * 1.6)
                            _h_sh_3d = 620 if _mode_h == "h3_broadcast" else 560
                            _frase_sh = str(blocos[0].get("texto") or "") if _em_ponte_loop else _AV3D_SH.extrair_frase_ativa(tempos, t, _txt_b)
                            _av_fr = _AV3D_SH.renderizar_avatar_3d_vivo(
                                t_sec=t,
                                texto_cena=_frase_sh,
                                jaw_open=_jaw_sh,
                                v_energy=_ve_sh,
                                head_ang=_h_vis,
                                blink=_b_vis,
                                lip_spread=_spr_sh,
                                enfase=_enf_sh,
                                rim_rgb=_rim_sh,
                                altura_saida=_h_sh_3d,
                                bloco_tipo=_tipo_b_vis,
                                scene_idx=_bi_vis,
                                stream_tag="shorts_9x16",
                                media_kind=str(c.get("kind") or ""),
                                formato="9x16",
                            )
                        if _av_fr is None and av_busto:
                            _av_fr = av_busto[min(f, len(av_busto) - 1)]
                        if _av_fr is None:
                            _mostrar_av_agora = False
                    _slide = 0
                    _foto_ativo_h = imgs[c.get("foto", 0)] if (c["kind"] == "foto" and imgs) else {}
                    _eh_est_foto_h = bool(_foto_ativo_h.get("_estatico_leitura"))
                    _canvas_h = _SL_SH.render_hybrid_shorts_frame(
                        mode=_mode_h, vp_bgr=vp_src, avatar_talking=_av_fr,
                        chapter_label=f"{_bi_vis + 1:02d} · {_badge_b_h}",
                        handle_txt=_handle_sh, headline=_hl_words,
                        presenter_name=_presenter_sh,
                        presenter_sub=termo.upper(), keyword=termo, hero_metric=_hero, metric_sub=_msub,
                        bullets=_rows, progress=(0.02 if _em_ponte_loop else (t / max(0.1, duracao))), shot_progress=(0.0 if _em_ponte_loop else p),
                        v_energy=float(env[min(f, len(env) - 1)]), t_sec=t,
                        show_presenter=_mostrar_av_agora, presenter_slide_px=_slide,
                        font_fn=_fn_fonte_sh, lang=_lang_h, scene_tag=f"{_ci_vis}",
                        spotlight_focus=(
                            c["kind"] in ("dashboard_realtime", "card_editorial", "print_x", "print_reddit", "cartao", "quiz", "motion_editorial")
                            or (c["kind"] == "foto" and _eh_est_foto_h)
                        ),
                        animate_motion=(c["kind"] == "foto" and not _eh_est_foto_h),
                        focal_xy=_foto_ativo_h.get("foco") if c["kind"] == "foto" else None,
                        media_kind=str(c.get("kind") or ""),
                    )
                    tela = _canvas_h
            except Exception as _err_h:
                usar_hib = False
                if f % 300 == 0:
                    print(f"> [shorts] layout híbrido indisponível neste quadro ({_err_h})")
                if tela is None:
                    _fb_src = imgs[c.get("foto", 0)]["img"] if imgs else np.zeros((H, W, 3), dtype=np.uint8)
                    _fb_bgr = _fb_src if _fb_src.shape[:2] == (H, W) else cv2.resize(_fb_src, (W, H), interpolation=cv2.INTER_LINEAR)
                    tela = Image.fromarray(cv2.cvtColor(_fb_bgr, cv2.COLOR_BGR2RGB))
        if not usar_hib:
            selo = _selo(fe, blocos[bi]["badge"], cache_selo)
            tela.paste(selo, ((W - selo.width) // 2, 168), selo)
        # nome do tema grande durante o gancho
        if bi == 0 and not usar_hib:
            tela.paste(gancho_img, (0, 270), gancho_img)
        # legenda (mantida visível também em clipes com áudio para garantir tradução em tela)
        while gi + 1 < len(legendas) and t >= legendas[gi + 1]["start"]:
            gi += 1
        g = legendas[gi] if legendas else None
        _cta_vis_meio = (t_cta_meio > 0.0) and (t_cta_meio <= t <= t_cta_meio_fim)
        _cta_vis_fim = (t_cta_meio <= 0.0) and ((ini_cta - 1.6) <= t <= (duracao - 1.15))
        _cta_vis_prev = _cta_vis_meio or _cta_vis_fim
        _leg_vis_bot = 1045
        if g and g["start"] - 0.05 <= t <= g["fim_tela"] and not (_eh_enigma_fs or _eh_revelacao_fs) and _modo_legenda != "nenhuma":
            ativa = 0
            for k, pw in enumerate(g["palavras"]):
                if t >= pw["start"] - 0.03:
                    ativa = k
            pw_at = g["palavras"][ativa]
            pw_dur = max(0.08, float(pw_at.get("end", t + 0.25)) - float(pw_at.get("start", t)))
            prog_w = min(1.0, max(0.0, (t - float(pw_at.get("start", t))) / pw_dur))
            leg = _imagem_legenda(fe, g, ativa, cache_leg, progresso_palavra=prog_w)
            _leg_y0 = (LEG_Y - (44 if _cta_vis_prev else 0)) - leg.height // 2
            if _modo_legenda == "pequena":
                # Legenda discreta no rodapé (vlog ASMR): metade do tamanho, embaixo.
                leg = leg.resize((max(2, leg.width // 2), max(2, leg.height // 2)), Image.Resampling.LANCZOS)
                _leg_y0 = 1700 - leg.height // 2
            elif _modo_legenda == "gigante":
                # Glitch: 1 palavra gigante por vez (A-09).
                leg = leg.resize((min(W, int(leg.width * 1.35)), max(2, int(leg.height * 1.35))), Image.Resampling.LANCZOS)
                _leg_y0 = (LEG_Y - (44 if _cta_vis_prev else 0)) - leg.height // 2
            if _SL_SH is not None:
                _SL_SH._blend_rgba(tela, leg, (0, _leg_y0))
            else:
                tela.paste(leg, (0, _leg_y0), leg)
            _bb_bot_c = getattr(leg, "_bbox_bot_c", None)
            if _bb_bot_c is None:
                _bb_l = leg.getbbox()
                _bb_bot_c = _bb_l[3] if _bb_l else leg.height
                try:
                    leg._bbox_bot_c = _bb_bot_c  # type: ignore[attr-defined]
                except Exception:
                    pass
            _leg_vis_bot = _leg_y0 + _bb_bot_c
        # Posição dinâmica segura do botão de inscrição: SEMPRE abaixo do limite visível da legenda e acima do avatar
        _cta_btn_y = max(1048, min(1078, _leg_vis_bot + 10))
        # Momento Estratégico Único de Inscrição no meio (sincronizado com a fala "inscreva-se")
        if _cta_vis_meio and not (_eh_enigma_fs or _eh_revelacao_fs):
            _bb_m = btn_ok if t >= t_cta_meio_clique else btn
            _bp_m = EG.escala_pop(_bb_m, t - t_cta_meio)
            if _bp_m is not None:
                _bxm, _bym = (W - _bp_m.width) // 2, _cta_btn_y
                if _SL_SH is not None:
                    _SL_SH._blend_rgba(tela, _bp_m, (_bxm, _bym))
                else:
                    tela.paste(_bp_m, (_bxm, _bym), _bp_m)
        # Avatar circular antigo desativado: o apresentador agora usa exclusivamente o novo layout híbrido (studio_layouts)
        if c.get("audio_ativo"):
            d_au = ImageDraw.Draw(tela, "RGBA")
            try:
                _lbl_orig_sh = fe._T("lbl_som_original", os.environ.get("VIDEO_MAKER_LANG") or "pt-BR")
            except Exception:
                _lbl_orig_sh = "ORIGINAL AUDIO"
            _px0, _py0 = W - 328, 96
            d_au.rounded_rectangle((_px0, _py0, W - 36, _py0 + 48), radius=24, fill=(10, 14, 24, 235), outline=(0, 220, 255), width=2)
            for _bi_eq in range(5):
                _bh_eq = int(8 + 18 * abs(float(np.sin((f * 0.35) + _bi_eq * 0.9))))
                _ex = _px0 + 18 + _bi_eq * 9
                d_au.rectangle((_ex, _py0 + 35 - _bh_eq, _ex + 5, _py0 + 35), fill=(0, 235, 255))
            d_au.text((_px0 + 74, _py0 + 11), _lbl_orig_sh, font=_fonte(fe, 22), fill=(255, 255, 255))
            _lt_sh = str(c.get("legenda_trad") or "").strip()
            if _lt_sh:
                _f_lt = _fonte(fe, 30)
                _lt_vis = _lt_sh[:58]
                _w_lt = min(W - 80, int(d_au.textlength(_lt_vis, font=_f_lt)) + 44)
                _x_lt = (W - _w_lt) // 2
                d_au.rounded_rectangle((_x_lt, LEG_Y - 34, _x_lt + _w_lt, LEG_Y + 34), radius=18, fill=(10, 14, 24, 225), outline=(0, 220, 255), width=2)
                d_au.text((_x_lt + 22, LEG_Y - 18), _lt_vis, font=_f_lt, fill=(255, 255, 255))
        # destaque no rosto (pessoa) com o nome
        if c["kind"] == "foto" and ci == spot_cena and spot:
            EG.destaque_rosto(tela, spot[:2], spot[2], p, termo.upper(), fe)
        # Gatilho visual de Indução de Comentários (aparece no penúltimo bloco e some antes da ponte de loop!)
        if t_coment_ini <= t <= t_coment_fim and fig_coment is not None and not (_eh_enigma_fs or _eh_revelacao_fs):
            _fp_c = EG.escala_pop(fig_coment, t - t_coment_ini)
            if _fp_c is not None:
                _fxc = (W - _fp_c.width) // 2
                _fyc = 108 if usar_hib else 238
                if _SL_SH is not None:
                    _SL_SH._blend_rgba(tela, _fp_c, (_fxc, _fyc))
                else:
                    tela.paste(_fp_c, (_fxc, _fyc), _fp_c)
        # Chamada de inscrição (fallback apenas se não houve botão sincronizado com a fala no meio):
        # fecha 1.15s antes do fim para deixar o final 100% limpo e idêntico ao início (loop invisível!)
        if _cta_vis_fim and not (_eh_enigma_fs or _eh_revelacao_fs):
            bb = btn_ok if t >= (ini_cta - 0.4) else btn
            bp = EG.escala_pop(bb, t - (ini_cta - 1.6))
            if bp is not None:
                bx, by = (W - bp.width) // 2, _cta_btn_y
                if _SL_SH is not None:
                    _SL_SH._blend_rgba(tela, bp, (bx, by))
                else:
                    tela.paste(bp, (bx, by), bp)
        # barra de progresso Endowed Progress + brilho final + pílula gamificada PISTA X/Y + recuo elástico de loop nos últimos 0.85s
        d = ImageDraw.Draw(tela, "RGBA")
        if False and duracao - t < 0.85:
            _k_loop_bar = max(0.0, (duracao - t) / 0.85)
            prog_ratio = 0.04 + 0.90 * (_k_loop_bar * _k_loop_bar * (3.0 - 2.0 * _k_loop_bar))
        else:
            _frac_lin = max(0.0, min(1.0, t / max(0.1, duracao)))
            prog_ratio = max(0.0, min(1.0, _frac_lin))
        prog_x = int(W * prog_ratio)
        d.rectangle((0, 0, prog_x, 9), fill=OURO)
        if prog_ratio >= 0.78:
            _gl_p = 0.5 + 0.5 * math.sin(t * 14.0)
            d.rectangle((max(0, prog_x - 32), 0, min(W, prog_x + 4), 10), fill=(255, int(232 + 23 * _gl_p), int(120 + 115 * _gl_p), 230))
        for m_frac in (0.25, 0.50, 0.75):
            mx_p = int(W * m_frac)
            if abs(prog_ratio - m_frac) < 0.025:
                d.ellipse((mx_p - 8, 0, mx_p + 8, 14), fill=(255, 255, 255))
            elif prog_ratio >= m_frac:
                d.rectangle((mx_p - 2, 0, mx_p + 2, 11), fill=(255, 255, 255))

        if blocos and len(blocos) >= 2 and not (_eh_enigma_fs or _eh_revelacao_fs):
            _n_pistas = min(6, len(blocos))
            _bi_pista = bi
            _pista_at = min(_n_pistas, max(1, int(round((_bi_pista + 1) * _n_pistas / float(len(blocos))))))
            _lang_p = (os.environ.get("VIDEO_MAKER_LANG") or "pt-BR").split("-")[0].lower()
            _pista_tag = {"pt": "PISTA", "es": "PISTA", "fr": "INDICE", "de": "HINWEIS"}.get(_lang_p, "CLUE")
            _lbl_pista = f"{_pista_tag} {_pista_at}/{_n_pistas}"
            _f_pst = _fonte(fe, 14)
            _tw_p = int(d.textlength(_lbl_pista, font=_f_pst))
            _pw_p = _tw_p + _n_pistas * 12 + 30
            _px1_p = (W - _pw_p) // 2
            _px2_p = _px1_p + _pw_p
            _chap_est_r = 36 + len(f"{_bi_pista + 1:02d} · {str(blocos[_bi_pista].get('badge') or '')[:30]}") * 10 + 44
            if not usar_hib or (_chap_est_r < _px1_p - 10):
                d.rounded_rectangle((_px1_p, 22, _px2_p, 52), radius=15, fill=(12, 18, 34, 215), outline=OURO + (185,), width=1)
                d.text((_px1_p + 14, 29), _lbl_pista, font=_f_pst, fill=(248, 250, 252, 255))
                _dot_x0 = _px1_p + 20 + _tw_p + 4
                for _di_p in range(_n_pistas):
                    _dx_p = _dot_x0 + _di_p * 12
                    _col_dot = OURO + (255,) if _di_p < _pista_at else (80, 92, 120, 175)
                    d.ellipse((_dx_p - 4, 33, _dx_p + 4, 41), fill=_col_dot)

        _tela_np = getattr(tela, "_np_buf", None)
        if _tela_np is not None:
            out = cv2.cvtColor(_tela_np, cv2.COLOR_RGBA2BGR)
        elif tela.mode == "RGBA":
            out = cv2.cvtColor(np.asarray(tela), cv2.COLOR_RGBA2BGR)
        else:
            out = cv2.cvtColor(np.asarray(tela), cv2.COLOR_RGB2BGR)
        _cta_visivel_agora = _cta_vis_meio or _cta_vis_fim
        if _HUD_SH_MOD is not None:
            try:
                _txt_bl_hud = str(blocos[bi].get("texto") or "") if bi < len(blocos) else ""
                _t_ini_hud = float(inicios_blocos[bi]) if bi < len(inicios_blocos) else 0.0
                _t_fim_hud = float(inicios_blocos[bi + 1]) if (bi + 1) < len(inicios_blocos) else float(duracao)
                _pl_hud_sh = _planos_hud_sh[bi] if bi < len(_planos_hud_sh) else None
                out = _HUD_SH_MOD.aplicar_hud_gta_frame(
                    out,
                    t_cena=max(0.0, t - _t_ini_hud),
                    dur_cena=max(0.8, _t_fim_hud - _t_ini_hud),
                    texto=_txt_bl_hud,
                    canal_id=os.environ.get("VIDEO_MAKER_CHANNEL", ""),
                    formato="9:16",
                    ocultar=bool(_cta_visivel_agora or _eh_enigma_fs or _eh_revelacao_fs),
                    contexto_tema=termo,
                    cena_idx=bi,
                    total_cenas=max(1, len(blocos)),
                    plano_cena=_pl_hud_sh,
                )
            except Exception as _err_hud_sh:
                if not _hud_sh_err_logged:
                    _hud_sh_err_logged = True
                    print(f"> [shorts] Aviso HUD GTA 9:16: {_err_hud_sh}", flush=True)
        if _PA_SH is not None:
            try:
                _p_bkt = int((t / max(0.1, duracao)) * 20)
                _ps_k = (bi, _p_bkt)
                _ps_c = _ps_bloco_cache.get(_ps_k)
                if _ps_c is None:
                    _txt_ps = str(blocos[bi].get("texto") or "") if bi < len(blocos) else ""
                    _est_ps = _PA_SH.detectar_estado_psicologico(_txt_ps, t / max(0.1, duracao), formato="short")
                    _tem_gatilho_flow = bool(_re_flow_sh.search(_txt_ps))
                    _ps_c = (_est_ps, _tem_gatilho_flow)
                    _ps_bloco_cache[_ps_k] = _ps_c
                else:
                    _est_ps, _tem_gatilho_flow = _ps_c
                _t_ini_bl_ps = float(inicios_blocos[bi]) if bi < len(inicios_blocos) else 0.0
                _t_no_bloco = max(0.0, t - _t_ini_bl_ps)
                _punch_ps = math.sin((_t_no_bloco / 0.28) * math.pi) if 0.0 <= _t_no_bloco <= 0.28 else 0.0
                _spot_ps = math.sin((_t_no_bloco / 0.80) * math.pi) if (_tem_gatilho_flow and 0.0 <= _t_no_bloco <= 0.80) else 0.0
                out = _PA_SH.aplicar_profundidade_3d_frame(
                    out, t, estado=_est_ps, intensidade=0.75, punch_pulso=_punch_ps, spotlight_pulso=_spot_ps
                )
            except Exception:
                pass
        if primeiro_out is None:
            primeiro_out = out.copy()
        elif False and duracao - t < 0.72:
            # Desativado blend forçado de loop sobre a cena final para evitar retrocesso visual no final do vídeo
            _u_lp = max(0.0, min(1.0, (duracao - t) / 0.72))
            _w_lp = _u_lp * _u_lp * _u_lp * (_u_lp * (_u_lp * 6.0 - 15.0) + 10.0)
            out = cv2.addWeighted(out, float(_w_lp), primeiro_out, float(1.0 - _w_lp), 0)
        if False and total > 30 and f >= total - 7 and _PA_SH is not None and primeiro_out is not None:
            _prog_fim_lp = (f - (total - 7) + 1) / 7.0
            out = _PA_SH.aplicar_emenda_loop_visual(out, primeiro_out, _prog_fim_lp)
        if not capa_salva and t >= 0.9:
            cv2.imwrite(str(pasta / "shorts-capa.jpg"), out, [cv2.IMWRITE_JPEG_QUALITY, 92])
            capa_salva = True
        if thumb_frame0_bgr is not None and total >= 20 and f in kf_frames:
            # Aplica 1/3 da thumbnail em 1 único quadro nos pontos 25%, 50% e 75% (imperceptível ao espectador)
            out = cv2.addWeighted(out, 2.0 / 3.0, thumb_frame0_bgr, 1.0 / 3.0, 0)
        if _feeder_sh is not None:
            _feeder_sh.write(out)
        else:
            proc.stdin.write(out.tobytes())
        anterior = ultimo_da_cena
        if f % 300 == 0:
            print(f"> [shorts] renderizando {int(100 * f / total)}%")
    if _feeder_sh is not None:
        _feeder_sh.close()
    else:
        proc.stdin.close()
    proc.wait()
    if cap_clipe is not None:
        cap_clipe.release()
    for _cp in _clip_play_caps.values():
        try:
            _cp.release()
        except Exception:
            pass
    _clip_play_caps.clear()
    if _HW_SH is not None:
        _HW_SH.liberar_memoria_entre_etapas()

    # --- áudio: voz + trilha original adaptativa multi-faixa + SFX (se houver)
    if (trilha is None or not Path(trilha).exists()) and fe is not None:
        try:
            _mood_base = (
                fe.select_soundtrack_mood({
                    "searchTerm": termo,
                    "sentences": [{"text": b.get("texto", "")} for b in (blocos or [])],
                })
                if hasattr(fe, "select_soundtrack_mood")
                else "tech-futuristic"
            )
            _sentences_trilha = [{"text": f"{b.get('badge', '')} {b.get('texto', '')}"} for b in (blocos or [])]
            _durs_trilha = [
                max(
                    0.5,
                    (float(inicios_blocos[bi + 1]) if (bi + 1) < len(inicios_blocos) else float(duracao))
                    - (float(inicios_blocos[bi]) if bi < len(inicios_blocos) else 0.0),
                )
                for bi in range(len(_sentences_trilha))
            ]
            _timeline_moods = (
                fe.detectar_mood_por_cenas(
                    _sentences_trilha,
                    _durs_trilha,
                    0.0,
                    default_mood=_mood_base,
                    min_seg_s=4.0,
                    max_seg_s=8.5,
                )
                if (_sentences_trilha and hasattr(fe, "detectar_mood_por_cenas"))
                else None
            )
            _trilha_auto = pasta / "trilha_auto.wav"
            fe.generate_adaptive_soundtrack(
                float(duracao),
                _mood_base,
                _trilha_auto,
                timeline_moods=_timeline_moods,
                eh_short=True,
            )
            if _trilha_auto.exists():
                trilha = _trilha_auto
        except Exception as err:
            print(f"> [shorts] (trilha adaptativa auto desativada: {err})")

    print("> [shorts-maker] Muxando vídeo vertical com a narração e a trilha...")
    efeitos = None
    try:
        # Hook imediato em 0.0s com impacto real para prender atenção nos primeiros milissegundos
        eventos.append((0.02, "dramatic_impact"))
        _ultimo_ctxt_t: dict[str, float] = {}

        def _add_ev_ctxt(t_ev: float, nome_ev: str, cooldown: float = 2.8) -> None:
            if t_ev - _ultimo_ctxt_t.get(nome_ev, -99.0) >= cooldown:
                eventos.append((max(0.02, float(t_ev)), nome_ev))
                _ultimo_ctxt_t[nome_ev] = t_ev

        _idx_enigma_blk = -1
        for _bi_e, _blk_e in enumerate(blocos):
            _txt_e = str(_blk_e.get("texto") or "")
            _te_ini = inicios_blocos[_bi_e] if _bi_e < len(inicios_blocos) else max(0.0, _bi_e * 3.5)
            _te_fim = inicios_blocos[_bi_e + 1] if (_bi_e + 1) < len(inicios_blocos) else min(duracao, _te_ini + 5.5)

            if _bi_e > 0 and re.search(
                r"(cinco[\s,]+quatro[\s,]+tr[eê]s|olhe bem para a imagem|encontre o detalhe|o que tem de errado|teste visual|5[\s,]+4[\s,]+3|segundos para|five[\s,]+four[\s,]+three|look closely at the image|spot what is wrong)",
                _txt_e, re.I,
            ):
                _idx_enigma_blk = _bi_e
                _passo_t = max(0.5, (_te_fim - _te_ini) / 5.0)
                for _k_t in range(5):
                    _t_tk = _te_ini + _k_t * _passo_t
                    eventos.append((_t_tk, "tique"))
                    if _k_t in (1, 3):
                        _add_ev_ctxt(_t_tk + 0.04, "heartbeat", cooldown=1.4)
                eventos.append((max(_te_ini, _te_fim - 0.15), "ding"))
                continue

            if _idx_enigma_blk >= 0 and _bi_e == _idx_enigma_blk + 1:
                _add_ev_ctxt(_te_ini + 0.03, "sub_drop", cooldown=2.5)
                _add_ev_ctxt(_te_ini + 0.10, "reveal_chime", cooldown=2.5)

            if re.search(r"\b(documento|dossi[êe]|arquivo|relat[óo]rio|patente|memorando|19\d\d|20\d\d|ficha|registro)\b", _txt_e, re.I):
                _add_ev_ctxt(_te_ini + 0.14, "paper_flip" if (_bi_e % 2 == 0) else "typewriter_burst", cooldown=3.8)
            if re.search(r"\b(espa[çc]o|nasa|sinal|radar|sat[ée]lite|experimento|frequ[êe]ncia|telepatia|stargate)\b", _txt_e, re.I):
                _add_ev_ctxt(_te_ini + 0.22, "radar_ping", cooldown=4.8)

        if _HUD_SH_MOD is not None:
            try:
                _cenas_sfx_sh = []
                for i_s, b_s in enumerate(blocos or []):
                    _txt_hs = str(b_s.get("texto") or "")
                    _eh_cont_hs = bool(i_s > 0 and re.search(
                        r"(cinco[\s,]+quatro[\s,]+tr[eê]s|olhe bem para a imagem|encontre o detalhe|o que tem de errado|teste visual|5[\s,]+4[\s,]+3|segundos para|five[\s,]+four[\s,]+three|look closely at the image|spot what is wrong)",
                        _txt_hs, re.I,
                    ))
                    _cenas_sfx_sh.append({
                        "t_inicio": float(inicios_blocos[i_s]) if i_s < len(inicios_blocos) else max(0.0, i_s * 3.5),
                        "texto": _txt_hs,
                        "ocultar_hud": _eh_cont_hs,
                    })
                for _ev_h in _HUD_SH_MOD.gerar_eventos_sfx_hud_gta(
                    _cenas_sfx_sh,
                    canal_id=os.environ.get("VIDEO_MAKER_CHANNEL", ""),
                    contexto_tema=termo,
                    formato="9:16",
                    planos_hud=(_planos_hud_sh if len(_planos_hud_sh) == len(_cenas_sfx_sh) else None),
                ):
                    _nome_ev_sh = str(_ev_h["sfx"])
                    _cd_sh = {
                        "star_fill": 0.16, "cash_hit": 3.5, "wanted_secret": 5.5,
                        "xp_level_up": 6.0, "mission_passed": 8.0, "like_pop": 6.0, "playful_wink": 6.0,
                    }.get(_nome_ev_sh, 2.5)
                    _add_ev_ctxt(float(_ev_h["t"]), _nome_ev_sh, cooldown=_cd_sh)
            except Exception as _err_sfx_sh:
                print(f"> [shorts] Aviso SFX HUD GTA: {_err_sfx_sh}", flush=True)

        efeitos = EG.faixa_efeitos(
            eventos,
            duracao,
            pasta / "efeitos.wav",
            incluir_ambiente=True,
            estilo_ambiente="misterio",
        )
        print(f"> [shorts] {len(eventos)} efeitos sonoros + cama ambiente estéreo (dramatic_impact, wanted_secret, cash_hit, paper_flip, radar_ping, sub_drop, tique, ding)")
    except Exception as err:
        print(f"> [shorts] (efeitos sonoros desativados: {err})")

    clipes_audio_sh = pasta / "clipes_audio_sh.wav"
    tem_clipes_audio_sh = False
    try:
        if clipes_audio_pecas_sh and hasattr(fe, "montar_faixa_audio_clipes"):
            tem_clipes_audio_sh = fe.montar_faixa_audio_clipes(ffmpeg, clipes_audio_pecas_sh, duracao, clipes_audio_sh)
    except Exception:
        tem_clipes_audio_sh = False

    if _PA_SH is not None and trilha and Path(trilha).exists():
        try:
            trilha = _PA_SH.preparar_trilha_loop_invisivel(Path(trilha), float(duracao), pasta, ffmpeg=ffmpeg)
        except Exception:
            pass
    _psico_wav = None
    if _PA_SH is not None and blocos and inicios_blocos:
        try:
            _marcas_blocos_ps = [
                (
                    float(inicios_blocos[i]),
                    float(inicios_blocos[i + 1]) if (i + 1) < len(inicios_blocos) else float(duracao),
                )
                for i in range(min(len(blocos), len(inicios_blocos)))
            ]
            _psico_wav = _PA_SH.gerar_camada_psicoacustica_wav(
                blocos, _marcas_blocos_ps, float(duracao), pasta / "psico_sfx.wav"
            )
        except Exception:
            _psico_wav = None

    def montar_cmd(com_efeitos: bool):
        cmd = [ffmpeg, "-y", "-loglevel", "error", "-i", str(bruto), "-i", str(voz_mp3)]
        filtros, n = [], 2
        # Curadoria de voz sedosa e fluida estilo broadcast multi-dispositivo + pocket EQ + ducking orgânico
        if com_efeitos:
            filtros.append(
                "[1:a]afade=t=in:st=0:d=0.015,highpass=f=75,"
                "equalizer=f=150:t=q:w=1.2:g=1.8,"
                "equalizer=f=340:t=q:w=1.3:g=-1.4,"
                "equalizer=f=3000:t=q:w=1.2:g=1.6,"
                "equalizer=f=7500:t=q:w=1.5:g=1.2,"
                "acompressor=threshold=-18dB:ratio=2.1:attack=14:release=140:knee=4:makeup=1.18[v_narr]"
            )
            if tem_clipes_audio_sh and clipes_audio_sh.exists():
                cmd += ["-i", str(clipes_audio_sh)]
                filtros.append("[v_narr]asplit=2[v_narr_m][v_narr_sc]")
                filtros.append(f"[{n}:a]highpass=f=75,volume=0.26[v_clip_pre]")
                filtros.append("[v_clip_pre][v_narr_sc]sidechaincompress=threshold=0.03:ratio=4.0:attack=25:release=300[v_clip]")
                filtros.append("[v_narr_m][v_clip]amix=inputs=2:duration=longest:dropout_transition=0:normalize=0[v_base]")
                n += 1
            else:
                filtros.append("[v_narr]anull[v_base]")
            if trilha and Path(trilha).exists():
                filtros.append("[v_base]asplit=2[v_mix][v_sc]")
                faixas = ["[v_mix]"]
            else:
                faixas = ["[v_base]"]
        else:
            faixas = ["[1:a]"]
        if trilha and Path(trilha).exists():
            idx_trilha = n
            cmd += ["-i", str(trilha)]
            n += 1
            bgm_mood = os.environ.get("VIDEO_MAKER_BGM", "auto").strip().lower()
            vol_bgm = (
                "0.48" if bgm_mood in ("epic-documentary", "cyberpunk-vice-synth", "cyber-synthwave")
                else "0.45" if bgm_mood in ("dramatic-tension", "tension-pulse", "dark-investigation")
                else "0.43" if bgm_mood in ("tech-pulse", "tech-futuristic", "high-retention-pulse", "auto")
                else "0.38" if bgm_mood in ("inspiring-warm", "inspiring-discovery", "warm-human-story")
                else "0.40"
            )
            if com_efeitos and efeitos:
                idx_ef = n
                cmd += ["-i", str(efeitos)]
                n += 1
                filtros.append(f"[{idx_ef}:a]volume=1.12,asplit=2[e][e_sc]")
                filtros.append("[v_sc][e_sc]amix=inputs=2:duration=longest:dropout_transition=0:normalize=0[duck_sh]")
                filtros.append(f"[{idx_trilha}:a]loudnorm=I=-19:TP=-2.0:LRA=7,highpass=f=45,lowpass=f=11500,equalizer=f=2400:t=q:w=1.1:g=-2.8,volume={vol_bgm}[m_pre]")
                filtros.append("[m_pre][duck_sh]sidechaincompress=threshold=0.09:ratio=1.8:attack=25:release=160[m]")
                faixas.append("[m]")
                faixas.append("[e]")
            elif com_efeitos:
                filtros.append(f"[{idx_trilha}:a]loudnorm=I=-19:TP=-2.0:LRA=7,highpass=f=45,lowpass=f=11500,equalizer=f=2400:t=q:w=1.1:g=-2.8,volume={vol_bgm}[m_pre]")
                filtros.append("[m_pre][v_sc]sidechaincompress=threshold=0.09:ratio=1.8:attack=25:release=160[m]")
                faixas.append("[m]")
            else:
                filtros.append(f"[{idx_trilha}:a]volume=0.42[m]")
                faixas.append("[m]")
        elif com_efeitos and efeitos:
            idx_ef = n
            cmd += ["-i", str(efeitos)]
            n += 1
            filtros.append(f"[{idx_ef}:a]volume=1.12[e]")
            faixas.append("[e]")
        if com_efeitos and _psico_wav and Path(_psico_wav).exists():
            idx_psico = n
            cmd += ["-i", str(_psico_wav)]
            n += 1
            filtros.append(f"[{idx_psico}:a]volume=1.0[psico]")
            faixas.append("[psico]")
        # Micro-fade ultra-curto (0.015s) apenas para evitar estalo digital, mantendo energia 100% viva no loop infinito!
        st_fade = max(0.0, duracao - 0.015)
        if len(faixas) > 1:
            norm_opt = ":normalize=0" if com_efeitos else ""
            filtros.append("".join(faixas) + f"amix=inputs={len(faixas)}:duration=first:dropout_transition=0{norm_opt}[a_raw]")
            master_suf = ",pan=stereo|c0=c0|c1=0.92*c1,adelay=0|12,loudnorm=I=-14:TP=-1.5:LRA=7,alimiter=limit=0.80" if com_efeitos else ",pan=stereo|c0=c0|c1=0.92*c1,adelay=0|12,alimiter=limit=0.80"
            filtros.append(f"[a_raw]afade=t=out:st={st_fade:.3f}:d=0.015{master_suf},volume=0.88,aformat=sample_rates=48000:channel_layouts=stereo[a]")
            cmd += ["-filter_complex", ";".join(filtros), "-map", "0:v", "-map", "[a]"]
        else:
            src_a = "[v_base]" if com_efeitos else "[1:a]"
            master_suf = ",pan=stereo|c0=c0|c1=0.92*c1,adelay=0|12,loudnorm=I=-14:TP=-1.5:LRA=7,alimiter=limit=0.80" if com_efeitos else ",pan=stereo|c0=c0|c1=0.92*c1,adelay=0|12,alimiter=limit=0.80"
            filtros.append(f"{src_a}afade=t=out:st={st_fade:.3f}:d=0.015{master_suf},volume=0.88,aformat=sample_rates=48000:channel_layouts=stereo[a]")
            cmd += ["-filter_complex", ";".join(filtros), "-map", "0:v", "-map", "[a]"]
        _aud_yt_sh = (
            _HW_SH.args_audio_youtube_master("384k")
            if (_HW_SH is not None and hasattr(_HW_SH, "args_audio_youtube_master"))
            else ["-c:a", "aac", "-profile:a", "aac_low", "-ar", "48000", "-ac", "2", "-b:a", "384k"]
        )
        _mp4_yt_sh = (
            _HW_SH.args_mp4_youtube_flags()
            if (_HW_SH is not None and hasattr(_HW_SH, "args_mp4_youtube_flags"))
            else ["-use_editlist", "0", "-movflags", "+faststart"]
        )
        _bsf_yt_sh = (
            _HW_SH.args_h264_bt709_bsf()
            if (_HW_SH is not None and hasattr(_HW_SH, "args_h264_bt709_bsf"))
            else ["-bsf:v", "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0"]
        )
        return cmd + ["-c:v", "copy", *_bsf_yt_sh, *_aud_yt_sh, "-avoid_negative_ts", "make_zero", "-shortest", *_mp4_yt_sh, str(saida)]

    _fl_mux = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    r = subprocess.run(montar_cmd(True), capture_output=True, text=True, timeout=180, creationflags=_fl_mux)
    if r.returncode != 0 or not saida.exists() or saida.stat().st_size < 1000:
        print(f"> [shorts] aviso na mixagem avançada ({(r.stderr or '').strip()[-160:]}); usando mixagem simples")
        r_fb = subprocess.run(montar_cmd(False), capture_output=True, text=True, timeout=180, creationflags=_fl_mux)
        if r_fb.returncode != 0 or not saida.exists() or saida.stat().st_size < 1000:
            print(f"> [shorts] aviso na mixagem simples ({(r_fb.stderr or '').strip()[-160:]}); aplicando fallback direto vídeo + voz...")
            saida.unlink(missing_ok=True)
            voz_real = Path(voz_mp3)
            if not voz_real.exists() or voz_real.stat().st_size < 1000:
                for cv in (pasta / "shorts-voice.mp3", pasta / "materiais" / "shorts-voice.mp3", pasta / "voz_com_clipes.wav", pasta / "efeitos.wav"):
                    if cv.exists() and cv.stat().st_size > 1000:
                        voz_real = cv
                        break
            subprocess.run(
                [
                    ffmpeg, "-y", "-loglevel", "error",
                    "-i", str(bruto), "-i", str(voz_real),
                    "-map", "0:v:0", "-map", "1:a:0",
                    "-c:v", "copy", "-c:a", "aac", "-profile:a", "aac_low", "-ar", "48000", "-ac", "2", "-b:a", "384k",
                    "-shortest", "-use_editlist", "0", "-movflags", "+faststart", str(saida),
                ],
                check=True,
                timeout=120,
                creationflags=_fl_mux,
            )
    if saida.exists() and saida.stat().st_size > 1000:
        bruto.unlink(missing_ok=True)
    # Exporta a legenda CC oficial (.srt) apenas no idioma principal do canal
    if _cid_sr == "dossies-gta-6" and legendas:
        try:
            def _fmt_tc_sh(sec: float) -> str:
                ms_tot = max(0, int(round(float(sec) * 1000)))
                hh, rem = divmod(ms_tot, 3600000)
                mm, rem = divmod(rem, 60000)
                ss, ms = divmod(rem, 1000)
                return f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"

            srt_linhas_sh = []
            for idx_lg, gr in enumerate(legendas, start=1):
                pals = gr.get("palavras") or []
                if not pals:
                    continue
                t_ini = float(gr.get("start") if gr.get("start") is not None else gr.get("ini", pals[0].get("start", pals[0].get("ini", 0.0))))
                t_fim = float(gr.get("fim_tela") or gr.get("end") or gr.get("fim") or pals[-1].get("end", pals[-1].get("fim", t_ini + 1.5)))
                txt_gr = " ".join(str(pw.get("txt") or "").strip() for pw in pals if str(pw.get("txt") or "").strip())
                if txt_gr:
                    srt_linhas_sh.append(f"{idx_lg}\n{_fmt_tc_sh(t_ini)} --> {_fmt_tc_sh(max(t_ini + 0.25, t_fim))}\n{txt_gr}")
            if srt_linhas_sh:
                srt_txt_sh = "\n\n".join(srt_linhas_sh) + "\n"
                (pasta / "legendas.srt").write_text(srt_txt_sh, encoding="utf-8")
                (pasta / f"captions_{_lang_sr}.srt").write_text(srt_txt_sh, encoding="utf-8")
        except Exception:
            pass
    _orq_checkpoint(
        5,
        "Mixagem Áudio, Karaokê & Trilha Short",
        f"arquivo='{saida.name}' | dur={duracao:.1f}s | com_trilha={'Sim' if (trilha and Path(trilha).exists()) else 'Não'}",
        pasta=pasta,
        ok=saida.exists(),
    )
    print(f"> [shorts] ✅ Short pronto: {saida}")
    return saida


# ==============================================================================
# 9. TESTE RÁPIDO (só roteiro + título, sem renderizar)
# ==============================================================================
if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    termo = " ".join(sys.argv[1:]) or "Rafael Câmara"
    fatos = buscar_fatos(termo)
    bl = roteiro_short(termo, fatos, os.environ.get("VIRAL_PERGUNTA", ""), os.environ.get("VIRAL_MANCHETE", ""))
    for b in bl:
        print(f"[{b['badge']}] {b['texto']}")
    print("palavras:", sum(len(b["texto"].split()) for b in bl))
    print("TÍTULO:", titulo_short(termo, bl, fatos, recentes=titulos_recentes()))
    print("JÁ PUBLICADO:", bool(ja_publicado(termo)))
