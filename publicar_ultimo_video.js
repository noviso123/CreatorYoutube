#!/usr/bin/env node
/**
 * Publica no YouTube o vídeo especificado por --dir / --file, ou o último vídeo renderizado.
 */
const fs = require('fs')
const path = require('path')
const youtubeRobot = require('./robots/youtube.js')

const args = process.argv.slice(2)
const privIdx = args.indexOf('--privacy')
const privacyStatus = privIdx !== -1 && args[privIdx + 1] ? args[privIdx + 1] : 'unlisted'

const dirIdx = args.indexOf('--dir')
const targetDir = dirIdx !== -1 && args[dirIdx + 1] ? args[dirIdx + 1] : null

const fileIdx = args.indexOf('--file')
const targetFile = fileIdx !== -1 && args[fileIdx + 1] ? args[fileIdx + 1] : null

const metaIdx = args.indexOf('--meta')
const targetMeta = metaIdx !== -1 && args[metaIdx + 1] ? args[metaIdx + 1] : null

const chanIdx = args.indexOf('--channel')
const targetChannel = chanIdx !== -1 && args[chanIdx + 1] ? args[chanIdx + 1] : undefined

const tokIdx = args.indexOf('--tokens')
const targetTokens = tokIdx !== -1 && args[tokIdx + 1] ? args[tokIdx + 1] : undefined

const pubAtIdx = args.indexOf('--publish-at')
const targetPublishAt = pubAtIdx !== -1 && args[pubAtIdx + 1] ? args[pubAtIdx + 1] : undefined

youtubeRobot({ privacyStatus, dir: targetDir, videoFile: targetFile, metadataFile: targetMeta, channel: targetChannel, tokensPath: targetTokens, publishAt: targetPublishAt }).catch((err) => {
  const msg = err.message || String(err)
  const isQuota = /quotaExceeded|dailyLimitExceeded|uploadLimitExceeded|exceeded the number of videos|exceeded your/i.test(msg)
  const isAuth = /invalid_grant|invalid_token|unauthorized|401/i.test(msg)

  try {
    const errPayload = JSON.stringify({
      tipo: isQuota ? 'cota_excedida' : (isAuth ? 'auth_expirada' : 'erro_upload'),
      motivo: isQuota ? 'Cota diária da API do YouTube atingida (10.000 unidades)' : msg,
      mensagem: msg,
      data: new Date().toISOString()
    }, null, 2)
    const destDirs = Array.from(new Set([
      path.resolve(__dirname, 'content'),
      process.env.VM_EXEC_DIR ? path.resolve(process.env.VM_EXEC_DIR) : null,
      targetDir ? path.resolve(targetDir) : null
    ].filter(Boolean)))
    for (const d of destDirs) {
      if (fs.existsSync(d)) {
        fs.writeFileSync(path.join(d, 'ultimo-erro-upload.json'), errPayload, 'utf-8')
      }
    }
  } catch (e) {}

  if (isQuota) {
    console.error('\n> [youtube-robot] ⚠️ COTA DIÁRIA DA API DO YOUTUBE ATINGIDA (10.000 unidades / ~6 uploads por dia).')
    console.error('> [youtube-robot] ℹ️ O Google reinicia essa cota automaticamente à meia-noite (horário do Pacífico, aprox. 04:00/05:00 no Brasil).')
    console.error('> [youtube-robot] ✅ Seus vídeos já estão gerados e 100% salvos com segurança na pasta do projeto!')
  } else if (isAuth) {
    const chHandle = process.env.VIDEO_MAKER_CHANNEL_HANDLE || '@jhonatan.satiro'
    console.error('\n> [youtube-robot] ⚠️ AUTENTICAÇÃO DO YOUTUBE EXPIRADA OU INVÁLIDA.')
    console.error(`> [youtube-robot] ℹ️ Execute "CONECTAR_YOUTUBE.bat" para renovar a autorização da sua conta Google (${chHandle}) com 1 clique.`)
  } else {
    console.error('> [youtube-robot] Erro ao publicar:', msg)
  }
  process.exit(1)
})
