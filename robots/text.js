const sentenceBoundaryDetection = require('sbd')
const { execFileSync } = require('child_process')
const fs = require('fs')
const path = require('path')
const PYTHON = require('./py.js')
const state = require('./state.js')

const freeEnginePath = path.resolve(__dirname, 'free_engine.py')

async function robot() {
  console.log('> [text-robot] Starting (100% Free & Local Mode)...')
  const content = state.load()

  await fetchContentSource(content)
  sanitizeContent(content)
  breakContentIntoSentences(content)
  limitMaximumSentences(content)
  state.save(content)

  await fetchKeywordsOfAllSentences(content)

  async function fetchContentSource(content) {
    // Opção 1: Roteiro 100% local via arquivo .txt (--text-file)
    if (content.textFile && fs.existsSync(content.textFile)) {
      console.log(`> [text-robot] Reading 100% local script file: "${content.textFile}"`)
      content.sourceContentOriginal = fs.readFileSync(content.textFile, 'utf-8')
      content.wikipediaTitle = content.searchTerm
      content.wikipediaUrl = 'local://file'
      return
    }

    await fetchContentFromWikipedia(content)
  }

  async function fetchContentFromWikipedia(content) {
    const lang = content.lang === 'pt' ? 'pt' : 'en'
    console.log(`> [text-robot] Fetching content from Wikipedia (${lang}.wikipedia.org) for "${content.searchTerm}"`)

    const headers = { 'User-Agent': 'video-maker-free/2.0 (https://github.com/filipedeschamps/video-maker)' }

    // 1. Faz busca pelo título mais relevante na Wikipedia oficial (gratuito, sem chave de API)
    const searchUrl = `https://${lang}.wikipedia.org/w/api.php?action=query&list=search&srsearch=${encodeURIComponent(content.searchTerm)}&utf8=1&format=json`
    const searchRes = await fetch(searchUrl, { headers })
    const searchData = await searchRes.json()
    const firstHit = searchData?.query?.search?.[0]?.title || content.searchTerm

    // 2. Baixa o texto completo (extracts) do artigo encontrado
    const extractUrl = `https://${lang}.wikipedia.org/w/api.php?action=query&prop=extracts&explaintext=1&redirects=1&format=json&titles=${encodeURIComponent(firstHit)}`
    const extractRes = await fetch(extractUrl, { headers })
    const extractData = await extractRes.json()
    const pages = extractData?.query?.pages || {}
    const pageId = Object.keys(pages)[0]
    const articleText = pages[pageId]?.extract

    if (!articleText || articleText.trim().length === 0) {
      throw new Error(`No Wikipedia article found for "${content.searchTerm}"`)
    }

    content.wikipediaTitle = pages[pageId]?.title || firstHit
    content.wikipediaUrl = `https://${lang}.wikipedia.org/wiki/${encodeURIComponent(content.wikipediaTitle.replace(/ /g, '_'))}`
    content.sourceContentOriginal = articleText
    console.log(`> [text-robot] Fetching done! Article: "${content.wikipediaTitle}" (${content.wikipediaUrl})`)
  }

  function sanitizeContent(content) {
    const withoutBlankLinesAndMarkdown = removeBlankLinesAndMarkdown(content.sourceContentOriginal)
    const withoutDatesInParentheses = removeDatesInParentheses(withoutBlankLinesAndMarkdown)

    content.sourceContentSanitized = withoutDatesInParentheses

    function removeBlankLinesAndMarkdown(text) {
      const allLines = text.split('\n')

      const withoutBlankLinesAndMarkdown = allLines.filter((line) => {
        if (line.trim().length === 0 || line.trim().startsWith('=')) {
          return false
        }

        return true
      })

      return withoutBlankLinesAndMarkdown.join(' ')
    }
  }

  function removeDatesInParentheses(text) {
    // Remove parênteses (inclusive aninhados) e normaliza múltiplos espaços
    let cleaned = text
    let previous = ''
    while (cleaned !== previous) {
      previous = cleaned
      cleaned = cleaned.replace(/\([^()]*\)/gm, '')
    }
    // Remove marcações da Wikipedia: [1], [nota 2], [carece de fontes?], [quando?] etc.
    cleaned = cleaned.replace(/\[[^\[\]]{0,40}\]/g, '')
    return cleaned.replace(/\s+/g, ' ').replace(/\s+([,.;:!?])/g, '$1').trim()
  }

  function breakContentIntoSentences(content) {
    content.sentences = []
    content.allExtractedSentences = []

    const sentences = sentenceBoundaryDetection.sentences(content.sourceContentSanitized)
    sentences.forEach((sentence) => {
      const trimmed = sentence.trim()
      // Ignora frases que dependem da anterior (sem contexto quando isoladas numa cena)
      const dependsOnPrevious = /^(isso|isto|esse|essa|esses|essas|este|esta|estes|estas|tal|tais|até então|o resultado|a partir disso|além disso|porém|contudo|entretanto|this|these|that|those|it|they|however|the result)\b/i.test(trimmed)
      if (trimmed.length > 35 && trimmed.length < 400 && !dependsOnPrevious) {
        content.allExtractedSentences.push(trimmed)
        content.sentences.push({
          text: trimmed,
          keywords: [],
          images: []
        })
      }
    })
    // Preserva acervo amplo de frases (até 150) para permitir documentários profundos de 12+ minutos
    content.allExtractedSentences = content.allExtractedSentences.slice(0, 150)
  }

  function limitMaximumSentences(content) {
    const isShorts = content.format === 'shorts' || (content.tipo && content.tipo.includes('shorts'))
    const defaultMax = isShorts ? 4 : (content.minDurationSec >= 720 ? 32 : 12)
    const limit = content.maximumSentences || defaultMax
    content.sentences = content.sentences.slice(0, Math.max(limit, 28))
  }

  async function fetchKeywordsOfAllSentences() {
    console.log('> [text-robot] Extracting keywords with Free Local NLP Engine (replacing IBM Watson)...')
    execFileSync(PYTHON, [freeEnginePath, 'keywords'], { stdio: 'inherit' })

    // Motor de Roteiro por Regras (sem IA): gancho + missões pergunta->resposta + analogias + Quest Log
    // Desative com a variável de ambiente ROTEIRO_ENGINE=off
    if (process.env.ROTEIRO_ENGINE !== 'off') {
      console.log('> [text-robot] Building mission-based script (rule engine, no AI)...')
      execFileSync(PYTHON, [path.resolve(__dirname, 'roteiro.py')], { stdio: 'inherit' })
    }
  }
}

module.exports = robot
