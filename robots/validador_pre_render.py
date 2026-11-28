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
==============================================================================
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import cv2
import numpy as np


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
        if chave in base:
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
) -> dict[str, Any]:
    """
    Executa auditoria completa do material ANTES de iniciar a renderização do vídeo.
    Retorna {"aprovado": bool, "erros": list[str], "avisos": list[str], "correcoes": list[str]}.
    """
    erros: list[str] = []
    avisos: list[str] = []
    correcoes: list[str] = []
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

        # Checagem de duração estimada (ideal 15s a 24s)
        pal_totais = sum(len(str(b.get("texto") or "").split()) for b in blocos)
        dur_est = round(pal_totais / 3.4, 1)
        if dur_est > 32.0:
            nota_prevista -= 6.0
            avisos.append(f"Duração estimada longa ({dur_est}s); ideal para retenção máxima é 16s-24s.")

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
    }
