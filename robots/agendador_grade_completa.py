#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==============================================================================
   ORQUESTRADOR MULTI-CANAL DE PROGRAMAÇÃO EM MASSA (SHORTS 2x/DIA ATÉ 10/12)
==============================================================================
Modos de operação:
  1. --dry-run       : Constrói/atualiza a grade JSON persistente e lista todos os slots
  2. --somente-gerar : Renderiza localmente os Shorts pendentes (sem consumir cota da API)
  3. --publicar-fila : Faz upload agendado dos Shorts já gerados via YouTube API v3
  4. Padrão (sem flag): Checa cota, gera e agenda diretamente um a um
==============================================================================
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from datetime import datetime, timedelta
from pathlib import Path

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ROOT_DIR = Path(__file__).resolve().parent.parent
CONTENT_DIR = ROOT_DIR / "content"
VIDEOS_DIR = ROOT_DIR / "videos"
LOCK_FILE = CONTENT_DIR / ".agendador_grade.lock"

# Ordem oficial dos 5 canais ativos
CANAIS_ORDEM = [
    "jhonatansatiro1",
    "jhonatan-diaadia",
    "spot-the-glitch",
    "constelacao-sistemica-terapia",
    "drama-shorts-play",
]

# Canais bloqueados da automação em massa padrão (curadoria manual)
CANAIS_BLOQUEADOS = {"drama-shorts-play"}

# Horários em BRT (-03:00), por canal — TABELA DE FALLBACK.
# A fonte dos horários/dias (decisão 2026-12-05, auditoria item 5) é o
# aprendizado: content/aprendizado-canais.json, gerado pelo agente de
# métricas a partir do YouTube Analytics. horarios_canal()/dias_canal()
# leem esse JSON e só usam esta tabela quando ele não tem dados para o
# canal (arquivo ausente, canal sem métricas, lista vazia). Ligação
# implementada em 2026-12-05. Nenhum valor desta tabela foi mudado.
# Estado real do aprendizado: "melhores_dias_semana" é dado real do
# Analytics (dias com mais views na série diária); "horarios_sugeridos"
# hoje só espelha o campo "horarios" de content/canais.json — e vem vazio
# porque aquele campo é string ("09:00,18:00") e o gerador
# (robots/aprendizado_roteiro.py:_horarios_canal) só aceita lista/dict.
# A normalização aqui aceita string/lista/dict, então os horários passam
# a valer assim que o JSON for regenerado com horários.
# Justificativa original da tabela (escolhas fixas por nicho/ritmo):
#   - jhonatansatiro1 (mistério/enigma, ritmo frenético): 09:00 e 18:00, 2/dia.
#   - jhonatan-diaadia (vlog/rotina): 19:30, pós-trabalho, 1/dia.
#   - spot-the-glitch (mercado US, en-US): 14:00 e 20:00 BRT = 12:00 e 18:00
#     na costa leste dos EUA (ET, UTC-5 no inverno), 2/dia.
#   - constelacao-sistemica-terapia (tom acolhedor, ritmo suave): 08:30, manhã, 1/dia.
#   - drama-shorts-play (novela, consumo noturno): 21:00, 1/dia.
# DIVERGÊNCIA CONHECIDA: content/canais.json tem um campo "horarios" em só 3
# canais (jhonatansatiro1 "09:00,18:00" — igual; constelacao "09:00,12:00";
# drama "12:00,18:00,21:00") e esse campo NÃO é lido por este agendador —
# a cadência da grade é esta tabela ou o aprendizado, quando houver.
# jhonatan-diaadia e spot-the-glitch não têm "horarios" no JSON.
HORARIOS_POR_CANAL = {
    "jhonatansatiro1": ["09:00:00", "18:00:00"],
    "jhonatan-diaadia": ["19:30:00"],
    "spot-the-glitch": ["14:00:00", "20:00:00"],
    "constelacao-sistemica-terapia": ["08:30:00"],
    "drama-shorts-play": ["21:00:00"],
}


# Leitura do aprendizado (Analytics) — este agendador só o CONSOME, nunca
# o escreve. O arquivo é gerado pelo agente de métricas
# (robots/aprendizado_roteiro.py -> content/aprendizado-canais.json).
APRENDIZADO_PATH = CONTENT_DIR / "aprendizado-canais.json"

# Nomes de dias (pt-BR, sem acento) -> weekday() (0=segunda..6=domingo).
_DIAS_PT = {
    "segunda": 0, "seg": 0,
    "terca": 1, "ter": 1,
    "quarta": 2, "qua": 2,
    "quinta": 3, "qui": 3,
    "sexta": 4, "sex": 4,
    "sabado": 5, "sab": 5,
    "domingo": 6, "dom": 6,
}


def _sem_acento(texto: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFKD", str(texto or ""))
        if not unicodedata.combining(c)
    ).lower().strip()


def _carregar_aprendizado(caminho: Path | None = None) -> dict:
    """Canais do aprendizado (best-effort): {} se o arquivo não existir,
    estiver inválido ou fora do formato esperado. Nunca levanta exceção —
    a ausência do aprendizado só desliga a fonte Analytics (fallback)."""
    caminho = caminho or APRENDIZADO_PATH
    try:
        dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
    except Exception:
        return {}
    if not isinstance(dados, dict):
        return {}
    canais = dados.get("canais")
    return canais if isinstance(canais, dict) else {}


def _horarios_de_aprendizado(entrada: dict | None) -> list[str]:
    """Horários do aprendizado de UM canal, normalizados (ou [] sem dados)."""
    if not isinstance(entrada, dict):
        return []
    return _normalizar_horarios(entrada.get("horarios_sugeridos"))


def _normalizar_horarios(valores) -> list[str]:
    """Normaliza horários do aprendizado para "HH:MM:SS" (ordenados, únicos).

    Aceita string ("09:00", "09:00:00" ou "09:00,18:00"), lista e dict
    (valores string/lista). Valores fora de 00:00–23:59 são descartados.
    """
    brutos: list[str] = []
    if isinstance(valores, str):
        brutos = valores.replace(";", ",").split(",")
    elif isinstance(valores, list):
        brutos = [str(v) for v in valores]
    elif isinstance(valores, dict):
        for v in valores.values():
            if isinstance(v, list):
                brutos.extend(str(x) for x in v)
            else:
                brutos.append(str(v))
    normalizados: set[str] = set()
    for bruto in brutos:
        texto = str(bruto).strip()
        if not texto:
            continue
        partes = texto.split(":")
        try:
            h = int(partes[0])
            m = int(partes[1]) if len(partes) > 1 else 0
            s = int(partes[2]) if len(partes) > 2 else 0
        except ValueError:
            continue
        if 0 <= h <= 23 and 0 <= m <= 59 and 0 <= s <= 59:
            normalizados.add(f"{h:02d}:{m:02d}:{s:02d}")
    return sorted(normalizados)


def _dias_para_weekdays(nomes) -> set[int] | None:
    """Nomes de dias (pt-BR) -> set de weekday() (0=segunda..6=domingo).

    Retorna None quando não há nenhum dia válido (sem dados no aprendizado):
    o chamador usa todos os dias (comportamento atual).
    """
    if not isinstance(nomes, list):
        return None
    dias: set[int] = set()
    for nome in nomes:
        chave = _sem_acento(nome)
        if chave in _DIAS_PT:
            dias.add(_DIAS_PT[chave])
    return dias or None


def horarios_canal(canal_id: str, caminho_aprendizado: Path | None = None) -> list[str]:
    """Horários de publicação (BRT) de um canal.

    Fonte 1 (decisão 2026-12-05): o aprendizado — "horarios_sugeridos" de
    content/aprendizado-canais.json, quando existir e tiver valores válidos.
    Fonte 2 (fallback): a tabela HORARIOS_POR_CANAL abaixo (valores intactos).
    Fallback "12:00:00" para canal desconhecido — é arbitrário e está
    documentado como tal; prefira cadastrar o canal na tabela com justificativa.
    """
    aprendizado = _carregar_aprendizado(caminho_aprendizado)
    do_aprendizado = _horarios_de_aprendizado(aprendizado.get(canal_id))
    if do_aprendizado:
        return do_aprendizado
    return list(HORARIOS_POR_CANAL.get(canal_id, ["12:00:00"]))


def dias_canal(canal_id: str, caminho_aprendizado: Path | None = None) -> set[int] | None:
    """Dias da semana (weekday(): 0=segunda..6=domingo) em que o canal publica.

    Fonte: "melhores_dias_semana" do aprendizado (dado real do Analytics).
    Retorna None quando o JSON não tem dias para o canal — o chamador usa
    todos os dias (comportamento atual).
    """
    aprendizado = _carregar_aprendizado(caminho_aprendizado)
    entrada = aprendizado.get(canal_id)
    if isinstance(entrada, dict):
        return _dias_para_weekdays(entrada.get("melhores_dias_semana"))
    return None

# Já agendados anteriormente (evita duplicação no mesmo slot)
SLOTS_PRE_AGENDADOS = {
    "jhonatansatiro1": {
        "2026-11-27T18:15:00-03:00": {
            "video_id": "3pZ_zdJc4_A",
            "tema": "O Teste Visual do Projeto Stargate: Encontre o Número 7 Invertido em 5 Segundos",
            "title": "Teste do Projeto Stargate da CIA Reprova 99% em 5 Segundos! 😱 #shorts",
            "video_path": str(VIDEOS_DIR / "jhonatansatiro1" / "stargate-teste-amanha-27-11" / "shorts" / "parte_1" / "shorts.mp4"),
        }
    }
}

# Rotação estrita de 26 enigmas visuais 100% únicos e distintos (sem repetição de arquétipo em sequência)
# NOTA: O canal JÁ possui publicado publicamente um Radar Tático (mXt9iurBFL4) e um Teste 7 Stargate (3pZ_zdJc4_A).
# O roster elimina qualquer radar ou repetição nos primeiros dias e distribui testes inovadores e únicos:
ENIGMAS_ROSTER_JHONATANSATIRO1 = [
    # 28/11 (09:00 e 18:00)
    {"tipo": "grade_relogios", "dif": "dificil", "tema": "O Teste Visual de QI que Apenas 1% Passa em 5 Segundos (O Erro no Relógio)"},
    {"tipo": "codigo_cripto", "dif": "extremo", "tema": "A Patente Secreta de Criptografia Confiscada em 1943: Decifre o Código em 5s"},
    # 29/11 (09:00 e 18:00) - SUBSTITUÍDO RADAR por TESTE DE ILUSÃO ÓPTICA ESPACIAL
    {"tipo": "ilusao_linhas", "dif": "dificil", "tema": "Teste Óptico da Força Aérea: Qual Feixe de Laser Não É Paralelo em 5s"},
    {"tipo": "cadeados_biometria", "dif": "dificil", "tema": "O Lacre Militar do Bunker: Ache o Cadeado Aberto na Matriz em 5s"},
    # 30/11 (09:00 e 18:00)
    {"tipo": "cameras_cctv", "dif": "dificil", "tema": "Câmeras de Segurança da Área 51: Qual Monitor Tem a Anomalia em 5 Segundos"},
    {"tipo": "dossie_erro_logico", "dif": "extremo", "tema": "Dossiê Desclassificado da CIA: Ache a Data Impossível no Documento em 5s"},
    # 01/12 (09:00 e 18:00)
    {"tipo": "portas_bunker", "dif": "normal", "tema": "Desafio Cognitivo de Fuga: Qual Porta do Bunker É a Saída Segura em 5s"},
    {"tipo": "relogio_reflexo", "dif": "dificil", "tema": "O Mistério do Espelho Forense: Encontre o Ponteiro Incompatível no Reflexo"},
    # 02/12 (09:00 e 18:00)
    {"tipo": "ilusao_linhas", "dif": "extremo", "tema": "A Ilusão de Ótica que Engana Pilotos: Qual Linha É Curva em 5 Segundos"},
    {"tipo": "matriz_confusao", "dif": "extremo", "tema": "Teste de Foco Extremo: Encontre o Caractere Intruso na Matriz em 5s"},
    # 03/12 (09:00 e 18:00)
    {"tipo": "grade_relogios", "dif": "extremo", "tema": "Desafio dos Relógios Sincronizados da Marinha: Qual Está Fora de Fase em 5s"},
    {"tipo": "codigo_cripto", "dif": "impossivel", "tema": "O Código Indecifrável de Langley: Descubra o Hexadecimal Falso em 5s"},
    # 04/12 (09:00 e 18:00)
    {"tipo": "portas_bunker", "dif": "extremo", "tema": "Quarentena Subterrânea: Qual Válvula de Pressão Está Desregulada em 5s"},
    {"tipo": "cadeados_biometria", "dif": "extremo", "tema": "Teste Biométrico da CIA: Ache o Sensor Invadido na Grade em 5 Segundos"},
    # 05/12 (09:00 e 18:00)
    {"tipo": "cameras_cctv", "dif": "extremo", "tema": "Monitoramento CCTV de Alta Resolução: Encontre a Sombra Invertida em 5s"},
    {"tipo": "dossie_erro_logico", "dif": "impossivel", "tema": "Planilha Confidencial do Pentágono: O Erro de Cálculo que Revelou o Esquema"},
    # 06/12 (09:00 e 18:00)
    {"tipo": "relogio_reflexo", "dif": "extremo", "tema": "Ilusão Temporal Óptica: Descubra Qual Mostrador Quebra a Simetria em 5s"},
    {"tipo": "matriz_confusao", "dif": "impossivel", "tema": "Teste de Atenção Extrema: Encontre o Símbolo Invertido em 5 Segundos"},
    # 07/12 (09:00 e 18:00)
    {"tipo": "grade_relogios", "dif": "impossivel", "tema": "O Relógio Atômico Sabotado: Qual Fuso Horário Está Atrasado em 5 Segundos"},
    {"tipo": "codigo_cripto", "dif": "extremo", "tema": "Criptoanálise da Guerra Fria: Ache a Sequência Alfanumérica Intruso em 5s"},
    # 08/12 (09:00 e 18:00)
    {"tipo": "cadeados_biometria", "dif": "impossivel", "tema": "Cofre Militar Nível 5: Descubra o Fecho com Pino Desalinhado em 5s"},
    {"tipo": "cameras_cctv", "dif": "impossivel", "tema": "Vigilância Urbana em Tempo Real: Encontre o Frame Congelado na Grade em 5s"},
    # 09/12 (09:00 e 18:00)
    {"tipo": "dossie_erro_logico", "dif": "impossivel", "tema": "Arquivo Final do Projeto MKUltra: O Carimbo que Entrega a Falsificação"},
    {"tipo": "portas_bunker", "dif": "dificil", "tema": "Bunker de Testes Químicos: Qual Câmara de Descontaminação Está Ativa em 5s"},
    # 10/12 (09:00 e 18:00)
    {"tipo": "relogio_reflexo", "dif": "impossivel", "tema": "Enigma de Simetria Forense: Ache o Reflexo Desalinhado no Vidro Blindado em 5s"},
    {"tipo": "matriz_confusao", "dif": "impossivel", "tema": "Desafio do Cérebro Rápido: Encontre o Caractere Falso na Tabela Confidencial em 5s"},
]

# 28 temas virais únicos e 100% seguros para jhonatansatiro1 (27/11 a 10/12 — 2/dia)
TEMAS_CANAL = {
    "jhonatansatiro1": [item["tema"] for item in ENIGMAS_ROSTER_JHONATANSATIRO1],
    "jhonatan-diaadia": [
        "Bastidores Reais da Minha Rotina Criando Canais com Inteligência Artificial",
        "O Que Aprendi Analisando Retenção nos Primeiros 3 Segundos de Shorts",
        "Como Organizo Meu Fluxo Diário de Roteiro, Áudio e Edição Automática",
        "Erros Que Me Fizeram Perder Views no Começo e Como Corrigi Cada Um",
        "Um Dia Testando Novas Ideias e Otimizando Scripts para Escalar no YouTube",
    ],
    "spot-the-glitch": [
        "Stop Scrolling Only 1 Percent Spot What Is Wrong Here in 5 Seconds",
        "The Declassified CIA Visual Matrix Test 99 Percent Fail Under Pressure",
        "Spot the Hidden Inverted Symbol Before the 5 Second Timer Ends",
        "Why This 1978 Stargate Coordinate Sheet Confuses the Human Brain",
        "Find the Impossible Shadow Detail in This Photo in 5 Seconds",
        "This Optical Illusion Proves Your Brain Auto Corrects Reality",
    ],
    "constelacao-sistemica-terapia": [
        "As 3 Leis do Amor de Bert Hellinger na Vida Prática",
        "Lealdades Familiares Invisíveis: Por Que Repetimos Padrões",
        "Como a Relação com a Mãe Influencia o Sucesso Profissional",
        "Emaranhamentos e Dificuldade nos Relacionamentos Amorosos",
        "A Criança Interior Ferida: Como Reconhecer e Acolher",
        "O Peso de Carregar Dores Que Não São Suas na Família",
        "Hierarquia Familiar: O Que Acontece Quando os Filhos Invertem Papéis",
        "Frases de Solução Sistêmica Para Desatar Nós Emocionais",
        "Prosperidade e Dinheiro Sob a Visão da Terapia Sistêmica",
        "Como Estabelecer Limites Saudáveis Sem Culpa na Família",
        "O Perdão Sistêmico: Como Deixar o Passado Onde Ele Pertence",
    ],
    "drama-shorts-play": [
        "Mininovela Episódio 1: O Testamento Que Dividiu a Família",
        "Mininovela Episódio 2: A Mensagem Que Revelou Toda a Traição",
        "Mininovela Episódio 3: O Retorno de Quem Todos Julgavam Culpado",
    ],
}


def _grade_json_path(canal_id: str, data_fim: str) -> Path:
    suf = data_fim.replace("-", "")[-4:]
    return CONTENT_DIR / f"grade-shorts-{canal_id}-{suf}.json"


def _carregar_ou_criar_grade(canal_id: str, data_inicio: str, data_fim: str) -> tuple[Path, dict]:
    gp = _grade_json_path(canal_id, data_fim)
    grade = {"canal_id": canal_id, "data_inicio": data_inicio, "data_fim": data_fim, "slots": []}
    existentes: dict[str, dict] = {}
    if gp.exists():
        try:
            grade_lida = json.loads(gp.read_text(encoding="utf-8"))
            # BUG CORRIGIDO (auditoria frente D, 2026-12-05): reconstruir a grade
            # com outro --inicio/--fim duplicava temas (o índice de temas
            # recomeçava do zero) e derrubava slots fora da grade de horários
            # (ex.: o pré-agendado 2026-11-27T18:15). Uma vez criada, a grade
            # mantém o intervalo gravado; o CLI só cria o intervalo inicial.
            if str(grade_lida.get("data_inicio") or "").strip():
                data_inicio = str(grade_lida["data_inicio"])
                grade["data_inicio"] = data_inicio
            if str(grade_lida.get("data_fim") or "").strip():
                data_fim = str(grade_lida["data_fim"])
                grade["data_fim"] = data_fim
            for s in grade_lida.get("slots", []):
                existentes[str(s.get("publish_at") or "")] = s
        except Exception:
            pass

    horarios = horarios_canal(canal_id)
    dias_validos = dias_canal(canal_id)
    entrada_apr = _carregar_aprendizado().get(canal_id)
    temas = list(TEMAS_CANAL.get(canal_id, []))
    pre = SLOTS_PRE_AGENDADOS.get(canal_id, {})

    dt_cur = datetime.strptime(data_inicio, "%Y-%m-%d")
    dt_end = datetime.strptime(data_fim, "%Y-%m-%d")
    novos_slots = []
    # Dias do aprendizado só valem se houver ao menos um dia do intervalo
    # entre eles; senão a grade ficaria vazia e vale o comportamento atual
    # (todos os dias).
    if dias_validos:
        _d = dt_cur
        while _d <= dt_end and _d.weekday() not in dias_validos:
            _d += timedelta(days=1)
        if _d > dt_end:
            dias_validos = None
    grade["fonte_horarios"] = (
        "aprendizado" if _horarios_de_aprendizado(entrada_apr) else "tabela"
    )
    grade["horarios_usados"] = list(horarios)
    grade["fonte_dias"] = "aprendizado" if dias_validos else "todos"
    grade["melhores_dias_semana"] = (
        list(entrada_apr.get("melhores_dias_semana"))
        if isinstance(entrada_apr, dict)
        and isinstance(entrada_apr.get("melhores_dias_semana"), list)
        and entrada_apr.get("melhores_dias_semana")
        and dias_validos
        else None
    )
    idx_tema = 0

    while dt_cur <= dt_end:
        ds = dt_cur.strftime("%Y-%m-%d")
        # Fora dos melhores dias do aprendizado, o dia não gera slots novos
        # (os pré-agendados abaixo seguem preservados). Sem dias no
        # aprendizado, todos os dias geram slots (comportamento atual).
        gerar_hoje = dias_validos is None or dt_cur.weekday() in dias_validos
        for h in (horarios if gerar_hoje else []):
            pub_at = f"{ds}T{h}-03:00"
            if pub_at in pre:
                p_info = pre[pub_at]
                novos_slots.append({
                    "slot": f"{ds}_{h[:5].replace(':', '')}",
                    "data": ds,
                    "hora_brt": h[:5],
                    "publish_at": pub_at,
                    "tema": p_info["tema"],
                    "title": p_info.get("title", p_info["tema"]),
                    "status": "agendado",
                    "video_id": p_info["video_id"],
                    "video_path": p_info["video_path"],
                })
                continue

            if pub_at in existentes:
                novos_slots.append(existentes[pub_at])
                idx_tema += 1
            else:
                tema = temas[idx_tema % len(temas)] if temas else f"Mistério {ds} {h[:5]}"
                enigma_meta = {}
                if canal_id == "jhonatansatiro1":
                    enigma_meta = ENIGMAS_ROSTER_JHONATANSATIRO1[idx_tema % len(ENIGMAS_ROSTER_JHONATANSATIRO1)]
                idx_tema += 1
                novos_slots.append({
                    "slot": f"{ds}_{h[:5].replace(':', '')}",
                    "data": ds,
                    "hora_brt": h[:5],
                    "publish_at": pub_at,
                    "tema": tema,
                    "enigma_tipo": enigma_meta.get("tipo", ""),
                    "enigma_dif": enigma_meta.get("dif", ""),
                    "title": "",
                    "status": "pendente",
                    "video_id": "",
                    "video_path": "",
                })
        # Pré-agendados fora da grade de horários (ex.: 2026-11-27T18:15):
        # o `if pub_at in pre` acima nunca os alcançava, porque pub_at só
        # assume os horários da tabela. Sem isto, o registro era código morto
        # e o slot sumia a cada reconstrução da grade.
        _emitidos = {str(s.get("publish_at") or "") for s in novos_slots}
        for pub_at_pre in sorted(pre):
            if not pub_at_pre.startswith(ds) or pub_at_pre in _emitidos:
                continue
            p_info = pre[pub_at_pre]
            _h_pre = pub_at_pre[11:16] if len(pub_at_pre) >= 16 else ""
            novos_slots.append({
                "slot": f"{ds}_{_h_pre.replace(':', '')}",
                "data": ds,
                "hora_brt": _h_pre,
                "publish_at": pub_at_pre,
                "tema": p_info["tema"],
                "title": p_info.get("title", p_info["tema"]),
                "status": "agendado",
                "video_id": p_info["video_id"],
                "video_path": p_info["video_path"],
            })
        dt_cur += timedelta(days=1)

    grade["slots"] = novos_slots
    grade["atualizado_em"] = datetime.now().isoformat(timespec="seconds")
    gp.parent.mkdir(parents=True, exist_ok=True)
    gp.write_text(json.dumps(grade, indent=2, ensure_ascii=False), encoding="utf-8")
    return gp, grade


def _salvar_grade(gp: Path, grade: dict) -> None:
    grade["atualizado_em"] = datetime.now().isoformat(timespec="seconds")
    gp.write_text(json.dumps(grade, indent=2, ensure_ascii=False), encoding="utf-8")


def _cooldown_path(canal_id: str) -> Path:
    cid = re.sub(r"[^a-zA-Z0-9_-]", "", str(canal_id or "default")) or "default"
    return CONTENT_DIR / f".upload_cooldown_{cid}.json"


def _verificar_cooldown_upload(canal_id: str) -> tuple[bool, str]:
    cp = _cooldown_path(canal_id)
    if not cp.exists():
        return False, ""
    try:
        data = json.loads(cp.read_text(encoding="utf-8"))
        retry_str = str(data.get("retry_after") or "").strip()
        if retry_str:
            retry_dt = datetime.fromisoformat(retry_str)
            if datetime.now() < retry_dt:
                return True, retry_str
        cp.unlink(missing_ok=True)
    except Exception:
        pass
    return False, ""


def _registrar_cooldown_upload(canal_id: str, motivo: str, horas: float = 2.0) -> None:
    cp = _cooldown_path(canal_id)
    now_dt = datetime.now()
    retry_dt = now_dt + timedelta(hours=horas)
    payload = {
        "blocked_at": now_dt.isoformat(timespec="seconds"),
        "retry_after": retry_dt.isoformat(timespec="seconds"),
        "reason": motivo,
    }
    CONTENT_DIR.mkdir(parents=True, exist_ok=True)
    cp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def checar_cota(canal_id: str) -> bool:
    bloqueado, retry_at = _verificar_cooldown_upload(canal_id)
    if bloqueado:
        print(f"> [orquestrador] ⏳ Upload em cooldown para {canal_id} (uploadLimitExceeded). Retomar após {retry_at}.", flush=True)
        return False
    try:
        go_bin = ROOT_DIR / "native_go" / "youtube_fast.exe"
        cmd = [str(go_bin), "checar-cota", canal_id] if go_bin.exists() else ["node", str(ROOT_DIR / "robots" / "checar_cota_canal.js"), canal_id]
        res = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=15,
            cwd=str(ROOT_DIR),
            creationflags=(subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0),
        )
        data = json.loads(res.stdout.strip())
        return bool(data.get("disponivel"))
    except Exception as e:
        print(f"> [orquestrador] Erro ao checar cota para {canal_id}: {e}")
        return False


def _gerar_short_slot(canal_id: str, slot: dict) -> tuple[bool, str]:
    out_dir = VIDEOS_DIR / canal_id / "grade_2711_1012" / slot["slot"]
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        sys.executable, "-u", "-m", "robots.shorts_maker",
        "--channel", canal_id,
        "--term", slot["tema"],
        "--forcar",
        "--no-publish",
        "--privacy", "public",
        "--min-duration", "75",
        "--max-duration", "120",
        "--nota-minima", "95",
        "--output-dir", str(out_dir),
    ]
    if canal_id == "jhonatansatiro1":
        cmd.append("--usar-avatar")
        if slot.get("enigma_tipo"):
            cmd.extend(["--enigma-tipo", slot["enigma_tipo"]])
        if slot.get("enigma_dif"):
            cmd.extend(["--enigma-dif", slot["enigma_dif"]])
    else:
        cmd.append("--sem-avatar")

    print("\n=======================================================", flush=True)
    print(f"🎬 GERANDO SHORT: {canal_id} | {slot['publish_at']}", flush=True)
    print(f"   Tema: '{slot['tema']}'", flush=True)
    print("=======================================================", flush=True)

    titulo_det = slot["tema"]
    try:
        proc = subprocess.Popen(
            cmd,
            cwd=str(ROOT_DIR),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            creationflags=(subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0),
        )
        if proc.stdout:
            for line in proc.stdout:
                ls = line.strip()
                if ls:
                    print(ls, flush=True)
                    if ls.startswith("> [shorts-maker] Título:"):
                        titulo_det = ls.split("Título:", 1)[-1].strip() or titulo_det
        proc.wait(timeout=600)
        mp4 = out_dir / "shorts.mp4"
        if proc.returncode == 0 and mp4.exists() and mp4.stat().st_size > 200_000:
            slot["video_path"] = str(mp4)
            slot["title"] = titulo_det
            qg_p = out_dir / "avaliacao_qualidade.json"
            if qg_p.exists():
                try:
                    qg_d = json.loads(qg_p.read_text(encoding="utf-8"))
                    slot["nota_qg"] = qg_d.get("nota_total")
                except Exception:
                    pass
            return True, str(mp4)
        return False, ""
    except subprocess.TimeoutExpired:
        proc.kill()
        print(f"> [orquestrador] ❌ Timeout ao gerar {slot['slot']}", flush=True)
        return False, ""
    except Exception as e:
        print(f"> [orquestrador] ❌ Erro ao gerar {slot['slot']}: {e}", flush=True)
        return False, ""


def _handle_canal(canal_id: str) -> str:
    """Handle (@...) do canal lido de content/canais.json.

    Antes, a descrição-padrão de publicação embutia "@jhonatansatiro1" para
    TODOS os canais. O fallback é "@<canal_id>" quando o JSON não traz handle.
    """
    try:
        reg = json.loads((CONTENT_DIR / "canais.json").read_text(encoding="utf-8"))
        ch = (reg.get("canais") or {}).get(canal_id) or {}
        h = str(ch.get("handle") or "").strip()
        if h:
            return h if h.startswith("@") else f"@{h}"
    except Exception:
        pass
    return f"@{canal_id}"


def _publicar_slot_agendado(canal_id: str, slot: dict) -> tuple[str, str]:
    mp4 = Path(str(slot.get("video_path") or ""))
    if not mp4.exists() or mp4.stat().st_size < 200_000:
        return "", "sem_arquivo"

    meta_p = mp4.parent / "youtube-metadata.json"
    meta_lida = {}
    if meta_p.exists():
        try:
            meta_lida = json.loads(meta_p.read_text(encoding="utf-8"))
        except Exception:
            meta_lida = {}

    # Playbook §5: título de Short ≤ 50 caracteres e SEM hashtag no título
    # (antes cortava em 92 e ainda acrescentava " #shorts", violando as duas
    # regras; a hashtag fica só na descrição). Corte na fronteira de palavra.
    title = re.sub(r"\s*#[^\s#]+", "", str(meta_lida.get("title") or slot.get("title") or slot["tema"])).replace("#", "").strip()
    title = re.sub(r"\s+", " ", title).strip()
    if len(title) > 50:
        _corte_t = title[:50]
        title = (_corte_t.rsplit(" ", 1)[0] if " " in _corte_t else _corte_t).rstrip(" ,;:-").strip()
    desc = str(meta_lida.get("description") or f"{slot['tema']}\n\n⏱️ Comente SIM ou NÃO!\n🔔 Inscreva-se em {_handle_canal(canal_id)}\n\n#shorts #misterios #curiosidades")
    tags = list(meta_lida.get("tags") or ["shorts", "misterios", "curiosidades", "teste visual", "jhonatan satiro"])

    pub_at_str = str(slot.get("publish_at") or "").strip()
    try:
        dt_pub = datetime.fromisoformat(pub_at_str)
        dt_agora = datetime.now(dt_pub.tzinfo) if dt_pub.tzinfo else datetime.now()
        if dt_pub <= dt_agora + timedelta(minutes=5):
            dt_pub = dt_agora + timedelta(minutes=15)
            pub_at_str = dt_pub.isoformat(timespec="seconds")
            slot["publish_at"] = pub_at_str
            print(f"> [orquestrador] ⏰ Horário do slot ajustado para {pub_at_str} (evita rejeição de publishAt no passado).", flush=True)
    except Exception:
        pass

    payload = {
        "videoPath": str(mp4),
        "title": title,
        "description": desc,
        "tags": tags[:15],
        "categoryId": "24",
        "publishAt": pub_at_str,
        "tokensPath": str(ROOT_DIR / "credentials" / f"youtube-tokens-{canal_id}.json"),
        "credPath": str(ROOT_DIR / "credentials" / "google-youtube.json"),
    }
    tmp_p = CONTENT_DIR / f".tmp_pub_{slot['slot']}.json"
    tmp_p.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    js = """
const fs = require('fs');
const { google } = require('googleapis');
(async () => {
  const p = JSON.parse(fs.readFileSync(process.argv[1], 'utf8'));
  const cred = JSON.parse(fs.readFileSync(p.credPath, 'utf8'));
  const tok = JSON.parse(fs.readFileSync(p.tokensPath, 'utf8'));
  const cfg = cred.installed || cred.web;
  const auth = new google.auth.OAuth2(cfg.client_id, cfg.client_secret, (cfg.redirect_uris || ['http://localhost'])[0]);
  auth.setCredentials(tok);
  const yt = google.youtube({ version: 'v3', auth });
  const res = await yt.videos.insert({
    part: ['snippet', 'status'],
    requestBody: {
      snippet: {
        title: p.title,
        description: p.description,
        tags: p.tags,
        categoryId: p.categoryId,
        defaultLanguage: 'pt-BR',
        defaultAudioLanguage: 'pt-BR'
      },
      status: {
        privacyStatus: 'private',
        publishAt: p.publishAt,
        selfDeclaredMadeForKids: false
      }
    },
    media: { body: fs.createReadStream(p.videoPath) }
  });
  console.log('UPLOAD_OK:' + res.data.id);
})().catch(e => {
  console.error('UPLOAD_ERR:' + e.message);
  process.exit(1);
});
"""
    try:
        res = subprocess.run(
            ["node", "-e", js, str(tmp_p)],
            capture_output=True,
            text=True,
            timeout=120,
            cwd=str(ROOT_DIR),
            creationflags=(subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0),
        )
        out = (res.stdout or "") + "\n" + (res.stderr or "")
        for ln in out.splitlines():
            if ln.startswith("UPLOAD_OK:"):
                _cooldown_path(canal_id).unlink(missing_ok=True)
                return ln.split("UPLOAD_OK:", 1)[1].strip(), "ok"
        if "uploadlimitexceeded" in out.lower() or "exceeded the number of videos they may upload" in out.lower():
            _registrar_cooldown_upload(canal_id, "uploadLimitExceeded", horas=2.0)
            return "", "upload_limit"
        if "quota" in out.lower():
            return "", "quota"
        return "", out.strip()[:240]
    finally:
        tmp_p.unlink(missing_ok=True)


def _limpar_pasta_slot(canal_id: str, slot_name: str) -> None:
    pasta_slot = VIDEOS_DIR / canal_id / "grade_2711_1012" / slot_name
    if pasta_slot.exists():
        shutil.rmtree(pasta_slot, ignore_errors=True)


def _pid_vivo(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        if os.name == "nt":
            out = subprocess.check_output(["tasklist", "/FI", f"PID eq {pid}", "/NH"], stderr=subprocess.DEVNULL, text=True, timeout=5)
            return str(pid) in out
        os.kill(pid, 0)
        return True
    except Exception:
        return False


def _adquirir_lock() -> bool:
    CONTENT_DIR.mkdir(parents=True, exist_ok=True)
    if LOCK_FILE.exists():
        try:
            pid_antigo = int(LOCK_FILE.read_text(encoding="utf-8").strip() or "0")
            if pid_antigo and pid_antigo != os.getpid() and _pid_vivo(pid_antigo):
                print(f"> [orquestrador] ⚠️ Outra instância ativa (PID {pid_antigo}). Abortando.", flush=True)
                return False
        except Exception:
            pass
    try:
        LOCK_FILE.write_text(str(os.getpid()), encoding="utf-8")
    except Exception:
        pass
    return True


def _liberar_lock() -> None:
    try:
        if LOCK_FILE.exists():
            if int(LOCK_FILE.read_text(encoding="utf-8").strip() or "0") == os.getpid():
                LOCK_FILE.unlink(missing_ok=True)
    except Exception:
        pass


def executar_rodada_completa(
    canais_alvo: list[str] | None = None,
    data_inicio: str = "2026-11-27",
    data_fim: str = "2026-12-10",
    limite_por_canal: int = 0,
    dry_run: bool = False,
    somente_gerar: bool = False,
    publicar_fila: bool = False,
):
    if not _adquirir_lock():
        sys.exit(2)

    try:
        from robots.hw_accel import TravaEnergiaWindows
    except ImportError:
        try:
            from hw_accel import TravaEnergiaWindows  # type: ignore
        except ImportError:
            TravaEnergiaWindows = None

    trava_ctx = TravaEnergiaWindows() if TravaEnergiaWindows is not None else None
    if trava_ctx is not None:
        trava_ctx.__enter__()

    try:
        lista_canais = [c for c in (canais_alvo or CANAIS_ORDEM) if c not in CANAIS_BLOQUEADOS]
        print(f"=== GRADE MULTI-CANAL ({data_inicio} até {data_fim}) ===", flush=True)

        total_sucesso = 0
        total_falhas = 0

        for canal in lista_canais:
            gp, grade = _carregar_ou_criar_grade(canal, data_inicio, data_fim)
            slots = grade["slots"]
            pendentes_gerar = [s for s in slots if s["status"] == "pendente"]
            prontos_subir = [s for s in slots if s["status"] == "gerado"]
            ja_agendados = [s for s in slots if s["status"] == "agendado"]

            print(
                f"\n>>> {canal} | Total={len(slots)} | Agendados={len(ja_agendados)} | Gerados={len(prontos_subir)} | Pendentes={len(pendentes_gerar)} ({gp.name})",
                flush=True,
            )

            if dry_run:
                for s in slots:
                    print(f"  [DRY-RUN] {s['publish_at']} | {s['status'].upper():8s} | {s['tema']}", flush=True)
                continue

            if somente_gerar:
                alvos = pendentes_gerar[:limite_por_canal] if limite_por_canal > 0 else pendentes_gerar
                for s in alvos:
                    ok, mp4_p = _gerar_short_slot(canal, s)
                    if ok:
                        s["status"] = "gerado"
                        _salvar_grade(gp, grade)
                        total_sucesso += 1
                        print(f"> ✅ Short gerado e salvo para {s['publish_at']}: {mp4_p}", flush=True)
                    else:
                        total_falhas += 1
                        print(f"> ❌ Falha ao gerar slot {s['publish_at']}", flush=True)
                continue

            if publicar_fila:
                alvos = prontos_subir[:limite_por_canal] if limite_por_canal > 0 else prontos_subir
                for s in alvos:
                    vid, st = _publicar_slot_agendado(canal, s)
                    if vid:
                        s["status"] = "agendado"
                        s["video_id"] = vid
                        _salvar_grade(gp, grade)
                        total_sucesso += 1
                        print(f"> ✅ Agendado na API: {s['publish_at']} -> https://youtube.com/shorts/{vid}", flush=True)
                    else:
                        total_falhas += 1
                        print(f"> ⚠️ Upload interrompido em {s['publish_at']} (motivo={st}). Retome amanhã após 04:00 BRT.", flush=True)
                        if st == "quota":
                            break
                continue

            # Fluxo padrão: gera e agenda direto (respeitando cota e cooldown prévio)
            if not checar_cota(canal):
                print(f"> ⚠️ Cota ou cooldown de upload ativo para {canal}. Aguardando liberação para gerar e publicar imediatamente na sequência.", flush=True)
                continue
            alvos = pendentes_gerar[:limite_por_canal] if limite_por_canal > 0 else pendentes_gerar
            tipos_ja_publicados = {str(x.get("enigma_tipo") or "").strip() for x in ja_agendados if x.get("enigma_tipo")}
            hist_en_p = CONTENT_DIR / f"historico-enigmas-{canal}.json"
            if hist_en_p.exists():
                try:
                    for h_en in json.loads(hist_en_p.read_text(encoding="utf-8")):
                        if h_en.get("enigma_tipo"):
                            tipos_ja_publicados.add(str(h_en["enigma_tipo"]).strip())
                except Exception:
                    pass

            for idx_a, s in enumerate(alvos):
                tipo_slot = str(s.get("enigma_tipo") or "").strip()
                if tipo_slot and tipo_slot in tipos_ja_publicados:
                    print(f"> [orquestrador] 🛡️ BLOQUEIO ANTI-REPETIÇÃO: tipo '{tipo_slot}' já existe publicado/agendado para {canal}. Pulando {s['publish_at']} (crie um arquétipo novo antes de agendar).", flush=True)
                    continue
                if idx_a > 0 and not checar_cota(canal):
                    print(f"> ⚠️ Cota atingida durante o lote de {canal}.", flush=True)
                    break
                ok, mp4_gerado = _gerar_short_slot(canal, s)
                if not ok:
                    total_falhas += 1
                    _limpar_pasta_slot(canal, s["slot"])
                    continue

                s["status"] = "gerado"
                _salvar_grade(gp, grade)
                vid, st = _publicar_slot_agendado(canal, s)
                if vid:
                    s["status"] = "agendado"
                    s["video_id"] = vid
                    _salvar_grade(gp, grade)
                    total_sucesso += 1
                    print(f"> ✅ Gerado e agendado: {s['publish_at']} -> https://youtube.com/shorts/{vid}", flush=True)
                else:
                    total_falhas += 1
                    print(f"> ❌ Publicação falhou ({st}) para {s['publish_at']}. Interrompendo esteira imediatamente para manter fluxo unitário.", flush=True)
                    _limpar_pasta_slot(canal, s["slot"])
                    s["status"] = "pendente"
                    s["video_path"] = ""
                    s["title"] = ""
                    _salvar_grade(gp, grade)
                    break
                time.sleep(2)

        print(f"\n=== ESTEIRA FINALIZADA | Sucessos: {total_sucesso} | Falhas: {total_falhas} ===", flush=True)
    finally:
        if trava_ctx is not None:
            try:
                trava_ctx.__exit__(None, None, None)
            except Exception:
                pass
        _liberar_lock()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Orquestrador Multi-Canal de Programação em Massa (Shorts 2x/dia)")
    ap.add_argument("--canais", nargs="*", default=None, help="Lista de IDs de canais")
    ap.add_argument("--inicio", default="2026-11-27", help="Data inicial YYYY-MM-DD")
    ap.add_argument("--fim", default="2026-12-10", help="Data final YYYY-MM-DD")
    ap.add_argument("--limite-por-canal", type=int, default=0, help="Máximo de vídeos por canal nesta rodada (0 = todos)")
    ap.add_argument("--dry-run", action="store_true", help="Simula e grava a grade JSON sem renderizar/subir")
    ap.add_argument("--somente-gerar", action="store_true", help="Gera os MP4s da grade localmente (sem subir na API)")
    ap.add_argument("--publicar-fila", action="store_true", help="Publica e agenda os Shorts com status 'gerado'")
    args = ap.parse_args()
    executar_rodada_completa(
        canais_alvo=args.canais,
        data_inicio=args.inicio,
        data_fim=args.fim,
        limite_por_canal=args.limite_por_canal,
        dry_run=args.dry_run,
        somente_gerar=args.somente_gerar,
        publicar_fila=args.publicar_fila,
    )
