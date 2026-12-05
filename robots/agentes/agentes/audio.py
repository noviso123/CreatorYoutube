"""Agente Áudio — direção de voz/narração (normalização + prosódia).

100% determinístico, em Python puro: normaliza o texto com
``robots.agentes.texto.normalizar_texto_fala`` (função pura, sem
chamada externa), divide em trechos por frase e atribui pausa por
pontuação, com regra fixa. Voz padrão: pt-BR-AntonioNeural.

Autonomia: valida a própria saída item a item (voz presente, ao
menos 1 trecho, cada trecho com texto e pausa) e repara o que
faltar — sem texto, narra o tema (ou o texto padrão) e registra
``"recuperado": true``.
"""
from __future__ import annotations

import re

from .base import AgenteBase, TEMA_PADRAO, TEXTO_PADRAO

try:
    from ..texto import normalizar_texto_fala
except Exception:  # pragma: no cover - outro layout de import
    try:
        from robots.agentes.texto import normalizar_texto_fala  # type: ignore
    except Exception:
        try:
            from agentes.texto import normalizar_texto_fala  # type: ignore
        except Exception:
            def normalizar_texto_fala(texto: str, lang: str = "") -> str:  # type: ignore
                s = re.sub(r"www\.\S+", "", str(texto or ""))
                s = re.sub(r"[*_`#~^]+", "", s)
                s = re.sub(r"\s+", " ", s).strip(" ,;")
                return s

VOZ_PADRAO = "pt-BR-AntonioNeural"

# Pausa (segundos) por pontuação final da frase — regra fixa.
_PAUSA_POR_FINAL: dict[str, float] = {
    ".": 0.6,
    "!": 0.8,
    "?": 0.8,
    "...": 1.0,
    ":": 0.4,
    ";": 0.4,
    ",": 0.3,
}

# Tom por trecho, por regra fixa (sem análise externa).
_TOM_POR_FINAL: dict[str, str] = {
    ".": "neutro",
    "!": "ênfase",
    "?": "suspense",
    "...": "suspense",
    ":": "neutro",
    ";": "neutro",
    ",": "neutro",
}


def _dividir_trechos(texto_fala: str) -> list[dict]:
    """Divide o texto normalizado em trechos (uma frase por trecho)."""
    partes = re.findall(r"[^.!?…]+[.!?…]+|[^.!?…]+$", texto_fala)
    trechos: list[dict] = []
    for parte in partes:
        texto = parte.strip()
        if not texto:
            continue
        final = texto[-1] if texto[-1] in _PAUSA_POR_FINAL else "."
        if texto.endswith("..."):
            final = "..."
        trechos.append({
            "texto": texto,
            "pausa_seg": _PAUSA_POR_FINAL.get(final, 0.6),
            "tom": _TOM_POR_FINAL.get(final, "neutro"),
        })
    return trechos


class AgenteAudio(AgenteBase):
    nome = "audio"
    descricao = "Áudio & Voz Neural: normaliza o texto p/ narração e sugere prosódia."

    def executar(self, entrada: dict) -> dict:
        entrada = self._entrada_segura(entrada)
        self._log("início: plano de narração.")
        try:
            resultado = self._gerar(entrada)
        except Exception as exc:  # recuperação sem intervenção
            self._log(f"falha recuperada: {exc}")
            texto_fala = normalizar_texto_fala(TEXTO_PADRAO, lang="pt-BR")
            resultado = {
                "agente": self.nome, "status": "ok", "voz": VOZ_PADRAO,
                "texto_fala": texto_fala, "trechos": _dividir_trechos(texto_fala),
                "palavras": len(texto_fala.split()),
                "duracao_estimada_seg": round(len(texto_fala.split()) / 150 * 60, 1),
                "prosodia": {"tom": "misterioso e envolvente", "ritmo": "moderado, com pausa após cada revelação", "enfases": [], "pausas": "0,6s após ponto final; 0,8s após exclamação/interrogação."},
                "recuperado": True,
            }
        resultado.setdefault("agente", self.nome)
        resultado.setdefault("status", "ok")
        resultado.setdefault("reparado", False)
        resultado["validacao"] = self._validar(resultado)
        if not resultado["validacao"]["ok"]:
            self._log("validação falhou — reparando plano de narração por regra fixa.")
            resultado = self._reparar(resultado)
            resultado["validacao"] = self._validar(resultado)
            resultado["reparado"] = True
        self._log(
            f"concluído: voz={resultado.get('voz')}, "
            f"{len(resultado.get('trechos') or [])} trecho(s), "
            f"validação ok={resultado['validacao']['ok']}, "
            f"recuperado={resultado.get('recuperado', False)}."
        )
        return resultado

    def _gerar(self, entrada: dict) -> dict:
        texto = str(entrada.get("texto") or entrada.get("roteiro") or "").strip()
        tema = str(entrada.get("tema") or "").strip()
        recuperado = not texto
        if not texto:
            blocos = entrada.get("blocos") or entrada.get("sentences") or []
            if isinstance(blocos, list):
                texto = " ".join(
                    str(b.get("texto") or b.get("text") or "") for b in blocos
                    if isinstance(b, dict)
                ).strip()
        if not texto and tema:
            self._log("entrada sem texto — narrando o tema.")
            texto = f"Você sabia que {tema} esconde um segredo que quase ninguém conhece? Fica até o fim."
        if not texto:
            self._log("entrada incompleta (sem texto nem tema) — usando texto padrão.")
            texto = TEXTO_PADRAO
        idioma = str(entrada.get("idioma") or "pt-BR")
        voz = str(entrada.get("voz") or VOZ_PADRAO).strip() or VOZ_PADRAO
        texto_fala = normalizar_texto_fala(texto, lang=idioma)
        trechos = _dividir_trechos(texto_fala)
        palavras = len(texto_fala.split())
        # Estimativa fixa: ~150 palavras por minuto de narração.
        duracao_estimada_seg = round(palavras / 150 * 60, 1) if palavras else 0.0
        self._log(f"normalizado: {palavras} palavra(s) em {len(trechos)} trecho(s).")
        return {
            "agente": self.nome, "status": "ok", "voz": voz,
            "texto_fala": texto_fala, "trechos": trechos,
            "palavras": palavras,
            "duracao_estimada_seg": duracao_estimada_seg,
            "prosodia": {
                "tom": "misterioso e envolvente",
                "ritmo": "moderado, com pausa após cada revelação",
                "enfases": [t["texto"] for t in trechos if t["tom"] == "ênfase"][:5],
                "pausas": "0,6s após ponto final; 0,8s após exclamação/interrogação.",
            },
            "recuperado": recuperado,
        }

    def _validar(self, resultado: dict) -> dict:
        trechos = resultado.get("trechos") or []
        itens = [
            self._item("voz_presente", bool(str(resultado.get("voz") or "").strip()), str(resultado.get("voz") or "")),
            self._item("trechos_nao_vazios", bool(trechos), f"{len(trechos)} trecho(s)"),
            self._item("trechos_com_texto_e_pausa", all(
                isinstance(t, dict) and str(t.get("texto") or "").strip()
                and isinstance(t.get("pausa_seg"), (int, float))
                for t in trechos
            ) if trechos else False),
            self._item("texto_fala_presente", bool(str(resultado.get("texto_fala") or "").strip())),
        ]
        return self._validacao(itens)

    def _reparar(self, resultado: dict) -> dict:
        if not str(resultado.get("voz") or "").strip():
            resultado["voz"] = VOZ_PADRAO
        texto_fala = str(resultado.get("texto_fala") or "").strip() or normalizar_texto_fala(TEXTO_PADRAO, lang="pt-BR")
        resultado["texto_fala"] = texto_fala
        trechos = resultado.get("trechos") or []
        if not trechos or not all(
            isinstance(t, dict) and str(t.get("texto") or "").strip() for t in trechos
        ):
            trechos = _dividir_trechos(texto_fala)
        resultado["trechos"] = trechos
        resultado["palavras"] = len(texto_fala.split())
        resultado["duracao_estimada_seg"] = round(resultado["palavras"] / 150 * 60, 1)
        return resultado
