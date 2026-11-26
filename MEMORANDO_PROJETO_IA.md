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
   python test_pipeline_completo.py
   python testar_validacao_campanha.py
   python robots/auditoria_ia.py --registrar "Resumo claro do que foi implementado/corrigido" --autor "NomeDaIA"
   ```
   O comando `--registrar` recalcula todos os hashes SHA-256, verifica todos os símbolos críticos e atualiza automaticamente a Seção **Auditoria Automática Recente** neste arquivo, no `CLAUDE.md` e em `content/historico-auditoria-ia.json`.

---

## 2. Inventário Completo de Funcionalidades (Itens 1 a 22)

| Item | Escopo | Onde Está Implementado |
|---|---|---|
| **1–5** | Motor 100% gratuito (NLP + Wikimedia/Commons licenciado + Edge-TTS + FFmpeg headless 1080p) | `robots/free_engine.py` |
| **6–10** | Shorts 9:16 v2 com B-roll, zoom, avatar circular reativo ou dark, legenda karaokê, duração >= 60s | `robots/shorts_regras.py`, `robots/shorts_maker.py` |
| **11–14** | Multi-Canal sob 1 `credentials/google-youtube.json`, tokens isolados em `credentials/channels/<id>/youtube-tokens.json`, canal principal `jhonatan-satiro` genérico + canais secundários estritamente nichados + avatar opcional | `robots/canais.py`, `robots/youtube.js`, `robots/app_gui.py` |
| **15–17** | Isolamento não-destrutivo por pasta/idioma, `mesclar_fila_revisao` sem sobrescrever pendentes, seletor de canal na publicação, idiomas múltiplos (`pt-BR`, `pt-AO`, `en-US`, `es-ES`, `fr-FR`) | `robots/canais.py`, `robots/app_gui.py`, `robots/campanha_maker.py` |
| **18–19** | Curadoria viral de roteiro + fidelidade absoluta ao tema/roteiro manual, radar multi-rede (`X`, `Reddit`, `Google News`, `Google Trends`, `YouTube`) por País/Idioma + sugestor de nichos por país | `robots/text.js`, `robots/roteiro_viral.py`, `robots/radar_temas.py`, `robots/canais.py` |
| **20** | Séries episódicas contínuas (`Ep. 1 → Ep. 2 → ...` com persistência em `content/series_continuidade/`) e elenco multi-voz mantendo `pt-BR-AntonioNeural` como voz padrão + vozes femininas e masculinas extras | `robots/canais.py`, `robots/free_engine.py`, `robots/auto_diario.py` |
| **21a** | Curadoria inteligente de thumbnail + injeção nos **3 primeiros frames (`0, 1, 2`)** em longos, Shorts v2 e Shorts falantes + troca/regeração na GUI | `robots/free_engine.py`, `robots/shorts_regras.py`, `robots/shorts_maker.py`, `robots/app_gui.py` |
| **21b** | Fábrica Completa de Canal na GUI + Backend: nomes/@handles, descrição SEO + slogan + keywords, Foto de Perfil `800x800` PNG, Banner `2560x1440` (Safe Area `1546x423`), Kit 1-Clique e envio à API (`--apply-branding`) | `robots/canais.py`, `robots/youtube.js`, `robots/app_gui.py` |
| **21c** | Modernização visual Dark Mode e correção do bug de seleção azul em `TCombobox` / `Listbox` / `Checkbutton` / `Entry` | `robots/app_gui.py` (`_estilo`, `_limpar_selecao_combobox`) |
| **21d** | Memorando Multi-IA autoalimentado + auditoria SHA-256 + histórico persistente | `robots/auditoria_ia.py`, `MEMORANDO_PROJETO_IA.md`, `CLAUDE.md` |
| **22** | Orquestrador Central Multi-Agentes (`8 agentes` especializados: Estratégia/Branding, Radar 5 Redes, Roteiro/Continuidade, Mídia Licenciada, Áudio/Karaokê, Thumbnail+3Frames, Monetização/Qualidade, Publicação/Limpeza `-Force`) integrados à Campanha, Rotina Diária e GUI | `robots/orquestrador_agentes.py`, `robots/campanha_maker.py`, `robots/auto_diario.py`, `robots/app_gui.py` |

---

## 3. Regras Inegociáveis (Checklist Anti-Regressão)

- **R01 — Voz Padrão:** `VOZ_PADRAO_PRINCIPAL = "pt-BR-AntonioNeural"` deve permanecer como voz padrão principal; novas vozes femininas e masculinas complementam diálogos/personagens sem apagar a voz principal.
- **R02 — Canal Genérico vs Nichados + Avatar Opcional:** Somente `jhonatan-satiro` é genérico e usa avatar por padrão. Todos os demais canais têm `nichado = True`, `modo_nicho = "nichado"`, nicho obrigatório e `usar_avatar` configurável (desmarcado = faceless/dark).
- **R03 — OAuth Multi-Canal:** `credentials/google-youtube.json` (mesmo projeto Google Cloud/mesma conta) é a origem; cada canal tem a sua cópia nomeada `credentials/channels/<id>/google-youtube-<id>.json` (campo `credentials_path` em `content/canais.json`, env `VIDEO_MAKER_CREDENTIALS`, `CANAIS.caminho_credenciais/garantir_credencial_canal`) e tokens isolados em `credentials/channels/<id>/youtube-tokens.json`. A API do YouTube não cria canais: criar em youtube.com e conectar com `INTEGRAR_CANAIS.bat` / aba Canais. Orquestrador/agentes reportam credencial e token por canal.
- **R13 — Desempenho e Aprendizado:** `robots/desempenho_canais.py` + aba `📊 Desempenho` acompanham inscritos, views, horas de vídeos longos (12 meses), views de Shorts (90 dias), alerta de monetização (limites YPP em `limites_ypp`, que mudam em 01/02/2027), melhores horários por país e conteúdo que funciona ou não. O Agente de Aprendizado (regras locais, zero tokens) grava `content/aprendizado-canais.json`, que o orquestrador anexa ao plano e o radar usa para bônus/penalidade. Elegível não significa aprovado: o YouTube revisa o canal.
- **R04 — Fila Não-Destrutiva:** `mesclar_fila_revisao()` em `robots/canais.py` preserva todos os vídeos pendentes em `content/fila-revisao.json`, nunca sobrescrevendo gerações anteriores.
- **R05 — Roteiro & Tema Manual:** Quando o usuário sobe um roteiro `.txt`/manual ou escolhe tema próprio, nenhum módulo pode trocar ou reescrever o tema para um assunto do radar.
- **R06 — Durações Mínimas:** Vídeos longos sempre entre `1860s` e `2760s` (31 a 46 min); Shorts sempre entre `75s` e `120s` (`>= 85s` e `<= 120s` no modo série).
- **R07 — Thumbnail nos 3 Primeiros Frames:** Vídeos longos (`f_idx < 3` em `free_engine.py`), Shorts v2 (`f < 3` em `shorts_regras.py`) e Shorts falantes (`f < 3` em `shorts_maker.py`) embutem a thumbnail curada logo nos frames `0, 1 e 2`.
- **R08 — Spec do Banner YouTube:** `gerar_banner_canal()` gera exatamente `2560x1440` mantendo toda tipografia/emblema dentro da Safe Area central `1546x423` (`[507..2053, 508..931]`).

---

## 4. Mapa Rápido dos Arquivos Principais

- `robots/canais.py` — Registro multi-canal, Fábrica de Canais, tradução, séries contínuas, idiomas/países, fila de revisão.
- `robots/app_gui.py` — Aplicação GUI Tkinter completa.
- `robots/free_engine.py` — Renderização 16:9, TTS, legendas karaokê, curadoria de thumbnail e `injetar_thumbnail_nos_3_primeiros_frames`.
- `robots/shorts_regras.py` & `robots/shorts_maker.py` — Pipeline 9:16 de Shorts.
- `robots/radar_temas.py` — Radar multi-rede por país/idioma/nicho.
- `robots/roteiro_viral.py` & `robots/text.js` — Roteirização viral em camadas + suporte multi-idioma e roteiro manual.
- `robots/youtube.js` — Upload YouTube Data API v3, OAuth e `--apply-branding`.
- `robots/campanha_maker.py` & `robots/auto_diario.py` — Orquestração em lote e agendamento diário multi-canal.
- `robots/orquestrador_agentes.py` — Orquestrador Central Multi-Agentes coordenando 8 agentes especializados ponta a ponta.
- `robots/auditoria_ia.py` — Auditoria estática, SHA-256 e autoalimentação deste memorando.

---

## Auditoria Automática Recente

<!-- AUTO_AUDIT_START -->
- **Última Auditoria:** `2026-11-18T12:59:34`
- **Status de Integridade:** **✅ PASSOU (Íntegro)** (`135/135` verificações estáticas OK)
- **Canais Configurados:** `5` (ativo: `jhonatan-satiro` — `jhonatan-satiro, inside-hidden-tech, geheime-verborgene-geschichte, fakten-revolution-tech, jhonatan`)
- **Verificações em `testar_regras.py`:** `105` sub-itens declarados

### Hashes SHA-256 (12 chars) dos Módulos Principais
| Arquivo | Hash SHA-256 |
|---|---|
| `robots/canais.py` | `e8dde3ee8df1` |
| `robots/app_gui.py` | `4a67c02a1dc5` |
| `robots/free_engine.py` | `4651a17114a5` |
| `robots/shorts_regras.py` | `fd698ec82542` |
| `robots/shorts_maker.py` | `11884316b323` |
| `robots/youtube.js` | `948c88982c0e` |
| `robots/radar_temas.py` | `5210fa8b90d3` |
| `robots/roteiro_viral.py` | `1ee71e226b30` |
| `robots/text.js` | `f9cbe6247437` |
| `robots/midia_segura.py` | `97fb70f6a41a` |
| `robots/campanha_maker.py` | `b94330482f26` |
| `robots/auto_diario.py` | `af28ff986a6e` |
| `robots/orquestrador_agentes.py` | `f01ff309956b` |
| `robots/desempenho_canais.py` | `0aaafc9de3fb` |
| `robots/aprendizado_roteiro.py` | `b90a36f98c07` |
| `robots/auditoria_ia.py` | `d8f2d4dfc8f1` |
| `robots/integracao_canais.js` | `eef8dde7fa9e` |
| `robots/youtube_browser_creator.py` | `aa35f93011d5` |
| `robots/piloto_autonomo.py` | `a39c98d9d7ed` |
| `testar_regras.py` | `1f6e3797339a` |

### Últimos Registros Multi-IA (`content/historico-auditoria-ia.json`)
| Data/Hora | IA / Autor | Auditoria | Resumo |
|---|---|---|---|
| `2026-11-17T11:50:54` | `Antigravity` | ✅ 137/137 | Revisão e melhoria item a item de cards e efeitos |
| `2026-11-17T11:50:37` | `Gemini/IA` | ✅ 137/137 | Correcao extracao YouTube em alta (contagem mil/mi inscritos + fallback metadados/capitulos quando transcricao bloqueada) e filtro de aderencia Dev.to/HN em roteiro_viral.py |
| `2026-11-17T11:43:48` | `Gemini/IA` | ✅ 137/137 | Implementacao do sistema visual hibrido H1/H2/H3 (16:9 e 9:16), ajuste anatomico do busto e validacao completa |
| `2026-11-17T11:43:11` | `Gemini/IA` | ✅ 137/137 | Correcao do Instagram para @jhonatan.satiro1 em content/canais.json |
| `2026-11-17T11:42:55` | `Antigravity/Gemini` | ✅ 137/137 | Masterizacao completa de audio, SFX procedurais imersivos, BGM adaptativo com respiro e legendas semanticas sem sobreposicao |
| `2026-11-17T11:41:30` | `Gemini/IA` | ✅ 137/137 | Shorts: cards editoriais e graficos compactos na janela segura (y 265..855) sem ocupar tela cheia nem colidir com selo/legendas/avatar/HUD |
| `2026-11-17T10:36:45` | `Claude/IA` | ✅ 137/137 | Otimizacao de coleta de materiais (paralelizacao e timeout seguro) e refinamento de prints web e sociais |
| `2026-11-17T10:03:29` | `Gemini/IA` | ✅ 137/137 | Shorts: cards editoriais e graficos compactos na janela segura (y 265..855) sem ocupar tela cheia nem colidir com selo/legendas/avatar/HUD |
| `2026-11-17T09:56:14` | `Gemini/IA` | ✅ 137/137 | Atualizado perfil do canal Jhonatan (@jhonatan.vlog) para consultor e programador home office em canais.json, seo-canal-jhonatan.json e temas-reserva-jhonatan.txt |
| `2026-11-17T09:54:48` | `Gemini/IA` | ✅ 137/137 | Configuracao fixa de tags, categoria 22, containsSyntheticMedia=false, rodape padrao e pre-preenchimento na GUI/youtube.js para o canal autentico Jhonatan (@jhonatan.vlog) |
<!-- AUTO_AUDIT_END -->
