# Agentes determinísticos locais — sem API nem IA

> **Estado:** arquitetura em vigor desde 5 de dezembro de 2026. A
> migração do código foi concluída pelo worker de código: a camada de
> acesso remoto foi removida e os bancos locais foram criados em
> `robots/agentes/bancos/`. Este documento descreve o código como ele
> está no disco.

## 1. Regra dura

Os agentes e o orquestrador fazem tudo de forma determinística, em
Python puro. Cada saída vem de **regras, templates e bancos locais** —
nunca de uma chamada a um serviço de LLM, nunca de uma chave de API de
IA, nunca de uma URL de API de IA. Não existe nenhuma variável de
ambiente de IA (ver `.env.example`, mantido vazio de propósito como
documentação explícita de "zero variáveis").

O que continua existindo e **não** é IA: a API do YouTube (upload e
branding via `robots/youtube.js`), os feeds públicos de tendências
(RSS do Google News, Google Trends, X, Reddit, YouTube em alta),
Edge-TTS, FFmpeg/OpenCV e Wikimedia/Commons.

## 2. Nota histórica

As chamadas a serviços de LLM foram removidas por decisão do usuário
em 5 de dezembro de 2026.

## 3. Os 8 agentes

Registro em `robots/agentes/agentes/__init__.py` (`REGISTRO_AGENTES`,
`listar_agentes()`). Todos herdam `AgenteBase`
(`robots/agentes/agentes/base.py`) e implementam
`executar(entrada) -> dict`, devolvendo ao menos `status`.

| Agente | Módulo | Papel | Saída | Como gera, sem IA |
|---|---|---|---|---|
| radar | `agentes/radar.py` | Radar Multi-Rede: temas em alta aderentes ao canal | Lista de temas com gancho, ângulo e fonte | Combina as tendências recebidas na entrada com regras fixas de gancho e ângulo do banco de ganchos (rotação por índice); valida a própria saída e, sem tema nem tendências, usa o tema padrão e registra `recuperado: true`. As tendências chegam de feeds públicos (`robots/radar_temas.py`: Google Trends, X, YouTube em alta, Reddit, Google News RSS), filtradas pela aderência ao nicho do canal (`PAISES_PERFIL` em `robots/roteiro.py`). O aprendizado por canal é planejado, não implementado: não existe `content/aprendizado-canais.json` nem bônus/penalidade no código; a análise real hoje é offline em `robots/analise_metricas.py` |
| roteiro | `agentes/roteiro.py` | Roteiro e continuidade + metadados SEO + termos visuais | Blocos/cenas por fase | Templates por tipo em `bancos/fases_roteiro.py`: short em 4 fases (gancho, desenvolvimento, virada, CTA) e longo em 6 atos (abertura, contexto, evidência, virada, desfecho, CTA); texto montado a partir do tema + banco de ganchos + regras de duração (`WPS_CALIBRADO_POR_IDIOMA` em `robots/roteiro.py`); geradores determinísticos já existentes: `robots/motor_autonomo_roteiro.py` (`gerar_roteiro_short_autonomo`, `gerar_roteiro_longo_autonomo`) e `robots/roteiro_viral.py` (`gerar_roteiro_viral`, `gerar_roteiro_novela_3d`); roteiros validados pelas regras do playbook (`bancos/regras_virais.py`: `validar_roteiro_short`, `validar_roteiro_longo`) |
| estrategia | `agentes/estrategia.py` | Estratégia e branding: título, descrição e tags | Títulos, descrição e tags | Regras fixas em `bancos/seo.py` (`montar_titulo`, `montar_descricao`, `montar_tags`): título curto (≤50 caracteres), descrição e tags montados a partir do tema; CTAs localizados via `robots/idioma_textos.py` |
| visual | `agentes/visual.py` | Diretor visual: plano visual cena a cena | Buscas em inglês por cena + palavras proibidas e obrigatórias | Tradução de termos pelo banco de tradução visual (`robots/agentes/bancos/traducao_visual.py`) + lista de homônimos proibidos (`_STOPWORDS_VISUAL` em `robots/roteiro.py`) |
| midia | `agentes/midia.py` | Mídia licenciada e segura | Termos de busca de fotos/clipes + termos proibidos | Termos seguros em inglês via `palavras_chave_en` e termos proibidos via `PALAVRAS_PROIBIDAS_GLOBAIS` (bancos) + triagem de segurança (`robots/midia_segura.py`: `eh_texto_nsfw`, dhash de duplicata) |
| audio | `agentes/audio.py` | Áudio e voz neural: narração e prosódia | Texto de narração normalizado + direção de voz (tom, ritmo, ênfases, pausas) | Normalização pura (`robots/agentes/texto.py`: `normalizar_texto_fala`, sem chamada externa) + duração estimada por regra (palavras / 2,5 por segundo); voz padrão `pt-BR-AntonioNeural` |
| thumbnail | `agentes/thumbnail.py` | Thumbnail e 3 frames | Conceito da thumbnail + 3 primeiros frames (gancho de 0–3s) | Headline montada por `montar_headline_thumb` (`bancos/seo.py`) + templates de composição por emoção e tema + texto na tela de no máximo 4 palavras; injeção nos frames 0, 1 e 2 (`robots/free_engine.py`, `robots/shorts_regras.py`, `robots/shorts_maker.py`) |
| publicacao | `agentes/publicacao.py` | Monetização e YPP + publicação e limpeza | Checklist de conformidade + descrição final de publicação | `CHECKLIST_YPP` fixo no módulo + descrição montada a partir da estratégia (`montar_descricao`); informa `token_presente` (se o arquivo de token do canal existe) e `conformidade_ypp`; horário sugerido 18:00; a publicação em si continua pelos robôs existentes (`robots/youtube.js`) |

## 4. O orquestrador

`OrquestradorCentral`, em `robots/agentes/orquestrador.py`
(atalho: `obter_orquestrador(canal_id)`).

- **Cadeias por tipo de produção** (`CADEIAS`): `short` usa
  `radar → roteiro → visual → thumbnail → audio → publicacao`;
  `longo`, `novela`, `novela_3d` e `drama` usam
  `estrategia → radar → roteiro → visual → midia → audio → thumbnail → publicacao`;
  `radar` usa só `radar`.
- **`preparar_plano_producao(tema, tipo)`** — monta o plano: cadeia,
  agentes envolvidos, duração-alvo (90s para short, 85s para novela,
  1920s para longo) e status `planejado`.
- **`executar_plano(plano)`** — executa a cadeia encadeando as saídas:
  o roteiro alimenta visual e áudio; a estratégia alimenta a
  thumbnail. Devolve o relatório com `status` (`concluido`, `parcial`
  ou `erro`) e `agentes_ok` (ex.: `8/8`).
- **`executar_agente(nome, entrada)`** — executa um agente e registra
  `status: ok` ou `erro` no relatório, sem inventar sucesso.
- **`validar_entrega_item_a_item(relatorio)`** — valida o relatório
  agente por agente.
- **`executar_pipeline_harmonizado(tema, tipo)`** — atalho: plano +
  execução + validação.
- **Recuperação de falhas:** cada etapa é tentada até 2 vezes; se
  continuar falhando ou devolver saída inválida, o orquestrador usa um
  fallback estruturado local, registra o erro original e segue — o
  pipeline nunca trava por falta de serviço externo. O relatório final
  traz `logs`, `validacao` item a item e, por etapa, os flags
  `recuperado`/`fallback`.
- **`diagnosticar_harmonia_sistema()`** — verificação real e local:
  confere o registro dos 8 agentes, `content/canais.json`, os bancos
  locais obrigatórios (`ganchos.py`, `fases_roteiro.py`,
  `traducao_visual.py`, `regras_virais.py`, `seo.py`,
  `anti_repeticao.py`) e a existência dos arquivos de credencial do
  YouTube por canal (só `os.path.exists` — nenhum valor de credencial
  é lido). Não faz nenhuma consulta externa.

## 5. A camada `robots/agentes/`

| Módulo | Papel |
|---|---|
| `agentes/` | Os 8 agentes + `base.py` (`AgenteBase`) |
| `agentes/__init__.py` | `REGISTRO_AGENTES` e `listar_agentes()` |
| `orquestrador.py` | `OrquestradorCentral` e `obter_orquestrador()` |
| `compat.py` | Compatibilidade + geração determinística: `chamar_agente(prompt)` e `chamar_agente_json(prompt, perfil)` mantêm as assinaturas de antes (parâmetros legados são aceitos e ignorados) e delegam para os geradores locais `_gerar_radar`, `_gerar_roteiro_short`, `_gerar_roteiro_longo`, `_gerar_visual` e `_gerar_padrao`, por perfil. `saude()` devolve agentes e orquestrador ativos. `normalizar_texto_fala` é reexportada. Não há cliente remoto nem HTTP aqui |
| `texto.py` | Funções puras de texto, sem rede: `normalizar_texto_fala`, `_extrair_json_robusto`, `_reparar_json_incompleto` (reparo de estruturas JSON locais) |
| `erros.py` | Erros locais (`AgenteErro`); não existe erro de falta de serviço externo |
| `bancos/ganchos.py` | Banco de ganchos virais: `GANCHOS`, `ANGULOS`, `gancho_para` — templates curtos com `{tema}`, escolhidos por rotação por índice, nunca por sorteio sem semente |
| `bancos/fases_roteiro.py` | Templates de roteiro por fase: `FASES_SHORT` (4 fases), `FASES_LONGO` (6 atos), `bloco_short`, `cena_longa` |
| `bancos/traducao_visual.py` | Dicionário PT→EN de termos visuais + palavras proibidas (homônimos) e obrigatórias por tema; termo sem entrada na tabela é mantido como está |
| `bancos/regras_virais.py` | Regras do playbook viral (retenção, gancho, loops, CTA) para validar roteiros: `validar_roteiro_short`, `validar_roteiro_longo` |
| `bancos/seo.py` | Regras de SEO local: `montar_titulo` (≤50 caracteres), `montar_descricao`, `montar_tags`, `montar_headline_thumb`, `palavras_chave_en` |
| `bancos/anti_repeticao.py` | Anti-repetição: `carregar_usados`, `ja_usado`, `sugerir_variacao` — lê somente `content/historico-temas.json` quando existe e nunca escreve nele |
| `bancos/__init__.py` | Reexporta os bancos (`PALAVRAS_PROIBIDAS_GLOBAIS`, `montar_titulo`, `montar_descricao`, `montar_tags`, `validar_roteiro_short`, `validar_roteiro_longo`, `palavras_chave_en`, ...) |

Bancos de apoio já existentes no projeto, usados pelos agentes:
`robots/mega_catalogo_audiovisual.py` (vozes, SFX, ambiências, VFX,
músicas procedurais), `robots/cenarios_3d.py`,
`robots/gerador_cenarios_master.py` e `robots/idioma_textos.py`.

## 6. Como cada agente gera sua saída sem IA

- **Regras:** condições determinísticas no código — durações por tipo,
  idioma único por vídeo, checklist YPP, triagem NSFW, bloqueio de
  homônimos, voz padrão.
- **Templates:** textos com lacunas preenchidas com tema, canal e
  idioma (títulos, descrições, CTAs, blocos de roteiro, frames da
  thumbnail).
- **Bancos:** listas curadas em Python/JSON (ganchos, fases, termos
  visuais, catálogo audiovisual) — a "inteligência" do sistema está
  nesses dados, versionados junto com o código.
- **Dados locais:** `content/canais.json` (canais e nichos).
  `content/aprendizado-canais.json` e `content/desempenho-canais.json`
  (o que funciona ou não, por canal) são **planejados, não implementados**:
  os arquivos não existem e nenhum código os lê. A análise real hoje é
  offline e sem rede em `robots/analise_metricas.py` (lê os históricos
  locais e recomenda ações; sem ciclo automático de aprendizado).
- **Validação e anti-repetição:** roteiros validados pelas regras do
  playbook (`bancos/regras_virais.py`); temas e títulos já publicados
  são bloqueados pelo banco anti-repetição
  (`bancos/anti_repeticao.py`, lendo `content/historico-temas.json`).
- **Fontes públicas, sem LLM:** os feeds de tendências do radar
  (`robots/radar_temas.py`) e a API do YouTube para upload. HTTP só
  existe para esses dois casos.

## 7. Como estender

- **Adicionar um gancho:** acrescentar uma entrada em
  `robots/agentes/bancos/ganchos.py` (`GANCHOS` / `ANGULOS`: template
  curto com a lacuna `{tema}`). Radar e roteiro passam a usá-lo
  (rotação por índice) sem mudar o código de execução.
- **Adicionar uma fase:** incluir a fase em
  `robots/agentes/bancos/fases_roteiro.py` (`FASES_SHORT` /
  `FASES_LONGO`, com `bloco_short` / `cena_longa`). Os templates de
  roteiro passam a emitir um bloco dessa fase.
- **Adicionar um termo visual:** incluir em
  `robots/agentes/bancos/traducao_visual.py` o termo em PT, a busca
  correspondente em EN e, quando houver, as palavras proibidas
  (homônimos) e obrigatórias. Visual e mídia passam a usá-lo.
- **Adicionar uma regra de SEO ou viral:** ajustar `montar_titulo`,
  `montar_descricao` ou `montar_tags` em
  `robots/agentes/bancos/seo.py`; incluir a regra de validação em
  `robots/agentes/bancos/regras_virais.py`.
- **Adicionar um agente:** criar a classe em
  `robots/agentes/agentes/<nome>.py` herdando `AgenteBase`, registrar
  em `REGISTRO_AGENTES` e incluir nas `CADEIAS` do orquestrador.
- Depois de qualquer extensão, validar com `python testar_regras.py`
  e `python testar_idioma.py`.

## 8. Credenciais do YouTube

As credenciais do YouTube **não** têm relação com os agentes: servem
ao upload e ao branding via `robots/youtube.js` (OAuth2). Nenhum
valor de credencial aparece neste documento nem em nenhum arquivo do
repositório.

**Layout em `credentials/` (cópia local):**

- `credentials/google-youtube.json` — credencial OAuth do projeto
- `credentials/youtube-tokens.json` — tokens gerais
- `credentials/youtube-tokens-jhonatansatiro1.json`
- `credentials/youtube-tokens-jhonatan-diaadia.json`
- `credentials/youtube-tokens-drama-shorts-play.json`
- `credentials/youtube-tokens-889cb014.json` — sem canal identificado
- `credentials/channels/constelacao-sistemica-terapia/`
- `credentials/channels/drama-shorts-play/`
- `credentials/channels/jhonatan-diaadia/`
- `credentials/channels/jhonatansatiro1/`

**Cobertura de tokens por canal** (canais em
`content/canais.json`: `jhonatansatiro1`, `jhonatan-diaadia`,
`spot-the-glitch`, `constelacao-sistemica-terapia`,
`drama-shorts-play`):

- Com token: os 5 canais (`jhonatansatiro1`, `jhonatan-diaadia`,
  `drama-shorts-play`, `spot-the-glitch`,
  `constelacao-sistemica-terapia`) — tokens gerados em 5 de dezembro
  de 2026 e verificados via API; mais o arquivo
  `youtube-tokens-889cb014.json`, sem canal identificado.
- **Sem token:** nenhum.

**Validade:** todos os `access_token` estão expirados (26–27 de
novembro de 2026), mas todos têm `refresh_token` — o `youtube.js`
renova o acesso via refresh.

**Nunca vai para o GitHub:** `credentials/` está no `.gitignore`
(linha 2) e não deve ser versionado nem enviado por nenhum meio.

Como gerar um token (se um dia faltar): ver §9.

## 9. Gerar os tokens que faltam (só com login do usuário)

O usuário autorizou gerar os tokens que faltam em 5 de dezembro de
2026. **Os agentes não conseguem gerar um token OAuth do Google
sozinhos**: a geração exige o login do usuário no navegador, na conta
Google dona do canal. Nenhum valor de token ou chave aparece aqui.

**Faltam:** nenhum — os 5 canais têm token desde 5 de dezembro de
2026 (spot e constelação gerados nesse dia, com login do usuário no
navegador).

**Arquivos esperados** (conforme `content/canais.json`, que é a fonte
de verdade — todos os canais usam a credencial compartilhada):

- `credentials/channels/spot-the-glitch/youtube-tokens.json`
- `credentials/channels/constelacao-sistemica-terapia/youtube-tokens.json`
- Credencial usada por todos: `credentials/google-youtube.json` (com cópia por canal em `credentials/channels/<id>/google-youtube-<id>.json`)
  (já existe; não precisa ser recriada).

Layout alternativo, usado por `robots/integracao_canais.js` quando um
canal não tem `tokens_path` em `content/canais.json`:
`credentials/channels/<canal>/google-youtube-<canal>.json` e
`credentials/channels/<canal>/youtube-tokens.json`.

**Pré-requisito:** o canal precisa já existir no YouTube (conta de
marca criada em youtube.com). A API do YouTube não cria canais.

### Rota A — `integracao_canais.js` (recomendada)

Conecta, um por vez, os canais sem token válido:

```powershell
node robots/integracao_canais.js --conectar-pendentes
```

Para cada canal pendente, o script abre o login do Google no
navegador. O usuário faz login com a conta Google dona do canal,
escolhe o canal correto se a conta tiver mais de um, confere as
permissões pedidas e clica em **Permitir**. O token é salvo no arquivo
`credentials/youtube-tokens-<canal>.json` correspondente.

Verificação depois:

```powershell
node robots/integracao_canais.js --verificar
```

(`--verificar --gravar` preenche `youtube_channel_id` e `handle`
vazios em `content/canais.json`.)

### Rota B — `conectar_youtube.js`, um canal por vez

O script usa por padrão o canal `jhonatansatiro1`. Para outro canal,
defina as variáveis de ambiente antes de rodar (PowerShell):

```powershell
$env:VIDEO_MAKER_CHANNEL='spot-the-glitch'
$env:VIDEO_MAKER_CHANNEL_HANDLE='@spot-the-glitch'
$env:VIDEO_MAKER_TOKENS='credentials/youtube-tokens-spot-the-glitch.json'
node conectar_youtube.js
```

(`VIDEO_MAKER_CHANNEL_HANDLE` é só o rótulo exibido no painel. Para
`constelacao-sistemica-terapia`, troque os três valores pelo id do
canal. Também é possível rodar `CONECTAR_YOUTUBE.bat` depois de
definir as variáveis.)

O que o usuário vê e clica, em ordem:

1. O painel abre em `http://localhost:5000/setup`. Como
   `credentials/google-youtube.json` já existe, o script pula os
   passos de criação de credencial e abre direto o login do Google.
   (Se um dia a credencial não existir, o painel guia os passos:
   **Passo 1** — abrir a YouTube Data API v3 no projeto
   `meta-shape-513011-v5` e clicar em **ATIVAR**; **Passo 2** — tela
   de permissão OAuth, tipo **Externo**, nome do app e e-mail, e
   adicionar o e-mail da conta Google do canal em **Usuários de
   teste**; **Passo 3** — criar o ID do cliente OAuth 2.0, tipo
   **Aplicativo da Web**, adicionar a URI de redirecionamento
   autorizada exatamente `http://localhost:5000/oauth2callback`,
   clicar em **Criar** e em **Fazer o download do JSON** para a pasta
   Downloads — o painel importa o arquivo sozinho — ou colar o
   Client ID e o Client Secret no formulário do painel e clicar em
   **Salvar Credenciais e Autorizar Canal**.)
2. O navegador abre o login do Google: entrar com a conta Google dona
   do canal (`spot-the-glitch` ou `constelacao-sistemica-terapia`).
3. Se a conta tiver mais de um canal, escolher o canal certo.
4. Conferir as permissões pedidas e clicar em **Permitir**.
5. O terminal confirma com `INTEGRAÇÃO CONCLUÍDA COM SUCESSO!` e o
   token fica salvo em `credentials/youtube-tokens-<canal>.json`.

Depois, rode `node robots/integracao_canais.js --verificar` para
confirmar que o canal responde. Os `access_token` expiram com o tempo;
o `youtube.js` renova o acesso sozinho via `refresh_token`.
