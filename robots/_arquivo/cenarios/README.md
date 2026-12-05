# Arquivo — geradores de cenário não canônicos

Arquivado em **2026-12-05** durante a consolidação 3D (ver
`docs/consolidacao-3d.md`). Nada foi apagado: os arquivos foram apenas movidos
para cá.

## Decisão

O gerador canônico de cenários é **`robots/gerador_cenarios_master.py`**
(função `obter_cenario_completo`). Evidência local, 2026-12-05:

- É o **único** gerador importado por um entry point: `robots/novela_2d.py:1488`
  (`from robots.gerador_cenarios_master import obter_cenario_completo`) — o
  motor central de novela 2D.
- Ele próprio orquestra as fontes mantidas: maquetes Three.js via
  `robots/render_3d_bridge.py`, `robots/renderizador_2d_canonico.py` e
  `robots/cenarios_3d.py` (biblioteca de perspectiva — **mantida** em `robots/`
  por ser dependência do mestre e fallback de `novela_2d.py:828`).
- Nenhum dos arquivos abaixo é importado por qualquer módulo ativo.

## Arquivos arquivados

| Arquivo | Papel original | Motivo do arquivamento |
|---|---|---|
| `gerador_500_cenarios_blender.py` | Lote de 500 cenários 3D para Blender 5.3 (`import bpy`) | Depende do caminho Blender (não canônico) e de `bpy`; sem importadores |
| `mega_fabrica_cenarios_500.py` | Fábrica procedural de 500+ cenários 2D (PIL/cv2, multithread) | Gerador paralelo sem importadores; o catálogo do mestre (21 cenários + cache em `saida/cenarios_completos_hd/`) é o usado |
| `gerador_cenarios_cinema_pro.py` | Cenários hiper-detalhados com CLAHE e gradação teal & orange | Gerador paralelo sem importadores; o mestre já aplica vinheta de cinema (`_aplicar_vinheta_cinema`) |
| `cenarios_completos_2d.py` | Cenários 2D completos estilo cartoon 2.5D (quarto, sala, elevador, carro, bar) | Sem nenhum importador — citado apenas na docstring do mestre (docstring corrigida no arquivamento) |

## O que NÃO foi arquivado (e por quê)

- `robots/gerador_cenarios_master.py` — canônico (ver acima).
- `robots/cenarios_3d.py` — **biblioteca**, não gerador concorrente: é chamada
  pelo mestre (etapa 3 de `_renderizar_cenario_nativo`) e por `novela_2d.py`
  como fallback. Arquivá-la degradaria silenciosamente os dois.
- `robots/renderizador_2d_canonico.py` — biblioteca de cenários 2D usada pelo
  mestre (etapa 2) e por `novela_2d.py`.

## Reativação

Restaurar o arquivo para `robots/` e registrar o motivo em
`docs/consolidacao-3d.md`. Se um gerador arquivado voltar a ser usado, ele
deve ser chamado **através** de `gerador_cenarios_master.py` (nova etapa em
`_renderizar_cenario_nativo`), não como entry point paralelo.

## Verificação em 2026-12-05

Nenhum módulo ativo importa qualquer arquivo daqui — verificado por `grep`
antes do arquivamento (única ocorrência restante era a docstring do mestre,
corrigida).
