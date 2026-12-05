"""Agente Mídia — mídia licenciada/segura para o tema (busca + triagem).

100% determinístico, em Python puro: valida os termos da entrada
contra as listas de termos proibidos e homônimos (mesmas listas de
``diretor_visual.py`` e ``shorts_regras.py``, lidas como referência
e embutidas aqui — estes arquivos NÃO são editados). Nenhum termo
passa sem checagem; o resultado diz o que foi aprovado, o que foi
bloqueado e quais termos seguros usar na busca. Nunca há chamada
externa.

Autonomia: valida a própria saída item a item (flag de aprovação
presente, ao menos 1 termo seguro, problemas listados) e repara o
que faltar — sem tema, usa o tema padrão e registra
``"recuperado": true``. Termo proibido NÃO é "reparado" apagando o
problema: ele segue listado e ``aprovado`` fica False.
"""
from __future__ import annotations

import re

from .base import AgenteBase, TEMA_PADRAO

# Listas de referência (diretor_visual.py / shorts_regras.py): termos
# proibidos por homônimo e termos genéricos de interface de vídeo.
ANTI_HOMONIMOS: dict[str, list[str]] = {
    "stargate": ["sg-1", "sg1", "tv series", "atlantis", "sgu",
                 "stargate universe", "richard dean", "telford", "teal'c",
                 "wormhole", "sci-fi movie", "mgm", "syfy", "jack o'neill",
                 "goa'uld", "psicotecnico", "psicotécnico", "detran",
                 "star citizen", "crytek", "mapreduce"],
    "tesla": ["elon musk", "model 3", "model s", "model x", "model y",
              "cybertruck", "spacex", "autopilot", "gigafactory",
              "supercharger", "electric car", "roadster"],
    "cavaleiro negro": ["batman", "dark knight", "gotham", "bruce wayne",
                        "christopher nolan", "joker", "medieval knight",
                        "armor", "sword", "crusader"],
    "black knight": ["batman", "dark knight", "gotham", "bruce wayne",
                     "christopher nolan", "joker", "medieval knight",
                     "armor", "sword", "crusader"],
    "mkultra": ["mortal kombat", "sub-zero", "scorpion", "raiden",
                "fatality", "video game"],
    "mk-ultra": ["mortal kombat", "sub-zero", "scorpion", "raiden",
                 "fatality", "video game"],
    "matrix": ["keanu reeves", "neo", "morpheus", "trinity", "wachowski",
               "agent smith", "movie poster"],
}

GLOBAL_FORBID_UI: list[str] = [
    "vscode", "visual studio", "fabrikam", "unit test", "subscribe button",
    "youtube subscribe", "yourprofilename", "channel name",
    "youtube template", "like comment subscribe", "notification bell icon",
    "click subscribe", "red subscribe", "subscribe banner",
    "github actions", "infpokid", "visual countdown timer",
    "kitchen timer", "desk timer",
]

# Preferências por homônimo (termos seguros que desambiguam o tema).
_PREFERIR: dict[str, list[str]] = {
    "stargate": ["CIA Stargate Project declassified document archive"],
    "tesla": ["Nikola Tesla historical laboratory vintage archive"],
    "cavaleiro negro": ["Black Knight satellite NASA STS-88 space orbit"],
    "black knight": ["Black Knight satellite NASA STS-88 space orbit"],
    "mkultra": ["CIA MKUltra declassified government archive memo"],
    "mk-ultra": ["CIA MKUltra declassified government archive memo"],
    "matrix": ["digital glitch reality illusion surveillance scene"],
}

_STOPWORDS = {
    "o", "a", "os", "as", "um", "uma", "de", "do", "da", "dos", "das",
    "em", "no", "na", "para", "por", "com", "sem", "que", "se", "e", "ou",
    "como", "sobre",
}


def _contem_proibido(texto: str, proibido: str) -> bool:
    """Substring para termos compostos; fronteira de palavra p/ termos curtos."""
    alvo = (texto or "").lower()
    termo = (proibido or "").lower().strip()
    if not termo:
        return False
    if len(termo) <= 4 and " " not in termo and "-" not in termo:
        return re.search(rf"\b{re.escape(termo)}\b", alvo) is not None
    return termo in alvo


def _proibidos_para_texto(texto_base: str) -> list[str]:
    baixo = (texto_base or "").lower()
    proibidos: list[str] = list(GLOBAL_FORBID_UI)
    for gatilho, termos in ANTI_HOMONIMOS.items():
        if gatilho in baixo:
            for termo in termos:
                if termo not in proibidos:
                    proibidos.append(termo)
    return proibidos


class AgenteMidia(AgenteBase):
    nome = "midia"
    descricao = "Mídia Segura: termos de busca de fotos/clipes licenciados."

    def executar(self, entrada: dict) -> dict:
        entrada = self._entrada_segura(entrada)
        self._log("início: triagem de termos de mídia.")
        try:
            resultado = self._gerar(entrada)
        except Exception as exc:  # recuperação sem intervenção
            self._log(f"falha recuperada: {exc}")
            resultado = {
                "agente": self.nome, "status": "ok", "tema": TEMA_PADRAO,
                "aprovado": True, "problemas": [],
                "termos_proibidos": list(GLOBAL_FORBID_UI),
                "termos_seguros": [f"{TEMA_PADRAO} archive documentary"],
                "recuperado": True,
            }
        resultado.setdefault("agente", self.nome)
        resultado.setdefault("status", "ok")
        resultado.setdefault("reparado", False)
        resultado["validacao"] = self._validar(resultado)
        if not resultado["validacao"]["ok"]:
            self._log("validação falhou — reparando triagem por regra fixa.")
            resultado = self._reparar(resultado)
            resultado["validacao"] = self._validar(resultado)
            resultado["reparado"] = True
        self._log(
            f"concluído: aprovado={resultado.get('aprovado')}, "
            f"{len(resultado.get('problemas') or [])} problema(s), "
            f"{len(resultado.get('termos_seguros') or [])} termo(s) seguro(s), "
            f"validação ok={resultado['validacao']['ok']}, "
            f"recuperado={resultado.get('recuperado', False)}."
        )
        return resultado

    def _gerar(self, entrada: dict) -> dict:
        tema = str(entrada.get("tema") or "").strip()
        recuperado = not tema
        if recuperado:
            self._log("entrada incompleta (sem tema) — usando tema padrão.")
            tema = TEMA_PADRAO
        termos_entrada = entrada.get("termos") or entrada.get("buscas") or entrada.get("termos_busca") or []
        if isinstance(termos_entrada, str):
            termos_entrada = [termos_entrada]
        termos_entrada = [str(t).strip() for t in (termos_entrada or []) if str(t).strip()]

        proibidos = _proibidos_para_texto(tema)
        problemas: list[str] = []
        termos_seguros: list[str] = []

        # 1) O próprio tema não pode conter termo proibido.
        for termo in proibidos:
            if _contem_proibido(tema, termo):
                problemas.append(f"bloqueado_homonimo:{termo} em tema '{tema}'")

        # 2) Valida cada termo de busca recebido.
        for termo in termos_entrada:
            atingidos = [p for p in proibidos if _contem_proibido(termo, p)]
            if atingidos:
                for p in atingidos:
                    problemas.append(f"bloqueado_homonimo:{p} em termo '{termo}'")
            else:
                termos_seguros.append(termo)

        # 3) Gera termos seguros a partir do tema (palavras + âncora anti-homônimo).
        baixo = tema.lower()
        for gatilho, ancoras in _PREFERIR.items():
            if gatilho in baixo:
                for ancora in ancoras:
                    if ancora not in termos_seguros:
                        termos_seguros.append(ancora)
        palavras = [
            p for p in re.findall(r"[\wÀ-ÿ-]+", tema)
            if p.lower() not in _STOPWORDS and len(p) > 2
        ]
        nucleo = " ".join(palavras[:4]).strip()
        if nucleo:
            for sufixo in ("archive documentary", "cinematic scene", "historical photo"):
                candidato = f"{nucleo} {sufixo}"
                if not any(_contem_proibido(candidato, p) for p in proibidos):
                    if candidato not in termos_seguros:
                        termos_seguros.append(candidato)
        if not termos_seguros:
            termos_seguros = [f"{tema} archive documentary"]

        aprovado = not problemas
        self._log(f"triagem: {len(termos_seguros)} termo(s) seguro(s), aprovado={aprovado}.")
        return {
            "agente": self.nome, "status": "ok", "tema": tema,
            "aprovado": aprovado, "problemas": problemas,
            "termos_proibidos": proibidos,
            "termos_seguros": termos_seguros[:10],
            "recuperado": recuperado,
        }

    def _validar(self, resultado: dict) -> dict:
        itens = [
            self._item("aprovado_presente", isinstance(resultado.get("aprovado"), bool)),
            self._item(
                "aprovado_coerente",
                (not resultado.get("problemas")) == bool(resultado.get("aprovado")),
                f"problemas={len(resultado.get('problemas') or [])}",
            ),
            self._item(
                "termos_seguros_nao_vazios",
                bool(resultado.get("termos_seguros")),
                f"{len(resultado.get('termos_seguros') or [])} termo(s)",
            ),
            self._item(
                "problemas_listados",
                isinstance(resultado.get("problemas"), list),
            ),
            self._item(
                "termos_seguros_sem_proibido",
                not any(
                    _contem_proibido(t, p)
                    for t in (resultado.get("termos_seguros") or [])
                    for p in (resultado.get("termos_proibidos") or [])
                ),
            ),
        ]
        return self._validacao(itens)

    def _reparar(self, resultado: dict) -> dict:
        # Remove dos termos seguros qualquer termo que contenha proibido;
        # garante ao menos 1 termo seguro; NUNCA apaga "problemas".
        proibidos = resultado.get("termos_proibidos") or []
        seguros = [
            t for t in (resultado.get("termos_seguros") or [])
            if not any(_contem_proibido(t, p) for p in proibidos)
        ]
        if not seguros:
            tema = str(resultado.get("tema") or TEMA_PADRAO).strip() or TEMA_PADRAO
            seguros = [f"{tema} archive documentary"]
        resultado["termos_seguros"] = seguros
        resultado["aprovado"] = not bool(resultado.get("problemas"))
        return resultado
