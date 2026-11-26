
const { google } = require('googleapis');
const fs = require('fs');
const path = require('path');

const canalId = process.argv[2];
const credentialsDir = path.resolve('credentials');
let credPath = path.resolve(credentialsDir, 'google-youtube.json');
let tokPath = path.resolve(credentialsDir, 'youtube-tokens.json');

if (canalId && canalId !== 'jhonatan-satiro') {
    const pCred = path.resolve(credentialsDir, 'channels', canalId, 'google-youtube-' + canalId + '.json');
    const pTok = path.resolve(credentialsDir, 'channels', canalId, 'youtube-tokens.json');
    if (fs.existsSync(pCred)) credPath = pCred;
    if (fs.existsSync(pTok)) tokPath = pTok;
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
