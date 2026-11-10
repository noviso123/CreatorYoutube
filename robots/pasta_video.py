#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Pastas temporárias por vídeo + limpeza FORÇADA (sem acumular lixo)

Cada vídeo gerado ganha:   videos/<tema>_<AAAAMMDD-HHMM>/   com TUDO (vídeo, thumbnail, roteiro, imagens, vozes,
                            metadados) + controle.json (status e horário de exclusão)

Regras de exclusão (obrigatórias, sem confirmação):
  - PUBLICADO: apaga a pasta inteira 1 h depois da publicação
               (se agendado, 1 h depois do horário em que fica público)
  - NUNCA PUBLICADO (descartado / falhou): apaga 24 h depois de criado
  - Ao apagar a pasta, limpa também os arquivos de trabalho de content/ daquele vídeo
    (se nenhum vídeo mais novo estiver usando content/)
  - Apaga à força: remove atributo somente-leitura e tenta de novo; o que estiver em uso é
    tentado na próxima execução (a cada 15 min pelo Agendador do Windows)

Uso:
  python robots/pasta_video.py criar "Tema do vídeo"        -> cria a pasta e imprime o caminho
  python robots/pasta_video.py publicado <pasta> [iso]       -> marca como publicado (iso = horário público)
  python robots/pasta_video.py limpar                        -> executa a limpeza agora
  python robots/pasta_video.py status                        -> lista as pastas e quando cada uma será apagada
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import shutil
import stat
import sys
import time
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
VIDEOS = ROOT / "videos"
FUSO = dt.timezone(dt.timedelta(hours=-3))
APAGAR_APOS_PUBLICAR = dt.timedelta(hours=0)   # apaga logo após a publicação confirmada
APAGAR_NAO_PUBLICADO = dt.timedelta(hours=24)

# arquivos de trabalho gerados a cada vídeo (o que NÃO está aqui é preservado: avatar, config, histórico...)
TRABALHO = [
    "*-original.png", "*-converted.png", "*-sentence.png", "*-voice.mp3", "*-timings.json", "*-avatar.mp4",
    "intro-voice.mp3", "output.mp4", "output.mov", "temp-visual.mp4", "youtube-thumbnail.jpg",
    "youtube-metadata.json", "youtube-override.json", "after-effects-script.js", "monetization-audit.json",
    "*.sapi.wav", "soundtrack*.wav", "bgm*.wav",
    "*-broll.mp4", "intro-timings.json", "outro-voice.mp3", "outro-timings.json", "temp-*.mp4", "temp-*.wav",
]
PASTAS_TRABALHO = ["unique_shots"]            # subpastas geradas pelo renderizador


def agora() -> dt.datetime:
    return dt.datetime.now(FUSO)


def slug(texto: str) -> str:
    t = "".join(c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn")
    # mesmo formato do renderizador (robots/state.js e free_engine.topic_dir): minúsculo, sem cortar
    t = re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")
    return t or "video"


def _ler(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _gravar(p: Path, dados: dict):
    p.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")


def obter_estrutura_tema(tema: str, criar: bool = True) -> dict[str, Path]:
    """Garante estrutura isolada e individual para cada tema e cada formato (longo + 3 shorts)."""
    s = slug(tema)
    raiz = VIDEOS / s
    vl = raiz / "video_longo"
    vl_mat = vl / "materiais"
    shorts_dir = raiz / "shorts"
    
    pastas = {
        "raiz": raiz,
        "video_longo": vl,
        "video_longo_materiais": vl_mat,
        "shorts": shorts_dir,
    }
    for p in range(1, 4):
        sp = shorts_dir / f"parte_{p}"
        pastas[f"short_parte_{p}"] = sp
        pastas[f"short_parte_{p}_materiais"] = sp / "materiais"
        
    if criar:
        for p in pastas.values():
            p.mkdir(parents=True, exist_ok=True)
    return pastas


def criar(tema: str) -> Path:
    """Registra a pasta individual do vídeo longo: videos/<tema>/video_longo/.

    O renderizador já grava TUDO direto nessa pasta (vídeo, thumbnail, metadados e a subpasta materiais/).
    Antes esta função copiava de novo todos os arquivos de content/ para cá (centenas de MB duplicados e,
    pior, material de outro tema que estivesse sobrando em content/). Agora só confere e marca o controle.
    """
    pasta = VIDEOS / slug(tema) / "video_longo"
    ponteiro = CONTENT / "current-topic-dir.txt"
    try:
        apontada = Path(ponteiro.read_text(encoding="utf-8").strip())
        if apontada.name == "video_longo" and (apontada / "output.mp4").exists():
            pasta = apontada
    except Exception:
        pass
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "materiais").mkdir(exist_ok=True)
    # compatibilidade: vídeo gerado por versão antiga, que só existia em content/
    if not (pasta / "output.mp4").exists() and (CONTENT / "output.mp4").exists():
        shutil.copy2(CONTENT / "output.mp4", pasta / "output.mp4")
    for nome in ("youtube-thumbnail.jpg", "youtube-metadata.json"):
        if not (pasta / nome).exists() and (CONTENT / nome).exists():
            shutil.copy2(CONTENT / nome, pasta / nome)
    _gravar(pasta / "controle.json", {
        "tema": tema, "status": "gerado", "tipo": "longo",
        "criadoEm": agora().isoformat(),
        "regra": "pasta permanente do tema",
    })
    return pasta


def publicado(pasta: Path, publico_em: str | None = None, url: str | None = None, video_id: str | None = None):
    ctrl = _ler(pasta / "controle.json")
    if video_id:
        ctrl["videoId"] = video_id
        if not (pasta / "youtube-publicado.json").exists():
            _gravar(pasta / "youtube-publicado.json", {"videoId": video_id, "url": url})
    quando = agora()
    if publico_em:
        try:
            quando = max(quando, dt.datetime.fromisoformat(publico_em).astimezone(FUSO))
        except Exception:
            pass
    ctrl.update(status="publicado", publicoEm=quando.isoformat(), url=url,
                excluirApos=(quando + APAGAR_APOS_PUBLICAR).isoformat(), regra="publicado: apaga logo apos ficar publico")
    _gravar(pasta / "controle.json", ctrl)


def pasta_mais_recente(status: str | None = None) -> Path | None:
    if not VIDEOS.exists():
        return None
    pastas = [p for p in VIDEOS.iterdir() if p.is_dir() and (status is None or _ler(p / "controle.json").get("status") == status)]
    return max(pastas, key=lambda p: p.stat().st_mtime) if pastas else None


def _mexida_ha_pouco(pasta: Path, segundos: int = 30 * 60) -> bool:
    # Pasta com arquivo alterado há menos de 30 min pode ser de uma geração em andamento
    try:
        ultima = max((f.stat().st_mtime for f in pasta.rglob("*") if f.is_file()), default=pasta.stat().st_mtime)
        return time.time() - ultima < segundos
    except Exception:
        return True


def _forcar(func, caminho, _exc):
    """onerror do rmtree: tira o somente-leitura e tenta de novo."""
    try:
        os.chmod(caminho, stat.S_IWRITE)
        func(caminho)
    except Exception:
        pass


def _apagar_forcado(alvo: Path) -> bool:
    for tentativa in range(3):
        if not alvo.exists():
            return True
        try:
            if alvo.is_dir():
                shutil.rmtree(alvo, onerror=_forcar)
            else:
                os.chmod(alvo, stat.S_IWRITE)
                alvo.unlink()
        except Exception:
            pass
        if not alvo.exists():
            return True
        time.sleep(1 + tentativa)
    return not alvo.exists()


def _limpar_content_se_for_deste(ctrl: dict):
    """Limpa content/ só se o último vídeo gerado lá for este (não apaga um vídeo mais novo em revisão)."""
    try:
        criado = dt.datetime.fromisoformat(ctrl["criadoEm"]).timestamp()
    except Exception:
        return
    saida = CONTENT / "output.mp4"
    if saida.exists() and saida.stat().st_mtime > criado + 120:
        return                                   # já existe vídeo mais novo usando content/
    for padrao in TRABALHO:
        for arq in CONTENT.glob(padrao):
            _apagar_forcado(arq)
    for sub in PASTAS_TRABALHO:
        _apagar_forcado(CONTENT / sub)


def limpar(mostrar: bool = True) -> int:
    if not VIDEOS.exists():
        return _limpar_temas_shorts(mostrar)
    apagadas = 0
    for pasta in sorted(VIDEOS.iterdir()):
        if not pasta.is_dir():
            continue
        ctrl = _ler(pasta / "controle.json")
        if not ctrl:
            continue                     # sem controle.json não é pasta de vídeo gerenciada: nunca apaga
        try:
            limite = dt.datetime.fromisoformat(ctrl["excluirApos"])
        except Exception:
            # controle sem data de exclusão: usa a data da pasta + 24 h
            limite = dt.datetime.fromtimestamp(pasta.stat().st_mtime, FUSO) + APAGAR_NAO_PUBLICADO
        # Pastas permanentes organizadas (com video_longo ou shorts) nunca são apagadas automaticamente
        if (pasta / "video_longo").exists() or (pasta / "shorts").exists() or (pasta / "campanha.json").exists():
            continue
        if agora() >= limite and not _mexida_ha_pouco(pasta):
            if _apagar_forcado(pasta):
                apagadas += 1
                _limpar_content_se_for_deste(ctrl)
                if mostrar:
                    print(f"> [limpeza] Apagada pasta temporária: {pasta.name} ({ctrl.get('status', '?')})")
            elif mostrar:
                print(f"> [limpeza] Em uso, tenta de novo na próxima: {pasta.name}")
    apagadas += _limpar_temas_shorts(mostrar)
    return apagadas


def _limpar_temas_shorts(mostrar: bool) -> int:
    """Pastas de trabalho dos Shorts (content/temas/*_shorts_pt): apagadas 1 h após publicar
    (youtube-publicado.json) ou 24 h depois da última alteração se nunca foram publicadas."""
    temas = VIDEOS.parent / "content" / "temas"
    if not temas.exists():
        return 0
    n = 0
    for pasta in temas.glob("*_shorts_*"):
        if not pasta.is_dir():
            continue
        pub = pasta / "youtube-publicado.json"
        try:
            if pub.exists():
                info = _ler(pub)
                base = info.get("publishAt") or info.get("enviadoEm")
                quando = dt.datetime.fromisoformat(str(base).replace("Z", "+00:00")) if base else \
                    dt.datetime.fromtimestamp(pub.stat().st_mtime, FUSO)
                limite = quando + dt.timedelta(hours=1)
            else:
                ultima = max((f.stat().st_mtime for f in pasta.rglob("*")), default=pasta.stat().st_mtime)
                limite = dt.datetime.fromtimestamp(ultima, FUSO) + APAGAR_NAO_PUBLICADO
        except Exception:
            continue
        if agora() >= limite and _apagar_forcado(pasta):
            n += 1
            if mostrar:
                print(f"> [limpeza] Apagada pasta do Short: {pasta.name}")
    return n


def status():
    if not VIDEOS.exists() or not any(VIDEOS.iterdir()):
        print("Nenhuma pasta de vídeo no momento.")
        return
    for pasta in sorted(VIDEOS.iterdir()):
        c = _ler(pasta / "controle.json")
        print(f"{pasta.name:55s} {c.get('status', '?'):10s} apaga em {c.get('excluirApos', '?')[:16].replace('T', ' ')}")


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    acao = sys.argv[1] if len(sys.argv) > 1 else "limpar"
    if acao == "criar":
        print(criar(sys.argv[2] if len(sys.argv) > 2 else "video"))
    elif acao == "publicado":
        publicado(Path(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else None)
    elif acao == "status":
        status()
    else:
        n = limpar()
        print(f"> [limpeza] {n} pasta(s) apagada(s).")


if __name__ == "__main__":
    main()
