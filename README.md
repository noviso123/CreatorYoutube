# CreatorYoutube

Sistema automatizado multi-canal para criação, renderização 4K (GPU Intel Quick Sync + FFmpeg + OpenCV + Rust-SIMD), agendamento e publicação no YouTube.

## Estrutura do Projeto

- `robots/` — Núcleo de automação (interface `app_gui.py`, orquestrador `agendador_grade_completa.py`, renderizadores `shorts_maker.py` / `shorts_regras.py`, aceleração `hw_accel.py`, upload `youtube.js`, otimização SEO `otimizar_seo_local_canais.js`).
- `native_go/` — Binário nativo em Go (`youtube_fast.exe`) para checagem rápida de cota e OAuth2.
- `content/` — Configurações dos canais (`canais.json`), histórico e cache de playlists.
- `conectar_youtube.js` / `publicar_ultimo_video.js` — Utilitários de autenticação e publicação.

## Execução

```bash
python -m robots.app_gui
```
