const fs = require('fs')
const path = require('path')
const ROOT_DIR = path.resolve(__dirname, '..')
const contentFilePath = path.join(ROOT_DIR, 'content.json')
const scriptFilePath = path.join(ROOT_DIR, 'content', 'after-effects-script.js')
const pointerFilePath = path.join(ROOT_DIR, 'content', 'current-topic-dir.txt')

function slugify(term, lang = 'pt') {
  const norm = String(term || 'sem-tema')
    .normalize('NFKD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '') || 'sem-tema'
  return `${norm.slice(0, 60)}_${lang}`
}

function getTopicDir(content) {
  if (process.env.VM_EXEC_DIR) {
    const dir = path.resolve(process.env.VM_EXEC_DIR)
    for (const sub of [dir, path.join(dir, 'materiais'), path.join(dir, 'unique_shots')]) {
      if (!fs.existsSync(sub)) fs.mkdirSync(sub, { recursive: true })
    }
    try {
      const parent = path.dirname(pointerFilePath)
      if (!fs.existsSync(parent)) fs.mkdirSync(parent, { recursive: true })
      fs.writeFileSync(pointerFilePath, dir, 'utf-8')
    } catch (e) {}
    return dir
  }
  const term = content?.searchTerm || ''
  let cleanSlug = String(term || 'video')
    .normalize('NFKD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '') || 'video'
  const langEnv = String(process.env.VIDEO_MAKER_LANG || '').trim()
  if (langEnv && !/^pt(-br)?$/i.test(langEnv)) {
    const langSlug = langEnv
      .normalize('NFKD')
      .replace(/[\u0300-\u036f]/g, '')
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '-')
      .replace(/^-+|-+$/g, '')
    if (langSlug && !cleanSlug.endsWith(`_${langSlug}`)) {
      cleanSlug = `${cleanSlug}_${langSlug}`
    }
  }
  const videosBase = process.env.VIDEO_MAKER_VIDEOS_DIR
    ? path.resolve(process.env.VIDEO_MAKER_VIDEOS_DIR)
    : path.join(ROOT_DIR, 'videos')
  const dir = path.join(videosBase, cleanSlug, 'video_longo')
  if (!fs.existsSync(dir)) {
    fs.mkdirSync(dir, { recursive: true })
  }
  const matDir = path.join(dir, 'materiais')
  if (!fs.existsSync(matDir)) {
    fs.mkdirSync(matDir, { recursive: true })
  }
  const shotsDir = path.join(dir, 'unique_shots')
  if (!fs.existsSync(shotsDir)) {
    fs.mkdirSync(shotsDir, { recursive: true })
  }
  try {
    const parent = path.dirname(pointerFilePath)
    if (!fs.existsSync(parent)) fs.mkdirSync(parent, { recursive: true })
    fs.writeFileSync(pointerFilePath, dir, 'utf-8')
  } catch (e) {}
  return dir
}

function ensureContentDir() {
  const dir = path.dirname(scriptFilePath)
  if (!fs.existsSync(dir)) {
    fs.mkdirSync(dir, { recursive: true })
  }
}

function save(content) {
  ensureContentDir()
  const contentString = JSON.stringify(content, null, 2)
  fs.writeFileSync(contentFilePath, contentString, 'utf-8')

  if (content && content.searchTerm) {
    const tdir = getTopicDir(content)
    const topicContentPath = path.join(tdir, 'content.json')
    fs.writeFileSync(topicContentPath, contentString, 'utf-8')
  }
  return true
}

function saveScript(content) {
  ensureContentDir()
  const contentString = JSON.stringify(content)
  const scriptString = `var content = ${contentString}`
  fs.writeFileSync(scriptFilePath, scriptString, 'utf-8')
  if (content && content.searchTerm) {
    const tdir = getTopicDir(content)
    fs.writeFileSync(path.join(tdir, 'after-effects-script.js'), scriptString, 'utf-8')
    const matDir = path.join(tdir, 'materiais')
    if (fs.existsSync(matDir)) {
      fs.writeFileSync(path.join(matDir, 'after-effects-script.js'), scriptString, 'utf-8')
    }
  }
  return true
}

function load() {
  if (!fs.existsSync(contentFilePath)) {
    throw new Error('content.json não encontrado. Gere um vídeo primeiro (gere o video pelo app).')
  }
  const fileBuffer = fs.readFileSync(contentFilePath, 'utf-8')
  const contentJson = JSON.parse(fileBuffer)
  return contentJson
}

module.exports = {
  save,
  saveScript,
  load,
  getTopicDir,
  slugify
}
