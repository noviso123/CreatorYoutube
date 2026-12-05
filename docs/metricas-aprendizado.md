# Métricas + Aprendizado — ciclo fechado (2026-12-05)

O projeto agora lê o **YouTube Analytics** e transforma o desempenho real em
**regras aprendidas por canal**, que os agentes usam nos próximos vídeos.
Tudo determinístico (regras, templates e bancos locais em Python) — nenhuma
API nova de IA, nenhuma chave nova.

## O ciclo

```
YouTube Analytics --(1)--> content/desempenho-canais.json
                              --(2)--> content/aprendizado-canais.json
                                          --(3)--> agentes (radar, roteiro,
                                                     estrategia, thumbnail)
```

1. **Coleta** — `node robots/analytics_youtube.js --atualizar [--canal <id>] [--janela 28|90]`
   (`--dry-run` mostra token/escopo sem rede; `--mock` gera dados fictícios
   para testar o pipeline). Por canal com token: totais 28d/90d, por vídeo
   90d (views, minutos assistidos, duração média, % média assistida,
   likes, comentários, compartilhamentos, inscritos) e série diária 28d.
   Enriquece com título/duração via Data API e tema/tipo do histórico local
   (join por `videoId`). A janela fecha 2 dias atrás (atraso ~48h do Analytics).
2. **Aprendizado** — `python robots/aprendizado_roteiro.py`
   Gera `content/aprendizado-canais.json` por canal: vencedor = vídeo com
   views ≥ 2x a mediana do canal; fraco = ≤ 0,5x (mín. 3 vídeos com views).
   Regras: `evitar_temas` (temas normalizados dos fracos — nunca um tema que
   também deu vencedor), `angulos_vencedores` (prefixo mais comum dos
   vencedores), `ganchos_vencedores` / `titulos_modelo` (modelos com `{tema}`,
   só quando o tema aparece no título), `headlines_modelo` (modelos com
   `{curto}` — tema curto do vídeo novo), `duracao_ideal_seg` (faixa
   [mín, máx] observada nos vencedores, sem clamp ao playbook),
   `melhores_dias_semana` (soma de views por dia da semana, 28d).
3. **Uso nos agentes** — o orquestrador (`robots/agentes/orquestrador.py`)
   carrega o aprendizado e injeta em `entrada["aprendizado"]`:
   - **radar**: filtra temas de baixo desempenho; prioriza ângulos
     vencedores (só os que existem no vocabulário do radar);
   - **roteiro**: substitui o bloco gancho do Short por modelo aprendido
     (só se o texto formatado tem 4–12 palavras);
   - **estrategia**: antepõe os títulos-modelo aprendidos (limitados a 50
     caracteres pelo `_limitar_titulo` existente);
   - **thumbnail**: usa a headline-modelo aprendida (`{curto}` formatado).
   - `robots/roteiro.py:gerar_roteiro_short(..., aprendizado=None)` aplica
     o gancho aprendido no Bloco 1 — SÓ no caminho dos agentes; o caminho
     manual (`text_file`) tem fidelidade 100% ao texto do usuário e não toca
     no aprendizado. `robots/shorts_maker.py` lê `VIDEO_MAKER_APRENDIZADO`
     e passa o aprendizado (padrão ligado; `"0"` ignora).
   - O banco `robots/agentes/bancos/aprendizado.py` tem fallback gracioso:
     sem o arquivo, os agentes funcionam exatamente como antes.

## Arquivos

| Arquivo | Papel |
|---|---|
| `robots/analytics_youtube.js` | Leitor do Analytics v2 + Data API (reusa o OAuth/refresh de `youtube.js` / `integracao_canais.js`) |
| `robots/desempenho_canais.py` | Camada de dados: lê desempenho + histórico, join por `videoId`, mediana/resumo |
| `robots/aprendizado_roteiro.py` | Camada de regras: gera `aprendizado-canais.json` |
| `robots/agentes/bancos/aprendizado.py` | Banco que os agentes consomem (cache por mtime, nunca quebra sem o arquivo) |
| `robots/analise_metricas.py` | Estendido: seção de desempenho + R8 (vencedores/fracos reais) e R9 (aprendizado ausente/desatualizado); R7 só dispara sem dados |
| `robots/_testes/test_aprendizado.py` | Testes Python (17): dados, regras, banco, orquestrador, analise_metricas |
| `robots/_testes/test_analytics_youtube.js` | Testes Node (8): parser, classificação de erro, `consultarCanal` e `atualizar` com mock |
| `content/desempenho-canais.json` | Estado local (gitignore) — NÃO vai ao GitHub |
| `content/aprendizado-canais.json` | Estado local (gitignore) — NÃO vai ao GitHub |

## Como atualizar (rotina)

```bash
node robots/analytics_youtube.js --atualizar   # 1. coleta (só leitura)
python robots/aprendizado_roteiro.py           # 2. regenera as regras
python robots/analise_metricas.py              # 3. relatório com R8/R9
```

Recomendado: rodar 1x por semana (os dados do Analytics têm ~48h de atraso).
O aprendizado com mais de 30 dias é marcado `desatualizado` (informativo —
os dados antigos continuam valendo).

## Ligar/desligar

- Variável `VIDEO_MAKER_APRENDIZADO`: `"1"` (padrão) aplica, `"0"` ignora.
  É o mesmo padrão do checkbox "Aprendizado" da GUI
  (`robots/app_gui.py`, `aprendizado_ia`, padrão ligado).
- O orquestrador também aceita `OrquestradorCentral(canal, usar_aprendizado=False)`.
- `free_engine.py` NÃO foi ligado nesta iteração: seu `_obter_orquestrador()`
  retorna None por decisão anterior e o roteiro longo nasce de outro caminho
  (o kwarg de `gerar_roteiro_short` cobre o fluxo de Shorts, que é o usado
  por `shorts_maker.py`).

## Limites (honestos)

- **Sem CTR por vídeo**: a API do Analytics não expõe CTR por vídeo. O
  aprendizado usa views, retenção (% média assistida), duração média e
  engajamento — nunca CTR.
- **Sem melhores horários**: a API não tem dimensão de hora. Os horários
  sugeridos vêm de `content/canais.json` (campo `horarios` do canal); só
  os melhores DIAS da semana vêm do Analytics.
- **Sem dados, sem aprendizado**: canal sem métricas (sem token, escopo
  ausente ou token inválido) gera estrutura vazia e os agentes seguem sem
  preferências — nunca quebram e nunca inventam regras.
- **Amostra pequena**: com poucos vídeos, a mediana é instável; o mínimo
  é 3 vídeos com views para gerar vencedores/fracos.
- **Tema ≠ causa**: um tema "fraco" pode ter flopado por thumbnail, horário
  ou acaso — o aprendizado é um sinal, não uma prova. Um tema que também
  deu vencedor nunca entra em `evitar_temas`.

## Estado em 2026-12-05 (verificado com leitura real)

- ✅ `spot-the-glitch`: 8 vídeos, 1678 views/90d — aprendizado gerado
  (1 vencedor, 2 fracos; sem tema no histórico local, então sem modelos).
- ✅ `constelacao-sistemica-terapia`: 28 vídeos, 633 views/90d — aprendizado
  gerado (6 vencedores, 11 fracos, 1 gancho, 1 título-modelo, 4 headlines;
  duração ideal observada 22–51 s; melhores dias: sábado, segunda, domingo).
- ❌ `jhonatansatiro1` e `jhonatan-diaadia`: `TOKEN_INVALIDO`
  (`invalid_grant`) — os refresh tokens de 26–27 nov 2026 expiraram (o app
  OAuth está em modo de testes; refresh token expira em ~7 dias). Para
  voltar a coletar: **reautorizar o canal** (gerar novo token no navegador).
  Publicar o app em produção resolve a expiração de 7 dias.
- ❌ `drama-shorts-play`: `ESCOPO_INSUFICIENTE` — o token não tem o escopo
  `yt-analytics.readonly` (é um token antigo). Para coletar: **reautorizar
  o canal** (o OAuth atual já pede esse escopo). Publicação continua
  funcionando — só o Analytics está bloqueado.

## Erros que o leitor classifica (sem expor valores de token)

`SEM_TOKEN` (sem arquivo de tokens), `ESCOPO_INSUFICIENTE` (falta o escopo
do Analytics), `TOKEN_INVALIDO` (refresh expirado/revogado), `COTA`
(403 de cota — verificado antes do 403 de escopo), `REDE`, `API_ERRO`
(400 — ex.: nome de métrica inválido; o nome certo de retenção é
`averageViewPercentage`, não `averagePercentageViewed`).
