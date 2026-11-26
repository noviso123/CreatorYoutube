#!/usr/bin/env node
/**
 * Integração multi-canal (mesmo credentials/google-youtube.json, um token por canal).
 *
 *   node robots/integracao_canais.js --verificar            -> testa CADA canal pela API (channels.list mine=true)
 *   node robots/integracao_canais.js --verificar --gravar   -> idem + grava youtube_channel_id/handle vazios em content/canais.json
 *   node robots/integracao_canais.js --conectar-pendentes   -> conecta (OAuth) um por vez os canais sem token válido
 *
 * Observação: a YouTube Data API NÃO cria canais. O canal precisa existir (Conta de Marca criada em youtube.com);
 * aqui só é possível autenticar, verificar, aplicar branding e publicar.
 *
 * Resultado salvo em content/integracao-status.json (lido pela GUI).
 */
const fs = require('fs')
const path = require('path')
const { spawn } = require('child_process')
const { google } = require('googleapis')

const ROOT = path.resolve(__dirname, '..')
const CRED_PATH = path.join(ROOT, 'credentials', 'google-youtube.json')
const CANAIS_PATH = path.join(ROOT, 'content', 'canais.json')
const STATUS_PATH = path.join(ROOT, 'content', 'integracao-status.json')
const CANAL_PRINCIPAL = 'jhonatan-satiro'
const REDIRECT = 'http://localhost:5000/oauth2callback'
const CHANNELS_DIR = path.join(ROOT, 'credentials', 'channels')
const PRECISA_CONECTAR = new Set(['SEM_TOKEN', 'TOKEN_INVALIDO', 'ID_DIVERGENTE', 'CANAL_DUPLICADO', 'ESCOPO_INSUFICIENTE'])

function lerJson(p) {
  return JSON.parse(fs.readFileSync(p, 'utf-8').replace(/^\uFEFF/, ''))
}

function carregarCanais() {
  const cfg = lerJson(CANAIS_PATH)
  const bruto = cfg.canais || {}
  const lista = Array.isArray(bruto) ? bruto : Object.values(bruto)
  return { cfg, lista: lista.filter((c) => c && c.id) }
}

function caminhoTokens(c) {
  const rel = String(c.tokens_path || '').trim()
  if (rel) return path.isAbsolute(rel) ? rel : path.join(ROOT, rel)
  if (c.id === CANAL_PRINCIPAL) return path.join(ROOT, 'credentials', 'youtube-tokens.json')
  const slug = String(c.id).replace(/[^A-Za-z0-9_-]/g, '-')
  return path.join(ROOT, 'credentials', 'channels', slug, 'youtube-tokens.json')
}

function slugCanal(id) {
  return String(id).toLowerCase().replace(/[^a-z0-9-]+/g, '-').replace(/^-+|-+$/g, '') || 'canal'
}

/** Credencial nomeada do canal: credentials/channels/<id>/google-youtube-<id>.json (principal usa a compartilhada). */
function caminhoCredenciais(c) {
  const rel = String(c.credentials_path || '').trim()
  if (rel) return path.isAbsolute(rel) ? rel : path.join(ROOT, rel)
  if (c.id === CANAL_PRINCIPAL) return CRED_PATH
  const s = slugCanal(c.id)
  return path.join(CHANNELS_DIR, s, `google-youtube-${s}.json`)
}

function credencialEfetiva(c) {
  const p = caminhoCredenciais(c)
  return fs.existsSync(p) && fs.statSync(p).size > 20 ? p : CRED_PATH
}

/** Duplica a credencial compartilhada para cada canal (mesmo projeto/conta) e registra credentials_path em canais.json. */
function duplicarCredenciais({ forcar = false } = {}) {
  const { cfg, lista } = carregarCanais()
  const out = []
  if (!fs.existsSync(CRED_PATH)) return [{ canal: '*', ok: false, erro: 'credentials/google-youtube.json (origem) não encontrado.' }]
  const bruto = cfg.canais
  const alvo = (id) => (Array.isArray(bruto) ? bruto.find((c) => c.id === id) : bruto[id])
  let mudou = false
  for (const c of lista) {
    const destino = caminhoCredenciais(c)
    const item = { canal: c.id, arquivo: path.relative(ROOT, destino), copiado: false, ok: false, erro: '' }
    try {
      if (path.resolve(destino) !== path.resolve(CRED_PATH)) {
        if (forcar || !fs.existsSync(destino) || fs.statSync(destino).size < 20) {
          fs.mkdirSync(path.dirname(destino), { recursive: true })
          fs.copyFileSync(CRED_PATH, destino)
          item.copiado = true
        }
      }
      item.ok = fs.existsSync(destino) && fs.statSync(destino).size > 20
      const reg = alvo(c.id)
      const rel = path.relative(ROOT, destino).split(path.sep).join('/')
      if (reg && reg.credentials_path !== rel) { reg.credentials_path = rel; mudou = true }
    } catch (e) { item.erro = String(e.message || e) }
    out.push(item)
  }
  if (mudou) fs.writeFileSync(CANAIS_PATH, JSON.stringify(cfg, null, 2), 'utf-8')
  return out
}

function clienteOAuth(c) {
  const credPath = c ? credencialEfetiva(c) : CRED_PATH
  if (!fs.existsSync(credPath)) return null
  const raw = lerJson(credPath)
  const cfg = raw.web || raw.installed
  if (!cfg || !cfg.client_id || !cfg.client_secret) return null
  return new google.auth.OAuth2(cfg.client_id, cfg.client_secret, REDIRECT)
}

async function verificarCanal(c) {
  const tokPath = caminhoTokens(c)
  const r = {
    id: c.id, handle: c.handle || '', nome: c.nome || '', tokens: path.relative(ROOT, tokPath),
    credencial: path.relative(ROOT, credencialEfetiva(c)), credencial_propria: fs.existsSync(caminhoCredenciais(c)),
    status: 'SEM_TOKEN', detalhe: '', youtube_id_api: '', titulo_api: '', handle_api: '', upload_scope: false,
  }
  if (!fs.existsSync(tokPath) || fs.statSync(tokPath).size < 20) {
    r.detalhe = 'Sem arquivo de tokens: conecte este canal (escolha-o na tela do Google).'
    return r
  }
  let tokens
  try { tokens = lerJson(tokPath) } catch (e) { r.status = 'TOKEN_INVALIDO'; r.detalhe = 'Arquivo de tokens ilegível.'; return r }
  if (!tokens.refresh_token && !tokens.access_token) { r.status = 'TOKEN_INVALIDO'; r.detalhe = 'Tokens sem refresh_token.'; return r }
  r.upload_scope = /youtube\.upload/.test(String(tokens.scope || ''))
  const auth = clienteOAuth(c)
  if (!auth) { r.status = 'SEM_CREDENCIAL'; r.detalhe = `Credencial ${r.credencial} ausente ou sem client_id/client_secret.`; return r }
  auth.setCredentials(tokens)
  auth.on('tokens', (novos) => {
    try { fs.writeFileSync(tokPath, JSON.stringify({ ...tokens, ...novos }, null, 2), 'utf-8') } catch (e) {}
  })
  try {
    const yt = google.youtube({ version: 'v3', auth })
    const res = await yt.channels.list({ part: 'snippet,statistics,status', mine: true })
    const ch = res.data.items && res.data.items[0]
    if (!ch) { r.status = 'SEM_CANAL'; r.detalhe = 'Este login não tem canal do YouTube (crie o canal em youtube.com).'; return r }
    r.youtube_id_api = ch.id
    r.titulo_api = ch.snippet.title
    r.handle_api = ch.snippet.customUrl || ''
    r.long_uploads_status = (ch.status && ch.status.longUploadsStatus) || ''
    r.status = 'OK'
    r.detalhe = `Canal "${ch.snippet.title}" ${r.handle_api} • ${ch.statistics.subscriberCount} inscritos`
    if (r.long_uploads_status && r.long_uploads_status !== 'allowed') {
      r.detalhe += ` [⚠️ Recursos intermediários/telefone pendentes: ${r.long_uploads_status}]`
    }
    if (tokens.refresh_token_expires_in) {
      const dias = (tokens.refresh_token_expires_in / 86400).toFixed(1)
      r.modo_teste_7d = true
      r.detalhe += ` [⚠️ App em modo Teste: expira em ~${dias}d]`
    }
    if (!r.upload_scope) { r.status = 'ESCOPO_INSUFICIENTE'; r.detalhe += ' • token sem permissão de upload: reconecte.' }
  } catch (err) {
    const msg = String(err.message || err)
    if (/invalid_grant|invalid_token|unauthorized|401/i.test(msg)) {
      r.status = 'TOKEN_INVALIDO'
      r.detalhe = 'Token expirado/revogado. Se repetir toda semana, o app OAuth está em modo "Teste" no Google Cloud (publique em "Em produção").'
    } else if (/accessNotConfigured|has not been used|disabled/i.test(msg)) {
      r.status = 'API_DESATIVADA'; r.detalhe = 'Ative a "YouTube Data API v3" no projeto Google Cloud.'
    } else if (/quota/i.test(msg)) {
      r.status = 'COTA'; r.detalhe = 'Cota diária da API esgotada (reinicia às 04:00 BRT).'
    } else {
      r.status = 'API_ERRO'; r.detalhe = msg.slice(0, 180)
    }
  }
  return r
}

async function verificarTodos({ gravar = false } = {}) {
  const dup = duplicarCredenciais()
  const { cfg, lista } = carregarCanais()
  const resultados = []
  for (const c of lista) resultados.push(await verificarCanal(c))

  // Regras entre canais: ID da API deve bater com o registrado e não pode repetir em outro canal.
  const porIdApi = {}
  for (const r of resultados) if (r.youtube_id_api) (porIdApi[r.youtube_id_api] = porIdApi[r.youtube_id_api] || []).push(r)
  for (const r of resultados) {
    if (r.status !== 'OK') continue
    const reg = (lista.find((c) => c.id === r.id) || {}).youtube_channel_id || ''
    if (porIdApi[r.youtube_id_api].length > 1) {
      r.status = 'CANAL_DUPLICADO'
      r.detalhe = `Mesmo canal (${r.titulo_api}) autorizado em: ${porIdApi[r.youtube_id_api].map((x) => x.id).join(', ')}. Reconecte escolhendo o canal certo.`
    } else if (reg && reg !== r.youtube_id_api) {
      r.status = 'ID_DIVERGENTE'
      r.detalhe = `Cadastro espera ${reg}, mas o token é do canal ${r.youtube_id_api} (${r.titulo_api}). Reconecte escolhendo o canal certo.`
    }
  }

  if (gravar) {
    let mudou = false
    const bruto = cfg.canais
    const alvo = (id) => (Array.isArray(bruto) ? bruto.find((c) => c.id === id) : bruto[id])
    for (const r of resultados) {
      if (r.status !== 'OK') continue
      const c = alvo(r.id)
      if (!c) continue
      if (!c.youtube_channel_id) { c.youtube_channel_id = r.youtube_id_api; mudou = true }
      if (!c.handle && r.handle_api) { c.handle = r.handle_api; mudou = true }
    }
    if (mudou) fs.writeFileSync(CANAIS_PATH, JSON.stringify(cfg, null, 2), 'utf-8')
  }

  const saida = { verificado_em: new Date().toISOString(), credenciais: dup, resultados }
  fs.writeFileSync(STATUS_PATH, JSON.stringify(saida, null, 2), 'utf-8')
  return saida
}

function imprimir(saida) {
  console.log('\n=== INTEGRAÇÃO MULTI-CANAL (mesma credencial google-youtube.json) ===')
  for (const r of saida.resultados) {
    const icone = r.status === 'OK' ? '✅' : '❌'
    console.log(`${icone} [${r.status}] ${r.id} ${r.handle} (credencial: ${r.credencial}) -> ${r.detalhe}`)
  }
  const ok = saida.resultados.filter((r) => r.status === 'OK').length
  console.log(`\nResumo: ${ok}/${saida.resultados.length} canais prontos para publicar via API.`)
  console.log('[INTEGRACAO_RESUMO] ' + JSON.stringify({ ok, total: saida.resultados.length }))
}

function conectarUm(c) {
  return new Promise((resolve) => {
    const tokPath = caminhoTokens(c)
    fs.mkdirSync(path.dirname(tokPath), { recursive: true })
    const env = {
      ...process.env,
      VIDEO_MAKER_CHANNEL: c.id,
      VIDEO_MAKER_CHANNEL_HANDLE: c.handle || '',
      VIDEO_MAKER_CHANNEL_ID_YT: c.youtube_channel_id || '',
      VIDEO_MAKER_TOKENS: tokPath,
      VIDEO_MAKER_CREDENTIALS: credencialEfetiva(c),
    }
    const p = spawn(process.execPath, [path.join(__dirname, 'youtube.js'), '--connect', '--channel', c.id, '--tokens', tokPath],
      { cwd: ROOT, env, stdio: 'inherit' })
    p.on('close', (code) => resolve(code))
  })
}

async function conectarPendentes({ incluirModoTeste = false } = {}) {
  let saida = await verificarTodos({})
  const precisa = (r) => PRECISA_CONECTAR.has(r.status) || (incluirModoTeste && r.modo_teste_7d)
  // Prioriza canais sem token / com erro antes dos que já estão OK (modo teste)
  const pendentes = saida.resultados
    .filter(precisa)
    .sort((a, b) => (PRECISA_CONECTAR.has(a.status) ? 0 : 1) - (PRECISA_CONECTAR.has(b.status) ? 0 : 1))
  if (!pendentes.length) { console.log('> Nenhum canal pendente de conexão (todos OK e permanentes).'); imprimir(saida); return }
  const { lista } = carregarCanais()
  for (let i = 0; i < pendentes.length; i++) {
    const r = pendentes[i]
    const c = lista.find((x) => x.id === r.id)
    const tokPath = caminhoTokens(c)
    const bakPath = tokPath + '.bak'
    let fezBackup = false
    if (fs.existsSync(tokPath)) {
      try { fs.copyFileSync(tokPath, bakPath); fs.unlinkSync(tokPath); fezBackup = true } catch (e) {}
    }
    console.log(`\n▶ [${i + 1}/${pendentes.length}] Conectando ${c.id} (${c.handle}) — na tela do Google ESCOLHA o canal "${c.nome}" (${c.handle}).`)
    const code = await conectarUm(c)
    if ((code !== 0 || !fs.existsSync(tokPath)) && fezBackup && fs.existsSync(bakPath)) {
      // Restaura o token anterior se o usuário cancelou ou fechou sem concluir (para não perder um token válido)
      if (!PRECISA_CONECTAR.has(r.status)) {
        try { fs.copyFileSync(bakPath, tokPath); console.log(`> [integracao] Conexão de ${c.id} não concluída; token anterior restaurado.`) } catch (e) {}
      }
    }
  }
  saida = await verificarTodos({ gravar: true })
  imprimir(saida)
}

module.exports = { verificarTodos, verificarCanal, duplicarCredenciais, caminhoCredenciais }

if (require.main === module) {
  const args = process.argv.slice(2)
  const run = async () => {
    if (args.includes('--duplicar-credenciais')) {
      const res = duplicarCredenciais({ forcar: args.includes('--forcar') })
      res.forEach((x) => console.log(`${x.ok ? '✅' : '❌'} ${x.canal} -> ${x.arquivo || ''} ${x.copiado ? '(copiada)' : '(já existia)'} ${x.erro}`))
      return
    }
    if (args.includes('--corrigir-todos')) return conectarPendentes({ incluirModoTeste: true })
    if (args.includes('--conectar-pendentes')) return conectarPendentes()
    const saida = await verificarTodos({ gravar: args.includes('--gravar') })
    imprimir(saida)
  }
  run().then(() => process.exit(0)).catch((e) => { console.error('Erro:', e.message); process.exit(1) })
}
