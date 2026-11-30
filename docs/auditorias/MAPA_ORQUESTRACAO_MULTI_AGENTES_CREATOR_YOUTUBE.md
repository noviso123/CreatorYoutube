# Mapa Arquitetural & Orquestração Multi-Agentes — Creator Youtube

**Fonte de canais:** `content/canais.json`  
**Fonte da matriz:** `MEMORANDO_PROJETO_IA.md` · Itens 1–22  
**Atualizado:** 30/11/2026

> Guia visual interativo: a versão Artefato renderiza Mermaid no painel lateral; este Markdown preserva os diagramas-fonte.

## 1. Modelo visual “The Office” — oito mesas de trabalho

O desenho representa um Orquestrador Central (“The Boss”) coordenando oito mesas. O perfil de canal vem de `content/canais.json`; cada execução deve usar o canal escolhido, sem cruzar identidade, idioma, mídia ou tokens.

```mermaid
flowchart TD
    CFG["content/canais.json<br/>Fonte canônica dos 5 canais"] --> BOSS["THE BOSS<br/>Orquestrador Central"]
    BOSS --> PROFILE["perfil_agentes_canal(canal)<br/>Configuração por canal"]
    PROFILE --> TEAM_A
    PROFILE --> TEAM_B

    subgraph OFFICE["THE OFFICE · 8 MESAS DE TRABALHO"]
        direction LR
        subgraph TEAM_A["Editorial e curadoria · A1–A4"]
            direction TB
            A1["A1 · Estratégia"]
            A2["A2 · Radar"]
            A3["A3 · Roteiro"]
            A4["A4 · Mídia"]
        end
        subgraph TEAM_B["Produção e entrega · A5–A8"]
            direction TB
            A5["A5 · Áudio"]
            A6["A6 · Thumbnail"]
            A7["A7 · Qualidade/YPP"]
            A8["A8 · Publicação"]
        end
    end

    subgraph CHANNELS["SAÍDA · 5 CANAIS CADASTRADOS"]
        direction TB
        C1["jhonatansatiro1"]
        C2["jhonatan-diaadia"]
        C3["spot-the-glitch"]
        C4["constelacao-sistemica-<br/>terapia"]
        C5["drama-shorts-play"]
    end
    A8 -->|Publicar no canal selecionado| C1
    A8 --> C2
    A8 --> C3
    A8 --> C4
    A8 --> C5
```

| Mesa | Responsabilidade | Subagentes/foco | Módulos de referência |
|---|---|---|---|
| **A1 — Estratégia & Branding** | Identidade, nicho, país, perfil, cores, avatar/banner, SEO e roteamento. | Nicho/país, branding, roteamento. | `robots/canais.py`, `robots/app_gui.py` |
| **A2 — Radar de Tendências** | Detectar temas por país/idioma/nicho nas cinco redes e bloquear repetição. | Trends/News, redes sociais, anti-repetição. | `robots/radar_temas.py`, `robots/canais.py` |
| **A3 — Roteiro & Continuidade** | Criar/curar roteiro, ganchos e episódios; preservar texto manual. | Gancho, curadoria linguística, duração/fontes. | `robots/roteiro.py`, `robots/roteiro_viral.py`, `robots/auto_diario.py` |
| **A4 — Mídia & Licenciamento** | Buscar e organizar B-roll/imagens livres, evitar homônimos e separar assets. | Openverse/Pexels/Wikimedia, anti-homônimo, mídia social. | `robots/midia_segura.py`, `robots/materiais.py` |
| **A5 — Áudio & Karaokê** | Voz neural, elenco multi-voz, trilha, ritmo e legendas sincronizadas. | Voz, trilha, karaokê. | `robots/free_engine.py`, `robots/idioma_textos.py` |
| **A6 — Thumbnail & 3 Frames** | Curar miniatura, safe areas e inserção nos frames 0, 1 e 2. | Composição, 3 frames, auditoria visual. | `robots/free_engine.py`, `robots/shorts_regras.py`, `robots/shorts_maker.py` |
| **A7 — Qualidade, Compliance & Monetização** | Duração, idioma, privacidade, YPP e sinais de desempenho/aprendizado. | Compliance, ritmo/duração, autocura. | `robots/canais.py`, `robots/desempenho_canais.py`, `robots/aprendizado_roteiro.py` |
| **A8 — Publicação, SEO & Limpeza** | Credencial/token do canal, upload/agendamento e limpeza só após confirmação. | SEO, upload, limpeza. | `robots/youtube.js`, `robots/integracao_canais.js`, `robots/limpar_publicados.py` |

**Canais conectados pelo cadastro atual:** `jhonatansatiro1` (ativo), `jhonatan-diaadia`, `spot-the-glitch`, `constelacao-sistemica-terapia` e `drama-shorts-play`. O caminho para o Agente 8 termina no canal selecionado; as cinco ligações representam destinos possíveis, não publicação simultânea obrigatória.

## 2. The Living Map — comunicação sequencial ponta a ponta

```mermaid
sequenceDiagram
    autonumber
    actor User as Usuário / Gatilho
    participant Boss as Orquestrador Central - The Boss
    participant Config as Perfil do canal
    participant Radar as Agente 2 - Radar
    participant Writer as Agente 3 - Roteiro
    participant Media as Agente 4 - Mídia
    participant Audio as Agente 5 - Áudio
    participant Thumb as Agente 6 - Thumbnail
    participant Engine as Motor local - Python / FFmpeg
    participant Fences as Fences de verificação
    participant YT as Agente 8 - YouTube OAuth

    User->>Boss: Solicita Short ou vídeo longo
    Boss->>Config: Resolver canal, país, idioma, credencial e formato
    Config-->>Boss: Perfil e regras específicas do canal
    alt Tema/roteiro enviado pelo usuário
        Boss->>Writer: Encaminhar texto manual sem trocar tema
        Writer-->>Boss: Estrutura preservando a autoria
    else Tema automático
        Boss->>Radar: Buscar tendência por país/idioma/nicho
        Radar-->>Boss: Tema validado sem repetição recente
        Boss->>Writer: Criar roteiro/continuidade a partir do tema
        Writer-->>Boss: Roteiro e duração-alvo
    end
    par Coleta de mídia
        Boss->>Media: Buscar B-roll e imagens licenciadas
        Media-->>Boss: Assets organizados e validados
    and Produção de áudio
        Boss->>Audio: Gerar voz, elenco, trilha e karaokê
        Audio-->>Boss: Áudio e legendas sincronizadas
    end
    Boss->>Thumb: Curar thumbnail e preparar frames 0, 1 e 2
    Thumb-->>Boss: Miniatura e abertura prontas
    Boss->>Engine: Renderizar nativamente no host Windows, sem VM
    Engine-->>Boss: MP4 e metadados preparados
    Boss->>Fences: Conferir canal, duração, idioma, mídia, frames e arquivos
    alt Fences aprovadas
        Fences-->>Boss: Entrega liberada
        Boss->>YT: Upload/agendamento com credencial e token do canal selecionado
        YT-->>User: URL/estado de publicação ou agendamento
    else Falha ou divergência
        Fences-->>Boss: Bloquear publicação e preservar pendência
        Boss-->>User: Solicitar revisão sem sobrescrever a fila
    end
```

O fluxo representa a comunicação arquitetural documentada. Mídia e áudio podem trabalhar em paralelo; validação vem antes do upload; roteiro manual tem precedência sobre o radar.

## 3. Fences de segurança e proteção

```mermaid
graph LR
    subgraph INGRESS["Entradas protegidas"]
        CHANNELS["content/canais.json<br/>5 IDs e perfis"]
        AUTHOR["Tema e roteiro do autor"]
        FORMAT["Formato e idioma do vídeo"]
    end

    subgraph FENCES["Fences obrigatórias"]
        F1["F1 · Canais<br/>Não alterar IDs, perfis ou tokens sem comando explícito"]
        F2["F2 · Duração<br/>Shorts 75–120 s<br/>Longos 1860–2760 s"]
        F3["F3 · Execução nativa<br/>Host Windows · zero VM/Hyper-V"]
        F4["F4 · Fidelidade autoral<br/>Não substituir tema/roteiro manual"]
        F5["F5 · Limpeza<br/>Só após publicação confirmada ou ação manual"]
    end

    subgraph EGRESS["Saídas verificadas"]
        TESTS["Testar regras e idioma"]
        HASH["Auditoria SHA-256"]
        UPLOAD["YouTube Data API<br/>canal selecionado"]
        REVIEW["Fila de revisão<br/>pendências preservadas"]
    end

    CHANNELS --> F1
    FORMAT --> F2
    AUTHOR --> F4
    F1 --> F2
    F2 --> F3
    F3 --> F4
    F4 --> F5
    F5 --> TESTS
    TESTS --> HASH
    HASH -->|Aprovado| UPLOAD
    HASH -->|Divergência| REVIEW
```

**Critérios explícitos:** Shorts de 75–120 segundos; vídeos longos de 1860–2760 segundos; execução no Windows nativo, sem VM/Hyper-V; preservação dos cinco canais; exclusão somente após confirmação real. O fence Windows é uma exigência de arquitetura e precisa ser validado no host antes de uma execução real.

## 4. Matriz dos 22 itens operacionais

O memorando agrupa os itens 1–5, 6–10, 11–14, 15–17 e 18–19. Para atender à leitura item a item, as linhas abaixo decompõem os componentes citados no escopo; essa separação é editorial e não cria novos critérios de aceitação. “Agente responsável” identifica a mesa principal e colaboradores por função; a matriz executiva do mapa associa os blocos maiores a seus coordenadores.

| Item | Escopo do memorando | Agente(s) responsável(is) | Módulos indicados |
|---:|---|---|---|
| 1 | Processamento/NLP no motor gratuito. | A3 + A5 · coordenação do bloco A4/A5 | `robots/free_engine.py` |
| 2 | Busca de mídia licenciada Wikimedia/Commons. | A4 | `robots/free_engine.py`, `robots/midia_segura.py`, `robots/materiais.py` |
| 3 | Narração Edge-TTS local. | A5 | `robots/free_engine.py`, `robots/canais.py` |
| 4 | Render headless 1080p via FFmpeg. | A5 · apoio A4 | `robots/free_engine.py` |
| 5 | Integração do núcleo gratuito ponta a ponta. | A4 + A5 | `robots/free_engine.py`, `robots/materiais.py` |
| 6 | Shorts v2 vertical 9:16. | A3 + A6 | `robots/shorts_regras.py`, `robots/shorts_maker.py` |
| 7 | B-roll licenciado no fluxo de Shorts. | A4 · coordenação A3/A6 | `robots/shorts_regras.py`, `robots/shorts_maker.py`, `robots/midia_segura.py` |
| 8 | Zoom e movimento visual nos Shorts. | A6 | `robots/shorts_regras.py`, `robots/shorts_maker.py` |
| 9 | Avatar circular reativo ou alternativa dark/faceless. | A1 + A6 | `robots/shorts_maker.py`, `robots/canais.py` |
| 10 | Legenda karaokê e durações: Shorts 75–120 s; série contínua 85–120 s. | A5 + A7 · apoio A3 | `robots/shorts_regras.py`, `robots/shorts_maker.py`, `robots/idioma_textos.py` |
| 11 | Registro multi-canal com credencial-base comum. | A1 + A8 | `robots/canais.py`, `robots/youtube.js`, `content/canais.json` |
| 12 | Tokens OAuth isolados por canal. | A8 | `robots/canais.py`, `robots/youtube.js`, `robots/integracao_canais.js` |
| 13 | Canal principal genérico e canais secundários nichados. | A1 | `robots/canais.py`, `content/canais.json` |
| 14 | Avatar opcional por canal. | A1 + A6 | `robots/canais.py`, `robots/app_gui.py`, `robots/shorts_maker.py` |
| 15 | Isolamento não destrutivo de conteúdo por pasta/idioma. | A5 + Boss | `robots/canais.py`, `robots/app_gui.py`, `robots/campanha_maker.py`, `robots/idioma_textos.py` |
| 16 | Mesclar fila de revisão sem sobrescrever pendências. | Boss + A7 | `robots/canais.py` · `mesclar_fila_revisao()` |
| 17 | Seletor de canal na publicação e idiomas `pt-BR`, `pt-AO`, `en-US`, `es-ES`, `fr-FR`. | A5 + A8 + Boss | `robots/app_gui.py`, `robots/campanha_maker.py`, `robots/idioma_textos.py` |
| 18 | Curadoria viral e fidelidade absoluta ao tema/roteiro manual. | A2 + A3 | `robots/text.js` (referência do memorando), `robots/roteiro_viral.py`, `robots/roteiro.py` |
| 19 | Radar X, Reddit, Google News, Google Trends e YouTube por país/idioma; sugestor de nichos. | A2 + A1 | `robots/radar_temas.py`, `robots/canais.py` |
| 20 | Séries episódicas contínuas, persistência e elenco multi-voz; AntonioNeural como voz padrão. | A3 + A5 | `robots/canais.py`, `robots/free_engine.py`, `robots/auto_diario.py`, `content/series_continuidade/` |
| 21 | **21a:** thumbnail nos frames 0–2; **21b:** fábrica de canal, branding, avatar 800×800, banner 2560×1440/safe area 1546×423 e `--apply-branding`; **21c:** dark mode; **21d:** memorando multi-IA, hashes e histórico. | A6 (21a), A1 (21b–c), A7 + Boss (21d) | `robots/free_engine.py`, `robots/shorts_regras.py`, `robots/shorts_maker.py`, `robots/canais.py`, `robots/app_gui.py`, `robots/youtube.js`, `robots/auditoria_ia.py` |
| 22 | Orquestrador central com oito agentes, integrado à campanha, rotina diária e GUI. | The Boss + A7; mobiliza A1–A8 | `robots/orquestrador_agentes.py`, `robots/campanha_maker.py`, `robots/auto_diario.py`, `robots/app_gui.py` |

**Leitura dos blocos:** itens 1–5 = Núcleo Gratuito (A4/A5); 6–10 = Shorts (A3/A6, com especialistas de mídia/áudio); 11–14 = Multi-Canal (A1/A8); 15–17 = Fluxo & Idiomas (A5/Boss); 18–19 = Radar & Roteiro (A2/A3); 20 = Séries & Vozes (A3/A5); 21a = Thumbnail (A6), 21b–c = Branding/GUI (A1), 21d e 22 = Auditoria/Agentes (A7/Boss).

## Notas de leitura e estado de validação

- O mapa visual expressa a arquitetura pretendida no `MEMORANDO_PROJETO_IA.md` e em `docs/MAPA_ARQUITETURAL_ORQUESTRADOR_MULTI_AGENTES.md`. Os diagramas são Mermaid editável neste Markdown e renderizado na versão HTML do Artefato.
- A cerca “Windows nativo, sem VM/Hyper-V” está documentada como requisito operacional. Este Artefato não executou produção, render ou teste do host; a garantia precisa ser validada no ambiente Windows de execução.
- O histórico do projeto registra uma declaração `22/22 PASSOU` às `2026-11-30T11:53:20`; o registro posterior `2026-11-30T12:11:34` registra integridade aprovada e a adição do mapa arquitetural. Nenhuma nova suíte foi executada para este mapa.
- A implementação atual deve ser reconciliada com a visão: o módulo central lista oito papéis e contém planejamento/diagnóstico básicos, enquanto alguns hooks de orquestração nos motores retornam `None` e métodos de validação/checkpoint citados no guia não aparecem no módulo central. O diagrama não deve ser interpretado sozinho como prova de execução em runtime.
- O Item 18 do memorando referencia `robots/text.js`; esse arquivo não foi encontrado no diretório `robots` durante a preparação. A referência foi preservada por fidelidade à matriz e deve ser alinhada ao módulo de roteiro vigente.
