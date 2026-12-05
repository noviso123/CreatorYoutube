#!/usr/bin/env node
/** Testes do leitor do YouTube Analytics (mock, sem rede, sem API real).
 *
 * Uso: node robots/_testes/test_analytics_youtube.js
 * Sai com código 0 quando tudo passa; 1 no primeiro fracasso.
 *
 * Cobre: parseDuracaoISO8601, linhasParaObjetos, classificarErro,
 * temEscopoAnalytics, consultarCanal com fabricaMock e atualizar com
 * mock em diretório temporário (não toca content/ real nem credenciais).
 */
'use strict'

const assert = require('node:assert/strict')
const fs = require('fs')
const os = require('os')
const path = require('path')

const analytics = require('../analytics_youtube.js')
const integracao = require('../integracao_canais.js')

const { fabricaMock, consultarCanal, atualizar, parseDuracaoISO8601,
  linhasParaObjetos, classificarErro, temEscopoAnalytics,
  resolverTokensCanal, candidatosTokens } = analytics

let passados = 0
function ok(nome, fn) {
  return Promise.resolve()
    .then(fn)
    .then(() => { passados += 1; console.log(`  ok - ${nome}`) })
    .catch((err) => {
      console.error(`  FALHOU - ${nome}: ${err && err.message || err}`)
      process.exit(1)
    })
}

async function main() {
  console.log('== test_analytics_youtube ==')

  await ok('parseDuracaoISO8601', () => {
    assert.equal(parseDuracaoISO8601('PT1H2M3S'), 3723)
    assert.equal(parseDuracaoISO8601('PT1M30S'), 90)
    assert.equal(parseDuracaoISO8601('PT12M0S'), 720)
    assert.equal(parseDuracaoISO8601('PT0S'), 0)
    // Duração inválida/ausente -> null (desconhecida, não zero).
    assert.equal(parseDuracaoISO8601(''), null)
    assert.equal(parseDuracaoISO8601(null), null)
    assert.equal(parseDuracaoISO8601('invalido'), null)
  })

  await ok('linhasParaObjetos', () => {
    const res = { data: { columnHeaders: [{ name: 'video' }, { name: 'views' }], rows: [['VID1', 10], ['VID2', 20]] } }
    assert.deepEqual(linhasParaObjetos(res), [{ video: 'VID1', views: 10 }, { video: 'VID2', views: 20 }])
    assert.deepEqual(linhasParaObjetos({ data: {} }), [])
    assert.deepEqual(linhasParaObjetos(null), [])
  })

  await ok('classificarErro', () => {
    assert.equal(classificarErro({ code: 403, message: 'quota exceeded' }).codigo, 'COTA')
    assert.equal(classificarErro({ code: 401, message: 'invalid token' }).codigo, 'TOKEN_INVALIDO')
    assert.equal(classificarErro({ code: 403, message: 'insufficient permissions' }).codigo, 'ESCOPO_INSUFICIENTE')
    assert.equal(classificarErro({ code: 'ENOTFOUND' }).codigo, 'REDE')
    assert.equal(classificarErro({ code: 500 }).codigo, 'API_ERRO')
  })

  await ok('temEscopoAnalytics', () => {
    const escopo = 'https://www.googleapis.com/auth/yt-analytics.readonly'
    assert.equal(temEscopoAnalytics({ scope: escopo }), true)
    assert.equal(temEscopoAnalytics({ scope: 'https://www.googleapis.com/auth/youtube.readonly' }), false)
    assert.equal(temEscopoAnalytics({}), null)
    assert.equal(temEscopoAnalytics(null), null)
  })

  await ok('candidatosTokens respeita a mesma regra de youtube.js', () => {
    const canal = { id: 'jhonatansatiro1', tokens_path: '' }
    const cands = candidatosTokens(canal)
    assert.ok(Array.isArray(cands) && cands.length >= 2)
    assert.ok(cands.some((c) => c.includes('youtube-tokens-jhonatansatiro1.json')))
    assert.ok(cands.some((c) => c.includes(path.join('channels', 'jhonatansatiro1', 'youtube-tokens.json'))))
  })

  await ok('consultarCanal com fabricaMock', async () => {
    const fab = fabricaMock()
    const res = await consultarCanal({
      canal: { id: 'canal-teste', handle: '@teste' },
      auth: {},
      fabrica: fab,
      historico: [
        { videoId: 'VID_ALTA', tema: 'Dólar alto no Brasil', tipo: 'shorts' },
        { videoId: 'VID_MEDIA', tema: 'Moeda fraca', tipo: 'shorts' },
      ],
      janelaDias: 90,
      hoje: new Date('2026-12-07T00:00:00Z'),
    })
    assert.equal(res.status, 'OK')
    assert.equal(res.canal_id, 'canal-teste')
    // A janela fecha 2 dias atrás (atraso ~48h do Analytics).
    assert.deepEqual(res.periodo, { inicio: '2026-09-07', fim: '2026-12-05' })
    assert.equal(res.totais_90d.views, 4200)
    assert.equal(res.totais_28d.views, 4200)
    assert.equal(res.videos.length, 3)
    const alta = res.videos[0]
    assert.equal(alta.videoId, 'VID_ALTA')
    assert.equal(alta.views, 10000)
    assert.equal(alta.retencao_pct, 62)
    assert.equal(alta.duracao_seg, 90) // PT1M30S
    assert.equal(alta.tema, 'Dólar alto no Brasil')
    assert.equal(alta.engajamento, 5.1) // (400+80+30)/10000*100
    assert.equal(res.videos[1].duracao_seg, 720) // PT12M0S
    assert.equal(res.serie_diaria_28d.length, 7)
    assert.equal(res.serie_diaria_28d[6].dia, '2026-12-06')
    assert.equal(res.serie_diaria_28d[6].views, 1200)
  })

  await ok('atualizar --mock grava desempenho-canais.json no dir temporário', async () => {
    const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'analytics-teste-'))
    const contentDir = path.join(tmp, 'content')
    fs.mkdirSync(contentDir, { recursive: true })
    // Histórico local para o join por videoId.
    fs.writeFileSync(path.join(contentDir, 'historico-temas.json'), JSON.stringify([
      { videoId: 'VID_ALTA', tema: 'Dólar alto no Brasil', tipo: 'shorts' },
    ]), 'utf-8')
    // Usa um canal real que tenha token (o mock só substitui as chamadas).
    const { lista } = integracao.carregarCanais()
    const comToken = lista.find((c) => resolverTokensCanal(c))
    if (!comToken) {
      console.log('  (sem canal com token — teste de escrita pulado)')
      return
    }
    const res = await atualizar({ canalId: comToken.id, contentDir, mock: true })
    const doc = JSON.parse(fs.readFileSync(res.saida, 'utf-8'))
    assert.equal(doc.fonte, 'mock')
    assert.equal(doc.canais[comToken.id].status, 'OK')
    assert.equal(doc.canais[comToken.id].videos.length, 3)
    assert.equal(doc.canais[comToken.id].videos[0].tema, 'Dólar alto no Brasil')
    assert.equal(doc.canais[comToken.id].totais_90d.views, 4200)
    // Segunda chamada preserva os demais canais (não apaga o arquivo).
    const res2 = await atualizar({ canalId: comToken.id, contentDir, mock: true })
    assert.deepEqual(Object.keys(res2.canais), Object.keys(doc.canais))
  })

  await ok('atualizar com canal inexistente levanta erro claro', async () => {
    const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'analytics-teste-'))
    await assert.rejects(
      () => atualizar({ canalId: 'canal-que-nao-existe', contentDir: tmp, mock: true }),
      /não existe em content\/canais\.json/,
    )
  })

  console.log(`\n${passados} teste(s) passaram.`)
}

main().catch((err) => { console.error(err); process.exit(1) })
