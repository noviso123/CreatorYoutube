"""Gerador único e direto de roteiros via agentes determinísticos (robots/agentes, sem API).

Sem revisores, sem curadoria em loop, sem aprendizado.
Uma única chamada direta aos agentes determinísticos gera roteiro + metadados SEO + termos visuais.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
ROBOTS_DIR = Path(__file__).resolve().parent
CONTENT_DIR = ROOT_DIR / "content"

if str(ROBOTS_DIR) not in sys.path:
    sys.path.insert(0, str(ROBOTS_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

try:
    from robots.agentes import compat as AGENTES  # type: ignore
except ImportError:  # executado a partir de robots/
    from agentes import compat as AGENTES  # type: ignore

try:
    from robots.agentes.texto import normalizar_texto_fala  # type: ignore
except ImportError:  # executado a partir de robots/
    from agentes.texto import normalizar_texto_fala  # type: ignore

IDIOMAS_NOME = {
    "pt": "Português do Brasil (pt-BR)",
    "pt-br": "Português do Brasil (pt-BR)",
    "pt-ao": "Português de Angola / Europeu (pt-AO)",
    "pt-pt": "Português Europeu (pt-PT)",
    "en": "English (en-US)",
    "en-us": "American English (en-US)",
    "en-gb": "British English (en-GB)",
    "es": "Español (es-ES)",
    "es-es": "Español (es-ES)",
    "es-mx": "Español Latinoamericano (es-MX)",
    "fr": "Français (fr-FR)",
    "fr-fr": "Français (fr-FR)",
    "de": "Deutsch (de-DE)",
    "de-de": "Deutsch für Deutschland (de-DE)",
    "de-at": "Österreichisches Deutsch / DACH (de-AT)",
    "it": "Italiano (it-IT)",
}

PAISES_PERFIL = {
    "BR": "Brasil (público brasileiro: expressões naturais do Brasil, contexto local/global, moeda R$/US$ quando aplicável, SEO YouTube Brasil)",
    "US": "United States (US & global English audience: natural American English phrasing, US/global context, USD when relevant, high-CTR US YouTube SEO)",
    "GB": "United Kingdom (British English audience, UK/global context, GBP/USD when relevant, UK YouTube SEO)",
    "AT": "Österreich & DACH-Raum (österreichisches / DACH-Hochdeutsch, Fokus auf Österreich, Alpenraum & DACH-Publikum, Euro, YouTube-SEO für Österreich/DACH)",
    "DE": "Deutschland & DACH-Raum (klares Hochdeutsch für Deutschland, Kontext Deutschland/Europa/Welt, Euro, YouTube-SEO für Deutschland)",
    "ES": "España (español natural de España, Euro, SEO YouTube España)",
    "MX": "México y Latinoamérica (español latinoamericano natural, SEO YouTube LatAm)",
    "FR": "France et Francophonie (français naturel, Euro, SEO YouTube France)",
    "PT": "Portugal (português europeu natural, Euro, SEO YouTube Portugal)",
    "AO": "Angola / PALOP (português natural de Angola/PALOP, SEO YouTube)",
}


def _nome_idioma(lang: str) -> str:
    k = (lang or "pt-BR").strip().lower().replace("_", "-")
    return IDIOMAS_NOME.get(k) or IDIOMAS_NOME.get(k.split("-")[0]) or "American English (en-US)"


def _resolver_idioma_e_pais(lang: str = "") -> tuple[str, str, str]:
    """Retorna (codigo_lang, idioma_nome, perfil_pais) seguindo fielmente a configuração do canal ativo."""
    ch = _obter_canal_ativo_cfg()
    cod = str(lang or ch.get("idioma") or os.environ.get("VIDEO_MAKER_LANG") or "pt-BR").strip()
    pais = str(ch.get("pais") or ch.get("regiao") or os.environ.get("VIDEO_MAKER_PAIS") or os.environ.get("VIDEO_MAKER_GEO") or "").strip().upper()
    if not pais:
        if "-" in cod:
            pais = cod.split("-")[-1].upper()
        else:
            pais = {"pt": "BR", "en": "US", "de": "DE", "es": "ES", "fr": "FR"}.get(cod.lower(), "US")
    perfil_pais = PAISES_PERFIL.get(pais, f"{pais} (público nativo de {pais} no idioma {_nome_idioma(cod)})")
    return cod, _nome_idioma(cod), perfil_pais


def _obter_canal_ativo_cfg() -> dict:
    cid = os.environ.get("VIDEO_MAKER_CHANNEL", "").strip()
    try:
        import canais as _CN  # type: ignore
        return _CN.obter_canal(cid or None) or {}
    except Exception:
        return {}


def _obter_nicho_canal() -> str:
    ch = _obter_canal_ativo_cfg()
    n = str(ch.get("nicho") or ch.get("slogan") or "").strip()
    foco = [str(f).strip() for f in (ch.get("temas_foco") or []) if str(f).strip()][:3]
    tom = str(ch.get("tom_roteiro") or "").strip()
    base = n or "Tecnologia, Curiosidades Reais e Fatos em Alta"
    partes = [base]
    if foco:
        partes.append("Pilares: " + "; ".join(foco))
    if tom:
        partes.append(f"Tom: {tom}")
    cid_cur = str(ch.get("id") or os.environ.get("VIDEO_MAKER_CHANNEL") or "").strip().lower()
    if cid_cur == "jhonatansatiro1":
        partes.append(
            "REGRA OFICIAL JHONATAN SATIRO (75–120s; SÉRIE 85–120s; SEM INTRODUÇÃO LONGA E COM PONTE DE LOOP): "
            "Todo Short deve ter entre 200 e 318 palavras faladas, distribuídas em 8–10 blocos com progressão e sem repetição. "
            "Em TESTE VISUAL / ENIGMA, a imagem aparece no frame 0; o Bloco 1 é um comando de 6–8 palavras e até 2,5s; "
            "o Bloco 2 explica o desafio sem contagem regressiva longa; as pistas e fatos seguintes acrescentam contexto verificável; "
            "revele exatamente a resposta fornecida pelo usuário no último terço, antes do CTA. Nunca invente pistas, valores ou resposta; "
            "não diga sombra/reflexo se a imagem não tiver espelho. "
            "Em MISTÉRIO / PATENTE / HISTÓRIA, não fale de teste visual nem use contagem regressiva; construa gancho, contexto, evidências, "
            "contraponto quando existir, consequência e conclusão; diferencie fato de inferência e não repita o gancho."
        )
    elif cid_cur == "jhonatan-diaadia":
        partes.append(
            "REGRA JHONATAN DIA A DIA: Vlog autêntico e direto sobre rotina, criação de conteúdo, tecnologia e bastidores reais. "
            "Bloco 1 sem pausa de pontuação no início (<= 2s), tom natural, conversacional e próximo do público brasileiro."
        )
    elif cid_cur == "spot-the-glitch":
        partes.append(
            "REGRA SPOTTHEGLITCH (EN-US; 75–120s, series 85–120s; WITH LOOP BRIDGE): Native American English, 200–318 spoken words in 8–10 progressive blocks. "
            "Block 1 is a direct 6–8 word visual command under 2.5s with the puzzle visible from frame 0. "
            "Explain the challenge without a long countdown; add distinct, verifiable context and clues without padding or repetition. "
            "Reveal the exact user-provided glitch in the final third, before a concrete two-option comment CTA and clean subscribe ending. "
            "Never invent the answer or claim a mirror/shadow when none is present."
        )
    elif cid_cur == "constelacao-sistemica-terapia" or "constelacao" in cid_cur:
        partes.append(
            "REGRA CONSTELAÇÃO & TERAPIA: Linguagem acolhedora, humana e profunda sobre padrões familiares, lealdades invisíveis "
            "e superação de nós emocionais. O gancho inicial (0-3s) DEVE trazer um conflito emocional ou polêmica real e tangível sem pausas artificiais no início."
        )
    elif cid_cur == "drama-shorts-play" or "drama" in cid_cur:
        partes.append(
            "REGRA DRAMA SHORTS PLAY: Narrativa emocional de novela curta com conflito imediato no segundo 0, reviravolta intensa no meio e pergunta polarizadora para comentários antes do loop."
        )
    return " | ".join(partes)


def _montar_seo_final(titulo: str, descricao: str, tags: list[str], eh_short: bool = False) -> tuple[str, str, list[str]]:
    """Aplica SEO do canal ativo (tags fixas, hashtags, rodapé/parceria, limite de 500 chars nas tags)."""
    ch = _obter_canal_ativo_cfg()
    titulo_ok = re.sub(r"\s*#[^\s#]+", "", str(titulo or "")).replace("#", "")
    titulo_ok = re.sub(r"\s{2,}", " ", titulo_ok).strip()
    if eh_short:
        # Playbook §5/§8: título de Short tem no máximo 50 caracteres (antes
        # cortava só em 95, o que deixava passar títulos fora da regra).
        if len(titulo_ok) > 50:
            _corte = titulo_ok[:50]
            titulo_ok = (_corte.rsplit(" ", 1)[0] if " " in _corte else _corte).rstrip(" ,;:-").strip()
    else:
        titulo_ok = titulo_ok[:95]
    desc_ok = str(descricao or "").strip()

    # Tags do roteiro + tags fixas do canal respeitando teto de 500 chars do YouTube
    seo_v = ch.get("seo_padrao_videos") or {}
    pad_pub = ch.get("padrao_publicacao") or {}
    tags_fixas = list(seo_v.get("tags_fixas_sempre") or pad_pub.get("tags_fixas_sempre") or [])
    if eh_short:
        tags_fixas += list(seo_v.get("tags_base_shorts") or [])
    else:
        tags_fixas += list(seo_v.get("tags_base_longo") or [])
    kw_canal = [k.strip() for k in str(ch.get("palavras_chave_canal") or "").split(",") if k.strip()]

    tags_finais: list[str] = []
    vistas: set[str] = set()
    total_chars = 0
    for t in (list(tags or []) + tags_fixas + kw_canal[:8]):
        t_clean = str(t or "").strip().lstrip("#")
        if not t_clean or t_clean.lower() in vistas:
            continue
        if total_chars + len(t_clean) + 1 > 480:
            break
        vistas.add(t_clean.lower())
        tags_finais.append(t_clean)
        total_chars += len(t_clean) + 1

    # Rodapé SEO / parcerias / hashtags do canal no idioma do canal
    lang_base = str(ch.get("idioma") or os.environ.get("VIDEO_MAKER_LANG") or "pt-BR").split("-")[0].lower()
    contato_lbl_map = {
        "pt": "Contato / Parcerias",
        "en": "Business & Partnerships",
        "de": "Kooperationen & Kontakt",
        "es": "Contacto / Colaboraciones",
        "fr": "Contact / Partenariats",
    }
    contato_lbl = contato_lbl_map.get(lang_base, contato_lbl_map["en"])
    rodape = str(pad_pub.get("rodape_padrao_descricao") or "").strip()
    email = str(ch.get("email_parceria") or "").strip()
    if rodape and rodape[:30] not in desc_ok:
        desc_ok = f"{desc_ok}\n\n{rodape}".strip()
    elif email and email not in desc_ok:
        desc_ok = f"{desc_ok}\n\n📩 {contato_lbl}: {email}".strip()

    # Aviso de transparência de conteúdo sintético/IA conforme políticas do YouTube (no idioma do canal)
    aviso_ia_map = {
        "pt": "Transparência: conteúdo produzido com apoio de Inteligência Artificial (roteiro, narração neural e recursos visuais).",
        "en": "Disclosure: this video uses AI-assisted production (script, neural voiceover, and visual elements).",
        "de": "Hinweis: Dieses Video wurde mit KI-Unterstützung erstellt (Skript, neuronale Stimme und visuelle Elemente).",
        "es": "Transparencia: contenido producido con apoyo de Inteligencia Artificial (guion, narración neural y recursos visuales).",
        "fr": "Transparence : contenu produit avec l'aide de l'Intelligence Artificielle (script, voix neurale et éléments visuels).",
    }
    aviso_ia = aviso_ia_map.get(lang_base, aviso_ia_map["en"])
    if not eh_short and aviso_ia[:18].lower() not in desc_ok.lower():
        desc_ok = f"{desc_ok}\n\n{aviso_ia}".strip()

    if eh_short:
        hs_fixas = list(seo_v.get("hashtags_fixas_shorts") or ["#Shorts"])
    else:
        hs_fixas = list(seo_v.get("hashtags_fixas_longo") or [])
    hs_faltando = [h for h in hs_fixas if h.lower() not in desc_ok.lower()]
    if hs_faltando:
        desc_ok = f"{desc_ok}\n{' '.join(hs_faltando)}".strip()

    return titulo_ok, desc_ok, tags_finais


def _dividir_texto_manual(texto: str, max_palavras: int = 28) -> list[str]:
    """Divide um roteiro manual fornecido pelo usuário em blocos sem alterar suas palavras."""
    linhas = [ln.strip() for ln in str(texto or "").splitlines() if ln.strip()]
    blocos: list[str] = []
    for ln in linhas:
        frases = [f.strip() for f in re.split(r"(?<=[.!?…])\s+", ln) if f.strip()]
        atual: list[str] = []
        palavras = 0
        for fr in frases:
            n = len(fr.split())
            if atual and palavras + n > max_palavras:
                blocos.append(" ".join(atual))
                atual = [fr]
                palavras = n
            else:
                atual.append(fr)
                palavras += n
        if atual:
            blocos.append(" ".join(atual))
    return blocos


_RE_SUB_CTA_UNI = re.compile(r"\b(inscrev|inscrit|subscribe|suscr|abonn)\w*", re.I)
_RE_PLEONASMO_SUB = re.compile(r"\bse\s+inscrev([aeo])-se\b", re.I)


def _limpar_clausula_inscricao(texto: str) -> str:
    """Remove apenas frases/cláusulas de inscrição de um trecho mantendo o restante intacto."""
    frases = [f.strip() for f in re.split(r"(?<=[.!?])\s+", str(texto or "").strip()) if f.strip()]
    mantidas: list[str] = []
    for fr in frases:
        if not _RE_SUB_CTA_UNI.search(fr):
            mantidas.append(fr)
            continue
        # Remove somente a sub-cláusula ligada à inscrição caso a frase tenha conteúdo informativo antes
        limpa = re.sub(
            r"(?:,\s*|\s+(?:e|and|und|y|et)\s+)?\b(?:j[áa]\s+)?(?:se\s+)?(?:inscrev|subscribe|abonn|suscr)\w*[^.!?,;]*",
            "",
            fr,
            flags=re.I,
        ).strip(" ,;:-")
        if limpa and len(limpa.split()) >= 3:
            if fr[-1] in ".!?" and limpa[-1] not in ".!?":
                limpa += fr[-1]
            mantidas.append(limpa)
    return " ".join(mantidas).strip()


def _normalizar_cta_inscricao_unico(
    itens: list[dict],
    chave_texto: str,
    indice_estrategico: int,
    cta_padrao: str,
) -> None:
    """
    Corrige pleonasmos ('se inscreva-se' -> 'se inscreva') e garante EXATAMENTE 1 chamada
    estratégica de inscrição em todo o roteiro (no índice mais próximo do ponto ideal).
    """
    if not itens:
        return
    for it in itens:
        txt = str(it.get(chave_texto) or "")
        if txt:
            txt = _RE_PLEONASMO_SUB.sub(r"se inscrev\1", txt)
            it[chave_texto] = txt

    idx_est = max(0, min(len(itens) - 1, int(indice_estrategico)))
    idxs_sub = [i for i, it in enumerate(itens) if _RE_SUB_CTA_UNI.search(str(it.get(chave_texto) or ""))]

    if not idxs_sub:
        txt_est = str(itens[idx_est].get(chave_texto) or "").strip()
        if txt_est and txt_est[-1] not in ".!?":
            txt_est += "."
        itens[idx_est][chave_texto] = f"{txt_est} {cta_padrao}".strip() if txt_est else cta_padrao
        return

    if len(idxs_sub) == 1:
        return

    manter_idx = min(idxs_sub, key=lambda i: (abs(i - idx_est), i))
    for i in idxs_sub:
        if i == manter_idx:
            continue
        orig = str(itens[i].get(chave_texto) or "").strip()
        limpo = _limpar_clausula_inscricao(orig)
        if limpo:
            itens[i][chave_texto] = limpo


WPS_CALIBRADO_POR_IDIOMA: dict[str, float] = {
    "pt-br|+5%": 3.25,
    "pt-br|-6%": 3.00,
    "en-us|+5%": 3.25,
    "de-at|+5%": 3.05,
    "de-de|+5%": 3.05,
    "pt-br|+0%": 3.10,
    "en-us|+0%": 3.10,
    "de-at|+0%": 2.90,
}

_STOPWORDS_VISUAL = {
    "como", "para", "sobre", "com", "sem", "uma", "uns", "umas", "pelo", "pela", "pelos", "pelas",
    "dos", "das", "nos", "nas", "que", "por", "mais", "menos", "muito", "muita", "quando", "onde",
    "porque", "entao", "agora", "aqui", "voce", "voces", "seu", "sua", "seus", "suas", "isso", "isto",
    "the", "and", "for", "with", "without", "from", "that", "this", "these", "those", "your", "you",
    "into", "about", "what", "when", "where", "why", "how", "more", "most", "every", "just", "only",
    "und", "oder", "für", "mit", "ohne", "über", "unter", "durch", "nicht", "noch", "auch", "aber",
    "eine", "einen", "einem", "einer", "der", "die", "das", "dem", "den", "des", "sich", "wenn", "weil",
}


def estimar_duracao_palavras(texto: str, lang: str = "pt-BR", rate: str = "") -> float:
    """Estima a duração falada em segundos com base nas medições calibradas por idioma e velocidade."""
    palavras = len(str(texto or "").split())
    if palavras <= 0:
        return 0.0
    lang_norm = str(lang or "pt-BR").strip().lower()
    rate_norm = str(rate or os.environ.get("VIDEO_MAKER_RATE") or "+5%").strip().lower()
    chave = f"{lang_norm}|{rate_norm}"
    wps = WPS_CALIBRADO_POR_IDIOMA.get(chave)
    if not wps:
        base_lang = lang_norm.split("-")[0]
        base_wps = 2.95 if base_lang == "de" else 3.12
        try:
            pct = float(rate_norm.replace("%", "").replace("+", ""))
        except Exception:
            pct = 0.0
        wps = max(2.2, base_wps * (1.0 + pct / 100.0))
    return round(palavras / wps, 1)


def _montar_visual_query_bloco(texto_bloco: str, termo: str) -> str:
    """Gera query visual distinta por bloco combinando o tema base com palavras-chave concretas da fala."""
    base_palavras = [w for w in re.findall(r"[A-Za-zÀ-ÿ0-9]+", str(termo or "")) if len(w) >= 3][:3]
    cand = [
        w for w in re.findall(r"[A-Za-zÀ-ÿ0-9]+", str(texto_bloco or ""))
        if len(w) >= 5 and w.lower() not in _STOPWORDS_VISUAL and w.lower() not in {b.lower() for b in base_palavras}
    ]
    extras = cand[:2]
    combinado = " ".join(base_palavras + extras).strip()
    return combinado or str(termo or "").strip()


def gerar_roteiro_short(
    termo: str,
    lang: str = "",
    nicho: str = "",
    parte: int = 0,
    total_partes: int = 0,
    text_file: str = "",
    descricao_extra: str = "",
    aprendizado: dict | None = None,
) -> dict:
    """Gera roteiro completo de Short (85-120s) em uma única chamada aos agentes determinísticos (sem API).

    ``aprendizado`` (opcional): regras aprendidas do canal (ver
    ``robots/agentes/bancos/aprendizado.py``). Quando presente, o Bloco 1
    (gancho zero) é substituído por um modelo aprendido — SÓ no caminho
    dos agentes; o caminho manual (``text_file``) retorna antes, com
    fidelidade 100% ao texto do usuário, sem tocar no aprendizado.
    """
    lang_cod, idioma_nome, perfil_pais = _resolver_idioma_e_pais(lang)
    # Faixa de duração POR FORMATO (decisão C2) + estrutura por nicho
    # (robots/roteiro_nicho.py): o roteiro pede as palavras da faixa do canal,
    # não mais 199–318 palavras fixas da faixa única 75–120 s.
    _canal_id_rt = str(os.environ.get("VIDEO_MAKER_CHANNEL") or "").strip()
    try:
        from robots.shorts_regras import faixa_duracao_para_canal as _fx_rt
        from robots.shorts_regras import formato_para_canal as _fmt_rt
        from robots.roteiro_nicho import regras_nicho as _rn_rt
        from robots.roteiro_nicho import tema_historia_drama as _thd_rt
    except ImportError:
        from shorts_regras import faixa_duracao_para_canal as _fx_rt  # type: ignore
        from shorts_regras import formato_para_canal as _fmt_rt  # type: ignore
        from roteiro_nicho import regras_nicho as _rn_rt  # type: ignore
        from roteiro_nicho import tema_historia_drama as _thd_rt  # type: ignore
    _formato_rt = _fmt_rt(_canal_id_rt)
    _faixa_rt = _fx_rt(_canal_id_rt)
    _min_short_s = float(_faixa_rt[0])
    _max_short_s = float(_faixa_rt[1])
    if os.environ.get("VIDEO_MAKER_TEMA_LIVRE") == "1":
        nicho_ok = "Tema Geral / Público Amplo (NÃO force metáforas do nicho de tecnologia/IA se o assunto for de outra área; use linguagem popular e direta)"
    else:
        nicho_ok = (nicho or "").strip() or _obter_nicho_canal()

    # Fidelidade 100% a roteiro manual do usuário
    if text_file and Path(text_file).exists():
        raw_user = Path(text_file).read_text(encoding="utf-8-sig", errors="replace").lstrip("\ufeff").strip()
        if raw_user:
            _rate_cfg = str((_obter_canal_ativo_cfg().get("rate") or os.environ.get("VIDEO_MAKER_RATE") or "+5%"))
            _dur_est = estimar_duracao_palavras(raw_user, lang=lang_cod, rate=_rate_cfg)
            _min_short_manual = float(_faixa_rt[0])
            if _dur_est < _min_short_manual or _dur_est > float(_faixa_rt[1]):
                print(
                    f"> [roteiro] ⚠️ AVISO DE DURAÇÃO (Short {lang_cod} {_rate_cfg}): "
                    f"{len(raw_user.split())} palavras estimam ~{_dur_est:.1f}s (janela alvo {_min_short_manual:.0f}s–{float(_faixa_rt[1]):.0f}s).",
                    flush=True,
                )
            falas = _dividir_texto_manual(raw_user, max_palavras=24)
            blocos = [
                {
                    "texto": f,
                    "busca_visual": _montar_visual_query_bloco(f, termo),
                    "titulo_card": termo[:40],
                }
                for f in falas
            ]
            return {
                "tema": termo,
                "titulo": termo[:95],
                "descricao": descricao_extra or termo,
                "tags": [termo, "shorts"],
                "headline_thumb": termo.upper()[:38],
                "comentario_fixado": "",
                "blocos": blocos,
                "manual": True,
            }

    # Drama: o tema tem que ser uma HISTÓRIA, nunca a descrição do formato
    # ("mininovelas em episódios curtos..." virava um ensaio sobre o formato).
    if _formato_rt == "drama":
        _termo_historia = _thd_rt(termo)
        if _termo_historia != termo:
            print(f"> [roteiro] Drama: tema de formato trocado por história concreta: '{_termo_historia}'", flush=True)
            termo = _termo_historia

    parte_info = ""
    if parte > 0 and total_partes > 1:
        parte_info = (
            f"\nEste Short é a PARTE {parte} de {total_partes} de uma série sobre o mesmo tema. "
            "Foque em um ângulo/capítulo distinto correspondente a esta parte."
        )

    extra_info = f"\nContexto adicional do usuário: {descricao_extra.strip()}" if descricao_extra.strip() else ""
    _seo_cfg = (_obter_canal_ativo_cfg().get("seo_padrao_videos") or {})
    _seo_prompt_bloco = ""
    if _seo_cfg.get("diretriz_titulo") or _seo_cfg.get("diretriz_descricao"):
        _seo_prompt_bloco = (
            f"\nDiretriz SEO de Título do canal: {_seo_cfg.get('diretriz_titulo', '')}"
            f"\nDiretriz SEO de Descrição do canal: {_seo_cfg.get('diretriz_descricao', '')}"
        )

    system = (
        "Você é um roteirista sênior de YouTube Shorts especializado em localização cultural e retenção. "
        f"Escreva 100% EXCLUSIVAMENTE em {idioma_nome}, otimizado para o público e mercado de {perfil_pais}. "
        "NUNCA misture palavras em português ou em outro idioma nos textos falados, título, descrição, tags, headline ou titulo_card (exceto 'busca_visual' que é em inglês para busca de fotos). "
        "PROIBIDO usar estrangeirismos ou termos em inglês no meio de outro idioma (ex.: em português NUNCA use 'setting', 'bug', 'loop', 'hardware', 'debugar', 'mindset', 'insight' — use sempre palavras 100% do idioma pedido, como 'ambiente', 'falha', 'ciclo', 'estrutura'). "
        "Responda EXCLUSIVAMENTE com um objeto JSON válido, sem markdown, sem texto extra e SEM aspas duplas dentro dos valores (use aspas simples se precisar citar algo)."
    )
    _eh_teste_enigma_r = False
    try:
        try:
            from robots.gerador_enigma_visual import eh_tema_teste_visual as _eh_tv_rot
        except ImportError:
            from gerador_enigma_visual import eh_tema_teste_visual as _eh_tv_rot  # type: ignore
        _eh_teste_enigma_r = bool(_eh_tv_rot(termo))
    except Exception:
        _eh_teste_enigma_r = False

    _min_palavras_short = int(_min_short_s * 2.65 + 0.999)
    _max_palavras_short = int(_max_short_s * 2.65)
    if _eh_teste_enigma_r:
        _blocos_alvo_s = (
            f"8 a 10 blocos progressivos, totalizando entre {_min_palavras_short} e {_max_palavras_short} palavras "
            f"(~{_min_short_s:.0f}–{_max_short_s:.0f}s; Bloco 1 com EXATAMENTE 6 a 8 palavras)"
        )
        _regra_meio_s = (
            "3. FORMATO DE ENIGMA VISUAL EM NARRATIVA COMPLETA (IMAGEM DESDE O FRAME 0): "
            "Use tom carismático, educativo e apropriado a famílias. O Bloco 1 mantém o gancho de 6–8 palavras e até 2,5s. "
            "O Bloco 2 explica o desafio com clareza, sem contagem regressiva longa. "
            "Desenvolva 5–7 blocos adicionais com pistas, contexto verificável e progressão real; cada bloco deve acrescentar informação, nunca repetir ou enrolar. "
            "Revele o detalhe visual exato informado pelo usuário no último terço da narrativa, antes do CTA, sem alterar a resposta. "
            "Inclua um fato verificável relevante e termine com convite curto para comentário específico, inscrição e like. "
            "Nunca invente pista, valor ou resposta; nunca mencione sombra/reflexo se não houver espelho."
        )
    else:
        _blocos_alvo_s = (
            f"8 a 10 blocos narrativos progressivos, totalizando entre {_min_palavras_short} e {_max_palavras_short} palavras "
            f"(~{_min_short_s:.0f}–{_max_short_s:.0f}s; cada bloco desenvolve um fato distinto, sem enrolação)"
        )
        # ESTRUTURA POR NICHO (robots/roteiro_nicho.py — docs/padroes-virais.md §4):
        # cada canal tem estrutura própria; o template único com o tema colado acabou.
        _regras_nicho_rt = _rn_rt(_formato_rt)
        _regra_meio_s = (
            f"3. FORMATO {_regras_nicho_rt['nome'].upper()}: {_regras_nicho_rt['regras_prompt']} "
            "Organize 8–10 blocos com progressão: gancho, contexto, evidências, contraponto quando existir, consequência e conclusão. "
            "Cada bloco acrescenta um dado ou uma inferência identificável; não invente segredo, intenção, número ou causalidade. "
            "Apresente a principal revelação no último terço, mas antes do CTA final. Feche com uma pergunta específica, convite natural para inscrição e like."
        )

    prompt = f"""Crie um roteiro completo para YouTube Short otimizado pelos dados reais do YouTube Studio sobre:
Tema: "{termo}"
Nicho do canal: "{nicho_ok}"
Idioma ÚNICO E OBRIGATÓRIO de TODO o conteúdo (fala, título, descrição, tags, headline, comentário e titulo_card): {idioma_nome}
País / Mercado-alvo e otimização cultural: {perfil_pais}{_seo_prompt_bloco}{parte_info}{extra_info}

Regras diretas:
1. Duração obrigatória: gere EXATAMENTE {_blocos_alvo_s}; mantenha entre {_min_palavras_short} e {_max_palavras_short} palavras faladas, sem preencher com repetição ou frases vazias.
2. Bloco 1 (0–2.5s — GANCHO ZERO ULTRA CURTO): deve ter EXATAMENTE 1 frase corrida, forte e direta de 6 a 9 palavras sobre o Tema que dispara DIRETO no segundo zero e termina antes de 2.5 segundos. PROIBIDO usar '!', '?', ',', ';', ':', '...' ou travessão no meio do Bloco 1 (para a voz neural falar tudo corrido sem silêncio no início!). PROIBIDO começar com "Você sabia que", "Olá", "Se você tem" ou explicações lentas!
{_regra_meio_s}
4. Último Bloco (ENCERRAMENTO LIMPO E CTA COMPLETO): faça o convite único contendo chamada natural de LIKE ("bate no like"), INSCRIÇÃO ("se inscreve no canal para o próximo desafio") e pergunta ESPECÍFICA de comentário ("onde" / "qual" / "antes do um") encerrando com ponto final. É ESTRITAMENTE PROIBIDO repetir a frase do Bloco 1 ou usar pontes artificiais!
5. RIGOR FACTUAL ZERO-ALUCINAÇÃO: NUNCA invente números absurdos ou impossíveis (ex.: "1980 anos", "1980 milhões de reais", datas futuras falsas). Use apenas cifras históricas plausíveis (ex.: 1943, 1962, 1978, 15 milhões de dólares) e concisas.
6. Para cada bloco, forneça "busca_visual" com 3 a 6 palavras em inglês hiper-específicas SEMPRE desambiguando o sujeito real e PROIBINDO homônimos de cultura pop (ex.: para CIA Stargate use "CIA Stargate Project declassified archive" — NUNCA "Stargate SG-1"; para Nikola Tesla use "Nikola Tesla 1943 laboratory archive" — NUNCA "Tesla Model 3" ou "Elon Musk"; para Cavaleiro Negro NASA use "Black Knight satellite NASA orbit" — NUNCA "Batman"; para MKUltra use "CIA MKUltra memo" — NUNCA "Mortal Kombat").
7. Escreva datas, anos, quantias e valores em dinheiro SEMPRE em algarismos normais no padrão de {idioma_nome} (ex.: 2022, 20 milhões de dólares, R$ 500 mil — NUNCA escreva valores ou anos por extenso!). Sem emojis, sem marcações de cena, sem URLs na fala. Use pontuação natural de fala (vírgulas e pontos em frases curtas) para o narrador respirar com entonação humana.

Retorne EXATAMENTE este JSON:
{{
  "titulo": "Título forte e clicável de SEO com até 50 caracteres EXCLUSIVAMENTE em {idioma_nome} otimizado para o público do país-alvo (SEM hashtags no título — limite do playbook para Shorts)",
  "descricao": "Descrição SEO completa para YouTube EXCLUSIVAMENTE em {idioma_nome} com: (1) 2 linhas iniciais fortes contendo as palavras-chave principais no idioma {idioma_nome}; (2) resumo objetivo do que o espectador descobre; (3) uma pergunta curta para gerar comentários; (4) linha final com 3 a 5 hashtags curtas e relevantes no idioma {idioma_nome} + #Shorts",
  "tags": ["10 a 12 tags naturais de alta busca no YouTube no idioma {idioma_nome} e mercado-alvo, sem repetir o título inteiro"],
  "headline_thumb": "2 A 4 PALAVRAS GIGANTES DE CHOQUE/CURIOSIDADE EM {idioma_nome} (MÁXIMO 22 CARACTERES NO TOTAL, EX.: 'SEGREDO REVELADO', 'NÃO ERA PRA VAZAR', 'O ERRO OCULTO') PARA LEITURA INSTANTÂNEA EM CELULAR",
  "comentario_fixado": "Pergunta específica binária coerente com o enigma REAL do vídeo (PROIBIDO 'SIM ou NÃO' genérico e PROIBIDO citar sombra/reflexo se não houver espelho!) EXCLUSIVAMENTE em {idioma_nome} (ex.: 'Você achou o detalhe antes do tempo ou só na revelação? Comenta VI ou PERDI!')",
  "blocos": [
    {{
      "texto": "Fala natural para narração TTS EXCLUSIVAMENTE em {idioma_nome}.",
      "busca_visual": "specific english visual query",
      "titulo_card": "Rótulo curto de 2-4 palavras EXCLUSIVAMENTE em {idioma_nome}"
    }}
  ]
}}"""
    try:
        try:
            from robots.psicologia_avancada import construir_diretiva_psicologia_roteiro as _dir_ps_sh
        except ImportError:
            from psicologia_avancada import construir_diretiva_psicologia_roteiro as _dir_ps_sh  # type: ignore
        prompt += _dir_ps_sh("short")
    except Exception:
        pass

    def _extrair_blocos_short(cand_raw):
        """Extrai (dados_dict, blocos_limpos) tolerando aliases PT/EN/DE, caixa e wrappers."""
        cand_obj = cand_raw
        if isinstance(cand_obj, list) and cand_obj:
            cand_obj = {"titulo": termo, "descricao": termo, "tags": [], "blocos": cand_obj}
        if not isinstance(cand_obj, dict):
            return None, []
        # Desembrulha caso o modelo envolva em {"short": {...}} ou {"roteiro": {...}}
        if len(cand_obj) == 1:
            _only_val = next(iter(cand_obj.values()))
            if isinstance(_only_val, dict):
                cand_obj = _only_val

        _aliases_blocos = (
            "blocos", "blocks", "blöcke", "bloecke", "cenas", "scenes", "szenen",
            "segments", "segmente", "abschnitte", "roteiro", "script", "teile",
            "kapitel", "parts", "partes", "items", "sequenzen", "narrative",
        )
        _chaves_lower = {str(k).strip().lower(): v for k, v in cand_obj.items()}
        brutos = []
        for _bk in _aliases_blocos:
            _v = _chaves_lower.get(_bk)
            if isinstance(_v, list) and _v:
                brutos = _v
                break
        # Fallback: qualquer lista no dict que contenha dicts ou falas longas (ignora tags/hashtags)
        if not brutos:
            for _k, _v in cand_obj.items():
                if str(_k).strip().lower() in ("tags", "hashtags", "keywords", "schlüsselwörter"):
                    continue
                if isinstance(_v, list) and _v and (
                    isinstance(_v[0], dict) or (isinstance(_v[0], str) and len(_v[0].strip()) >= 25)
                ):
                    brutos = _v
                    break

        limpos = []
        for b in brutos:
            if isinstance(b, str):
                txt = normalizar_texto_fala(b)
                if txt:
                    limpos.append({"texto": txt, "busca_visual": termo, "titulo_card": ""})
            elif isinstance(b, dict):
                bl = {str(k).strip().lower(): v for k, v in b.items()}
                txt_raw = (
                    bl.get("texto") or bl.get("text") or bl.get("narration") or bl.get("fala")
                    or bl.get("sprechertext") or bl.get("inhalt") or bl.get("spoken")
                    or bl.get("speech") or bl.get("voiceover") or bl.get("content") or bl.get("script") or ""
                )
                txt = normalizar_texto_fala(txt_raw)
                if str(lang or "pt-BR").lower().startswith("pt") and txt:
                    for _pat_en, _sub_pt in (
                        (r"\bLLMs?\b", "inteligências artificiais"),
                        (r"\bchips?\s+NPUs?\b", "processadores inteligentes"),
                        (r"\bNPUs?\b", "processadores inteligentes"),
                        (r"\bscripts?\s+fixos?\b", "falas programadas"),
                        (r"\bscripts?\b", "roteiros programados"),
                        (r"\bsetting\b", "ambiente"),
                        (r"\bbugs?\b", "falhas"),
                        (r"\bloops?\b", "ciclos"),
                        (r"\bhardware\b", "equipamento"),
                        (r"\bdebugar\b", "ajustar"),
                        (r"\bmindset\b", "mentalidade"),
                        (r"\binsights?\b", "ideias"),
                        (r"\bfeedback\b", "retorno"),
                        (r"\bworkflow\b", "fluxo de trabalho"),
                        (r"\bframework\b", "sistema"),
                        (r"\bdeploy\b", "lançamento"),
                        (r"\bbenchmarks?\b", "testes de potência"),
                    ):
                        txt = re.sub(_pat_en, _sub_pt, txt, flags=re.IGNORECASE)
                if txt:
                    vis_raw = (
                        bl.get("busca_visual") or bl.get("visual_query") or bl.get("image_query")
                        or bl.get("bildsuche") or bl.get("visual") or termo
                    )
                    card_raw = (
                        bl.get("titulo_card") or bl.get("card_title") or bl.get("label")
                        or bl.get("titel") or bl.get("title") or bl.get("headline") or ""
                    )
                    limpos.append(
                        {
                            "texto": txt,
                            "busca_visual": str(vis_raw).strip() or termo,
                            "titulo_card": str(card_raw).strip()[:48],
                        }
                    )
        return cand_obj, limpos

    dados = None
    blocos_limpos = []

    # Suporte ao Motor Autônomo 100% Local apenas quando VIDEO_MAKER_OFFLINE=1 explícito (padrão = IA ativa para coerência máxima)
    if os.environ.get("VIDEO_MAKER_OFFLINE", "0") == "1":
        try:
            from robots import motor_autonomo_roteiro as _MAR
            cid_canal = str(os.environ.get("VIDEO_MAKER_CHANNEL") or "jhonatan-satiro").strip()
            print(f"> [roteiro] Executando pelo MOTOR AUTÔNOMO 100% LOCAL (Canal: {cid_canal})...", flush=True)
            res_aut = _MAR.gerar_roteiro_short_autonomo(termo, canal_id=cid_canal, lang=lang_cod)
            dados = res_aut
            blocos_limpos = [
                {
                    "texto": b["texto"],
                    "busca_visual": termo,
                    "titulo_card": b.get("fase", "").replace("_", " ").title()[:48],
                }
                for b in res_aut["blocos"]
            ]
        except Exception as _e_aut:
            print(f"> [roteiro] Aviso: falha no gerador autônomo local ({_e_aut}); seguindo com os agentes determinísticos...", flush=True)
    for _tent_s in range(1, 4):
        if dados is not None and blocos_limpos:
            break
        try:
            # Até 3 tentativas nos agentes determinísticos; revalida a estrutura a cada tentativa.
            cand = AGENTES.chamar_agente_json(
                prompt=prompt,
                system=system,
                perfil="roteiro_short",
            )
        except Exception:
            if _tent_s >= 3:
                raise
            continue
        dados_cand, limpos_cand = _extrair_blocos_short(cand)
        if isinstance(dados_cand, dict) and limpos_cand:
            dados = dados_cand
            blocos_limpos = limpos_cand
            break
        if _tent_s < 3:
            _keys_dbg = list(cand.keys())[:6] if isinstance(cand, dict) else type(cand).__name__
            print(f"> [roteiro] Estrutura de blocos vazia/inesperada no Short ({_tent_s}/3; recebido={_keys_dbg}); regenerando...", flush=True)

    if not isinstance(dados, dict) or not blocos_limpos:
        raise RuntimeError("Os agentes determinísticos retornaram estrutura inválida para o roteiro do Short.")

    # Aprendizado: gancho aprendido (do Analytics) substitui o Bloco 1
    # (gancho zero) quando o modelo formatado com o tema tem 4–12 palavras.
    # A limpeza da "Regra Gancho Zero" logo abaixo também vale para o texto
    # aprendido (remove pontuações que pausam o TTS no início).
    if aprendizado:
        try:
            from robots.agentes.bancos.aprendizado import ganchos_preferidos as _gp
        except Exception:
            try:
                from agentes.bancos.aprendizado import ganchos_preferidos as _gp  # type: ignore
            except Exception:
                _gp = None  # type: ignore
        if _gp is not None:
            _modelos = _gp(aprendizado)
            if _modelos and blocos_limpos:
                import hashlib as _hashlib

                _idx = int(_hashlib.md5(str(termo).encode("utf-8")).hexdigest(), 16) % len(_modelos)
                _gancho = _modelos[_idx].replace("{tema}", termo)
                if 4 <= len(_gancho.split()) <= 12:
                    blocos_limpos[0]["texto"] = _gancho
                    print("> [roteiro] Aprendizado: gancho do Bloco 1 substituído por modelo aprendido.", flush=True)

    # Regra Gancho Zero (0.0s–3.0s): remove pontuações intermediárias do Bloco 0 que causam pausa no Edge-TTS
    if blocos_limpos and blocos_limpos[0].get("texto"):
        _t0_raw = str(blocos_limpos[0]["texto"]).strip()
        _t0_ponto = _t0_raw.endswith(".")
        _t0_limpo = re.sub(r"\s{2,}", " ", re.sub(r"(\.\.\.|…|[!?,;:—–]|(?<!\d)\.(?!\d))", " ", _t0_raw)).strip()
        if _t0_ponto and _t0_limpo and not _t0_limpo.endswith("."):
            _t0_limpo += "."
        blocos_limpos[0]["texto"] = _t0_limpo

    # Garantia R2 (playbook §8 / validador Check 2, ANTES do TTS): a 1ª frase
    # do Bloco 0 precisa conter 2ª pessoa ("você", "imagine", "descubra"...).
    # O banco de ganchos compõe a maioria dos ganchos em 3ª pessoa, o que
    # bloqueava o pré-render (sys.exit 4) depois de TTS + avatar já
    # renderizados. Se a 1ª frase não tiver gatilho de 2ª pessoa, abre com
    # uma frase curta de endereçamento direto; o áudio acompanha o texto
    # porque a correção acontece antes da narração.
    if blocos_limpos and blocos_limpos[0].get("texto"):
        _t0 = str(blocos_limpos[0]["texto"]).strip()
        _primeira = re.split(r"[.!?…]+", _t0, maxsplit=1)[0].strip().lower()
        _gatilhos_2p = ("você", "voce", "imagine", "pense", "olhe", "veja", "descubra")
        if _t0 and not any(_g in _primeira for _g in _gatilhos_2p):
            # Abertura de 1 palavra ("Imagine") em vez de uma frase de 4 palavras:
            # a frase "Você precisa ouvir isso." engordava o Bloco 0 e o quality
            # gate cortava o gancho no meio para caber em 9 palavras.
            _abertura_2p = "Imagine "
            blocos_limpos[0]["texto"] = _abertura_2p + _t0[0].lower() + _t0[1:] if _t0 else _t0
            print("> [roteiro] R2: abertura em 2ª pessoa ('Imagine') adicionada ao Bloco 0.", flush=True)

    # Ponte de loop (decisão do Jhonatan, 2026-12-05; playbook §3/§10): o Short
    # USA ponte de loop — o último bloco termina suspenso (vírgula, sem ponto
    # final) para emendar no Bloco 1. Não remover frases de loop nem blocos
    # que ecoam o gancho: o eco do gancho no final É a ponte.
    _l_base_s = str(lang_cod or "pt-BR").split("-")[0].lower()
    _cta_final_fala = {
        "en": "Subscribe right now so you don't miss the next secret file.",
        "de": "Abonniere den Kanal jetzt, um die nächste geheime Akte nicht zu verpassen.",
        "es": "Suscríbete ahora para no perderte el próximo archivo secreto.",
        "fr": "Abonne-toi maintenant pour ne pas manquer le prochain dossier secret.",
    }.get(_l_base_s, "E já se inscreva aqui no canal para não perder o próximo arquivo secreto.")

    if len(blocos_limpos) >= 3:
        # Garante EXATAMENTE 1 chamada limpa de inscrição no último bloco (encerramento)
        _normalizar_cta_inscricao_unico(blocos_limpos, "texto", len(blocos_limpos) - 1, _cta_final_fala)
        # Ponte de loop: o último bloco termina suspenso (vírgula), sem ponto
        # final nem exclamação, para emendar no Bloco 1 (playbook §3, check 10).
        _txt_fim = str(blocos_limpos[-1].get("texto") or "").strip()
        if _txt_fim and _txt_fim[-1] in ".!":
            blocos_limpos[-1]["texto"] = _txt_fim[:-1] + ","
        elif _txt_fim and _txt_fim[-1] not in ",…":
            blocos_limpos[-1]["texto"] = _txt_fim + ","

    # Auditoria frente D (2026-12-05): expõe a duração real em vez de declarar
    # sucesso silencioso. O agente determinístico devolve 4 blocos fixos
    # (~65-76 palavras, ~20-23 s), muito abaixo do mínimo do playbook
    # (75-120 s / 199-318 palavras); o prompt pede 8-10 blocos, mas o agente
    # ignora o prompt (ver robots/agentes/compat.py: o gerador é por perfil e
    # não lê o texto do prompt). Não elevar para erro aqui: isso pararia toda
    # a produção de Shorts até os bancos de agentes serem expandidos (outra
    # frente). O validador pré-render já trata duração fora da faixa como aviso.
    _palavras_short = sum(len(str(b.get("texto") or "").split()) for b in blocos_limpos)
    _dur_short = estimar_duracao_palavras(" ".join(str(b.get("texto") or "") for b in blocos_limpos), lang=lang_cod)
    _abaixo_faixa = _palavras_short < _min_palavras_short
    if _abaixo_faixa:
        print(
            f"> [roteiro] ⚠️ AVISO DE DURAÇÃO (Short {lang_cod}): "
            f"{_palavras_short} palavras estimam ~{_dur_short:.1f}s "
            f"(mínimo do playbook {_min_short_s:.0f}s / {_min_palavras_short} palavras). "
            "Roteiro abaixo da faixa — ver relatório frente D.",
            flush=True,
        )

    tit_seo, desc_seo, tags_seo = _montar_seo_final(
        str(dados.get("titulo") or termo),
        str(dados.get("descricao") or termo),
        [str(t).strip() for t in (dados.get("tags") or []) if str(t).strip()],
        eh_short=True,
    )
    com_fix = str(dados.get("comentario_fixado") or "").strip()
    _com_padrao = {
        "en": f"About {termo}: do you trust this or did they cross the line? Comment 1 = Trust • 2 = Crossed the line",
        "de": f"Zu {termo}: Findest du das richtig oder geht das zu weit? Kommentiere 1 = Richtig • 2 = Zu weit",
        "es": f"Sobre {termo}: ¿confías en esto o se pasaron del límite? Comenta 1 = Sí • 2 = No",
        "fr": f"À propos de {termo} : vous faites confiance ou ça va trop loin ? Commentez 1 = Oui • 2 = Non",
    }.get(_l_base_s, f"Sobre {termo}: você confia nisso ou acha que passaram do limite? Comenta 1 = Confio • 2 = Passaram do limite")
    _com_sufixo = {
        "en": "Comment 1 or 2!",
        "de": "Kommentiere 1 oder 2!",
        "es": "¡Comenta 1 o 2!",
        "fr": "Commentez 1 ou 2 !",
    }.get(_l_base_s, "Comenta 1 ou 2!")
    if not com_fix:
        com_fix = _com_padrao
    elif not re.search(r"(?:\b1\b.*\b2\b|\bA\b.*\bB\b|\b(?:ou|or|oder)\b)", com_fix, re.I):
        if com_fix[-1] not in ".!?":
            com_fix += "?"
        com_fix = f"{com_fix} {_com_sufixo}"

    return {
        "tema": termo,
        "titulo": tit_seo,
        "descricao": desc_seo,
        "tags": tags_seo,
        "headline_thumb": _compactar_headline_mobile(dados.get("headline_thumb") or termo, termo),
        "comentario_fixado": com_fix,
        "blocos": blocos_limpos,
        "manual": False,
        "palavras_totais": _palavras_short,
        "duracao_estimada_s": _dur_short,
        "abaixo_da_faixa_playbook": _abaixo_faixa,
    }


def gerar_roteiro_longo(
    termo: str,
    prefixo: str = "",
    lang: str = "",
    nicho: str = "",
    text_file: str = "",
    descricao_extra: str = "",
    cenas_alvo: int = 48,
    destino_json: Path | None = None,
    max_minutos: float = 0.0,
    tags_extras: list[str] | None = None,
) -> dict:
    """Gera roteiro completo de Vídeo Longo em chamada direta aos agentes determinísticos (sem API) e grava content.json."""
    lang_cod, idioma_nome, perfil_pais = _resolver_idioma_e_pais(lang)
    if os.environ.get("VIDEO_MAKER_TEMA_LIVRE") == "1":
        nicho_ok = "Tema Geral / Público Amplo (NÃO force metáforas do nicho de tecnologia/IA se o assunto for de outra área; use linguagem popular e direta)"
    else:
        nicho_ok = (nicho or "").strip() or _obter_nicho_canal()
    lang_curto = lang_cod.split("-")[0].lower()
    pref_limpo = "" if (prefixo or "").strip().lower() in ("", "auto", "auto (ia)") else prefixo.strip()
    enfoque_prompt = f' (enfoque editorial: "{pref_limpo}")' if pref_limpo else f" (defina automaticamente o melhor enfoque/título em {idioma_nome} para responder ao gancho real do tema)"

    # Fidelidade 100% a roteiro manual do usuário
    if text_file and Path(text_file).exists():
        raw_user = Path(text_file).read_text(encoding="utf-8-sig", errors="replace").lstrip("\ufeff").strip()
        if raw_user:
            falas = _dividir_texto_manual(raw_user, max_palavras=32)
            sentences = [
                {
                    "text": f,
                    "keywords": [_montar_visual_query_bloco(f, termo), termo],
                    "visual_query": _montar_visual_query_bloco(f, termo),
                    "images": [],
                }
                for f in falas
            ]
            _tags_manual = list(dict.fromkeys([t.strip() for t in ([termo] + list(tags_extras or [])) if str(t).strip()]))
            content = {
                "searchTerm": termo,
                "prefix": prefixo,
                "lang": lang_curto,
                "langFull": lang,
                "title": f"{prefixo} {termo}".strip()[:95],
                "description": descricao_extra or termo,
                "tags": _tags_manual,
                "headlineThumb": termo.upper()[:42],
                "sentences": sentences,
                "manual": True,
            }
            out = destino_json or (CONTENT_DIR / "content.json")
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(content, ensure_ascii=False, indent=2), encoding="utf-8")
            return content

    max_longo_min = float(max_minutos or 32.0)
    if max_longo_min < 31.0:
        raise ValueError("Vídeo longo abaixo de 31 minutos não é permitido pela regra do projeto.")
    max_longo_min = min(46.0, max_longo_min)
    alvo_longo_min = min(32.0, max_longo_min)
    piso_palavras_longo = int(1860.0 * 2.65)
    alvo_palavras_longo = max(piso_palavras_longo, int(alvo_longo_min * 60.0 * 2.65))
    teto_palavras_longo = int(max_longo_min * 60.0 * 2.65)
    cenas_n = max(80, min(110, int(cenas_alvo or 90)))
    extra_info = f"\nContexto adicional do usuário: {descricao_extra.strip()}" if descricao_extra.strip() else ""
    _seo_cfg_l = (_obter_canal_ativo_cfg().get("seo_padrao_videos") or {})
    _seo_prompt_l = ""
    if _seo_cfg_l.get("diretriz_titulo") or _seo_cfg_l.get("diretriz_descricao"):
        _seo_prompt_l = (
            f"\nDiretriz SEO de Título do canal: {_seo_cfg_l.get('diretriz_titulo', '')}"
            f"\nDiretriz SEO de Descrição do canal: {_seo_cfg_l.get('diretriz_descricao', '')}"
        )

    system = (
        "Você é um roteirista documental sênior de YouTube especializado em localização cultural e retenção. "
        f"Crie roteiros profundos, envolventes, com storytelling em atos, linguagem natural para TTS e 100% EXCLUSIVAMENTE em {idioma_nome}, otimizados para {perfil_pais}. "
        "NUNCA misture palavras em português ou outro idioma nos textos falados, título, descrição, tags, headlineThumb ou chapter (exceto 'visual_query' em inglês). "
        "Responda EXCLUSIVAMENTE com JSON válido, sem markdown e SEM aspas duplas dentro dos textos (use aspas simples)."
    )
    _dur_prompt = (
        f"com duração obrigatória de 31 a {max_longo_min:.0f} minutos, com meta de {alvo_longo_min:.0f} minutos "
        f"(piso aproximado de {piso_palavras_longo} palavras faladas; meta aproximada de {alvo_palavras_longo} palavras)"
    )
    _meta_cenas_prompt = (
        f"atingindo no mínimo 31 minutos e sem ultrapassar {max_longo_min:.0f} minutos; "
        f"alvo de aproximadamente {alvo_longo_min:.0f} minutos, com fatos verificáveis e sem repetição"
    )
    prompt = f"""Crie um roteiro completo para Vídeo Longo de YouTube {_dur_prompt} sobre:
Tema: "{termo}"{enfoque_prompt}
Nicho do canal: "{nicho_ok}"
Idioma ÚNICO E OBRIGATÓRIO de TODO o conteúdo: {idioma_nome}
País / Mercado-alvo e otimização cultural: {perfil_pais}{_seo_prompt_l}{extra_info}

Regras diretas:
1. Gere cerca de {cenas_n} cenas (blocos de narração) bem desenvolvidas EXCLUSIVAMENTE em {idioma_nome}, cada cena com 62 a 75 palavras (~23–28 segundos falados), total final entre {piso_palavras_longo} e {teto_palavras_longo} palavras faladas e alvo de {alvo_palavras_longo}; {_meta_cenas_prompt}. O conteúdo deve ser adaptado ao público do país, factual e sem repetição, formando uma narrativa envolvente com:
   - Ato 1 (nos primeiros 5 a 7 segundos — GANCHO DE DISSONÂNCIA COGNITIVA 80%+ RETENÇÃO: abra com erro de predição cerebral, dilema urgente ou contraste visual imediato que faz o cérebro liberar dopamina antecipatória e parar tudo para descobrir o que aconteceu; zero cumprimento/enrolação + 'visual_query' 100% fiel ao título + abra 1 loop Zeigarnik forte puxando para a próxima fase)
   - Ato 2 (origem, bastidores e desenvolvimento — aplique reforço subliminar de dopamina em razão variável: a cada 20-30s plante uma semente de curiosidade do próximo mistério ANTES de fechar a resposta atual, seguida imediatamente por um fato concreto/número/prova visualizável sem repetir ideias; inclua 1 micro-pergunta rápida de retenção + convite de inscrição INDIRETO APENAS 1 ÚNICA VEZ em todo o vídeo logo após a primeira grande revelação — NUNCA repita pedidos de inscrição nos atos seguintes nem no desfecho —, fechando com open loop de tensão para o Ato 3)
   - Ato 3 (viradas, dados concretos, impactos reais — use aversão à perda, contraste antes/depois e lance uma pergunta polarizadora de debate para induzir o público a comentar sua escolha nos comentários enquanto assiste, fechando com gancho irreversível para a revelação final no Ato 4)
   - Ato 4 (revelação final respondendo ao gancho dos primeiros 5s + pergunta direta de debate para os comentários + ponte circular de loop contínuo que reconecta o raciocínio diretamente à abertura do vídeo e ao próximo episódio da série em {idioma_nome}, PROIBIDO usar despedidas como 'obrigado por assistir' ou 'até a próxima', fazendo o final parecer uma ligação viva com o começo)
2. Para cada cena, forneça "visual_query" com 3 a 6 palavras em inglês hiper-específicas SEMPRE desambiguando o sujeito real e evitando homônimos de cultura pop/filmes/carros (ex.: "CIA Stargate Project declassified document" — NUNCA "Stargate SG-1"; "Nikola Tesla 1943 laboratory archive" — NUNCA "Tesla Model 3"; "Black Knight satellite NASA orbit" — NUNCA "Batman"; "CIA MKUltra declassified memo" — NUNCA "Mortal Kombat").
3. Sem emojis, sem URLs, sem marcações de cena no texto falado. Escreva datas e números em algarismos normais no padrão de {idioma_nome}. Use linguagem direta e humana de conversa de café: qualquer pessoa leiga precisa entender de primeira com exemplos concretos do dia a dia (troque palavras abstratas ou jargões técnicos por termos simples e explique qualquer termo difícil na hora), mantendo conteúdo sólido para quem já domina o tema. PROIBIDO misturar estrangeirismos em inglês no meio de outro idioma. Escreva com ritmo de fala humana (frases curtas e pontuação respirável, sem períodos longos e cansativos).
4. RIGOR FACTUAL ZERO-ALUCINAÇÃO: NUNCA invente números absurdos, datas futuras falsas ou afirmações históricas impossíveis (ex.: "1980 anos", "1980 milhões de reais"). Use apenas dados plausíveis, coerentes e concisos.

Retorne EXATAMENTE este JSON:
{{
  "title": "Título forte e clicável de SEO com 50 a 80 caracteres EXCLUSIVAMENTE em {idioma_nome} otimizado para o mercado-alvo (SEM hashtags no título)",
  "description": "Descrição SEO completa e rica para YouTube EXCLUSIVAMENTE em {idioma_nome} com: (1) parágrafo inicial forte com as palavras-chave nos primeiros 150 caracteres; (2) resumo em tópicos do que será revelado no vídeo; (3) pergunta final para estimular comentários; (4) 3 a 5 hashtags curtas e relevantes em {idioma_nome} no final",
  "tags": ["10 a 14 tags naturais de alta busca no YouTube em {idioma_nome} para o país-alvo"],
  "headlineThumb": "2 A 4 PALAVRAS GIGANTES DE CHOQUE/CURIOSIDADE EM {idioma_nome} (MÁXIMO 22 CARACTERES NO TOTAL, SEM ARTIGOS SOLTOS) PARA LEITURA INSTANTÂNEA NA THUMBNAIL EM CELULAR",
  "sentences": [
    {{
      "text": "Texto completo falado desta cena EXCLUSIVAMENTE em {idioma_nome}.",
      "visual_query": "english visual search query",
      "chapter": "Nome curto do capítulo em {idioma_nome} quando iniciar novo ato (ou vazio)"
    }}
  ]
}}"""
    try:
        try:
            from robots.psicologia_avancada import construir_diretiva_psicologia_roteiro as _dir_ps_lg
        except ImportError:
            from psicologia_avancada import construir_diretiva_psicologia_roteiro as _dir_ps_lg  # type: ignore
        prompt += _dir_ps_lg("longo")
    except Exception:
        pass

    dados = None
    for _tent_l in range(1, 4):
        try:
            dados = AGENTES.chamar_agente_json(
                prompt=prompt,
                system=system,
                perfil="roteiro_longo",
            )
            if isinstance(dados, dict) and dados.get("sentences"):
                break
        except Exception:
            if _tent_l == 3:
                # Fallback estruturado dinâmico usando o tema real para garantir continuidade do canal
                _t_fb = termo.strip() or "Mistério Investigativo"
                dados = {
                    "title": f"{_t_fb}: Os Documentos e Detalhes Que Quase Ninguém Viu",
                    "description": f"Análise completa e investigativa sobre {_t_fb}. Descubra os bastidores, provas e detalhes ocultos revelados na história.\n\n#Misterios #Investigacao #FatosReais",
                    "tags": [_t_fb.lower(), f"{_t_fb.lower()} historia", "misterios reais", "arquivos secretos", "fatos ocultos", "curiosidades"],
                    "headlineThumb": f"{_t_fb.upper()[:18]} OCULTO",
                    "sentences": [
                        {"text": f"Quase ninguém percebeu o detalhe central por trás de {_t_fb}, mas os registros oficiais mostram uma história bem diferente do que foi divulgado.", "visual_query": f"{_t_fb} archive document mystery", "chapter": f"Ato 1: O Caso {_t_fb[:28]}"},
                        {"text": f"Quando pesquisadores analisaram os arquivos relacionados a {_t_fb}, surgiu uma sequência de pistas que mudou completamente a interpretação inicial do público.", "visual_query": f"{_t_fb} historical file research", "chapter": "Ato 2: Os Registros Ocultos"},
                        {"text": f"Nos bastidores desse episódio envolvendo {_t_fb}, decisões estratégicas e números expressivos permaneceram fora dos holofotes por anos antes de virem à tona.", "visual_query": f"{_t_fb} declassified evidence folder", "chapter": "Ato 3: A Virada dos Fatos"},
                        {"text": f"Agora que você conhece os detalhes reais de {_t_fb}, me conta nos comentários qual ponto chamou mais a sua atenção e inscreva-se para o próximo dossiê.", "visual_query": f"{_t_fb} investigation reveal conclusion", "chapter": "Ato 4: O Que Ficou Escondido"},
                    ],
                }
                break

    sentences = []
    _eh_pt_l = str(lang or "pt-BR").lower().startswith("pt")

    def _limpar_anglicismos_pt(texto_in: str) -> str:
        if not (_eh_pt_l and texto_in):
            return texto_in
        out_t = texto_in
        for _pat_en, _sub_pt in (
            (r"\bLLMs?\b", "inteligências artificiais"),
            (r"\bchips?\s+NPUs?\b", "processadores inteligentes"),
            (r"\bNPUs?\b", "processadores inteligentes"),
            (r"\bscripts?\s+fixos?\b", "falas programadas"),
            (r"\bscripts?\b", "roteiros programados"),
            (r"\bsetting\b", "ambiente"), (r"\bbugs?\b", "falhas"), (r"\bloops?\b", "ciclos"),
            (r"\bhardware\b", "equipamento"), (r"\bdebugar\b", "ajustar"), (r"\bmindset\b", "mentalidade"),
            (r"\binsights?\b", "ideias"), (r"\bfeedback\b", "retorno"),
            (r"\bworkflow\b", "fluxo de trabalho"), (r"\bframework\b", "sistema"),
            (r"\bdeploy\b", "lançamento"), (r"\bbenchmarks?\b", "testes de potência"),
        ):
            out_t = re.sub(_pat_en, _sub_pt, out_t, flags=re.IGNORECASE)
        return out_t

    for s in dados.get("sentences", []):
        if isinstance(s, str):
            txt = _limpar_anglicismos_pt(normalizar_texto_fala(s))
            if txt:
                sentences.append({"text": txt, "keywords": [termo], "visual_query": termo, "images": []})
        elif isinstance(s, dict):
            txt = _limpar_anglicismos_pt(normalizar_texto_fala(s.get("text") or s.get("texto") or ""))
            vq = str(s.get("visual_query") or s.get("busca_visual") or termo).strip()
            if txt:
                sentences.append(
                    {
                        "text": txt,
                        "keywords": [vq, termo],
                        "visual_query": vq,
                        "chapter": str(s.get("chapter") or "").strip(),
                        "images": [],
                    }
                )

    if not sentences:
        raise RuntimeError("Nenhuma cena válida retornada pelos agentes determinísticos.")

    # Expande em blocos até atingir a meta verbal sem inventar preenchimento.
    total_pal_l = sum(len(s["text"].split()) for s in sentences)
    extensoes_longo = 0
    while total_pal_l < alvo_palavras_longo and len(sentences) >= 6 and extensoes_longo < 6:
        faltam_cenas = max(2, min(12, (alvo_palavras_longo - total_pal_l + 64) // 65))
        resumo_ja = "; ".join(s["text"][:75] for s in sentences[-12:])
        prompt_ext = f"""Continue aprofundando este vídeo sobre "{termo}" EXCLUSIVAMENTE em {idioma_nome} para o público de {perfil_pais}.
O roteiro tem {total_pal_l} palavras. Acrescente exatamente {faltam_cenas} cenas novas, cada uma com 62–75 palavras, para alcançar pelo menos {alvo_palavras_longo} palavras e respeitar o máximo {teto_palavras_longo}. Traga evidências, contexto, consequências e contrapontos verificáveis. Não repita fatos nem preencha com frases vazias. Preserve a sequência e não escreva a conclusão final antes da hora.
Resumo das cenas recentes: {resumo_ja[:900]}
Retorne APENAS um JSON com a chave "sentences":
{{"sentences": [{{"text": "...", "visual_query": "english query", "chapter": ""}}]}}"""
        try:
            ext = AGENTES.chamar_agente_json(prompt=prompt_ext, system=system, perfil="roteiro_longo")
        except Exception as exc:
            if total_pal_l < piso_palavras_longo:
                raise RuntimeError(
                    f"Não foi possível aprofundar o roteiro até o mínimo de {piso_palavras_longo} palavras."
                ) from exc
            break
        extras = []
        conhecidos = {" ".join(str(s.get("text") or "").lower().split()) for s in sentences}
        if isinstance(ext, dict) and isinstance(ext.get("sentences"), list):
            for s_e in ext["sentences"]:
                if isinstance(s_e, dict):
                    txt_e = _limpar_anglicismos_pt(normalizar_texto_fala(s_e.get("text") or s_e.get("texto") or ""))
                    vq_e = str(s_e.get("visual_query") or termo).strip()
                    chave_e = " ".join(txt_e.lower().split())
                    if txt_e and chave_e not in conhecidos:
                        extras.append({"text": txt_e, "keywords": [vq_e, termo], "visual_query": vq_e, "chapter": str(s_e.get("chapter") or "").strip(), "images": []})
                        conhecidos.add(chave_e)
        if not extras:
            break
        # Insere o aprofundamento ANTES do Ato 4 / Conclusão para preservar a ordem narrativa.
        pos_ato4 = next(
            (
                i_s for i_s, sc in enumerate(sentences)
                if i_s >= len(sentences) // 2
                and re.search(r"(ato\s*4|act\s*4|akt\s*4|conclus|fazit|final)", str(sc.get("chapter") or ""), re.I)
            ),
            max(2, len(sentences) - 3),
        )
        sentences = sentences[:pos_ato4] + extras + sentences[pos_ato4:]
        total_pal_l = sum(len(s["text"].split()) for s in sentences)
        extensoes_longo += 1
    if total_pal_l < piso_palavras_longo:
        raise RuntimeError(
            f"Roteiro longo insuficiente: {total_pal_l} palavras; mínimo aproximado {piso_palavras_longo}. "
            "Não será renderizado um vídeo fora da duração mínima."
        )

    # Remove títulos de capítulo repetidos em cenas consecutivas (capítulos limpos no YouTube)
    _ult_cap = ""
    for sc in sentences:
        cap_c = str(sc.get("chapter") or "").strip()
        if cap_c and cap_c.lower() == _ult_cap.lower():
            sc["chapter"] = ""
        elif cap_c:
            _ult_cap = cap_c

    # Garantia de EXATAMENTE 1 momento estratégico de inscrição na FALA do Vídeo Longo (após a revelação central)
    _l_base_l = str(lang_cod or "pt-BR").split("-")[0].lower()
    _cta_meio_l = {
        "en": "If this analysis is adding value, hit subscribe right now so you don't miss our next deep dives.",
        "de": "Wenn dir diese Analyse gefällt, abonniere jetzt den Kanal, um keine weiteren Folgen zu verpassen.",
        "es": "Si este análisis te aporta valor, suscríbete ahora mismo al canal.",
        "fr": "Si cette analyse vous plaît, abonnez-vous dès maintenant à la chaîne.",
    }.get(_l_base_l, "E se essa análise está fazendo sentido pra você, se inscreva aqui no canal e deixe seu like.")

    if len(sentences) >= 6:
        _normalizar_cta_inscricao_unico(sentences, "text", len(sentences) // 2, _cta_meio_l)

    _tags_brutas = [str(t).strip() for t in ((dados.get("tags") or []) + list(tags_extras or [])) if str(t).strip()]
    tit_seo, desc_seo, tags_seo = _montar_seo_final(
        str(dados.get("title") or f"{prefixo} {termo}"),
        str(dados.get("description") or termo),
        list(dict.fromkeys(_tags_brutas)),
        eh_short=False,
    )
    content = {
        "searchTerm": termo,
        "prefix": prefixo,
        "lang": lang_curto,
        "langFull": lang_cod,
        "title": tit_seo,
        "description": desc_seo,
        "tags": tags_seo,
        "headlineThumb": _compactar_headline_mobile(dados.get("headlineThumb") or termo, termo),
        "sentences": sentences,
        "manual": False,
    }
    out = destino_json or (CONTENT_DIR / "content.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(content, ensure_ascii=False, indent=2), encoding="utf-8")
    return content


def _compactar_headline_mobile(raw_hl: str, fallback_termo: str = "") -> str:
    """Compacta a manchete da thumbnail para 2 a 4 palavras fortes e naturais (sem truncar no meio da frase)."""
    txt = re.sub(r"#\S+", "", str(raw_hl or fallback_termo or "")).strip()
    txt = re.sub(r"\((?:parte|part|teil|partie)\s*\d+[^)]*\)", "", txt, flags=re.I)
    txt = re.sub(r"\s+", " ", txt).strip(" :-—|.,;").upper()
    if not txt:
        return ""
    _stop = {
        "O", "A", "OS", "AS", "UM", "UMA", "DE", "DA", "DO", "DAS", "DOS", "EM", "NO", "NA", "NOS", "NAS",
        "POR", "PARA", "COM", "QUE", "E", "OU", "COMO", "SOBRE", "PORQUE", "QUANDO", "THE", "A", "AN", "OF",
        "IN", "ON", "TO", "FOR", "WITH", "AND", "OR", "HOW", "WHY", "ABOUT", "DER", "DIE", "DAS", "EIN",
        "EINE", "VON", "MIT", "FÜR", "UND", "ODER", "WIE", "ÜBER",
    }
    palavras = txt.split()
    # Se começar com artigo solto ("O SEGREDO OCULTO DA IA"), remove o artigo inicial primeiro
    if len(palavras) > 3 and palavras[0].rstrip("?!:.,") in {"O", "A", "OS", "AS", "UM", "UMA", "THE", "A", "AN", "DER", "DIE", "DAS"}:
        palavras = palavras[1:]
    if len(palavras) > 4:
        # Corta na primeira preposição/conector após a 2ª ou 3ª palavra para manter um sintagma nominal completo
        corte = None
        for idx in range(2, min(len(palavras), 5)):
            if palavras[idx].rstrip("?!:.,") in _stop:
                corte = idx
                break
        palavras = palavras[:corte] if corte else palavras[:4]
    while len(palavras) > 2 and palavras[-1].rstrip("?!:.,") in _stop:
        palavras.pop()
    return " ".join(palavras)[:32].strip()


def _variar_eco_janela_roteiro(textos: list[str], *args, **kwargs) -> list[str]:
    """Compatibilidade simples: retorna os textos sem modificações pesadas."""
    return list(textos or [])
