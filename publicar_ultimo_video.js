#!/usr/bin/env node
/**
 * Publica no YouTube o vídeo especificado por --dir / --file, ou o último vídeo renderizado.
 */
const fs = require('fs')
const path = require('path')
const youtubeRobot = require('./robots/youtube.js')

const args = process.argv.slice(2)
const privIdx = args.indexOf('--privacy')
const privacyStatus = privIdx !== -1 && args[privIdx + 1] ? args[privIdx + 1] : 'public'

const dirIdx = args.indexOf('--dir')
const targetDir = dirIdx !== -1 && args[dirIdx + 1] ? args[dirIdx + 1] : null

const fileIdx = args.indexOf('--file')
const targetFile = fileIdx !== -1 && args[fileIdx + 1] ? args[fileIdx + 1] : null

const metaIdx = args.indexOf('--meta')
const targetMeta = metaIdx !== -1 && args[metaIdx + 1] ? args[metaIdx + 1] : null

youtubeRobot({ privacyStatus, dir: targetDir, videoFile: targetFile, metadataFile: targetMeta }).catch((err) => {
  const msg = err.message || String(err)
  const isQuota = /quotaExceeded|dailyLimitExceeded/i.test(msg)
  const isAuth = /invalid_grant|invalid_token|unauthorized|401/i.test(msg)

  try {
    const contentDir = path.resolve(__dirname, 'content')
    if (fs.existsSync(contentDir)) {
      fs.writeFileSync(
        path.join(contentDir, 'ultimo-erro-upload.json'),
        JSON.stringify({
          tipo: isQuota ? 'cota_excedida' : (isAuth ? 'auth_expirada' : 'erro_upload'),
          motivo: isQuota ? 'Cota diária da API do YouTube atingida (10.000 unidades)' : msg,
          mensagem: msg,
          data: new Date().toISOString()
        }, null, 2),
        'utf-8'
      )
    }
  } catch (e) {}

  if (isQuota) {
    console.error('\n> [youtube-robot] ⚠️ COTA DIÁRIA DA API DO YOUTUBE ATINGIDA (10.000 unidades / ~6 uploads por dia).')
    console.error('> [youtube-robot] ℹ️ O Google reinicia essa cota automaticamente à meia-noite (horário do Pacífico, aprox. 04:00/05:00 no Brasil).')
    console.error('> [youtube-robot] ✅ Seus vídeos já estão gerados e 100% salvos com segurança na pasta do projeto!')
  } else if (isAuth) {
    console.error('\n> [youtube-robot] ⚠️ AUTENTICAÇÃO DO YOUTUBE EXPIRADA OU INVÁLIDA.')
    console.error('> [youtube-robot] ℹ️ Execute "CONECTAR_YOUTUBE.bat" para renovar a autorização da sua conta Google (@jhonatan.satiro) com 1 clique.')
  } else {
    console.error('> [youtube-robot] Erro ao publicar:', msg)
  }
  process.exit(1)
})
