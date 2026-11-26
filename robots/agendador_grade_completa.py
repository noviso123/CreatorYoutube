#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Orquestrador Multi-Canal com Validação Prévia de Cota (Grade 30/11 a 10/12).
Regras:
1. Valida se o canal tem cota/permissão de upload ativa ANTES de iniciar qualquer geração pesada.
2. Se a cota do canal estiver esgotada, pula imediatamente para o próximo canal sem desperdiçar recursos.
3. Fornece temas dinâmicos de alta viralidade calibrados pelo nicho oficial de cada canal.
4. Gera Shorts com agendamento direto (--publish-at YYYY-MM-DDTHH:MM:SSZ).
5. Limpa automaticamente mídias brutas pós-upload para manter o disco leve.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
CONTENT_DIR = ROOT_DIR / "content"
LOCK_FILE = CONTENT_DIR / ".agendador_grade.lock"

# Canais bloqueados permanentemente da automação em massa (curadoria manual do criador)
CANAIS_BLOQUEADOS = {"drama-shorts-play"}

CANAIS_ORDEM = [
    "jhonatan-satiro",
    "dossies-gta-6",
    "inside-hidden-tech",
    "geheime-verborgene-geschichte",
    "constelacao-sistemica-terapia",
]

HORARIOS_CANAL = {
    "jhonatan-satiro": "12:00:00",
    "dossies-gta-6": "18:00:00",
    "inside-hidden-tech": "15:00:00",
    "geheime-verborgene-geschichte": "17:00:00",
    "constelacao-sistemica-terapia": "19:00:00",
}

# Banco rico de temas exclusivos por canal para cobrir todos os dias até 10/12
TEMAS_CANAL = {
    "jhonatan-satiro": [
        "Modelos de IA Locais vs Nuvem: O Que Muda em 2026",
        "Como Criar Automações de IA com Baixo Consumo de Memória",
        "Novos Agentes de IA Open Source Que Superam o ChatGPT",
        "GPUs de Inteligência Artificial: O Que Esperar da Próxima Geração",
        "Autonomia de Agentes de IA: Onde as Big Techs Estão Investindo",
        "Segurança de Dados e Privacidade em Modelos de Linguagem",
        "Ferramentas de IA Gratuitas Que Substituem Softwares Pagos",
        "O Impacto da Inteligência Artificial nos Empregos de Tecnologia",
        "Robôs Humanoides Integrados com Modelos de Visão e Linguagem",
        "A Corrida dos Chips de IA: Nvidia, Google e Apple no Mercado",
        "Como Agentes Autônomos Vão Mudar o Desenvolvimento de Software"
    ],
    "dossies-gta-6": [
        "GTA 6: O Segredo dos Grafismos da Água e Física RAGE 9",
        "GTA 6: Como a Rockstar Criou o Clima Dinâmico e Furacões",
        "GTA 6: O Sistema de Inteligência da Polícia de Vice City",
        "GTA 6: Detalhes Escondidos nas Ruas e Bairros de Leonida",
        "GTA 6: A Evolução dos Veículos e Customização em Vice City",
        "GTA 6: Comportamento dos NPCs em Situações de Pânico e Trânsito",
        "GTA 6: A História de Lucia e Jason no Cenário Criminal",
        "GTA 6: As Armas e o Sistema de Coldre Realista Confirmados",
        "GTA 6: Comparativo de Escala do Mapa com GTA 5 e Red Dead 2",
        "GTA 6: Economia Secreta e Assaltos Planejados em Leonida",
        "GTA 6: As Novas Mecânicas de Vida Noturna e Eventos Aleatórios"
    ],
    "inside-hidden-tech": [
        "The Trillion Dollar AI Chip Race: Inside Nvidia's Monopoly",
        "Why Liquid Cooled Data Centers Are Taking Over Silicon Valley",
        "How Quantum Computing Will Break Current Encryption Standards",
        "SpaceX Starshield: The Hidden Military Satellite Constellation",
        "OpenAI Next Frontier: What Comes After Reasoning Models",
        "The Secret Semiconductor Supply Chain Powering Global AI",
        "How Autonomous Drones Are Changing Modern Defense Systems",
        "Silicon Valley's Power Grid Crisis: How Big Tech Needs Nuclear Energy",
        "Inside the Subsea Internet Cables That Connect the World",
        "Apple's Secret On-Device AI Architecture Explained",
        "The Rise of Neuromorphic Computing: Brain-Inspired Hardware"
    ],
    "geheime-verborgene-geschichte": [
        "Geheime Bunker der Alpen: Was Unterirdisch Noch Existiert",
        "Habsburger Geheimarchive: Verschwundene Dokumente aus Wien",
        "Spionage im Kalten Krieg: Warum Wien die heimliche Hauptstadt war",
        "Vergessene Festungen und Bergtunnel in Österreich",
        "Die geheimen Goldreserven und Mythen der Bergseen",
        "Militärische Sperrgebiete in den Alpen seit 1945",
        "Verschlüsselte Funksprüche und Geheimsender in den Bergen",
        "Unterirdische Netzwerke unter historischen Altstädten",
        "Geheime Waffenprojekte in alpinen Stollen im Zweiten Weltkrieg",
        "Die Wahrheit über verschollene Kunstschätze in den Alpen",
        "Verlassene Militärbunker an den Grenzen Mitteleuropas"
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
        "O Perdão Sistêmico: Como Deixar o Passado Onde Ele Pertence"
    ],
    "drama-shorts-play": [
        "Mininovela Episódio 1: O Testamento Que Dividiu a Família",
        "Mininovela Episódio 2: A Mensagem Que Revelou Toda a Traição",
        "Mininovela Episódio 3: O Retorno de Quem Todos Julgavam Culpado",
        "Mininovela Episódio 4: A Prova Que Destruiu o Casamento Perfeito",
        "Mininovela Episódio 5: O Segredo Guardado no Cofre da Mansão",
        "Mininovela Episódio 6: A Herança Que Ninguém Esperava Receber",
        "Mininovela Episódio 7: O Flagrante no Meio da Festa de Noivado",
        "Mininovela Episódio 8: A Vingança Silenciosa Que Começou no Trabalho",
        "Mininovela Episódio 9: A Descoberta da Verdadeira Identidade",
        "Mininovela Episódio 10: O Confronto Final Cara a Cara com a Rival",
        "Mininovela Episódio 11: A Reviravolta Que Mudou o Destino de Todos"
    ]
}


def checar_cota(canal_id: str) -> bool:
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


def obter_dias_pendentes(canal_id: str, data_inicio: str = "2026-11-30", data_fim: str = "2026-12-10") -> list[str]:
    hist_p = CONTENT_DIR / "historico-temas.json"
    agendados = set()
    if hist_p.exists():
        try:
            dados = json.loads(hist_p.read_text(encoding="utf-8"))
            for r in dados:
                if r.get("canal_id") == canal_id:
                    dt = str(r.get("publishAt") or r.get("data") or "")[:10]
                    if dt:
                        agendados.add(dt)
        except Exception:
            pass

    dt_cur = datetime.strptime(data_inicio, "%Y-%m-%d")
    dt_end = datetime.strptime(data_fim, "%Y-%m-%d")
    faltando = []
    while dt_cur <= dt_end:
        ds = dt_cur.strftime("%Y-%m-%d")
        if ds not in agendados:
            faltando.append(ds)
        dt_cur += timedelta(days=1)
    return faltando


def gerar_e_publicar_short(canal_id: str, dia_str: str, tema: str) -> bool:
    hora = HORARIOS_CANAL.get(canal_id, "12:00:00")
    publish_at = f"{dia_str}T{hora}Z"
    print(f"\n=======================================================")
    print(f"🎬 GERANDO E AGENDANDO: {canal_id}")
    print(f"   Tema: '{tema}'")
    print(f"   Programado para: {publish_at}")
    print(f"=======================================================")
    
    cmd = [
        sys.executable, "-u", "-m", "robots.shorts_maker",
        "--term", tema,
        "--channel", canal_id,
        "--privacy", "private",
        "--publish-at", publish_at
    ]
    try:
        proc = subprocess.Popen(
            cmd,
            cwd=str(ROOT_DIR),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            creationflags=(subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0),
        )
        if proc.stdout:
            for line in proc.stdout:
                line_str = line.strip()
                if line_str:
                    print(line_str, flush=True)
        proc.wait(timeout=600)
        return proc.returncode == 0
    except subprocess.TimeoutExpired:
        proc.kill()
        print(f"> [orquestrador] ❌ Timeout na geração para {canal_id}", flush=True)
        return False
    except Exception as e:
        print(f"> [orquestrador] ❌ Erro ao rodar shorts_maker: {e}", flush=True)
        return False


def _pid_vivo(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        if os.name == "nt":
            out = subprocess.check_output(
                ["tasklist", "/FI", f"PID eq {pid}", "/NH"],
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=5,
            )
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
                print(f"> [orquestrador] ⚠️ Já existe outra instância ativa (PID {pid_antigo}). Abortando para evitar conflito de GPU/arquivos.", flush=True)
                return False
        except Exception:
            pass
    try:
        LOCK_FILE.write_text(str(os.getpid()), encoding="utf-8")
        return True
    except Exception:
        return True


def _liberar_lock() -> None:
    try:
        if LOCK_FILE.exists():
            pid_arq = int(LOCK_FILE.read_text(encoding="utf-8").strip() or "0")
            if pid_arq == os.getpid():
                LOCK_FILE.unlink(missing_ok=True)
    except Exception:
        pass


def executar_rodada_completa(
    canais_alvo: list[str] | None = None,
    data_inicio: str = "2026-11-30",
    data_fim: str = "2026-12-10",
    limite_por_canal: int = 0,
    dry_run: bool = False,
):
    if not _adquirir_lock():
        sys.exit(2)

    try:
        lista_canais = [
            c for c in (canais_alvo or CANAIS_ORDEM)
            if c not in CANAIS_BLOQUEADOS
        ]
        print(f"=== INICIANDO ESTEIRA MULTI-CANAL ({data_inicio} até {data_fim}) COM VALIDAÇÃO PRÉVIA ===", flush=True)
        print(f"> Canais ativos ({len(lista_canais)}): {', '.join(lista_canais)}", flush=True)
        print(f"> Canais bloqueados (curadoria manual): {', '.join(sorted(CANAIS_BLOQUEADOS))}", flush=True)

        total_sucesso = 0
        total_falhas = 0

        for canal in lista_canais:
            print(f"\n>>> Canal: {canal} <<<", flush=True)
            cota_ok = checar_cota(canal)
            if not cota_ok:
                print(f"> ⚠️ Cota do canal {canal} indisponível ou limite diário atingido. Pulando para o próximo...", flush=True)
                continue

            dias = obter_dias_pendentes(canal, data_inicio=data_inicio, data_fim=data_fim)
            if limite_por_canal > 0:
                dias = dias[:limite_por_canal]
            print(f"> Dias pendentes ({len(dias)}): {dias}", flush=True)
            if not dias:
                print(f"> ✅ Canal {canal} já está 100% preenchido até {data_fim}!", flush=True)
                continue

            temas_disp = list(TEMAS_CANAL.get(canal, []))
            if not temas_disp:
                print(f"> ⚠️ Sem banco de temas configurado para {canal}. Pulando...", flush=True)
                continue

            for idx_d, dia in enumerate(dias):
                if idx_d > 0 and not dry_run and not checar_cota(canal):
                    print(f"> ⚠️ Cota esgotada durante o ciclo de uploads de {canal}. Pulando para próximo canal.", flush=True)
                    break

                tema_escolhido = temas_disp[idx_d % len(temas_disp)]
                if dry_run:
                    print(f"> [DRY-RUN] {canal} | {dia} | '{tema_escolhido}'", flush=True)
                    continue

                sucesso = gerar_e_publicar_short(canal, dia, tema_escolhido)
                if sucesso:
                    total_sucesso += 1
                    print(f"> ✅ Vídeo agendado com sucesso para {dia} ({canal})!", flush=True)
                else:
                    total_falhas += 1
                    print(f"> ⚠️ Não foi possível agendar para {dia} ({canal}). Avaliando continuidade...", flush=True)
                time.sleep(3)

        print(f"\n=== ESTEIRA FINALIZADA | Sucessos: {total_sucesso} | Falhas: {total_falhas} ===", flush=True)
    finally:
        _liberar_lock()


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Orquestrador Multi-Canal de Programação em Massa (Shorts)")
    ap.add_argument("--canais", nargs="*", default=None, help="Lista de IDs de canais (padrão: todos os 5 ativos, exceto drama-shorts-play)")
    ap.add_argument("--inicio", default="2026-11-30", help="Data inicial YYYY-MM-DD")
    ap.add_argument("--fim", default="2026-12-10", help="Data final YYYY-MM-DD")
    ap.add_argument("--limite-por-canal", type=int, default=0, help="Máximo de vídeos por canal nesta rodada (0 = todos pendentes)")
    ap.add_argument("--dry-run", action="store_true", help="Apenas simula a grade sem gerar ou subir vídeos")
    args = ap.parse_args()
    executar_rodada_completa(
        canais_alvo=args.canais,
        data_inicio=args.inicio,
        data_fim=args.fim,
        limite_por_canal=args.limite_por_canal,
        dry_run=args.dry_run,
    )
