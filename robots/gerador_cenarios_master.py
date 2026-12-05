"""robots/gerador_cenarios_master.py — Gerador e Renderizador Mestre de Cenários 3D e 2D.

Gera, pré-renderiza e armazena em cache todos os cenários completos da novela em resolução nativa vertical 1080x1920,
integrando:
- Maquetes 3D Three.js WebGL (Playwright Headless com iluminação 3 pontos, piso reflexivo e materiais PBR)
- Cenários Arquiteturais 3D em Perspectiva (cenarios_3d.py)
- Cenários Canônicos Detalhados (renderizador_2d_canonico.py)
- Cenários de Alta Complexidade 2D (antes em cenarios_completos_2d.py — arquivado
  em robots/_arquivo/cenarios/ em 2026-12-05; ver docs/consolidacao-3d.md)

Garante que NENHUMA cena fique sem cenário de fundo completo.
"""

from __future__ import annotations

import os
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

_ROOT_DIR = Path(__file__).resolve().parent.parent
_CACHE_CENARIOS_DIR = _ROOT_DIR / "saida" / "cenarios_completos_hd"
_CACHE_CENARIOS_DIR.mkdir(parents=True, exist_ok=True)

W, H = 1080, 1920

# Catálogo completo e mapeamento semântico de cenários
CATALOGO_CENARIOS = [
    # Ambientes Corporativos & Luxo
    "mansao_luxo",
    "cobertura_luxo",
    "diretoria_holding",
    "escritorio_executivo",
    "sala_reuniao",
    "cofre_banco",
    "palacete_paris",
    "jato_luxo",
    "toquio_neon",
    "shinkansen",
    "bunker_yakuza",
    # Ambientes Íntimos & Dramáticos
    "quarto_luxo",
    "elevador_luxo",
    "interior_carro",
    "acidente_estrada",
    "hospital_quarto",
    "centro_cirurgico",
    "presidio_seguranca",
    "bar_noturno",
    "provador_boutique",
    "predio_urbano",
]


def _aplicar_vinheta_cinema(pil_img: Image.Image) -> Image.Image:
    """Aplica vinheta suave anamórfica de cinema para contraste profissional."""
    arr = np.array(pil_img.convert("RGB"), dtype=np.float32)
    h, w = arr.shape[:2]
    yy = np.linspace(-1.0, 1.0, h, dtype=np.float32)[:, None]
    xx = np.linspace(-1.0, 1.0, w, dtype=np.float32)[None, :]
    dist = np.sqrt(xx * xx * 0.55 + yy * yy * 0.85)
    mask = np.clip(1.04 - 0.35 * np.clip(dist - 0.35, 0.0, 1.5), 0.52, 1.0)[..., None]
    out = np.clip(arr * mask, 0, 255).astype(np.uint8)
    return Image.fromarray(out, mode="RGB")


def obter_cenario_completo(nome_cenario: str = "mansao_luxo", forcar_novo: bool = False) -> np.ndarray:
    """Retorna o cenário completo em formato BGR (1920, 1080, 3) pronto para OpenCV.
    
    Se já existir em cache HD, carrega instantaneamente (< 2ms).
    Caso contrário, gera, salva e retorna.
    """
    c_norm = str(nome_cenario or "mansao_luxo").strip().lower().replace(" ", "_").replace("-", "_")
    
    # Aliases semânticos para cobrir qualquer termo de roteiro
    alias_map = {
        "mansao": "mansao_luxo",
        "sala": "mansao_luxo",
        "cobertura": "cobertura_luxo",
        "diretoria": "diretoria_holding",
        "holding": "diretoria_holding",
        "escritorio": "escritorio_executivo",
        "cofre": "cofre_banco",
        "banco": "cofre_banco",
        "segredo": "cofre_banco",
        "paris": "palacete_paris",
        "franca": "palacete_paris",
        "jato": "jato_luxo",
        "aviao": "jato_luxo",
        "toquio": "toquio_neon",
        "japao": "toquio_neon",
        "trem": "shinkansen",
        "bunker": "bunker_yakuza",
        "quarto": "quarto_luxo",
        "cama": "quarto_luxo",
        "elevador": "elevador_luxo",
        "carro": "interior_carro",
        "estrada": "acidente_estrada",
        "acidente": "acidente_estrada",
        "hospital": "hospital_quarto",
        "clinica": "hospital_quarto",
        "cirurgia": "centro_cirurgico",
        "cadeia": "presidio_seguranca",
        "presidio": "presidio_seguranca",
        "cela": "presidio_seguranca",
        "bar": "bar_noturno",
        "balcao": "bar_noturno",
        "boutique": "provador_boutique",
        "provador": "provador_boutique",
        "predio": "predio_urbano",
        "cidade": "predio_urbano",
        "rua": "predio_urbano",
    }
    cen_key = alias_map.get(c_norm, c_norm)
    if cen_key not in CATALOGO_CENARIOS:
        cen_key = "mansao_luxo"

    cache_file = _CACHE_CENARIOS_DIR / f"cenario_{cen_key}.png"
    if not forcar_novo and cache_file.exists() and cache_file.stat().st_size > 5000:
        bgr = cv2.imread(str(cache_file), cv2.IMREAD_COLOR)
        if bgr is not None and bgr.shape[:2] == (H, W):
            return bgr

    # Gerar cenário novo pelo melhor motor especializado
    pil_gerado = _renderizar_cenario_nativo(cen_key)
    pil_final = _aplicar_vinheta_cinema(pil_gerado.resize((W, H), Image.Resampling.LANCZOS))
    bgr_out = cv2.cvtColor(np.array(pil_final.convert("RGB")), cv2.COLOR_RGB2BGR)

    # Gravar em cache
    try:
        cv2.imwrite(str(cache_file), bgr_out)
    except Exception:
        pass

    return bgr_out


def _renderizar_cenario_nativo(cen_key: str) -> Image.Image:
    """Invoca o motor 3D / vetorial correspondente para criar a maquete do cenário."""
    # 1. Three.js WebGL (se aplicável para cenários de luxo 3D ou skyline urbano)
    if cen_key in ("mansao_luxo", "sala", "predio_urbano"):
        try:
            from robots.render_3d_bridge import renderizar_imagem_3d
            tipo_3d = "predio" if cen_key == "predio_urbano" else "sala"
            temp_p = _CACHE_CENARIOS_DIR / f"_temp_3d_{tipo_3d}.png"
            if renderizar_imagem_3d(tipo=tipo_3d, caminho_saida=temp_p, largura=W, altura=H, mood="dusk"):
                if temp_p.exists():
                    im = Image.open(str(temp_p)).convert("RGB")
                    return im
        except Exception:
            pass

    # 2. Cenários Canônicos Refinados de Alto Padrão (Paris, Jato, Tóquio, Shinkansen, Bunker)
    try:
        from robots.renderizador_2d_canonico import (
            desenhar_cenario_cobertura,
            desenhar_cenario_hospital_procedural,
            desenhar_cenario_diretoria,
            desenhar_cenario_cofre,
            desenhar_cenario_paris_noturno,
            desenhar_cenario_jato_luxo,
            desenhar_cenario_toquio_neon,
            desenhar_cenario_shinkansen,
            desenhar_cenario_bunker_yakuza,
        )
        if cen_key == "palacete_paris":
            return desenhar_cenario_paris_noturno(0)
        elif cen_key == "jato_luxo":
            return desenhar_cenario_jato_luxo(0)
        elif cen_key == "toquio_neon":
            return desenhar_cenario_toquio_neon(0)
        elif cen_key == "shinkansen":
            return desenhar_cenario_shinkansen(0)
        elif cen_key == "bunker_yakuza":
            return desenhar_cenario_bunker_yakuza(0)
        elif cen_key == "cobertura_luxo":
            return desenhar_cenario_cobertura(0)
        elif cen_key == "diretoria_holding":
            return desenhar_cenario_diretoria(0)
        elif cen_key == "cofre_banco":
            return desenhar_cenario_cofre(0)
    except Exception:
        pass

    # 3. Cenários de Perspectiva 3D Completa (cenarios_3d.py)
    try:
        import robots.cenarios_3d as c3d
        mapa_c3d = {
            "escritorio_executivo": "escritorio",
            "mansao_luxo": "mansao",
            "quarto_luxo": "quarto",
            "sala_reuniao": "sala_reuniao",
            "interior_carro": "carro",
            "acidente_estrada": "acidente",
            "centro_cirurgico": "cirurgia",
            "hospital_quarto": "hospital",
            "presidio_seguranca": "cadeia",
            "bar_noturno": "bar",
            "provador_boutique": "provador",
            "elevador_luxo": "elevador",
            "cobertura_luxo": "cobertura",
        }
        alvo_c3d = mapa_c3d.get(cen_key, "mansao")
        return c3d.desenhar_cenario_3d(alvo_c3d)
    except Exception:
        pass

    # 4. Fallback Seguro (Cenário Corporativo com Gradiente e Moldura)
    bg = Image.new("RGB", (W, H), (18, 22, 34))
    d = ImageDraw.Draw(bg)
    for y in range(0, H, 16):
        prog = y / float(H)
        col = (int(22 + 40 * (1 - prog)), int(28 + 30 * (1 - prog)), int(44 + 20 * prog))
        d.rectangle([0, y, W, y + 16], fill=col)
    d.rectangle([0, int(H * 0.72), W, H], fill=(12, 14, 20))
    return bg


def pre_renderizar_todos_os_cenarios() -> dict[str, Path]:
    """Gera e salva em disco o catálogo completo de 21 cenários HD 1080x1920."""
    print(f"🎬 Iniciando pré-renderização de {len(CATALOGO_CENARIOS)} cenários completos HD...")
    resultados = {}
    for idx, cen_nome in enumerate(CATALOGO_CENARIOS, 1):
        print(f"  [{idx:02d}/{len(CATALOGO_CENARIOS):02d}] Renderizando cenário: '{cen_nome}'...", end=" ", flush=True)
        bgr = obter_cenario_completo(cen_nome, forcar_novo=False)
        out_p = _CACHE_CENARIOS_DIR / f"cenario_{cen_nome}.png"
        resultados[cen_nome] = out_p
        print(f"✅ OK ({out_p.stat().st_size / 1024:.1f} KB)")
    print(f"✨ Todos os {len(CATALOGO_CENARIOS)} cenários estão salvos e prontos em {_CACHE_CENARIOS_DIR}")
    return resultados


if __name__ == "__main__":
    pre_renderizar_todos_os_cenarios()
