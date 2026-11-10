#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Motor de Roteiro por Regras (sem IA) - Modelo "Missões" (ver docs/estilo-edu-dark.md)

Pega os fatos extraídos do artigo (content.json -> allExtractedSentences), classifica cada
fato por tipo (origem, nome, conflito, marco, expansão, recorde, ciência, data, curiosidade),
monta um arco narrativo e escreve cada cena como:  PERGUNTA -> RESPOSTA (fato) -> ANALOGIA.

Também gera: gancho de dor/curiosidade, título do Quest Log por missão, legenda-título
de até 3 palavras, emoção da cena (cor) e o resumo final com CTA.

100% determinístico, offline e sem dependência de IA.
Uso: python robots/roteiro.py   (lê e grava content.json)
"""

import hashlib
import importlib.util
import json
import os
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
CONTENT_JSON = ROOT_DIR / "content.json"
COMENTARIO_AUTOR = ROOT_DIR / "content" / "comentario-autor.txt"
COMENTARIO_STATUS = ROOT_DIR / "content" / "comentario-status.json"
COMENTARIOS_USADOS = ROOT_DIR / "content" / "comentarios-usados"
COMENTARIO_MIN_CHARS = 200

# ------------------------------------------------------------------------------
# 1. CLASSIFICAÇÃO DOS FATOS
# ------------------------------------------------------------------------------
CATEGORIAS = {
    "origem":    r"originári|surgiu|surgem|nasceu|nascid|origem|começou|lenda|descobr|primórdios|antiguidade",
    "nome":      r"conhecid[oa] como|recebeu o nome|significado|nome de|denominad|apelid|era chamad",
    "conflito":  r"proibid|inimig|contrári às|resistênc|condenad|persegu|banid|guerra|conflito",
    "marco":     r"primeir|inaugur|abert[ao] |pela primeira vez|fundad|criad[oa] em|invent",
    # expansão = espalhar-se pelo mundo (antes "chegou/levado" pegava até bandeira vermelha de corrida)
    "expansao":  r"espalh|difundi|dissemin|se expandiu|expansão|exportad|ganhou o mundo|internacionaliz|outros países|"
                 r"introduzid[oa] (na|no|em)",
    "conquista": r"\bvenceu|vitória|pódio|campeão|campeã\b|campeões|título|medalha|conquistou|troféu|bola de ouro|eleit[oa] (o|a) melhor",
    "recorde":   r"maior|recorde|ranking|mais (negociad|comercializad|vendid|consumid)|bilhões|milhões de",
    # ciência = conteúdo científico de fato ("classifica" pegava "classificação" de corrida/campeonato)
    "ciencia":   r"espécie|substância|composto químico|científic|cientista|naturalista|molécul|laboratório|"
                 r"teoria d|estudo científico|pesquisador",
}
# prioridade de classificação (o mais específico primeiro)
PRIORIDADE = ["conflito", "nome", "origem", "conquista", "recorde", "ciencia", "marco", "expansao"]
# ordem do arco narrativo (como o modelo: gancho -> contexto -> virada -> impacto -> fechamento)
ARCO = ["origem", "nome", "conflito", "marco", "conquista", "expansao", "recorde", "ciencia"]

TITULO_QUEST = {
    "basico": "O BÁSICO", "origem": "A ORIGEM", "nome": "O NOME SECRETO", "conflito": "A PROIBIÇÃO",
    "marco": "O PRIMEIRO", "conquista": "A CONQUISTA", "expansao": "A EXPANSÃO", "recorde": "O RECORDE", "ciencia": "A CIÊNCIA",
    "data": "A DATA", "curiosidade": "O DETALHE",
}
# títulos alternativos quando a mesma categoria aparece de novo
TITULO_EXTRA = {"curiosidade": ["A CURIOSIDADE", "O BÔNUS", "O FATO RARO"], "recorde": ["O NÚMERO"],
                "conquista": ["O TÍTULO", "A VITÓRIA"],
                "origem": ["O COMEÇO"], "marco": ["O MARCO"], "expansao": ["A VIAGEM"], "data": ["A ÉPOCA"]}
EMOCAO = {"conflito": "problema", "recorde": "conquista", "marco": "conquista", "conquista": "conquista"}

PERGUNTAS = {
    "origem":      ["Mas afinal, de onde veio {T}?", "E onde tudo isso começou?"],
    "nome":        ["Agora me fala: {T} sempre teve esse nome?", "E você sabe como {T} já foi chamado?"],
    "conflito":    ["Só que nem todo mundo aceitou {T} de cara. Sabe por quê?", "E aqui vem o problema."],
    "marco":       ["E quando foi a primeira vez que isso aconteceu?", "Agora, um marco que pouca gente conhece."],
    "expansao":    ["Beleza, mas como {T} saiu de lá e ganhou o mundo?", "E como isso se espalhou?"],
    "conquista":   ["E aí veio a conquista que mudou tudo.", "Agora, o resultado que colocou {T} no mapa.",
                    "E o que veio depois disso?", "Agora vem a parte que impressiona.", "E o resultado?",
                    "Só que a história não parou aí."],
    "recorde":     ["E quem manda nesse jogo hoje?", "E quem está no topo dessa lista?"],
    "recorde_num": ["Agora vem um número que impressiona.", "E olha o tamanho disso."],
    "ciencia":     ["E o que a ciência fala sobre {T}?", "Agora a parte técnica, sem complicar."],
    "data":        ["E quando isso aconteceu?"],
    "curiosidade": ["E tem um detalhe que quase ninguém percebe.", "Agora uma curiosidade rápida.",
                    "Mais uma pra sua coleção.", "E essa aqui pouca gente sabe.", "E olha o que aconteceu em seguida.",
                    "Agora presta atenção nesse ponto.", "E aqui a história muda de rumo.", "Vamos ao próximo capítulo.",
                    "E tem mais um detalhe importante.", "Agora vem uma parte curiosa."],
}
CONECTORES = ["A resposta: ", "Olha só: ", "", "Presta atenção: ", "", "Veja: "]
# quando todas as perguntas da categoria já foram usadas
PONTES = ["Seguindo a história.", "Próximo ponto.", "Agora o capítulo seguinte.", "E continua.", "Mais um passo nessa trajetória.",
          "Na sequência.", "Vamos em frente.", "Agora outro ponto.", "Continuando.", "Mais um fato.",
          "E segue a história.", "Agora repara nisso."]

ANALOGIAS = {
    "origem":      "É tipo descobrir que aquele famoso começou do zero, lá no interior.",
    "nome":        "Imagina chegar na padaria hoje e pedir com esse nome.",
    "conflito":    "Foi igual aquela novidade que a família inteira critica no almoço de domingo... e depois todo mundo quer.",
    "marco":       "É como abrir a primeira loja de uma rede que depois vira febre no país inteiro.",
    "expansao":    "Espalhou mais rápido que fofoca em grupo de família.",
    "conquista":   "É tipo virar o jogo nos acréscimos com o estádio inteiro de pé.",
    "recorde":     "É tipo ser o artilheiro do campeonato todo santo ano.",
    "ciencia":     "Parece nome de remédio, mas é só o jeito científico de dar nome às coisas.",
    "data":        "Isso foi séculos atrás, bem antes dos seus bisavós nascerem.",
    "curiosidade": "Esse é o tipo de detalhe que você conta no churrasco e todo mundo para pra ouvir.",
}

CONTEXTOS_NARRATIVOS = {
    "origem": [
        "Esse começo modesto foi fundamental para moldar toda a base estrutural que viria a seguir.",
        "Nos primeiros estágios, praticamente ninguém conseguia prever a proporção monumental que tudo isso alcançaria.",
        "As raízes dessa história revelam a perseverança necessária para transformar uma ideia pioneira em realidade consolidada.",
    ],
    "nome": [
        "A evolução dessa nomenclatura reflete exatamente como o público e a sociedade passaram a enxergar cada aspecto dessa trajetória.",
        "Ao longo do tempo, esse termo se tornou uma assinatura inconfundível, reconhecida instantaneamente em diversos continentes.",
    ],
    "conflito": [
        "Essa turbulência colocou à prova todas as convicções envolvidas, forçando adaptações imediatas e estratégias de sobrevivência.",
        "Em momentos de crise extrema como esse, as decisões tomadas redefiniram completamente o equilíbrio de forças no setor.",
        "A superação desses obstáculos serviu como combustível direto para a virada que estava prestes a acontecer.",
    ],
    "marco": [
        "Esse acontecimento pioneiro quebrou todos os paradigmas vigentes e abriu caminho para uma nova era de realizações.",
        "A partir dessa conquista expressiva, novos horizontes foram descortinados, estabelecendo um padrão que serviu de referência mundial.",
    ],
    "expansao": [
        "O alcance exponencial desse movimento derrubou barreiras geográficas e culturais em ritmo acelerado.",
        "Com uma presença cada vez mais marcante em escala global, a influência dessa trajetória passou a impactar milhões de pessoas.",
        "Essa difusão consistente assegurou que o legado continuasse crescendo e se consolidando década após década.",
    ],
    "conquista": [
        "Resultados assim não aparecem por acaso: são anos de preparação concentrados em poucos momentos decisivos.",
        "Essa conquista mudou o patamar dessa trajetória e atraiu os olhares de quem acompanha de perto.",
    ],
    "recorde": [
        "A magnitude desses números impressiona até mesmo os pesquisadores mais experientes da atualidade.",
        "Alcançar essas marcas históricas colocou essa trajetória em uma categoria seleta que pouquíssimos conseguem atingir.",
        "Esses resultados expressivos comprovam a excelência e o nível de dedicação investido ao longo de cada etapa.",
    ],
    "ciencia": [
        "As análises técnicas e evidências documentadas confirmam com precisão cada detalhe dessa complexa dinâmica.",
        "Compreender esses fundamentos proporciona uma visão privilegiada sobre a essência de todo esse funcionamento.",
    ],
    "curiosidade": [
        "Pequenos detalhes como esse quase sempre passam despercebidos pela grande maioria das pessoas.",
        "Esse fato singular demonstra como os bastidores costumam guardar momentos surpreendentes e fascinantes.",
        "São essas particularidades que tornam a narrativa ainda mais rica, instigante e memorável para quem acompanha.",
    ],
}

TEASER = {
    "conflito": "ele já foi até proibido",
    "nome":     "ele já teve outro nome",
    "recorde":  "tem um recorde nessa história que impressiona",
}

# começos que dependem da frase anterior e precisam ser limpos
LIMPA_INICIO = re.compile(
    r"^(por esse motivo|por isso|no entanto|contudo|entretanto|além disso|dessa forma|assim|"
    r"enquanto|neste ano|naquele ano|do total)\s*,?\s*", re.IGNORECASE)


def classificar(fato: str) -> str:
    f = fato.lower()
    for cat in PRIORIDADE:
        if re.search(CATEGORIAS[cat], f):
            return cat
    if re.search(r"\b1\d{3}\b|\bséculo\b", f):
        return "data"
    return "curiosidade"


def pontuar(fato: str) -> float:
    n = len(fato)
    s = 2.0 if 50 <= n <= 190 else (1.0 if n <= 260 else 0.2)
    if re.search(r"\d", fato):
        s += 0.6
    if re.search(r"\s[A-ZÁÉÍÓÚ][a-záéíóúãõç]{3,}", fato):
        s += 0.4
    if re.search(r"^(ele|ela|eles|elas|seu|sua|este|esta|esse|essa)\b", fato, re.IGNORECASE):
        s -= 1.5
    return s


# ------------------------------------------------------------------------------
# 2. LINGUAGEM
# ------------------------------------------------------------------------------
def artigo_do_tema(term: str, primeira_frase: str = "") -> tuple[str, str, str]:
    """Retorna (forma no texto, artigo 'o'/'a'/'' , contração 'do'/'da'/'de').
    1º tenta pelo próprio artigo da Wikipedia ("O café é..." / "A inteligência artificial é...");
    se a frase começa direto pelo nome ("Alberto Santos-Dumont foi..."), é nome próprio."""
    pf = primeira_frase.strip()
    if pf and term:
        m = re.match(r"^(O|A|Os|As)\s+" + re.escape(term.split()[0]), pf, re.IGNORECASE)
        if m:
            art = m.group(1).lower()
            base = term if term.isupper() else term.lower()
            return base, art, {"o": "do", "a": "da", "os": "dos", "as": "das"}[art]
        if pf.lower().startswith(term.split()[0].lower()) and term[:1].isupper():
            return term, "", "de"
    palavras = term.split()
    nome_proprio = len(palavras) > 1 and all(p[:1].isupper() for p in palavras if len(p) > 2)
    if nome_proprio:
        return term, "", "de"
    base = term if term.isupper() else term.lower()
    fem = base.endswith(("a", "ção", "dade", "gem")) and not base.endswith(("ema", "ama", "oma"))
    return base, ("a" if fem else "o"), ("da" if fem else "do")


def limpar_fato(fato: str, term_txt: str) -> str:
    f = re.sub(r"\[[^\[\]]{0,40}\]", "", fato.strip())       # [1], [carece de fontes?]
    f = re.sub(r"\.\s*\?$", ".", f)                            # sobra ".?" de marcação removida
    f = LIMPA_INICIO.sub("", f)
    f = re.sub(r"\s+", " ", f)
    # frases longas demais deixam a cena parada (>20 s): corta na última vírgula antes de ~170 caracteres
    if len(f) > 200:
        corte = f.rfind(", ", 60, 170)
        if corte > 0:
            f = re.sub(r"\s+(e|ou|mas|que|de|da|do|com|em)$", "", f[:corte].rstrip(" ,;"), flags=re.IGNORECASE) + "."
    if f and f[0].islower():
        f = f[0].upper() + f[1:]
    return f


# Conectivos que não podem terminar uma frase (fragmentos cortados como "...de reais; porém.")
CONECTIVOS_FINAIS = {"porém", "contudo", "além", "mas", "e", "ou", "que", "de", "da", "do", "das", "dos", "em",
                     "no", "na", "nos", "nas", "com", "para", "por", "como", "pelo", "pela", "sendo", "entre",
                     "sobre", "ao", "à", "a", "o", "os", "as", "um", "uma", "se", "pois", "onde", "quando"}


def fechar_frase(t: str) -> str:
    """Termina a frase de forma completa: tira pontuação solta e conectivo no fim, e fecha com ponto."""
    t = re.sub(r"\s+", " ", t).strip()
    if not t:
        return t
    fim = t[-1] if t[-1] in "?!" else "."
    partes = t.rstrip(".;:,!?… ").split()
    while len(partes) > 3 and partes[-1].lower().strip(".,;:") in CONECTIVOS_FINAIS:
        partes.pop()
    return " ".join(partes) + fim


def escolher(lista: list, semente: str):
    h = int(hashlib.md5(semente.encode("utf-8")).hexdigest(), 16)
    return lista[h % len(lista)]


def legenda_titulo(keywords: list[str], fato: str) -> dict:  # noqa: C901
    """Legenda de até 3 palavras com 1 palavra de destaque (nunca palavra vazia)."""
    vazias = {"de", "da", "do", "das", "dos", "e", "a", "o", "na", "no", "em", "um", "uma", "que", "por", "para"}
    base = next((k for k in keywords if 1 <= len(k.split()) <= 3), "") or " ".join(fato.split()[:3])
    palavras = [p for p in re.sub(r"[^\w\s\-]", " ", base).split() if p][:3]
    candidatas = [p for p in palavras if p.lower() not in vazias] or palavras
    # prefere nome próprio (Kaffa, Arábia, Clemente); senão a palavra mais longa
    romano = re.compile(r"^[IVXLCDM]+$")
    proprios = [p for p in candidatas if p[:1].isupper() and len(p) > 3 and not romano.match(p)]
    destaque = (proprios[-1] if proprios else max(candidatas, key=len)) if candidatas else ""
    return {"texto": " ".join(palavras).upper(), "destaque": destaque.upper()}


# ------------------------------------------------------------------------------
# 3. MONTAGEM DO ROTEIRO
# ------------------------------------------------------------------------------
def montar_roteiro(content: dict, total_missoes: int = 28) -> dict:
    term = content.get("searchTerm", "").strip()
    primeira = (content.get("allExtractedSentences") or [""])[0]
    T_txt, art, contr = artigo_do_tema(term, primeira)
    T = f"{art} {T_txt}".strip()                     # "o café" / "Santos Dumont"
    pron = "ela" if art == "a" else "ele"

    min_dur = float(content.get("minDurationSec", 720.0))
    is_shorts = (
        content.get("format") == "shorts"
        or "shorts" in str(content.get("tipo", "")).lower()
        or "#shorts" in str(content.get("title", "")).lower()
        or "#shorts" in str(content.get("searchTerm", "")).lower()
    )

    pool = [s for s in content.get("allExtractedSentences", []) if s] or \
           [s.get("rawFact") or s.get("text", "") for s in content.get("sentences", [])]
    fatos = [{"fato": f, "cat": classificar(f), "score": pontuar(f), "i": i} for i, f in enumerate(pool)]
    if not fatos:
        return content

    if not is_shorts and min_dur >= 720.0:
        # Requisito estrito do canal: vídeos de 12+ minutos (720s) com narração contínua e SILÊNCIO ZERO
        if len(fatos) >= 28:
            total_missoes = 28
        else:
            total_missoes = max(16, len(fatos))

    if is_shorts or min_dur < 720.0:
        total_missoes = min(total_missoes, 7)          # vídeo curto: no máximo 7 missões, 1 fato por missão

    usados: set[int] = set()

    def pegar(cat: str | None):
        cand = [x for x in fatos if x["i"] not in usados and (cat is None or x["cat"] == cat)]
        if not cand:
            return None
        melhor = max(cand, key=lambda x: (x["score"], -x["i"]))
        usados.add(melhor["i"])
        return melhor

    # Missão 1 = o básico (primeira frase/definição do artigo)
    plano = [dict(fatos[0], cat="basico")]
    usados.add(fatos[0]["i"])
    for cat in ARCO:
        if len(plano) >= total_missoes:
            break
        f = pegar(cat)
        if f:
            plano.append(f)
    while len(plano) < total_missoes:
        f = pegar(None)
        if not f:
            break
        plano.append(f)
    # mantém a ordem do arco (origem antes de expansão etc.), básico sempre primeiro
    # ordem do ARTIGO (a Wikipédia já conta em ordem cronológica/lógica): antes o arco por categoria
    # misturava 2026 antes de 2021 e quebrava a história. Básico sempre primeiro.
    plano = [plano[0]] + sorted(plano[1:], key=lambda x: x["i"])

    cats_presentes = {p["cat"] for p in plano}
    teaser = next((TEASER[c] for c in ("conflito", "nome", "recorde") if c in cats_presentes),
                  "essa história é bem mais louca do que parece")
    n = len(plano)

    # Calibra palavras por missão para garantir fala ininterrupta de 12+ minutos (~1750 palavras sem silêncio)
    target_words_per_scene = max(62, int(1750 / n)) if (not is_shorts and min_dur >= 720.0) else 40

    analogias_usadas: set[str] = set()
    perguntas_usadas: set[str] = set()
    contextos_usados: set[str] = set()
    antigas = {i: s for i, s in enumerate(content.get("sentences", []))}
    novas = []
    repeticao: dict[str, int] = {}
    for idx, item in enumerate(plano):
        cat = item["cat"]
        vez = repeticao.get(cat, 0)
        repeticao[cat] = vez + 1
        fato = limpar_fato(item["fato"], T_txt)
        semente = f"{term}-{idx}"
        if idx == 0:
            # GANCHO: curiosidade concreta + promessa + 1ª missão, sem "fala galera"
            pergunta_viral = os.environ.get("VIRAL_PERGUNTA", "").strip()
            manchete = os.environ.get("VIRAL_MANCHETE", "").strip()
            if pergunta_viral:
                # Gancho de assunto viral: a pergunta do momento + o motivo (notícia) + promessa das missões
                contexto = f" A notícia do momento: {manchete.rstrip('.')}." if manchete else ""
                texto = (f"{pergunta_viral}{contexto} Fica comigo: são {n} missões pra você entender {T} de verdade. "
                         f"Missão um, o básico: {fato}")
            else:
                eh_pessoa = bool(re.search(r"\b(nasceu|nascid[oa]|é um|é uma|foi um|foi uma)\b", primeira[:300])) and not art
                teaser_txt = teaser.replace('ele ', pron + ' ', 1)
                if eh_pessoa:
                    abertura = f"Você sabe quem é {T_txt} de verdade? Aposto que ninguém te contou que {teaser_txt}. "
                else:
                    variantes_gancho = [
                        f"Você já ouviu falar {contr} {T_txt} a vida inteira. Mas aposto que ninguém te contou que {teaser_txt}. ",
                        f"Você sabe de onde vem {T}? Tem um detalhe dessa história que quase ninguém conta: {teaser_txt}. ",
                    ]
                    abertura = escolher(variantes_gancho, semente + "-gancho")
                texto = (abertura +
                         f"São {n} missões pra você entender {T} de verdade. Missão um, o básico: {fato}")
        else:
            # Se tiver termos de polêmica/crítica, ajusta para tom de conflito/desafio
            if re.search(r"crítica|crítico|pior|polêmica|oposição|resistência", fato, re.IGNORECASE):
                cat = "conflito"
            chave = "recorde_num" if cat == "recorde" and re.search(r"\b\d+\b", fato) else cat
            opcoes = PERGUNTAS.get(chave, PERGUNTAS["curiosidade"])
            # 1ª vez: escolha pela semente; repetições: próxima opção da lista (nunca repete a pergunta)
            base_i = opcoes.index(escolher(opcoes, f"{term}-{chave}"))
            pergunta = ""
            for k in range(len(opcoes)):                    # nunca repete a mesma pergunta no vídeo
                cand = opcoes[(base_i + vez + k) % len(opcoes)].format(T=T)
                if cand not in perguntas_usadas:
                    pergunta = cand
                    break
            if not pergunta:                               # acabaram as perguntas: ponte neutra, sem repetir
                pergunta = next((pt for pt in PONTES if pt not in perguntas_usadas), "")
            if pergunta:
                perguntas_usadas.add(pergunta)
            conector = escolher(CONECTORES, semente + "c")
            texto = f"{pergunta} {conector}{fato}"

            # Para documentários longos (>= 12 minutos), aprofunda com fatos complementares para eliminar o silêncio
            if not is_shorts and min_dur >= 720.0:
                while len(texto.split()) < target_words_per_scene:
                    extra = pegar(cat) or pegar("curiosidade") or pegar("data")
                    if not extra:
                        break
                    fato_extra = limpar_fato(extra["fato"], T_txt)
                    if fato_extra and len(fato_extra) > 20 and len(fato_extra.split()) >= 6 and fato_extra not in texto:
                        conectores_narrativos = [
                            "Além disso,",
                            "Outro ponto crucial registrado na história é que",
                            "Vale destacar também que",
                            "Paralelamente a esses acontecimentos,",
                            "Os registros da época revelam que",
                        ]
                        c_narr = escolher(conectores_narrativos, f"{semente}-extra-{len(texto)}")
                        primeira_pal = fato_extra.split()[0] if fato_extra.split() else ""
                        nome_proprio = primeira_pal.strip(",.") in term.split() or \
                            re.match(r"^[A-ZÁÉÍÓÚ][a-záéíóúãõç]+\s+[A-ZÁÉÍÓÚ]", fato_extra) or \
                            primeira_pal.strip(",.").lower() not in {"a", "o", "as", "os", "um", "uma", "em", "no", "na",
                                                                      "ao", "após", "durante", "com", "este", "esta",
                                                                      "seu", "sua", "depois", "antes", "naquele"}
                        if c_narr.endswith(("que", ",")) and fato_extra[:1].isupper() and not nome_proprio:
                            fato_extra = fato_extra[0].lower() + fato_extra[1:]   # "revelam que a avaliação..."
                        texto += f" {c_narr} {fato_extra}"

                doc_pool = CONTEXTOS_NARRATIVOS.get(cat, CONTEXTOS_NARRATIVOS["curiosidade"])
                ini_ctx = int(hashlib.md5(f"{semente}-ctx".encode("utf-8")).hexdigest(), 16) % len(doc_pool)
                doc_step = 0
                while len(texto.split()) < target_words_per_scene and doc_step < len(doc_pool):
                    frase_doc = doc_pool[(ini_ctx + doc_step) % len(doc_pool)]
                    doc_step += 1
                    if frase_doc not in texto and frase_doc not in contextos_usados:
                        texto += " " + frase_doc
                        contextos_usados.add(frase_doc)

            # vídeo curto: 1 fato por missão (sem "E mais do que isso:" juntando fatos de assuntos diferentes)

            # analogia a cada ~2 missões (o modelo usa 1 a cada 20-30 s), sem repetir
            if idx % 2 == 1 and cat in ANALOGIAS and cat not in analogias_usadas:
                texto += " " + ANALOGIAS[cat]
                analogias_usadas.add(cat)

        # CTA estratégico no MEIO do vídeo para converter espectadores engajados em inscritos e likes
        if idx == n // 2:
            texto += (
                " E se você está curtindo desvendar esses segredos, já deixa o seu like "
                "e se inscreve no canal pra desbloquear as próximas missões!"
            )
        # CTA de fechamento na ÚLTIMA missão com recapitulação + Like + Inscrição + Comentário
        if idx == n - 1:
            resumo = ", ".join(s_["questShortTitle"][3:].lower() for s_ in novas[1:])
            resumo = (resumo + ", " if resumo else "") + "e " + (TITULO_EXTRA.get(cat, [TITULO_QUEST.get(cat, "O DETALHE")])[(vez - 1) % len(TITULO_EXTRA.get(cat, ["x"]))] if vez > 0 and cat in TITULO_EXTRA else TITULO_QUEST.get(cat, "O DETALHE")).lower()
            texto += (
                f" Recapitulando as missões: {resumo}. Se esse vídeo agregou valor pra você, "
                f"deixa o seu like, se inscreve aqui no canal e conta nos comentários: quantas dessas você já sabia?"
            )

        titulo = TITULO_QUEST.get(cat, "O DETALHE")
        if vez > 0 and cat in TITULO_EXTRA:
            titulo = TITULO_EXTRA[cat][(vez - 1) % len(TITULO_EXTRA[cat])]
        anterior = antigas.get(idx, {})
        novas.append({
            **{k: v for k, v in anterior.items() if k in ("images", "imageAttribution", "googleSearchQuery")},
            "text": fechar_frase(texto),
            "rawFact": item["fato"],
            "factCategory": cat,
            "chapterTitle": f"MISSÃO {idx + 1:02d} • {titulo}",
            "questShortTitle": f"{idx + 1:02d} {titulo}",
            "questXp": 100 + 50 * idx,
            "emotion": EMOCAO.get(cat, "neutro"),
            "cameraMove": ["zoom_in", "pan_right", "zoom_out", "pan_left"][idx % 4],
            "keywords": [],
        })

    content["sentences"] = novas
    content["questLog"] = [s["questShortTitle"] for s in novas]
    content["scriptEngine"] = "roteiro.py (regras, sem IA)"
    # "A história de" + "café" -> "A história do"
    pref = content.get("prefix", "")
    if re.search(r"\bde$", pref) and contr != "de":
        content["prefix"] = re.sub(r"\bde$", contr, pref)
    return content


def aplicar_comentario_autor(content: dict) -> dict:
    """Insere o comentário próprio do autor no início do roteiro.

    O comentário é exigido pela publicação (robots/youtube.js). Ele é arquivado em
    content/comentarios-usados/ depois de usado (não é apagado), para não repetir
    no próximo vídeo sem novo texto. O resultado vai para content/comentario-status.json.
    """
    texto = COMENTARIO_AUTOR.read_text(encoding="utf-8").strip() if COMENTARIO_AUTOR.exists() else ""
    usado = len(texto) >= COMENTARIO_MIN_CHARS and bool(content.get("sentences"))
    if usado:
        s0 = content["sentences"][0]
        s0["text"] = f"{texto} {s0['text']}"
        COMENTARIOS_USADOS.mkdir(parents=True, exist_ok=True)
        destino = COMENTARIOS_USADOS / f"{datetime.now().strftime('%Y%m%d-%H%M%S')}.txt"
        shutil.move(str(COMENTARIO_AUTOR), str(destino))
        print(f"> [roteiro] Comentário do autor aplicado ({len(texto)} caracteres). Arquivo arquivado em {destino.name}.")
    else:
        print(f"> [roteiro] AVISO: sem comentário próprio do autor. Escreva content/comentario-autor.txt "
              f"(mín. {COMENTARIO_MIN_CHARS} caracteres). A publicação ficará bloqueada sem ele.")
    COMENTARIO_STATUS.write_text(
        json.dumps({"usado": usado, "caracteres": len(texto), "gerado_em": datetime.now().isoformat(timespec="seconds")},
                   ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return content


def _carregar_free_engine():
    spec = importlib.util.spec_from_file_location("free_engine", Path(__file__).with_name("free_engine.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    content = json.loads(CONTENT_JSON.read_text(encoding="utf-8"))
    if not str(content.get("lang", "pt")).startswith("pt"):
        print("> [roteiro] Idioma não-PT: mantendo roteiro original.")
        return
    min_dur = float(content.get("minDurationSec", 720.0))
    is_shorts = (
        content.get("format") == "shorts"
        or "shorts" in str(content.get("tipo", "")).lower()
        or "#shorts" in str(content.get("title", "")).lower()
        or "#shorts" in str(content.get("searchTerm", "")).lower()
    )
    texto_tema = content.get("searchTerm", "") + " " + " ".join((content.get("allExtractedSentences") or [])[:5])
    sensivel = re.search(r"financ|invest|ações|bolsa|cripto|saúde|saude|doença|medic|remédio|diagnóstico|"
                         r"eleiç|eleitor|partido|político|politica|governo|guerra", texto_tema, re.IGNORECASE)
    if sensivel:
        print(f"> [roteiro] AVISO: tema sensível detectado ('{sensivel.group(0)}'). A política do YouTube não permite "
              f"IA como especialista dando conselhos de finanças, saúde ou política. Revise antes de publicar.")
    total_m = int(content.get("maximumSentences") or 28)
    if not is_shorts and min_dur >= 720.0 and total_m < 26:
        total_m = 28
    content = montar_roteiro(content, total_m)
    content = aplicar_comentario_autor(content)

    fe = _carregar_free_engine()
    # reaproveita as funções existentes: higienização de monetização + keywords do fato novo
    if hasattr(fe, "audit_and_sanitize_monetization"):
        content = fe.audit_and_sanitize_monetization(content)
    for s in content["sentences"]:
        s["keywords"] = fe.extract_keywords_from_sentence(s["rawFact"], content.get("searchTerm", ""))
        leg = legenda_titulo(s["keywords"], s["rawFact"])
        s["captionTitle"], s["captionHighlight"] = leg["texto"], leg["destaque"]
        print(f"> [roteiro] [{s['chapterTitle']}] ({s['factCategory']}) {s['text']}")
        print(f">           legenda: {leg['texto']}  | destaque: {leg['destaque']}\n")
    CONTENT_JSON.write_text(json.dumps(content, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
