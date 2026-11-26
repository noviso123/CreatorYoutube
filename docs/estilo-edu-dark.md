# Guia de Estilo — Modelo "Edu Dark" (referência para o video-maker)

Referência analisada: "A Maneira Mais Fácil de Monetizar no YouTube (sem papo de guru)" — canal Edu Dark — 9min46s.
Fonte da análise: transcrição completa + frames amostrados (1 s no vídeo todo, 0,15 s em trechos) + medição de cortes e cores.
Objetivo: servir de especificação única para quem mexer no projeto (Claude e Antigravity).

---

## 1. Números medidos (metas para o nosso vídeo)

| Métrica | Referência | Nosso vídeo hoje | Meta |
|---|---|---|---|
| Mudança visual relevante | 1 a cada **3,4 s** (173 em 586 s) | 1 a cada 10–23 s | **≤ 4 s** |
| Mudanças por minuto | 12–25 (mais no início: 21/17/24/25) | ~4 | **15–20**, mais densas nos 2 primeiros min |
| Velocidade da fala | ~**179 palavras/min** | ~150 (Edge-TTS rate +5%) | rate **+12% a +15%** |
| Cor média da tela | RGB(18,26,33) — azul-noite quase preto | escuro com foto | fundo **#121A21 ~ #0B132B** |
| Momentos vermelhos | raros (~7 em 586 s) | — | vermelho **só para problema/vilão** |
| Duração | 9–10 min | 1:30 | começar com 3–5 min, subir depois |

## 2. Identidade visual

- **Um mascote fixo** (cabeça redonda preta, olhos brancos, boné verde, corpo ciano com brilho). É a "versão desenho" do criador — o mesmo boné verde aparece na thumbnail com o rosto real.
  - Para o nosso canal faceless: usar o avatar do Jhonatan (`jhonatan-avatar.png`) como base de um mascote simples e sempre igual.
- **Cenário fixo**: estúdio escuro, **spotlight vindo de cima**, **chão refletindo** (reflexo do mascote/objetos embaixo).
- **Câmera quase parada**; usa **zoom-in lento** (push-in) em momentos de tensão (ex.: contador de views subindo).
- **Cor = emoção** (aplica no corpo do mascote, na luz e na palavra destacada):
  - Ciano `#22D3EE` → neutro / explicação
  - Dourado `#FFB81C` → destaque, conquista, palavra-chave positiva
  - Vermelho `#EF4444` → problema, dor, vilão (mascote e luz ficam vermelhos — transição de ~0,4 s)
  - Verde `#22C55E` → concluído (✓ do Quest Log)
- **Expressões do mascote**: neutro, sorriso, triste (com lágrima), bravo, assustado. A expressão muda junto com a fala.

## 3. Legendas

- **Máximo 3 palavras** por vez, **MAIÚSCULAS, negrito**, centralizadas.
- Não é transcrição: é o **"título do momento"** ("RINDO DA SUA CARA", "TENTANDO CRESCER", "SEM CHEFE", "MUDOU MUITO").
- **1 palavra colorida** (dourado = positivo, vermelho = negativo) e o resto branco.
- Posição: embaixo, na maioria; **em cima do mascote** quando é uma frase de emoção ("DÓI, NÉ?").
- Entrada: **pop com escala** (~0,2 s: aparece menor e cresce). Saída: **fade** (~0,3 s).

## 4. Ilustração literal (o que se fala, aparece)

Cada frase ganha um **objeto simples** que representa a ideia, ao lado do mascote:
- "3 dias" → monitor com etiqueta "DIA 3"
- "70 visualizações" → card com ícone de olho e **contador animado** (35 → 62 → 69 → 70 em ~0,5 s)
- "algoritmo rindo" → monitor vermelho "ALGORITMO" com rosto rindo + "HA"
- "inscritos fantasmas" → fantasminhas ao redor
- "videogame" → mascote de mago, zumbis verdes, "!" de missão, barra de XP
- "TV da sala / celular / notebook" → os 3 aparelhos lado a lado

Regra: **objetos vetoriais simples, mesmo estilo neon, sem fotos da internet** (isso também elimina o risco de direitos autorais/marcas).

## 5. Transições e animação

- Troca de cena: **dissolve curto (~0,2 s)**, nunca corte seco com transição chamativa.
- Elementos entram com **pop / fade + leve subida**; contadores **contam** até o valor.
- Mudança de clima: a **cor da luz** muda (ciano → vermelho), não o cenário.
- Mascote permanece no lugar entre cenas; muda pose/expressão/acessório.

## 6. Elementos de "jogo" (marca registrada do formato)

- **Quest Log**: painel "ESTE VÍDEO · QUEST LOG" com missões numeradas (01…14), contador "12/14", ✓ verde nas concluídas, ⭐ na missão atual.
- Aparece ao longo do vídeo e **completo no final** com a pergunta "QUANTAS MISSÕES?".
- Barra de XP / "!" de missão em cenas de virada.

## 7. Roteiro (o método que o próprio vídeo ensina)

1. **Gancho (0–40 s)**: dor concreta e familiar, sem "fala galera / deixa o like".
   Responde uma pergunta só: *por que a pessoa deveria ficar?*
   Ex.: "Você passa 3 dias fazendo um vídeo… e acorda com 70 visualizações."
2. **Empatia + promessa**: "eu já passei por isso… vou te mostrar o que funciona, sem enrolação".
3. **Várias pequenas missões** (cada uma ~30–60 s): **problema → resposta**, depois o próximo.
   Nunca prometer no início e só entregar no fim.
4. **Uma analogia do dia a dia a cada 20–30 s** (humor leve):
   "pagar a padaria com cheque", "fila de banco no dia 5", "lambari no oceano", "trocar calota de carro sem motor".
5. **Linguagem**: "você", frases curtas, perguntas retóricas ("Dói, né?", "Cadê a missão?").
6. **Resumo final** retomando as missões + CTA leve (comunidade/descrição), sem pedir like no início.

Estrutura usada no vídeo de referência (14 missões):
gancho 70 views → conselho velho → consistência → inscrito ≠ view → o que o YouTube quer → sistema antigo →
grupos de teste → clicar e assistir → YouTube = videogame → sem missão? crie → o vídeo importa → vídeo é áudio →
gancho = tutorial → várias missões.

## 8. Thumbnail

- **Contraste com o vídeo**: thumbnail **clara/branca**, vídeo escuro.
- Título de **3–4 palavras** enorme, **1 palavra em verde** ("Monetize em **3 dias**").
- Elemento de prova (gráfico subindo), **seta preta desenhada** apontando, pessoa apontando.
- Faceless: substituir a pessoa pelo mascote grande apontando.

## 9. Áudio (o que deu para medir)

- Voz falada, ritmo rápido (~179 ppm), tom de conversa.
- Trilha contínua em volume baixo (graves presentes por baixo da voz); marcações "[música]" nas viradas
  (início do tutorial, entre missões, CTA final) → subir a música ~1–2 s nesses pontos.
- Não foi possível ouvir efeitos sonoros com precisão; recomendado: "pop" na entrada de elementos,
  "ding" no ✓ do Quest Log, "whoosh" em transição de cena.

## 10. O que muda no nosso projeto (prioridade)

1. **Roteiro** (`robots/text.js` + etapa de roteiro): sair de "frase da Wikipedia + bordão de Ato" para
   gancho de dor + missões problema/resposta + analogias + resumo; gerar a lista do Quest Log automaticamente.
2. **Visual** (`robots/free_engine.py`): mascote fixo + spotlight + chão refletindo; objetos simples por frase;
   1 mudança a cada ≤ 4 s; cor por emoção; legenda de 3 palavras com pop.
3. **Imagens da web** passam a ser exceção (só Wikimedia CC, dentro de um "card" na cena), não a base do vídeo.
4. **Voz**: Edge-TTS rate +12%~15%; efeitos pop/ding/whoosh; trilha com picos nas viradas.
5. **Thumbnail** clara com 3–4 palavras e mascote apontando.
