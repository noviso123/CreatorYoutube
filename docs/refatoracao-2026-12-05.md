# Refatoração — 5 de dezembro de 2026

Registro das mudanças feitas nesta data. Cada seção descreve uma
frente; o detalhe de cada uma está no documento indicado.

## Remoção de API/IA — agentes determinísticos locais

Por decisão do usuário, as chamadas a serviços de LLM foram removidas
do projeto em 5 de dezembro de 2026. A partir desta data, os agentes e
o orquestrador fazem tudo de forma determinística, em Python puro,
com regras, templates e bancos locais — sem API nem IA.

O que mudou nesta frente:

- `.env.example` — reescrito com apenas comentários: não existe nenhuma
  variável de ambiente de API ou IA. O arquivo foi mantido de propósito
  como documentação explícita de "zero variáveis".
- `README.md`, `CLAUDE.md`, `MEMORANDO_PROJETO_IA.md` — menções a
  serviços de LLM substituídas por "agentes determinísticos locais, sem
  API nem IA", com referência a `docs/agentes-sem-api.md`. As menções à
  API do YouTube foram preservadas: ela é usada para upload e branding
  (`robots/youtube.js`) e não é um serviço de LLM.
- `docs/agentes-sem-api.md` — criado: documenta os 8 agentes (radar,
  roteiro, estrategia, visual, midia, audio, thumbnail, publicacao), o
  orquestrador (`OrquestradorCentral`, `executar_pipeline_harmonizado`),
  a camada `robots/agentes/` (`compat.py` com `chamar_agente` /
  `chamar_agente_json`, `bancos/` com ganchos/fases/tradução visual,
  `texto.py`), como cada agente gera sua saída sem IA e como estender
  (adicionar um gancho, uma fase, um termo visual). Inclui também a
  seção "Credenciais do YouTube", com o layout de `credentials/`, a
  cobertura de tokens por canal e o aviso de que `credentials/` nunca
  vai para o GitHub.

Verificação final desta frente: busca case-insensitive pelos nomes dos
serviços de LLM removidos, por variáveis de chave de API e pelo termo
de camada de acesso remoto, nos arquivos editados, retornou zero
ocorrências. Ocorrências restantes da sequência citada são falsos
positivos dentro de outras palavras em português (ex.: "Mínimas" no
memorando, "animacao" em nome de arquivo no README) e foram conferidas
uma a uma.

A migração do código foi concluída pelo worker de código em 5 de
dezembro de 2026: camada remota removida e bancos locais criados em
`robots/agentes/bancos/` (`ganchos.py`, `fases_roteiro.py`,
`traducao_visual.py`, `regras_virais.py`, `seo.py`,
`anti_repeticao.py`). A validação do código refatorado é feita por
outro worker.

## Tokens do YouTube que faltam

Autorizado pelo usuário em 5 de dezembro de 2026: gerar os tokens de
`spot-the-glitch` e `constelacao-sistemica-terapia`. A geração exige o
login do usuário no navegador (OAuth do Google) — os agentes não geram
sozinhos. Fluxo completo (rotas A e B, arquivos esperados e o que o
usuário clica no navegador) em `docs/agentes-sem-api.md` §9.

## Limpeza de arquivos

Ver `docs/limpeza-2026-12-05.md` (worker de limpeza).
