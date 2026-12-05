# MEMORANDO DO PROJETO — VIDEO MAKER MULTI-CANAL & MULTI-IA

> Este documento é a **Fonte Única da Verdade** arquitetural do projeto **Creator Youtube**.  
> Ele foi projetado para ser **autoalimentado** pelo módulo [`robots/auditoria_ia.py`](file:///c:/Users/Jhonatan/Documents/Creator%20Youtube/robots/auditoria_ia.py) para que qualquer IA (`Claude`, `Gemini`, `Antigravity`, `GPT`, etc.) que assuma o repositório em um novo chat saiba **exatamente o que existe, o que não pode ser quebrado e como validar suas alterações item a item**.

---

## 1. Protocolo Obrigatório para Qualquer IA que Assumir o Projeto

Antes de alterar qualquer linha de código, toda IA deve:
1. Ler este `MEMORANDO_PROJETO_IA.md` e o guia rápido [`CLAUDE.md`](file:///c:/Users/Jhonatan/Documents/Creator%20Youtube/CLAUDE.md).
2. Rodar a auditoria de linha de base:
   ```powershell
   python robots/auditoria_ia.py --auditar
   python testar_regras.py
   ```
3. Nunca remover, simplificar ou regredir nenhuma das **12 Regras Inegociáveis** da Seção 3.
4. Após finalizar qualquer alteração ou correção, executar obrigatoriamente:
   ```powershell
   python testar_regras.py
   python robots/auditoria_ia.py --registrar "Resumo claro do que foi implementado/corrigido" --autor "NomeDaIA"
   ```
   > Removido deste passo em 2026-12-05: `python test_pipeline_completo.py` e `python testar_validacao_campanha.py` — esses arquivos **não existem** neste repositório e nunca foram localizados. Não recriar os comandos sem antes criar os arquivos.
   O comando `--registrar` recalcula todos os hashes SHA-256, verifica todos os símbolos críticos e atualiza automaticamente a Seção **Auditoria Automática Recente** neste arquivo, no `CLAUDE.md` e em `content/historico-auditoria-ia.json`.

---

## 2. Inventário Completo de Funcionalidades (Itens 1 a 22)

| Item | Escopo | Onde Está Implementado |
|---|---|---|
| **1–5** | Motor 100% gratuito (NLP + Wikimedia/Commons licenciado + Edge-TTS + FFmpeg headless 1080p) | `robots/free_engine.py` |
| **6–10** | Shorts 9:16 v2 com B-roll, zoom, avatar circular reativo ou dark, legenda karaokê, duração 75–120s (85–120s em série contínua) | `robots/shorts_regras.py`, `robots/shorts_maker.py` |
| **11–14** | Multi-Canal sob 1 `credentials/google-youtube.json`, tokens isolados em `credentials/channels/<id>/youtube-tokens.json`, canal principal `jhonatan-satiro` genérico + canais secundários estritamente nichados + avatar opcional | `robots/canais.py`, `robots/youtube.js`, `robots/app_gui.py` |
| **15–17** | Isolamento não-destrutivo por pasta/idioma, `mesclar_fila_revisao` sem sobrescrever pendentes, seletor de canal na publicação, idiomas múltiplos (`pt-BR`, `pt-AO`, `en-US`, `es-ES`, `fr-FR`) | `robots/canais.py`, `robots/app_gui.py`, `robots/campanha_maker.py` |
| **18–19** | Curadoria viral de roteiro + fidelidade absoluta ao tema/roteiro manual, radar multi-rede (`X`, `Reddit`, `Google News`, `Google Trends`, `YouTube`) por País/Idioma + sugestor de nichos por país | `robots/roteiro.py`, `robots/roteiro_viral.py`, `robots/radar_temas.py`, `robots/canais.py` |
| **20** | Séries episódicas contínuas (`Ep. 1 → Ep. 2 → ...` com persistência em `content/series_continuidade/`) e elenco multi-voz mantendo `pt-BR-AntonioNeural` como voz padrão + vozes femininas e masculinas extras | `robots/canais.py`, `robots/free_engine.py`, `robots/auto_diario.py` |
| **21a** | Curadoria inteligente de thumbnail + injeção nos **3 primeiros frames (`0, 1, 2`)** em longos, Shorts v2 e Shorts falantes + troca/regeração na GUI | `robots/free_engine.py`, `robots/shorts_regras.py`, `robots/shorts_maker.py`, `robots/app_gui.py` |
| **21b** | Fábrica Completa de Canal na GUI + Backend: nomes/@handles, descrição SEO + slogan + keywords, Foto de Perfil `800x800` PNG, Banner `2560x1440` (Safe Area `1546x423`), Kit 1-Clique e envio à API (`--apply-branding`) | `robots/canais.py`, `robots/youtube.js`, `robots/app_gui.py` |
| **21c** | Modernização visual Dark Mode e correção do bug de seleção azul em `TCombobox` / `Listbox` / `Checkbutton` / `Entry` | `robots/app_gui.py` (`_estilo`, `_limpar_selecao_combobox`) |
| **21d** | Memorando Multi-IA autoalimentado + auditoria SHA-256 + histórico persistente | `robots/auditoria_ia.py`, `MEMORANDO_PROJETO_IA.md`, `CLAUDE.md` |
| **22** | Orquestrador Central Multi-Agentes (`8 agentes` especializados: Estratégia/Branding, Radar 5 Redes, Roteiro/Continuidade, Mídia Licenciada, Áudio/Karaokê, Thumbnail+3Frames, Monetização/Qualidade, Publicação/Limpeza `-Force`) integrados à Campanha, Rotina Diária e GUI — agentes determinísticos locais, sem API nem IA (ver `docs/agentes-sem-api.md`) | `robots/orquestrador_agentes.py`, `robots/campanha_maker.py`, `robots/auto_diario.py`, `robots/app_gui.py` |

---

## 3. Regras Inegociáveis (Checklist Anti-Regressão)

- **R01 — Voz Padrão:** `VOZ_PADRAO_PRINCIPAL = "pt-BR-AntonioNeural"` deve permanecer como voz padrão principal; novas vozes femininas e masculinas complementam diálogos/personagens sem apagar a voz principal.
- **R02 — Canal Genérico vs Nichados + Avatar Opcional:** Somente `jhonatan-satiro` é genérico e usa avatar por padrão. Todos os demais canais têm `nichado = True`, `modo_nicho = "nichado"`, nicho obrigatório e `usar_avatar` configurável (desmarcado = faceless/dark).
- **R03 — OAuth Multi-Canal:** `credentials/google-youtube.json` (mesmo projeto Google Cloud/mesma conta) é a origem; cada canal tem a sua cópia nomeada `credentials/channels/<id>/google-youtube-<id>.json` (campo `credentials_path` em `content/canais.json`, env `VIDEO_MAKER_CREDENTIALS`, `CANAIS.caminho_credenciais/garantir_credencial_canal`) e tokens isolados em `credentials/channels/<id>/youtube-tokens.json`. A API do YouTube não cria canais: criar em youtube.com e conectar com `INTEGRAR_CANAIS.bat` / aba Canais. Orquestrador/agentes reportam credencial e token por canal. Tokens que faltam (`spot-the-glitch`, `constelacao-sistemica-terapia`) só são gerados com login do usuário no navegador — fluxo em `docs/agentes-sem-api.md` §9.
- **R13 — Desempenho e Aprendizado (PLANEJADO, NÃO IMPLEMENTADO — verificado em 2026-12-05):** `robots/desempenho_canais.py` e `robots/aprendizado_roteiro.py` são stubs (métricas zeradas, sem leitura de analytics); `content/aprendizado-canais.json` e `content/desempenho-canais.json` não existem; o orquestrador e o radar NÃO usam bônus/penalidade. A aba "Qualidade V7 & Aprendizado Contínuo" existe na GUI, mas o checkbox de Aprendizado só define `VIDEO_MAKER_APRENDIZADO`, que nenhum robô lê. A análise real hoje é offline em `robots/analise_metricas.py` (lê os históricos locais e recomenda ações). O objetivo continua: acompanhar inscritos, views, horas de vídeos longos (12 meses), views de Shorts (90 dias), alerta de monetização (limites YPP em `limites_ypp`, que mudam em 01/02/2027), melhores horários por país e conteúdo que funciona ou não. Elegível não significa aprovado: o YouTube revisa o canal.
- **R04 — Fila Não-Destrutiva:** `mesclar_fila_revisao()` em `robots/canais.py` preserva todos os vídeos pendentes em `content/fila-revisao.json`, nunca sobrescrevendo gerações anteriores.
- **R05 — Roteiro & Tema Manual:** Quando o usuário sobe um roteiro `.txt`/manual ou escolhe tema próprio, nenhum módulo pode trocar ou reescrever o tema para um assunto do radar.
- **R06 — Durações Mínimas:** Vídeos longos sempre entre `1860s` e `2760s` (31 a 46 min); Shorts sempre entre `75s` e `120s` (`>= 85s` e `<= 120s` no modo série).
- **R07 — Thumbnail nos 3 Primeiros Frames:** Vídeos longos (`f_idx < 3` em `free_engine.py`), Shorts v2 (`f < 3` em `shorts_regras.py`, linha 3561) e Shorts falantes (thumbnail gerada antes da renderização e embutida no 1º frame via `thumbnail_frame0` em `shorts_maker.py`, linhas 1306–1350) embutem a thumbnail curada logo nos frames `0, 1 e 2`. *(Corrigido em 2026-12-05: o `f < 3` não existe em `shorts_maker.py` — o mecanismo lá é o `thumbnail_frame0`.)*
- **R08 — Spec do Banner YouTube:** `gerar_banner_canal()` gera exatamente `2560x1440` mantendo toda tipografia/emblema dentro da Safe Area central `1546x423` (`[507..2053, 508..931]`).

---

## 4. Mapa Rápido dos Arquivos Principais

- `robots/canais.py` — Registro multi-canal, Fábrica de Canais, tradução, séries contínuas, idiomas/países, fila de revisão.
- `robots/app_gui.py` — Aplicação GUI Tkinter completa.
- `robots/free_engine.py` — Renderização 16:9, TTS, legendas karaokê, curadoria de thumbnail e `injetar_thumbnail_nos_3_primeiros_frames`.
- `robots/shorts_regras.py` & `robots/shorts_maker.py` — Pipeline 9:16 de Shorts.
- `robots/radar_temas.py` — Radar multi-rede por país/idioma/nicho.
- `robots/roteiro_viral.py` & `robots/roteiro.py` — Roteirização viral em camadas + suporte multi-idioma e roteiro manual. *(Corrigido em 2026-12-05: `robots/text.js` não existe nesta árvore — era do video-maker JS original.)*
- `robots/youtube.js` — Upload YouTube Data API v3, OAuth e `--apply-branding`.
- `robots/campanha_maker.py` & `robots/auto_diario.py` — Orquestração em lote e agendamento diário multi-canal.
- `robots/orquestrador_agentes.py` — Orquestrador Central Multi-Agentes coordenando 8 agentes especializados ponta a ponta.
- `robots/agentes/` — Camada dos agentes determinísticos locais: 8 agentes + `OrquestradorCentral` + `robots/agentes/compat.py` (`chamar_agente` / `chamar_agente_json`) + `robots/agentes/texto.py` (funções puras de texto) + bancos locais em `robots/agentes/bancos/` (ganchos, fases, tradução visual). Nenhum agente chama serviço de LLM: a saída de cada um vem de regras, templates e bancos locais (ver `docs/agentes-sem-api.md`).
- `robots/catalogo_master_midias.py` — Catálogo Mestre Unificado com 100+ de cada ativo (112 vozes neurais, 105 SFX, 105 ambiências, 105 VFX e 105 músicas procedurais).
- `robots/render_3d_bridge.py` — Renderizador 3D autônomo baseado em Node.js, Three.js e Playwright Headless sem depender de Blender.
- `robots/auditoria_ia.py` — Auditoria estática, SHA-256 e autoalimentação deste memorando.

---

## 5. Novidades e Ativos de Produção Implementados (Novembro/2026)
- **Botão Mestre "⚡ GERAR TUDO POR COMPLETO"**: Produção automatizada ponta a ponta (Radar -> Roteiro Viral -> Áudio Neural -> Three.js 3D/2D -> Quality Gate).
- **Catálogo Mestre 100+ de Cada Ativo**:
  - **112 Vozes Neurais Gratuitas**: Casting individualizado para todos os personagens e arquétipos.
  - **105 Efeitos Sonoros (SFX)**: Síntese procedural matemática sem risco de copyright.
  - **105 Ambiências de Fundo**: Loops imersivos acústicos para todos os cenários.
  - **105 Efeitos Especiais (VFX)**: Shaders cinematográficos, god rays, bloom, chuva e partículas.
  - **105 Músicas Procedurais**: Trilhas completas orquestradas matematicamente via DSP.
- **Motor 3D Three.js + Playwright**: Renderização autônoma de maquetes 3D em alta resolução vertical (1080x1920) e horizontal (1920x1080) sem necessidade de Blender.
- **Organização de Diretórios**: Transcrições e relatórios históricos organizados em `docs/transcricoes/` e `docs/auditorias/`.

---

## Auditoria Automática Recente

<!-- AUTO_AUDIT_START -->
- **Última Auditoria:** `2026-12-05`
- **Status de Integridade:** **⚠️ INCOMPLETO — carimbo "✅ PASSOU" de 2026-11-30 removido: 6 hashes divergem do registro de 30/11 (ver `_validacao-inventario-erros.md`). Hashes abaixo recalculados em 2026-12-05. Testes locais em 2026-12-05: `testar_regras.py` 9/9 OK e `testar_idioma.py` 2/2 OK (após o rebaixamento dos arquivos que faltavam por HTTP 429).**
- **Canais Configurados (fonte de verdade: `content/canais.json`):** `5` (ativo: `drama-shorts-play` — `jhonatansatiro1, jhonatan-diaadia, spot-the-glitch, constelacao-sistemica-terapia, drama-shorts-play`)

### Hashes SHA-256 (12 chars) dos Módulos Principais
| Arquivo | Hash SHA-256 |
|---|---|
| `robots/canais.py` | `12feb45b0f9a` (recuperado após HTTP 429; difere do hash de 2026-11-30) |
| `robots/app_gui.py` | `b962cfb0959e` |
| `robots/free_engine.py` | `17d8746f12e8` |
| `robots/shorts_regras.py` | `30dceeb9fdbd` |
| `robots/shorts_maker.py` | `ae8115d1abf1` |
| `robots/youtube.js` | `cd3431483d7b` |
| `robots/radar_temas.py` | `41faf0802f72` |
| `robots/roteiro.py` | `dd088fd6c855` |
| `robots/roteiro_viral.py` | `deddc56549c5` |
| `robots/midia_segura.py` | `1a3cfbd2803c` |
| `robots/campanha_maker.py` | `f57e68acd108` |
| `robots/auto_diario.py` | `2fc25846d068` |
| `robots/orquestrador_agentes.py` | `76ac9ffed8e5` |
| `robots/desempenho_canais.py` | `4b5067ed7d75` |
| `robots/aprendizado_roteiro.py` | `7778c37099d2` |
| `robots/integracao_canais.js` | `7b1e41d90d40` (recuperado após HTTP 429; confere com o hash de 2026-11-30) |
| `testar_regras.py` | `a56a62e968cb` |
| `testar_idioma.py` | `93eae660c77f` |

### Últimos Registros Multi-IA (`content/historico-auditoria-ia.json`)
| Data/Hora | IA / Autor | Auditoria | Resumo |
|---|---|---|---|
| `2026-12-05` | `Consolidação (worker)` | ⚠️ INCOMPLETO | Consolidação 3D + docs + CI + viral: caminho Three.js canônico, gerador `gerador_cenarios_master.py` canônico, hashes recalculados; `testar_regras.py` 9/9 e `testar_idioma.py` 2/2 OK após rebaixamento dos arquivos 429. Ver `_implementacao-consolidacao-viral.md` |
| `2026-11-30T15:56:25` | `Antigravity-AI` | ✅ PASSOU | Mega enriquecimento cinematico CLAHE e expansao do banco para 990 cenarios HD 1080x1920 |
<!-- AUTO_AUDIT_END -->
