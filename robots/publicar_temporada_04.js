#!/usr/bin/env node
/**
 * Publicador Oficial da Temporada 4 (GRANDE FINAL) de "A Vingança de Helena"
 * Canal: Drama Shorts Play (UC4NEMJKp0sqfgeRlpAuercg)
 */

const fs = require('fs');
const path = require('path');
const { google } = require('googleapis');

const ROOT = path.resolve(__dirname, '..');
const CRED_PATH = path.join(ROOT, 'credentials', 'channels', 'drama-shorts-play', 'google-youtube-drama-shorts-play.json');
const TOKEN_PATH = path.join(ROOT, 'credentials', 'youtube-tokens-drama-shorts-play.json');
const VIDEO_DIR = path.join(ROOT, 'saida', 'temporada_04_final');

const METADADOS_EPS = {
  1: { titulo: 'A Vingança de Helena | Temporada 4 (FINAL) - Episódio 01 #Shorts', desc_extra: 'Helena e Camille pousam em Tóquio e descobrem o rosto de Kenji, o líder oculto do cartel.', prox: 'Episódio 02: O Trem-Bala' },
  2: { titulo: 'A Vingança de Helena | Temporada 4 (FINAL) - Episódio 02 #Shorts', desc_extra: 'A 300 km/h no trem-bala Shinkansen, elas conseguem a senha mestra para congelar o cartel.', prox: 'Episódio 03: A Armadilha na Estação' },
  3: { titulo: 'A Vingança de Helena | Temporada 4 (FINAL) - Episódio 03 #Shorts', desc_extra: 'Cercadas na estação de Tóquio, as gêmeas usam a troca de identidade para enganar Kenji.', prox: 'Episódio 04: A Troca de Identidade' },
  4: { titulo: 'A Vingança de Helena | Temporada 4 (FINAL) - Episódio 04 #Shorts', desc_extra: 'Enquanto Helena confronta Kenji no bunker, Camille bloqueia todos os bilhões no Banco Central.', prox: 'Episódio 05: O Confronto no Bunker' },
  5: { titulo: 'A Vingança de Helena | Temporada 4 (FINAL) - Episódio 05 #Shorts', desc_extra: 'Helena transmite tudo ao vivo por satélite e a polícia de Tóquio cerca o prédio.', prox: 'Episódio 06: A Queda do Cartel' },
  6: { titulo: 'A Vingança de Helena | Temporada 4 (FINAL) - Episódio 06 #Shorts', desc_extra: 'O bunker é invadido e um dossiê secreto no cofre revela quem planejou tudo desde a 1ª temporada.', prox: 'Episódio 07: O Segredo do Fundador' },
  7: { titulo: 'A Vingança de Helena | Temporada 4 (FINAL) - Episódio 07 #Shorts', desc_extra: 'A verdade vem à tona: Beatriz era a informante infiltrada de Kenji há dez anos!', prox: 'Episódio 08: O Julgamento Final' },
  8: { titulo: 'A Vingança de Helena | Temporada 4 (FINAL) - Episódio 08 #Shorts', desc_extra: 'De volta ao Brasil, o império é unificado e Beatriz é presa e escoltada pela justiça.', prox: 'Episódio 09: O Nascimento do Herdeiro' },
  9: { titulo: 'A Vingança de Helena | Temporada 4 (FINAL) - Episódio 09 #Shorts', desc_extra: 'O filho de Helena nasce forte e saudável, selando a paz da família.', prox: 'Episódio 10: GRANDE FINAL — O Legado Eterno' },
  10: { titulo: 'A Vingança de Helena | Temporada 4 - GRANDE FINAL (Episódio 10) #Shorts', desc_extra: 'Um ano depois, Helena e Camille celebram o império unificado e encerram a saga!', prox: 'FIM DA SÉRIE • Inscreva-se para novas novelas!' },
};

const TAGS = [
  'a vingança de helena', 'a vingança de helena temporada 4', 'guerra em toquio',
  'grande final', 'drama shorts play', 'novela shorts', 'mininovela',
  'shorts', 'youtube shorts', 'novela brasileira', 'reviravolta', 'toquio', 'gemeas', 'vingança'
];

async function main() {
  console.log('🚀 Iniciando publicação da Temporada 4 (FINAL) no canal Drama Shorts Play...');
  const creds = JSON.parse(fs.readFileSync(CRED_PATH, 'utf-8'));
  const tokens = JSON.parse(fs.readFileSync(TOKEN_PATH, 'utf-8'));
  const { client_id, client_secret, redirect_uris } = creds.installed || creds.web;
  const oauth2 = new google.auth.OAuth2(client_id, client_secret, redirect_uris[0]);
  oauth2.setCredentials(tokens);
  const yt = google.youtube({ version: 'v3', auth: oauth2 });

  // Cria a Playlist oficial da Temporada 4 (FINAL) — ou reutiliza a existente.
  // CORRIGIDO (frente C, 05/12/2026): a playlist era criada em TODA execução; um
  // segundo run duplicava a playlist e os episódios iam para a cópia nova.
  const TITULO_PLAYLIST_T04 = 'A Vingança de Helena | Temporada 4 (GRANDE FINAL) - Guerra em Tóquio';
  let playlistId = '';
  try {
    const plsRes = await yt.playlists.list({ part: ['snippet'], mine: true, maxResults: 50 });
    const existente = (plsRes.data.items || []).find(
      (p) => (p.snippet && p.snippet.title || '').trim().toLowerCase() === TITULO_PLAYLIST_T04.toLowerCase()
    );
    if (existente) {
      playlistId = existente.id;
      console.log(`♻️ Reutilizando playlist existente: https://www.youtube.com/playlist?list=${playlistId}`);
    }
  } catch (errPl) {
    console.warn(`Aviso ao listar playlists existentes: ${errPl.message}`);
  }
  if (!playlistId) {
    console.log('📋 Criando Playlist oficial da Temporada 4 (FINAL)...');
    const plRes = await yt.playlists.insert({
      part: ['snippet', 'status'],
      requestBody: {
        snippet: {
          title: TITULO_PLAYLIST_T04,
          description: 'Assista em ordem aos 10 episódios finais de A Vingança de Helena! O desfecho épico em Tóquio com Helena, Camille, Clara e os gêmeos.',
          defaultLanguage: 'pt',
        },
        status: { privacyStatus: 'public' }
      }
    });
    playlistId = plRes.data.id;
    console.log(`✅ Playlist criada: https://www.youtube.com/playlist?list=${playlistId}`);
  }

  let publicados = 0;
  const falhas = [];
  for (let ep = 1; ep <= 10; ep++) {
    const epStr = String(ep).padStart(2, '0');
    const filePath = path.join(VIDEO_DIR, `novela_t04_ep${epStr}.mp4`);
    if (!fs.existsSync(filePath)) {
      console.error(`❌ Arquivo não encontrado: ${filePath}`);
      falhas.push({ episodio: ep, erro: 'arquivo ausente' });
      continue;
    }
    // CORRIGIDO (frente C, 05/12/2026): uma falha abortava a temporada inteira.
    // Agora cada episódio é isolado; o resumo final lista as falhas.
    try {
      const meta = METADADOS_EPS[ep];
      const nextMsg = ep === 10 ? `🔥 Grande Final! Deixe seu like e inscreva-se para a próxima novela!` : `👉 Próximo: ${meta.prox}`;
      const descricao = `A Vingança de Helena — Temporada 4 (FINAL): Guerra em Tóquio (Episódio ${epStr}/10).\n\n${meta.desc_extra}\n\n${nextMsg}\n\n💬 O que você achou? Comente abaixo!\n\n#Shorts #Novela #Drama #Vingança #Toquio #DramaShortsPlay`;

      console.log(`\n📤 Enviando T04 EP ${epStr}/10: ${meta.titulo}`);
      const uploadRes = await yt.videos.insert({
        part: ['snippet', 'status', 'recordingDetails'],
        requestBody: {
          snippet: {
            title: meta.titulo,
            description: descricao,
            tags: TAGS,
            categoryId: '24',
            defaultLanguage: 'pt',
            defaultAudioLanguage: 'pt-BR',
          },
          status: {
            privacyStatus: 'public',
            selfDeclaredMadeForKids: false,
            containsSyntheticMedia: true,
          },
          // NOTA: recordingDetails.locationDescription é ignorado pela API v3;
          // mantido por compatibilidade, sem efeito. Localização só via Studio.
          recordingDetails: { locationDescription: 'Brasil' }
        },
        media: { body: fs.createReadStream(filePath) },
      });
      const videoId = uploadRes.data.id;
      console.log(`✅ Publicado: https://youtube.com/shorts/${videoId}`);
      await yt.playlistItems.insert({
        part: ['snippet'],
        requestBody: {
          snippet: {
            playlistId: playlistId,
            resourceId: { kind: 'youtube#video', videoId }
          }
        }
      });
      console.log(`📋 Adicionado à Playlist (EP ${epStr}/10)!`);
      publicados++;
    } catch (errEp) {
      const msgEp = String((errEp && errEp.message) || errEp || '');
      console.error(`❌ T04 EP ${epStr} FALHOU: ${msgEp}`);
      falhas.push({ episodio: ep, erro: msgEp });
      if (/quotaExceeded|dailyLimitExceeded|uploadLimitExceeded|exceeded the number of videos/i.test(msgEp)) {
        console.error('⏳ Cota/limite do YouTube atingido: interrompendo a temporada.');
        break;
      }
    }
  }
  console.log(`\n🌟 Temporada 4: ${publicados}/10 episódio(s) publicado(s).`);
  if (falhas.length) {
    console.log(`Falhas (${falhas.length}): ${falhas.map((f) => `EP ${String(f.episodio).padStart(2, '0')} (${String(f.erro).slice(0, 120)})`).join(' | ')}`);
    throw new Error(`${falhas.length} episódio(s) da Temporada 4 falharam na publicação.`);
  }
  console.log('\n🌟 TODOS OS 10 EPISÓDIOS DA TEMPORADA 4 FINAL FORAM PUBLICADOS!');
}

main().catch(err => {
  console.error('❌ ERRO:', err.message || err);
  process.exit(1);
});
