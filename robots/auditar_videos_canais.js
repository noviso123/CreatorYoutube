
const { google } = require('googleapis');
const fs = require('fs');
const path = require('path');

const canalId = process.argv[2];
const credentialsDir = path.resolve(__dirname, '../credentials');
let credPath = path.resolve(credentialsDir, 'google-youtube.json');
let tokPath = path.resolve(credentialsDir, 'youtube-tokens.json');

// BUG CORRIGIDO (frente C, 05/12/2026): (1) 'credentials' era resolvido a partir
// do diretório de execução (CWD), não do projeto — rodar de outra pasta quebrava
// o script; (2) para outro canal sem token próprio, caía silenciosamente no token
// padrão do canal principal e auditava o canal errado. Agora o token é resolvido
// em channels/<canal>/youtube-tokens.json ou no tokens_path de content/canais.json,
// e a ausência é erro explícito.
function resolverTokenCanal(canal) {
    const pChan = path.resolve(credentialsDir, 'channels', canal, 'youtube-tokens.json');
    if (fs.existsSync(pChan)) return pChan;
    try {
        const cj = JSON.parse(fs.readFileSync(path.resolve(__dirname, '../content/canais.json'), 'utf8'));
        const bruto = cj.canais || {};
        const ch = Array.isArray(bruto) ? bruto.find((c) => c && c.id === canal) : bruto[canal];
        if (ch && ch.tokens_path) {
            const p = path.isAbsolute(ch.tokens_path) ? ch.tokens_path : path.resolve(__dirname, '..', ch.tokens_path);
            if (fs.existsSync(p)) return p;
        }
    } catch (_) {}
    return null;
}

if (canalId && canalId !== 'jhonatan-satiro') {
    const pCred = path.resolve(credentialsDir, 'channels', canalId, 'google-youtube-' + canalId + '.json');
    if (fs.existsSync(pCred)) credPath = pCred;
    const pTok = resolverTokenCanal(canalId);
    if (!pTok) {
        console.log(JSON.stringify({ canalId, erro: `token_ausente: sem token OAuth para o canal ${canalId}; conecte-o antes de auditar.` }));
        process.exit(0);
    }
    tokPath = pTok;
}

try {
    const creds = JSON.parse(fs.readFileSync(credPath, 'utf8'));
    const tokens = JSON.parse(fs.readFileSync(tokPath, 'utf8'));
    const cfg = creds.installed || creds.web;
    const oauth2Client = new google.auth.OAuth2(cfg.client_id, cfg.client_secret, cfg.redirect_uris[0]);
    oauth2Client.setCredentials(tokens);

    const youtube = google.youtube({ version: 'v3', auth: oauth2Client });
    
    // Buscar vídeos do canal (ultimos 50 enviados)
    youtube.search.list({
        part: 'id,snippet',
        forMine: true,
        type: 'video',
        maxResults: 50,
        order: 'date'
    }, async (err, res) => {
        if (err) {
            console.log(JSON.stringify({ canalId, erro: err.message }));
            return;
        }
        const vids = (res.data.items || []).map(it => it.id.videoId);
        if (vids.length === 0) {
            console.log(JSON.stringify({ canalId, total: 0, items: [] }));
            return;
        }

        youtube.videos.list({
            part: 'snippet,recordingDetails,status',
            id: vids.join(',')
        }, (err2, res2) => {
            if (err2) {
                console.log(JSON.stringify({ canalId, erro: err2.message }));
                return;
            }
            const detalhes = (res2.data.items || []).map(v => ({
                id: v.id,
                title: v.snippet.title,
                tagsCount: (v.snippet.tags || []).length,
                tags: v.snippet.tags || [],
                description: v.snippet.description || '',
                thumbsKeys: Object.keys(v.snippet.thumbnails || {}),
                privacyStatus: v.status.privacyStatus,
                publishAt: v.status.publishAt,
                location: v.recordingDetails ? v.recordingDetails.locationDescription : null
            }));
            console.log(JSON.stringify({ canalId, total: detalhes.length, items: detalhes }));
        });
    });
} catch(e) {
    console.log(JSON.stringify({ canalId, erro: e.message }));
}
