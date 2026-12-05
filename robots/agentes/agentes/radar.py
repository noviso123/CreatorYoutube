"""Agente Radar — tendências em alta -> seleção de temas (perfil "radar").

100% determinístico, em Python puro: combina as tendências recebidas
na entrada com regras fixas de gancho e ângulo. Tenta primeiro o
template determinístico de ``compat`` (perfil "radar"); qualquer
falha cai para o gerador local embutido — nunca há chamada externa.

Autonomia: valida a própria saída item a item (temas não vazios, cada
tema com tema/gancho/ângulo/fonte), repara o que faltar e nunca
interrompe por entrada incompleta — sem tema nem tendências, usa o
tema padrão e registra ``"recuperado": true``.
"""
from __future__ import annotations

import hashlib
from typing import Any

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

# Fallback inline mínimo caso robots/agentes/bancos/ganchos.py ainda
# não exista quando este arquivo rodar.
try:
    from ..bancos.ganchos import GANCHOS as _GANCHOS_BANCO  # type: ignore
except Exception:
    try:
        from robots.agentes.bancos.ganchos import GANCHOS as _GANCHOS_BANCO  # type: ignore
    except Exception:
        _GANCHOS_BANCO = None  # type: ignore

_GANCHOS_FALLBACK = [
    "Ninguém te contou a verdade sobre {tema}",
    "O segredo por trás de {tema} que foi escondido por anos",
    "{tema}: o que 99% das pessoas não sabem",
    "A história real de {tema} vai te deixar sem palavras",
    "Por que {tema} está dando o que falar agora",
    "Você nunca mais vai olhar para {tema} do mesmo jeito",
]

_ANGULOS = [
    "revelação",
    "mistério",
    "curiosidade",
    "bastidores",
    "alerta",
    "história real",
    "teste visual",
    "arquivo desclassificado",
]


# Rótulos de fonte usados no prompt do compat (formato "- [Fonte] tema").
_FONTE_EXIBICAO = {
    "tendencias_entrada": "Tendências",
    "tema_entrada": "Tema",
    "tema_padrao": "Tema padrão",
}


def _linha_tendencia(item: Any) -> str:
    """Uma tendência como linha "- [Fonte] tema" para o prompt do compat.

    Antes, o agente juntava os dicts com ``str(t)`` e o compat recebia
    o repr de Python ("{'tema': 'X', 'fonte': ...}") — as chaves do
    repr viravam "temas" (bug B3, frente B, 2026-12-05).
    """
    tema, fonte = _normalizar_tendencia(item)
    if not tema:
        return ""
    rotulo = _FONTE_EXIBICAO.get(fonte, fonte.replace("_", " ").strip()) or "Tendências"
    return f"- [{rotulo}] {tema}"


def _indice_estavel(texto: str, modulo: int) -> int:
    """Índice determinístico (hash estável entre execuções)."""
    return int(hashlib.md5(texto.encode("utf-8")).hexdigest(), 16) % modulo


def _ganchos() -> list[str]:
    if isinstance(_GANCHOS_BANCO, (list, tuple)) and _GANCHOS_BANCO:
        return [str(g) for g in _GANCHOS_BANCO]
    return list(_GANCHOS_FALLBACK)


def _normalizar_tendencia(item: Any) -> tuple[str, str]:
    """Extrai (tema, fonte) de uma tendência (str ou dict)."""
    if isinstance(item, dict):
        tema = str(item.get("tema") or item.get("titulo") or item.get("assunto") or "").strip()
        fonte = str(item.get("fonte") or item.get("origem") or "tendencias_entrada").strip()
        return tema, fonte or "tendencias_entrada"
    return str(item or "").strip(), "tendencias_entrada"


class AgenteRadar(AgenteBase):
    nome = "radar"
    descricao = "Radar Multi-Rede: seleciona temas em alta aderentes ao canal."

    def executar(self, entrada: dict) -> dict:
        entrada = self._entrada_segura(entrada)
        self._log("início: seleção de temas a partir das tendências.")
        try:
            resultado = self._gerar(entrada)
        except Exception as exc:  # recuperação sem intervenção
            self._log(f"falha recuperada: {exc}")
            resultado = {
                "temas": [{
                    "tema": TEMA_PADRAO,
                    "gancho": _GANCHOS_FALLBACK[0].format(tema=TEMA_PADRAO),
                    "angulo": "mistério",
                    "fonte": "tema_padrao",
                }],
                "fonte_geracao": "deterministico_local",
                "recuperado": True,
            }
        resultado.setdefault("agente", self.nome)
        resultado.setdefault("status", "ok")
        resultado.setdefault("reparado", False)
        resultado["validacao"] = self._validar(resultado)
        if not resultado["validacao"]["ok"]:
            self._log("validação falhou — reparando saída por regra fixa.")
            resultado = self._reparar(resultado)
            resultado["validacao"] = self._validar(resultado)
            resultado["reparado"] = True
        self._log(
            f"concluído: {len(resultado.get('temas') or [])} tema(s), "
            f"validação ok={resultado['validacao']['ok']}, "
            f"recuperado={resultado.get('recuperado', False)}."
        )
        return resultado

    def _gerar(self, entrada: dict) -> dict:
        tema_base = str(entrada.get("tema") or entrada.get("assunto") or "").strip()
        tendencias = entrada.get("tendencias") or []
        if not isinstance(tendencias, (list, tuple)):
            tendencias = [tendencias]
        try:
            quantidade = int(entrada.get("quantidade") or 5)
        except (TypeError, ValueError):
            quantidade = 5
        quantidade = max(1, min(quantidade, 10))
        recuperado = not tema_base and not tendencias
        if recuperado:
            self._log("entrada incompleta (sem tema nem tendências) — usando tema padrão.")
            tema_base = TEMA_PADRAO

        # 1) Template determinístico via compat (perfil "radar"), se disponível.
        #    Só vale quando há entrada real (tendências ou tema): sem nada,
        #    o gerador local usa o tema padrão — antes, o placeholder
        #    "principais assuntos em alta hoje" virava um "tema" e o
        #    roteiro herdava esse texto como assunto do vídeo.
        tem_entrada_real = bool(tendencias) or bool(tema_base)
        if chamar_agente_json is not None and tem_entrada_real:
            try:
                linhas = [_linha_tendencia(t) for t in tendencias[:24]]
                linhas = [ln for ln in linhas if ln]
                cabecalho_tend = (
                    "Tendências atuais:\n" + "\n".join(linhas) + "\n" if linhas else ""
                )
                resp = chamar_agente_json(
                    f"{cabecalho_tend}"
                    f"Tema de interesse: {tema_base or '(geral)'}\n"
                    f"Selecione os {quantidade} melhores temas para vídeo, "
                    "aderentes ao canal. Retorne APENAS JSON: "
                    '[{"tema": "...", "gancho": "...", "angulo": "...", '
                    '"fonte": "..."}]',
                    system="Responda APENAS JSON válido.",
                    perfil="radar",
                )
                temas = resp if isinstance(resp, list) else (
                    resp.get("temas") if isinstance(resp, dict) else None
                )
                if isinstance(temas, list) and temas:
                    normalizados = []
                    for item in temas[:quantidade]:
                        if isinstance(item, dict) and str(item.get("tema") or "").strip():
                            normalizados.append({
                                "tema": str(item["tema"]).strip(),
                                "gancho": str(item.get("gancho") or "").strip(),
                                "angulo": str(item.get("angulo") or "curiosidade").strip(),
                                "fonte": str(item.get("fonte") or "tendencias_entrada").strip(),
                            })
                    if normalizados:
                        self._log("geração via template compat (perfil radar).")
                        return {
                            "agente": self.nome, "status": "ok",
                            "temas": normalizados, "fonte_geracao": "compat_radar",
                            "recuperado": recuperado,
                        }
            except Exception as exc:
                self._log(f"template compat indisponível ({exc}) — gerador local.")

        # 2) Gerador local determinístico.
        ganchos = _ganchos()
        candidatos: list[tuple[str, str]] = []
        for item in tendencias:
            tema, fonte = _normalizar_tendencia(item)
            if tema and all(tema.lower() != c[0].lower() for c in candidatos):
                candidatos.append((tema, fonte))
        if tema_base and all(tema_base.lower() != c[0].lower() for c in candidatos):
            candidatos.append((tema_base, "tema_entrada"))
        if not candidatos:
            candidatos = [(TEMA_PADRAO, "tema_padrao")]
        temas: list[dict[str, str]] = []
        for i, (tema, fonte) in enumerate(candidatos[:quantidade]):
            base = _indice_estavel(tema, len(ganchos))
            temas.append({
                "tema": tema,
                "gancho": ganchos[(base + i) % len(ganchos)].format(tema=tema),
                "angulo": _ANGULOS[_indice_estavel(tema, len(_ANGULOS))],
                "fonte": fonte,
            })
        self._log("geração via gerador local determinístico.")
        return {
            "agente": self.nome, "status": "ok", "temas": temas,
            "fonte_geracao": "deterministico_local", "recuperado": recuperado,
        }

    def _validar(self, resultado: dict) -> dict:
        temas = resultado.get("temas") or []
        itens = [self._item("temas_nao_vazios", bool(temas), f"{len(temas)} tema(s)")]
        for i, item in enumerate(temas):
            ok = bool(
                isinstance(item, dict)
                and str(item.get("tema") or "").strip()
                and str(item.get("gancho") or "").strip()
                and str(item.get("angulo") or "").strip()
                and str(item.get("fonte") or "").strip()
            )
            itens.append(self._item(f"tema_{i}_completo", ok, str(item.get("tema") if isinstance(item, dict) else item)))
        return self._validacao(itens)

    def _reparar(self, resultado: dict) -> dict:
        ganchos = _ganchos()
        temas = resultado.get("temas") or []
        if not temas:
            temas = [{
                "tema": TEMA_PADRAO,
                "gancho": ganchos[0].format(tema=TEMA_PADRAO),
                "angulo": "mistério", "fonte": "tema_padrao",
            }]
        for i, item in enumerate(temas):
            if not isinstance(item, dict):
                item = {"tema": str(item or TEMA_PADRAO)}
                temas[i] = item
            tema = str(item.get("tema") or TEMA_PADRAO).strip()
            item["tema"] = tema
            if not str(item.get("gancho") or "").strip():
                item["gancho"] = ganchos[_indice_estavel(tema, len(ganchos))].format(tema=tema)
            if not str(item.get("angulo") or "").strip():
                item["angulo"] = "curiosidade"
            if not str(item.get("fonte") or "").strip():
                item["fonte"] = "tendencias_entrada"
        resultado["temas"] = temas
        return resultado
