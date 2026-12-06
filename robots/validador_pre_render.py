#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==============================================================================
   VALIDADOR PRÉ-RENDER DE COERÊNCIA & INTEGRIDADE DE MATERIAL (ZERO RETRABALHO)
==============================================================================
Atua como barreira rigorosa ANTES de iniciar a renderização de vídeo (economizando
CPU/GPU, energia e tempo). Garante 100% de alinhamento entre:
1. O que o roteiro narra e promete (ex: "radar", "relógio", "câmera", "dossiê").
2. O material visual gerado/coletado (enigma_teste, enigma_revelacao, fotos, clipes).
3. A presença obrigatória de imagem de teste e imagem de revelação distintas e válidas.
4. A suficiência mínima de mídias limpas (sem arquivos corrompidos ou vazios).

Se detectar qualquer inconsistência, tenta auto-corrigir antes do render ou aborta
com diagnóstico claro antes de gastar recursos de renderização.

Checks mínimos do viral-playbook (§8, docs/viral-playbook.md): gancho ≤2,6s sem
saudação, regras R1/R2/R3, título ≤50 chars, CTA final de palavra única, duração
na faixa (Shorts 75–120s, longo 1860–2760s), tema sem repetição em 60 dias,
thumbnail_frame0 presente, sem B-roll repetido e no máximo 1 print, tags no teto
e último bloco como ponte de loop. Implementados em `_checks_playbook_minimos`
(rodam sobre o roteiro autoral, antes da auditoria de nota) com auto-correção
quando segura; erros reprovam o render (shorts_maker.py dá sys.exit(4)).
==============================================================================
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import re
import unicodedata
from pathlib import Path
from typing import Any

import cv2
import numpy as np


# ==============================================================================
# CHECKS MÍNIMOS DO VIRAL-PLAYBOOK (§8, docs/viral-playbook.md)
# ==============================================================================
# Implementação determinística, sem API e sem IA. Reutiliza as funções que já
# existem (novela_regras_3d, shorts_regras, bancos/seo) e só usa fallback local
# quando o import falha. Erros reprovam o render; avisos não reprovam.

_PALAVRAS_POR_SEGUNDO = 3.4  # mesma heurística já usada na seção 3
_GANCHO_MAX_SEGUNDOS = 2.6
_SAUDACOES_GANCHO = (
    "olá", "ola", "oi", "bom dia", "boa tarde", "boa noite",
    "bem-vindo", "bem vindo", "bem-vinda", "bem vindos", "bem-vindos",
    "e aí", "e ai", "fala galera", "salve", "hey", "hello",
)
_MARCADORES_IMPACTO = (
    "você", "voce", "ninguém", "ninguem", "descubra", "imagine",
    "a verdade", "o segredo", "nunca", "ninguém te contou", "ninguem te contou",
    "o que ninguém", "o que ninguem", "você sabia", "voce sabia",
)
_CTA_RE = re.compile(
    r"\b(comenta|comente|curte|curta|deixa (?:o )?like|bate no like|"
    r"inscrev\w*|se inscrev\w*|compartilh\w*|"
    r"me\s+segue|segue\s+(?:o\s+canal|para|pra|aqui|l[aá]|a\s+gente|o\s+perfil)|siga|"
    r"ativ\w*\s+o\s+sininh\w*|clica\w*\s+no\s+sininh\w*)\b",
    re.IGNORECASE,
)
_TAGS_MAX_PLAYBOOK = 28
_TAG_MAX_CARACTERES = 60
_TAGS_TOTAL_MAX_CARACTERES = 460


def _texto_bloco(bloco: dict) -> str:
    return str(bloco.get("texto") or bloco.get("narracao") or "")


def _primeira_frase(texto: str) -> str:
    texto = re.sub(r"\s+", " ", str(texto or "")).strip()
    if not texto:
        return ""
    m = re.search(r"[.!?…]", texto)
    return texto[: m.end()].strip() if m else texto


def _eh_pergunta_ou_impacto(frase: str) -> bool:
    f = str(frase or "").strip().lower()
    if not f:
        return False
    if "?" in f or "!" in f:
        return True
    return any(m in f for m in _MARCADORES_IMPACTO)


def _tem_saudacao(texto: str) -> str | None:
    inicio = re.sub(r"\s+", " ", str(texto or "").strip().lower())
    primeiras = " ".join(inicio.split()[:4])
    for s in _SAUDACOES_GANCHO:
        if primeiras.startswith(s) or f" {s} " in f" {primeiras} ":
            return s
    return None


def _inferir_formato(midias: dict | None) -> tuple[str, bool]:
    """(formato, em_serie): 'short' | 'longo'."""
    m = midias or {}
    formato = str(m.get("formato") or m.get("tipo") or m.get("categoria") or "short").strip().lower()
    if formato in ("longo", "long", "longa", "video longo", "vídeo longo"):
        formato = "longo"
    else:
        formato = "short"
    total_partes = m.get("total_partes")
    try:
        em_serie = bool(m.get("serie") or m.get("em_serie") or (total_partes is not None and int(total_partes) > 1))
    except (TypeError, ValueError):
        em_serie = bool(m.get("serie") or m.get("em_serie"))
    return formato, em_serie


def _faixa_duracao(formato: str, em_serie: bool, tipo_esperado: str | None, midias: dict | None = None) -> tuple[float, float, str] | None:
    """Faixa de duração do viral-playbook §8 (decisão C2: faixa por formato).
    None = formato enigma (regras próprias)."""
    if tipo_esperado is not None:
        return None
    if formato == "longo":
        return (1860.0, 2760.0, "longo 1860–2760s")
    m = midias or {}
    fx = m.get("faixa_duracao")
    if isinstance(fx, (list, tuple)) and len(fx) == 2:
        try:
            return (float(fx[0]), float(fx[1]), f"Short {float(fx[0]):.0f}–{float(fx[1]):.0f}s (faixa do formato)")
        except (TypeError, ValueError):
            pass
    try:
        from robots.shorts_regras import FAIXAS_DURACAO_FORMATO as _FX
        _fn = str(m.get("formato") or "").strip().lower()
        if _fn in _FX:
            lo, hi = _FX[_fn]
            return (float(lo), float(hi), f"Short {float(lo):.0f}–{float(hi):.0f}s (formato {_fn})")
    except Exception:
        pass
    if em_serie:
        return (85.0, 120.0, "Short em série 85–120s")
    return (47.0, 120.0, "Short 47–120s (faixa ampla por formato)")


def _chave_tema_local(s: str) -> str:
    s = "".join(c for c in unicodedata.normalize("NFD", str(s).lower()) if unicodedata.category(c) != "Mn")
    s = re.sub(r"\b(parte|part)\s*\d+\b", "", s)
    return re.sub(r"[^a-z0-9]+", "", s)


def _tema_repetido_60d_local(termo: str) -> bool:
    """Fallback do check 6 quando shorts_regras não importa: lê content/historico-temas.json."""
    try:
        hist_path = Path(__file__).resolve().parent.parent / "content" / "historico-temas.json"
        dados = json.loads(hist_path.read_text(encoding="utf-8"))
        if not isinstance(dados, list):
            return False
        alvo = _chave_tema_local(termo)
        if not alvo:
            return False
        limite = _dt.datetime.now(_dt.timezone.utc) - _dt.timedelta(days=60)
        for h in reversed(dados):
            if (h.get("chave") or _chave_tema_local(h.get("tema", ""))) != alvo:
                continue
            quando = h.get("data") or h.get("publicado_em") or h.get("timestamp")
            if not quando:
                return True
            try:
                q = _dt.datetime.fromisoformat(str(quando).replace("Z", "+00:00"))
            except ValueError:
                return True
            if q.tzinfo is None:
                q = q.replace(tzinfo=_dt.timezone.utc)
            if q >= limite:
                return True
        return False
    except Exception:
        return False


def _formatar_titulo_local(titulo: str) -> str:
    """Fallback de formatar_titulo_viral_shorts_50chars (mesma regra)."""
    t = re.sub(r"#[A-Za-z0-9_]+", "", str(titulo or "")).strip()
    palavras = t.split()
    destaque = None
    for p in palavras:
        if len(p) >= 4 and p.lower() not in ("para", "sobre", "como", "onde", "quando"):
            destaque = p
            break
    if destaque:
        t = re.sub(rf"\b{re.escape(destaque)}\b", destaque.upper(), t, flags=re.IGNORECASE)
    if len(t) > 50:
        cortado = t[:50]
        t = cortado.rsplit(" ", 1)[0] if " " in cortado else cortado
    return t.strip()


def _cta_palavra_local(tema: str) -> str:
    """Fallback de gerar_cta_palavra_unica: devolve só a palavra única."""
    t = str(tema or "").lower()
    if "mãe" in t or "mae" in t:
        return "MÃE"
    if "heran" in t or "dinheiro" in t:
        return "HERANÇA"
    if "segredo" in t or "dna" in t:
        return "SEGREDO"
    if "acordo" in t or "contrato" in t:
        return "ACORDO"
    return "SIM"


def _validar_regras_roteiro_local(frases: list[str]) -> dict[str, Any]:
    """Fallback de MotorNovelaVisual3D.validar_regras_roteiro (R1/R2/R3)."""
    if not frases:
        return {"valido": False, "motivo": "Roteiro vazio"}
    primeira = (frases[0] or "").strip().lower()
    gatilhos_2p = ("você", "voce", "imagine", "pense", "olhe", "veja", "descubra")
    tem_2p = any(g in primeira for g in gatilhos_2p)
    curtas = [i + 1 for i, f in enumerate(frases) if len(str(f or "").split()) < 3]
    return {
        "valido": True,
        "regra_1_gancho": True,
        "regra_2_segunda_pessoa": tem_2p,
        "regra_3_todas_geram_imagem": not curtas,
        "frases_curtas": curtas,
    }


def _importar_funcoes_playbook() -> dict[str, Any]:
    """Importa as funções de regra existentes (com fallback local). Nunca levanta."""
    fns: dict[str, Any] = {}
    try:
        try:
            from robots.novela_regras_3d import MotorNovelaVisual3D as _M
            from robots.novela_regras_3d import formatar_titulo_viral_shorts_50chars as _FT
            from robots.novela_regras_3d import gerar_cta_palavra_unica as _CTA
        except ImportError:
            from novela_regras_3d import MotorNovelaVisual3D as _M  # type: ignore
            from novela_regras_3d import formatar_titulo_viral_shorts_50chars as _FT  # type: ignore
            from novela_regras_3d import gerar_cta_palavra_unica as _CTA  # type: ignore
        fns["validar_regras_roteiro"] = _M.validar_regras_roteiro
        fns["formatar_titulo"] = _FT
        fns["gerar_cta"] = _CTA
    except Exception:
        pass
    try:
        try:
            from robots.shorts_regras import ja_publicado as _JP
        except ImportError:
            from shorts_regras import ja_publicado as _JP  # type: ignore
        fns["ja_publicado"] = _JP
    except Exception:
        pass
    return fns


def _checks_playbook_minimos(
    termo: str,
    blocos: list[dict],
    midias: dict | None,
    auto_corrigir: bool,
    tipo_esperado: str | None,
    cenas_animadas: int = 0,
) -> tuple[list[str], list[str], list[str], list[dict]]:
    """Checks mínimos do viral-playbook §8. Retorna (erros, avisos, correcoes, checks).

    cenas_animadas>0 (motor 2D ativo): o vídeo não usa fotos/prints — o
    material são as cenas animadas do plano. Os checks de mídia legada
    (8: prints; 11: variedade) passam a contar as cenas animadas como
    material distinto; os checks de texto/roteiro não mudam.
    """
    erros: list[str] = []
    avisos: list[str] = []
    correcoes: list[str] = []
    checks: list[dict] = []
    midias = midias or {}
    if not blocos:
        return erros, avisos, correcoes, checks

    fns = _importar_funcoes_playbook()
    frases = [_texto_bloco(b) for b in blocos]
    formato, em_serie = _inferir_formato(midias)

    def _reg(n: int, nome: str, status: str, detalhe: str = "") -> None:
        checks.append({"check": n, "nome": nome, "status": status, "detalhe": detalhe})

    # -- Check 1: gancho (pergunta/afirmação de impacto, sem saudação, ≤2,6s) --
    saudacao = _tem_saudacao(frases[0])
    primeira = _primeira_frase(frases[0])
    dur_gancho = round(len(primeira.split()) / _PALAVRAS_POR_SEGUNDO, 1)
    if saudacao:
        erros.append(f"Check 1 (gancho): gancho começa com saudação ('{saudacao}'); comece direto com pergunta ou afirmação de impacto.")
        _reg(1, "gancho", "erro", f"saudação '{saudacao}'")
    else:
        st1 = "ok"
        if dur_gancho > _GANCHO_MAX_SEGUNDOS:
            avisos.append(f"Check 1 (gancho): gancho com ~{dur_gancho}s (>{_GANCHO_MAX_SEGUNDOS}s); encurte para até ~9 palavras.")
            st1 = "aviso"
        if not _eh_pergunta_ou_impacto(primeira):
            avisos.append("Check 1 (gancho): 1ª frase não é pergunta nem afirmação de impacto; prefira começar com pergunta direta.")
            st1 = "aviso"
        _reg(1, "gancho", st1, f"~{dur_gancho}s")

    # -- Check 2: regras R1/R2/R3 (novela_regras_3d.py:120) --
    validar = fns.get("validar_regras_roteiro") or _validar_regras_roteiro_local
    try:
        res2 = validar(frases)
    except Exception as e:
        res2 = {"valido": False, "motivo": f"validar_regras_roteiro falhou: {e}"}
    if not res2.get("valido", True):
        erros.append(f"Check 2 (regras R1/R2/R3): {res2.get('motivo') or 'roteiro inválido'}.")
        _reg(2, "regras R1/R2/R3", "erro", str(res2.get("motivo") or ""))
    else:
        st2 = "ok"
        if not res2.get("regra_2_segunda_pessoa", True):
            erros.append("Check 2 (R2): primeira frase sem 2ª pessoa ('você', 'imagine', 'descubra'...); o gancho precisa falar direto com quem assiste.")
            st2 = "erro"
        curtas = res2.get("frases_curtas")
        if curtas is None:
            curtas = [i + 1 for i, f in enumerate(frases) if len(str(f or "").split()) < 3]
        if res2.get("regra_3_todas_geram_imagem") is False or curtas:
            erros.append(f"Check 2 (R3): frase(s) sem ação visual (menos de 3 palavras): bloco(s) {curtas}.")
            st2 = "erro"
        _reg(2, "regras R1/R2/R3", st2, "")

    # -- Check 3: título ≤50 chars, sem hashtag, 1 palavra em caixa alta --
    titulo = str(midias.get("titulo_viral") or midias.get("titulo") or termo or "").strip()
    formatar = fns.get("formatar_titulo") or _formatar_titulo_local
    try:
        titulo_fmt = formatar(titulo)
    except Exception:
        titulo_fmt = _formatar_titulo_local(titulo)
    problemas_titulo: list[str] = []
    if len(titulo) > 50:
        problemas_titulo.append(f"{len(titulo)} caracteres (máximo 50)")
    if "#" in titulo:
        problemas_titulo.append("contém hashtag")
    if not any(p.isupper() and len(p) >= 3 for p in re.findall(r"[A-Za-zÀ-ÿ]+", titulo)):
        problemas_titulo.append("sem palavra em caixa alta")
    if problemas_titulo:
        if auto_corrigir and titulo_fmt and titulo_fmt != titulo:
            midias["titulo_viral"] = titulo_fmt
            if "titulo" in midias:
                midias["titulo"] = titulo_fmt
            correcoes.append(f"Check 3 (título): título reformatado para '{titulo_fmt}' ({'; '.join(problemas_titulo)}).")
            _reg(3, "título", "corrigido", titulo_fmt)
        else:
            erros.append(f"Check 3 (título): {'; '.join(problemas_titulo)}.")
            _reg(3, "título", "erro", "; ".join(problemas_titulo))
    else:
        _reg(3, "título", "ok", titulo)

    # -- Check 4: CTA final de palavra única; sem CTA no meio --
    cta_unica = _cta_palavra_local(termo)
    gerar_cta = fns.get("gerar_cta")
    if gerar_cta is not None:
        try:
            frase_cta = str(gerar_cta(termo))
            m_cta = re.search(r"Comenta\s+([A-Za-zÀ-ÿ]+)", frase_cta)
            if m_cta:
                cta_unica = m_cta.group(1).upper()
        except Exception:
            pass
    hit_meio = None
    for i, f in enumerate(frases[:-1]):
        m = _CTA_RE.search(f or "")
        if m:
            hit_meio = (i + 1, m.group(0))
            break
    if hit_meio:
        erros.append(f"Check 4 (CTA): CTA no meio do roteiro (bloco {hit_meio[0]}: '{hit_meio[1]}'); CTA só no final.")
        _reg(4, "CTA", "erro", f"bloco {hit_meio[0]}")
    else:
        ultimo = frases[-1] if frases else ""
        tem_cta_unica = bool(cta_unica) and re.search(rf"\b{re.escape(cta_unica)}\b", ultimo, re.IGNORECASE) is not None
        if tem_cta_unica:
            _reg(4, "CTA", "ok", f"palavra única '{cta_unica}'")
        elif _CTA_RE.search(ultimo or ""):
            avisos.append(f"Check 4 (CTA): CTA final com mais de uma palavra; prefira a palavra única '{cta_unica}'.")
            _reg(4, "CTA", "aviso", f"sugerido '{cta_unica}'")
        else:
            avisos.append("Check 4 (CTA): sem CTA no final do roteiro; os gatilhos serão injetados antes do render.")
            _reg(4, "CTA", "aviso", "sem CTA final")

    # -- Check 5: duração na faixa por formato (decisão C2) --
    pal_totais = sum(len(f.split()) for f in frases)
    dur_est = round(pal_totais / _PALAVRAS_POR_SEGUNDO, 1)
    faixa = _faixa_duracao(formato, em_serie, tipo_esperado, midias)
    if faixa is None:
        _reg(5, "duração", "ignorado", "formato enigma: vale a faixa 16–24s da seção 3")
    else:
        dmin, dmax, ddesc = faixa
        if dmin <= dur_est <= dmax:
            _reg(5, "duração", "ok", f"~{dur_est}s ({ddesc})")
        else:
            avisos.append(f"Check 5 (duração): ~{dur_est}s fora da faixa {ddesc}.")
            _reg(5, "duração", "aviso", f"~{dur_est}s")

    # -- Check 6: tema sem repetição nos últimos 60 dias (shorts_regras.py:99) --
    repetido = None
    ja_pub = fns.get("ja_publicado")
    if ja_pub is not None:
        try:
            repetido = ja_pub(termo, dias=60)
        except Exception:
            repetido = None
    if repetido is None and ja_pub is None:
        repetido = _tema_repetido_60d_local(termo)
    if repetido:
        titulo_rep = ""
        if isinstance(repetido, dict):
            titulo_rep = str(repetido.get("titulo") or repetido.get("tema") or "")
        erros.append(f"Check 6 (tema repetido): tema já publicado nos últimos 60 dias{(' (' + titulo_rep + ')') if titulo_rep else ''}; escolha outro tema.")
        _reg(6, "tema repetido", "erro", titulo_rep)
    else:
        _reg(6, "tema repetido", "ok", "")

    # -- Check 7: thumbnail_frame0 presente (gerada em shorts_maker.py 4b, antes da validação) --
    thumb = midias.get("thumbnail_frame0")
    if not thumb:
        erros.append("Check 7 (thumbnail): thumbnail_frame0 ausente; a thumbnail deve ser gerada antes do render.")
        _reg(7, "thumbnail", "erro", "ausente")
    elif not Path(str(thumb)).exists():
        erros.append(f"Check 7 (thumbnail): thumbnail_frame0 aponta para arquivo inexistente ({Path(str(thumb)).name}).")
        _reg(7, "thumbnail", "erro", "arquivo inexistente")
    else:
        _reg(7, "thumbnail", "ok", Path(str(thumb)).name)

    # -- Check 8: sem B-roll repetido; no máximo 1 print (prova social) --
    clipes = list(midias.get("clipes") or [])
    caminhos = []
    for c in clipes:
        arq = c.get("arquivo") if isinstance(c, dict) else c
        if arq:
            caminhos.append(str(arq))
    vistos: set[str] = set()
    dups: list[str] = []
    for p in caminhos:
        if p in vistos and p not in dups:
            dups.append(p)
        vistos.add(p)
    st8 = "ok"
    det8 = ""
    if dups:
        if auto_corrigir:
            unicos: list = []
            vistos2: set[str] = set()
            for c in clipes:
                arq = c.get("arquivo") if isinstance(c, dict) else c
                if arq and str(arq) in vistos2:
                    continue
                if arq:
                    vistos2.add(str(arq))
                unicos.append(c)
            midias["clipes"] = unicos
            correcoes.append(f"Check 8 (B-roll): clipe(s) repetido(s) removido(s) da lista ({len(clipes) - len(unicos)}).")
            st8 = "corrigido"
            det8 = ", ".join(Path(p).name for p in dups)
        else:
            erros.append(f"Check 8 (B-roll): clipe repetido no mesmo vídeo ({', '.join(Path(p).name for p in dups)}); cada clipe toca no máximo 1 vez.")
            st8 = "erro"
            det8 = "clipe repetido"
    n_prints = len(list(midias.get("prints_x") or [])) + len(list(midias.get("prints_reddit") or []))
    if n_prints > 1 and not cenas_animadas:
        erros.append(f"Check 8 (prova social): {n_prints} prints no Short; no máximo 1 prova social por Short.")
        st8 = "erro"
        det8 = f"{n_prints} prints"
    _reg(8, "B-roll/prints", st8, det8)

    # -- Check 9: tags no teto (≤28, ≤60 chars cada, ≤~460 totais) e alinhadas ao tema --
    tags_raw = list(midias.get("tags") or [])
    tags = [str(t).strip() for t in tags_raw if str(t).strip()]
    if not tags:
        tags_fix: list[str] = []
        try:
            try:
                from robots.agentes.bancos.seo import montar_tags as _MT
            except ImportError:
                from agentes.bancos.seo import montar_tags as _MT  # type: ignore
            tags_fix = list(_MT(termo))
        except Exception:
            tags_fix = []
        if tags_fix and auto_corrigir:
            midias["tags"] = tags_fix
            correcoes.append("Check 9 (tags): tags ausentes; montadas a partir do banco de SEO local.")
            _reg(9, "tags", "corrigido", f"{len(tags_fix)} tags")
        else:
            erros.append("Check 9 (tags): sem tags.")
            _reg(9, "tags", "erro", "sem tags")
    else:
        problemas_tags: list[str] = []
        if len(tags) > _TAGS_MAX_PLAYBOOK:
            problemas_tags.append(f"{len(tags)} tags (máximo {_TAGS_MAX_PLAYBOOK})")
        if any(len(t) > _TAG_MAX_CARACTERES for t in tags):
            problemas_tags.append(f"tag(s) com mais de {_TAG_MAX_CARACTERES} caracteres")
        if sum(len(t) for t in tags) > _TAGS_TOTAL_MAX_CARACTERES:
            problemas_tags.append(f"total de {sum(len(t) for t in tags)} caracteres (máximo ~{_TAGS_TOTAL_MAX_CARACTERES})")
        if any("#" in t for t in tags):
            problemas_tags.append("tag(s) com '#'")
        if problemas_tags:
            if auto_corrigir:
                fix = [t.replace("#", "").strip() for t in tags]
                fix = [(t[:_TAG_MAX_CARACTERES].rsplit(" ", 1)[0].strip() or t[:_TAG_MAX_CARACTERES]) for t in fix]
                fix = fix[:_TAGS_MAX_PLAYBOOK]
                while sum(len(t) for t in fix) > _TAGS_TOTAL_MAX_CARACTERES and len(fix) > 1:
                    fix.pop()
                midias["tags"] = fix
                correcoes.append(f"Check 9 (tags): tags ajustadas para o teto ({'; '.join(problemas_tags)}).")
                _reg(9, "tags", "corrigido", f"{len(fix)} tags")
            else:
                erros.append(f"Check 9 (tags): {'; '.join(problemas_tags)}.")
                _reg(9, "tags", "erro", "; ".join(problemas_tags))
        else:
            palavras_tema = {w for w in re.findall(r"[a-zà-ÿ]{4,}", str(termo or "").lower())}
            texto_tags = " ".join(tags).lower()
            if palavras_tema and not any(w in texto_tags for w in palavras_tema):
                avisos.append("Check 9 (tags): nenhuma tag relacionada ao tema; alinhe as tags com o tema do vídeo.")
                _reg(9, "tags", "aviso", "sem relação com o tema")
            else:
                _reg(9, "tags", "ok", f"{len(tags)} tags")

    # -- Check 10: último bloco é ponte de loop (suspenso, sem ponto final) --
    ultimo_texto = (frases[-1] if frases else "").strip()
    if not ultimo_texto:
        _reg(10, "ponte de loop", "ok", "último bloco vazio (coberto por outros checks)")
    elif ultimo_texto.endswith((".", ";")):
        if auto_corrigir:
            novo = ultimo_texto.rstrip(".!;:") + ","
            blocos[-1]["texto"] = novo
            if "narracao" in blocos[-1]:
                blocos[-1]["narracao"] = novo
            correcoes.append("Check 10 (ponte de loop): final do último bloco convertido para vírgula (entonação suspensa, emenda com o Bloco 1).")
            _reg(10, "ponte de loop", "corrigido", novo[-40:])
        else:
            erros.append("Check 10 (ponte de loop): último bloco termina com ponto final; use vírgula/reticências para manter a entonação suspensa e emendar com o Bloco 1.")
            _reg(10, "ponte de loop", "erro", "termina com ponto final")
    elif ultimo_texto.endswith("!"):
        avisos.append("Check 10 (ponte de loop): último bloco termina com '!'; prefira vírgula/reticências para a ponte de loop.")
        _reg(10, "ponte de loop", "aviso", "termina com '!'")
    else:
        _reg(10, "ponte de loop", "ok", ultimo_texto[-40:])

    # -- Check 11: variedade visual mínima (2026-12-06) — card único REPROVADO --
    _distintos_v: set[str] = set()
    for _chave_m in ("fotos", "clipes", "cartoes", "imagens", "fotos_extras"):
        for _it_m in (midias.get(_chave_m) or []):
            _arq_m = _it_m.get("arquivo") if isinstance(_it_m, dict) else _it_m
            _arq_m = _it_m.get("path") if isinstance(_it_m, dict) and not _arq_m else _arq_m
            if _arq_m:
                _distintos_v.add(str(_arq_m))
    if cenas_animadas:
        # Caminho animado 2D: cada cena animada é 1 material visual distinto.
        _distintos_v |= {f"animacao2d_cena_{i}" for i in range(int(cenas_animadas))}
    _cenas_nec_v = max(len(blocos), int(dur_est / 4.0) + 1)
    if len(_distintos_v) < 4:
        erros.append(f"Check 11 (variedade visual): só {len(_distintos_v)} material(is) distinto(s) — Short de card único é reprovado (mínimo 4).")
        _reg(11, "variedade visual", "erro", f"{len(_distintos_v)} distintos")
    elif len(_distintos_v) < _cenas_nec_v:
        erros.append(f"Check 11 (variedade visual): {len(_distintos_v)} material(is) distinto(s) para {_cenas_nec_v} cena(s) necessárias (faltou_material).")
        _reg(11, "variedade visual", "erro", f"{len(_distintos_v)}/{_cenas_nec_v}")
    else:
        _reg(11, "variedade visual", "ok", f"{len(_distintos_v)} distintos / {_cenas_nec_v} cenas")

    # -- Check 12: nenhum trecho parado >3 s (heurística pré-render) --
    # Trecho parado ≈ duração média por material distinto. Drama/vlog usam
    # planos longos com push-in (movimento, não estático) — teto de 30 s.
    _formato_nicho = str(midias.get("formato") or "").strip().lower()
    _media_por_material = dur_est / max(1, len(_distintos_v))
    _teto_parado = 30.0 if _formato_nicho in ("drama", "vlog") else 3.0
    if _media_por_material > _teto_parado:
        erros.append(f"Check 12 (trecho parado): ~{_media_por_material:.1f}s por material distinto (teto {_teto_parado:.0f}s); cada material precisa trocar antes disso.")
        _reg(12, "trecho parado", "erro", f"~{_media_por_material:.1f}s/material")
    else:
        _reg(12, "trecho parado", "ok", f"~{_media_por_material:.1f}s/material")

    # -- Check 13: enigma ≤5 s (constante do renderizador + enigma é 1 batida) --
    try:
        from robots.shorts_regras import ENIGMA_MAX_S as _ENIGMA_MAX
        if float(_ENIGMA_MAX) > 5.0:
            erros.append(f"Check 13 (enigma): ENIGMA_MAX_S={_ENIGMA_MAX}s (máximo 5 s).")
            _reg(13, "enigma ≤5s", "erro", f"ENIGMA_MAX_S={_ENIGMA_MAX}")
        elif tipo_esperado is not None and len(blocos) < 4:
            erros.append("Check 13 (enigma): enigma com menos de 4 blocos — o enigma é 1 batida de até 5 s, nunca o vídeo inteiro.")
            _reg(13, "enigma ≤5s", "erro", f"{len(blocos)} blocos")
        else:
            _reg(13, "enigma ≤5s", "ok", f"ENIGMA_MAX_S={_ENIGMA_MAX}s")
    except ImportError:
        _reg(13, "enigma ≤5s", "aviso", "constante não verificada")

    # -- Check 15: interatividade (2026-12-06, docs/padroes-virais.md) --
    # Comentários vêm de debate/cliffhanger, não de pedido genérico: o roteiro
    # precisa conter o gatilho de interatividade do seu formato. É AVISO (a
    # seção 3 injeta o CTA antes do render); vira erro só se nem a injeção
    # existir. O validador não bloqueia por falta de gatilho — registra.
    try:
        from robots.roteiro_nicho import interacao_para_formato as _int_nc
        _int_fmt = _int_nc(str(midias.get("formato") or "narracao"))
        _gatilho_int = str(_int_fmt.get("gatilho") or "").strip().lower()
        _txt_all_int = " ".join(frases).lower()
        _tem_gatilho = bool(_gatilho_int) and _gatilho_int in _txt_all_int
        _tem_generico = any(
            g in _txt_all_int
            for g in ("comenta", "parte 2", "sim ou não", "real or trick", "real ou truque", "?")
        )
        if _tem_gatilho or _tem_generico:
            _reg(15, "interatividade", "ok", _int_fmt.get("tipo", ""))
        else:
            avisos.append(
                f"Check 15 (interatividade): roteiro sem o gatilho de debate/cliffhanger "
                f"do formato ('{_int_fmt.get('gatilho')}'); o CTA será injetado antes do render."
            )
            _reg(15, "interatividade", "aviso", f"falta '{_int_fmt.get('gatilho')}'")
    except ImportError:
        _reg(15, "interatividade", "aviso", "não verificado")

    return erros, avisos, correcoes, checks


# Mapeamento semântico: palavras-chave no roteiro/tema -> tipo de enigma visual obrigatório
_MAPA_SEMANTICO_ENIGMA = {
    "radar": "radar_tatico",
    "relógio": "grade_relogios",
    "relogio": "grade_relogios",
    "hora": "grade_relogios",
    "câmera": "cameras_cctv",
    "camera": "cameras_cctv",
    "cctv": "cameras_cctv",
    "vigilância": "cameras_cctv",
    "código": "codigo_cripto",
    "codigo": "codigo_cripto",
    "cripto": "codigo_cripto",
    "cifra": "codigo_cripto",
    "cadeado": "cadeados_biometria",
    "bunker": "portas_bunker",
    "porta": "portas_bunker",
    "dossiê": "dossie_erro_logico",
    "dossie": "dossie_erro_logico",
    "arquivo": "dossie_erro_logico",
    "documento": "dossie_erro_logico",
    "cia": "dossie_erro_logico",
    "laser": "ilusao_linhas",
    "feixe": "ilusao_linhas",
    "paralelo": "ilusao_linhas",
    "linhas": "ilusao_linhas",
    "linha": "ilusao_linhas",
    "curva": "ilusao_linhas",
    "espelho": "relogio_reflexo",
    "reflexo": "relogio_reflexo",
    "matriz": "matriz_confusao",
}


def detectar_tipo_enigma_esperado(termo: str, texto_roteiro: str) -> str | None:
    """Identifica deterministicamente o tipo de teste visual esperado pelo roteiro."""
    # Se já foi definido explicitamente nas variáveis de ambiente, respeita com prioridade máxima
    env_tipo = (os.environ.get("VIDEO_MAKER_ENIGMA_TIPO") or "").strip()
    if env_tipo:
        return env_tipo

    base = f"{termo} {texto_roteiro}".lower()
    for chave, tipo_enigma in _MAPA_SEMANTICO_ENIGMA.items():
        # Palavra-chave só vale no INÍCIO de palavra (2026-12-06): o match
        # por substring casava "porta" dentro de "importante" e transformava
        # qualquer roteiro de drama com "reunião importante" num enigma
        # "portas_bunker" — o que gerava PNGs de enigma e colocava o
        # avaliador em modo-enigma (frame 0 comparado com o enigma).
        if re.search(r"(?<![a-zà-ÿ])" + re.escape(chave), base):
            # Trava para o canal jhonatansatiro1: nunca inferir radar_tatico se não foi explicitamente solicitado
            if tipo_enigma == "radar_tatico" and os.environ.get("VIDEO_MAKER_CHANNEL") == "jhonatansatiro1":
                continue
            return tipo_enigma
    if any(k in base for k in ("enigma", "teste visual", "ache o erro", "99%", "1%", "anomalia", "falha oculta", "óptico", "óptica")):
        return "auto"
    return None


def _imagem_valida(caminho: str | Path | None, rejeitar_fundo_branco: bool = False) -> tuple[bool, str]:
    """Verifica se a imagem existe, tem resolução HD mínima, nitidez real (sem borrão) e sem fundo branco/UI."""
    if not caminho:
        return False, "caminho vazio"
    p = Path(caminho)
    if not p.exists():
        return False, f"arquivo inexistente: {p.name}"
    if p.stat().st_size < 15000:
        return False, f"arquivo muito pequeno ({p.stat().st_size} bytes)"
    img = cv2.imread(str(p))
    if img is None or img.size == 0:
        return False, "falha ao decodificar imagem no OpenCV"
    h_im, w_im = img.shape[:2]
    if rejeitar_fundo_branco and (w_im < 600 or h_im < 400):
        return False, f"baixa resolução ({w_im}x{h_im})"
    # Verifica se a imagem não é totalmente monocromática (tela preta ou branca)
    std_val = float(np.std(img))
    if std_val < 12.0:
        return False, f"imagem sem contraste/vazia (desvio padrão={std_val:.2f})"
    if rejeitar_fundo_branco:
        cinza = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        # Rejeita imagens borradas/pixeladas usando variância do Laplaciano
        nitidez = float(cv2.Laplacian(cinza, cv2.CV_64F).var())
        if nitidez < 45.0:
            return False, f"imagem borrada/baixa nitidez (laplaciano={nitidez:.1f})"
        # Calcula proporção de pixels muito claros (>235 em RGB) que indicam screenshot de navegador/UI branca
        prop_branco = float(np.mean(cinza > 235))
        if prop_branco > 0.35:
            return False, f"excesso de fundo branco/UI ({prop_branco*100:.1f}%)"
    return True, "OK"


def validar_material_pre_render(
    termo: str,
    blocos: list[dict],
    pasta_trabalho: Path,
    midias: dict | None = None,
    auto_corrigir: bool = True,
    cenas_animadas: int = 0,
    duracao_real_s: float | None = None,
) -> dict[str, Any]:
    """
    Executa auditoria completa do material ANTES de iniciar a renderização do vídeo.
    Retorna {"aprovado": bool, "erros": list[str], "avisos": list[str], "correcoes": list[str]}.

    cenas_animadas>0 (motor 2D ativo): os checks de mídia legada (prints,
    variedade de fotos) contam as cenas animadas como material — ver
    `_checks_playbook_minimos`.
    duracao_real_s: duração real da narração (o TTS já rodou); quando
    informada, substitui a estimativa por palavras na nota prevista.
    """
    erros: list[str] = []
    avisos: list[str] = []
    correcoes: list[str] = []
    _checks6: list[dict] = []
    midias = midias or {}

    texto_completo = " ".join(str(b.get("texto") or b.get("narracao") or "") for b in (blocos or []))
    tipo_esperado = detectar_tipo_enigma_esperado(termo, texto_completo)

    # 1. Validação do Teste Visual / Enigma (se o roteiro exige um desafio visual)
    if tipo_esperado is not None:
        env_enigma = str(os.environ.get("VIDEO_MAKER_ENIGMA_IMG") or "").strip()
        env_reveal = str(os.environ.get("VIDEO_MAKER_REVEAL_IMG") or "").strip()

        ok_en, msg_en = _imagem_valida(env_enigma)
        ok_rv, msg_rv = _imagem_valida(env_reveal)

        if not ok_en or not ok_rv:
            if auto_corrigir:
                try:
                    from robots.gerador_enigma_visual import preparar_enigma_para_tema
                except ImportError:
                    from gerador_enigma_visual import preparar_enigma_para_tema  # type: ignore

                tipo_forcado = None if tipo_esperado == "auto" else tipo_esperado
                info_en = preparar_enigma_para_tema(
                    termo=termo,
                    pasta_saida=pasta_trabalho,
                    tipo_forcado=tipo_forcado,
                    dificuldade_forcada=os.environ.get("VIDEO_MAKER_ENIGMA_DIFICULDADE") or "extremo",
                    canal_id=os.environ.get("VIDEO_MAKER_CHANNEL") or "jhonatansatiro1",
                    registrar_aprendizado=False,
                )
                # Fallback garantido caso tipo_forcado ou tema não gere na primeira tentativa
                if not info_en:
                    fb_tipo = "ilusao_linhas" if os.environ.get("VIDEO_MAKER_CHANNEL") == "jhonatansatiro1" else "radar_tatico"
                    info_en = preparar_enigma_para_tema(
                        termo="ilusao de optica militar" if fb_tipo == "ilusao_linhas" else "radar tatico militar",
                        pasta_saida=pasta_trabalho,
                        tipo_forcado=fb_tipo,
                        dificuldade_forcada="extremo",
                        canal_id=os.environ.get("VIDEO_MAKER_CHANNEL") or "jhonatansatiro1",
                        registrar_aprendizado=False,
                    )
                if info_en:
                    os.environ["VIDEO_MAKER_ENIGMA_IMG"] = info_en["enigma_img"]
                    os.environ["VIDEO_MAKER_REVEAL_IMG"] = info_en["reveal_img"]
                    env_enigma = info_en["enigma_img"]
                    env_reveal = info_en["reveal_img"]
                    # Na validação de imagem de enigma gerado localmente, não exige >15KB nem anti-fundo branco
                    ok_en = bool(env_enigma and Path(env_enigma).exists() and Path(env_enigma).stat().st_size > 2000)
                    msg_en = "OK" if ok_en else "falha ao gerar enigma_img"
                    ok_rv = bool(env_reveal and Path(env_reveal).exists() and Path(env_reveal).stat().st_size > 2000)
                    msg_rv = "OK" if ok_rv else "falha ao gerar reveal_img"
                    correcoes.append(f"Enigma '{info_en.get('enigma_tipo')}' gerado automaticamente antes do render.")

        if not ok_en:
            erros.append(f"Imagem do teste visual inválida/ausente: {msg_en}")
        if not ok_rv:
            erros.append(f"Imagem de revelação do teste inválida/ausente: {msg_rv}")

        # Verifica se a imagem de teste e a de revelação são realmente diferentes (se houver revelação)
        if ok_en and ok_rv:
            img_a = cv2.imread(env_enigma)
            img_b = cv2.imread(env_reveal)
            if img_a is not None and img_b is not None:
                if img_a.shape == img_b.shape:
                    diff = float(np.mean(np.abs(img_a.astype(np.float32) - img_b.astype(np.float32))))
                    if diff < 0.5:
                        erros.append("A imagem do teste e a imagem de revelação são idênticas (sem destaque da resposta).")

    # 2. Validação & Limpeza Cirúrgica das Mídias Coletadas (Fotos & Clipes de apoio)
    fotos_originais = list(midias.get("fotos", []))
    fotos_limpas = []
    for f in fotos_originais:
        arq = f.get("arquivo") if isinstance(f, dict) else f
        ok_f, msg_f = _imagem_valida(arq, rejeitar_fundo_branco=True)
        if ok_f:
            fotos_limpas.append(f)
        else:
            avisos.append(f"Foto removida antes do render (inválida/fundo branco): {Path(str(arq)).name if arq else '?'} ({msg_f})")

    if len(fotos_limpas) < len(fotos_originais) and auto_corrigir:
        midias["fotos"] = fotos_limpas
        correcoes.append(f"Expurgadas {len(fotos_originais) - len(fotos_limpas)} foto(s) com fundo branco ou corrompida(s) antes do render.")

    fotos_validas = len(fotos_limpas)

    clipes_originais = list(midias.get("clipes", []))
    clipes_limpos = []
    for c in clipes_originais:
        arq = c.get("arquivo") if isinstance(c, dict) else c
        if arq and Path(arq).exists() and Path(arq).stat().st_size > 20_000:
            clipes_limpos.append(c)
        else:
            avisos.append(f"Clipe removido antes do render (vazio/inexistente): {Path(str(arq)).name if arq else '?'}")

    if len(clipes_limpos) < len(clipes_originais) and auto_corrigir:
        midias["clipes"] = clipes_limpos
        correcoes.append(f"Removidos {len(clipes_originais) - len(clipes_limpos)} clipe(s) inválido(s) da lista de render.")

    clipes_validos = len(clipes_limpos)

    if fotos_validas == 0 and clipes_validos == 0 and tipo_esperado is None:
        erros.append("Nenhuma foto ou clipe válido encontrado para compor as cenas do vídeo.")
    elif fotos_validas < 2 and tipo_esperado is None:
        avisos.append(f"Poucas fotos válidas coletadas ({fotos_validas}).")

    # 2.5. Checks mínimos do viral-playbook (§8) — validam o roteiro autoral
    _e6, _a6, _c6, _checks6 = _checks_playbook_minimos(termo, blocos, midias, auto_corrigir, tipo_esperado,
                                                       cenas_animadas=cenas_animadas)
    erros.extend(_e6)
    avisos.extend(_a6)
    correcoes.extend(_c6)

    # 2.6. Suficiência de material (2026-12-06): se o suficiencia.json já
    # existe e marca faltou_material, o pré-render REPROVA — nunca renderizar
    # um Short sabendo que falta material.
    try:
        _suf_pre = json.loads((pasta_trabalho / "materiais" / "suficiencia.json").read_text(encoding="utf-8"))
        if _suf_pre.get("faltou_material") is True:
            erros.append(
                f"Suficiência de material: faltou_material=true "
                f"({_suf_pre.get('midias_disponiveis')} distinta(s) para {_suf_pre.get('cenas_necessarias')} cena(s))."
            )
    except Exception:
        pass

    # 3. Auditoria de Qualidade & Simulação de Nota Pré-Render (0 a 100)
    nota_prevista = 100.0
    if not blocos or len(blocos) < 2:
        erros.append("Roteiro insuficiente (menos de 2 blocos narrativos).")
        nota_prevista = 0.0
    else:
        txt_low = texto_completo.lower()
        tem_like = any(k in txt_low for k in ("like", "gostei", "curte", "curtida"))
        tem_insc = any(k in txt_low for k in ("inscrev", "segue", "seguir", "subscribe"))
        tem_coment = any(k in txt_low for k in ("coment", "responda", "escreve", "diz aí", "confessa"))
        tem_especifico = any(k in txt_low for k in ("topo", "base", "esquerda", "direita", "onde", "qual", "local"))

        # Auto-injeção de gatilhos ausentes no roteiro antes do render para garantir nota máxima
        if auto_corrigir and blocos:
            ultimo_bloco = blocos[-1]
            txt_ult = str(ultimo_bloco.get("texto") or ultimo_bloco.get("narracao") or "").strip()
            adicoes = []
            if not tem_like:
                adicoes.append("Bate no like agora")
                tem_like = True
            if not tem_insc:
                adicoes.append("se inscreve no canal para o próximo desafio")
                tem_insc = True
            if not tem_coment:
                adicoes.append("e comenta onde você viu o erro!")
                tem_coment = True
                tem_especifico = True
            elif not tem_especifico:
                adicoes.append("e diz onde estava o erro!")
                tem_especifico = True
            if adicoes:
                novo_ult = f"{txt_ult.rstrip('.!')} {', '.join(adicoes)}.".strip()
                ultimo_bloco["texto"] = novo_ult
                if "narracao" in ultimo_bloco:
                    ultimo_bloco["narracao"] = novo_ult
                correcoes.append(f"Gatilhos de retenção/CTA injetados automaticamente antes do render: {', '.join(adicoes)}")

        if not tem_like:
            nota_prevista -= 5.0
            avisos.append("Roteiro sem menção explícita de 'like' antes do render.")
        if not tem_insc:
            nota_prevista -= 5.0
            avisos.append("Roteiro sem chamada de inscrição antes do render.")
        if not tem_coment:
            nota_prevista -= 5.0
            avisos.append("Roteiro sem chamada de comentário.")
        elif not tem_especifico:
            nota_prevista -= 3.0
            avisos.append("Chamada de comentário genérica (sem pergunta específica).")

        # Checagem de velocidade do gancho (Bloco 1 ideal <= 12 palavras / <= 3.5s)
        pal_b1 = len(str(blocos[0].get("texto") or "").split())
        if pal_b1 > 14:
            nota_prevista -= 6.0
            avisos.append(f"Gancho inicial longo ({pal_b1} palavras); ideal <= 12 para retenção nos 3 primeiros segundos.")

        # Checagem de duração estimada (faixa do viral-playbook §8; o formato
        # enigma mantém o ideal antigo de 16–24s, tratado aqui pela faixa None)
        pal_totais = sum(len(str(b.get("texto") or "").split()) for b in blocos)
        # Duração REAL da narração (o TTS já rodou antes do validador): a
        # estimativa por palavras (3,4 p/s) erra ~11 s no drama (Kokoro com
        # pausas de 0,5 s ≈ 2,5 p/s) e derrubava a nota prevista para 94.
        dur_est = round(float(duracao_real_s), 1) if duracao_real_s else round(pal_totais / 3.4, 1)
        _formato3, _serie3 = _inferir_formato(midias)
        _faixa3 = _faixa_duracao(_formato3, _serie3, tipo_esperado, midias)
        if _faixa3 is not None:
            _dmin3, _dmax3, _ddesc3 = _faixa3
            if dur_est < _dmin3 or dur_est > _dmax3:
                nota_prevista -= 6.0
                avisos.append(f"Duração estimada ({dur_est}s) fora da faixa {_ddesc3}.")
        elif dur_est > 32.0:
            # Formato sem faixa (enigma): o ideal antigo era 16-24s, mas o
            # Short atual do playbook usa a faixa por formato (47–120s) — só
            # penaliza fora disso.
            if dur_est < 47.0 or dur_est > 120.0:
                nota_prevista -= 6.0
                avisos.append(f"Duração estimada ({dur_est}s) fora da faixa do Short (47-120s).")

    # 4. Checklist Cirúrgico de Ativos de Áudio, Legendas, Thumbnail e Trilha Sonora
    voz_path = pasta_trabalho / "shorts-voice.mp3"
    if not voz_path.exists():
        voz_path = pasta_trabalho / "materiais" / "shorts-voice.mp3"
    if voz_path.exists():
        if voz_path.stat().st_size < 10_000:
            erros.append("Arquivo de narração (shorts-voice.mp3) corrompido ou muito pequeno (<10KB).")
            nota_prevista -= 15.0
    else:
        avisos.append("Áudio de narração ainda não localizado no disco antes do render.")

    thumb_f0 = midias.get("thumbnail_frame0")
    if thumb_f0:
        ok_th, msg_th = _imagem_valida(thumb_f0, rejeitar_fundo_branco=False)
        if not ok_th:
            avisos.append(f"Thumbnail Frame 0 inválida ({msg_th}).")
            nota_prevista -= 3.0

    # 5. Checagem de Alinhamento Semântico da Revelação (garante imagem vinculada para qualquer teste visual)
    if tipo_esperado is not None:
        enigma_img_p = str(os.environ.get("VIDEO_MAKER_ENIGMA_IMG") or "").strip()
        if not enigma_img_p or not Path(enigma_img_p).exists():
            erros.append(f"Enigma visual ({tipo_esperado}) exigido pelo roteiro não está vinculado em VIDEO_MAKER_ENIGMA_IMG.")
            nota_prevista -= 20.0

    # 6. Harmonização final da ponte de loop: a injeção de gatilhos da seção 3
    # termina o último bloco com '.'; a ponte de loop exige entonação suspensa.
    if blocos and auto_corrigir:
        _ult = blocos[-1]
        _txt_fim = str(_ult.get("texto") or _ult.get("narracao") or "").rstrip()
        if _txt_fim.endswith("."):
            _novo_fim = _txt_fim.rstrip(".!;:") + ","
            _ult["texto"] = _novo_fim
            if "narracao" in _ult:
                _ult["narracao"] = _novo_fim
            correcoes.append("Ponte de loop: final do último bloco convertido para vírgula após a injeção de gatilhos.")

    nota_prevista = max(0.0, min(100.0, round(nota_prevista, 1)))

    return {
        "aprovado": len(erros) == 0 and nota_prevista >= 95.0,
        "nota_prevista": nota_prevista,
        "tipo_enigma_esperado": tipo_esperado,
        "fotos_validas": fotos_validas,
        "clipes_validos": clipes_validos,
        "erros": erros,
        "avisos": avisos,
        "correcoes": correcoes,
        "checks_playbook": _checks6,
    }
