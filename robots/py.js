// Python certo para os robôs: no Windows pode haver mais de um Python instalado e só o 3.12 tem as
// bibliotecas do projeto (edge-tts, opencv, pillow...). Ordem: VIDEO_MAKER_PYTHON -> Python312 -> "python".
const fs = require('fs')
const path = require('path')

function acharPython() {
  const env = process.env.VIDEO_MAKER_PYTHON
  if (env && fs.existsSync(env)) return env.replace(/pythonw\.exe$/i, 'python.exe')
  if (process.platform === 'win32' && process.env.LOCALAPPDATA) {
    const p312 = path.join(process.env.LOCALAPPDATA, 'Programs', 'Python', 'Python312', 'python.exe')
    if (fs.existsSync(p312)) return p312
  }
  return 'python'
}

module.exports = acharPython()
