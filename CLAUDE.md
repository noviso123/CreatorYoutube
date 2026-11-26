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
- **Credencial por Canal:** cada canal usa a sua cópia nomeada `credentials/channels/<id>/google-youtube-<id>.json` (criada por `CANAIS.garantir_credencial_canal` / `node robots/integracao_canais.js --duplicar-credenciais`; env `VIDEO_MAKER_CREDENTIALS`). Nunca versionar `credentials/`. Verificar tudo com `node robots/integracao_canais.js --verificar`.
- **Desempenho & Aprendizado (sem IA):** aba `📊 Desempenho` (`_aba_desempenho` em `robots/app_gui.py`) lê `robots/desempenho_canais.py` (inscritos, views, horas, Shorts, alerta de monetização YPP com limites em `limites_ypp`, horários por país, o que funciona/não). Gera `content/desempenho-canais.json`, `content/desempenho-historico.json` e `content/aprendizado-canais.json`, lidos por `OrquestradorAgentes.preparar_plano_producao` e pelo radar. Não chamar modelo de IA nessa coleta; sempre `channel==MINE`; nunca regravar tokens.
- **Multi-Canal & Avatar Opcional:** apenas `jhonatan-satiro` é genérico; todos os outros canais são nichados com avatar opcional (`usar_avatar` boolean) e usam o mesmo `credentials/google-youtube.json` com tokens isolados em `credentials/channels/<id>/youtube-tokens.json`.
- **Fidelidade a Roteiro Manual:** jamais sobrescrever tema ou roteiro enviado pelo usuário.
- **Thumbnail nos 3 Primeiros Frames:** preservar `f_idx < 3` / `f < 3` em `robots/free_engine.py`, `robots/shorts_regras.py` e `robots/shorts_maker.py`, além de `injetar_thumbnail_nos_3_primeiros_frames`.
- **Criação Completa de Canal:** nomes/@handles, descrição SEO, foto `800x800`, banner `2560x1440` (Safe Area `1546x423`), kit 1-clique (`robots/canais.py`, `robots/app_gui.py`) e `--apply-branding` (`robots/youtube.js`).
- **Durações:** vídeo longo SEMPRE entre `1860s` e `2760s` (31 a 46 min; meta 1920s, teto aplicado em `robots/free_engine.py`); Shorts SEMPRE entre `75s` e `120s` (`>= 85s` e `<= 120s` em série contínua; teto aplicado em `robots/shorts_maker.py`).
- **Orquestrador Multi-Agentes:** preservar os 8 agentes em `robots/orquestrador_agentes.py` (`OrquestradorAgentes`, `diagnosticar_harmonia_sistema`, `preparar_plano_producao`, `validar_entrega_item_a_item`, `executar_pipeline_harmonizado`).
- **Limpeza Forçada Única:** botão único com PowerShell `Remove-Item -Recurse -Force` em `robots/limpar_publicados.py --force`; nunca reativar exclusão automática por tempo de 1h/24h (excluir somente após confirmação real de publicação ou ação manual).
- **Idioma Único por Vídeo:** TODO texto fixo (CTA "inscreva-se/comente/like/sininho", botões, badges, cards, figurinhas, selos, thumbnail, capítulos) vem de `robots/idioma_textos.py` (`T`, `LISTA`, `rotulo`, `localizar_ctas`). Proibido escrever CTA/rótulo em um único idioma direto no código ou usar `.get(lang, "<texto PT>")`. Idioma novo/desconhecido cai em inglês, nunca em português. Cartões PT da Wikipédia (número/ficha/mapa) e quiz ficam desligados fora do PT. Validar com `python testar_idioma.py`.
- **Dark Mode GUI:** preservar `_limpar_selecao_combobox` e configurações de `TCombobox*Listbox` em `robots/app_gui.py`.

## Checklist Obrigatório Após Suas Edições
```powershell
python -m py_compile robots/canais.py robots/free_engine.py robots/shorts_regras.py robots/shorts_maker.py robots/app_gui.py robots/auditoria_ia.py robots/idioma_textos.py robots/engajamento.py robots/midia_segura.py robots/roteiro.py testar_regras.py testar_idioma.py
node --check robots/youtube.js; if ($LASTEXITCODE -eq 0) { node --check robots/text.js }
python testar_regras.py
python testar_idioma.py
python test_pipeline_completo.py
python testar_validacao_campanha.py
python robots/auditoria_ia.py --registrar "Descreva suas alterações objetivamente" --autor "Claude/IA"
```

---

## Status Auditado Automaticamente

<!-- AUTO_AUDIT_START -->
- **Última Auditoria:** `2026-11-18T12:59:34`
- **Status de Integridade:** **✅ PASSOU (Íntegro)** (`135/135` verificações estáticas OK)
- **Canais Configurados:** `3` (ativo: `jhonatan-satiro` — `jhonatan-satiro, inside-hidden-tech, geheime-verborgene-geschichte`)
- **Verificações em `testar_regras.py`:** `105` sub-itens declarados

### Hashes SHA-256 (12 chars) dos Módulos Principais
| Arquivo | Hash SHA-256 |
|---|---|
| `robots/canais.py` | `e8dde3ee8df1` |
| `robots/app_gui.py` | `4a67c02a1dc5` |
| `robots/free_engine.py` | `4651a17114a5` |
| `robots/shorts_regras.py` | `fd698ec82542` |
| `robots/shorts_maker.py` | `11884316b323` |
| `robots/youtube.js` | `948c88982c0e` |
| `robots/radar_temas.py` | `5210fa8b90d3` |
| `robots/roteiro_viral.py` | `1ee71e226b30` |
| `robots/text.js` | `f9cbe6247437` |
| `robots/midia_segura.py` | `97fb70f6a41a` |
| `robots/campanha_maker.py` | `b94330482f26` |
| `robots/auto_diario.py` | `af28ff986a6e` |
| `robots/orquestrador_agentes.py` | `f01ff309956b` |
| `robots/desempenho_canais.py` | `0aaafc9de3fb` |
| `robots/aprendizado_roteiro.py` | `b90a36f98c07` |
| `robots/auditoria_ia.py` | `d8f2d4dfc8f1` |
| `robots/integracao_canais.js` | `eef8dde7fa9e` |
| `robots/youtube_browser_creator.py` | `aa35f93011d5` |
| `robots/piloto_autonomo.py` | `a39c98d9d7ed` |
| `testar_regras.py` | `1f6e3797339a` |

### Últimos Registros Multi-IA (`content/historico-auditoria-ia.json`)
| Data/Hora | IA / Autor | Auditoria | Resumo |
|---|---|---|---|
| `2026-11-17T11:50:54` | `Antigravity` | ✅ 137/137 | Revisão e melhoria item a item de cards e efeitos |
| `2026-11-17T11:50:37` | `Gemini/IA` | ✅ 137/137 | Correcao extracao YouTube em alta (contagem mil/mi inscritos + fallback metadados/capitulos quando transcricao bloqueada) e filtro de aderencia Dev.to/HN em roteiro_viral.py |
| `2026-11-17T11:43:48` | `Gemini/IA` | ✅ 137/137 | Implementacao do sistema visual hibrido H1/H2/H3 (16:9 e 9:16), ajuste anatomico do busto e validacao completa |
| `2026-11-17T11:43:11` | `Gemini/IA` | ✅ 137/137 | Correcao do Instagram para @jhonatan.satiro1 em content/canais.json |
| `2026-11-17T11:42:55` | `Antigravity/Gemini` | ✅ 137/137 | Masterizacao completa de audio, SFX procedurais imersivos, BGM adaptativo com respiro e legendas semanticas sem sobreposicao |
| `2026-11-17T11:41:30` | `Gemini/IA` | ✅ 137/137 | Shorts: cards editoriais e graficos compactos na janela segura (y 265..855) sem ocupar tela cheia nem colidir com selo/legendas/avatar/HUD |
| `2026-11-17T10:36:45` | `Claude/IA` | ✅ 137/137 | Otimizacao de coleta de materiais (paralelizacao e timeout seguro) e refinamento de prints web e sociais |
| `2026-11-17T10:03:29` | `Gemini/IA` | ✅ 137/137 | Shorts: cards editoriais e graficos compactos na janela segura (y 265..855) sem ocupar tela cheia nem colidir com selo/legendas/avatar/HUD |
| `2026-11-17T09:56:14` | `Gemini/IA` | ✅ 137/137 | Atualizado perfil do canal Jhonatan (@jhonatan.vlog) para consultor e programador home office em canais.json, seo-canal-jhonatan.json e temas-reserva-jhonatan.txt |
| `2026-11-17T09:54:48` | `Gemini/IA` | ✅ 137/137 | Configuracao fixa de tags, categoria 22, containsSyntheticMedia=false, rodape padrao e pre-preenchimento na GUI/youtube.js para o canal autentico Jhonatan (@jhonatan.vlog) |
<!-- AUTO_AUDIT_END -->
