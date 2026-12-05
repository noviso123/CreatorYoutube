# Playbook Viral — CreatorYoutube

Data: **2026-12-05**. Este documento consolida as regras de viralização que
já existem no código — não inventa nenhuma regra nova. Cada seção cita o
arquivo e a função/linha onde a regra vive, para que o playbook possa ser
auditado contra o código.

Fontes: `robots/roteiro_viral.py`, `robots/shorts_regras.py`,
`robots/novela_regras_3d.py`, `robots/otimizar_seo_local_canais.js`,
`robots/shorts_maker.py`, `robots/free_engine.py`.

## 1. Gancho nos 3 segundos

- **O gancho é a primeira frase do roteiro, sem saudação.** Os primeiros 5
  segundos são "puros": pergunta direta ou afirmação de impacto, sem
  "olá/bem-vindos" (`robots/shorts_regras.py:451-470`, função
  `roteiro_short`).
- **Meta de velocidade:** o gancho deve fechar abaixo de **2,6 s**
  ("Hook 3s = 25/25", `robots/shorts_regras.py:1361`). A prosódia ajuda:
  bloco 0 (gancho de dissonância cognitiva) roda com ataque mais ágil (+6%)
  e energia elevada (`robots/shorts_regras.py:1339-1362`).
- **Formato preferido no drama/novela: antítese provocativa em 2ª pessoa.**
  Ex.: "Para subir, primeiro precisa descer" (`robots/roteiro_viral.py`,
  `gerar_roteiro_novela_3d`; `robots/novela_regras_3d.py:454`,
  `gerar_gancho_antitese_dramatica`). Regra validável: primeira frase é o
  gancho direto (R1) e traz gatilho de 2ª pessoa ou imperativo ("você",
  "imagine", "pense", "olhe", "veja", "descubra") — R2 em
  `robots/novela_regras_3d.py:120-132`, `validar_regras_roteiro`.
- **Gancho visual junto:** no gancho (0–2,5 s) a cena 0 já abre com o melhor
  clipe real alinhado à fala, e a thumbnail curada é injetada nos frames 0, 1
  e 2 (`robots/shorts_regras.py:2247`; `robots/free_engine.py`,
  `injetar_thumbnail_nos_3_primeiros_frames`; `robots/shorts_maker.py:1306`,
  `thumbnail_frame0`).

## 2. Retenção — ritmo e curva emocional

- **Troca de foto/enquadramento a cada 2,2–3,0 s** no Shorts
  (`robots/shorts_regras.py:3`, docstring). No drama 3D, cortes a cada
  **1,0–1,8 s** — cerca de 50 a 60 enquadramentos por minuto
  (`robots/novela_regras_3d.py`, `REGRAS_ESTILO_3D`, regra 6, "câmera
  inquieta").
- **Curva emocional por bloco:** gancho → mistério/confissão → revelação →
  debate → ponte de loop. Cada bloco tem prosódia própria (ex.: gancho +3 Hz
  no dossiê gamer, segredos −2 Hz) e o último bloco é a ponte de loop
  (`robots/shorts_regras.py:1339-1365`).
- **Gesto antecipa a palavra:** o gesto dura 5–6 quadros (~160–200 ms a
  30 fps) e deve concluir de 1 a 2 quadros **antes** da palavra climática ser
  dita; nunca pode terminar depois dela (`REGRAS_ESTILO_3D`, regra 5).
- **Legendas:** 2–3 palavras inteiras por vez, sincronizadas com a voz, com a
  palavra-chave colorida (`robots/shorts_regras.py:5`). Foto em tela cheia
  9:16 com recorte centrado no rosto/assunto + Ken Burns suave (item 6).
- **Avatar:** maior, fora da área coberta pelos botões do YouTube, boca mais
  aberta (item 7).
- **Duração (regra dura):** Shorts sempre **75–120 s** (85–120 s em série
  contínua; texto manual nunca é reescrito); longos sempre **1860–2760 s**
  (31–46 min; meta 1920 s) — `robots/shorts_regras.py:4`,
  `robots/shorts_maker.py:438,444-445`, `robots/free_engine.py:70-71`.
- **Dados concretos viram objetos:** todo número ou dado concreto aparece
  como objeto tridimensional na cena (placar, contrato, contador digital,
  moeda gigante) — `REGRAS_ESTILO_3D`, regra 3. Rosto: expressão rápida,
  sincronizada por piscada, com troca no frame do piscar (regra 4).

## 3. Loop — o vídeo recomeça sem o espectador perceber

- O **último bloco é uma ponte de loop infinito**: tom suspenso ascendente e
  aceleração leve (+3%) para emendar no Bloco 1
  (`robots/shorts_regras.py:1355`). Na síntese de voz, o último bloco usa
  vírgula em vez de ponto final para manter a voz suspensa
  (`robots/shorts_regras.py:1592`).
- Na prática: o Short termina numa frase inacabada/pergunta que o gancho
  inicial responde — quem assiste em loop não percebe o corte.

## 4. CTA — uma palavra só, só no final

- **CTA de palavra única no final** ("Comenta X"), sem nenhuma interrupção
  de "se inscreve" no meio do vídeo (`robots/roteiro_viral.py`,
  `gerar_roteiro_novela_3d`; `robots/novela_regras_3d.py:576`,
  `gerar_cta_palavra_unica`).
- Palavras-âncora por tema (exemplos do código): `MÃE`, `HERANÇA`, `SEGREDO`,
  `ACORDO`; padrão: `SIM`.
- Nos Shorts informativos, o CTA é escolhido por semente do tema entre 4
  variantes (`robots/shorts_regras.py:411-418`, `CTAS`) — sempre no bloco
  final, do tipo "Você já sabia disso? Comenta aqui e segue o canal pra
  mais."

## 5. Títulos e thumbnails

- **Título do Short: até 50 caracteres, sem hashtags, 1 palavra em caixa
  alta** (`robots/novela_regras_3d.py:550`,
  `formatar_titulo_viral_shorts_50chars`). A palavra de destaque é a palavra
  mais forte do título (≥ 4 letras).
- **Título específico, tirado do fato principal** — nunca repetir o mesmo
  molde (`robots/shorts_regras.py:8`). No drama: formato de
  curiosidade/revelação final (`gerar_titulo_curiosidade_revelacao_final`,
  `robots/novela_regras_3d.py:654`).
- **Thumbnail:** curadoria inteligente + injeção nos 3 primeiros frames
  (ver §1). A thumbnail do Short falante é gerada **antes** da renderização
  e embutida no 1º frame (`robots/shorts_maker.py:1306-1350`,
  `thumbnail_frame0`).

## 6. SEO — descrição, tags e idioma

- **Tags:** base do canal (`seo_padrao_videos.tags_fixas_sempre` e
  `tags_base_shorts` em `content/canais.json`) + tags do tema, sanitizadas:
  cada tag ≤ 60 caracteres, no máximo 28 tags, teto de ~460 caracteres
  (`robots/otimizar_seo_local_canais.js`, `sanitizarTags`).
- **Idioma:** `defaultLanguage` e `defaultAudioLanguage` sempre alinhados ao
  idioma do canal (`robots/otimizar_seo_local_canais.js`).
- **Localização:** o vídeo carrega a localização geográfica oficial do país
  do canal (`recordingDetails`, latitude/longitude de `content/canais.json`).
- **Hashtags na descrição:** `#Shorts` + tag do tema + `#ShortsBrasil` +
  `#VocêSabia` / `#Curiosidades` / `#FatosCuriosos` (PT) e equivalentes no
  idioma do vídeo fora do PT (`robots/shorts_regras.py:875-900`).
- **Fonte citada:** descrição traz fonte (ex.: Wikipédia CC BY-SA) e créditos
  de imagem (`robots/shorts_regras.py:870-875`).
- **Imagens seguras:** Wikimedia primeiro; agências, sites oficiais e redes
  sociais bloqueados como fonte (`robots/shorts_regras.py:9`).

## 7. Cadência e anti-repetição

- **Histórico único, nunca repetir tema:** o histórico lê os 2 formatos
  antigos e aplica **bloqueio de 60 dias** por tema
  (`robots/shorts_regras.py:7,69`, seção "HISTÓRICO ÚNICO").
- **Zero repetição de clipe:** cada clipe de B-roll toca **no máximo 1 vez**
  por Short (`robots/shorts_regras.py:2364`); no máximo 1 prova social
  (print X/Reddit) por Short (`robots/shorts_regras.py:2377-2378`).
- **Roteiro manual é sagrado:** texto manual nunca é reescrito
  (`robots/shorts_regras.py:4`; regra R05 do memorando).
- **Séries contínuas:** episódios encadeados (`Ep. 1 → Ep. 2 → ...`) com
  persistência em `content/series_continuidade/` e elenco multi-voz mantendo
  `pt-BR-AntonioNeural` como voz padrão (item 20 do memorando).

## 8. Checks mínimos para o validador pré-render — IMPLEMENTADO (2026-12-05)

> ✅ **Implementado em 5 de dezembro de 2026:** `robots/validador_pre_render.py`
> (baixado da `main`, onde já existia) ganhou a função `_checks_playbook_minimos`,
> chamada dentro de `validar_material_pre_render` (seção 2.5, antes da auditoria
> de nota) e com o resultado detalhado em `checks_playbook` no retorno. Erros
> reprovam o render (`shorts_maker.py` dá `sys.exit(4)`); avisos não reprovam.
> A pontuação de duração da seção 3 também foi alinhada às faixas abaixo
> (o formato enigma mantém o ideal antigo de 16–24s). Validação:
> `/tmp/teste_validador.py` — material bom aprovado (nota 100), material ruim
> reprovado com os erros esperados, tema repetido bloqueado no check 6.

| # | Check (reprovar ou avisar antes do render) | Fonte da regra |
|---|---|---|
| 1 | Gancho presente: 1ª frase é pergunta/afirmação de impacto, sem saudação; gancho fecha em ≤ 2,6 s | `shorts_regras.py:451-470,1361` |
| 2 | Roteiro passa em `validar_regras_roteiro` (R1 gancho, R2 2ª pessoa, R3 ação visual por frase) | `novela_regras_3d.py:120` |
| 3 | Título formatado por `formatar_titulo_viral_shorts_50chars`: ≤ 50 chars, sem hashtag, 1 palavra em caixa alta | `novela_regras_3d.py:550` |
| 4 | CTA final é de palavra única (`gerar_cta_palavra_unica`) e não há CTA no meio do roteiro | `novela_regras_3d.py:576` |
| 5 | Duração dentro da faixa: Shorts 75–120 s (85–120 s em série); longo 1860–2760 s | `shorts_maker.py:438`, `free_engine.py:70-71` |
| 6 | Tema não repetido nos últimos 60 dias (histórico único) | `shorts_regras.py:69` |
| 7 | `thumbnail_frame0` presente (thumbnail gerada antes do render) | `shorts_maker.py:1306` |
| 8 | Nenhum clipe/B-roll repetido no mesmo vídeo; no máximo 1 print estratégico | `shorts_regras.py:2364,2377` |
| 9 | Tags dentro do teto (≤ 28 tags, ≤ 60 chars cada, ≤ ~460 chars totais) e idioma alinhado | `otimizar_seo_local_canais.js` |
| 10 | Último bloco é ponte de loop (frase suspensa, sem ponto final) | `shorts_regras.py:1355,1592` |

Implementado em `robots/validador_pre_render.py` (`_checks_playbook_minimos`),
na assinatura já usada por `shorts_maker.py`
(`validar_material_pre_render(termo, blocos, pasta_trabalho, midias,
auto_corrigir=True)` → `{"aprovado", "correcoes", "avisos", "checks_playbook"}`).
Decisões de implementação (2026-12-05): gancho >2,6s e duração fora da faixa
são avisos (a regra de 2,6s é inviável com temas longos e a faixa de duração
conflitava com o ideal antigo de 16–24s do formato enigma); saudação no
gancho, R2/R3, CTA no meio, tema repetido, thumbnail ausente, clipe repetido
e >1 print são erros; título, tags, B-roll duplicado e ponte de loop têm
auto-correção quando `auto_corrigir=True`.

## 9. Auditoria frente D — 2026-12-05 (crescimento, viralização, calendário)

Medido com código real, não com o que o prompt promete:

- **Duração (bug aberto, causa fora desta frente):** `gerar_roteiro_short`
  (`robots/roteiro.py`) pede 8–10 blocos / 199–318 palavras, mas o agente
  determinístico devolve 4 blocos fixos (~68–76 palavras, ~21–23 s) porque o
  gerador por perfil ignora o texto do prompt
  (`robots/agentes/compat.py`, `_gerar_roteiro_short`). O motor autônomo
  local também devolve só 5 blocos (~65 palavras, ~20 s). Só
  `roteiro_short` (`robots/shorts_regras.py`, com fatos-fonte) cumpre a
  faixa: 249–259 palavras, ~77–80 s medidos. `gerar_roteiro_short` agora
  expõe `palavras_totais`, `duracao_estimada_s` e `abaixo_da_faixa_playbook`
  e imprime aviso alto; não virou erro para não parar toda a produção de
  Shorts — a correção de fundo é expandir os bancos de agentes (outra frente).
  O longo já falha alto no mesmo caso (`gerar_roteiro_longo`: 135 palavras
  vs mínimo ~4929, `RuntimeError`).
- **Título de Short ≤ 50 (corrigido):** `titulo_short` aceitava até 75 e o
  molde genérico "O que é X? Explicado em menos de 1 minuto" estourava o
  limite em 5 de 8 temas testados; agora prefere candidatos ≤ 50 e corta na
  fronteira de frase/palavra, sem emoji. `_montar_seo_final` (Short) e a
  publicação da grade também cortam em 50 e não acrescentam mais `#shorts`
  ao título. Títulos longos seguem ≤ 100.
- **Variação (corrigido):** ganchos de `roteiro_short` eram 1 molde por
  categoria (8/8 temas iguais); agora são 4–5 moldes por categoria, por
  semente (8/8 distintos nos testes). `CTAS` foi de 4 para 10 variantes
  (sempre no bloco final). `gerar_roteiro_viral` tinha 1 gancho e 1 título
  para todos os temas, com "de o ..." e "SEGREDO de SEGREDO"; agora tem 4
  moldes de cada, por semente, e o CTA usa 17 palavras-âncora (antes 4).
- **Loop vs "SEM LOOP" (RESOLVIDO em 2026-12-05, decisão do Jhonatan):** o Short
  USA ponte de loop — `roteiro.py` (:108, :124, :693) atualizado para "COM PONTE
  DE LOOP" e o final do roteiro termina suspenso (vírgula), conforme §3/§10.
- **Horários (DECISÃO 2026-12-05, LIGADO em 2026-12-05):** a fonte dos horários
  é o Analytics via aprendizado — `robots/aprendizado_roteiro.py` gera
  `horarios_sugeridos` por canal em `content/aprendizado-canais.json` (a partir
  do campo `horarios` de `content/canais.json`, formato string `"09:00,18:00"`)
  e o agendador (`robots/agendador_grade_completa.py`, `horarios_canal()`) lê o
  aprendizado quando houver, com a tabela fixa abaixo como fallback. Nenhum valor
  da tabela foi mudado. A tabela é fixa e diferenciada por nicho/ritmo; os dias
  também vêm do aprendizado (`melhores_dias_semana`, dado real do Analytics).
- **Grade (bug corrigido):** reconstruir a grade com outro `--inicio`
  duplicava temas e derrubava o slot pré-agendado 2026-11-27T18:15 (código
  morto). A grade agora preserva o intervalo gravado e os pré-agendados
  fora da tabela entram como slots. Dry-run testado: 26 slots, 9 agendados,
  17 pendentes, 0 temas duplicados; longos: 7 slots, 1 agendado, 6 pendentes.
