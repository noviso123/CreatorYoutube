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

# Banco de ganchos expandido (composição por peças + voz por nicho +
# memória de uso): o gerador local monta o gancho por
# ``compor_gancho`` em vez de sortear frases fixas. Ausência do banco
# não quebra nada — cai para o fallback inline.
try:
    from ..bancos import angulos_para_nicho as _angulos_para_nicho  # type: ignore
    from ..bancos import compor_gancho as _compor_gancho  # type: ignore
    from ..bancos import nicho_do_canal as _nicho_do_canal  # type: ignore
    from ..bancos import registrar_uso as _registrar_uso  # type: ignore
    from ..texto import extrair_fatos as _extrair_fatos  # type: ignore
except Exception:
    try:
        from robots.agentes.bancos import angulos_para_nicho as _angulos_para_nicho  # type: ignore
        from robots.agentes.bancos import compor_gancho as _compor_gancho  # type: ignore
        from robots.agentes.bancos import nicho_do_canal as _nicho_do_canal  # type: ignore
        from robots.agentes.bancos import registrar_uso as _registrar_uso  # type: ignore
        from robots.agentes.texto import extrair_fatos as _extrair_fatos  # type: ignore
    except Exception:
        _angulos_para_nicho = None  # type: ignore
        _compor_gancho = None  # type: ignore
        _nicho_do_canal = None  # type: ignore
        _registrar_uso = None  # type: ignore
        _extrair_fatos = None  # type: ignore

# Fallback inline mínimo caso robots/agentes/bancos/ganchos.py ainda
# não exista quando este arquivo rodar.
try:
    from ..bancos.ganchos import GANCHOS as _GANCHOS_BANCO  # type: ignore
except Exception:
    try:
        from robots.agentes.bancos.ganchos import GANCHOS as _GANCHOS_BANCO  # type: ignore
    except Exception:
        _GANCHOS_BANCO = None  # type: ignore

# Aprendizado (banco robots/agentes/bancos/aprendizado.py): filtra temas
# fracos e prioriza ângulos vencedores. Ausência do banco não quebra nada.
try:
    from ..bancos.aprendizado import angulos_preferidos as _angulos_preferidos  # type: ignore
    from ..bancos.aprendizado import tema_proibido_pelo_aprendizado as _tema_proibido  # type: ignore
except Exception:
    try:
        from robots.agentes.bancos.aprendizado import angulos_preferidos as _angulos_preferidos  # type: ignore
        from robots.agentes.bancos.aprendizado import tema_proibido_pelo_aprendizado as _tema_proibido  # type: ignore
    except Exception:
        _angulos_preferidos = None  # type: ignore
        _tema_proibido = None  # type: ignore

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
    if isinstance(_GANCHOS_BANCO, dict) and _GANCHOS_BANCO:
        # GANCHOS é dict ângulo -> modelos; achata em frases com {tema}.
        return [str(m) for modelos in _GANCHOS_BANCO.values() for m in modelos]
    if isinstance(_GANCHOS_BANCO, (list, tuple)) and _GANCHOS_BANCO:
        return [str(g) for g in _GANCHOS_BANCO]
    return list(_GANCHOS_FALLBACK)


def _gancho_local(tema: str, indice: int, nicho: str, canal: str) -> str:
    """Gancho do radar: composição por peças (banco expandido).

    Sem o banco, usa o fallback inline. O ângulo do banco é escolhido
    por hash do tema dentro da ordem do nicho; o campo "angulo" do
    resultado continua sendo o rótulo de exibição do radar (_ANGULOS).
    """
    if callable(_compor_gancho):
        try:
            angulos_nicho = (
                _angulos_para_nicho(nicho)
                if callable(_angulos_para_nicho)
                else ["pergunta", "revelacao", "misterio"]
            )
            angulo = angulos_nicho[_indice_estavel(tema, len(angulos_nicho))]
            fatos = _extrair_fatos(tema) if callable(_extrair_fatos) else {}
            gancho = _compor_gancho(
                tema, angulo=angulo, semente=indice, nicho=nicho,
                fatos=fatos, canal=canal or None,
            )
            if canal and callable(_registrar_uso):
                _registrar_uso(canal, "gancho", gancho)
            return gancho
        except Exception:
            pass
    ganchos = _ganchos()
    return ganchos[_indice_estavel(tema, len(ganchos))].format(tema=tema)


def _normalizar_tendencia(item: Any) -> tuple[str, str]:
    """Extrai (tema, fonte) de uma tendência (str ou dict)."""
    if isinstance(item, dict):
        tema = str(item.get("tema") or item.get("titulo") or item.get("assunto") or "").strip()
        fonte = str(item.get("fonte") or item.get("origem") or "tendencias_entrada").strip()
        return tema, fonte or "tendencias_entrada"
    return str(item or "").strip(), "tendencias_entrada"


def _aplicar_aprendizado(temas: list, entrada: dict) -> tuple[list, int, int]:
    """Aplica o aprendizado do canal à lista de temas.

    - Remove temas que o aprendizado marca como de baixo desempenho
      (``evitar_temas``); se TODOS fossem removidos, mantém a lista
      original (o radar nunca devolve lista vazia por causa disso).
    - Prioriza ângulos vencedores, mas SÓ os que existem no vocabulário
      do radar (``_ANGULOS``): o aprendizado traz prefixos de título
      (ex.: "Quem é") que não são ângulos de radar e são ignorados aqui.
    Devolve (temas, qtd_filtrada, qtd_angulos_trocados). Sem aprendizado,
    devolve a lista intacta.
    """
    if not isinstance(temas, list) or _tema_proibido is None or _angulos_preferidos is None:
        return temas, 0, 0
    aprendizado = entrada.get("aprendizado") if isinstance(entrada, dict) else None
    if not isinstance(aprendizado, dict) or aprendizado.get("dados_insuficientes"):
        return temas, 0, 0
    filtrados = []
    for item in temas:
        tema = str(item.get("tema") or "") if isinstance(item, dict) else ""
        if tema and _tema_proibido(tema, aprendizado):
            continue
        filtrados.append(item)
    qtd_filtrada = len(temas) - len(filtrados)
    if not filtrados and temas:
        filtrados = list(temas)
        qtd_filtrada = 0
    aprendidos = [a for a in _angulos_preferidos(aprendizado)]
    compativeis = [a for a in _ANGULOS if a.lower() in {x.lower() for x in aprendidos}]
    qtd_angulos = 0
    if compativeis:
        for item in filtrados:
            if not isinstance(item, dict):
                continue
            tema = str(item.get("tema") or "")
            novo = compativeis[_indice_estavel(tema, len(compativeis))]
            if str(item.get("angulo") or "") != novo:
                item["angulo"] = novo
                qtd_angulos += 1
    return filtrados, qtd_filtrada, qtd_angulos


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
        temas_apr, qtd_filtrada, qtd_angulos = _aplicar_aprendizado(resultado.get("temas") or [], entrada)
        if temas_apr:
            resultado["temas"] = temas_apr
        if qtd_filtrada:
            self._log(f"aprendizado: {qtd_filtrada} tema(s) de baixo desempenho filtrado(s).")
        if qtd_angulos:
            self._log(f"aprendizado: ângulo vencedor aplicado em {qtd_angulos} tema(s).")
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
        canal = str(entrada.get("canal") or entrada.get("canal_id") or "").strip()
        nicho = _nicho_do_canal(canal) if callable(_nicho_do_canal) and canal else "geral"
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
                    canal=canal or None,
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
            temas.append({
                "tema": tema,
                "gancho": _gancho_local(tema, i, nicho, canal),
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
        temas = resultado.get("temas") or []
        if not temas:
            temas = [{
                "tema": TEMA_PADRAO,
                "gancho": _gancho_local(TEMA_PADRAO, 0, "geral", ""),
                "angulo": "mistério", "fonte": "tema_padrao",
            }]
        for i, item in enumerate(temas):
            if not isinstance(item, dict):
                item = {"tema": str(item or TEMA_PADRAO)}
                temas[i] = item
            tema = str(item.get("tema") or TEMA_PADRAO).strip()
            item["tema"] = tema
            if not str(item.get("gancho") or "").strip():
                item["gancho"] = _gancho_local(tema, i, "geral", "")
            if not str(item.get("angulo") or "").strip():
                item["angulo"] = "curiosidade"
            if not str(item.get("fonte") or "").strip():
                item["fonte"] = "tendencias_entrada"
        resultado["temas"] = temas
        return resultado
