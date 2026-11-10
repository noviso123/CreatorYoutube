const readline = require('readline-sync')
const state = require('./state.js')

readline.setDefaultOptions({ encoding: 'utf8' })

function robot() {
  const content = {
    maximumSentences: 28, // Padrão calibrado para vídeos longos (12+ min) com narração contínua e sem pausas de silêncio
    minDurationSec: 720 // Requisito estrito: vídeos normais com no mínimo 12 minutos (720s)
  }

  // Permite passar argumentos via CLI (ex: node index.js --term "Santos Dumont" --prefix "A história de" --lang pt)
  // ou responder interativamente passo a passo no terminal
  const args = process.argv.slice(2)
  const getArg = (flag) => {
    const idx = args.indexOf(flag)
    return idx !== -1 && args[idx + 1] ? args[idx + 1] : null
  }

  const cliLang = getArg('--lang')
  const cliTerm = getArg('--term')
  const cliPrefix = getArg('--prefix')
  const cliTts = getArg('--tts') // 'local' (Windows SAPI5 100% offline) ou 'auto' (Edge Neural + fallback local)
  const cliTtsRate = getArg('--tts-rate') // Taxa de velocidade da voz (ex: '+14%')
  const cliTextFile = getArg('--text-file') // Arquivo .txt local opcional para roteiro 100% offline
  const cliTheme = getArg('--theme') // Tema visual ('jhonatan-satiro', 'documentary-gold', 'cyber-cyan', 'emerald-nature', 'crimson-history')
  const cliBgm = getArg('--bgm') // Trilha sonora ('auto', 'tech-futuristic', 'mystery-documentary', 'inspiring-discovery', 'classic-newsroom')
  const cliPrivacy = getArg('--privacy') // 'public', 'unlisted' ou 'private'
  const cliMinDuration = getArg('--min-duration') // Duração mínima em segundos
  const cliSentences = getArg('--sentences') || getArg('--max-sentences')

  if (cliSentences) {
    content.maximumSentences = parseInt(cliSentences, 10)
  }
  if (cliMinDuration) {
    content.minDurationSec = parseFloat(cliMinDuration)
  }

  if (!cliLang && !cliTerm && !cliPrefix) {
    console.log('\n============================================================')
    console.log('   VIDEO MAKER - MODO INTERATIVO (100% GRATUITO E LOCAL)')
    console.log('============================================================')
  }

  // Idioma padrão fixado em Português Brasileiro ('pt'), a menos que '--lang en' seja passado via CLI
  content.lang = cliLang || 'pt'
  content.searchTerm = cliTerm || askAndReturnSearchTerm(content.lang)
  content.prefix = cliPrefix || askAndReturnPrefix(content.lang)
  content.ttsMode = cliTts || askAndReturnTtsMode(content.lang)
  content.ttsRate = cliTtsRate || '+14%'
  content.visualTheme = cliTheme || askAndReturnVisualTheme(content.lang)
  content.bgmMood = cliBgm || 'auto'
  content.privacyStatus = cliPrivacy || 'public'
  if (cliTextFile) {
    content.textFile = cliTextFile
  }

  // ANTES DE TUDO: cria e isola a pasta exclusiva referente ao tema do vídeo
  const topicDir = state.getTopicDir(content)
  content.topicDir = topicDir
  console.log(`\n> [input-robot] 📁 PASTA EXCLUSIVA DO TEMA CRIADA ANTES DE TUDO:`)
  console.log(`>               ${topicDir}`)
  console.log(`>               Nenhum arquivo ou mídia será misturado com outros temas.\n`)

  state.save(content)

  function askAndReturnSearchTerm(lang) {
    const prompt = lang === 'pt'
      ? '\n1) Digite o tema do vídeo em Português (ex: Santos Dumont, Café, Inteligência Artificial): '
      : '\n1) Type a Wikipedia search term: '
    let term = ''
    while (!term.trim()) {
      term = readline.question(prompt)
    }
    return term.trim()
  }

  function askAndReturnPrefix(lang) {
    if (!process.stdin.isTTY) {
      return lang === 'pt' ? 'A história de' : 'The history of'
    }
    const prefixes = lang === 'pt'
      ? ['Quem é', 'O que é', 'A história de']
      : ['Who is', 'What is', 'The history of']
    const prompt = lang === 'pt'
      ? '2) Escolha o prefixo do título:'
      : '2) Choose title prefix:'
    const selectedPrefixIndex = readline.keyInSelect(prefixes, prompt, { cancel: false })
    const selectedPrefixText = prefixes[selectedPrefixIndex] || prefixes[0]

    return selectedPrefixText
  }

  function askAndReturnTtsMode(lang) {
    if (!process.stdin.isTTY || cliTerm) {
      return 'auto'
    }
    const modes = lang === 'pt'
      ? ['Voz Neural Brasileira (pt-BR-AntonioNeural + fallback local)', 'Voz 100% Offline do Windows (Microsoft Maria Desktop pt-BR)']
      : ['Free Neural Voice (en-US-ChristopherNeural + local fallback)', '100% Offline Windows Voice (Microsoft Zira Desktop en-US)']
    const prompt = lang === 'pt'
      ? '3) Escolha o motor de narração por voz:'
      : '3) Choose voiceover engine:'
    const selectedIndex = readline.keyInSelect(modes, prompt, { cancel: false })
    return selectedIndex === 1 ? 'local' : 'auto'
  }

  function askAndReturnVisualTheme(lang) {
    if (!process.stdin.isTTY || cliTerm) {
      return 'jhonatan-satiro'
    }
    const themes = [
      'jhonatan-satiro (Padrão Oficial do Canal @jhonatan.satiro - Âmbar Ouro & Azul Royal)',
      'documentary-gold (Ouro Documental - Clássico/Biografias)',
      'cyber-cyan (Ciano Cyber - Tecnologia/Ciência/IA)',
      'crimson-history (Carmesim Histórico - Grandes Eventos/História)',
      'emerald-nature (Esmeralda - Natureza/Curiosidades/Economia)'
    ]
    const keys = ['jhonatan-satiro', 'documentary-gold', 'cyber-cyan', 'crimson-history', 'emerald-nature']
    const prompt = lang === 'pt'
      ? '4) Escolha o Tema Visual do Canal Dark:'
      : '4) Choose Visual Theme:'
    const idx = readline.keyInSelect(themes, prompt, { cancel: false })
    return keys[idx] || 'jhonatan-satiro'
  }
}

module.exports = robot
