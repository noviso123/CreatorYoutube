#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Automação diária: 2 vídeos por dia, publicados (agendados) às 09:00 e 12:00.

Fluxo (rodar de madrugada pelo Agendador de Tarefas do Windows, ex. 06:00):
  1. Roda o radar de temas (Google Trends Brasil) -> content/radar-temas.json
  2. Escolhe os melhores temas ainda não usados (histórico de 60 dias em content/historico-temas.json)
     Se o radar não trouxer nada, usa content/temas-reserva.txt (temas "evergreen", um por linha: tema;prefixo)
  3. Para cada horário: gera o vídeo e envia ao YouTube como PRIVADO + publishAt -> o próprio YouTube publica no horário
     (você pode revisar no YouTube Studio antes e cancelar)
  4. Se um tema falhar, tenta o próximo (até 3 tentativas por horário)
  Log: logs/auto-AAAAMMDD.log

Uso:
  python robots/auto_diario.py                    # horários padrão 09:00 e 12:00
  python robots/auto_diario.py --horarios 09:00,12:00,18:00
  python robots/auto_diario.py --simular          # só mostra o que faria (não gera nem publica)
  python robots/auto_diario.py --formato shorts   # longo (padrão) | shorts | misto (1º horário longo, 2º Short...)
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pasta_video  # noqa: E402  (pastas temporárias por vídeo + limpeza forçada)
try:
    import shorts_regras  # noqa: E402  (histórico único: grava sem duplicar)
except Exception:
    shorts_regras = None
PY_EXE = sys.executable.replace("pythonw.exe", "python.exe")       # filhos com console (logs) e mesmas bibliotecas

# Força UTF-8 na saída do console do Windows (evita erro de charmap em emojis e acentos)
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
HIST = CONTENT / "historico-temas.json"
RESERVA = CONTENT / "temas-reserva.txt"
ULTIMO = CONTENT / "ultimo-upload.json"
LOGS = ROOT / "logs"
FUSO = dt.timezone(dt.timedelta(hours=-3))      # America/Sao_Paulo (sem horário de verão)

RESERVA_PADRAO = """# Temas de reserva (um por linha: tema;prefixo). Usados quando o radar não trouxer nada bom.
Santos Dumont;A história de
Café;A história do
Coca-Cola;A história da
Pirâmides de Gizé;O que são as
Titanic;A história do
Internet;A história da
Leonardo da Vinci;Quem foi
Buraco negro;O que é um
"""


def chave(s: str) -> str:
    s = "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "", s)


class Log:
    def __init__(self):
        LOGS.mkdir(exist_ok=True)
        self.f = open(LOGS / f"auto-{dt.datetime.now(FUSO):%Y%m%d}.log", "a", encoding="utf-8")

    def __call__(self, msg: str):
        linha = f"[{dt.datetime.now(FUSO):%H:%M:%S}] {msg}"
        print(linha, flush=True)
        self.f.write(linha + "\n")
        self.f.flush()


def carregar_historico() -> list[dict]:
    try:
        return json.loads(HIST.read_text(encoding="utf-8"))
    except Exception:
        return []


def ja_usado(tema: str, hist: list[dict], dias: int = 60) -> bool:
    limite = dt.datetime.now(FUSO) - dt.timedelta(days=dias)
    k = chave(tema)
    for h in hist:
        try:
            dt_str = h.get("publicadoEm") or h.get("data")
            if not dt_str:
                continue
            quando = dt.datetime.fromisoformat(dt_str)
            if quando.tzinfo is None:
                quando = quando.replace(tzinfo=FUSO)
        except Exception:
            continue
        if (h.get("chave") == k or chave(h.get("tema", "")) == k) and quando >= limite:
            return True
    return False


def dia_base(dia: str) -> dt.date:
    hoje = dt.datetime.now(FUSO).date()
    if dia in ("", "hoje"):
        return hoje
    if dia == "amanha":
        return hoje + dt.timedelta(days=1)
    return dt.date.fromisoformat(dia)                   # AAAA-MM-DD


def horario_publicacao(hhmm: str, dia: str = "hoje") -> dt.datetime:
    """Dia escolhido no horário pedido; se já passou (ou faltam < 15 min), publica 20 min depois de agora."""
    h, m = map(int, hhmm.split(":"))
    agora = dt.datetime.now(FUSO)
    d = dia_base(dia)
    alvo = dt.datetime(d.year, d.month, d.day, h, m, tzinfo=FUSO)
    if alvo < agora + dt.timedelta(minutes=15):
        alvo = agora + dt.timedelta(minutes=20)
    return alvo


def candidatos(log: Log) -> list[dict]:
    lista = []
    try:
        subprocess.run([sys.executable, str(ROOT / "robots" / "radar_temas.py"), "--top", "15"], cwd=ROOT,
                       check=False, timeout=600, env={**os.environ, "PYTHONUTF8": "1"})
        dados = json.loads((CONTENT / "radar-temas.json").read_text(encoding="utf-8"))
        try:
            gerado = dt.datetime.fromisoformat(dados.get("gerado_em_iso", ""))
            if dt.datetime.now(gerado.tzinfo) - gerado > dt.timedelta(hours=12):
                log(f"Radar desatualizado (de {gerado:%d/%m %H:%M}, sem internet?) - usando só a reserva")
                dados = {"sugestoes": []}
        except Exception:
            pass
        try:
            import radar_temas as rt                      # mesmos filtros do radar (arquivo pode ser de versão antiga)
            ok = lambda s: not rt.bloqueado(s["tema"], s.get("resumo", "")) and not (
                s.get("fontes") == ["wiki"] and s.get("categoria") == "geral")
            limpa_m = lambda m: m if rt.em_portugues(m) else ""
        except Exception:
            ok, limpa_m = (lambda s: True), (lambda m: m)
        lista += [{"tema": s["tema"], "prefixo": s["prefixo"], "origem": "radar", "pergunta": s.get("pergunta", ""),
                   "manchete": limpa_m(s.get("manchete", ""))} for s in dados.get("sugestoes", []) if ok(s)]
    except Exception as err:
        log(f"Radar indisponível: {err}")
    ign_keys = set()
    try:
        ign = json.loads((CONTENT / "temas-ignorados.json").read_text(encoding="utf-8"))
        ign_keys = {chave(x) for x in ign}
    except Exception:
        pass

    if not RESERVA.exists():
        RESERVA.write_text(RESERVA_PADRAO, encoding="utf-8")
    for linha in RESERVA.read_text(encoding="utf-8").splitlines():
        if linha.strip() and not linha.startswith("#") and ";" in linha:
            tema, prefixo = [p.strip() for p in linha.split(";", 1)]
            if chave(tema) not in ign_keys:
                lista.append({"tema": tema, "prefixo": prefixo, "origem": "reserva"})
    return lista


def gerar_e_agendar(item: dict, quando: dt.datetime, log: Log, formato: str = "longo") -> dict | None:
    ULTIMO.unlink(missing_ok=True)
    env = {**os.environ, "YOUTUBE_PUBLISH_AT": quando.isoformat(), "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8",
           "VIRAL_PERGUNTA": item.get("pergunta", ""), "VIRAL_MANCHETE": item.get("manchete", ""),
           "VIDEO_MAKER_PYTHON": PY_EXE, "YOUTUBE_NAO_INTERATIVO": "1", "SHORTS_ORIGEM": item.get("origem", "radar")}
    if formato == "shorts":
        cmd = [PY_EXE, str(ROOT / "robots" / "shorts_maker.py"), "--term", item["tema"], "--privacy", "private",
               "--publish-at", quando.isoformat()]
        log(f"Gerando SHORT: {item['tema']} (publica {quando:%d/%m %H:%M})")
    else:
        cmd = ["node", "index.js", "--term", item["tema"], "--prefix", item["prefixo"], "--lang", "pt", "--tts", "auto"]
        log(f"Gerando: {item['prefixo']} {item['tema']} (publica {quando:%d/%m %H:%M})")
    if item.get("pergunta"):
        log(f"  Pergunta do vídeo: {item['pergunta']}")
    with open(LOGS / f"video-{dt.datetime.now(FUSO):%Y%m%d-%H%M%S}.log", "w", encoding="utf-8") as saida:
        try:
            # 2h30: um vídeo longo + envio levava ~45-55 min e o limite antigo de 60 min cortava no fim
            r = subprocess.run(cmd, cwd=ROOT, env=env, stdout=saida, stderr=subprocess.STDOUT, timeout=9000)
        except subprocess.TimeoutExpired:
            log("  falhou: passou de 2h30 gerando (travado) - veja logs/video-*.log")
            return None
    if r.returncode != 0:
        log(f"  falhou na geração (código {r.returncode}) - veja logs/video-*.log")
        return None
    if not ULTIMO.exists():
        log("  vídeo gerado, mas o upload não confirmou (sem content/ultimo-upload.json)")
        return None
    info = json.loads(ULTIMO.read_text(encoding="utf-8"))
    log(f"  OK: {info['url']} agendado para {quando:%d/%m %H:%M}")
    try:
        pasta = pasta_video.criar(item["tema"])
        pasta_video.publicado(pasta, quando.isoformat(), info["url"], info.get("videoId"))
        log(f"  Pasta do vídeo: {pasta} (a mídia é liberada na próxima limpeza; metadados ficam)")
    except Exception as err:
        log(f"  Aviso: não consegui criar a pasta do vídeo ({err})")
    return info


def main():
    try:
        if os.name == "nt":
            import ctypes
            ctypes.windll.kernel32.SetConsoleOutputCP(65001)
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--horarios", default="09:00,12:00")
    ap.add_argument("--simular", action="store_true")
    ap.add_argument("--dia", default="hoje", help="hoje | amanha | AAAA-MM-DD (dia em que os vídeos ficam públicos)")
    ap.add_argument("--formato", default="longo", choices=["longo", "shorts", "misto"],
                    help="longo = documentário 12+ min | shorts = 60+ s | misto = alterna (longo, short, ...)")
    args = ap.parse_args()
    log = Log()
    log(f"=== Automação iniciada (dia {args.dia}, horários {args.horarios}, formato {args.formato}) ===")
    log(f"Limpeza: {pasta_video.limpar(mostrar=False)} pasta(s) vencida(s) apagada(s)")

    hist = carregar_historico()
    fila = [c for c in candidatos(log) if not ja_usado(c["tema"], hist)]
    vistos, fila_unica = set(), []
    for c in fila:
        if chave(c["tema"]) not in vistos:
            vistos.add(chave(c["tema"]))
            fila_unica.append(c)
    log(f"{len(fila_unica)} temas disponíveis (já descontando os usados nos últimos 60 dias)")

    publicados, ultimo_horario = 0, None
    for n_slot, hhmm in enumerate([h.strip() for h in args.horarios.split(",") if h.strip()]):
        formato = args.formato if args.formato != "misto" else ("longo" if n_slot % 2 == 0 else "shorts")
        quando = horario_publicacao(hhmm, args.dia)
        if ultimo_horario and quando < ultimo_horario + dt.timedelta(hours=1):
            quando = ultimo_horario + dt.timedelta(hours=1)     # nunca dois vídeos no mesmo horário
        ultimo_horario = quando
        for _ in range(3):
            if not fila_unica:
                log("Sem temas disponíveis! Adicione temas em content/temas-reserva.txt")
                break
            item = fila_unica.pop(0)
            if args.simular:
                log(f"[simulação] {hhmm}: [{formato}] {item['prefixo']} {item['tema']} ({item['origem']}) -> {quando:%d/%m %H:%M}")
                if item.get("pergunta"):
                    log(f"             ❓ {item['pergunta']}")
                if item.get("manchete"):
                    log(f"             📰 {item['manchete']}")
                break
            info = gerar_e_agendar(item, quando, log, formato)
            if info:
                tipo = "shorts" if formato == "shorts" else "longo"
                if shorts_regras:                       # grava sem duplicar (o Short já se registra sozinho)
                    shorts_regras.registrar_publicacao(item["tema"], {**info, "publishAt": quando.isoformat()}, tipo=tipo,
                                                       origem=item["origem"], prefixo=item["prefixo"],
                                                       titulo=info.get("title", ""))
                    hist = carregar_historico()
                else:
                    hist.append({"data": dt.datetime.now(FUSO).isoformat(), "tema": item["tema"], "chave": chave(item["tema"]),
                                 "origem": item["origem"], "tipo": tipo, "videoId": info["videoId"],
                                 "publishAt": quando.isoformat()})
                    HIST.write_text(json.dumps(hist, ensure_ascii=False, indent=2), encoding="utf-8")
                publicados += 1
                break
    pasta_video.limpar(mostrar=False)
    log(f"=== Fim: {publicados} vídeo(s) agendado(s) ===")
    sys.exit(0 if (publicados or args.simular) else 1)


if __name__ == "__main__":
    main()
