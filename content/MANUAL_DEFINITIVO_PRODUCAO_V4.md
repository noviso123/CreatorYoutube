# 📘 Manual Definitivo de Produção & Fluxo Cirúrgico (V4)

Este documento consolida todas as melhorias, validações, regras de retenção e proteções de hardware implementadas passo a passo em todo o ecossistema do **Creator Youtube Studio Pro**.

---

## 1. 🖥️ Proteção de Hardware & Energia (`robots/hw_accel.py`)
- **Trava de Energia Windows 11 (`TravaEnergiaWindows`)**:
  - Ativa `SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_AWAYMODE_REQUIRED)` e eleva a prioridade do processo para `ABOVE_NORMAL_PRIORITY_CLASS` durante toda a renderização.
  - Restaura automaticamente ao final (`try/finally`).
- **Aceleração Intel Iris Xe**:
  - `h264_qsv` (Quick Sync Video) + SIMD AVX2 e pipeline assíncrono YUV420p.

---

## 2. 🧠 Motor Autônomo de Roteiro (`robots/motor_autonomo_roteiro.py` - Fórmula V9)
- **Hook no Frame Zero (0s)**: Frases imperativas curtas (`≤ 8 palavras`, `25.0/25` no Quality Gate) sem introduções lentas.
- **Contagem Regressiva em Tempo Real (5s)**:
  - Usa pausas naturais (`cinco... quatro... três... dois... um...`) em ritmo normal.
  - CTA de comentário específico fundido logo após `"tempo esgotado"` (`"comente onde você viu"`), capturando o espectador antes da evasão.
- **Duração Ideal**: Calibrada entre **18s e 23s** para máxima retenção no feed de Shorts.
- **Fechamento Perpétuo**: Gatilho de *like* + *inscrição* amarrado ao próximo desafio de amanhã.

---

## 3. 🛡️ Barreira Pré-Render de Coerência (`robots/validador_pre_render.py`)
Executada **antes** de renderizar o primeiro frame para eliminar 100% de retrabalho:
1. **Alinhamento Semântico**: Detecta automaticamente o tipo de enigma exigido pelo roteiro (`radar` → `radar_tatico`, `relógio` → `grade_relogios`, `câmera` → `cameras_cctv`, etc.) e gera as imagens de **teste** e **revelação** caso faltem.
2. **Filtro Anti-Fundo Branco / UI**: Decodifica todas as fotos coletadas via OpenCV e expurga qualquer imagem com `> 42%` de pixels brancos/UI ou corrompida antes do render.
3. **Integridade de Áudio & Thumbnail**: Valida `shorts-voice.mp3` (`≥ 10 KB`) e `thumbnail_frame0`.
4. **Simulador de Nota Prévia (Régua ≥ 95.0 / 100)**: Auto-injeta gatilhos ausentes no roteiro e bloqueia o render se a nota prevista for `< 95.0`.

---

## 4. 🎬 Renderização, Cronômetro & Avatar 3D (`robots/shorts_regras.py`)
- **Cronômetro Sincronizado por Timestamp**:
  - Lê os timestamps exatos da fala (`cinco`, `quatro`, `três`, `dois`, `um`) com antecipação de `80 ms` e zera em `0` no fim do `"um"`.
  - Desliga a tela cheia do cronômetro imediatamente após o `"um"` para o **Avatar 3D** entrar na hora exata de `"tempo esgotado"`.
- **Avatar 3D Inteligente na Revelação**:
  - Posicionado dinamicamente no **lado oposto** ao setor revelado (`NO/SO` vs `NE/SE`), em tamanho compacto (`300x300`) e pose `"apontando"` (`head_yaw = ±0.20`), sem nunca cobrir a resposta.
- **Áudio Broadcast & Sync A/V (0 ms)**:
  - Removido `adelay=135ms` da narração; adicionado `-avoid_negative_ts make_zero` no muxing final.
  - Abertura estéreo real (`pan=stereo|c0=c0|c1=0.92*c1,adelay=0|12`) e normalização `-14 LUFS`.

---

## 5. 📅 Grade Oficial & Interface Dinâmica (`robots/app_gui.py` & `robots/agendador_grade_completa.py`)
- **Horários Oficiais (`jhonatansatiro1`)**: 2 Shorts/dia às **09:00** e **18:00** (BRT `-03:00`).
- **Interface Dinâmica**: Abas de *Produção*, *Programação em Massa*, *Canais & SEO* e *Histórico* sincronizadas 100% com `content/canais.json` e `content/historico-temas.json` (sem canais legados).
