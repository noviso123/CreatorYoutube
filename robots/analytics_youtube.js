#!/usr/bin/env node
/**
 * Leitura do YouTube Analytics (SOMENTE LEITURA) — fecha o ciclo métricas → aprendizado.
 *
 *   node robots/analytics_youtube.js --atualizar [--canal <id>] [--janela 28|90] [--content-dir content]
 *   node robots/analytics_youtube.js --dry-run                 -> mostra token/escopo por canal, sem rede
 *   node robots/analytics_youtube.js --mock [--canal <id>]     -> gera desempenho-canais.json com dados
 *                                                                 fictícios (testa o pipeline sem rede)
 *
 * Por canal (só os que têm token): lê o Analytics v2 com o MESMO OAuth/refresh
 * já usado para publicar (robots/youtube.js e robots/integracao_canais.js) e
 * grava `content/desempenho-canais.json`:
 *   - totais do canal (28 e 90 dias): views, minutos assistidos, duração média,
 *     likes, comentários, compartilhamentos, inscritos ganhos/perdidos;
 *   - por vídeo (90 dias): mesmas métricas + % média assistida, com título,
 *     duração e tema/tipo do histórico local (join por videoId);
 *   - série diária (28 dias) para calcular melhores dias da semana.
 *
 * Regras:
 * - Nunca imprime nem grava valores de token/credencial (só caminhos e status).
 * - Sem token -> status SEM_TOKEN (não trava os outros canais).
 * - Escopo do Analytics ausente no token -> ESCOPO_INSUFICIENTE (reconectar).
 * - Sem CTR: a API do Analytics não expõe CTR por vídeo; o aprendizado usa
 *   views, retenção (% média assistida), duração média e engajamento.
 * - `content/desempenho-canais.json` é estado local (gitignore) e NÃO vai ao GitHub.
 */
'use strict'

const fs = require('fs')
const path = require('path')
const { google } = require('googleapis')
const integracao = require('./integracao_canais.js')

const ROOT = path.resolve(__dirname, '..')
const CONTENT_DIR = path.join(ROOT, 'content')
const ESCOPO_ANALYTICS = 'https://www.googleapis.com/auth/yt-analytics.readonly'
const METRICAS_VIDEO = 'views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,likes,comments,shares,subscribersGained'
const METRICAS_CANAL = 'views,estimatedMinutesWatched,averageViewDuration,likes,comments,shares,subscribersGained,subscribersLost'
const METRICAS_SERIE = 'views,estimatedMinutesWatched,subscribersGained'
const MAX_LINHAS_VIDEO = 200

function lerJson(caminho) {
  try { return JSON.parse(fs.readFileSync(caminho, 'utf-8').replace(/^\uFEFF/, '')) } catch (e) { return null }
}

function slugCanal(id) {
  return String(id || '').toLowerCase().replace(/[^a-z0-9-]+/g, '-').replace(/^-+|-+$/g, '') || 'canal'
}

/** Caminhos candidatos do token do canal (sem ler valores). Ordem: declarado
 *  em canais.json -> credentials/channels/<slug>/youtube-tokens.json ->
 *  credentials/youtube-tokens-<id>.json. Vale o mais recentemente modificado. */
function candidatosTokens(canal) {
  const out = []
  const declarado = integracao.caminhoTokens(canal)
  if (declarado) out.push(declarado)
  const slug = slugCanal(canal.id)
  out.push(path.join(ROOT, 'credentials', 'channels', slug, 'youtube-tokens.json'))
  out.push(path.join(ROOT, 'credentials', `youtube-tokens-${slug}.json`))
  return [...new Set(out.map((p) => path.resolve(p)))]
}

function resolverTokensCanal(canal) {
  const existentes = candidatosTokens(canal).filter((p) => fs.existsSync(p) && fs.statSync(p).size > 20)
  if (!existentes.length) return null
  existentes.sort((a, b) => fs.statSync(b).mtimeMs - fs.statSync(a).mtimeMs)
  return existentes[0]
}

/** Classifica um erro da API sem expor valores: devolve {codigo, motivo}. */
function classificarErro(err) {
  // A mensagem inclui err.code: erros de rede chegam como {code: 'ENOTFOUND'}
  // sem message — sem isso, o código se perdia e tudo virava API_ERRO.
  const msg = String((err && (err.message || err)) || '') + ' ' + String((err && err.code) || '')
  const code = Number((err && err.code) || 0)
  if (/invalid_grant|invalid_token|unauthorized|\b401\b/i.test(msg) || code === 401) {
    return { codigo: 'TOKEN_INVALIDO', motivo: 'Token expirado/revogado (invalid_grant). Reconecte o canal.' }
  }
  // Cota ANTES do 403: o Google devolve erro de cota como 403
  // (reason quotaExceeded/dailyLimitExceeded) — não é falta de escopo.
  if (/quota|dailyLimitExceeded|rateLimitExceeded|429/i.test(msg) || code === 429) {
    return { codigo: 'COTA', motivo: 'Cota da API esgotada ou rate limit (tente mais tarde).' }
  }
  if (code === 403 || /forbidden|insufficient.*scope|does not have.*permission|accessNotConfigured/i.test(msg)) {
    return { codigo: 'ESCOPO_INSUFICIENTE', motivo: 'Acesso negado (403): o token não tem o escopo yt-analytics.readonly ou a API não está ativa. Reconecte o canal (o OAuth atual já pede esse escopo).' }
  }
  if (/ENOTFOUND|EAI_AGAIN|ECONNRESET|ETIMEDOUT|ECONNREFUSED|socket hang up|network/i.test(msg)) {
    return { codigo: 'REDE', motivo: 'Falha de rede ao falar com o Google: ' + msg.slice(0, 120) }
  }
  return { codigo: 'API_ERRO', motivo: msg.slice(0, 200) }
}

function temEscopoAnalytics(tokens) {
  const scope = String((tokens && tokens.scope) || '')
  if (!scope) return null // desconhecido: só a chamada real dirá
  return scope.split(/\s+/).some((s) => s === ESCOPO_ANALYTICS || /yt-analytics/i.test(s))
}

/** "PT1H2M3S" -> segundos (duração ISO 8601 do Data API). */
function parseDuracaoISO8601(iso) {
  const m = /^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?$/.exec(String(iso || '').trim())
  if (!m) return null
  return Math.round((Number(m[1] || 0) * 3600) + (Number(m[2] || 0) * 60) + Number(m[3] || 0))
}

function dataISO(d) { return d.toISOString().slice(0, 10) }

/** Converte linhas da API (rows + columnHeaders) em objetos {coluna: valor}. */
function linhasParaObjetos(res) {
  const dados = (res && res.data) || {}
  const cabecalhos = (dados.columnHeaders || []).map((h) => h.name)
  const linhas = dados.rows || []
  return linhas.map((linha) => {
    const obj = {}
    cabecalhos.forEach((nome, i) => { obj[nome] = linha[i] })
    return obj
  })
}

function num(v, padrao = 0) {
  const n = Number(v)
  return Number.isFinite(n) ? n : padrao
}

/** Cria o cliente OAuth do canal e agenda a persistência de tokens renovados. */
function criarCliente(canal, tokensPath) {
  const tokens = lerJson(tokensPath)
  if (!tokens || (!tokens.refresh_token && !tokens.access_token)) {
    throw new Error('TOKEN_INVALIDO: arquivo de tokens sem refresh_token.')
  }
  const auth = integracao.clienteOAuth(canal)
  if (!auth) throw new Error('SEM_CREDENCIAL: credencial OAuth do canal ausente.')
  auth.setCredentials(tokens)
  auth.on('tokens', (novos) => {
    try {
      const mesclado = { ...tokens, ...novos }
      fs.writeFileSync(tokensPath, JSON.stringify(mesclado, null, 2), 'utf-8')
      // Espelha para os outros caminhos existentes do mesmo canal (como youtube.js).
      for (const outro of candidatosTokens(canal)) {
        if (outro === path.resolve(tokensPath) || !fs.existsSync(outro)) continue
        try {
          if (fs.readFileSync(outro, 'utf-8') !== JSON.stringify(mesclado, null, 2)) {
            fs.writeFileSync(outro, JSON.stringify(mesclado, null, 2), 'utf-8')
          }
        } catch (e) {}
      }
    } catch (e) {}
  })
  return auth
}

/**
 * Consulta o Analytics de UM canal. `fabrica` injeta os clientes (testes usam
 * mock; produção usa googleapis). `historico` é a lista de publicações locais
 * (join por videoId -> tema/tipo). Devolve o resultado do canal.
 */
async function consultarCanal({ canal, auth, fabrica, historico, janelaDias = 90, hoje = new Date() }) {
  const yt = fabrica.youtube({ version: 'v3', auth })
  const yta = fabrica.youtubeAnalytics({ version: 'v2', auth })
  // O Analytics tem atraso de ~48h: a janela fecha 2 dias atrás (dados completos).
  const fim = new Date(hoje); fim.setUTCDate(fim.getUTCDate() - 2)
  const inicio90 = new Date(fim); inicio90.setUTCDate(inicio90.getUTCDate() - (janelaDias - 1))
  const inicio28 = new Date(fim); inicio28.setUTCDate(inicio28.getUTCDate() - 27)
  const ids = 'channel==MINE'

  async function totais(inicio, fimD) {
    const res = await yta.reports.query({ ids, startDate: dataISO(inicio), endDate: dataISO(fimD), metrics: METRICAS_CANAL })
    const linhas = linhasParaObjetos(res)
    const l = linhas[0] || {}
    return {
      views: num(l.views), minutos_assistidos: num(l.estimatedMinutesWatched),
      duracao_media_s: num(l.averageViewDuration), likes: num(l.likes),
      comentarios: num(l.comments), compartilhamentos: num(l.shares),
      inscritos_ganhos: num(l.subscribersGained), inscritos_perdidos: num(l.subscribersLost),
      inscritos_liquidos: num(l.subscribersGained) - num(l.subscribersLost),
    }
  }

  const totais90 = await totais(inicio90, fim)
  const totais28 = await totais(inicio28, fim)

  // Por vídeo (90 dias), ordenado por views.
  const resVideos = await yta.reports.query({
    ids, startDate: dataISO(inicio90), endDate: dataISO(fim),
    dimensions: 'video', metrics: METRICAS_VIDEO, sort: '-views', maxResults: MAX_LINHAS_VIDEO,
  })
  const linhasVideo = linhasParaObjetos(resVideos)

  // Série diária (28 dias) para melhores dias da semana.
  const resSerie = await yta.reports.query({
    ids, startDate: dataISO(inicio28), endDate: dataISO(fim),
    dimensions: 'day', metrics: METRICAS_SERIE, sort: 'day',
  })
  const serieDiaria = linhasParaObjetos(resSerie).map((l) => ({
    dia: String(l.day || ''), views: num(l.views),
    minutos_assistidos: num(l.estimatedMinutesWatched), inscritos_ganhos: num(l.subscribersGained),
  }))

  // Enriquecer com título/duração via Data API (lotes de 50) + histórico local.
  const porVideoIdHist = {}
  for (const r of historico || []) {
    if (r && r.videoId) porVideoIdHist[String(r.videoId)] = r
  }
  const idsVideo = linhasVideo.map((l) => String(l.video || '')).filter(Boolean)
  const metaVideo = {}
  for (let i = 0; i < idsVideo.length; i += 50) {
    const lote = idsVideo.slice(i, i + 50)
    const res = await yt.videos.list({ part: 'snippet,contentDetails', id: lote.join(',') })
    for (const item of (res.data.items || [])) {
      metaVideo[item.id] = {
        titulo: (item.snippet && item.snippet.title) || '',
        publicado_em: (item.snippet && item.snippet.publishedAt) || '',
        duracao_seg: parseDuracaoISO8601(item.contentDetails && item.contentDetails.duration),
      }
    }
  }

  const videos = linhasVideo.map((l) => {
    const videoId = String(l.video || '')
    const views = num(l.views)
    const hist = porVideoIdHist[videoId] || {}
    const meta = metaVideo[videoId] || {}
    const likes = num(l.likes), comentarios = num(l.comments), compartilhamentos = num(l.shares)
    return {
      videoId,
      titulo: meta.titulo || hist.titulo || hist.title || '',
      tema: hist.tema || '',
      tipo: hist.tipo || '',
      publicado_em: meta.publicado_em || hist.publicadoEm || hist.data || '',
      duracao_seg: meta.duracao_seg,
      views,
      minutos_assistidos: num(l.estimatedMinutesWatched),
      duracao_media_s: num(l.averageViewDuration),
      retencao_pct: num(l.averageViewPercentage),
      likes, comentarios, compartilhamentos,
      engajamento: views > 0 ? Number((((likes + comentarios + compartilhamentos) / views) * 100).toFixed(2)) : 0,
      inscritos_ganhos: num(l.subscribersGained),
    }
  })

  return {
    canal_id: canal.id,
    handle: canal.handle || '',
    status: 'OK',
    janela_dias: janelaDias,
    periodo: { inicio: dataISO(inicio90), fim: dataISO(fim) },
    totais_28d: totais28,
    totais_90d: totais90,
    serie_diaria_28d: serieDiaria,
    videos,
    videos_truncados: linhasVideo.length >= MAX_LINHAS_VIDEO,
  }
}

/** Mock determinístico (testes e --mock): mesmas estruturas, sem rede. */
function fabricaMock() {
  const linhas = (cab, linhasArr) => ({ data: { columnHeaders: cab.map((name) => ({ name })), rows: linhasArr } })
  return {
    youtube: () => ({
      videos: {
        list: async ({ id }) => ({
          data: {
            items: String(id || '').split(',').filter(Boolean).map((vid, i) => ({
              id: vid,
              snippet: { title: `Vídeo mock ${i + 1} (${vid})`, publishedAt: '2026-11-20T10:00:00Z' },
              contentDetails: { duration: i % 2 === 0 ? 'PT1M30S' : 'PT12M0S' },
            })),
          },
        }),
      },
    }),
    youtubeAnalytics: () => ({
      reports: {
        query: async ({ dimensions, metrics }) => {
          if (dimensions === 'video') {
            return linhas(['video', 'views', 'estimatedMinutesWatched', 'averageViewDuration', 'averageViewPercentage', 'likes', 'comments', 'shares', 'subscribersGained'], [
              ['VID_ALTA', 10000, 9000, 54, 62, 400, 80, 30, 120],
              ['VID_MEDIA', 2000, 1200, 36, 45, 60, 10, 5, 8],
              ['VID_BAIXA', 150, 40, 12, 18, 2, 0, 0, 0],
            ])
          }
          if (dimensions === 'day') {
            return linhas(['day', 'views', 'estimatedMinutesWatched', 'subscribersGained'], [
              ['2026-11-30', 500, 300, 4], ['2026-12-01', 700, 420, 6], ['2026-12-02', 300, 180, 1],
              ['2026-12-03', 900, 540, 9], ['2026-12-04', 650, 390, 5], ['2026-12-05', 800, 480, 7],
              ['2026-12-06', 1200, 720, 12],
            ])
          }
          return linhas(metrics.split(','), [[4200, 3800, 40, 150, 25, 10, 60, 5]])
        },
      },
    }),
  }
}

async function atualizar({ canalId = null, janelaDias = 90, contentDir = CONTENT_DIR, mock = false, fabrica = null } = {}) {
  const { lista } = integracao.carregarCanais()
  const historico = lerJson(path.join(contentDir, 'historico-temas.json')) || []
  const alvo = canalId ? lista.filter((c) => c.id === canalId) : lista
  if (canalId && !alvo.length) throw new Error(`Canal "${canalId}" não existe em content/canais.json.`)

  const saidaPath = path.join(contentDir, 'desempenho-canais.json')
  const anterior = lerJson(saidaPath) || {}
  const canais = { ...(anterior.canais || {}) }
  const resumo = []

  for (const canal of alvo) {
    const item = { canal_id: canal.id, handle: canal.handle || '', status: 'SEM_TOKEN', erro: '' }
    const tokensPath = resolverTokensCanal(canal)
    if (!tokensPath) {
      item.erro = 'Sem arquivo de tokens: conecte este canal (OAuth no navegador).'
      canais[canal.id] = { ...item, atualizado_em: new Date().toISOString() }
      resumo.push(item)
      continue
    }
    const tokens = lerJson(tokensPath) || {}
    const escopo = temEscopoAnalytics(tokens)
    if (escopo === false) {
      item.status = 'ESCOPO_INSUFICIENTE'
      item.erro = 'Token sem o escopo yt-analytics.readonly. Reconecte o canal (o OAuth atual já pede esse escopo).'
      canais[canal.id] = { ...item, atualizado_em: new Date().toISOString() }
      resumo.push(item)
      continue
    }
    try {
      const fab = mock ? fabricaMock() : (fabrica || google)
      const auth = mock ? {} : criarCliente(canal, tokensPath)
      const resultado = await consultarCanal({ canal, auth, fabrica: fab, historico, janelaDias })
      resultado.fonte = mock ? 'mock' : 'youtubeAnalytics'
      resultado.atualizado_em = new Date().toISOString()
      canais[canal.id] = resultado
      resumo.push({ canal_id: canal.id, handle: canal.handle || '', status: 'OK', videos: resultado.videos.length, views_90d: resultado.totais_90d.views })
    } catch (err) {
      const cls = classificarErro(err)
      canais[canal.id] = { ...item, status: cls.codigo, erro: cls.motivo, atualizado_em: new Date().toISOString() }
      resumo.push({ canal_id: canal.id, handle: canal.handle || '', status: cls.codigo, erro: cls.motivo })
    }
  }

  const documento = {
    versao: '1.0.0',
    atualizado_em: new Date().toISOString(),
    janela_dias: janelaDias,
    fonte: mock ? 'mock' : 'youtubeAnalytics',
    canais,
  }
  fs.mkdirSync(contentDir, { recursive: true })
  fs.writeFileSync(saidaPath, JSON.stringify(documento, null, 2), 'utf-8')
  return { saida: saidaPath, resumo, canais }
}

function imprimirResumo(resumo) {
  console.log('\n=== YOUTUBE ANALYTICS (somente leitura) ===')
  for (const r of resumo) {
    const icone = r.status === 'OK' ? '✅' : '❌'
    const extra = r.status === 'OK' ? ` | ${r.videos} vídeos | ${r.views_90d} views/90d` : ` | ${r.erro || ''}`
    console.log(`${icone} [${r.status}] ${r.canal_id} ${r.handle || ''}${extra}`)
  }
  const ok = resumo.filter((r) => r.status === 'OK').length
  console.log(`\nResumo: ${ok}/${resumo.length} canais com métricas atualizadas.`)
}

async function main() {
  const args = process.argv.slice(2)
  const pegar = (nome) => {
    const i = args.indexOf(nome)
    return i >= 0 && args[i + 1] ? args[i + 1] : null
  }
  const contentDir = path.resolve(pegar('--content-dir') || CONTENT_DIR)
  const canalId = pegar('--canal')
  const janelaDias = Number(pegar('--janela') || 90) === 28 ? 28 : 90

  if (args.includes('--dry-run')) {
    const { lista } = integracao.carregarCanais()
    console.log('=== ANALYTICS --dry-run (sem rede, sem gravar) ===')
    for (const canal of canalId ? lista.filter((c) => c.id === canalId) : lista) {
      const tokensPath = resolverTokensCanal(canal)
      if (!tokensPath) { console.log(`❌ ${canal.id}: SEM_TOKEN (sem arquivo de tokens)`); continue }
      const escopo = temEscopoAnalytics(lerJson(tokensPath) || {})
      console.log(`✅ ${canal.id}: token em ${path.relative(ROOT, tokensPath)} | escopo Analytics: ${escopo === null ? 'desconhecido (só a chamada dirá)' : (escopo ? 'OK' : 'AUSENTE — reconectar')}`)
    }
    return 0
  }
  if (!args.includes('--atualizar') && !args.includes('--mock')) {
    console.log('Uso: node robots/analytics_youtube.js --atualizar [--canal <id>] [--janela 28|90] [--content-dir content]')
    console.log('     node robots/analytics_youtube.js --dry-run [--canal <id>]')
    console.log('     node robots/analytics_youtube.js --mock [--canal <id>] [--content-dir content]')
    return 0
  }
  const res = await atualizar({ canalId, janelaDias, contentDir, mock: args.includes('--mock') })
  imprimirResumo(res.resumo)
  console.log(`\n[analytics] Desempenho salvo em ${res.saida}`)
  return 0
}

module.exports = {
  resolverTokensCanal, candidatosTokens, classificarErro, temEscopoAnalytics,
  parseDuracaoISO8601, linhasParaObjetos, consultarCanal, atualizar, fabricaMock,
}

if (require.main === module) {
  main().then((code) => process.exit(code || 0)).catch((e) => { console.error('[analytics] Erro:', String(e && e.message || e)); process.exit(1) })
}
