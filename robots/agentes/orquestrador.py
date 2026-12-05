"""OrquestradorCentral — camada 100% local, sem API e sem IA.

AUTONOMIA TOTAL: o orquestrador executa o pipeline inteiro sozinho
(radar -> roteiro -> visual -> áudio -> thumbnail -> publicação ->
validação), com log e validação item a item a cada etapa, e recuperação
de falhas sem intervenção:

* cada etapa é tentada até 2 vezes (a geração é determinística, então
  a 2ª tentativa usa a mesma entrada);
* se a etapa continuar falhando ou devolver saída inválida, o
  orquestrador usa um fallback estruturado local, registra o erro
  original e SEGUE — o pipeline nunca trava e nunca falha por falta
  de serviço externo;
* o relatório final traz ``logs``, ``validacao`` item a item e, por
  etapa, os flags ``recuperado``/``fallback`` quando houve recuperação.

Não existe mais cliente remoto: ``executar_agente()`` chama a
classe do agente direto — ``executar(entrada: dict) -> dict``.

``diagnosticar_harmonia_sistema()`` é REAL: checa o registro de
agentes (8), ``content/canais.json``, os bancos locais
(``robots/agentes/bancos/``) e a EXISTÊNCIA dos arquivos de
credencial do YouTube por canal (só ``os.path.exists`` — nenhum
valor de credencial é lido).

APRENDIZADO: quando ``VIDEO_MAKER_APRENDIZADO`` está ligado (padrão,
igual ao checkbox da GUI) e existe ``content/aprendizado-canais.json``
(gerado por ``robots/aprendizado_roteiro.py`` a partir do YouTube
Analytics), o orquestrador injeta as regras aprendidas do canal em
``entrada["aprendizado"]`` para os agentes (radar evita temas fracos,
roteiro/estratégia/thumbnail preferem ganchos e títulos vencedores).
Sem o arquivo, o pipeline funciona exatamente como antes.
"""
from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timedelta
from pathlib import Path

from .agentes import REGISTRO_AGENTES
from .bancos import (
    PALAVRAS_PROIBIDAS_GLOBAIS,
    montar_descricao,
    montar_headline_thumb,
    montar_tags,
    montar_titulo,
    palavras_chave_en,
    validar_roteiro_longo,
    validar_roteiro_short,
)
from .bancos.anti_repeticao import carregar_usados, ja_usado, sugerir_variacao
from .bancos.aprendizado import carregar_aprendizado, carregar_aprendizado_geral
from .compat import chamar_agente_json
from .erros import AgenteErro
from .texto import normalizar_texto_fala

ROOT = Path(__file__).resolve().parent.parent.parent
BANCOS_DIR = Path(__file__).resolve().parent / "bancos"

logger = logging.getLogger("orquestrador_central")

# Cadeia de agentes por tipo de produção (nomes do REGISTRO_AGENTES).
CADEIAS: dict[str, list[str]] = {
    "short": ["radar", "roteiro", "visual", "thumbnail", "audio", "publicacao"],
    "longo": ["estrategia", "radar", "roteiro", "visual", "midia", "audio", "thumbnail", "publicacao"],
    "novela": ["estrategia", "radar", "roteiro", "visual", "midia", "audio", "thumbnail", "publicacao"],
    "novela_3d": ["estrategia", "radar", "roteiro", "visual", "midia", "audio", "thumbnail", "publicacao"],
    "drama": ["estrategia", "radar", "roteiro", "visual", "midia", "audio", "thumbnail", "publicacao"],
    "radar": ["radar"],
}

NOMES_EXIBICAO = {
    "estrategia": "Estratégia & Branding",
    "radar": "Radar Multi-Rede",
    "roteiro": "Roteiro & Continuidade",
    "midia": "Mídia Segura",
    "audio": "Áudio & Voz Neural",
    "visual": "Diretor Visual",
    "thumbnail": "Thumbnail & 3 Frames",
    "publicacao": "Monetização & YPP / Publicação & Limpeza",
}

# Bancos locais obrigatórios da camada determinística.
BANCOS_OBRIGATORIOS = (
    "ganchos.py",
    "fases_roteiro.py",
    "traducao_visual.py",
    "regras_virais.py",
    "seo.py",
    "anti_repeticao.py",
    "aprendizado.py",
)

# Tentativas por etapa antes do fallback estruturado (determinístico).
TENTATIVAS_POR_ETAPA = 2


def _canais_ids() -> tuple[list[str], bool]:
    """Lê os ids dos canais de ``content/canais.json`` (só config, sem segredo)."""
    canais_p = ROOT / "content" / "canais.json"
    if not canais_p.exists():
        return [], False
    try:
        dados = json.loads(canais_p.read_text(encoding="utf-8"))
    except Exception:
        return [], False
    brutos = dados.get("canais") if isinstance(dados, dict) else dados
    if isinstance(brutos, dict):
        # Formato real do arquivo: {"canais": {"<id>": {...}, ...}}.
        ids = []
        for chave, valor in brutos.items():
            if isinstance(valor, dict) and valor.get("id"):
                ids.append(str(valor["id"]))
            elif isinstance(chave, str) and chave.strip():
                ids.append(chave.strip())
        return ids, bool(ids)
    if not isinstance(brutos, list):
        return [], False
    ids = []
    for item in brutos:
        if isinstance(item, str) and item.strip():
            ids.append(item.strip())
        elif isinstance(item, dict):
            cid = item.get("id") or item.get("canal_id") or item.get("nome")
            if cid:
                ids.append(str(cid))
    return ids, True


def _tem_token_canal(canal_id: str) -> bool:
    """True se existe arquivo de token do YouTube para o canal.

    Checa SÓ a existência do arquivo (``os.path.exists``). Nenhum valor
    de credencial é lido. Candidatos: o token por canal na raiz de
    ``credentials/`` e o token dentro de ``credentials/channels/<id>/``.
    O arquivo ``google-youtube-<id>.json`` é a credencial OAuth do
    projeto (não é token) e NÃO conta como token presente.
    """
    seguro = "".join(c if (c.isalnum() or c in "-_") else "_" for c in canal_id)
    candidatos = (
        ROOT / "credentials" / "channels" / seguro / "youtube-tokens.json",
        ROOT / "credentials" / f"youtube-tokens-{seguro}.json",
    )
    return any(os.path.exists(p) for p in candidatos)


def _carregar_aprendizado_local(canal_id: str) -> tuple[dict, str, str, bool]:
    """Regras aprendidas do canal (só leitura de ``content/aprendizado-canais.json``).

    Devolve (aprendizado, fonte, gerado_em, aplicado). Sem arquivo, sem o
    canal ou com dados insuficientes, devolve a estrutura vazia e
    aplicado=False — o pipeline funciona exatamente como antes (o aprendizado
    só ADICIONA preferências; nunca muda o comportamento por falta dele).
    """
    try:
        aprendizado = carregar_aprendizado(canal_id)
    except Exception:
        return {}, "nenhuma", "", False
    if not isinstance(aprendizado, dict):
        return {}, "nenhuma", "", False
    gerado_em = str(aprendizado.get("gerado_em") or "")
    aplicado = bool(
        not aprendizado.get("dados_insuficientes")
        and (
            aprendizado.get("ganchos_vencedores")
            or aprendizado.get("titulos_modelo")
            or aprendizado.get("evitar_temas")
            or aprendizado.get("angulos_vencedores")
        )
    )
    fonte = "content/aprendizado-canais.json" if gerado_em else "nenhuma"
    return aprendizado, fonte, gerado_em, aplicado


def _normalizar_tendencias(brutas) -> list[dict]:
    """Normaliza tendências (str ou dict) para [{"tema", "fonte"}]."""
    if not brutas:
        return []
    if isinstance(brutas, (str, dict)):
        brutas = [brutas]
    out: list[dict] = []
    for item in brutas:
        if isinstance(item, dict):
            tema = str(item.get("tema") or item.get("titulo") or item.get("assunto") or "").strip()
            fonte = str(
                item.get("fonte") or item.get("origem") or item.get("categoria") or "Tendências"
            ).strip() or "Tendências"
        else:
            tema, fonte = str(item or "").strip(), "Tendências"
        if tema and all(t["tema"].lower() != tema.lower() for t in out):
            out.append({"tema": tema, "fonte": fonte})
    return out


# Tendências reais de radar_temas.buscar_temas() valem por no máximo 7 dias.
_TENDENCIAS_MAX_IDADE_DIAS = 7


def _coleta_valida(dados: dict | None) -> tuple[list[dict], str] | None:
    """Temas de uma coleta buscar_temas(), só se atualizada há <= 7 dias."""
    if not isinstance(dados, dict) or not isinstance(dados.get("temas"), list):
        return None
    atualizado = str(dados.get("atualizadoEm") or "")
    if atualizado:
        try:
            data = datetime.fromisoformat(atualizado)
            if datetime.now() - data > timedelta(days=_TENDENCIAS_MAX_IDADE_DIAS):
                return None
        except ValueError:
            pass
    return _normalizar_tendencias(dados.get("temas")), atualizado


def _carregar_tendencias_locais(canal_id: str) -> tuple[list[dict], str, str]:
    """Lê tendências REAIS de ``content/radar-temas-coleta.json`` (saída de
    ``robots/radar_temas.py``) ou de ``content/radar-temas.json`` (pautas
    curadas por canal). Só leitura.

    A camada de agentes continua 100% determinística e sem rede: estes
    arquivos são DADOS locais. Dois esquemas são aceitos:
    - saída de buscar_temas() em radar-temas-coleta.json:
      {"atualizadoEm": ISO, "temas": [...]}; usada só se atualizada há
      no máximo 7 dias (depois, cai para as pautas curadas);
    - pautas curadas em radar-temas.json:
      {"<canal>": {"pautas_validadas": [...]}}; sem data de validade
      (curadoria humana), vale o canal do orquestrador.
    A coleta fica em arquivo próprio para que buscar_temas() nunca
    sobrescreva as pautas curadas. Por compatibilidade, um
    radar-temas.json antigo no esquema de coleta também é lido (mesma
    validade de 7 dias). Devolve (tendencias, fonte, atualizado_em);
    sem arquivo ou sem dados válidos, ([], "nenhuma", "").
    """
    coleta_p = ROOT / "content" / "radar-temas-coleta.json"
    if coleta_p.exists():
        try:
            dados_c = json.loads(coleta_p.read_text(encoding="utf-8"))
        except Exception:
            dados_c = None
        valida = _coleta_valida(dados_c)
        if valida is not None:
            temas_c, atualizado_c = valida
            return temas_c, "radar-temas-coleta.json (buscar_temas)", atualizado_c
    radar_p = ROOT / "content" / "radar-temas.json"
    if not radar_p.exists():
        return [], "nenhuma", ""
    try:
        dados = json.loads(radar_p.read_text(encoding="utf-8"))
    except Exception:
        return [], "nenhuma", ""
    if not isinstance(dados, dict):
        return [], "nenhuma", ""
    if isinstance(dados.get("temas"), list):
        valida = _coleta_valida(dados)
        if valida is None:
            return [], "nenhuma", str(dados.get("atualizadoEm") or "")
        temas_r, atualizado_r = valida
        return temas_r, "radar-temas.json (buscar_temas)", atualizado_r
    entrada_canal = dados.get(canal_id)
    if isinstance(entrada_canal, dict) and isinstance(entrada_canal.get("pautas_validadas"), list):
        return (
            _normalizar_tendencias(entrada_canal["pautas_validadas"]),
            "radar-temas.json (pautas_validadas)",
            "",
        )
    return [], "nenhuma", ""


# ---------------------------------------------------------------------------
# Check de saída por agente: a etapa só é "ok" se a saída tem o essencial.
# ---------------------------------------------------------------------------

def _check_radar(res: dict) -> tuple[bool, str]:
    temas = res.get("temas")
    return (isinstance(temas, list) and bool(temas), "radar sem lista de temas")


def _check_roteiro(res: dict) -> tuple[bool, str]:
    rot = res.get("roteiro")
    if not isinstance(rot, dict):
        return False, "roteiro sem dict 'roteiro'"
    if rot.get("blocos") or rot.get("sentences"):
        return True, ""
    return False, "roteiro sem blocos nem sentences"


def _check_visual(res: dict) -> tuple[bool, str]:
    cenas = res.get("cenas")
    return (isinstance(cenas, list) and bool(cenas), "visual sem lista de cenas")


def _check_estrategia(res: dict) -> tuple[bool, str]:
    est = res.get("estrategia")
    if not isinstance(est, dict):
        return False, "estrategia sem dict 'estrategia'"
    if est.get("titulos"):
        return True, ""
    return False, "estrategia sem titulos"


def _check_midia(res: dict) -> tuple[bool, str]:
    return ("aprovado" in res, "midia sem campo 'aprovado'")


def _check_audio(res: dict) -> tuple[bool, str]:
    return ("texto_fala" in res, "audio sem campo 'texto_fala'")


def _check_thumbnail(res: dict) -> tuple[bool, str]:
    return (bool(res.get("headline")), "thumbnail sem headline")


def _check_publicacao(res: dict) -> tuple[bool, str]:
    return (bool(res.get("titulo")), "publicacao sem titulo")


_CHECKS_SAIDA = {
    "radar": _check_radar,
    "roteiro": _check_roteiro,
    "visual": _check_visual,
    "estrategia": _check_estrategia,
    "midia": _check_midia,
    "audio": _check_audio,
    "thumbnail": _check_thumbnail,
    "publicacao": _check_publicacao,
}


def _checar_saida(nome: str, resultado: dict) -> tuple[bool, str]:
    """Valida a saída de uma etapa; (True, '') quando está aproveitável."""
    if not isinstance(resultado, dict):
        return False, f"{nome} não retornou dict"
    if resultado.get("status") != "ok":
        return False, f"{nome} retornou status {resultado.get('status')!r}"
    check = _CHECKS_SAIDA.get(nome)
    if check is None:
        return True, ""
    return check(resultado)


# ---------------------------------------------------------------------------
# Fallback estruturado local (último recurso; nunca trava o pipeline).
# ---------------------------------------------------------------------------

def _fallback_estruturado(nome: str, entrada: dict, erro: str) -> dict:
    """Gera uma saída válida mínima para a etapa, via geradores locais."""
    tema = str(entrada.get("tema") or "Assunto em alta").strip()
    tipo = str(entrada.get("tipo") or "short").lower()
    canal_id = str(entrada.get("canal_id") or "jhonatansatiro1")
    base = {
        "agente": nome,
        "status": "ok",
        "recuperado": True,
        "fallback": True,
        "erro_original": erro,
        "fonte_geracao": "fallback_local",
    }
    if nome == "radar":
        dados = chamar_agente_json(
            f"Tendências atuais: {tema}\nTema de interesse: {tema}\n"
            f"Selecione os 10 melhores temas para vídeo.",
            perfil="radar",
        )
        return {**base, "temas": dados.get("temas", [])}
    if nome == "roteiro":
        perfil = "roteiro_longo" if tipo in {"longo", "long", "novela"} else "roteiro_short"
        dados = chamar_agente_json(f'Escreva um roteiro sobre "{tema}".', perfil=perfil)
        return {**base, "tipo": "longo" if perfil == "roteiro_longo" else "short", "roteiro": dados}
    if nome == "visual":
        dados = chamar_agente_json(f'Tema central: "{tema}"', perfil="visual")
        return {
            **base,
            "tema": tema,
            "palavras_proibidas": dados.get("palavras_proibidas", []),
            "cenas": dados.get("cenas", []),
            "plano_visual": dados,
        }
    if nome == "estrategia":
        titulo = montar_titulo(tema)
        estrategia = {
            "titulo": titulo,
            "titulos": [titulo, montar_titulo(tema, "A verdade sobre")],
            "descricao": montar_descricao(tema, titulo),
            "tags": montar_tags(tema),
        }
        return {**base, "titulo": titulo, "titulos": estrategia["titulos"],
                "descricao": estrategia["descricao"], "tags": estrategia["tags"],
                "canal": canal_id, "estrategia": estrategia}
    if nome == "midia":
        return {**base, "tema": tema, "aprovado": True, "problemas": [],
                "termos_proibidos": list(PALAVRAS_PROIBIDAS_GLOBAIS),
                "termos_seguros": palavras_chave_en(tema)}
    if nome == "audio":
        texto = normalizar_texto_fala(str(entrada.get("texto") or tema))
        palavras = len(texto.split())
        return {**base, "voz": "pt-BR", "texto_fala": texto, "trechos": [],
                "palavras": palavras,
                "duracao_estimada_seg": round(palavras / 2.5, 1)}
    if nome == "thumbnail":
        headline = montar_headline_thumb(tema)
        return {**base, "headline": headline,
                "frames": [{"indice": 0, "descricao": f"Frame de abertura: {tema}"}],
                "thumbnail": {"headline": headline, "titulo": montar_titulo(tema)}}
    if nome == "publicacao":
        titulo = montar_titulo(tema)
        return {**base, "canal": canal_id, "titulo": titulo,
                "descricao": montar_descricao(tema, titulo),
                "descricao_final": montar_descricao(tema, titulo),
                "tags": montar_tags(tema), "horario_sugerido": "18:00",
                "horario_sugerido_brasilia": "18:00",
                "token_presente": _tem_token_canal(canal_id),
                "conformidade_ypp": {"apto": True, "motivo": ""}}
    return {**base, "tema": tema}


class OrquestradorCentral:
    def __init__(self, canal_id: str = "jhonatansatiro1", usar_aprendizado: bool | None = None, **kwargs):
        self.canal_id = canal_id
        self.agentes = [NOMES_EXIBICAO[n] for n in REGISTRO_AGENTES]
        self._logs: list[str] = []
        # Aprendizado: None -> lê VIDEO_MAKER_APRENDIZADO ("0" desliga;
        # padrão ligado, igual ao checkbox da GUI em robots/app_gui.py).
        if usar_aprendizado is None:
            usar_aprendizado = os.environ.get("VIDEO_MAKER_APRENDIZADO", "1") != "0"
        self.usar_aprendizado = bool(usar_aprendizado)

    # -- log ---------------------------------------------------------------
    def _log(self, mensagem: str) -> None:
        linha = f"{datetime.now().isoformat(timespec='seconds')} [orquestrador] {mensagem}"
        self._logs.append(linha)
        logger.info(mensagem)

    # -- plano ------------------------------------------------------------
    def preparar_plano_producao(self, tema: str, tipo: str = "short", tendencias: list | None = None) -> dict:
        """Gera plano integrado de produção para o tema solicitado.

        ``tendencias`` (opcional): lista de tendências reais (str ou
        dict com tema/fonte) injetada pelo chamador — alimenta só a
        etapa de radar. Sem ela, o radar usa variações do tema.
        """
        cadeia = CADEIAS.get(tipo, CADEIAS["short"])
        plano = {
            "canal_id": self.canal_id,
            "tema": tema,
            "tipo": tipo,
            "status": "planejado",
            "agentes_envolvidos": [NOMES_EXIBICAO[n] for n in cadeia],
            "cadeia": cadeia,
            "duracao_alvo": 90 if tipo == "short" else (85 if tipo == "novela" else 1920),
        }
        lista_tend = _normalizar_tendencias(tendencias)
        if lista_tend:
            plano["tendencias"] = lista_tend
            plano["tendencias_fonte"] = "parametro"
        if tipo in {"novela", "novela_3d", "drama"}:
            try:
                from robots.novela_regras_3d import REGRAS_ESTILO_3D

                plano["motor_3d_novela"] = {
                    "regras_estilo": REGRAS_ESTILO_3D,
                    "subagentes_especializados": [
                        "Agente 1: Forma & Personagens",
                        "Agente 2: Cenário & Depth-of-Field",
                        "Agente 3: Informação como Objeto 3D",
                        "Agente 4: Expressões Faciais & Blink Transitions",
                        "Agente 5: Gestos Antecipados (5-6 frames)",
                        "Agente 6: Câmera Inquieta (~1 corte/s)",
                    ],
                }
            except Exception:
                plano["motor_3d_novela"] = {"erro": "robots.novela_regras_3d indisponível"}
        return plano

    # -- execução ---------------------------------------------------------
    def executar_agente(self, nome: str, entrada: dict) -> dict:
        """Executa UM agente localmente (sem cliente, sem rede)."""
        cls = REGISTRO_AGENTES.get(nome)
        if cls is None:
            return {"agente": nome, "status": "erro", "erro": f"Agente desconhecido: {nome!r}"}
        try:
            resultado = cls().executar(dict(entrada))
        except AgenteErro as exc:
            return {"agente": nome, "status": "erro", "erro": str(exc)}
        except Exception as exc:
            return {"agente": nome, "status": "erro", "erro": str(exc)}
        if not isinstance(resultado, dict):
            return {"agente": nome, "status": "erro", "erro": "Agente não retornou dict."}
        resultado.setdefault("agente", nome)
        resultado.setdefault("status", "ok")
        return resultado

    def _executar_etapa_com_recuperacao(
        self, nome: str, entrada: dict, tentativas: int = TENTATIVAS_POR_ETAPA
    ) -> dict:
        """Executa uma etapa com log, check de saída e recuperação autônoma.

        Tenta até ``tentativas`` vezes; se a saída continuar inválida,
        usa o fallback estruturado local e segue (nunca trava o pipeline).
        """
        ultimo_erro = ""
        for tentativa in range(1, tentativas + 1):
            self._log(f"etapa {nome}: tentativa {tentativa}/{tentativas}")
            resultado = self.executar_agente(nome, entrada)
            ok, motivo = _checar_saida(nome, resultado)
            if ok:
                resultado["tentativas"] = tentativa
                self._log(f"etapa {nome}: ok (tentativa {tentativa})")
                return resultado
            ultimo_erro = resultado.get("erro") or motivo
            self._log(f"etapa {nome}: falha na tentativa {tentativa}: {ultimo_erro}")
        self._log(f"etapa {nome}: usando fallback estruturado local ({ultimo_erro})")
        try:
            fallback = _fallback_estruturado(nome, entrada, ultimo_erro)
            ok, motivo = _checar_saida(nome, fallback)
            if ok:
                fallback["tentativas"] = tentativas
                self._log(f"etapa {nome}: recuperada via fallback estruturado")
                return fallback
            self._log(f"etapa {nome}: fallback inválido ({motivo})")
        except Exception as exc:  # pragma: no cover - defesa em profundidade
            self._log(f"etapa {nome}: fallback falhou ({exc})")
        return {
            "agente": nome,
            "status": "erro",
            "erro": ultimo_erro or "etapa falhou sem fallback válido",
            "tentativas": tentativas,
        }

    def executar_plano(self, plano: dict) -> dict:
        """Executa a cadeia de agentes do plano e devolve o relatório."""
        self._logs = []
        cadeia = plano.get("cadeia") or CADEIAS.get(plano.get("tipo", "short"), CADEIAS["short"])
        tendencias = _normalizar_tendencias(plano.get("tendencias"))
        entrada_base = {
            "tema": plano.get("tema", ""),
            "tipo": plano.get("tipo", "short"),
            "canal_id": plano.get("canal_id", self.canal_id),
        }
        entrada_base.update({k: v for k, v in plano.items() if k not in ("cadeia", "agentes_envolvidos", "tendencias", "tendencias_fonte")})
        self._log(f"pipeline iniciado: tema={entrada_base['tema']!r} tipo={entrada_base['tipo']} cadeia={cadeia}")
        if tendencias:
            self._log(f"tendências reais: {len(tendencias)} item(ns) via {plano.get('tendencias_fonte') or 'plano'}")
        # Aprendizado do canal (só leitura local; sem arquivo, segue sem ele).
        aprendizado: dict = {}
        aprendizado_fonte = "nenhuma"
        aprendizado_gerado_em = ""
        aprendizado_aplicado = False
        if self.usar_aprendizado:
            aprendizado, aprendizado_fonte, aprendizado_gerado_em, aprendizado_aplicado = (
                _carregar_aprendizado_local(entrada_base.get("canal_id") or self.canal_id)
            )
            if aprendizado_aplicado:
                self._log(
                    f"aprendizado aplicado: {len(aprendizado.get('ganchos_vencedores') or [])} gancho(s), "
                    f"{len(aprendizado.get('titulos_modelo') or [])} título(s) modelo, "
                    f"{len(aprendizado.get('evitar_temas') or [])} termo(s) a evitar "
                    f"(fonte: {aprendizado_fonte})"
                )
        resultados: dict[str, dict] = {}
        for nome in cadeia:
            entrada = dict(entrada_base)
            if self.usar_aprendizado and aprendizado:
                entrada["aprendizado"] = aprendizado
            # Radar recebe as tendências reais (só ele as consome).
            if nome == "radar" and tendencias:
                entrada["tendencias"] = tendencias
            # Roteiro usa o 1º tema do radar quando nenhum tema foi dado.
            if nome == "roteiro" and not str(entrada.get("tema") or "").strip():
                temas_radar = (resultados.get("radar") or {}).get("temas") or []
                if temas_radar and isinstance(temas_radar[0], dict) and temas_radar[0].get("tema"):
                    entrada["tema"] = str(temas_radar[0]["tema"])
            # Encadeia saídas: roteiro alimenta visual/áudio/thumbnail.
            if nome == "visual" and isinstance(resultados.get("roteiro"), dict):
                rot = resultados["roteiro"].get("roteiro") or {}
                entrada["cenas"] = rot.get("blocos") or rot.get("sentences") or []
            if nome == "audio" and isinstance(resultados.get("roteiro"), dict):
                rot = resultados["roteiro"].get("roteiro") or {}
                blocos = rot.get("blocos") or rot.get("sentences") or []
                entrada["texto"] = " ".join(
                    str(b.get("texto") or b.get("text") or "") for b in blocos
                )
            if nome == "thumbnail" and isinstance(resultados.get("estrategia"), dict):
                titulos = (resultados["estrategia"].get("estrategia") or {}).get("titulos") or []
                if titulos:
                    entrada["titulo"] = titulos[0]
            resultados[nome] = self._executar_etapa_com_recuperacao(nome, entrada)
        ok = sum(1 for r in resultados.values() if r.get("status") == "ok")
        recuperadas = [n for n, r in resultados.items() if r.get("recuperado")]
        status = "concluido" if ok == len(resultados) else "parcial"
        self._log(f"pipeline finalizado: status={status} agentes_ok={ok}/{len(resultados)} recuperadas={recuperadas}")
        return {
            "canal_id": self.canal_id,
            "tema": plano.get("tema", ""),
            "tipo": plano.get("tipo", "short"),
            "status": status,
            "agentes_ok": f"{ok}/{len(resultados)}",
            "etapas_recuperadas": recuperadas,
            "aprendizado_aplicado": aprendizado_aplicado,
            "aprendizado_fonte": aprendizado_fonte,
            "aprendizado_gerado_em": aprendizado_gerado_em,
            "resultados": resultados,
            "logs": list(self._logs),
        }

    def validar_entrega_item_a_item(self, relatorio: dict) -> dict:
        """Valida o relatório de execução item a item (sem inventar sucesso)."""
        itens = []
        for nome, res in (relatorio.get("resultados") or {}).items():
            ok_saida, motivo = _checar_saida(nome, res) if res.get("status") == "ok" else (False, res.get("erro") or "")
            item = {
                "agente": nome,
                "status": res.get("status"),
                "ok": res.get("status") == "ok" and ok_saida,
                "erro": res.get("erro"),
                "recuperado": bool(res.get("recuperado")),
                "fallback": bool(res.get("fallback")),
                "tentativas": res.get("tentativas", 1),
            }
            if not ok_saida and res.get("status") == "ok":
                item["erro"] = motivo
            # Avisos do playbook viral sobre o roteiro entregue.
            if nome == "roteiro" and isinstance(res.get("roteiro"), dict):
                rot = res["roteiro"]
                if isinstance(rot.get("blocos"), list):
                    item["avisos_regras_virais"] = validar_roteiro_short(rot["blocos"])
                elif isinstance(rot.get("sentences"), list):
                    item["avisos_regras_virais"] = validar_roteiro_longo(rot["sentences"])
            itens.append(item)
        return {"status_geral": relatorio.get("status"), "itens": itens}

    def executar_pipeline_harmonizado(self, tema: str, tipo: str = "short", tendencias: list | None = None) -> dict:
        """Atalho: preparar plano + executar + validar.

        Retorna dict com ``status`` ("concluido" quando todas as etapas
        rodam) e ``etapas`` com roteiro/visual/thumbnail. Antes de rodar,
        checa anti-repetição no histórico local (só leitura).

        ``tendencias`` (opcional): tendências reais injetadas pelo
        chamador (ex.: saída de ``radar_temas.buscar_temas``). Sem ela,
        o orquestrador tenta ``content/radar-temas-coleta.json`` (coleta)
        ou ``content/radar-temas.json`` (pautas curadas) (só leitura,
        ver ``_carregar_tendencias_locais``); sem arquivo válido, o
        radar usa variações do tema. A origem fica registrada em
        ``tendencias_fonte`` / ``tendencias_qtd`` /
        ``tendencias_atualizado_em`` no relatório.
        """
        usados = carregar_usados()
        tema_repetido = ja_usado(tema, usados=usados)
        sugestao = sugerir_variacao(tema, usados=usados) if tema_repetido else None
        if tendencias is not None:
            lista_tend = _normalizar_tendencias(tendencias)
            fonte_tend = "parametro"
            atualizado_tend = ""
        else:
            lista_tend, fonte_tend, atualizado_tend = _carregar_tendencias_locais(self.canal_id)
        plano = self.preparar_plano_producao(tema, tipo, tendencias=lista_tend or None)
        if lista_tend and fonte_tend != "parametro":
            plano["tendencias_fonte"] = fonte_tend
        relatorio = self.executar_plano(plano)
        relatorio["validacao"] = self.validar_entrega_item_a_item(relatorio)
        resultados = relatorio.get("resultados") or {}
        relatorio["etapas"] = {
            etapa: resultados.get(etapa) or {"status": "nao_executado"}
            for etapa in ("roteiro", "visual", "thumbnail")
        }
        relatorio["tema_repetido"] = tema_repetido
        relatorio["sugestao_variacao"] = sugestao
        relatorio["tendencias_fonte"] = fonte_tend
        relatorio["tendencias_qtd"] = len(lista_tend)
        relatorio["tendencias_atualizado_em"] = atualizado_tend
        if tema_repetido:
            self._log(f"anti-repetição: tema já usado no histórico; sugestão={sugestao!r}")
            relatorio["logs"] = list(self._logs)
        return relatorio

    # -- diagnóstico REAL ---------------------------------------------------
    def diagnosticar_harmonia_sistema(self) -> dict:
        """Verifica agentes, canais, bancos locais e tokens por canal."""
        motivos: list[str] = []

        # 1) Registro de agentes (8 esperados).
        n_agentes = len(REGISTRO_AGENTES)
        if n_agentes != 8:
            motivos.append(f"registro de agentes com {n_agentes}/8 agentes")

        # 2) Canais (content/canais.json).
        canais_ids, canais_ok = _canais_ids()
        if not canais_ok:
            motivos.append("content/canais.json ausente ou inválido")
        elif not canais_ids:
            motivos.append("content/canais.json sem canais")

        # 3) Bancos locais determinísticos.
        bancos_ok = all((BANCOS_DIR / nome).exists() for nome in BANCOS_OBRIGATORIOS)
        if bancos_ok:
            try:
                from . import bancos as _bancos  # noqa: F401

                bancos_ok = all(
                    hasattr(_bancos, nome)
                    for nome in (
                        "gancho_para",
                        "bloco_short",
                        "traduzir_busca_visual",
                        "validar_roteiro_short",
                        "montar_titulo",
                        "ja_usado",
                    )
                )
            except Exception:
                bancos_ok = False
        if not bancos_ok:
            motivos.append("bancos locais (robots/agentes/bancos/) incompletos")

        # 4) templates/bancos (legado; reportado, não bloqueia sozinho).
        templates_bancos_ok = (ROOT / "templates" / "bancos").exists()

        # 5) Tokens do YouTube por canal (só existência do arquivo).
        canais_info = [
            {"canal_id": cid, "credencial_presente": _tem_token_canal(cid)}
            for cid in canais_ids
        ]
        sem_token = [c["canal_id"] for c in canais_info if not c["credencial_presente"]]
        if sem_token:
            motivos.append(f"sem token do YouTube: {', '.join(sem_token)}")

        # 6) Aprendizado (informativo; ausência NÃO degrada — o pipeline
        # funciona sem ele, apenas sem preferências aprendidas).
        try:
            _doc_apr, _gerado_apr = carregar_aprendizado_geral()
            aprendizado_presente = bool(_doc_apr.get("canais"))
            aprendizado_gerado_em = _gerado_apr
        except Exception:
            aprendizado_presente, aprendizado_gerado_em = False, ""

        status_geral = "ok" if not motivos else "degradado"
        return {
            "canais_ativos": canais_ok,
            "canais_quantidade": len(canais_ids),
            "agentes_carregados": n_agentes,
            "bancos_locais_ok": bancos_ok,
            "templates_bancos_ok": templates_bancos_ok,
            "api_externa": False,
            "canais": canais_info,
            "canais_sem_token": sem_token,
            "aprendizado_presente": aprendizado_presente,
            "aprendizado_gerado_em": aprendizado_gerado_em,
            "status_geral": status_geral,
            "motivo": "; ".join(motivos) if motivos else "",
        }


def obter_orquestrador(canal_id: str = "jhonatansatiro1", usar_aprendizado: bool | None = None) -> OrquestradorCentral:
    return OrquestradorCentral(canal_id, usar_aprendizado=usar_aprendizado)
