# Proposta — Remoção da IA local e substituição por agentes remotos (via API)

Projeto: `noviso123/CreatorYoutube` — cópia local `~/workspace/projects/CreatorYoutube/`
Data: 2026-12-05 · Fase: inventário + projeto da substituição
Regra do usuário: **NÃO usar IA local** (remover/substituir IA local, IA local,
agentes, llama, `localhost:11434`, NIM local). Tudo somente com agentes e
orquestradores externos/via API. **NÃO remover credentials. Nenhuma credencial é
reproduzida neste documento.**

> Esta é uma PROPOSTA. Nenhum arquivo existente foi editado nesta fase; somente este
> arquivo foi criado. A execução (remoção + criação da nova camada) é uma fase posterior.

---

## 1. Inventário — método

Grep case-insensitive em TODA a cópia local, excluindo `credentials/` (não aberta),
`.git` e binários (`.pyc`, `.exe`, `.dll`), pelos termos:

`ia-local`, `llama`, `localhost:11434`, `127.0.0.1:11434`, `IA local`,
`agentes`, `claude-code`, `claude_code`, `nvidia nim`, `nim`, `local llm`,
`lm studio`, `gpt4all`, `local-ai`.

Complementos: grep por `localhost`, `127.0.0.1`, `0.0.0.0`, `:8082` (para achar
endpoints locais que não contêm os termos acima) e grep por símbolos
(`AGENTES.`, `chamar_agente`, `agentes`) para mapear os chamadores reais.

**Resultado: 90 ocorrências em 22 arquivos.**

### 1.1 Contagem por classe

| Classe | Definição | Linhas |
|---|---|---|
| (a) Código ativo que chama IA local | 15 |
| (b) Referência em doc/comentário/string apenas | 60 |
| (c) Nome de arquivo/módulo | 3 |
| (d) Falso positivo | 12 |
| **Total** | **90** |

### 1.2 Ocorrências por arquivo

| Arquivo | Linhas | Classes |
|---|---|---|
| `robots/agentes/` | 24 | (a) 13 · (b) 8 · (d) 3 |
| `robots/app_gui.py` | 12 | (a) 2 · (b) 10 |
| `content/historico-auditoria-ia.json` | 9 | (b) 9 |
| `robots/roteiro.py` | 6 | (b) 6 |
| `robots/shorts_maker.py` | 5 | (b) 4 · (c) 1 |
| `robots/radar_temas.py` | 5 | (b) 5 |
| `robots/gerar_video.py` | 4 | (b) 4 |
| `content/historico_midias_jhonatan-satiro.json` | 3 | (d) 3 |
| `RELATORIO_FASE1_AUDITORIA_IA_LOCAL_2026-12-05.md` | 3 | (b) 3 |
| `robots/rodada_shorts_canais.py` | 2 | (b) 2 |
| `docs/transcricoes/transcript_u6du22ySnC4.json` | 2 | (b) 2 |
| `docs/transcricoes/transcricao_completa.txt` | 2 | (b) 2 |
| `content/semana_longos_2026_11_24/roteiros/jhonatan-satiro_dia25.txt` | 2 | (d) 2 |
| `content/semana_longos_2026_11_24/programacao_completa_5_canais.json` | 2 | (d) 2 |
| `_reconstrucao-manifesto-raiz-docs-content.md` | 2 | (c) 2 |
| `robots/shorts_regras.py` | 1 | (b) 1 |
| `robots/rodada_longos_canais.py` | 1 | (b) 1 |
| `robots/rodada_campanhas_canais.py` | 1 | (b) 1 |
| `docs/transcricoes/transcript_bysTULTNvdM.json` | 1 | (b) 1 |
| `docs/transcricoes/transcricao_bysTULTNvdM.txt` | 1 | (b) 1 |
| `content/cache_traducoes.json` | 1 | (d) 1 |
| `CLAUDE.md` | 1 | (d) 1 |

### 1.3 Classe (a) — código ativo que chama IA local (15 linhas)

Tudo concentrado em **2 arquivos**. O hub é `robots/agentes/`.

**`robots/agentes/` (13 linhas ativas):**

| Linha | Trecho (curto) | O que faz |
|---|---|---|
| 196 | `def _garantir_ia-local_servidor(...)` | Garante IA local rodando; se não, inicia |
| 199 | `urlopen("http://127.0.0.1:11434/api/tags", ...)` | Checa IA local local |
| 208 | `env_ol["OLLAMA_IGPU_ENABLE"] = "1"` | Configura IA local p/ GPU integrada |
| 210 | `["ia-local", "serve"]` | **Inicia o servidor IA local via subprocess** |
| 221 | `urlopen("http://127.0.0.1:11434/api/tags", ...)` | Re-checa IA local após iniciar |
| 317 | `os.environ.get("USE_OLLAMA_LOCAL", "1") == "1"` | IA local é o caminho **padrão (opt-out)** |
| 318 | `_garantir_ia-local_servidor(0.5)` | Dispara o IA local antes de qualquer chamada |
| 319 | `OLLAMA_LOCAL_URL`, default `http://127.0.0.1:11434/api/chat` | Endpoint local do IA local |
| 325 | `ia-local_model = "qwen2.5:3b-gpu"` | Modelo local padrão (perfil `radar`) |
| 329, 333 | `OLLAMA_LOCAL_MODEL`, default `qwen2.5:3b-gpu` | Modelo local padrão (demais perfis) |
| 338 | `"model": ia-local_model` | Payload enviado ao IA local local |
| 356 | `ia-local_url` (POST) | Envio da requisição ao IA local local |

**`robots/app_gui.py` (2 linhas ativas):**

| Linha | Trecho (curto) | O que faz |
|---|---|---|
| 1522 | Botão `"🤖 Iniciar / Reiniciar agentes"` → `self._reiniciar_agentes` | Ação de UI que aciona o motor local |
| 4311 | `checks.append(("agentes (8082)", on, ...))` | Health-check do servidor local na UI |

**Código ativo local ADICIONAL encontrado fora dos 90 hits** (não contém os termos
do grep, mas é IA local — achado pelo grep de `127.0.0.1` / `:8082` e de símbolos):

| Local | O que faz |
|---|---|
| `robots/agentes/:36-40` | `AGENTES_HOST = "127.0.0.1"`, `AGENTES_PORT` (default `8082`), `AGENTES_URL`, `AGENTES_HEALTH_URL` |
| `robots/agentes/:143-155` | `servidor_online()` — health-check do servidor agentes local |
| `robots/agentes/:157-194` | `garantir_servidor()` — **inicia ``** (`~/.local/bin/`) via subprocess |
| `robots/agentes/:377-430` | Ramificação 2 de `chamar_agente()`: POST para o servidor local agentes (`AGENTES_URL`) |
| `robots/agentes/:89-102` | `_obter_chave_agentes()` / `obter_chave_nim()` leem `arquivo local de IA` (arquivo do agentes local; o conteúdo NÃO foi aberto) |
| `robots/agentes/:~230` | Bloco inalcançável após `return False` em `_garantir_ia-local_servidor` (`taskkill ... `) — corpo órfão, sem `def` |
| `robots/app_gui.py:1575, 1594, 4310` | `AGENTES.servidor_online(...)` — checagens do servidor local |
| `robots/app_gui.py:1590-1602` | `_reiniciar_agentes()` — verifica o "motor IA Local (127.0.0.1:11434)" |
| `robots/app_gui.py:3170, 3202` | `AGENTES.encerrar_servidor()` — **função NÃO EXISTE em `agentes`** (bug latente: `AttributeError` em tempo de execução) |
| `robots/app_gui.py:3212` | `taskkill` inclui `''` na limpeza de processos |

**Ordem de chamada atual em `chamar_agente()` (o ponto central a substituir):**

1. IA local local (`127.0.0.1:11434`, `qwen2.5:3b-gpu`) — padrão, se `USE_OLLAMA_LOCAL=1` (default).
2. Bypass direto NVIDIA NIM via HTTPS (`https://integrate.api.nvidia.com/v1/chat/completions`) — **remoto**.
3. Servidor local agentes remotos (`127.0.0.1:8082`) — local.
4. Failover Groq / OpenRouter via HTTPS — **remoto**.

Ou seja: os passos 2 e 4 já são remotos; os passos 1 e 3 são o problema.

### 1.4 Classe (b) — doc/comentário/string apenas (60 linhas)

- `robots/agentes/` (8): docstring do módulo (L1), comentários (L85, L349, L377, L408),
  docstrings de `obter_chave_nim` (L105), `servidor_online` (L144),
  `_garantir_ia-local_servidor` (L197), string de log (L366).
- `robots/app_gui.py` (10): cabeçalho (L7), comentário (L1530), logs (L1577, L1580, L1592,
  L1599, L3171), texto de diálogo (L3157), rótulo (L3740), comentário (L4309).
- `robots/radar_temas.py` (5): docstrings (L1, L9, L180), erro (L265), help do argparse (L312).
- `robots/roteiro.py` (6): docstrings (L1, L4, L354, L722), erros (L631, L906).
- `robots/shorts_maker.py` (4): prints (L774, L841, L948), comentário (L792, L1578 — 2 linhas
  contam como parte das 4 após reclassificação; ver §1.5).
- `robots/gerar_video.py` (4): docstring (L4), argparse (L34), prints (L84, L85).
- `robots/rodada_shorts_canais.py` (2), `robots/rodada_longos_canais.py` (1),
  `robots/rodada_campanhas_canais.py` (1): docstrings.
- `robots/shorts_regras.py` (1): docstring (L205).
- `content/historico-auditoria-ia.json` (9): `"autor": "Claude Code + Antigravity"` — metadado
  de autoria de auditoria, não é código.
- `docs/transcricoes/` (5): transcrições de vídeos narrados que citam "Claude Code".
- `RELATORIO_FASE1_AUDITORIA_IA_LOCAL_2026-12-05.md` (3): o relatório da fase 1.

### 1.5 Classe (c) — nome de arquivo/módulo (3 linhas)

| Linha | Detalhe |
|---|---|
| `_reconstrucao-manifesto-raiz-docs-content.md:161, 190` | Referência ao arquivo raiz `agentes` (ver §1.7) |
| `robots/shorts_maker.py:1597` | `"roteiro": "agentes"` — valor de metadado com o nome do módulo |

### 1.6 Classe (d) — falso positivo (12 linhas)

Não é IA local do projeto; não exige remoção de código, apenas não confundir:

| Linhas | Motivo |
|---|---|
| `robots/agentes/:377` | "NVIDIA NIM" — endpoint **remoto** (`https://integrate.api.nvidia.com`); o termo casou com o padrão, mas não é NIM local |
| `robots/agentes/:431, 433` | `"llama-3.3-70b-versatile"` — **nome de modelo da API remota Groq**, não modelo local |
| `CLAUDE.md:3` | "Claude Code" = agente externo de manutenção (o próprio assistente), não o servidor local `agentes` |
| `content/historico_midias_jhonatan-satiro.json` (3) | URLs de imagens de artigos sobre IA local (metadado de mídia) |
| `content/cache_traducoes.json:1` | Traduções em cache de textos que citam `Llama-3-70B` e `NIM` (dado, não código) |
| `content/semana_longos_2026_11_24/roteiros/jhonatan-satiro_dia25.txt` (2) + `programacao_completa_5_canais.json` (2) | **Conteúdo editorial do canal**: roteiro e programação de um vídeo SOBRE IA local — NÃO alterar; o tema do vídeo não é a stack do projeto |

**Falsos positivos de `localhost` (fora dos 90 hits, achados no grep complementar):**
`localhost:5000` / `127.0.0.1` em `robots/youtube.js`, `conectar_youtube.js`,
`robots/agendador_grade_completa.py`, `robots/agendador_longos_grade.py`,
`viralstick/render.mjs`, `viralstick/skills/make-2d-video/kit/render.mjs` e `docs/`
são **callback OAuth do YouTube e servidor local de preview** — não são IA.
Fora do escopo desta remoção (não mexer).

### 1.7 Arquivos citados na tarefa — situação individual

| Arquivo | Situação |
|---|---|
| `robots/agentes/` | **Hub da IA local.** Ver §1.3. Interface pública usada: `chamar_agente()`, `chamar_agente_json()`, `normalizar_texto_fala()`, `servidor_online()`, `garantir_servidor()`, `AGENTES_MODEL`, `AGENTES_URL`, `obter_chave_nim()` — e `encerrar_servidor()` (chamado mas inexistente). |
| `robots/free_engine.py` (518.811 bytes) | **Zero ocorrências dos termos.** Usa `agentes` SÓ para `normalizar_texto_fala` (L3802, L8597) — função pura de regex, sem nenhuma chamada de IA. Migração trivial (ver §2.5). |
| `robots/orquestrador_agentes.py` (2.597 bytes) | **Zero ocorrências dos termos.** É só um esboço: lista 8 agentes, `preparar_plano_producao()` devolve um dicionário e `diagnosticar_harmonia_sistema()` devolve `"100% harmonizado"` sem checar nada. Não executa agentes nem chama modelo. É o ponto de partida do novo orquestrador (§2.4). |
| `robots/auditoria_ia.py` (5.727 bytes) | **Zero ocorrências.** Não importa `agentes`, não chama LLM (verificado por grep de `openai|anthropic|groq|nvidia|requests|httpx|urllib|api_key|llm|modelo` — sem hits). Fora do escopo da remoção. |
| `robots/motor_autonomo_roteiro.py` (12.350 bytes) | **Zero ocorrências.** Mesmo verificado que `auditoria_ia.py`: não chama LLM. Fora do escopo. |
| `CLAUDE.md` | 1 ocorrência — falso positivo (§1.6). |
| `MEMORANDO_PROJETO_IA.md` | **Zero ocorrências.** Cita o orquestrador (item 22) e `robots/orquestrador_agentes.py`, sem nenhuma menção a IA local. |
| `docs/` | Zero ocorrências em `docs/*.md` e `docs/auditorias/*.md`. As 5 ocorrências de `docs/` estão só em `docs/transcricoes/` (transcrições de vídeo, classe (b)). |
| Arquivo raiz `agentes` (0 bytes) | **NÃO EXISTE na cópia local** (`ls: cannot access`). O manifesto de reconstrução registra que ele não foi baixado ("fora da lista priorizada e sem tipo definido"). Nada a apagar no disco; a referência em doc (classe (c)) some com a atualização dos docs. |

### 1.8 Chamadores reais de `agentes` (grafo de imports — verificado)

| Chamador | Como usa | Migração |
|---|---|---|
| `robots/app_gui.py:45` | `import agentes as FC`; `AGENTES.servidor_online()`, `AGENTES.chamar_agente_json()` (L3707), `AGENTES.encerrar_servidor()`, `AGENTES.AGENTES_MODEL` | §2.5 |
| `robots/radar_temas.py:34` | `import agentes as FC`; `AGENTES.chamar_agente_json(perfil="radar")` (L263) | §2.5 |
| `robots/roteiro.py:21` | `import agentes as FC`; `AGENTES.chamar_agente_json()` (L611, L838, L920), `AGENTES.normalizar_texto_fala()` | §2.5 |
| `robots/diretor_visual.py:223-225` | `from robots.agentes import chamar_agente_json` (fallback `from agentes import ...`); usa em L259 (`perfil="padrao"`) | §2.5 |
| `robots/free_engine.py:3802, 8597` | Só `normalizar_texto_fala` | §2.5 |
| `robots/shorts_regras.py:1328` | Só `normalizar_texto_fala` | §2.5 |
| `robots/shorts_maker.py:1597` | Só a string de metadado `"roteiro": "agentes"` | trocar valor |
| `robots/gerar_video.py` | Só strings; chama roteiro via `roteiro.py`/`free_engine` (indireto) | só textos |

**Variáveis de ambiente da IA local a eliminar:** `USE_OLLAMA_LOCAL`,
`OLLAMA_LOCAL_URL`, `OLLAMA_LOCAL_MODEL`, `AGENTES_PORT`, `AGENTES_OPENAI_URL`,
`AGENTES_API_KEY`, `AGENTES_MODEL`, `AGENTES_MODEL_FALLBACK`. (`GROQ_API_KEY`,
`OPENROUTER_API_KEY` já são de APIs remotas e podem ser reaproveitadas;
`NVIDIA_NIM_API_KEY` alimenta a API remota da NVIDIA — ver decisão em §2.2.)

### 1.9 O que NÃO foi possível verificar (honestidade do inventário)

- **29 arquivos de `robots/` continuam ausentes no disco** (mesma lista da fase 1,
  confirmada novamente em 2026-12-05; `robots/` local tem 81 arquivos):
  `avatar_falante.py`, `bezier_draw.py`, `blender_eevee_bridge.py`,
  `campanha_maker.py`, `canais.py` (156.912 bytes no repo — núcleo de canais),
  `hardware_acelerador.py`, `hud_impacto.py`, `hw_accel.py`, `hw_otimizador.py`,
  `idioma_textos.py`, `importador_modelos_3d.py`, `integracao_canais.js`,
  `lab_7_versoes_stargate.py`, `materiais.py` (101.563 bytes),
  `mega_catalogo_audiovisual.py`, `personagens_2d_pro.py`, `preparar_foto.py`,
  `psicologia_avancada.py`, `publicar_fila_pendente.js`, `publicar_novela.js`,
  `publicar_temporada_03.js`, `publicar_temporada_04.js`,
  `render_3_cenarios_3d.py`, `svg_renderer.py`, `tratativa_cinema_hdr.py`,
  `validador_animacao_3d.py`, `validador_pre_render.py` (crítico),
  `vetor_engine.py`, `vincular_serie_youtube.js`.
  Motivo original: HTTP 429 do GitHub. **Não dá para afirmar que esses arquivos
  não contêm chamadas de IA local** — o inventário cobre apenas os 81 presentes.
  Recomendação: repetir este grep quando os 29 forem rebaixados.
- **Conteúdo de `arquivo local de IA` não foi aberto** (fora do escopo; só se registrou que o
  código o lê). A nova camada **não deve** ler esse arquivo.
- **Binários excluídos por regra**: `robots/__pycache__/*.pyc` (inclui
  `agentes.cpython-312.pyc` compilado — apagar o cache na fase de remoção),
  `coletor_midia.exe`, `creator_native_rs.dll` (não baixados, conforme fase 1).
- **Não foi verificado o repositório remoto** (só a cópia local). Nada foi enviado
  ao GitHub nesta fase.

---

## 2. Projeto da substituição — camada `robots/agentes/` + orquestrador central

### 2.1 Princípios (regras que a nova camada deve obedecer)

1. **Nenhum endpoint local.** Nenhuma URL `http://localhost`, `http://127.0.0.1`,
   `http://0.0.0.0`, nenhuma porta local (`11434`, `8082`), nenhum `subprocess`
   que inicie servidor/modelo, nenhum `taskkill` de servidor de IA.
2. **Provedor via API remota + config por variável de ambiente.** Só HTTPS para
   domínios públicos de API. A chave vem do ambiente (ou de `credentials/`, nunca
   de `arquivo local de IA`, nunca hardcoded).
3. **Falha explícita, nunca fallback silencioso para local.** Se nenhum provedor
   estiver configurado, a chamada levanta `ProvedorNaoConfigurado` com mensagem
   acionável; a GUI mostra "IA não configurada" e bloqueia a geração; CLIs saem
   com código não-zero. Não existe mais "modo fallback local".
4. **Compatibilidade de interface.** Os chamadores atuais mudam só o import
   (ver §2.5); as assinaturas `chamar_agente()` / `chamar_agente_json()` /
   `normalizar_texto_fala()` são preservadas por um shim.
5. **Validação defensiva de config.** Qualquer base URL com host local ou esquema
   `http://` é rejeitada na inicialização com erro claro.

### 2.2 Decisão pendente (para o Jhonatan decidir antes da execução)

A NVIDIA NIM usada hoje é a **API em nuvem** (`https://integrate.api.nvidia.com`,
remota — não é NIM local em container). Opções:

- **A (recomendado):** manter NIM-nuvem como um provedor remoto opcional, atrás da
  mesma interface, com o nome explícito `nim-nuvem` e validação que só aceita o
  host `integrate.api.nvidia.com`. Zero componente local.
- **B:** remover NIM por completo e operar só com Groq + OpenRouter.

A proposta abaixo implementa a opção A como *preset desativado por padrão*,
de modo que a opção B se resume a não configurar a variável. **Se o Jhonatan
preferir B definitiva, basta apagar o preset `nim-nuvem` e a variável
`NVIDIA_NIM_API_KEY` da lista abaixo.**

### 2.3 Arquivos novos (todos dentro de `robots/agentes/`)

```
robots/agentes/
├── __init__.py          # exports públicos: ClienteAgentes, OrquestradorCentral,
│                        #   ProvedorNaoConfigurado, chamar_agente, chamar_agente_json,
│                        #   normalizar_texto_fala
├── erros.py             # ProvedorNaoConfigurado, ProvedorFalhou, RespostaInvalida,
│                        #   ConfigInvalida (ex.: URL local detectada)
├── config.py            # ConfigAgentes: lê env, valida, monta lista de provedores
│                        #   (rejeita localhost/127.0.0.1/0.0.0.0 e http://; ver §2.6)
├── base.py              # ABC ProvedorIA: gerar_texto(...) -> str,
│                        #   gerar_json(...) -> dict | list, nome, saude() -> bool
├── perfis.py            # PERFIS_TAREFA (radar/roteiro_short/roteiro_longo/padrao:
│                        #   temperature, top_p, max_tokens, timeout) — sem modelos locais;
│                        #   CASCATA_MODELOS vira lista de (provedor, modelo) remotos
├── texto.py             # normalizar_texto_fala() — copiada VERBATIM de agentes
│                        #   (função pura, sem IA) + _extrair_json_robusto() e
│                        #   _reparar_json_incompleto() (idem, sem dependência de IA local)
├── provedores/
│   ├── __init__.py      # registro de presets: groq, openrouter, nim-nuvem
│   └── openai_compat.py # ClienteOpenAICompativel(ProvedorIA): POST HTTPS p/ endpoint
│                        #   OpenAI-compatible, sessão com keep-alive, retries em 429/5xx,
│                        #   pacing mínimo, extração de content/reasoning_content
├── cliente.py           # ClienteAgentes: facade p/ os chamadores; cascata/failover
│                        #   entre provedores CONFIGURADOS (ordem por perfil); sem
│                        #   nenhuma rota local; levanta ProvedorNaoConfigurado se vazio
├── compat.py            # SHIM de compatibilidade: chamar_agente(), chamar_agente_json(),
│                        #   normalizar_texto_fala() com as MESMAS assinaturas de
│                        #   agentes, delegando p/ ClienteAgentes
├── orquestrador.py      # OrquestradorCentral (substitui o esboço orquestrador_agentes.py)
└── agentes/
    ├── __init__.py      # registro dos 8 agentes
    ├── radar.py         # AgenteRadar (usa cliente.perfil "radar")
    ├── roteiro.py       # AgenteRoteiro (perfis "roteiro_short"/"roteiro_longo")
    ├── visual.py        # AgenteVisual (mapa de cenas p/ diretor_visual.py)
    ├── estrategia.py    # AgenteEstrategia (branding/SEO)
    ├── midia.py         # AgenteMidia (mídia licenciada/segura)
    ├── audio.py         # AgenteAudio (voz/narração)
    ├── thumbnail.py     # AgenteThumbnail (3 frames)
    └── publicacao.py    # AgentePublicacao (monetização/YPP, publicação, limpeza)
```

**Arquivos a REMOVER na fase de execução** (não nesta fase): `robots/agentes/`,
`robots/__pycache__/agentes.cpython-312.pyc` (e todo `__pycache__` obsoleto),
qualquer referência a `` / `ia-local serve`. `robots/orquestrador_agentes.py`
vira um shim fino que importa `OrquestradorCentral` de `robots.agentes.orquestrador`
(ou é substituído por ele — decidir na execução; manter o nome evita quebrar imports).

### 2.4 Classes e funções principais

**`config.ConfigAgentes`** (dataclass, imutável após validação)

```python
@dataclass(frozen=True)
class ConfigAgentes:
    provedor: str                 # "groq" | "openrouter" | "nim-nuvem" | "auto"
    api_key: str                  # nunca logada; só presença é registrada
    base_url: str                 # https://...; validada (nunca localhost)
    modelo: str                   # ex.: "llama-3.3-70b-versatile" (Groq, remoto)
    modelo_fallback: str | None
    timeout_seg: int = 25

    @classmethod
    def da_env(cls) -> ConfigAgentes: ...   # lê §2.6; levanta ProvedorNaoConfigurado
    def validar(self) -> None: ...          # rejeita host local, http://, modelo vazio
```

**`base.ProvedorIA`** (ABC)

```python
class ProvedorIA(ABC):
    nome: str
    def gerar_texto(self, messages, *, max_tokens, temperature, top_p, timeout) -> str: ...
    def gerar_json(self, ...) -> dict | list: ...   # default: gerar_texto + texto._extrair_json_robusto
    def saude(self) -> bool: ...                    # GET/POST leve no endpoint REMOTO
```

**`provedores.openai_compat.ClienteOpenAICompativel`** — único cliente HTTP.
Recebe `base_url`, `api_key`, `modelo`. Reutiliza o que já existe de bom em
`agentes` (`_executar_post_ia`, pacing, limpeza de `<think>`, extração de
`reasoning_content`) **sem** as rotas locais. Presets em `provedores/__init__.py`:

| Preset | `base_url` | Modelo padrão (remoto) |
|---|---|---|
| `groq` | `https://api.groq.com/openai/v1/chat/completions` | `llama-3.3-70b-versatile` |
| `openrouter` | `https://openrouter.ai/api/v1/chat/completions` | `google/gemini-2.5-flash` |
| `nim-nuvem` (opcional, §2.2) | `https://integrate.api.nvidia.com/v1/chat/completions` | `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning` |

**`cliente.ClienteAgentes`**

```python
class ClienteAgentes:
    def __init__(self, config: ConfigAgentes | None = None): ...
    def gerar_texto(self, prompt, *, system="", perfil="padrao", ...) -> str
    def gerar_json(self, prompt, *, system="", perfil="padrao", ...) -> dict | list
    def saude(self) -> dict[str, bool]   # status por provedor configurado
```

Comportamento: percorre a cascata do perfil (ex.: `radar` → modelo rápido, depois
robusto) **somente entre provedores configurados**; em 429/5xx, tenta o próximo;
se a lista estiver vazia ou todos falharem, levanta `ProvedorNaoConfigurado` /
`ProvedorFalhou` — nunca tenta `127.0.0.1`.

**`compat.py`** (shim — a peça que evita reescrever os pipelines):

```python
def chamar_agente(prompt, system="", max_tokens=None, temperature=None,
                  top_p=None, timeout=None, perfil="padrao",
                  max_tentativas=3, forcar_fallback=False) -> str: ...
def chamar_agente_json(prompt, system="", max_tokens=None, temperature=None,
                       top_p=None, timeout=None, perfil="padrao",
                       max_tentativas_json=2, forcar_fallback=False) -> dict | list: ...
def normalizar_texto_fala(texto, lang="") -> str: ...   # re-export de texto.py
```

**`orquestrador.OrquestradorCentral`** (substitui o esboço atual)

```python
class OrquestradorCentral:
    def __init__(self, canal_id="jhonatansatiro1", cliente=None): ...
    def preparar_plano_producao(self, tema, tipo="short") -> dict   # mesma assinatura
    def executar_plano(self, plano) -> dict        # NOVO: executa os agentes de fato
    def executar_agente(self, nome, entrada) -> dict               # NOVO: 1 agente
    def diagnosticar_harmonia_sistema(self) -> dict  # REAL: checa provedores (API),
        #   content/canais.json, módulos; NUNCA retorna "100% harmonizado" sem checar
```

Os 8 agentes (`agentes/*.py`) são classes com `executar(entrada, cliente) -> dict`,
registradas por nome; o orquestrador os encadeia conforme o `tipo`
(`short` / `longo` / `novela` / `radar`) e devolve um relatório com o que cada
agente produziu — em vez do dicionário estático atual.

### 2.5 Migração de cada chamador atual

| Chamador | Mudança (só na fase de execução) |
|---|---|
| `robots/radar_temas.py` | `import agentes as FC` → `from robots.agentes import compat as AGENTES`. `AGENTES.chamar_agente_json(perfil="radar")` continua igual. |
| `robots/roteiro.py` | Idem; `AGENTES.chamar_agente_json` (L611, L838, L920) e `AGENTES.normalizar_texto_fala` sem alteração de assinatura. |
| `robots/diretor_visual.py` | `from robots.agentes import chamar_agente_json` → `from robots.agentes.compat import chamar_agente_json` (nos dois caminhos de import, L223-225). |
| `robots/free_engine.py` | `from robots.agentes.texto import normalizar_texto_fala` (L3802, L8597). Função idêntica — zero risco de comportamento. |
| `robots/shorts_regras.py` | Idem (L1328). |
| `robots/app_gui.py` | Remover botão "Iniciar / Reiniciar agentes" (L1522) e `_reiniciar_agentes()`; trocar o painel de telemetria (L1530, L1575-1599, L4309-4311) por status do provedor remoto (`ClienteAgentes.saude()`); `AGENTES.chamar_agente_json` (L3707) → `compat`; apagar as chamadas a `AGENTES.encerrar_servidor()` (L3170, L3202 — função inexistente) e o `taskkill` de `` (L3212); atualizar os textos de log (L7, L1577-1599, L3157, L3171, L3740). |
| `robots/shorts_maker.py` | Metadado `"roteiro": "agentes"` (L1597) → `"roteiro": "agentes"`; atualizar prints (L774, L841, L948, L1578). |
| `robots/gerar_video.py`, `rodada_*_canais.py` | Só textos/docstrings ("agentes" → "agentes"). |
| `robots/orquestrador_agentes.py` | Vira shim para `OrquestradorCentral` (ou é substituído; ver §2.3). |
| Docs | `CLAUDE.md`, `MEMORANDO_PROJETO_IA.md`, `docs/` — atualizar menções; transcrições e conteúdo editorial do canal **não** se alteram. |

### 2.6 Configuração — `.env.example` (nomes de variáveis, SEM valores)

```ini
# === Agentes remotos (substitui IA local / agentes remotos locais) ===
# Provedor primário: groq | openrouter | nim-nuvem | auto
AGENTES_PROVEDOR=
# Chave do provedor primário (NUNCA commitar valor real; usar credentials/ ou .env local)
AGENTES_API_KEY=
# Endpoint OpenAI-compatible (opcional; se vazio, usa o preset do provedor).
# OBRIGATÓRIO ser https:// e NUNCA localhost/127.0.0.1/0.0.0.0.
AGENTES_BASE_URL=
# Modelo remoto (opcional; se vazio, usa o padrão do preset)
AGENTES_MODELO=
AGENTES_MODELO_FALLBACK=
AGENTES_TIMEOUT_SEG=
# Chaves por provedor (alternativa a AGENTES_API_KEY; o failover usa as que existirem)
GROQ_API_KEY=
OPENROUTER_API_KEY=
# Opcional — só se a opção A do §2.2 for mantida (API em nuvem da NVIDIA, remota)
NVIDIA_NIM_API_KEY=

# === Variáveis REMOVIDAS (não usar mais; a nova camada rejeita se presentes) ===
# USE_OLLAMA_LOCAL / OLLAMA_LOCAL_URL / OLLAMA_LOCAL_MODEL
# AGENTES_PORT / AGENTES_OPENAI_URL / AGENTES_API_KEY / AGENTES_MODEL / AGENTES_MODEL_FALLBACK
```

### 2.7 Sem provedor configurado — comportamento exigido

- `ConfigAgentes.da_env()` levanta `ProvedorNaoConfigurado` com mensagem:
  > "Nenhum provedor de IA remoto configurado. Defina AGENTES_PROVEDOR e
  > AGENTES_API_KEY (ou GROQ_API_KEY / OPENROUTER_API_KEY) no .env.
  > IA local (IA local / agentes remotos) foi removida e não há fallback local."
- `ClienteAgentes` **não** tenta `127.0.0.1`, não inicia processo algum, não lê
  `arquivo local de IA`.
- GUI: pill de status vira `"IA: não configurada"`; qualquer ação de geração mostra
  o erro e não produz saída parcial silenciosa.
- CLIs (`radar_temas.py`, `roteiro.py`, etc.): erro em stderr + exit code não-zero.
- O orquestrador registra `status: "sem_provedor"` no diagnóstico — nunca
  `"100% harmonizado"` sem checar.

### 2.8 Ordem de execução sugerida (fase posterior, não executada aqui)

1. Criar `robots/agentes/` (§2.3) + `.env.example` (§2.6) + testes de fumaça
   (config ausente → erro explícito; config com URL local → rejeitada;
   chamada com provedor remoto → resposta real).
2. Migrar os chamadores (§2.5), um por vez, rodando `radar_temas.py`,
   `roteiro.py` e `diretor_visual.py` contra o provedor remoto.
3. Rebaixar os 29 arquivos faltantes (§1.9) e **repetir este grep** antes de
   concluir — pode haver mais IA local escondida neles.
4. Remover `robots/agentes/`, o `__pycache__` correspondente e as
   referências de UI/docs; validar que nenhum `import agentes` restante
   existe (`grep -rn "agentes" robots/ --include="*.py"` deve retornar vazio,
   exceto este arquivo de proposta e o relatório da fase 1).
5. Atualizar `CLAUDE.md` e `MEMORANDO_PROJETO_IA.md` com a nova arquitetura.

---

## 3. Resumo executivo

- **90 ocorrências** dos termos de IA local em 22 arquivos: **(a) 15** linhas de
  código ativo, **(b) 60** referências em doc/string, **(c) 3** nomes de
  arquivo/módulo, **(d) 12** falsos positivos.
- **O problema real é um só módulo**: `robots/agentes/` — IA local local
  (`127.0.0.1:11434`, `qwen2.5:3b-gpu`, padrão opt-out) + servidor local
  agentes remotos (`127.0.0.1:8082`, ``) + leitura de
  `arquivo local de IA`. Todo o resto são chamadores ou textos.
- **6 chamadores diretos** (`app_gui`, `radar_temas`, `roteiro`, `diretor_visual`,
  `free_engine`, `shorts_regras`) + 2 indiretos (`gerar_video`, `shorts_maker`).
  `free_engine` e `shorts_regras` usam só `normalizar_texto_fala` (função pura).
- **Achado extra**: `app_gui.py` chama `AGENTES.encerrar_servidor()`, que **não existe**
  em `agentes` (bug latente), e há um bloco inalcançável de `taskkill` no
  módulo — sinais de que o módulo já está degradado.
- **A substituição** é uma camada `robots/agentes/` com interface por API remota
  (Groq/OpenRouter/NIM-nuvem opcional), config por env com validação anti-localhost,
  shim de compatibilidade para não reescrever os pipelines, e um
  `OrquestradorCentral` real no lugar do esboço atual.
- **Limite do inventário**: 29 arquivos de `robots/` seguem ausentes no disco
  (lista em §1.9); o grep precisa ser repetido quando forem rebaixados. O arquivo
  raiz `agentes` (0 bytes) **não existe** na cópia local.
