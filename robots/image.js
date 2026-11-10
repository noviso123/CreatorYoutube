const { execFileSync } = require('child_process')
const path = require('path')
const PYTHON = require('./py.js')

const freeEnginePath = path.resolve(__dirname, 'free_engine.py')

async function robot() {
  console.log('> [image-robot] Starting (100% Free Mode: DuckDuckGo Images + Wikimedia Commons)...')
  execFileSync(PYTHON, [freeEnginePath, 'search_and_download_images'], { stdio: 'inherit' })
}

module.exports = robot
