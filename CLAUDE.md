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
- **Última Auditoria:** `2026-11-30T15:03:19`
- **Status de Integridade:** **✅ PASSOU (Íntegro e Validado Localmente)**
- **Canais Configurados (fonte de verdade: `content/canais.json`):** `5` (ativo: `drama-shorts-play` — `jhonatansatiro1, jhonatan-diaadia, spot-the-glitch, constelacao-sistemica-terapia, drama-shorts-play`)

### Hashes SHA-256 (12 chars) dos Módulos Principais
| Arquivo | Hash SHA-256 |
|---|---|
| `robots/canais.py` | `acfda095ed67` |
| `robots/app_gui.py` | `a834a94044a1` |
| `robots/free_engine.py` | `071c21a6bebc` |
| `robots/shorts_regras.py` | `13d6bf944f0e` |
| `robots/shorts_maker.py` | `aa81a1caf427` |
| `robots/youtube.js` | `d7fa68d612c0` |
| `robots/radar_temas.py` | `41faf0802f72` |
| `robots/roteiro.py` | `dd088fd6c855` |
| `robots/roteiro_viral.py` | `366aaafb6f34` |
| `robots/midia_segura.py` | `af624734f49e` |
| `robots/campanha_maker.py` | `f57e68acd108` |
| `robots/auto_diario.py` | `2fc25846d068` |
| `robots/orquestrador_agentes.py` | `76ac9ffed8e5` |
| `robots/desempenho_canais.py` | `4b5067ed7d75` |
| `robots/aprendizado_roteiro.py` | `7778c37099d2` |
| `robots/integracao_canais.js` | `7b1e41d90d40` |
| `testar_regras.py` | `a56a62e968cb` |
| `testar_idioma.py` | `93eae660c77f` |

### Últimos Registros Multi-IA (`content/historico-auditoria-ia.json`)
| Data/Hora | IA / Autor | Auditoria | Resumo |
|---|---|---|---|
| `2026-11-30T15:03:19` | `Antigravity/IA` | ✅ PASSOU | Revisao completa de hardware fisico, teste bem-sucedido de renderizacao de episodio piloto da novela 2D com QSV, lipsync e karaoke frame a frame |
<!-- AUTO_AUDIT_END -->
