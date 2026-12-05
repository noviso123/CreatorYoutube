const { google } = require('googleapis');
const fs = require('fs');
const path = require('path');

const channel = process.argv[2] || 'jhonatan-satiro';
const credentialsDir = path.resolve(__dirname, '../credentials');
let credPath = path.resolve(credentialsDir, 'google-youtube.json');
let tokPath = path.resolve(credentialsDir, 'youtube-tokens.json');

// BUG CORRIGIDO (frente C, 05/12/2026): para outro canal sem token próprio, o
// código caía silenciosamente no token padrão (youtube-tokens.json, do canal
// principal) e reportava "disponível" para o canal errado. Agora o token é
// resolvido na ordem: channels/<canal>/youtube-tokens.json -> tokens_path
// declarado em content/canais.json -> ERRO explícito (sem fallback).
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

if (channel && channel !== 'jhonatan-satiro') {
    const pCred = path.resolve(credentialsDir, 'channels', channel, 'google-youtube-' + channel + '.json');
    if (fs.existsSync(pCred)) credPath = pCred;
    const pTok = resolverTokenCanal(channel);
    if (!pTok) {
        console.log(JSON.stringify({ disponivel: false, motivo: 'token_ausente', mensagem: `Sem token OAuth para o canal ${channel}: conecte-o antes de checar a cota.` }));
        process.exit(0);
    }
    tokPath = pTok;
}

if (!fs.existsSync(credPath) || !fs.existsSync(tokPath)) {
    console.log(JSON.stringify({ disponivel: false, motivo: 'Credenciais ou tokens ausentes' }));
    process.exit(0);
}

try {
    const creds = JSON.parse(fs.readFileSync(credPath, 'utf8'));
    const tokens = JSON.parse(fs.readFileSync(tokPath, 'utf8'));
    const cfg = creds.installed || creds.web;
    const oauth2Client = new google.auth.OAuth2(cfg.client_id, cfg.client_secret, cfg.redirect_uris[0]);
    oauth2Client.setCredentials(tokens);

    const youtube = google.youtube({ version: 'v3', auth: oauth2Client });
    // Consulta de baixo custo (1 unidade de cota) para checar permissão e se a cota do projeto está ativa
    youtube.channels.list({ part: 'id,snippet', mine: true }, (err, res) => {
        if (err) {
            const msg = err.message || '';
            const isQuota = /quotaExceeded|dailyLimitExceeded|uploadLimitExceeded/i.test(msg);
            const isAuth = /invalid_grant|invalid_token|unauthorized|401/i.test(msg);
            console.log(JSON.stringify({
                disponivel: false,
                motivo: isQuota ? 'cota_excedida' : (isAuth ? 'auth_expirada' : 'erro_api'),
                mensagem: msg
            }));
        } else {
            const ch = (res.data.items && res.data.items[0]) ? res.data.items[0] : null;
            console.log(JSON.stringify({
                disponivel: true,
                channelId: ch ? ch.id : '',
                title: ch ? ch.snippet.title : ''
            }));
        }
    });
} catch(e) {
    console.log(JSON.stringify({ disponivel: false, motivo: 'erro_execucao', mensagem: e.message }));
}
