# Implementação — camada de agentes remotos (substituição da IA local)

- **Data:** 2026-12-05
- **Base:** `_proposta-agentes-remotos.md` (§2) e `_validacao-inventario-erros.md`
- **Regras respeitadas:** nenhuma IA local (IA local, agentes remotos, `localhost:11434`,
  `127.0.0.1:8082`, NIM local); `credentials/` não acessada; nenhuma credencial
  reproduzida; `docs/`, `.github/`, `package.json`, `.gitignore` não editados;
  nenhum arquivo arquivado/movido.

## 1. Arquivos criados

| Arquivo | Papel |
|---|---|
| `robots/agentes/__init__.py` | Exports públicos: `ClienteAgentes`, `OrquestradorCentral`, `ConfigAgentes`, `ProvedorNaoConfigurado`, `chamar_agente`, `chamar_agente_json`, `normalizar_texto_fala`, `saude` |
| `robots/agentes/erros.py` | `ProvedorNaoConfigurado`, `ProvedorFalhou`, `RespostaInvalida`, `ConfigInvalida` |
| `robots/agentes/config.py` | `ConfigAgentes` (dataclass imutável): lê env, valida, monta cascata. **Rejeita** qualquer base URL `http://` ou com host local (`localhost`, `127.x`, `0.0.0.0`, `::1`, `.local`) e **rejeita** as variáveis removidas (`USE_OLLAMA_LOCAL`, `OLLAMA_LOCAL_*`, `AGENTES_*`). Sem provedor → `ProvedorNaoConfigurado` com a mensagem da proposta §2.7 |
| `robots/agentes/base.py` | ABC `ProvedorIA`: `gerar_texto` / `gerar_json` (default via parser robusto) / `saude()` |
| `robots/agentes/perfis.py` | `PERFIS_TAREFA` (valores herdados) e `CASCATA_MODELOS` como lista de `(provedor, modelo)` remotos |
| `robots/agentes/texto.py` | `normalizar_texto_fala` + `_extrair_json_robusto` + `_reparar_json_incompleto`, copiadas VERBATIM de `agentes` (funções puras, sem IA) |
| `robots/agentes/provedores/openai_compat.py` | `ClienteOpenAICompativel(ProvedorIA)`: único cliente HTTP (POST HTTPS, keep-alive, pacing 0,2 s, limpeza de `<think>`, extração de `reasoning_content`); `saude()` via GET `<base>/models` (sem custo de tokens). Valida a URL no construtor |
| `robots/agentes/provedores/__init__.py` | Registro de presets + `criar_provedor()`. Presets: `groq` (`https://api.groq.com/openai/v1/chat/completions`, `llama-3.3-70b-versatile`), `openrouter` (`https://openrouter.ai/api/v1/chat/completions`, `google/gemini-2.5-flash`), `nim-nuvem` opcional (`https://integrate.api.nvidia.com/v1/chat/completions`, `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning`) — opção A da proposta |
| `robots/agentes/cliente.py` | `ClienteAgentes`: failover **só entre provedores configurados** (ordem da cascata do perfil); `gerar_texto` / `gerar_json` / `saude() -> dict[str, bool]`; nunca tenta `127.0.0.1`, nunca inicia processo |
| `robots/agentes/compat.py` | Shim com as MESMAS assinaturas de `agentes`: `chamar_agente`, `chamar_agente_json`, `normalizar_texto_fala` (+ `saude()`, `provedor_configurado()` p/ a GUI; singleton lazy) |
| `robots/agentes/orquestrador.py` | `OrquestradorCentral` real: `preparar_plano_producao` (mesma assinatura; status `planejado`, cadeia real por tipo), `executar_plano`, `executar_agente`, `executar_pipeline_harmonizado`, `validar_entrega_item_a_item`, `diagnosticar_harmonia_sistema` REAL (provedores + `content/canais.json` + 8 agentes; nunca "100% harmonizado" sem checar; sem provedor → `status_geral: "sem_provedor"`) |
| `robots/agentes/agentes/base.py` | `AgenteBase`: `executar(entrada, cliente) -> dict` |
| `robots/agentes/agentes/radar.py`, `roteiro.py`, `visual.py`, `estrategia.py`, `midia.py`, `audio.py`, `thumbnail.py`, `publicacao.py` | Os 8 agentes como classes executáveis (`AgenteRadar`, `AgenteRoteiro`, `AgenteVisual`, `AgenteEstrategia`, `AgenteMidia`, `AgenteAudio`, `AgenteThumbnail`, `AgentePublicacao`). `publicacao.py` cobre Monetização & YPP + Publicação & Limpeza (checklist YPP determinístico + descrição final via IA). `audio.py` normaliza o texto sem IA mesmo sem provedor |
| `robots/agentes/agentes/__init__.py` | `REGISTRO_AGENTES` (8) + `listar_agentes()` |
| `.env.example` (raiz) | Só NOMES de variáveis, sem valores: `AGENTES_PROVEDOR`, `AGENTES_API_KEY`, `AGENTES_BASE_URL`, `AGENTES_MODELO`, `AGENTES_MODELO_FALLBACK`, `AGENTES_TIMEOUT_SEG`, `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `NVIDIA_NIM_API_KEY` (opcional) + lista das variáveis removidas |

## 2. Arquivos editados (migração)

| Arquivo | O que foi substituído pelo quê |
|---|---|
| `robots/agentes/` | Conteúdo inteiro → **stub**: toda chamada (`chamar_agente`, `chamar_agente_json`, `normalizar_texto_fala`, `servidor_online`, `garantir_servidor`, `encerrar_servidor`, `obter_chave_nim`) e qualquer atributo legado (`AGENTES_MODEL`, `AGENTES_URL`, … via `__getattr__`) levanta `RuntimeError: "IA local removida — configure um provedor remoto em robots/agentes/ …"`. Cabeçalho explica a remoção e aponta para `robots/agentes/`. Arquivo **preservado** (não apagado). `robots/__pycache__/agentes.*` removido |
| `robots/orquestrador_agentes.py` | Esboço → **shim fino**: importa `OrquestradorCentral` de `robots.agentes.orquestrador`; `OrquestradorAgentes = OrquestradorCentral` (alias de compatibilidade) |
| `robots/app_gui.py` | `import agentes as FC` → `from robots.agentes import compat as AGENTES` (fallback `from agentes import compat`); botão `"🤖 Iniciar / Reiniciar agentes"` **removido**; `_reiniciar_agentes()` / `_auto_iniciar_fcc_ao_abrir()` / `_verificar_status_ia()` → `_verificar_status_ia()` (usa `AGENTES.saude()`; sem provedor a pill mostra `"IA: não configurada"`); pill renomeada `lbl_pill_ia` → `lbl_pill_ia`; health-check `AGENTES.servidor_online()` / `AGENTES.AGENTES_MODEL` (8082) → check 4 do diagnóstico `"IA remota (agentes)"` via `AGENTES.saude()`; chamadas a `AGENTES.encerrar_servidor()` (linhas 3170 e 3202 — função que nem existia) **removidas**; `''` removido do `taskkill` de limpeza; textos "agentes"/"IA local"/"Local/GPU" atualizados. `AGENTES.chamar_agente_json` (pesquisa de tema livre) continua igual e, sem provedor, levanta `ProvedorNaoConfigurado`, exibido em `messagebox` — a geração é bloqueada, sem saída parcial |
| `robots/radar_temas.py` | `import agentes as FC` → `from robots.agentes import compat as AGENTES` (+ fallback); docstrings/erros "agentes" → "agentes remotos". `AGENTES.chamar_agente_json(perfil="radar")` inalterado |
| `robots/roteiro.py` | Idem; `AGENTES.chamar_agente_json` e `AGENTES.normalizar_texto_fala` inalterados (o shim re-exporta a normalização) |
| `robots/diretor_visual.py` | `from robots.agentes import chamar_agente_json` → `from robots.agentes.compat import chamar_agente_json` (nos dois caminhos de import) |
| `robots/free_engine.py` | `normalizar_texto_fala` (2 pontos) → `from robots.agentes.texto import normalizar_texto_fala` |
| `robots/shorts_regras.py` | `normalizar_texto_fala` (1 ponto) → `from robots.agentes.texto import normalizar_texto_fala`; docstring atualizada |
| `robots/materiais.py` | **7º chamador, fora da lista da proposta**: o arquivo foi recuperado no disco *durante* esta implementação (não existia no inventário). `from robots import agentes as _AGENTES_MAT` → `from robots.agentes import compat as _AGENTES_MAT`; sem a migração, o `except: pass` local engoliria o erro do stub e a função perderia o caminho de IA silenciosamente |

## 3. O que NÃO foi criado / não existe

- **Arquivo raiz `agentes` (0 bytes, IA local): não existe na cópia local e NÃO foi recriado** — confirmado (`ls: cannot access 'agentes'`).

## 4. Validação

### `py_compile` — 28/28 OK

Todos os arquivos criados/editados (19 da nova camada + `agentes`,
`orquestrador_agentes.py`, `app_gui.py`, `radar_temas.py`, `roteiro.py`,
`diretor_visual.py`, `free_engine.py`, `shorts_regras.py`, `materiais.py`).

### Testes de fumaça funcionais (sem rede real de provedor)

| Teste | Resultado |
|---|---|
| Sem provedor: `compat.chamar_agente("oi")` | `ProvedorNaoConfigurado` com mensagem acionável ✅ |
| Sem provedor: `compat.saude()` / `provedor_configurado()` | `{}` / `False` ✅ |
| `normalizar_texto_fala("Olá... veja isso: teste (exemplo) GTA VI 2GB")` | `"Olá, veja isso, teste, exemplo, GTA 6 2 gigabytes"` ✅ |
| Stub `agentes.chamar_agente` e `agentes.AGENTES_MODEL` | `RuntimeError` / `AttributeError` com "IA local removida — configure um provedor remoto em robots/agentes/" ✅ |
| `AGENTES_BASE_URL=http://127.0.0.1:11434/...` | `ConfigInvalida` ✅ |
| `AGENTES_BASE_URL=http://api.groq.com/...` | `ConfigInvalida` (http rejeitado) ✅ |
| `USE_OLLAMA_LOCAL=1` presente | `ConfigInvalida` ✅ |
| `ClienteAgentes()` com chave falsa (Groq) | Monta (`llama-3.3-70b-versatile`); `gerar_texto` → `ProvedorFalhou` explícito (timeout de rede; nenhuma tentativa local) ✅ |
| `OrquestradorCentral.diagnosticar_harmonia_sistema()` sem provedor | `{'canais_ativos': True, 'canais_quantidade': 5, 'agentes_carregados': 8, 'provedores': {}, 'status_geral': 'sem_provedor'}` ✅ |
| `executar_plano` / `executar_agente` sem provedor | `status: "sem_provedor"`, `0/6` ✅ |
| `preparar_plano_producao("IA local", "short")` | `status: "planejado"`, cadeia `['radar', 'roteiro', 'visual', 'thumbnail', 'audio', 'publicacao']` ✅ |
| Shim `robots.orquestrador_agentes.OrquestradorAgentes is OrquestradorCentral` | `True` ✅ |

### Grep final — zero ocorrências ativas de IA local em código Python

`grep -rn "agentes|agentes|agentes-server|ia-local|127.0.0.1:11434|127.0.0.1:8082|localhost:11434" robots/ --include="*.py"` e
`grep -rn "AGENTES_|OLLAMA_|USE_OLLAMA" robots/ --include="*.py"` retornam apenas:

- `robots/agentes/` (stub): menções no cabeçalho/docstring e na mensagem de erro — **intencionais**, explicam a remoção.
- `robots/agentes/*.py`: menções em docstrings ("copiada VERBATIM de `robots/agentes/`", "SHIM … do antigo agentes") e a lista de variáveis removidas em `config.py` (validação anti-local) — **intencionais**.
- `robots/shorts_maker.py:1597`: metadado `"roteiro": "agentes"` — **pendente** (ver §5).
- `robots/materiais.py:233`: regex que REMOVE os termos `ia-local|qwen|…` de consultas visuais (filtro de termos ruins, não chamada de IA) — **não é IA local; mantido**.

## 5. Pendências (não feitas — fora do escopo desta tarefa ou bloqueadas)

1. **`robots/shorts_maker.py:1597`** — metadado `"roteiro": "agentes"` → `"agentes"` (proposta §2.5) e prints (L774, L841, L948, L1578) não alterados: `shorts_maker.py` não estava entre os 6 chamadores da tarefa (só usa a string, não importa o módulo).
2. **Arquivos de `robots/` ainda chegando / ausentes**: o disco cresceu durante a implementação (81 → 92 arquivos; `materiais.py` apareceu no meio do trabalho). O grep final cobre os 92 presentes, mas **arquivos ainda ausentes podem conter chamadas de IA local** — repetir o grep quando o restante for rebaixado (mesma ressalva do inventário §1.9).
3. **Teste com provedor real não executado**: nenhum teste com chave válida de Groq/OpenRouter/NIM foi feito (sem credencial disponível nesta VM); o caminho remoto foi validado até o ponto de falha explícita com chave falsa. Para concluir: configurar `GROQ_API_KEY` (ou outra) e rodar `python robots/radar_temas.py --qtd 2` e `python -c "from robots.agentes import ClienteAgentes; print(ClienteAgentes().gerar_texto('oi'))"`.
4. **GUI não aberta**: `app_gui.py` só foi validada por `py_compile` — a GUI não executa nesta VM Linux (falta `canais.py` no `import` da linha 44, pré-existente, e Tkinter/display). As mudanças de UI (pill, botão removido, diagnóstico) precisam de conferência visual no Windows.
5. **Docs não atualizados** (`CLAUDE.md`, `MEMORANDO_PROJETO_IA.md`, `docs/`): fora do escopo desta tarefa (outro worker cuida de docs).
6. **`robots/gerar_video.py` e `rodada_*_canais.py`**: só textos/docstrings com "agentes" (classe (b)); não alterados, conforme a tarefa.
