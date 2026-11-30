# Creator Youtube — Relatório de Implementação, Arquitetura e Status

**Data de referência:** 30/11/2026  
**Escopo:** Itens 1–22 do memorando do projeto.  
**Último status de integridade registrado:** PASSOU em `2026-11-30T12:11:34`.  
**Registro item a item:** declaração de validação `22/22` em `2026-11-30T11:53:20`.

> Este relatório separa a arquitetura documentada, os papéis de agentes, os orquestradores, os fluxos e a matriz dos 22 itens. Também diferencia declarações do memorando de comportamento confirmado no código-fonte.

## 1. Visão geral do sistema

A arquitetura do projeto tem uma entrada por GUI, campanha, rotina diária ou agenda; uma configuração de canal/idioma/formato; papéis especializados de editorial, produção, qualidade e publicação; e um ciclo de métricas que alimenta decisões futuras.

```mermaid
flowchart TD
    START[Usuário, GUI, campanha ou agenda] --> CONFIG[Selecionar canal, idioma e formato]
    CONFIG --> BOSS[Orquestrador central documentado]
    BOSS --> EDIT[Domínio editorial: agentes 1 a 3]
    BOSS --> PROD[Domínio de produção: agentes 4 a 6]
    BOSS --> PUB[Domínio de qualidade e publicação: agentes 7 e 8]
    EDIT --> PLAN[Tema e roteiro aprovados]
    PLAN --> PROD
    PROD --> MEDIA[Vídeo, áudio, mídia e thumbnail]
    MEDIA --> QA[Regras, duração, idioma e entrega]
    QA -->|Aprovado| UPLOAD[Publicar ou agendar no canal selecionado]
    QA -->|Revisão necessária| QUEUE[Fila de revisão preservada]
    UPLOAD --> METRICS[Métricas e aprendizado local]
    METRICS --> BOSS
```

O diagrama é a **visão arquitetural documentada**. A seção 8 separa essa intenção do que os pontos de entrada e módulos atuais efetivamente confirmam.

## 2. Orquestradores e executores

| Camada | Arquivo / objeto | Responsabilidade documentada | Leitura do código atual |
|---|---|---|---|
| Orquestrador central | `robots/orquestrador_agentes.py` · `OrquestradorAgentes` | Mantém os oito papéis, prepara plano por tema/tipo e informa diagnóstico de harmonia. | A classe implementa `preparar_plano_producao(tema, tipo)` e `diagnosticar_harmonia_sistema()`. O arquivo não define os métodos de validação/checkpoint descritos em outros documentos. |
| Meta-orquestrador por canal | `robots/canais.py` · `perfil_agentes_canal()` | Cria perfis derivados do canal, subagentes e três domínios: editorial, produção e publicação. | São configurações/dados por canal (`ORQUESTRADORES_DOMINIO_PERFIL` e `meta_orquestrador`), não três classes executoras independentes. |
| Orquestrador editorial | Perfil `editorial` em `robots/canais.py` | Agrupa agentes 1–3: estratégia, radar e roteiro. | Perfil declara a composição e as prioridades específicas do canal. |
| Orquestrador de produção | Perfil `producao` em `robots/canais.py` | Agrupa agentes 4–6: mídia, áudio/voz e thumbnail. | Perfil de domínio por canal; a execução efetiva é feita pelos motores de produção. |
| Orquestrador de qualidade/publicação | Perfil `publicacao` em `robots/canais.py` | Agrupa agentes 7–8: QA/compliance e publicação/limpeza. | Perfil de domínio por canal; publicação é executada por `robots/youtube.js` e rotinas relacionadas. |
| Executor de campanha | `robots/campanha_maker.py` | Gera pacote de vídeo longo + série de Shorts, organiza arquivos por tema e registra o estado da campanha. | É um executor de lote com subprocessos e validação de arquivos; não é a mesma coisa que o orquestrador central de agentes. |
| Rotina diária | `robots/auto_diario.py` · `executar_rotina_diaria()` | Continuidade de séries e preparação diária da fila. | A função atual retorna um objeto de sucesso/enfileiramento; a implementação visível não dispara, por si só, o pipeline completo. `obter_proximo_episodio_saga()` mantém o contador de episódio. |
| Agendadores de grade | `robots/agendador_grade_completa.py`, `robots/agendador_longos_grade.py` | Disparam slots de produção/publicação conforme a grade de canal. | São executores/agendadores; devem ser lidos separadamente do desenho de agentes. |
| Interface de controle | `robots/app_gui.py` | Configurar canais, acionar campanhas, rotinas e operações de publicação. | É a superfície de controle para o usuário, não um agente independente. |

## 3. Os oito agentes especializados

Os agentes são **papéis funcionais** apoiados por módulos Python/JavaScript e perfis por canal. A documentação usa alguns nomes diferentes para o Agente 7; a tabela registra a função comum e assinala a variação.

| # | Papel | Escopo principal | Módulos de referência |
|---:|---|---|---|
| 1 | Estratégia, nicho, país e branding | Identidade, perfil do canal, cores, avatar/banner, SEO e roteamento do conteúdo. | `robots/canais.py`, `robots/app_gui.py` |
| 2 | Radar viral multi-rede | Trends, News, YouTube, Reddit e X; país/idioma/nicho; histórico anti-repetição e reserva de temas. | `robots/radar_temas.py`, `robots/canais.py` |
| 3 | Roteiro, continuidade e curadoria linguística | Ganchos, roteiro viral, fidelidade ao roteiro manual, séries episódicas e idioma do texto. | `robots/roteiro.py`, `robots/roteiro_viral.py`, `robots/canais.py` |
| 4 | Mídia licenciada | Busca/curadoria de mídia livre, B-roll, isolamento por canal/tema e prevenção de homônimos. | `robots/midia_segura.py`, `robots/materiais.py` |
| 5 | Áudio, voz e edição | Edge-TTS, AntonioNeural como padrão principal, elenco multi-voz, trilha e karaokê. | `robots/free_engine.py`, `robots/idioma_textos.py` |
| 6 | Thumbnail e três primeiros frames | Miniatura, safe areas e injeção nos frames 0, 1 e 2 em longos e Shorts. | `robots/free_engine.py`, `robots/shorts_regras.py`, `robots/shorts_maker.py` |
| 7 | Qualidade, compliance, monetização e métricas | Duração, idioma, privacidade, YPP, coleta de desempenho e aprendizado sem IA. | `robots/canais.py`, `robots/desempenho_canais.py`, `robots/aprendizado_roteiro.py` |
| 8 | Publicação, SEO e limpeza segura | OAuth e credencial correta por canal, upload/agendamento e limpeza apenas após confirmação. | `robots/youtube.js`, `robots/integracao_canais.js`, `robots/limpar_publicados.py` |

```mermaid
flowchart TB
    BOSS[Orquestração por canal]
    BOSS --> A1[1 · Estratégia e branding]
    BOSS --> A2[2 · Radar multi-rede]
    BOSS --> A3[3 · Roteiro e continuidade]
    BOSS --> A4[4 · Mídia licenciada]
    BOSS --> A5[5 · Áudio, voz e edição]
    BOSS --> A6[6 · Thumbnail e 3 frames]
    BOSS --> A7[7 · Qualidade, YPP e métricas]
    BOSS --> A8[8 · Publicação e limpeza]
    A1 --> PROFILE[Perfil e configuração do canal]
    A2 --> TOPIC[Tema validado]
    A3 --> SCRIPT[Roteiro/episódio]
    A4 --> ASSETS[Mídia e B-roll]
    A5 --> AUDIO[Voz, trilha e legendas]
    A6 --> VISUAL[Thumbnail e abertura]
    A7 --> GATE[Gate de qualidade]
    A8 --> DELIVERY[Upload, agenda e limpeza confirmada]
```

## 4. Fluxo de produção ponta a ponta

```mermaid
flowchart TD
    TRIGGER[GUI, campanha ou agenda] --> CHANNEL[Resolver canal, idioma e formato]
    CHANNEL --> MANUAL{Tema ou roteiro manual?}
    MANUAL -->|Sim| PRESERVE[Preservar tema e texto do autor]
    MANUAL -->|Não| RADAR[Consultar radar, nicho e histórico anti-repetição]
    RADAR --> TOPIC[Tema aprovado]
    PRESERVE --> SCRIPT[Preparar roteiro/continuidade]
    TOPIC --> SCRIPT
    SCRIPT --> FORMAT{Formato}
    FORMAT -->|Short| SHORT[Shorts 9:16 · 75–120 s]
    FORMAT -->|Longo| LONG[Vídeo 16:9 · 1860–2760 s]
    SHORT --> PARALLEL[Produzir mídia/B-roll e áudio em paralelo]
    LONG --> PARALLEL
    PARALLEL --> THUMB[Curar thumbnail e inserir nos frames 0, 1 e 2]
    THUMB --> RENDER[Renderizar e montar metadados]
    RENDER --> VALIDATE[Validar duração, idioma, assets, thumbnail e arquivos]
    VALIDATE --> PASS{Entrega aprovada?}
    PASS -->|Não| REVIEW[Manter na fila de revisão; não sobrescrever pendências]
    PASS -->|Sim| PUBLISH[Selecionar canal e publicar/agendar com OAuth isolado]
    PUBLISH --> CONFIRM{Publicação confirmada?}
    CONFIRM -->|Não| REVIEW
    CONFIRM -->|Sim| CLEAN[Limpeza manual/forçada somente após confirmação]
    CLEAN --> LEARN[Métricas e aprendizado local sem IA]
    LEARN --> RADAR
```

**Leitura do fluxo:** radar é opcional quando o usuário define tema/roteiro. A rota manual preserva o conteúdo do autor. Os caminhos de revisão e limpeza segura são guardrails documentados; a reconciliação com chamadas realmente ativas no código aparece na seção 8.

## 5. Fences, validação e aprendizado

| Fence | Regra operacional |
|---|---|
| Tema e roteiro | Nunca substituir tema/roteiro manual por sugestão do radar. |
| Canal e credenciais | Resolver canal antes de produzir; usar OAuth/tokens isolados por canal. |
| Duração | Longo: 1860–2760 s. Short: 75–120 s; série contínua: 85–120 s. |
| Thumbnail | Injetar nos frames 0, 1 e 2 em vídeos longos, Shorts v2 e Shorts falantes. |
| Idioma | CTA, badges, cards e textos de interface/arte devem acompanhar o idioma do vídeo; desconhecido cai em inglês. |
| Fila | Falha ou divergência encaminha para revisão sem apagar pendências existentes. |
| Limpeza | Excluir apenas após confirmação real da publicação ou ação manual; não usar timer de 1h/24h. |
| Aprendizado | Métricas YPP/desempenho são coletadas localmente, sem chamada a modelo, e alimentam plano/radar. |

```mermaid
flowchart LR
    INPUT[Canal + tema/roteiro] --> F1{Fences de entrada}
    F1 -->|Canal/idioma corretos| BUILD[Produção]
    F1 -->|Roteiro manual| LOCK[Travar fidelidade autoral]
    LOCK --> BUILD
    BUILD --> F2{Fences de entrega}
    F2 -->|Duração, frames, idioma e arquivos OK| READY[Pronto para aprovação/publicação]
    F2 -->|Qualquer divergência| HOLD[Fila de revisão preservada]
    READY --> UPLOAD[Upload/agendamento]
    UPLOAD -->|Confirmação real| CLEAN[Limpeza permitida]
    UPLOAD -->|Sem confirmação| HOLD
    READY --> METRICS[Métricas locais sem IA]
    METRICS --> PLAN[Aprendizado para planos futuros]
```

## 6. Matriz dos 22 itens

A matriz abaixo separa cada número. Os itens 1–5, 6–10 e 11–19 são agrupados no inventário original; a divisão entre linhas é uma decomposição descritiva dos componentes explicitamente listados, não uma alteração da especificação.

| Item | Escopo separado | Agente(s) / domínio | Módulos principais | Status documentado |
|---:|---|---|---|---|
| 1 | Motor sem custo: processamento/NLP. | A4 + A5 | `robots/free_engine.py` | ✅ incluído no registro 22/22 |
| 2 | Pesquisa e curadoria de mídia licenciada/livre. | A4 | `robots/midia_segura.py`, `robots/materiais.py`, `robots/free_engine.py` | ✅ incluído no registro 22/22 |
| 3 | Voz neural Edge-TTS. | A5 | `robots/free_engine.py`, `robots/canais.py` | ✅ incluído no registro 22/22 |
| 4 | Renderização FFmpeg headless em 1080p. | A4 + A5 | `robots/free_engine.py` | ✅ incluído no registro 22/22 |
| 5 | Pipeline gratuito integrado de mídia, voz e render. | A4 + A5 | `robots/free_engine.py`, `robots/materiais.py` | ✅ incluído no registro 22/22 |
| 6 | Shorts v2 no formato 9:16. | A3 + A6 | `robots/shorts_regras.py`, `robots/shorts_maker.py` | ✅ incluído no registro 22/22 |
| 7 | B-roll no pipeline vertical. | A4 | `robots/shorts_regras.py`, `robots/shorts_maker.py`, `robots/materiais.py` | ✅ incluído no registro 22/22 |
| 8 | Zoom e movimento visual nos Shorts. | A6 | `robots/shorts_regras.py`, `robots/shorts_maker.py` | ✅ incluído no registro 22/22 |
| 9 | Avatar circular reativo ou opção dark/faceless. | A1 + A6 | `robots/canais.py`, `robots/shorts_maker.py` | ✅ incluído no registro 22/22 |
| 10 | Karaokê sincronizado; Shorts de 75–120 s e série contínua de 85–120 s. | A3 + A5 + A7 | `robots/idioma_textos.py`, `robots/shorts_maker.py` | ✅ incluído no registro 22/22 |
| 11 | Registro de múltiplos canais e seletor de identidade. | A1 + A8 | `robots/canais.py`, `content/canais.json`, `robots/app_gui.py` | ✅ incluído no registro 22/22 |
| 12 | Credencial-base e credenciais de canal nomeadas. | A1 + A8 | `robots/canais.py`, `robots/integracao_canais.js`, `robots/youtube.js` | ✅ incluído no registro 22/22 |
| 13 | Tokens OAuth separados por canal. | A8 | `robots/canais.py`, `robots/youtube.js` | ✅ incluído no registro 22/22 |
| 14 | Canal principal genérico; secundários nichados; avatar opcional. | A1 + A8 | `robots/canais.py`, `robots/app_gui.py` | ✅ incluído no registro 22/22 |
| 15 | Isolamento não destrutivo por pasta, canal e idioma. | A5 + orquestração | `robots/canais.py`, `robots/campanha_maker.py`, `robots/idioma_textos.py` | ✅ incluído no registro 22/22 |
| 16 | Mesclagem da fila sem apagar vídeos pendentes. | Orquestração + A8 | `CANAIS.mesclar_fila_revisao()` em `robots/canais.py` | ✅ incluído no registro 22/22 |
| 17 | Publicação por canal e textos em `pt-BR`, `pt-AO`, `en-US`, `es-ES`, `fr-FR`. | A5 + A8 | `robots/app_gui.py`, `robots/campanha_maker.py`, `robots/idioma_textos.py` | ✅ incluído no registro 22/22 |
| 18 | Curadoria de roteiro viral sem sobrescrever tema/roteiro manual. | A2 + A3 | `robots/roteiro.py`, `robots/roteiro_viral.py` | ✅ incluído no registro 22/22 |
| 19 | Radar em cinco redes, filtragem por país/idioma/nicho e sugestor de nichos. | A2 + A3 | `robots/radar_temas.py`, `robots/canais.py` | ✅ incluído no registro 22/22 |
| 20 | Continuidade episódica, persistência e elenco multi-voz; AntonioNeural como voz padrão. | A3 + A5 | `robots/canais.py`, `robots/free_engine.py`, `robots/auto_diario.py` | ⚠️ registro PASSOU; rotina diária atual requer integração real |
| 21 | **21a:** thumbnail nos três primeiros frames; **21b:** fábrica de canal/branding, avatar 800×800, banner 2560×1440/safe area 1546×423 e `--apply-branding`; **21c:** dark mode e seleção; **21d:** memorando multi-IA, hashes e histórico. | A1 + A6 + A7 + Boss | `robots/free_engine.py`, `robots/shorts_regras.py`, `robots/shorts_maker.py`, `robots/canais.py`, `robots/app_gui.py`, `robots/youtube.js`, `robots/auditoria_ia.py` | ✅ incluído no registro 22/22 |
| 22 | Orquestrador central e oito papéis especializados, integrado a campanha, rotina diária e GUI. | A7 + Boss | `robots/orquestrador_agentes.py`, `robots/campanha_maker.py`, `robots/auto_diario.py`, `robots/app_gui.py` | ⚠️ registro PASSOU; integração central precisa reconciliação de código |

## 7. Canais e configuração por canal

| Canal | Nicho e idioma no cadastro atual | Estado |
|---|---|---|
| `jhonatansatiro1` | Mistérios, curiosidades ocultas, enigmas reais e tecnologias proibidas · `pt-BR` | Ativo no registro de auditoria; avatar ligado |
| `jhonatan-diaadia` | Vlog, dia a dia, bastidores e rotina · `pt-BR` | Configurado |
| `spot-the-glitch` | Glitches, mistérios e ilusões de ótica para o mercado dos EUA · `en-US` | Configurado |
| `constelacao-sistemica-terapia` | Constelação sistêmica, terapia, psicologia e cura emocional · `pt-BR` | Configurado |
| `drama-shorts-play` | Mininovelas, dramas intensos e reviravoltas em Shorts · `pt-BR` | Configurado; modo série contínua ligado |

```mermaid
flowchart LR
    SOURCE[content/canais.json] --> PROFILE[perfil_agentes_canal(canal)]
    PROFILE --> ID[Identidade, nicho e branding]
    PROFILE --> GEO[País, região e idioma]
    PROFILE --> CREDS[Credencial, token e YouTube channel ID]
    PROFILE --> ROLES[8 perfis de agente + subagentes]
    PROFILE --> DOMAINS[3 perfis de orquestração por domínio]
    ID --> TARGET[Pipeline configurado para aquele canal]
    GEO --> TARGET
    CREDS --> TARGET
    ROLES --> TARGET
    DOMAINS --> TARGET
```

`perfil_agentes_canal()` deriva as configurações do registro de cada canal e produz dados para oito agentes, subagentes, três perfis de domínio e o campo `MetaOrquestradorSupremo`. O perfil guarda caminhos de credenciais/tokens, não os segredos.

## 8. Status de validação e pontos de reconciliação

### O que os registros dizem

- O último registro de integridade no `CLAUDE.md` e no memorando é `2026-11-30T12:11:34`, status `PASSOU`; o resumo registra a adição de documentação de arquitetura e do mapa multi-agentes.
- O registro explicitamente item a item é anterior: `2026-11-30T11:53:20`, autor `Antigravity/IA`, resumo declarando validação 100% dos 22 itens sem dependências de VM.
- `robots/auditoria_ia.py` calcula hashes SHA-256 dos arquivos monitorados e lê os canais; não executa, por si só, critérios comportamentais dos 22 itens nem testes ponta a ponta.
- `testar_regras.py` declara no próprio docstring que sua cobertura inicial inclui duração, roteiro manual, thumbnail e preservação de canais, e que ainda precisa ser ampliada para os itens 1–22. `testar_idioma.py` está presente. `test_pipeline_completo.py` e `testar_validacao_campanha.py`, embora listados no checklist, não foram encontrados na pasta durante a revisão.

### Diferenças entre mapa arquitetural e código observado

| Ponto | Documentação/registro | Evidência direta no código | Consequência para o status |
|---|---|---|---|
| Orquestrador central | O guia descreve planejamento, checkpoints, validação item a item e pipeline harmonizado. | `robots/orquestrador_agentes.py` define a lista de oito nomes, `preparar_plano_producao(tema, tipo)` e `diagnosticar_harmonia_sistema()`. Não define `validar_entrega_item_a_item()`, `registrar_checkpoint_agente()` ou `executar_pipeline_harmonizado()`. | O mapa mostra a arquitetura pretendida; a execução ponta a ponta não fica provada por esse módulo isoladamente. |
| Hooks dos motores | O mapa mostra o Boss orquestrando motores e gates. | `robots/canais.py::_obter_orquestrador()` e `robots/free_engine.py::_obter_orquestrador()` retornam `None`; `robots/shorts_maker.py` inicializa `_ORQ = None`. Chamadas de planejamento/checkpoint são condicionais e, nesses pontos, ficam inativas. | Item 22 permanece “PASSOU” no registro histórico, mas requer reconciliação/injeção real do orquestrador para confirmar operação. |
| Contrato dos métodos | Documentos mencionam validação e execução harmonizada. | Chamadores de Shorts passam parâmetros adicionais ao planejador; a assinatura atual do planejador aceita apenas `tema` e `tipo`. As chamadas estão protegidas por `try/except`. | Mesmo conectando o objeto, o contrato atual dos métodos precisa ser alinhado. |
| Rotina diária | Item 20 descreve rotina autônoma e continuidade. | `executar_rotina_diaria()` em `robots/auto_diario.py` retorna um objeto de status/enfileiramento; não inicia o pipeline completo. `obter_proximo_episodio_saga()` calcula o próximo episódio. | Continuidade de episódio está representada; automação diária ponta a ponta precisa ser verificada/implementada. |
| Nome do Agente 7 | Os documentos alternam entre “Monetização & YPP”, “Qualidade/Compliance” e “Métricas & Aprendizado”. | `AGENTES_PERFIL_NOMES` usa “Qualidade, Compliance & Monetização”; a classe central usa “Monetização & YPP”. | Padronizar o nome e o escopo oficial do Agente 7 evita divergência entre mapa e código. |

**Conclusão de status:** o projeto tem módulos, perfis e fluxos documentados, e o histórico registra PASSOU e um registro anterior declara 22/22. A leitura estática desta revisão, porém, encontra divergências na ligação entre o orquestrador central e os pontos de produção; por isso, o status do Item 22 e da rotina diária deve ser entendido como **registrado**, não como integração operacional recém-confirmada. Nenhum teste foi executado nesta sessão.

## Fontes

- [Memorando do projeto](MEMORANDO_PROJETO_IA.md)
- [Mapa arquitetural e Living Map multi-agentes](docs/MAPA_ARQUITETURAL_ORQUESTRADOR_MULTI_AGENTES.md)
- [Guia de continuidade](CLAUDE.md)
- [Histórico de auditoria](content/historico-auditoria-ia.json)
- `robots/orquestrador_agentes.py`, `robots/canais.py`, `robots/free_engine.py`, `robots/shorts_maker.py`, `robots/auto_diario.py`, `robots/campanha_maker.py`
- `testar_regras.py`, `testar_idioma.py`
