# Alterações do Claude — 10/11/2026 (revisão completa: geração, pastas, botões, limpeza)

> Antigravity: estes pontos foram corrigidos de propósito e testados. Os originais estão em
> `_backup_revisao_2026-11-10/`. Antes de reverter um trecho, leia o motivo na tabela.

## Estrutura de pastas (uma por vídeo, sem cópias)

```
videos/<tema>/video_longo/            output.mp4, youtube-thumbnail.jpg, youtube-metadata.json, content.json
videos/<tema>/video_longo/materiais/  fotos, ângulos extras, cartões, vozes, tempos, tomadas/ DESTE vídeo
videos/<tema>/shorts/parte_N/         shorts.mp4, shorts-capa.jpg, youtube-metadata.json
videos/<tema>/shorts/parte_N/materiais/  fotos, clipes, voz, avatar, trilhas DESTE Short
videos/<tema>/campanha.json           fila dos 4 vídeos
```
Não existem mais `0_documentario_longo/`, `N_short_parteN/`, `short_parteN.mp4` nem cópias em `content/`.

| Arquivo | Defeito encontrado (com evidência) | Correção |
|---|---|---|
| `free_engine.py` coleta de imagens | Cada cena pegava 3 fotos da MESMA lista (~50 links); a lista acabava na cena ~17-22 e o resto recebia cópia da cena 1 (Petrobras: cenas 23-27 idênticas à 0). Link quebrado era baixado de novo em toda cena. | `collect_scene_images`: fila única, 1 tentativa por link, download paralelo (4), principais primeiro, extras só com a sobra, busca extra por palavra-chave se faltar |
| `free_engine.py` pool de tomadas | `query_angles` era montado e nunca usado: a fila de fotos secava e o vídeo ganhava cartões coloridos | `reabastecer_fila_de_fotos` usa os ângulos (máx. 14 buscas) |
| `free_engine.py` memória | Todas as ~200 tomadas do vídeo montadas na RAM antes do 1º frame | `build_global_unique_media_pool` virou gerador (1 cena por vez) |
| `free_engine.py` gravação | OpenCV gravava MPEG-4 e o FFmpeg recodificava tudo no fim (5,5 min no Raízen, com `timeout=600` que derruba a geração no último passo) | `GravadorDeVideo`: frames direto para o FFmpeg em H.264; mux final com `-c:v copy` |
| `free_engine.py` áudio | 30+ entradas no `amix`: volume dividido pelas entradas ativas — narração começava ~16 dB mais baixa e subia cena a cena (medido) | `montar_trilha_de_narracao`: uma trilha de voz única; volume constante |
| `free_engine.py` fontes | `get_font` relia o .ttf do disco ~20x por frame | cache |
| `free_engine.py` narração | 1 cena por vez (3,6 min), sem limite de tempo; mp3 cortado contava como válido | 4 em paralelo, 3 tentativas com limite de 75 s, validação de duração |
| `free_engine.py` isolamento | Voz/imagem/tempos faltando eram buscados em `content/` (arquivo de OUTRO tema); mosaico lia `content/` | só a pasta do vídeo; pasta zerada no início de cada geração |
| `video.js` | 56 processos Python (1 por cena, 2 vezes) | 2 processos (`convert_all_images`, `create_all_sentence_images`) |
| `youtube.js` | Com `--dir`, metadados e recibo eram copiados para a "última pasta": publicar o Short 2 sobrescrevia os metadados do Short 3 e o marcava como publicado (visto em robert-de-niro) | só copia sem `--dir` |
| `youtube.js` | `prefixoPublicado`/`isShorts` inexistentes: erro engolido, histórico nunca gravado | variáveis definidas; aviso se falhar |
| `youtube.js` + `limpar_publicados.py` | A limpeza rodava após CADA upload e apagava todos os .mp4 do tema se 1 vídeo estivesse no histórico: "Publicar TODOS" perdia os 3 Shorts restantes | limpeza só da pasta com recibo+controle do próprio vídeo; `VIDEO_MAKER_SEM_LIMPEZA=1` durante lotes; arquivos da fila de revisão protegidos |
| `limpar_publicados.py` | Botão de limpeza só tirava publicados | `--bruta` (lixo, temporários, duplicatas antigas, gerações incompletas) e `--total` (tudo, menos histórico/config/credenciais/assets) |
| `shorts_maker.py` | `trilogia_dir` não existia: a trilogia terminava em NameError depois de gerar os 3 Shorts (app mostrava "falhou"); `R` indefinido; publicação automática lia o `content.json` do último vídeo longo | corrigidos; publica com `dir` da própria pasta; materiais organizados; sem cópias `short_parteN.mp4` nem `videos/short_*.mp4` |
| `campanha_maker.py` | 3 cópias de cada vídeo em 3 layouts; "TODOS OS 4 VÍDEOS GERADOS" sem conferir; metadados lidos de `content/`; link do longo gravado na pasta errada do Short 3 | reescrito: 1 pasta por vídeo, validação real, códigos 0/2/5/6, fila gravada antes de publicar, para na cota |
| `pasta_video.py` | `criar()` recopiava `content/` inteiro para a pasta do tema | só marca o controle; `publicado()` grava `videoId` |
| `auto_diario.py` | `timeout=3600` cortava vídeo longo + envio | 2h30, com mensagem |
| `app_gui.py` | Só 4 botões desativavam durante uma tarefa; os outros apagavam a fila/arquivos em uso e só depois avisavam "já tem tarefa"; campanha parcial virava "falhou"; título da fila "(3 vídeos)" com lista vazia; PowerShell travava a janela; rolar o log rolava a aba | `_ocupado()` no início de toda ação; todos os botões bloqueados; resultados parciais; divisor arrastável; barra e tempo no rodapé; Descartar apaga as pastas; Histórico com exclusão completa; janela de limpeza bruta/total |
| `testar_render_rapido.py` (novo) | — | teste de 1-3 min do renderizador em pasta temporária |

# Alterações do Claude — 08/11/2026 (debug completo)

> Antigravity: estes pontos foram corrigidos de propósito. Antes de substituir um destes arquivos por uma cópia
> antiga, confira esta lista (o teste `python testar_regras.py` acusa se alguma regra voltar).

| Arquivo | O que mudou |
|---|---|
| `robots/py.js` (novo) | O Node chama sempre o Python com as bibliotecas (VIDEO_MAKER_PYTHON → Python312 → python) |
| `robots/text.js`, `video.js`, `image.js`, `validator.js`, `youtube.js` | usam `require('./py.js')` no lugar de `'python'` |
| `robots/youtube.js` | título do vídeo longo específico (pergunta viral / fato com superlativo / definição); "em N missões"; rotina automática não fica presa esperando login (YOUTUBE_NAO_INTERATIVO) e login no navegador expira em 10 min |
| `robots/shorts_regras.py` | Shorts 25–45 s, título sem "Segredo Revelado", legendas 2–3 palavras inteiras, foto 9:16 em tela cheia, avatar visível, imagens seguras, histórico único |
| `robots/radar_temas.py` | descarta datas/anos/listas, temas já publicados, só-Wikipédia sem gancho, manchete em inglês; sem internet NÃO apaga o radar anterior (sai com código 2) |
| `robots/auto_diario.py` | `--formato longo|shorts|misto`; ignora radar com mais de 12 h; refiltra o radar; grava histórico sem duplicar |
| `robots/app_gui.py` | formato da rotina; "Parar" mata node+python+ffmpeg; lista do radar sem temas já publicados; aviso de radar offline |
| `robots/roteiro.py` | ordem do artigo (cronológica), perguntas nunca repetidas, gancho "Você sabe quem é…" para pessoas, categorias corrigidas |
| `robots/free_engine.py` | fallback de imagem não usa mais "corrida f1 piloto" para qualquer tema; agências bloqueadas no buscador; filtro de homônimos por palavra inteira |
| `robots/limpar_publicados.py` | não apaga pasta de vídeo ainda em revisão/agendado; histórico grava "agendado" |
| `testar_regras.py` (novo) | teste offline de todas as regras acima |

## Mais materiais (08/11, 2ª rodada) — `robots/materiais.py`

| Material | De onde vem | Onde entra |
|---|---|---|
| Fotos do próprio artigo **com legenda** | Wikipédia (media-list) + Commons (licença/autor) | Short: a foto cuja legenda combina com o trecho narrado; longo: primeiras da fila |
| Foto oficial, foto da cidade natal, logotipo | Wikidata (P18, P19→P18, P154) | Short e longo |
| Categoria certa da Commons | Wikidata P373 ("Coffee" para Café) | Short e longo |
| Fotos CC de uso comercial | Openverse (Flickr, museus), só se o título/tags tiverem o nome do tema | Short e longo |
| Fotos e clipes de domínio público | NASA (temas de ciência/espaço) | Short e longo |
| Clipes de vídeo 3 s (já em 9:16 no Short) | Wikimedia Commons + NASA | Short: 1 a cada ~4 cenas; longo: cortes B-roll |
| Cartões originais | gerados aqui: ficha (Wikidata), número animado, linha do tempo, mapa + bandeira | Short: no momento em que o assunto é falado; longo: 3ª tomada da cena |

Também: rótulo "MISSÃO 0X/07" fixo corrigido para o total real; buscas de foto do vídeo longo sem viés de F1
("podium/race" só para esporte); créditos dos materiais extras entram na descrição do YouTube.

## Qualquer tema, automático (08/11, 3ª rodada)

- Nada fica preso a um tema: removido "Câmara" fixo do roteiro; filtro de homônimos agora usa o resumo do PRÓPRIO
  tema (`definir_contexto_tema`): "pintura/Louvre" liberado para Leonardo da Vinci, barrado para Rafael Câmara.
- Ficha do Wikidata conforme o TIPO: pessoa, lugar (população, área), empresa/marca (fundação, fundadores, sede),
  clube (estádio, liga), jogo/filme/livro (lançamento, direção, desenvolvedora, autor), banda, espécie, evento.
- Cor de destaque dos cartões por tipo; gancho e título por tipo ("Você conhece Recife…", "a história da Coca-Cola…").
- Trilha automática corrigida ("ai" casava com "pai/mais/Rafael" e quase tudo virava trilha tecnológica).
- Mais âncoras de busca (banda, filme, jogo, empresa, rio, animal, planeta, batalha...).

## Engajamento e dinâmica dos Shorts (08/11, 4ª rodada) — `robots/engajamento.py`

- QUIZ na tela antes de a narração falar o número ("QUANTAS VITÓRIAS?" A/B/C, contagem 3-2-1, resposta acende).
  Resposta sempre a REAL do artigo; contexto do fato aparece com o número escondido.
- Figurinhas: "TEM QUIZ NESTE VÍDEO!"/"FICA ATÉ O FINAL!" no gancho; enquete "COMENTA: 1 = SABIA • 2 = NÃO SABIA";
  botão INSCREVA-SE genérico clicado por um cursor (vira INSCRITO).
- Efeitos sonoros sintetizados (whoosh nos cortes, pop nos cartões, tique na contagem, ding na resposta, clique).
- Transição "chicote" a cada 3 cortes, punch-in na palavra-chave, círculo + nome no rosto (pessoa), final em loop.
- Clipes: cada vídeo baixado rende 2 trechos (30% e 65%); 1 clipe a cada ~3 cenas.

## Roteiro do que está EM ALTA + série dinâmica de até 5 Shorts (13/11) — `robots/roteiro_viral.py`

Problema: os Shorts só contavam a história do tema pela Wikipédia. Os módulos novos do radar (YouTube de hoje,
Reddit, X, layout viral) e de mídia segura (prints, filtro anti-nudez, thumbnail) existiam, mas ninguém os chamava.

- **Roteiro nasce do que está em alta** (qualquer tema): manchetes da semana (Google Notícias), buscas do Google,
  vídeos de hoje no YouTube, posts do X e discussões do Reddit, cada fala com a fonte citada. A Wikipédia virou só
  o bloco "O CONTEXTO". Coleta fica em cache por tema (`content/contexto-alta/<tema>.json`, 12 h) para as partes baterem.
- **Série dinâmica**: `--trilogia` (ou `--serie`) gera até 5 partes de 85+ s. O nº de partes depende do material
  real coletado (tema com pouca repercussão rende menos partes; sem nada em alta, vira 1 Short de 60+ s). Nenhuma
  fala se repete entre as partes; no máximo 2 falas de engajamento por parte. `--contar-partes` só informa o total.
- **Primeiros 5 s**: gancho puro; a apresentação ("Eu sou o Jhonatan Satiro...") é o 2º bloco e o avatar entra junto.
  As 12 saudações "Olá, eu sou..." que ainda abriam os roteiros antigos do `shorts_maker.py` foram retiradas.
- **Thumbnail no quadro 0**: `_preparar_thumb_frame0` chamava `gerar_thumbnail_viral` com parâmetros que não existem
  (falhava sempre e caía na captura de 0,9 s). Corrigido; a capa leva manchete do capítulo, selo da parte, avatar e print.
- **Provas sociais e filtro visual ligados ao fluxo**: `midia_segura.coletar_provas_sociais` (prints do X/Reddit, cache
  por tema em `videos/<tema>/materiais_verificados`) e `filtrar_fotos_seguras` rodam antes do render. Rótulos dos
  cartões trocados de "POST OFICIAL/VERIFICADO" para "POST CITADO/PÚBLICO".
- **Gameplay do Internet Archive**: desligado por padrão. `MIDIA_GAMEPLAY_ARCHIVE=1` liga, e só entram itens com
  licença Creative Commons/domínio público (`MIDIA_GAMEPLAY_SEM_LICENCA=1` remove essa trava, por conta e risco).
- **Cenário por ato**: cada bloco do roteiro tem o seu cenário (`CENARIO_POR_ATO`), e `cine_zoom`,
  `investigativo_hud` e `gameplay_hud` agora têm tratamento visual próprio (antes só `studio_split` mudava a imagem).
  Ritmo de corte e cenários de prova social seguem `layout_viral`. Corrigido `"x" in tipo` (casava com "contexto").
- `campanha_maker.py` e os textos do `app_gui.py` acompanham a série dinâmica (a última parte leva o link do longo).
- `testar_regras.py`: itens 11 e 12 cobrem tudo acima (offline). `--sem-radar` volta ao roteiro antigo.

## Radar por tema sem temas desconexos + ângulos do tema (13/11, 2ª rodada)

- `radar_temas.buscar_tendencias_do_nicho`: as sugestões ficam SEMPRE dentro do tema pesquisado — o próprio tema e
  os assuntos dele com mais manchetes/buscas na semana ("GTA 6 lançamento", "GTA 6 trailer"). Não exige mais artigo
  na Wikipédia e não sugere nomes soltos das manchetes (origem de "Odisseia", "Capa", "São Paulo"). A nota vem da
  evidência real (nº de manchetes e de buscas sugeridas). Cada linha leva `tema_base`, `tema_wiki` e `angulo`.
- Shorts de um ângulo: notícias do ângulo primeiro, tema-mãe completa; fala, Wikipédia (contexto) e fotos usam o
  tema-mãe. Tema sem artigo na Wikipédia gera roteiro só com o que está em alta (sem frases genéricas).
- Corrigido: manchetes eram todas rejeitadas em temas de nome curto ("GTA 6"); vídeos do YouTube de outro assunto
  (ex.: live de GTA 5) não entram mais no roteiro. Vídeo longo/campanha usam o tema-mãe quando o tema é um ângulo.
- Vídeo longo (16:9) agora monta o roteiro com o que está em alta (notícias, Google, YouTube, X e Reddit) em
  `roteiro.py` (`montar_roteiro_em_alta`) usando `roteiro_viral.roteiro_longo`. A Wikipédia entra só como contexto:
  completa até 12 min quando o material em alta não basta, e é usada sozinha só se não houver nada em alta.
- Encerramento do vídeo longo: "inscreva-se no canal" (sem o nome "Jhonatan Satiro").
- Não alterado: o botão "Geral em Alta" continua como antes; a miniatura do vídeo longo segue como imagem própria
  (`youtube-thumbnail.jpg`), não o primeiro frame.

## Roteiro próprio e descrição do tema (vídeo longo)
- Opção "Gerar Vídeo Longo com MEU roteiro (.txt)": o texto do arquivo vira as falas do vídeo, na ordem, sem reescrever,
  sem cortar e sem radar/Wikipédia (`text.js` marca `roteiroProprio`; `roteiro.py` `aplicar_roteiro_proprio`).
- Campo "Descreva o tema": vai como `--descricao` (`input.js` -> `descricaoTema`). Entra no roteiro em alta logo após o
  gancho; se não houver material em alta, o roteiro é só a descrição (`roteiro_so_da_descricao`).
- Testes em `testar_regras.py` itens 14 e 15.
