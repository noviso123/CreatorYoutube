# Consolidação 3D — decisões de caminho único

Data: **2026-12-05**. Base de evidência: estado do disco em 2026-12-05
(`robots/` com 88 arquivos) e o inventário de validação em
`_validacao-inventario-erros.md` (2026-12-05, ~13:07 UTC). Regra aplicada:
**nada apagado** — o caminho não escolhido foi movido para `robots/_arquivo/`
com README explicando a decisão.

> Nota sobre o alvo móvel: durante 2026-12-05 outro worker retentava
> downloads com HTTP 429. Quatro arquivos antes ausentes já estavam de volta
> no disco nesta data (`robots/canais.py`, `robots/hw_accel.py`,
> `robots/hud_impacto.py`, `robots/hardware_acelerador.py`). As decisões
> abaixo valem para o estado do disco verificado nesta data; recontar antes de
> reverter qualquer uma delas.

## 1. Caminho de render 3D — decisão: Three.js + Playwright (canônico)

### Escolhido (mantido em `robots/`)

| Arquivo | Papel |
|---|---|
| `render_threejs_mp4.py` | Exportador Three.js → MP4 (Playwright headless + FFmpeg; `window.seekToFrame` determinístico; QSV com fallback libx264) |
| `gerar_episodio_piloto_threejs.py` | Gerador do episódio piloto 3D completo (edge-tts → lip-sync → MP4 → validação) |
| `render_3d_bridge.py` | Ponte Node.js/Three.js para imagens 3D estáticas (`viralstick/renderizar_cena_3d.mjs`) |

### Justificativa (evidência local)

1. **Único caminho com episódio piloto completo no disco.** O piloto
   Three.js encadeia voz, lip-sync, frames e MP4 sem depender de software
   instalado além de Playwright/FFmpeg (`requirements.txt` já lista
   `playwright`).
2. **Único caminho usado pelo motor central.** `render_3d_bridge.py` é
   importado por `robots/novela_2d.py:776` (função `make_bg`, com fallback
   guardado) e por `robots/gerador_cenarios_master.py:143` — ou seja, o
   pipeline 2D vigente já depende de Three.js para fundos 3D.
3. **O caminho Blender não é executável no estado atual.** Exige Blender 5.3
   instalado (caminho fixo `C:\Program Files\Blender Foundation\Blender
   5.3\blender.exe` em `orquestrador_episodio_3d.py`; `blender_eevee_bridge.py`
   procura o executável no sistema). Não há Blender instalado/verificável
   neste ambiente, e nenhum episódio Blender foi validado de ponta a ponta.
4. **Dependência do caminho Blender resolvida em parte.** Os scripts Blender
   importam `bpy` em top-level (só existem dentro do Blender);
   `render_blender_ep01_animado.py` importava `importador_modelos_3d`, que
   estava ausente por HTTP 429 no início do dia e **foi recuperado durante
   2026-12-05** — o bloqueador restante do caminho Blender é a ausência de
   Blender 5.3 instalado.
5. **A página do motor 3D existe.** `web_3d_engine/cena_3d_threejs.html`
   (alvo de `render_threejs_mp4.py`) está presente no disco.

### Arquivado — `robots/_arquivo/render-3d-blender/` (8 arquivos)

`novela_3d_blender.py`, `blender_eevee_bridge.py`, `render_blender_teste.py`,
`render_blender_ep01_animado.py`, `render_interacao_fisica_3d.py`,
`render_video_3d_animado.py`, `orquestrador_episodio_3d.py`,
`motor_animacao_3d_complexa.py`. Detalhes no README do diretório.

### Pendências do caminho escolhido

- `gerar_episodio_piloto_threejs.py:21` importa `validador_animacao_3d`
  **ainda ausente no disco em 2026-12-05 (HTTP 429)** — o piloto falha no
  import até o arquivo ser rebaixado. O caminho Three.js continua canônico,
  mas o piloto só volta a executar após a retentativa.
  **Atualização (auditoria frente F, 2026-12-05, ~16:10 UTC):**
  `validador_animacao_3d.py` **está presente** no disco e importa sem erro;
  o piloto também importa sem erro após a correção dos caminhos fixos de
  Windows (ver abaixo). A pendência de rebaixamento está resolvida; falta
  apenas a validação de ponta a ponta (Playwright/Chromium + modelo GLB),
  que não roda nesta VM.
- `importador_modelos_3d.py` (dependência do caminho Blender) **foi
  recuperado** durante 2026-12-05 — não é mais um bloqueador do lado Blender;
  o bloqueador restante do caminho Blender continua sendo a ausência de
  Blender 5.3 instalado e o `bpy` em top-level.
- **Caminhos fixos de Windows corrigidos (auditoria frente F, 2026-12-05):**
  `render_threejs_mp4.py` e `gerar_episodio_piloto_threejs.py` usavam
  `BASE_DIR = r"c:\Users\Jhonatan\Documents\Creator Youtube"` e imports
  soltos (`from lipsync_audio_3d import ...`), que falhavam com
  `ModuleNotFoundError` fora daquela pasta/máquina. Ambos agora calculam a
  raiz a partir de `__file__` e importam via pacote `robots.*` (com fallback
  para execução solta). Verificado: os dois módulos importam sem erro.
- `novela_regras_3d.py` **não** é um renderizador e **não** foi arquivado: é o
  motor de regras/estilo 3D importado por `app_gui.py`, `roteiro_viral.py`,
  `gerar_tudo_1_clique.py`, `orquestrador_agentes.py` e `testar_regras.py`.
- `gerar_video_3d_ultra_realista.py` e
  `gerar_catalogo_completo_3d_realista.py` ficaram **fora desta consolidação**:
  não são motores de render — compõem vídeos a partir de um catálogo de PNGs
  pré-renderizados (`assets/catalogo_3d_realista/`). Não foram movidos nem
  avaliados como caminho de render. Atualização (05/12/2026):
  `gerar_catalogo_completo_3d_realista.py` gerava as imagens via API da
  Cloudflare (FLUX) com uma credencial embutida no código — a integração
  foi REMOVIDA por completo (decisão: sem API e sem IA); o arquivo mantém
  apenas os dados do catálogo como referência.

## 2. Catálogo de cenários — decisão: `gerador_cenarios_master.py` (canônico)

### Escolhido

`robots/gerador_cenarios_master.py` — função `obter_cenario_completo`,
catálogo de 21 cenários, cache em `saida/cenarios_completos_hd/`.

### Justificativa

- **Único gerador importado por um entry point**: `robots/novela_2d.py:1488`
  (`from robots.gerador_cenarios_master import obter_cenario_completo`).
- Orquestra as fontes mantidas (Three.js via `render_3d_bridge.py`,
  `renderizador_2d_canonico.py`, `cenarios_3d.py`) com cache e fallback
  seguro — os demais geradores são entry points paralelos sem importadores.

### Arquivado — `robots/_arquivo/cenarios/` (4 arquivos)

`gerador_500_cenarios_blender.py` (Blender/`bpy`),
`mega_fabrica_cenarios_500.py`, `gerador_cenarios_cinema_pro.py`,
`cenarios_completos_2d.py` (sem nenhum importador). Detalhes no README do
diretório.

### Mantidos como bibliotecas (não são geradores concorrentes)

- `robots/cenarios_3d.py` — dependência do mestre (etapa 3 de
  `_renderizar_cenario_nativo`) e fallback de `novela_2d.py:828`.
- `robots/renderizador_2d_canonico.py` — biblioteca usada pelo mestre
  (etapa 2) e por `novela_2d.py`.

## 3. Motor de ações 3D — decisão: `motor_acoes_humanas_3d.py` (canônico)

### Escolhido

`robots/motor_acoes_humanas_3d.py` — biblioteca de **12 ações**
(Walk, Run, Sit/Stand, Eat/Drink, Swim, Talk/Negotiate, Shock/Stumble, Sign
Document, Open Door/Grab, Confrontation/Point, Whisper/Secret,
Victory/Triumph) com rig anatômico e interação com props.

### Arquivado

`robots/_arquivo/render-3d-blender/motor_animacao_3d_complexa.py` — 6 ações
(Walk, Talk, Sit, Shock, Gavel, Camera). Biblioteca menor e sobreposta;
nenhum ganho exclusivo sobre o motor escolhido.

### Ressalva

Ambos os motores são Blender/`bpy`. Após o arquivamento de
`render_interacao_fisica_3d.py` (seu único importador), o motor canônico
mantido **não tem chamador ativo** — ele fica como biblioteca de referência
para uma eventual reativação do caminho Blender. O caminho Three.js canônico
não tem motor de ações equivalente no disco: a animação 3D atual é feita por
`seekToFrame`/rig dentro de `web_3d_engine/cena_3d_threejs.html`.

## 4. Motor de novela 2D — decisão: NÃO arquivar `fabrica_novela_2d.py`

A aparente duplicata (`fabrica_novela_2d.py` vs `novela_2d.py`) **não é
redundância**:

- `novela_2d.py` (1.983 linhas, motor central — usado por `app_gui.py` e
  `fabrica_series_auto.py`) importa **14 nomes** de `fabrica_novela_2d` em
  top-level sem guarda (`novela_2d.py:62-76`: `HIGHLIGHT_KEYWORDS`,
  `VOZES_ELENCO`, `_aplicar_atmosfera`, `_blend_roi`, `_criar_card_tela`,
  `_criar_overlay_hud`, `_criar_overlay_legenda`,
  `_estruturar_legenda_karaoke`, `_desenhar_onda_vocal`, `_paginar_legenda`,
  `_recorte_camera_25d`, `_strip_accents_upper`, `montar_timeline_audio`,
  `sintetizar_todo_audio`).
- Ou seja: `fabrica_novela_2d.py` é a **biblioteca de helpers/áudio/overlays**
  do motor central, e `novela_2d.py` é o **orquestrador** que a consome.
  Arquivar a fábrica quebraria o import do motor central.
- `fabrica_novela_2d.py` também tem entry point próprio
  (`produzir_episodio_completo`, linha 697), mas isso é uso secundário, não
  duplicação do motor.

**Ação tomada: nenhuma.** A separação fábrica/orquestrador fica como está; uma
futura fusão exigiria mover os 14 símbolos para dentro de `novela_2d.py` (ou
para um módulo novo) com testes — fora do escopo desta consolidação.

## 5. Verificação pós-arquivamento (2026-12-05)

- `grep` por todos os 12 nomes arquivados em `robots/*.py` e `*.py` na raiz:
  **nenhum importador ativo** fora de `robots/_arquivo/`. Única ocorrência
  restante era a docstring de `gerador_cenarios_master.py:8`, corrigida para
  apontar o arquivamento.
- `python3 -m py_compile` nos arquivos movidos e nos canônicos mantidos: OK
  (detalhes no relatório `_implementacao-consolidacao-viral.md`).
- `python3 testar_regras.py`: **9/9 OK** e `python3 testar_idioma.py`: **2/2
  OK** (em 2026-12-05, após o rebaixamento de `mega_catalogo_audiovisual.py`
  e `idioma_textos.py` pelo worker de retentativa; no início do dia estavam
  8/9 e 1/2).
- `robots/hw_otimizador.py` (import sem guarda em `novela_2d.py:57`) **foi
  recuperado** durante 2026-12-05 — mais um import do motor central
  resolvido.
- Nenhum import foi ajustado nos arquivos ativos: não foi necessário, porque
  nada ativo importava os arquivados. Os imports internos entre arquivos
  arquivados foram preservados como estavam; a reativação exige restaurar o
  conjunto inteiro para `robots/` (ver READMEs dos diretórios de arquivo).
