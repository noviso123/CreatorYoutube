# Inventário de erros — validação somente leitura — noviso123/CreatorYoutube

- **Data/hora da validação:** 2026-12-05, ~13:00–13:07 UTC (10:00–10:07 -03)
- **Working copy local:** `~/workspace/projects/CreatorYoutube/`
- **Método:** `python3 -m py_compile` em todos os `.py`, `node --check` em todos os `.js/.mjs` (Node v24.22.1, Python 3.12.3), leitura de cabeçalhos/imports, `grep`, testes de `import`/`require` (sem executar pipelines), comparação de hashes SHA-256, `diff -rq`.
- **NÃO acessado:** `credentials/` (não existe na working copy; nada foi lido, copiado ou reproduzido).
- **Limitação crítica — alvo móvel:** durante esta validação outro worker estava retentando downloads com 429. A tarefa partiu de "306 arquivos, robots/ com 80 de 111". Ao fim desta validação (13:07 UTC): **410 arquivos no total** (inclui `__pycache__` gerados por esta validação, ver §8), **robots/ com 84 arquivos** (excluindo `__pycache__`). Dos 29 arquivos com HTTP 429, **4 foram recuperados durante a validação** (`avatar_falante.py`, `bezier_draw.py`, `blender_eevee_bridge.py`, `campanha_maker.py` — todos com o tamanho exato do manifesto, ex.: `campanha_maker.py` 40.147 bytes) e **25 continuam ausentes**. Todos os números abaixo valem para o estado das 13:07 UTC de 2026-12-05; recontar antes de usar este inventário como base de correção.
- **Não há repositório git na working copy** (`git status` → `fatal: not a git repository`), portanto nada foi conferido contra `git log`/`git diff`; a referência de "existe no repo" é a listagem dos manifestos `_reconstrucao-manifesto-robots-a-m.md` e `_reconstrucao-manifesto-robots-n-z.md` (repo `noviso123/CreatorYoutube`, ref `ca098bb`, 111 arquivos em `robots/`).

## Legenda de gravidade

| Gravidade | Significado |
|---|---|
| **CRÍTICA** | Entry point ou teste oficial não executa / importa no estado atual do disco |
| **ALTA** | Funcionalidade documentada como existente está ausente ou quebrada; risco de regressão silenciosa |
| **MÉDIA** | Dívida técnica, duplicação, dependência sem pin, doc desatualizada que induz a erro |
| **BAIXA** | Cosmético / organização, sem impacto funcional direto |

---

## 1. `py_compile` — sintaxe Python

**Resultado: 103 passam, 0 falham.** (No início da validação eram 99 arquivos `.py`; 4 chegaram durante a validação: `avatar_falante.py`, `bezier_draw.py`, `blender_eevee_bridge.py`, `campanha_maker.py`.)

- Todos os 103 `.py` locais passam em `python3 -m py_compile`, incluindo os maiores: `robots/free_engine.py` (518.811 bytes), `robots/shorts_regras.py` (246.471), `robots/app_gui.py` (211.050), `robots/shorts_maker.py` (101.308), `robots/midia_segura.py` (100.157), `robots/studio_layouts.py` (114.781), `robots/novela_2d.py` (105.353).
- **Isto prova só sintaxe, não funcionamento.** `py_compile` não resolve imports nem executa código — ver §3: vários arquivos que "passam" aqui falham no `import` por módulos ausentes.
- Efeito colateral: `py_compile` e os testes de `import` criaram `__pycache__/` em `robots/`, `viralstick/audio/`, `viralstick/tools/`, `viralstick/skills/make-2d-video/kit/audio/`, `viralstick/skills/make-2d-video/kit/tools/` e na raiz (ver §8).

| Arquivo:linha | Problema | Gravidade |
|---|---|---|
| (nenhum) | Nenhum `.py` local falha em `py_compile` (103/103 OK) | — |

## 2. `node --check` — sintaxe JavaScript

**Resultado: todos os 38 arquivos `.js/.mjs` locais passam em `node --check` (Node v24.22.1), 0 falhas.** Incluindo os 5 pedidos:

| Arquivo | Resultado |
|---|---|
| `robots/youtube.js` (103.707 bytes, 1.931 linhas) | OK |
| `robots/otimizar_seo_local_canais.js` | OK — **atenção:** só existe em `robots/`; o caminho `otimizar_seo_local_canais.js` na raiz, como escrito na tarefa, **não existe** (`Cannot find module`) |
| `conectar_youtube.js` | OK |
| `publicar_ultimo_video.js` | OK |
| `viralstick/render.mjs` | OK |

| Arquivo:linha | Problema | Gravidade |
|---|---|---|
| `robots/youtube.js:1` | `node --check` OK, mas `require('./robots/youtube.js')` em runtime falha: `Error: Cannot find module 'express'` — `node_modules/` **não existe** na working copy (nunca foi feito `npm install`; ver §5) | CRÍTICA |
| `conectar_youtube.js:11`, `robots/youtube.js:1` | Idem: `require('express')` sem `node_modules/` instalado | CRÍTICA |
| `package.json:5` | `"main": "index.js"` e `"start": "node ."` apontam para `index.js`, que **não existe** na raiz nem em `robots/` (ver §4) — `npm start` falha | CRÍTICA |

## 3. Entry points e imports de módulos inexistentes

### 3.1 Testes de importação executados (resultado real, não inferência)

| Entry point / módulo | Resultado do teste de import |
|---|---|
| `robots/app_gui.py:44` | **FALHA** — `ModuleNotFoundError: No module named 'canais'` (`import canais as CN`, sem `try/except`) |
| `robots/shorts_maker.py:15-17` | **FALHA** — `ModuleNotFoundError: No module named 'idioma_textos'` na 1ª tentativa e `No module named 'robots.idioma_textos'` na 2ª; o `try/except ImportError` só adia a falha, as duas alternativas estão ausentes |
| `robots/free_engine.py:14-16` | **FALHA** — mesmo padrão de `idioma_textos` (duas alternativas, ambas ausentes) |
| `robots/engajamento.py:18-20` | **FALHA** — mesmo padrão de `idioma_textos` |
| `robots/rodada_shorts_canais.py:44` | **FALHA** — `import canais as CANAIS` sem guarda |
| `robots/rodada_longos_canais.py:46`, `robots/rodada_campanhas_canais.py:47` | **FALHA** (mesmo padrão; verificado por leitura — `import canais` sem `try`, linhas idênticas às de `rodada_shorts_canais.py`) |
| `robots/agendador_grade_completa.py` | **OK no import** — `hw_accel` é importado com `try/except` e fallback `TravaEnergiaWindows = None` (`robots/agendador_grade_completa.py:529-534`); testado com `timeout 10 python3 -c "import agendador_grade_completa"` |
| `robots/gerar_tudo_1_clique.py:29` | **FALHA** — `from robots.hardware_acelerador import ...` sem guarda |
| `robots/rig_personagens_2d.py:13` | **FALHA** — `from robots.vetor_engine import ...` sem guarda |
| `robots/novela_2d.py:23` | **FALHA neste ambiente** — `import cv2` (`cv2`/OpenCV não instalado nesta VM Linux); **além disso**, `robots/novela_2d.py:57` tem `from robots.hw_otimizador import ...` em top-level **sem `try`** (após os blocos `try/except` das linhas 33-56), ou seja, falharia mesmo com `cv2` instalado |
| `robots/gerar_episodio_piloto_threejs.py:9` | **FALHA neste ambiente** — `import edge_tts` (não instalado aqui); `robots/gerar_episodio_piloto_threejs.py:21` tem ainda `from validador_animacao_3d import ...` sem guarda (módulo ausente no disco) |
| `robots/render_blender_ep01_animado.py:14` | **FALHA neste ambiente** — `import bpy` (só existe dentro do Blender); `robots/render_blender_ep01_animado.py:20` tem ainda `from importador_modelos_3d import ...` sem guarda (módulo ausente) |
| `robots/novela_3d_blender.py:21` | **FALHA neste ambiente** — `import cv2`; o módulo em si (`blender_eevee_bridge`) já foi recuperado durante a validação |
| `robots/youtube.js` | **FALHA em runtime** — `require('express')` sem `node_modules/` (§2) |
| `conectar_youtube.js`, `publicar_ultimo_video.js` | Sintaxe OK; dependem de `robots/youtube.js` → falham em runtime pelo mesmo `express` ausente |

### 3.2 Módulos referenciados que NÃO existem no disco — distinção pedida

**Falta no disco MAS EXISTE no repo** (consta nos manifestos de reconstrução como arquivo do repo, 156.912 bytes etc., perdido por HTTP 429; retentar download):

| Módulo ausente | Tamanho no repo (manifesto) | Referências no código local (contagem da varredura) |
|---|---|---|
| `robots/canais.py` | 156.912 | 29 refs `.py` (ex.: `robots/app_gui.py:44` sem guarda; `robots/rodada_*_canais.py:44-47` sem guarda; demais com `try/except`) |
| `robots/idioma_textos.py` | 36.417 | 14 refs (ex.: `robots/free_engine.py:14-16`, `robots/shorts_maker.py:15-17`, `robots/engajamento.py:18-20` — todas com fallback duplo, ambas as vias ausentes; `testar_idioma.py:19` sem guarda) |
| `robots/hw_accel.py` | 36.472 | 40 refs (maioria com `try/except` + fallback `None`; **sem guarda**: `robots/gerar_filme_completo_16x9.py:28`, `robots/gerar_temporada_04_lote.py:52`, `robots/novela_3d_blender.py:345`, `robots/fabrica_novela_2d.py:750`, `robots/blender_eevee_bridge.py:104` — estes últimos dentro de funções, falham só quando o caminho é executado) |
| `robots/materiais.py` | 101.563 | 19 refs (maioria guardada; **sem guarda**: `robots/shorts_maker.py:952`, dentro de função) |
| `robots/hud_impacto.py` | 44.879 | 8 refs, todas com `try/except` (`robots/free_engine.py:1197,9228,9999`; `robots/shorts_regras.py:3429`) |
| `robots/psicologia_avancada.py` | 34.794 | 12 refs, todas guardadas (`robots/avatar_3d.py:1990`, `robots/free_engine.py:9135`, `robots/roteiro.py:489,828`, `robots/shorts_regras.py:3114,3354`) |
| `robots/mega_catalogo_audiovisual.py` | 32.126 | 1 ref, **sem guarda**: `testar_regras.py:228` (derruba 1 dos 9 testes, ver §6) |
| `robots/hardware_acelerador.py` | 2.391 | 2 refs, ambas **sem guarda**: `robots/gerar_tudo_1_clique.py:29`, `testar_regras.py:213` |
| `robots/validador_pre_render.py` | 15.863 | 2 refs, guardadas (`robots/shorts_maker.py:1355-1357`) |
| `robots/tratativa_cinema_hdr.py` | 20.796 | 4 refs, guardadas (`robots/free_engine.py:9142`, `robots/shorts_regras.py:3107`) |
| `robots/vetor_engine.py` | 2.847 | 1 ref, **sem guarda**: `robots/rig_personagens_2d.py:13` |
| `robots/personagens_2d_pro.py` | 13.357 | 2 refs (`robots/novela_2d.py:1301` **sem guarda**, dentro de `draw_character`; `:1599` guardada) |
| `robots/preparar_foto.py` | 3.468 | 2 refs, guardadas (`robots/midia_segura.py:1498-1500`) |
| `robots/integracao_canais.js` | 13.419 | Referenciado por `robots/app_gui.py:3807,3817` (subprocess `node robots/integracao_canais.js --conectar-pendentes/--verificar`), `robots/auditoria_ia.py:36` (lista de monitorados) e `CLAUDE.md:14,64` |
| `robots/publicar_fila_pendente.js` | 8.144 | `robots/app_gui.py:4061-4065` (`_publicar_fila_pendente` chama `node robots/publicar_fila_pendente.js`) |
| `robots/publicar_novela.js` | 7.594 | `robots/app_gui.py:2479,2580,2651` (`_acao_publicar_novela_2d`) |
| `robots/publicar_temporada_03.js` | 6.615 | Sem referência direta encontrada no código local (só manifestos/docs) |
| `robots/publicar_temporada_04.js` | 6.475 | Sem referência direta encontrada no código local |
| `robots/vincular_serie_youtube.js` | 10.822 | `robots/campanha_maker.py:747` (`script_vinc = ROOT_DIR / "robots" / "vincular_serie_youtube.js"`) |
| `robots/campanha_maker.py` | 40.147 | **RECUPERADO durante a validação** — já presente (hash `f57e68acd108` confere com `CLAUDE.md:59`) |
| `robots/render_3_cenarios_3d.py` | 16.387 | Sem referência direta encontrada no código local |
| `robots/svg_renderer.py` | 1.891 | Sem referência direta encontrada no código local |
| `robots/validador_animacao_3d.py` | 2.098 | 1 ref, **sem guarda**: `robots/gerar_episodio_piloto_threejs.py:21` |
| `robots/hw_otimizador.py` | 4.033 | 1 ref, **sem guarda**: `robots/novela_2d.py:57` |
| `robots/importador_modelos_3d.py` | 7.553 | 1 ref, **sem guarda**: `robots/render_blender_ep01_animado.py:20` |
| `robots/lab_7_versoes_stargate.py` | 9.770 | Sem referência direta encontrada no código local |

**Falta no disco e NÃO consta como arquivo do repo nos manifestos / não existe no repo conhecido** (ou seja, não é caso de retentar download — é referência a algo que nunca existiu nesta árvore, ou que foi removido):

| Referência | Onde | Situação |
|---|---|---|
| `robots/animador_personagem_2d.py` | `robots/novela_2d.py:33` | Não consta nos manifestos (111 arquivos); import guardado com fallback `{}, None` — funcionalidade degradada silenciosamente |
| `robots/camera_vfx_2d.py` | `robots/novela_2d.py:48` | Idem; guardado com lambdas fallback |
| `robots/rig_cutout_2d.py` | `robots/elenco_modular_2d.py:19`, `robots/novela_2d.py:38` | Idem; guardado |
| `robots/bezier_draw.py` | — | **RECUPERADO durante a validação** (1.621 bytes); nenhuma referência `.py` encontrada — órfão no repo |
| `robots/text.js`, `robots/image.js`, `robots/video.js`, `robots/input.js`, `robots/validator.js`, `index.js` | `docs/*`, `package.json:5`, `CLAUDE.md:29` | Arquivos do `filipedeschamps/video-maker` original; **nunca existiram nesta árvore** (ver §4) — não é 429, é herança documental |

**Binários do repo, ausentes no disco por regra (não baixados de propósito):** `robots/coletor_midia.exe` (6.880.768 bytes) e `robots/creator_native_rs.dll` (186.880 bytes). `robots/native_rs.py` (646 linhas) carrega o `.dll` via `ctypes` segundo `native_rs/src/lib.rs:1-6` — sem o binário, o caminho nativo Rust não existe localmente; não verificado em runtime (sem Rust toolchain aqui).

**Outros problemas de importação verificados:**

| Arquivo:linha | Problema | Gravidade |
|---|---|---|
| `robots/app_gui.py:44` | `import canais as CN` sem guarda; GUI inteira não abre sem `canais.py` | CRÍTICA |
| `robots/app_gui.py:45` | `import agentes as FC` — este existe (`robots/agentes/`), mas só é alcançado se a linha 44 passar | ALTA |
| `robots/shorts_maker.py:45-46` | `from robots.avatar_falante import main` — `avatar_falante.py` foi recuperado durante a validação e tem `def main` na linha 369; OK agora, mas estava quebrado no início da validação | MÉDIA |
| `robots/shorts_maker.py:41-43` | `import imageio_ffmpeg`, `numpy`, `PIL` — `numpy`/`pillow` instalados aqui; `imageio_ffmpeg` **não** instalado nesta VM (ver §8) | MÉDIA |
| (ausência de `__init__.py`) | Não existe `robots/__init__.py` nem `__init__.py` na raiz; `python -m robots.app_gui` (README) depende de namespace package implícito (funciona no Python 3.3+, mas `from robots import X` falha com `ImportError: cannot import name ... from 'robots' (unknown location)` quando o módulo não existe — visto em `testar_idioma.py:19`) | MÉDIA |
| `robots/agendador_grade_completa.py:278` | Referencia `native_go/youtube_fast.exe`, que **não existe** no disco (só `main.go`/`launcher.go`/`go.mod`); uso guardado? — verificar antes de executar `--publicar-fila` | ALTA |

## 4. Arquivos referenciados que não existem

### 4.1 Referências em `CLAUDE.md` e `MEMORANDO_PROJETO_IA.md`

| Referência | Onde é citada | Existe no disco? |
|---|---|---|
| `test_pipeline_completo.py` | `CLAUDE.md:32`, `MEMORANDO_PROJETO_IA.md:21`, `docs/pendencias-renderizador.md:14` ("17/17 subsistemas aprovados (100%)") | **NÃO** — nem na raiz, nem em `robots/`, nem em `docs/` |
| `testar_validacao_campanha.py` | `CLAUDE.md:33`, `MEMORANDO_PROJETO_IA.md:22` | **NÃO** |
| `robots/text.js` | `CLAUDE.md:29` (`node --check robots/text.js`), `MEMORANDO_PROJETO_IA.md:37` (itens 18–19), `:68` | **NÃO** — arquivo do video-maker original, nunca nesta árvore |
| `robots/canais.py` | `CLAUDE.md:17,59`, `MEMORANDO_PROJETO_IA.md:36,43,68,111` e passim | **NÃO** — existe no repo (156.912 bytes), falta por 429 |
| `robots/idioma_textos.py` | `CLAUDE.md:24` | **NÃO** — existe no repo (36.417 bytes), falta por 429 |
| `robots/campanha_maker.py` | `CLAUDE.md:59`, `MEMORANDO_PROJETO_IA.md:36,43,70,111` | **SIM, agora** — recuperado durante a validação; hash confere |
| `robots/integracao_canais.js` | `CLAUDE.md:14,64`, `MEMORANDO_PROJETO_IA.md:116` | **NÃO** — existe no repo (13.419 bytes), falta por 429 |
| `robots/auditoria_ia.py` | `CLAUDE.md:4,34` | **SIM** — existe e executa (ver §6) |

### 4.2 Referências ao video-maker JS original em `docs/security.md`, `docs/technical-debt.md`, `docs/pipeline.md` (e `docs/README.md`, `docs/architecture.md`, `docs/data.md`, `docs/development.md`, `docs/integrations.md`)

Estes documentos descrevem o projeto **original** `filipedeschamps/video-maker`, não o estado atual do `CreatorYoutube`. **Nenhum** destes arquivos existe no disco:

| Arquivo referenciado | Citado em | Existe? |
|---|---|---|
| `index.js` (orquestrador) | `docs/architecture.md:15,21,118`, `docs/pipeline.md:15,29`, `docs/security.md:11,162`, `docs/technical-debt.md:86`, `package.json:5` (`"main"`) | **NÃO** |
| `robots/text.js` | `docs/pipeline.md:56-113`, `docs/technical-debt.md:14,23,93`, `docs/architecture.md:24`, `docs/README.md:37`, `docs/integrations.md:30-31` | **NÃO** |
| `robots/image.js` | `docs/architecture.md:25`, `docs/pipeline.md`, `docs/alteracoes-claude.md:47` | **NÃO** |
| `robots/video.js` | `docs/architecture.md:26`, `docs/pipeline.md:219-250`, `docs/technical-debt.md:31-35` | **NÃO** |
| `robots/input.js` | `docs/architecture.md:180`, `docs/data.md:52` | **NÃO** |
| `robots/validator.js` | `docs/alteracoes-claude.md:47` | **NÃO** |
| `templates/1/template.aep` | `docs/README.md:39`, `docs/pipeline.md:219` | **NÃO** (não há diretório `templates/` na working copy) |
| Algorithmia (`api.algorithmia.com`) | `docs/README.md:36`, `docs/pipeline.md:60`, `docs/security.md:18,57`, `docs/technical-debt.md:13` | Serviço extinto; `docs/README.md:36` registra DNS NXDOMAIN verificado em 2026-10-23 — **o doc está correto ao declarar a morte do serviço, mas o pipeline que ele descreve não existe mais** |
| IBM Watson NLU (`gateway.watsonplatform.net`) | `docs/README.md:37`, `docs/pipeline.md:108-113`, `docs/technical-debt.md:20-23` | Endpoint aposentado pela IBM em 2021-05-26; doc correto, código inexistente |
| `aerender` / After Effects | `docs/README.md:24,78`, `docs/pipeline.md:219-250`, `docs/technical-debt.md:31` | Não há `video.js` nem `template.aep`; o render atual é Python/FFmpeg/Three.js — **o doc descreve um estágio morto** |

**Nuance importante:** `docs/README.md`, `docs/architecture.md`, `docs/pipeline.md`, `docs/security.md` e `docs/technical-debt.md` são, na sua maioria, **documentação arqueológica correta do projeto original** (chegam a registrar as falhas D1/D2/D3 com verificação). O erro não está no conteúdo deles, e sim em `CLAUDE.md`/`MEMORANDO_PROJETO_IA.md`/raiz tratarem esse pipeline como se fosse o pipeline vigente — e em `docs/technical-debt.md:115` ("T7: Docs drift: the root README says to run `node index.js`…") já alertar para a deriva sem que a raiz tenha sido corrigida. O `README.md` da raiz **não** diz `node index.js` (diz `python -m robots.app_gui`), mas `package.json` ainda diz (`"main": "index.js"`, `"start": "node ."`).

**Contraponto — docs de auditoria de 2026-11-30 já detectaram parte disto (não é erro novo):** `docs/auditorias/AUDITORIA_E_PLANO_2026-11-30.md:65` ("`test_pipeline_completo.py` e `testar_validacao_campanha.py` não foram localizados"), `docs/auditorias/RELATORIO_IMPLEMENTACAO_STATUS_22_ITENS.md:206` (idem), `docs/auditorias/MAPA_ORQUESTRACAO_MULTI_AGENTES_CREATOR_YOUTUBE.md:196` ("`robots/text.js` … não foi encontrado … deve ser alinhado ao módulo de roteiro vigente"). Esses três registros estão **corretos**; o erro é `CLAUDE.md`/`MEMORANDO_PROJETO_IA.md` continuarem a listar os arquivos como se existissem e a carimbar "✅ PASSOU".

## 5. Manifestos de dependências e `.gitignore`

### 5.1 `requirements.txt` (6 linhas)

```
edge-tts>=7.0
imageio-ffmpeg
opencv-python>=4.8,<5
ddgs
pillow
numpy
playwright
```

| Arquivo:linha | Problema | Gravidade |
|---|---|---|
| `requirements.txt:2` (`imageio-ffmpeg` sem pin) | Sem versão — instalação não reprodutível | MÉDIA |
| `requirements.txt:4` (`ddgs` sem pin) | Idem | MÉDIA |
| `requirements.txt:5` (`pillow` sem pin) | Idem | MÉDIA |
| `requirements.txt:6` (`numpy` sem pin) | Idem | MÉDIA |
| `requirements.txt:7` (`playwright` sem pin) | Idem; além disso o Playwright exige `playwright install` (browsers) — não documentado | MÉDIA |
| `requirements.txt:1` (`edge-tts>=7.0`) | Só limite inferior, sem teto | BAIXA |
| `requirements.txt` (ausência) | Não lista `requests`, `tkinter` (stdlib, ok), nem `google-api-python-client`/`google-auth` — o upload é feito pelo lado Node (`googleapis`), não Python; **não há dependência Python faltante óbvia para o núcleo**, mas `cv2`, `edge_tts`, `imageio_ffmpeg`, `ddgs` e `playwright` são importados em top-level em vários `robots/*.py` (27× `numpy`, 24× `PIL`, 17× `cv2`, 10× `edge_tts`, 4× `imageio-ffmpeg`, 1× `playwright`, 1× `ddgs`) e **nenhum deles, exceto `numpy`/`pillow`, está instalado nesta VM** — ver §8 | MÉDIA |

### 5.2 `package.json` (herança `filipedeschamps/video-maker`)

| Arquivo:linha | Problema | Gravidade |
|---|---|---|
| `package.json:2` | `"name": "video-maker"` — nome do projeto original, não `CreatorYoutube` | BAIXA |
| `package.json:5` | `"main": "index.js"` — arquivo inexistente (§4.2) | CRÍTICA |
| `package.json:7` | `"start": "node ."` — idem, `npm start` falha | CRÍTICA |
| `package.json:12-15` | `"repository"`, `"bugs"`, `"homepage"` apontam para `github.com/filipedeschamps/video-maker` — URL do projeto original, não `noviso123/CreatorYoutube` | MÉDIA |
| `package.json:4` | `"description": "Projeto open source para fazer vídeos automatizados"` — descrição do original | BAIXA |
| `package.json:19-24` | Deps com `^` (não travadas): `express ^5.3.0`, `googleapis ^189.0.0`, `readline-sync ^1.4.10`, `sbd ^1.0.19` | MÉDIA |
| `package.json:19-24` | `sbd` e `readline-sync` **não têm nenhum `require()` em nenhum `.js` local** (varredura em `robots/*.js` + raiz: zero ocorrências) — dependências mortas herdadas do `text.js`/`input.js` que não existem mais | MÉDIA |
| `package.json:19-24` | `googleapis` só é usado com `require` tardio em `robots/youtube.js:861` (dentro de função); `express` é usado em `robots/youtube.js:1,1112-1178` e `conectar_youtube.js:11` | BAIXA |
| `package.json` | `"engines": { "node": ">=18" }` — compatível com o Node 24 usado aqui | — |
| `package-lock.json` | `lockfileVersion 3`, `name video-maker`, 107 entradas `node_modules/*` listadas, mas **`node_modules/` não existe no disco** — o lock descreve uma instalação que não está presente; nenhum `npm ci` foi executado aqui | ALTA |

### 5.3 Nativos

| Arquivo | Situação |
|---|---|
| `native_go/go.mod` | `module youtube_fast`, `go 1.27`; `main.go` (185 linhas) + `launcher.go` (53 linhas); **sem toolchain Go nesta VM (`go: command not found`) — compilação não verificada**; binário `native_go/youtube_fast.exe` **ausente** (referenciado por `robots/agendador_grade_completa.py:278` e `README.md:8`) |
| `native_rs/Cargo.toml` | `creator_native_rs 0.1.0`, `edition 2021`, `cdylib`, zero dependências, `opt-level 3`, `lto fat`, `panic abort`; `src/lib.rs` 1.225 linhas; **sem `cargo`/`rustc` nesta VM — compilação não verificada**; `.dll` de saída ausente (§3.2) |
| `native_orchestrator/Cargo.toml` | `native_orchestrator 0.1.0`, `edition 2024`, deps `serde 1.0.229` + `serde_json 1.0.154` (com `Cargo.lock` presente); `src/main.rs` 324 linhas; **compilação não verificada** (sem Rust aqui) |
| `robots/native_rs.py` | 646 linhas; ponte `ctypes` para o `.dll` Rust (não executado aqui) |

### 5.4 `.gitignore` (20 linhas) — o que NÃO cobre

O arquivo cobre: `credentials/`, `*.env`, `videos/`, `__pycache__/`, `*.pyc`, `*.mp4`, `*.mp3`, `*.wav`, `*.tmp`, `*.log`, `node_modules/`, 3 locks/temporários. **Não cobre:**

| Padrão ausente | Evidência no disco | Gravidade |
|---|---|---|
| `saida/` | Diretório de saída referenciado em `robots/app_gui.py:2118,2137,2216,2219,2244,2286,2424,2467,4112` e `robots/novela_2d.py:785,1402`; não existe na working copy atual, mas seria criado em runtime e **versionado** se contiver `.mp4` fora do padrão (os `.mp4` em si são ignorados, mas `.json`/`.png`/`.txt` dentro de `saida/` não) | MÉDIA |
| `content/*.json` | 24 arquivos `.json` em `content/` na working copy (`canais.json`, `fila-revisao.json`, `historico-*.json`, `grade-*.json`, `ultimo-upload.json`, `youtube-metadata.json`, etc.) — **estado mutável de execução e histórico seriam versionados**; nada em `.gitignore` os exclui | MÉDIA |
| `*.exe` / `*.dll` | `robots/coletor_midia.exe` (6,8 MB) e `robots/creator_native_rs.dll` (186.880 bytes) **estão no repo** segundo os manifestos — binários versionados sem regra de exclusão | MÉDIA |
| `content/cache-buscas/`, `content/.hw_probe_cache.json` | Cache gerado em runtime presente no disco | BAIXA |
| `assets/banco_cenarios_*/` | `assets/banco_cenarios_500_hd/catalogo_500_cenarios.json`, `assets/banco_cenarios_hd/banco_cenarios_metadata.json` — dados gerados | BAIXA |
| `*.aep`, `templates/` | Não existem no disco; se o fluxo AE fosse restaurado, não haveria regra | BAIXA |

## 6. Docs vs código real — afirmações desatualizadas/contraditórias

### 6.1 `README.md` (raiz, 819 bytes)

| Arquivo:linha | Afirmação | Realidade verificada |
|---|---|---|
| `README.md:3` | "renderização 4K (GPU Intel Quick Sync + FFmpeg + OpenCV + Rust-SIMD)" | Pipeline real é 1920×1080 (`robots/free_engine.py`, palco 1920×1080) e 1080×1920 (Shorts); "4K" só aparece como `print` de masterização em `robots/free_engine.py:7781` ("Masterização … 4K UHD ativada") e como comentário em `robots/shorts_regras.py:3368` ("4K é reservado exclusivamente para vídeos longos 16:9") — sem evidência de saída 3840×2160 no código lido |
| `README.md:8` | "`native_go/` — Binário nativo em Go (`youtube_fast.exe`)" | Binário **ausente**; só fontes Go |
| `README.md:7` | "`robots/` — … aceleração `hw_accel.py`" | `robots/hw_accel.py` **ausente** (429) |
| `README.md:16-18` | "Execução: `python -m robots.app_gui`" | Falha: `ModuleNotFoundError: No module named 'canais'` (`robots/app_gui.py:44`); não há `robots/__init__.py` |

### 6.2 `CLAUDE.md` — hashes e status

Hashes SHA-256 (12 chars) recalculados nesta validação vs tabela de `CLAUDE.md:51-68` / `MEMORANDO_PROJETO_IA.md:103-120` (última auditoria declarada: `2026-11-30T15:56:25`, "✅ PASSOU (Íntegro e Validado Localmente)"):

| Arquivo | CLAUDE.md | Atual (2026-12-05) | Status |
|---|---|---|---|
| `robots/canais.py` | `acfda095ed67` | `nao_encontrado` | **AUSENTE** |
| `robots/app_gui.py` | `a834a94044a1` | `b962cfb0959e` | **DIFERENTE** (arquivo mudou após 30/11) |
| `robots/free_engine.py` | `071c21a6bebc` | `17d8746f12e8` | **DIFERENTE** |
| `robots/shorts_regras.py` | `13d6bf944f0e` | `30dceeb9fdbd` | **DIFERENTE** |
| `robots/shorts_maker.py` | `aa81a1caf427` | `ae8115d1abf1` | **DIFERENTE** |
| `robots/youtube.js` | `d7fa68d612c0` | `cd3431483d7b` | **DIFERENTE** |
| `robots/radar_temas.py` | `41faf0802f72` | `41faf0802f72` | OK |
| `robots/roteiro.py` | `dd088fd6c855` | `dd088fd6c855` | OK |
| `robots/roteiro_viral.py` | `deddc56549c5` | `deddc56549c5` | OK |
| `robots/midia_segura.py` | `af624734f49e` | `1a3cfbd2803c` | **DIFERENTE** |
| `robots/campanha_maker.py` | `f57e68acd108` | `f57e68acd108` | OK |
| `robots/auto_diario.py` | `2fc25846d068` | `2fc25846d068` | OK |
| `robots/orquestrador_agentes.py` | `76ac9ffed8e5` | `76ac9ffed8e5` | OK |
| `robots/desempenho_canais.py` | `4b5067ed7d75` | `4b5067ed7d75` | OK |
| `robots/aprendizado_roteiro.py` | `7778c37099d2` | `7778c37099d2` | OK |
| `robots/integracao_canais.js` | `7b1e41d90d40` | `nao_encontrado` | **AUSENTE** |
| `testar_regras.py` | `a56a62e968cb` | `a56a62e968cb` | OK |
| `testar_idioma.py` | `93eae660c77f` | `93eae660c77f` | OK |

Ou seja: **7 de 18 hashes divergem ou estão ausentes** (2 ausentes + 5 alterados), 11 conferem. O carimbo "✅ PASSOU (Íntegro e Validado Localmente)" de 2026-11-30 **não descreve o estado atual do disco**. A própria `robots/auditoria_ia.py --auditar`, executada nesta validação, lista `❌ AUSENTE` para `robots/canais.py` e `robots/integracao_canais.js` (os outros 16, "✅ OK").

| Arquivo:linha | Problema | Gravidade |
|---|---|---|
| `CLAUDE.md:29` | Checklist manda `node --check robots/text.js` — arquivo inexistente | ALTA |
| `CLAUDE.md:32-33` | Checklist manda `python test_pipeline_completo.py` e `python testar_validacao_campanha.py` — arquivos inexistentes | ALTA |
| `CLAUDE.md:14` | Manda verificar com `node robots/integracao_canais.js --verificar` — arquivo inexistente | ALTA |
| `CLAUDE.md:17` | "manter `VOZ_PADRAO_PRINCIPAL = \"pt-BR-AntonioNeural\"` em `robots/canais.py`" — arquivo inexistente; **não verificável** no disco (a string `pt-BR-AntonioNeural` existe em outros arquivos, ex. `robots/gerar_episodio_piloto_threejs.py:22`, mas a regra como escrita não pode ser auditada) | ALTA |
| `CLAUDE.md:24` | Regra de idioma único depende de `robots/idioma_textos.py` (`T`, `LISTA`, `rotulo`, `localizar_ctas`) — arquivo inexistente; `testar_idioma.py` **falha** (1 erro em 2 testes) | CRÍTICA |
| `CLAUDE.md:26-27` | Checklist `py_compile` inclui `robots/canais.py` e `robots/idioma_textos.py` — ambos ausentes; o comando como escrito falha | ALTA |
| `CLAUDE.md:47-48` | "Canais Configurados: 5 (ativo: `drama-shorts-play`)" — confere com `content/canais.json` (`canal_ativo=drama-shorts-play`, 5 canais) | — (OK) |

### 6.3 `MEMORANDO_PROJETO_IA.md`

| Arquivo:linha | Problema | Gravidade |
|---|---|---|
| `MEMORANDO_PROJETO_IA.md:21-22` | Repete os comandos de teste inexistentes (`test_pipeline_completo.py`, `testar_validacao_campanha.py`) | ALTA |
| `MEMORANDO_PROJETO_IA.md:37,68` | Itens 18–19 e mapa de arquivos atribuem curadoria/roteiro a `robots/text.js` — arquivo inexistente; o roteiro real vigente é `robots/roteiro_viral.py` + `robots/roteiro.py` + `robots/radar_temas.py` | ALTA |
| `MEMORANDO_PROJETO_IA.md:36,43,70` | Itens 11–17, 22 e mapa atribuem funções a `robots/canais.py` e `robots/campanha_maker.py` — `canais.py` ausente; `campanha_maker.py` só voltou durante esta validação | ALTA |
| `MEMORANDO_PROJETO_IA.md:75` | "Transcrições e relatórios históricos organizados em `docs/transcricoes/` e `docs/auditorias/`" — parcialmente verdade: `docs/transcricoes/` existe (6 arquivos, IDs `3UbOzkPHcT4`, `bysTULTNvdM`, `u6du22ySnC4`), mas **4 arquivos de transcrição continuam soltos na raiz** (`transcricao_Lufd9aG1_VA.txt`, `transcricao_uyCGXMxQifc.txt`, `transcript_Lufd9aG1_VA.json`, `transcript_uyCGXMxQifc.json`) | BAIXA |
| `MEMORANDO_PROJETO_IA.md:47-55` | Regras R02/R03: "Somente `jhonatan-satiro` é genérico" / credencial por canal em `credentials/channels/<id>/` | **Contradiz `content/canais.json`**: não existe canal `jhonatan-satiro` no JSON; `canal_ativo` é `drama-shorts-play`; **todos os 5 canais têm `nichado: true`**; e todos têm `credentials_path: credentials/google-youtube.json` (credencial compartilhada, não `credentials/channels/<id>/google-youtube-<id>.json`) — ver §6.5 |
| `MEMORANDO_PROJETO_IA.md:56` (R07) | "Shorts falantes (`f < 3` em `shorts_maker.py`)" | **Não encontrado**: `grep "f < 3"` em `robots/shorts_maker.py` retorna zero ocorrências; a thumbnail no Shorts falante entra por outro mecanismo (`thumbnail_frame0`, `robots/shorts_maker.py:1306-1350`). O `f < 3` existe de fato em `robots/shorts_regras.py:3561` e a injeção existe em `robots/free_engine.py:2683,2778` (`injetar_thumbnail_nos_3_primeiros_frames`) |
| `MEMORANDO_PROJETO_IA.md:69-72` | Durações: longos 1860–2760s, Shorts 75–120s | **Confirmado no código**: `robots/free_engine.py:70-71` (`LONGO_MIN_SEG = 1860.0`, `LONGO_MAX_SEG = 2760.0`); `robots/shorts_maker.py:438,444-445,763-764` (75–120s) — este ponto está correto |

### 6.4 Testes oficiais — resultado real nesta validação

| Teste | Resultado |
|---|---|
| `python testar_regras.py` | **8 OK, 1 ERROR em 9 testes** — `test_regras_estilo_e_motor_novela_3d` falha em `testar_regras.py:213`: `ModuleNotFoundError: No module named 'robots.hardware_acelerador'` (o teste ainda tentaria `testar_regras.py:228` `mega_catalogo_audiovisual`, também ausente) |
| `python testar_idioma.py` | **1 OK, 1 ERROR em 2 testes** — `testar_idioma.py:19`: `ImportError: cannot import name 'idioma_textos' from 'robots'` |
| `docs/pendencias-renderizador.md:14` | Afirma "`python testar_regras.py`: 35/35 testes OK (100%)" e "`python test_pipeline_completo.py`: 17/17" — **falso no estado atual**: `testar_regras.py` tem **9** testes (não 35) e `test_pipeline_completo.py` não existe |

### 6.5 `content/canais.json` vs regras documentadas (R02/R03)

Verificado por leitura do JSON: 5 canais (`jhonatansatiro1`, `jhonatan-diaadia`, `spot-the-glitch`, `constelacao-sistemica-terapia`, `drama-shorts-play`); `canal_ativo = drama-shorts-play`; **todos** com `nichado: true` (inclusive `jhonatansatiro1`, que o `CLAUDE.md:47` trata como "ativo" genérico); `modo_nicho: nichado` só em `jhonatansatiro1`, `False` nos demais (campo inconsistente entre canais); `usar_avatar: False` em `jhonatan-diaadia`, `spot-the-glitch`, `constelacao-sistemica-terapia`, `drama-shorts-play`; `credentials_path` idêntico (`credentials/google-youtube.json`) nos 5 — **nenhum canal usa `credentials/channels/<id>/...`** como exigem `CLAUDE.md:14` e `MEMORANDO_PROJETO_IA.md` R03. Gravidade: **ALTA** (divergência entre doc, regra inegociável e configuração real; OAuth/identidade por canal não testada com conta real — e não foi testada aqui).

### 6.6 Itens verificados e CORRETOS (para não inflar o inventário)

- `robots/orquestrador_agentes.py` (74 linhas): classe `OrquestradorAgentes` com 8 agentes em `self.agentes` (`:26`), `preparar_plano_producao`, `diagnosticar_harmonia_sistema`, `validar_entrega_item_a_item`, `executar_pipeline_harmonizado` — a afirmação "8 agentes" confere estruturalmente (conteúdo dos agentes não auditado em profundidade).
- Durações (§6.3) e `f < 3` em `shorts_regras.py:3561` / injeção em `free_engine.py:2683,2778` conferem.
- `robots/radar_temas.py`, `robots/roteiro.py`, `robots/roteiro_viral.py`, `robots/campanha_maker.py`, `robots/auto_diario.py`, `robots/orquestrador_agentes.py`, `robots/desempenho_canais.py`, `robots/aprendizado_roteiro.py`, `testar_regras.py`, `testar_idioma.py`: hashes conferem com `CLAUDE.md`.
- `docs/auditorias/*` (2026-11-30) já registram corretamente as ausências de `test_pipeline_completo.py`, `testar_validacao_campanha.py` e `robots/text.js` — esses docs estão certos; o erro é a não-correção de `CLAUDE.md`/`MEMORANDO_PROJETO_IA.md`.

## 7. Duplicação

**Método:** comparação de tamanhos/linhas/cabeçalhos + `diff -rq` + contagem de `def`s com mesmo nome entre arquivos do grupo (AST). Duplicação aqui é majoritariamente **temática/funcional** (vários motores sobrepostos), não cópia literal — exceto `viralstick`, que é cópia exata.

### 7.1 `viralstick/` — cópia exata (byte a byte) de um kit inteiro

`diff -rq --exclude=__pycache__ viralstick viralstick/skills/make-2d-video/kit` → **zero diferenças de conteúdo**: todo o `kit/` é idêntico a `viralstick/` na raiz do diretório (mesmos bytes nos arquivos-fonte; só diferem `__pycache__/*.pyc`, que são artefatos de compilação). Arquivos duplicados (tamanho idêntico):

| Arquivo (×2) | Bytes cada |
|---|---|
| `engine/core.js`, `engine/player.js`, `engine/rig2d.js`, `engine/fx2d.js`, `engine/styles.js`, `engine/three-kit.js`, `engine/ui2d.js` | 10.172 / 10.514 / 29.070 / 16.539 / 5.813 / 16.307 / 13.273 |
| `render.mjs` | 10.183 |
| `audio/dsp.py`, `audio/mix.py`, `audio/music.py`, `audio/sfx.py` | 6.328 / 6.550 / 11.613 / 14.871 |
| `tools/beats.py`, `common.py`, `doctor.py`, `new_project.py`, `parse_script.py`, `transcribe.py`, `verify_kit.py` | 4.075 / 2.647 / 3.192 / 2.127 / 5.025 / 4.205 / 2.517 |
| `examples/reaction-time/...` (cast, sets, shots, story, config) | 509–10.438 |
| `package.json`, `player.html` | 410 / 422 |

Só existem em um dos lados: `viralstick/README.md`, `viralstick/renderizar_cena_3d.mjs` (8.032 bytes), `viralstick/.claude-plugin/plugin.json`, `viralstick/skills/` (o próprio diretório). Gravidade: **MÉDIA** (dois kits que divergem silenciosamente; correção num lado não chega ao outro).

### 7.2 `robots/` — grupos duplicados por nome/função

| Grupo | Arquivos (linhas / bytes) | Sobreposição verificada |
|---|---|---|
| **Cenários** | `cenarios_3d.py` (345 ln / 23.537), `cenarios_completos_2d.py` (157 / 8.740), `gerador_cenarios_master.py` (234 / 8.991), `gerador_cenarios_cinema_pro.py` (202 / 9.671), `gerador_500_cenarios_blender.py` (260 / 14.438), `mega_fabrica_cenarios_500.py` (244 / 12.544) | 6 geradores de cenário 2D/3D/Blender com a mesma promessa ("500 cenários", "1080×1920", mansões/hospitais/tribunais); `gerador_cenarios_master.py` importa os demais como sub-módulos, mas os outros 5 também são entry points independentes; **0 `def`s com mesmo nome entre eles** (duplicação de propósito, não de código) |
| **Novela 2D/3D** | `novela_2d.py` (1.983 / 105.353), `fabrica_novela_2d.py` (838 / 34.705), `novela_3d_blender.py` (375 / 14.924), `novela_regras_3d.py` (669 / 31.274) | 2 motores 2D ("Micro-Novelas 2D" vs "Fabrica de Novelas 2D Cartoon", ambos 1080×1920 @30fps, edge-tts, lip-sync, chuva/partículas) + 1 motor 3D Blender + 1 motor de regras; **0 `def`s duplicadas** entre eles; `novela_2d.py` importa `fabrica_novela_2d.py` (linhas 61+) — acoplamento entre "duplicatas" |
| **Render 3D** | `render_3d_bridge.py` (63 / 1.909), `render_blender_teste.py` (137 / 6.028), `render_blender_ep01_animado.py` (276 / 11.408), `render_threejs_mp4.py` (78 / 3.057), `render_video_3d_animado.py` (194 / 8.203), `render_interacao_fisica_3d.py` (209 / 8.596), `renderizador_2d_canonico.py` (1.111 / 52.888), `renderizador_filme_16x9.py` (313 / 17.503) | 8 renderizadores; 1 `def` duplicada: `clean_scene` em `render_blender_teste.py` e `render_interacao_fisica_3d.py` |
| **Motores 3D / ação humana** | `motor_acoes_humanas_3d.py` (178 / 8.787), `motor_animacao_3d_complexa.py` (109 / 5.497), `motor_autonomo_roteiro.py` (288 / 12.350), `orquestrador_episodio_3d.py` (230 / 8.178), `gerar_episodio_piloto_threejs.py` (92 / 3.413), `avatar_3d.py` (98.118 bytes) | Dois "motores de animação 3D" Blender com bibliotecas de ações sobrepostas (Walk/Sit/Shock nos dois); 1 `def` duplicada: `main` em `gerar_episodio_piloto_threejs.py` e `orquestrador_episodio_3d.py` (nomes genéricos, baixo risco) |
| **Roteiros de temporada** | `roteiros_temporadas_1_2.py` (24.304), `roteiros_temporada_02_completa.py` (17.774), `roteiros_temporada_03_completa.py` (29.845), `roteiros_temporada_04_completa.py` (27.703), `roteiro_t02_canonico.py` (3.577) | 5 arquivos de roteiro de temporada com numeração sobreposta (T02 aparece em 2 arquivos) — conteúdo não comparado linha a linha |
| **Rodadas por canal** | `rodada_shorts_canais.py` (13.320), `rodada_longos_canais.py` (14.593), `rodada_campanhas_canais.py` (12.028) | 3 orquestradores de rodada com estrutura espelhada; todos quebram no mesmo `import canais` |
| **Lotes de temporada** | `gerar_temporada_03_lote.py` (18.126), `gerar_temporada_04_lote.py` (17.175), `gerar_temporada_completa_10_eps.py` (14.541) | 3 geradores de lote por temporada |
| **Áudio procedural** | `audio_sfx_procedural.py` (2.979) + `viralstick/audio/*` + `robots/catalogo_master_midias.py` (73.264) | Catálogo "100+ de cada ativo" (`MEMORANDO_PROJETO_IA.md:75`: 112 vozes, 105 SFX, 105 ambiências, 105 VFX, 105 músicas) — contagens **não verificadas** nesta validação (não contadas) |

Gravidade geral da duplicação: **MÉDIA** (custo de manutenção e risco de corrigir o arquivo errado; nenhuma evidência de cópia literal além de `viralstick/`).

## 8. O que NÃO foi possível verificar (honestidade do escopo)

1. **Arquivos ainda ausentes no disco (25 de 29 com 429 + 2 binários):** nada sobre o conteúdo deles pode ser afirmado — nem que o `canais.py` do repo tem `VOZ_PADRAO_PRINCIPAL`, nem que `hw_accel.py`/`materiais.py`/`idioma_textos.py` têm a API que os importadores esperam. Qualquer correção que dependa deles exige o retentativa do download primeiro.
2. **Execução real de pipelines:** não executado — sem Windows (o projeto é Windows-first: `.bat`, `os.startfile`, `CREATE_NO_WINDOW`, `TravaEnergiaWindows`), sem Blender/`bpy`, sem `cv2`/`edge-tts`/`imageio-ffmpeg`/`ddgs`/`playwright` instalados nesta VM (só `numpy 1.26.4` e `pillow 10.2.0` estavam instalados), sem toolchain Go/Rust, sem `node_modules/`, sem conta YouTube/OAuth. Falhas de `import` por dependência de ambiente (ex.: `cv2` em `novela_2d.py:23`, `edge_tts` em `gerar_episodio_piloto_threejs.py:9`, `bpy` em `render_blender_ep01_animado.py:14`) são **limitação do ambiente de validação**, não defeito do repo — distinguidas das falhas por módulo ausente do repo ao longo do §3.
3. **`credentials/`:** não existe na working copy e não foi acessado; nada sobre OAuth/tokens foi verificado.
4. **Contagens do memorando não recontadas:** "112 vozes / 105 SFX / 105 ambiências / 105 VFX / 105 músicas" (`MEMORANDO_PROJETO_IA.md:75`), "990 cenários HD" (registro de auditoria 2026-11-30), "8 agentes" além da estrutura (§6.6).
5. **Efeito colateral desta validação:** `py_compile` e os testes de `import` criaram diretórios `__pycache__/` (listados no §1). Nenhum arquivo do projeto foi editado; nenhum arquivo foi criado exceto este inventário e os `__pycache__`.
6. **Alvo móvel:** o worker de retentativa continuava baixando arquivos às 13:07 UTC; os números de §1–§4 podem já estar desatualizados no momento da leitura. Recomendado recontar `ls robots/ | wc -l` e rerodar `python robots/auditoria_ia.py --auditar` antes de agir.

## 9. Resumo executivo (para o orquestrador)

1. **Sintaxe está sana:** 103/103 `.py` passam em `py_compile`; 38/38 `.js/.mjs` passam em `node --check`. O problema não é sintaxe — é **integridade**.
2. **O projeto não executa no estado do disco:** `app_gui.py`, `shorts_maker.py`, `free_engine.py`, `engajamento.py`, `rodada_*_canais.py` falham no `import` por `canais.py`/`idioma_textos.py` ausentes; `youtube.js` falha em runtime por falta de `node_modules/` (`express`); `npm start` falha por `index.js` inexistente.
3. **25 arquivos do repo continuam ausentes** (eram 29; 4 recuperados durante a validação). Prioridade de retentativa: `canais.py` (156.912 bytes, núcleo), `idioma_textos.py`, `hw_accel.py`, `materiais.py`, `integracao_canais.js`, `validador_pre_render.py`, `hardware_acelerador.py`, `vetor_engine.py`.
4. **Testes oficiais falham:** `testar_regras.py` 8/9 (erro em `hardware_acelerador`), `testar_idioma.py` 1/2 (erro em `idioma_textos`); `test_pipeline_completo.py` e `testar_validacao_campanha.py` não existem, apesar de constarem em todos os checklists.
5. **Docs carimbam "✅ PASSOU" com 7/18 hashes divergentes/ausentes** e referências a arquivos mortos (`robots/text.js`, `index.js`, Algorithmia/Watson/`aerender`); `content/canais.json` contradiz as regras R02/R03 do memorando.
6. **Dívida de dependências:** `requirements.txt` quase sem pins; `package.json` ainda é o do `filipedeschamps/video-maker` (`main: index.js`, URLs, `sbd`/`readline-sync` sem uso); `node_modules/` ausente; `.gitignore` não cobre `saida/`, `content/*.json`, `*.exe`/`*.dll`.
7. **Duplicação:** `viralstick/` é cópia byte a byte do `kit/`; `robots/` tem 6 geradores de cenário, 2 motores de novela 2D, 8 renderizadores e 2 motores de animação 3D sobrepostos (duplicação funcional, pouca cópia literal de funções).
