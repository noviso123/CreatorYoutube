"""Coleta direta e enxuta de materiais visuais via DuckDuckGo Images (caminho único).

Sem múltiplas fontes, sem fallbacks, sem CLIP/OCR/Playwright, sem excesso de arquivos.
Preserva intacto o desenho de cartões (desenhar_cartao / montar_cartoes / achar_numeros).
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import threading
import unicodedata
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from PIL import Image, ImageEnhance, ImageFilter

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
_CV2_MEDIA_LOCK = threading.Lock()
_HTTP_SESSION = None


def _obter_http_session() -> requests.Session:
    """Sessão HTTP com Connection Pooling persistente (reutilização de TCP/TLS handshake) para acelerar a coleta."""
    global _HTTP_SESSION
    if _HTTP_SESSION is not None:
        return _HTTP_SESSION
    s = requests.Session()
    s.headers.update({"User-Agent": UA, "Accept": "image/*,*/*;q=0.8"})
    retries = Retry(total=2, backoff_factor=0.3, status_forcelist=[500, 502, 503, 504])
    adapter = HTTPAdapter(pool_connections=16, pool_maxsize=32, max_retries=retries)
    s.mount("http://", adapter)
    s.mount("https://", adapter)
    _HTTP_SESSION = s
    return _HTTP_SESSION


BLOQUEADOS = (
    "shutterstock", "gettyimages", "getty.", "istockphoto", "istock.", "alamy", "dreamstime", "123rf",
    "depositphotos", "vecteezy", "stock.adobe", "adobestock", "adobe stock", "ftcdn.net", "bigstockphoto",
    "canstockphoto", "pond5", "watermark", "wikimedia.org", "wikipedia.org", "tiktok.com", "pinterest.",
    "freepik", "vectorstock", "envato", "stockcake", "slideshare", "slideplayer", "prezi.com", "canva.com",
    "studocu", "scribd", "researchgate", "academia.edu", "chegg", "coursehero", "quizlet", "brainly",
    "slideteam", "slideegg", "slidesgo", "slidescarnival", "slidemodel", "slidegeeks",
    "template.net", "pikbest", "pngtree", "freepng", "powerpoint", "ppt-template",
)

MESES = {
    "janeiro", "fevereiro", "março", "marco", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
}

ROTULOS_NUM = (
    r"milh(?:ões|oes|ão|ao)|bilh(?:ões|oes|ão|ao)|trilh(?:ões|oes|ão|ao)|mil|"
    r"millions?|billions?|trillions?|thousands?|"
    r"anos?|years?|dias?|days?|horas?|hours?|minutos?|minutes?|"
    r"metros?|km|quilômetros?|quilometros?|dólares?|dolares?|reais|euros?|"
    r"usuários?|usuarios?|users?|pessoas?|people|vezes|times|países?|paises?|countries"
)

CORES_TEMA = {
    "pessoa": (255, 196, 0), "clube": (0, 230, 118), "empresa": (0, 200, 255),
    "organizacao": (0, 200, 255), "lugar": (64, 220, 160), "obra": (255, 90, 160),
    "banda": (255, 90, 160), "especie": (120, 220, 90), "evento": (255, 120, 60),
    "geral": (255, 196, 0),
}


def _bloqueada(*urls: str) -> bool:
    u = " ".join(str(x or "") for x in urls).lower()
    if u.endswith(".svg") or ".svg?" in u:
        return True
    return any(b in u for b in BLOQUEADOS)


def _limpar_consulta(q: str) -> str:
    s = unicodedata.normalize("NFKD", str(q or "")).encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"[^a-zA-Z0-9\s\-]", " ", s)
    return re.sub(r"\s+", " ", s).strip()[:60]


_RUIDO_FORA_TEMA = (
    "superhero", "dc comics", "dccomics", "barry allen", "justice league", "marvel",
    "anime", "manga", "cosplay", "fanart", "cartoon", "wallpaper hd", "coloring page",
    "recipe", "orchard", "potato chip", "doritos", "lays", "claude monet", "oil painting",
    "snake", "reptile", "boa constrictor", "alpaca", "peruvian llama",
    "pulling image", "0.5b-instruct", "7b-instruct", "qwen", "vram", "laptop gpu",
    "setup wizard", "installshield", "command prompt", "powershell", "bios setup",
)


def _extrair_ancora_principal(termo: str) -> str:
    """Extrai a franquia, marca ou sujeito principal do tema (ex.: 'GTA 6', 'Claude Code', 'PlayStation 5')."""
    t = str(termo or "").strip()
    if re.search(r"\b(gta\s*6|gta\s*vi|grand\s+theft\s+auto\s*(?:6|vi))\b", t, re.I):
        return "GTA 6"
    if re.search(r"\bgta\b", t, re.I):
        return "GTA"
    m_brand = re.search(
        r"\b(Claude\s*Code|ChatGPT|OpenAI|Gemini|PlayStation\s*5|PS5|Xbox\s*Series\s*X|Xbox|Nintendo\s*Switch|Rockstar\s*Games|Rockstar|NVIDIA|Tesla|Apple|iPhone|Microsoft|Google|Bitcoin|Ethereum)\b",
        t,
        re.I,
    )
    if m_brand:
        return m_brand.group(1).strip()
    stop_multi = {
        # PT
        "como", "para", "sobre", "porque", "por", "que", "qual", "quais", "quem", "onde",
        "verdade", "segredo", "mistério", "misterio", "historia", "história", "revolucionarios", "revolucionários",
        "novo", "nova", "novos", "novas", "real", "reais", "funciona", "impacto", "futuro",
        "do", "da", "de", "dos", "das", "tem", "secreta", "secreto",
        # DE
        "geheime", "geheim", "verborgene", "unter", "über", "uber", "der", "die", "das", "und",
        "im", "in", "von", "mit", "warum", "wie", "was", "wer", "wo", "wahrheit", "geheimnis", "geschichte",
        # EN / ES / FR
        "the", "of", "and", "to", "in", "on", "for", "with", "under", "secret", "hidden", "mystery",
        "why", "how", "what", "who", "where", "truth", "story", "history", "sobre", "como", "los", "las", "les",
    }
    pals = [p for p in re.findall(r"[A-Za-zÀ-ÿ0-9]+", t) if p.lower() not in stop_multi and len(p) >= 2]
    if len(pals) >= 3 and len(" ".join(pals[:3])) <= 28:
        return " ".join(pals[:3])
    return " ".join(pals[:2]) if pals else t[:24]


def alinhar_consulta_visual_com_fala(texto_fala: str, busca_visual: str, termo: str) -> str:
    """
    Diretor visual multi-domínio: garante que a busca de imagem/vídeo case LITERALMENTE com o que
    está sendo falado na cena atual em todos os 5 canais (IA/Tech, Big Tech US, História Alpina DE,
    Constelação Sistêmica & Terapia e Dossiês GTA 6) e temas gerais.
    """
    fala_low = str(texto_fala or "").lower()
    termo_low = str(termo or "").lower()
    vq_clean = _limpar_consulta(busca_visual)
    ancora = _extrair_ancora_principal(termo)
    anc_low = ancora.lower()
    cid = str(os.environ.get("VIDEO_MAKER_CHANNEL") or "").strip().lower()
    eh_gta = "gta" in anc_low or "gta" in cid or "rockstar" in fala_low or "vice city" in fala_low or "leonida" in fala_low
    eh_terapia = (
        "constelacao" in cid or "terapia" in cid
        or bool(re.search(r"\b(constela[çc][ãa]o|sist[êe]mic|lealdade|emaranhamento|cura\s+emocional|bert\s+hellinger|crian[çc]a\s+interior)\b", f"{termo_low} {fala_low}"))
    )
    eh_historia_alpes = (
        "geheime" in cid
        or bool(re.search(r"\b(alpen|österreich|oesterreich|wien|habsburg|bunker|gletscher|geschichte|kalter\s+krieg)\b", f"{termo_low} {fala_low}"))
    )

    # 1. Consoles específicos falados na frase (PlayStation 5 / PS5 / Xbox Series X)
    tem_ps = bool(re.search(r"\b(playstation\s*5?|ps5)\b", fala_low))
    tem_xb = bool(re.search(r"\b(xbox(?:\s+series\s+[xs])?)\b", fala_low))
    if tem_ps and tem_xb:
        return "PlayStation 5 and Xbox Series X consoles"
    if tem_ps:
        return "PlayStation 5 PS5 console DualSense controller"
    if tem_xb:
        return "Xbox Series X console controller"

    # 2. Celular / câmera / foto noturna falados como comparação na frase
    if re.search(r"\b(celular|smartphone|iphone)\b", fala_low) and re.search(r"\b(foto|c[aâ]mera|noturna|noite|camera|night)\b", fala_low):
        return "smartphone camera night mode photography"

    # 3. Universo GTA 6 / Vice City / Leonida (consultas 100% seguras para YouTube — zero praia/biquíni/boate)
    if eh_gta:
        if re.search(r"\b(lucia|jason|casal|protagonista)\b", fala_low):
            return "GTA 6 Lucia Jason car driving Vice City trailer screenshot"
        if re.search(r"\b(pol[íi]cia|persegui[çc][ãa]o|estrelas|wanted|viatura|pris[ãa]o)\b", fala_low):
            return "GTA 6 Vice City police chase patrol cars trailer"
        if re.search(r"\b(praia|p[âa]ntano|everglades|leonida|mapa|ilha|barco|oceano)\b", fala_low):
            return "GTA 6 Leonida Keys Everglades aerial skyline bridge map"
        if re.search(r"\b(roubou\s+o\s+carro|carro|ve[ií]culo|dirigir|motorista|vendedor\s+da\s+esquina)\b", fala_low):
            return "GTA 6 Vice City car street highway driving gameplay"
        if re.search(r"\b(sinal\s+vermelho|cidade\s+respira|tr[aâ]nsito|rua|avenida|vice\s+city)\b", fala_low) and not re.search(r"\b(npc|morador)\b", fala_low):
            return "GTA 6 Vice City street traffic neon cityscape"
        if re.search(r"\b(npcs?|morador(?:es)?|personagen?s|alma|personalidade|rotina)\b", fala_low):
            return "GTA 6 Vice City street pedestrians city traffic trailer"
        if re.search(r"\b(rockstar|patente|entregar|vazamento)\b", fala_low):
            return "GTA 6 Rockstar Games official trailer Vice City skyline"

    # 4. Constelação Sistêmica & Terapia (fotografia editorial acolhedora com luz natural — zero diagramas clínicos)
    if eh_terapia:
        if re.search(r"\b(m[ãa]e|filho|filha|matern|colo|abra[çc]o)\b", fala_low):
            return "mother and child warm sunlight emotional embrace portrait photography"
        if re.search(r"\b(pai|pais|ancestra|gera[çc][õo]es|ra[íi]zes|linhagem|fam[íi]lia)\b", fala_low):
            return "multigenerational family holding hands golden hour photography"
        if re.search(r"\b(casal|relacionamento|parceir|amor|dar\s+e\s+receber|equil[íi]brio)\b", fala_low):
            return "couple calm conversation warm sunlight natural portrait photography"
        if re.search(r"\b(crian[çc]a\s+interior|inf[âa]ncia|ferida|solid[ãa]o|ansiedade|culpa|peso)\b", fala_low):
            return "person peaceful reflection near window warm natural light photography"
        if re.search(r"\b(cura|paz|liberta|olhar|terapia|sess[ãa]o|respira|cora[çc][ãa]o)\b", fala_low):
            return "calm minimalist therapy room warm wood sunlight peaceful photography"

    # 5. História Oculta, Mistérios Alpinos & Europa Central (documentário fotográfico real)
    if eh_historia_alpes:
        if re.search(r"\b([öo]l|verschmutz|wasser|fluss|see|umwelt|gift|chemie)\b", fala_low):
            return "Alpine valley mountain river water environmental documentary photography"
        if re.search(r"\b(bunker|tunnel|stollen|unterirdisch|kalt\w*\s+krieg|spion|geheimdienst)\b", fala_low):
            return "abandoned concrete Cold War underground bunker tunnel Europe photography"
        if re.search(r"\b(gletscher|berg|alpen|gipfel|schnee|tal)\b", fala_low):
            return "Austrian Alps glacier dramatic mountain peaks documentary photography"
        if re.search(r"\b(habsburg|wien|palast|schloss|archiv|urkunde|akte|kaiser)\b", fala_low):
            return "Vienna Hofburg imperial palace historical archive Austria photography"
        if re.search(r"\b(schatz|gold|mine|bergwerk|krieg|194\d|193\d|195\d)\b", fala_low):
            return "historic Alpine mountain mine tunnel archive documentary photography"

    # 6. IA, Robótica, Big Tech, Esportes Analytics & Espaço
    if re.search(r"\b(futebol|t[áa]tica|est[áa]dio|jogador|t[ée]cnico|campeonato|gol|soccer|football)\b", fala_low):
        if re.search(r"\b(dados|an[áa]lise|mapa\s+de\s+calor|agente|algoritmo|ia|ai|simula)\b", fala_low):
            return "football tactical analytics stadium data screen coach photography"
        return "football soccer stadium match night lights players action photography"
    if re.search(r"\b(rob[ôo]|humanoid|omniverse|physical\s+ai|bra[çc]o\s+mec[âa]nico|f[áa]brica\s+aut[ôo]noma|robot)\b", fala_low):
        return "humanoid AI robot engineering laboratory close up photography"
    if re.search(r"\b(foguete|starship|spacex|marte|[óo]rbita|sat[ée]lite|rocket|launch)\b", fala_low):
        return "SpaceX Starship rocket launch pad fire clouds photography"
    if re.search(r"\b(data\s*center|datacenter|servidor|servidores|supercomputador|nuvem|cluster|server\s+rack)\b", fala_low):
        return "modern AI supercomputer data center server racks glowing photography"
    if re.search(r"\b(chips?|processador(?:es)?|npu|gpu|blackwell|semicondutor|wafer|silicon)\b", fala_low) and not re.search(r"\b(npc|vendedor|morador|cidade|rua|carro)\b", fala_low):
        if re.search(r"\b(console|playstation|xbox)\b", fala_low):
            return f"{ancora} console processor chip hardware"
        if "nvidia" in f"{termo_low} {fala_low}":
            return "NVIDIA AI GPU processor microchip circuit board macro"
        return "AI processor microchip circuit board hardware close up"
    if re.search(r"\b(wall\s+street|bilh[õo]es|trilh[õo]es|a[çc][õo]es|mercado\s+financeiro|monopoly|stock\s+market|billion)\b", fala_low):
        return "Wall Street financial district glass skyscrapers editorial photography"

    # 7. Remove termos de terminal/LLM local que trazem prints desconexos de instalador (ex: Qwen/IA local/VRAM)
    vq_clean = re.sub(r"\b(llm|llms|ia-local|qwen|vram|local\s+model|terminal|command\s+line|diagram|patent\s+document)\b", "", vq_clean, flags=re.I)
    vq_clean = re.sub(r"\s+", " ", vq_clean).strip()

    # 8. Garante que a âncora principal do tema esteja presente na busca visual da cena
    if ancora and anc_low not in vq_clean.lower():
        vq_clean = f"{ancora} {vq_clean}".strip()
    if len(vq_clean) < 4:
        vq_clean = f"{ancora} editorial high resolution photography"
    elif len(vq_clean.split()) <= 2 and not eh_gta:
        vq_clean = f"{vq_clean} editorial photography"
    return _limpar_consulta(vq_clean)


def alinhar_consultas_com_roteiro(
    termo: str,
    textos: list[str] | None,
    consultas_visuais: list[str] | None,
) -> list[str]:
    """
    Alinha cada consulta visual (1 por cena/bloco) exatamente com a frase falada naquele momento.
    Usa também os agentes determinísticos (robots/agentes, sem API) quando faltarem queries específicas para alguma fala.
    """
    txts = [str(t or "").strip() for t in (textos or []) if str(t or "").strip()]
    vqs = [str(q or "").strip() for q in (consultas_visuais or [])]
    if not txts:
        return [alinhar_consulta_visual_com_fala("", q, termo) for q in (vqs or [termo])]

    # Se faltarem queries para todos os blocos ou forem todas iguais ao termo, pede aos agentes determinísticos 1 query literal por bloco
    precisa_ia = len(vqs) < len(txts) or len({q.lower() for q in vqs if q}) <= 1
    if precisa_ia:
        try:
            try:
                from robots.agentes import compat as _AGENTES_MAT
            except ImportError:
                from agentes import compat as _AGENTES_MAT  # type: ignore
            blocos_Numerados = "\n".join(f"{i+1}. {t}" for i, t in enumerate(txts[:20]))
            prompt_v = (
                f"Tema principal: \"{termo}\"\n"
                "Para cada frase numerada abaixo, gere UMA busca de imagem em inglês (3 a 6 palavras) que mostre LITERALMENTE "
                "o objeto, console, cidade, personagem (NPC) ou empresa falado naquela frase específica (ex.: se falar de PlayStation 5 e Xbox, busque 'PlayStation 5 and Xbox Series X consoles'; "
                "se falar de NPC ou cidade de GTA 6, busque 'GTA 6 Vice City NPC trailer' ou 'GTA 6 Vice City street').\n"
                f"Frases:\n{blocos_Numerados}\n\n"
                "Responda APENAS JSON válido: {\"queries\": [\"query 1\", \"query 2\", ...]}"
            )
            resp_v = _AGENTES_MAT.chamar_agente_json(
                prompt=prompt_v,
                system="You are a visual director. Output only valid JSON with literal English image search queries matching each spoken sentence.",
                perfil="padrao",
            )
            ia_qs = resp_v.get("queries") if isinstance(resp_v, dict) else None
            if isinstance(ia_qs, list) and len(ia_qs) >= len(txts):
                vqs = [str(x or termo).strip() for x in ia_qs[:len(txts)]]
        except Exception:
            pass

    alinhadas: list[str] = []
    for idx_t, t_fala in enumerate(txts):
        q_raw = vqs[idx_t] if idx_t < len(vqs) else termo
        q_ok = alinhar_consulta_visual_com_fala(t_fala, q_raw, termo)
        alinhadas.append(q_ok)
    return alinhadas


def _consultas_por_roteiro(termo: str, textos: list[str] | None, max_queries: int = 3) -> list[tuple[str, None]]:
    """Consultas visuais extras, uma por bloco de roteiro (usado por shorts_maker.py
    para alimentar as provas sociais). Devolve pares (consulta, None) no formato
    esperado pelo chamador. Determinístico e local, sem rede nem API."""
    txts = [str(t or "").strip() for t in (textos or []) if str(t or "").strip()]
    if not txts:
        return [(str(termo or "").strip() or "video", None)][:max_queries]
    vistos: list[str] = []
    for t in txts:
        q = alinhar_consulta_visual_com_fala(t, termo, termo)
        if q and q not in vistos:
            vistos.append(q)
        if len(vistos) >= max_queries:
            break
    return [(q, None) for q in vistos[:max_queries]]


def _historico_midias_path() -> Path:
    cid = re.sub(r"[^a-z0-9\-]+", "_", str(os.environ.get("VIDEO_MAKER_CHANNEL") or "default").strip().lower()).strip("_") or "default"
    return Path(__file__).resolve().parent.parent / "content" / f"historico_midias_{cid}.json"


def _carregar_historico_midias() -> dict:
    p = _historico_midias_path()
    try:
        if p.exists():
            d = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(d, dict):
                return {
                    "video_ids": list(d.get("video_ids") or [])[-60:],
                    "clip_dhashes": [int(x) for x in (d.get("clip_dhashes") or [])[-80:] if str(x).isdigit()],
                    "photo_urls": list(d.get("photo_urls") or [])[-80:],
                }
    except Exception:
        pass
    return {"video_ids": [], "clip_dhashes": [], "photo_urls": []}


def _salvar_historico_midias(novos_vids: list[str] | None = None, novos_hashes: list[int] | None = None, novas_urls: list[str] | None = None) -> None:
    try:
        h = _carregar_historico_midias()
        for vid in (novos_vids or []):
            if vid and vid not in h["video_ids"]:
                h["video_ids"].append(vid)
        for dh in (novos_hashes or []):
            if dh and dh not in h["clip_dhashes"]:
                h["clip_dhashes"].append(int(dh))
        for u in (novas_urls or []):
            if u and u not in h["photo_urls"]:
                h["photo_urls"].append(u)
        h["video_ids"] = h["video_ids"][-60:]
        h["clip_dhashes"] = h["clip_dhashes"][-80:]
        h["photo_urls"] = h["photo_urls"][-80:]
        p = _historico_midias_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(h, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def _imagem_compativel_contexto(texto_img: str, termo: str, contexto_roteiro: str = "") -> bool:
    """Filtro anti-NSFW (nudez/biquíni/sugestivo/gore), anti-marca d'água e anti-prints desconexos."""
    low = str(texto_img or "").lower()
    if any(b in low for b in BLOQUEADOS):
        return False
    try:
        try:
            from robots import midia_segura as _MS_CTX
        except ImportError:
            import midia_segura as _MS_CTX  # type: ignore
        if _MS_CTX.eh_texto_nsfw(low)[0]:
            return False
    except Exception:
        pass
    ctx_ok = f"{termo or ''} {contexto_roteiro or ''}".lower()
    for ruido in _RUIDO_FORA_TEMA:
        if ruido in low and ruido not in ctx_ok:
            return False
    # Se o tema é GTA 6 / GTA VI, bloqueia imagens explícitas de GTA 5 / GTA V / San Andreas / Roblox / Minecraft
    if re.search(r"\b(gta\s*6|gta\s*vi)\b", (termo or "").lower()):
        if re.search(r"\b(gta\s*5|gta\s*v\b|san\s+andreas|gta\s*4|gta\s*iv|roblox|minecraft|fortnite)\b", low):
            return False
    return True


_TERMOS_AMBIGUOS = {
    "flash", "apple", "cloud", "agent", "agents", "chip", "chips", "claude",
    "python", "rust", "llama", "falcon", "titan", "spark", "nova", "echo",
    "amazon", "oracle", "meta", "gemini", "mistral", "cursor", "copilot",
    "windows", "android", "shell", "kernel", "docker", "kubernetes", "token",
}
_QUALIFICADORES_DOMINIO = {
    "ai", "artificial", "intelligence", "tech", "technology", "software", "gpu",
    "nvidia", "google", "openai", "anthropic", "microsoft", "server", "datacenter",
    "computer", "code", "coding", "smartphone", "iphone", "hardware", "economy",
    "finance", "dollar", "stock", "market", "history", "museum", "archive",
}


def _desambiguar_consulta(q: str, ancora: str = "") -> str:
    """Se a consulta tiver palavra ambígua (ex.: 'Flash', 'Apple', 'Claude', 'Chip') sem qualificador de contexto,
    ancora com 1-2 palavras do tema/domínio para evitar fotos de super-herói, fruta, pintor ou batata frita."""
    cq = _limpar_consulta(q)
    toks = [t.lower() for t in cq.split()]
    if not toks:
        return cq
    tem_ambiguo = any(t in _TERMOS_AMBIGUOS for t in toks)
    tem_qualif = any(t in _QUALIFICADORES_DOMINIO for t in toks)
    if tem_ambiguo and not tem_qualif:
        anc_toks = [t for t in _limpar_consulta(ancora).split() if len(t) >= 2 and t.lower() not in toks]
        extra = " ".join(anc_toks[:2]) if anc_toks else "AI technology"
        cq = _limpar_consulta(f"{cq} {extra}")
    return cq


def buscar_imagens_ddgs(
    consultas: list[str],
    total_desejado: int = 10,
    termo_tema: str = "",
    plano_visual: dict | None = None,
) -> list[dict]:
    """Busca imagens diretamente via DuckDuckGo Images preservando o índice da cena (`bloco_idx`) para sincronia 1:1 com a fala."""
    try:
        from ddgs import DDGS  # type: ignore
    except ImportError:
        from duckduckgo_search import DDGS  # type: ignore

    ancora_base = _extrair_ancora_principal(termo_tema or (str(consultas[0]) if consultas else ""))
    consultas_indexadas: list[tuple[int, str]] = []
    for idx_q, q in enumerate(consultas or []):
        cq = _desambiguar_consulta(q, ancora_base)
        if len(cq) >= 3:
            # Adiciona operadores negativos no DuckDuckGo para bloquear screenshots de texto, PDFs, slides e fundo branco
            cq_limpa = f"{cq} -diagram -chart -infographic -screenshot -text -pdf -slide -whiteboard"
            consultas_indexadas.append((idx_q, cq_limpa))

    if not consultas_indexadas:
        return []

    por_consulta = max(4, int((total_desejado * 2) / max(1, len(consultas_indexadas))) + 2)
    grupos: list[list[dict]] = []
    vistos_url: set[str] = set()
    cache_q: dict[str, list[dict]] = {}

    with DDGS() as ddgs:
        for idx_q, q in consultas_indexadas:
            grupo_q: list[dict] = []
            q_low = q.lower()
            if q_low in cache_q:
                itens = cache_q[q_low]
            else:
                # Busca PARALELA simultânea (DuckDuckGo + Bing Images) para depois ranquear e selecionar apenas as melhores fotos
                _hdr_web = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"}
                import urllib.request, urllib.parse
                from concurrent.futures import ThreadPoolExecutor
                _q_enc = urllib.parse.quote(q)

                def _fetch_ddgs():
                    # VIDEO_MAKER_SEM_BING=1: pula o DDGS por completo. O
                    # backend "auto" inclui o Bing Images e até o motor
                    # DuckDuckGo aciona aprovação de rede nesta VM; as
                    # outras fontes (NASA, Flickr, Archive, Openverse)
                    # seguem e já foram validadas sem cartões.
                    if os.environ.get("VIDEO_MAKER_SEM_BING", "").strip() == "1":
                        return []
                    try:
                        return list(ddgs.images(q, max_results=por_consulta + 6, safesearch="strict", type_image="photo"))
                    except Exception:
                        return []

                def _fetch_bing():
                    # VIDEO_MAKER_SEM_BING=1: pula o Bing Images (ex.: VM sem
                    # liberação para www.bing.com — as outras 5 fontes seguem).
                    if os.environ.get("VIDEO_MAKER_SEM_BING", "").strip() == "1":
                        return []
                    out_b = []
                    try:
                        _b_url = f"https://www.bing.com/images/search?q={_q_enc}&qft=+filterui:photo-photo&FORM=IRFLTR"
                        with urllib.request.urlopen(urllib.request.Request(_b_url, headers=_hdr_web), timeout=5) as _b_resp:
                            _b_html = _b_resp.read().decode("utf-8", errors="ignore")
                        for _bu in re.findall(r'murl&quot;:&quot;(https?://[^&]+?)&quot;', _b_html)[:por_consulta + 4]:
                            out_b.append({"image": _bu, "title": q, "source": "bing_images"})
                    except Exception:
                        pass
                    return out_b

                def _fetch_nasa():
                    out_n = []
                    try:
                        import json as _json_n
                        _n_url = f"https://images-api.nasa.gov/search?q={_q_enc}&media_type=image"
                        with urllib.request.urlopen(urllib.request.Request(_n_url, headers=_hdr_web), timeout=5) as _n_resp:
                            _n_data = _json_n.loads(_n_resp.read().decode("utf-8", errors="ignore"))
                        for _ni in (_n_data.get("collection", {}).get("items", []) or [])[:por_consulta]:
                            _links = _ni.get("links") or []
                            _tit_n = ((_ni.get("data") or [{}])[0]).get("title") or q
                            if _links and _links[0].get("href"):
                                out_n.append({"image": _links[0]["href"], "title": _tit_n, "source": "nasa_images"})
                    except Exception:
                        pass
                    return out_n

                def _fetch_flickr():
                    out_f = []
                    try:
                        import json as _json_f
                        _tags_f = urllib.parse.quote(",".join(q.split()[:3]))
                        _f_url = f"https://api.flickr.com/services/feeds/photos_public.gne?tags={_tags_f}&format=json&nojsoncallback=1"
                        with urllib.request.urlopen(urllib.request.Request(_f_url, headers=_hdr_web), timeout=5) as _f_resp:
                            _f_data = _json_f.loads(_f_resp.read().decode("utf-8", errors="ignore"))
                        for _fi in (_f_data.get("items", []) or [])[:por_consulta]:
                            _m_u = (_fi.get("media") or {}).get("m") or ""
                            if _m_u:
                                _m_u = _m_u.replace("_m.jpg", "_b.jpg")
                                out_f.append({"image": _m_u, "title": _fi.get("title") or q, "source": "flickr_public"})
                    except Exception:
                        pass
                    return out_f

                def _fetch_archive():
                    out_a = []
                    try:
                        import json as _json_a
                        _aq = urllib.parse.quote(f"({q}) AND mediatype:image")
                        _a_url = f"https://archive.org/advancedsearch.php?q={_aq}&fl[]=identifier,title&rows={por_consulta}&output=json"
                        with urllib.request.urlopen(urllib.request.Request(_a_url, headers=_hdr_web), timeout=5) as _a_resp:
                            _a_data = _json_a.loads(_a_resp.read().decode("utf-8", errors="ignore"))
                        for _ad in (_a_data.get("response", {}).get("docs", []) or []):
                            _ident = _ad.get("identifier")
                            if _ident:
                                out_a.append({"image": f"https://archive.org/services/img/{_ident}", "title": _ad.get("title") or q, "source": "internet_archive"})
                    except Exception:
                        pass
                    return out_a

                def _fetch_openverse():
                    out_ov = []
                    try:
                        import json as _json_ov
                        _ov_url = f"https://api.openverse.org/v1/images/?q={_q_enc}&page_size={por_consulta}"
                        with urllib.request.urlopen(urllib.request.Request(_ov_url, headers=_hdr_web), timeout=5) as _ov_resp:
                            _ov_data = _json_ov.loads(_ov_resp.read().decode("utf-8", errors="ignore"))
                        for _oi in (_ov_data.get("results") or []):
                            if _oi.get("url"):
                                out_ov.append({
                                    "image": _oi["url"],
                                    "title": _oi.get("title") or q,
                                    "width": _oi.get("width") or 0,
                                    "height": _oi.get("height") or 0,
                                    "source": "openverse",
                                })
                    except Exception:
                        pass
                    return out_ov

                with ThreadPoolExecutor(max_workers=6) as _pool_img:
                    _fut_d = _pool_img.submit(_fetch_ddgs)
                    _fut_b = _pool_img.submit(_fetch_bing)
                    _fut_n = _pool_img.submit(_fetch_nasa)
                    _fut_f = _pool_img.submit(_fetch_flickr)
                    _fut_a = _pool_img.submit(_fetch_archive)
                    _fut_ov = _pool_img.submit(_fetch_openverse)
                    itens = _fut_d.result() + _fut_b.result() + _fut_n.result() + _fut_f.result() + _fut_a.result() + _fut_ov.result()

                # Ranqueamento de relevância semântica: prioriza fotos cujo título/URL contém mais palavras-chave do tema/query
                _kws_rank = [w for w in re.findall(r"[a-zA-ZÀ-ÿ0-9]{3,}", f"{termo_tema} {q}".lower()) if w not in ("diagram", "chart", "infographic", "screenshot", "text", "pdf", "slide", "whiteboard")]
                def _score_candidato(item_c: dict) -> tuple[int, int]:
                    _txt_c = f"{item_c.get('title', '')} {item_c.get('image', '')}".lower()
                    _hits = sum(1 for kw in _kws_rank if kw in _txt_c)
                    _res_px = int(item_c.get("width") or 0) * int(item_c.get("height") or 0)
                    return (_hits, _res_px)
                itens.sort(key=_score_candidato, reverse=True)
                cache_q[q_low] = itens
            for it in itens:
                url = str(it.get("image") or it.get("thumbnail") or "").strip()
                tit = str(it.get("title") or "").strip()
                if not url.startswith("http") or _bloqueada(url, tit):
                    continue
                try:
                    try:
                        from robots import diretor_visual as _DV_MAT_IMG
                    except ImportError:
                        import diretor_visual as _DV_MAT_IMG  # type: ignore
                    _ok_dv_img, _ = _DV_MAT_IMG.filtrar_candidato_por_plano(
                        tit, url=url, query=q, plano_visual=plano_visual, tema=termo_tema or ancora_base, cena_idx=idx_q
                    )
                    if not _ok_dv_img:
                        continue
                except Exception:
                    pass
                if not _imagem_compativel_contexto(f"{tit} {url}", termo_tema or ancora_base, q):
                    continue
                chave = url.split("?")[0]
                if chave in vistos_url:
                    continue
                iw_m = int(it.get("width") or 0)
                ih_m = int(it.get("height") or 0)
                if iw_m > 0 and ih_m > 0:
                    if iw_m < 420 or ih_m < 300:
                        continue
                    ar_m = iw_m / float(max(1, ih_m))
                    if ar_m > 2.75 or ar_m < 0.42:
                        continue
                    qual_m = min(2000, iw_m) + (250 if 1.15 <= ar_m <= 1.95 else 0)
                else:
                    qual_m = 600
                vistos_url.add(chave)
                grupo_q.append(
                    {
                        "url": url,
                        "bloco_idx": idx_q,
                        "query_origem": q,
                        "legenda": f"{q} — {tit}".strip(" —"),
                        "title": (tit or q).strip(),
                        "license": "Editorial",
                        "author": str(it.get("source") or "Web"),
                        "source": url,
                        "origem": "ddgs",
                        "_qual": qual_m,
                    }
                )
            if grupo_q:
                grupo_q.sort(key=lambda x: -int(x.get("_qual") or 0))
                grupos.append(grupo_q)

    # Intercala (round-robin) garantindo 1ª foto de cada bloco (0..N-1) na ordem exata do roteiro
    resultados: list[dict] = []
    max_len = max((len(g) for g in grupos), default=0)
    for pos in range(max_len):
        for g in grupos:
            if pos < len(g):
                resultados.append(g[pos])
                if len(resultados) >= total_desejado * 3:
                    return resultados
    return resultados


def _validar_e_formatar_imagem(arquivo_fonte: Path, destino: Path, item: dict, exigir_paisagem: bool = False) -> dict | None:
    """Valida, converte e salva a imagem baixada em JPEG alta qualidade mantendo todas as regras de segurança."""
    try:
        with Image.open(arquivo_fonte) as im:
            im.load()
            w, h = im.size
            if w < 400 or h < 300:
                arquivo_fonte.unlink(missing_ok=True)
                return None
            ratio = w / float(max(1, h))
            # Em Vídeos Longos 16:9 (exigir_paisagem=True), descarta retratos estreitos, mas resgata quadradas/quase-quadradas em 1920x1080
            if exigir_paisagem and ratio < 0.85:
                arquivo_fonte.unlink(missing_ok=True)
                return None
            # Converte paletas com transparência para RGBA antes de RGB (elimina UserWarning do Pillow)
            if im.mode in ("P", "LA", "RGBA"):
                rgba = im.convert("RGBA")
                fundo = Image.new("RGB", rgba.size, (12, 18, 32))
                fundo.paste(rgba, mask=rgba.split()[3])
                rgb = fundo
            else:
                rgb = im.convert("RGB")
            # Documentos/slides muito claros: descarta apenas se >90% em branco vazio; entre 58% e 90%, trata como "dossiê desclassificado"
            try:
                import numpy as _np_img
                _arr_s = _np_img.asarray(rgb.resize((64, 64), Image.Resampling.BILINEAR))
                _borda = _np_img.concatenate([_arr_s[0, :], _arr_s[-1, :], _arr_s[:, 0], _arr_s[:, -1]], axis=0)
                _branco_borda = float(_np_img.mean(_np_img.all(_borda > 244, axis=1)))
                _branco_tot = float(_np_img.mean(_np_img.all(_arr_s > 244, axis=2)))
                if _branco_tot > 0.90:
                    arquivo_fonte.unlink(missing_ok=True)
                    return None
                if _branco_borda > 0.78 and _branco_tot > 0.58:
                    _arr_doc = _np_img.asarray(rgb, dtype=_np_img.float32)
                    _arr_doc = _arr_doc * _np_img.array([0.92, 0.88, 0.79], dtype=_np_img.float32)
                    _dh, _dw = _arr_doc.shape[:2]
                    _yy, _xx = _np_img.ogrid[:_dh, :_dw]
                    _dist = _np_img.sqrt(((_xx - _dw * 0.5) / max(1.0, _dw * 0.5)) ** 2 + ((_yy - _dh * 0.5) / max(1.0, _dh * 0.5)) ** 2)
                    _vin = _np_img.clip(1.0 - 0.30 * _np_img.maximum(0.0, _dist - 0.45), 0.62, 1.0)[..., None]
                    rgb = Image.fromarray(_np_img.clip(_arr_doc * _vin, 0, 255).astype(_np_img.uint8))
            except Exception:
                pass
            # Escudo visual anti-NSFW / nudez / biquíni antes de aceitar a foto no projeto
            try:
                try:
                    from robots import midia_segura as _MS_IMG
                except ImportError:
                    import midia_segura as _MS_IMG  # type: ignore
                url = item.get("url", "")
                _ref_i = f"{url} {item.get('title', '')} {item.get('legenda', '')} {item.get('query_origem', '')}"
                _ok_seg_i, _ = _MS_IMG.verificar_imagem_segura(rgb, _ref_i)
                if not _ok_seg_i:
                    arquivo_fonte.unlink(missing_ok=True)
                    return None
            except Exception:
                pass
            # Resgata fotos quadradas/quase-quadradas (>=500x500) em canvas 1920x1080 com fundo desfocado/escurecido
            if exigir_paisagem and 0.85 <= ratio < 1.25:
                if w < 500 or h < 500:
                    arquivo_fonte.unlink(missing_ok=True)
                    return None
                _canvas = rgb.resize((1920, 1080), Image.Resampling.BILINEAR).filter(ImageFilter.GaussianBlur(radius=28))
                _canvas = ImageEnhance.Brightness(_canvas).enhance(0.32)
                _escala_fg = min(1680.0 / float(w), 960.0 / float(h))
                _fw = max(1, int(round(w * _escala_fg)))
                _fh = max(1, int(round(h * _escala_fg)))
                _fg = rgb.resize((_fw, _fh), Image.Resampling.LANCZOS)
                _fg = ImageEnhance.Sharpness(_fg).enhance(1.08)
                _px = (1920 - _fw) // 2
                _py = (1080 - _fh) // 2
                _canvas.paste((215, 222, 232), (_px - 3, _py - 3, _px + _fw + 3, _py + _fh + 3))
                _canvas.paste(_fg, (_px, _py))
                rgb = _canvas
            else:
                # Adequação de resolução: upscale nítido (LANCZOS + nitidez leve) se < 1080px, ou redução se > 1920px
                maior = max(w, h)
                if maior < 1080:
                    escala = 1080.0 / float(maior)
                    rgb = rgb.resize((int(w * escala), int(h * escala)), Image.Resampling.LANCZOS)
                    rgb = ImageEnhance.Sharpness(rgb).enhance(1.12)
                elif maior > 1920:
                    escala = 1920.0 / float(maior)
                    rgb = rgb.resize((int(w * escala), int(h * escala)), Image.Resampling.LANCZOS)
            rgb.save(destino, "JPEG", quality=92)
        arquivo_fonte.unlink(missing_ok=True)
        return {**item, "arquivo": destino}
    except Exception:
        arquivo_fonte.unlink(missing_ok=True)
        return None


def _baixar_uma_foto(item: dict, destino: Path, timeout: int = 8, exigir_paisagem: bool = False) -> dict | None:
    """Baixa e valida uma única imagem via Connection Pooling acelerado (arquivo válido PIL >= 400px)."""
    url = item.get("url", "")
    if not url:
        return None
    try:
        session = _obter_http_session()
        resp = session.get(url, timeout=timeout, stream=True)
        if resp.status_code != 200:
            return None
        data = resp.content
        if len(data) < 6000:
            return None
        tmp = destino.with_suffix(".tmp")
        tmp.write_bytes(data)
        return _validar_e_formatar_imagem(tmp, destino, item, exigir_paisagem)
    except Exception:
        try:
            destino.with_suffix(".tmp").unlink(missing_ok=True)
        except Exception:
            pass
        return None


def candidatos_fotos(
    termo: str,
    titulo_wiki: str = "",
    extract: str = "",
    fe=None,
    orientacao: str = "portrait",
    textos: list[str] | None = None,
    consultas_extras: list[str] | None = None,
) -> tuple[list[dict], dict]:
    """Retorna lista enxuta de candidatos do DuckDuckGo Images (ficha vazia — sem Wikidata)."""
    consultas = [termo]
    if consultas_extras:
        consultas.extend(consultas_extras[:5])
    fotos = buscar_imagens_ddgs(consultas, total_desejado=14)
    return fotos, {}


def baixar_fotos(
    fotos: list[dict],
    pasta: Path,
    total: int = 8,
    fe=None,
    termo: str = "",
    vertical: bool = True,
) -> list[dict]:
    """Baixa até `total` fotos em paralelo com deduplicação visual (dHash) e rotação anti-repetição entre vídeos."""
    pasta.mkdir(parents=True, exist_ok=True)
    baixadas: list[dict] = []
    if not fotos:
        return baixadas

    hist_m = _carregar_historico_midias()
    urls_antigas = set(hist_m.get("photo_urls") or [])
    # Prioriza fotos inéditas (não usadas nos últimos vídeos do canal), mantendo antigas apenas como reserva
    fotos_ord = sorted(
        list(fotos),
        key=lambda it: (1 if str(it.get("url") or "").split("?")[0] in urls_antigas else 0),
    )

    candidatos = fotos_ord[: max(total * 3, 24)]
    baixadas_com_idx: list[tuple[int, dict]] = []

    # Otimização Nativa de Alto Desempenho (Go Goroutines Media Fetcher)
    coletor_bin = Path(__file__).resolve().parent / "coletor_midia.exe"
    usou_go = False
    if coletor_bin.is_file():
        try:
            tasks_go = []
            map_itens = {}
            for idx, item in enumerate(candidatos):
                h = hashlib.md5(str(item.get("url", idx)).encode("utf-8")).hexdigest()[:8]
                dest_raw = f"img_{idx:02d}_{h}.raw"
                tasks_go.append({
                    "index": idx,
                    "url": item.get("url", ""),
                    "filename": dest_raw,
                })
                map_itens[idx] = (item, pasta / f"img_{idx:02d}_{h}.jpg", pasta / dest_raw)

            payload_go = {
                "dest_dir": str(pasta),
                "tasks": tasks_go,
                "max_parallel": 12,
                "timeout_sec": 7,
            }
            p_go = subprocess.run(
                [str(coletor_bin), "-"],
                input=json.dumps(payload_go).encode("utf-8"),
                capture_output=True,
                timeout=25,
            )
            if p_go.returncode == 0 and p_go.stdout:
                res_go = json.loads(p_go.stdout.decode("utf-8"))
                for r in res_go.get("results", []):
                    if r.get("success"):
                        idx_r = r.get("index")
                        if idx_r in map_itens:
                            item_orig, dest_final, raw_path = map_itens[idx_r]
                            if raw_path.is_file():
                                # Validação e formatação via processamento de imagem existente
                                item_com_raw = {**item_orig, "url": item_orig.get("url")}
                                res_val = _validar_e_formatar_imagem(raw_path, dest_final, item_com_raw, (not vertical))
                                if res_val is not None:
                                    baixadas_com_idx.append((idx_r, res_val))
                                    if len(baixadas_com_idx) >= total + 4:
                                        break
                usou_go = len(baixadas_com_idx) >= total
        except Exception:
            usou_go = False

    # Fallback transparente para Python ThreadPool se Go falhar ou não atingir o total desejado
    if not usou_go and len(baixadas_com_idx) < total:
        baixadas_com_idx.clear()
        max_workers_dl = max(1, min(6, int(os.environ.get("VM_MEDIA_WORKERS", "3") or "3")))
        with ThreadPoolExecutor(max_workers=max_workers_dl) as pool:
            futuros = {}
            for idx, item in enumerate(candidatos):
                h = hashlib.md5(str(item.get("url", idx)).encode("utf-8")).hexdigest()[:8]
                dest = pasta / f"img_{idx:02d}_{h}.jpg"
                futuros[pool.submit(_baixar_uma_foto, item, dest, 8, (not vertical))] = idx
            for fut in as_completed(futuros):
                try:
                    res = fut.result()
                except Exception:
                    res = None
                if res is not None:
                    baixadas_com_idx.append((futuros[fut], res))
                    if len(baixadas_com_idx) >= total + 4:
                        for fut_rest in futuros:
                            fut_rest.cancel()
                        break

    # Preserva estritamente a ordem original das cenas/consultas e remove duplicatas visuais (dHash)
    baixadas_com_idx.sort(key=lambda par: par[0])
    hashes_f: list[int] = []
    try:
        try:
            from robots import midia_segura as _MS_DH
        except ImportError:
            import midia_segura as _MS_DH  # type: ignore
        import cv2 as _cv2_dh
        for _, r in baixadas_com_idx:
            if len(baixadas) >= total:
                break
            with _CV2_MEDIA_LOCK:
                im_bgr_d = _cv2_dh.imread(str(r["arquivo"]))
                dh_val = _MS_DH.dhash_frame_bgr(im_bgr_d) if im_bgr_d is not None else 0
            if dh_val and any(_MS_DH.hamming_dhash(dh_val, prev_h) <= 6 for prev_h in hashes_f):
                continue
            if dh_val:
                hashes_f.append(dh_val)
            baixadas.append(r)
    except Exception:
        baixadas = [r for _, r in baixadas_com_idx[:total]]

    _salvar_historico_midias(novas_urls=[str(b.get("url") or "").split("?")[0] for b in baixadas if b.get("url")])

    # Remove arquivos extras que eventualmente terminaram depois do limite
    mantidos = {b["arquivo"] for b in baixadas}
    for arq in pasta.glob("img_*.jpg"):
        if arq not in mantidos:
            arq.unlink(missing_ok=True)
    return baixadas


_RE_LIXO_VIDEO_UNIVERSAL = re.compile(
    r"\b(reaction|reacts|podcast|unboxing|facecam|live\s*stream|tier\s*list|rant|my\s+opinion|"
    r"talking\s+head|vlog|parody|fan\s*made|concept\s+trailer|unreal\s+engine\s+5|clickbait|"
    r"giveaway|minecraft|roblox|fortnite|amv|edit\s+status|shorts\s+compilation|"
    r"cocomelon|peppa\s*pig|baby\s*shark|nursery\s+rhyme|bedtime\s+story|lullaby|"
    r"kids\s+cartoon|school'?s\s+out|music\s+video|official\s+audio|lyrics\s+video)\b",
    re.IGNORECASE,
)
_RE_ESCRITA_NAO_LATINA = re.compile(r"[\u4e00-\u9fff\u3040-\u30ff\uac00-\ud7af\u0600-\u06ff\u0400-\u04ff]")
_RE_QUALIDADE_VIDEO_PRO = re.compile(
    r"\b(official\s+trailer|gameplay|no\s+commentary|4k|60fps|walkthrough|official\s+clip|"
    r"documentary|footage|showcase|demonstration|breakdown|behind\s+the\s+scenes|scene|teaser)\b",
    re.IGNORECASE,
)


def _eh_video_fiel_ao_tema_e_qualidade(termo: str, titulo: str, url: str = "", consulta: str = "") -> tuple[bool, int]:
    """
    Filtro universal de fidelidade estrita ao tema/versão + qualidade visual:
      - Bloqueia lixo (react, podcast, facecam, fan-made, mods falsos, desenhos infantis e títulos não-latinos).
      - Exige aderência léxica real entre o título do vídeo e o tema/consulta (evita clipes desconexos).
      - Se o tema cita uma versão específica (ex.: 'GTA 6', 'Homem-Aranha 3', 'iPhone 17', 'PS5'),
        bloqueia vídeos que sejam claramente de outra versão (ex.: 'GTA 5', 'Homem-Aranha 2', 'iPhone 15').
      - Pontua alto vídeos reais que agregam (gameplay, trailer oficial, 4K, no commentary, documentário).
    """
    t_raw = str(titulo or "")
    t_low = t_raw.lower()
    if not t_low or _RE_LIXO_VIDEO_UNIVERSAL.search(t_low):
        return False, -100
    try:
        try:
            from robots import midia_segura as _MS_VF
        except ImportError:
            import midia_segura as _MS_VF  # type: ignore
        if _MS_VF.eh_texto_nsfw(f"{t_raw} {url or ''}")[0]:
            return False, -120
    except Exception:
        pass
    if _RE_ESCRITA_NAO_LATINA.search(t_raw) and not _RE_ESCRITA_NAO_LATINA.search(f"{termo or ''} {consulta or ''}"):
        return False, -90

    # Exige ao menos 1 token de conteúdo em comum entre o título do vídeo e o tema/consulta
    _stop_v = {
        "the", "and", "for", "with", "from", "into", "about", "that", "this", "what", "how", "why",
        "official", "footage", "b-roll", "broll", "video", "clip", "trailer", "documentary", "full",
        "sobre", "como", "para", "com", "dos", "das", "nos", "nas", "uma", "que", "por", "mais",
        "der", "die", "das", "und", "mit", "von", "aus", "den", "dem", "des", "ein", "eine",
    }
    _norm_ctx = unicodedata.normalize("NFKD", f"{termo or ''} {consulta or ''}").encode("ascii", "ignore").decode("ascii").lower()
    _norm_tit = unicodedata.normalize("NFKD", t_raw).encode("ascii", "ignore").decode("ascii").lower()
    _toks_alvo = [w for w in re.findall(r"[a-z0-9]{3,}", _norm_ctx) if w not in _stop_v]
    _toks_tit = set(re.findall(r"[a-z0-9]{3,}", _norm_tit))
    _hits = sum(1 for w in set(_toks_alvo) if w in _toks_tit or any(w in tw or tw in w for tw in _toks_tit if len(tw) >= 4 and len(w) >= 4))
    if _toks_alvo and _hits == 0:
        return False, -60

    # Trava universal de versão numérica da entidade principal (ex.: Homem-Aranha 3 vs 2, GTA 6 vs 5, iPhone 17 vs 16)
    m_ver = re.search(r"([a-zA-ZÀ-ÿ][a-zA-ZÀ-ÿ\-]{2,}(?:\s+[a-zA-ZÀ-ÿ\-]{2,})?)\s+(\d{1,2})\b", str(termo or ""))
    if m_ver:
        ent_base = m_ver.group(1).strip().lower()
        ver_alvo = m_ver.group(2).strip()
        if ent_base not in {"parte", "part", "teil", "top", "ano", "anos", "dia", "dias", "em"}:
            # Se o título mencionar a mesma entidade com OUTRO número e NÃO mencionar a versão alvo, bloqueia!
            outras = re.findall(rf"\b{re.escape(ent_base)}\s+(\d{{1,2}})\b", t_low)
            if outras and (ver_alvo not in outras):
                return False, -50

    score = 10 + min(15, _hits * 5)
    if _RE_QUALIDADE_VIDEO_PRO.search(t_low):
        score += 18
    if "4k" in t_low or "hd" in t_low or "1080p" in t_low:
        score += 6
    if "no commentary" in t_low or "official" in t_low:
        score += 8
    return True, score


def coletar_clipes_leves(
    termo: str,
    pasta: Path,
    ffmpeg: str = "",
    n_clipes: int = 3,
    timeout_seg: int = 8,
    max_bytes: int = 18 * 1024 * 1024,
    consultas_extras: list[str] | None = None,
    textos: list[str] | None = None,
    plano_visual: dict | None = None,
) -> list[dict]:
    """
    Coleta inteligente de clipes de vídeo reais (trailers, gameplay, B-roll do assunto exato falado na cena)
    em até Full HD 1080p (Lanczos, 30fps, CRF 20):
    1. Primário: `yt_dlp` + corte direto via FFmpeg HTTP Range (extrai 7.5s em 1080p do trailer/gameplay/assunto real em ~3s sem baixar o arquivo inteiro!).
    2. Secundário: Internet Archive + Wikimedia Commons.
    Cada clipe é etiquetado com `bloco_idx` e `legenda` para entrar no momento exato em que o narrador fala daquele assunto.
    """
    if n_clipes <= 0:
        return []
    if not ffmpeg:
        try:
            import imageio_ffmpeg
            ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            try:
                from robots.free_engine import get_ffmpeg_exe as _get_ff
                ffmpeg = _get_ff()
            except Exception:
                return []
    if not ffmpeg:
        return []

    pasta.mkdir(parents=True, exist_ok=True)
    clipes: list[dict] = []
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    ancora = _extrair_ancora_principal(termo)
    eh_gta6 = bool(re.search(r"\b(gta\s*6|gta\s*vi)\b", f"{termo} {ancora}".lower()))
    _marca_raiz = next((w.lower() for w in re.findall(r"[a-zA-Z]{3,}", termo) if w.lower() not in {"sobre", "como", "para", "ia", "ai", "npc", "npcs"}), "")
    _versoes_termo = re.findall(r"\b\d{1,4}\b", termo)

    # Monta fila estratégica de (bloco_idx, query_video, offset_s) casada com os momentos de ação/visual do roteiro
    alvos_video: list[tuple[int, str, int]] = []
    txts_l = [str(t or "") for t in (textos or [])]
    vqs_l = [str(q or "") for q in (consultas_extras or [])]

    _re_acao_vid = re.compile(
        r"\b(simula|corre|mostra|lan[çc]a|voa|dirige|ataca|acelera|revela|funciona|acontece|"
        r"treina|joga|explora|constru|rob[ôo]|foguete|est[áa]dio|trailer|gameplay|demo|"
        r"runs|trains|moves|shows|launches|flies|drives|reveals|works|builds|simulates|"
        r"zeigt|beweist|f[äa]hrt|fliegt|startet|enth[üu]llt|entdeckt|bewegt)\b",
        re.I,
    )
    cands_v_ord: list[tuple[int, int, str, int]] = []
    for bi_v, q_v in enumerate(vqs_l):
        if bi_v == len(vqs_l) - 1 and len(vqs_l) > 2:
            continue  # evita colocar clipe B-roll no último bloco de CTA final
        cq_v = _limpar_consulta(q_v)
        if len(cq_v) >= 4:
            txt_b_v = txts_l[bi_v] if bi_v < len(txts_l) else ""
            prio_v = (100 if bi_v == 0 else 0) + (35 if _re_acao_vid.search(txt_b_v) else 0) - bi_v
            off_s = 10 + (bi_v % 3) * 14
            cands_v_ord.append((prio_v, bi_v, f"{cq_v} official footage B-roll", off_s))
    cands_v_ord.sort(key=lambda item: -item[0])
    for _, bi_v, q_full_v, off_s in cands_v_ord:
        alvos_video.append((bi_v, q_full_v, off_s))
    if not alvos_video:
        alvos_video.append((0, f"{ancora} official trailer footage", 12))
        alvos_video.append((1, f"{ancora} official footage", 30))

    vistos_corte: set[tuple[str, int]] = set()
    usos_por_vid_id: dict[str, int] = {}
    rejeitados_vid_id: set[str] = set()
    falhas_por_vid_id: dict[str, int] = {}
    clip_hashes_locais: list[int] = []
    hist_mid = _carregar_historico_midias()
    hist_vids = set(hist_mid.get("video_ids") or [])
    hist_hashes = list(hist_mid.get("clip_dhashes") or [])
    idx_global = 0
    _stream_cache: dict[str, list[tuple[str, str, str, int, int]]] = {}
    try:
        try:
            from robots import midia_segura as _MS_CL
        except ImportError:
            import midia_segura as _MS_CL  # type: ignore
    except Exception:
        _MS_CL = None

    def _ajustar_ss_seguro(vid_id_s: str, vid_title_s: str, ss_raw: int, vid_dur_s: int, ja_usos_vid: int) -> int:
        ss_ok = min(max(4, int(ss_raw)), max(4, int(vid_dur_s) - 10))
        if ja_usos_vid > 0:
            ss_ok = min(max(6, ss_ok + 28 * ja_usos_vid), max(6, int(vid_dur_s) - 10))
        # Bloqueia explicitamente a janela sugestiva 20s..52s do Trailer 1 de GTA 6 (praia/biquíni/boate/twerk)
        if eh_gta6 and (vid_id_s == "QdBZY2fkU-0" or re.search(r"trailer\s*1\b", vid_title_s or "", re.I)):
            if 18 <= ss_ok <= 53:
                ss_ok = 56 if (vid_dur_s >= 66 and (vid_id_s, 56) not in vistos_corte) else 6
        return ss_ok

    # 1. CAMINHO PRIMÁRIO: yt_dlp + FFmpeg HTTP Range Slicing (1080p Lanczos CRF 20, vídeos distintos + filtro anti-NSFW 7 quadros)
    try:
        import yt_dlp  # type: ignore

        class _SilentYdlLogger:
            def debug(self, msg: str) -> None:
                pass
            def warning(self, msg: str) -> None:
                pass
            def error(self, msg: str) -> None:
                pass

        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "ignoreerrors": True,
            "logger": _SilentYdlLogger(),
            "format": "bestvideo[height<=1080][ext=mp4]/best[height<=1080][ext=mp4]/best[height<=1080]",
            "noplaylist": True,
            "socket_timeout": 5,
            "extract_flat": False,
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            # PRÉ-CARREGAMENTO PARALELO DE STREAMS: resolve todas as queries únicas em lote paralelo
            queries_unicas: list[str] = []
            for _, q_yt, _ in alvos_video:
                q_cand = [q_yt]
                for qc in q_cand:
                    if qc and qc.lower() not in _stream_cache and qc.lower() not in [x.lower() for x in queries_unicas]:
                        queries_unicas.append(qc)

            def _resolver_stream_query(q_target: str) -> tuple[str, list[tuple[str, str, str, int, int]]]:
                lista_res: list[tuple[str, str, str, int, int]] = []
                try:
                    with yt_dlp.YoutubeDL(ydl_opts) as ydl_worker:
                        info_w = ydl_worker.extract_info(f"ytsearch3:{q_target}", download=False)
                        for ent_w in (info_w.get("entries") or []):
                            if not ent_w:
                                continue
                            t_ent_w = str(ent_w.get("title") or "")
                            d_ent_w = int(ent_w.get("duration") or 0)
                            if d_ent_w < 18 or d_ent_w > 1800:
                                continue
                            wp_w = str(ent_w.get("webpage_url") or "")
                            ok_w, sc_w = _eh_video_fiel_ao_tema_e_qualidade(termo, t_ent_w, wp_w, consulta=q_target)
                            if not ok_w:
                                continue
                            try:
                                try:
                                    from robots import diretor_visual as _DV_CL_W
                                except ImportError:
                                    import diretor_visual as _DV_CL_W  # type: ignore
                                _ok_dv_w, _mot_dv_w = _DV_CL_W.filtrar_candidato_por_plano(
                                    t_ent_w, url=wp_w, query=q_target, plano_visual=plano_visual, tema=termo
                                )
                                if not _ok_dv_w:
                                    continue
                            except Exception:
                                pass
                            u_w = str(ent_w.get("url") or "").strip()
                            if u_w.startswith("http"):
                                lista_res.append((str(ent_w.get("id") or u_w[:32]), u_w, t_ent_w, d_ent_w, sc_w))
                except Exception:
                    pass
                return q_target.lower(), lista_res

            if queries_unicas:
                with ThreadPoolExecutor(max_workers=min(6, len(queries_unicas))) as pool_st:
                    for q_k, res_l in pool_st.map(_resolver_stream_query, queries_unicas):
                        _stream_cache[q_k] = res_l

            # 2 passadas: passada 1 exige vídeos 100% inéditos (máx 1 corte por vídeo); passada 2 só completa se faltar
            for max_por_vid in (1, 2):
                if len(clipes) >= n_clipes:
                    break
                for b_idx_v, q_yt, ss_target in alvos_video:
                    if len(clipes) >= n_clipes:
                        break
                    q_limpa = re.sub(r"\bofficial footage B-roll\b", "", q_yt, flags=re.I).strip()
                    queries_tentar = [q_yt]
                    if q_limpa and q_limpa.lower() != q_yt.lower():
                        queries_tentar.append(f"{q_limpa} {ancora}".strip())
                    if ancora and ancora.lower() not in q_yt.lower():
                        queries_tentar.append(f"{ancora} documentary footage".strip())

                    candidatos_stream: list[tuple[str, str, str, int, int]] = []
                    for q_try in queries_tentar:
                        q_key = q_try.lower()
                        if q_key in _stream_cache:
                            candidatos_stream.extend(_stream_cache[q_key])
                            if candidatos_stream:
                                break
                            continue
                        lista_q_st: list[tuple[str, str, str, int, int]] = []
                        try:
                            info = ydl.extract_info(f"ytsearch3:{q_try}", download=False)
                            for ent in (info.get("entries") or []):
                                if not ent:
                                    continue
                                t_ent = str(ent.get("title") or "")
                                t_low = t_ent.lower()
                                d_ent = int(ent.get("duration") or 0)
                                if d_ent < 18 or d_ent > 1800:
                                    continue
                                wp_url = str(ent.get("webpage_url") or "")
                                ok_vid, sc_vid = _eh_video_fiel_ao_tema_e_qualidade(termo, t_ent, wp_url, consulta=q_try)
                                if not ok_vid:
                                    continue
                                try:
                                    try:
                                        from robots import diretor_visual as _DV_CL_Y
                                    except ImportError:
                                        import diretor_visual as _DV_CL_Y  # type: ignore
                                    _ok_dv_y, _mot_dv_y = _DV_CL_Y.filtrar_candidato_por_plano(
                                        t_ent, url=wp_url, query=q_try, plano_visual=plano_visual, tema=termo, cena_idx=b_idx_v
                                    )
                                    if not _ok_dv_y:
                                        print(f"> [diretor-visual] 🛡️ Clipe bloqueado ({_mot_dv_y}): {t_ent[:50]}", flush=True)
                                        continue
                                except Exception:
                                    pass
                                if eh_gta6 and "playstation" not in q_key and re.search(r"\b(gta\s*5|gta\s*v\b|san\s+andreas|gta\s*4)\b", t_low):
                                    continue
                                u_ent = str(ent.get("url") or "").strip()
                                if u_ent.startswith("http"):
                                    item_st = (str(ent.get("id") or u_ent[:32]), u_ent, t_ent, d_ent, sc_vid)
                                    lista_q_st.append(item_st)
                        except Exception:
                            pass
                        _stream_cache[q_key] = lista_q_st
                        if lista_q_st:
                            candidatos_stream.extend(lista_q_st)
                            break

                    if not candidatos_stream:
                        continue

                    # Ordena priorizando vídeos 100% inéditos neste Short E não usados nos últimos Shorts do canal!
                    candidatos_stream.sort(
                        key=lambda it: (
                            usos_por_vid_id.get(it[0], 0),
                            1 if (it[0] in hist_vids) else 0,
                            -(it[4] if len(it) > 4 else 0),
                        )
                    )

                    for _it_st in candidatos_stream:
                        vid_id, stream_url, vid_title, vid_dur = _it_st[0], _it_st[1], _it_st[2], _it_st[3]
                        if vid_id in rejeitados_vid_id:
                            continue
                        ja_usos_v = usos_por_vid_id.get(vid_id, 0)
                        if ja_usos_v >= max_por_vid:
                            continue
                        ss_use = _ajustar_ss_seguro(vid_id, vid_title, ss_target, vid_dur, ja_usos_v)
                        if (vid_id, ss_use) in vistos_corte or any(abs(ss_use - prev_ss) < 18 for prev_id, prev_ss in vistos_corte if prev_id == vid_id):
                            ss_use = _ajustar_ss_seguro(vid_id, vid_title, ss_use + 24, vid_dur, 0)
                        if (vid_id, ss_use) in vistos_corte or any(abs(ss_use - prev_ss) < 14 for prev_id, prev_ss in vistos_corte if prev_id == vid_id):
                            continue

                        final = pasta / f"clipe_{idx_global:02d}.mp4"
                        idx_global += 1
                        try:
                            from robots import hw_accel as _HWA_MAT
                            _enc_mat_yt = _HWA_MAT.args_encoder_rapido(ffmpeg, qualidade=20)
                        except Exception:
                            _enc_mat_yt = ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "20", "-pix_fmt", "yuv420p"]
                        cmd_yt = [
                            ffmpeg, "-y",
                            "-ss", str(ss_use),
                            "-i", stream_url,
                            "-t", "7.5",
                            "-an",
                            "-vf", "scale='trunc(min(1920,iw)/2)*2':-2:flags=lanczos,fps=30",
                            *_enc_mat_yt,
                            str(final),
                        ]
                        try:
                            subprocess.run(cmd_yt, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags, timeout=22)
                            if not (final.exists() and final.stat().st_size > 35_000) and "h264_qsv" in _enc_mat_yt:
                                cmd_yt_cpu = [
                                    ffmpeg, "-y", "-ss", str(ss_use), "-i", stream_url, "-t", "7.5", "-an",
                                    "-vf", "scale='trunc(min(1920,iw)/2)*2':-2:flags=lanczos,fps=30",
                                    "-c:v", "libx264", "-preset", "ultrafast", "-crf", "20", "-pix_fmt", "yuv420p",
                                    str(final),
                                ]
                                subprocess.run(cmd_yt_cpu, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags, timeout=22)
                            if not (final.exists() and final.stat().st_size > 35_000):
                                final.unlink(missing_ok=True)
                                falhas_por_vid_id[vid_id] = falhas_por_vid_id.get(vid_id, 0) + 1
                                if falhas_por_vid_id[vid_id] >= 2:
                                    rejeitados_vid_id.add(vid_id)
                                continue
                            # Escudo anti-NSFW multi-quadro (7 amostras ao longo do clipe) + deduplicação visual (dHash) + fluidez com resgate
                            if _MS_CL is not None:
                                ok_fl_cl, max_frz_c, _ = _MS_CL.validar_fluidez_clipe(final, max_congelado_s=1.10)
                                if not ok_fl_cl and hasattr(_MS_CL, "recortar_trecho_fluido_clipe"):
                                    _p_fl, _info_fl = _MS_CL.recortar_trecho_fluido_clipe(
                                        final, saida_path=final, max_congelado_s=1.10, duracao_min=2.2
                                    )
                                    if _p_fl is not None and _p_fl.exists() and _p_fl.stat().st_size > 35_000:
                                        ok_fl_cl = True
                                        print(
                                            f"> [materiais] ✂️ Auto-corte fluido recuperou trecho em movimento "
                                            f"({_info_fl.get('inicio')}s–{_info_fl.get('fim')}s / {_info_fl.get('duracao')}s): {vid_title[:45]}",
                                            flush=True,
                                        )
                                if not ok_fl_cl:
                                    final.unlink(missing_ok=True)
                                    falhas_por_vid_id[vid_id] = falhas_por_vid_id.get(vid_id, 0) + 1
                                    if falhas_por_vid_id[vid_id] >= 2:
                                        rejeitados_vid_id.add(vid_id)
                                    print(f"> [materiais] ⚠️ Descartado clipe sem trecho fluido suficiente ({max_frz_c} frames congelados): {vid_title[:45]}", flush=True)
                                    continue
                                ok_cl_seg, info_cl_seg = _MS_CL.verificar_clipe_seguro(
                                    final, titulo=vid_title, url=f"https://www.youtube.com/watch?v={vid_id}",
                                    modo_estrito=eh_gta6, n_amostras=7,
                                )
                                if not ok_cl_seg:
                                    _mot_cl = str(info_cl_seg.get("motivo") or "")
                                    _cut_ok = False
                                    if (
                                        hasattr(_MS_CL, "recortar_clipe_seguro")
                                        and _mot_cl not in ("arquivo_invalido", "erro_leitura_video", "video_sem_quadros")
                                        and not _mot_cl.startswith("termo_bloqueado:")
                                    ):
                                        _p_cut, _info_cut = _MS_CL.recortar_clipe_seguro(
                                            final,
                                            saida_path=final,
                                            titulo=vid_title,
                                            url=f"https://www.youtube.com/watch?v={vid_id}",
                                            modo_estrito=eh_gta6,
                                            duracao_min=2.0,
                                        )
                                        if _p_cut is not None and _p_cut.exists() and _p_cut.stat().st_size > 35_000:
                                            _cut_ok = True
                                            print(
                                                f"> [materiais] ✂️ Auto-corte seguro recuperou trecho limpo "
                                                f"({_info_cut.get('inicio')}s–{_info_cut.get('fim')}s / {_info_cut.get('duracao')}s): {vid_title[:48]}",
                                                flush=True,
                                            )
                                    if (
                                        not _cut_ok
                                        and hasattr(_MS_CL, "sanitizar_clipe_com_blur_localizado")
                                        and _mot_cl not in ("arquivo_invalido", "erro_leitura_video", "video_sem_quadros")
                                        and not _mot_cl.startswith("termo_bloqueado:")
                                    ):
                                        _p_blur, _info_blur = _MS_CL.sanitizar_clipe_com_blur_localizado(
                                            final,
                                            saida_path=final,
                                            titulo=vid_title,
                                            url=f"https://www.youtube.com/watch?v={vid_id}",
                                            modo_estrito=eh_gta6,
                                        )
                                        if _p_blur is not None and _p_blur.exists() and _p_blur.stat().st_size > 35_000:
                                            _cut_ok = True
                                            print(
                                                f"> [materiais] 🔍 Blur localizado aplicado em {_info_blur.get('frames_borrados', 0)} frames: {vid_title[:48]}",
                                                flush=True,
                                            )
                                    if not _cut_ok:
                                        print(f"> [materiais] 🛡️ Clipe bloqueado pelo filtro de segurança ({_mot_cl}): {vid_title[:48]}", flush=True)
                                        rejeitados_vid_id.add(vid_id)
                                        final.unlink(missing_ok=True)
                                        continue
                                dh_cl = _MS_CL.dhash_clipe(final)
                                if dh_cl and (
                                    any(_MS_CL.hamming_dhash(dh_cl, h_loc) <= 8 for h_loc in clip_hashes_locais)
                                    or (max_por_vid == 1 and any(_MS_CL.hamming_dhash(dh_cl, h_old) <= 7 for h_old in hist_hashes))
                                ):
                                    final.unlink(missing_ok=True)
                                    continue
                                if dh_cl:
                                    clip_hashes_locais.append(dh_cl)
                            vistos_corte.add((vid_id, ss_use))
                            usos_por_vid_id[vid_id] = ja_usos_v + 1
                            clipes.append({
                                "arquivo": final,
                                "bloco_idx": b_idx_v,
                                "vid_id": vid_id,
                                "query_origem": q_yt,
                                "url": f"https://www.youtube.com/watch?v={vid_id}" if vid_id else q_yt,
                                "title": f"{q_yt} — {vid_title}",
                                "legenda": f"{q_yt} — {vid_title}",
                                "author": "Official Trailer / B-Roll",
                                "license": "Editorial Commentary / Fair Use B-Roll",
                                "source": f"https://www.youtube.com/watch?v={vid_id}" if vid_id else "",
                                "has_audio": False,
                                "audio_mudo": True,
                            })
                            break
                        except Exception:
                            final.unlink(missing_ok=True)
                            falhas_por_vid_id[vid_id] = falhas_por_vid_id.get(vid_id, 0) + 1
                            if falhas_por_vid_id[vid_id] >= 2:
                                rejeitados_vid_id.add(vid_id)
                            continue
    except Exception:
        pass

    if clipes:
        _salvar_historico_midias(
            novos_vids=[str(c.get("vid_id") or "") for c in clipes if c.get("vid_id")],
            novos_hashes=clip_hashes_locais,
        )

    def _salvar_meta_clipes() -> list[dict]:
        try:
            if clipes:
                _meta_out = {
                    Path(c["arquivo"]).name: {
                        "title": str(c.get("title") or ""),
                        "query_origem": str(c.get("query_origem") or ""),
                        "bloco_idx": int(c.get("bloco_idx", -1)),
                    }
                    for c in clipes if c.get("arquivo")
                }
                (pasta / "clipes_meta.json").write_text(json.dumps(_meta_out, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass
        return clipes

    if len(clipes) >= n_clipes:
        return _salvar_meta_clipes()

    tentativas: list[str] = []
    # Fallback: Internet Archive + Wikimedia Commons caso yt_dlp não alcance a meta
    for raw_q in list(consultas_extras or []) + [termo]:
        cq = _limpar_consulta(raw_q)
        palavras_q = [p for p in cq.split() if p.lower() not in {"diagram", "documentation", "patent", "screenshot", "chart", "infographic"}]
        curta = " ".join(palavras_q[:3]) if len(palavras_q) >= 2 else cq
        if len(curta) >= 3 and curta.lower() not in [t.lower() for t in tentativas]:
            tentativas.append(curta)
        if len(tentativas) >= 8:
            break
    if not tentativas:
        return _salvar_meta_clipes()

    vistos_id: set[str] = set()
    max_bytes_eff = max(int(max_bytes), 45_000_000)

    for q in tentativas:
        if len(clipes) >= n_clipes:
            break
        try:
            url_busca = (
                "https://archive.org/advancedsearch.php?q="
                + urllib.parse.quote(f"({q}) AND mediatype:movies")
                + "&fl[]=identifier,title&rows=12&output=json"
            )
            req = urllib.request.Request(url_busca, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout_seg) as resp:
                docs = (json.loads(resp.read().decode("utf-8", errors="replace")).get("response") or {}).get("docs") or []
        except Exception:
            continue

        for doc in docs:
            if len(clipes) >= n_clipes:
                break
            ident = str(doc.get("identifier") or "").strip()
            doc_title = str(doc.get("title") or "").lower()
            # Só exige número de versão idêntico se o título do vídeo citar a mesma marca E trouxer outro número concorrente (ex: evita GTA 5 em vídeo de GTA 6)
            if _versoes_termo and _marca_raiz and _marca_raiz in doc_title:
                _nums_doc = re.findall(r"\b\d{1,4}\b", doc_title)
                if _nums_doc and not any(v in _nums_doc for v in _versoes_termo):
                    continue
            if not ident or ident in vistos_id:
                continue
            vistos_id.add(ident)
            try:
                meta_url = f"https://archive.org/metadata/{urllib.parse.quote(ident)}/files"
                req_m = urllib.request.Request(meta_url, headers={"User-Agent": UA})
                with urllib.request.urlopen(req_m, timeout=timeout_seg) as rm:
                    files = json.loads(rm.read().decode("utf-8", errors="replace")).get("result") or []
                mp4_cands = [
                    f for f in files
                    if str(f.get("name", "")).lower().endswith(".mp4")
                    and 150_000 <= int(f.get("size") or 0) <= max_bytes_eff
                ]
                mp4_item = max(mp4_cands, key=lambda f: int(f.get("size") or 0), default=None)
                if not mp4_item:
                    continue
                dl_url = f"https://archive.org/download/{urllib.parse.quote(ident)}/{urllib.parse.quote(mp4_item['name'])}"
                bruto = pasta / f"bruto_{idx_global}.mp4"
                final = pasta / f"clipe_{idx_global:02d}.mp4"
                idx_global += 1
                req_v = urllib.request.Request(dl_url, headers={"User-Agent": UA})
                with urllib.request.urlopen(req_v, timeout=timeout_seg) as rv:
                    data = rv.read(max_bytes_eff + 1)
                if len(data) > max_bytes_eff or len(data) < 50_000:
                    continue
                bruto.write_bytes(data)
                # Converte/adapta na melhor resolução (até Full HD 1920px com Lanczos, 30fps e alta nitidez via GPU QSV)
                try:
                    from robots import hw_accel as _HWA_MAT2
                    _enc_mat_ia = _HWA_MAT2.args_encoder_rapido(ffmpeg, qualidade=20)
                except Exception:
                    _enc_mat_ia = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p"]
                cmd = [
                    ffmpeg, "-y", "-i", str(bruto), "-t", "8", "-an",
                    "-vf", "scale='trunc(min(1920,iw)/2)*2':-2:flags=lanczos,fps=30",
                    *_enc_mat_ia,
                    str(final),
                ]
                subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags, timeout=20)
                if not (final.exists() and final.stat().st_size > 20_000) and "h264_qsv" in _enc_mat_ia:
                    cmd_cpu = [
                        ffmpeg, "-y", "-i", str(bruto), "-t", "8", "-an",
                        "-vf", "scale='trunc(min(1920,iw)/2)*2':-2:flags=lanczos,fps=30",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                        str(final),
                    ]
                    subprocess.run(cmd_cpu, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags, timeout=20)
                bruto.unlink(missing_ok=True)
                if final.exists() and final.stat().st_size > 20_000:
                    clipes.append({
                        "arquivo": final,
                        "url": dl_url,
                        "title": str(doc.get("title") or q),
                        "legenda": str(doc.get("title") or q),
                        "author": "Internet Archive",
                        "license": "Public Domain / Open",
                        "source": dl_url,
                        "has_audio": False,
                        "audio_mudo": True,
                    })
            except Exception:
                continue

    # (Removido em 2026-12-05: fallback via free_engine.fetch_video_clips_for_term —
    # a função não existe; o bloco era morto, protegido por hasattr sempre False.)
    try:
        if clipes:
            _meta_out = {
                Path(c["arquivo"]).name: {
                    "title": str(c.get("title") or ""),
                    "query_origem": str(c.get("query_origem") or ""),
                    "bloco_idx": int(c.get("bloco_idx", -1)),
                }
                for c in clipes if c.get("arquivo")
            }
            (pasta / "clipes_meta.json").write_text(json.dumps(_meta_out, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass
    return clipes


_RE_TEMA_VIDEO_FORTE = re.compile(
    r"\b(gta|grand theft auto|vice city|rockstar|gameplay|trailer|jogo|jogos|game|games|gaming|"
    r"playstation|ps5|xbox|nintendo|cyberpunk|unreal|foguete|spacex|lan[çc]amento|rob[ôo]|drone|"
    r"corrida|f[óo]rmula\s*1|f1|futebol|esporte|filme|s[eé]rie)\b",
    re.I,
)


def planejar_mix_proporcional(total_cenas: int, termo: str = "") -> dict[str, int]:
    """Calcula o mix visual adaptativo por tema e tamanho do vídeo:
      - Canal isolado Dossiês GTA 6 (`dossies-gta-6`):
        70% Vídeos reais de GTA 6 (Trailers, Gameplay, X/Twitter) + 20% Imagens GTA 6 + 10% Cards/Provas sociais.
      - Temas de ação/games/trailers/movimento (ex.: GTA 6, gameplay, foguetes):
        prioriza ~45% Vídeos Reais 1080p + ~50% Fotos Reais + ~5% Estratégicos/Cards.
      - Demais temas (história, análise tech, finanças):
        mantém 70% Fotos Reais + 20% Vídeos Reais + 5% Estratégicos + 5% Cards.
    """
    n = max(6, int(total_cenas or 12))
    video_forte = bool(termo and _RE_TEMA_VIDEO_FORTE.search(str(termo)))
    if video_forte:
        fotos = max(5, min(32, int(round(n * 0.50))))
        clipes = max(5, min(14, int(round(n * 0.45))))
    else:
        fotos = max(6, min(42, int(round(n * 0.70))))
        clipes = max(3, min(12, int(round(n * 0.20))))
    estrategicos = max(1, min(3, int(round(n * 0.05))))
    cards = max(1, min(2, int(round(n * 0.05))))
    return {
        "total_cenas": n,
        "fotos": fotos,
        "clipes": clipes,
        "estrategicos": estrategicos,
        "sociais_por_rede": 0,
        "cards": cards,
        "video_forte": video_forte,
    }


def gerar_fundos_procedurais(
    pasta: Path,
    n: int,
    termo: str = "",
    canal_id: str = "",
    semente: str = "",
) -> list[dict]:
    """Gera fundos procedurais VARIADOS (PIL, 1080x1920) — 1 por bloco.

    Cada fundo tem matiz própria (rotação por ângulo dourado a partir do hash do
    tema), gradiente vertical distinto, formas geométricas suaves e grão — para
    que nenhum bloco repita o mesmo visual quando a coleta real volta curta.
    É o que impede o 'card único': sem material real suficiente, o vídeo usa
    estes fundos distintos por bloco (com Ken Burns variado) em vez de repetir
    1–2 imagens por 100 s. Devolve entradas no formato de `fotos` (com
    "origem": "procedural" para a suficiência distinguir).
    """
    from PIL import Image, ImageDraw, ImageFilter

    import hashlib as _hl

    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    n = max(1, min(24, int(n or 1)))
    base = int(_hl.md5(f"{termo}|{canal_id}|{semente}".encode("utf-8")).hexdigest(), 16)
    rng = __import__("random").Random(base)
    saida: list[dict] = []
    for i in range(n):
        # Matiz distinta por bloco (ângulo dourado) + luminosidade variada.
        hue = (base % 360 + i * 137) % 360
        sat = rng.randint(55, 85)
        val_top = rng.randint(16, 34)
        val_bot = rng.randint(4, 12)
        img = Image.new("RGB", (1080, 1920))
        topo = Image.new("RGB", (1, 1), _hsv_para_rgb(hue, sat, val_top))
        base_img = Image.new("RGB", (1, 1), _hsv_para_rgb((hue + 24) % 360, sat, val_bot))
        grad = Image.new("RGB", (1080, 1920))
        px_top = topo.getpixel((0, 0))
        px_bot = base_img.getpixel((0, 0))
        for y in range(1920):
            f = y / 1919.0
            cor = tuple(int(px_top[c] + (px_bot[c] - px_top[c]) * f) for c in range(3))
            grad.paste(cor, (0, y, 1080, y + 1))
        img = grad
        d = ImageDraw.Draw(img, "RGBA")
        # Formas suaves distintas por bloco: círculos concêntricos / faixas diagonais / grade.
        variante = (base + i) % 3
        if variante == 0:
            cx, cy = rng.randint(200, 880), rng.randint(300, 900)
            for r in (420, 300, 180):
                d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(255, 255, 255, 26), width=6)
            d.ellipse((cx - 60, cy - 60, cx + 60, cy + 60), fill=(255, 255, 255, 18))
        elif variante == 1:
            for k in range(5):
                y0 = 200 + k * 320 + rng.randint(-40, 40)
                d.line((0, y0, 1080, y0 - 180), fill=(255, 255, 255, 20), width=26)
        else:
            for k in range(6):
                x0 = 90 + k * 170
                d.line((x0, 0, x0, 1920), fill=(255, 255, 255, 14), width=4)
            d.rectangle((120, 1450, 960, 1520), fill=(255, 255, 255, 22))
        # Vinheta + grão leve para não parecer chapado.
        vinheta = Image.new("L", (1080, 1920), 0)
        dv = ImageDraw.Draw(vinheta)
        dv.ellipse((-260, -260, 1340, 2180), fill=255)
        vinheta = vinheta.filter(ImageFilter.GaussianBlur(180))
        preto = Image.new("RGB", (1080, 1920), (0, 0, 0))
        img = Image.composite(img, preto, vinheta)
        ruido = Image.effect_noise((1080, 1920), 12).convert("L")
        img = Image.blend(img, Image.merge("RGB", (ruido, ruido, ruido)), 0.05)
        destino = pasta / f"fundo_procedural_{i + 1:02d}.png"
        img.save(destino)
        saida.append({
            "arquivo": destino,
            "path": str(destino),
            "legenda": termo,
            "title": termo,
            "source": "procedural-local",
            "author": "CreatorYoutube",
            "license": "Gerado localmente (PIL)",
            "origem": "procedural",
        })
    return saida


def _hsv_para_rgb(h: int, s: int, v: int) -> tuple[int, int, int]:
    """HSV (h 0–359, s/v 0–100) → RGB 0–255."""
    import colorsys

    r, g, b = colorsys.hsv_to_rgb((h % 360) / 360.0, max(0, min(100, s)) / 100.0, max(0, min(100, v)) / 100.0)
    return (int(r * 255), int(g * 255), int(b * 255))


def coletar(
    termo: str,
    pasta: Path,
    fe=None,
    ffmpeg: str = "",
    textos: list[str] | None = None,
    titulo_wiki: str = "",
    extract: str = "",
    total_fotos: int = 8,
    n_clipes: int = 0,
    vertical: bool = True,
    consultas_visuais: list[str] | None = None,
    plano_visual: dict | None = None,
    **kwargs,
) -> dict:
    """Coleta fotos e clipes B-roll 100% sincronizados cena a cena com o que está sendo falado no roteiro."""
    pasta.mkdir(parents=True, exist_ok=True)
    limite = max(4, min(36, int(total_fotos or (16 if vertical else 24))))

    consultas = alinhar_consultas_com_roteiro(termo, textos, consultas_visuais)
    if not consultas:
        consultas = [alinhar_consulta_visual_com_fala("", termo, termo)]

    cands = buscar_imagens_ddgs(consultas, total_desejado=limite, termo_tema=termo, plano_visual=plano_visual)
    fotos = baixar_fotos(cands, pasta / "fotos", total=limite, fe=fe, termo=termo, vertical=vertical)
    video_forte = bool(_RE_TEMA_VIDEO_FORTE.search(str(termo or "")))
    eh_g6_col = os.environ.get("VIDEO_MAKER_CHANNEL", "").strip().lower() == "dossies-gta-6"
    if eh_g6_col:
        max_cl = 6 if vertical else 18
    elif video_forte:
        max_cl = 5 if vertical else 12
    else:
        max_cl = 4 if vertical else 8
    clipes = coletar_clipes_leves(
        termo,
        pasta / "clipes",
        ffmpeg=ffmpeg,
        n_clipes=min(max_cl, int(n_clipes or 0)),
        consultas_extras=consultas,
        textos=textos,
        plano_visual=plano_visual,
    ) if n_clipes else []
    cartoes = montar_cartoes(termo, {}, textos or [])

    # Fundos procedurais variados (2026-12-06): se a coleta real voltou curta,
    # completa com visuais distintos por bloco — nunca renderizar com 1–2 mídias
    # por 100 s. Os fundos contam como material distinto na suficiência.
    _n_real = len(fotos) + len(clipes)
    _n_procedural = 0
    if _n_real < limite:
        try:
            _fundos = gerar_fundos_procedurais(
                pasta / "fundos", limite - _n_real, termo=termo,
                canal_id=os.environ.get("VIDEO_MAKER_CHANNEL", ""),
                semente="|".join((textos or [])[:3]),
            )
            fotos = list(fotos) + _fundos
            _n_procedural = len(_fundos)
            print(f"> [materiais] Fundos procedurais: {_n_procedural} (coleta real curta: {_n_real}/{limite}).")
        except Exception as _err_fundo:
            print(f"> [materiais] Aviso: fundos procedurais indisponíveis ({_err_fundo})")

    return {
        "fotos": fotos,
        "clipes": clipes,
        "cartoes": cartoes,
        "ficha": {},
        "fundos_procedurais": _n_procedural,
        "creditos": [
            {"author": f.get("author", "Web"), "license": f.get("license", "Editorial"), "source": f.get("source", "")}
            for f in fotos
        ],
    }


def legenda_combina(legenda: str, texto: str) -> int:
    """Pontuação semântica bilíngue (PT/EN) entre legenda/query da mídia e texto/busca_visual da cena."""
    _a = str(legenda or "").lower()
    _b = str(texto or "").lower()
    # Normaliza termos comuns PT <-> EN para casar buscas visuais em inglês com narração em português
    _map_bilingue = (
        ("ia", "ai"), ("inteligencia artificial", "artificial intelligence"),
        ("lei", "law"), ("leis", "laws"), ("regulatorio", "regulatory"), ("regulacao", "regulation"),
        ("seguranca", "security"), ("dados", "data"), ("empresa", "company"), ("empresas", "business"),
        ("brasil", "brazil"), ("dinheiro", "money"), ("prejuizo", "loss"), ("risco", "risk"),
        ("trabalho", "work"), ("robo", "robot"), ("servidor", "server"), ("codigo", "code"),
        ("governo", "government"), ("justica", "justice"), ("tribunal", "court"),
    )
    for pt_w, en_w in _map_bilingue:
        if pt_w in _b and en_w not in _b:
            _b += f" {en_w}"
        if en_w in _a and pt_w not in _a:
            _a += f" {pt_w}"
    a = set(re.findall(r"[a-zA-ZÀ-ÿ0-9]{3,}", _a))
    b = set(re.findall(r"[a-zA-ZÀ-ÿ0-9]{3,}", _b))
    return len(a & b)


# ==============================================================================
# CARTÕES EDITORIAIS (PRESERVADOS INTACTOS PARA MANTER O VISUAL APROVADO)
# ==============================================================================

def achar_numeros(textos: list[str], max_n: int = 6) -> list[dict]:
    """Extrai números, porcentagens (%) e valores reais do roteiro final para cards dinâmicos animados."""
    out, vistos = [], set()
    for t in textos:
        txt = str(t or "")
        for m in re.finditer(r"(?<![\d/])(\d{1,3}(?:[.,]\d+)?)\s*%", txt):
            valor = f"{m.group(1)}%"
            k = (valor, "%")
            if k in vistos:
                continue
            vistos.add(k)
            pos_fim = m.end()
            _lang_m = str(os.environ.get("VIDEO_MAKER_LANG") or "pt-BR").split("-")[0].lower()
            _def_tot = {"en": "OF TOTAL", "es": "DEL TOTAL", "fr": "DU TOTAL", "de": "VOM GESAMTEN"}.get(_lang_m, "DO TOTAL")
            ctx_pos = " ".join(re.findall(r"[a-zA-ZÀ-ÿ]{3,}", txt[pos_fim:pos_fim + 35]))[:24].upper() or _def_tot
            out.append({"tipo": "numero", "valor": valor, "rotulo": ctx_pos, "frase": txt})
            if len(out) >= max_n:
                return out
        for m in re.finditer(r"(?<![\d/])(\d{1,3}(?:[.\s]\d{3})*(?:,\d+)?)\s+(" + ROTULOS_NUM + r")\b(\s+de\s+\w+)?", txt, re.I):
            valor, rot = m.group(1), (m.group(2) + (m.group(3) or "")).strip()
            if re.fullmatch(r"(19|20)\d\d", valor.replace(".", "")) or (rot.lower() in ("anos", "years") and int(re.sub(r"\D", "", valor) or 0) > 120):
                continue
            k = (valor, rot.lower())
            if k in vistos:
                continue
            vistos.add(k)
            out.append({"tipo": "numero", "valor": valor, "rotulo": rot.upper(), "frase": txt})
            if len(out) >= max_n:
                return out
    return out


def _rotulo_evento(txt: str) -> str:
    palavras = [p for p in txt.strip(" ,;:").split() if p][:7]
    conect = re.compile(
        r"^(e|o|a|os|as|ele|ela|foi|se|que|disso|antes|depois|já|da|de|do|das|dos|na|no|em|para|pela|pelo|plurianual|anual|desde)$",
        re.I,
    )
    mudou = True
    while mudou and palavras:
        mudou = False
        while palavras and conect.match(palavras[0]):
            palavras.pop(0)
            mudou = True
        if len(palavras) > 1 and palavras[0][:1].isupper() and not re.match(r"^(F[óo]rmula|Copa|Grande|Campeonato)", palavras[0]):
            ult = max(i for i, w in enumerate(palavras[:5]) if w[:1].isupper())
            if ult < len(palavras) - 1:
                palavras = palavras[ult + 1:]
                mudou = True
    palavras = palavras[:6]
    for j in range(2, len(palavras)):
        if re.match(r"^(na|no|nas|nos|em|pela|pelo|com|para|após|contra|ao|à)$", palavras[j], re.I):
            palavras = palavras[:j]
            break
    while palavras and re.match(r"^(e|de|da|do|em|no|na|com|a|o|um|uma|que|por|para|durante|desde|até|após)$", palavras[-1], re.I):
        palavras.pop()
    return " ".join(palavras)


def achar_linha_do_tempo(textos: list[str], max_n: int = 5) -> dict | None:
    pontos = {}
    for t in textos:
        t = re.sub(r"\([^()]*\)", "", t)
        t = re.sub(r"^\s*(?:\S+\s+){0,3}\S+:\s+", "", t)
        for m in re.finditer(r"\b((?:1[5-9]|20)\d\d)\b", t):
            ano = int(m.group(1))
            if ano in pontos or ano > dt.date.today().year + 1:
                continue
            antes = re.sub(r"(em\s+)?\d{1,2}º?\s+de\s+\w+\s+de\s*$", "", t[:m.start()]).rstrip()
            antes = re.sub(r"(em\s+)?\w+\s+de\s*$", lambda x: "" if x.group(0).split()[-2].lower() in MESES else x.group(0), antes).rstrip()
            so_conector = re.fullmatch(r"\s*(em|no ano de|desde|a partir de)?\s*", antes, re.I)
            if not so_conector and len(antes.split()) <= 3:
                rot = re.sub(r"\s+(em|de|desde)\s*$", "", antes.strip(), flags=re.I)
                if rot and not re.search(r"\d", rot):
                    pontos.setdefault(ano, rot[0].lower() + rot[1:])
                    continue
            if len(antes.split()) <= 3 and not re.search(r"\b(nasceu|morreu|faleceu)$", antes):
                rotulo = _rotulo_evento(re.split(r"[.;]", t[m.end():])[0])
            else:
                rotulo = ""
                for trecho in reversed(re.split(r"[.;]|, ", antes)):
                    trecho = re.sub(r"\b(em|de|no ano de|desde)\s*$", "", trecho.strip(), flags=re.I).strip()
                    trecho = re.sub(r"^(da|de|do|das|dos)\s+", "", " ".join(trecho.split()[-10:]), flags=re.I)
                    rotulo = _rotulo_evento(trecho)
                    if (len(rotulo.split()) >= 2 or rotulo.lower() in ("nasceu", "morreu", "faleceu", "estreou")) and not re.search(r"\d{4}", rotulo):
                        break
                    rotulo = ""
            if len(rotulo.split()) >= 2 or rotulo.lower() in ("nasceu", "morreu", "faleceu", "estreou"):
                if rotulo in pontos.values():
                    rotulo = "repetiu o feito"
                pontos[ano] = rotulo
    if len(pontos) < 3:
        return None
    anos = sorted(pontos)[:max_n]
    return {"tipo": "linha", "pontos": [(a, pontos[a]) for a in anos]}


def montar_cartoes(termo: str, ficha: dict, textos: list[str], mapa: Path | None = None, bandeira: Path | None = None) -> list[dict]:
    cor = CORES_TEMA["geral"]
    cartoes = achar_numeros(textos)
    lt = achar_linha_do_tempo(textos)
    if lt:
        cartoes.append(lt)
    for ct in cartoes:
        ct["cor"] = cor
    return cartoes


def desenhar_cartao(c: dict, fe, p: float, W: int = 1080, H: int = 1920, fundo=None):
    """Quadro BGR do cartão no progresso p (0..1) alinhado ao padrão único Bento Studio (Navy + Ciano 3px + Ouro)."""
    import cv2
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter

    OURO, CIANO, BRANCO = (255, 196, 0), (56, 189, 248), (248, 250, 252)
    PAINEL_BG, TOPBAR_BG = (14, 23, 44), (18, 30, 58)
    try:
        try:
            from robots.studio_layouts import _paleta_shorts_canal as _pal_ct
        except ImportError:
            from studio_layouts import _paleta_shorts_canal as _pal_ct
        _, _acc_c, _pri_c, _in_c, _bd_c, _fl_c = _pal_ct()
        OURO, CIANO = _acc_c[:3], _bd_c[:3]
        PAINEL_BG, TOPBAR_BG = _fl_c[:3], _in_c[:3]
    except Exception:
        pass
    if fundo is not None:
        base = Image.fromarray(cv2.cvtColor(fundo, cv2.COLOR_BGR2RGB)).resize((W, H)).filter(ImageFilter.GaussianBlur(28))
        base = Image.eval(base, lambda v: int(v * 0.25))
    else:
        base = Image.new("RGB", (W, H), (10, 16, 30))
    d = ImageDraw.Draw(base)
    e = min(1.0, p / 0.25)
    e = e * e * (3 - 2 * e)
    vert = H > W
    mx = 54 if vert else 72
    topo = int(H * (0.12 if vert else 0.08))
    fim_y = int(H * (0.46 if vert else 0.92))
    painel = (mx, topo, W - mx, fim_y)
    d.rounded_rectangle((painel[0] + 6, painel[1] + 10, painel[2] + 6, painel[3] + 10), radius=28, fill=(4, 8, 18))
    d.rounded_rectangle(painel, radius=28, fill=PAINEL_BG, outline=CIANO, width=3)
    # Topbar Bento interna
    d.rounded_rectangle((painel[0] + 3, painel[1] + 3, painel[2] - 3, painel[1] + 54), radius=24, fill=TOPBAR_BG)
    d.line([(painel[0] + 4, painel[1] + 54), (painel[2] - 4, painel[1] + 54)], fill=CIANO, width=2)
    d.ellipse((painel[0] + 24, painel[1] + 21, painel[0] + 36, painel[1] + 33), fill=OURO)
    f = lambda s: fe.get_font(s, bold=True)
    t = c["tipo"]
    _lr_ct = str(os.environ.get("VIDEO_MAKER_LANG") or "pt-BR").split("-")[0].lower()
    if t == "numero":
        _hdr_num = {"pt": "DADOS & IMPACTO", "en": "DATA & IMPACT", "de": "DATEN & FAKTEN", "es": "DATOS E IMPACTO"}.get(_lr_ct, "DATA & IMPACT")
        d.text((painel[0] + 48, painel[1] + 15), _hdr_num, font=f(20), fill=CIANO)
        alvo = c["valor"]
        num = float(re.sub(r"[^\d,]", "", alvo).replace(",", ".") or 0)
        k = min(1.0, max(0.0, (p - 0.05) / 0.45))
        k = 1 - (1 - k) ** 3
        atual = num * k
        txt = (
            f"{atual:,.0f}".replace(",", ".") if num >= 1000
            else (f"{atual:.1f}".replace(".", ",") if "," in alvo else f"{atual:.0f}")
        ) if k < 1 else alvo
        fs = 190 if vert else 180
        fn = f(fs)
        while fn.getbbox(txt)[2] > (W - 2 * mx - 90) and fs > 96:
            fs -= 16
            fn = f(fs)
        bw = fn.getbbox(txt)[2]
        cy = (painel[1] + 56 + painel[3]) // 2 - fs // 2 - 36
        d.text(((W - bw) // 2, cy), txt, font=fn, fill=OURO, stroke_width=4, stroke_fill=(0, 0, 0))
        fr = f(44 if vert else 40)
        rot = c["rotulo"]
        while fr.getbbox(rot)[2] > W - 2 * mx - 80 and fr.size > 24:
            fr = f(fr.size - 4)
        rw_b = fr.getbbox(rot)[2] + 48
        rx0 = (W - rw_b) // 2
        ry0 = cy + fs + 22
        d.rounded_rectangle((rx0, ry0, rx0 + rw_b, ry0 + fr.size + 24), radius=14, fill=(18, 30, 58), outline=CIANO, width=2)
        d.text(((W - fr.getbbox(rot)[2]) // 2, ry0 + 10), rot, font=fr, fill=BRANCO)
    elif t == "linha":
        _tit_linha = {
            "pt": "LINHA DO TEMPO • EVOLUÇÃO",
            "en": "TIMELINE • EVOLUTION",
            "de": "ZEITLINIE • ENTWICKLUNG",
            "es": "LÍNEA DE TIEMPO",
            "fr": "CHRONOLOGIE",
        }.get(_lr_ct, "TIMELINE")
        d.text((painel[0] + 48, painel[1] + 15), _tit_linha, font=f(20), fill=CIANO)
        pts = c["pontos"]
        if vert:
            x0, y0, y1 = mx + 96, painel[1] + 112, painel[3] - 74
            d.line((x0, y0, x0, y0 + int((y1 - y0) * e)), fill=CIANO, width=6)
            passo = (y1 - y0) / max(1, len(pts) - 1)
            for i, (ano, txt) in enumerate(pts):
                vis = min(1.0, max(0.0, (p - 0.1 - i * 0.1) / 0.12))
                if vis <= 0:
                    continue
                yy = int(y0 + i * passo)
                d.ellipse((x0 - 20, yy - 20, x0 + 20, yy + 20), fill=(14, 23, 44), outline=CIANO, width=3)
                d.ellipse((x0 - 12, yy - 12, x0 + 12, yy + 12), fill=OURO)
                d.text((x0 + 40, yy - 38), str(ano), font=f(40), fill=tuple(int(v * vis) for v in OURO))
                fv = f(28)
                linha, linhas = "", []
                for w in txt.split():
                    if fv.getbbox((linha + " " + w).strip())[2] > W - x0 - 130:
                        linhas.append(linha)
                        linha = w
                    else:
                        linha = (linha + " " + w).strip()
                linhas.append(linha)
                for j, l in enumerate(linhas[:2]):
                    d.text((x0 + 40, yy + 8 + j * 32), l, font=fv, fill=tuple(int(v * vis) for v in BRANCO))
        else:
            y0, x0, x1 = (painel[1] + 54 + painel[3]) // 2 + 20, mx + 90, W - mx - 90
            d.line((x0, y0, x0 + int((x1 - x0) * e), y0), fill=CIANO, width=6)
            passo = (x1 - x0) / max(1, len(pts) - 1)
            for i, (ano, txt) in enumerate(pts):
                vis = min(1.0, max(0.0, (p - 0.1 - i * 0.1) / 0.12))
                if vis <= 0:
                    continue
                xx = int(x0 + i * passo)
                d.ellipse((xx - 20, y0 - 20, xx + 20, y0 + 20), fill=(14, 23, 44), outline=CIANO, width=3)
                d.ellipse((xx - 12, y0 - 12, xx + 12, y0 + 12), fill=OURO)
                fa = f(42)
                cima = i % 2 == 1
                cor_ano = tuple(int(v * vis) for v in OURO)
                cor_txt = tuple(int(v * vis) for v in BRANCO)
                d.text((xx - fa.getbbox(str(ano))[2] // 2, (y0 - 82) if not cima else (y0 + 28)), str(ano), font=fa, fill=cor_ano)
                fv, larg = f(22), int(passo * 1.5)
                linhas, linha = [], ""
                for w in txt.split():
                    if fv.getbbox((linha + " " + w).strip())[2] > larg:
                        linhas.append(linha)
                        linha = w
                    else:
                        linha = (linha + " " + w).strip()
                linhas.append(linha)
                y_txt = (y0 + 34) if not cima else (y0 - 34 - 28 * min(2, len(linhas)) - 52)
                for j, l in enumerate(linhas[:2]):
                    d.text((xx - fv.getbbox(l)[2] // 2, y_txt + j * 28), l, font=fv, fill=cor_txt)
    arr = np.asarray(base, dtype=np.float32)
    if e < 1:
        z = 0.94 + 0.06 * e
        M = cv2.getRotationMatrix2D((W / 2, H / 2), 0, z)
        arr = cv2.warpAffine(arr, M, (W, H), borderMode=cv2.BORDER_REPLICATE)
    return cv2.cvtColor(arr.astype(np.uint8), cv2.COLOR_RGB2BGR)


def cartoes_png(pacote: dict, pasta: Path, fe, W: int = 1280, H: int = 720) -> list[Path]:
    import cv2
    pasta.mkdir(parents=True, exist_ok=True)
    saidas = []
    for i, c in enumerate(pacote.get("cartoes") or []):
        bgr = desenhar_cartao(c, fe, 1.0, W=W, H=H)
        dest = pasta / f"cartao_{i:02d}.png"
        cv2.imwrite(str(dest), bgr)
        saidas.append(dest)
    return saidas
