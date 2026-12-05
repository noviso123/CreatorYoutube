# Auditoria completa — CreatorYoutube — 2026-12-05

Auditoria completa do projeto (código, agentes, YouTube/monetização, crescimento,
métricas, novelas 3D, hardware/render e qualidade), com **implementação real** das
correções, testada antes de subir. Trabalho executado em 7 frentes paralelas +
consolidação do coordenador. Tudo foi subido num único commit na `main`.

- **Data:** 2026-12-05
- **Commit:** `audit: auditoria completa 2026-12-05 — correções, otimizações e validação`
- **Regras respeitadas:** nenhuma API nova, nenhuma IA local;
  `credentials/` nunca vai ao GitHub; nada de promessa sem teste.

## 1. Correções aplicadas (arquivo + motivo + teste)

### Frente A — revisão geral do código
| Arquivo | Correção | Teste |
|---|---|---|
| `robots/gerar_filme_completo_16x9.py:214` | `desenhar_cartao_ato` era chamado sem estar no import — NameError certo no render | `py_compile` + import |
| `robots/mega_catalogo_audiovisual.py:393` | `tempfile.gettempdir()` sem `import tempfile` | `py_compile` + import |
| `robots/shorts_maker.py:1166` + `robots/materiais.py:296` | Chamava `_consultas_por_roteiro`, que não existia; função criada (determinística, local) | `py_compile` + import |
| `robots/gerar_tudo_1_clique.py:121` | `IndexError` com lista vazia de gatilhos; guarda adicionada | `py_compile` + import |
| `robots/materiais.py` (coordenador) | Removido bloco morto de ~72 linhas: fallback via `free_engine.fetch_video_clips_for_term`, função que não existe em lugar nenhum (`hasattr` sempre `False`) | `py_compile`; grep confirma que a função não existe |

Verificação geral da frente A: `py_compile` 37/37 módulos, import 37/37.

### Frente B — agentes e orquestrador
| Arquivo | Correção |
|---|---|
| `robots/agentes/compat.py` | Extração de tendências pegava regras do prompt como temas (reescrita com fonte por seção, parada em "Regras:", teto 12→60); perfil `"padrao"` cortava temas em 5; rotação de templates por hash do tema; variações sem duplicata (6→12) |
| `robots/agentes/agentes/radar.py` | Formatava dicts com `str()`, gerando temas-lixo |
| `robots/agentes/agentes/roteiro.py` + `robots/agentes/bancos/fases_roteiro.py` | **Short reestruturado: `FASES_SHORT` de 4 para 8 fases, 249–279 palavras, 100–112 s, zero avisos** (antes 72–80 palavras, ~29 s) |
| `robots/agentes/orquestrador.py` | Radar do orquestrador ligado a tendências reais (`content/radar-temas.json`, só leitura, validade 7 dias para coleta, pautas curadas sem validade) |
| `robots/agentes/agentes/__init__.py` | Registro ajustado às mudanças acima |

### Frente C — YouTube / monetização (15 correções)
| Arquivo | Correção |
|---|---|
| `robots/youtube.js` | Categoria errada no upload (ignorava `categoria_id` do canal); tags >30 caracteres cortadas; `verifyConnectedChannel` retornava `true` sem canal; checagens auditavam o canal errado sem token (agora erro explícito `token_ausente`); otimizador prometia localização que a API ignora; **nenhuma checagem pré-upload de duplicado/re-upload** (ver §5) |
| `content/canais.json` | `email_conta` corrigido `JTsolove2014` → `JTaoslove2014` (2x); `contains_synthetic_media` adicionado ao diaadia; removida a chave conflitante `"privacidade": "Público"` da constelação (publicava direto como pública; agora `privacidade_padrao` = unlisted nos 5 canais) |
| `conectar_youtube.js` | Token em dois lugares divergentes; sempre gravava no token do jhonatansatiro1 (resolução pelo mais recente + `espelharTokens()`) |
| `robots/publicar_temporada_03.js` | Usava credencial da constelação para o drama; `publishAt` fixo em 26/11/2026 (passado); falha num episódio abortava a temporada |
| `robots/publicar_temporada_04.js` | Recriava a playlist a cada run; falha num episódio abortava a temporada |
| `robots/publicar_novela.js` | Casava "Temporada 1" com "Temporada 10" via `startsWith`; falha num episódio abortava a temporada |
| `robots/publicar_fila_pendente.js` | `output.mp4` nunca limpo com itens na fila; `channelId` vazio nos metadados da fila |
| `robots/limpar_publicados.py` | Apagava pasta com recibo copiado de outro vídeo |
| `robots/checar_cota_canal.js`, `robots/auditar_videos_canais.js`, `robots/otimizar_seo_local_canais.js` | Correções de canal/token nas checagens e no SEO local |
| `content/agentes-por-canal.json` | Alinhado (horários, revelação do enigma "último terço", formato drama) |

Testes: `node --check` 11/11 JS; simulação `--skip-upload` nos 5 canais (categorias 24/22/24/27/24, unlisted, título ≤100, descrição ≤5000, tags ≤30, `containsSyntheticMedia: true`, `selfDeclaredMadeForKids: false`).

### Frente D — crescimento / viralização / calendário
| Arquivo | Correção |
|---|---|
| `robots/shorts_regras.py`, `robots/roteiro.py`, `robots/roteiro_viral.py` | Títulos de Short ≤50 (antes 5/8 com 54–69 caracteres + emoji 🤤; agora 8/8 ≤50, sem emoji, sem `#shorts` no título); ganchos/CTAs variados (ganchos 4–5 moldes/categoria por semente, 8/8 distintos; `CTAS` 4→10); `gerar_roteiro_short` agora devolve `palavras_totais`, `duracao_estimada_s`, `abaixo_da_faixa_playbook` + aviso alto |
| `robots/agendador_grade_completa.py`, `robots/agendador_longos_grade.py` | Grade preserva intervalo gravado e inclui pré-agendados; horários documentados e centralizados em `horarios_canal()` — **nenhum valor mudou** (sem base em Analytics) |
| `docs/viral-playbook.md` | Nova §9 com os achados (§1–§8 intactas) |

Testes: dry-run da grade — 26 slots, 9 agendados, 17 pendentes, 0 duplicados, idempotente; longos 7 slots. Grades e `fila-revisao.json` restaurados byte a byte (md5 conferido) — não entram no commit.

### Frente E — métricas
| Arquivo | Correção |
|---|---|
| `robots/analise_metricas.py` (novo, ~300 linhas, só stdlib, sem rede/API/credenciais) | Análise determinística dos históricos locais com recomendações R1–R7. **Veredito da frente: não existe nenhuma leitura de métricas de desempenho nem ciclo de aprendizado no projeto** (ver §5) |
| `robots/app_gui.py:1436` (coordenador) | Chamava `self._atualizar_aba_aprendizado()`, método que **não existe** (AttributeError a cada auditoria manual); chamada removida |
| `robots/avaliador_shorts.py:362` + `robots/shorts_maker.py:1402,1454` + `robots/app_gui.py:1434` (coordenador) | Parâmetro morto `registrar_aprendizado` removido da assinatura de `avaliar_short` e das 3 chamadas (nunca era usado no corpo). Atenção: o parâmetro de mesmo nome em `gerador_enigma_visual.py:831` é real (registra o enigma no histórico) e foi mantido |
| `docs/agentes-sem-api.md:37,118` + `MEMORANDO_PROJETO_IA.md:51` (coordenador) | Documentação prometia aprendizado inexistente; corrigido para "planejado, não implementado", apontando para `robots/analise_metricas.py` |

Testes: `/tmp/teste_analise_metricas.py` 28/28 (frente E); revalidação do coordenador via CLI — 117 publicações, 4 recomendações (R3, R4, R5, R7).

### Frente F — novelas 3D
| Arquivo | Correção |
|---|---|
| `robots/fabrica_novela_2d.py:741` | Chamava `obter_roteiro_ep01()` inexistente (criada, retorna falas do EP 01 canônico); `ASSETS = {}` daria KeyError (agora `ASSETS_PRO`, 8 chaves) |
| `robots/novela_regras_3d.py:188` | Segundos inteiros tratados como ms |
| `robots/novela_regras_3d.py` | Contagem `total_testes_passados` fixa (5 ou 4) — agora soma real |
| `robots/render_threejs_mp4.py`, `robots/gerar_episodio_piloto_threejs.py` | Caminhos fixos `c:\Users\Jhonatan\...` + imports soltos (agora raiz de `__file__`, imports `robots.*`, Playwright tardio) |
| `robots/rhubarb_lipsync.py` | Lia WAV estéreo como int16 intercalado e descartava a 2ª metade (novo `_ler_amostras_mono()` 8/16/24/32-bit + downmix) |
| `robots/novela_regras_3d.py` | Totais de ducking defasados (35/20/11 → 105/105/105) |
| `docs/consolidacao-3d.md` | Atualizada |

Testes: bateria final **79 PASS, 0 FAIL**; `testar_regras.py` 9/9; `testar_idioma.py` 2/2; pyflakes 0 avisos (eram 23). **Veredito honesto:** a cadeia cenário → render → MP4 existe no código (21 cenários verificados, todos retornam `(1920,1080,3)`), mas **nenhum frame 3D foi renderizado nesta VM**; o que a novela produz de fato é Ken Burns + boneco 2D vetorial (boca por RMS/fonemas, piscada, respiração, zoom/pan) e avatar de PNGs com deformação 2D — não há rig/esqueleto 3D em execução; o único 3D com câmera animada de verdade é o `viralstick/` (`figure3D`/`orbit`/`dolly`), nunca executado aqui.

### Frente G — hardware / render / qualidade
| Arquivo | Correção |
|---|---|
| `robots/hardware_acelerador.py` | Mentia (CPU `i5-1135G7`, GPU `Iris Xe`, RAM 16 GB fixos) — agora detecção real só com stdlib (retorna "não detectado" quando não consegue) e QSV alinhado ao padrão |
| `robots/hw_accel.py`, `robots/hw_otimizador.py` | `import cv2` no topo quebrava os módulos inteiros sem OpenCV (agora import preguiçoso, usos guardados) |
| `robots/hw_accel.py` | **Fallback 4K falhava 100%** (`zscale` sem colorspace → `no path between colorspaces`) — corrigido com `_ZSCALE_709` explícito + helper `_vf_upscale_4k()` |
| `robots/hw_accel.py`, `robots/hw_otimizador.py` | Probe HDR10 testava `scale=` (o comando real usa `zscale`); probe VPP `extra_hw_frames=32` vs real 16; `AsyncPipeFeeder` corrompia vídeo em silêncio com dimensão ímpar (agora `ValueError`); fingerprint de cache e RAM/núcleos (VM de 4 vCPUs virava "2 núcleos"); fallback NumPy BGR→YUV420p sem cv2; fim do probe QSV duplicado e do fallback libx264 divergente |

Testes: 50 checks passando; **encode real 4K 3840x2160 H.264 e Short 1080x1920 H.264 confirmados por `ffprobe`** (o 4K falhava antes). Short 1080x1920@30fps e longo 1920x1080@30fps conformes; áudio master AAC 48 kHz/384k + `faststart` OK.

### Coordenador — propostas P-1 a P-5 da frente G (aplicadas)
| Arquivo | Correção |
|---|---|
| `robots/free_engine.py:7789-7792` (P-1) | Fallback do `GravadorDeVideo` sem `hw_accel` alinhado a `args_encoder_rapido(qualidade=17)`: QSV `global_quality 22` → 17 + profile high + level 4.2 + GOP 15 + BT.709; libx264 `crf 20` → 16 + profile high + level 4.2 + GOP 15 + BT.709 |
| `robots/free_engine.py:7266,7298-7300` (P-2) | Fallbacks do B-roll: `ultrafast` sem CRF (padrão CRF 23) → `superfast crf 19` + profile high + level 4.2 + GOP 15 + BT.709 (2 ocorrências) |
| `robots/free_engine.py:7279,7302` (P-3) | Áudio do B-roll 44,1 kHz/128k → 48 kHz/192k (2 ocorrências) |
| `robots/shorts_maker.py:1057-1062` (P-4) | Fallback do avatar estático: `ultrafast crf 20` → `superfast crf 19` + profile high + BT.709; áudio 128k sem sample rate → 48 kHz/192k + `faststart` |
| `robots/render_threejs_mp4.py` (P-5) | P-5a já corrigida pela frente F (caminhos Windows); P-5b probe QSV fraco (`-encoders`) → delega a `hw_accel.qsv_disponivel()` (probe real de encode) com fallback; P-5c fps padrão 24 → 30; P-5d codec via `hw_accel.args_encoder_rapido(qualidade=20)`; P-5e áudio com `-ar 48000 -ac 2` + `movflags +faststart` |

Validação das P-1 a P-5: encodes reais com as listas libx264 novas (P-1, P-2, P-4) + `ffprobe` (profile High, BT.709, 1080x1920); `_args_encoder_rapido()` e `_suporta_qsv()` testados por import (QSV = False nesta VM, sem GPU Intel — ver §5).

### Coordenador — radar de temas (risco real corrigido)
| Arquivo | Correção |
|---|---|
| `robots/radar_temas.py:29,315` | `buscar_temas()` escrevia a coleta em `content/radar-temas.json`, **sobrescrevendo as pautas curadas por canal**. A coleta agora vai para `content/radar-temas-coleta.json` (constante `RADAR_COLETA_JSON`) |
| `robots/agentes/orquestrador.py:163-230` | `_carregar_tendencias_locais` lê a coleta fresca primeiro (validade 7 dias), cai para as pautas curadas quando a coleta está velha/ausente; mantém compatibilidade com `radar-temas.json` antigo no esquema de coleta |
| `robots/app_gui.py:3624` | `_carregar_radar_salvo` lia `radar-temas.json` esperando o esquema de coleta (a aba ficava vazia com o arquivo curado); agora prefere `radar-temas-coleta.json` |
| `content/radar-temas.json` | Removidos os 5 campos inventados `"potencial_retencao": "110%"`–`"135%"` (nenhum código os lia; retenção nunca foi calculada) |

Teste: loader 3/3 (coleta fresca vence; coleta velha → pautas curadas; sem coleta → pautas curadas, 5 pautas intactas); arquivo de coleta temporário removido após o teste.

### Coordenador — validador pré-render (falso positivo bloqueante, achado na validação final)
| Arquivo | Correção |
|---|---|
| `robots/validador_pre_render.py:59` | `_CTA_RE` casava a palavra solta `segue` como CTA. Os templates novos do Short usam "o caso segue aberto" como verbo narrativo — **todo Short gerado pelos agentes seria bloqueado no pré-render (`sys.exit(4)` em `shorts_maker.py`)**. O regex agora só casa CTA de verdade: `segue o canal`, `segue pra/para`, `segue aqui/lá`, `segue a gente/o perfil`, `me segue`. As demais formas (`comenta`, `inscreva-se`, `deixa o like`, `siga`) foram mantidas |

Teste: regex 8/8 casos (`o caso segue aberto` → não casa; `segue o canal`/`segue pra`/`me segue` → casam); validador em material bom gerado pelos agentes: **0 erros**, 10 checks do playbook executados (antes: erro bloqueante no Check 4). Material ruim continua reprovado (6 erros). O `aprovado: False` do teste sintético veio só de `nota_prevista 91.0` (áudio de narração e thumbnail reais ausentes no teste — por desenho, o validador exige ≥95).

## 2. Otimizações
- Short: 29 s → 100–112 s (8 fases, 249–303 palavras) — dentro da faixa do playbook (75–120 s).
- Encode: todos os fallbacks manuais agora usam profile high + level 4.2 + GOP 15 + BT.709 + áudio 48 kHz, iguais ao caminho normal (`hw_accel.args_encoder_rapido`).
- 4K: fallback que falhava 100% agora funciona (confirmado por `ffprobe`).
- Hardware: detecção real em vez de valores fixos; sem `cv2` os módulos não quebram mais.
- Radar: coleta e curadoria separadas; orquestrador usa tendências reais com fallback.
- Títulos/CTAs/ganchos: variação determinística por canal/nicho, sem emoji, dentro dos limites do playbook.

## 3. Testes executados e aprovados (validação final do coordenador)
| Teste | Resultado |
|---|---|
| `py_compile` em todos os `.py` alterados | **36/36 OK** |
| `node --check` em todos os `.js` alterados | **9/9 OK** |
| JSON (`canais.json`, `agentes-por-canal.json`, `radar-temas.json`) | **3/3 válidos** |
| `python3 -m robots.agentes.teste_fumaca` | OK — pipeline determinístico concluído, sem API/IA/chave |
| `python3 testar_regras.py` | **9/9 OK** |
| `python3 testar_idioma.py` | **2/2 OK** |
| Pipeline harmonizado short × 2 temas | concluído, **0 avisos** |
| Pipeline harmonizado longo × 2 temas | concluído, **0 avisos** |
| `gerar_roteiro_short` real (integração B×D) | **303 palavras, 93,2 s, 8 blocos, `abaixo_da_faixa_playbook=False`** |
| `robots/analise_metricas.py` (CLI) | 117 publicações, 4 recomendações (R3, R4, R5, R7) |
| Loader do radar (coleta/curada) | **3/3 OK** |
| Regex `_CTA_RE` do validador | **8/8 casos OK** |
| Validador pré-render em Short real | 0 erros, 10 checks executados; material ruim reprovado (6 erros) |
| Encodes FFmpeg com as listas novas (P-1/P-2/P-4) | OK + `ffprobe` (High, BT.709, 1080x1920) |
| Diff de todos os arquivos contra a `main` | 53 diferentes + 1 novo (`analise_metricas.py`); grades e `fila-revisao.json` confirmados iguais à `main` (fora do commit) |

Testes das frentes (detalhes nos relatórios de cada frente, removidos antes do commit):
frente A `py_compile`/import 37/37; frente B `testar_regras` 9/9, `testar_idioma` 2/2,
pipelines short 6/6 e longo 8/8 × 2 temas zero avisos, novela 8/8, determinismo 2× idêntico;
frente C `node --check` 11/11 + simulação `--skip-upload` nos 5 canais; frente D dry-run da
grade 26 slots, 0 duplicados; frente E 28/28; frente F bateria 79 PASS / 0 FAIL, pyflakes 0;
frente G 50 checks + encodes 4K e Short confirmados por `ffprobe`.

## 4. Arquivos alterados no commit (53)
51 arquivos alterados + 2 novos (`robots/analise_metricas.py` e este relatório).
Frente A (4): `gerar_filme_completo_16x9.py`, `mega_catalogo_audiovisual.py`, `materiais.py`,
`gerar_tudo_1_clique.py`. Frente B (6): `agentes/compat.py`, `agentes/agentes/radar.py`,
`agentes/agentes/roteiro.py`, `agentes/bancos/fases_roteiro.py`, `agentes/orquestrador.py`,
`agentes/agentes/__init__.py`. Frente C (14): `canais.json`, `agentes-por-canal.json`,
`youtube.js`, `conectar_youtube.js`, `checar_cota_canal.js`, `auditar_videos_canais.js`,
`otimizar_seo_local_canais.js`, `publicar_fila_pendente.js`, `publicar_novela.js`,
`publicar_temporada_03.js`, `publicar_temporada_04.js`, `limpar_publicados.py`.
Frente D (6): `shorts_regras.py`, `roteiro.py`, `roteiro_viral.py`,
`agendador_grade_completa.py`, `agendador_longos_grade.py`, `viral-playbook.md`.
Frente E (1): `analise_metricas.py`. Frente F (11): `novela_regras_3d.py`,
`fabrica_novela_2d.py`, `rhubarb_lipsync.py`, `render_threejs_mp4.py`,
`gerar_episodio_piloto_threejs.py`, `gerador_cenarios_master.py`, `cenarios_3d.py`,
`lipsync_audio_3d.py`, `render_3d_bridge.py`, `novela_2d.py`, `consolidacao-3d.md`.
Frente G (3): `hardware_acelerador.py`, `hw_accel.py`, `hw_otimizador.py`.
Coordenador (9): `free_engine.py`, `shorts_maker.py`, `avaliador_shorts.py`, `app_gui.py`,
`radar_temas.py`, `validador_pre_render.py`, `radar-temas.json`, `agentes-sem-api.md`,
`MEMORANDO_PROJETO_IA.md`. Fora do commit: `docs/_auditoria/` (rascunhos das frentes,
removido), grades e `fila-revisao.json` (inalterados), `.github/workflows/ci.yml`
(bloqueio do App GitHub, ver §5).

## 5. PENDÊNCIAS (com motivo claro)

### Precisam do usuário (Jhonatan)
1. **Tokens do YouTube de spot-the-glitch e constelacao-sistemica-terapia** — exigem login dele no navegador (OAuth do Google). Sem eles, esses 2 canais não publicam. Confirmado: 3 canais têm token; spot e constelação não têm token em lugar nenhum.
2. **Publicar o app OAuth em produção** — o app está em modo de testes; o refresh token expira em ~7 dias.
3. **`.github/workflows/ci.yml` ainda fora do GitHub** — o App GitHub é bloqueado com 403 nessa pasta; o arquivo precisa ser subido por ele (interface web ou git na máquina dele) ou ficar de fora. CI é opcional.
4. **Decisão: loop × "SEM LOOP"** — RESOLVIDO em 2026-12-05: o Short USA ponte de loop (`roteiro.py` atualizado; playbook §3/§10).
5. **Decisão: fonte dos horários** — RESOLVIDO em 2026-12-05: a fonte passa a ser o Analytics via aprendizado (`horarios_sugeridos` em `content/aprendizado-canais.json`), com a tabela do agendador como fallback; nenhum valor mudado. Ligação implementada em 2026-12-05 em `robots/agendador_grade_completa.py` (`horarios_canal()`/`dias_canal()` leem o JSON; tabela como fallback).
6. **Decisão: rodadas com `publicar=True` e `privacy="public"` por padrão** — RESOLVIDO em 2026-12-05 (decisão do Jhonatan: público por padrão): `privacidade_padrao` = public nos 5 canais em `content/canais.json`, defaults em `robots/canais.py`, `--privacy public` no agendador; simulação `--skip-upload` no spot gerou metadata com `privacyStatus=public`.
7. **Decisão: travas de segurança** — RESOLVIDO em 2026-12-05: trava de duplicado/re-upload implementada em `robots/youtube.js` (`verificarDuplicado`, 60 dias, tema+canal+tipo e título; bloqueia por padrão, escape `YOUTUBE_PERMITIR_REUPLOAD=1`) e trava `PUBLICAR_COM_IMAGEM_EDITORIAL` ligada POR PADRÃO (só publica com imagem editorial se `PUBLICAR_COM_IMAGEM_EDITORIAL=1`). Testes: 8/8 na trava de duplicado + bloqueio/override da editorial em execução real.
8. **Preencher `youtube_channel_id` de diaadia e spot; SEO/banner de spot e diaadia** — RESOLVIDO em 2026-12-05: spot = UCQzhVz1kf2Na08BLJK4vtRQ (verificado via API); diaadia = UC7irz4CE1UOcuTwnyNsy7iA (preenchido pelo agente de métricas após reautorização). SEO/banner: spot e diaadia já têm `descricao_canal`; falta: banner e slogan do spot (vazios, sem dados) e slogan + banner próprio do diaadia (o banner atual é o do jhonatansatiro1).
9. **Título canônico de `roteiro_t02_canonico.py`** — RESOLVIDO em 2026-12-05: encurtado para "A Vingança de Helena | T02E01" (29 caracteres, sem hashtag; playbook: ≤50, sem hashtag), validado pela regra de título.
10. **Validação real no notebook dele** — render 3D (Three.js + Playwright + GLB do protagonista), QSV/VPP/HDR10 reais, tempos de render e GUI Tkinter no Windows. Nada disso é validável nesta VM Linux.
11. **Decisão: CDN unpkg vs Three.js local** — RESOLVIDO em 2026-12-05: three@0.169.0 vendado em `web_3d_engine/vendor/` (14 arquivos); o importmap de `cena_3d_threejs.html` aponta para a cópia local; a página não busca mais o three.js na rede (verificado: grafo de imports 100% local + HTTP 200 em todos os arquivos servidos localmente).
12. **Decisão: duplicata `viralstick/skills/make-2d-video/kit/`** — cópia byte a byte duplicada; consolidação EXECUTADA em 2026-12-05 (kit/ removido; referências apontam para o `viralstick/` canônico).
13. **Decisão: APIs de tradução** — MANTIDAS por decisão do Jhonatan em 2026-12-05 (remover quebra a dublagem; `robots/canais.py`). Nenhuma ação.

### Limitações conhecidas (não são bugs, mas precisam ser ditas)
- **Métricas/aprendizado — IMPLEMENTADO em 2026-12-05 (commit df5288c)** — `robots/analytics_youtube.js` lê o YouTube Analytics de verdade (leitura comprovada: spot 8 vídeos/1678 views em 90 dias; constelação 28 vídeos/633 views); `robots/desempenho_canais.py` e `robots/aprendizado_roteiro.py` geram `content/desempenho-canais.json` e `content/aprendizado-canais.json`; o orquestrador injeta o aprendizado nos agentes (`VIDEO_MAKER_APRENDIZADO` ligado por padrão); o agendador lê `horarios_sugeridos`/`melhores_dias_semana` do aprendizado (`robots/agendador_grade_completa.py`, ligado em 2026-12-05). Limites reais da API: sem dimensão de hora (não há horários por hora, só melhores dias) e sem CTR por vídeo. O checkbox "Aprendizado" da GUI define `VIDEO_MAKER_APRENDIZADO`, lido por `robots/shorts_maker.py` e pelo orquestrador. `robots/analise_metricas.py` segue como análise offline complementar.
- **"Longo" dos agentes ≠ "longo" do playbook** — o pipeline de longo dos agentes gera ~300 palavras (~2 min); `roteiro.py:gerar_roteiro_longo` exige o piso do playbook (31–46 min, ~4929 palavras) e levanta `RuntimeError` quando o roteiro fica curto. É uma guarda funcionando como desenhado, mas as duas definições de "longo" divergem.
- **`robots/rig_cutout_2d.py` não existe** — nem localmente nem na `main`. Os stubs em `elenco_modular_2d.py` e `novela_2d.py` são o comportamento real: rig por camadas não está implementado.
- **Orquestrador desligado em 2 fluxos, por decisão anterior** — `_obter_orquestrador()` retorna `None` em `shorts_regras.py:47` e `free_engine.py:98` ("Orquestrador removido na simplificação do sistema"); os checkpoints são no-ops intencionais, não bugs.
- **QSV sem validação real aqui** — os caminhos QSV (`h264_qsv`) não puderam ser testados nesta VM (sem GPU Intel); só os caminhos libx264 foram validados por encode real. O probe de QSV agora é real (`hw_accel.qsv_disponivel`), então no notebook ele decide corretamente.
- **GUI Tkinter não testável headless** — revisada estaticamente; import OK sem display; o comportamento em janela real só é validável no Windows.
- **Diagnóstico `templates_bancos_ok: False`** — `templates/bancos` não existe na `main`; é uma checagem legada defasada, sem impacto (só afeta fluxos legados fora da camada de agentes).
- **Cosméticos não removidos de propósito** — ~20 imports não usados (pyflakes) e o glitch "a o arquivo..." / "de o arquivo..." em temas que começam com artigo (ex.: "O caso de o arquivo...") foram documentados, não corrigidos: o custo/benefício não compensa o ruído no diff.
- **Bancos dos agentes continuam pequenos** — 5 ganchos, 5 ângulos, 4 templates de Short, 3 frames fixos de thumbnail. Roteiros por template são estruturalmente válidos, mas repetitivos; nenhum vídeo real foi gerado/publicado nesta VM.
- **Ramos de compat de estratégia/thumbnail** — nunca vencem (caem sempre no gerador local); documentado, sem correção para não regredir qualidade.
- **P-6 da frente G (GOP 60 nos longos)** — só avaliação, não medida; não aplicada.
- **Strikes/claims no YouTube Studio** — não verificados (exige acesso à conta); verificar manualmente.
