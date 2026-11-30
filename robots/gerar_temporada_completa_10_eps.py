"""
Fábrica Automatizada da Temporada Completa de Novela 3D Ultra Realista (10 Episódios)
Canal: drama-shorts-play
Vozes Oficiais:
- Narrador / Protagonista Masculino: pt-BR-AntonioNeural (Voz padrão mandatória)
- Antagonista: pt-BR-AntonioNeural (pitch=-5%, tom mais grave e conspiratório)
- Personagem Feminina (Herdeira): pt-BR-FranciscaNeural (Voz feminina profissional)

Engenharia Viral dos 10 Episódios:
- Títulos magnéticos < 50 caracteres com palavra âncora
- Thumbnails nos frames 0..2
- CTAs de palavra única ("PARTE2", "PARTE3", ..., "FINAL")
- Metadados de 5 estrelas injetados em cada MP4
- Formato Vertical 9:16 (1080x1920)
- Diálogos diretos entre personagens (Eles falam com dublagem sincronizada)
"""

import os
import sys
import asyncio
import edge_tts
import subprocess
import json

BASE_DIR = r"c:\Users\Jhonatan\Documents\Creator Youtube"
CATALOGO_DIR = os.path.join(BASE_DIR, "assets", "catalogo_3d_realista")
SEASON_DIR = os.path.join(BASE_DIR, "assets", "temporada_1_novela_3d_realista")
OUT_3D = os.path.join(BASE_DIR, "assets", "novos_cenarios_3d")

VOZ_MASCULINA = "pt-BR-AntonioNeural"
VOZ_FEMININA = "pt-BR-FranciscaNeural"

# Definição dos 10 Episódios da Temporada 1: "O PREÇO DA TRAIÇÃO"
TEMPORADA_1 = [
    {
        "ep": 1,
        "titulo": "O GOLPE DE 50 MILHOES NA HOLDING",
        "cta": "PARTE2",
        "falas": [
            {"voz": VOZ_MASCULINA, "pitch": "+0Hz", "personagem": "avatar_3d_protagonista_confronto", "cenario": "cenario_3d_sala_reuniao_holding", "prop": "objeto_3d_laptop_holografico", "texto": "Eu avisei que desviar cinquenta milhões da nossa holding teria um preço imediato."},
            {"voz": VOZ_MASCULINA, "pitch": "-6Hz", "personagem": "avatar_3d_antagonista_serio", "cenario": "cenario_3d_sala_reuniao_holding", "prop": "objeto_3d_contrato_fraude", "texto": "Você não tem provas suficientes para me derrubar deste conselho."},
            {"voz": VOZ_FEMININA, "pitch": "+0Hz", "personagem": "avatar_3d_herdeira_determinada", "cenario": "cenario_3d_realista_1_escritorio_executivo", "prop": "objeto_3d_copo_whisky", "texto": "As provas estão assinadas por você. O confronto começa agora. Comente PARTE2."}
        ]
    },
    {
        "ep": 2,
        "titulo": "O TESTAMENTO SECRETO DO PATRIARCA",
        "cta": "PARTE3",
        "falas": [
            {"voz": VOZ_FEMININA, "pitch": "+0Hz", "personagem": "avatar_3d_herdeira_determinada", "cenario": "cenario_3d_realista_2_suite_bilionario", "prop": "objeto_3d_contrato_fraude", "texto": "Meu pai deixou uma cláusula secreta antes de ser internado às pressas."},
            {"voz": VOZ_MASCULINA, "pitch": "-6Hz", "personagem": "avatar_3d_antagonista_derrota", "cenario": "cenario_3d_hospital_uti_particular", "prop": "objeto_3d_mala_dinheiro", "texto": "Aquele velho não tinha lucidez para alterar o testamento da família!"},
            {"voz": VOZ_MASCULINA, "pitch": "+0Hz", "personagem": "avatar_3d_protagonista_explicando", "cenario": "cenario_3d_realista_1_escritorio_executivo", "prop": "objeto_3d_laptop_holografico", "texto": "Ele estava lúcido e deserdou você por completo. Comente PARTE3."}
        ]
    },
    {
        "ep": 3,
        "titulo": "A EMBOSCADA NO GALPAO NOTURNO",
        "cta": "PARTE4",
        "falas": [
            {"voz": VOZ_MASCULINA, "pitch": "-6Hz", "personagem": "avatar_3d_antagonista_serio", "cenario": "cenario_3d_galpao_clandestino_noturno", "prop": "objeto_3d_mala_dinheiro", "texto": "Entregue a maleta com as ações originais e talvez você saia vivo daqui."},
            {"voz": VOZ_MASCULINA, "pitch": "+0Hz", "personagem": "avatar_3d_protagonista_confronto", "cenario": "cenario_3d_galpao_clandestino_noturno", "prop": "objeto_3d_laptop_holografico", "texto": "Você subestimou a minha equipe de segurança blindada."},
            {"voz": VOZ_FEMININA, "pitch": "+0Hz", "personagem": "avatar_3d_herdeira_determinada", "cenario": "cenario_3d_galpao_clandestino_noturno", "prop": "objeto_3d_contrato_fraude", "texto": "A polícia já cercou o perímetro inteiro. Comente PARTE4."}
        ]
    },
    {
        "ep": 4,
        "titulo": "O INTERROGATORIO DA FRAUDE",
        "cta": "PARTE5",
        "falas": [
            {"voz": VOZ_MASCULINA, "pitch": "+0Hz", "personagem": "avatar_3d_advogado_confronto", "cenario": "cenario_3d_sala_interrogatorio_policial", "prop": "objeto_3d_contrato_fraude", "texto": "Confesse onde foi parar o dinheiro lavado nas contas das Bahamas."},
            {"voz": VOZ_MASCULINA, "pitch": "-6Hz", "personagem": "avatar_3d_antagonista_derrota", "cenario": "cenario_3d_sala_interrogatorio_policial", "prop": "objeto_3d_copo_whisky", "texto": "Eu não direi uma única palavra sem a presença do meu advogado particular!"},
            {"voz": VOZ_MASCULINA, "pitch": "+0Hz", "personagem": "avatar_3d_protagonista_explicando", "cenario": "cenario_3d_sala_interrogatorio_policial", "prop": "objeto_3d_laptop_holografico", "texto": "O seu advogado acaba de fechar um acordo contra você. Comente PARTE5."}
        ]
    },
    {
        "ep": 5,
        "titulo": "A FUGA NO JATO EXECUTIVO",
        "cta": "PARTE6",
        "falas": [
            {"voz": VOZ_MASCULINA, "pitch": "-6Hz", "personagem": "avatar_3d_antagonista_serio", "cenario": "cenario_3d_jato_privativo_interior", "prop": "objeto_3d_mala_dinheiro", "texto": "Piloto, decole imediatamente para a Suíça antes que congelem os fundos!"},
            {"voz": VOZ_MASCULINA, "pitch": "+0Hz", "personagem": "avatar_3d_protagonista_confronto", "cenario": "cenario_3d_jato_privativo_interior", "prop": "objeto_3d_laptop_holografico", "texto": "Este jato é de minha propriedade. Você não vai a lugar nenhum."},
            {"voz": VOZ_FEMININA, "pitch": "+0Hz", "personagem": "avatar_3d_herdeira_determinada", "cenario": "cenario_3d_jato_privativo_interior", "prop": "objeto_3d_contrato_fraude", "texto": "O espaço aéreo foi bloqueado por ordem judicial. Comente PARTE6."}
        ]
    },
    {
        "ep": 6,
        "titulo": "A REVELACAO NA UTI VIP",
        "cta": "PARTE7",
        "falas": [
            {"voz": VOZ_FEMININA, "pitch": "+0Hz", "personagem": "avatar_3d_herdeira_determinada", "cenario": "cenario_3d_hospital_uti_particular", "prop": "objeto_3d_contrato_fraude", "texto": "Pai, nós recuperamos os direitos de voto da empresa."},
            {"voz": VOZ_MASCULINA, "pitch": "+0Hz", "personagem": "avatar_3d_protagonista_explicando", "cenario": "cenario_3d_hospital_uti_particular", "prop": "objeto_3d_laptop_holografico", "texto": "O traidor acreditou que a sua internação era o fim do império."},
            {"voz": VOZ_MASCULINA, "pitch": "-6Hz", "personagem": "avatar_3d_antagonista_derrota", "cenario": "cenario_3d_hospital_uti_particular", "prop": "objeto_3d_copo_whisky", "texto": "Vocês nunca conseguirão provar nada no tribunal! Comente PARTE7."}
        ]
    },
    {
        "ep": 7,
        "titulo": "O JULGAMENTO DO MILENIO",
        "cta": "PARTE8",
        "falas": [
            {"voz": VOZ_MASCULINA, "pitch": "+0Hz", "personagem": "avatar_3d_juiz_solene", "cenario": "cenario_3d_realista_3_tribunal_julgamento", "prop": "objeto_3d_martelo_juiz", "texto": "Silêncio na corte. A acusação apresentará a gravação comprometedora."},
            {"voz": VOZ_MASCULINA, "pitch": "+0Hz", "personagem": "avatar_3d_advogado_confronto", "cenario": "cenario_3d_realista_3_tribunal_julgamento", "prop": "objeto_3d_contrato_fraude", "texto": "Nesta fita, o réu confessa detalhadamente o suborno aos diretores."},
            {"voz": VOZ_MASCULINA, "pitch": "-6Hz", "personagem": "avatar_3d_antagonista_choque", "cenario": "cenario_3d_realista_3_tribunal_julgamento", "prop": "objeto_3d_copo_whisky", "texto": "Isso é uma montagem forjada pelos meus inimigos! Comente PARTE8."}
        ]
    },
    {
        "ep": 8,
        "titulo": "A QUEDA DO IMPERIO RIVAL",
        "cta": "PARTE9",
        "falas": [
            {"voz": VOZ_MASCULINA, "pitch": "+0Hz", "personagem": "avatar_3d_juiz_solene", "cenario": "cenario_3d_realista_3_tribunal_julgamento", "prop": "objeto_3d_martelo_juiz", "texto": "Pela autoridade da corte, condeno o réu a vinte anos em regime fechado."},
            {"voz": VOZ_MASCULINA, "pitch": "-6Hz", "personagem": "avatar_3d_antagonista_derrota", "cenario": "cenario_3d_realista_3_tribunal_julgamento", "prop": "objeto_3d_contrato_fraude", "texto": "Não! Minha reputação e minhas contas foram destruídas!"},
            {"voz": VOZ_FEMININA, "pitch": "+0Hz", "personagem": "avatar_3d_herdeira_determinada", "cenario": "cenario_3d_realista_1_escritorio_executivo", "prop": "objeto_3d_copo_whisky", "texto": "A justiça foi feita para todos os colaboradores. Comente PARTE9."}
        ]
    },
    {
        "ep": 9,
        "titulo": "O RETORNO DO HERDEIRO LEGITIMO",
        "cta": "PARTE10",
        "falas": [
            {"voz": VOZ_MASCULINA, "pitch": "+0Hz", "personagem": "avatar_3d_protagonista_confronto", "cenario": "cenario_3d_realista_1_escritorio_executivo", "prop": "objeto_3d_laptop_holografico", "texto": "Hoje assumo a presidência absoluta da holding familiar."},
            {"voz": VOZ_FEMININA, "pitch": "+0Hz", "personagem": "avatar_3d_herdeira_determinada", "cenario": "cenario_3d_realista_1_escritorio_executivo", "prop": "objeto_3d_contrato_fraude", "texto": "Nenhum traidor jamais voltará a pisar nesta sala de diretoria."},
            {"voz": VOZ_MASCULINA, "pitch": "+0Hz", "personagem": "avatar_3d_protagonista_explicando", "cenario": "cenario_3d_realista_1_escritorio_executivo", "prop": "objeto_3d_copo_whisky", "texto": "Mas ainda restou um último segredo do patriarca. Comente PARTE10."}
        ]
    },
    {
        "ep": 10,
        "titulo": "A GRANDE REVELACAO FINAL",
        "cta": "FINAL",
        "falas": [
            {"voz": VOZ_FEMININA, "pitch": "+0Hz", "personagem": "avatar_3d_herdeira_determinada", "cenario": "cenario_3d_realista_2_suite_bilionario", "prop": "objeto_3d_contrato_fraude", "texto": "O testamento secreto guardava uma última surpresa para nossa família."},
            {"voz": VOZ_MASCULINA, "pitch": "+0Hz", "personagem": "avatar_3d_protagonista_confronto", "cenario": "cenario_3d_realista_2_suite_bilionario", "prop": "objeto_3d_mala_dinheiro", "texto": "Cinquenta por cento de todas as ações foram doadas para a fundação."},
            {"voz": VOZ_MASCULINA, "pitch": "+0Hz", "personagem": "avatar_3d_protagonista_explicando", "cenario": "cenario_3d_realista_1_escritorio_executivo", "prop": "objeto_3d_laptop_holografico", "texto": "A honra da nossa linhagem foi restaurada. Obrigado por assistir ao FINAL."}
        ]
    }
]

def resolver_caminho_cenario(nome):
    c1 = os.path.join(CATALOGO_DIR, "cenarios", f"{nome}.png")
    if os.path.exists(c1):
        return c1
    c2 = os.path.join(OUT_3D, f"{nome}.png")
    if os.path.exists(c2):
        return c2
    return os.path.join(CATALOGO_DIR, "cenarios", "cenario_3d_sala_reuniao_holding.png")

async def renderizar_episodio(ep_data):
    num_ep = ep_data["ep"]
    titulo = ep_data["titulo"]
    print(f"\n==========================================")
    print(f"🎬 RENDERIZANDO EPISÓDIO {num_ep}/10: {titulo}")
    print(f"==========================================")

    segmentos = []
    for f_idx, fala in enumerate(ep_data["falas"]):
        audio_file = os.path.join(SEASON_DIR, f"audio_ep{num_ep}_fala{f_idx+1}.mp3")
        seg_file = os.path.join(SEASON_DIR, f"seg_ep{num_ep}_fala{f_idx+1}.mp4")

        # Gerar áudio neural da fala
        comm = edge_tts.Communicate(fala["texto"], fala["voz"], pitch=fala.get("pitch", "+0Hz"), rate="+8%")
        await comm.save(audio_file)

        cenario = resolver_caminho_cenario(fala["cenario"])
        personagem = os.path.join(CATALOGO_DIR, "personagens_transparente", f"{fala['personagem']}_transparente.png")
        if not os.path.exists(personagem):
            personagem = os.path.join(CATALOGO_DIR, "personagens_transparente", "avatar_3d_protagonista_confronto_transparente.png")
        
        prop = os.path.join(CATALOGO_DIR, "objetos", f"{fala['prop']}.png")
        if not os.path.exists(prop):
            prop = os.path.join(CATALOGO_DIR, "objetos", "objeto_3d_laptop_holografico.png")

        # Composição em camadas: Cenário 3D + Avatar 3D + Prop 3D
        filtro = (
            "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920[bg];"
            "[1:v]scale=950:-1[av];"
            "[2:v]scale=380:-1[pr];"
            "[bg][av]overlay=(W-w)/2:H-h+50[layer1];"
            "[layer1][pr]overlay=80:H-h-250[v]"
        )

        cmd_seg = [
            "ffmpeg", "-y",
            "-loop", "1", "-i", cenario,
            "-loop", "1", "-i", personagem,
            "-loop", "1", "-i", prop,
            "-i", audio_file,
            "-filter_complex", filtro,
            "-map", "[v]",
            "-map", "3:a",
            "-c:v", "libx264",
            "-tune", "stillimage",
            "-c:a", "aac",
            "-b:a", "192k",
            "-pix_fmt", "yuv420p",
            "-shortest",
            seg_file
        ]
        subprocess.run(cmd_seg, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        segmentos.append(seg_file)

    # Concatenação das falas do episódio
    concat_txt = os.path.join(SEASON_DIR, f"concat_ep{num_ep}.txt")
    with open(concat_txt, "w", encoding="utf-8") as f:
        for s in segmentos:
            f.write(f"file '{s.replace('\\', '/')}'\n")

    video_ep_final = os.path.join(SEASON_DIR, f"episodio_{num_ep:02d}_3d_ultra_realista.mp4")
    cmd_concat = [
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0",
        "-i", concat_txt,
        "-c", "copy",
        video_ep_final
    ]
    subprocess.run(cmd_concat, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # Injeção de Metadados de 5 Estrelas
    sys.path.append(os.path.join(BASE_DIR, "robots"))
    from novela_regras_3d import injetar_metadados_5_estrelas_mp4
    injetar_metadados_5_estrelas_mp4(video_ep_final, titulo)
    print(f"✅ EPISÓDIO {num_ep:02d} CONCLUÍDO: {video_ep_final}")

async def renderizar_temporada_completa():
    print("🚀 INICIANDO PRODUÇÃO DA TEMPORADA 1 (10 EPISÓDIOS 3D ULTRA REALISTAS)")
    for ep in TEMPORADA_1:
        await renderizar_episodio(ep)
    print("\n🎉 TODA A TEMPORADA DE 10 EPISÓDIOS FOI RENDERIZADA COM SUCESSO!")

if __name__ == '__main__':
    asyncio.run(renderizar_temporada_completa())
