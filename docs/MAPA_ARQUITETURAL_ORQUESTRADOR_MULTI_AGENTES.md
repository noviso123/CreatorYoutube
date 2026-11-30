# 🏛️ Mapa Arquitetural & Orquestração Multi-Agentes (Creator Youtube)

> **Modelo Operacional Inspirado no Mobius Control / The Office:**  
> Um Orquestrador Central ("The Boss") coordenando 8 agentes operacionais autônomos, esteiras de validação e publicação segura para os 5 canais do ecossistema.

---

## 🏢 Visão Geral: "The Office" de Agentes Especializados

```mermaid
flowchart TD
    subgraph BOSS["👑 ORQUESTRADOR CENTRAL (The Boss)"]
        O["robots/orquestrador_agentes.py<br/><b>Orquestrador Central Multi-Agentes</b><br/>• Distribuição de tarefas<br/>• Verificação de harmonia<br/>• Controle de execução nativa host"]
    end

    subgraph AGENTS["👥 OS 8 AGENTES ESPECIALIZADOS (Mesas de Trabalho)"]
        direction TB
        A1["🎨 <b>Agente 1: Estratégia & Branding</b><br/>robots/canais.py<br/>• Identidade visual e paletas<br/>• Banners 2560x1440 / Avatar 800x800<br/>• Metadados e SEO canônico"]
        
        A2["📡 <b>Agente 2: Radar de Tendências</b><br/>robots/radar_temas.py<br/>• Monitoramento 5 redes (X, Reddit, Trends, News, YT)<br/>• Detecção de picos de interesse<br/>• Filtro anti-repetição 60 dias"]
        
        A3["✍️ <b>Agente 3: Roteiro & Continuidade</b><br/>robots/roteiro.py & roteiro_viral.py<br/>• Ganchos hipnóticos nos 3 primeiros segundos<br/>• Gestão de séries contínuas (Ep. 1 -> Ep. N)<br/>• Preservação literal de roteiro manual"]
        
        A4["🛡️ <b>Agente 4: Mídia & Licenciamento</b><br/>robots/midia_segura.py & materiais.py<br/>• Coleta de B-roll e imagens licenciadas<br/>• Curadoria estrita contra falsos editoriais<br/>• Isolamento de assets por canal/tema"]
        
        A5["🎙️ <b>Agente 5: Áudio & Karaokê</b><br/>robots/idioma_textos.py<br/>• Narração neural pt-BR-AntonioNeural<br/>• Elenco multi-voz (vilão, narrador, jovem)<br/>• Legendas sincronizadas estilo Pop Karaokê"]
        
        A6["🖼️ <b>Agente 6: Thumbnail & 3 Frames</b><br/>robots/free_engine.py & shorts_regras.py<br/>• Curadoria de miniatura de alta conversão<br/>• Injeção obrigatória nos frames 0, 1 e 2<br/>• Resolução e Safe Areas respeitadas"]
        
        A7["📊 <b>Agente 7: Métricas & Aprendizado (Sem IA)</b><br/>robots/desempenho_canais.py & aprendizado_roteiro.py<br/>• Coleta de views, inscritos e horas YPP<br/>• Retroalimentação de arquétipos vencedores<br/>• Zero consumo de tokens/cotas externas"]
        
        A8["🚀 <b>Agente 8: Publicação & Limpeza Segura</b><br/>robots/youtube.js & limpar_publicados.py<br/>• OAuth com tokens isolados por canal<br/>• Agendamento via publishAt<br/>• Limpeza forçada estrita pós-confirmação"]
    end

    subgraph CHANNELS["📺 OS 5 CANAIS DA GRADE (content/canais.json)"]
        C1["<b>Canal 1: jhonatansatiro1</b><br/>(Mistérios, Arquivos Ocultos, Enigmas & Tecnologias)"]
        C2["<b>Canal 2: jhonatan-diaadia</b><br/>(Vlogs, Rotina, Produtividade & Lifestyle)"]
        C3["<b>Canal 3: spot-the-glitch</b><br/>(Desafios Visuais, Ilusões de Ótica & QI)"]
        C4["<b>Canal 4: constelacao-sistemica-terapia</b><br/>(Terapia Sistêmica, Família & Inteligência Emocional)"]
        C5["<b>Canal 5: drama-shorts-play</b><br/>(Mininovelas, Dramas & Histórias em Série)"]
    end

    O --> A1
    O --> A2
    O --> A3
    O --> A4
    O --> A5
    O --> A6
    O --> A7
    O --> A8

    A8 --> C1
    A8 --> C2
    A8 --> C3
    A8 --> C4
    A8 --> C5
```

---

## 🗺️ The Living Map: Fluxo de Comunicação & Execução Ponta a Ponta

```mermaid
sequenceDiagram
    autonumber
    actor User as 👤 Usuário / Gatilho
    participant Boss as 👑 Orquestrador Central
    participant Radar as 📡 Agente 2 (Radar)
    participant Writer as ✍️ Agente 3 (Roteiro)
    participant AudioMedia as 🎬 Agentes 4 e 5 (Mídia + Áudio)
    participant Thumb as 🖼️ Agente 6 (Thumbnail)
    participant Engine as ⚙️ Motor Local (FFmpeg/Python)
    participant Checks as 🛡️ Fences & Linha de Verificação
    participant YT as 📺 Agente 8 (YouTube OAuth)

    User->>Boss: Solicita rodada de produção (Shorts ou Longo)
    Boss->>Radar: Consulta tendências ativas e histórico anti-repetição
    Radar-->>Boss: Retorna tema validado sem colisão de 60 dias
    Boss->>Writer: Dispara geração de roteiro e continuidade de série
    Writer-->>Boss: Roteiro estruturado (Duração: Shorts 75-120s / Longo 1860-2760s)
    
    par Mídia e Áudio Paralelos
        Boss->>AudioMedia: Gera voz neural (AntonioNeural + elenco)
        Boss->>AudioMedia: Coleta B-roll e imagens licenciadas
    end
    AudioMedia-->>Boss: Áudios gerados + Assets validados

    Boss->>Thumb: Gera thumbnail e extrai frames 0, 1 e 2
    Thumb-->>Boss: Miniatura injetada pronta

    Boss->>Engine: Renderização nativa local sem VM (FFmpeg 1080p)
    Engine-->>Boss: Vídeo MP4 gerado com sucesso

    Boss->>Checks: Teste de regras (testar_regras.py & testar_idioma.py)
    alt Regras Aprovadas (100% OK)
        Checks-->>Boss: ✅ Liberação de publicação
        Boss->>YT: Upload seguro no canal correspondente (tokens isolados)
        YT-->>User: 🚀 Publicado/Agendado no YouTube com sucesso
    else Falha ou Divergência
        Checks-->>Boss: ❌ Bloqueio preventivo
        Boss-->>User: Alerta de revisão (Mantido na fila sem sobrescrever)
    end
```

---

## 🛡️ Camada de Proteção e Fences (Safety Guardrails)

Inspirado nos "Fences" e verificadores independentes de arquiteturas autônomas resilientes:

```mermaid
graph LR
    subgraph INGRESS["📥 Entradas & Configuração"]
        I1["content/canais.json<br/>(Fonte Canônica)"]
        I2["Roteiro do Autor / Tema"]
    end

    subgraph FENCES["🚧 Fences de Segurança"]
        F1["<b>Fence de Canais:</b><br/>Proibido alterar IDs, canais ou tokens sem comando explícito"]
        F2["<b>Fence de Duração:</b><br/>Shorts < 75s ou > 120s = Rejeitado<br/>Longos fora de 1860-2760s = Rejeitado"]
        F3["<b>Fence de Terminal:</b><br/>Execução nativa no host local<br/>(Zero VM / Zero Hyper-V)"]
        F4["<b>Fence de Limpeza:</b><br/>Somente remove arquivos após confirmação real da API"]
    end

    subgraph EGRESS["📤 Saída Validada"]
        E1["Suíte de Testes (testar_regras.py)"]
        E2["Auditoria SHA-256 (robots/auditoria_ia.py)"]
        E3["Publicação no YouTube Data API"]
    end

    INGRESS --> FENCES
    FENCES --> EGRESS
```

---

## 📋 Matriz Executiva dos 22 Itens Operacionais

| Bloco | Itens | Agente Responsável | Módulos Principais | Regra de Ouro Aplicada |
| :--- | :---: | :--- | :--- | :--- |
| **Núcleo Gratuito** | **1 a 5** | Agente 4 (Mídia) & Agente 5 (Áudio) | `robots/free_engine.py`, `robots/materiais.py` | Motor 100% gratuito, Edge-TTS local, FFmpeg headless. |
| **Formato Shorts** | **6 a 10** | Agente 3 (Roteiro) & Agente 6 (Thumb) | `robots/shorts_regras.py`, `robots/shorts_maker.py` | Duração 75–120s contínua, legenda estilo Pop Karaokê. |
| **Multi-Canal** | **11 a 14** | Agente 1 (Branding) & Agente 8 (Upload) | `robots/canais.py`, `content/canais.json` | 5 canais preservados, credenciais e tokens estritamente isolados. |
| **Fluxo & Idiomas** | **15 a 17** | Agente 5 (Áudio) & Orquestrador | `robots/idioma_textos.py`, `robots/campanha_maker.py` | Fila sem sobrescrita, textos e CTAs dinâmicos por país. |
| **Radar & Roteiro** | **18 a 19** | Agente 2 (Radar) & Agente 3 (Roteiro) | `robots/radar_temas.py`, `robots/roteiro_viral.py` | Curadoria viral em 5 redes, fidelidade ao roteiro manual. |
| **Séries & Vozes** | **20** | Agente 3 (Roteiro) & Agente 5 (Áudio) | `robots/auto_diario.py`, `content/series_continuidade/` | Sequência episódica contínua, AntonioNeural como voz principal. |
| **Thumbnails** | **21a** | Agente 6 (Thumbnail) | `robots/free_engine.py`, `robots/shorts_regras.py` | Injeção obrigatória nos 3 primeiros frames (`0, 1, 2`). |
| **Branding & GUI** | **21b, 21c** | Agente 1 (Branding) | `robots/canais.py`, `robots/app_gui.py` | Fábrica de banners/avatares, Dark Mode sem bug de seleção. |
| **Auditoria & Agentes**| **21d, 22** | Agente 7 (Métricas) & The Boss | `robots/auditoria_ia.py`, `robots/orquestrador_agentes.py` | Hashes SHA-256 autoalimentados, 8 agentes coordenados. |

---

> [!NOTE]
> Este artefato serve como a referência visual definitiva de engenharia de software para o projeto. Ele espelha com fidelidade o design de sistemas multi-agentes autônomos em esteiras contínuas de entrega.
