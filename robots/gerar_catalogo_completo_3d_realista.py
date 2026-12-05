"""
Fábrica de Geração em Massa do Catálogo 100% 3D Realista
Gera:
1. Personagens 3D Realistas (Avatares em corpo inteiro e meio-corpo, poses emotivas, com recorte alfa transparente)
2. Cenários 3D Realistas (1080x1920 vertical para YouTube Shorts)
3. Objetos & Props 3D Realistas (Itens de cena isolados com fundo transparente)
"""

import urllib.request
import json
import base64
import os
import sys
from pathlib import Path
from PIL import Image
import io
import rembg

# Credenciais da Cloudflare (Workers AI / FLUX) — NUNCA embutir valores aqui.
# O token anterior foi revogado pela Cloudflare em 05/12/2026 (exposição no
# GitHub) e nenhum valor pode voltar para o código. Fontes, nesta ordem:
#   1. variáveis de ambiente CLOUDFLARE_ACCOUNT_ID e CLOUDFLARE_API_TOKEN;
#   2. arquivo credentials/cloudflare.json (NUNCA versionado — ver .gitignore):
#      {"account_id": "...", "api_token": "..."}
# Sem credencial, chamar_flux() aborta com mensagem clara (sem expor valores).
def _carregar_credencial_cloudflare():
    account_id = (os.environ.get("CLOUDFLARE_ACCOUNT_ID") or "").strip()
    token = (os.environ.get("CLOUDFLARE_API_TOKEN") or "").strip()
    if not account_id or not token:
        try:
            base = Path(__file__).resolve().parent.parent / "credentials" / "cloudflare.json"
            dados = json.loads(base.read_text(encoding="utf-8"))
            account_id = account_id or str(dados.get("account_id") or "").strip()
            token = token or str(dados.get("api_token") or "").strip()
        except Exception:
            pass
    return account_id, token


ACCOUNT_ID, TOKEN = _carregar_credencial_cloudflare()
API_URL = f'https://api.cloudflare.com/client/v4/accounts/{ACCOUNT_ID}/ai/run/@cf/black-forest-labs/flux-1-schnell'

# --- 1. PERSONAGENS 3D REALISTAS (Avatares da Novela) ---
PERSONAGENS_3D = [
    {
        "id": "avatar_3d_protagonista_confronto",
        "nome": "Protagonista Bilionário (Pose de Confronto / Firme)",
        "prompt": "3D realistic hyper-detailed character render of a handsome 30-year-old billionaire CEO, full body standing pose, wearing tailored navy blue Italian suit, white crisp dress shirt, subtle dark silk tie, leather dress shoes, looking intensely at the camera with confident authoritative expression, crossing arms or pointing firmly, photorealistic 3D human model, octane render, unreal engine 5, 8k, raytracing, studio lighting on pure solid neutral gray background, clean edges, isolated character."
    },
    {
        "id": "avatar_3d_protagonista_explicando",
        "nome": "Protagonista Bilionário (Explicando / Gesticulando)",
        "prompt": "3D realistic hyper-detailed character render of a 30-year-old billionaire CEO, standing waist-up pose, wearing elegant charcoal luxury blazer, gesticulating with open hands explaining seriously, dynamic expressive posture, photorealistic 3D human model, octane render, raytracing, unreal engine 5, 8k, volumetric key lighting, pure solid gray background, isolated character."
    },
    {
        "id": "avatar_3d_protagonista_choque",
        "nome": "Protagonista Bilionário (Choque / Surpresa Revelação)",
        "prompt": "3D realistic hyper-detailed character render of a 30-year-old handsome male CEO, shock and disbelief expression, eyes wide, leaning back slightly in shock, hands raised in dramatic reaction, tailored dark suit, photorealistic 3D human model, octane render, 8k, unreal engine 5, raytracing, pure solid gray background, isolated character."
    },
    {
        "id": "avatar_3d_antagonista_serio",
        "nome": "Antagonista / Sócio Traidor (Olhar Frio / Conspirador)",
        "prompt": "3D realistic hyper-detailed character render of a 45-year-old wealthy rival businessman antagonist, wearing sharp black bespoke suit, gold cufflinks, cold calculating sinister smirk, standing confident pose with hands in pockets, photorealistic 3D human model, octane render, unreal engine 5, 8k, dramatic rim light, pure solid gray background, isolated character."
    },
    {
        "id": "avatar_3d_antagonista_derrota",
        "nome": "Antagonista (Pânico / Desmascarado)",
        "prompt": "3D realistic hyper-detailed character render of a 45-year-old corrupt executive, panic and sweat on face, nervous defensive posture, unbuttoned collar, trembling, photorealistic 3D human model, octane render, 8k, unreal engine 5, raytracing, pure solid gray background, isolated character."
    },
    {
        "id": "avatar_3d_herdeira_determinada",
        "nome": "Herdeira / Protagonista Feminina (Elegante e Firme)",
        "prompt": "3D realistic hyper-detailed character render of a stunning 28-year-old billionaire heiress, wearing haute couture emerald green blazer suit, diamond earrings, confident powerful gaze, standing elegant posture holding a leather document folder, photorealistic 3D female model, octane render, unreal engine 5, 8k, studio lighting, pure solid gray background, isolated character."
    },
    {
        "id": "avatar_3d_juiz_solene",
        "nome": "Juiz / Autoridade da Corte (Solene e Imparcial)",
        "prompt": "3D realistic hyper-detailed character render of a 55-year-old distinguished judge, wearing traditional black judicial robe, white shirt collar, stern solemn authoritative expression, standing straight pose holding a wooden judge gavel, photorealistic 3D human model, octane render, 8k, unreal engine 5, pure solid gray background, isolated character."
    },
    {
        "id": "avatar_3d_advogado_confronto",
        "nome": "Advogado Corporativo (Apresentando Provas)",
        "prompt": "3D realistic hyper-detailed character render of a sharp 35-year-old defense lawyer, wearing pinstripe gray three-piece suit, glasses, holding up a dossier envelope and pointing evidence, energetic intense pose, photorealistic 3D human model, octane render, 8k, unreal engine 5, pure solid gray background, isolated character."
    }
]

# --- 2. OBJETOS & PROPS 3D REALISTAS (Fundo Transparente para Sobreposições) ---
OBJETOS_3D = [
    {
        "id": "objeto_3d_martelo_juiz",
        "nome": "Martelo do Juiz (Gavel) em Madeira Nobre e Bronze",
        "prompt": "3D realistic render of a luxury ceremonial wooden judge gavel hammer resting on a circular sound block strike plate, dark polished walnut wood with brass engraved band, photorealistic 3D product render, octane render, raytracing, 8k, studio lighting, pure solid white background, isolated object."
    },
    {
        "id": "objeto_3d_contrato_fraude",
        "nome": "Dossiê com Contrato e Selo Vermelho Confidencial",
        "prompt": "3D realistic render of a thick legal confidential document dossier folder, red wax seal, gold stamp, scattered contract sheets with signature lines, photorealistic 3D asset, octane render, raytracing, 8k, studio lighting, pure solid white background, isolated object."
    },
    {
        "id": "objeto_3d_laptop_holografico",
        "nome": "Laptop Corporativo com Gráficos Financeiros",
        "prompt": "3D realistic render of a sleek titanium executive ultra-thin laptop open displaying glowing stock market candlestick charts and financial audit records, photorealistic 3D model, octane render, raytracing, 8k, studio lighting, pure solid white background, isolated object."
    },
    {
        "id": "objeto_3d_mala_dinheiro",
        "nome": "Maleta Blindada Aberta com Maços de Dólares",
        "prompt": "3D realistic render of a titanium briefcase opened on table revealing neat banded stacks of 100 dollar bills, photorealistic 3D asset, octane render, 8k, raytracing, studio lighting, pure solid white background, isolated object."
    },
    {
        "id": "objeto_3d_copo_whisky",
        "nome": "Copo de Cristal de Whisky com Cubos de Gelo",
        "prompt": "3D realistic render of a crystal tumbler glass filled with golden amber aged bourbon whiskey and square clear ice cubes with condensation droplets, photorealistic 3D asset, octane render, raytracing, 8k, pure solid white background, isolated object."
    }
]

# --- 3. CENÁRIOS 3D REALISTAS VERTICAIS (Shorts 9:16 - 1080x1920) ---
CENARIOS_3D_NOVOS = [
    {
        "id": "cenario_3d_sala_reuniao_holding",
        "nome": "Sala de Reunião da Holding com Mesa de Vidro e Telão",
        "prompt": "3D realistic architectural render of a high-tech corporate boardroom and executive conference room, vertical 9:16 aspect ratio, long frosted glass conference table reflecting ceiling lights, high-end ergonomic leather chairs, massive glowing wall screen showing company shares data, floor-to-ceiling glass windows overlooking illuminated skyscrapers, octane render, raytracing, unreal engine 5, 8k, cinematic moody lighting, empty room, no people."
    },
    {
        "id": "cenario_3d_sala_interrogatorio_policial",
        "nome": "Sala de Interrogatório Policial com Espelho Falso",
        "prompt": "3D realistic interior render of an intense police interrogation room, vertical 9:16 aspect ratio, steel metal table with two metal chairs, overhead hanging industrial lamp casting harsh shadows, one-way interrogation glass mirror, dark textured concrete walls, octane render, unreal engine 5, raytracing, 8k, dramatic noir lighting, empty room, no people."
    },
    {
        "id": "cenario_3d_jato_privativo_interior",
        "nome": "Interior de Cabine de Jato Executivo Privativo",
        "prompt": "3D realistic interior architectural render of an ultra-luxury private jet cabin, vertical 9:16 aspect ratio, cream leather reclining captain seats, polished burl wood folding table, oval airplane windows showing dramatic golden clouds outside, ceiling LED strip lights, plush carpet, octane render, unreal engine 5, raytracing, 8k, cinematic lighting, empty cabin, no people."
    },
    {
        "id": "cenario_3d_galpao_clandestino_noturno",
        "nome": "Galpão Portuário Noturno sob Feixe de Luz",
        "prompt": "3D realistic render of a dark industrial warehouse, vertical 9:16 aspect ratio, shipping containers, steel rafters, concrete floor with water puddles reflecting light, dramatic dusty spotlight beams cutting through darkness, mysterious thriller atmosphere, octane render, unreal engine 5, raytracing, 8k, empty room, no people."
    },
    {
        "id": "cenario_3d_hospital_uti_particular",
        "nome": "UTI Hospitalar de Alta Complexidade",
        "prompt": "3D realistic render of an ultra-modern private ICU hospital room, vertical 9:16 aspect ratio, clinical hospital bed, digital vital signs monitors glowing green and blue, IV drip stands, stainless steel medical equipment, large window with blinds showing rain, octane render, raytracing, unreal engine 5, 8k, clinical moody lighting, empty room, no people."
    }
]

def chamar_flux(prompt):
    """Executa a geração de imagem via FLUX-1-Schnell."""
    if not ACCOUNT_ID or not TOKEN:
        raise RuntimeError(
            "Credencial da Cloudflare ausente: defina CLOUDFLARE_ACCOUNT_ID e "
            "CLOUDFLARE_API_TOKEN no ambiente ou crie credentials/cloudflare.json "
            "com account_id e api_token. O token antigo foi revogado em 05/12/2026."
        )
    req = urllib.request.Request(
        API_URL,
        data=json.dumps({'prompt': prompt}).encode(),
        headers={
            'Authorization': f'Bearer {TOKEN}',
            'Content-Type': 'application/json'
        }
    )
    with urllib.request.urlopen(req) as resp:
        data = json.loads(resp.read().decode())
        img_bytes = base64.b64decode(data['result']['image'])
        return Image.open(io.BytesIO(img_bytes))

def formatar_vertical(img, target_w=1080, target_h=1920):
    """Enquadra e escala imagem para formato vertical 9:16."""
    ratio = max(target_w / img.width, target_h / img.height)
    new_w = int(img.width * ratio)
    new_h = int(img.height * ratio)
    img_high = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
    left = (new_w - target_w) // 2
    top = (new_h - target_h) // 2
    return img_high.crop((left, top, left + target_w, top + target_h))

def processar_catalogo():
    base_dir = r"assets\catalogo_3d_realista"
    p_dir = os.path.join(base_dir, "personagens")
    p_alpha_dir = os.path.join(base_dir, "personagens_transparente")
    o_dir = os.path.join(base_dir, "objetos")
    c_dir = os.path.join(base_dir, "cenarios")

    print("=== INICIANDO FÁBRICA DO CATÁLOGO 100% 3D REALISTA ===")

    # 1. Gerar Personagens 3D Realistas
    print("\n--- 1. Gerando Personagens 3D Realistas ---")
    for i, p in enumerate(PERSONAGENS_3D, 1):
        nome_arq = f"{p['id']}.png"
        out_jpg = os.path.join(p_dir, nome_arq)
        out_png_alpha = os.path.join(p_alpha_dir, f"{p['id']}_transparente.png")
        
        if os.path.exists(out_png_alpha) and os.path.getsize(out_png_alpha) > 100000:
            print(f"[{i}/{len(PERSONAGENS_3D)}] Já existe: {p['nome']}")
            continue

        print(f"[{i}/{len(PERSONAGENS_3D)}] Gerando: {p['nome']}...")
        img = chamar_flux(p['prompt'])
        img.save(out_jpg, quality=95)
        
        # Recortar fundo com rembg para gerar PNG com canal Alpha transparente
        print(f"   -> Removendo fundo e gerando transparência 3D...")
        with open(out_jpg, 'rb') as f:
            input_bytes = f.read()
            output_bytes = rembg.remove(input_bytes)
            with open(out_png_alpha, 'wb') as out_f:
                out_f.write(output_bytes)
        print(f"   [OK] Personagem Transparente: {out_png_alpha}")

    # 2. Gerar Objetos 3D Realistas Isolados
    print("\n--- 2. Gerando Objetos / Props 3D Realistas ---")
    for i, o in enumerate(OBJETOS_3D, 1):
        out_obj = os.path.join(o_dir, f"{o['id']}.png")
        if os.path.exists(out_obj) and os.path.getsize(out_obj) > 100000:
            print(f"[{i}/{len(OBJETOS_3D)}] Já existe: {o['nome']}")
            continue

        print(f"[{i}/{len(OBJETOS_3D)}] Gerando: {o['nome']}...")
        img = chamar_flux(o['prompt'])
        temp_jpg = os.path.join(o_dir, f"temp_{o['id']}.png")
        img.save(temp_jpg, quality=95)
        
        # Recortar com transparência
        with open(temp_jpg, 'rb') as f:
            out_bytes = rembg.remove(f.read())
            with open(out_obj, 'wb') as out_f:
                out_f.write(out_bytes)
        if os.path.exists(temp_jpg):
            os.remove(temp_jpg)
        print(f"   [OK] Objeto 3D Transparente: {out_obj}")

    # 3. Gerar Cenários 3D Realistas Verticais
    print("\n--- 3. Gerando Cenários 3D Realistas Verticais (1080x1920) ---")
    for i, c in enumerate(CENARIOS_3D_NOVOS, 1):
        out_cen = os.path.join(c_dir, f"{c['id']}.png")
        if os.path.exists(out_cen) and os.path.getsize(out_cen) > 100000:
            print(f"[{i}/{len(CENARIOS_3D_NOVOS)}] Já existe: {c['nome']}")
            continue

        print(f"[{i}/{len(CENARIOS_3D_NOVOS)}] Gerando: {c['nome']}...")
        img = chamar_flux(c['prompt'])
        img_vert = formatar_vertical(img, 1080, 1920)
        img_vert.save(out_cen, quality=95)
        print(f"   [OK] Cenário Vertical 3D: {out_cen}")

    print("\n=== CATÁLOGO 100% 3D REALISTA CONCLUÍDO COM SUCESSO ===")

if __name__ == '__main__':
    processar_catalogo()
