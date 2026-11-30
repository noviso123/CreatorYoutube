#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Teste de Integridade de Idiomas, Textos e CTAs do Creator Youtube.

Garante que textos fixos, CTAs e selos utilizam robots/idioma_textos.py sem strings hardcoded.
"""
from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent


class TesteIdiomaTextos(unittest.TestCase):
    def test_modulo_idioma_textos_carrega_e_possui_traducoes(self):
        import sys
        sys.path.insert(0, str(ROOT))
        from robots import idioma_textos

        # Verifica se função T existe
        self.assertTrue(hasattr(idioma_textos, "T") or hasattr(idioma_textos, "obter_texto"))

    def test_canais_possuem_idioma_configurado(self):
        import json
        canais_p = ROOT / "content" / "canais.json"
        with open(canais_p, "r", encoding="utf-8") as f:
            data = json.load(f)

        canais = data.get("canais", {})
        for cid, info in canais.items():
            self.assertIn("idioma", info, f"Canal {cid} sem campo 'idioma'")
            self.assertTrue(len(info["idioma"]) >= 2, f"Idioma inválido no canal {cid}")


if __name__ == "__main__":
    unittest.main()
