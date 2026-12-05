"""
Motor de Renderização Vetorial de Alta Fidelidade (SVG + Chromium Playwright).
Resolve de forma definitiva o problema de deformação do Pillow:
- Usa SVG com anti-aliasing nativo do Chromium (GPU/Skia)
- Suporta curvas cúbicas Bézier perfeitas para queixos, cabelos ondulados, saltos agulha e mãos
- Cria personagens fiéis ao estilo Simpsons / Family Guy / Bob's Burgers de alta produção
"""

import os
from pathlib import Path
from playwright.sync_api import sync_playwright

_playwright_instance = None
_browser_instance = None

def get_browser():
    global _playwright_instance, _browser_instance
    if _browser_instance is None:
        _playwright_instance = sync_playwright().start()
        _browser_instance = _playwright_instance.chromium.launch(headless=True)
    return _browser_instance

def render_svg_to_png(svg_string: str, output_path: str, width: int = 1080, height: int = 1920):
    """Renderiza uma string SVG em PNG 1080x1920 com qualidade de estúdio via Chromium."""
    browser = get_browser()
    page = browser.new_page(viewport={"width": width, "height": height})
    html_content = f"""<!DOCTYPE html>
<html>
<head>
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body, html {{ width: {width}px; height: {height}px; overflow: hidden; background: transparent; }}
  svg {{ display: block; width: 100%; height: 100%; }}
</style>
</head>
<body>
{svg_string}
</body>
</html>"""
    page.set_content(html_content)
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    page.screenshot(path=output_path, omit_background=True)
    page.close()

def close_browser():
    global _playwright_instance, _browser_instance
    if _browser_instance:
        _browser_instance.close()
        _browser_instance = None
    if _playwright_instance:
        _playwright_instance.stop()
        _playwright_instance = None
