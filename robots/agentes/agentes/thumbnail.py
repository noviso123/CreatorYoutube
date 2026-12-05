"""Agente Thumbnail — 3 frames de thumbnail (gancho visual).

100% determinístico, em Python puro: headline por templates fixos
(escolha estável pelo tema) e 3 frames (0s, 1s e 2s) com descrição,
texto na tela (máx. 4 palavras) e emoção, por regras fixas. Tenta
primeiro o template determinístico de ``compat`` (perfil "padrao");
qualquer falha cai para o gerador local. Nunca há chamada externa.

Autonomia: valida a própria saída item a item (headline presente,
exatamente 3 frames, cada frame com tempo, descrição e texto) e
repara o que faltar — sem tema, usa o tema padrão e registra
``"recuperado": true``.
"""
from __future__ import annotations

import hashlib
import re

from .base import AgenteBase, TEMA_PADRAO

try:  # interface nova (núcleo reescrito em paralelo)
    from ..compat import chamar_agente_json
except Exception:  # pragma: no cover - compat antiga / outro layout
    try:
        from robots.agentes.compat import chamar_agente_json  # type: ignore
    except Exception:
        try:
            from agentes.compat import chamar_agente_json  # type: ignore
        except Exception:
            chamar_agente_json = None  # type: ignore

# Aprendizado (banco robots/agentes/bancos/aprendizado.py): usa headline-
# modelo aprendida. Ausência não quebra nada.
try:
    from ..bancos.aprendizado import headlines_modelo as _headlines_modelo  # type: ignore
except Exception:
    try:
        from robots.agentes.bancos.aprendizado import headlines_modelo as _headlines_modelo  # type: ignore
    except Exception:
        _headlines_modelo = None  # type: ignore

# Banco de SEO expandido (15 headlines, memória de uso): a headline
# passa a ser montada por ``montar_headline_thumb_variada`` em vez de
# 5 modelos fixos. Ausência do banco não quebra nada — cai para os
# modelos inline abaixo.
try:
    from ..bancos import montar_headline_thumb_variada as _montar_headline_variada  # type: ignore
    from ..bancos import nicho_do_canal as _nicho_do_canal  # type: ignore
    from ..bancos import registrar_uso as _registrar_uso  # type: ignore
except Exception:
    try:
        from robots.agentes.bancos import montar_headline_thumb_variada as _montar_headline_variada  # type: ignore
        from robots.agentes.bancos import nicho_do_canal as _nicho_do_canal  # type: ignore
        from robots.agentes.bancos import registrar_uso as _registrar_uso  # type: ignore
    except Exception:
        _montar_headline_variada = None  # type: ignore
        _nicho_do_canal = None  # type: ignore
        _registrar_uso = None  # type: ignore

_MODELOS_HEADLINE = [
    "{curto} REVELADO",
    "A VERDADE SOBRE {curto}",
    "{curto}: NINGUÉM TE CONTOU",
    "O SEGREDO DE {curto}",
    "{curto} — IMPOSSÍVEL IGNORAR",
]

_FRAMES_FIXOS: list[dict] = [
    {
        "frame": 1, "tempo": "0s",
        "descricao": "Close no rosto do apresentador, olhar direto para a câmera, fundo escuro com luz dramática.",
        "texto": "OLHA ISSO", "emocao": "curiosidade",
    },
    {
        "frame": 2, "tempo": "1s",
        "descricao": "Imagem do tema em destaque, com contraste alto e um elemento misterioso em primeiro plano.",
        "texto": "A VERDADE", "emocao": "surpresa",
    },
    {
        "frame": 3, "tempo": "2s",
        "descricao": "Documento ou evidência do tema em close, com zoom lento e vinheta escura nas bordas.",
        "texto": "PROVA REAL", "emocao": "suspense",
    },
]

# Pool de frames: 3 são escolhidos por hash estável do tema (rotação),
# então vídeos de temas diferentes não repetem sempre os mesmos 3.
# "texto" tem no máximo 4 palavras (regra da thumbnail).
_FRAMES_POOL: list[dict] = [
    {
        "tempo": "0s",
        "descricao": "Close no rosto do apresentador, olhar direto para a câmera, fundo escuro com luz dramática.",
        "texto": "OLHA ISSO", "emocao": "curiosidade",
    },
    {
        "tempo": "1s",
        "descricao": "Imagem do tema em destaque, com contraste alto e um elemento misterioso em primeiro plano.",
        "texto": "A VERDADE", "emocao": "surpresa",
    },
    {
        "tempo": "2s",
        "descricao": "Documento ou evidência do tema em close, com zoom lento e vinheta escura nas bordas.",
        "texto": "PROVA REAL", "emocao": "suspense",
    },
    {
        "tempo": "0s",
        "descricao": "Arquivo antigo aberto sobre a mesa, luz de lanterna revelando um trecho sublinhado.",
        "texto": "O ARQUIVO", "emocao": "mistério",
    },
    {
        "tempo": "1s",
        "descricao": "Mapa ou foto antiga do tema com um círculo vermelho marcando o detalhe central.",
        "texto": "REPARA AQUI", "emocao": "atenção",
    },
    {
        "tempo": "2s",
        "descricao": "Apresentador apontando para o documento na tela, expressão de espanto, fundo desfocado.",
        "texto": "NINGUÉM VIU", "emocao": "espanto",
    },
]


_STOPWORDS_HEADLINE = {
    "o", "a", "os", "as", "um", "uma", "de", "do", "da", "dos", "das",
    "em", "no", "na", "nos", "nas", "para", "por", "com", "sem", "que",
    "se", "e", "ou", "como", "sobre", "entre", "ao", "aos",
}


def _curto(tema: str) -> str:
    """Tema curto (até 3 palavras de conteúdo) para a headline, em maiúsculas."""
    palavras = [
        p for p in re.findall(r"[\wÀ-ÿ-]+", tema)
        if p.lower() not in _STOPWORDS_HEADLINE
    ]
    return " ".join(palavras[:3]).upper() or "MISTÉRIO"


def _gerar_local(tema: str, titulo: str, canal: str = "") -> dict:
    """Headline por modelo variado + 3 frames rotacionados por hash do tema.

    Sem o banco, cai para os 5 modelos inline e os 3 frames fixos.
    """
    nicho = _nicho_do_canal(canal) if callable(_nicho_do_canal) and canal else "geral"
    if callable(_montar_headline_variada):
        headline = _montar_headline_variada(tema, semente=0, nicho=nicho, canal=canal or None)
    else:
        indice = int(hashlib.md5(tema.encode("utf-8")).hexdigest(), 16)
        headline = _MODELOS_HEADLINE[indice % len(_MODELOS_HEADLINE)].format(curto=_curto(tema))
    if canal and callable(_registrar_uso):
        _registrar_uso(canal, "headline", headline)
    indice = int(hashlib.md5(tema.encode("utf-8")).hexdigest(), 16)
    escolhidos = [_FRAMES_POOL[(indice + k) % len(_FRAMES_POOL)] for k in range(3)]
    frames = [
        {
            "frame": i + 1,
            "tempo": f"{i}s",
            "descricao": f["descricao"],
            "imagem": f["descricao"],
            "texto": f["texto"],
            "emocao": f["emocao"],
        }
        for i, f in enumerate(escolhidos)
    ]
    return {
        "headline": headline,
        "frames": frames,
        "thumbnail": {"imagem": frames[1]["descricao"], "texto": headline},
    }


def _aplicar_headline_aprendida(resultado: dict, entrada: dict) -> bool:
    """Substitui a headline por modelo aprendido (se houver).

    Os modelos trazem ``{curto}`` (tema curto do vídeo novo, em
    maiúsculas — mesma regra de ``_curto``); a escolha é determinística
    por hash do tema. A headline fica com no máximo 6 palavras.
    Sincroniza o dict ``thumbnail`` quando presente. Sem aprendizado,
    não muda nada. Devolve True quando aplicou.
    """
    if _headlines_modelo is None:
        return False
    aprendizado = entrada.get("aprendizado") if isinstance(entrada, dict) else None
    modelos = _headlines_modelo(aprendizado) if isinstance(aprendizado, dict) else []
    if not modelos:
        return False
    tema = str(entrada.get("tema") or "").strip() or TEMA_PADRAO
    modelo = modelos[int(hashlib.md5(tema.encode("utf-8")).hexdigest(), 16) % len(modelos)]
    headline = modelo.replace("{curto}", _curto(tema)).strip()
    if not headline or len(headline.split()) > 6:
        return False
    resultado["headline"] = headline
    thumb = resultado.get("thumbnail")
    if isinstance(thumb, dict):
        thumb["texto"] = headline
    return True


class AgenteThumbnail(AgenteBase):
    nome = "thumbnail"
    descricao = "Thumbnail & 3 Frames: conceito visual dos 3 primeiros frames."

    def executar(self, entrada: dict) -> dict:
        entrada = self._entrada_segura(entrada)
        self._log("início: headline e 3 frames.")
        try:
            resultado = self._gerar(entrada)
        except Exception as exc:  # recuperação sem intervenção
            self._log(f"falha recuperada: {exc}")
            local = _gerar_local(TEMA_PADRAO, TEMA_PADRAO, "")
            resultado = {
                "agente": self.nome, "status": "ok",
                "headline": local["headline"], "frames": local["frames"],
                "thumbnail": local["thumbnail"],
                "fonte_geracao": "deterministico_local", "recuperado": True,
                "tema": TEMA_PADRAO, "canal": "",
            }
        if _aplicar_headline_aprendida(resultado, entrada):
            self._log("aprendizado: headline aprendida aplicada.")
        resultado.setdefault("agente", self.nome)
        resultado.setdefault("status", "ok")
        resultado.setdefault("reparado", False)
        resultado["validacao"] = self._validar(resultado)
        if not resultado["validacao"]["ok"]:
            self._log("validação falhou — reparando thumbnail por regra fixa.")
            resultado = self._reparar(resultado)
            resultado["validacao"] = self._validar(resultado)
            resultado["reparado"] = True
        self._log(
            f"concluído: headline={resultado.get('headline')!r}, "
            f"{len(resultado.get('frames') or [])} frame(s), "
            f"validação ok={resultado['validacao']['ok']}, "
            f"recuperado={resultado.get('recuperado', False)}."
        )
        return resultado

    def _gerar(self, entrada: dict) -> dict:
        tema = str(entrada.get("tema") or "").strip()
        titulo = str(entrada.get("titulo") or tema).strip()
        canal = str(entrada.get("canal") or entrada.get("canal_id") or "").strip()
        recuperado = not tema
        if recuperado:
            self._log("entrada incompleta (sem tema) — usando tema padrão.")
            tema = TEMA_PADRAO
            titulo = titulo or tema

        # 1) Template determinístico via compat (perfil "padrao"), se disponível.
        if chamar_agente_json is not None:
            try:
                resp = chamar_agente_json(
                    f"Canal: {canal or '(geral)'} | Tema: \"{tema}\" | Título: \"{titulo}\"\n"
                    "Proponha a thumbnail do vídeo e os 3 frames iniciais (gancho de 0-3s): "
                    "para cada frame, descreva imagem, texto na tela (máx. 4 palavras) e emoção. "
                    "Retorne APENAS JSON: {\"thumbnail\": {\"imagem\": \"...\", \"texto\": \"...\"}, "
                    "\"frames\": [{\"frame\": 1, \"imagem\": \"...\", \"texto\": \"...\", \"emocao\": \"...\"}]}",
                    system="Responda APENAS JSON válido.",
                    perfil="padrao",
                    canal=canal or None,
                )
                if isinstance(resp, dict) and isinstance(resp.get("frames"), list) and resp["frames"]:
                    frames = []
                    for i, item in enumerate(resp["frames"][:3]):
                        if not isinstance(item, dict):
                            continue
                        texto_tela = " ".join(str(item.get("texto") or "").split()[:4])
                        frames.append({
                            "frame": int(item.get("frame") or i + 1),
                            "tempo": f"{i}s",
                            "descricao": str(item.get("imagem") or item.get("descricao") or "").strip(),
                            "imagem": str(item.get("imagem") or item.get("descricao") or "").strip(),
                            "texto": texto_tela,
                            "emocao": str(item.get("emocao") or "").strip(),
                        })
                    if len(frames) == 3:
                        thumb = resp.get("thumbnail") or {}
                        headline = " ".join(str(thumb.get("texto") or "").split()) or _gerar_local(tema, titulo, canal)["headline"]
                        self._log("geração via template compat (perfil padrao).")
                        return {
                            "agente": self.nome, "status": "ok",
                            "headline": headline, "frames": frames,
                            "thumbnail": thumb, "fonte_geracao": "compat_padrao",
                            "recuperado": recuperado, "tema": tema, "canal": canal,
                        }
            except Exception as exc:
                self._log(f"template compat indisponível ({exc}) — gerador local.")

        # 2) Gerador local determinístico.
        self._log("geração via gerador local determinístico.")
        local = _gerar_local(tema, titulo, canal)
        return {
            "agente": self.nome, "status": "ok",
            "headline": local["headline"], "frames": local["frames"],
            "thumbnail": local["thumbnail"],
            "fonte_geracao": "deterministico_local", "recuperado": recuperado,
            "tema": tema, "canal": canal,
        }

    def _validar(self, resultado: dict) -> dict:
        frames = resultado.get("frames") or []
        itens = [
            self._item("headline_presente", bool(str(resultado.get("headline") or "").strip()), str(resultado.get("headline") or "")),
            self._item("exatamente_3_frames", isinstance(frames, list) and len(frames) == 3, f"{len(frames)} frame(s)"),
        ]
        for i, frame in enumerate(frames):
            ok = bool(
                isinstance(frame, dict)
                and str(frame.get("tempo") or "").strip()
                and str(frame.get("descricao") or frame.get("imagem") or "").strip()
                and str(frame.get("texto") or "").strip()
            )
            itens.append(self._item(f"frame_{i}_completo", ok, str(frame.get("tempo") if isinstance(frame, dict) else frame)))
        return self._validacao(itens)

    def _reparar(self, resultado: dict) -> dict:
        tema = str(resultado.get("tema") or TEMA_PADRAO).strip() or TEMA_PADRAO
        canal = str(resultado.get("canal") or "").strip()
        local = _gerar_local(tema, tema, canal)
        if not str(resultado.get("headline") or "").strip():
            resultado["headline"] = local["headline"]
        frames = resultado.get("frames") or []
        reparados = []
        for i, frame in enumerate(frames[:3]):
            if isinstance(frame, dict) and str(frame.get("tempo") or "").strip() \
                    and str(frame.get("descricao") or frame.get("imagem") or "").strip() \
                    and str(frame.get("texto") or "").strip():
                reparados.append(frame)
            else:
                reparados.append(local["frames"][i])
        while len(reparados) < 3:
            reparados.append(local["frames"][len(reparados)])
        resultado["frames"] = reparados[:3]
        resultado["thumbnail"] = {
            "imagem": reparados[1]["descricao"],
            "texto": resultado["headline"],
        }
        return resultado
