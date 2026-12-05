#!/usr/bin/env node
/**
 * Atualiza e otimiza em lote os vídeos de um canal no YouTube:
 * 1. Enriquece tags SEO se estiverem incompletas (máx. 30 caracteres por tag, 500 no total).
 * 2. Garante que idioma do áudio e idioma padrão estejam perfeitamente alinhados (snippet.defaultLanguage, snippet.defaultAudioLanguage).
 *
 * NOTA: a localização geográfica (recordingDetails.locationDescription/lat/lng) NÃO
 * é enviada: a YouTube Data API v3 ignora recordingDetails no videos.update — o
 * cabeçalho antigo deste arquivo prometia isso por engano. Localização de vídeo só
 * pode ser definida no YouTube Studio.
 */

const { google } = require('googleapis');
const fs = require('fs');
const path = require('path');

const canalId = process.argv[2] || 'jhonatan-satiro';

const credentialsDir = path.resolve(__dirname, '../credentials');
let credPath = path.resolve(credentialsDir, 'google-youtube.json');
let tokPath = path.resolve(credentialsDir, 'youtube-tokens.json');

// BUG CORRIGIDO (frente C, 05/12/2026): para outro canal sem token próprio, o
// código caía silenciosamente no token padrão do canal principal e otimizava os
// vídeos do canal errado. Agora o token é resolvido em channels/<canal>/ ou no
// tokens_path de content/canais.json, e a ausência é erro explícito.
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
        console.error(`[${canalId}] token_ausente: sem token OAuth para este canal; conecte-o antes de otimizar.`);
        process.exit(0);
    }
    tokPath = pTok;
}

const canaisJsonPath = path.resolve(__dirname, '../content/canais.json');
const canais = JSON.parse(fs.readFileSync(canaisJsonPath, 'utf8')).canais;
const canalCfg = canais[canalId] || {};

const langAudio = canalCfg.idioma || 'pt-BR';
const langCurto = langAudio.split('-')[0];

const tagsFixas = (canalCfg.seo_padrao_videos && canalCfg.seo_padrao_videos.tags_fixas_sempre) || [];
const tagsBase = (canalCfg.seo_padrao_videos && canalCfg.seo_padrao_videos.tags_base_shorts) || [];

async function executarOtimizacao() {
    try {
        const creds = JSON.parse(fs.readFileSync(credPath, 'utf8'));
        const tokens = JSON.parse(fs.readFileSync(tokPath, 'utf8'));
        const cfg = creds.installed || creds.web;
        const oauth2Client = new google.auth.OAuth2(cfg.client_id, cfg.client_secret, cfg.redirect_uris[0]);
        oauth2Client.setCredentials(tokens);

        const youtube = google.youtube({ version: 'v3', auth: oauth2Client });

        // 1. Listar vídeos do canal
        const searchRes = await youtube.search.list({
            part: 'id',
            forMine: true,
            type: 'video',
            maxResults: 50,
            order: 'date'
        });

        const vids = (searchRes.data.items || []).map(it => it.id.videoId);
        if (vids.length === 0) {
            console.log(`[${canalId}] Nenhum vídeo encontrado.`);
            return;
        }

        // 2. Obter dados completos dos vídeos (apenas snippet e status; recordingDetails.locationDescription é ignorado pela API)
        const vidsRes = await youtube.videos.list({
            part: 'snippet,status',
            id: vids.join(',')
        });

        const sanitizarTags = (lista) => {
            const limpas = [];
            let chars = 0;
            for (const raw of (lista || [])) {
                let t = String(raw || '').replace(/[<>]/g, '').replace(/\s+/g, ' ').trim();
                if (!t) continue;
                // YouTube descarta tags com mais de 30 caracteres: corta na última palavra completa.
                if (t.length > 30) {
                    t = t.slice(0, 30).replace(/\s+\S*$/, '').trim();
                    if (t.length < 4) continue;
                }
                if (limpas.includes(t)) continue;
                // Contagem igual à da API: vírgula entre tags + aspas em tags com espaço.
                const custo = t.length + (t.includes(' ') ? 2 : 0) + (limpas.length ? 1 : 0);
                if (chars + custo > 460) break;
                limpas.push(t);
                chars += custo;
                if (limpas.length >= 28) break;
            }
            return limpas;
        };

        let atualizados = 0;
        for (const item of (vidsRes.data.items || [])) {
            const vidId = item.id;
            const snip = item.snippet || {};

            let precisaAtualizar = false;

            // Verificar tags (com sanitização para nunca estourar 500 chars)
            const tagsOriginais = snip.tags || [];
            const tagsAtuais = sanitizarTags([...tagsOriginais, ...tagsFixas, ...tagsBase]);
            if (tagsAtuais.length > tagsOriginais.length) {
                precisaAtualizar = true;
            }

            // Verificar idioma
            if (!snip.defaultLanguage || !snip.defaultAudioLanguage) {
                precisaAtualizar = true;
            }

            if (precisaAtualizar) {
                try {
                    await youtube.videos.update({
                        part: 'snippet',
                        requestBody: {
                            id: vidId,
                            snippet: {
                                title: snip.title,
                                description: snip.description,
                                categoryId: snip.categoryId || '28',
                                tags: tagsAtuais,
                                defaultLanguage: snip.defaultLanguage || langCurto,
                                defaultAudioLanguage: snip.defaultAudioLanguage || langAudio
                            }
                        }
                    });
                    atualizados++;
                    console.log(`  [OK] ${vidId} atualizado: Tags=${tagsAtuais.length} | Lang=${langAudio}`);
                } catch (upErr) {
                    console.error(`  [ERRO] Falha ao atualizar ${vidId}:`, upErr.message);
                }
            }
        }

        console.log(`\n✅ [${canalId}] Concluído: ${atualizados} vídeos otimizados com sucesso (SEO e idioma).`);
    } catch (e) {
        console.error(`[${canalId}] Erro geral:`, e.message);
    }
}

executarOtimizacao();
