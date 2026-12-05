# CLAUDE.md — Guia Rápido de Continuidade Multi-IA (Creator Youtube)

> Guia operacional para **Claude Code, Gemini, Antigravity ou qualquer outro agente de IA** que assumir a manutenção deste repositório em uma nova sessão sem histórico de chat.

## Leia Primeiro
1. Consulte [`MEMORANDO_PROJETO_IA.md`](file:///c:/Users/Jhonatan/Documents/Creator%20Youtube/MEMORANDO_PROJETO_IA.md) para a especificação item a item (`Itens 1–22`) e as 12 Regras Inegociáveis.
2. Execute a auditoria inicial no terminal PowerShell (nunca use `&&` no PowerShell 5.x; encadeie com `; if ($LASTEXITCODE -eq 0) { ... }`):
   ```powershell
   python robots/auditoria_ia.py --auditar
   ```

## Regras Críticas Antes de Editar Código
- **Voz Padrão Obrigatória:** manter `VOZ_PADRAO_PRINCIPAL = "pt-BR-AntonioNeural"` em `robots/canais.py` (novas vozes são complementares para personagens).
- **Credencial por Canal:** cada canal usa a sua cópia nomeada `credentials/channels/<id>/google-youtube-<id>.json` (criada por `CANAIS.garantir_credencial_canal` / `node robots/integracao_canais.js --duplicar-credenciais`; env `VIDEO_MAKER_CREDENTIALS`). Nunca versionar `credentials/`. Verificar tudo com `node robots/integracao_canais.js --verificar`. Tokens que faltam (`spot-the-glitch`, `constelacao-sistemica-terapia`): só com login do usuário no navegador — fluxo em `docs/agentes-sem-api.md` §9.
- **Desempenho & Aprendizado (sem IA):** aba `📊 Desempenho` (`_aba_desempenho` em `robots/app_gui.py`) lê `robots/desempenho_canais.py` (inscritos, views, horas, Shorts, alerta de monetização YPP com limites em `limites_ypp`, horários por país, o que funciona/não). Gera `content/desempenho-canais.json`, `content/desempenho-historico.json` e `content/aprendizado-canais.json`, lidos por `OrquestradorAgentes.preparar_plano_producao` e pelo radar. Não chamar modelo de IA nessa coleta; sempre `channel==MINE`; nunca regravar tokens.
- **Multi-Canal & Avatar Opcional:** apenas `jhonatan-satiro` é genérico; todos os outros canais são nichados com avatar opcional (`usar_avatar` boolean) e usam o mesmo `credentials/google-youtube.json` com tokens isolados em `credentials/channels/<id>/youtube-tokens.json`.
- **Fidelidade a Roteiro Manual:** jamais sobrescrever tema ou roteiro enviado pelo usuário.
- **Thumbnail nos 3 Primeiros Frames:** preservar `f_idx < 3` / `f < 3` em `robots/free_engine.py`, `robots/shorts_regras.py` e `robots/shorts_maker.py`, além de `injetar_thumbnail_nos_3_primeiros_frames`.
- **Criação Completa de Canal:** nomes/@handles, descrição SEO, foto `800x800`, banner `2560x1440` (Safe Area `1546x423`), kit 1-clique (`robots/canais.py`, `robots/app_gui.py`) e `--apply-branding` (`robots/youtube.js`).
- **Durações:** vídeo longo SEMPRE entre `1860s` e `2760s` (31 a 46 min; meta 1920s, teto aplicado em `robots/free_engine.py`); Shorts SEMPRE entre `75s` e `120s` (`>= 85s` e `<= 120s` em série contínua; teto aplicado em `robots/shorts_maker.py`).
- **Orquestrador Multi-Agentes:** preservar os 8 agentes em `robots/orquestrador_agentes.py` (`OrquestradorAgentes`, `diagnosticar_harmonia_sistema`, `preparar_plano_producao`, `validar_entrega_item_a_item`, `executar_pipeline_harmonizado`). Os agentes são determinísticos locais, sem API nem IA — regras, templates e bancos locais apenas (ver `docs/agentes-sem-api.md`).
- **Limpeza Forçada Única:** botão único com PowerShell `Remove-Item -Recurse -Force` em `robots/limpar_publicados.py --force`; nunca reativar exclusão automática por tempo de 1h/24h (excluir somente após confirmação real de publicação ou ação manual).
- **Idioma Único por Vídeo:** TODO texto fixo (CTA "inscreva-se/comente/like/sininho", botões, badges, cards, figurinhas, selos, thumbnail, capítulos) vem de `robots/idioma_textos.py` (`T`, `LISTA`, `rotulo`, `localizar_ctas`). Proibido escrever CTA/rótulo em um único idioma direto no código ou usar `.get(lang, "<texto PT>")`. Idioma novo/desconhecido cai em inglês, nunca em português. Cartões PT da Wikipédia (número/ficha/mapa) e quiz ficam desligados fora do PT. Validar com `python testar_idioma.py` (2/2 OK em 2026-12-05, após o rebaixamento do arquivo).
- **Dark Mode GUI:** preservar `_limpar_selecao_combobox` e configurações de `TCombobox*Listbox` em `robots/app_gui.py`.

## Checklist Obrigatório Após Suas Edições
```powershell
python -m py_compile robots/canais.py robots/free_engine.py robots/shorts_regras.py robots/shorts_maker.py robots/app_gui.py robots/auditoria_ia.py robots/idioma_textos.py robots/engajamento.py robots/midia_segura.py robots/roteiro.py testar_regras.py testar_idioma.py
node --check robots/youtube.js
python testar_regras.py
python testar_idioma.py
python robots/auditoria_ia.py --registrar "Descreva suas alterações objetivamente" --autor "Claude/IA"
```

> Removido deste checklist em 2026-12-05: `node --check robots/text.js`, `python test_pipeline_completo.py` e `python testar_validacao_campanha.py` — esses arquivos **não existem** neste repositório (o `text.js` é do video-maker JS original e nunca existiu nesta árvore; os dois testes nunca foram localizados). Não recriar os comandos sem antes criar os arquivos.

---

## Status Auditado Automaticamente

<!-- AUTO_AUDIT_START -->
- **Última Auditoria:** `2026-12-05`
- **Status de Integridade:** **⚠️ INCOMPLETO — carimbo "✅ PASSOU" de 2026-11-30 removido: 6 hashes divergem do registro de 30/11 (ver `_validacao-inventario-erros.md`). Hashes abaixo recalculados em 2026-12-05. Testes locais em 2026-12-05: `testar_regras.py` 9/9 OK e `testar_idioma.py` 2/2 OK (após o rebaixamento dos arquivos que faltavam por HTTP 429).**
- **Canais Configurados (fonte de verdade: `content/canais.json`):** `5` (ativo: `drama-shorts-play` — `jhonatansatiro1, jhonatan-diaadia, spot-the-glitch, constelacao-sistemica-terapia, drama-shorts-play`)

### Hashes SHA-256 (12 chars) dos Módulos Principais
| Arquivo | Hash SHA-256 |
|---|---|
| `robots/canais.py` | `12feb45b0f9a` (recuperado após HTTP 429; difere do hash de 2026-11-30) |
| `robots/app_gui.py` | `b962cfb0959e` |
| `robots/free_engine.py` | `17d8746f12e8` |
| `robots/shorts_regras.py` | `30dceeb9fdbd` |
| `robots/shorts_maker.py` | `ae8115d1abf1` |
| `robots/youtube.js` | `cd3431483d7b` |
| `robots/radar_temas.py` | `41faf0802f72` |
| `robots/roteiro.py` | `dd088fd6c855` |
| `robots/roteiro_viral.py` | `deddc56549c5` |
| `robots/midia_segura.py` | `1a3cfbd2803c` |
| `robots/campanha_maker.py` | `f57e68acd108` |
| `robots/auto_diario.py` | `2fc25846d068` |
| `robots/orquestrador_agentes.py` | `76ac9ffed8e5` |
| `robots/desempenho_canais.py` | `4b5067ed7d75` |
| `robots/aprendizado_roteiro.py` | `7778c37099d2` |
| `robots/integracao_canais.js` | `7b1e41d90d40` (recuperado após HTTP 429; confere com o hash de 2026-11-30) |
| `testar_regras.py` | `a56a62e968cb` |
| `testar_idioma.py` | `93eae660c77f` |

### Últimos Registros Multi-IA (`content/historico-auditoria-ia.json`)
| Data/Hora | IA / Autor | Auditoria | Resumo |
|---|---|---|---|
| `2026-12-05` | `Consolidação (worker)` | ⚠️ INCOMPLETO | Consolidação 3D + docs + CI + viral: caminho Three.js canônico, gerador `gerador_cenarios_master.py` canônico, hashes recalculados; `testar_regras.py` 9/9 e `testar_idioma.py` 2/2 OK após rebaixamento dos arquivos 429. Ver `_implementacao-consolidacao-viral.md` |
| `2026-11-30T15:56:25` | `Antigravity-AI` | ✅ PASSOU | Mega enriquecimento cinematico CLAHE e expansao do banco para 990 cenarios HD 1080x1920 |
<!-- AUTO_AUDIT_END -->
