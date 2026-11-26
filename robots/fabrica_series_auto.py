"""
Fábrica Automática de Múltiplas Novelas e Temporadas 2D Cartoon (Frame a Frame).

Permite gerar automaticamente em lote:
- Várias histórias de drama inéditas do catálogo (`--qtd-series N`)
- Ou uma história específica (`--nome "..." --tema "..."`)
- Múltiplas temporadas completas por série (`--temporadas 2 --episodios 10`)
- Retomada automática via validação `ffprobe` (`--resumir`, padrão ligado)
- Relatório consolidado `validacao_lote.json` ao final de cada execução.

Exemplos:
  python -u robots/fabrica_series_auto.py --listar
  python -u robots/fabrica_series_auto.py --nome "A Herdeira Humilhada" --tema "Esposa desprezada compra a empresa do ex-marido" --temporadas 2 --episodios 10
  python -u robots/fabrica_series_auto.py --qtd-series 3 --temporadas 2 --episodios 10
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import time

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from robots import novela_2d


def _listar_status(base_out: Path) -> None:
    prontas = novela_2d.listar_novelas_prontas(str(base_out))
    print(f"=== NOVELAS E TEMPORADAS PRONTAS EM {base_out} ({len(prontas)}) ===", flush=True)
    for it in prontas:
        print(f"  - {it['novela']} | T{it['temporada']:02d} | {it['qtd_eps']} eps | {it['pasta']}", flush=True)

    existentes_slugs = {novela_2d._slugify(it["novela"]) for it in prontas}
    ineditas = [
        item for item in novela_2d.CATALOGO_PREMISSAS
        if novela_2d._slugify(item.split("|", 1)[0].strip()) not in existentes_slugs
    ]
    print(f"\n=== HISTÓRIAS INÉDITAS NO CATÁLOGO ({len(ineditas)}/{len(novela_2d.CATALOGO_PREMISSAS)}) ===", flush=True)
    for idx, item in enumerate(ineditas, start=1):
        print(f"  {idx:02d}. {item}", flush=True)


def _selecionar_series_alvo(args: argparse.Namespace, base_out: Path) -> list[tuple[str, str]]:
    if args.nome:
        tema = args.tema or "Traição, segredo de família e reviravolta bilionária"
        return [(args.nome.strip(), tema.strip())]

    prontas = novela_2d.listar_novelas_prontas(str(base_out))
    existentes_slugs = {novela_2d._slugify(it["novela"]) for it in prontas}
    candidatas = [
        item for item in novela_2d.CATALOGO_PREMISSAS
        if novela_2d._slugify(item.split("|", 1)[0].strip()) not in existentes_slugs
    ]
    if not candidatas:
        candidatas = list(novela_2d.CATALOGO_PREMISSAS)

    alvo = []
    for item in candidatas[: max(1, args.qtd_series)]:
        if "|" in item:
            nome, tema = [x.strip() for x in item.split("|", 1)]
        else:
            nome, tema = item.strip(), "Drama familiar e vingança"
        alvo.append((nome, tema))
    return alvo


def executar_fabrica_automatica(
    series: list[tuple[str, str]],
    num_temporadas: int,
    eps_por_temporada: int,
    base_out: Path,
    cenario: str = "auto",
    resumir: bool = True,
) -> dict:
    base_out.mkdir(parents=True, exist_ok=True)
    t_inicio = time.time()
    total_series = len(series)
    resumo_series = []
    total_validados = 0
    total_eps_alvo = total_series * num_temporadas * eps_por_temporada

    for s_idx, (nome, tema) in enumerate(series, start=1):
        slug = novela_2d._slugify(nome)
        novela_dir = base_out / slug
        novela_dir.mkdir(parents=True, exist_ok=True)
        print(
            f"\n[{s_idx}/{total_series}] PRODUZINDO NOVELA: '{nome}' "
            f"({num_temporadas} temp x {eps_por_temporada} eps) -> {novela_dir}",
            flush=True,
        )

        # Em modo --forcar (resumir=False), remove MP4s existentes da faixa alvo para re-renderizar limpo
        if not resumir:
            for t in range(1, num_temporadas + 1):
                for ep in range(1, eps_por_temporada + 1):
                    p = novela_dir / f"temporada_{t:02d}" / f"novela_t{t:02d}_ep{ep:02d}.mp4"
                    if p.exists():
                        p.unlink()

        ep_counter = [0]

        def _on_progress(t_num: int, ep_num: int, total_ep: int, video_path: str) -> None:
            ep_counter[0] += 1
            print(
                f"    -> [{nome}] T{t_num:02d} EP {ep_num:02d}/{total_ep:02d} OK: {Path(video_path).name}",
                flush=True,
            )

        out_dir, roteiro_path, caminhos = novela_2d.gerar_novela_completa(
            nome=nome,
            tema=tema,
            num_temporadas=num_temporadas,
            eps_por_temporada=eps_por_temporada,
            base_out_dir=str(base_out),
            on_progress=_on_progress,
            cenario=cenario,
        )

        # Validacao final por episodio desta serie
        eps_report = []
        for t_num, vids in sorted(caminhos.items()):
            for vp in vids:
                val = novela_2d._validar_mp4(vp, min_dur=4.0)
                if val:
                    val["temporada"] = t_num
                    eps_report.append(val)
                    if val.get("ok"):
                        total_validados += 1
                else:
                    eps_report.append({"file": str(vp), "temporada": t_num, "ok": False})

        resumo_series.append({
            "nome": nome,
            "tema": tema,
            "pasta": out_dir,
            "roteiro": roteiro_path,
            "temporadas": num_temporadas,
            "episodios_por_temporada": eps_por_temporada,
            "episodios": eps_report,
        })

    lote_report = {
        "gerado_em": time.strftime("%Y-%m-%d %H:%M:%S"),
        "elapsed_sec": round(time.time() - t_inicio, 2),
        "total_series": total_series,
        "total_episodios_esperados": total_eps_alvo,
        "total_episodios_validados": total_validados,
        "todos_ok": (total_validados == total_eps_alvo and total_eps_alvo > 0),
        "series": resumo_series,
    }
    rel_path = base_out / "validacao_lote.json"
    rel_path.write_text(json.dumps(lote_report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        f"\nCONCLUÍDO: {total_validados}/{total_eps_alvo} episódios validados em "
        f"{lote_report['elapsed_sec']}s | Relatório: {rel_path}",
        flush=True,
    )
    return lote_report


def main() -> int:
    parser = argparse.ArgumentParser(description="Fábrica Automática de Séries e Temporadas 2D Cartoon")
    parser.add_argument("--qtd-series", type=int, default=1, help="Quantidade de histórias inéditas do catálogo para produzir")
    parser.add_argument("--nome", type=str, default="", help="Nome específico de uma nova novela")
    parser.add_argument("--tema", type=str, default="", help="Premissa/tema da novela")
    parser.add_argument("--temporadas", type=int, default=2, help="Número de temporadas por série (padrão: 2)")
    parser.add_argument("--episodios", type=int, default=10, help="Episódios por temporada (padrão: 10)")
    parser.add_argument("--cenario", type=str, default="auto", help="Cenário base ou 'auto' (padrão: auto)")
    parser.add_argument("--saida", type=str, default=str(ROOT_DIR / "saida"), help="Diretório base de saída")
    parser.add_argument("--forcar", action="store_true", help="Re-renderiza episódios mesmo que já existam válidos")
    parser.add_argument("--listar", action="store_true", help="Lista séries prontas e inéditas sem renderizar")
    args = parser.parse_args()

    base_out = Path(args.saida)
    if args.listar:
        _listar_status(base_out)
        return 0

    series = _selecionar_series_alvo(args, base_out)
    rep = executar_fabrica_automatica(
        series=series,
        num_temporadas=max(1, args.temporadas),
        eps_por_temporada=max(1, args.episodios),
        base_out=base_out,
        cenario=args.cenario,
        resumir=not args.forcar,
    )
    return 0 if rep.get("todos_ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
