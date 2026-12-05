"""Agente Publicação — monetização/YPP, checklist e plano de publicação.

Cobre os papéis 7 (Monetização & YPP) e 8 (Publicação & Limpeza) do
orquestrador antigo: gera título, descrição, tags, horário sugerido,
checklist de conformidade e o plano de publicação por canal.

100% determinístico, em Python puro. Nunca há chamada externa e
nenhum valor de credencial é lido ou reproduzido: o plano aponta
APENAS para os caminhos locais dos arquivos de credencial do canal.

Credenciais (só caminhos — nenhum valor é lido, aberto ou reproduzido):
- OAuth compartilhado: credentials/google-youtube.json
- Token por canal: credentials/youtube-tokens-<canal>.json ou
  credentials/channels/<canal>/youtube-tokens.json
- A presença do token é checada NO DISCO a cada execução (só
  ``Path.exists`` — mesma regra do orquestrador): se o token de um
  canal for gerado depois, ``token_presente`` passa a True sozinho,
  sem precisar editar este arquivo.
- Em 05/12/2026 os canais spot-the-glitch e constelacao-sistemica-terapia
  ainda não tinham token — é preciso autorizar o canal antes de
  publicar por ele.
- Os tokens existentes tinham o access_token expirado (26-27 nov 2026),
  mas todos têm refresh_token: a renovação é feita pelo fluxo normal do
  youtube.js, na hora de publicar.

Autonomia: valida a própria saída item a item (título, descrição e
tags presentes; horário sugerido presente; flag de token presente)
e repara o que faltar — sem tema, usa o tema padrão e registra
``"recuperado": true``. Sem token no canal, NÃO inventa publicação:
sinaliza ``token_presente: false`` e orienta autorizar o canal.
"""
from __future__ import annotations

import re
from pathlib import Path

from .base import AgenteBase, TEMA_PADRAO

CHECKLIST_YPP = [
    "Conteúdo original (sem re-upload de terceiros sem transformação)",
    "Sem música com direitos autorais sem licença",
    "Sem desinformação ou alegação sem fonte",
    "Thumbnail e título sem clickbait enganoso",
    "Descrição com links e divulgação de parcerias, se houver",
    "Idioma e metadados conferem com o canal",
]

# Raiz do projeto (este arquivo vive em robots/agentes/agentes/).
ROOT = Path(__file__).resolve().parent.parent.parent.parent

# Caminhos relativos possíveis do token do canal (mesma regra do
# orquestrador em robots/agentes/orquestrador.py::_tem_token_canal).
_CANDIDATOS_TOKEN: tuple[str, str] = (
    "credentials/channels/{canal}/youtube-tokens.json",
    "credentials/youtube-tokens-{canal}.json",
)

# Caminhos de credencial por canal (só caminhos — nenhum valor é
# lido, aberto ou reproduzido aqui).
OAUTH_COMPARTILHADO = "credentials/google-youtube.json"
# Token local sem canal identificado (não associado a nenhum canal).
TOKEN_SEM_CANAL_IDENTIFICADO = "credentials/youtube-tokens-889cb014.json"

# Horário sugerido por canal (horário de Brasília) — regra fixa.
HORARIO_POR_CANAL: dict[str, str] = {
    "jhonatansatiro1": "19:00",
    "jhonatan-diaadia": "18:00",
    "spot-the-glitch": "20:00",
    "constelacao-sistemica-terapia": "10:00",
    "drama-shorts-play": "19:30",
}
HORARIO_PADRAO = "19:00"

_TAGS_BASE = ["mistério", "curiosidades", "você sabia", "fatos chocantes"]


def _limitar_titulo(titulo: str, limite: int = 50) -> str:
    titulo = re.sub(r"\s+", " ", str(titulo or "")).strip()
    if len(titulo) <= limite:
        return titulo
    corte = titulo[:limite].rsplit(" ", 1)[0].strip()
    return corte or titulo[:limite].strip()


def _plano_credenciais(canal: str) -> dict:
    """Plano de credencial do canal: checagem REAL no disco.

    Só verifica a EXISTÊNCIA do arquivo (``Path.exists``). Nenhum
    valor de credencial é lido. Assim, quando o token de um canal
    for gerado depois, ``token_presente`` passa a True sozinho.
    """
    seguro = "".join(c if (c.isalnum() or c in "-_") else "_" for c in canal)
    token_arquivo = None
    for modelo in _CANDIDATOS_TOKEN:
        relativo = modelo.format(canal=seguro)
        if (ROOT / relativo).exists():
            token_arquivo = relativo
            break
    token_presente = token_arquivo is not None
    if token_presente:
        observacao = (
            f"Token local presente para este canal ({token_arquivo}). "
            "A renovação, quando necessária, é feita via refresh_token "
            "pelo fluxo normal do youtube.js na hora de publicar."
        )
    else:
        observacao = (
            "Não há token local para este canal (nem arquivo "
            "youtube-tokens-<canal>.json). É preciso autorizar/conectar "
            "o canal antes de publicar por ele."
        )
    return {
        "oauth_compartilhado": OAUTH_COMPARTILHADO,
        "token_arquivo": token_arquivo,
        "token_presente": token_presente,
        "diretorio_canal": (
            f"credentials/channels/{seguro}/"
            if (ROOT / "credentials" / "channels" / seguro).exists()
            else None
        ),
        "token_sem_canal_identificado": TOKEN_SEM_CANAL_IDENTIFICADO,
        "observacao": observacao,
    }


class AgentePublicacao(AgenteBase):
    nome = "publicacao"
    descricao = "Monetização & YPP + Publicação & Limpeza: checklist e texto final."

    def executar(self, entrada: dict) -> dict:
        entrada = self._entrada_segura(entrada)
        self._log("início: plano de publicação.")
        try:
            resultado = self._gerar(entrada)
        except Exception as exc:  # recuperação sem intervenção
            self._log(f"falha recuperada: {exc}")
            credenciais = _plano_credenciais("jhonatansatiro1")
            resultado = self._montar(TEMA_PADRAO, "jhonatansatiro1", credenciais, True)
        resultado.setdefault("agente", self.nome)
        resultado.setdefault("status", "ok")
        resultado.setdefault("reparado", False)
        resultado["validacao"] = self._validar(resultado)
        if not resultado["validacao"]["ok"]:
            self._log("validação falhou — reparando plano de publicação por regra fixa.")
            resultado = self._reparar(resultado)
            resultado["validacao"] = self._validar(resultado)
            resultado["reparado"] = True
        self._log(
            f"concluído: canal={resultado.get('canal')}, "
            f"token_presente={resultado.get('token_presente')}, "
            f"horário={resultado.get('horario_sugerido')}, "
            f"validação ok={resultado['validacao']['ok']}, "
            f"recuperado={resultado.get('recuperado', False)}."
        )
        return resultado

    def _gerar(self, entrada: dict) -> dict:
        tema = str(entrada.get("tema") or "").strip()
        canal = str(
            entrada.get("canal") or entrada.get("canal_id") or ""
        ).strip()
        recuperado = not tema or not canal
        if not tema:
            self._log("entrada incompleta (sem tema) — usando tema padrão.")
            tema = TEMA_PADRAO
        if not canal:
            self._log("entrada incompleta (sem canal) — usando jhonatansatiro1.")
            canal = "jhonatansatiro1"
        credenciais = _plano_credenciais(canal)
        if not credenciais["token_presente"]:
            self._log(
                f"atenção: canal {canal} sem token local — publicação por "
                "este canal exige autorizar o canal antes."
            )
        return self._montar(tema, canal, credenciais, recuperado)

    def _montar(self, tema: str, canal: str, credenciais: dict, recuperado: bool) -> dict:
        titulo = _limitar_titulo(f"{tema} — A Verdade Revelada")
        palavras = [p.lower() for p in re.findall(r"[\wÀ-ÿ-]+", tema) if len(p) > 2]
        tags = list(dict.fromkeys([tema.lower()] + palavras + _TAGS_BASE))[:10]
        descricao = (
            f"{titulo}\n\n"
            f"Neste vídeo, investigamos {tema} e revelamos os detalhes "
            "mais surpreendentes sobre o assunto.\n\n"
            "Se inscreva no canal e ative o sininho para não perder o próximo vídeo.\n\n"
            "#mistério #curiosidades #vocêsabia"
        )
        return {
            "agente": self.nome, "status": "ok", "canal": canal,
            "titulo": titulo, "descricao": descricao,
            "descricao_final": descricao, "tags": tags,
            "horario_sugerido": HORARIO_POR_CANAL.get(canal, HORARIO_PADRAO),
            "horario_sugerido_brasilia": HORARIO_POR_CANAL.get(canal, HORARIO_PADRAO),
            "token_presente": credenciais["token_presente"],
            "credenciais": credenciais,
            "conformidade_ypp": (
                "Conteúdo original, sem música com direitos autorais e sem "
                "clickbait enganoso — apto à revisão de monetização (YPP) "
                "após conferência do checklist."
            ),
            "checklist_ypp": list(CHECKLIST_YPP),
            "limpeza": [
                "Remover arquivos temporários de render",
                "Arquivar roteiro e plano visual em content/",
                "Registrar o vídeo no histórico do canal",
            ],
            "fonte_geracao": "deterministico_local",
            "recuperado": recuperado,
        }

    def _validar(self, resultado: dict) -> dict:
        tags = resultado.get("tags") or []
        credenciais = resultado.get("credenciais") or {}
        itens = [
            self._item("titulo_presente", bool(str(resultado.get("titulo") or "").strip()), str(resultado.get("titulo") or "")),
            self._item("descricao_presente", bool(str(resultado.get("descricao") or "").strip())),
            self._item("tags_presentes", isinstance(tags, list) and len(tags) >= 1, f"{len(tags)} tag(s)"),
            self._item("horario_sugerido_presente", bool(str(resultado.get("horario_sugerido") or "").strip())),
            self._item("token_presente_flag", isinstance(resultado.get("token_presente"), bool)),
            self._item(
                "token_coerente_com_canal",
                bool(resultado.get("token_presente")) == bool(credenciais.get("token_arquivo")),
                f"canal={resultado.get('canal')}",
            ),
            self._item("checklist_ypp_presente", bool(resultado.get("checklist_ypp"))),
        ]
        return self._validacao(itens)

    def _reparar(self, resultado: dict) -> dict:
        tema = TEMA_PADRAO
        canal = str(resultado.get("canal") or "jhonatansatiro1").strip() or "jhonatansatiro1"
        if not str(resultado.get("titulo") or "").strip():
            resultado["titulo"] = _limitar_titulo(f"{tema} — A Verdade Revelada")
        if not str(resultado.get("descricao") or "").strip():
            resultado["descricao"] = resultado["titulo"] + "\n\nSe inscreva no canal."
            resultado["descricao_final"] = resultado["descricao"]
        tags = resultado.get("tags") or []
        if not isinstance(tags, list) or not tags:
            resultado["tags"] = [tema.lower()] + list(_TAGS_BASE)
        if not str(resultado.get("horario_sugerido") or "").strip():
            resultado["horario_sugerido"] = HORARIO_POR_CANAL.get(canal, HORARIO_PADRAO)
            resultado["horario_sugerido_brasilia"] = resultado["horario_sugerido"]
        credenciais = _plano_credenciais(canal)
        resultado["credenciais"] = credenciais
        resultado["token_presente"] = credenciais["token_presente"]
        resultado["canal"] = canal
        if not resultado.get("checklist_ypp"):
            resultado["checklist_ypp"] = list(CHECKLIST_YPP)
        return resultado
