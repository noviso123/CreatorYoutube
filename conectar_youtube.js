#!/usr/bin/env node
/**
 * Assistente Interativo Local para Conectar o Projeto Google Cloud `YoutubeCreator` (meta-shape-513011-v5)
 * ao Canal YouTube `@jhonatansatiro1` (UC1nR6shitKTG9oK4K-14SRA).
 *
 * - Detecta automaticamente qualquer `client_secret_*.json` baixado na pasta Downloads;
 * - Ou permite colar diretamente o Client ID e Client Secret na interface local (http://localhost:5000/setup);
 * - Executa o fluxo OAuth2 completo e salva o token permanente em `credentials/youtube-tokens-jhonatansatiro1.json`.
 */

const express = require('express')
const fs = require('fs')
const os = require('os')
const path = require('path')
const { exec } = require('child_process')
const youtubeRobot = require('./robots/youtube.js')

const credentialsDir = path.resolve(__dirname, 'credentials')
const credentialsPath = path.resolve(credentialsDir, 'google-youtube.json')

const GCP_PROJECT_ID = 'meta-shape-513011-v5'
const GCP_PROJECT_NUMBER = '662290832760'
const USER_EMAIL = 'jhonatan.satiro1@gmail.com'
const CHANNEL_ID = 'UC1nR6shitKTG9oK4K-14SRA'
const ACTIVE_CHANNEL = process.env.VIDEO_MAKER_CHANNEL || 'jhonatansatiro1'
const ACTIVE_HANDLE = process.env.VIDEO_MAKER_CHANNEL_HANDLE || '@jhonatansatiro1'
// BUG CORRIGIDO (frente C, 05/12/2026): o token padrão era sempre o do jhonatansatiro1,
// mesmo quando VIDEO_MAKER_CHANNEL era outro canal — conectar outro canal por aqui
// sobrescreveria o token do jhonatansatiro1. O padrão agora segue o canal ativo
// (ou o tokens_path declarado em content/canais.json, quando existir).
function resolverTokensPadrao(canal) {
  try {
    const cj = JSON.parse(fs.readFileSync(path.resolve(__dirname, 'content', 'canais.json'), 'utf-8'))
    const bruto = cj.canais || {}
    const ch = Array.isArray(bruto) ? bruto.find((c) => c && c.id === canal) : bruto[canal]
    if (ch && ch.tokens_path) {
      return path.isAbsolute(ch.tokens_path) ? ch.tokens_path : path.resolve(__dirname, ch.tokens_path)
    }
  } catch (_) {}
  return path.resolve(credentialsDir, `youtube-tokens-${canal}.json`)
}
const ACTIVE_TOKENS = process.env.VIDEO_MAKER_TOKENS || resolverTokensPadrao(ACTIVE_CHANNEL)

function tryAutoImportFromDownloads() {
  if (!fs.existsSync(credentialsDir)) {
    fs.mkdirSync(credentialsDir, { recursive: true })
  }
  if (fs.existsSync(credentialsPath)) return true

  const downloadsDir = path.join(os.homedir(), 'Downloads')
  if (!fs.existsSync(downloadsDir)) return false

  const files = fs.readdirSync(downloadsDir)
    .filter((f) => f.endsWith('.json') && (f.startsWith('client_secret') || f.includes('google-youtube') || f.includes('meta-shape')))
    .map((f) => ({
      fullPath: path.join(downloadsDir, f),
      mtime: fs.statSync(path.join(downloadsDir, f)).mtimeMs
    }))
    .sort((a, b) => b.mtime - a.mtime)

  for (const file of files) {
    try {
      const raw = JSON.parse(fs.readFileSync(file.fullPath, 'utf-8'))
      const cfg = raw.web || raw.installed
      if (cfg && cfg.client_id && cfg.client_secret) {
        fs.writeFileSync(credentialsPath, JSON.stringify(raw, null, 2), 'utf-8')
        console.log(`> [setup] JSON OAuth detectado e importado automaticamente de: ${file.fullPath}`)
        return true
      }
    } catch (e) {}
  }
  return false
}

async function main() {
  console.log('\n====================================================================')
  console.log('   INTEGRAÇÃO GOOGLE CLOUD (meta-shape-513011-v5) + YOUTUBE API v3')
  console.log(`   Canal: ${ACTIVE_HANDLE}${ACTIVE_CHANNEL ? ` (${ACTIVE_CHANNEL})` : ''}`)
  console.log('====================================================================\n')

  if (tryAutoImportFromDownloads()) {
    console.log('> Credenciais encontradas em credentials/google-youtube.json! Iniciando autenticação OAuth2...')
    await youtubeRobot({ authOnly: true, channel: ACTIVE_CHANNEL || undefined, tokensPath: ACTIVE_TOKENS || undefined })
    console.log('\n✅ Integração 100% ativa e pronta para publicar vídeos automaticamente!')
    return
  }

  const app = express()
  app.use(express.urlencoded({ extended: true }))
  app.use(express.json())

  let serverInstance = null
  let oauthStarted = false

  app.get('/api/check-downloads', (req, res) => {
    const found = tryAutoImportFromDownloads()
    res.json({ found: found && !oauthStarted })
  })

  app.post('/save-credentials', (req, res) => {
    const clientId = (req.body.client_id || '').trim()
    const clientSecret = (req.body.client_secret || '').trim()

    if (!clientId || !clientSecret) {
      return res.status(400).send('Por favor, informe o Client ID e o Client Secret.')
    }
    if (oauthStarted) {
      return res.status(409).send('Autorização já em andamento. Verifique a aba do Google.')
    }
    oauthStarted = true

    const oauthJson = {
      web: {
        client_id: clientId,
        project_id: GCP_PROJECT_ID,
        auth_uri: 'https://accounts.google.com/o/oauth2/auth',
        token_uri: 'https://oauth2.googleapis.com/token',
        auth_provider_x509_cert_url: 'https://www.googleapis.com/oauth2/v1/certs',
        client_secret: clientSecret,
        redirect_uris: ['http://localhost:5000/oauth2callback']
      }
    }

    if (!fs.existsSync(credentialsDir)) {
      fs.mkdirSync(credentialsDir, { recursive: true })
    }
    fs.writeFileSync(credentialsPath, JSON.stringify(oauthJson, null, 2), 'utf-8')
    console.log('> [setup] Credenciais salvas em credentials/google-youtube.json!')

    res.send(`
      <html>
        <head><meta charset="utf-8"><title>Credenciais Salvas</title></head>
        <body style="background:#0B132B;color:#fff;font-family:Segoe UI,sans-serif;text-align:center;padding-top:80px;">
          <h1 style="color:#FFB81C;">✅ Credenciais Salvas! Redirecionando para Autorização Google...</h1>
          <p>Uma nova janela do Google OAuth será aberta em instantes para você autorizar o canal <b>${ACTIVE_HANDLE}</b>.</p>
        </body>
      </html>
    `)

    setTimeout(() => {
      serverInstance.close(async () => {
        try {
          await youtubeRobot({ authOnly: true, channel: ACTIVE_CHANNEL || undefined, tokensPath: ACTIVE_TOKENS || undefined })
          console.log('\n🎉 INTEGRAÇÃO CONCLUÍDA COM SUCESSO!')
          process.exit(0)
        } catch (err) {
          console.error('> Erro na autorização OAuth:', err.message || err)
          process.exit(1)
        }
      })
      // Fecha conexões keep-alive do navegador (senão a porta 5000 não libera e o OAuth trava)
      if (serverInstance.closeAllConnections) serverInstance.closeAllConnections()
    }, 800)
  })

  app.get('/start-oauth', (req, res) => {
    res.send(`
      <html>
        <head><meta charset="utf-8"></head>
        <body style="background:#0B132B;color:#fff;font-family:Segoe UI,sans-serif;text-align:center;padding-top:80px;">
          <h1 style="color:#FFB81C;">✅ Arquivo JSON Detectado! Abrindo Login OAuth do Google...</h1>
        </body>
      </html>
    `)
    if (oauthStarted) return
    oauthStarted = true
    setTimeout(() => {
      serverInstance.close(async () => {
        try {
          await youtubeRobot({ authOnly: true, channel: ACTIVE_CHANNEL || undefined, tokensPath: ACTIVE_TOKENS || undefined })
          console.log('\n🎉 INTEGRAÇÃO CONCLUÍDA COM SUCESSO!')
          process.exit(0)
        } catch (err) {
          console.error('> Erro na autorização OAuth:', err.message || err)
          process.exit(1)
        }
      })
      // Fecha conexões keep-alive do navegador (senão a porta 5000 não libera e o OAuth trava)
      if (serverInstance.closeAllConnections) serverInstance.closeAllConnections()
    }, 800)
  })

  app.get('/setup', (req, res) => {
    res.send(`<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8">
  <title>Conectar YouTube API - ${ACTIVE_HANDLE}</title>
  <style>
    body { background: #0B132B; color: #F8FAFC; font-family: 'Segoe UI', Arial, sans-serif; margin: 0; padding: 30px; }
    .container { max-width: 860px; margin: 0 auto; background: #131F42; border: 2px solid #FFB81C; border-radius: 16px; padding: 32px; box-shadow: 0 12px 35px rgba(0,0,0,0.5); }
    h1 { color: #FFB81C; margin-top: 0; font-size: 28px; }
    .badge { display: inline-block; background: #1E3A8A; color: #FFB81C; padding: 6px 14px; border-radius: 8px; font-weight: bold; font-size: 14px; margin-bottom: 18px; border: 1px solid #FFB81C; }
    .step { background: #0E1733; border-left: 5px solid #FFB81C; padding: 18px 20px; border-radius: 10px; margin-bottom: 18px; }
    .step h3 { margin: 0 0 8px 0; color: #FFB81C; font-size: 18px; }
    .step p { margin: 6px 0; color: #CBD5E1; font-size: 15px; line-height: 1.5; }
    a.btn { display: inline-block; background: #1E3A8A; color: #FFB81C; text-decoration: none; font-weight: bold; padding: 10px 18px; border-radius: 8px; border: 2px solid #FFB81C; margin-top: 8px; transition: 0.2s; }
    a.btn:hover { background: #FFB81C; color: #0B132B; }
    code { background: #070C1C; color: #38BDF8; padding: 3px 8px; border-radius: 5px; font-size: 14px; user-select: all; }
    input[type="text"] { width: 100%; padding: 12px; border-radius: 8px; border: 1px solid #334155; background: #070C1C; color: #fff; font-size: 15px; margin-top: 6px; margin-bottom: 14px; box-sizing: border-box; }
    button.submit-btn { width: 100%; background: #FFB81C; color: #0B132B; font-weight: bold; font-size: 18px; padding: 14px; border: none; border-radius: 10px; cursor: pointer; }
    button.submit-btn:hover { background: #F59E0B; }
    .status-bar { background: #064E3B; color: #A7F3D0; padding: 12px 16px; border-radius: 8px; margin-bottom: 20px; font-size: 14px; }
  </style>
</head>
<body>
  <div class="container">
    <div class="badge">PROJETO GCP: YoutubeCreator (${GCP_PROJECT_ID} • Nº ${GCP_PROJECT_NUMBER})</div>
    <h1>🔗 Conectar Canal ${ACTIVE_HANDLE} ao YouTube Data API v3</h1>
    <div class="status-bar" id="watch-status">
      🔄 <b>Monitoramento Automático Ativo:</b> Assim que você baixar o JSON no Passo 3 para sua pasta <code>Downloads</code>, este painel importa e inicia o login automaticamente!
    </div>

    <div class="step">
      <h3>Passo 1 — Ativar a YouTube Data API v3 no seu projeto</h3>
      <p>Clique no botão abaixo (já abre direto no seu projeto <code>${GCP_PROJECT_ID}</code>) e clique no botão azul <b>"ATIVAR" (Enable)</b>:</p>
      <a class="btn" href="https://console.cloud.google.com/apis/library/youtube.googleapis.com?hl=pt-BR&project=${GCP_PROJECT_ID}" target="_blank">1. Abrir YouTube Data API v3 e Ativar ↗</a>
    </div>

    <div class="step">
      <h3>Passo 2 — Configurar Tela de Permissão OAuth e Usuário de Teste</h3>
      <p>Abra a tela de permissão OAuth, escolha tipo <b>Externo (External)</b>, preencha o nome do app (ex: <code>YoutubeCreator</code>) e seu e-mail (<code>${USER_EMAIL}</code>). Em <b>Público-Alvo / Usuários de teste (Test users)</b>, adicione o e-mail do seu canal: <code>${USER_EMAIL}</code>.</p>
      <a class="btn" href="https://console.cloud.google.com/apis/credentials/consent?hl=pt-BR&project=${GCP_PROJECT_ID}" target="_blank">2. Abrir Tela de Permissão OAuth ↗</a>
    </div>

    <div class="step">
      <h3>Passo 3 — Criar Credencial OAuth 2.0 (Aplicativo da Web)</h3>
      <p>1. Clique no botão abaixo para abrir a criação de ID do cliente OAuth no projeto <code>${GCP_PROJECT_ID}</code>.<br>
         2. Em <b>Tipo de aplicativo</b>, selecione <b>Aplicativo da Web (Web application)</b>.<br>
         3. Em <b>URIs de redirecionamento autorizados</b>, clique em <b>"+ Adicionar URI"</b> e cole exatamente:<br>
         <code>http://localhost:5000/oauth2callback</code><br>
         4. Clique em <b>Criar</b> e depois em <b>"Fazer o download do JSON"</b> (ou cole o Client ID e Client Secret abaixo).</p>
      <a class="btn" href="https://console.cloud.google.com/apis/credentials/oauthclient?hl=pt-BR&project=${GCP_PROJECT_ID}" target="_blank">3. Criar ID do Cliente OAuth 2.0 ↗</a>
    </div>

    <div class="step">
      <h3>Opção Rápida: Colar Client ID e Client Secret Diretamente</h3>
      <form method="POST" action="/save-credentials">
        <label>ID do Cliente (Client ID):</label>
        <input type="text" name="client_id" placeholder="Ex: 662290832760-xxxxxxxxxxxx.apps.googleusercontent.com" required />
        <label>Chave Secreta do Cliente (Client Secret):</label>
        <input type="text" name="client_secret" placeholder="Ex: GOCSPX-xxxxxxxxxxxxxxxxxxxx" required />
        <button type="submit" class="submit-btn">✅ Salvar Credenciais e Autorizar Canal ${ACTIVE_HANDLE}</button>
      </form>
    </div>
  </div>

  <script>
    setInterval(async () => {
      try {
        const r = await fetch('/api/check-downloads');
        const d = await r.json();
        if (d.found) {
          document.getElementById('watch-status').innerHTML = '🎉 <b>Arquivo JSON detectado na pasta Downloads! Redirecionando para o login...</b>';
          window.location.href = '/start-oauth';
        }
      } catch (e) {}
    }, 2000);
  </script>
</body>
</html>`)
  })

  serverInstance = require('http').createServer(app)
  serverInstance.once('error', (err) => {
    console.error(err.code === 'EADDRINUSE'
      ? '> Porta 5000 ocupada por outro programa. Rode: Get-Process -Id (Get-NetTCPConnection -LocalPort 5000).OwningProcess'
      : '> Erro no servidor local: ' + err.message)
    process.exit(1)
  })
  serverInstance.listen(5000, '127.0.0.1', () => {
    const setupUrl = 'http://localhost:5000/setup'
    console.log(`> Painel de Conexão YouTube iniciado em: ${setupUrl}`)
    console.log('> Abrindo painel no seu navegador...')
    exec(`start "" "${setupUrl}"`)
  })
}

main().catch((err) => {
  console.error('> Erro na configuração do YouTube:', err)
  process.exit(1)
})
