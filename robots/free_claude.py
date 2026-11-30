"""Cliente ultra-resiliente, híbrido e de alto desempenho para IA via Free Claude Code e Bypass Direto NVIDIA NIM.

- Modo Híbrido: Conecta via fcc-server local quando online, e faz Bypass Direto via HTTPS upstream
  quando o servidor local estiver offline, ocupado ou oscilar, eliminando 100% de pontos únicos de falha.
- Cascata Inteligente Multi-Modelo:
  • 'radar': Nemotron 3.5 Bolt (1.0s) -> Nano Omni 30B -> Ultra 550B
  • 'roteiro_short': Nemotron 3 Nano Omni (2.2s) -> Ultra 550B -> Bolt
  • 'roteiro_longo': Nemotron 3 Ultra 550B (Flagship) -> Nano Omni 30B
- Captura inteligente de reasoning_content e content para nunca retornar vazio.
- Parser JSON com reconstrução e auto-fechamento de estruturas truncadas.
"""
from __future__ import annotations

import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

try:
    import requests
    from requests.adapters import HTTPAdapter
    _HTTP_SESSION: requests.Session | None = requests.Session()
    _adapter = HTTPAdapter(pool_connections=16, pool_maxsize=32, max_retries=1)
    _HTTP_SESSION.mount("https://", _adapter)
    _HTTP_SESSION.mount("http://", _adapter)
except Exception:
    _HTTP_SESSION = None

FCC_HOST = "127.0.0.1"
FCC_PORT = int(os.environ.get("FCC_PORT", "8082"))
FCC_URL = os.environ.get("FCC_OPENAI_URL", f"http://{FCC_HOST}:{FCC_PORT}/v1/chat/completions").strip()
FCC_HEALTH_URL = f"http://{FCC_HOST}:{FCC_PORT}/health"
FCC_API_KEY = os.environ.get("FCC_API_KEY", "fcc-local").strip() or "fcc-local"

NIM_DIRECT_URL = "https://integrate.api.nvidia.com/v1/chat/completions"

# Perfis e cascatas calibrados por tarefa para fluidez máxima
CASCATA_MODELOS: dict[str, list[str]] = {
    "radar": [
        "nvidia/nemotron-3.5-bolt-e4b",
        "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning",
        "nvidia/nemotron-3-ultra-550b-a55b",
    ],
    "roteiro_short": [
        "nvidia/nemotron-3-ultra-550b-a55b",
        "nvidia/nemotron-3.5-lightning-30b-a3b",
        "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning",
        "nvidia/nemotron-3.5-super-vl-120b-a12b",
        "nvidia/nemotron-3.5-bolt-e4b",
    ],
    "roteiro_longo": [
        "nvidia/nemotron-3-ultra-550b-a55b",
        "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning",
        "nvidia/nemotron-3.5-bolt-e4b",
    ],
    "padrao": [
        "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning",
        "nvidia/nemotron-3-ultra-550b-a55b",
        "nvidia/nemotron-3.5-bolt-e4b",
    ],
}

PERFIS_TAREFA: dict[str, dict] = {
    "radar": {"temperature": 0.35, "top_p": 0.85, "max_tokens": 4096, "timeout": 20},
    "roteiro_short": {"temperature": 0.55, "top_p": 0.90, "max_tokens": 4096, "timeout": 10},
    "roteiro_longo": {"temperature": 0.60, "top_p": 0.90, "max_tokens": 16000, "timeout": 90},
    "padrao": {"temperature": 0.55, "top_p": 0.90, "max_tokens": 4096, "timeout": 25},
}

FCC_MODEL = os.environ.get("FCC_MODEL", "nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b").strip()
FCC_MODEL_FALLBACK = os.environ.get("FCC_MODEL_FALLBACK", "claude-sonnet-5-5").strip()

# Pacing leve local
_MIN_INTERVALO_SEG = 0.2
_LOCK_PACING = threading.Lock()
_ULTIMA_CHAMADA_TS = 0.0

# Cache da chave NVIDIA NIM
_CHAVE_NIM_CACHE: str | None = None


def _obter_chave_fcc(nome_var: str) -> str:
    val = os.environ.get(nome_var, "").strip()
    if val:
        return val
    p = Path.home() / ".fcc" / ".env"
    if p.exists():
        try:
            for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.strip().startswith(f"{nome_var}="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
        except Exception:
            pass
    return ""


def obter_chave_nim() -> str:
    """Extrai a chave da NVIDIA NIM de ~/.fcc/.env ou do ambiente de forma resiliente."""
    global _CHAVE_NIM_CACHE
    if _CHAVE_NIM_CACHE:
        return _CHAVE_NIM_CACHE

    cand = os.environ.get("NVIDIA_NIM_API_KEY", "").strip()
    if cand:
        m = re.search(r"nvapi-[A-Za-z0-9_-]+", cand)
        if m:
            _CHAVE_NIM_CACHE = m.group(0)
            return _CHAVE_NIM_CACHE

    p = Path.home() / ".fcc" / ".env"
    if p.exists():
        try:
            with open(p, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    if "NVIDIA_NIM_API_KEY" in line:
                        m = re.search(r"nvapi-[A-Za-z0-9_-]+", line)
                        if m:
                            _CHAVE_NIM_CACHE = m.group(0)
                            return _CHAVE_NIM_CACHE
        except Exception:
            pass

    return ""


def _respeitar_pacing() -> None:
    global _ULTIMA_CHAMADA_TS
    with _LOCK_PACING:
        agora = time.monotonic()
        falta = _MIN_INTERVALO_SEG - (agora - _ULTIMA_CHAMADA_TS)
        if falta > 0:
            time.sleep(falta)
        _ULTIMA_CHAMADA_TS = time.monotonic()


def servidor_online(timeout: float = 0.8) -> bool:
    """Verifica se o servidor Free Claude Code está saudável (/health) na porta local."""
    try:
        req = urllib.request.Request(FCC_HEALTH_URL, method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return 200 <= getattr(resp, "status", 200) < 300
    except Exception:
        try:
            with socket.create_connection((FCC_HOST, FCC_PORT), timeout=timeout):
                return True
        except OSError:
            return False


def garantir_servidor(espera_seg: float = 5.0) -> bool:
    """Garante que o fcc-server.exe local esteja rodando se disponível."""
    if servidor_online(0.4):
        return True
    exe = Path.home() / ".local" / "bin" / "fcc-server.exe"
    if not exe.exists():
        return False
    try:
        creationflags = (
            getattr(subprocess, "CREATE_NO_WINDOW", 0)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        )
        startupinfo = None
        if hasattr(subprocess, "STARTUPINFO"):
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= getattr(subprocess, "STARTF_USESHOWWINDOW", 0)
            startupinfo.wShowWindow = 0
        env_fcc = dict(os.environ)
        env_fcc["FCC_OPEN_BROWSER"] = "false"
        subprocess.Popen(
            [str(exe)],
            env=env_fcc,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            creationflags=creationflags,
            startupinfo=startupinfo,
        )
    except Exception:
        return False
    fim = time.time() + espera_seg
    while time.time() < fim:
        if servidor_online(0.3):
            return True
        time.sleep(0.3)
    return servidor_online(0.3)


def _garantir_ollama_servidor(timeout_check: float = 1.0) -> bool:
    """Verifica se Ollama está respondendo; se não estiver, inicia em background no Windows."""
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=timeout_check) as r:
            if r.status == 200:
                return True
    except Exception:
        pass

    try:
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        env_ol = dict(os.environ)
        env_ol["OLLAMA_IGPU_ENABLE"] = "1"
        subprocess.Popen(
            ["ollama", "serve"],
            env=env_ol,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=flags,
            close_fds=True,
        )
        for _ in range(10):
            time.sleep(0.5)
            try:
                with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=0.5) as r:
                    if r.status == 200:
                        return True
            except Exception:
                pass
    except Exception:
        pass
    return False
    if sys.platform != "win32":
        return
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        subprocess.run(
            ["taskkill", "/F", "/T", "/IM", "fcc-server.exe"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=flags,
            timeout=3,
        )
    except Exception:
        pass


def _executar_post_ia(
    url: str,
    payload_dict: dict,
    headers: dict[str, str],
    timeout_seg: int,
) -> str:
    """Envia requisição POST e extrai o texto ou reasoning de forma inteligente com Keep-Alive."""
    _respeitar_pacing()
    data = None
    if _HTTP_SESSION is not None:
        try:
            resp = _HTTP_SESSION.post(url, json=payload_dict, headers=headers, timeout=timeout_seg)
            if resp.status_code >= 400:
                resp.raise_for_status()
            data = resp.json()
        except Exception:
            data = None

    if data is None:
        payload_bytes = json.dumps(payload_dict).encode("utf-8")
        req = urllib.request.Request(url, data=payload_bytes, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=timeout_seg) as resp_u:
            data = json.loads(resp_u.read().decode("utf-8", errors="replace"))

    choices = data.get("choices") or []
    if not choices:
        raise RuntimeError("Resposta vazia da API (sem choices).")

    msg_obj = choices[0].get("message") or {}
    content = msg_obj.get("content") or ""
    reasoning = msg_obj.get("reasoning_content") or ""

    # Limpeza de blocos de reflexão residuais
    content = re.sub(r"<think>.*?</think>", "", content, flags=re.S).strip()
    reasoning = re.sub(r"<think>.*?</think>", "", reasoning, flags=re.S).strip()

    # Se content vier preenchido, prioriza
    if content:
        return content

    # Se content vier vazio mas reasoning trouxer a resposta estruturada (típico de modelos reasoning)
    if reasoning:
        # Se contiver JSON em reasoning, aproveita
        if "{" in reasoning or "[" in reasoning:
            return reasoning
        return reasoning

    raise RuntimeError("Resposta vazia da IA (content e reasoning ausentes).")


def chamar_claude(
    prompt: str,
    system: str = "",
    max_tokens: int | None = None,
    temperature: float | None = None,
    top_p: float | None = None,
    timeout: int | None = None,
    perfil: str = "padrao",
    max_tentativas: int = 3,
    forcar_fallback: bool = False,
) -> str:
    """Chama a IA usando o motor híbrido ultra-resiliente (Bypass Direto + Cascata Multi-Modelo)."""
    cfg = PERFIS_TAREFA.get(perfil, PERFIS_TAREFA["padrao"])
    max_tok = int(max_tokens if max_tokens is not None else cfg["max_tokens"])
    temp = float(temperature if temperature is not None else cfg["temperature"])
    tp = float(top_p if top_p is not None else cfg["top_p"])
    tout = int(timeout if timeout is not None else cfg["timeout"])

    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    if os.environ.get("USE_OLLAMA_LOCAL", "1").strip() == "1":
        _garantir_ollama_servidor(0.5)
        ollama_url = os.environ.get("OLLAMA_LOCAL_URL", "http://127.0.0.1:11434/api/chat").strip()
        # Estimativa de tokens do prompt (~4 caracteres por token)
        chars_totais = sum(len(m.get("content", "")) for m in messages)
        tokens_est = chars_totais // 4

        if perfil == "radar":
            ollama_model = "qwen2.5:3b-gpu"
            ol_pred = min(max_tok, 600)
            ol_ctx = max(1024, tokens_est + ol_pred + 256)
        elif perfil == "roteiro_longo":
            ollama_model = os.environ.get("OLLAMA_LOCAL_MODEL", "qwen2.5:3b-gpu").strip()
            ol_pred = max(max_tok, 3500)
            ol_ctx = max(4096, min(tokens_est + ol_pred + 512, 16384))
        else:
            ollama_model = os.environ.get("OLLAMA_LOCAL_MODEL", "qwen2.5:3b-gpu").strip()
            ol_pred = max(max_tok, 1800)
            ol_ctx = max(4096, min(tokens_est + ol_pred + 512, 8192))

        payload_dict = {
            "model": ollama_model,
            "messages": messages,
            "stream": False,
            "options": {
                "num_gpu": 99,
                "num_ctx": ol_ctx,
                "num_batch": 512,
                "temperature": temp,
                "num_predict": ol_pred,
            },
        }
        # Se o prompt ou system pedir expressamente JSON, ativa a gramática estrita do Ollama para zero corrupção
        if "json" in prompt.lower() or "json" in system.lower():
            payload_dict["format"] = "json"

        payload_ol = json.dumps(payload_dict).encode("utf-8")
        try:
            req_ol = urllib.request.Request(
                ollama_url,
                data=payload_ol,
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req_ol, timeout=max(tout, 300)) as r_ol:
                data_ol = json.loads(r_ol.read().decode("utf-8"))
            txt_ol = (data_ol.get("message") or {}).get("content", "")
            if txt_ol.strip():
                return txt_ol
        except Exception as e_ol:
            print(f"> [IA] Ollama local indisponível ({e_ol}); acionando fallback Free Claude Code...", flush=True)

    chave_nim = obter_chave_nim()
    lista_modelos = list(CASCATA_MODELOS.get(perfil, CASCATA_MODELOS["padrao"]))
    if forcar_fallback and len(lista_modelos) > 1:
        # Coloca o modelo de fallback como primeira opção
        lista_modelos = lista_modelos[1:] + [lista_modelos[0]]

    ultimo_erro: Exception | None = None

    for mod_idx, modelo_cand in enumerate(lista_modelos):
        # 1. Tentar Bypass Direto na NVIDIA NIM (Ultra Rápido, sem intermediários)
        if chave_nim:
            url_nim = NIM_DIRECT_URL
            mod_nim = modelo_cand.replace("nvidia_nim/", "")
            payload_nim = {
                "model": mod_nim,
                "messages": messages,
                "max_tokens": max_tok,
                "temperature": temp,
                "top_p": tp,
            }
            hdrs_nim = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {chave_nim}",
                "Connection": "keep-alive",
            }
            try:
                res = _executar_post_ia(url_nim, payload_nim, hdrs_nim, tout)
                if res.strip():
                    return res
            except urllib.error.HTTPError as e:
                ultimo_erro = e
                # Se for erro 429 ou 5xx temporário, tenta próximo modelo da cascata
                if e.code in (429, 500, 502, 503, 504):
                    print(f"> [IA] HTTP {e.code} em {mod_nim}; acionando próximo modelo da cascata...", flush=True)
                    continue
            except Exception as e:
                ultimo_erro = e
                print(f"> [IA] Falha/timeout em {mod_nim} ({e}); acionando próximo modelo da cascata...", flush=True)
                continue

        # 2. Tentar via servidor local Free Claude Code (apenas se já estiver online ou sem chave NIM)
        if servidor_online(0.2) or (not chave_nim and garantir_servidor(2.0)):
            mod_fcc = f"nvidia_nim/{modelo_cand}" if not modelo_cand.startswith("nvidia_nim/") else modelo_cand
            payload_fcc = {
                "model": mod_fcc,
                "messages": messages,
                "max_tokens": max_tok,
                "temperature": temp,
                "top_p": tp,
            }
            hdrs_fcc = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {FCC_API_KEY}",
                "Connection": "keep-alive",
            }
            try:
                res = _executar_post_ia(FCC_URL, payload_fcc, hdrs_fcc, tout)
                if res.strip():
                    return res
            except Exception as e:
                ultimo_erro = e
                continue

    # 3. Failover ultra-rápido para Groq / OpenRouter (se NVIDIA NIM falhar/oscilar)
    for prov_nome, prov_url, prov_key_var, prov_mod in (
        ("Groq", "https://api.groq.com/openai/v1/chat/completions", "GROQ_API_KEY", "llama-3.3-70b-versatile"),
        ("OpenRouter", "https://openrouter.ai/api/v1/chat/completions", "OPENROUTER_API_KEY", "google/gemini-2.5-flash"),
    ):
        pkey = _obter_chave_fcc(prov_key_var)
        if not pkey:
            continue
        try:
            res = _executar_post_ia(
                prov_url,
                {"model": prov_mod, "messages": messages, "max_tokens": max_tok, "temperature": temp, "top_p": tp},
                {"Content-Type": "application/json", "Authorization": f"Bearer {pkey}"},
                15,
            )
            if res.strip():
                print(f"> [IA] Failover {prov_nome} ({prov_mod}) respondeu com sucesso!", flush=True)
                return res
        except Exception as e:
            ultimo_erro = e

    if ultimo_erro:
        raise RuntimeError(f"Falha em todos os modelos da esteira de IA: {ultimo_erro}")
    raise RuntimeError("Nenhum modelo de IA retornou resposta válida.")


def _reparar_json_incompleto(texto: str) -> dict | list | None:
    """Tenta reparar estruturas JSON truncadas (fechando aspas, chaves e colchetes abertos)."""
    s = texto.strip()
    if not s:
        return None

    # Tenta parsing direto
    try:
        return json.loads(s)
    except Exception:
        pass

    # Se faltar fechar aspas
    if s.count('"') % 2 != 0:
        s += '"'

    # Se for lista
    if s.startswith("["):
        # Fecha chaves abertas
        abertas_chaves = s.count("{") - s.count("}")
        if abertas_chaves > 0:
            s += "}" * abertas_chaves
        if not s.endswith("]"):
            s += "]"
        try:
            return json.loads(s)
        except Exception:
            pass

    # Se for objeto
    if s.startswith("{"):
        for tentativa in range(15):
            curr = s.rstrip()
            if curr.count('"') % 2 != 0:
                curr += '"'
            abertos_colch = curr.count("[") - curr.count("]")
            abertas_chaves = curr.count("{") - curr.count("}")
            fechado = curr + ("]" * max(0, abertos_colch)) + ("}" * max(0, abertas_chaves))
            try:
                return json.loads(fechado)
            except Exception:
                last_comma = s.rfind(",")
                if last_comma > 0:
                    s = s[:last_comma].rstrip()
                else:
                    break

    return None


def _extrair_json_robusto(texto: str) -> dict | list:
    """Extrai e faz parse de JSON mesmo com markdown, texto extra ou tokens cortados."""
    limpo = re.sub(r"<think>.*?</think>", "", str(texto or ""), flags=re.S).strip()
    limpo = re.sub(r"^```(?:json)?\s*|\s*```$", "", limpo, flags=re.I | re.S).strip()

    candidatos = [limpo]
    m = re.search(r"(\{.*\}|\[.*\])", limpo, flags=re.S)
    if m and m.group(1) != limpo:
        candidatos.append(m.group(1))

    # Tenta também capturar a partir do primeiro '{' ou '[' até o final
    p_ch = limpo.find("{")
    p_co = limpo.find("[")
    p_ini = -1
    if p_ch != -1 and p_co != -1:
        p_ini = min(p_ch, p_co)
    elif p_ch != -1:
        p_ini = p_ch
    elif p_co != -1:
        p_ini = p_co

    if p_ini > 0:
        candidatos.append(limpo[p_ini:])

    for cand in candidatos:
        try:
            return json.loads(cand)
        except json.JSONDecodeError:
            corrigido = re.sub(r",\s*([\]}])", r"\1", cand)
            corrigido = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", corrigido)
            try:
                return json.loads(corrigido)
            except json.JSONDecodeError:
                rep = _reparar_json_incompleto(corrigido)
                if rep is not None:
                    return rep

    # Recupera objetos completos de array JSON truncado
    pos_arr = limpo.find("[")
    if pos_arr != -1:
        dec = json.JSONDecoder()
        objs: list[dict] = []
        idx = pos_arr + 1
        n = len(limpo)
        while idx < n:
            while idx < n and limpo[idx] in " \t\r\n,":
                idx += 1
            if idx >= n or limpo[idx] == "]":
                break
            if limpo[idx] != "{":
                idx = limpo.find("{", idx)
                if idx == -1:
                    break
            try:
                obj, end_idx = dec.raw_decode(limpo, idx)
                if isinstance(obj, dict):
                    objs.append(obj)
                idx = end_idx
            except json.JSONDecodeError:
                break
        if objs:
            return objs

    raise RuntimeError(f"IA não retornou JSON válido: {limpo[:200]}")


def chamar_claude_json(
    prompt: str,
    system: str = "",
    max_tokens: int | None = None,
    temperature: float | None = None,
    top_p: float | None = None,
    timeout: int | None = None,
    perfil: str = "padrao",
    max_tentativas_json: int = 2,
    forcar_fallback: bool = False,
) -> dict | list:
    """Chama a IA com auto-recuperação de JSON e failover contínuo."""
    ultimo_err: Exception | None = None
    for tentativa in range(1, max(1, int(max_tentativas_json)) + 1):
        try:
            raw = chamar_claude(
                prompt=prompt,
                system=system,
                max_tokens=max_tokens,
                temperature=temperature,
                top_p=top_p,
                timeout=timeout,
                perfil=perfil,
                forcar_fallback=(forcar_fallback or (tentativa > 1)),
            )
            return _extrair_json_robusto(raw)
        except Exception as err:
            ultimo_err = err
            if tentativa < max_tentativas_json:
                time.sleep(0.5)
                continue
            raise RuntimeError(f"Falha ao obter JSON válido: {ultimo_err}") from err
    raise RuntimeError(f"Falha ao obter JSON válido: {ultimo_err}")


_ARTIGOS_POS_DOIS_PONTOS = {
    "o", "a", "os", "as", "um", "uma", "ele", "ela", "isso", "isto", "este", "esta",
    "esse", "essa", "mas", "porém", "porque", "como", "quando", "onde", "se", "que",
    "não", "sim", "the", "this", "that", "it", "they", "we", "he", "she", "but",
    "and", "or", "how", "why", "when", "where", "if", "not", "der", "die", "das",
    "ein", "eine", "man", "es", "sie", "er", "wir", "doch", "aber", "und", "oder",
    "wie", "warum", "wann", "wenn", "nicht", "el", "la", "los", "las", "pero",
    "le", "les", "mais",
}


def _colon_para_virgula_nf(m: re.Match) -> str:
    prox = m.group(1) or ""
    if not prox:
        return ", "
    if prox.lower() in _ARTIGOS_POS_DOIS_PONTOS and (len(prox) == 1 or not prox.isupper()):
        return ", " + prox[0].lower() + prox[1:]
    return ", " + prox


def normalizar_texto_fala(texto: str, lang: str = "") -> str:
    """Limpeza e fluidificação natural de texto para narração TTS humanizada."""
    import os as _os_nf
    s = str(texto or "")
    s = re.sub(r"https?://\S+|www\.\S+", "", s)
    s = re.sub(r"[*_`#~^]+", "", s)
    s = re.sub(r"\.{2,}|…", ", ", s)
    s = re.sub(r"\s*[—–]\s*", ", ", s)
    s = re.sub(r"(?<!\d)\s*[:;]\s*(?!\d)([A-ZÀ-Ý][a-zà-ÿ]+|[AO](?=\s))?", _colon_para_virgula_nf, s)
    s = re.sub(r"\s*\(([^()]{1,80})\)\s*", r", \1, ", s)
    lg = (lang or _os_nf.environ.get("VIDEO_MAKER_LANG") or "pt-BR").split("-")[0].lower()
    conj_ou = {"en": " or ", "de": " oder ", "fr": " ou ", "es": " o "}.get(lg, " ou ")
    s = re.sub(r"\b([A-Za-zÀ-ÿ]{2,})\s*/\s*([A-Za-zÀ-ÿ]{2,})\b", lambda m: f"{m.group(1)}{conj_ou}{m.group(2)}", s)
    s = re.sub(r"\bGTA\s+VI\b", "GTA 6", s, flags=re.I)
    s = re.sub(r"\b(\d+)\s*GB\b", r"\1 gigabytes", s, flags=re.I)
    s = re.sub(r"\b(\d+)\s*TB\b", r"\1 terabytes", s, flags=re.I)
    s = re.sub(r"\s+([,.;!?])", r"\1", s)
    s = re.sub(r"[,]{2,}", ",", s)
    s = re.sub(r",\s*\.", ".", s)
    s = re.sub(r"\s+", " ", s).strip(" ,;")
    return s
