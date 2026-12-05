"""Laboratório V4.3: gera 7 variações estratégicas do Short Stargate CIA e garante todas >= 88/100."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from robots.avaliador_shorts import avaliar_short

BASE_DIR = ROOT_DIR / "videos" / "jhonatansatiro1" / "lab-stargate-7-versoes"
ENIGMA_IMG = "assets/enigma_teste_stargate_2711.png"
REVEAL_IMG = "assets/enigma_revelacao_stargate_2711.png"
TEMA = "O Teste Visual do Projeto Stargate: Encontre o Número 7 Invertido em 5 Segundos"

VARIANTES: list[dict[str, Any]] = [
    {
        "slug": "v01-ego-relampago",
        "estrategia": "Ego de Elite + CTA Sem Spoiler",
        "rate": "+6%",
        "bgm": "dark-mystery",
        "blocos": [
            "Só 3 por cento acham o 7 invertido da CIA em cinco segundos",
            "Olhe bem para a grade agora cinco quatro três dois um",
            "O único número 7 virado de cabeça para baixo estava na quarta linha",
            "Esse arquivo da CIA consumiu 20 milhões de dólares. Se achou antes do zero comenta 7 agora sem dar spoiler.",
            "Inscreva-se agora para desbloquear o próximo teste secreto da CIA.",
        ],
    },
    {
        "slug": "v02-dossie-cia",
        "estrategia": "Arquivo Confidencial + CTA Binário VI ou PERDI",
        "rate": "+4%",
        "bgm": "epic-documentary",
        "blocos": [
            "A CIA usava essa grade para filtrar espiões ache o 7 invertido",
            "Foco máximo na tela agora cinco quatro três dois um",
            "O detalhe oculto é o número 7 invertido bem na quarta fileira",
            "Operação ultra secreta do Pentágono de 20 milhões de dólares. Achou antes do apito ou só na revelação comenta VI ou PERDI.",
            "Já se inscreva no canal antes que o próximo arquivo secreto saia hoje.",
        ],
    },
    {
        "slug": "v03-pressao-hipnotica",
        "estrategia": "Pressão Temporal + Curiosidade de Linha",
        "rate": "+8%",
        "bgm": "cyber-synthwave",
        "blocos": [
            "Encontre o sete invertido agora você só tem cinco segundos",
            "Varra linha por linha bem rápido cinco quatro três dois um",
            "Ele estava disfarçado bem na quarta linha como um 7 de ponta cabeça",
            "A CIA gastou 20 milhões de dólares nesse treinamento secreto. Comenta em qual linha seu olho travou primeiro antes de achar.",
            "Siga o canal agora se quer testar sua mente amanhã.",
        ],
    },
    {
        "slug": "v04-psicologia-reversa",
        "estrategia": "Psicologia Reversa + Clube Fechado ACHEI",
        "rate": "+4%",
        "bgm": "suspense",
        "blocos": [
            "Não pisque ache o 7 invertido que a CIA escondia em cinco segundos",
            "Quase ninguém enxerga de primeira cinco quatro três dois um",
            "Veja bem ali o 7 invertido estava escondido na quarta linha da matriz",
            "O projeto confidencial da CIA custou 20 milhões de dólares. Não dê spoiler nos comentários só escreva ACHEI se venceu a CIA.",
            "Inscreva-se aqui para receber os testes mais difíceis em primeira mão.",
        ],
    },
    {
        "slug": "v05-choque-20-milhoes",
        "estrategia": "Choque Financeiro $20M + Debate VALEU ou NÃO",
        "rate": "+5%",
        "bgm": "dark-mystery",
        "blocos": [
            "A CIA gastou 20 milhões nesse teste ache o 7 invertido agora",
            "Teste seu foco militar em cinco segundos cinco quatro três dois um",
            "A resposta está na quarta linha com o número 7 totalmente invertido",
            "Foram 20 milhões de dólares do projeto secreto Stargate. Isso valeu o investimento ou foi exagero comenta VALEU ou NÃO.",
            "Se inscreva no canal para descobrir mais segredos bilionários ocultos.",
        ],
    },
    {
        "slug": "v06-desafio-viral",
        "estrategia": "Prova Social + Desafio de Comentário ACERTEI",
        "rate": "+5%",
        "bgm": "tech-futuristic",
        "blocos": [
            "Quase ninguém passa nesse teste da CIA de primeira ache o 7 invertido",
            "Olhe fixo para o centro agora cinco quatro três dois um",
            "O único número 7 invertido aparecia escondido logo na quarta linha",
            "Um arquivo militar da CIA avaliado em 20 milhões de dólares. Comenta ACERTEI se você viu antes do um sem roubar.",
            "Inscreva-se agora porque amanhã tem desafio ainda mais pesado.",
        ],
    },
    {
        "slug": "v07-ultra-enxuto-retencao",
        "estrategia": "Ultra-Enxuto Máxima Retenção (~19s) + Toque Único",
        "rate": "+9%",
        "bgm": "cyber-synthwave",
        "blocos": [
            "Ache o 7 invertido da CIA antes do tempo acabar",
            "Cinco quatro três dois um olho na tela",
            "O número 7 invertido estava escondido na quarta linha",
            "O Projeto Stargate da CIA custou 20 milhões de dólares. Comenta 7 agora se passou no teste.",
            "Inscreva-se para liberar o próximo enigma de QI.",
        ],
    },
]


def _rodar_uma_versao(var: dict[str, Any], max_tentativas: int = 3) -> dict[str, Any]:
    slug = var["slug"]
    out_dir = BASE_DIR / slug
    out_dir.mkdir(parents=True, exist_ok=True)
    txt_file = out_dir / "roteiro_lab.txt"

    rate_atual = str(var["rate"])
    melhor_av: dict[str, Any] | None = None

    for tent in range(1, max_tentativas + 1):
        txt_file.write_text("\n".join(var["blocos"]) + "\n", encoding="utf-8")
        env = os.environ.copy()
        env["VIDEO_MAKER_ENIGMA_IMG"] = ENIGMA_IMG
        env["VIDEO_MAKER_REVEAL_IMG"] = REVEAL_IMG
        env["VIDEO_MAKER_BGM"] = str(var["bgm"])
        env["PYTHONIOENCODING"] = "utf-8"

        cmd = [
            sys.executable,
            "robots/shorts_maker.py",
            "--channel", "jhonatansatiro1",
            "--term", TEMA,
            "--text-file", str(txt_file),
            "--rate", rate_atual,
            "--usar-avatar",
            "--no-publish",
            "--forcar",
            "--max-duration", "30",
            "--output-dir", str(out_dir),
        ]
        print(f"\n=== [LAB] Gerando {slug} (tentativa {tent}/{max_tentativas} | rate={rate_atual} | bgm={var['bgm']}) ===", flush=True)
        proc = subprocess.run(cmd, cwd=str(ROOT_DIR), env=env, text=True, encoding="utf-8", errors="replace")
        if proc.returncode != 0:
            print(f"⚠️ [LAB] Falha na geração de {slug} (exit={proc.returncode})", flush=True)
            continue

        av = avaliar_short(out_dir, enigma_ref_path=ENIGMA_IMG, reveal_ref_path=REVEAL_IMG)
        av["slug"] = slug
        av["estrategia"] = var["estrategia"]
        av["rate"] = rate_atual
        av["bgm"] = var["bgm"]
        av["tentativa"] = tent
        if melhor_av is None or av["nota_total"] >= melhor_av["nota_total"]:
            melhor_av = av
        print(
            f"> [AVALIADOR] {slug}: {av['nota_total']}/100 ({av['status']}) | "
            f"detalhes={av['detalhes']} | motivos={av['motivos_ajuste']}",
            flush=True,
        )
        if av["nota_total"] >= 88.0:
            return av

        # Ajuste automático fino antes de regerar se ficou abaixo de 88
        rate_num = int(re_rate) if (re_rate := rate_atual.replace("%", "").replace("+", "")) else 5
        rate_atual = f"+{min(12, rate_num + 2)}%"

    return melhor_av or {"slug": slug, "nota_total": 0.0, "status": "INSUFICIENTE", "motivos_ajuste": ["Falha de execução"]}


def main() -> int:
    ap = argparse.ArgumentParser(description="Laboratório de 7 versões do Short Stargate CIA")
    ap.add_argument("--somente", default="", help="Rodar apenas um slug específico (ex: v01-ego-relampago)")
    ap.add_argument("--pular-aprovados", action="store_true", help="Reaproveita variantes já aprovadas (>= 88) em disco")
    args = ap.parse_args()

    BASE_DIR.mkdir(parents=True, exist_ok=True)
    alvo_vars = [v for v in VARIANTES if (not args.somente or v["slug"] == args.somente)]
    ranking_p = BASE_DIR / "ranking_7_versoes.json"
    existentes: dict[str, dict[str, Any]] = {}
    if ranking_p.exists():
        try:
            for item in json.loads(ranking_p.read_text(encoding="utf-8")):
                if isinstance(item, dict) and item.get("slug"):
                    existentes[item["slug"]] = item
        except Exception:
            pass

    for v in alvo_vars:
        slug = v["slug"]
        if args.pular_aprovados and slug in existentes and float(existentes[slug].get("nota_total") or 0.0) >= 88.0:
            mp4_ok = (BASE_DIR / slug / "shorts.mp4").exists()
            if mp4_ok:
                print(f"> [LAB] Reaproveitando {slug} já aprovado ({existentes[slug]['nota_total']}/100).", flush=True)
                continue
        res = _rodar_uma_versao(v)
        existentes[slug] = res
        resultados_save = sorted(existentes.values(), key=lambda x: -float(x.get("nota_total", 0.0)))
        ranking_p.write_text(json.dumps(resultados_save, ensure_ascii=False, indent=2), encoding="utf-8")

    resultados_finais = sorted(existentes.values(), key=lambda x: -float(x.get("nota_total", 0.0)))
    print("\n================ RANKING LAB V4.3 ================", flush=True)
    for idx, r in enumerate(resultados_finais, start=1):
        print(f"#{idx} {r['slug']} -> {r['nota_total']}/100 ({r['status']}) | dur={r.get('metricas_tecnicas', {}).get('duracao_s')}s | motivos={r.get('motivos_ajuste')}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
