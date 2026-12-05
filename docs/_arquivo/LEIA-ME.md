# docs/_arquivo/ — documentação arquivada (não apagar sem ler)

Documentos movidos para cá na limpeza de 2026-12-05 (ver
`docs/limpeza-2026-12-05.md`). São registros históricos, não referências do
pipeline atual — não os use como documentação do projeto vigente.

- **Video-maker JS original** (`README.md`, `architecture.md`, `data.md`,
  `development.md`, `integrations.md`, `pipeline.md`, `security.md`,
  `technical-debt.md`): descrevem o projeto `filipedeschamps/video-maker`
  em Node.js (`robots/text.js`, `image.js`, `video.js`, `index.js` — arquivos
  que não existem nesta árvore) e os serviços extintos Algorithmia e IBM
  Watson NLU. O pipeline vigente é Python/FFmpeg/Three.js, sem API nem IA.
- **Avatar neural no Colab** (`avatar-neural-colab.md`): guia de modelos
  neurais externos no Google Colab, fora da arquitetura determinística atual
  (avatar procedural 2D/3D).
- **Camada de agentes por API, descartada** (`_proposta-agentes-remotos.md`,
  `_implementacao-agentes-remotos.md`): proposta e implementação dos agentes
  remotos via Groq/OpenRouter/NIM. A camada com provedores de API foi
  descartada em 05/12/2026; os agentes atuais são determinísticos, sem API.
- **Inventário do projeto antigo** (`_validacao-inventario-erros.md`):
  validação que referencia os arquivos JS mortos, Algorithmia/Watson e
  `aerender`.

Os links relativos entre estes arquivos continuam válidos dentro desta pasta.
