# robots/_arquivo/ — código arquivado (não apagar sem ler)

Arquivos movidos para cá na limpeza de 2026-12-05 (ver
`docs/limpeza-2026-12-05.md`). Nada aqui é importado por nenhum módulo ativo:
cada arquivo foi verificado por grep de imports antes da movimentação.

- **Stubs nunca executados** (`aprendizado_roteiro.py`,
  `desempenho_canais.py`, `auto_diario.py`): funções com dados fixos
  (métricas zeradas, timestamp fixo, retorno `"sucesso"` sem executar nada),
  sem importador e sem saída gerada em `content/`.
- **Pontes/helpers sem importador** (`audio_sfx_procedural.py`,
  `bezier_draw.py`, `svg_renderer.py`): o SFX procedural já existe em
  `engajamento.py`/`free_engine.py`; o render vetorial canônico é
  `vetor_engine.py`/`renderizador_2d_canonico.py`.
- **Duplicados** (`corpo_inteiro_2d.py`, `roteiros_temporada_02_completa.py`):
  cobertos por `rig_personagens_2d.py`/`personagens_2d_pro.py` e por
  `roteiros_temporadas_1_2.py` (este último importado por `novela_2d.py`).
- **Experimentos one-off** (`lab_7_versoes_stargate.py`,
  `gerar_temporada_completa_10_eps.py`, `gerar_video_3d_ultra_realista.py`):
  geradores de um único lote/vídeo; os dois últimos apontam para
  `assets/catalogo_3d_realista`, que não existe no disco.
- **`render-3d-blender/`**: scripts Blender (`bpy`) — `importador_modelos_3d.py`,
  `motor_acoes_humanas_3d.py`, `render_3_cenarios_3d.py` — junto aos demais
  arquivos Blender já arquivados ali. O caminho 3D canônico atual é
  Three.js + Playwright (`render_threejs_mp4.py`).

Para reativar um arquivo, mova-o de volta para `robots/` e confira os
imports com `grep -rn <nome> robots/ testar_*.py`.
