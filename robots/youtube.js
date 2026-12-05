const express = require('express')
const fs = require('fs')
const os = require('os')
const path = require('path')
const { exec } = require('child_process')
const state = require('./state.js')
const PYTHON = require('./py.js')

// Global: histórico, status de coleta e de comentário (compartilhados entre execuções)
const globalContentDir = path.resolve(__dirname, '../content')
// Por execução: campanha_maker define VM_EXEC_DIR. Sem a variável, usa content/ (comportamento antigo).
const contentDir = process.env.VM_EXEC_DIR ? path.resolve(process.env.VM_EXEC_DIR) : globalContentDir

// YouTube rejeita '<' e '>' em título/descrição; título máx. 100, descrição máx. 5000, tags somadas máx. 500
function cleanYT(text) {
  return String(text || '').replace(/[<>]/g, '')
}
function limitTags(tags) {
  const out = []
  let total = 0
  for (const raw of tags) {
    let t = cleanYT(raw).replace(/,/g, ' ').trim()
    if (!t) continue
    if (t.length > 30) {
      // YouTube descarta silenciosamente tags com mais de 30 caracteres:
      // corta na última palavra completa dentro do limite (mín. 4 chars).
      const cortado = t.slice(0, 30).replace(/\s+\S*$/, '').trim()
      if (cortado.length < 4) continue
      t = cortado
    }
    if (out.some((o) => o.toLowerCase() === t.toLowerCase())) continue
    const cost = t.length + (t.includes(' ') ? 2 : 0) + (out.length ? 1 : 0)
    if (total + cost > 480) break
    out.push(t)
    total += cost
  }
  return out
}

const credentialsDir = path.resolve(__dirname, '../credentials')

// Trava de duplicado/re-upload (decisão do Jhonatan, 2026-12-05): antes de subir,
// o upload é bloqueado quando o mesmo tema+canal+tipo já foi publicado nos últimos
// 60 dias, ou quando o mesmo título já foi publicado no mesmo canal na janela.
// Espelha `ja_publicado` de robots/shorts_regras.py (60 dias, mesma chave).
const JANELA_DUPLICADO_DIAS = 60
function chaveTema(tema) {
  return String(tema || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '')
}
function _quandoHistorico(h) {
  for (const campo of ['publicadoEm', 'data', 'publishAt', 'enviadoEm']) {
    const v = h && h[campo]
    if (!v) continue
    const d = new Date(String(v))
    if (!isNaN(d.getTime())) return d
  }
  return null
}
// Retorna o registro do histórico que bloqueia o upload, ou null. `hist` é o
// array lido de content/historico-temas.json. Registros sem data legível
// bloqueiam (mesmo critério do `ja_publicado` Python).
function verificarDuplicado(hist, { chave, canalId, tipo, titulo }) {
  const alvoTitulo = String(titulo || '').trim().toLowerCase()
  const limite = Date.now() - JANELA_DUPLICADO_DIAS * 24 * 60 * 60 * 1000
  for (let i = (hist || []).length - 1; i >= 0; i--) {
    const h = hist[i] || {}
    const hCanal = String(h.canal_id || 'jhonatan-satiro').trim()
    if (canalId && hCanal !== String(canalId).trim()) continue
    const q = _quandoHistorico(h)
    if (q !== null && q.getTime() < limite) continue
    const hChave = h.chave || chaveTema(h.tema || '')
    const mesmoTitulo = alvoTitulo && String(h.titulo || h.title || '').trim().toLowerCase() === alvoTitulo
    const mesmoTemaTipo = chave && hChave === chave && String(h.tipo || '') === String(tipo || '')
    if (mesmoTitulo || mesmoTemaTipo) return h
  }
  return null
}
const credentialsPath = path.resolve(credentialsDir, 'google-youtube.json')
const defaultTokensPath = path.resolve(credentialsDir, 'youtube-tokens.json')

/**
 * Credencial OAuth DO CANAL: credentials/channels/<id>/google-youtube-<id>.json (cópia nomeada do projeto Google Cloud).
 * Ordem: options.credentialsPath > VIDEO_MAKER_CREDENTIALS > arquivo nomeado do canal (se existir) > credencial compartilhada.
 */
function resolveCredentialsPath(options = {}) {
  const custom = options.credentialsPath || process.env.VIDEO_MAKER_CREDENTIALS
  if (custom) {
    const resolved = path.isAbsolute(custom) ? custom : path.resolve(__dirname, '..', custom)
    if (fs.existsSync(resolved)) return resolved
  }
  const ch = (options.channel || process.env.VIDEO_MAKER_CHANNEL || '').trim()
  if (ch && ch !== 'jhonatan-satiro') {
    const safe = ch.toLowerCase().replace(/[^a-z0-9-]+/g, '-').replace(/^-+|-+$/g, '') || 'canal'
    const p = path.resolve(credentialsDir, 'channels', safe, `google-youtube-${safe}.json`)
    if (fs.existsSync(p)) return p
  }
  return credentialsPath
}

/**
 * Caminhos candidatos do token OAuth do canal (sem ler valores):
 * - declarado: content/canais.json -> tokens_path (usado por conectar_youtube.js e integracao_canais.js)
 * - canais: credentials/channels/<id>/youtube-tokens.json (usado historicamente por este robô)
 * As duas cópias existem hoje e são idênticas; quando divergirem (ex.: reconexão
 * gera refresh_token novo num só lugar), vale a mais recentemente modificada.
 */
function caminhosTokensCandidatos(options = {}) {
  const ch = (options.channel || process.env.VIDEO_MAKER_CHANNEL || '').trim()
  const out = { declarado: '', canais: '' }
  if (!ch || ch === 'jhonatan-satiro') return out
  const safe = ch.toLowerCase().replace(/[^a-z0-9-]+/g, '-').replace(/^-+|-+$/g, '') || 'canal'
  out.canais = path.resolve(credentialsDir, 'channels', safe, 'youtube-tokens.json')
  try {
    const cj = JSON.parse(fs.readFileSync(path.resolve(__dirname, '../content/canais.json'), 'utf-8'))
    const lista = Array.isArray(cj.canais) ? cj.canais : Object.values(cj.canais || {})
    const found = lista.find((c) => c && c.id === ch)
    if (found && found.tokens_path) {
      out.declarado = path.isAbsolute(found.tokens_path)
        ? found.tokens_path
        : path.resolve(__dirname, '..', found.tokens_path)
    }
  } catch (_) {}
  return out
}

/** Espelha o conteúdo do token gravado em `origem` para o outro caminho
 *  candidato do mesmo canal, quando esse arquivo já existe (mantém as duas
 *  cópias sincronizadas após renovação/rotação de refresh_token). */
function espelharTokens(origem, options = {}) {
  try {
    const cands = caminhosTokensCandidatos(options)
    const outro = path.resolve(origem) === path.resolve(cands.declarado || '')
      ? cands.canais
      : (path.resolve(origem) === path.resolve(cands.canais || '') ? cands.declarado : '')
    if (!outro || !fs.existsSync(outro)) return
    const conteudo = fs.readFileSync(origem, 'utf-8')
    if (fs.readFileSync(outro, 'utf-8') !== conteudo) {
      fs.writeFileSync(outro, conteudo, 'utf-8')
    }
  } catch (_) {}
}

function resolveTokensPath(options = {}) {
  const custom = options.tokensPath || process.env.VIDEO_MAKER_TOKENS || process.env.VIDEO_MAKER_TOKENS_PATH
  if (custom) {
    const resolved = path.isAbsolute(custom) ? custom : path.resolve(__dirname, '..', custom)
    fs.mkdirSync(path.dirname(resolved), { recursive: true })
    return resolved
  }
  const ch = (options.channel || process.env.VIDEO_MAKER_CHANNEL || '').trim()
  if (ch && ch !== 'jhonatan-satiro') {
    const cands = caminhosTokensCandidatos(options)
    const existentes = [cands.declarado, cands.canais].filter((p) => p && fs.existsSync(p))
    if (existentes.length === 1) return existentes[0]
    if (existentes.length > 1) {
      // Divergência: vale a cópia mais recentemente modificada.
      existentes.sort((a, b) => fs.statSync(b).mtimeMs - fs.statSync(a).mtimeMs)
      return existentes[0]
    }
    // Nenhum token ainda: novos tokens passam a ser gravados no caminho
    // declarado em content/canais.json (canônico), com fallback para channels/.
    const alvo = cands.declarado || cands.canais
    fs.mkdirSync(path.dirname(alvo), { recursive: true })
    return alvo
  }
  return defaultTokensPath
}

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

function resolverIdiomaYt(rawLang) {
  const s = String(rawLang || 'pt-BR').trim()
  const l2 = s.slice(0, 2).toLowerCase()
  const mapa = {
    pt: { lang2: 'pt', ytLang: 'pt', audioLang: /^pt-(AO|PT)/i.test(s) ? 'pt-PT' : 'pt-BR' },
    es: { lang2: 'es', ytLang: 'es', audioLang: 'es' },
    fr: { lang2: 'fr', ytLang: 'fr', audioLang: 'fr' },
    en: { lang2: 'en', ytLang: 'en', audioLang: 'en-US' },
    de: { lang2: 'de', ytLang: 'de', audioLang: /^de-AT/i.test(s) ? 'de-AT' : 'de-DE' },
    it: { lang2: 'it', ytLang: 'it', audioLang: 'it-IT' }
  }
  return mapa[l2] || mapa.pt
}

function tabelaIdiomaYoutube(lang2, cleanTermo, canalHandleAtivo, usarAvatarAtivo) {
  const tabelas = {
    pt: {
      wiki: 'pt',
      titulo: `${cleanTermo}: o que aconteceu e por que está em alta`,
      tagHist: '#História',
      tagFmt: '#Explicação',
      tagDoc: '#Documentário',
      tagCur: '#Curiosidades',
      tagExtra: '#VocêSabia',
      intro: `📌 Neste vídeo, explicamos o que aconteceu com ${cleanTermo} e por que o assunto está em alta.`,
      bullets: `🔍 Neste vídeo:\n• O contexto e os fatos principais de ${cleanTermo}\n• Por que o assunto está sendo comentado\n• O que ainda não se sabe, quando for o caso`,
      caps: '⏱️ CAPÍTULOS DO VÍDEO:',
      atos: '📖 ROTEIRO E ANÁLISE POR ATO:',
      fontes: '📚 FONTES DE PESQUISA E LICENÇAS (CREATIVE COMMONS / ATRIBUIÇÃO):',
      trilhaPrefix: '- Trilha sonora: gerada por software',
      cta: `🔔 Gostou do conteúdo? Inscreva-se no canal ${canalHandleAtivo} e ative as notificações!\n💬 Qual fato dessa história mais te surpreendeu?`,
      avisoIa: usarAvatarAtivo
        ? 'Narração sintética (voz gerada por IA) e apresentador virtual (avatar). As imagens e os clipes têm licença livre; os créditos estão acima.'
        : 'Narração sintética (voz gerada por IA). As imagens e os clipes têm licença livre; os créditos estão acima.'
    },
    es: {
      wiki: 'es',
      titulo: `${cleanTermo}: qué pasó y por qué es tendencia`,
      tagHist: '#Historia',
      tagFmt: '#Explicación',
      tagDoc: '#Documental',
      tagCur: '#Curiosidades',
      tagExtra: '#SabíasQue',
      intro: `📌 En este video explicamos qué pasó con ${cleanTermo} y por qué el tema es tendencia hoy.`,
      bullets: `🔍 En este video:\n• El contexto y los hechos principales sobre ${cleanTermo}\n• Por qué todo el mundo está hablando de esto\n• Lo que aún falta por descubrir`,
      caps: '⏱️ CAPÍTULOS DEL VIDEO:',
      atos: '📖 GUION Y ANÁLISIS POR ACTO:',
      fontes: '📚 FUENTES DE INVESTIGACIÓN Y LICENCIAS (CREATIVE COMMONS):',
      trilhaPrefix: '- Música de fondo: generada por software',
      cta: `🔔 ¿Te gustó la historia? ¡Suscríbete al canal ${canalHandleAtivo} y activa la campanita!\n💬 ¿Qué parte te sorprendió más?`,
      avisoIa: usarAvatarAtivo
        ? 'Narración sintética (voz generada por IA) y presentador virtual (avatar). Las imágenes y clips cuentan con licencia abierta.'
        : 'Narración sintética (voz generada por IA). Las imágenes y clips cuentan con licencia abierta.'
    },
    fr: {
      wiki: 'fr',
      titulo: `${cleanTermo} : ce qui s'est passé et pourquoi c'est tendance`,
      tagHist: '#Histoire',
      tagFmt: '#Explication',
      tagDoc: '#Documentaire',
      tagCur: '#Curiosités',
      tagExtra: '#LeSaviezVous',
      intro: `📌 Dans cette vidéo, nous expliquons ce qui s'est passé avec ${cleanTermo} et pourquoi le sujet fait l'actualité.`,
      bullets: `🔍 Dans cette vidéo :\n• Le contexte et les faits essentiels sur ${cleanTermo}\n• Pourquoi ce sujet passionne autant en ce moment\n• Les mystères qui restent à éclaircir`,
      caps: '⏱️ CHAPITRES DE LA VIDÉO :',
      atos: '📖 RÉCIT ET ANALYSE PAR ACTE :',
      fontes: '📚 SOURCES DE RECHERCHE ET LICENCES (CREATIVE COMMONS) :',
      trilhaPrefix: '- Bande sonore : générée par logiciel',
      cta: `🔔 La vidéo vous a plu ? Abonnez-vous à la chaîne ${canalHandleAtivo} et activez la cloche !\n💬 Quel moment vous a le plus marqué ?`,
      avisoIa: usarAvatarAtivo
        ? 'Narration synthétique (voix générée par IA) et présentateur virtuel (avatar). Les images et extraits sont sous licence libre.'
        : 'Narration synthétique (voix générée par IA). Les images et extraits sont sous licence libre.'
    },
    en: {
      wiki: 'en',
      titulo: `${cleanTermo}: what happened and why it is trending`,
      tagHist: '#History',
      tagFmt: '#Explained',
      tagDoc: '#Documentary',
      tagCur: '#Facts',
      tagExtra: '#DidYouKnow',
      intro: `📌 In this video, we explain what happened with ${cleanTermo} and why the topic is trending.`,
      bullets: `🔍 In this video:\n• The context and main facts about ${cleanTermo}\n• Why the topic is being discussed right now\n• What is still unknown, when applicable`,
      caps: '⏱️ VIDEO CHAPTERS:',
      atos: '📖 ACT-BY-ACT BREAKDOWN:',
      fontes: '📚 RESEARCH SOURCES & CREATIVE COMMONS ATTRIBUTIONS:',
      trilhaPrefix: '- Soundtrack: software generated',
      cta: `🔔 Enjoyed the video? Subscribe to ${canalHandleAtivo} and turn on notifications!\n💬 Which part surprised you the most?`,
      avisoIa: usarAvatarAtivo
        ? 'Synthetic narration (AI-generated voice) and a virtual presenter (avatar). Images and clips are licensed; credits are listed above.'
        : 'Synthetic narration (AI-generated voice). Images and clips are licensed; credits are listed above.'
    },
    de: {
      wiki: 'de',
      titulo: `${cleanTermo}: Was wirklich geschah und warum es viral geht`,
      tagHist: '#Geschichte',
      tagFmt: '#Erklärt',
      tagDoc: '#Dokumentation',
      tagCur: '#Fakten',
      tagExtra: '#Wissen',
      intro: `📌 In diesem Video erklären wir die Hintergründe zu ${cleanTermo} und warum das Thema aktuell für Aufsehen sorgt.`,
      bullets: `🔍 In diesem Video:\n• Der Kontext und die wichtigsten Fakten zu ${cleanTermo}\n• Warum aktuell so intensiv darüber gesprochen wird\n• Was bisher noch ungeklärt bleibt`,
      caps: '⏱️ KAPITEL DES VIDEOS:',
      atos: '📖 SKRIPT & ANALYSE NACH KAPITELN:',
      fontes: '📚 RECHERCHEQUELLEN & LIZENZEN (CREATIVE COMMONS):',
      trilhaPrefix: '- Hintergrundmusik: softwaregeneriert',
      cta: `🔔 Hat dir das Video gefallen? Abonniere ${canalHandleAtivo} und aktiviere die Glocke!\n💬 Welcher Fakt hat dich am meisten überrascht?`,
      avisoIa: usarAvatarAtivo
        ? 'Synthetische Erzählung (KI-generierte Stimme) und virtueller Moderator (Avatar). Bilder und Clips stehen unter freier Lizenz; Quellen siehe oben.'
        : 'Synthetische Erzählung (KI-generierte Stimme). Bilder und Clips stehen unter freier Lizenz; Quellen siehe oben.'
    },
    it: {
      wiki: 'it',
      titulo: `${cleanTermo}: cosa è successo davvero e perché è in tendenza`,
      tagHist: '#Storia',
      tagFmt: '#Spiegazione',
      tagDoc: '#Documentario',
      tagCur: '#Curiosità',
      tagExtra: '#LoSapevi',
      intro: `📌 In questo video spieghiamo cosa è successo con ${cleanTermo} e perché il tema è in tendenza.`,
      bullets: `🔍 In questo video:\n• Il contesto e i fatti principali su ${cleanTermo}\n• Perché se ne sta parlando così tanto\n• I dettagli meno noti della vicenda`,
      caps: '⏱️ CAPITOLI DEL VIDEO:',
      atos: '📖 SCENEGGIATURA E ANALISI PER ATTO:',
      fontes: '📚 FONTI DI RICERCA E LICENZE (CREATIVE COMMONS):',
      trilhaPrefix: '- Colonna sonora: generata da software',
      cta: `🔔 Ti è piaciuto il video? Iscriviti al canale ${canalHandleAtivo} e attiva la campanella!\n💬 Quale dettaglio ti ha sorpreso di più?`,
      avisoIa: usarAvatarAtivo
        ? 'Narrazione sintetica (voce generata da IA) e presentatore virtuale (avatar). Immagini e clip hanno licenza libera; fonti sopra.'
        : 'Narrazione sintetica (voce generata da IA). Immagini e clip hanno licenza libera; fonti sopra.'
    }
  }
  return tabelas[lang2] || tabelas.pt
}

async function applyChannelBranding(youtube, opts = {}) {
  const rootDir = path.resolve(__dirname, '..')
  const canaisJson = path.join(globalContentDir, 'canais.json')
  const reg = fs.existsSync(canaisJson)
    ? JSON.parse(fs.readFileSync(canaisJson, 'utf-8'))
    : { canal_ativo: 'jhonatan-satiro', canais: {} }
  const cid = (opts.channel || process.env.VIDEO_MAKER_CHANNEL || reg.canal_ativo || 'jhonatan-satiro').trim()
  const perfil = opts.perfil || (reg.canais && reg.canais[cid]) || {}

  const listRes = await youtube.channels.list({ part: 'snippet,brandingSettings', mine: true })
  const ch = listRes.data.items && listRes.data.items[0]
  if (!ch) {
    throw new Error('Nenhum canal YouTube encontrado para esta conta autenticada.')
  }

  let bannerExternalUrl = null
  const rawBanner = opts.bannerPath || perfil.banner_path || ''
  if (rawBanner) {
    const absBanner = path.isAbsolute(rawBanner) ? rawBanner : path.resolve(rootDir, rawBanner)
    if (fs.existsSync(absBanner)) {
      const ext = path.extname(absBanner).toLowerCase()
      const mimeType = ext === '.png' ? 'image/png' : 'image/jpeg'
      try {
        const upRes = await youtube.channelBanners.insert({
          requestBody: {},
          media: { mimeType, body: fs.createReadStream(absBanner) }
        })
        bannerExternalUrl = (upRes.data && upRes.data.url) || null
        if (bannerExternalUrl) {
          console.log(`> [youtube-robot] Banner enviado para YouTube API (${absBanner})`)
        }
      } catch (errB) {
        console.log(`> [youtube-robot] Aviso ao enviar banner via API: ${errB.message}`)
      }
    }
  }

  const prevBranding = (ch.brandingSettings && ch.brandingSettings.channel) ? { ...ch.brandingSettings.channel } : {}
  const prevImage = (ch.brandingSettings && ch.brandingSettings.image) ? { ...ch.brandingSettings.image } : {}

  const emailParceria = String(perfil.email_parceria || 'JTSATIRO@HOTMAIL.COM').trim() || 'JTSATIRO@HOTMAIL.COM'
  let descVal = cleanYT(opts.description || perfil.descricao_canal || prevBranding.description || '')
  if (descVal && !descVal.toLowerCase().includes(emailParceria.toLowerCase())) {
    const sufixo = `\n\n📩 Parcerias / Business: ${emailParceria}`
    descVal = `${descVal.slice(0, Math.max(0, 1000 - sufixo.length))}${sufixo}`
  }
  descVal = descVal.slice(0, 1000)
  if (descVal) prevBranding.description = descVal

  const kwRaw = String(opts.keywords || perfil.palavras_chave_canal || '').trim()
  if (kwRaw) {
    const kwFmt = kwRaw
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean)
      .map((s) => (s.includes(' ') ? `"${s}"` : s))
      .join(' ')
    if (kwFmt) prevBranding.keywords = kwFmt.slice(0, 480)
  }

  const paisCod = String(opts.country || perfil.pais || '').trim().toUpperCase()
  if (paisCod && /^[A-Z]{2}$/.test(paisCod)) {
    prevBranding.country = paisCod
  }

  if (bannerExternalUrl) {
    prevImage.bannerExternalUrl = bannerExternalUrl
  }

  const reqBody = {
    id: ch.id,
    brandingSettings: {
      channel: prevBranding,
      ...(Object.keys(prevImage).length ? { image: prevImage } : {})
    }
  }

  try {
    await youtube.channels.update({
      part: 'brandingSettings',
      requestBody: reqBody
    })
    console.log(`> [youtube-robot] Identidade do canal "${ch.snippet?.title || cid}" (${ch.id}) atualizada no YouTube!`)
  } catch (errU) {
    console.log(`> [youtube-robot] Aviso ao atualizar brandingSettings: ${errU.message}`)
  }

  if (perfil.foto_perfil_path) {
    console.log(`> [youtube-robot] Foto de perfil gerada pronta em: ${perfil.foto_perfil_path} (Nota: a API v3 do YouTube atualiza banner, descrição e palavras-chave; a foto de perfil é vinculada à Conta Google/YouTube Studio).`)
  }

  return {
    ok: true,
    channelId: ch.id,
    channelTitle: ch.snippet?.title || cid,
    bannerApplied: Boolean(bannerExternalUrl),
    descriptionUpdated: Boolean(descVal)
  }
}

async function robot(options = {}) {
  // Infere canal automaticamente da pasta/metadados se options.channel não foi informado explicitamente
  if (!options.channel) {
    let inferredChannel = ''
    const probeDir = options.dir
      ? path.resolve(options.dir)
      : (options.videoFile ? path.dirname(path.resolve(options.videoFile)) : null)
    if (probeDir && fs.existsSync(probeDir)) {
      for (const mf of ['youtube-metadata.json', 'shorts-metadata.json']) {
        const mp = path.join(probeDir, mf)
        if (fs.existsSync(mp)) {
          try {
            const jm = JSON.parse(fs.readFileSync(mp, 'utf-8'))
            if (jm && jm.canal_id) { inferredChannel = String(jm.canal_id).trim(); break }
          } catch (_) {}
        }
      }
      if (!inferredChannel) {
        const normPath = probeDir.replace(/\\/g, '/')
        const mCh = normPath.match(/\/videos\/([a-z0-9-]+)\//i)
        if (mCh && mCh[1] && mCh[1] !== 'shorts' && mCh[1] !== 'video_longo') {
          inferredChannel = mCh[1]
        }
      }
    }
    if (inferredChannel) {
      options = { ...options, channel: inferredChannel }
    }
  }
  const savedTokensPath = resolveTokensPath(options)
  const credFile = () => resolveCredentialsPath(options)
  const canalIdAtivo = (options.channel || process.env.VIDEO_MAKER_CHANNEL || 'jhonatan-satiro').trim()
  let canalHandleAtivo = (options.channelHandle || process.env.VIDEO_MAKER_CHANNEL_HANDLE || '@jhonatan.satiro').trim()
  const canalApresentador = (process.env.VIDEO_MAKER_PRESENTER || process.env.VIDEO_MAKER_CHANNEL_NAME || 'Jhonatan Satiro').trim()
  let canalIdYtAtivo = (options.channelId || process.env.VIDEO_MAKER_CHANNEL_ID_YT || (canalIdAtivo === 'jhonatan-satiro' ? 'UCrtwJqjr28ewq25vgwFKBCA' : '')).trim()
  let canalTagHash = '#' + (canalHandleAtivo.replace(/^@/, '').replace(/[^\wÀ-ÿ]/g, '') || 'YouTube')
  const canalApresLower = canalApresentador.toLowerCase()
  let canalHandleLower = canalHandleAtivo.replace(/^@/, '').toLowerCase()
  console.log(`> [youtube-robot] Starting (Integração Completa YouTube Data API v3 - Canal ${canalHandleAtivo})...`)
  const workDir = options.dir ? path.resolve(options.dir) : null
  let content = null
  let localMeta = null

  if (workDir && fs.existsSync(workDir)) {
    console.log(`> [youtube-robot] 📁 Operando diretamente na pasta individual: ${workDir}`)
    for (const mf of ['youtube-metadata.json', 'shorts-metadata.json']) {
      const metaPath = path.join(workDir, mf)
      if (fs.existsSync(metaPath)) {
        try { localMeta = JSON.parse(fs.readFileSync(metaPath, 'utf-8')); break } catch (e) {}
      }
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
      if (localMeta) {
        content = {
          searchTerm: localMeta.searchTerm || localMeta.tema || localMeta.title || 'Video',
          prefix: localMeta.prefix || '',
          lang: String(localMeta.idioma || process.env.VIDEO_MAKER_LANG || 'pt-BR').slice(0, 2).toLowerCase(),
          langFull: localMeta.idioma || process.env.VIDEO_MAKER_LANG || 'pt-BR',
          title: localMeta.title || localMeta.titulo || '',
          description: localMeta.description || localMeta.descricao || '',
          tags: localMeta.tags || [],
          tipo: localMeta.tipo || (options.videoFile && /short/i.test(options.videoFile) ? 'shorts' : 'longo')
        }
      } else if (options.videoFile && fs.existsSync(options.videoFile)) {
        const baseName = path.basename(path.dirname(path.resolve(options.videoFile)))
        content = {
          searchTerm: baseName,
          prefix: '',
          lang: String(process.env.VIDEO_MAKER_LANG || 'pt-BR').slice(0, 2).toLowerCase(),
          langFull: process.env.VIDEO_MAKER_LANG || 'pt-BR',
          tipo: /short/i.test(options.videoFile) ? 'shorts' : 'longo'
        }
      } else if (options.authOnly || options.applyBranding || options.updateTitlesFile) {
        content = { lang: 'pt', prefix: '', searchTerm: '' }
      } else {
        throw err
      }
    }
  }

  let canalIdiomaCfg = ''
  let canalCfgAtual = {}
  try {
    const cjPath = path.join(globalContentDir, 'canais.json')
    if (fs.existsSync(cjPath)) {
      const cj = JSON.parse(fs.readFileSync(cjPath, 'utf-8'))
      const listaCh = Array.isArray(cj.canais) ? cj.canais : Object.values(cj.canais || {})
      const foundCh = listaCh.find(c => c && c.id === canalIdAtivo) || listaCh.find(c => c && c.handle === canalHandleAtivo)
      if (foundCh) {
        canalCfgAtual = foundCh
        if (foundCh.idioma) canalIdiomaCfg = String(foundCh.idioma).trim()
        if (foundCh.handle && !options.channelHandle) {
          canalHandleAtivo = String(foundCh.handle).trim()
          canalTagHash = '#' + (canalHandleAtivo.replace(/^@/, '').replace(/[^\wÀ-ÿ]/g, '') || 'YouTube')
          canalHandleLower = canalHandleAtivo.replace(/^@/, '').toLowerCase()
        }
      }
    }
    if (!canalIdiomaCfg && canalIdAtivo === 'inside-hidden-tech') canalIdiomaCfg = 'en-US'
  } catch (e) {}
  const seoCanalCfg = (canalCfgAtual && canalCfgAtual.seo_padrao_videos) || {}
  const padraoPubCfg = (canalCfgAtual && canalCfgAtual.padrao_publicacao) || {}
  // BUG CORRIGIDO (frente C, 05/12/2026): o categoria_id de nível superior do canal
  // era ignorado — jhonatan-diaadia caía no padrão '27' (Education) em vez de '22'
  // (People & Blogs) e spot-the-glitch em '27' em vez de '24' (Entertainment).
  const categoriaIdCanal = String(seoCanalCfg.categoria_id || padraoPubCfg.categoria_id || canalCfgAtual.categoria_id || '27').trim() || '27'
  if (!canalIdYtAtivo && canalCfgAtual.youtube_channel_id) canalIdYtAtivo = String(canalCfgAtual.youtube_channel_id).trim()
  const isCanalAutentico = Boolean(canalCfgAtual && canalCfgAtual.autentico_camera)
  const containsSyntheticMediaCanal =
    canalCfgAtual && typeof canalCfgAtual.contains_synthetic_media === 'boolean'
      ? canalCfgAtual.contains_synthetic_media
      : !isCanalAutentico
  const isVideoShort = Boolean(
    (options.videoFile && /short/i.test(options.videoFile)) ||
    /short/i.test(String(localMeta?.tipo || '')) ||
    /short/i.test(String(localMeta?.title || ''))
  )
  const tagsFixasCanal = Array.isArray(seoCanalCfg[isVideoShort ? 'tags_base_shorts' : 'tags_base_longo'])
    ? seoCanalCfg[isVideoShort ? 'tags_base_shorts' : 'tags_base_longo']
    : (Array.isArray(padraoPubCfg.tags_fixas_sempre) ? padraoPubCfg.tags_fixas_sempre : [])
  const rodapePadraoCanal = String(padraoPubCfg.rodape_padrao_descricao || '').trim()
  const rawLangMeta = String(
    (canalIdiomaCfg && !/^pt-br$/i.test(canalIdiomaCfg) ? canalIdiomaCfg : '') ||
    process.env.VIDEO_MAKER_LANG ||
    (localMeta && localMeta.idioma) ||
    content.lang ||
    canalIdiomaCfg ||
    'pt-BR'
  ).trim()
  if (rawLangMeta) process.env.VIDEO_MAKER_LANG = rawLangMeta
  const langInfoYt = resolverIdiomaYt(rawLangMeta)
  const isPt = langInfoYt.lang2 === 'pt'
  const usarAvatarAtivo = (content.useAvatar !== false && process.env.VIDEO_MAKER_USAR_AVATAR !== '0')
  const baseTitle = `${content.prefix} ${content.searchTerm}`.trim()
  const cleanTermo = content.searchTerm ? content.searchTerm.trim() : baseTitle
  const txtI18n = tabelaIdiomaYoutube(langInfoYt.lang2, cleanTermo, canalHandleAtivo, usarAvatarAtivo)

  let videoTitle = cleanYT(txtI18n.titulo)
  if (videoTitle.length > 100) videoTitle = cleanYT(baseTitle).slice(0, 100)
  // Título específico (sem IA): pergunta viral do radar ou o fato mais forte do artigo.
  if (isPt) {
    const especifico = tituloEspecifico(content)
    if (especifico) videoTitle = cleanYT(especifico).slice(0, 100)
  }

  // Curadoria rigorosa de Hashtags no Título do Vídeo Longo (no idioma alvo)
  const termoSemParenteses = cleanTermo.replace(/\s*\([^)]*\)/g, '').trim()
  const palavrasTema = termoSemParenteses.split(/\s+/).filter(Boolean).slice(0, 4)
  let tagTemaPuro = '#' + palavrasTema.map(p => p.charAt(0).toUpperCase() + p.slice(1).toLowerCase()).join('').replace(/[^\wÀ-ÿ]/g, '')
  if (tagTemaPuro.length > 28) tagTemaPuro = tagTemaPuro.slice(0, 28)

  const textoGeral = ((content.sentences || []).map(s => s.text || '').join(' ') + ' ' + (content.searchTerm || '')).toLowerCase()
  const mapaNichoPorIdioma = {
    pt: { futebol: '#Futebol', f1: '#F1', negocios: '#Negócios', games: '#Games', tech: '#Tecnologia', ciencia: '#Ciência', musica: '#Música', cinema: '#Cinema', cur: '#Curiosidades' },
    en: { futebol: '#Football', f1: '#F1', negocios: '#Business', games: '#Gaming', tech: '#Technology', ciencia: '#Science', musica: '#Music', cinema: '#Movies', cur: '#Facts' },
    es: { futebol: '#Fútbol', f1: '#F1', negocios: '#Negocios', games: '#Gaming', tech: '#Tecnología', ciencia: '#Ciencia', musica: '#Música', cinema: '#Cine', cur: '#Curiosidades' },
    fr: { futebol: '#Football', f1: '#F1', negocios: '#Business', games: '#Gaming', tech: '#Technologie', ciencia: '#Science', musica: '#Musique', cinema: '#Cinéma', cur: '#Faits' },
    de: { futebol: '#Fußball', f1: '#F1', negocios: '#Wirtschaft', games: '#Gaming', tech: '#Technologie', ciencia: '#Wissenschaft', musica: '#Musik', cinema: '#Kino', cur: '#Fakten' },
    it: { futebol: '#Calcio', f1: '#F1', negocios: '#Business', games: '#Gaming', tech: '#Tecnologia', ciencia: '#Scienza', musica: '#Musica', cinema: '#Cinema', cur: '#Curiosità' }
  }
  const mn = mapaNichoPorIdioma[langInfoYt.lang2] || mapaNichoPorIdioma.pt
  let tagNicho = ''
  if (/futebol|football|soccer|fußball|calcio|copa do mundo|world cup/i.test(textoGeral)) tagNicho = mn.futebol
  else if (/fórmula 1|formula 1|f1\b|automobilis|motorsport|piloto|verstappen/i.test(textoGeral)) tagNicho = mn.f1
  else if (/empresa|company|business|wirtschaft|companhia|negócio|multinacional|mercado|market|stock/i.test(textoGeral)) tagNicho = mn.negocios
  else if (/jogo eletrônico|videogame|video game|games|gaming|nintendo|playstation/i.test(textoGeral)) tagNicho = mn.games
  else if (/tecnologia|technology|technologie|software|inteligência artificial|artificial intelligence|künstliche intelligenz|\bai\b|\bki\b|openai|computador/i.test(textoGeral)) tagNicho = mn.tech
  else if (/espaço|space|nasa|planeta|física|ciência|science|wissenschaft|scienza/i.test(textoGeral)) tagNicho = mn.ciencia
  else if (/música|music|musik|cantor|singer|banda|álbum/i.test(textoGeral)) tagNicho = mn.musica
  else if (/cinema|filme|movie|film|kino|série|ator|atriz/i.test(textoGeral)) tagNicho = mn.cinema
  else if (/cidade|city|stadt|município|país|country|capital|turismo|alps|alpen/i.test(textoGeral)) tagNicho = mn.cur
  else tagNicho = txtI18n.tagHist

  const tagFormato = txtI18n.tagFmt

  const MAPA_HASH_CANON = {
    '#curiosidades': { pt: '#Curiosidades', en: '#Facts', es: '#Curiosidades', fr: '#Faits', de: '#Fakten', it: '#Curiosità' },
    '#kuriositäten': { pt: '#Curiosidades', en: '#Facts', es: '#Curiosidades', fr: '#Faits', de: '#Fakten', it: '#Curiosità' },
    '#curiosités': { pt: '#Curiosidades', en: '#Facts', es: '#Curiosidades', fr: '#Faits', de: '#Fakten', it: '#Curiosità' },
    '#curiosità': { pt: '#Curiosidades', en: '#Facts', es: '#Curiosidades', fr: '#Faits', de: '#Fakten', it: '#Curiosità' },
    '#curiosities': { pt: '#Curiosidades', en: '#Facts', es: '#Curiosidades', fr: '#Faits', de: '#Fakten', it: '#Curiosità' },
    '#tecnologia': { pt: '#Tecnologia', en: '#Technology', es: '#Tecnología', fr: '#Technologie', de: '#Technologie', it: '#Tecnologia' },
    '#technology': { pt: '#Tecnologia', en: '#Technology', es: '#Tecnología', fr: '#Technologie', de: '#Technologie', it: '#Tecnologia' },
    '#tecnología': { pt: '#Tecnologia', en: '#Technology', es: '#Tecnología', fr: '#Technologie', de: '#Technologie', it: '#Tecnologia' },
    '#technologie': { pt: '#Tecnologia', en: '#Technology', es: '#Tecnología', fr: '#Technologie', de: '#Technologie', it: '#Tecnologia' },
    '#negócios': { pt: '#Negócios', en: '#Business', es: '#Negocios', fr: '#Business', de: '#Wirtschaft', it: '#Business' },
    '#negocios': { pt: '#Negócios', en: '#Business', es: '#Negocios', fr: '#Business', de: '#Wirtschaft', it: '#Business' },
    '#futebol': { pt: '#Futebol', en: '#Football', es: '#Fútbol', fr: '#Football', de: '#Fußball', it: '#Calcio' },
    '#esportes': { pt: '#Esportes', en: '#Sports', es: '#Deportes', fr: '#Sports', de: '#Sport', it: '#Sport' },
    '#ciência': { pt: '#Ciência', en: '#Science', es: '#Ciencia', fr: '#Science', de: '#Wissenschaft', it: '#Scienza' },
    '#ciencia': { pt: '#Ciência', en: '#Science', es: '#Ciencia', fr: '#Science', de: '#Wissenschaft', it: '#Scienza' },
    '#natureza': { pt: '#Natureza', en: '#Nature', es: '#Naturaleza', fr: '#Nature', de: '#Natur', it: '#Natura' },
    '#música': { pt: '#Música', en: '#Music', es: '#Música', fr: '#Musique', de: '#Musik', it: '#Musica' },
    '#história': { pt: '#História', en: '#History', es: '#Historia', fr: '#Histoire', de: '#Geschichte', it: '#Storia' },
    '#historia': { pt: '#História', en: '#History', es: '#Historia', fr: '#Histoire', de: '#Geschichte', it: '#Storia' },
    '#documentário': { pt: '#Documentário', en: '#Documentary', es: '#Documental', fr: '#Documentaire', de: '#Doku', it: '#Documentario' },
    '#documentario': { pt: '#Documentário', en: '#Documentary', es: '#Documental', fr: '#Documentaire', de: '#Doku', it: '#Documentario' },
    '#explicação': { pt: '#Explicação', en: '#Explained', es: '#Explicación', fr: '#Explication', de: '#Erklärt', it: '#Spiegazione' },
    '#explicacao': { pt: '#Explicação', en: '#Explained', es: '#Explicación', fr: '#Explication', de: '#Erklärt', it: '#Spiegazione' },
    '#erklärt': { pt: '#Explicação', en: '#Explained', es: '#Explicación', fr: '#Explication', de: '#Erklärt', it: '#Spiegazione' },
    '#explained': { pt: '#Explicação', en: '#Explained', es: '#Explicación', fr: '#Explication', de: '#Erklärt', it: '#Spiegazione' },
    '#vocêsabia': { pt: '#VocêSabia', en: '#DidYouKnow', es: '#SabiasQue', fr: '#LeSaviezVous', de: '#WusstestDu', it: '#LoSapevi' },
    '#shortsbrasil': { pt: '#ShortsBrasil', en: '#Shorts', es: '#Shorts', fr: '#Shorts', de: '#Shorts', it: '#Shorts' }
  }

  function sanitizarTituloHashtagsYt(tituloBruto, lang2, isShortsHint) {
    const t = cleanYT(String(tituloBruto || '')).trim()
    if (!t) return t
    // Regra do canal: NUNCA usar hashtags (#) em títulos (hashtags ficam apenas na descrição)
    const base = t
      .replace(/\s*#[^\s#]+/g, '')
      .replace(/#/g, '')
      .replace(/\s*\([^)]{0,16}$/, '')
      .replace(/\s{2,}/g, ' ')
      .trim()
    if (!base) return t.replace(/#/g, '').trim().slice(0, 100)
    if (base.length <= 100) return base
    const corte = base.slice(0, 100).replace(/\s+\S*$/, '').replace(/[ ,;:\-(]+$/, '').trim()
    return corte || base.slice(0, 100).trim()
  }

  function aplicarHashtagsTituloLongo(tituloBase, tagTema, nicho, formato) {
    return sanitizarTituloHashtagsYt(tituloBase, 'pt', false)
  }

  videoTitle = sanitizarTituloHashtagsYt(aplicarHashtagsTituloLongo(videoTitle, tagTemaPuro, tagNicho, tagFormato), langInfoYt.lang2, false)

  const allKeywords = []
  ;(content.sentences || []).forEach((s) => {
    ;(s.keywords || []).forEach((k) => {
      if (k && !allKeywords.includes(k)) allKeywords.push(k)
    })
  })
  const termoNorm = cleanTermo.normalize('NFD').replace(/[\u0300-\u036f]/g, '')
  const intencoesPorIdioma = {
    pt: [
      cleanTermo, termoNorm, `história de ${cleanTermo}`, `a história de ${cleanTermo}`,
      `quem foi ${cleanTermo}`, `quem é ${cleanTermo}`, `biografia de ${cleanTermo}`,
      `documentário ${cleanTermo}`, `documentário completo ${cleanTermo}`,
      `curiosidades sobre ${cleanTermo}`, `fatos sobre ${cleanTermo}`,
      `resumo ${cleanTermo}`, `tudo sobre ${cleanTermo}`, `o que aconteceu com ${cleanTermo}`,
      canalApresLower, `canal ${canalApresLower}`, canalHandleLower,
      'documentário', 'documentários em português', 'história', 'fatos reais',
      'curiosidades', 'você sabia', 'educação', 'conhecimento', 'fatos desconhecidos'
    ],
    es: [
      cleanTermo, termoNorm, `historia de ${cleanTermo}`, `quién fue ${cleanTermo}`,
      `quién es ${cleanTermo}`, `biografía ${cleanTermo}`, `documental ${cleanTermo}`,
      `curiosidades sobre ${cleanTermo}`, canalHandleLower,
      'documental', 'historia', 'curiosidades', 'educación', 'datos reales'
    ],
    fr: [
      cleanTermo, termoNorm, `histoire de ${cleanTermo}`, `qui est ${cleanTermo}`,
      `biographie ${cleanTermo}`, `documentaire ${cleanTermo}`,
      `faits sur ${cleanTermo}`, canalHandleLower,
      'documentaire', 'histoire', 'curiosités', 'éducation', 'le saviez-vous'
    ],
    en: [
      cleanTermo, termoNorm, `story of ${cleanTermo}`, `who was ${cleanTermo}`,
      `who is ${cleanTermo}`, `biography ${cleanTermo}`, `documentary ${cleanTermo}`,
      `facts about ${cleanTermo}`, canalHandleLower,
      'documentary', 'history', 'explained', 'education', 'knowledge', 'untold story'
    ],
    de: [
      cleanTermo, termoNorm, `geschichte von ${cleanTermo}`, `geheimnisse ${cleanTermo}`,
      `fakten über ${cleanTermo}`, `dokumentation ${cleanTermo}`, `erklärung ${cleanTermo}`,
      `alles über ${cleanTermo}`, canalHandleLower,
      'dokumentation', 'geschichte', 'fakten', 'wissen', 'mystery', 'erklärt'
    ]
  }
  const intencoesBusca = intencoesPorIdioma[langInfoYt.lang2] || intencoesPorIdioma.pt
  let videoTags = limitTags([...intencoesBusca, ...allKeywords, ...tagsFixasCanal])

  const chaptersLines = (content.videoChapters || [{ timestamp: '00:00', title: isPt ? 'Introdução' : 'Intro' }]).map(
    (ch) => `${ch.timestamp} - ${ch.title}`
  )

  const imageAttributions = (content.sentences || []).map((s, idx) => {
    const attr = s.imageAttribution || {}
    return `- Cena ${idx + 1}: ${attr.author || 'Web'} (${attr.license || 'Editorial'}) - ${(content.downloadedImages || [])[idx] || ''}`
  })

  const linhasFontesBase = (Array.isArray(content.fontesAtribuicao) && content.fontesAtribuicao.length)
    ? content.fontesAtribuicao.map((f) => `- ${f.nome} (${f.licenca || 'Editorial'}) - ${f.url || ''}`)
    : []

  // créditos das fotos (robots/materiais.py) gravados na pasta do tema
  try {
    const tdf = path.join(contentDir, 'current-topic-dir.txt')
    const tdir = fs.existsSync(tdf) ? fs.readFileSync(tdf, 'utf-8').trim() : ''
    const credPath = tdir ? path.join(tdir, 'creditos-materiais.json') : ''
    if (credPath && fs.existsSync(credPath)) {
      const vistos = new Set()
      JSON.parse(fs.readFileSync(credPath, 'utf-8')).forEach((c) => {
        const linha = `- ${c.author || 'Web'} (${c.license || 'Editorial'}) - ${c.source || ''}`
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

  const hashtags = Array.from(new Set([tagTemaPuro, txtI18n.tagDoc, txtI18n.tagHist, tagTemaCompleto, ...kwTags, txtI18n.tagCur, txtI18n.tagExtra, canalTagHash])).filter(Boolean)
  const topoHashtags = hashtags.slice(0, 3).join(' ')

  let videoDescription = [
    topoHashtags,
    '',
    txtI18n.intro,
    '',
    txtI18n.bullets,
    disclaimer,
    txtI18n.caps,
    ...chaptersLines,
    '',
    txtI18n.atos,
    ...(content.sentences || []).map((sentence) => `• [${sentence.chapterTitle || 'Ato'}] ${sentence.text}`),
    '',
    txtI18n.fontes,
    ...linhasFontesBase,
    `${txtI18n.trilhaPrefix} (${content.bgmMood || 'tech-futuristic'})`,
    ...imageAttributions,
    '',
    `${txtI18n.cta}\n\nℹ️ ${txtI18n.avisoIa}`,
    '',
    hashtags.join(' ')
  ].filter(Boolean).join('\n')
  videoDescription = cleanYT(videoDescription)
  if (videoDescription.length > 5000) videoDescription = videoDescription.slice(0, 4990) + '\n...'

  // Metadados específicos da pasta individual do vídeo
  if (localMeta) {
    if (localMeta.title) videoTitle = sanitizarTituloHashtagsYt(localMeta.title, langInfoYt.lang2, /shorts/i.test(localMeta.title || '') || Boolean(options.videoFile && /short/i.test(options.videoFile)))
    if (localMeta.description) videoDescription = cleanYT(localMeta.description).slice(0, 5000)
    if (Array.isArray(localMeta.tags) && localMeta.tags.length) videoTags = limitTags([...localMeta.tags, ...tagsFixasCanal])
    if (localMeta.searchTerm) content.searchTerm = localMeta.searchTerm
    console.log(`> [youtube-robot] Metadados carregados da pasta individual: "${videoTitle}"`)
  }

  // Revisão manual (app): título/descrição/tags editados antes de aprovar -> content/youtube-override.json
  const overridePath = path.join(contentDir, 'youtube-override.json')
  if (fs.existsSync(overridePath)) {
    try {
      const ov = JSON.parse(fs.readFileSync(overridePath, 'utf-8'))
      if (ov.title) videoTitle = sanitizarTituloHashtagsYt(ov.title, langInfoYt.lang2, /shorts/i.test(ov.title || '') || Boolean(options.videoFile && /short/i.test(options.videoFile)))
      if (ov.description) videoDescription = cleanYT(ov.description).slice(0, 5000)
      if (Array.isArray(ov.tags) && ov.tags.length) videoTags = limitTags([...ov.tags, ...tagsFixasCanal])
      console.log('> [youtube-robot] Usando título/descrição revisados no app')
    } catch (e) {
      console.log(`> [youtube-robot] Aviso: youtube-override.json inválido (${e.message})`)
    }
  }

  if (rodapePadraoCanal) {
    const emailCheck = String((canalCfgAtual && canalCfgAtual.email_parceria) || 'JTSATIRO@HOTMAIL.COM').toLowerCase()
    if (!videoDescription.toLowerCase().includes(emailCheck)) {
      const blocoRodape = `\n\n${cleanYT(rodapePadraoCanal)}`
      if (videoDescription.length + blocoRodape.length <= 5000) {
        videoDescription = `${videoDescription}${blocoRodape}`
      }
    }
  }

  // Capítulos automáticos (00:00) na descrição dos Vídeos Longos (ativa barra de capítulos no player + Rich Snippets)
  if (!isVideoShort && Array.isArray(content.videoChapters) && content.videoChapters.length >= 3 && !/\b00:00\b/.test(videoDescription)) {
    const capTituloI18n =
      langInfoYt.lang2 === 'en' ? '⏱️ Chapters:' :
      (langInfoYt.lang2 === 'de' ? '⏱️ Kapitel:' :
      (langInfoYt.lang2 === 'es' ? '⏱️ Capítulos:' :
      (langInfoYt.lang2 === 'fr' ? '⏱️ Chapitres :' : '⏱️ Capítulos:')))
    const linhasCap = content.videoChapters
      .slice(0, 12)
      .map((c) => `${c.timestamp || '00:00'} ${cleanYT(String(c.title || '')).trim()}`)
      .filter((l) => l.length > 6)
    if (linhasCap.length >= 3) {
      const blocoCaps = `\n\n${capTituloI18n}\n${linhasCap.join('\n')}`
      if (videoDescription.length + blocoCaps.length <= 4900) {
        videoDescription = `${videoDescription}${blocoCaps}`
      }
    }
  }

  // Otimização SEO YouTube: mantém no máximo 3 hashtags cirúrgicas no final da descrição (YouTube exibe só as 3 primeiras e penaliza excesso)
  {
    const foundHs = (videoDescription.match(/#[A-Za-z0-9À-ÿ_]+/g) || [])
    if (foundHs.length > 0 || isVideoShort) {
      const seenHs = new Set()
      const cleanHs = []
      for (const h of foundHs) {
        const low = h.toLowerCase()
        if (seenHs.has(low) || h.length > 32) continue
        seenHs.add(low)
        cleanHs.push(h)
      }
      let finalHs = []
      if (isVideoShort) {
        const semShorts = cleanHs.filter((h) => h.toLowerCase() !== '#shorts')
        finalHs = [...semShorts.slice(0, 2), '#Shorts']
      } else {
        finalHs = cleanHs.filter((h) => h.toLowerCase() !== '#shorts').slice(0, 3)
      }
      // Remove linhas formadas apenas por hashtags ou hashtags soltas no final para recolocar o bloco limpo de 3 hashtags
      const semLinhasHs = videoDescription
        .split('\n')
        .filter((ln) => {
          const t = ln.trim()
          if (!t) return true
          return !/^(?:#[A-Za-z0-9À-ÿ_]+\s*)+$/.test(t)
        })
        .join('\n')
        .replace(/\n{3,}/g, '\n\n')
        .trim()
      if (finalHs.length) {
        const bloco3Hs = finalHs.join(' ')
        videoDescription = `${semLinhasHs}\n\n${bloco3Hs}`.slice(0, 4950)
      }
    }
  }

  // Publicação imediata vs agendamento:
  // - Se '--privacy public' (ou 'unlisted') for solicitado explicitamente sem flag de agendamento, publica imediatamente.
  // - Se houver agendamento explícito (publishAt / YOUTUBE_PUBLISH_AT / YOUTUBE_ESTREIA_MINUTOS) ou privacidade não especificada, agenda ou mantém privado conforme configuração.
  // DECISÃO DO USUÁRIO (05/12/2026): publicar como PÚBLICO por padrão.
  // 'privacidade_padrao' é a chave canônica (public em todos os canais);
  // 'privacidade' só existe em jhonatansatiro1 (padrao_publicacao).
  // Com 'public' e sem agendamento explícito, publica imediatamente.
  const reqPriv = String(options.privacyStatus || options.privacy || content.privacyStatus || process.env.YOUTUBE_PRIVACY || canalCfgAtual.privacidade_padrao || canalCfgAtual.privacidade || '').trim().toLowerCase()
  const reqPrivNorm = reqPriv === 'não listado' || reqPriv === 'nao listado' ? 'unlisted' : (reqPriv === 'público' || reqPriv === 'publico' ? 'public' : (reqPriv === 'privado' ? 'private' : reqPriv))
  const hasExplicitSchedule = Boolean(options.publishAt || process.env.YOUTUBE_PUBLISH_AT || process.env.YOUTUBE_ESTREIA_MINUTOS)
  const delayMin = Math.max(1, Number(process.env.YOUTUBE_ESTREIA_MINUTOS || 10))
  const publishAt = (reqPrivNorm === 'unlisted' || ((reqPrivNorm === 'public' || reqPrivNorm === 'private') && !hasExplicitSchedule))
    ? ''
    : (options.publishAt || process.env.YOUTUBE_PUBLISH_AT || new Date(Date.now() + delayMin * 60 * 1000).toISOString())
  const privacyStatus = publishAt
    ? 'private'
    : (reqPrivNorm === 'public' ? 'public' : (reqPrivNorm === 'unlisted' ? 'unlisted' : 'private'))

  // Salva sempre os metadados prontos do YouTube em ./content/youtube-metadata.json
  const metadataPath = path.join(contentDir, 'youtube-metadata.json')
  const auditPath = path.join(contentDir, 'monetization-audit.json')
  if (!options.authOnly && !options.applyBranding) fs.writeFileSync(
    metadataPath,
    JSON.stringify(
      {
        channelId: canalIdYtAtivo,
        channelHandle: canalHandleAtivo,
        canalId: canalIdAtivo,
        useAvatar: usarAvatarAtivo,
        gcpProjectId: 'meta-shape-513011-v5',
        title: videoTitle,
        description: videoDescription,
        tags: videoTags,
        categoryId: categoriaIdCanal,
        defaultLanguage: langInfoYt.ytLang,
        defaultAudioLanguage: langInfoYt.audioLang,
        privacyStatus: privacyStatus,
        bgmMood: content.bgmMood || 'tech-futuristic',
        selfDeclaredMadeForKids: false,
        containsSyntheticMedia: containsSyntheticMediaCanal,
        monetizationScore: content.monetizationAudit?.monetizationScore || 100,
        monetizationAuditFile: auditPath,
        videoFile: path.join(contentDir, 'output.mp4'),
        thumbnailFile: path.join(contentDir, 'youtube-thumbnail.jpg')
      },
      null,
      2
    ),
    'utf-8'
  )

  // Copia os metadados para a pasta individual (--dir) se estiverem em contentDir distinto, ou para topicDir sem --dir
  const topicDirFile = path.join(contentDir, 'current-topic-dir.txt')
  const topicDir = fs.existsSync(topicDirFile) ? fs.readFileSync(topicDirFile, 'utf-8').trim() : ''
  if (workDir && fs.existsSync(workDir)) {
    const metaWorkPath = path.join(workDir, 'youtube-metadata.json')
    if (path.resolve(metadataPath) !== path.resolve(metaWorkPath)) {
      try { fs.copyFileSync(metadataPath, metaWorkPath) } catch (e) {}
    }
  } else if (!workDir && topicDir && fs.existsSync(topicDir)) {
    try { fs.copyFileSync(metadataPath, path.join(topicDir, 'youtube-metadata.json')) } catch (e) {}
  }

  if (options.skipUpload || process.argv.includes('--skip-upload') || process.env.SKIP_YOUTUBE_UPLOAD === '1') {
    console.log(`> [youtube-robot] Metadados gerados com sucesso em: ${metadataPath} (Upload pulado via --skip-upload)`)
    return
  }

  autoImportGoogleCredentials()

  if (!fs.existsSync(credFile())) {
    console.log('> [youtube-robot] Arquivo "credentials/google-youtube.json" ainda não encontrado.')
    console.log('> [youtube-robot] Para conectar sua conta Google (Projeto YoutubeCreator: meta-shape-513011-v5), execute:')
    console.log('>                 CONECTAR_YOUTUBE.bat   (ou: node conectar_youtube.js)')
    console.log(`> [youtube-robot] Vídeo Final Pronto:     ${path.join(contentDir, 'output.mp4')}`)
    console.log(`> [youtube-robot] Thumbnail Final Pronta: ${path.join(contentDir, 'youtube-thumbnail.jpg')}`)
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
  if (options.applyBranding) {
    return await applyChannelBranding(youtube, { channel: canalIdAtivo, ...options })
  }
  if (options.updateTitlesFile) {
    const items = JSON.parse(fs.readFileSync(path.resolve(options.updateTitlesFile), 'utf-8'))
    const resultados = []
    for (const it of items) {
      if (!it || !it.videoId || (!it.title && !Array.isArray(it.tags) && !it.description)) continue
      try {
        const resList = await youtube.videos.list({ part: 'snippet', id: it.videoId })
        const vid = resList.data.items && resList.data.items[0]
        if (!vid || !vid.snippet) {
          resultados.push({ videoId: it.videoId, ok: false, motivo: 'nao_encontrado_ou_outro_canal' })
          continue
        }
        const atualTitulo = String(vid.snippet.title || '').trim()
        const novoTitulo = it.title ? cleanYT(it.title).trim().slice(0, 100) : atualTitulo
        const atualTags = Array.isArray(vid.snippet.tags) ? vid.snippet.tags : []
        const novasTags = Array.isArray(it.tags) ? limitTags(it.tags) : atualTags
        const atualDesc = String(vid.snippet.description || '')
        const novaDesc = it.description ? cleanYT(it.description).slice(0, 5000) : atualDesc

        const mudouTitulo = novoTitulo !== atualTitulo
        const mudouTags = Array.isArray(it.tags) && JSON.stringify(novasTags) !== JSON.stringify(atualTags)
        const mudouDesc = Boolean(it.description) && novaDesc !== atualDesc
        if (!mudouTitulo && !mudouTags && !mudouDesc) {
          resultados.push({ videoId: it.videoId, ok: true, alterado: false, title: novoTitulo })
          continue
        }
        const snippetAtualizado = {
          ...vid.snippet,
          title: novoTitulo,
          tags: novasTags,
          description: novaDesc
        }
        await youtube.videos.update({
          part: 'snippet',
          requestBody: { id: it.videoId, snippet: snippetAtualizado }
        })
        console.log(`> [youtube-robot] ✅ SEO atualizado no YouTube (${it.videoId}): título="${novoTitulo}" | tags=${novasTags.length}`)
        resultados.push({
          videoId: it.videoId,
          ok: true,
          alterado: true,
          antes: atualTitulo,
          title: novoTitulo,
          tagsCount: novasTags.length
        })
      } catch (e) {
        console.log(`> [youtube-robot] ⚠️ Falha ao atualizar ${it.videoId}: ${e.message}`)
        resultados.push({ videoId: it.videoId, ok: false, motivo: e.message })
      }
    }
    console.log(`[UPDATE_TITLES_RESULT] ${JSON.stringify(resultados)}`)
    return resultados
  }
  // Trava: imagens "editorial / fair use" (sem licença verificada) bloqueiam a publicação
  // POR PADRÃO (decisão do Jhonatan, 2026-12-05). Para publicar mesmo assim,
  // defina PUBLICAR_COM_IMAGEM_EDITORIAL=1 explicitamente.
  if (process.env.PUBLICAR_COM_IMAGEM_EDITORIAL !== '1') {
    const editoriais = (content.sentences || []).filter((s) => /editorial|fair use/i.test((s.imageAttribution || {}).license || ''))
    if (editoriais.length > 0) {
      throw new Error(`${editoriais.length} imagem(ns) sem licença verificada (editorial / fair use). Troque por imagem CC ou de domínio público, ou defina PUBLICAR_COM_IMAGEM_EDITORIAL=1 para publicar mesmo assim.`)
    }
  }
  // Cada publicação consome a aprovação do comentário do autor (arquivada, não apagada)
  function consumirAprovacaoComentario(info) {
    try {
      const p = path.join(globalContentDir, 'comentario-status.json')
      if (!fs.existsSync(p)) return
      fs.renameSync(p, path.join(globalContentDir, `comentario-status-usado-${Date.now()}.json`))
      console.log(`> [youtube-robot] Aprovação do comentário consumida pelo vídeo ${info && info.id ? info.id : '(sem id)'}.`)
    } catch (e) {
      console.log(`> [youtube-robot] Aviso: não consegui arquivar comentario-status.json (${e.message})`)
    }
  }
  // Trava: não publica se a coleta de materiais foi insuficiente (content/coleta-status.json),
  // exceto se a validação local na pasta do vídeo já marcou status = APROVADO
  const statusColetaPath = path.join(globalContentDir, 'coleta-status.json')
  const validacaoMaterialPath = workDir ? path.join(workDir, 'validacao-material.json') : ''
  let materialAprovadoLocal = false
  if (validacaoMaterialPath && fs.existsSync(validacaoMaterialPath)) {
    try {
      const vm = JSON.parse(fs.readFileSync(validacaoMaterialPath, 'utf-8'))
      if (vm && String(vm.status || '').toUpperCase() === 'APROVADO') materialAprovadoLocal = true
    } catch (e) {}
  }
  if (!materialAprovadoLocal && fs.existsSync(statusColetaPath) && process.env.PUBLICAR_COM_POUCO_MATERIAL !== '1') {
    let st = null
    try { st = JSON.parse(fs.readFileSync(statusColetaPath, 'utf-8')) } catch (e) { st = null }
    if (st && st.insuficiente && Number(st.fotos || 0) < 18) {
      throw new Error(`coleta insuficiente (${st.fotos} fotos e ${st.clipes} clipes; mínimo ${st.minimo_fotos} fotos e ${st.minimo_clipes} clipes). Revise o material ou defina PUBLICAR_COM_POUCO_MATERIAL=1 para publicar mesmo assim.`)
    }
  }
  // Trava: exige comentário manual apenas quando EXIGIR_COMENTARIO_MANUAL === '1' (sem bloquear fluxo autônomo)
  if (process.env.EXIGIR_COMENTARIO_MANUAL === '1' && process.env.PUBLICAR_SEM_COMENTARIO !== '1') {
    const statusComentarioPath = path.join(globalContentDir, 'comentario-status.json')
    let sc = null
    try { sc = fs.existsSync(statusComentarioPath) ? JSON.parse(fs.readFileSync(statusComentarioPath, 'utf-8')) : null } catch (e) { sc = null }
    if (!sc || sc.usado !== true) {
      throw new Error('falta o comentário próprio do autor. Escreva content\\comentario-autor.txt (mín. 200 caracteres), gere o vídeo de novo ou defina PUBLICAR_SEM_COMENTARIO=1.')
    }
  } else if (process.env.PUBLICAR_SEM_COMENTARIO !== '1') {
    const statusComentarioPath = path.join(globalContentDir, 'comentario-status.json')
    let sc = null
    try { sc = fs.existsSync(statusComentarioPath) ? JSON.parse(fs.readFileSync(statusComentarioPath, 'utf-8')) : null } catch (e) { sc = null }
    if (!sc || sc.usado !== true) {
      console.log('> [youtube-robot] ℹ️ Comentário manual não exigido no modo automático; publicando com comentário oficial de engajamento do canal.')
    }
  }
  function isQuotaOrAuthError(err) {
    const m = String((err && err.message) || err || '')
    return /quotaExceeded|dailyLimitExceeded|uploadLimitExceeded|exceeded your[\s\S]*quota|exceeded the number of videos|invalid_grant|invalid_token|unauthorized|\b401\b/i.test(m)
  }
  function isTransientNetworkError(err) {
    const code = String((err && (err.code || (err.cause && err.cause.code))) || '').toUpperCase()
    const m = String((err && err.message) || err || '')
    if (/^(ENOTFOUND|EAI_AGAIN|ECONNRESET|ETIMEDOUT|ECONNREFUSED|EPIPE|EHOSTUNREACH|ENETUNREACH)$/.test(code)) return true
    return /ENOTFOUND|EAI_AGAIN|ECONNRESET|ETIMEDOUT|ECONNREFUSED|socket hang up|network timeout|getaddrinfo/i.test(m)
  }
  let quotaExhausted = false
  const videoInformation = await uploadVideo(youtube)
  consumirAprovacaoComentario(videoInformation)
  if (!quotaExhausted) {
    await uploadThumbnail(youtube, videoInformation)
  } else {
    console.log('> [youtube-robot] ℹ️ Thumbnail via API pulada (cota esgotada; capa já aplicada no 1º frame).')
  }
  if (!quotaExhausted) {
    await postEngagementComment(youtube, videoInformation, content)
  } else {
    console.log('> [youtube-robot] ℹ️ Comentário de engajamento pulado (cota esgotada).')
  }
  // Limpeza seletiva pós-publicação: somente quando VIDEO_MAKER_SEM_LIMPEZA !== '1' && VIDEO_MAKER_MANTER_PASTA !== '1',
  // e preservando recibos e metadados (youtube-publicado.json, controle.json, youtube-metadata.json, ultimo-upload.json)
  if (process.env.VIDEO_MAKER_SEM_LIMPEZA !== '1' && process.env.VIDEO_MAKER_MANTER_PASTA !== '1') {
    try {
      const pastaAlvo = workDir && fs.existsSync(workDir) ? workDir : null
      const ehPastaDeVideo = pastaAlvo && (path.basename(pastaAlvo) === 'video_longo' || (path.basename(path.dirname(pastaAlvo)) === 'shorts' && /^parte_\d+$/.test(path.basename(pastaAlvo))))
      if (ehPastaDeVideo && videoInformation && videoInformation.id) {
        const check = await youtube.videos.list({ part: 'id,status', id: videoInformation.id })
        if (!check.data.items || check.data.items.length === 0) throw new Error('vídeo não encontrado no YouTube; pasta mantida')
        const preservar = new Set(['youtube-publicado.json', 'controle.json', 'youtube-metadata.json', 'ultimo-upload.json'])
        for (const entrada of fs.readdirSync(pastaAlvo)) {
          if (preservar.has(entrada)) continue
          const fullEnt = path.join(pastaAlvo, entrada)
          const stEnt = fs.lstatSync(fullEnt)
          if (stEnt.isDirectory() || /\.(mp4|mov|mkv|avi|webm|wav|mp3|aac|m4a|png|jpg|jpeg)$/i.test(entrada)) {
            fs.rmSync(fullEnt, { recursive: true, force: true })
          }
        }
        console.log('> [youtube-robot] 🗑️ Mídias pesadas removidas pós-publicação (recibos preservados): ' + pastaAlvo)
      }
    } catch (delErr) {
      console.log('> [youtube-robot] Aviso: limpeza seletiva não concluída (' + delErr.message + ')')
    }
  } else {
    console.log('> [youtube-robot] ℹ️ Pasta e mídias locais preservadas (VIDEO_MAKER_SEM_LIMPEZA / VIDEO_MAKER_MANTER_PASTA ativo).')
  }

  // Sempre após publicação com sucesso no YouTube, deleta completamente todos os lixos e temas já publicados
  try {
    const { execFileSync } = require('child_process')
    const cleanerPath = path.resolve(__dirname, 'limpar_publicados.py')
    if (process.env.VIDEO_MAKER_SEM_LIMPEZA === '1' || process.env.VIDEO_MAKER_MANTER_PASTA === '1') {
      console.log('> [youtube-robot] Limpeza adiada: preservação/lote ativo.')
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
      espelharTokens(savedTokensPath, options)
    })

    if (fs.existsSync(savedTokensPath)) {
      console.log(`> [youtube-robot] Usando tokens OAuth salvos em ${path.relative(path.resolve(__dirname, '..'), savedTokensPath)}`)
      let tokens = {}
      try { tokens = JSON.parse(fs.readFileSync(savedTokensPath, 'utf-8')) } catch (e) {}
      OAuthClient.setCredentials(tokens)
      google.options({ auth: OAuthClient })
      const ok = tokens.refresh_token || tokens.access_token ? await verifyConnectedChannel(youtube) : false
      if (ok) {
        if (tokens.refresh_token_expires_in && tokens.refresh_token_expires_in < 7 * 24 * 3600 + 3600) {
          const horas = Math.max(0, Math.round(tokens.refresh_token_expires_in / 3600))
          console.log(`> [youtube-robot] AVISO: Token temporário (app OAuth em modo "Teste" no Google Cloud; ~${horas}h restantes). Publique o app em "Em produção" para o token não expirar a cada 7 dias.`)
        }
        return
      }
      if (process.env.YOUTUBE_NAO_INTERATIVO === '1') {
        throw new Error(`Token OAuth do canal ${canalIdAtivo} expirou/revogado (invalid_grant). Reconecte com INTEGRAR_CANAIS.bat e publique o app OAuth em "Em produção" no Google Cloud para não expirar a cada 7 dias.`)
      }
      console.log('> [youtube-robot] Token salvo inválido/expirado. Refazendo autorização no navegador (arquivo será sobrescrito após confirmar)...')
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
    const credUsada = credFile()
    console.log(`> [youtube-robot] Credencial OAuth do canal ${canalIdAtivo}: ${path.relative(path.resolve(__dirname, '..'), credUsada)}`)
    const rawCreds = JSON.parse(fs.readFileSync(credUsada, 'utf-8'))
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
      prompt: 'select_account consent',
      scope: [
        'https://www.googleapis.com/auth/youtube.upload',
        'https://www.googleapis.com/auth/youtube',
        'https://www.googleapis.com/auth/youtube.readonly',
        'https://www.googleapis.com/auth/youtube.force-ssl',
        'https://www.googleapis.com/auth/yt-analytics.readonly',
        'https://www.googleapis.com/auth/yt-analytics-monetary.readonly'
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
        espelharTokens(savedTokensPath, options)
        resolve()
      })
    })
  }

  async function verifyConnectedChannel(youtube) {
    try {
      const res = await youtube.channels.list({ part: 'snippet,statistics', mine: true })
      const ch = res.data.items && res.data.items[0]
      if (ch) {
        // Proteção: a API NÃO cria canais. Se este login devolveu um canal que já pertence a OUTRO
        // canal cadastrado, os tokens seriam usados para publicar no canal errado -> bloqueia e descarta.
        try {
          const cfgPath = path.resolve(__dirname, '..', 'content', 'canais.json')
          const cfg = fs.existsSync(cfgPath) ? JSON.parse(fs.readFileSync(cfgPath, 'utf-8').replace(/^\uFEFF/, '')) : {}
          const lista = Array.isArray(cfg.canais) ? cfg.canais : Object.values(cfg.canais || {})
          const dono = lista.find((c) => c && c.id !== canalIdAtivo && c.youtube_channel_id && c.youtube_channel_id === ch.id)
          const principalYt = 'UCrtwJqjr28ewq25vgwFKBCA'
          if (dono || (canalIdAtivo !== 'jhonatan-satiro' && ch.id === principalYt)) {
            const nomeDono = dono ? (dono.handle || dono.id) : '@jhonatan.satiro'
            try { if (fs.existsSync(savedTokensPath)) fs.unlinkSync(savedTokensPath) } catch (e) {}
            console.log(`[YOUTUBE_CANAL_DUPLICADO] ${JSON.stringify({ canal_id: canalIdAtivo, youtube_id: ch.id, dono: nomeDono })}`)
            throw new Error(`CANAL_DUPLICADO: o login Google escolhido é do canal ${nomeDono} ("${ch.snippet.title}"), não do canal novo "${canalIdAtivo}". ` +
              `A API do YouTube não cria canais: crie o canal novo em youtube.com (menu do avatar > Criar canal / Conta de Marca) e, ao conectar, escolha ESSE canal na tela do Google.`)
          }
        } catch (dupErr) {
          if (String(dupErr.message || '').startsWith('CANAL_DUPLICADO')) throw dupErr
        }
        const handle = ch.snippet?.customUrl || canalHandleAtivo
        console.log(`> [youtube-robot] Conectado ao Canal: "${ch.snippet.title}" (ID: ${ch.id} | Handle: ${handle} | Inscritos: ${ch.statistics.subscriberCount})`)
        console.log(`[YOUTUBE_CHANNEL_INFO] ${JSON.stringify({ id: ch.id, title: ch.snippet.title, handle, canal_id: canalIdAtivo })}`)
        return true
      }
      console.log('> [youtube-robot] Aviso: nenhuma conta de canal encontrada para este login.')
      // BUG CORRIGIDO (frente C, 05/12/2026): retornava true sem canal, e o fluxo
      // seguia para o upload, que falhava depois. Sem canal = autenticação inválida.
      return false
    } catch (err) {
      if (String(err.message || '').startsWith('CANAL_DUPLICADO')) throw err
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

    // Garante injeção da thumbnail nos 3 primeiros frames ANTES do upload (apenas em Shorts;
    // Vídeos Longos já recebem a capa nos 3 primeiros frames durante o render no free_engine.py + thumbnails.set via API,
    // evitando re-encode duplicado de ~6 min na CPU!)
    try {
      const { execFileSync } = require('child_process')
      const preSizeBytes = fs.statSync(videoFilePath).size
      const ehVideoLongoUpload =
        /video_longo/i.test(String(videoFilePath || '')) ||
        (localMeta && String(localMeta.tipo || '').toLowerCase() === 'longo') ||
        preSizeBytes > 80 * 1024 * 1024
      const jaTemFrame0Embutido = fs.existsSync(path.join(path.dirname(videoFilePath), 'shorts-thumb-frame0.png'))
      if ((ehVideoLongoUpload || jaTemFrame0Embutido) && process.env.YOUTUBE_FORCAR_REENCODE_THUMB !== '1') {
        console.log(`> [youtube-robot] ⚡ ${ehVideoLongoUpload ? 'Vídeo Longo' : 'Short'} já renderizado com capa no Frame 0 — pulando re-encode duplicado na CPU.`)
      } else {
        let preThumb = null
        const candDirs = [workDir, path.dirname(videoFilePath), contentDir].filter(Boolean)
        const candNames = ['youtube-thumbnail.jpg', 'shorts-capa.jpg', 'thumbnail.jpg', 'short_thumbnail.jpg']
        if (options.thumbnailFile && fs.existsSync(options.thumbnailFile)) preThumb = path.resolve(options.thumbnailFile)
        if (!preThumb) {
          for (const d of candDirs) {
            for (const n of candNames) {
              const p = path.join(d, n)
              if (fs.existsSync(p)) { preThumb = p; break }
            }
            if (preThumb) break
          }
        }
        if (preThumb && fs.existsSync(preThumb)) {
          const pyInj = "import sys; from robots.free_engine import injetar_thumbnail_nos_3_primeiros_frames; ok=injetar_thumbnail_nos_3_primeiros_frames(sys.argv[1], sys.argv[2]); print('THUMB_FRAME0_OK' if ok else 'THUMB_FRAME0_SKIP')"
          const outInj = execFileSync(PYTHON, ['-c', pyInj, videoFilePath, preThumb], { cwd: path.resolve(__dirname, '..'), encoding: 'utf-8', timeout: 900000 })
          if (String(outInj || '').includes('THUMB_FRAME0_OK')) {
            console.log(`> [youtube-robot] 🖼️ Thumbnail injetada no 1º frame antes do upload: ${path.basename(preThumb)}`)
          }
        }
      }
    } catch (errInj) {
      console.log(`> [youtube-robot] Aviso ao injetar thumbnail no 1º frame antes do upload: ${errInj.message}`)
    }

    const videoFileSize = fs.statSync(videoFilePath).size
    console.log(`> [youtube-robot] 📹 Enviando arquivo: ${videoFilePath} (${(videoFileSize / (1024*1024)).toFixed(1)} MB)`)

    const rawLang = (process.env.VIDEO_MAKER_LANG || (localMeta && localMeta.idioma) || canalIdiomaCfg || content.lang || (isPt ? 'pt-BR' : 'en-US')).trim()
    const ytLangMap = { 'pt-BR': 'pt', 'pt-AO': 'pt', 'en-US': 'en', 'es-ES': 'es', 'fr-FR': 'fr', 'de-AT': 'de', 'de-DE': 'de' }
    const ytAudioMap = { 'pt-BR': 'pt-BR', 'pt-AO': 'pt', 'en-US': 'en-US', 'es-ES': 'es', 'fr-FR': 'fr', 'de-AT': 'de-AT', 'de-DE': 'de-DE' }
    const ytDefaultLang = ytLangMap[rawLang] || (isPt ? 'pt' : 'en')
    const ytAudioLang = ytAudioMap[rawLang] || rawLang || (isPt ? 'pt-BR' : 'en-US')
    console.log(`> [youtube-robot] 🔊 Áudio Primário & Algoritmo: defaultLanguage=${ytDefaultLang} | defaultAudioLanguage=${ytAudioLang} (canal: ${canalIdAtivo})`)

    // Garante aviso explícito de produção com IA na descrição de todo vídeo (no idioma do canal)
    if (containsSyntheticMediaCanal) {
      const jaTemAvisoIa = /intelig[êe]ncia artificial|ai-assisted|ai assistance|ai-generated|synthetic narration|k[üu]nstlicher intelligenz|ki-transparenz|ki-generierte|synthetische erz[äa]hlung/i.test(videoDescription || '')
      if (!jaTemAvisoIa) {
        const avisoIaPadrao =
          ytDefaultLang === 'en'
            ? '🤖 AI Transparency Disclosure: This video was produced with AI assistance (script, neural voiceover, virtual presenter, and visual elements).'
            : (ytDefaultLang === 'de'
                ? '🤖 KI-Transparenzhinweis: Dieses Video wurde mit Unterstützung von Künstlicher Intelligenz (KI) erstellt (Skript, KI-Stimme, virtueller Moderator und visuelle Elemente).'
                : '🤖 Aviso de Transparência (IA): Este vídeo foi produzido com auxílio de Inteligência Artificial (roteiro, narração neural, apresentador virtual e elementos visuais).')
        videoDescription = `${String(videoDescription || '').trim()}\n\n${avisoIaPadrao}`.slice(0, 4950)
      }
    }

    // Apenas parâmetros aceitos e gravados pela YouTube Data API v3 (recordingDetails.locationDescription é ignorado pela API)
    const paisCanalUpload = String((canalCfgAtual && canalCfgAtual.pais) || (ytDefaultLang === 'en' ? 'US' : (ytDefaultLang === 'de' ? 'AT' : 'BR'))).trim().toUpperCase()
    console.log(`> [youtube-robot] 🌍 Idioma: ${ytAudioLang} (país do canal: ${paisCanalUpload}) | 👶 MadeForKids: false | 🤖 Conteúdo sintético/IA (containsSyntheticMedia): ${containsSyntheticMediaCanal}`)

    const buildInsertParams = (titleVal, descVal, tagsVal) => ({
      part: 'snippet,status',
      requestBody: {
        snippet: {
          title: titleVal,
          description: descVal,
          tags: tagsVal,
          categoryId: categoriaIdCanal,
          defaultLanguage: ytDefaultLang,
          defaultAudioLanguage: ytAudioLang
        },
        status: {
          privacyStatus: privacyStatus,
          ...(publishAt ? { publishAt: new Date(publishAt).toISOString() } : {}),
          selfDeclaredMadeForKids: false,
          embeddable: true,
          publicStatsViewable: true,
          containsSyntheticMedia: containsSyntheticMediaCanal
        }
      },
      media: {
        mimeType: 'video/mp4',
        body: fs.createReadStream(videoFilePath, { highWaterMark: 1024 * 1024 })
      }
    })

    try {
      const isLongoFile = /video_longo/i.test(videoFilePath) || (fs.statSync(videoFilePath).size > 80 * 1024 * 1024)
      if (isLongoFile) {
        const chStatusRes = await youtube.channels.list({ part: 'status', mine: true })
        const longStatus = chStatusRes.data?.items?.[0]?.status?.longUploadsStatus || 'unknown'
        if (longStatus !== 'allowed') {
          console.log(`> [youtube-robot] ⚠️ AVISO CRÍTICO: Canal com longUploadsStatus="${longStatus}". Sem verificação por telefone (Recursos Intermediários no Studio), o YouTube remove vídeos > 15 min após o processamento!`)
        }
      }
    } catch (_) {}

    // Trava de duplicado/re-upload (decisão do Jhonatan, 2026-12-05): bloqueia o
    // upload quando o mesmo tema+canal+tipo (ou o mesmo título no mesmo canal) já
    // foi publicado nos últimos 60 dias (verificarDuplicado). Para republicar de
    // propósito, defina YOUTUBE_PERMITIR_REUPLOAD=1.
    if (process.env.YOUTUBE_PERMITIR_REUPLOAD !== '1') {
      const temaUpload = content.searchTerm || (localMeta && localMeta.searchTerm) || cleanTermo || options.tema || 'Vídeo'
      const chaveUpload = chaveTema(temaUpload)
      const tipoUpload = (
        /#shorts/i.test(videoTitle || '') ||
        /#shorts/i.test(videoDescription || '') ||
        /(?:^|[\\/])shorts(?:[\\/]|$)/i.test(String(workDir || options.videoFile || '')) ||
        (localMeta && localMeta.tipo === 'shorts') ||
        content.tipo === 'shorts'
      ) ? 'shorts' : 'longo'
      try {
        const histPath = path.join(globalContentDir, 'historico-temas.json')
        const hist = fs.existsSync(histPath) ? JSON.parse(fs.readFileSync(histPath, 'utf-8')) : []
        const bloqueador = verificarDuplicado(hist, { chave: chaveUpload, canalId: canalIdAtivo, tipo: tipoUpload, titulo: videoTitle })
        if (bloqueador) {
          throw new Error(
            `Re-upload bloqueado: "${temaUpload}" (${tipoUpload}) já publicado no canal ${canalIdAtivo} ` +
            `em ${bloqueador.publicadoEm || bloqueador.data || 'data desconhecida'} (vídeo ${bloqueador.videoId || 'sem id'}, título "${bloqueador.titulo || bloqueador.title || ''}"). ` +
            `Para republicar de propósito, defina YOUTUBE_PERMITIR_REUPLOAD=1.`
          )
        }
      } catch (e) {
        if (/Re-upload bloqueado/.test(e.message)) throw e
        console.log(`> [youtube-robot] Aviso: não consegui verificar duplicado no histórico (${e.message})`)
      }
    }

    console.log(`> [youtube-robot] Iniciando upload do vídeo para o YouTube (visibilidade: ${privacyStatus})...`)
    const execUploadComRetryRede = async (titleVal, descVal, tagsVal) => {
      const delaysMs = [5000, 15000, 30000]
      for (let tent = 0; tent <= delaysMs.length; tent++) {
        try {
          return await youtube.videos.insert(buildInsertParams(titleVal, descVal, tagsVal), {
            onUploadProgress: onUploadProgress
          })
        } catch (err) {
          if (isQuotaOrAuthError(err) || !isTransientNetworkError(err) || tent >= delaysMs.length) {
            throw err
          }
          const espera = delaysMs[tent]
          const errStr = String((err && err.message) || err || '')
          console.log(`> [youtube-robot] 🌐 Falha temporária de rede/DNS no upload (${errStr}). Tentando novamente (${tent + 1}/${delaysMs.length}) em ${espera / 1000}s...`)
          await new Promise((r) => setTimeout(r, espera))
        }
      }
    }

    let youtubeResponse
    try {
      youtubeResponse = await execUploadComRetryRede(videoTitle, videoDescription, videoTags)
    } catch (uploadErr) {
      const errMsg = String((uploadErr && uploadErr.message) || uploadErr || '')
      if (isQuotaOrAuthError(uploadErr) || isTransientNetworkError(uploadErr)) throw uploadErr
      console.log(`> [youtube-robot] ⚠️ 1ª tentativa de upload falhou (${errMsg}). Sanitizando metadados e retentando 1x...`)
      const safeTitle = (cleanYT(videoTitle).replace(/[\u0000-\u001F\u007F]/g, '').replace(/\s+/g, ' ').trim().slice(0, 90) || cleanTermo.slice(0, 90) || 'Video')
      const safeDesc = (cleanYT(videoDescription).replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/g, '').trim().slice(0, 4500))
      const safeTags = limitTags((videoTags || []).slice(0, 12))
      await new Promise((r) => setTimeout(r, 2000))
      youtubeResponse = await execUploadComRetryRede(safeTitle, safeDesc, safeTags)
    }

    console.log(`> [youtube-robot] 🎉 VÍDEO PUBLICADO NO YOUTUBE: https://youtu.be/${youtubeResponse.data.id}`)
    try {
      await new Promise((r) => setTimeout(r, 3000))
      const verRes = await youtube.videos.list({ part: 'status', id: youtubeResponse.data.id })
      const vItem = verRes.data?.items?.[0]
      if (!vItem || vItem.status?.uploadStatus === 'rejected') {
        console.log(`> [youtube-robot] ❌ ALERTA PÓS-UPLOAD: Vídeo ${youtubeResponse.data.id} não permaneceu ativo (uploadStatus=${vItem?.status?.uploadStatus || 'deleted/missing'}, reason=${vItem?.status?.rejectionReason || 'length_or_policy'}).`)
      } else {
        const precisaReforcoStatus =
          vItem.status?.selfDeclaredMadeForKids !== false ||
          vItem.status?.madeForKids === true ||
          (containsSyntheticMediaCanal && vItem.status?.containsSyntheticMedia === false)
        if (precisaReforcoStatus && !quotaExhausted) {
          try {
            await youtube.videos.update({
              part: 'status',
              requestBody: {
                id: youtubeResponse.data.id,
                status: {
                  privacyStatus: vItem.status?.privacyStatus || privacyStatus,
                  ...(publishAt ? { publishAt: new Date(publishAt).toISOString() } : {}),
                  selfDeclaredMadeForKids: false,
                  embeddable: true,
                  publicStatsViewable: true,
                  containsSyntheticMedia: containsSyntheticMediaCanal
                }
              }
            })
            console.log(`> [youtube-robot] 🛡️ Reforço de status aplicado via API: selfDeclaredMadeForKids=false | containsSyntheticMedia=${containsSyntheticMediaCanal}.`)
          } catch (updStErr) {
            if (isQuotaOrAuthError(updStErr)) quotaExhausted = true
            console.log(`> [youtube-robot] ⚠️ Aviso ao reforçar status pós-upload: ${updStErr.message || updStErr}`)
          }
        }
        console.log(`> [youtube-robot] ✅ Pós-upload verificado na API: ${youtubeResponse.data.id} (uploadStatus=${vItem.status?.uploadStatus}, privacy=${vItem.status?.privacyStatus}, madeForKids=false)`)
      }
    } catch (verErr) {
      if (isQuotaOrAuthError(verErr)) quotaExhausted = true
    }

    // Upload automático de legenda (.srt) como Closed Captions (CC) no YouTube — ESTRITAMENTE 1 arquivo do idioma padrão do canal (deduplicado)
    const isoPadraoCanal = String(ytDefaultLang || 'pt').split('-')[0].toLowerCase()
    if (!quotaExhausted) {
      try {
        const captionSearchDirs = Array.from(new Set([workDir, path.dirname(videoFilePath)].filter(Boolean).map((d) => path.resolve(d))))
        const ehShortCap = /#shorts/i.test(videoTitle || '') || /(?:^|[\\/])shorts(?:[\\/]|$)/i.test(String(workDir || videoFilePath || ''))
        let captionHandled = ehShortCap && process.env.YOUTUBE_ENVIAR_CAPTIONS_SHORTS !== '1'
        if (captionHandled) {
          console.log('> [youtube-robot] ℹ️ Short detectado: legendas já queimadas na tela; pulando captions.insert (economiza 400 pts de cota).')
        }
        for (const cDir of captionSearchDirs) {
          if (captionHandled || quotaExhausted || !fs.existsSync(cDir)) break
          const rawSrts = fs.readdirSync(cDir).filter(f => /^captions_[\w-]+\.srt$/i.test(f) || f === 'legendas.srt')
          // Prioriza captions_<lang>.srt sobre legendas.srt para nunca enviar nem tentar duplicado
          rawSrts.sort((a, b) => (a === 'legendas.srt' ? 1 : 0) - (b === 'legendas.srt' ? 1 : 0))
          for (const srtName of rawSrts) {
            if (captionHandled || quotaExhausted) break
            const mLang = srtName.match(/^captions_([\w-]+)\.srt$/i)
            const rawLang = mLang ? mLang[1] : (ytDefaultLang || 'pt')
            const isoLang = rawLang.split('-')[0].toLowerCase()
            if (isoLang !== isoPadraoCanal) continue
            const srtPath = path.join(cDir, srtName)
            if (!fs.existsSync(srtPath) || fs.statSync(srtPath).size < 10) continue
            captionHandled = true
            try {
              await youtube.captions.insert({
                part: ['snippet'],
                requestBody: {
                  snippet: {
                    videoId: youtubeResponse.data.id,
                    language: isoLang,
                    name: rawLang,
                    isDraft: false
                  }
                },
                media: {
                  mimeType: 'application/octet-stream',
                  body: fs.createReadStream(srtPath)
                }
              })
              console.log(`> [youtube-robot] 💬 Legenda CC enviada (${rawLang}): ${srtName}`)
            } catch (capErr) {
              if (isQuotaOrAuthError(capErr)) quotaExhausted = true
              console.log(`> [youtube-robot] ℹ️ Legenda CC (${srtName}) não enviada automaticamente: ${capErr.message || capErr}`)
            }
          }
        }
      } catch (e) {}
    }
    if (publishAt) {
      console.log(`> [youtube-robot] ⏰ Agendado para ficar público em: ${new Date(publishAt).toLocaleString('pt-BR')}`)
    }
    // Playlist automática por canal/formato (aumenta Session Time / Autoplay) com cache local de playlistId
    const defaultPlCanal = isVideoShort
      ? String(padraoPubCfg.playlist_padrao_shorts || '').trim()
      : String(padraoPubCfg.playlist_padrao_longo || '').trim()
    const playlistTitulo = (options.playlist || (localMeta && localMeta.playlist) || defaultPlCanal || '').trim()
    if (!quotaExhausted && playlistTitulo && youtubeResponse && youtubeResponse.data && youtubeResponse.data.id) {
      try {
        const plCachePath = path.join(globalContentDir, 'playlists-cache.json')
        let plCache = {}
        try {
          if (fs.existsSync(plCachePath)) plCache = JSON.parse(fs.readFileSync(plCachePath, 'utf-8')) || {}
        } catch (_) {}
        const plCacheKey = `${canalIdAtivo}::${playlistTitulo.toLowerCase()}`
        let playlistId = String(plCache[plCacheKey] || '').trim()

        if (!playlistId) {
          const pls = await youtube.playlists.list({ part: ['snippet'], mine: true, maxResults: 50 })
          const itemsPl = (pls && pls.data && pls.data.items) || []
          const achada = itemsPl.find((p) => (p.snippet && p.snippet.title || '').trim().toLowerCase() === playlistTitulo.toLowerCase())
          if (achada && achada.id) {
            playlistId = achada.id
          } else {
            const criada = await youtube.playlists.insert({
              part: ['snippet', 'status'],
              requestBody: {
                snippet: { title: playlistTitulo, description: `${playlistTitulo} — ${canalHandleAtivo}` },
                status: { privacyStatus: 'public' }
              }
            })
            playlistId = criada && criada.data && criada.data.id ? criada.data.id : ''
          }
          if (playlistId) {
            try {
              plCache[plCacheKey] = playlistId
              fs.writeFileSync(plCachePath, JSON.stringify(plCache, null, 2), 'utf-8')
            } catch (_) {}
          }
        }
        if (playlistId) {
          await youtube.playlistItems.insert({
            part: ['snippet'],
            requestBody: {
              snippet: {
                playlistId,
                resourceId: { kind: 'youtube#video', videoId: youtubeResponse.data.id }
              }
            }
          })
          console.log(`> [youtube-robot] 📂 Vídeo adicionado à Playlist do canal: "${playlistTitulo}" (${playlistId})`)
        }
      } catch (errPl) {
        if (isQuotaOrAuthError(errPl)) quotaExhausted = true
        console.warn(`> [youtube-robot] ⚠️ Aviso ao vincular playlist "${playlistTitulo}": ${errPl && errPl.message ? errPl.message : errPl}`)
      }
    }
    // Registro do último upload com o tema correto identificado
    const temaPublicado = content.searchTerm || (localMeta && localMeta.searchTerm) || cleanTermo || options.tema || 'Vídeo'
    const recibo = {
      videoId: youtubeResponse.data.id,
      url: `https://youtu.be/${youtubeResponse.data.id}`,
      title: videoTitle,
      tema: temaPublicado,
      canal_id: canalIdAtivo,
      canal_handle: canalHandleAtivo,
      publishAt: publishAt || null,
      enviadoEm: new Date().toISOString()
    }
    const reciboJson = JSON.stringify(recibo, null, 2)
    fs.writeFileSync(path.join(contentDir, 'ultimo-upload.json'), reciboJson, 'utf-8')
    try {
      fs.mkdirSync(globalContentDir, { recursive: true })
      if (path.resolve(contentDir) !== path.resolve(globalContentDir)) {
        fs.writeFileSync(path.join(globalContentDir, 'ultimo-upload.json'), reciboJson, 'utf-8')
      }
      fs.writeFileSync(path.join(globalContentDir, 'youtube-publicado.json'), reciboJson, 'utf-8')
    } catch (e) {}
    if (workDir) {
      try {
        fs.writeFileSync(path.join(workDir, 'youtube-publicado.json'), reciboJson, 'utf-8')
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
    const isShorts =
      /#shorts/i.test(videoTitle || '') ||
      /#shorts/i.test(videoDescription || '') ||
      /(?:^|[\\/])shorts(?:[\\/]|$)/i.test(String(workDir || options.videoFile || '')) ||
      (localMeta && localMeta.tipo === 'shorts') ||
      content.tipo === 'shorts'
    try {
      const histPath = path.join(globalContentDir, 'historico-temas.json')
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
          canal_id: canalIdAtivo,
          canal_handle: canalHandleAtivo,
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
      if (progress === onUploadProgress._lastPct) return
      onUploadProgress._lastPct = progress
      console.log(`> [youtube-robot] Upload: ${progress}% concluído`)
    }
  }

  async function uploadThumbnail(youtube, videoInformation) {
    const videoId = videoInformation.id
    const isShortsThumb =
      /#shorts/i.test(videoTitle || '') ||
      /(?:^|[\\/])shorts(?:[\\/]|$)/i.test(String(workDir || options.videoFile || '')) ||
      (localMeta && localMeta.tipo === 'shorts') ||
      (content && content.tipo === 'shorts')

    if (isShortsThumb) {
      console.log('> [youtube-robot] ℹ️ Short detectado: capa já embutida no Frame 0 do .mp4; pulando thumbnails.set via API (economiza 50 pts de cota).')
      return
    }

    let videoThumbnailFilePath = null
    if (options.thumbnailFile && fs.existsSync(options.thumbnailFile)) {
      const optThumb = path.resolve(options.thumbnailFile)
      const opt16 = path.join(path.dirname(optThumb), 'youtube-thumbnail-16x9.jpg')
      if (isShortsThumb && path.basename(optThumb) === 'youtube-thumbnail.jpg' && fs.existsSync(opt16)) {
        videoThumbnailFilePath = opt16
      } else {
        videoThumbnailFilePath = optThumb
      }
    } else {
      const searchDirs = [workDir, options.videoFile ? path.dirname(path.resolve(options.videoFile)) : null, contentDir].filter(Boolean)
      const preferred = isShortsThumb
        ? ['youtube-thumbnail-16x9.jpg', 'youtube-thumbnail.jpg', 'shorts-capa.jpg', 'thumbnail.jpg', 'short_thumbnail.jpg']
        : ['youtube-thumbnail.jpg', 'shorts-capa.jpg', 'thumbnail.jpg', 'short_thumbnail.jpg']
      for (const d of searchDirs) {
        if (!fs.existsSync(d)) continue
        for (const p of preferred) {
          const fp = path.join(d, p)
          if (fs.existsSync(fp)) { videoThumbnailFilePath = fp; break }
        }
        if (videoThumbnailFilePath) break
      }
    }
    if (!videoThumbnailFilePath || !fs.existsSync(videoThumbnailFilePath)) {
      console.log('> [youtube-robot] ℹ️ Nenhuma thumbnail encontrada na pasta para aplicar via API.')
      return
    }

    const mimeThumb = /\.png$/i.test(videoThumbnailFilePath) ? 'image/png' : 'image/jpeg'
    for (let tentTh = 1; tentTh <= 3; tentTh++) {
      try {
        await youtube.thumbnails.set({
          videoId: videoId,
          media: {
            mimeType: mimeThumb,
            body: fs.createReadStream(videoThumbnailFilePath)
          }
        })
        console.log(`> [youtube-robot] 🖼️ Thumbnail personalizada aplicada via YouTube API com sucesso (${path.basename(videoThumbnailFilePath)})!`)
        return
      } catch (err) {
        const msgTh = String((err && err.message) || err || '')
        const ehFatalThumb = /forbidden|403|permission|quotaExceeded|exceeded your[\s\S]*quota|dailyLimitExceeded|not verified|verify/i.test(msgTh)
        if (ehFatalThumb || isQuotaOrAuthError(err)) {
          if (isQuotaOrAuthError(err)) quotaExhausted = true
          console.log(`> [youtube-robot] ⚠️ Aviso ao aplicar thumbnail via API (${path.basename(videoThumbnailFilePath)}): ${msgTh}`)
          return
        }
        if (tentTh < 3) {
          console.log(`> [youtube-robot] ⏳ Aplicando thumbnail via API (${tentTh}/3) falhou (${msgTh}); retentando em 4s...`)
          await new Promise((r) => setTimeout(r, 4000))
          continue
        }
        console.log(`> [youtube-robot] ⚠️ Aviso ao aplicar thumbnail via API (${path.basename(videoThumbnailFilePath)}): ${msgTh}`)
        return
      }
    }
  }

  async function postEngagementComment(youtube, videoInformation, content) {
    const videoId = videoInformation.id
    const term = content.searchTerm || 'este tema'
    const title = (videoInformation.snippet?.title || '').toLowerCase()
    const descLower = (videoInformation.snippet?.description || '').toLowerCase()
    const isShorts =
      title.includes('#shorts') ||
      descLower.includes('#shorts') ||
      /(?:^|[\\/])shorts(?:[\\/]|$)/i.test(String(workDir || options.videoFile || '')) ||
      (localMeta && localMeta.tipo === 'shorts') ||
      (content && content.tipo === 'shorts')

    let longVideoUrl = ''
    const histPath = path.join(globalContentDir, 'historico-temas.json')
    if (fs.existsSync(histPath)) {
      try {
        const hdata = JSON.parse(fs.readFileSync(histPath, 'utf-8'))
        const found = hdata.find((v) =>
          v.tipo === 'longo' &&
          v.tema && v.tema.toLowerCase() === term.toLowerCase() &&
          v.url &&
          v.videoId !== videoId &&
          (!v.canal_id || v.canal_id === canalIdAtivo)
        )
        if (found) {
          longVideoUrl = found.url
        } else {
          // Fallback: nunca deixa vazio — usa o último vídeo publicado do mesmo canal (priorizando Longo)
          const doCanal = hdata.filter((v) => v && v.url && v.videoId !== videoId && (!v.canal_id || v.canal_id === canalIdAtivo))
          const ultimoLongo = [...doCanal].reverse().find((v) => v.tipo === 'longo')
          const ultimoQualquer = [...doCanal].reverse()[0]
          if (ultimoLongo) longVideoUrl = ultimoLongo.url
          else if (ultimoQualquer) longVideoUrl = ultimoQualquer.url
        }
      } catch (e) {}
    }

    const comentarioPersonalizado = String(
      (localMeta && (localMeta.comentario_fixado || localMeta.pinnedComment)) ||
      (content && (content.comentario_fixado || content.pinnedComment)) ||
      ''
    ).trim()

    let commentText
    if (langInfoYt.lang2 === 'en') {
      if (isShorts && longVideoUrl) {
        commentText = `🎬 Want to watch the full deep-dive video on ${term}? Watch it here: ${longVideoUrl}\n\n👇 ${comentarioPersonalizado || 'Tell us in the comments: which part surprised you the most?'}`
      } else if (comentarioPersonalizado) {
        commentText = `💬 ${comentarioPersonalizado}\n\nSubscribe to ${canalHandleAtivo} so you don't miss the next deep dive!`
      } else if (isShorts) {
        commentText = `👇 Did you already know all these facts about ${term}? Drop your thoughts below and subscribe to ${canalHandleAtivo} so you don't miss the next deep dive!`
      } else {
        commentText = `💬 Which chapter or turning point about ${term} caught your attention the most? Share your thoughts in the comments, like the video, and subscribe to ${canalHandleAtivo} to support upcoming videos!`
      }
    } else if (langInfoYt.lang2 === 'es') {
      if (isShorts && longVideoUrl) {
        commentText = `🎬 ¿Quieres ver el video completo sobre ${term}? Míralo aquí: ${longVideoUrl}\n\n👇 ${comentarioPersonalizado || 'Cuéntanos en los comentarios: ¿qué revelación te sorprendió más?'}`
      } else if (comentarioPersonalizado) {
        commentText = `💬 ${comentarioPersonalizado}\n\nSuscríbete a ${canalHandleAtivo} para no perderte los próximos videos.`
      } else if (isShorts) {
        commentText = `👇 ¿Ya conocías todos estos datos sobre ${term}? Deja tu comentario y suscríbete a ${canalHandleAtivo} para no perderte los próximos videos.`
      } else {
        commentText = `💬 ¿Qué momento sobre ${term} te llamó más la atención? Déjanos tu opinión, dale like y suscríbete a ${canalHandleAtivo}.`
      }
    } else if (langInfoYt.lang2 === 'fr') {
      if (isShorts && longVideoUrl) {
        commentText = `🎬 Envie de découvrir la vidéo complète sur ${term} ? Regardez ici : ${longVideoUrl}\n\n👇 ${comentarioPersonalizado || 'Dites-nous en commentaire ce qui vous a le plus surpris !'}`
      } else if (comentarioPersonalizado) {
        commentText = `💬 ${comentarioPersonalizado}\n\nAbonnez-vous à ${canalHandleAtivo} !`
      } else if (isShorts) {
        commentText = `👇 Connaissiez-vous déjà ces faits sur ${term} ? Laissez un commentaire et abonnez-vous à ${canalHandleAtivo} !`
      } else {
        commentText = `💬 Quel moment sur ${term} vous a le plus marqué ? Partagez votre avis en commentaire et abonnez-vous à ${canalHandleAtivo} !`
      }
    } else if (langInfoYt.lang2 === 'de') {
      if (isShorts && longVideoUrl) {
        commentText = `🎬 Willst du das komplette Video über ${term} sehen? Hier ansehen: ${longVideoUrl}\n\n👇 ${comentarioPersonalizado || 'Schreib in die Kommentare: Welche Enthüllung hat dich am meisten überrascht?'}`
      } else if (comentarioPersonalizado) {
        commentText = `💬 ${comentarioPersonalizado}\n\nAbonniere ${canalHandleAtivo}, damit du die nächsten Geschichten nicht verpasst!`
      } else if (isShorts) {
        commentText = `👇 Kanntest du schon all diese Fakten über ${term}? Schreib einen Kommentar und abonniere ${canalHandleAtivo}, damit du die nächsten Geschichten nicht verpasst!`
      } else {
        commentText = `💬 Welcher Moment über ${term} hat dich am meisten beeindruckt? Teile deine Meinung in den Kommentaren, lass ein Like da und abonniere ${canalHandleAtivo}, um die nächsten Videos zu unterstützen!`
      }
    } else {
      if (isShorts && longVideoUrl) {
        commentText = `🎬 Quer assistir ao vídeo completo sobre ${term}? Assista aqui: ${longVideoUrl}\n\n👇 ${comentarioPersonalizado || 'E conta pra gente: qual dessas revelações mais te surpreendeu?'}`
      } else if (comentarioPersonalizado) {
        commentText = `💬 ${comentarioPersonalizado}\n\nInscreva-se no canal ${canalHandleAtivo} para não perder os próximos vídeos!`
      } else if (isShorts) {
        commentText = `👇 E você, já conhecia todos esses fatos sobre ${term}? Deixe seu comentário e inscreva-se no canal ${canalHandleAtivo} para não perder os próximos vídeos!`
      } else {
        commentText = `💬 Qual parte sobre ${term} mais chamou sua atenção? Deixe sua opinião nos comentários, curta o vídeo e se inscreva no canal ${canalHandleAtivo} para apoiar os próximos vídeos!`
      }
    }

    if (privacyStatus === 'private') {
      console.log('> [youtube-robot] ℹ️ Vídeo privado/agendado: pulando commentThreads.insert (API não permite comentar antes de publicar; economiza 50 pts de cota).')
      return
    }

    // Retry automático (até 3x): logo após videos.insert, o YouTube pode levar alguns segundos para liberar commentThreads
    for (let tentCom = 1; tentCom <= 3; tentCom++) {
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
        return
      } catch (err) {
        const msgCom = String((err && err.message) || err || '')
        if (isQuotaOrAuthError(err)) {
          quotaExhausted = true
          console.log(`> [youtube-robot] (Info) Publicação de comentário de engajamento pulada (cota): ${msgCom}`)
          return
        }
        const ehTransitorio = /commentsDisabled|videoNotFound|processing|backendError|internalError|500|503/i.test(msgCom)
        if (ehTransitorio && tentCom < 3) {
          console.log(`> [youtube-robot] ⏳ Comentários ainda liberando no YouTube (${tentCom}/3); aguardando 5s...`)
          await new Promise((r) => setTimeout(r, 5000))
          continue
        }
        console.log(`> [youtube-robot] (Info) Publicação de comentário de engajamento: ${msgCom}`)
        return
      }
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
module.exports.limitTags = limitTags
module.exports.chaveTema = chaveTema
module.exports.verificarDuplicado = verificarDuplicado
module.exports.caminhosTokensCandidatos = caminhosTokensCandidatos
module.exports.resolveTokensPath = resolveTokensPath
module.exports.resolveCredentialsPath = resolveCredentialsPath
module.exports.resolverIdiomaYt = resolverIdiomaYt
module.exports.tabelaIdiomaYoutube = tabelaIdiomaYoutube
module.exports.applyChannelBranding = applyChannelBranding

if (require.main === module) {
  const args = process.argv.slice(2)
  const getArg = (flag) => {
    const i = args.indexOf(flag)
    return i >= 0 && i + 1 < args.length ? args[i + 1] : ''
  }
  const opts = {
    authOnly: args.includes('--connect') || args.includes('--auth-only'),
    applyBranding: args.includes('--apply-branding'),
    updateTitlesFile: getArg('--update-titles-file') || undefined,
    channel: getArg('--channel') || undefined,
    tokensPath: getArg('--tokens') || undefined,
    dir: getArg('--dir') || undefined,
    videoFile: getArg('--file') || undefined,
    privacyStatus: getArg('--privacy') || undefined,
    publishAt: getArg('--publish-at') || undefined,
    playlist: getArg('--playlist') || undefined,
  }
  robot(opts).catch((err) => {
    console.error(`> [youtube-robot] ❌ ${err && err.message ? err.message : err}`)
    process.exit(1)
  })
}
