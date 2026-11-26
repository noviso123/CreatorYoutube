#!/usr/bin/env node
/**
 * Interliga automaticamente todos os vídeos de uma campanha publicada no YouTube:
 * 1. Cria (ou reaproveita) a Playlist exclusiva da Série na ordem exata (Vídeo Longo + Shorts Parte 1..N).
 * 2. Atualiza a descrição de cada vídeo com links cruzados (próxima parte, vídeo completo e playlist da série)
 *    no idioma do canal (pt-BR, en-US, de-AT, etc.).
 */
const fs = require('fs')
const path = require('path')
const { google } = require('googleapis')

function parseArgs(argv) {
  const out = {}
  for (let i = 2; i < argv.length; i++) {
    const a = argv[i]
    if (a.startsWith('--')) {
      const k = a.slice(2)
      const nxt = argv[i + 1]
      if (nxt && !nxt.startsWith('--')) {
        out[k] = nxt
        i++
      } else {
        out[k] = '1'
      }
    }
  }
  return out
}

function extrairVideoId(url) {
  const s = String(url || '').trim()
  let m = s.match(/youtu\.be\/([A-Za-z0-9_-]{11})/)
  if (m) return m[1]
  m = s.match(/[?&]v=([A-Za-z0-9_-]{11})/)
  if (m) return m[1]
  m = s.match(/\/shorts\/([A-Za-z0-9_-]{11})/)
  if (m) return m[1]
  if (/^[A-Za-z0-9_-]{11}$/.test(s)) return s
  return ''
}

function resolverCredenciais(rootDir, canalId) {
  const cid = String(canalId || 'jhonatan-satiro').trim()
  const credPadrao = path.join(rootDir, 'credentials', 'google-youtube.json')
  const tokPadrao = path.join(rootDir, 'credentials', 'youtube-tokens.json')

  let chCfg = null
  try {
    const canaisPath = path.join(rootDir, 'content', 'canais.json')
    if (fs.existsSync(canaisPath)) {
      const reg = JSON.parse(fs.readFileSync(canaisPath, 'utf-8').replace(/^\uFEFF/, ''))
      const bruto = reg.canais || {}
      chCfg = Array.isArray(bruto) ? bruto.find(c => c && c.id === cid) : bruto[cid]
    }
  } catch (_) {}

  let tok = chCfg && chCfg.tokens_path
    ? (path.isAbsolute(chCfg.tokens_path) ? chCfg.tokens_path : path.join(rootDir, chCfg.tokens_path))
    : (cid === 'jhonatan-satiro' ? tokPadrao : path.join(rootDir, 'credentials', 'channels', cid, 'youtube-tokens.json'))
  if (!fs.existsSync(tok) && cid === 'jhonatan-satiro') {
    tok = tokPadrao
  }

  let cred = chCfg && chCfg.credentials_path
    ? (path.isAbsolute(chCfg.credentials_path) ? chCfg.credentials_path : path.join(rootDir, chCfg.credentials_path))
    : (cid === 'jhonatan-satiro' ? credPadrao : path.join(rootDir, 'credentials', 'channels', cid, `google-youtube-${cid}.json`))

  if (!fs.existsSync(cred) && cid !== 'jhonatan-satiro') {
    const chDir = path.join(rootDir, 'credentials', 'channels', cid)
    if (fs.existsSync(chDir)) {
      const found = fs.readdirSync(chDir).find(f => /^google-youtube.*\.json$/i.test(f))
      if (found) cred = path.join(chDir, found)
    }
  }
  if (!fs.existsSync(cred)) cred = credPadrao

  return { cred, tok }
}

function textosSerie(lang2, tema, nShorts) {
  const tLimpo = String(tema || 'Série').trim().slice(0, 75)
  if (lang2 === 'en') {
    return {
      playlistTitle: `${tLimpo} — Full Series (Full Video + ${nShorts} Shorts)`.slice(0, 145),
      playlistDesc: `Complete series on ${tLimpo} in order: Full Video + ${nShorts} Shorts.`,
      header: '📺 FULL SERIES (WATCH IN ORDER):',
      playlistLbl: '📂 Complete Series Playlist:',
      fullVideoLbl: '🎬 Full Video:',
      nextPartLbl: '👉 Next Part',
      partLbl: 'Part'
    }
  }
  if (lang2 === 'de') {
    return {
      playlistTitle: `${tLimpo} — Komplette Serie (Volles Video + ${nShorts} Shorts)`.slice(0, 145),
      playlistDesc: `Komplette Serie über ${tLimpo} in richtiger Reihenfolge: Volles Video + ${nShorts} Shorts.`,
      header: '📺 KOMPLETTE SERIE (IN REIHENFOLGE ANSEHEN):',
      playlistLbl: '📂 Komplette Serien-Playlist:',
      fullVideoLbl: '🎬 Vollständiges Video:',
      nextPartLbl: '👉 Nächster Teil',
      partLbl: 'Teil'
    }
  }
  return {
    playlistTitle: `${tLimpo} — Série Completa (Vídeo Longo + ${nShorts} Shorts)`.slice(0, 145),
    playlistDesc: `Série completa sobre ${tLimpo} na ordem certa: Vídeo Longo + ${nShorts} Shorts.`,
    header: '📺 SÉRIE COMPLETA (ASSISTA NA ORDEM):',
    playlistLbl: '📂 Playlist da Série Completa:',
    fullVideoLbl: '🎬 Vídeo Completo:',
    nextPartLbl: '👉 Próxima Parte',
    partLbl: 'Parte'
  }
}

async function main() {
  const args = parseArgs(process.argv)
  const rootDir = path.resolve(__dirname, '..')
  const campPath = args['campanha-json']
  if (!campPath || !fs.existsSync(campPath)) {
    console.log('> [serie-link] Arquivo campanha.json não encontrado; pulando interligação.')
    return
  }

  const dados = JSON.parse(fs.readFileSync(campPath, 'utf-8'))
  const canalId = args.channel || dados.canal_id || process.env.VIDEO_MAKER_CHANNEL || 'jhonatan-satiro'
  const tema = dados.tema || 'Série'
  const langFull = String(dados.idioma || process.env.VIDEO_MAKER_LANG || 'pt-BR').trim()
  const lang2 = langFull.split('-')[0].toLowerCase()
  const privacy = String(args.privacy || 'private').trim().toLowerCase()
  const plPrivacy = ['public', 'unlisted', 'private'].includes(privacy) ? privacy : 'private'

  const itens = (dados.itens || []).filter(it => it && it.status === 'publicado' && extrairVideoId(it.url))
  if (itens.length < 2) {
    console.log(`> [serie-link] Apenas ${itens.length} vídeo(s) publicado(s) na campanha; interligação requer >= 2.`)
    return
  }

  const longo = itens.find(it => it.tipo === 'longo') || null
  const shorts = itens
    .filter(it => it.tipo === 'short')
    .sort((a, b) => (Number(a.parte) || 0) - (Number(b.parte) || 0))
  const ordenados = [...(longo ? [longo] : []), ...shorts]

  const { cred, tok } = resolverCredenciais(rootDir, canalId)
  if (!fs.existsSync(cred) || !fs.existsSync(tok)) {
    console.log(`> [serie-link] Credenciais/tokens ausentes para canal ${canalId}.`)
    return
  }

  const rawCred = JSON.parse(fs.readFileSync(cred, 'utf-8'))
  const c = rawCred.installed || rawCred.web
  const oauth2 = new google.auth.OAuth2(c.client_id, c.client_secret, (c.redirect_uris && c.redirect_uris[0]) || 'http://localhost')
  oauth2.setCredentials(JSON.parse(fs.readFileSync(tok, 'utf-8')))
  const yt = google.youtube({ version: 'v3', auth: oauth2 })

  const txt = textosSerie(lang2, tema, shorts.length)

  // 1. Cria ou reaproveita a Playlist exclusiva da Série
  let playlistId = ''
  try {
    const plsRes = await yt.playlists.list({ part: 'snippet', mine: true, maxResults: 50 })
    const existente = (plsRes.data.items || []).find(
      p => (p.snippet && p.snippet.title || '').trim().toLowerCase() === txt.playlistTitle.toLowerCase()
    )
    if (existente) {
      playlistId = existente.id
    } else {
      const created = await yt.playlists.insert({
        part: 'snippet,status',
        requestBody: {
          snippet: { title: txt.playlistTitle, description: txt.playlistDesc },
          status: { privacyStatus: plPrivacy }
        }
      })
      playlistId = created.data && created.data.id ? created.data.id : ''
    }
  } catch (e) {
    console.log(`> [serie-link] Aviso ao criar playlist da série: ${e.message}`)
  }

  let playlistUrl = ''
  if (playlistId) {
    playlistUrl = `https://www.youtube.com/playlist?list=${playlistId}`
    console.log(`> [serie-link] 📂 Playlist da série pronta: "${txt.playlistTitle}" (${playlistUrl})`)
    let jaNaPl = new Set()
    try {
      const curItems = await yt.playlistItems.list({ part: 'contentDetails', playlistId, maxResults: 50 })
      jaNaPl = new Set((curItems.data.items || []).map(x => x.contentDetails && x.contentDetails.videoId).filter(Boolean))
    } catch (_) {}

    for (const it of ordenados) {
      const vid = extrairVideoId(it.url)
      if (!vid || jaNaPl.has(vid)) continue
      try {
        await yt.playlistItems.insert({
          part: 'snippet',
          requestBody: {
            snippet: {
              playlistId,
              resourceId: { kind: 'youtube#video', videoId: vid }
            }
          }
        })
        jaNaPl.add(vid)
      } catch (e) {
        console.log(`> [serie-link] Aviso ao adicionar ${vid} à playlist: ${e.message}`)
      }
    }
  }

  // 2. Busca descrições atuais e injeta bloco de interligação cruzada (sem duplicar)
  const ids = ordenados.map(it => extrairVideoId(it.url)).filter(Boolean)
  const vRes = await yt.videos.list({ part: 'snippet', id: ids.join(',') })
  const byId = {}
  for (const v of (vRes.data.items || [])) byId[v.id] = v

  const urlLongo = longo ? `https://youtu.be/${extrairVideoId(longo.url)}` : ''

  let atualizados = 0
  for (const it of ordenados) {
    const vid = extrairVideoId(it.url)
    const vObj = byId[vid]
    if (!vObj || !vObj.snippet) continue
    const descAtual = String(vObj.snippet.description || '')
    if (descAtual.includes(txt.header)) continue

    const linhas = ['', txt.header]
    if (it.tipo === 'longo') {
      for (const sh of shorts) {
        const sid = extrairVideoId(sh.url)
        linhas.push(`• ${txt.partLbl} ${sh.parte}/${shorts.length}: https://youtube.com/shorts/${sid}`)
      }
    } else {
      const idxS = shorts.findIndex(s => extrairVideoId(s.url) === vid)
      if (idxS >= 0 && idxS + 1 < shorts.length) {
        const prox = shorts[idxS + 1]
        linhas.push(`${txt.nextPartLbl} (${prox.parte}/${shorts.length}): https://youtube.com/shorts/${extrairVideoId(prox.url)}`)
      }
      if (urlLongo) {
        linhas.push(`${txt.fullVideoLbl} ${urlLongo}`)
      }
    }
    if (playlistUrl) {
      linhas.push(`${txt.playlistLbl} ${playlistUrl}`)
    }

    const novaDesc = `${descAtual.trim()}\n${linhas.join('\n')}`.slice(0, 4950)
    try {
      await yt.videos.update({
        part: 'snippet',
        requestBody: {
          id: vid,
          snippet: {
            title: vObj.snippet.title,
            description: novaDesc,
            tags: vObj.snippet.tags || [],
            categoryId: vObj.snippet.categoryId || '27',
            ...(vObj.snippet.defaultLanguage ? { defaultLanguage: vObj.snippet.defaultLanguage } : {}),
            ...(vObj.snippet.defaultAudioLanguage ? { defaultAudioLanguage: vObj.snippet.defaultAudioLanguage } : {})
          }
        }
      })
      atualizados++
    } catch (e) {
      console.log(`> [serie-link] Aviso ao atualizar descrição de ${vid}: ${e.message}`)
    }
  }

  if (playlistUrl) {
    dados.playlist_serie_url = playlistUrl
    dados.playlist_serie_id = playlistId
    try {
      fs.writeFileSync(campPath, JSON.stringify(dados, null, 2), 'utf-8')
    } catch (_) {}
  }
  console.log(`> [serie-link] ✅ Série interligada com sucesso (${atualizados}/${ordenados.length} descrições atualizadas).`)
}

main().catch(err => {
  console.log(`> [serie-link] Aviso geral na interligação da série: ${err.message}`)
})
