const express = require('express')
const fs = require('fs')
const os = require('os')
const path = require('path')
const { exec } = require('child_process')
const state = require('./state.js')
const PYTHON = require('./py.js')

const contentDir = path.resolve(__dirname, '../content')

// YouTube rejeita '<' e '>' em título/descrição; título máx. 100, descrição máx. 5000, tags somadas máx. 500
function cleanYT(text) {
  return String(text || '').replace(/[<>]/g, '')
}
function limitTags(tags) {
  const out = []
  let total = 0
  for (const raw of tags) {
    const t = cleanYT(raw).replace(/,/g, ' ').trim().slice(0, 100)
    if (!t || out.some((o) => o.toLowerCase() === t.toLowerCase())) continue
    const cost = t.length + (t.includes(' ') ? 2 : 0) + (out.length ? 1 : 0)
    if (total + cost > 480) break
    out.push(t)
    total += cost
  }
  return out
}

const credentialsDir = path.resolve(__dirname, '../credentials')
const credentialsPath = path.resolve(credentialsDir, 'google-youtube.json')
const savedTokensPath = path.resolve(credentialsDir, 'youtube-tokens.json')

/**
 * Procura automaticamente por arquivos `client_secret_*.json` baixados do Google Cloud Console
 * na pasta `Downloads` do Windows ou dentro de `./credentials/` e importa para `credentials/google-youtube.json`.
 */
function autoImportGoogleCredentials() {
  if (!fs.existsSync(credentialsDir)) {
    fs.mkdirSync(credentialsDir, { recursive: true })
  }
  if (fs.existsSync(credentialsPath)) {
    return true
  }

  const searchDirs = [
    credentialsDir,
    path.join(os.homedir(), 'Downloads')
  ]

  for (const dir of searchDirs) {
    if (!fs.existsSync(dir)) continue
    const files = fs.readdirSync(dir)
      .filter((f) => f.endsWith('.json') && (f.startsWith('client_secret') || f.includes('google-youtube') || f.includes('meta-shape')))
      .map((f) => ({
        name: f,
        fullPath: path.join(dir, f),
        mtime: fs.statSync(path.join(dir, f)).mtimeMs
      }))
      .sort((a, b) => b.mtime - a.mtime)

    for (const file of files) {
      try {
        const raw = JSON.parse(fs.readFileSync(file.fullPath, 'utf-8'))
        const cfg = raw.web || raw.installed
        if (cfg && cfg.client_id && cfg.client_secret) {
          fs.writeFileSync(credentialsPath, JSON.stringify(raw, null, 2), 'utf-8')
          console.log(`> [youtube-robot] Credenciais OAuth importadas automaticamente de: ${file.fullPath}`)
          return true
        }
      } catch (e) {
        // Ignora JSONs que não sejam credenciais OAuth
      }
    }
  }
  return false
}

async function robot(options = {}) {
  console.log('> [youtube-robot] Starting (Integração Completa YouTube Data API v3 - Canal @jhonatan.satiro)...')
  const workDir = options.dir ? path.resolve(options.dir) : null
  let content = null
  let localMeta = null

  if (workDir && fs.existsSync(workDir)) {
    console.log(`> [youtube-robot] 📁 Operando diretamente na pasta individual: ${workDir}`)
    const metaPath = path.join(workDir, 'youtube-metadata.json')
    if (fs.existsSync(metaPath)) {
      try { localMeta = JSON.parse(fs.readFileSync(metaPath, 'utf-8')) } catch (e) {}
    }
    const contentPath = path.join(workDir, 'content.json')
    if (fs.existsSync(contentPath)) {
      try { content = JSON.parse(fs.readFileSync(contentPath, 'utf-8')) } catch (e) {}
    }
  }

  if (!content) {
    try {
      content = state.load()
    } catch (err) {
      if (!options.authOnly) throw err
      content = { lang: 'pt', prefix: '', searchTerm: '' } // apenas conexão OAuth, sem vídeo gerado ainda
    }
  }

  const isPt = (content.lang || 'pt').startsWith('pt')
  const baseTitle = `${content.prefix} ${content.searchTerm}`.trim()
  const cleanTermo = content.searchTerm ? content.searchTerm.trim() : baseTitle
  let videoTitle = cleanYT(isPt
    ? `${cleanTermo}: o que aconteceu e por que está em alta`
    : `${cleanTermo}: what happened and why it is trending`)
  if (videoTitle.length > 100) videoTitle = cleanYT(baseTitle).slice(0, 100)
  // Título específico (sem IA): pergunta viral do radar ou o fato mais forte do artigo.
  if (isPt) {
    const especifico = tituloEspecifico(content)
    if (especifico) videoTitle = cleanYT(especifico).slice(0, 100)
  }

  // Curadoria rigorosa de Hashtags no Título do Vídeo Longo (#Tema #Nicho #Documentário)
  const termoSemParenteses = cleanTermo.replace(/\s*\([^)]*\)/g, '').trim()
  const palavrasTema = termoSemParenteses.split(/\s+/).filter(Boolean)
  const tagTemaPuro = '#' + palavrasTema.map(p => p.charAt(0).toUpperCase() + p.slice(1).toLowerCase()).join('').replace(/[^\wÀ-ÿ]/g, '')

  const textoGeral = ((content.sentences || []).map(s => s.text || '').join(' ') + ' ' + (content.searchTerm || '')).toLowerCase()
  let tagNicho = ''
  if (/futebol|futebolista|goleiro|atacante|copa do mundo/i.test(textoGeral)) tagNicho = '#Futebol'
  else if (/fórmula 1|formula 1|f1\b|automobilis|piloto|kart/i.test(textoGeral)) tagNicho = '#F1'
  else if (/empresa|companhia|negócio|multinacional|mercado|ações|açúcar|etanol/i.test(textoGeral)) tagNicho = '#Negócios'
  else if (/jogo eletrônico|videogame|games|nintendo|playstation/i.test(textoGeral)) tagNicho = '#Games'
  else if (/tecnologia|software|inteligência artificial|computador|app\b/i.test(textoGeral)) tagNicho = '#Tecnologia'
  else if (/espaço|nasa|planeta|física|ciência/i.test(textoGeral)) tagNicho = '#Ciência'
  else if (/música|cantor|cantora|banda|álbum/i.test(textoGeral)) tagNicho = '#Música'
  else if (/cinema|filme|série|ator|atriz|tv/i.test(textoGeral)) tagNicho = '#Cinema'
  else if (/cidade|município|país|capital|turismo/i.test(textoGeral)) tagNicho = '#Curiosidades'
  else tagNicho = isPt ? '#História' : '#History'

  const tagFormato = isPt ? '#Explicação' : '#Explained'

  function aplicarHashtagsTituloLongo(tituloBase, tagTema, nicho, formato) {
    let limpo = tituloBase.replace(/\s*#[A-Za-z0-9À-ÿ_]+/g, '').trim()
    const sufixoMax = `${tagTema} ${nicho} ${formato}`
    const sufixoMed = `${tagTema} ${formato}`
    const sufixoMin = `${tagTema}`

    if (`${limpo} ${sufixoMax}`.length <= 100) return `${limpo} ${sufixoMax}`
    if (`${limpo} ${sufixoMed}`.length <= 100) return `${limpo} ${sufixoMed}`
    if (`${limpo} ${sufixoMin}`.length <= 100) return `${limpo} ${sufixoMin}`

    const disp = 100 - sufixoMin.length - 1
    return `${limpo.slice(0, disp).trim()} ${sufixoMin}`
  }

  videoTitle = cleanYT(aplicarHashtagsTituloLongo(videoTitle, tagTemaPuro, tagNicho, tagFormato))

  const allKeywords = []
  ;(content.sentences || []).forEach((s) => {
    ;(s.keywords || []).forEach((k) => {
      if (k && !allKeywords.includes(k)) allKeywords.push(k)
    })
  })
  const termoNorm = cleanTermo.normalize('NFD').replace(/[\u0300-\u036f]/g, '')
  const intencoesBusca = isPt
    ? [
        cleanTermo,
        termoNorm,
        `história de ${cleanTermo}`,
        `a história de ${cleanTermo}`,
        `quem foi ${cleanTermo}`,
        `quem é ${cleanTermo}`,
        `biografia de ${cleanTermo}`,
        `documentário ${cleanTermo}`,
        `documentário completo ${cleanTermo}`,
        `curiosidades sobre ${cleanTermo}`,
        `fatos sobre ${cleanTermo}`,
        `resumo ${cleanTermo}`,
        `tudo sobre ${cleanTermo}`,
        `o que aconteceu com ${cleanTermo}`,
        'jhonatan satiro',
        'canal jhonatan satiro',
        'documentário',
        'documentários em português',
        'história',
        'fatos reais',
        'curiosidades',
        'você sabia',
        'educação',
        'conhecimento',
        'fatos desconhecidos'
      ]
    : [
        cleanTermo,
        termoNorm,
        `story of ${cleanTermo}`,
        `who was ${cleanTermo}`,
        `who is ${cleanTermo}`,
        `biography ${cleanTermo}`,
        `documentary ${cleanTermo}`,
        `facts about ${cleanTermo}`,
        'documentary',
        'history',
        'explained',
        'education',
        'knowledge',
        'untold story'
      ]
  let videoTags = limitTags([...intencoesBusca, ...allKeywords])

  const chaptersLines = (content.videoChapters || [{ timestamp: '00:00', title: 'Introdução' }]).map(
    (ch) => `${ch.timestamp} - ${ch.title}`
  )

  const imageAttributions = (content.sentences || []).map((s, idx) => {
    const attr = s.imageAttribution || {}
    return `- Cena ${idx + 1}: ${attr.author || 'Wikimedia / Web Archive'} (${attr.license || 'CC / Editorial'}) - ${(content.downloadedImages || [])[idx] || ''}`
  })

  // créditos das fotos/clipes extras (robots/materiais.py) gravados na pasta do tema
  try {
    const tdf = path.join(contentDir, 'current-topic-dir.txt')
    const tdir = fs.existsSync(tdf) ? fs.readFileSync(tdf, 'utf-8').trim() : ''
    const credPath = tdir ? path.join(tdir, 'creditos-materiais.json') : ''
    if (credPath && fs.existsSync(credPath)) {
      const vistos = new Set()
      JSON.parse(fs.readFileSync(credPath, 'utf-8')).forEach((c) => {
        const linha = `- ${c.author || 'Wikimedia Commons'} (${c.license || 'CC'}) - ${c.source || ''}`
        if (!vistos.has(linha) && imageAttributions.length < 60) { vistos.add(linha); imageAttributions.push(linha) }
      })
    }
  } catch (e) {}

  const disclaimer = content.monetizationAudit?.editorialDisclaimer
    ? `\n⚠️ ${content.monetizationAudit.editorialDisclaimer}\n`
    : ''

  // Hashtags de Alto Engajamento e SEO Cirúrgico do Tema
  const tagTemaCompleto = '#' + cleanTermo.replace(/[^\wÀ-ÿ]/g, '')
  const kwTags = (content.sentences || [])
    .flatMap((s) => s.keywords || [])
    .filter((k) => k && k.length >= 4 && !cleanTermo.toLowerCase().includes(k.toLowerCase()))
    .slice(0, 3)
    .map((k) => '#' + k.charAt(0).toUpperCase() + k.slice(1).replace(/[^\wÀ-ÿ]/g, ''))

  const hashtags = isPt
    ? Array.from(new Set([tagTemaPuro, '#Documentário', '#História', tagTemaCompleto, ...kwTags, '#Curiosidades', '#VocêSabia', '#JhonatanSatiro'])).filter(Boolean)
    : Array.from(new Set([tagTemaPuro, '#Documentary', '#History', tagTemaCompleto, ...kwTags, '#Curiosities', '#Facts'])).filter(Boolean)
  const topoHashtags = hashtags.slice(0, 3).join(' ')

  let videoDescription = [
    topoHashtags,
    '',
    isPt
      ? `📌 Neste vídeo, explicamos o que aconteceu com ${cleanTermo} e por que o assunto está em alta.`
      : `📌 In this video, we explain what happened with ${cleanTermo} and why the topic is trending.`,
    '',
    isPt
      ? `🔍 Neste vídeo:\n• O contexto e os fatos principais de ${cleanTermo}\n• Por que o assunto está sendo comentado\n• O que ainda não se sabe, quando for o caso`
      : `🔍 In this video:\n• The context and main facts about ${cleanTermo}\n• Why the topic is being discussed\n• What is still unknown, when applicable`,
    disclaimer,
    isPt ? '⏱️ CAPÍTULOS DO VÍDEO:' : '⏱️ VIDEO CHAPTERS:',
    ...chaptersLines,
    '',
    isPt ? '📖 ROTEIRO E ANÁLISE POR ATO:' : '📖 ACT-BY-ACT BREAKDOWN:',
    ...(content.sentences || []).map((sentence) => `• [${sentence.chapterTitle || 'Ato'}] ${sentence.text}`),
    '',
    isPt
      ? '📚 FONTES DE PESQUISA E LICENÇAS (CREATIVE COMMONS / ATRIBUIÇÃO):'
      : '📚 RESEARCH SOURCES & CREATIVE COMMONS ATTRIBUTIONS:',
    `- Fonte Base (CC BY-SA 4.0): ${content.wikipediaUrl || `https://${isPt ? 'pt' : 'en'}.wikipedia.org/wiki/${encodeURIComponent(content.searchTerm)}`}`,
    `- Trilha sonora: gerada por software (${content.bgmMood || 'tech-futuristic'}), sem música de terceiros`,
    ...imageAttributions,
    '',
    isPt
      ? '🔔 Gostou do conteúdo? Inscreva-se no canal @jhonatan.satiro e ative as notificações!\n💬 Qual fato dessa história mais te surpreendeu?\n\nℹ️ Narração sintética (voz gerada por IA) e apresentador virtual (avatar). As imagens e os clipes têm licença livre; os créditos estão acima.'
      : '🔔 Enjoyed the video? Subscribe to @jhonatan.satiro and turn on notifications!\n\nSynthetic narration (AI-generated voice) and a virtual presenter (avatar). Images and clips are licensed; credits are listed above.',
    '',
    hashtags.join(' ')
  ].filter(Boolean).join('\n')
  videoDescription = cleanYT(videoDescription)
  if (videoDescription.length > 5000) videoDescription = videoDescription.slice(0, 4990) + '\n...'

  // Metadados específicos da pasta individual do vídeo
  if (localMeta) {
    if (localMeta.title) videoTitle = cleanYT(localMeta.title).slice(0, 100)
    if (localMeta.description) videoDescription = cleanYT(localMeta.description).slice(0, 5000)
    if (Array.isArray(localMeta.tags) && localMeta.tags.length) videoTags = limitTags(localMeta.tags)
    if (localMeta.searchTerm) content.searchTerm = localMeta.searchTerm
    console.log(`> [youtube-robot] Metadados carregados da pasta individual: "${videoTitle}"`)
  }

  // Revisão manual (app): título/descrição/tags editados antes de aprovar -> content/youtube-override.json
  const overridePath = path.join(contentDir, 'youtube-override.json')
  if (fs.existsSync(overridePath)) {
    try {
      const ov = JSON.parse(fs.readFileSync(overridePath, 'utf-8'))
      if (ov.title) videoTitle = cleanYT(ov.title).slice(0, 100)
      if (ov.description) videoDescription = cleanYT(ov.description).slice(0, 5000)
      if (Array.isArray(ov.tags) && ov.tags.length) videoTags = limitTags(ov.tags)
      console.log('> [youtube-robot] Usando título/descrição revisados no app')
    } catch (e) {
      console.log(`> [youtube-robot] Aviso: youtube-override.json inválido (${e.message})`)
    }
  }

  // Agendamento: YOUTUBE_PUBLISH_AT (ISO 8601, ex. 2026-11-08T09:00:00-03:00). O YouTube exige 'private' + publishAt.
  const publishAt = options.publishAt || process.env.YOUTUBE_PUBLISH_AT || ''
  const privacyStatus = publishAt
    ? 'private'
    : (options.privacyStatus || content.privacyStatus || process.env.YOUTUBE_PRIVACY || 'public')

  // Salva sempre os metadados prontos do YouTube em ./content/youtube-metadata.json
  const metadataPath = path.resolve(__dirname, '../content/youtube-metadata.json')
  const auditPath = path.resolve(__dirname, '../content/monetization-audit.json')
  if (!options.authOnly) fs.writeFileSync(
    metadataPath,
    JSON.stringify(
      {
        channelId: 'UCrtwJqjr28ewq25vgwFKBCA',
        channelHandle: '@jhonatan.satiro',
        gcpProjectId: 'meta-shape-513011-v5',
        title: videoTitle,
        description: videoDescription,
        tags: videoTags,
        categoryId: '27', // 27 = Education (Educação)
        defaultLanguage: isPt ? 'pt-BR' : 'en-US',
        defaultAudioLanguage: isPt ? 'pt-BR' : 'en-US',
        privacyStatus: privacyStatus,
        bgmMood: content.bgmMood || 'tech-futuristic',
        selfDeclaredMadeForKids: false,
        containsSyntheticMedia: true,
        monetizationScore: content.monetizationAudit?.monetizationScore || 100,
        monetizationAuditFile: auditPath,
        videoFile: path.resolve(__dirname, '../content/output.mp4'),
        thumbnailFile: path.resolve(__dirname, '../content/youtube-thumbnail.jpg')
      },
      null,
      2
    ),
    'utf-8'
  )

  // Copia os metadados para a pasta exclusiva do tema (content/temas/<tema>/)
  // Só quando NÃO há --dir: com --dir os metadados já pertencem àquela pasta. (Antes, publicar o Short 2
  // sobrescrevia os metadados do Short 3, que era a "última pasta" apontada em current-topic-dir.txt.)
  const topicDirFile = path.resolve(__dirname, '../content/current-topic-dir.txt')
  const topicDir = fs.existsSync(topicDirFile) ? fs.readFileSync(topicDirFile, 'utf-8').trim() : ''
  if (!workDir && topicDir && fs.existsSync(topicDir)) {
    try { fs.copyFileSync(metadataPath, path.join(topicDir, 'youtube-metadata.json')) } catch (e) {}
  }

  if (options.skipUpload || process.argv.includes('--skip-upload') || process.env.SKIP_YOUTUBE_UPLOAD === '1') {
    console.log(`> [youtube-robot] Metadados gerados com sucesso em: ${metadataPath} (Upload pulado via --skip-upload)`)
    return
  }

  autoImportGoogleCredentials()

  if (!fs.existsSync(credentialsPath)) {
    console.log('> [youtube-robot] Arquivo "credentials/google-youtube.json" ainda não encontrado.')
    console.log('> [youtube-robot] Para conectar sua conta Google (Projeto YoutubeCreator: meta-shape-513011-v5), execute:')
    console.log('>                 CONECTAR_YOUTUBE.bat   (ou: node conectar_youtube.js)')
    console.log(`> [youtube-robot] Vídeo Final Pronto:     ${path.resolve(__dirname, '../content/output.mp4')}`)
    console.log(`> [youtube-robot] Thumbnail Final Pronta: ${path.resolve(__dirname, '../content/youtube-thumbnail.jpg')}`)
    console.log(`> [youtube-robot] Metadados Salvos em:    ${metadataPath}`)
    return
  }

  const google = require('googleapis').google
  const youtube = google.youtube({ version: 'v3' })
  const OAuth2 = google.auth.OAuth2

  await authenticateWithOAuth(google, OAuth2, youtube)
  if (options.authOnly) {
    return
  }
  // Trava: imagens "editorial / fair use" (sem licença verificada) bloqueiam a publicação
  if (process.env.PUBLICAR_COM_IMAGEM_EDITORIAL !== '1') {
    const editoriais = (content.sentences || []).filter((s) => /editorial|fair use/i.test((s.imageAttribution || {}).license || ''))
    if (editoriais.length > 0) {
      throw new Error(`${editoriais.length} imagem(ns) sem licença verificada (editorial / fair use). Troque por imagem CC ou de domínio público, ou defina PUBLICAR_COM_IMAGEM_EDITORIAL=1 para publicar mesmo assim.`)
    }
  }
  // Cada publicação consome a aprovação do comentário do autor (arquivada, não apagada)
  function consumirAprovacaoComentario(info) {
    try {
      const p = path.join(contentDir, 'comentario-status.json')
      if (!fs.existsSync(p)) return
      fs.renameSync(p, path.join(contentDir, `comentario-status-usado-${Date.now()}.json`))
      console.log(`> [youtube-robot] Aprovação do comentário consumida pelo vídeo ${info && info.id ? info.id : '(sem id)'}.`)
    } catch (e) {
      console.log(`> [youtube-robot] Aviso: não consegui arquivar comentario-status.json (${e.message})`)
    }
  }
  // Trava: não publica se a coleta de materiais foi insuficiente (content/coleta-status.json)
  const statusColetaPath = path.join(contentDir, 'coleta-status.json')
  if (fs.existsSync(statusColetaPath) && process.env.PUBLICAR_COM_POUCO_MATERIAL !== '1') {
    let st = null
    try { st = JSON.parse(fs.readFileSync(statusColetaPath, 'utf-8')) } catch (e) { st = null }
    if (st && st.insuficiente) {
      throw new Error(`coleta insuficiente (${st.fotos} fotos e ${st.clipes} clipes; mínimo ${st.minimo_fotos} fotos e ${st.minimo_clipes} clipes). Revise o material ou defina PUBLICAR_COM_POUCO_MATERIAL=1 para publicar mesmo assim.`)
    }
  }
  // Trava: exige comentário próprio do autor (gerado por robots/roteiro.py em content/comentario-status.json)
  if (process.env.PUBLICAR_SEM_COMENTARIO !== '1') {
    const statusComentarioPath = path.join(contentDir, 'comentario-status.json')
    let sc = null
    try { sc = fs.existsSync(statusComentarioPath) ? JSON.parse(fs.readFileSync(statusComentarioPath, 'utf-8')) : null } catch (e) { sc = null }
    if (!sc || sc.usado !== true) {
      throw new Error('falta o comentário próprio do autor. Escreva content\\comentario-autor.txt (mín. 200 caracteres), gere o vídeo de novo ou defina PUBLICAR_SEM_COMENTARIO=1.')
    }
  }
  const videoInformation = await uploadVideo(youtube)
  consumirAprovacaoComentario(videoInformation)
  await uploadThumbnail(youtube, videoInformation)
  await postEngagementComment(youtube, videoInformation, content)
  // Pasta individual do vídeo: apaga logo após a publicação confirmada (thumbnail e comentário já feitos)
  try {
    const pastaAlvo = workDir && fs.existsSync(workDir) ? workDir : null
    const ehPastaDeVideo = pastaAlvo && (path.basename(pastaAlvo) === 'video_longo' || (path.basename(path.dirname(pastaAlvo)) === 'shorts' && /^parte_\d+$/.test(path.basename(pastaAlvo))))
    if (ehPastaDeVideo && videoInformation && videoInformation.id) {
      const check = await youtube.videos.list({ part: 'id,status', id: videoInformation.id })
      if (!check.data.items || check.data.items.length === 0) throw new Error('vídeo não encontrado no YouTube; pasta mantida')
      fs.rmSync(pastaAlvo, { recursive: true, force: true })
      console.log('> [youtube-robot] 🗑️ Pasta do vídeo apagada após publicação confirmada: ' + pastaAlvo)
    }
  } catch (delErr) {
    console.log('> [youtube-robot] Aviso: pasta do vídeo não apagada (' + delErr.message + ')')
  }

  // Sempre após publicação com sucesso no YouTube, deleta completamente todos os lixos e temas já publicados
  try {
    const { execFileSync } = require('child_process')
    const cleanerPath = path.resolve(__dirname, 'limpar_publicados.py')
    if (process.env.VIDEO_MAKER_SEM_LIMPEZA === '1') {
      console.log('> [youtube-robot] Limpeza adiada: publicação em lote em andamento (roda uma vez no fim).')
    } else if (fs.existsSync(cleanerPath)) {
      console.log('\n> [youtube-robot] 🧹 Executando limpeza automática pós-publicação para liberação de espaço...')
      execFileSync(PYTHON, [cleanerPath], { stdio: 'inherit' })
    }
  } catch (cleanErr) {
    console.log('> [youtube-robot] Aviso na limpeza pós-publicação:', cleanErr.message)
  }

  async function authenticateWithOAuth(google, OAuth2, youtube) {
    const OAuthClient = await createOAuthClient(OAuth2)

    // Atualiza automaticamente o arquivo de tokens se o Google emitir um novo access_token
    OAuthClient.on('tokens', (newTokens) => {
      let existing = {}
      if (fs.existsSync(savedTokensPath)) {
        try {
          existing = JSON.parse(fs.readFileSync(savedTokensPath, 'utf-8'))
        } catch (e) {}
      }
      const merged = { ...existing, ...newTokens }
      fs.writeFileSync(savedTokensPath, JSON.stringify(merged, null, 2), 'utf-8')
    })

    if (fs.existsSync(savedTokensPath)) {
      console.log('> [youtube-robot] Usando tokens OAuth salvos em credentials/youtube-tokens.json')
      let tokens = {}
      try { tokens = JSON.parse(fs.readFileSync(savedTokensPath, 'utf-8')) } catch (e) {}
      OAuthClient.setCredentials(tokens)
      google.options({ auth: OAuthClient })
      const ok = tokens.refresh_token || tokens.access_token ? await verifyConnectedChannel(youtube) : false
      if (ok) return
      console.log('> [youtube-robot] Token salvo inválido/expirado. Refazendo autorização no navegador...')
      fs.unlinkSync(savedTokensPath)
    }

    if (process.env.YOUTUBE_NAO_INTERATIVO === '1') {
      // Rotina automática (PC sozinho às 06:00): não dá para esperar alguém clicar no navegador
      throw new Error('Login do YouTube expirou. Abra o app e clique em "Testar conexão do YouTube" (ou rode CONECTAR_YOUTUBE.bat).')
    }
    const webServer = await startWebServer()
    requestUserConsent(OAuthClient)
    const authorizationToken = await waitForGoogleCallback(webServer)
    await requestGoogleForAccessTokens(OAuthClient, authorizationToken)
    google.options({ auth: OAuthClient })
    await verifyConnectedChannel(youtube)
    await stopWebServer(webServer)
  }

  async function createOAuthClient(OAuth2) {
    const rawCreds = JSON.parse(fs.readFileSync(credentialsPath, 'utf-8'))
    const clientConfig = rawCreds.web || rawCreds.installed
    const configuredRedirects = clientConfig.redirect_uris || []
    let redirectUri = 'http://localhost:5000/oauth2callback'
    if (configuredRedirects.length > 0) {
      if (configuredRedirects.includes('http://localhost:5000/oauth2callback')) {
        redirectUri = 'http://localhost:5000/oauth2callback'
      } else if (configuredRedirects[0] === 'http://localhost') {
        // Clientes do tipo "App para Computador (Desktop)" aceitam qualquer porta em http://localhost
        redirectUri = 'http://localhost:5000/oauth2callback'
      } else {
        redirectUri = configuredRedirects[0]
      }
    }
    return new OAuth2(clientConfig.client_id, clientConfig.client_secret, redirectUri)
  }

  function startWebServer() {
    return new Promise((resolve, reject) => {
      const port = 5000
      const app = express()
      // http.createServer: no Express 5 o callback do app.listen também dispara em erro,
      // o que fazia o log dizer "aguardando" com a porta ocupada e o processo sair em silêncio
      const server = require('http').createServer(app)
      server.once('error', (err) => {
        if (err.code === 'EADDRINUSE') {
          reject(new Error('Porta 5000 ocupada por outro programa. Rode no PowerShell: Get-Process -Id (Get-NetTCPConnection -LocalPort 5000).OwningProcess  e feche esse programa.'))
        } else {
          reject(err)
        }
      })
      server.listen(port, '127.0.0.1', () => {
        console.log(`> [youtube-robot] Servidor OAuth local aguardando em http://localhost:${port}`)
        resolve({ app, server })
      })
    })
  }

  function requestUserConsent(OAuthClient) {
    const consentUrl = OAuthClient.generateAuthUrl({
      access_type: 'offline',
      prompt: 'consent',
      scope: [
        'https://www.googleapis.com/auth/youtube.upload',
        'https://www.googleapis.com/auth/youtube',
        'https://www.googleapis.com/auth/youtube.readonly',
        'https://www.googleapis.com/auth/youtube.force-ssl'
      ]
    })
    console.log(`> [youtube-robot] Abrindo navegador para autorização Google OAuth2:\n  ${consentUrl}`)
    exec(`start "" "${consentUrl}"`)
  }

  function waitForGoogleCallback(webServer) {
    return new Promise((resolve, reject) => {
      console.log('> [youtube-robot] Aguardando sua confirmação na aba do navegador (até 10 min)...')
      const limite = setTimeout(() => {
        try { webServer.server.close() } catch (e) {}
        reject(new Error('Tempo esgotado (10 min) esperando a autorização do Google no navegador.'))
      }, 10 * 60 * 1000)
      if (limite.unref) limite.unref()
      const handler = (req, res) => {
        if (req.query.error) {
          res.status(400).send(`<h1>Erro na Autenticação: ${req.query.error}</h1>`)
          return reject(new Error(req.query.error))
        }
        const authCode = req.query.code
        if (!authCode) {
          return res.status(200).send('Aguardando código OAuth...')
        }
        clearTimeout(limite)
        console.log('> [youtube-robot] Autorização concedida com sucesso!')
        res.send(`
          <html>
            <body style="background:#0B132B;color:#fff;font-family:Segoe UI,sans-serif;text-align:center;padding-top:80px;">
              <h1 style="color:#FFB81C;">✅ Canal Conectado com Sucesso!</h1>
              <p>O token permanente foi salvo em <code>credentials/youtube-tokens.json</code>.</p>
              <p>Você já pode fechar esta aba e voltar ao terminal.</p>
            </body>
          </html>
        `)
        resolve(authCode)
      }
      webServer.app.get('/oauth2callback', handler)
      webServer.app.get('/', handler)
    })
  }

  function requestGoogleForAccessTokens(OAuthClient, authorizationToken) {
    return new Promise((resolve, reject) => {
      OAuthClient.getToken(authorizationToken, (error, tokens) => {
        if (error) {
          return reject(error)
        }
        console.log('> [youtube-robot] Tokens de acesso e refresh_token recebidos e salvos!')
        OAuthClient.setCredentials(tokens)
        fs.writeFileSync(savedTokensPath, JSON.stringify(tokens, null, 2), 'utf-8')
        resolve()
      })
    })
  }

  async function verifyConnectedChannel(youtube) {
    try {
      const res = await youtube.channels.list({ part: 'snippet,statistics', mine: true })
      const ch = res.data.items && res.data.items[0]
      if (ch) {
        console.log(`> [youtube-robot] Conectado ao Canal: "${ch.snippet.title}" (ID: ${ch.id} | Inscritos: ${ch.statistics.subscriberCount})`)
        return true
      }
      console.log('> [youtube-robot] Aviso: nenhuma conta de canal encontrada para este login.')
      return true
    } catch (err) {
      console.log(`> [youtube-robot] Aviso ao verificar canal: ${err.message}`)
      const msg = String(err.message || '')
      return !/invalid_grant|invalid_token|unauthorized|No refresh token|401/i.test(msg)
    }
  }

  function stopWebServer(webServer) {
    return new Promise((resolve) => {
      webServer.server.close(() => resolve())
      if (webServer.server.closeAllConnections) webServer.server.closeAllConnections()
    })
  }

  async function uploadVideo(youtube) {
    let videoFilePath = null
    if (options.videoFile && fs.existsSync(options.videoFile)) {
      videoFilePath = path.resolve(options.videoFile)
    } else if (workDir && fs.existsSync(workDir)) {
      const preferred = ['output.mp4', 'shorts.mp4', 'short_parte1.mp4', 'short_parte2.mp4', 'short_parte3.mp4', 'video_longo.mp4']
      for (const p of preferred) {
        const fp = path.join(workDir, p)
        if (fs.existsSync(fp)) { videoFilePath = fp; break }
      }
      if (!videoFilePath) {
        const mp4s = fs.readdirSync(workDir).filter(f => f.endsWith('.mp4')).map(f => path.join(workDir, f))
        if (mp4s.length) videoFilePath = mp4s[0]
      }
    }
    if (!videoFilePath) {
      const mp4 = path.join(contentDir, 'output.mp4')
      const mov = path.join(contentDir, 'output.mov')
      videoFilePath = fs.existsSync(mp4) ? mp4 : (fs.existsSync(mov) ? mov : null)
    }
    if (!videoFilePath || !fs.existsSync(videoFilePath)) {
      throw new Error(`Vídeo não encontrado para upload. Especifique --file ou gere o vídeo antes de publicar.`)
    }
    const videoFileSize = fs.statSync(videoFilePath).size
    console.log(`> [youtube-robot] 📹 Enviando arquivo: ${videoFilePath} (${(videoFileSize / (1024*1024)).toFixed(1)} MB)`)

    const requestParameters = {
      part: 'snippet,status',
      requestBody: {
        snippet: {
          title: videoTitle,
          description: videoDescription,
          tags: videoTags,
          categoryId: '27',
          defaultLanguage: isPt ? 'pt-BR' : 'en-US',
          defaultAudioLanguage: isPt ? 'pt-BR' : 'en-US'
        },
        status: {
          privacyStatus: privacyStatus,
          ...(publishAt ? { publishAt: new Date(publishAt).toISOString() } : {}),
          selfDeclaredMadeForKids: false,
          embeddable: true,
          publicStatsViewable: true,
          containsSyntheticMedia: true
        }
      },
      media: {
        body: fs.createReadStream(videoFilePath)
      }
    }

    console.log(`> [youtube-robot] Iniciando upload do vídeo para o YouTube (visibilidade: ${privacyStatus})...`)
    const youtubeResponse = await youtube.videos.insert(requestParameters, {
      onUploadProgress: onUploadProgress
    })

    console.log(`> [youtube-robot] 🎉 VÍDEO PUBLICADO NO YOUTUBE: https://youtu.be/${youtubeResponse.data.id}`)
    if (publishAt) {
      console.log(`> [youtube-robot] ⏰ Agendado para ficar público em: ${new Date(publishAt).toLocaleString('pt-BR')}`)
    }
    // Registro do último upload com o tema correto identificado
    const temaPublicado = content.searchTerm || (localMeta && localMeta.searchTerm) || cleanTermo || options.tema || 'Vídeo'
    const recibo = {
      videoId: youtubeResponse.data.id,
      url: `https://youtu.be/${youtubeResponse.data.id}`,
      title: videoTitle,
      tema: temaPublicado,
      publishAt: publishAt || null,
      enviadoEm: new Date().toISOString()
    }
    fs.writeFileSync(path.join(contentDir, 'ultimo-upload.json'), JSON.stringify(recibo, null, 2), 'utf-8')
    if (workDir) {
      try {
        fs.writeFileSync(path.join(workDir, 'youtube-publicado.json'), JSON.stringify(recibo, null, 2), 'utf-8')
        fs.writeFileSync(path.join(workDir, 'controle.json'), JSON.stringify({
          tema: temaPublicado,
          status: 'publicado',
          url: recibo.url,
          videoId: recibo.videoId,
          publicadoEm: recibo.enviadoEm
        }, null, 2), 'utf-8')
      } catch (e) {}
    }
    // Também registra o link publicado dentro da pasta do tema apontada por current-topic-dir
    try {
      const tdf = path.join(contentDir, 'current-topic-dir.txt')
      const tdir = fs.existsSync(tdf) ? fs.readFileSync(tdf, 'utf-8').trim() : ''
      // Só sem --dir. Com --dir o recibo vai apenas para a pasta do próprio vídeo: antes o recibo do Short 2
      // era copiado para a pasta do Short 3, que ficava marcado como "publicado" sem nunca ter sido enviado.
      if (!workDir && tdir && fs.existsSync(tdir)) {
        fs.copyFileSync(path.join(contentDir, 'ultimo-upload.json'), path.join(tdir, 'youtube-publicado.json'))
      }
    } catch (e) {}
    // Registra automaticamente no histórico consolidado (content/historico-temas.json)
    // (prefixoPublicado e isShorts não existiam neste escopo: o ReferenceError era engolido pelo catch
    //  e nenhum vídeo publicado pela campanha/rotina entrava no histórico.)
    const prefixoPublicado = content.prefix || (localMeta && localMeta.prefix) || ''
    const isShorts = /#shorts/i.test(videoTitle) || (localMeta && localMeta.tipo === 'shorts') || content.tipo === 'shorts'
    try {
      const histPath = path.join(contentDir, 'historico-temas.json')
      const hist = fs.existsSync(histPath) ? JSON.parse(fs.readFileSync(histPath, 'utf-8')) : []
      if (!hist.some((h) => h.videoId === recibo.videoId)) {
        hist.push({
          tema: temaPublicado,
          chave: String(temaPublicado || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, ''),
          prefixo: prefixoPublicado || '',
          tipo: isShorts ? 'shorts' : 'longo',
          origem: 'youtube_robot',
          titulo: recibo.title,
          title: recibo.title,
          videoId: recibo.videoId,
          url: recibo.url,
          data: recibo.enviadoEm,
          publicadoEm: recibo.enviadoEm,
          publishAt: recibo.publishAt,
          status: recibo.publishAt ? 'agendado' : privacyStatus
        })
        fs.writeFileSync(histPath, JSON.stringify(hist, null, 2), 'utf-8')
      }
    } catch (e) {
      console.log(`> [youtube-robot] Aviso: não consegui gravar o histórico (${e.message})`)
    }

    if (fs.existsSync(path.join(contentDir, 'youtube-override.json'))) fs.unlinkSync(path.join(contentDir, 'youtube-override.json'))
    return youtubeResponse.data

    function onUploadProgress(event) {
      const progress = Math.round((event.bytesRead / videoFileSize) * 100)
      console.log(`> [youtube-robot] Upload: ${progress}% concluído`)
    }
  }

  async function uploadThumbnail(youtube, videoInformation) {
    const videoId = videoInformation.id
    let videoThumbnailFilePath = null
    if (options.thumbnailFile && fs.existsSync(options.thumbnailFile)) {
      videoThumbnailFilePath = path.resolve(options.thumbnailFile)
    } else if (workDir && fs.existsSync(workDir)) {
      const preferred = ['youtube-thumbnail.jpg', 'shorts-capa.jpg', 'thumbnail.jpg', 'short_thumbnail.jpg']
      for (const p of preferred) {
        const fp = path.join(workDir, p)
        if (fs.existsSync(fp)) { videoThumbnailFilePath = fp; break }
      }
    }
    if (!videoThumbnailFilePath) {
      const cand = path.join(contentDir, 'youtube-thumbnail.jpg')
      if (fs.existsSync(cand)) videoThumbnailFilePath = cand
    }
    if (!videoThumbnailFilePath || !fs.existsSync(videoThumbnailFilePath)) return

    try {
      await youtube.thumbnails.set({
        videoId: videoId,
        media: {
          mimeType: 'image/jpeg',
          body: fs.createReadStream(videoThumbnailFilePath)
        }
      })
      console.log('> [youtube-robot] 🖼️ Thumbnail personalizada enviada com sucesso!')
    } catch (err) {
      console.log(`> [youtube-robot] Aviso ao enviar thumbnail personalizada: ${err.message}`)
    }
  }

  async function postEngagementComment(youtube, videoInformation, content) {
    const videoId = videoInformation.id
    const term = content.searchTerm || 'este tema'
    const title = (videoInformation.snippet?.title || '').toLowerCase()
    const isShorts = title.includes('#shorts')

    let longVideoUrl = ''
    const histPath = path.join(contentDir, 'historico-temas.json')
    if (fs.existsSync(histPath)) {
      try {
        const hdata = JSON.parse(fs.readFileSync(histPath, 'utf-8'))
        const found = hdata.find((v) => v.tipo === 'longo' && v.tema && v.tema.toLowerCase() === term.toLowerCase() && v.url)
        if (found) longVideoUrl = found.url
      } catch (e) {}
    }

    let commentText
    if (isShorts && longVideoUrl) {
      commentText = `🎬 Quer mergulhar no documentário completo (12+ min) sobre ${term}? Assista aqui: ${longVideoUrl}\n\n👇 E conta pra gente: qual dessas revelações mais te surpreendeu?`
    } else if (isShorts) {
      commentText = `👇 E você, já conhecia todos esses fatos sobre ${term}? Deixe seu comentário e inscreva-se no canal @jhonatan.satiro para não perder as próximas curiosidades!`
    } else {
      commentText = `💬 Qual dessas missões e reviravoltas sobre ${term} mais chamou sua atenção? Deixe sua opinião nos comentários, curta o vídeo e se inscreva no canal para apoiar os próximos documentários!`
    }

    try {
      await youtube.commentThreads.insert({
        part: 'snippet',
        requestBody: {
          snippet: {
            videoId: videoId,
            topLevelComment: {
              snippet: {
                textOriginal: commentText
              }
            }
          }
        }
      })
      console.log('> [youtube-robot] 💬 Comentário oficial de engajamento publicado com sucesso!')
    } catch (err) {
      console.log(`> [youtube-robot] (Info) Publicação de comentário de engajamento: ${err.message}`)
    }
  }
}

// Título do vídeo longo a partir do conteúdo (determinístico, sem IA)
function tituloEspecifico(content) {
  const termo = String(content.searchTerm || '').trim()
  if (!termo) return ''
  const pergunta = String(process.env.VIRAL_PERGUNTA || '').trim()
  if (pergunta && pergunta.length <= 95 && !/—/.test(pergunta)) return pergunta
  // só superlativo cujo SUJEITO é o tema ("Câmara tornou-se o primeiro..."), nunca "o irmão mais velho" / "o Brasil é o maior"
  const superlativo = /(?:^|\s)(?:é|foi|tornou-se|se tornou|era|virou|será)\s+(?:(?:eleit[oa]|considerad[oa]|apontad[oa]|reconhecid[oa])(?:\s+(?:por muitos|como))?\s+)?((?:o|a) (?:primeir[oa]|mais jovem|maior|únic[oa]|melhor|mais (?:rápid[oa]|vendid[oa]|premiad[oa]|famos[oa])))(?![\wà-ú])([^,.;:]{4,80})/i
  const semAcento = (x) => x.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
  const partes = semAcento(termo).split(/\s+/).filter((w) => w.length > 2)
  const corte = /^(na|no|em|nas|nos|durante|desde|pela|pelo|ao|à|após|com|segundo|depois|antes)$/i
  const fatos = (content.allExtractedSentences || []).slice(0, 25)
  for (const f of fatos) {
    const m = f.match(superlativo)
    if (!m) continue
    const trechoAntes = f.slice(0, m.index)
    const antes = semAcento(trechoAntes).split(/\s+/).slice(-7).join(' ')
    const outroNome = trechoAntes.trim().split(/\s+/).slice(1).some((w) => /^[A-ZÀ-Ý]/.test(w) && !partes.includes(semAcento(w).replace(/[^a-z0-9]/g, '')))
    const sujeitoOculto = !outroNome && !/^(O|A|Os|As|Um|Uma)\s/.test(trechoAntes.trim())
    if (!partes.some((w) => antes.includes(w)) && !/^(ele|ela)\b/i.test(f.trim()) && !sujeitoOculto) continue
    let pal = (m[1] + m[2]).trim().split(/\s+/)
    for (let j = 6; j < pal.length; j++) if (corte.test(pal[j])) { pal = pal.slice(0, j); break }
    pal = pal.slice(0, 11)
    while (pal.length && /^(e|de|da|do|das|dos|em|no|na|que|com|a|o|um|uma|seu|sua)$/i.test(pal[pal.length - 1])) pal.pop()
    if (pal.length < 3) continue
    const trecho = pal.join(' ')
    const t = `${content.prefix ? content.prefix + ' ' : ''}${termo}: ${trecho[0].toLowerCase()}${trecho.slice(1)}`
    if (t.length <= 95) return t
  }
  // definição: "Quem é Rafael Câmara, o automobilista brasileiro? A história completa"
  const def = String(fatos[0] || '').match(/(?:^|\s)(é|foi) (um|uma) ([^,.;]{4,140})/)
  if (def) {
    let pal = def[3].split(/\s+/)
    const j = pal.findIndex((w, i) => i >= 2 && /^(que|onde|cujo|cuja|em|no|na|com|pela|pelo|para|desde|e)$/i.test(w))
    if (j > 0) pal = pal.slice(0, j)
    pal = pal.slice(0, 6)
    while (pal.length && /^(e|de|da|do|das|dos|em|no|na|que|com|a|o)$/i.test(pal[pal.length - 1])) pal.pop()
    if (pal.length >= 1) {
      const art = def[2] === 'uma' ? 'a' : 'o'
      const pre = content.prefix && /^quem/i.test(content.prefix) ? content.prefix : (def[1] === 'foi' ? 'Quem foi' : '')
      if (pre) {
        const t = `${pre} ${termo}, ${art} ${pal.join(' ')}? A história completa`
        if (t.length <= 95) return t
      }
    }
  }
  return ''
}

module.exports = robot
module.exports.tituloEspecifico = tituloEspecifico
