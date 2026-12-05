"""Agente Estratégia — branding, SEO, título/descrição/tags do vídeo.

100% determinístico, em Python puro: títulos por templates fixos
(sempre com no máximo 50 caracteres), descrição por modelo fixo e
tags a partir das palavras do tema + tags genéricas do nicho.
Tenta primeiro o template determinístico de ``compat`` (perfil
"padrao"); qualquer falha cai para o gerador local. Nunca há
chamada externa.

Autonomia: valida a própria saída item a item (título presente e
com ≤50 caracteres, descrição presente, ao menos 3 tags) e repara
o que faltar — sem tema, usa o tema padrão e registra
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

_STOPWORDS = {
    "o", "a", "os", "as", "um", "uma", "de", "do", "da", "dos", "das",
    "em", "no", "na", "nos", "nas", "para", "por", "com", "sem", "que",
    "se", "e", "ou", "como", "sobre", "entre", "ao", "aos", "à", "às",
    "foi", "são", "é", "muito", "mais", "não", "nao",
}

_TAGS_GENERICAS = [
    "mistério", "curiosidades", "fatos chocantes", "você sabia",
    "segredos", "história real", "documentário", "viral",
]

_MODELOS_TITULO = [
    "{tema} — A Verdade Que Esconderam",
    "O Segredo de {tema} Finalmente Revelado",
    "{tema}: O Que Ninguém Te Contou",
    "A História Real Por Trás de {tema}",
    "{tema} Vai Te Deixar Sem Palavras",
]


def _palavras_chave(tema: str) -> list[str]:
    palavras = re.findall(r"[\wÀ-ÿ-]+", tema.lower())
    vistas: list[str] = []
    for palavra in palavras:
        if palavra not in _STOPWORDS and len(palavra) > 2 and palavra not in vistas:
            vistas.append(palavra)
    return vistas


def _limitar_titulo(titulo: str, limite: int = 50) -> str:
    """Corta o título em no máximo ``limite`` caracteres, sem cortar palavra."""
    titulo = re.sub(r"\s+", " ", str(titulo or "")).strip()
    if len(titulo) <= limite:
        return titulo
    corte = titulo[:limite].rsplit(" ", 1)[0].strip()
    return corte or titulo[:limite].strip()


def _gerar_local(tema: str, canal: str) -> dict:
    palavras = _palavras_chave(tema)
    base = int(hashlib.md5(tema.encode("utf-8")).hexdigest(), 16)
    titulos = []
    for modelo in _MODELOS_TITULO:
        candidato = _limitar_titulo(modelo.format(tema=tema))
        if candidato and candidato not in titulos:
            titulos.append(candidato)
        if len(titulos) >= 3:
            break
    if not titulos:
        titulos = [_limitar_titulo(f"{tema} — Revelado")]
    titulo = titulos[base % len(titulos)]
    descricao = (
        f"Neste vídeo, investigamos {tema} — um assunto que intriga "
        "milhares de pessoas e esconde detalhes que quase ninguém conhece.\n\n"
        f"Você vai descobrir os fatos mais surpreendentes sobre {tema}, "
        "com contexto, evidências e uma conclusão que muda tudo.\n\n"
        "Se inscreva no canal e ative o sininho para não perder o próximo vídeo."
    )
    tags = list(dict.fromkeys(
        [tema.lower()] + palavras + list(_TAGS_GENERICAS)
    ))[:12]
    return {
        "titulo": titulo,
        "titulos": titulos,
        "descricao": descricao,
        "tags": tags,
        "canal": canal,
    }


class AgenteEstrategia(AgenteBase):
    nome = "estrategia"
    descricao = "Estratégia & Branding: título, descrição e tags com foco em CTR/SEO."

    def executar(self, entrada: dict) -> dict:
        entrada = self._entrada_segura(entrada)
        self._log("início: título, descrição e tags.")
        try:
            resultado = self._gerar(entrada)
        except Exception as exc:  # recuperação sem intervenção
            self._log(f"falha recuperada: {exc}")
            estrategia = _gerar_local(TEMA_PADRAO, "")
            resultado = {
                "agente": self.nome, "status": "ok",
                "titulo": estrategia["titulo"], "titulos": estrategia["titulos"],
                "descricao": estrategia["descricao"], "tags": estrategia["tags"],
                "canal": "", "fonte_geracao": "deterministico_local",
                "recuperado": True, "estrategia": estrategia,
            }
        resultado.setdefault("agente", self.nome)
        resultado.setdefault("status", "ok")
        resultado.setdefault("reparado", False)
        resultado["validacao"] = self._validar(resultado)
        if not resultado["validacao"]["ok"]:
            self._log("validação falhou — reparando estratégia por regra fixa.")
            resultado = self._reparar(resultado)
            resultado["validacao"] = self._validar(resultado)
            resultado["reparado"] = True
        self._log(
            f"concluído: título={resultado.get('titulo')!r} "
            f"({len(str(resultado.get('titulo') or ''))} caracteres), "
            f"validação ok={resultado['validacao']['ok']}, "
            f"recuperado={resultado.get('recuperado', False)}."
        )
        return resultado

    def _gerar(self, entrada: dict) -> dict:
        tema = str(entrada.get("tema") or "").strip()
        canal = str(entrada.get("canal") or entrada.get("canal_id") or "").strip()
        recuperado = not tema
        if recuperado:
            self._log("entrada incompleta (sem tema) — usando tema padrão.")
            tema = TEMA_PADRAO

        # 1) Template determinístico via compat (perfil "padrao"), se disponível.
        if chamar_agente_json is not None:
            try:
                resp = chamar_agente_json(
                    f"Canal: {canal or '(geral)'}\nTema do vídeo: \"{tema}\"\n"
                    "Gere: 3 opções de título (máx. 50 caracteres, alto CTR), "
                    "1 descrição otimizada (2-3 parágrafos + CTA de inscrição) e "
                    "10 tags relevantes. Retorne APENAS JSON: "
                    "{\"titulos\": [...], \"descricao\": \"...\", \"tags\": [...]}",
                    system="Responda APENAS JSON válido.",
                    perfil="padrao",
                )
                if isinstance(resp, dict) and resp.get("titulos"):
                    titulos = [
                        _limitar_titulo(t)
                        for t in resp["titulos"] if str(t).strip()
                    ][:3]
                    tags = [str(t).strip().lower() for t in (resp.get("tags") or []) if str(t).strip()][:12]
                    if titulos:
                        self._log("geração via template compat (perfil padrao).")
                        return {
                            "agente": self.nome, "status": "ok",
                            "titulo": titulos[0], "titulos": titulos,
                            "descricao": str(resp.get("descricao") or "").strip(),
                            "tags": tags, "canal": canal, "tema": tema,
                            "fonte_geracao": "compat_padrao",
                            "recuperado": recuperado, "estrategia": resp,
                        }
            except Exception as exc:
                self._log(f"template compat indisponível ({exc}) — gerador local.")

        # 2) Gerador local determinístico (título sempre ≤ 50 caracteres).
        self._log("geração via gerador local determinístico.")
        estrategia = _gerar_local(tema, canal)
        return {
            "agente": self.nome, "status": "ok",
            "titulo": estrategia["titulo"], "titulos": estrategia["titulos"],
            "descricao": estrategia["descricao"], "tags": estrategia["tags"],
            "canal": canal, "tema": tema, "fonte_geracao": "deterministico_local",
            "recuperado": recuperado, "estrategia": estrategia,
        }

    def _validar(self, resultado: dict) -> dict:
        titulo = str(resultado.get("titulo") or "")
        descricao = str(resultado.get("descricao") or "")
        tags = resultado.get("tags") or []
        itens = [
            self._item("titulo_presente", bool(titulo.strip()), titulo),
            self._item("titulo_ate_50_caracteres", 0 < len(titulo) <= 50, f"{len(titulo)} caracteres"),
            self._item("descricao_presente", bool(descricao.strip()), f"{len(descricao)} caracteres"),
            self._item("tags_minimo_3", isinstance(tags, list) and len(tags) >= 3, f"{len(tags)} tag(s)"),
        ]
        return self._validacao(itens)

    def _reparar(self, resultado: dict) -> dict:
        tema = str(resultado.get("tema") or TEMA_PADRAO).strip() or TEMA_PADRAO
        titulo_atual = str(resultado.get("titulo") or "")
        # Preserva o tema implícito no título, se houver; senão, tema padrão.
        estrategia = _gerar_local(tema, str(resultado.get("canal") or ""))
        if not str(resultado.get("titulo") or "").strip():
            resultado["titulo"] = estrategia["titulo"]
            resultado["titulos"] = estrategia["titulos"]
        else:
            resultado["titulo"] = _limitar_titulo(titulo_atual)
            if resultado["titulo"] not in (resultado.get("titulos") or []):
                resultado["titulos"] = [resultado["titulo"]] + list(resultado.get("titulos") or [])[:2]
        if not str(resultado.get("descricao") or "").strip():
            resultado["descricao"] = estrategia["descricao"]
        tags = resultado.get("tags") or []
        if not isinstance(tags, list) or len(tags) < 3:
            resultado["tags"] = estrategia["tags"]
        resultado["estrategia"] = {
            "titulo": resultado["titulo"],
            "titulos": resultado.get("titulos"),
            "descricao": resultado["descricao"],
            "tags": resultado["tags"],
        }
        return resultado
