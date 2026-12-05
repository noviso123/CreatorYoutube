# CreatorYoutube

Sistema automatizado multi-canal para criação, renderização em 1080p (GPU Intel Quick Sync + FFmpeg + OpenCV), agendamento e publicação no YouTube.

> **Resolução real do pipeline:** 1920×1080 para vídeos longos e 1080×1920 para Shorts. Não há saída 4K (3840×2160) no pipeline atual — a menção anterior a "renderização 4K" foi removida em 2026-12-05 (ver `docs/consolidacao-3d.md` e `_validacao-inventario-erros.md` §6.1).

## Estrutura do Projeto

- `robots/` — Núcleo de automação em Python (interface `app_gui.py`, orquestrador `agendador_grade_completa.py`, renderizadores `shorts_maker.py` / `shorts_regras.py`, motor de novela 2D `novela_2d.py`, render 3D canônico Three.js + Playwright `render_threejs_mp4.py` / `render_3d_bridge.py`, upload `youtube.js`, otimização SEO `otimizar_seo_local_canais.js`). Módulos do caminho Blender arquivados em `robots/_arquivo/` (ver `docs/consolidacao-3d.md`).
- `robots/agentes/` — 8 agentes determinísticos locais + orquestrador (`OrquestradorCentral`, `executar_pipeline_harmonizado`): radar, roteiro, estratégia, mídia, áudio, visual, thumbnail e publicação gerados com regras, templates e bancos locais, sem API nem IA (ver `docs/agentes-sem-api.md`).
- `native_go/` — Fontes em Go para checagem rápida de cota e OAuth2 (`main.go`, `launcher.go`). O binário `youtube_fast.exe` **não** está no disco — é preciso compilar (`go build`) antes de usar.
- `content/` — Configurações dos canais (`canais.json`), histórico e cache de playlists.
- `conectar_youtube.js` / `publicar_ultimo_video.js` — Utilitários de autenticação e publicação.

## Arquitetura

- **Agentes determinísticos locais, sem API nem IA:** 8 agentes (radar, roteiro, estrategia, visual, midia, audio, thumbnail, publicacao) + `OrquestradorCentral` (`executar_pipeline_harmonizado`) em `robots/agentes/`. Cada saída é gerada com regras, templates e bancos locais (ver `docs/agentes-sem-api.md`).
- **Credenciais do YouTube:** ficam em `credentials/` e nunca são versionadas (`.gitignore`, linha 2). Tokens por canal em `credentials/channels/<canal>/youtube-tokens.json` (os 5 canais têm token desde 5 de dezembro de 2026); um token novo só é gerado com o login do usuário no navegador (fluxo em `docs/agentes-sem-api.md` §9).
- **Histórico:** refatoração de 2026-12-05 em `docs/refatoracao-2026-12-05.md`; limpeza de arquivos em `docs/limpeza-2026-12-05.md`.

## Execução

```bash
python -m robots.app_gui
```

> **Pré-requisitos pendentes (estado do disco em 2026-12-05):** durante o dia, o worker de retentativa recuperou os arquivos que faltavam por HTTP 429 — `robots/canais.py`, `robots/idioma_textos.py`, `robots/hw_otimizador.py`, `robots/materiais.py` e outros — e `testar_regras.py` (9/9) e `testar_idioma.py` (2/2) passam. Ainda ausentes no disco: `robots/validador_pre_render.py`, `robots/validador_animacao_3d.py`, `robots/vetor_engine.py`, `robots/tratativa_cinema_hdr.py`, `robots/publicar_novela.js`, `robots/publicar_temporada_03.js`, `robots/publicar_temporada_04.js`, `robots/vincular_serie_youtube.js`, `robots/render_3_cenarios_3d.py` e `robots/svg_renderer.py` (ver `_implementacao-consolidacao-viral.md`). Antes de executar, instale as dependências Python (`pip install -r requirements.txt` + `playwright install chromium`) e as dependências Node (`npm install`, pois `node_modules/` não está no disco).

### Rhubarb Lip Sync (lip-sync)

O binário do Rhubarb Lip Sync **não** está no repositório (ignorado pelo `.gitignore`: `*.exe`). Baixe-o no setup:

```bash
python tools/rhubarb/baixar_rhubarb.py
```

Isso baixa o Rhubarb Lip Sync v1.14.0 oficial (GitHub `DanielSWolf/rhubarb-lip-sync`, release mais recente) para `tools/rhubarb/` — `rhubarb.exe` no Windows, `rhubarb` no Linux/macOS — e verifica que ele executa. Sem o binário, `robots/rhubarb_lipsync.py` falha com uma mensagem indicando esse comando (o fallback acústico só é usado quando pedido explicitamente, com `permitir_fallback=True`).

## Validação

```bash
python -m py_compile robots/*.py
node --check robots/youtube.js
python testar_regras.py
python testar_idioma.py
python robots/auditoria_ia.py --auditar
```

> Os testes `test_pipeline_completo.py` e `testar_validacao_campanha.py`, citados em versões antigas da documentação, **não existem** neste repositório e foram removidos dos checklists (ver `MEMORANDO_PROJETO_IA.md`).
