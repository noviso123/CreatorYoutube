#!/usr/bin/env python3
"""Baixa o Rhubarb Lip Sync oficial para tools/rhubarb/ (setup).

O binário NÃO está no repositório (gitignorado: ``*.exe``). Rode este script
uma vez no setup (ou sempre que o binário sumir):

    python tools/rhubarb/baixar_rhubarb.py

Baixa o release oficial do GitHub ``DanielSWolf/rhubarb-lip-sync`` (asset do
seu sistema operacional), extrai só o executável para ``tools/rhubarb/`` e
verifica que ele executa (``--help``).

Versão fixada: v1.14.0 (release mais recente em 2026-12-05; assets
``Rhubarb-Lip-Sync-1.14.0-{Windows,Linux,macOS}.zip``, ~87 MB cada).
Use ``--versao`` para baixar outra versão do mesmo release.
"""
from __future__ import annotations

import argparse
import platform
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

VERSAO = "1.14.0"
REPO = "DanielSWolf/rhubarb-lip-sync"
# sistema -> (sufixo do asset, nome do executável dentro do zip)
ASSETS = {
    "Windows": ("Windows", "rhubarb.exe"),
    "Linux": ("Linux", "rhubarb"),
    "Darwin": ("macOS", "rhubarb"),
}


def _asset_para_sistema(versao: str) -> tuple[str, str]:
    sistema = platform.system()
    if sistema not in ASSETS:
        raise SystemExit(
            f"Sistema não suportado: {sistema} "
            "(suportados: Windows, Linux, macOS)."
        )
    sufixo, nome_bin = ASSETS[sistema]
    return f"Rhubarb-Lip-Sync-{versao}-{sufixo}.zip", nome_bin


def _baixar(url: str, destino: Path) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "CreatorYoutube-setup"})
    with urllib.request.urlopen(req, timeout=300) as resp, open(destino, "wb") as f:
        shutil.copyfileobj(resp, f)


def _verificar(bin_path: Path) -> int:
    try:
        res = subprocess.run(
            [str(bin_path), "--help"], capture_output=True, text=True, timeout=30
        )
    except Exception as e:  # noqa: BLE001 - binário pode não executar nesta máquina
        print(f"AVISO: não consegui executar {bin_path}: {e}", file=sys.stderr)
        return 0
    if res.returncode != 0:
        print(
            f"AVISO: {bin_path} --help retornou {res.returncode}",
            file=sys.stderr,
        )
        return 0
    print("Verificado: o binário executa (--help OK).")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Baixa o Rhubarb Lip Sync oficial para tools/rhubarb/."
    )
    ap.add_argument(
        "--forcar",
        action="store_true",
        help="Baixa de novo mesmo se o binário já existir.",
    )
    ap.add_argument(
        "--versao",
        default=VERSAO,
        help=f"Versão do release (padrão: {VERSAO}).",
    )
    args = ap.parse_args()

    asset, nome_bin = _asset_para_sistema(args.versao)
    url = f"https://github.com/{REPO}/releases/download/v{args.versao}/{asset}"
    dest_dir = Path(__file__).resolve().parent
    bin_path = dest_dir / nome_bin

    if bin_path.is_file() and not args.forcar:
        print(f"Rhubarb já instalado: {bin_path}")
        return _verificar(bin_path)

    print(f"Baixando Rhubarb Lip Sync v{args.versao} ({asset})...")
    print(f"  {url}")
    with tempfile.TemporaryDirectory(prefix="rhubarb-download-") as td:
        td_path = Path(td)
        zip_path = td_path / asset
        try:
            _baixar(url, zip_path)
        except Exception as e:  # noqa: BLE001 - erro de rede/HTTP
            print(f"ERRO ao baixar: {e}", file=sys.stderr)
            print(
                "Baixe manualmente em "
                f"https://github.com/{REPO}/releases "
                f"e copie {nome_bin} para {dest_dir}",
                file=sys.stderr,
            )
            return 1
        with zipfile.ZipFile(zip_path) as zf:
            membros = [
                m for m in zf.namelist() if m.rsplit("/", 1)[-1] == nome_bin
            ]
            if not membros:
                print(
                    f"ERRO: {nome_bin} não encontrado dentro de {asset}",
                    file=sys.stderr,
                )
                return 1
            # Extrai num diretório temporário e copia só o executável, para
            # não deixar a estrutura interna do zip dentro de tools/rhubarb/.
            zf.extract(membros[0], td_path)
            shutil.copyfile(td_path / membros[0], bin_path)
    if platform.system() != "Windows":
        bin_path.chmod(0o755)
    print(f"Instalado: {bin_path}")
    return _verificar(bin_path)


if __name__ == "__main__":
    raise SystemExit(main())
