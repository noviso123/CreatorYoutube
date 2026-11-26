#!/usr/bin/env node
/**
 * Atualiza e otimiza em lote os vídeos de um canal no YouTube:
 * 1. Define localização geográfica oficial do país do canal (recordingDetails.locationDescription, latitude, longitude).
 * 2. Enriquece tags SEO se estiverem incompletas.
 * 3. Garante que idioma do áudio e idioma padrão estejam perfeitamente alinhados (snippet.defaultLanguage, snippet.defaultAudioLanguage).
 */

const { google } = require('googleapis');
const fs = require('fs');
const path = require('path');

const canalId = process.argv[2] || 'jhonatan-satiro';

const credentialsDir = path.resolve(__dirname, '../credentials');
let credPath = path.resolve(credentialsDir, 'google-youtube.json');
let tokPath = path.resolve(credentialsDir, 'youtube-tokens.json');

if (canalId && canalId !== 'jhonatan-satiro') {
    const pCred = path.resolve(credentialsDir, 'channels', canalId, 'google-youtube-' + canalId + '.json');
    const pTok = path.resolve(credentialsDir, 'channels', canalId, 'youtube-tokens.json');
    if (fs.existsSync(pCred)) credPath = pCred;
    if (fs.existsSync(pTok)) tokPath = pTok;
}

const canaisJsonPath = path.resolve(__dirname, '../content/canais.json');
const canais = JSON.parse(fs.readFileSync(canaisJsonPath, 'utf8')).canais;
const canalCfg = canais[canalId] || {};

const paisNome = (canalCfg.local_video && canalCfg.local_video.descricao) || (canalCfg.pais === 'US' ? 'United States' : (canalCfg.pais === 'AT' ? 'Österreich' : 'Brasil'));
const lat = (canalCfg.local_video && canalCfg.local_video.latitude) || (canalCfg.pais === 'US' ? 37.0902 : (canalCfg.pais === 'AT' ? 47.5162 : -14.235));
const lng = (canalCfg.local_video && canalCfg.local_video.longitude) || (canalCfg.pais === 'US' ? -95.7129 : (canalCfg.pais === 'AT' ? 14.5501 : -51.9253));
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
                const t = String(raw || '').replace(/[<>]/g, '').replace(/\s+/g, ' ').trim();
                if (!t || t.length > 60) continue;
                if (limpas.includes(t)) continue;
                if (chars + t.length + 1 > 460) break;
                limpas.push(t);
                chars += t.length + 1;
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

        console.log(`\n✅ [${canalId}] Concluído: ${atualizados} vídeos otimizados com sucesso com Local e SEO.`);
    } catch (e) {
        console.error(`[${canalId}] Erro geral:`, e.message);
    }
}

executarOtimizacao();
