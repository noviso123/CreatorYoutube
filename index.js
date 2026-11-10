// Força UTF-8 nos processos Python (senão o console do Windows mostra 'Caf�')
process.env.PYTHONIOENCODING = 'utf-8'
process.env.PYTHONUTF8 = '1'

// Força o console do Windows (PowerShell/cmd) a exibir UTF-8 (evita 'CafÃ©')
if (process.platform === 'win32') {
  try { require('child_process').execSync('chcp 65001', { stdio: 'ignore' }) } catch (e) {}
}

const robots = {
  input: require('./robots/input.js'),
  text: require('./robots/text.js'),
  state: require('./robots/state.js'),
  image: require('./robots/image.js'),
  validator: require('./robots/validator.js'),
  video: require('./robots/video.js'),
  youtube: require('./robots/youtube.js')
}

async function start() {
  robots.input()
  await robots.text()
  await robots.image()
  await robots.validator()
  await robots.video()
  try {
    await robots.youtube()
  } catch (err) {
    console.log('\n> [AVISO] Vídeo gerado com sucesso em content\\output.mp4, mas a publicação no YouTube não concluiu:')
    console.log('>         ' + (err && err.message ? err.message : err))
    console.log('>         Feche outras janelas do CONECTAR_YOUTUBE/publicação e publique pela interface do app.')
  }
}

start().catch((err) => {
  console.error('\n> [ERRO] Falha na geração do vídeo:', err && err.message ? err.message : err)
  process.exit(1)
})
