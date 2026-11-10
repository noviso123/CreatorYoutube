const { execFileSync } = require('child_process')
const path = require('path')
const PYTHON = require('./py.js')

const freeEnginePath = path.resolve(__dirname, 'free_engine.py')

async function robot() {
  console.log('> [validator-robot] Validando rigorosamente todo o material levantado antes de produzir o vídeo...')
  execFileSync(PYTHON, [freeEnginePath, 'validate_material'], { stdio: 'inherit' })
}

module.exports = robot
