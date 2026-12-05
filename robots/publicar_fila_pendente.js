#!/usr/bin/env node
/**
 * Publica automaticamente na ordem todos os itens pendentes de content/fila-revisao.json.
 * - Pula imediatamente os demais vídeos de um canal se ele atingir uploadLimitExceeded (limite 24h do YouTube);
 * - Atualiza content/fila-revisao.json a cada vídeo publicado com sucesso;
 * - Seguro para rodar em cron / tarefa agendada (YOUTUBE_NAO_INTERATIVO=1).
 */
const fs = require('fs')
const path = require('path')
const { spawnSync } = require('child_process')

const ROOT = path.resolve(__dirname, '..')
const FILA_PATH = path.join(ROOT, 'content', 'fila-revisao.json')

function lerJson(p) {
  return JSON.parse(fs.readFileSync(p, 'utf-8').replace(/^\uFEFF/, ''))
}

function resolverProjetoCanal(canalId) {
  try {
    const canaisPath = path.join(ROOT, 'content', 'canais.json')
    let credRel = ''
    if (fs.existsSync(canaisPath)) {
      const reg = lerJson(canaisPath)
      const bruto = reg.canais || {}
      const ch = Array.isArray(bruto) ? bruto.find((c) => c && c.id === canalId) : bruto[canalId]
      credRel = (ch && ch.credentials_path) || ''
    }
    const cand = credRel
      ? (path.isAbsolute(credRel) ? credRel : path.join(ROOT, credRel))
      : path.join(ROOT, 'credentials', 'google-youtube.json')
    if (fs.existsSync(cand)) {
      const raw = lerJson(cand)
      const cfg = raw.web || raw.installed || {}
      if (cfg.project_id) return String(cfg.project_id)
    }
  } catch (_) {}
  return canalId === 'constelacao-sistemica-terapia' ? 'spry-semiotics' : 'meta-shape'
}

// CORRIGIDO (frente C, 05/12/2026): o youtube.js gravava channelId vazio nos
// metadados quando VIDEO_MAKER_CHANNEL_ID_YT não vinha no ambiente.
function resolverIdYoutubeCanal(canalId) {
  try {
    const reg = lerJson(path.join(ROOT, 'content', 'canais.json'))
    const bruto = reg.canais || {}
    const ch = Array.isArray(bruto) ? bruto.find((c) => c && c.id === canalId) : bruto[canalId]
    return (ch && ch.youtube_channel_id) || ''
  } catch (_) {
    return ''
  }
}

function main() {
  if (!fs.existsSync(FILA_PATH)) {
    console.log('> [fila] content/fila-revisao.json não encontrado.')
    console.log('[FILA_RESUMO] {"publicados_agora":0,"restantes":0}')
    return
  }

  const fila = lerJson(FILA_PATH)
  const itens = fila.itens || []
  const pendentes = itens.filter((i) => i && i.status !== 'publicado')

  if (!pendentes.length) {
    console.log('> [fila] Nenhum vídeo pendente! Todos os itens da fila já estão publicados.')
    console.log('[FILA_RESUMO] {"publicados_agora":0,"restantes":0}')
    return
  }

  console.log(`\n=== PUBLICAÇÃO AUTOMÁTICA DA FILA (${pendentes.length} pendentes) ===`)
  const canaisLimite24h = new Set()
  const projetosCotaApi = new Set()
  let publicadosAgora = 0
  const log = []

  for (let idx = 0; idx < pendentes.length; idx++) {
    const item = pendentes[idx]
    const canal = item.canal_id || 'jhonatan-satiro'
    const projeto = resolverProjetoCanal(canal)
    const label = `[${idx + 1}/${pendentes.length}] ${canal} | ${item.id || item.tipo} | ${item.titulo}`

    if (canaisLimite24h.has(canal)) {
      console.log(`⏭️  PULADO (limite 24h do canal ${canal}): ${label}`)
      log.push({ canal, titulo: item.titulo, status: 'limite_24h' })
      continue
    }
    if (projetosCotaApi.has(projeto)) {
      console.log(`⏭️  PULADO (cota diária da API ${projeto}): ${label}`)
      log.push({ canal, titulo: item.titulo, status: 'cota_api' })
      continue
    }
    if (!item.arquivo || !fs.existsSync(item.arquivo)) {
      console.log(`❌ ARQUIVO AUSENTE: ${label} (${item.arquivo || ''})`)
      log.push({ canal, titulo: item.titulo, status: 'arquivo_ausente' })
      continue
    }

    // Se já existe recibo youtube-publicado.json na pasta, apenas sincroniza sem duplicar upload
    const pasta = item.pasta || path.dirname(item.arquivo)
    const reciboPath = path.join(pasta, 'youtube-publicado.json')
    if (fs.existsSync(reciboPath)) {
      try {
        const rec = lerJson(reciboPath)
        const urlRec = rec.url || (rec.videoId ? `https://youtu.be/${rec.videoId}` : '')
        if (urlRec) {
          item.status = 'publicado'
          item.url = urlRec
          fs.writeFileSync(FILA_PATH, JSON.stringify(fila, null, 2), 'utf-8')
          console.log(`✅ SINCRONIZADO (já publicado): ${label} -> ${urlRec}`)
          publicadosAgora++
          log.push({ canal, titulo: item.titulo, status: 'publicado', url: urlRec })
          continue
        }
      } catch (e) {}
    }

    // Preserva agendamento futuro (publishAt) do item ou de youtube-metadata.json na pasta do vídeo
    let publishAtAlvo = item.publishAt || item.publish_at || ''
    if (!publishAtAlvo) {
      const metaPastaPath = path.join(pasta, 'youtube-metadata.json')
      if (fs.existsSync(metaPastaPath)) {
        try {
          const mp = lerJson(metaPastaPath)
          publishAtAlvo = mp.publishAt || mp.publish_at || ''
        } catch (_) {}
      }
    }
    let usarPublishAtFuturo = false
    if (publishAtAlvo) {
      const msAlvo = Date.parse(String(publishAtAlvo))
      if (Number.isFinite(msAlvo) && msAlvo > (Date.now() + 60 * 1000)) {
        usarPublishAtFuturo = true
      }
    }

    console.log(`\n▶ Publicando ${label}${usarPublishAtFuturo ? ` (agendado: ${publishAtAlvo})` : ''}`)
    const env = {
      ...process.env,
      YOUTUBE_NAO_INTERATIVO: '1',
      VM_EXEC_DIR: pasta,
      VIDEO_MAKER_CHANNEL: canal,
      VIDEO_MAKER_CHANNEL_ID_YT: resolverIdYoutubeCanal(canal),
      YOUTUBE_PRIVACY: usarPublishAtFuturo ? 'private' : 'public',
    }
    if (usarPublishAtFuturo) {
      env.YOUTUBE_PUBLISH_AT = String(publishAtAlvo)
    } else {
      delete env.YOUTUBE_PUBLISH_AT
    }

    const cliArgs = [
      path.join(ROOT, 'publicar_ultimo_video.js'),
      '--dir', pasta,
      '--file', item.arquivo,
      '--channel', canal,
    ]
    if (usarPublishAtFuturo) {
      cliArgs.push('--publish-at', String(publishAtAlvo))
    } else {
      cliArgs.push('--privacy', 'public')
    }

    const res = spawnSync(
      process.execPath,
      cliArgs,
      { cwd: ROOT, env, encoding: 'utf-8', maxBuffer: 20 * 1024 * 1024 }
    )

    const out = (res.stdout || '') + '\n' + (res.stderr || '')
    if (res.status === 0) {
      let url = ''
      const m = out.match(/https:\/\/(?:youtu\.be\/|www\.youtube\.com\/(?:watch\?v=|shorts\/))[A-Za-z0-9_-]{6,}/)
      if (m) url = m[0]
      if (!url) {
        for (const cand of [reciboPath, path.join(ROOT, 'content', 'ultimo-upload.json')]) {
          try {
            if (fs.existsSync(cand)) {
              const j = lerJson(cand)
              url = j.url || (j.videoId ? `https://youtu.be/${j.videoId}` : '')
              if (url) break
            }
          } catch (e) {}
        }
      }
      item.status = 'publicado'
      if (url) item.url = url
      fs.writeFileSync(FILA_PATH, JSON.stringify(fila, null, 2), 'utf-8')
      publicadosAgora++
      console.log(`✅ PUBLICADO: ${label} -> ${url || '(sem url)'}`)
      log.push({ canal, titulo: item.titulo, status: 'publicado', url })
    } else {
      const isUploadLimit = /exceeded the number of videos they may upload|uploadLimitExceeded/i.test(out)
      const isQuotaApi = /quotaExceeded|dailyLimitExceeded|COTA DIÁRIA/i.test(out)
      const isRedeTemp = /ENOTFOUND|EAI_AGAIN|ECONNRESET|ETIMEDOUT|ECONNREFUSED|socket hang up/i.test(out)
      if (isUploadLimit) {
        canaisLimite24h.add(canal)
        console.log(`⏳ LIMITE 24H DO CANAL (${canal}): pulando demais vídeos deste canal nesta rodada.`)
        log.push({ canal, titulo: item.titulo, status: 'limite_24h' })
      } else if (isQuotaApi) {
        projetosCotaApi.add(projeto)
        console.log(`⏳ COTA DIÁRIA DA API (${projeto}): pulando demais vídeos deste projeto nesta rodada.`)
        log.push({ canal, titulo: item.titulo, status: 'cota_api' })
      } else if (isRedeTemp) {
        console.log(`🌐 REDE TEMPORÁRIA (${canal}): mantendo na fila para próxima tentativa -> ${label}`)
        log.push({ canal, titulo: item.titulo, status: 'rede_temporaria' })
      } else {
        const tail = out.trim().split(/\r?\n/).slice(-6).join(' | ')
        console.log(`❌ ERRO: ${label}\n   ${tail}`)
        log.push({ canal, titulo: item.titulo, status: 'erro', detalhe: tail })
      }
    }
  }

  const restantes = (fila.itens || []).filter((i) => i && i.status !== 'publicado').length
  console.log(`\n=== RESUMO: ${publicadosAgora} publicado(s) agora | ${restantes} restante(s) ===`)
  console.log('[FILA_RESUMO] ' + JSON.stringify({ publicados_agora: publicadosAgora, restantes, log }))
}

main()
