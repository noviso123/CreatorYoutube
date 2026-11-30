# Auditoria estática do projeto Creator Youtube

**Data:** 30/11/2026  
**Escopo:** Memorando Itens 1–22, regras, módulos, dados, integrações, GUI, documentação e evidências de testes.  
**Modo:** auditoria estática seguida de uma primeira tranche de alterações em arquivos locais; nenhuma alteração foi executada ou testada em terminal nativo.

> Este relatório é um diagnóstico estático, não um atestado de funcionamento em produção. A execução dos comandos de auditoria e testes ficou bloqueada porque o terminal isolado não iniciou (`HYPERVISOR_VIRT_DISABLED`).

## Sumário executivo

Sim, é possível criar e organizar os artefatos do projeto nesta pasta, mas o trabalho deve ser feito em fases, com validação por módulo e sem inventar credenciais nem executar publicação real sem autorização. O levantamento encontrou um sistema Python/Node grande, com bastante funcionalidade implementada, porém a documentação de continuidade não corresponde integralmente ao conteúdo atual do repositório. Neste momento, não há base para afirmar que os 22 itens estão íntegros ou operacionais.

Os bloqueios mais importantes são a ausência, no local esperado, de módulos/testes que o memorando trata como existentes; divergências de duração e thumbnail; configuração de canais/credenciais diferente da regra; e atribuição de licença insuficiente no fluxo de mídia longa. Também não foi possível rodar auditoria, testes, renderização nem integração com YouTube nesta sessão.

Esta revisão é estática e cobre os blocos que o próprio memorando define. O memorando agrupa “Itens 1–5”, “6–10” etc., sem critérios de aceite separados para cada número individual; por isso, a matriz abaixo respeita as subdivisões existentes e não inventa critérios ausentes.

## Escopo e limitações

A comparação foi feita entre `MEMORANDO_PROJETO_IA.md`, `CLAUDE.md`, os arquivos encontrados em `robots/`, `content/`, `docs/`, a configuração `package.json` e os pontos de entrada de publicação, agendamento, render e GUI. Foram lidos os módulos centrais indicados na especificação e pesquisados símbolos e arquivos de teste/auditoria. As conclusões estão classificadas como presentes no código, parciais/divergentes, não localizadas ou não verificadas em execução.

O terminal nativo solicitado não está disponível entre as ferramentas desta sessão. Portanto, não rodei `python robots/auditoria_ia.py --auditar`, `testar_regras.py`, as suítes de pipeline, `node --check`, a GUI, nem qualquer upload ou OAuth real. A busca inicial não localizou os nomes de auditor/testes listados; após autorização criei uma primeira versão parcial de `testar_regras.py`, ainda sem execução. `robots/auditoria_ia.py` e as demais suítes seguem não localizados. Também não foi possível conferir `git status`, arquivos rastreados, dependências instaladas ou segredos em histórico.

Não alterei IDs de canal, tokens nem credenciais reais. Após a autorização para prosseguir, foram editados alguns arquivos de código e documentação para a primeira tranche descrita abaixo; hashes e comportamento desses edits ainda não foram validados em execução. Os novos arquivos desta etapa são este relatório e `testar_regras.py`; os demais itens mencionados acima são alterações em arquivos já existentes.

## Primeira tranche de implementação após autorização

Estas alterações foram feitas diretamente por ferramentas locais de arquivo, sem usar VM/terminal virtualizado. **Não foram compiladas, executadas nem validadas em runtime.** Elas são parciais, não equivalem à conclusão dos Itens 1–22.

| Arquivos | Alteração iniciada |
|---|---|
| `robots/free_engine.py` | O caminho normal de render longo agora exige duração final de 1.860–2.760 s, falha se a narração não alcançar o piso, rejeita roteiro manual acima do teto em vez de cortar cenas e injeta a thumbnail nos quadros 0–2 antes de copiar o arquivo final. |
| `robots/shorts_maker.py`, `robots/shorts_regras.py`, `robots/roteiro.py` | Defaults e prompt de Shorts ajustados para 75–120 s (85–120 s em série); saídas fora da janela falham em vez de acelerar/repetir ou alterar roteiro manual. O gerador de longo foi alterado para solicitar/expandir roteiros na faixa 31–46 min, com até seis chamadas de expansão; cotas, privacidade e limites dos provedores precisam ser validados antes do uso. |
| `robots/agendador_grade_completa.py`, `robots/agendador_longos_grade.py`, `robots/gerar_video.py` | Slots agendados de Shorts ajustados para 75–120 s e geração de longos configurada para teto 46 min e alvo maior de cenas. |
| `content/agentes-por-canal.json` | Instruções de roteiro dos canais de mistério e enigma atualizadas para a janela de Shorts vigente. |
| `testar_regras.py` | Criada uma primeira suíte `unittest` sem dependências externas para validar estáticamente durações, frames, canais e sintaxe; ainda não executada. |
| `CLAUDE.md`, `MEMORANDO_PROJETO_IA.md` | Resumo histórico marcado como não validado; catálogo de cinco canais alinhado com `content/canais.json`, sem renomear IDs nem tocar em credenciais. |

**Validações pendentes:** checar sintaxe/imports, execução do prompt e expansão de roteiro, duração real e comportamento do encoder; construir/recuperar as suítes previstas; validar a licença dos ativos e executar testes com mocks antes de qualquer publicação.

## Matriz item a item conforme o memorando

| Escopo documentado | Situação estática | Evidência, divergência ou lacuna |
|---|---|---|
| **Itens 1–5 — motor gratuito, NLP, Wikimedia/licenças, Edge-TTS e FFmpeg** | **Parcial / alegação “100% gratuito” não comprovada** | `robots/free_engine.py` tem extração heurística de palavras-chave e renderização headless. A busca longa `search_free_images()` usa DuckDuckGo e descarta URLs `wikimedia.org`/`wikipedia.org`; isso não confirma a curadoria licenciada descrita no cabeçalho. A coleta em `robots/materiais.py` pode rotular resultados do DDGS como `Editorial`. Edge-TTS depende de rede; há fallback SAPI5 local. O README anuncia 4K, enquanto o caminho principal de render foi descrito/inspecionado como 1920×1080; resolução real precisa de teste de saída. “Gratuito” não foi validado em custos, cotas ou disponibilidade externa. |
| **Itens 6–10 — Shorts 9:16, B-roll, avatar, karaokê e duração** | **Parcial; primeira correção feita, runtime pendente** | `shorts_maker.py` agora define 75–120 s e 85–120 s para série, valida duração real após TTS e preserva texto manual; prompts em `roteiro.py` e regra auxiliar em `shorts_regras.py` foram ajustados. Ainda não testei render/TTS. O experimento legado `lab_7_versoes_stargate.py` continua com textos e limite de 30 s e precisa de reconciliação antes de ser executado. |
| **Itens 11–14 — multi-canal, canal genérico/nichados e OAuth isolado** | **Parcial; configuração ativa diverge** | `robots/canais.py`, `robots/youtube.js` e `robots/integracao_canais.js` incluem cadastro/seleção e OAuth. `content/canais.json` tem cinco canais e define `canal_ativo` como `jhonatansatiro1`, enquanto a constante/default documental é `jhonatan-satiro`; a entrada ativa está marcada `nichado: true`. A entrada consultada usa `credentials/google-youtube.json` e token nomeado diretamente sob `credentials/`, não `credentials/channels/<id>/...`. O comportamento real depende desses paths configurados; OAuth, segregação e identidade do canal não foram testados com conta real. |
| **Itens 15–17 — isolamento de pastas, fila não destrutiva e idiomas** | **Parcial / não coberto por testes localizados** | Há caminhos por canal/tema em `robots/canais.py` e existe `mesclar_fila_revisao()`. O código contém catálogo de idiomas e o módulo `robots/idioma_textos.py`, mas a preservação integral dos pendentes, a ausência de sobrescritas e a regra de fallback de idioma não têm evidência de execução nesta revisão. |
| **Itens 18–19 — roteiro manual, curadoria viral, radar multi-rede e nichos por país** | **Parcial; proteção manual iniciada** | `robots/radar_temas.py` contém coletores para múltiplas redes/fontes e `canais.py` contém `sugerir_nichos_por_pais()`. O arquivo `robots/roteiro_viral.py` citado no memorando não foi localizado; o módulo atual inclui `robots/roteiro.py`. Em `free_engine.py`, roteiro marcado como manual agora falha se exceder o teto, em vez de remover cenas; ainda falta testar todos os caminhos de roteiro próprio e verificar o prompt/scraping do radar. |
| **Item 20 — série contínua e elenco multi-voz** | **Parcial** | `canais.py` implementa estado persistente em `content/series_continuidade/` e o catálogo de vozes mantém AntonioNeural como padrão. O arquivo `robots/auto_diario.py`, citado como integração da rotina, não foi localizado; a continuidade e as vozes não foram executadas em uma série real. |
| **Item 21a — thumbnail nos três primeiros frames** | **Correção de código aplicada; não validada** | `shorts_regras.py` já grava a capa em `f < 3`. `free_engine.py` agora sobrepõe os quadros 0–2 no helper e chama a injeção após o mux normal de vídeos longos, falhando fechado se a capa estiver ausente ou a injeção falhar. Falta confirmar o resultado decodificado quadro a quadro; a ação GUI de troca/regeneração continua pendente. |
| **Item 21b — Fábrica de Canal e branding** | **Parcial** | `canais.py` contém geração de foto e banner nos tamanhos descritos e a GUI chama `youtube.js --apply-branding`. A API atualiza partes da marca como banner/descrição/keywords; não há evidência de upload de foto de perfil pelo fluxo. O tratamento de erro do branding precisa ser testado para garantir que não retorne sucesso aparente após falha. |
| **Item 21c — Dark Mode e seleção de widgets** | **Presente no código; visual não verificado** | A GUI contém `_configurar_estilo()` e `_limpar_selecao_combobox()`. O método/tema citado no memorando usa nomes que não coincidem integralmente com os símbolos atuais. A GUI não foi aberta nesta sessão. Além disso, a aba de Desempenho documentada não aparece em `_montar_abas()`, e há uma chamada a `_atualizar_aba_aprendizado()` sem definição localizada. |
| **Regra R13 — desempenho e aprendizado de canais** | **Não localizada no escopo documentado** | `robots/desempenho_canais.py`, a aba `📊 Desempenho`, `content/desempenho-canais.json`, `content/desempenho-historico.json` e `content/aprendizado-canais.json` não foram localizados nos caminhos indicados. Há avaliação de Shorts em outros módulos, mas ela não comprova métricas de inscritos/views/horas/YPP e aprendizado de canal sem IA. |
| **Item 21d — auditoria SHA-256 e histórico autoalimentado** | **Não localizado no caminho documentado** | `robots/auditoria_ia.py` e `content/historico-auditoria-ia.json` não foram localizados. Assim, os hashes, o status `135/135` e a atualização automática dos memorandos não foram recalculados nem confirmados. |
| **Item 22 — orquestrador central de oito agentes** | **Não localizado como sistema executável** | `robots/orquestrador_agentes.py` não foi localizado. Hooks `_obter_orquestrador()` encontrados em módulos centrais retornam `None`, e `shorts_maker.py` inicializa `_ORQ = None`. Metadados ou chamadas condicionais não provam coordenação ponta a ponta dos oito agentes. |

**Observação sobre completude da própria especificação:** o memorando diz “12 Regras Inegociáveis”, mas enumera R01–R08 e R13 (nove identificadores). R09–R12 não estão descritas nessa seção. A auditoria completa futura deve recuperar/definir os critérios faltantes antes de usá-los como política de aceite.

## Achados prioritários e integrações

### Prioridade alta antes de produção

| Achado | Impacto e recomendação |
|---|---|
| **Evidência de integridade ainda não reproduzida** | `robots/auditoria_ia.py`, `testar_idioma.py`, `test_pipeline_completo.py` e `testar_validacao_campanha.py` não foram localizados; foi criado um `testar_regras.py` inicial, parcial e ainda não executado. O `package.json` não define script de teste. Tratar hashes/contagens dos documentos como histórico até rodar a suíte completa. |
| **Mídia sem licença verificada pode chegar à publicação** | No fluxo de materiais, resultados podem receber `license: "Editorial"`; `youtube.js` só os bloqueia se `PUBLICAR_COM_IMAGEM_EDITORIAL=0`. Como o bloqueio não é o default, material editorial/sem licença comprovada pode não ser barrado. Preservar URL, titular, licença, prova/termos e atribuição por ativo; bloquear por padrão o que não tiver licença aceita. Revisão jurídica externa pode ser necessária para casos de fair use/uso editorial. |
| **Configuração de canal/credencial diverge da política** | Cinco IDs estão cadastrados, mas o ativo é `jhonatansatiro1`; o código e os documentos usam `jhonatan-satiro` como default/genérico. A configuração consultada ainda referencia credencial compartilhada e token em `credentials/` na raiz. Antes de publicar, fazer inventário privado por canal e provar com mocks que cada comando usa o canal/token esperado. |
| **Duração e fidelidade do roteiro não estão asseguradas** | Shorts têm defaults 50–60 s; longos têm teto/ajustes, mas não piso obrigatório em todos os caminhos. O corte pós-TTS pode remover cenas do roteiro do autor. Não iniciar campanhas em lote até haver testes de duração real e proteção explícita do texto manual. |
| **OAuth precisa de hardening e validação** | O callback local atual vincula a `127.0.0.1`, mas a geração OAuth lida não inclui `state` nem PKCE; os escopos incluem permissões amplas e tokens são persistidos em JSON sem criptografia pelo código. Usar state aleatório validado, PKCE quando aplicável, escopos mínimos, armazenamento protegido e mocks antes de consentimento real. |
| **Possível exposição histórica de credenciais** | `docs/security.md` registra que `credentials/README.md` contém valores com aparência plausível e recomenda tratá-los como comprometidos se tiverem sido reais. Este relatório não reproduz nem revalida os valores; revisar localmente e em histórico Git de forma privada, revogar/rotacionar qualquer segredo real e substituir por placeholders. Não colar tokens ou chaves em chat/logs. |

### Integrações e operação

| Integração | Leitura do estado atual |
|---|---|
| **YouTube Data API v3 / OAuth** | O upload, thumbnail, metadados, seleção de token e `--apply-branding` estão em `robots/youtube.js`; a autenticação e correspondência de canal não foram executadas. `content/canais.json`, os defaults e os schedulers precisam de uma fonte canônica única. |
| **Wikimedia / Openverse / busca de imagens e vídeos** | Existem chamadas/buscas separadas nos fluxos de Shorts e materiais, mas o caminho de imagens longas usa DDGS e exclui Wikimedia URLs; fontes diversas são rotuladas Editorial ou recebem “Public Domain / Open” em fallback sem evidência de verificação item a item. As licenças não devem ser inferidas apenas do domínio. |
| **Edge-TTS / SAPI5 / FFmpeg** | Edge-TTS é serviço de rede; SAPI5 é fallback local no Windows. FFmpeg é usado para renderizar áudio/vídeo, mas sua disponibilidade, hardware acceleration, codec, tempo e dimensões finais não foram testados nesta sessão. README e caminho do motor devem ser reconciliados quanto à resolução prometida. |
| **Radar (X, Reddit, Google News/Trends e YouTube)** | O radar combina RSS/scraping, portanto depende de HTML, limites e respostas externas; falha/empty response deve ser reportada como coleta parcial, não como ausência de tendência. `radar_temas.py` aceita `--qtd`; verificar e corrigir atalhos que ainda chamem `--top` antes de tratá-los como operacionais. |
| **LLM / modelos auxiliares** | `free_claude.py` tem caminho local e fallbacks para provedores externos; roteiros ou dados do usuário podem sair da máquina conforme configuração/chaves. A política de privacidade, opt-in e logs precisa estar explícita e testada por cenário. |
| **Campanha e agendamento** | `campanha_maker.py` e schedulers existem, incluindo agendamento de publicação por `publishAt`; isso não prova a existência de uma tarefa diária do Windows/rotina persistente. Distinguir “upload agendado no YouTube” de “job local recorrente”. Não fazer publicação real durante a auditoria. |
| **Limpeza pós-publicação** | `youtube.js` invoca `limpar_publicados.py` após publicação bem-sucedida, com controles para preservar pastas/lotes. Confirmar por teste que só remove arquivos de publicação comprovada e manter exclusão por idade desativada; nenhum comando destrutivo foi executado nesta revisão. |
| **Docs e empacotamento** | `docs/README.md` identifica a documentação como análise de um projeto Node/After Effects de 2023, ao passo que o README da raiz apresenta a aplicação Python atual. `package.json` ainda declara `video-maker`, `index.js`, scripts/URL de repositório antigos, sem `test`; reconciliar ou marcar explicitamente essa documentação como legado. |

A auditoria automática anunciada nos documentos, portanto, não pode ser usada como substituto da validação real. Não houve execução de upload, exclusão, agendamento externo, consentimento OAuth ou geração de mídia.

## Plano recomendado para criar/corrigir os artefatos

### Fase 0 — proteger o estado atual e escolher a fonte de verdade

Antes de código, identificar privadamente quais cinco canais são os atuais e qual é o principal, fazer backup não versionado de `content/canais.json`, inventariar as credenciais sem expor valores e verificar rastreamento/histórico Git. Se algum segredo real estiver no README ou no histórico, revogá-lo/rotacioná-lo. Confirmar que a publicação automática continua desativada para o baseline. Não mover, apagar ou duplicar credenciais automaticamente.

### Fase 1 — transformar o memorando em critérios testáveis

Separar os agrupamentos do memorando em critérios de aceite numerados de 1 a 22, definir as regras ausentes R09–R12 ou corrigir a contagem, e declarar um único ID de canal principal e o formato canônico dos caminhos `credentials_path`/`tokens_path`. Produzir um mapa “requisito → módulo → teste → evidência” e registrar explicitamente quais integrações são locais, quais usam rede e quais podem enviar conteúdo a provedores externos.

### Fase 2 — restaurar a validação reproduzível

Criar/recuperar a auditoria e os testes referenciados em `CLAUDE.md` e no memorando, com cobertura segura sem tokens reais: durações efetivas, fila não destrutiva, preservação de roteiro manual, frames 0–2, idioma, canal/token selecionado, branding, licença por mídia, modos de limpeza e erros de integração. Usar fixtures e mocks; não fazer upload, consentimento OAuth, chamadas pagas ou exclusões durante testes. Só atualizar hashes/status dos documentos depois que esses checks realmente passarem.

### Fase 3 — fechar primeiro as invariantes de publicação

Corrigir e provar, com testes, o intervalo de duração longo/Shorts e impedir corte silencioso de texto do autor; garantir a capa nos frames exigidos em todos os renders; tornar a aprovação de licença fail-closed; alinhar canais/tokens; adicionar `state`/PKCE e escopos mínimos ao OAuth; e validar o cleaner com dados de teste. Fazer a proteção de dados/segredos antes de permitir campanha em lote.

### Fase 4 — completar ou descrever com honestidade as funcionalidades ausentes

Decidir com o proprietário se devem ser implementados `orquestrador_agentes.py`, `auto_diario.py`, `desempenho_canais.py`, os JSONs de desempenho/aprendizado e a aba GUI anunciada, ou se as promessas devem ser removidas/reduzidas. Se implementar, definir contratos de entrada/saída e modo sem IA para analytics/YPP, além de métricas e falhas visíveis; não substituir funções ausentes por stubs que parecem sucesso.

### Fase 5 — reconciliar integrações, documentação e empacotamento

Atualizar o mapa arquitetural e os runbooks de YouTube/OAuth, radar, TTS/FFmpeg, mídia/licenças, campanha, agendamento, limpeza e privacidade de modelos. Consertar atalhos CLI incompatíveis; atualizar `package.json` ou marcá-lo como legado; marcar claramente a documentação Node/After Effects antiga, sem misturá-la à documentação do aplicativo Python atual.

### Fase 6 — validação controlada e entrega

Rodar primeiro lint/compilação e testes unitários, depois testes de integração com mocks e teste local de render em diretório temporário. Conferir duração/resolução/frames do arquivo gerado e o inventário de saída; por último, com aprovação explícita do proprietário, fazer conexão OAuth e publicação não pública de teste, sem limpar as fontes. Atualizar memorando, `CLAUDE.md` e histórico somente com resultados reais, incluindo limitações e data.

**Artefatos que podem ser produzidos nesta pasta:** código Python/Node, documentação, testes, mocks, esquemas e exemplos de configuração sem segredos, scripts de validação e assets locais aprovados. **Não posso fabricar credenciais/tokens, confirmar canais externos ou criar um canal do YouTube pela API**; a criação do canal e o consentimento pertencem ao titular da conta. Vídeos/renders finais dependem de recuperar execução local, dependências, mídia/licenças e aprovação do conteúdo.

## Fontes locais consultadas

A revisão se apoiou principalmente nestes arquivos locais:

| Fonte | Uso na revisão |
|---|---|
| [`MEMORANDO_PROJETO_IA.md`](MEMORANDO_PROJETO_IA.md) | Fonte de requisitos Itens 1–22, regras e status automático declarado. |
| [`CLAUDE.md`](CLAUDE.md) | Regras operacionais e comandos obrigatórios de auditoria/teste. |
| [`robots/canais.py`](robots/canais.py), [`content/canais.json`](content/canais.json) | Defaults, seleção de canal, fila, idiomas, paths de credenciais/tokens e cadastro efetivo. |
| [`robots/free_engine.py`](robots/free_engine.py), [`robots/shorts_regras.py`](robots/shorts_regras.py), [`robots/shorts_maker.py`](robots/shorts_maker.py) | Busca/render, duração e thumbnail. |
| [`robots/materiais.py`](robots/materiais.py), [`robots/youtube.js`](robots/youtube.js) | Origem/licença de mídia, OAuth, upload, branding e limpeza pós-publicação. |
| [`robots/radar_temas.py`](robots/radar_temas.py), [`robots/app_gui.py`](robots/app_gui.py), [`robots/campanha_maker.py`](robots/campanha_maker.py) | Radar, GUI e execução em lote. |
| [`README.md`](README.md), [`package.json`](package.json), [`docs/README.md`](docs/README.md), [`docs/integrations.md`](docs/integrations.md), [`docs/security.md`](docs/security.md) | Verificação da coerência entre documentação, pacote e implementação atual. |

