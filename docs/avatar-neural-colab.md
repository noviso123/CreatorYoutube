# 🧠 Guia do Avatar Neural Hiper-Humanizado (Google Colab GPU)

Este guia ensina como rodar os modelos neurais open-source no Google Colab, eliminando a movimentação robótica e dando **vida humana real**: sincronia labial anatômica por fonemas (Wav2Vec2), micro-expressões faciais orgânicas (sobrancelhas, sorriso, bochechas) e inclinação 3D de cabeça.

---

## 🛠️ Diagnóstico dos Erros Mais Comuns no Colab e Como Foram Corrigidos

Se você encontrou erros ao tentar rodar anteriormente, aqui está o motivo exato de cada um e como o notebook atualizado os resolve:

### 1. `ModuleNotFoundError: No module named 'torchvision.transforms.functional_tensor'`
* **Causa:** O pacote `basicsr` antigo tenta importar `functional_tensor`, que foi descontinuado nas versões modernas do PyTorch/Torchvision do Colab.
* **Solução:** A **Célula 3** do notebook agora aplica um patch automático de 1 linha substituindo por `torchvision.transforms.functional`.

### 2. `AttributeError: module 'gradio' has no attribute 'inputs'` ou erros de UI
* **Causa:** O Colab instalou o Gradio 4 ou 5, mas os modelos foram programados para o Gradio 3.
* **Solução:** O comando de instalação agora fixa estritamente `gradio==3.41.2`.

### 3. `AttributeError: np.float_ was removed in the NumPy 2.0 release`
* **Causa:** O Google Colab atualizou o NumPy recentemente para a versão 2.0+, que quebrou dezenas de IAs criadas antes de 2024.
* **Solução:** Fixamos `numpy<2.0.0` e `scipy<1.13.0`.

### 4. Erros no `download_models.sh` (Google Drive Quota Exceeded / 403 Forbidden)
* **Causa:** O script original baixa do Google Drive, que frequentemente bloqueia por excesso de downloads no mesmo link.
* **Solução:** A **Célula 4** agora baixa os pesos diretamente do **HuggingFace Hub** oficial, sem bloqueios de cota.

---

## 🚀 Como Executar o Notebook Corrigido

Você tem dois notebooks prontos na pasta `colab/`:
1. [`colab/treinar_avatar_neural_colab.ipynb`](file:///c:/Users/Jhonatan/Documents/Creator%20Youtube/colab/treinar_avatar_neural_colab.ipynb): Baseado em **SadTalker** (sincronia de voz + expressões faciais e restauração GFPGAN).
2. [`colab/liveportrait_avatar_colab.ipynb`](file:///c:/Users/Jhonatan/Documents/Creator%20Youtube/colab/liveportrait_avatar_colab.ipynb): Baseado em **LivePortrait** (tecnologia mais recente de 2024+, com micro-expressões ultra-realistas e sem conflito de bibliotecas).

### Passo a Passo no Google Colab:
1. Abra o [Google Colab](https://colab.research.google.com).
2. Vá em **Upload** e envie o arquivo `.ipynb`.
3. Vá em **Ambiente de Execução** ➔ **Alterar tipo de ambiente de execução** e certifique-se de marcar **T4 GPU**.
4. Clique em **Executar tudo** (ou execute as células uma a uma na ordem).
5. Copie o link público `https://xxxx.gradio.live` exibido na última célula e cole no arquivo:
   [`content/avatar_colab_config.json`](file:///c:/Users/Jhonatan/Documents/Creator%20Youtube/content/avatar_colab_config.json).
