# -*- coding: utf-8 -*-
"""
idioma_textos.py — Fonte ÚNICA de textos fixos (CTA, botões, rótulos, HUD) por idioma.

Regra: NENHUM texto fixo de CTA ("inscreva-se", "comente", "deixe o like", sininho...)
pode ficar escrito direto no código em um único idioma. Tudo passa por aqui.

  - T(chave, lang, **fmt)        -> texto no idioma pedido (nunca cai em português para idioma não-PT)
  - LISTA(chave, lang)           -> listas (badges, missões)
  - localizar_ctas(texto, lang)  -> rede de segurança: troca frases de CTA em português que
                                    sobraram num texto de outro idioma (ex.: tradução offline falhou)
  - parece_pt(texto)             -> detector de português residual
Idiomas: pt-BR, pt-AO, en, es, fr, de (de-DE e de-AT usam "de").
"""
from __future__ import annotations

import re

# --------------------------------------------------------------------------------------
# Normalização de idioma
# --------------------------------------------------------------------------------------

def raiz(lang: str | None) -> str:
    """'de-AT' -> 'de'; 'pt-AO' -> 'pt'; vazio -> 'pt'."""
    s = str(lang or "pt-BR").strip().lower().replace("_", "-")
    return (s.split("-")[0] or "pt")


def chave_idioma(lang: str | None) -> str:
    s = str(lang or "pt-BR").strip().replace("_", "-")
    low = s.lower()
    if low in ("pt-ao", "pt-pt"):
        return "pt-AO"
    r = raiz(low)
    if r in ("en", "es", "fr", "de"):
        return r
    return "pt-BR" if r == "pt" else "en"  # idioma desconhecido: inglês, nunca português


# --------------------------------------------------------------------------------------
# Dicionário de textos
# --------------------------------------------------------------------------------------

_TXT: dict[str, dict[str, str]] = {
    # ---------------- Narração do vídeo longo ----------------
    "mid_cta": {
        "pt-BR": " E se você está curtindo desvendar esses segredos, já deixa o seu like e se inscreve no canal pra desbloquear as próximas missões!",
        "pt-AO": " E se estás a gostar de desvendar estes segredos, deixa já o teu gosto e subscreve o canal para desbloqueares as próximas missões!",
        "en": " And if you are enjoying unlocking these secrets, hit the like button and subscribe right now so you don't miss the next quests!",
        "es": " Y si estás disfrutando de descubrir estos secretos, dale like y suscríbete ahora mismo para no perderte las próximas misiones.",
        "fr": " Et si vous aimez percer ces secrets, laissez un like et abonnez-vous dès maintenant pour ne pas manquer les prochaines missions !",
        "de": " Und wenn dir das Entschlüsseln dieser Geheimnisse gefällt, lass jetzt ein Like da und abonniere den Kanal, damit du die nächsten Missionen nicht verpasst!",
    },
    "final_cta": {
        "pt-BR": " Se esse vídeo agregou valor pra você, deixa o seu like, se inscreve aqui no canal e comente: qual dessas missões sobre {term} mais te surpreendeu?",
        "pt-AO": " Se este vídeo te acrescentou valor, deixa o teu gosto, subscreve o canal e comenta: qual destas missões sobre {term} mais te surpreendeu?",
        "en": " If this video brought you value, leave a like, subscribe to the channel, and tell us in the comments: which of these missions about {term} surprised you the most?",
        "es": " Si este video te aportó valor, dale like, suscríbete al canal y cuéntanos en los comentarios: ¿cuál de estas misiones sobre {term} te sorprendió más?",
        "fr": " Si cette vidéo vous a apporté de la valeur, laissez un like, abonnez-vous à la chaîne et dites-nous en commentaire : laquelle de ces missions sur {term} vous a le plus surpris ?",
        "de": " Wenn dir dieses Video etwas gebracht hat, lass ein Like da, abonniere den Kanal und schreib in die Kommentare: Welche dieser Missionen über {term} hat dich am meisten überrascht?",
    },
    "intro": {
        "pt-BR": "No vídeo de hoje, vamos desvendar: {title}!",
        "pt-AO": "No vídeo de hoje, vamos desvendar: {title}!",
        "en": "In today's video, we are going to explore: {title}!",
        "es": "En el video de hoy, vamos a descubrir: {title}!",
        "fr": "Dans la vidéo d'aujourd'hui, nous allons découvrir : {title}!",
        "de": "In diesem Video entschlüsseln wir: {title}!",
    },
    "outro": {
        "pt-BR": "Mas agora me conta nos comentários qual é a sua opinião sobre isso, deixe seu like, inscreva-se no canal e veja como tudo se conecta desde o primeiro detalhe:",
        "pt-AO": "Mas agora conta-me nos comentários qual é a tua opinião sobre isto, deixa o teu gosto, subscreve o canal e vê como tudo se liga desde o primeiro detalhe:",
        "en": "Now tell me in the comments where you stand on this, leave a like, subscribe to the channel, and notice how everything connects right back to the very first detail:",
        "es": "Ahora dime en los comentarios qué opinas de esto, dale like, suscríbete al canal y mira cómo todo se conecta desde el primer detalle:",
        "fr": "Maintenant dites-moi en commentaire ce que vous en pensez, laissez un j'aime, abonnez-vous à la chaîne et voyez comment tout se relie dès le premier détail :",
        "de": "Schreib mir jetzt deine Meinung dazu in die Kommentare, lass ein Like da, abonniere den Kanal und sieh dir an, wie alles direkt mit dem allerersten Detail zusammenhängt:",
    },
    # ---------------- Texto na tela do vídeo longo ----------------
    "outro_label": {
        "pt-BR": "DEIXE SEU LIKE E INSCREVA-SE NO CANAL!",
        "pt-AO": "DEIXE O SEU GOSTO E SUBSCREVA O CANAL!",
        "en": "LIKE, SUBSCRIBE & LEAVE A COMMENT!",
        "es": "¡DALE LIKE, SUSCRÍBETE Y COMENTA!",
        "fr": "LIKEZ, ABONNEZ-VOUS ET COMMENTEZ !",
        "de": "LIKE, ABONNIEREN & KOMMENTIEREN!",
    },
    "sub_outro": {
        "pt-BR": "INSCREVA-SE E ATIVE O SININHO!",
        "pt-AO": "SUBSCREVA E ATIVE AS NOTIFICAÇÕES!",
        "en": "SUBSCRIBE & HIT THE BELL!",
        "es": "¡SUSCRÍBETE Y ACTIVA LA CAMPANITA!",
        "fr": "ABONNEZ-VOUS ET ACTIVEZ LA CLOCHE !",
        "de": "ABONNIEREN & GLOCKE AKTIVIEREN!",
    },
    "sub_def": {
        "pt-BR": "FATOS • CURIOSIDADES • TECNOLOGIA & IA",
        "pt-AO": "FACTOS • CURIOSIDADES • TECNOLOGIA & IA",
        "en": "FACTS • MYSTERIES • TECH & AI",
        "es": "DATOS • CURIOSIDADES • TECNOLOGÍA & IA",
        "fr": "FAITS • MYSTÈRES • TECH & IA",
        "de": "FAKTEN • RÄTSEL • TECHNIK & KI",
    },
    "tr_suf": {
        "pt-BR": "EM ALTA", "pt-AO": "EM ALTA", "en": "TRENDING", "es": "EN TENDENCIA", "fr": "TENDANCE", "de": "IM TREND",
    },
    "like_on": {
        "pt-BR": "+1 LIKE ATIVO!", "pt-AO": "+1 GOSTO ATIVO!", "en": "+1 LIKE ACTIVE!", "es": "+1 LIKE ACTIVO!",
        "fr": "+1 J'AIME ACTIF!", "de": "+1 LIKE AKTIV!",
    },
    "like_off": {
        "pt-BR": "[ + DEIXE O LIKE ]", "pt-AO": "[ + DEIXE O GOSTO ]", "en": "[ + DROP A LIKE ]", "es": "[ + DALE LIKE ]",
        "fr": "[ + METS UN LIKE ]", "de": "[ + LIKE GEBEN ]",
    },
    "mid_a": {
        "pt-BR": "APOIE O CANAL", "pt-AO": "APOIE O CANAL", "en": "SUPPORT CHANNEL", "es": "APOYA EL CANAL",
        "fr": "SOUTIENS LA CHAÎNE", "de": "KANAL UNTERSTÜTZEN",
    },
    "mid_b": {
        "pt-BR": "COMENTE!", "pt-AO": "COMENTE!", "en": "COMMENT BELOW!", "es": "¡COMENTA!", "fr": "COMMENTE !", "de": "KOMMENTIERE!",
    },
    "sub_on": {
        "pt-BR": "OK • INSCRITO!", "pt-AO": "OK • SUBSCRITO!", "en": "OK • SUBSCRIBED!", "es": "OK • ¡SUSCRITO!",
        "fr": "OK • ABONNÉ!", "de": "OK • ABONNIERT!",
    },
    "sub_off": {
        "pt-BR": "INSCREVER-SE", "pt-AO": "SUBSCREVER", "en": "SUBSCRIBE", "es": "SUSCRIBIRSE", "fr": "S'ABONNER", "de": "ABONNIEREN",
    },
    # Botões do outro (tela final)
    "b1": {
        "pt-BR": "[ + DEIXE SEU LIKE ]", "pt-AO": "[ + DEIXE O GOSTO ]", "en": "[ + DROP A LIKE ]", "es": "[ + DALE LIKE ]",
        "fr": "[ + J'AIME ]", "de": "[ + LIKE GEBEN ]",
    },
    "b2_on": {
        "pt-BR": "OK • INSCRITO NO CANAL!", "pt-AO": "OK • SUBSCRITO NO CANAL!", "en": "OK • SUBSCRIBED!", "es": "OK • ¡SUSCRITO!",
        "fr": "OK • ABONNÉ !", "de": "OK • ABONNIERT!",
    },
    "b2_off": {
        "pt-BR": "INSCREVER-SE AGORA", "pt-AO": "SUBSCREVER AGORA", "en": "SUBSCRIBE NOW", "es": "SUSCRIBIRSE AHORA",
        "fr": "S'ABONNER", "de": "JETZT ABONNIEREN",
    },
    "b3": {
        "pt-BR": "[ ATIVE O SININHO ]", "pt-AO": "[ ATIVE O SINO ]", "en": "[ TURN ON BELL ]", "es": "[ ACTIVA CAMPANA ]",
        "fr": "[ ACTIVEZ CLOCHE ]", "de": "[ GLOCKE AKTIVIEREN ]",
    },
    "doc_lbl": {
        "pt-BR": "MODO DOCUMENTAL • ANÁLISE", "pt-AO": "MODO DOCUMENTAL • ANÁLISE", "en": "DOCUMENTARY MODE • ANALYSIS",
        "es": "MODO DOCUMENTAL • ANÁLISIS", "fr": "MODE DOCUMENTAIRE • ANALYSE", "de": "DOKU-MODUS • ANALYSE",
    },
    "lbl_intro": {
        "pt-BR": "Introdução", "pt-AO": "Introdução", "en": "Introduction", "es": "Introducción", "fr": "Introduction", "de": "Einleitung",
    },
    "lbl_missao": {
        "pt-BR": "CAPÍTULO", "pt-AO": "CAPÍTULO", "en": "CHAPTER", "es": "CAPÍTULO", "fr": "CHAPITRE", "de": "KAPITEL",
    },
    "lbl_parte": {
        "pt-BR": "Parte", "pt-AO": "Parte", "en": "Part", "es": "Parte", "fr": "Partie", "de": "Teil",
    },
    # ---------------- Shorts (narração + descrição) ----------------
    "short_like_sub": {
        "pt-BR": "Deixe o seu like, compartilhe com os amigos e inscreva-se no canal {handle} para não perder as próximas novidades e curiosidades!",
        "pt-AO": "Deixe o seu gosto, partilhe com os amigos e subscreva o canal {handle} para não perder as próximas novidades e curiosidades!",
        "en": "Leave a like, share it with your friends, and subscribe to {handle} so you don't miss the next stories!",
        "es": "Dale like, compártelo con tus amigos y suscríbete a {handle} para no perderte las próximas novedades y curiosidades.",
        "fr": "Laissez un like, partagez avec vos amis et abonnez-vous à {handle} pour ne pas manquer les prochaines nouveautés !",
        "de": "Lass ein Like da, teile das Video mit deinen Freunden und abonniere {handle}, damit du die nächsten Geschichten nicht verpasst!",
    },
    "short_comment": {
        "pt-BR": "E você, o que achou de tudo isso? Deixe seu comentário aqui embaixo, queremos muito saber a sua opinião!",
        "pt-AO": "E você, o que achou de tudo isto? Deixe o seu comentário aqui em baixo, queremos muito saber a sua opinião!",
        "en": "And you, what did you think of all this? Leave a comment below, we really want to hear your opinion!",
        "es": "¿Y tú, qué opinas de todo esto? Deja tu comentario aquí abajo, ¡queremos saber tu opinión!",
        "fr": "Et vous, qu'en avez-vous pensé ? Laissez un commentaire ci-dessous, nous voulons vraiment connaître votre avis !",
        "de": "Und was denkst du darüber? Schreib einen Kommentar, wir wollen unbedingt deine Meinung hören!",
    },
    "short_subscribe": {
        "pt-BR": "Inscreva-se no canal {handle} para acompanhar os próximos episódios!",
        "pt-AO": "Subscreva o canal {handle} para acompanhar os próximos episódios!",
        "en": "Subscribe to {handle} to follow the next episodes!",
        "es": "¡Suscríbete a {handle} para seguir los próximos episodios!",
        "fr": "Abonnez-vous à {handle} pour suivre les prochains épisodes !",
        "de": "Abonniere {handle}, um die nächsten Folgen nicht zu verpassen!",
    },
    "short_destaque": {
        "pt-BR": "INSCREVA-SE", "pt-AO": "SUBSCREVA", "en": "SUBSCRIBE", "es": "SUSCRÍBETE", "fr": "ABONNEZ-VOUS", "de": "ABONNIEREN",
    },
    "desc_subscribe": {
        "pt-BR": "🔔 Inscreva-se e ative o sininho para acompanhar cada novo episódio e Short!",
        "pt-AO": "🔔 Subscreva o canal e ative o sino para acompanhar cada novo episódio e Short!",
        "en": "🔔 Subscribe and turn on notifications so you never miss the next episode or Short!",
        "es": "🔔 ¡Suscríbete y activa la campanita para no perderte ningún episodio ni Short!",
        "fr": "🔔 Abonnez-vous et activez la cloche pour ne manquer aucun épisode ni Short !",
        "de": "🔔 Abonniere und aktiviere die Glocke, um keine Folge und keinen Short zu verpassen!",
    },
    "desc_comment": {
        "pt-BR": "💬 Comente qual tema ou história você quer ver no próximo vídeo.",
        "pt-AO": "💬 Comente qual tema ou história quer ver no próximo vídeo.",
        "en": "💬 Comment which topic or story you want to see in the next video.",
        "es": "💬 Comenta qué tema o historia quieres ver en el próximo video.",
        "fr": "💬 Dites en commentaire quel sujet ou quelle histoire vous voulez voir dans la prochaine vidéo.",
        "de": "💬 Schreib in die Kommentare, welches Thema oder welche Geschichte du im nächsten Video sehen möchtest.",
    },
    # ---------------- Botão animado (engajamento.py) ----------------
    "btn_inscreva": {
        "pt-BR": "INSCREVA-SE", "pt-AO": "SUBSCREVA", "en": "SUBSCRIBE", "es": "SUSCRÍBETE", "fr": "ABONNEZ-VOUS", "de": "ABONNIEREN",
    },
    "btn_inscrito": {
        "pt-BR": "INSCRITO", "pt-AO": "SUBSCRITO", "en": "SUBSCRIBED", "es": "SUSCRITO", "fr": "ABONNÉ", "de": "ABONNIERT",
    },
}

_LISTAS: dict[str, dict[str, list[str]]] = {
    "role_badges": {
        "pt-BR": ["01 • O GANCHO", "02 • INVESTIGANDO", "03 • O SISTEMA", "04 • VIRADA DE JOGO",
                  "05 • INSIGHT RARO", "06 • IMPACTO REAL", "07 • SÍNTESE FINAL"],
        "en": ["01 • THE HOOK", "02 • INVESTIGATING", "03 • THE SYSTEM", "04 • PLOT TWIST",
               "05 • RARE INSIGHT", "06 • REAL IMPACT", "07 • FINAL TAKEAWAY"],
        "es": ["01 • EL GANCHO", "02 • INVESTIGANDO", "03 • EL SISTEMA", "04 • GIRO CLAVE",
               "05 • DATO RARO", "06 • IMPACTO REAL", "07 • SÍNTESIS FINAL"],
        "fr": ["01 • L'ACCROCHE", "02 • ENQUÊTE", "03 • LE SYSTÈME", "04 • TOURNANT",
               "05 • INDICE RARE", "06 • IMPACT RÉEL", "07 • SYNTHÈSE FINALE"],
        "de": ["01 • DER AUFHÄNGER", "02 • RECHERCHE", "03 • DAS SYSTEM", "04 • WENDEPUNKT",
               "05 • SELTENER FUND", "06 • ECHTE WIRKUNG", "07 • FAZIT"],
    },
    "default_quests": {
        "pt-BR": ["01 O GANCHO", "02 A ORIGEM", "03 REGRA DO JOGO", "04 A VIRADA", "05 O SEGREDO", "06 IMPACTO REAL", "07 LIÇÃO FINAL"],
        "en": ["01 THE HOOK", "02 THE ORIGIN", "03 CORE RULE", "04 PLOT TWIST", "05 THE SECRET", "06 REAL IMPACT", "07 FINAL LESSON"],
        "es": ["01 EL GANCHO", "02 EL ORIGEN", "03 LA REGLA", "04 EL GIRO", "05 EL SECRETO", "06 IMPACTO REAL", "07 LECCIÓN FINAL"],
        "fr": ["01 L'ACCROCHE", "02 L'ORIGINE", "03 LA RÈGLE", "04 LE TOURNANT", "05 LE SECRET", "06 IMPACT RÉEL", "07 LEÇON FINALE"],
        "de": ["01 DER AUFHÄNGER", "02 DER URSPRUNG", "03 DIE REGEL", "04 DER WENDEPUNKT", "05 DAS GEHEIMNIS", "06 ECHTE WIRKUNG", "07 FAZIT"],
    },
}


def T(chave: str, lang: str | None, **fmt) -> str:
    """Texto fixo no idioma pedido. Idioma sem tradução cai em INGLÊS (nunca em português)."""
    tab = _TXT.get(chave, {})
    k = chave_idioma(lang)
    txt = tab.get(k) or (tab.get("pt-BR") if k.startswith("pt") else tab.get("en")) or tab.get("pt-BR") or ""
    if fmt:
        try:
            txt = txt.format(**fmt)
        except Exception:
            pass
    return txt


def LISTA(chave: str, lang: str | None) -> list[str]:
    tab = _LISTAS.get(chave, {})
    k = chave_idioma(lang)
    if k == "pt-AO":
        k = "pt-BR"
    return list(tab.get(k) or tab.get("en") or tab.get("pt-BR") or [])


# --------------------------------------------------------------------------------------
# Detecção de português residual + rede de segurança de CTA
# --------------------------------------------------------------------------------------

_PT_MARCAS = re.compile(
    r"[ãõç]|(?:\b(?:não|você|vocês|para|sobre|como|mais|também|entre|história|verdade|mundo|agora|"
    r"inscreva|inscreva-se|inscreve|sininho|comente|comentários|deixe|deixa|canal|vídeo|obrigado|"
    r"até|próxim[ao]s?|esse|essa|isso|aqui|embaixo|curtiu|curtindo|compartilhe)\b)",
    re.I,
)

# Sentença de CTA em português (formal e coloquial)
_PT_CTA_SENT = re.compile(
    r"(inscre\w*|subscre\w*|\bsegue\b|\bseguir\b|\bsigam?\b|\bcomenta\w*|coment[aá]rios?|"
    r"\bdeix[ae]r?\b[^.!?]{0,25}\b(?:like|gosto|coment)|\bdeixa o\b|sininho|notifica[cç]|compartilh\w*|\bcurta e\b|"
    r"\bativ[ae]\b[^.!?]{0,20}\b(?:sino|notifica))",
    re.I,
)
_HANDLE = re.compile(r"@[\w.\-]+")
_PT_COMENT = re.compile(r"coment", re.I)
_PT_SUB = re.compile(r"inscre|subscre|sininho|notifica|segue|seguir", re.I)
_PT_LIKE = re.compile(r"like|gosto|curt", re.I)


def parece_pt(texto: str) -> bool:
    return bool(_PT_MARCAS.search(str(texto or "")))


def localizar_ctas(texto: str, lang: str | None) -> str:
    """Rede de segurança: em textos de idioma NÃO português, troca frases de CTA que ficaram em PT
    pelo CTA equivalente no idioma do canal. Não mexe no resto do texto. Idempotente."""
    t = str(texto or "")
    if not t or chave_idioma(lang).startswith("pt"):
        return t
    import os as _os

    def _troca(m: "re.Match") -> str:
        bruto = m.group(0)
        p = bruto.strip()
        if not p or not (_PT_CTA_SENT.search(p) and parece_pt(p)):
            return bruto
        lead = bruto[: len(bruto) - len(bruto.lstrip())]
        h = _HANDLE.search(p)
        handle = h.group(0) if h else (_os.environ.get("VIDEO_MAKER_CHANNEL_HANDLE") or "").strip()
        if not handle:
            handle = _CANAL_GEN.get(chave_idioma(lang), "")
        tem_sub = bool(_PT_SUB.search(p)) or bool(re.search(r"segue|seguir|sigam?", p, re.I))
        tem_com = bool(_PT_COMENT.search(p))
        if tem_sub and tem_com:
            novo = T("short_like_sub", lang, handle=handle) + " " + T("short_comment", lang)
        elif tem_sub:
            novo = T("short_like_sub", lang, handle=handle) if _PT_LIKE.search(p) else T("short_subscribe", lang, handle=handle)
        elif tem_com:
            novo = T("short_comment", lang)
        else:
            novo = T("short_like_sub", lang, handle=handle)
        return lead + re.sub(r"\s{2,}", " ", novo).strip()

    # Troca sentença a sentença preservando espaços, quebras de linha e o resto do texto
    return re.sub(r"[^.!?…\n]+[.!?…]*", _troca, t)


_CANAL_GEN = {"en": "the channel", "es": "nuestro canal", "fr": "la chaîne", "de": "den Kanal"}


# --------------------------------------------------------------------------------------
# Textos de TELA (imagens/cards/figurinhas/selos/thumbnail) — chaves adicionais
# --------------------------------------------------------------------------------------
def _add(chave: str, **idiomas: str) -> None:
    _TXT[chave] = {k.replace("_", "-") if k == "pt_BR" else k: v for k, v in idiomas.items()}


_add("card_arquivo", pt_BR="★ ARQUIVO HISTÓRICO // EVIDÊNCIA FACTUAL ★", en="★ HISTORICAL ARCHIVE // FACTUAL EVIDENCE ★",
     es="★ ARCHIVO HISTÓRICO // EVIDENCIA FACTUAL ★", fr="★ ARCHIVE HISTORIQUE // PREUVE FACTUELLE ★", de="★ HISTORISCHES ARCHIV // FAKTENBELEG ★")
_add("card_registro", pt_BR="{term}: REGISTRO DOCUMENTAL DE RELEVÂNCIA GLOBAL", en="{term}: DOCUMENTED RECORD OF GLOBAL RELEVANCE",
     es="{term}: REGISTRO DOCUMENTAL DE RELEVANCIA GLOBAL", fr="{term} : DOSSIER DOCUMENTAIRE D'IMPORTANCE MONDIALE",
     de="{term}: DOKUMENTIERTER EINTRAG VON GLOBALER BEDEUTUNG")
_add("card_comprovado", pt_BR="COMPROVADO", en="VERIFIED", es="COMPROBADO", fr="VÉRIFIÉ", de="BELEGT")
_add("card_acervo", pt_BR="ACERVO OFICIAL", en="OFFICIAL ARCHIVE", es="ARCHIVO OFICIAL", fr="ARCHIVE OFFICIELLE", de="OFFIZIELLES ARCHIV")
_add("card_cron_titulo", pt_BR="🏛️ CRONOLOGIA DOCUMENTAL // PONTO DE INFLEXÃO", en="🏛️ DOCUMENTARY TIMELINE // TURNING POINT",
     es="🏛️ CRONOLOGÍA DOCUMENTAL // PUNTO DE INFLEXIÓN", fr="🏛️ CHRONOLOGIE DOCUMENTAIRE // POINT DE BASCULE",
     de="🏛️ DOKU-CHRONIK // WENDEPUNKT")
_add("card_linha_tempo", pt_BR="LINHA DO TEMPO RELEVANTE: {term}", en="RELEVANT TIMELINE: {term}", es="LÍNEA DE TIEMPO RELEVANTE: {term}",
     fr="CHRONOLOGIE PERTINENTE : {term}", de="RELEVANTE ZEITLEISTE: {term}")
_add("card_fase1_t", pt_BR="FASE 1: A ORIGEM", en="PHASE 1: THE ORIGIN", es="FASE 1: EL ORIGEN", fr="PHASE 1 : L'ORIGINE", de="PHASE 1: URSPRUNG")
_add("card_fase1_d", pt_BR="Superação das etapas iniciais e fundação do legado.", en="Overcoming the early stages and laying the foundation of the legacy.",
     es="Superación de las primeras etapas y fundación del legado.", fr="Dépassement des premières étapes et fondation de l'héritage.",
     de="Die ersten Hürden werden überwunden und das Fundament des Vermächtnisses gelegt.")
_add("card_fase2_t", pt_BR="FASE 2: O PONTO CRÍTICO", en="PHASE 2: THE TURN", es="FASE 2: EL GIRO", fr="PHASE 2 : LE TOURNANT", de="PHASE 2: WENDEPUNKT")
_add("card_fase2_d", pt_BR="O momento exato da grande virada histórica.", en="The exact moment of the great historical turn.",
     es="El momento exacto del gran giro histórico.", fr="Le moment exact du grand tournant historique.", de="Der genaue Moment der großen historischen Wende.")
_add("card_fase3_t", pt_BR="FASE 3: A CONSAGRAÇÃO", en="PHASE 3: RECOGNITION", es="FASE 3: EL LEGADO", fr="PHASE 3 : LA GLOIRE", de="PHASE 3: RUHM")
_add("card_fase3_d", pt_BR="Reconhecimento supremo e quebra de recordes.", en="Supreme recognition and record-breaking achievements.",
     es="Reconocimiento supremo y récords rotos.", fr="Reconnaissance suprême et records battus.", de="Höchste Anerkennung und gebrochene Rekorde.")
_add("card_arquivo_cron", pt_BR="ARQUIVO CRONOLÓGICO • {handle}", en="CHRONOLOGICAL ARCHIVE • {handle}", es="ARCHIVO CRONOLÓGICO • {handle}",
     fr="ARCHIVE CHRONOLOGIQUE • {handle}", de="CHRONOLOGISCHES ARCHIV • {handle}")
_add("card_hall_titulo", pt_BR="🏆 HALL DA FAMA // CONSAGRAÇÃO MUNDIAL", en="🏆 HALL OF FAME // WORLDWIDE RECOGNITION",
     es="🏆 SALÓN DE LA FAMA // CONSAGRACIÓN MUNDIAL", fr="🏆 PANTHÉON // CONSÉCRATION MONDIALE", de="🏆 RUHMESHALLE // WELTWEITE ANERKENNUNG")
_add("card_reconh", pt_BR="RECONHECIMENTO HISTÓRICO SUPREMO", en="SUPREME HISTORICAL RECOGNITION", es="RECONOCIMIENTO HISTÓRICO SUPREMO",
     fr="RECONNAISSANCE HISTORIQUE SUPRÊME", de="HÖCHSTE HISTORISCHE ANERKENNUNG")
_add("card_legado", pt_BR="★★★★★  LEGADO INCONTESTÁVEL  ★★★★★", en="★★★★★  UNDISPUTED LEGACY  ★★★★★", es="★★★★★  LEGADO INDISCUTIBLE  ★★★★★",
     fr="★★★★★  HÉRITAGE INCONTESTÉ  ★★★★★", de="★★★★★  UNUMSTRITTENES VERMÄCHTNIS  ★★★★★")
_add("card_supremacia", pt_BR="{term}: SUPREMACIA DOCUMENTADA", en="{term}: DOCUMENTED SUPREMACY", es="{term}: SUPREMACÍA DOCUMENTADA",
     fr="{term} : SUPRÉMATIE DOCUMENTÉE", de="{term}: DOKUMENTIERTE SPITZENSTELLUNG")
_add("card_certificado", pt_BR="CERTIFICADO DE DISTINÇÃO MÁXIMA NOS ARQUIVOS DA HISTÓRIA", en="CERTIFICATE OF HIGHEST DISTINCTION IN THE ARCHIVES OF HISTORY",
     es="CERTIFICADO DE MÁXIMA DISTINCIÓN EN LOS ARCHIVOS DE LA HISTORIA", fr="CERTIFICAT DE DISTINCTION MAXIMALE DANS LES ARCHIVES DE L'HISTOIRE",
     de="URKUNDE FÜR HÖCHSTE AUSZEICHNUNG IN DEN ARCHIVEN DER GESCHICHTE")
_add("card_analise", pt_BR="Análise documental detalhada sobre {term}.", en="Detailed documentary analysis of {term}.", es="Análisis documental detallado sobre {term}.",
     fr="Analyse documentaire détaillée sur {term}.", de="Detaillierte dokumentarische Analyse zu {term}.")
_add("cam_reveal", pt_BR="REVELAÇÃO", en="REVEAL", es="REVELACIÓN", fr="RÉVÉLATION", de="ENTHÜLLUNG")
_add("fig_quiz", pt_BR="TEM QUIZ NESTE VÍDEO!", en="THERE'S A QUIZ IN THIS VIDEO!", es="¡HAY UN QUIZ EN ESTE VIDEO!", fr="IL Y A UN QUIZ DANS CETTE VIDÉO !", de="IN DIESEM VIDEO GIBT ES EIN QUIZ!")
_add("fig_ate_final", pt_BR="FICA ATÉ O FINAL!", en="STAY UNTIL THE END!", es="¡QUÉDATE HASTA EL FINAL!", fr="RESTEZ JUSQU'À LA FIN !", de="BLEIB BIS ZUM ENDE DABEI!")
_add("fig_comenta", pt_BR="COMENTA: 1 = SABIA  •  2 = NÃO SABIA", en="COMMENT: 1 = KNEW IT  •  2 = DIDN'T KNOW", es="COMENTA: 1 = LO SABÍA  •  2 = NO LO SABÍA",
     fr="COMMENTE : 1 = JE SAVAIS  •  2 = JE NE SAVAIS PAS", de="KOMMENTIERE: 1 = WUSSTE ICH  •  2 = WUSSTE ICH NICHT")
_add("quiz_titulo", pt_BR="QUIZ RÁPIDO • PAUSE E RESPONDA", en="QUICK QUIZ • PAUSE AND ANSWER", es="QUIZ RÁPIDO • PAUSA Y RESPONDE", fr="QUIZ RAPIDE • PAUSE ET RÉPONDS", de="SCHNELLES QUIZ • PAUSIEREN & ANTWORTEN")
_add("quiz_acertou", pt_BR="ACERTOU? COMENTA AÍ!", en="GOT IT RIGHT? COMMENT BELOW!", es="¿ACERTASTE? ¡COMENTA!", fr="BONNE RÉPONSE ? COMMENTE !", de="RICHTIG? SCHREIB'S IN DIE KOMMENTARE!")
_add("selo_parte", pt_BR="PARTE {n}/{t}  •  +85 SEGUNDOS", en="PART {n}/{t}  •  +85 SECONDS", es="PARTE {n}/{t}  •  +85 SEGUNDOS", fr="PARTIE {n}/{t}  •  +85 SECONDES", de="TEIL {n}/{t}  •  +85 SEKUNDEN")
_add("selo_completo", pt_BR="REVELAÇÃO COMPLETA", en="FULL REVEAL", es="REVELACIÓN COMPLETA", fr="RÉVÉLATION COMPLÈTE", de="VOLLSTÄNDIGE ENTHÜLLUNG")
_add("x_post", pt_BR="POST PÚBLICO NO X  •  {handle}  •  {likes} likes", en="PUBLIC POST ON X  •  {handle}  •  {likes} likes", es="PUBLICACIÓN PÚBLICA EN X  •  {handle}  •  {likes} likes",
     fr="POST PUBLIC SUR X  •  {handle}  •  {likes} likes", de="ÖFFENTLICHER POST AUF X  •  {handle}  •  {likes} Likes")
_add("reddit_alta", pt_BR="REDDIT • EM ALTA", en="REDDIT • TRENDING", es="REDDIT • EN TENDENCIA", fr="REDDIT • TENDANCE", de="REDDIT • IM TREND")
# Thumbnail
_add("th_badge_misterio", pt_BR="DOSSIÊ SECRETO", en="CLASSIFIED", es="ARCHIVO OCULTO", fr="DOSSIER SECRET", de="GEHEIMAKTE")
_add("th_badge_infantil", pt_BR="HISTÓRIA MÁGICA", en="MAGIC TALE", es="CUENTO MÁGICO", fr="CONTE MAGIQUE", de="MAGISCHES MÄRCHEN")
_add("th_badge_financas", pt_BR="ALERTA BILIONÁRIO", en="TRILLION TRAP", es="TRAMPA OCULTA", fr="PIÈGE SECRET", de="MILLIARDENFALLE")
_add("th_badge_noticia", pt_BR="URGENTE AGORA", en="BREAKING NOW", es="ÚLTIMA HORA", fr="RÉVÉLATION", de="EILMELDUNG")
_add("th_badge_padrao", pt_BR="REVELADO", en="EXPOSED", es="REVELADO", fr="RÉVÉLÉ", de="ENTHÜLLT")
_add("th_nucleo", pt_BR="ESSE SEGREDO", en="THIS SECRET", es="ESTE SECRETO", fr="CE SECRET", de="DIESES GEHEIMNIS")
_add("th_ia", pt_BR="QUEM MANDA NA IA?|ESCONDERAM ISSO!", en="WHO CONTROLS AI?|THEY HID THIS!", es="¿QUIÉN CONTROLA LA IA?|LO OCULTARON",
     fr="QUI CONTRÔLE L'IA ?|ILS ONT CACHÉ ÇA", de="WER KONTROLLIERT KI?|DAS WURDE VERSTECKT!")
_add("th_dinheiro", pt_BR="A ARMADILHA OCULTA|NINGUÉM TE CONTOU", en="THE HIDDEN TRAP|NOBODY TOLD YOU", es="LA TRAMPA OCULTA|NO TE LO CONTARON",
     fr="LE PIÈGE CACHÉ|ON VOUS A MENTI", de="DIE VERSTECKTE FALLE|KEINER SAGTE ES DIR")
_add("th_segredo", pt_BR="{nucleo}|ESCONDERAM TUDO", en="{nucleo}|THEY HID THE TRUTH", es="{nucleo}|OCULTARON ESTO", fr="{nucleo}|LA VÉRITÉ CACHÉE", de="{nucleo}|DIE WAHRHEIT WURDE VERSTECKT")
_add("th_padrao", pt_BR="{nucleo}|NINGUÉM TE CONTOU", en="{nucleo}|NOBODY TOLD YOU", es="{nucleo}|NO TE LO CONTARON", fr="{nucleo}|CE QU'ON CACHE", de="{nucleo}|KEINER SAGTE ES DIR")
_add("dash_tempo_real", pt_BR="PAINEL AO VIVO • ATUALIZAÇÃO CONTÍNUA", en="LIVE DASHBOARD • REAL-TIME DATA", es="PANEL EN VIVO • DATOS EN TIEMPO REAL", fr="TABLEAU EN DIRECT • DONNÉES", de="LIVE-DASHBOARD • ECHTZEITDATEN")
_add("dash_indicador", pt_BR="INDICADOR EM DESTAQUE", en="KEY METRIC", es="INDICADOR CLAVE", fr="INDICATEUR CLÉ", de="SCHLÜSSELWERT")
_add("dash_evolucao", pt_BR="EVOLUÇÃO E COMPARAÇÃO", en="TREND & COMPARISON", es="EVOLUCIÓN Y COMPARACIÓN", fr="ÉVOLUTION ET COMPARAISON", de="TREND & VERGLEICH")
_add("termo_chave", pt_BR="TERMO EM DESTAQUE", en="KEY CONCEPT", es="TÉRMINO CLAVE", fr="NOTION CLÉ", de="SCHLÜSSELBEGRIFF")
_add("enquete_titulo", pt_BR="ENQUETE RÁPIDA • PARTICIPE", en="QUICK POLL • WEIGH IN", es="ENCUESTA RÁPIDA • OPINA", fr="SONDAGE RAPIDE • VOTEZ", de="KURZUMFRAGE • STIMME AB")
_add("enquete_voto", pt_BR="COMENTE SUA OPÇÃO (1, 2 OU 3)", en="COMMENT YOUR PICK (1, 2 OR 3)", es="COMENTA TU OPCIÓN (1, 2 O 3)", fr="COMMENTEZ VOTRE CHOIX (1, 2 OU 3)", de="KOMMENTIERE DEINE WAHL (1, 2 ODER 3)")
_add("leit_estavel", pt_BR="EVIDÊNCIA VISUAL • LEITURA", en="VISUAL EVIDENCE • READING", es="EVIDENCIA VISUAL • LECTURA", fr="PREUVE VISUELLE • LECTURE", de="VISUELLER BELEG • LESEN")
_add("lbl_som_original", pt_BR="SOM ORIGINAL", en="ORIGINAL AUDIO", es="AUDIO ORIGINAL", fr="SON ORIGINAL", de="ORIGINALTON")
_add("hud_cap_abrev", pt_BR="CAP.", en="CH.", es="CAP.", fr="CH.", de="KAP.")
_add("hud_ev_foco", pt_BR="EVIDÊNCIA EM FOCO", en="EVIDENCE IN FOCUS", es="EVIDENCIA EN FOCO", fr="PREUVE EN FOCUS", de="BELEG IM FOKUS")
_add("hud_fonte_vivo", pt_BR="FONTE AO VIVO", en="LIVE SOURCE", es="FUENTE EN VIVO", fr="SOURCE EN DIRECT", de="LIVE-QUELLE")
_add("hud_fonte_oficial", pt_BR="FONTE OFICIAL", en="OFFICIAL SOURCE", es="FUENTE OFICIAL", fr="SOURCE OFFICIELLE", de="OFFIZIELLE QUELLE")
_add("hud_pontos_chave", pt_BR="PONTOS-CHAVE", en="KEY POINTS", es="PUNTOS CLAVE", fr="POINTS CLÉS", de="KERNPUNKTE")
_add("hud_em_analise", pt_BR="EM ANÁLISE", en="IN ANALYSIS", es="EN ANÁLISIS", fr="EN ANALYSE", de="IN ANALYSE")
_add("hud_apresentador_vivo", pt_BR="APRESENTADOR • AO VIVO", en="HOST • LIVE", es="PRESENTADOR • EN VIVO", fr="PRÉSENTATEUR • EN DIRECT", de="MODERATOR • LIVE")
_add("hud_impacto_verif", pt_BR="IMPACTO VERIFICADO", en="VERIFIED IMPACT", es="IMPACTO VERIFICADO", fr="IMPACT VÉRIFIÉ", de="GEPRÜFTER EINFLUSS")
_add("hud_doc_visual", pt_BR="EVIDÊNCIA VISUAL", en="VISUAL EVIDENCE", es="EVIDENCIA VISUAL", fr="PREUVE VISUELLE", de="VISUELLER BELEG")
_add("hud_foco_tema", pt_BR="FOCO:", en="FOCUS:", es="FOCO:", fr="FOCUS :", de="FOKUS:")
_add(
    "zeigarnik_metade",
    pt_BR="50% • O MELHOR VEM AGORA",
    en="50% • THE BIGGEST REVEAL IS NEXT",
    es="50% • LO MEJOR VIENE AHORA",
    fr="50% • LE MEILLEUR ARRIVE",
    de="50% • DIE GRÖSSTE ENTHÜLLUNG FOLGT",
)

# ---------------- Rótulos/badges de Short (PT -> idioma) ----------------
_ROT = {
    "EM ALTA AGORA": dict(en="TRENDING NOW", es="TENDENCIA AHORA", fr="TENDANCE ACTUELLE", de="JETZT IM TREND"),
    "EM ALTA MULTI-FONTE": dict(en="TRENDING MULTI-SOURCE", es="TENDENCIA MULTI-FUENTE", fr="TENDANCE MULTI-SOURCE", de="TREND MULTI-QUELLE"),
    "VOCÊ SABIA?": dict(en="DID YOU KNOW?", es="¿SABÍAS QUE…?", fr="LE SAVIEZ-VOUS ?", de="WUSSTEST DU?"),
    "QUEM É": dict(en="WHO IS IT", es="QUIÉN ES", fr="QUI EST-CE", de="WER IST DAS"),
    "O QUE É": dict(en="WHAT IS IT", es="QUÉ ES", fr="QU'EST-CE", de="WAS IST DAS"),
    "POR QUE ESTÁ EM ALTA": dict(en="WHY IT'S TRENDING", es="POR QUÉ ES TENDENCIA", fr="POURQUOI C'EST TENDANCE", de="WARUM ES IM TREND IST"),
    "POR QUE ESTÁ EM ALTA?": dict(en="WHY IS IT TRENDING?", es="¿POR QUÉ ES TENDENCIA?", fr="POURQUOI C'EST TENDANCE ?", de="WARUM IST ES IM TREND?"),
    "TEM QUIZ NESTE VÍDEO!": dict(en="THERE'S A QUIZ IN THIS VIDEO!", es="¡HAY UN QUIZ EN ESTE VIDEO!", fr="IL Y A UN QUIZ DANS CETTE VIDÉO !", de="IN DIESEM VIDEO GIBT ES EIN QUIZ!"),
    "O DETALHE QUE MUDA TUDO!": dict(en="THE DETAIL THAT CHANGES EVERYTHING!", es="¡EL DETALLE QUE LO CAMBIA TODO!", fr="LE DÉTAIL QUI CHANGE TOUT !", de="DAS DETAIL, DAS ALLES VERÄNDERT!"),
    "COMENTA: 1 = SABIA  •  2 = NÃO SABIA": dict(en="COMMENT: 1 = KNEW IT  •  2 = DIDN'T KNOW", es="COMENTA: 1 = LO SABÍA  •  2 = NO LO SABÍA", fr="COMMENTE : 1 = JE SAVAIS  •  2 = JE NE SAVAIS PAS", de="KOMMENTIERE: 1 = WUSSTE ICH  •  2 = WUSSTE ICH NICHT"),
    "COMENTA: 1 = SABIA • 2 = NÃO SABIA": dict(en="COMMENT: 1 = KNEW IT • 2 = DIDN'T KNOW", es="COMENTA: 1 = LO SABÍA • 2 = NO LO SABÍA", fr="COMMENTE : 1 = JE SAVAIS • 2 = JE NE SAVAIS PAS", de="KOMMENTIERE: 1 = WUSSTE ICH • 2 = WUSSTE ICH NICHT"),
    "O RECORDE": dict(en="THE RECORD", es="EL RÉCORD", fr="LE RECORD", de="DER REKORD"),
    "O NÚMERO": dict(en="THE NUMBER", es="EL NÚMERO", fr="LE CHIFFRE", de="DIE ZAHL"),
    "O DETALHE": dict(en="THE DETAIL", es="EL DETALLE", fr="LE DÉTAIL", de="DAS DETAIL"),
    "E VOCÊ?": dict(en="AND YOU?", es="¿Y TÚ?", fr="ET VOUS ?", de="UND DU?"),
    "FINAL": dict(en="FINAL", es="FINAL", fr="FINAL", de="FINALE"),
    "ROTEIRO DO AUTOR": dict(en="AUTHOR'S SCRIPT", es="GUION DEL AUTOR", fr="SCÉNARIO DE L'AUTEUR", de="SKRIPT DES AUTORS"),
    "SEGREDO": dict(en="SECRET", es="SECRETO", fr="SECRET", de="GEHEIMNIS"),
    "NO YOUTUBE HOJE": dict(en="ON YOUTUBE TODAY", es="EN YOUTUBE HOY", fr="SUR YOUTUBE AUJOURD'HUI", de="HEUTE AUF YOUTUBE"),
    "O IMPACTO REAL": dict(en="THE REAL IMPACT", es="EL IMPACTO REAL", fr="L'IMPACT RÉEL", de="DIE ECHTE WIRKUNG"),
    "POR TRÁS DO DEBATE": dict(en="BEHIND THE DEBATE", es="DETRÁS DEL DEBATE", fr="DERRIÈRE LE DÉBAT", de="HINTER DER DEBATTE"),
    "O QUE OBSERVAR": dict(en="WHAT TO WATCH", es="QUÉ OBSERVAR", fr="À SURVEILLER", de="WORAUF ACHTEN"),
    "VISÃO GERAL": dict(en="OVERVIEW", es="VISIÓN GENERAL", fr="APERÇU", de="ÜBERBLICK"),
    "INSCREVA-SE": dict(en="SUBSCRIBE", es="SUSCRÍBETE", fr="ABONNEZ-VOUS", de="ABONNIEREN"),
    "FICA ATÉ O FINAL!": dict(en="STAY UNTIL THE END!", es="¡QUÉDATE HASTA EL FINAL!", fr="RESTEZ JUSQU'À LA FIN !", de="BLEIB BIS ZUM ENDE DABEI!"),
    "SABIA?": dict(en="KNEW IT?", es="¿LO SABÍAS?", fr="VOUS SAVIEZ ?", de="GEWUSST?"),
    "APURAÇÃO": dict(en="ASSESSMENT", es="INVESTIGACIÓN", fr="ENQUÊTE", de="RECHERCHE"),
    "APURAÇÃO INICIAL": dict(en="INITIAL FINDINGS", es="HALLAZGOS INICIALES", fr="PREMIERS ÉLÉMENTS", de="ERSTE ERKENNTNISSE"),
    "DETALHES": dict(en="DETAILS", es="DETALLES", fr="DÉTAILS", de="DETAILS"),
    "DETALHES DO TEMA": dict(en="KEY DETAILS", es="DETALLES CLAVE", fr="DÉTAILS CLÉS", de="WICHTIGE DETAILS"),
    "NO RADAR": dict(en="ON THE RADAR", es="EN EL RADAR", fr="SUR LE RADAR", de="AUF DEM RADAR"),
    "BASTIDORES": dict(en="BEHIND THE SCENES", es="TRAS BAMBALINAS", fr="COULISSES", de="HINTER DEN KULISSEN"),
    "DESDOBRAMENTO": dict(en="DEVELOPMENTS", es="DESARROLLO", fr="DÉVELOPPEMENTS", de="ENTWICKLUNGEN"),
    "FATO CONFIRMADO": dict(en="CONFIRMED FACT", es="HECHO CONFIRMADO", fr="FAIT CONFIRMÉ", de="BESTÄTIGTER FAKT"),
    "DADOS REAIS": dict(en="REAL DATA", es="DATOS REALES", fr="DONNÉES RÉELLES", de="ECHTE DATEN"),
    "CONCLUSÃO": dict(en="CONCLUSION", es="CONCLUSIÓN", fr="CONCLUSION", de="FAZIT"),
}
_P = {"en": ("PART", "OF", "EPISODE", "UP NEXT"), "es": ("PARTE", "DE", "EPISODIO", "A CONTINUACIÓN"),
      "fr": ("PARTIE", "SUR", "ÉPISODE", "À SUIVRE"), "de": ("TEIL", "VON", "FOLGE", "ALS NÄCHSTES")}


def rotulo(texto: str, lang: str | None) -> str:
    """Traduz rótulo/badge curto de tela (PT -> idioma do vídeo). Idioma PT: devolve igual. Desconhecido: devolve igual."""
    t = str(texto or "").strip()
    k = chave_idioma(lang)
    if not t or k.startswith("pt"):
        return t
    up = t.upper()
    if up in _ROT:
        return _ROT[up].get(k, t)
    parte, de_, ep, seg = _P[k]
    m = re.fullmatch(r"EP\. (\d+) • PARTE (\d+)/(\d+)", up)
    if m:
        return f"EP. {m.group(1)} • {parte} {m.group(2)}/{m.group(3)}"
    m = re.fullmatch(r"PARTE (\d+)/(\d+)", up)
    if m:
        return f"{parte} {m.group(1)}/{m.group(2)}"
    m = re.fullmatch(r"PARTE (\d+) DE (\d+)", up)
    if m:
        return f"{parte} {m.group(1)} {de_} {m.group(2)}"
    m = re.fullmatch(r"PARTE (\d+) EM SEGUIDA", up)
    if m:
        return f"{parte} {m.group(1)} - {seg}"
    m = re.fullmatch(r"PARTE (\d+)", up)
    if m:
        return f"{parte} {m.group(1)}"
    m = re.fullmatch(r"EPISÓDIO (\d+)", up)
    if m:
        return f"{ep} {m.group(1)}"
    return t


def localizar_rotulo(texto: str, lang: str | None) -> str:  # noqa: F811  (versão completa; substitui a anterior)
    return rotulo(texto, lang)
