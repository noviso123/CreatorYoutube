const state = require('./state.js')
const { execFileSync } = require('child_process')
const path = require('path')
const PYTHON = require('./py.js')

const freeEnginePath = path.resolve(__dirname, 'free_engine.py')

async function robot() {
  console.log('> [video-robot] Starting (100% Free Mode: Pillow + Edge-TTS + OpenCV/FFmpeg)...')
  const content = state.load()

  await convertAllImages(content)
  await createAllSentenceImages(content)
  await createYouTubeThumbnail()
  await createAfterEffectsScript(content)
  await renderVideoHeadless()

  // Um único processo Python para todas as cenas (antes abria 1 processo por cena: 56 cargas do OpenCV)
  async function convertAllImages(content) {
    execFileSync(PYTHON, [freeEnginePath, 'convert_all_images'], { stdio: 'inherit' })
  }

  async function createAllSentenceImages(content) {
    execFileSync(PYTHON, [freeEnginePath, 'create_all_sentence_images'], { stdio: 'inherit' })
  }

  async function createYouTubeThumbnail() {
    execFileSync(PYTHON, [freeEnginePath, 'create_thumbnail'], { stdio: 'inherit' })
  }

  async function createAfterEffectsScript(content) {
    await state.saveScript(content)
  }

  async function renderVideoHeadless() {
    console.log('> [video-robot] Starting Free Headless Renderer (FFmpeg + Neural Voiceover + Templates/1 Assets)')
    execFileSync(PYTHON, [freeEnginePath, 'render_video'], { stdio: 'inherit' })
  }
}

module.exports = robot
