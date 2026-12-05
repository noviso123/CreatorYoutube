# Arquivo — caminho de render 3D Blender (não canônico)

Arquivado em **2026-12-05** durante a consolidação 3D (ver
`docs/consolidacao-3d.md`). Nada foi apagado: os arquivos foram apenas movidos
para cá.

## Decisão

O caminho canônico de render 3D do projeto é **Three.js + Playwright**
(`robots/render_threejs_mp4.py`, `robots/gerar_episodio_piloto_threejs.py`,
`robots/render_3d_bridge.py`). Motivos (evidência local, 2026-12-05):

- O piloto Three.js existe e é o único episódio 3D com pipeline completo
  (voz edge-tts → envelope de lip-sync → frames via `window.seekToFrame` →
  MP4 via FFmpeg) sem depender de software instalado além de Playwright/FFmpeg.
- `robots/render_3d_bridge.py` é usado ativamente pelo motor central
  `robots/novela_2d.py` (linha 776) e por `robots/gerador_cenarios_master.py`
  (linha 143).
- O caminho Blender exige **Blender 5.3 instalado** (caminho fixo
  `C:\Program Files\Blender Foundation\Blender 5.3\blender.exe` em
  `orquestrador_episodio_3d.py`; `blender_eevee_bridge.py` procura o
  executável no sistema). Não há Blender instalado/verificável neste ambiente
  e nenhum episódio Blender foi validado de ponta a ponta no disco.
- Os scripts Blender importam `bpy` em top-level (`render_blender_*`,
  `render_interacao_fisica_3d.py`, `render_video_3d_animado.py`) — só executam
  dentro do Blender — e `render_blender_ep01_animado.py` importa
  `importador_modelos_3d`, **ausente no disco em 2026-12-05 (HTTP 429)**.

## Arquivos arquivados

| Arquivo | Papel original |
|---|---|
| `novela_3d_blender.py` | Motor de novela 3D via Blender 5.3 EEVEE + voz neural + karaokê |
| `blender_eevee_bridge.py` | Ponte headless para o executável do Blender (localiza e dispara renders EEVEE) |
| `render_blender_teste.py` | Teste de render Blender (cena de escritório, EEVEE) |
| `render_blender_ep01_animado.py` | Executor de direção de cena do episódio 01 (dependia de `importador_modelos_3d`, recuperado durante 2026-12-05) |
| `render_interacao_fisica_3d.py` | Demonstrador de interação física (Walk/Sit/Drink) — usa `motor_acoes_humanas_3d` (canônico, mantido em `robots/`) |
| `render_video_3d_animado.py` | Renderizador do episódio piloto 3D em MP4 via Blender — usa `motor_animacao_3d_complexa` (arquivado junto) |
| `orquestrador_episodio_3d.py` | Orquestrador de episódio 3D Blender (edge-tts + Blender 5.3 + FFmpeg); referencia `render_blender_ep01_animado.py` por caminho de arquivo |
| `motor_animacao_3d_complexa.py` | Motor de animação 3D (6 ações: Walk/Talk/Sit/Shock/Gavel/Camera). **Motor NÃO escolhido**: o canônico mantido em `robots/` é `motor_acoes_humanas_3d.py` (12 ações, biblioteca maior). |

## Reativação (se o Blender voltar a ser o caminho)

1. Restaurar **todos** os arquivos deste diretório para `robots/` juntos
   (eles se referenciam entre si: `novela_3d_blender.py` importa
   `robots.blender_eevee_bridge`; `orquestrador_episodio_3d.py` referencia
   `render_blender_ep01_animado.py` por caminho; `render_video_3d_animado.py`
   importa `motor_animacao_3d_complexa`).
2. Rebaixar `robots/importador_modelos_3d.py` — **recuperado durante
   2026-12-05**; verificar se continua presente antes de reativar.
3. Instalar o Blender 5.3 no caminho esperado e validar um render de ponta a ponta
   antes de qualquer decisão de troca de caminho canônico.
4. Atualizar `docs/consolidacao-3d.md` com a nova decisão.

## Verificação em 2026-12-05

Nenhum entry point ou módulo ativo em `robots/*.py` (fora deste diretório)
importa ou referencia por caminho qualquer arquivo daqui — verificado por
`grep` antes do arquivamento. Os imports internos entre os arquivos daqui
foram preservados como estavam; eles só voltam a resolver se o conjunto
inteiro for restaurado para `robots/`.
