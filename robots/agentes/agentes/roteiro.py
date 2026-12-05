"""Agente Roteiro — roteiros de Short e vídeo longo (perfis roteiro_*).

100% determinístico, em Python puro: usa os templates de ``compat``
(perfil "roteiro_short" ou "roteiro_longo", conforme
``entrada.get("tipo", "short")``) e, se o template não estiver
disponível, as fases de ``bancos/fases_roteiro.py`` — com fallback
inline mínimo caso o banco ainda não exista. Nunca há chamada externa.

Autonomia: valida a própria saída item a item (gancho presente,
fases completas, textos não vazios), repara o que faltar e nunca
interrompe por entrada incompleta — sem tema, usa o tema padrão e
registra ``"recuperado": true``.
"""
from __future__ import annotations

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

# Banco real (outro worker já criou robots/agentes/bancos/):
# FASES_SHORT = ["gancho", "desenvolvimento", "virada", "cta"] e
# FASES_LONGO com ATOS_LONGO. Fallback inline mínimo caso o banco
# ainda não exista quando este arquivo rodar.
try:
    from ..bancos.fases_roteiro import ATOS_LONGO as _ATOS_LONGO_BANCO  # type: ignore
    from ..bancos.fases_roteiro import FASES_LONGO as _FASES_LONGO_BANCO  # type: ignore
    from ..bancos.fases_roteiro import FASES_SHORT as _FASES_SHORT_BANCO  # type: ignore
    from ..bancos.fases_roteiro import bloco_short as _bloco_short_banco  # type: ignore
    from ..bancos.fases_roteiro import cena_longa as _cena_longa_banco  # type: ignore
except Exception:
    try:
        from robots.agentes.bancos.fases_roteiro import ATOS_LONGO as _ATOS_LONGO_BANCO  # type: ignore
        from robots.agentes.bancos.fases_roteiro import FASES_LONGO as _FASES_LONGO_BANCO  # type: ignore
        from robots.agentes.bancos.fases_roteiro import FASES_SHORT as _FASES_SHORT_BANCO  # type: ignore
        from robots.agentes.bancos.fases_roteiro import bloco_short as _bloco_short_banco  # type: ignore
        from robots.agentes.bancos.fases_roteiro import cena_longa as _cena_longa_banco  # type: ignore
    except Exception:
        _ATOS_LONGO_BANCO = None  # type: ignore
        _FASES_LONGO_BANCO = None  # type: ignore
        _FASES_SHORT_BANCO = None  # type: ignore
        _bloco_short_banco = None  # type: ignore
        _cena_longa_banco = None  # type: ignore

# (fase, modelo de texto — {tema} é substituído pelo tema do vídeo)
_FASES_SHORT_FALLBACK: list[tuple[str, str]] = [
    ("gancho", "Você sabia que {tema} esconde um segredo que quase ninguém conhece? Fica até o fim."),
    ("contexto", "Tudo começa com {tema}. Por trás desse assunto existe uma história que pouca gente conta."),
    ("revelacao_1", "O primeiro detalhe muda tudo: em {tema}, o que parecia coincidência tem uma explicação real."),
    ("revelacao_2", "E tem mais: o segundo detalhe de {tema} é ainda mais surpreendente — e está documentado."),
    ("fechamento", "Agora me conta nos comentários: você já conhecia esse lado de {tema}? Se inscreve para não perder o próximo."),
]

_FASES_LONGO_FALLBACK: list[tuple[str, str, str]] = [
    ("Introdução", "Neste vídeo vamos investigar {tema} do começo ao fim — e o final vai te surpreender.", "introducao"),
    ("Contexto", "Para entender {tema}, primeiro precisamos voltar no tempo e ver como tudo começou.", "contexto"),
    ("As evidências", "As evidências sobre {tema} se acumulam: documentos, registros e relatos que apontam na mesma direção.", "evidencias"),
    ("A virada", "É aqui que a história de {tema} vira: um detalhe que quase ninguém percebeu muda toda a leitura.", "virada"),
    ("O que quase ninguém sabe", "O ponto menos conhecido de {tema} é também o mais importante — e é ele que vamos destrinchar agora.", "revelacao"),
    ("Conclusão", "No fim, {tema} nos deixa uma lição clara. Conta nos comentários o que você achou e se inscreve no canal.", "conclusao"),
]


def _fases_short(tema: str) -> list[tuple[str, str]]:
    # Banco real: lista de nomes de fase + bloco_short(fase, tema, i).
    if (
        isinstance(_FASES_SHORT_BANCO, (list, tuple)) and _FASES_SHORT_BANCO
        and callable(_bloco_short_banco)
    ):
        return [
            (str(fase), str(_bloco_short_banco(str(fase), tema, i)))
            for i, fase in enumerate(_FASES_SHORT_BANCO)
        ]
    return [(fase, modelo.format(tema=tema)) for fase, modelo in _FASES_SHORT_FALLBACK]


def _fases_longo(tema: str) -> list[tuple[str, str, str]]:
    # Banco real: FASES_LONGO + cena_longa(fase, tema, i) + ATOS_LONGO.
    if (
        isinstance(_FASES_LONGO_BANCO, (list, tuple)) and _FASES_LONGO_BANCO
        and callable(_cena_longa_banco)
    ):
        atos = list(_ATOS_LONGO_BANCO) if isinstance(_ATOS_LONGO_BANCO, (list, tuple)) else []
        return [
            (
                atos[i % len(atos)] if atos else str(fase),
                str(_cena_longa_banco(str(fase), tema, i)),
                str(fase),
            )
            for i, fase in enumerate(_FASES_LONGO_BANCO)
        ]
    return [(cap, modelo.format(tema=tema), chave) for cap, modelo, chave in _FASES_LONGO_FALLBACK]


class AgenteRoteiro(AgenteBase):
    nome = "roteiro"
    descricao = "Roteiro & Continuidade: gera roteiro + metadados SEO + termos visuais."

    def executar(self, entrada: dict) -> dict:
        entrada = self._entrada_segura(entrada)
        self._log("início: geração do roteiro.")
        try:
            resultado = self._gerar(entrada)
        except Exception as exc:  # recuperação sem intervenção
            self._log(f"falha recuperada: {exc}")
            resultado = self._roteiro_local(TEMA_PADRAO, False)
            resultado["recuperado"] = True
            resultado["reparado"] = True
        resultado.setdefault("agente", self.nome)
        resultado.setdefault("status", "ok")
        resultado.setdefault("reparado", False)
        resultado["validacao"] = self._validar(resultado)
        if not resultado["validacao"]["ok"]:
            self._log("validação falhou — reparando roteiro por regra fixa.")
            resultado = self._reparar(resultado)
            resultado["validacao"] = self._validar(resultado)
            resultado["reparado"] = True
        roteiro = resultado.get("roteiro") or {}
        n = len(roteiro.get("blocos") or roteiro.get("sentences") or [])
        self._log(
            f"concluído: tipo={resultado.get('tipo')}, {n} bloco(s)/cena(s), "
            f"validação ok={resultado['validacao']['ok']}, "
            f"recuperado={resultado.get('recuperado', False)}."
        )
        return resultado

    def _gerar(self, entrada: dict) -> dict:
        tema = str(entrada.get("tema") or "").strip()
        tipo = str(entrada.get("tipo") or "short").lower()
        idioma = str(entrada.get("idioma") or "pt-BR")
        recuperado = not tema
        if recuperado:
            self._log("entrada incompleta (sem tema) — usando tema padrão.")
            tema = TEMA_PADRAO
        longo = tipo in {"longo", "long", "novela"}
        perfil = "roteiro_longo" if longo else "roteiro_short"

        # 1) Template determinístico via compat, se disponível.
        if chamar_agente_json is not None:
            try:
                if longo:
                    instrucao = (
                        f"Escreva um roteiro de vídeo longo sobre \"{tema}\" em {idioma}, "
                        "com cenas numeradas (cada cena: text, visual_query, chapter). "
                        "Retorne APENAS JSON: {\"sentences\": [{\"text\": \"...\", "
                        "\"visual_query\": \"...\", \"chapter\": \"\"}]}"
                    )
                else:
                    instrucao = (
                        f"Escreva um roteiro de Short (85-120s) sobre \"{tema}\" em {idioma}, "
                        "com blocos numerados (cada bloco: fase, texto). "
                        "Retorne APENAS JSON: {\"blocos\": [{\"fase\": \"...\", \"texto\": \"...\"}]}"
                    )
                resp = chamar_agente_json(instrucao, system="Responda APENAS JSON válido.", perfil=perfil)
                if isinstance(resp, dict) and (resp.get("blocos") or resp.get("sentences")):
                    self._log(f"geração via template compat (perfil {perfil}).")
                    return {
                        "agente": self.nome, "status": "ok",
                        "tipo": "longo" if longo else "short", "roteiro": resp,
                        "tema": tema,
                        "fonte_geracao": "compat_" + perfil, "recuperado": recuperado,
                    }
            except Exception as exc:
                self._log(f"template compat indisponível ({exc}) — gerador local.")

        # 2) Gerador local determinístico, a partir das fases.
        self._log("geração via gerador local determinístico.")
        resultado = self._roteiro_local(tema, longo)
        resultado["recuperado"] = recuperado
        return resultado

    def _roteiro_local(self, tema: str, longo: bool) -> dict:
        if longo:
            sentences = [
                {
                    "text": modelo,
                    "visual_query": f"{tema} {capitulo}".strip(),
                    "chapter": capitulo,
                }
                for capitulo, modelo, _chave in _fases_longo(tema)
            ]
            roteiro = {"sentences": sentences}
        else:
            blocos = [
                {"fase": fase, "texto": texto}
                for fase, texto in _fases_short(tema)
            ]
            roteiro = {"blocos": blocos}
        return {
            "agente": self.nome, "status": "ok",
            "tipo": "longo" if longo else "short", "roteiro": roteiro,
            "tema": tema,
            "fonte_geracao": "deterministico_local", "recuperado": False,
        }

    def _validar(self, resultado: dict) -> dict:
        roteiro = resultado.get("roteiro") or {}
        blocos = roteiro.get("blocos") or []
        sentences = roteiro.get("sentences") or []
        itens = []
        if blocos:
            fases = [str(b.get("fase") or "") for b in blocos if isinstance(b, dict)]
            itens.append(self._item("gancho_presente", "gancho" in fases, f"fases={fases}"))
            itens.append(self._item(
                "fases_completas",
                len(blocos) >= 4 and all(str(b.get("texto") or "").strip() for b in blocos if isinstance(b, dict)),
                f"{len(blocos)} bloco(s)",
            ))
            itens.append(self._item("textos_nao_vazios", all(
                str(b.get("texto") or "").strip() for b in blocos if isinstance(b, dict)
            )))
        elif sentences:
            itens.append(self._item("gancho_presente", bool(str(sentences[0].get("text") or "").strip()), "primeira cena"))
            itens.append(self._item("fases_completas", len(sentences) >= 4, f"{len(sentences)} cena(s)"))
            itens.append(self._item("textos_nao_vazios", all(
                str(s.get("text") or "").strip() for s in sentences if isinstance(s, dict)
            )))
        else:
            itens.append(self._item("gancho_presente", False, "roteiro vazio"))
            itens.append(self._item("fases_completas", False, "roteiro vazio"))
            itens.append(self._item("textos_nao_vazios", False, "roteiro vazio"))
        return self._validacao(itens)

    def _reparar(self, resultado: dict) -> dict:
        # Reparo determinístico: regenera o roteiro local completo,
        # preservando o tema original quando ele existe na saída.
        tema = str(resultado.get("tema") or TEMA_PADRAO).strip() or TEMA_PADRAO
        longo = resultado.get("tipo") == "longo"
        novo = self._roteiro_local(tema, longo)
        resultado["roteiro"] = novo["roteiro"]
        resultado["tipo"] = novo["tipo"]
        resultado["tema"] = tema
        resultado["fonte_geracao"] = "deterministico_local"
        return resultado
