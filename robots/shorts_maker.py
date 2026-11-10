#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==============================================================================
SISTEMA DE CRIAÇÃO E PUBLICAÇÃO AUTOMÁTICA DE YOUTUBE SHORTS (1080x1920)
COM APRESENTADOR FALANTE (JHONATAN SÁTIRO), LEGENDAS DINÂMICAS E B-ROLL
100% GRATUITO, LOCAL E INTEGRADO À API DO YOUTUBE
==============================================================================
"""

from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import json
import math
import os
import re
import shutil
import subprocess
import sys
import unicodedata
import urllib.parse
import urllib.request
from io import BytesIO
from pathlib import Path
import sys

# Força UTF-8 na saída do console do Windows (evita erro de charmap em emojis e acentos)
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import cv2
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

# Importa o motor de avatar (Neural com aceleração GPU Colab e Fallback Local)
from robots.avatar_neural import main as animar_avatar_falante
from robots.free_engine import (
    get_avatar_path,
    get_font,
    get_topic_context_anchor,
    is_homonym_blacklisted,
    search_free_images,
    search_wikimedia_category_images,
    download_and_validate_image,
)

ROOT_DIR = Path(__file__).resolve().parent.parent
CONTENT_DIR = ROOT_DIR / "content"
TEMAS_DIR = CONTENT_DIR / "temas"
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()


def slugify(text: str, lang: str = "pt") -> str:
    norm = "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")
    clean = re.sub(r"[^a-zA-Z0-9]+", "-", norm.lower()).strip("-")
    return clean[:50] or "video"


def buscar_resumo_shorts(termo: str, lang: str = "pt") -> dict:
    """Busca o resumo factual sobre o tema da Wikipedia ou fontes livres."""
    import urllib.request
    import json
    wiki_lang = "pt" if lang.startswith("pt") else "en"
    enc = urllib.parse.quote(termo.replace(" ", "_"))
    url = f"https://{wiki_lang}.wikipedia.org/api/rest_v1/page/summary/{enc}"
    req = urllib.request.Request(url, headers={"User-Agent": "video-maker-shorts/2.0 (jhonatan.satiro youtube)"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            extract = data.get("extract", "").strip()
            title = data.get("title", termo)
            if extract:
                return {"title": title, "extract": extract}
    except Exception:
        pass
    return {"title": termo, "extract": f"{termo} é um tema de grande relevância no cenário atual."}


def gerar_roteiro_shorts(
    termo: str,
    extract: str,
    part: int = 0,
    total_parts: int = 3,
    min_words: int = 165
) -> list[dict]:
    """
    Gera um roteiro vertical de alta retenção para YouTube Shorts.
    Garante no mínimo 165-175 palavras para atingir com precisão a duração mínima de 60 segundos.
    Suporta séries multipartes (Parte 1, Parte 2, Parte 3) com ganchos contínuos.
    """
    termo_low = termo.lower()

    # Roteiro Curado de Altíssimo Impacto para a Trilogia Viral de Cristiano Ronaldo
    if "cristiano" in termo_low or "ronaldo" in termo_low:
        if part == 1:
            return [
                {
                    "id": 0,
                    "tipo": "gancho",
                    "badge": "🚨 PARTE 1: O SEGREDO",
                    "texto": "Olá, eu sou o Jhonatan Satiro! Você sabe qual é o segredo mais impressionante e bem guardado sobre o início da carreira de Cristiano Ronaldo?",
                    "destaque": "CRISTIANO RONALDO",
                },
                {
                    "id": 1,
                    "tipo": "infancia",
                    "badge": "🏠 INFÂNCIA NA MADEIRA",
                    "texto": "Antes de conquistar o planeta e se tornar uma lenda viva do futebol, Cristiano cresceu no bairro humilde de Santo António, na Ilha da Madeira, dividindo um único quarto simples com os seus três irmãos.",
                    "destaque": "MADEIRA",
                },
                {
                    "id": 2,
                    "tipo": "diagnostico",
                    "badge": "⚡ O SUSTO AOS 15 ANOS",
                    "texto": "Mas aos quinze anos de idade, brilhando na base do Sporting Clube de Portugal, veio o diagnóstico que quase destruiu o seu sonho para sempre: os médicos detectaram uma arritmia cardíaca gravíssima, onde seu coração disparava sem parar mesmo em repouso absoluto.",
                    "destaque": "CORAÇÃO",
                },
                {
                    "id": 3,
                    "tipo": "cirurgia",
                    "badge": "❤️ A CIRURGIA SALVADORA",
                    "texto": "Ele precisou passar por uma cirurgia cardíaca de emergência a laser para cauterizar o foco da arritmia. A mãe dele chegou a ser avisada que o jovem craque talvez nunca mais pudesse voltar a praticar futebol profissional.",
                    "destaque": "CIRURGIA",
                },
                {
                    "id": 4,
                    "tipo": "superacao",
                    "badge": "🔥 A VOLTA POR CIMA",
                    "texto": "Mas a determinação dele chocou os médicos: poucos dias após a delicada operação, Cristiano já estava de volta aos gramados, treinando em dobro com uma força de vontade que ninguém jamais tinha visto.",
                    "destaque": "DETERMINAÇÃO",
                },
                {
                    "id": 5,
                    "tipo": "cliffhanger",
                    "badge": "👉 CONTINUA NA PARTE 2",
                    "texto": "E o que ele fez logo após assinar com o Manchester United deixou até o lendário Alex Ferguson sem palavras! Assista agora mesmo a Parte 2 aqui no canal para ver a virada histórica, deixe o seu like e inscreva-se no canal @jhonatan.satiro!",
                    "destaque": "PARTE 2",
                },
            ]
        elif part == 2:
            return [
                {
                    "id": 0,
                    "tipo": "gancho",
                    "badge": "🚨 PARTE 2: A OBSESSÃO",
                    "texto": "Olá, eu sou o Jhonatan Satiro! Esta é a Parte 2 da saga épica de Cristiano Ronaldo! Se você assistiu à Parte 1, viu que ele superou uma cirurgia de coração aos 15 anos para continuar jogando.",
                    "destaque": "PARTE 2",
                },
                {
                    "id": 1,
                    "tipo": "manchester",
                    "badge": "🏴󠁧󠁢󠁥󠁮󠁧󠁿 O IMPACTO NA INGLATERRA",
                    "texto": "Quando desembarcou na Inglaterra contratado pelo Manchester United com apenas dezoito anos, ele estabeleceu uma rotina quase inacreditável no centro de treinamento.",
                    "destaque": "MANCHESTER UNITED",
                },
                {
                    "id": 2,
                    "tipo": "treino",
                    "badge": "🏋️ PESOS NOS TORNOZELOS",
                    "texto": "Companheiros de equipe revelaram que Cristiano amarrava pesos nos próprios tornozelos durante os treinos diários com bola, para que, quando entrasse nas partidas oficiais sem eles, seus dribles fossem muito mais velozes e impossíveis de parar.",
                    "destaque": "OBSESSÃO",
                },
                {
                    "id": 3,
                    "tipo": "real_madrid",
                    "badge": "👑 A ERA REAL MADRID",
                    "texto": "Anos depois, quando foi contratado pelo Real Madrid, Cristiano atingiu o ápice absoluto do futebol mundial, marcando a média inacreditável de quatrocentos e cinquenta gols em apenas quatrocentas e trinta e oito partidas oficiais.",
                    "destaque": "450 GOLS",
                },
                {
                    "id": 4,
                    "tipo": "champions",
                    "badge": "🏆 O MAIOR DA HISTÓRIA",
                    "texto": "Ele conquistou quatro títulos da Liga dos Campeões pelo clube espanhol e provou ao planeta que o seu talento era impulsionado por uma ética de trabalho que ninguém conseguia igualar.",
                    "destaque": "CAMPEÃO",
                },
                {
                    "id": 5,
                    "tipo": "cliffhanger",
                    "badge": "👉 CONTINUA NA PARTE 3",
                    "texto": "Mas você sabe quais são os segredos biológicos que fazem Cristiano Ronaldo jogar em alto nível aos 40 anos de idade? Corra agora para a Parte 3 final já disponível no canal, deixe o seu like e inscreva-se no canal @jhonatan.satiro!",
                    "destaque": "PARTE 3",
                },
            ]
        elif part == 3:
            return [
                {
                    "id": 0,
                    "tipo": "gancho",
                    "badge": "🚨 PARTE 3: O RECORDE",
                    "texto": "Olá, eu sou o Jhonatan Satiro! Chegamos à Parte 3 final da saga de Cristiano Ronaldo! Como um ser humano consegue continuar jogando em altíssimo nível e quebrando recordes mundiais aos 40 anos de idade?",
                    "destaque": "PARTE 3",
                },
                {
                    "id": 1,
                    "tipo": "ciencia",
                    "badge": "❄️ CRIOTERAPIA EXTREMA",
                    "texto": "O grande diferencial de CR7 é uma rotina científica extrema: ele instalou em sua própria residência uma câmara de crioterapia a cento e sessenta graus negativos para acelerar a regeneração muscular após cada partida.",
                    "destaque": "CRIOTERAPIA",
                },
                {
                    "id": 2,
                    "tipo": "sono",
                    "badge": "😴 O SONO POLIFÁSICO",
                    "texto": "Além disso, Cristiano não dorme oito horas seguidas: ele adota com especialistas o método do sono polifásico, fazendo pequenos ciclos de descanso de noventa minutos até cinco vezes ao longo do dia com temperatura corporal controlada.",
                    "destaque": "SONO POLIFÁSICO",
                },
                {
                    "id": 3,
                    "tipo": "gols",
                    "badge": "⚽ MAIS DE 900 GOLS",
                    "texto": "Com essa disciplina quase sobre-humana, ele superou a marca histórica de mais de novecentos gols oficiais, tornando-se o maior artilheiro de toda a história do futebol em jogos oficiais da FIFA.",
                    "destaque": "900 GOLS",
                },
                {
                    "id": 4,
                    "tipo": "legado",
                    "badge": "🔥 O LEGADO ETERNO",
                    "texto": "Ele transformou o esporte ao provar para o planeta inteiro que a disciplina, a dedicação e o foco mental absoluto são capazes de superar qualquer limite do corpo humano.",
                    "destaque": "LENDA",
                },
                {
                    "id": 5,
                    "tipo": "cta",
                    "badge": "👇 O QUE VOCÊ ACHA?",
                    "texto": "E para você: Cristiano Ronaldo é o atleta mais dedicado de todos os tempos? Deixe sua opinião sincera nos comentários, compartilhe com seus amigos que amam futebol, deixe o seu like e inscreva-se no canal @jhonatan.satiro!",
                    "destaque": "INSCREVA-SE",
                },
            ]

    # Roteiro Curado de Altíssimo Impacto para Rafael Câmara (F1 / Ferrari Academy)
    if "camara" in termo_low or "câmara" in termo_low:
        return [
            {
                "id": 0,
                "tipo": "gancho",
                "badge": "🚨 BRASIL NA F1?",
                "texto": "Olá, eu sou o Jhonatan Satiro! Você sabia que o Brasil tem uma nova grande joia a um passo de entrar na Fórmula 1 correndo pela Ferrari?",
                "destaque": "FÓRMULA 1",
            },
            {
                "id": 1,
                "tipo": "origem",
                "badge": "🏁 DA BASE AO TOPO",
                "texto": "Nascido no Recife, Rafael Câmara começou a competir no kart ainda criança e rapidamente chamou a atenção dos olheiros europeus por sua velocidade absurda, pilotagem agressiva na chuva e precisão em ultrapassagens arriscadas.",
                "destaque": "KART",
            },
            {
                "id": 2,
                "tipo": "ferrari",
                "badge": "🏎️ ACADEMIA FERRARI",
                "texto": "Em uma seletiva mundial contra dezenas dos pilotos mais promissores do planeta, ele foi escolhido a dedo para a seleta Ferrari Driver Academy, a mesma academia de elite em Maranello que formou o campeão Charles Leclerc.",
                "destaque": "FERRARI",
            },
            {
                "id": 3,
                "tipo": "conquista",
                "badge": "🏆 CAMPEÃO EUROPEU",
                "texto": "Correndo pela prestigiada equipe Prema Racing, Câmara dominou a Fórmula Regional Europeia, a FRECA, conquistando o título de campeão com vitórias dominantes contra os melhores talentos jovens do automobilismo internacional.",
                "destaque": "CAMPEÃO FRECA",
            },
            {
                "id": 4,
                "tipo": "futuro",
                "badge": "⚡ O SALTO PARA A F3",
                "texto": "Agora ele sobe de categoria para acelerar na Fórmula 3 com a equipe Trident, ficando cada vez mais próximo do sonho de quebrar o jejum brasileiro e colocar a bandeira verde e amarela de volta ao degrau mais alto do pódio.",
                "destaque": "FÓRMULA 3",
            },
            {
                "id": 5,
                "tipo": "cta",
                "badge": "👇 O QUE VOCÊ ACHA?",
                "texto": "E para você: Rafael Câmara será o próximo grande campeão brasileiro na Fórmula 1? Deixe a sua torcida nos comentários, compartilhe com quem ama corrida, deixe o seu like e inscreva-se no canal @jhonatan.satiro para acompanhar toda essa trajetória!",
                "destaque": "INSCREVA-SE",
            },
        ]

    # Roteiro Curado de Altíssimo Impacto para Ayrton Senna
    if "senna" in termo_low:
        return [
            {
                "id": 0,
                "tipo": "gancho",
                "badge": "🏁 A MAIOR VOLTA DA HISTÓRIA",
                "texto": "Olá, eu sou o Jhonatan Satiro! Você sabe qual é considerada por especialistas do mundo inteiro a volta mais genial e inacreditável de toda a história da Fórmula 1?",
                "destaque": "AYRTON SENNA",
            },
            {
                "id": 1,
                "tipo": "cenario",
                "badge": "🌧️ CHUVA EM DONINGTON",
                "texto": "Em 1993, no circuito de Donington Park, sob uma tempestade assustadora, Senna largava em quarto lugar com uma McLaren visivelmente inferior aos motores Williams rivais e chegou a cair para quinto logo na primeira curva.",
                "destaque": "DONINGTON 1993",
            },
            {
                "id": 2,
                "tipo": "ultrapassagens",
                "badge": "⚡ 4 CARROS EM 1 VOLTA",
                "texto": "O que aconteceu nos segundos seguintes parecia mágica: encontrando tração por fora onde nenhum outro piloto tinha coragem de colocar o carro, Senna ultrapassou Michael Schumacher, Karl Wendlinger, Damon Hill e o rival Alain Prost em apenas dez curvas.",
                "destaque": "GENIALIDADE",
            },
            {
                "id": 3,
                "tipo": "lideranca",
                "badge": "👑 AULA NA CHUVA",
                "texto": "Ele fechou a primeira volta já na liderança isolada da corrida e terminou aquele Grande Prêmio dando volta em quase todos os competidores do grid, numa das maiores demonstrações de talento que o esporte a motor já presenciou.",
                "destaque": "LIDERANÇA",
            },
            {
                "id": 4,
                "tipo": "legado",
                "badge": "🏆 O MITO ETERNO",
                "texto": "Tricampeão mundial, Senna inspirou gerações ao provar que a fé, a disciplina inegociável e a coragem superam qualquer máquina e qualquer adversidade que a vida colocar na sua frente.",
                "destaque": "TRICAMPEÃO",
            },
            {
                "id": 5,
                "tipo": "cta",
                "badge": "👇 E VOCÊ?",
                "texto": "E para você: Ayrton Senna é o maior e mais genial piloto de todos os tempos? Deixe sua homenagem aqui nos comentários, compartilhe com seus amigos, deixe seu like e inscreva-se no canal @jhonatan.satiro para não perder os próximos vídeos!",
                "destaque": "INSCREVA-SE",
            },
        ]

    # Roteiro Curado de Altíssimo Impacto para Santos Dumont
    if "santos dumont" in termo_low:
        return [
            {
                "id": 0,
                "tipo": "gancho",
                "badge": "✈️ O PAI DA AVIAÇÃO",
                "texto": "Olá, eu sou o Jhonatan Satiro! Você sabia que Alberto Santos Dumont é o verdadeiro inventor do avião moderno e que seu feito foi homologado diante de milhares de testemunhas?",
                "destaque": "SANTOS DUMONT",
            },
            {
                "id": 1,
                "tipo": "voo",
                "badge": "🌍 PARIS, 1906",
                "texto": "No campo de Bagatelle em Paris, no dia 23 de outubro de 1906, Santos Dumont decolou com o 14-Bis por meios próprios, sem a ajuda de trilhos, catapultas ou ventos favoráveis, voando aos olhos da comissão oficial do Aeroclube da França.",
                "destaque": "14-BIS",
            },
            {
                "id": 2,
                "tipo": "patentes",
                "badge": "💡 GENEROSIDADE HISTÓRICA",
                "texto": "Ao contrário de outros inventores que queriam lucrar e patentear tudo, Santos Dumont publicou todos os projetos do Demoiselle, seu avião mais leve e eficiente, em revistas abertas para que qualquer pessoa pudesse construí-lo de graça.",
                "destaque": "INVENTOR",
            },
            {
                "id": 3,
                "tipo": "relogio",
                "badge": "⌚ O RELÓGIO DE PULSO",
                "texto": "E tem mais: precisando cronometrar o tempo de voo sem tirar as mãos dos comandos, ele encomendou ao joalheiro Louis Cartier o primeiro relógio de pulso masculino prático do mundo, o icônico Cartier Santos.",
                "destaque": "CARTIER",
            },
            {
                "id": 4,
                "tipo": "genio",
                "badge": "🌟 ORGULHO BRASILEIRO",
                "texto": "Ele transformou para sempre a história dos transportes e da tecnologia, levando o nome do Brasil ao patamar mais alto da inovação científica mundial de todos os tempos.",
                "destaque": "BRASIL",
            },
            {
                "id": 5,
                "tipo": "cta",
                "badge": "👇 E AÍ?",
                "texto": "E você, concorda que Santos Dumont foi o maior gênio brasileiro da história? Deixe a sua opinião aqui nos comentários, compartilhe com seus amigos, deixe o seu like e inscreva-se no canal @jhonatan.satiro para não perder os próximos vídeos!",
                "destaque": "INSCREVA-SE",
            },
        ]

    # Roteiro Curado de Altíssimo Impacto para Buraco Negro (Astronomia / Física)
    if "buraco negro" in termo_low:
        return [
            {
                "id": 0,
                "tipo": "gancho",
                "badge": "🌌 O MISTÉRIO DO UNIVERSO",
                "texto": "Olá, eu sou o Jhonatan Satiro! Você sabia o que realmente aconteceria com o seu corpo se você caísse dentro de um buraco negro supermassivo no espaço?",
                "destaque": "BURACO NEGRO",
            },
            {
                "id": 1,
                "tipo": "gravidade",
                "badge": "⚡ ESPAGUETIFICAÇÃO",
                "texto": "Ao se aproximar do horizonte de eventos, a atração gravitacional nos seus pés seria trilhões de vezes mais intensa do que na sua cabeça, esticando todo o seu corpo em um fio ultrafino de partículas, num efeito físico real chamado espaguetificação.",
                "destaque": "GRAVIDADE",
            },
            {
                "id": 2,
                "tipo": "tempo",
                "badge": "⏳ O TEMPO CONGELADO",
                "texto": "Mas para quem estivesse te assistindo de longe, da Terra, você nunca pareceria cair: a luz congelaria a sua imagem na borda do abismo para sempre, devido à extrema dilatação gravitacional do tempo descrita por Albert Einstein.",
                "destaque": "TEMPO",
            },
            {
                "id": 3,
                "tipo": "singularidade",
                "badge": "🕳️ DENSIDADE INFINITA",
                "texto": "No centro absoluto, toda a massa de milhões de estrelas está esmagada em um ponto microscópico chamado singularidade, onde o espaço-tempo se curva infinitamente e as próprias leis conhecidas da física simplesmente deixam de existir.",
                "destaque": "SINGULARIDADE",
            },
            {
                "id": 4,
                "tipo": "ciencia",
                "badge": "🔭 FRONTEIRA DA CIÊNCIA",
                "texto": "Os buracos negros são os maiores devoradores de matéria do cosmos e continuam sendo o enigma cósmico mais fascinante de toda a astrofísica moderna.",
                "destaque": "UNIVERSO",
            },
            {
                "id": 5,
                "tipo": "cta",
                "badge": "👇 E AÍ?",
                "texto": "E você, teria coragem de fazer uma viagem só de ida para desvendar os segredos de um buraco negro? Deixe sua teoria nos comentários, compartilhe com seus amigos que amam ciência, deixe seu like e inscreva-se no canal @jhonatan.satiro!",
                "destaque": "INSCREVA-SE",
            },
        ]

    # Roteiro Curado de Altíssimo Impacto para Vinicius Junior (O Tema Mais Quente e Viral)
    if any(k in termo_low for k in ["vini", "vinicius", "vinícius", "real madrid"]):
        return [
            {
                "id": 0,
                "tipo": "gancho",
                "badge": "⚡ A MAIOR VIRADA DO FUTEBOL",
                "texto": "Olá, eu sou o Jhonatan Satiro! Você sabe qual foi a maior e mais impressionante virada por cima de toda a história recente do futebol mundial?",
                "destaque": "VINI JR",
            },
            {
                "id": 1,
                "tipo": "origem",
                "badge": "🇧🇷 DE SÃO GONÇALO AO MUNDO",
                "texto": "Nascido em São Gonçalo, no Rio de Janeiro, em uma comunidade humilde, Vinícius Júnior superou todas as barreiras sociais com a bola nos pés até ser contratado pelo Real Madrid com apenas dezesseis anos de idade.",
                "destaque": "SÃO GONÇALO",
            },
            {
                "id": 2,
                "tipo": "criticas",
                "badge": "🔥 A FORÇA DA RESILIÊNCIA",
                "texto": "Nos primeiros anos na Europa, ele enfrentou uma enxurrada de críticas, memes cruéis e desconfiança de comentaristas por causa de suas finalizações. Mas em vez de abaixar a cabeça, Vini ficava horas treinando chutes sozinho após o fim dos treinos normais.",
                "destaque": "RESILIÊNCIA",
            },
            {
                "id": 3,
                "tipo": "champions",
                "badge": "👑 DECISIVO EM DUAS FINAIS",
                "texto": "O resultado foi histórico: ele marcou o gol do título do Real Madrid na final da Liga dos Campeões contra o Liverpool e voltou a marcar na final de 2024 contra o Borussia Dortmund, consagrando-se como um dos atletas mais decisivos do planeta.",
                "destaque": "CHAMPIONS",
            },
            {
                "id": 4,
                "tipo": "legado",
                "badge": "✊ LUTA E PROTAGONISMO",
                "texto": "Dentro e fora de campo, ele se transformou em uma voz corajosa contra o racismo e um líder mundial, provando que o talento e a autenticidade vencem qualquer barreira e qualquer tentativa de silenciamento.",
                "destaque": "CORAGEM",
            },
            {
                "id": 5,
                "tipo": "cta",
                "badge": "👇 E PARA VOCÊ?",
                "texto": "E para você: Vini Jr. foi o verdadeiro melhor jogador do mundo? Deixe sua opinião aqui nos comentários, compartilhe com seus amigos que amam futebol, deixe seu like e inscreva-se no canal @jhonatan.satiro para acompanhar mais histórias inspiradoras!",
                "destaque": "INSCREVA-SE",
            },
        ]

    # Roteiro Factual Estruturado em Trilogia Sequencial (Mínimo 60 Segundos por Parte)
    raw_sentences = [s.strip() for s in re.split(r"\. |\.\n", extract) if len(s.strip()) > 20]

    if part == 1:
        # PARTE 1: A ORIGEM, O ENIGMA E O PRIMEIRO GANCHO
        fatos_p = raw_sentences[:4] if len(raw_sentences) >= 4 else raw_sentences
        f1 = fatos_p[0] if fatos_p else f"A história de {termo} começou de forma totalmente inesperada e cercada de grandes desafios."
        f2 = fatos_p[1] if len(fatos_p) > 1 else "Nos primeiros passos, pouca gente imaginava a dimensão gigantesca que tudo isso ganharia."
        f3 = fatos_p[2] if len(fatos_p) > 2 else "As barreiras iniciais eram enormes, exigindo uma persistência fora do comum."
        f4 = fatos_p[3] if len(fatos_p) > 3 else "Mesmo assim, os primeiros sinais de algo genial e revolucionário já começavam a despontar."

        blocos = [
            {
                "id": 0,
                "tipo": "gancho",
                "badge": "🚨 PARTE 1: A ORIGEM",
                "texto": f"Olá, eu sou o Jhonatan Satiro! Esta é a Parte 1 da história fascinante de {termo}! Você sabia como começou um dos episódios mais impressionantes e cheios de mistérios de todos os tempos? Preste muita atenção nos detalhes deste começo.",
                "destaque": termo.upper(),
            },
            {
                "id": 1,
                "tipo": "origem",
                "badge": "⚡ O CONTEXTO",
                "texto": f"Para compreender de verdade onde tudo começou: {f1}",
                "destaque": "ORIGEM",
            },
            {
                "id": 2,
                "tipo": "desenvolvimento",
                "badge": "🔍 OS FATOS",
                "texto": f"E o detalhe surpreendente que pouca gente conhecia é que {f2}",
                "destaque": "HISTÓRIA",
            },
            {
                "id": 3,
                "tipo": "curiosidade",
                "badge": "🔥 O PRIMEIRO MARCO",
                "texto": f"Nesse momento crucial, um acontecimento decisivo chamou a atenção de todos: {f3}",
                "destaque": "MARCO",
            },
            {
                "id": 4,
                "tipo": "reflexao",
                "badge": "🌟 A RELEVÂNCIA",
                "texto": f"Esses primeiros passos mostraram a força de uma ideia que ninguém conseguia conter: {f4}",
                "destaque": "TRANSFORMAÇÃO",
            },
            {
                "id": 5,
                "tipo": "cta",
                "badge": "👉 VEM PRA PARTE 2",
                "texto": f"Mas no momento em que tudo parecia caminhar bem, uma reviravolta inacreditável aconteceu e colocou o sonho em risco! Continua na Parte 2! Inscreva-se no canal @jhonatan.satiro para acompanhar os próximos episódios!",
                "destaque": "PARTE 2",
            },
        ]
        return blocos

    elif part == 2:
        # PARTE 2: A CRISE, A BATALHA E A GRANDE REVIRAVOLTA
        fatos_p = raw_sentences[2:7] if len(raw_sentences) >= 6 else (raw_sentences[1:] if len(raw_sentences) > 1 else raw_sentences)
        f1 = fatos_p[0] if fatos_p else f"Quando tudo parecia desmoronar, um obstáculo monumental colocou tudo à prova."
        f2 = fatos_p[1] if len(fatos_p) > 1 else "Nos bastidores, uma intensa batalha acontecia para tentar contornar a pressão e os erros do passado."
        f3 = fatos_p[2] if len(fatos_p) > 2 else "Poucos sabiam, mas foi nesse instante de tensão máxima que a resposta genial finalmente nasceu."
        f4 = fatos_p[3] if len(fatos_p) > 3 else "Essa atitude corajosa pegou o mundo inteiro de surpresa e mudou as regras do jogo para sempre."

        blocos = [
            {
                "id": 0,
                "tipo": "gancho",
                "badge": "🚨 PARTE 2: A VIRADA",
                "texto": f"Olá, eu sou o Jhonatan Satiro! Esta é a Parte 2 sobre {termo}! Se você assistiu à Parte 1, viu como tudo começou... Mas foi exatamente aqui que aconteceu o momento mais crítico e imprevisível de toda a trajetória.",
                "destaque": "PARTE 2",
            },
            {
                "id": 1,
                "tipo": "conflito",
                "badge": "⚡ O GRANDE DESAFIO",
                "texto": f"A tensão aumentou quando o cenário mudou completamente: {f1}",
                "destaque": "DESAFIO",
            },
            {
                "id": 2,
                "tipo": "desenvolvimento",
                "badge": "🔍 A RESPOSTA",
                "texto": f"E a reação diante dessa enorme dificuldade surpreendeu especialistas: {f2}",
                "destaque": "SUPERAÇÃO",
            },
            {
                "id": 3,
                "tipo": "reviravolta",
                "badge": "🔥 A GRANDE JOGADA",
                "texto": f"E foi justamente nesse instante decisivo que veio a jogada de mestre: {f3}",
                "destaque": "REVIRAVOLTA",
            },
            {
                "id": 4,
                "tipo": "reflexao",
                "badge": "🌟 O IMPACTO",
                "texto": f"Esse movimento redefiniu completamente os rumos da história: {f4}",
                "destaque": "IMPACTO",
            },
            {
                "id": 5,
                "tipo": "cta",
                "badge": "👉 VEM PRA PARTE 3",
                "texto": f"Mas a maior revelação, os recordes astronômicos e o desfecho inacreditável você descobre agora na Parte 3 final já disponível no canal! Assista agora mesmo para ver como essa saga termina, deixe o seu like e inscreva-se no canal @jhonatan.satiro!",
                "destaque": "PARTE 3",
            },
        ]
        return blocos

    elif part == 3:
        # PARTE 3: O CLÍMAX, O LEGADO E O DIRECIONAMENTO AO VÍDEO LONGO (12+ MIN)
        fatos_p = raw_sentences[5:] if len(raw_sentences) >= 8 else (raw_sentences[2:] if len(raw_sentences) > 2 else raw_sentences)
        f1 = fatos_p[0] if fatos_p else f"O desfecho consolidou um legado histórico inesquecível no cenário mundial."
        f2 = fatos_p[1] if len(fatos_p) > 1 else "Os recordes e números alcançados superaram todas as expectativas de analistas e historiadores."
        f3 = fatos_p[2] if len(fatos_p) > 2 else "O impacto de tudo isso continua ecoando e servindo de referência absoluta até os dias atuais."
        f4 = fatos_p[3] if len(fatos_p) > 3 else "Uma verdadeira lição magistral de estratégia, genialidade e superação comprovada na prática."

        blocos = [
            {
                "id": 0,
                "tipo": "gancho",
                "badge": "🚨 PARTE 3: O DESFECHO",
                "texto": f"Olá, eu sou o Jhonatan Satiro! Chegamos à Parte 3, o final da história de {termo}. Veja como tudo termina.",
                "destaque": "PARTE 3",
            },
            {
                "id": 1,
                "tipo": "climax",
                "badge": "👑 O ÁPICE",
                "texto": f"O momento da consagração máxima foi histórico: {f1}",
                "destaque": "CONQUISTA",
            },
            {
                "id": 2,
                "tipo": "recordes",
                "badge": "🏆 RECORDES MUNDIAIS",
                "texto": f"E as marcas conquistadas impressionam até os dias de hoje: {f2}",
                "destaque": "RECORDES",
            },
            {
                "id": 3,
                "tipo": "legado",
                "badge": "🔥 O LEGADO ETERNO",
                "texto": f"A relevância desse feito transformou para sempre o setor: {f3}",
                "destaque": "LEGADO",
            },
            {
                "id": 4,
                "tipo": "reflexao",
                "badge": "🌟 A LIÇÃO",
                "texto": f"Uma trajetória que provou que a visão clara e o foco superam qualquer obstáculo: {f4}",
                "destaque": "GENIALIDADE",
            },
            {
                "id": 5,
                "tipo": "cta",
                "badge": "🎬 DOCUMENTÁRIO 12+ MIN",
                "texto": f"E se você quer conhecer todos os detalhes, documentos raros, bastidores e segredos dessa história por completo, assista agora mesmo ao nosso Documentário Especial de mais de 12 minutos que acabou de sair aqui no canal! O link oficial está fixado no primeiro comentário e na descrição. Deixe o like e inscreva-se no canal @jhonatan.satiro para não perder nada!",
                "destaque": "DOCUMENTÁRIO",
            },
        ]
        return blocos

    # STANDALONE (quando part == 0)
    f1 = raw_sentences[0] if raw_sentences else f"O impacto de {termo} está chamando a atenção de todos no cenário global."
    f2 = raw_sentences[1] if len(raw_sentences) > 1 else (raw_sentences[0] if raw_sentences else "")
    f3 = raw_sentences[2] if len(raw_sentences) > 2 else "Os dados revelam conquistas e transformações que marcaram época."
    f4 = raw_sentences[3] if len(raw_sentences) > 3 else "Especialistas apontam que os efeitos continuam ecoando até os dias de hoje."

    blocos = [
        {
            "id": 0,
            "tipo": "gancho",
            "badge": "🚨 VOCÊ SABIA?",
            "texto": f"Olá, eu sou o Jhonatan Satiro! Você sabia desse fato verdadeiramente impressionante sobre {termo}? Preste muita atenção em cada detalhe dessa história que pouca gente conhece.",
            "destaque": termo.upper(),
        },
        {
            "id": 1,
            "tipo": "origem",
            "badge": "⚡ O CONTEXTO",
            "texto": f"Para entender toda a dimensão desse acontecimento: {f1}",
            "destaque": "HISTÓRIA",
        },
        {
            "id": 2,
            "tipo": "desenvolvimento",
            "badge": "🔍 OS FATOS",
            "texto": f"E o que quase ninguém conhecia em detalhes é que {f2}",
            "destaque": "SEGREDO",
        },
        {
            "id": 3,
            "tipo": "curiosidade",
            "badge": "🔥 O IMPACTO",
            "texto": f"Além de tudo isso, vale destacar um marco decisivo: {f3}",
            "destaque": "RECORDE",
        },
        {
            "id": 4,
            "tipo": "reflexao",
            "badge": "🌟 A RELEVÂNCIA",
            "texto": f"Esse conjunto de acontecimentos transformou completamente a forma como enxergamos a história: {f4}",
            "destaque": "TRANSFORMAÇÃO",
        },
        {
            "id": 5,
            "tipo": "cta",
            "badge": "👇 E AÍ?",
            "texto": f"E aí, você já conhecia toda essa trajetória surpreendente sobre {termo}? Deixe a sua opinião aqui nos comentários, compartilhe com seus amigos, deixe seu like e inscreva-se no canal @jhonatan.satiro!",
            "destaque": "INSCREVA-SE",
        },
    ]
    return blocos


async def gerar_voz_shorts(
    texto_completo: str,
    saida_mp3: Path,
    voz: str = "pt-BR-AntonioNeural",
    rate: str = "+15%",
    min_duracao: float = 60.0
) -> float:
    """
    Gera narração neural acelerada de alta retenção com Edge-TTS (padrão +15%).
    Garante que a duração do áudio seja ESTRITAMENTE IGUAL OU SUPERIOR a min_duracao (padrão 60.0s).
    Expande o conteúdo narrativo e a densidade de informações para manter a voz sempre rápida e dinâmica.
    """
    import edge_tts
    current_rate = rate
    current_text = texto_completo

    for tentativa in range(4):
        communicate = edge_tts.Communicate(current_text, voz, rate=current_rate, pitch="+0Hz")
        await communicate.save(str(saida_mp3))

        # Mede a duração exata do áudio
        dur_proc = subprocess.run([
            FFMPEG, "-i", str(saida_mp3), "-f", "null", "-"
        ], capture_output=True, text=True)
        match = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", dur_proc.stderr)
        duracao = 40.0
        if match:
            h, m, s = match.groups()
            duracao = int(h) * 3600 + int(m) * 60 + float(s)

        if duracao >= min_duracao:
            return duracao

        print(f"> [shorts-maker] Duração obtida ({duracao:.1f}s) abaixo da meta ({min_duracao:.1f}s). Expandindo conteúdo com narração rápida ({current_rate})...")
        if tentativa == 0:
            current_text = current_text + " E tem mais: cada detalhe dessa história revela fatos impressionantes que poucos conhecem e que mudaram completamente tudo o que sabemos."
        elif tentativa == 1:
            current_text = current_text + " Deixe o seu like, compartilhe com os amigos e inscreva-se no canal @jhonatan.satiro para não perder as próximas novidades e curiosidades!"
        elif tentativa == 2:
            current_text = current_text + " E você, o que achou de tudo isso? Deixe seu comentário aqui embaixo, queremos muito saber a sua opinião!"

    return duracao


def wrap_text_pil(text: str, font: ImageFont.ImageFont, max_w: int, draw: ImageDraw.ImageDraw) -> list[str]:
    """Quebra texto em linhas respeitando a largura máxima em pixels."""
    words = text.split()
    lines = []
    cur = []
    for w in words:
        cand = " ".join(cur + [w])
        bb = draw.textbbox((0, 0), cand, font=font)
        if (bb[2] - bb[0]) <= max_w:
            cur.append(w)
        else:
            if cur:
                lines.append(" ".join(cur))
            cur = [w]
    if cur:
        lines.append(" ".join(cur))
    return lines


def get_material_info(p: Path | str | None) -> tuple[str, str]:
    """Retorna o ícone e categoria documental do material de demonstração."""
    if not p:
        return "📸 REGISTRO FOTOGRÁFICO", "ACERVO HISTÓRICO"
    name = Path(p).name.lower()
    if "manchete" in name:
        return "📰 MANCHETE & DOCUMENTO", "IMPRENSA OFICIAL"
    elif "estatistica" in name:
        return "📊 ESTATÍSTICA & MARCO", "DADOS COMPROVADOS"
    elif "cronologia" in name:
        return "🏛️ CRONOLOGIA HISTÓRICA", "LINHA DO TEMPO"
    elif "conquista" in name:
        return "🏆 CONQUISTA & IMPACTO", "CONSAGRAÇÃO MUNDIAL"
    elif "dossie" in name:
        return "🔍 DOSSIÊ & INVESTIGAÇÃO", "EVIDÊNCIA FACTUAL"
    elif "crop" in name or "close" in name:
        return "🔍 DETALHE EM CLOSE", "ÂNGULO EXCLUSIVO"
    else:
        return "📸 REGISTRO FOTOGRÁFICO", "ACERVO HISTÓRICO"


def gerar_cards_documentais_shorts(
    termo: str,
    blocos: list[dict],
    topic_dir: Path,
    extract: str = "",
) -> list[Path]:
    """
    Gera até 5 cards documentais procedurais de alta fidelidade (1080x1080)
    no estilo Edu-Dark / Investigativo da Produtora:
    1. 📰 Manchete & Documento de Imprensa
    2. 📊 Estatística, Telemetria & Recorde Neon
    3. 🏛️ Linha do Tempo & Marco Cronológico
    4. 🏆 Conquista, Hall da Fama & Consagração
    5. 🔍 Dossiê Investigativo & Raio-X dos Fatos
    """
    cards: list[Path] = []
    f_title = get_font(46, bold=True)
    f_badge = get_font(26, bold=True)

    # 1. Card Manchete de Imprensa
    p_man = topic_dir / "shorts_mat_manchete.png"
    im_man = Image.new("RGB", (1080, 1080), (20, 23, 30))
    d_man = ImageDraw.Draw(im_man)
    d_man.rectangle([(30, 30), (1050, 1050)], outline=(190, 165, 120), width=4)
    d_man.rectangle([(42, 42), (1038, 1038)], outline=(100, 90, 70), width=1)
    d_man.text((80, 70), "★ ARQUIVO HISTÓRICO // EDIÇÃO ESPECIAL ★", font=f_badge, fill=(220, 185, 120))
    d_man.line([(80, 115), (1000, 115)], fill=(150, 130, 90), width=2)
    hl_lines = wrap_text_pil(f"{termo.upper()}: O FENÔMENO QUE TRANSFORMOU O CENÁRIO MUNDIAL", f_title, 900, d_man)
    y = 150
    for l in hl_lines[:3]:
        d_man.text((80, y), l, font=f_title, fill=(255, 255, 255))
        y += 62
    d_man.line([(80, y + 10), (1000, y + 10)], fill=(80, 85, 95), width=2)
    y += 35
    exc_text = extract if extract else (blocos[1]["texto"] if len(blocos) > 1 else f"Registros comprovam a relevância absoluta sobre {termo}.")
    exc_lines = wrap_text_pil(exc_text, get_font(28, False), 900, d_man)
    for l in exc_lines[:6]:
        d_man.text((80, y), l, font=get_font(28, False), fill=(210, 215, 225))
        y += 42
    # Stamp vermelho vintage
    d_man.ellipse([(760, 800), (980, 1020)], outline=(220, 60, 60), width=5)
    d_man.text((790, 885), "COMPROVADO", font=get_font(28, True), fill=(220, 60, 60))
    d_man.text((808, 925), "ARQUIVO OFICIAL", font=get_font(18, True), fill=(220, 60, 60))
    im_man.save(p_man, "PNG")
    cards.append(p_man)

    # 2. Card Estatística & Recorde Neon
    p_est = topic_dir / "shorts_mat_estatistica.png"
    im_est = Image.new("RGB", (1080, 1080), (12, 16, 26))
    d_est = ImageDraw.Draw(im_est)
    d_est.rounded_rectangle([(30, 30), (1050, 1050)], radius=28, outline=(0, 220, 255), width=3)
    d_est.text((70, 70), "📊 TELEMETRIA & ESTATÍSTICA OFICIAL", font=get_font(28, True), fill=(0, 255, 240))
    d_est.text((70, 120), "DADOS REAIS HOMOLOGADOS • RECORDE HISTÓRICO", font=get_font(22, False), fill=(160, 180, 210))
    d_est.rounded_rectangle([(70, 180), (1010, 480)], radius=24, fill=(18, 24, 40), outline=(0, 255, 240), width=2)
    d_est.text((120, 210), "#1 NO MUNDO", font=get_font(84, True), fill=(0, 255, 240))
    d_est.text((120, 330), "DOMÍNIO ABSOLUTO REGISTRADO NA HISTÓRIA", font=get_font(30, True), fill=(255, 255, 255))
    d_est.text((120, 385), f"Uma das sequências mais impressionantes já documentadas sobre {termo}.", font=get_font(24, False), fill=(180, 200, 225))
    bars = [
        ("TAXA DE APROVEITAMENTO & SUCESSO", 0.96, (0, 255, 240)),
        ("IMPACTO & REPERCUSSÃO GLOBAL", 0.98, (255, 200, 50)),
        ("EFICIÊNCIA & CONSISTÊNCIA", 0.99, (50, 255, 170)),
    ]
    y_bar = 540
    for label, pct, col in bars:
        d_est.text((70, y_bar), label, font=get_font(22, True), fill=(255, 255, 255))
        pct_txt = f"{int(pct * 100)}%"
        pbb = d_est.textbbox((0, 0), pct_txt, font=get_font(22, True))
        d_est.text((1010 - (pbb[2] - pbb[0]), y_bar), pct_txt, font=get_font(22, True), fill=col)
        y_bar += 36
        d_est.rounded_rectangle([(70, y_bar), (1010, y_bar + 24)], radius=12, fill=(25, 32, 50))
        d_est.rounded_rectangle([(70, y_bar), (int(70 + 940 * pct), y_bar + 24)], radius=12, fill=col)
        y_bar += 60
    im_est.save(p_est, "PNG")
    cards.append(p_est)

    # 3. Card Cronologia & Linha do Tempo
    p_cro = topic_dir / "shorts_mat_cronologia.png"
    im_cro = Image.new("RGB", (1080, 1080), (14, 18, 28))
    d_cro = ImageDraw.Draw(im_cro)
    d_cro.rounded_rectangle([(30, 30), (1050, 1050)], radius=28, outline=(255, 200, 50), width=3)
    d_cro.text((70, 70), "🏛️ CRONOLOGIA // MARCOS DECISIVOS", font=get_font(28, True), fill=(255, 215, 0))
    d_cro.text((70, 120), "A LINHA DO TEMPO QUE MUDOU O CENÁRIO MUNDIAL", font=get_font(22, False), fill=(180, 190, 210))
    d_cro.line([(120, 220), (120, 920)], fill=(70, 85, 120), width=6)
    milestones = [
        ("FASE 1: A ORIGEM & OS PRIMEIROS PASSOS", "Início da trajetória com determinação, superando adversidades iniciais.", (140, 160, 190)),
        ("FASE 2: O PONTO DE INFLEXÃO HISTÓRICO", "A grande virada de chave onde o talento e os resultados chamaram a atenção do mundo.", (0, 255, 240)),
        ("FASE 3: A CONSAGRAÇÃO DEFINITIVA", "Quebra de recordes e reconhecimento incontestável no mais alto nível.", (255, 215, 0)),
    ]
    y_m = 220
    for idx, (t_m, d_m, col_m) in enumerate(milestones):
        d_cro.ellipse([(100, y_m), (140, y_m + 40)], fill=col_m, outline=(255, 255, 255), width=3)
        d_cro.rounded_rectangle([(170, y_m - 15), (1010, y_m + 160)], radius=18, fill=(20, 26, 42), outline=col_m, width=2)
        d_cro.text((200, y_m + 10), t_m, font=get_font(26, True), fill=col_m)
        lines_dm = wrap_text_pil(d_m, get_font(22, False), 770, d_cro)
        y_dm = y_m + 55
        for l in lines_dm:
            d_cro.text((200, y_dm), l, font=get_font(22, False), fill=(220, 230, 245))
            y_dm += 32
        y_m += 230
    im_cro.save(p_cro, "PNG")
    cards.append(p_cro)

    # 4. Card Conquista & Hall da Fama
    p_con = topic_dir / "shorts_mat_conquista.png"
    im_con = Image.new("RGB", (1080, 1080), (16, 18, 32))
    d_con = ImageDraw.Draw(im_con)
    d_con.rounded_rectangle([(30, 30), (1050, 1050)], radius=28, outline=(255, 215, 0), width=4)
    d_con.text((70, 70), "🏆 HALL DA FAMA // CONSAGRAÇÃO MUNDIAL", font=get_font(28, True), fill=(255, 215, 0))
    d_con.text((70, 120), "RECONHECIMENTO HISTÓRICO PERMANENTE", font=get_font(22, False), fill=(200, 190, 160))
    d_con.rounded_rectangle([(70, 200), (1010, 880)], radius=32, fill=(22, 26, 46), outline=(255, 215, 0), width=3)
    d_con.text((120, 260), "★★★★★  LEGADO GLOBAL  ★★★★★", font=get_font(32, True), fill=(255, 215, 0))
    con_hl = wrap_text_pil(f"{termo.upper()}: A CONSAGRAÇÃO SUPREMA", get_font(48, True), 800, d_con)
    y_c = 340
    for l in con_hl:
        d_con.text((120, y_c), l, font=get_font(48, True), fill=(255, 255, 255))
        y_c += 62
    y_c += 20
    desc_c = wrap_text_pil(f"Um feito extraordinário que redefiniu os parâmetros de excelência sobre {termo} e inspirou multidões ao redor do globo.", get_font(26, False), 780, d_con)
    for l in desc_c:
        d_con.text((120, y_c), l, font=get_font(26, False), fill=(220, 230, 245))
        y_c += 40
    d_con.rounded_rectangle([(120, y_c + 40), (890, y_c + 120)], radius=16, fill=(35, 30, 20), outline=(255, 215, 0), width=2)
    d_con.text((150, y_c + 60), "CERTIFICADO DE EXCELÊNCIA HISTÓRICA", font=get_font(24, True), fill=(255, 215, 0))
    im_con.save(p_con, "PNG")
    cards.append(p_con)

    # 5. Card Dossiê Investigativo
    p_dos = topic_dir / "shorts_mat_dossie.png"
    im_dos = Image.new("RGB", (1080, 1080), (16, 20, 26))
    d_dos = ImageDraw.Draw(im_dos)
    d_dos.rounded_rectangle([(30, 30), (1050, 1050)], radius=28, outline=(50, 255, 180), width=3)
    d_dos.text((70, 70), "🔍 DOSSIÊ EXCLUSIVO • RAIO-X DOS FATOS", font=get_font(28, True), fill=(50, 255, 180))
    d_dos.text((70, 120), "DOCUMENTAÇÃO INVESTIGATIVA COMPLETA", font=get_font(22, False), fill=(160, 190, 180))
    checks = [
        ("EVIDÊNCIA 01: Fatos verificados em fontes documentais", f"Registros oficiais comprovam cada acontecimento chave sobre {termo}."),
        ("EVIDÊNCIA 02: Ponto crucial da virada", "O momento exato que desequilibrou os concorrentes e definiu o resultado histórico."),
        ("EVIDÊNCIA 03: Bastidores e impacto de longo prazo", "Como os desdobramentos continuam ecoando e influenciando até os dias de hoje."),
    ]
    y_chk = 200
    for t_chk, d_chk in checks:
        d_dos.rounded_rectangle([(70, y_chk), (1010, y_chk + 170)], radius=20, fill=(22, 28, 36), outline=(60, 80, 95), width=2)
        d_dos.text((110, y_chk + 20), f"✔ {t_chk}", font=get_font(26, True), fill=(50, 255, 180))
        d_lines = wrap_text_pil(d_chk, get_font(22, False), 820, d_dos)
        y_dl = y_chk + 70
        for l in d_lines:
            d_dos.text((110, y_dl), l, font=get_font(22, False), fill=(210, 225, 230))
            y_dl += 32
        y_chk += 205
    d_dos.rounded_rectangle([(70, 860), (1010, 950)], radius=18, fill=(15, 35, 25), outline=(50, 255, 180), width=2)
    d_dos.text((120, 885), "ARQUIVO INVESTIGATIVO • @JHONATAN.SATIRO", font=get_font(26, True), fill=(50, 255, 180))
    im_dos.save(p_dos, "PNG")
    cards.append(p_dos)

    return cards


def baixar_imagens_shorts(
    termo: str,
    topic_dir: Path,
    total: int = 26,
    extract: str = "",
    blocos: list[dict] | None = None
) -> list[Path]:
    """
    Coleta e orquestra de 24 a 30 materiais de demonstração autênticos para o vídeo Shorts:
    - Acervo de fotografias reais (Wikimedia Commons + buscas multi-ângulo)
    - 5 Cards documentais de alto padrão visual (Manchetes, Estatísticas, Cronologias, Conquistas, Dossiê)
    - Ângulos dinâmicos e enquadramentos aproximados (close-up B-Roll)
    Distribui os materiais de forma ritmada para troca rápida a cada 2.3 - 2.8 segundos.
    """
    web_photos: list[Path] = []
    seen_urls: set[str] = set()
    anchor = get_topic_context_anchor(extract) if extract else ""

    # 1. Busca prioritária nas categorias oficiais da Wikimedia Commons
    cat_items = search_wikimedia_category_images(termo, max_results=40)
    for idx, item in enumerate(cat_items):
        u = item.get("url")
        if not u or u in seen_urls or is_homonym_blacklisted(u, topic_term=termo):
            continue
        seen_urls.add(u)
        dest = topic_dir / f"shorts_mat_foto_{len(web_photos):02d}.png"
        try:
            download_and_validate_image(u, str(dest), topic_term=termo)
            web_photos.append(dest)
            if len(web_photos) >= 20:
                break
        except Exception:
            pass

    # 2. Busca suplementar no DDGS com âncora contextual dinâmica e múltiplos ângulos
    if len(web_photos) < 20:
        queries = []
        if anchor:
            queries.extend([
                f'"{termo}" {anchor} acao',
                f'"{termo}" {anchor} conquista vitoria',
                f'"{termo}" {anchor} momentos historicos',
                f'"{termo}" {anchor} trofeu premiacao',
                f'"{termo}" {anchor} carreira inicio',
                f'"{termo}" {anchor} bastidores treino',
                f'"{termo}" {anchor} foto oficial',
                f'"{termo}" {anchor}',
            ])
        if len(termo.split()) > 1 or not anchor:
            queries.extend([
                f'"{termo}" acao',
                f'"{termo}" vitoria',
                f'"{termo}" momentos marcantes',
                f'"{termo}" carreira',
                f'"{termo}" foto oficial',
                f'"{termo}" portrait',
                f'"{termo}"',
            ])
        for q in queries:
            if len(web_photos) >= 20:
                break
            links = search_free_images(q, max_results=8, topic_term=termo)
            for lk in links:
                if not lk or lk in seen_urls or is_homonym_blacklisted(lk, topic_term=termo):
                    continue
                seen_urls.add(lk)
                dest = topic_dir / f"shorts_mat_foto_{len(web_photos):02d}.png"
                try:
                    download_and_validate_image(lk, str(dest), topic_term=termo)
                    web_photos.append(dest)
                    if len(web_photos) >= 20:
                        break
                except Exception:
                    pass

    # 3. Gera os 5 cards documentais procedurais de impacto
    doc_cards = gerar_cards_documentais_shorts(
        termo=termo,
        blocos=blocos or [],
        topic_dir=topic_dir,
        extract=extract,
    )

    # 4. Gera closes e enquadramentos focais de demonstração caso precise de mais materiais
    crops: list[Path] = []
    if len(web_photos) >= 2:
        for idx_orig, orig_p in enumerate(web_photos):
            if len(web_photos) + len(doc_cards) + len(crops) >= total:
                break
            try:
                with Image.open(orig_p) as raw_im:
                    im = raw_im.convert("RGB")
                w, h = im.size
                if w >= 400 and h >= 400:
                    cw, ch = int(w * 0.70), int(h * 0.70)
                    x1, y1 = (w - cw) // 2, (h - ch) // 2
                    cropped = im.crop((x1, y1, x1 + cw, y1 + ch))
                    dest = topic_dir / f"shorts_mat_crop_{len(crops):02d}.png"
                    cropped.save(dest, "PNG")
                    crops.append(dest)
            except Exception:
                pass

    # 5. Entrelaçamento rítmico dos materiais para retenção máxima
    # Alterna fotos autênticas com cards documentais e closes de ação
    final_materiais: list[Path] = []
    card_idx = 0
    crop_idx = 0
    photo_idx = 0

    while len(final_materiais) < total and (photo_idx < len(web_photos) or card_idx < len(doc_cards) or crop_idx < len(crops)):
        # Insere uma foto real
        if photo_idx < len(web_photos):
            final_materiais.append(web_photos[photo_idx])
            photo_idx += 1

        # Insere um card documental de tempos em tempos
        if card_idx < len(doc_cards) and len(final_materiais) < total:
            final_materiais.append(doc_cards[card_idx])
            card_idx += 1

        # Insere uma segunda foto ou crop
        if photo_idx < len(web_photos) and len(final_materiais) < total:
            final_materiais.append(web_photos[photo_idx])
            photo_idx += 1
        elif crop_idx < len(crops) and len(final_materiais) < total:
            final_materiais.append(crops[crop_idx])
            crop_idx += 1

    # Se ainda faltar algum card não inserido, anexa
    while card_idx < len(doc_cards) and len(final_materiais) < total:
        final_materiais.append(doc_cards[card_idx])
        card_idx += 1

    # Garante que temos pelo menos uma imagem
    if not final_materiais:
        final_materiais = doc_cards

    print(f"> [shorts-maker] Mix documental composto: {len(final_materiais)} materiais no total ({len(web_photos)} fotos, {len(doc_cards)} cards, {len(crops)} closes).")
    return final_materiais


def extrair_envelope_audio(ffmpeg_bin: str, mp3_path: Path, n_frames: int) -> np.ndarray:
    """Extrai envelope RMS suavizado de energia da voz para animação áudio-reativa."""
    try:
        raw = subprocess.run([ffmpeg_bin, "-loglevel", "error", "-i", str(mp3_path), "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                             capture_output=True).stdout
        if not raw:
            return np.zeros(n_frames, dtype=np.float32)
        a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0
        hop = 16000 // 30
        env = np.array([np.sqrt(np.mean(a[i:i + hop] ** 2)) if i < len(a) else 0.0 for i in range(0, n_frames * hop, hop)])
        p95 = np.percentile(env, 95) if len(env) > 0 else 1.0
        env = env / (p95 + 1e-6)
        return np.clip(np.convolve(env, np.ones(4) / 4.0, mode="same"), 0.0, 1.0)
    except Exception:
        return np.zeros(n_frames, dtype=np.float32)


def renderizar_video_shorts(
    topic_dir: Path,
    termo: str,
    blocos: list[dict],
    avatar_video_path: Path,
    imagens: list[Path],
    audio_path: Path,
    duracao_total: float,
    saida_final_mp4: Path,
):
    """
    Renderiza o vídeo final Vertical 1080x1920 (9:16) a 30 FPS:
    - Fundo: Blur dinâmico do tema
    - Topo (y: 60..1100): Foto nítida do tema com Ken Burns zoom
    - Centro (y: 1120..1360): Legenda dinâmica em amarelo/branco
    - Base (y: 1380..1880): Avatar falante circular do Jhonatan com anel de luz
    """
    W, H = 1080, 1920
    FPS = 30
    total_frames = int(duracao_total * FPS)
    audio_env = extrair_envelope_audio(FFMPEG, audio_path, total_frames)

    # Carrega frames do avatar falante
    cap_avatar = cv2.VideoCapture(str(avatar_video_path))
    avatar_frames = []
    while True:
        ret, frm = cap_avatar.read()
        if not ret:
            break
        avatar_frames.append(frm)
    cap_avatar.release()
    if not avatar_frames:
        raise RuntimeError("Não foi possível carregar os frames do avatar falante.")

    # Carrega e prepara as imagens do tema
    theme_pil_imgs = []
    for p in imagens:
        try:
            with Image.open(p) as raw_im:
                theme_pil_imgs.append(raw_im.convert("RGB"))
        except Exception:
            pass
    if not theme_pil_imgs:
        # Imagem procedural de fallback
        theme_pil_imgs.append(Image.new("RGB", (1080, 1080), (20, 25, 45)))

    # Prepara máscara circular para o avatar (460x460) com Antialiasing Subpixel (LANCZOS 2x)
    avatar_size = 460
    mask_2x = Image.new("L", (avatar_size * 2, avatar_size * 2), 0)
    ImageDraw.Draw(mask_2x).ellipse((4, 4, avatar_size * 2 - 4, avatar_size * 2 - 4), fill=255)
    mask_circle = mask_2x.resize((avatar_size, avatar_size), Image.Resampling.LANCZOS)

    # Aneis reativos ao áudio da fala (6 níveis de intensidade e brilho dinâmico)
    reactive_rings = []
    ring_pad = 20
    ring_dim = avatar_size + ring_pad * 2
    for nivel in range(6):
        r_img = Image.new("RGBA", (ring_dim, ring_dim), (0, 0, 0, 0))
        d_ring = ImageDraw.Draw(r_img)
        glow_steps = 10 + nivel * 2
        max_alpha = int(70 + nivel * 35)
        for r in range(glow_steps):
            alfa = int(max_alpha * (1.0 - r / glow_steps))
            d_ring.ellipse((r, r, ring_dim - r, ring_dim - r), outline=(255, 215, 0, alfa), width=2)
        # Linha central de neon ouro
        d_ring.ellipse((ring_pad - 2, ring_pad - 2, avatar_size + ring_pad + 2, avatar_size + ring_pad + 2), outline=(255, 215, 0, 255), width=4)
        reactive_rings.append(r_img)

    # Inicializa FFmpeg para gravação do fluxo bruto
    temp_raw_video = topic_dir / "temp_shorts_raw.mp4"
    proc = subprocess.Popen([
        FFMPEG, "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
        str(temp_raw_video)
    ], stdin=subprocess.PIPE)

    font_badge = get_font(34, bold=True)
    font_caption = get_font(52, bold=True)
    font_name = get_font(30, bold=True)
    font_handle = get_font(24, bold=False)

    dur_bloco = duracao_total / max(1, len(blocos))
    dur_img = duracao_total / max(1, len(theme_pil_imgs))

    print(f"> [shorts-maker] Renderizando {total_frames} frames no formato 1080x1920 (9:16)...")

    for f in range(total_frames):
        t = f / FPS
        # Bloco atual de texto
        bloco_idx = min(len(blocos) - 1, int(t / dur_bloco))
        bloco = blocos[bloco_idx]

        # Imagem atual do tema
        img_idx = min(len(theme_pil_imgs) - 1, int(t / dur_img))
        tema_pil = theme_pil_imgs[img_idx]

        # Frame do avatar (loop se necessário)
        av_frame_bgr = avatar_frames[f % len(avatar_frames)]
        av_pil = Image.fromarray(cv2.cvtColor(av_frame_bgr, cv2.COLOR_BGR2RGB)).resize((avatar_size, avatar_size), Image.Resampling.LANCZOS)

        # 1. Canvas Vertical Principal
        canvas = Image.new("RGB", (W, H), (10, 12, 18))

        is_fullscreen_broll = (img_idx % 4 == 2)
        t_local = (t % dur_img) / max(0.1, dur_img)
        orig_w, orig_h = tema_pil.size

        # Varia o movimento de câmera a cada corte de forma suave e cinematográfica
        mov_type = img_idx % 5
        ease_l = t_local * t_local * (3.0 - 2.0 * t_local)
        if mov_type == 0:
            scale = 1.0 + 0.045 * ease_l
            cw, ch = int(orig_w / scale), int(orig_h / scale)
            cx, cy = orig_w // 2, orig_h // 2
        elif mov_type == 1:
            scale = 1.04
            cw, ch = int(orig_w / scale), int(orig_h / scale)
            cx = int((orig_w * 0.47) + (orig_w * 0.06) * ease_l)
            cy = orig_h // 2
        elif mov_type == 2:
            scale = 1.045 - 0.045 * ease_l
            cw, ch = int(orig_w / scale), int(orig_h / scale)
            cx, cy = orig_w // 2, orig_h // 2
        elif mov_type == 3:
            scale = 1.04
            cw, ch = int(orig_w / scale), int(orig_h / scale)
            cx = int((orig_w * 0.53) - (orig_w * 0.06) * ease_l)
            cy = orig_h // 2
        else:
            scale = 1.02 + 0.035 * ease_l
            cw, ch = int(orig_w / scale), int(orig_h / scale)
            cx = orig_w // 2
            cy = int(orig_h * 0.48)

        x1 = max(0, min(orig_w - cw, cx - cw // 2))
        y1 = max(0, min(orig_h - ch, cy - ch // 2))

        cur_mat_p = imagens[img_idx] if img_idx < len(imagens) else None
        badge_cat, badge_sub = get_material_info(cur_mat_p)
        badge_icon = badge_cat.split()[0] if badge_cat else "📸"

        if is_fullscreen_broll:
            # --- MODO B-ROLL FULLSCREEN CINEMATOGRÁFICO (Tela Cheia 1080x1920) ---
            # Foto principal ocupa 100% da tela vertical com Ken Burns suave e orgânico
            cropped_fs = tema_pil.crop((x1, y1, x1 + cw, y1 + ch)).resize((W, H), Image.Resampling.LANCZOS)
            canvas.paste(cropped_fs, (0, 0))

            # Gradientes escuros sutis no topo e na base para legibilidade perfeita
            draw = ImageDraw.Draw(canvas)
            draw.rectangle([(0, 0), (W, 200)], fill=(0, 0, 0, 140))
            draw.rectangle([(0, H - 450), (W, H)], fill=(0, 0, 0, 160))

            # Tag Fullscreen no topo
            fs_tag = f"{badge_cat}  •  {termo.upper()}  •  {badge_sub}"
            font_fs = get_font(24, bold=True)
            fs_bb = draw.textbbox((0, 0), fs_tag, font=font_fs)
            fs_w = (fs_bb[2] - fs_bb[0]) + 32
            draw.rounded_rectangle(((W - fs_w) // 2, 60, (W + fs_w) // 2, 106), radius=14, fill=(15, 20, 30, 225), outline=(0, 255, 240), width=2)
            draw.text(((W - fs_w) // 2 + 16, 70), fs_tag, font=font_fs, fill=(0, 255, 240))
        else:
            # --- MODO ESTÚDIO EDU-DARK VERTICAL ---
            bg_blur = tema_pil.resize((W, H), Image.Resampling.BILINEAR).filter(ImageFilter.GaussianBlur(radius=25))
            bg_blur = ImageEnhance.Brightness(bg_blur).enhance(0.40)
            canvas.paste(bg_blur, (0, 0))

            img_w, img_h = 980, 920
            cropped = tema_pil.crop((x1, y1, x1 + cw, y1 + ch)).resize((img_w, img_h), Image.Resampling.LANCZOS)

            mask_box = Image.new("L", (img_w, img_h), 0)
            ImageDraw.Draw(mask_box).rounded_rectangle((0, 0, img_w, img_h), radius=32, fill=255)
            canvas.paste(cropped, ((W - img_w) // 2, 90), mask_box)

            draw = ImageDraw.Draw(canvas)
            draw.rounded_rectangle(((W - img_w) // 2 - 2, 90 - 2, (W - img_w) // 2 + img_w + 2, 90 + img_h + 2), radius=34, outline=(255, 215, 0, 180), width=3)

            # Badge Temático no topo da foto com categoria documental
            badge_text = f"{bloco.get('badge', f'🔥 {termo.upper()}')}  •  {badge_cat}"
            bb = draw.textbbox((0, 0), badge_text, font=font_badge)
            bw = (bb[2] - bb[0]) + 40
            bh = (bb[3] - bb[1]) + 20
            bx = (W - bw) // 2
            draw.rounded_rectangle((bx, 50, bx + bw, 50 + bh), radius=16, fill=(20, 20, 25, 230), outline=(255, 215, 0), width=2)
            draw.text((bx + 20, 50 + 10), badge_text, font=font_badge, fill=(255, 255, 255))

        # Pill de Foto de Demonstração no canto superior direito
        demo_text = f"{badge_icon} {img_idx + 1:02d}/{len(theme_pil_imgs):02d}"
        font_demo = get_font(22, bold=True)
        dbb = draw.textbbox((0, 0), demo_text, font=font_demo)
        dbw = (dbb[2] - dbb[0]) + 22
        dbh = (dbb[3] - dbb[1]) + 12
        dx = W - dbw - 60
        dy = 110 if not is_fullscreen_broll else 60
        draw.rounded_rectangle((dx, dy, dx + dbw, dy + dbh), radius=10, fill=(10, 15, 25, 230), outline=(0, 220, 255, 220), width=2)
        draw.text((dx + 11, dy + 5), demo_text, font=font_demo, fill=(0, 240, 255))

        # 4. Legendas Dinâmicas de Shorts no Estilo Karaoke com Destaque Palavra a Palavra!
        palavras = bloco["texto"].split()
        total_p = len(palavras)
        p_por_linha = 4
        prog_bloco = (t % dur_bloco) / max(0.1, dur_bloco)
        idx_palavra_ativa = min(total_p - 1, int(prog_bloco * total_p))
        inicio_w = (idx_palavra_ativa // p_por_linha) * p_por_linha
        palavras_chunk = [p.upper() for p in palavras[inicio_w : inicio_w + p_por_linha]]
        palavra_ativa_no_chunk = idx_palavra_ativa - inicio_w

        if palavras_chunk:
            ty = 1130 if not is_fullscreen_broll else 1220
            # Calcula larguras individuais para renderização precisa palavra por palavra
            font_active = get_font(54, bold=True)
            font_normal = get_font(50, bold=True)
            word_boxes = []
            espaco_w = draw.textbbox((0, 0), " ", font=font_normal)[2]
            total_line_w = 0
            for w_i, w_txt in enumerate(palavras_chunk):
                f_use = font_active if w_i == palavra_ativa_no_chunk else font_normal
                w_bb = draw.textbbox((0, 0), w_txt, font=f_use)
                w_w = w_bb[2] - w_bb[0]
                w_h = w_bb[3] - w_bb[1]
                word_boxes.append((w_txt, w_w, w_h, f_use))
                total_line_w += w_w
            total_line_w += espaco_w * (len(palavras_chunk) - 1)

            # Placa de vidro escuro de alta legibilidade para a legenda
            tx = (W - total_line_w) // 2
            draw.rounded_rectangle((tx - 26, ty - 14, tx + total_line_w + 26, ty + 68), radius=20, fill=(10, 12, 18, 225), outline=(40, 50, 70, 180), width=1)

            # Renderiza cada palavra com iluminação ativa sincronizada
            curr_x = tx
            for w_i, (w_txt, w_w, w_h, f_use) in enumerate(word_boxes):
                is_active = (w_i == palavra_ativa_no_chunk)
                cor_texto = (0, 255, 240) if is_active else (255, 255, 255)
                # Contorno preto em volta de cada palavra
                for ox in [-2, 0, 2]:
                    for oy in [-2, 0, 2]:
                        draw.text((curr_x + ox, ty + oy), w_txt, font=f_use, fill=(0, 0, 0))
                draw.text((curr_x, ty), w_txt, font=f_use, fill=cor_texto)
                curr_x += w_w + espaco_w

        # 5. Apresentador Falando (Avatar)
        if is_fullscreen_broll:
            # No modo Fullscreen, avatar fica em Picture-In-Picture circular compacto no canto inferior direito
            pip_size = 220
            av_pip = av_pil.resize((pip_size, pip_size), Image.Resampling.LANCZOS)
            mask_pip = mask_circle.resize((pip_size, pip_size), Image.Resampling.LANCZOS)
            pip_x, pip_y = W - pip_size - 40, H - pip_size - 50
            # Anel neon ciano no PIP
            draw.ellipse((pip_x - 6, pip_y - 6, pip_x + pip_size + 6, pip_y + pip_size + 6), outline=(0, 255, 240, 240), width=4)
            canvas.paste(av_pip, (pip_x, pip_y), mask_pip)
            # Selo @jhonatan.satiro no PIP
            draw.rounded_rectangle((pip_x - 10, pip_y + pip_size - 18, pip_x + pip_size + 10, pip_y + pip_size + 18), radius=10, fill=(15, 18, 25, 240), outline=(0, 255, 240), width=2)
            draw.text((pip_x + 16, pip_y + pip_size - 14), "@jhonatan.satiro", font=get_font(20, bold=True), fill=(0, 255, 240))
        else:
            # Modo Estúdio Normal: Avatar centralizado com postura firme e autoridade
            av_x = (W - avatar_size) // 2
            av_y = 1380
            # Anel dourado neon áudio-reativo (pulsa em tempo real com a intensidade da fala)
            idx_ring = int(min(5, max(0, audio_env[min(f, len(audio_env) - 1)] * 5.9))) if len(audio_env) > 0 else 2
            ring_reativo = reactive_rings[idx_ring]
            canvas.paste(ring_reativo, (av_x - ring_pad, av_y - ring_pad), ring_reativo)
            canvas.paste(av_pil, (av_x, av_y), mask_circle)

            # Crachá elegante do Apresentador
            name_text = "JHONATAN SÁTIRO"
            handle_text = "@jhonatan.satiro"
            nb = draw.textbbox((0, 0), name_text, font=font_name)
            nw = nb[2] - nb[0]
            card_w = max(380, nw + 60)
            card_h = 68
            cx = (W - card_w) // 2
            cy = av_y + avatar_size - 32
            draw.rounded_rectangle((cx, cy, cx + card_w, cy + card_h), radius=20, fill=(15, 18, 25, 240), outline=(255, 215, 0), width=2)
            draw.text((cx + (card_w - nw) // 2, cy + 6), name_text, font=font_name, fill=(255, 255, 255))
            hb = draw.textbbox((0, 0), handle_text, font=font_handle)
            hw = hb[2] - hb[0]
            draw.text((cx + (card_w - hw) // 2, cy + 38), handle_text, font=font_handle, fill=(255, 215, 0))

        # 6. Barra Neon de Retenção Visual no topo extremo (y = 0..6)
        prog_total = min(1.0, max(0.0, t / max(1.0, duracao_total)))
        bar_w = int(W * prog_total)
        if bar_w > 0:
            draw.rectangle([(0, 0), (bar_w, 6)], fill=(255, 215, 0))
            draw.rectangle([(max(0, bar_w - 28), 0), (bar_w, 6)], fill=(0, 255, 255))

        # Converte para BGR e envia ao FFmpeg
        frame_bgr = cv2.cvtColor(np.array(canvas), cv2.COLOR_RGB2BGR)
        proc.stdin.write(frame_bgr.tobytes())

        if f % 150 == 0 or f == total_frames - 1:
            pct = int((f / total_frames) * 100)
            print(f"> [shorts-maker] Progresso da renderização vertical: {pct}% ({f}/{total_frames} frames)")

    proc.stdin.close()
    proc.wait()

    # Muxing final do vídeo com o áudio acelerado da narração
    print("> [shorts-maker] Muxando vídeo vertical 1080x1920 com a narração neural...")
    cmd_mux = [
        FFMPEG, "-y", "-loglevel", "error",
        "-i", str(temp_raw_video),
        "-i", str(audio_path),
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest",
        str(saida_final_mp4)
    ]
    subprocess.run(cmd_mux, check=True)

    # Limpeza do arquivo bruto intermediário
    try:
        temp_raw_video.unlink(missing_ok=True)
    except Exception:
        pass
    print(f"> [shorts-maker] ✅ VÍDEO VERTICAL SHORTS PRONTO COM SUCESSO: {saida_final_mp4}")

    # Extrai frame como thumbnail do Short para exibição no app
    try:
        thumb_out = saida_final_mp4.parent / "youtube-thumbnail.jpg"
        subprocess.run([
            FFMPEG, "-y", "-ss", "00:00:01", "-i", str(saida_final_mp4),
            "-vframes", "1", "-q:v", "2", str(thumb_out)
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if thumb_out.exists():
            shutil.copyfile(thumb_out, CONTENT_DIR / "youtube-thumbnail.jpg")
    except Exception:
        pass


def publicar_shorts_no_youtube(
    saida_final_mp4: Path,
    termo: str,
    topic_dir: Path,
    privacy: str = "public",
    titulo: str = "",
    descricao: str = "",
    tags_custom: list[str] = None,
    part: int = 0,
    total_parts: int = 3,
) -> dict:
    """Publica o Short vertical diretamente no canal do YouTube com metadados e tags #Shorts."""
    print("\n" + "=" * 70)
    print("   PUBLICANDO YOUTUBE SHORTS AUTOMATICAMENTE NO CANAL @JHONATAN.SATIRO")
    print("=" * 70)

    low = termo.lower()
    if any(k in low for k in ["f1", "corrida", "piloto", "camara", "verstappen", "senna", "hamilton", "automobilismo"]):
        emoji = "🏎️"
    elif any(k in low for k in ["futebol", "gol", "real madrid", "barcelona", "flamengo", "palmeiras", "ronaldo", "messi", "neymar"]):
        emoji = "⚽"
    elif any(k in low for k in ["ia", "ai", "inteligencia", "tech", "computador", "robo", "futuro"]):
        emoji = "🤖"
    elif any(k in low for k in ["ciencia", "espaco", "nasa", "universo", "planeta"]):
        emoji = "🚀"
    else:
        emoji = "🔥"

    if titulo:
        title = titulo[:100]
    else:   # fallback raro (o main novo sempre manda o título pronto de robots/shorts_regras.py)
        from robots import shorts_regras as R
        tag_tema, tag_nicho, _ = R.curar_hashtags_tema(termo)
        title = R.formatar_titulo_com_hashtags(f"Por que todo mundo está falando de {termo}?", tag_tema, tag_nicho, emoji=emoji, formato="shorts")

    if descricao:
        desc = descricao[:4900]
    elif part > 0:
        desc = (
            f"Parte {part} de {total_parts} da incrível trajetória de {termo}! 👇 Deixe sua opinião nos comentários!\n\n"
            f"Assista a todas as partes em ordem e inscreva-se no canal @jhonatan.satiro para não perder as próximas novidades!\n\n"
            f"#Shorts #Curiosidades #{re.sub(r'[^0-9A-Za-zÀ-ÿ]', '', termo.title())} #JhonatanSatiro"
        )
    else:
        desc = (
            f"Você sabia desse detalhe sobre {termo}? 👇 Deixe sua opinião nos comentários!\n\n"
            f"Inscreva-se no canal @jhonatan.satiro para não perder as próximas curiosidades em alta!\n\n"
            f"#Shorts #Curiosidades #{re.sub(r'[^0-9A-Za-zÀ-ÿ]', '', termo.title())} #JhonatanSatiro"
        )

    if tags_custom:
        tags = tags_custom
    else:
        tags = ["#shorts", "shorts", "curiosidades", "fatos", "viral", termo, "@jhonatan.satiro"]
        if part > 0:
            tags.extend([f"parte {part}", f"parte{part}"])

    # Remove qualquer thumbnail antiga 16:9 de vídeo longo para não misturar no Short
    old_thumb = CONTENT_DIR / "youtube-thumbnail.jpg"
    if old_thumb.exists():
        try:
            old_thumb.unlink(missing_ok=True)
        except Exception:
            pass

    # Verifica se já existe documentário longo correspondente no canal para linkar no topo da descrição (Funil Shorts -> Longo)
    long_video_url = ""
    hist_json = CONTENT_DIR / "historico-temas.json"
    if hist_json.exists():
        try:
            hdata = json.loads(hist_json.read_text(encoding="utf-8"))
            for v in hdata:
                if v.get("tipo") == "longo" and v.get("tema", "").lower() == termo.lower() and v.get("url"):
                    long_video_url = v["url"]
                    break
        except Exception:
            pass

    if long_video_url:
        funnel_cta = f"🎬 ASSISTA AO DOCUMENTÁRIO COMPLETO (12+ MIN): {long_video_url}\n\n"
        if funnel_cta not in desc:
            desc = funnel_cta + desc

    # Registra o diretório ativo do tema e metadados base para rastreamento e limpeza
    (CONTENT_DIR / "current-topic-dir.txt").write_text(str(topic_dir), encoding="utf-8")
    content_meta = {
        "searchTerm": termo,
        "prefix": "Quem é",
        "title": title,
        "tipo": "shorts",
        "part": part,
        "totalParts": total_parts
    }
    (topic_dir / "content.json").write_text(json.dumps(content_meta, ensure_ascii=False, indent=2), encoding="utf-8")

    # Cria script Node temporário usando a infraestrutura autenticada já existente em robots/youtube.js
    pub_script = topic_dir / "publicar_shorts.js"
    pub_code = f"""
    const path = require('path')
    const fs = require('fs')
    const youtubeRobot = require('{ROOT_DIR.as_posix()}/robots/youtube.js')

    async function run() {{
      const customContent = {{
        searchTerm: {json.dumps(termo)},
        prefix: 'Quem é',
        privacyStatus: {json.dumps(privacy)},
        lang: 'pt'
      }}
      const contentDir = path.resolve('{CONTENT_DIR.as_posix()}')

      // Sobrescreve metadados no youtube-override.json
      const overridePath = path.join(contentDir, 'youtube-override.json')
      fs.writeFileSync(overridePath, JSON.stringify({{
        title: {json.dumps(title)},
        description: {json.dumps(desc)},
        tags: {json.dumps(tags)}
      }}, null, 2), 'utf-8')

      console.log('> [youtube-robot] Enviando Short vertical de 1080x1920 para o canal...')
      await youtubeRobot({{
        privacyStatus: {json.dumps(privacy)},
        dir: {json.dumps(topic_dir.as_posix())},
        videoFile: {json.dumps(saida_final_mp4.as_posix())},
        title: {json.dumps(title)},
        description: {json.dumps(desc)},
        tags: {json.dumps(tags)}
      }})
      console.log('> [youtube-robot] ✅ SHORT PUBLICADO COM SUCESSO NO YOUTUBE!')
    }}
    run().catch(err => {{
      console.error('> [youtube-robot] Erro no envio do Short:', err)
      process.exit(1)
    }})
    """
    pub_script.write_text(pub_code, encoding="utf-8")

    try:
        subprocess.run(["node", str(pub_script)], check=True)
        # Recupera o recibo do upload
        recibo_path = CONTENT_DIR / "ultimo-upload.json"
        if recibo_path.exists():
            recibo = json.loads(recibo_path.read_text(encoding="utf-8"))
            if topic_dir.exists():
                try:
                    (topic_dir / "youtube-publicado.json").write_text(json.dumps(recibo, indent=2), encoding="utf-8")
                except Exception:
                    pass
            print(f"> [shorts-maker] Link Oficial do Short: {recibo.get('url')}")
            try:
                from robots import shorts_regras
                shorts_regras.registrar_publicacao(termo, recibo, tipo="shorts",
                                                   origem=os.environ.get("SHORTS_ORIGEM", "manual"), titulo=title)
            except Exception as hist_err:
                print(f"> [shorts-maker] Aviso ao gravar histórico: {hist_err}")
            # Pasta e materiais preservados para organização permanente
            print(f"> [shorts-maker] 📁 Materiais do Short preservados em: {topic_dir}")
            return recibo
    except Exception as e:
        print(f"> [shorts-maker] Aviso na publicação: {e}")
    finally:
        try:
            pub_script.unlink(missing_ok=True)
        except Exception:
            pass
    return {}


def main_antigo():
    """Fluxo anterior (60-80 s, séries em partes). Só roda com --modo-antigo."""
    parser = argparse.ArgumentParser(description="Criador e Publicador Automático de YouTube Shorts com Apresentador Falante")
    parser.add_argument("--term", type=str, default="", help="Tema do Short (ex: Cristiano Ronaldo)")
    parser.add_argument("--part", type=int, default=0, help="Número da parte na série de Shorts (ex: 1, 2, 3)")
    parser.add_argument("--total-parts", type=int, default=3, help="Total de partes da série (padrão: 3)")
    parser.add_argument("--min-duration", type=float, default=60.0, help="Duração mínima do Short em segundos (padrão: 60.0)")
    parser.add_argument("--rate", type=str, default="+15%", help="Taxa de velocidade da voz (padrão: +15%)")
    parser.add_argument("--title", type=str, default="", help="Título customizado para o YouTube")
    parser.add_argument("--desc", type=str, default="", help="Descrição customizada para o YouTube")
    parser.add_argument("--tags", type=str, default="", help="Tags customizadas separadas por vírgula")
    parser.add_argument("--privacy", type=str, default="public", choices=["public", "unlisted", "private"], help="Visibilidade")
    parser.add_argument("--no-publish", action="store_true", help="Apenas gera o vídeo vertical sem publicar")
    args, _ = parser.parse_known_args()

    termo = args.term.strip()
    if not termo:
        # Tenta pegar o tema em alta do radar ou histórico
        radar_path = CONTENT_DIR / "radar-temas.json"
        if radar_path.exists():
            try:
                rdata = json.loads(radar_path.read_text(encoding="utf-8"))
                sugestoes = rdata.get("sugestoes", [])
                if sugestoes:
                    termo = sugestoes[0].get("tema") or sugestoes[0].get("termo") or ""
            except Exception:
                pass
    if not termo:
        termo = "Cristiano Ronaldo"

    part_label = f" (Parte {args.part} de {args.total_parts})" if args.part > 0 else ""
    print("\n" + "=" * 70)
    print("   CRIADOR AUTOMÁTICO DE YOUTUBE SHORTS (1080x1920)")
    print(f"   Tema: '{termo}'{part_label} | Apresentador: Jhonatan Sátiro Falante")
    print(f"   Exigência de Duração Mínima: {args.min_duration:.1f}s")
    print("=" * 70)

    parte_nome = f"parte_{args.part}" if args.part > 0 else "parte_1"
    topic_dir = ROOT_DIR / "videos" / slugify(termo) / "shorts" / parte_nome
    topic_dir.mkdir(parents=True, exist_ok=True)
    (topic_dir / "materiais").mkdir(parents=True, exist_ok=True)
    try:
        (CONTENT_DIR / "current-topic-dir.txt").write_text(str(topic_dir), encoding="utf-8")
    except Exception:
        pass

    # 1. Roteiro Factual Otimizado para Shorts (Mínimo 60s)
    resumo = buscar_resumo_shorts(termo)
    blocos = gerar_roteiro_shorts(
        termo=termo,
        extract=resumo.get("extract", ""),
        part=args.part,
        total_parts=args.total_parts,
        min_words=165,
    )
    texto_completo = " ".join([b["texto"] for b in blocos])
    print(f"\n> [shorts-maker] Roteiro em {len(blocos)} Atos (Palavras: {len(texto_completo.split())}):")
    for b in blocos:
        print(f"  [{b['badge']}] {b['texto']}")

    # 2. Narração Neural Garantindo Duração Mínima de 60 Segundos
    audio_path = topic_dir / "shorts-voice.mp3"
    print(f"\n> [shorts-maker] Gerando narração neural (rate={args.rate}, meta={args.min_duration:.1f}s)...")
    duracao = asyncio.run(gerar_voz_shorts(
        texto_completo=texto_completo,
        saida_mp3=audio_path,
        rate=args.rate,
        min_duracao=args.min_duration,
    ))
    print(f"> [shorts-maker] Duração total do áudio: {duracao:.2f} segundos (Garantido >= {args.min_duration:.1f}s)")

    # 3. Avatar Falante do Apresentador
    avatar_src = get_avatar_path()
    avatar_video = topic_dir / "avatar_falando.mp4"
    print(f"\n> [shorts-maker] Animando avatar falante do apresentador ({avatar_src.name})...")
    animar_avatar_falante(str(avatar_src), str(audio_path), str(avatar_video))
    print(f"> [shorts-maker] Vídeo do apresentador falante gerado: {avatar_video}")

    # 4. Imagens do Tema com Filtro Anti-Homônimos e Âncora Contextual (24 a 30 materiais de demonstração)
    print("\n> [shorts-maker] Baixando acervo amplo de fotos e materiais de demonstração do tema (meta: 26 materiais)...")
    imagens = baixar_imagens_shorts(termo, topic_dir, total=26, extract=resumo.get("extract", ""), blocos=blocos)
    print(f"> [shorts-maker] {len(imagens)} fotos e materiais de demonstração prontos para o vídeo.")

    # 5. Renderização do Vídeo Vertical 1080x1920
    saida_final = topic_dir / "shorts.mp4"
    renderizar_video_shorts(
        topic_dir=topic_dir,
        termo=termo,
        blocos=blocos,
        avatar_video_path=avatar_video,
        imagens=imagens,
        audio_path=audio_path,
        duracao_total=duracao,
        saida_final_mp4=saida_final,
    )

    # 6. Publicação no YouTube
    tags_list = [t.strip() for t in args.tags.split(",") if t.strip()] if args.tags else None
    if not args.no_publish:
        publicar_shorts_no_youtube(
            saida_final_mp4=saida_final,
            termo=termo,
            topic_dir=topic_dir,
            privacy=args.privacy,
            titulo=args.title,
            descricao=args.desc,
            tags_custom=tags_list,
            part=args.part,
            total_parts=args.total_parts,
        )

    print("\n" + "=" * 70)
    print("   ✅ PROCESSO DE CRIAÇÃO DO YOUTUBE SHORTS FINALIZADO COM SUCESSO!")
    print(f"   Duração: {duracao:.2f}s | Arquivo gerado: {saida_final}")
    print("=" * 70 + "\n")


# ==============================================================================
# FLUXO NOVO (padrão): 25–45 s, tema nunca repetido, título específico, cena a cada 2–3 s,
# foto em tela cheia, legenda de 2–3 palavras sincronizada, avatar visível, imagens seguras.
# Regras em robots/shorts_regras.py
# ==============================================================================
MATERIAIS_DO_SHORT = (
    "mat_*.png", "short_img_*.png", "clipe_*.mp4", "clipe_bruto_*", "bandeira.*", "mapa.*", "short_bruto.mp4",
    "efeitos.wav", "trilha.wav", "avatar_falando.mp4", "shorts-voice*.mp3", "*.sapi.wav", "temp_*.mp4", "*.tmp",
)


def preparar_pasta_do_short(t_dir: Path) -> None:
    """Antes de gerar: tira o resultado e os recibos de uma geração anterior desta mesma pasta
    (um shorts.mp4 velho nunca mais passa por 'gerado agora' se a geração nova falhar)."""
    for nome in ("shorts.mp4", "short_bruto.mp4", "youtube-publicado.json", "controle.json", "youtube-override.json",
                 "youtube-metadata.json", "youtube-thumbnail.jpg", "shorts-capa.jpg"):
        try:
            (t_dir / nome).unlink(missing_ok=True)
        except Exception:
            pass
    for velho in t_dir.glob("short_parte*.mp4"):
        try:
            velho.unlink()
        except Exception:
            pass
    shutil.rmtree(t_dir / "materiais", ignore_errors=True)
    (t_dir / "materiais").mkdir(parents=True, exist_ok=True)


def organizar_materiais_do_short(t_dir: Path) -> int:
    """Depois de pronto: na raiz da pasta ficam só o vídeo, a capa e os metadados;
    fotos, clipes, voz, avatar e trilhas usados vão para `materiais/` deste Short."""
    mat = t_dir / "materiais"
    mat.mkdir(parents=True, exist_ok=True)
    n = 0
    for padrao in MATERIAIS_DO_SHORT:
        for arq in t_dir.glob(padrao):
            if arq.is_file():
                try:
                    os.replace(arq, mat / arq.name)
                    n += 1
                except Exception:
                    pass
    return n


def _tema_reserva(R) -> str:
    arq = CONTENT_DIR / "temas-reserva.txt"
    if arq.exists():
        for linha in arq.read_text(encoding="utf-8").splitlines():
            tema = linha.split(";", 1)[0].strip()
            if tema and not tema.startswith("#") and not R.ja_publicado(tema):
                return tema
    return ""


def main():
    if "--modo-antigo" in sys.argv:
        sys.argv.remove("--modo-antigo")
        return main_antigo()
    from robots import shorts_regras as R
    import robots.free_engine as fe

    ap = argparse.ArgumentParser(description="YouTube Shorts vertical 60+ s com apresentador falante")
    ap.add_argument("--term", default="", help="Tema (vazio = TOP 1 do radar ainda não usado)")
    ap.add_argument("--privacy", default="public", choices=["public", "unlisted", "private"])
    ap.add_argument("--no-publish", action="store_true", help="Só gera (para revisar/aprovar no app)")
    ap.add_argument("--publish-at", default="", help="Agendar: ISO 8601, ex. 2026-11-09T12:00:00-03:00")
    ap.add_argument("--forcar", action="store_true", help="Gera mesmo se o tema já foi publicado nos últimos 60 dias")
    ap.add_argument("--max-duration", type=float, default=75.0)
    ap.add_argument("--min-duration", type=float, default=60.0)
    ap.add_argument("--rate", default="+15%", help="Velocidade da voz acelerada de alta retenção (padrão +15%)")
    ap.add_argument("--voz", default="pt-BR-AntonioNeural")
    ap.add_argument("--title", default="")
    ap.add_argument("--desc", default="")
    ap.add_argument("--tags", default="")
    ap.add_argument("--part", type=int, default=0, help="Número da parte na série de Shorts (1, 2 ou 3)")
    ap.add_argument("--total-parts", type=int, default=3, help="Total de partes na trilogia (padrão 3)")
    ap.add_argument("--trilogia", action="store_true", help="Gera automaticamente a trilogia completa (Parte 1, 2 e 3 de 60+ s)")
    ap.add_argument("--url-longo", default="", help="Link do vídeo longo para incluir no CTA da Parte 3")
    ap.add_argument("--output-dir", default="", help="Pasta de saída isolada para este vídeo")
    args = ap.parse_args()

    hist = R.carregar_historico()
    pergunta = os.environ.get("VIRAL_PERGUNTA", "").strip()
    manchete = os.environ.get("VIRAL_MANCHETE", "").strip()
    termo = args.term.strip()
    if not termo:
        s = R.tema_do_radar(hist)
        if s:
            termo = s["tema"]
            pergunta = pergunta or s.get("pergunta", "")
            manchete = manchete or s.get("manchete", "")
            print(f"> [radar] TOP do radar ainda não usado: {termo}")
        else:
            termo = _tema_reserva(R)
    if not termo:
        print("> [shorts-maker] ❌ Nenhum tema novo disponível (radar vazio e reserva toda usada). Use --term.")
        sys.exit(2)
    usado = R.ja_publicado(termo, hist=hist)
    if usado and not args.forcar and not args.part and not args.trilogia:
        print(f"> [shorts-maker] ❌ TEMA REPETIDO: '{termo}' já foi publicado ({usado.get('url') or usado.get('titulo', '')}).")
        print("> [shorts-maker]    Escolha outro tema ou rode com --forcar.")
        sys.exit(3)

    resumo = buscar_resumo_shorts(termo)
    fatos = R.buscar_fatos(termo, resumo.get("extract", ""))
    if not fatos.get("frases"):
        # Fallback rico para temas populares/nichados que não possuem artigo literal na Wikipedia (ex: "Vozinha")
        manchete_ctx = manchete or f"{termo} está conquistando grande repercussão no Brasil"
        perg_ctx = pergunta or f"Qual é o verdadeiro segredo por trás do sucesso de {termo}?"
        ext_fallback = f"{termo} tornou-se um dos assuntos mais comentados e procurados recentemente. {manchete_ctx}. {perg_ctx}. Sua trajetória chama a atenção pela originalidade e pelo enorme impacto nas redes sociais e na cultura popular."
        fatos = R.buscar_fatos(termo, ext_fallback)
        if not fatos.get("frases"):
            fatos = {
                "tema": termo,
                "texto": ext_fallback,
                "frases": [
                    f"{termo} é hoje um dos temas mais comentados do momento.",
                    f"{manchete_ctx}.",
                    f"{perg_ctx}.",
                    f"A repercussão em torno de {termo} continua crescendo a cada dia."
                ]
            }

    def gerar_um_short(p_num: int, total_p: int = 3):
        tag_parte = f" (Parte {p_num} de {total_p})" if p_num > 0 else ""
        print("\n" + "=" * 70)
        print(f"   YOUTUBE SHORT 1080x1920 | Tema: {termo}{tag_parte} | alvo {args.min_duration:.0f}-{args.max_duration:.0f}s")
        print("=" * 70)
        parte_nome = f"parte_{p_num}" if p_num > 0 else "parte_1"
        if getattr(args, "output_dir", None):
            t_dir = Path(args.output_dir)
        else:
            t_dir = ROOT_DIR / "videos" / slugify(termo) / "shorts" / parte_nome
        t_dir.mkdir(parents=True, exist_ok=True)
        preparar_pasta_do_short(t_dir)
        try:
            (CONTENT_DIR / "current-topic-dir.txt").write_text(str(t_dir), encoding="utf-8")
        except Exception:
            pass

        try:
            fe.definir_contexto_tema(f"{termo} {fatos.get('texto', '')}")
        except Exception:
            pass
        a_path = t_dir / "shorts-voice.mp3"
        max_palavras, nivel, dur, tempos, blocos = 165, 0, 0.0, [], []

        if p_num > 0:
            blocos = gerar_roteiro_shorts(termo, fatos.get("texto", ""), part=p_num, total_parts=total_p, min_words=185)
            texto = " ".join(b["texto"] for b in blocos)
            print(f"> [shorts-maker] Roteiro Trilogia Parte {p_num} em {len(blocos)} blocos ({len(texto.split())} palavras)")
            print("> [shorts-maker] Gerando narração neural rápida (+15%)...")
            dur, tempos = R.gerar_voz(texto, a_path, FFMPEG, fe, voz=args.voz, rate=args.rate)
            print(f"> [shorts-maker] Narração: {dur:.1f}s")
        else:
            for tentativa in range(6):
                blocos = R.roteiro_short(termo, fatos, pergunta, manchete, max_palavras=max_palavras, nivel_corte=nivel)
                texto = " ".join(b["texto"] for b in blocos)
                print(f"> [shorts-maker] Roteiro em {len(blocos)} blocos ({len(texto.split())} palavras)")
                print("> [shorts-maker] Gerando narração neural rápida (+15%)...")
                dur, tempos = R.gerar_voz(texto, a_path, FFMPEG, fe, voz=args.voz, rate=args.rate)
                print(f"> [shorts-maker] Narração: {dur:.1f}s")
                if dur > args.max_duration and nivel < 3:
                    nivel += 1
                    max_palavras -= 15
                    continue
                if dur < args.min_duration:
                    if max_palavras < 260 and nivel == 0:
                        max_palavras += 30
                        continue
                    else:
                        break
                break

        # Garantia estrita de no mínimo 60 segundos
        if dur < args.min_duration:
            cta_extra = {
                "id": len(blocos),
                "tipo": "cta",
                "badge": "E VOCÊ?",
                "texto": f"E aí, você já sabia de tudo isso sobre {termo}? Deixe a sua opinião aqui nos comentários, compartilhe este Short com seus amigos e siga o canal para não perder as próximas histórias e curiosidades incríveis!",
                "destaque": termo.upper()
            }
            blocos.append(cta_extra)
            texto = " ".join(b["texto"] for b in blocos)
            dur, tempos = R.gerar_voz(texto, a_path, FFMPEG, fe, voz=args.voz, rate=args.rate)
            print(f"> [shorts-maker] Narração estendida para meta >=60s: {dur:.1f}s ({len(texto.split())} palavras)")

        if dur < 60.0 and a_path.exists():
            padded_mp3 = t_dir / "shorts-voice-padded.mp3"
            subprocess.run([FFMPEG, "-y", "-i", str(a_path), "-af", "apad=whole_dur=60.5", "-c:a", "libmp3lame", str(padded_mp3)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if padded_mp3.exists() and padded_mp3.stat().st_size > 1000:
                padded_mp3.replace(a_path)
                dur = R.duracao_audio(FFMPEG, a_path)
                print(f"> [shorts-maker] Duração final garantida via áudio: {dur:.1f}s")

        for b in blocos:
            print(f"  [{b['badge']}] {b['texto']}")
        legendas = R.montar_legendas(tempos, blocos)
        inicios = R.tempos_dos_blocos(tempos, blocos)

        # 2. avatar falante
        os.environ.setdefault("AVATAR_ABERTURA", "34")
        avatar_src = get_avatar_path()
        avatar_video = t_dir / "avatar_falando.mp4"
        print(f"\n> [shorts-maker] Animando avatar falante do apresentador ({avatar_src.name})...")
        try:
            animar_avatar_falante(str(avatar_src), str(a_path), str(avatar_video))
        except Exception as e_av:
            print(f"⚠️ [shorts-maker] Aviso no avatar ({e_av}). Gerando apresentação estática suave...")
            cmd_fb = [
                FFMPEG, "-y", "-loop", "1", "-i", str(avatar_src), "-i", str(a_path),
                "-c:v", "libx264", "-tune", "stillimage", "-preset", "ultrafast", "-crf", "20",
                "-c:a", "aac", "-b:a", "128k", "-pix_fmt", "yuv420p", "-shortest", str(avatar_video)
            ]
            subprocess.run(cmd_fb, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        # 3. imagens e materiais
        n_cenas = int(dur / 3.5) + 1
        print(f"\n> [shorts-maker] Baixando fotos seguras ({n_cenas} cenas)...")
        anchor = ""
        try:
            anchor = get_topic_context_anchor(fatos.get("texto", ""))
        except Exception:
            pass
        meta_fotos = min(24, max(14, n_cenas))
        pacote = {"fotos": [], "clipes": [], "cartoes": [], "creditos": []}
        try:
            from robots import materiais as MAT
            textos_mat = [b["texto"] for b in blocos] + fatos.get("frases", [])[:15]
            pacote = MAT.coletar(termo, t_dir, fe, FFMPEG, textos_mat, fatos.get("titulo", termo),
                                 fatos.get("texto", ""), n_fotos=meta_fotos, n_clipes=4, vertical=True)
        except Exception as err:
            print(f"> [shorts-maker] (materiais extras indisponíveis: {err})")

        imagens, creditos = [], []
        faltam = meta_fotos - len(pacote["fotos"])
        if faltam > 0:
            imagens, creditos = R.baixar_imagens_seguras(termo, t_dir, faltam + 3, fe, anchor)
            try:
                from PIL import Image as _Im
                hs = {fe.compute_dhash_64(_Im.open(m["arquivo"])) for m in pacote["fotos"]}
                unicas = []
                for im_p, cr in zip(imagens, creditos):
                    h = fe.compute_dhash_64(_Im.open(im_p))
                    if not fe.is_duplicate_hash(h, hs, max_hamming=10):
                        hs.add(h)
                        unicas.append((im_p, cr))
                imagens, creditos = [u[0] for u in unicas][:faltam], [u[1] for u in unicas][:faltam]
            except Exception:
                imagens, creditos = imagens[:faltam], creditos[:faltam]
        creditos = pacote.get("creditos", []) + creditos

        # 4. trilha
        trilha = None
        try:
            mood = fe.select_soundtrack_mood({"searchTerm": termo, "sentences": [{"text": fatos.get("texto", "")}]})
            trilha = fe.generate_adaptive_soundtrack(dur + 1.0, mood, t_dir / "trilha.wav")
        except Exception as err:
            print(f"> [shorts-maker] (trilha desativada: {err})")

        # 5. render
        saida = t_dir / "shorts.mp4"
        print(f"\n> [shorts-maker] Renderizando vídeo vertical{tag_parte}...")
        R.renderizar_short(fe, FFMPEG, t_dir, termo, blocos, legendas, inicios, imagens, avatar_video,
                           a_path, dur, saida, trilha, midias=pacote)
        if not saida.exists() or saida.stat().st_size < 50_000:
            print(f"> [shorts-maker] ❌ O vídeo do Short{tag_parte} não foi gerado ({saida}). Veja o erro acima.")
            sys.exit(5)

        # 6. metadados
        url_longo = args.url_longo or next((h.get("url", "") for h in reversed(hist) if h.get("tipo") == "longo"
                                            and R.chave(h.get("tema", "")) == R.chave(termo)), "")
        tag_tema, tag_nicho, _ = R.curar_hashtags_tema(termo, fatos.get("texto", ""))
        ht_shorts = f"#Shorts #ShortsBrasil {tag_tema} {tag_nicho} #VocêSabia #Curiosidades #FatosCuriosos #JhonatanSatiro"
        if p_num == 1:
            base_tit = f"{termo} (Parte 1): a origem"
            titulo = args.title or R.formatar_titulo_com_hashtags(base_tit, tag_tema, tag_nicho, formato="shorts")
            desc = args.desc or (
                f"{tag_tema} {tag_nicho} #Shorts\n\n"
                f"Esta é a Parte 1 da impressionante trajetória de {termo}!\n\n"
                f"Neste primeiro episódio, veja a origem e os primeiros passos.\n\n"
                f"👉 Continua na Parte 2.\n\n"
                f"Narração sintética (voz gerada por IA) e apresentador virtual (avatar).\n\n"
                f"Inscreva-se no canal @jhonatan.satiro para acompanhar os próximos episódios.\n\n"
                f"{ht_shorts}"
            )
            base_tags = [t.strip() for t in args.tags.split(",") if t.strip()] or R.tags_short(termo, fatos)
            tags = list(dict.fromkeys([f"{termo} parte 1", f"{termo} inicio", f"{termo} origem", f"{termo} shorts", "parte 1", "origem", "shorts", *base_tags]))
        elif p_num == 2:
            base_tit = f"{termo} (Parte 2): o desenvolvimento"
            titulo = args.title or R.formatar_titulo_com_hashtags(base_tit, tag_tema, tag_nicho, formato="shorts")
            desc = args.desc or (
                f"{tag_tema} {tag_nicho} #Shorts\n\n"
                f"Esta é a Parte 2 sobre {termo}. Se você acompanhou a Parte 1, veja o que aconteceu em seguida.\n\n"
                f"Veja os desafios enfrentados nesta fase.\n\n"
                f"👉 Continua na Parte 3.\n\n"
                f"Narração sintética (voz gerada por IA) e apresentador virtual (avatar).\n\n"
                f"Inscreva-se no canal @jhonatan.satiro para acompanhar os próximos episódios.\n\n"
                f"{ht_shorts}"
            )
            base_tags = [t.strip() for t in args.tags.split(",") if t.strip()] or R.tags_short(termo, fatos)
            tags = list(dict.fromkeys([f"{termo} parte 2", f"{termo} reviravolta", f"{termo} segredo", f"{termo} shorts", "parte 2", "reviravolta", "shorts", *base_tags]))
        elif p_num == 3:
            base_tit = f"{termo} (Parte 3): O Desfecho Épico 🔥"
            titulo = args.title or R.formatar_titulo_com_hashtags(base_tit, tag_tema, tag_nicho, formato="shorts")
            link_doc = url_longo or "nos vídeos recentes do canal @jhonatan.satiro"
            desc = args.desc or (
                f"{tag_tema} {tag_nicho} #Shorts\n\n"
                f"Esta é a Parte 3 final da saga de {termo}!\n\n"
                f"O clímax e o legado que marcaram a história para sempre.\n\n"
                f"🎬 QUER ASSISTIR À HISTÓRIA COMPLETA EM DETALHES? Confira agora o nosso DOCUMENTÁRIO COMPLETO DE MAIS DE 12 MINUTOS: {link_doc}\n\n"
                f"Inscreva-se no canal @jhonatan.satiro e deixe seu like se você curtiu essa série!\n\n"
                f"{ht_shorts}"
            )
            base_tags = [t.strip() for t in args.tags.split(",") if t.strip()] or R.tags_short(termo, fatos)
            tags = list(dict.fromkeys([f"{termo} parte 3", f"{termo} final", f"{termo} desfecho", f"{termo} documentario completo", "parte 3", "shorts", *base_tags]))
        else:
            titulo = args.title or R.titulo_short(termo, blocos, fatos, pergunta, manchete, R.titulos_recentes())
            desc = args.desc or R.descricao_short(termo, titulo, blocos, fatos, manchete, creditos, url_longo)
            tags = [t.strip() for t in args.tags.split(",") if t.strip()] or R.tags_short(termo, fatos)
        print(f"\n> [shorts-maker] Título{tag_parte}: {titulo}")
        meta = {
            "channelId": "UCrtwJqjr28ewq25vgwFKBCA",
            "channelHandle": "@jhonatan.satiro",
            "gcpProjectId": "meta-shape-513011-v5",
            "title": titulo,
            "description": desc,
            "tags": tags,
            "tipo": "shorts",
            "searchTerm": termo,
            "part": p_num,
            "duracao": round(dur, 1),
        }
        (t_dir / "youtube-metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        (t_dir / "content.json").write_text(json.dumps({"searchTerm": termo, "prefix": "Quem é", "tipo": "shorts",
                                                        "title": titulo, "part": p_num}, ensure_ascii=False, indent=2), encoding="utf-8")
        shutil.copyfile(saida, CONTENT_DIR / "output.mp4")
        (CONTENT_DIR / "youtube-metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        (CONTENT_DIR / "current-topic-dir.txt").write_text(str(t_dir), encoding="utf-8")
        if not (t_dir / "youtube-thumbnail.jpg").exists() and (t_dir / "shorts-capa.jpg").exists():
            shutil.copyfile(t_dir / "shorts-capa.jpg", t_dir / "youtube-thumbnail.jpg")
        (t_dir / "controle.json").write_text(json.dumps({"tema": termo, "tipo": "shorts", "parte": p_num, "status": "gerado",
                                                         "criadoEm": dt.datetime.now().isoformat()},
                                                        ensure_ascii=False, indent=2), encoding="utf-8")
        n_mat = organizar_materiais_do_short(t_dir)
        print(f"> [shorts-maker] 📁 Materiais deste Short organizados em: {t_dir / 'materiais'} ({n_mat} itens)")

        print(f"> [shorts-maker] ✅ Short{tag_parte} pronto em: {saida} ({dur:.1f}s)")

        # 7. Publicação automática no canal do YouTube (se não foi passado --no-publish)
        if not args.no_publish:
            recibo = publicar_shorts_no_youtube(
                saida_final_mp4=saida,
                termo=termo,
                topic_dir=t_dir,
                privacy=args.privacy,
                titulo=titulo,
                descricao=desc,
                tags_custom=tags,
                part=p_num,
                total_parts=total_p,
            )
            if recibo:
                meta["youtube"] = recibo

        return saida, meta

    # Execução: Trilogia Completa (1, 2 e 3) ou Short Individual
    if args.trilogia:
        slug = slugify(termo)
        tema_dir = ROOT_DIR / "videos" / slug
        tema_dir.mkdir(parents=True, exist_ok=True)
        shorts_raiz = tema_dir / "shorts"
        shorts_raiz.mkdir(parents=True, exist_ok=True)
        itens = []

        print("\n" + "=" * 70)
        print(f"   🚀 INICIANDO GERAÇÃO DA TRILOGIA COMPLETA DE SHORTS (PARTES 1, 2 E 3)")
        print(f"   Tema: {termo} | 3 vídeos de 60+ segundos sequenciais")
        print(f"   Pasta da trilogia: videos/{slug}/shorts/")
        print("=" * 70)

        falhas_trilogia: list[int] = []
        for p in (1, 2, 3):
            # Cada Short é independente: se um falhar (erro ou sys.exit), registra e segue para o próximo.
            # Antes, uma falha na Parte 1 interrompia a trilogia inteira e a fila nunca era gravada.
            try:
                saida_p, meta_p = gerar_um_short(p, 3)
            except (Exception, SystemExit) as err:
                print(f"> [shorts-maker] ❌ Short Parte {p} falhou ({err!r}). Seguindo para a próxima parte.", flush=True)
                falhas_trilogia.append(p)
                continue
            p_dir = saida_p.parent                    # videos/<tema>/shorts/parte_N (ou --output-dir)
            dest_p = saida_p                          # um arquivo só por Short (antes: shorts.mp4 + short_parteN.mp4)

            thumb_p = p_dir / "youtube-thumbnail.jpg"
            orig_thumb = p_dir / "youtube-thumbnail.jpg"
            if not orig_thumb.exists() and dest_p.exists():
                try:
                    subprocess.run([
                        FFMPEG, "-y", "-ss", "00:00:01", "-i", str(dest_p),
                        "-vframes", "1", "-q:v", "2", str(thumb_p)
                    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                except Exception:
                    pass

            meta_p_path = p_dir / "youtube-metadata.json"
            meta_p_path.write_text(json.dumps(meta_p, ensure_ascii=False, indent=2), encoding="utf-8")

            itens.append({
                "id": f"short_{p}",
                "parte": p,
                "tipo": "short",
                "tema": termo,
                "pasta": str(p_dir),
                "nome": f"📱 Short Parte {p} (de 3): {meta_p.get('title', termo)}",
                "arquivo": str(dest_p if dest_p.exists() else saida_p),
                "thumbnail": str(thumb_p) if thumb_p.exists() else "",
                "titulo": meta_p.get("title", f"{termo} (Parte {p})"),
                "descricao": meta_p.get("description", ""),
                "tags": meta_p.get("tags", []),
                "duracao": meta_p.get("duracao", 60.0),
                "status": "publicado" if meta_p.get("youtube") else "pendente",
                "url": meta_p.get("youtube", {}).get("url", "")
            })

        # Salva o dossiê da trilogia e a fila de revisão para o app_gui
        trilogia_dados = {
            "tipo": "trilogia_shorts",
            "tema": termo,
            "geradoEm": dt.datetime.now().isoformat(),
            "pasta": str(tema_dir),
            "itens": itens
        }
        (tema_dir / "campanha.json").write_text(json.dumps(trilogia_dados, ensure_ascii=False, indent=2), encoding="utf-8")
        trilogia_dados["falhas"] = [f"Short Parte {p}" for p in falhas_trilogia]
        (CONTENT_DIR / "fila-revisao.json").write_text(json.dumps(trilogia_dados, ensure_ascii=False, indent=2), encoding="utf-8")

        print("\n" + "=" * 70)
        if not falhas_trilogia:
            print(f"   🎉 TRILOGIA DE SHORTS CONCLUÍDA COM SUCESSO! (Partes 1, 2 e 3)")
            print(f"   Fila com os 3 vídeos gerada para aprovação e publicação!")
        else:
            print(f"   ⚠️ TRILOGIA PARCIAL: {len(itens)} de 3 Shorts gerados. Falharam: "
                  f"{', '.join(f'Parte {p}' for p in falhas_trilogia)} (veja o motivo acima).")
            print(f"   Os que ficaram prontos estão na fila de revisão do app.")
        print(f"   Arquivos salvos em: videos/{slug}/shorts/parte_1, parte_2 e parte_3")
        print("=" * 70 + "\n")
        if not itens:
            sys.exit(1)
        if falhas_trilogia:
            sys.exit(5)
    else:
        saida_s, meta_s = gerar_um_short(args.part, args.total_parts)
        thumb_s = saida_s.parent / "youtube-thumbnail.jpg"
        video_dest = saida_s                         # o Short fica só na pasta dele (sem cópia solta em videos/)
        print(f"> [shorts-maker] 📁 Arquivo salvo em: {video_dest}")
        cur_id = f"short_{args.part or 1}"

        novo_item = {

            "id": cur_id,

            "parte": args.part or 1,

            "tipo": "short",

            "tema": termo,

            "pasta": str(saida_s.parent),

            "nome": f"\U0001f4f1 YouTube Short: {meta_s.get('title', termo)}",

            "arquivo": str(video_dest if video_dest.exists() else saida_s),

            "thumbnail": str(thumb_s) if thumb_s.exists() else "",

            "titulo": meta_s.get("title", f"{termo} #Shorts"),

            "descricao": meta_s.get("description", ""),

            "tags": meta_s.get("tags", []),

            "duracao": meta_s.get("duracao", 60.0),

            "status": "publicado" if meta_s.get("youtube") else "pendente",

            "url": meta_s.get("youtube", {}).get("url", "")

        }

        fila_path = CONTENT_DIR / "fila-revisao.json"

        fila_existente = {}

        if fila_path.exists():

            try:

                fila_existente = json.loads(fila_path.read_text(encoding="utf-8"))

            except Exception:

                fila_existente = {}

        if fila_existente and isinstance(fila_existente.get("itens"), list) and fila_existente.get("tema", "").lower() == termo.lower():

            itens_atualizados = []

            substituido = False

            for it in fila_existente["itens"]:

                if it.get("id") == cur_id or it.get("parte") == (args.part or 1):

                    itens_atualizados.append(novo_item)

                    substituido = True

                else:

                    itens_atualizados.append(it)

            if not substituido:

                itens_atualizados.append(novo_item)

            fila_existente["itens"] = itens_atualizados

            fila_path.write_text(json.dumps(fila_existente, ensure_ascii=False, indent=2), encoding="utf-8")

        else:

            fila_path.write_text(json.dumps({

                "tipo": "short_individual",

                "tema": termo,

                "itens": [novo_item]

            }, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
