#!/usr/bin/env node
/**
 * Publicador Oficial da Temporada 3 de "A Vingança de Helena"
 * Canal: Drama Shorts Play (UC4NEMJKp0sqfgeRlpAuercg)
 * Playlist: PLbBXXUX3xR-w (Temporada 3 - A Fuga e o Cartel / Segredos em Paris)
 */

const fs = require('fs');
const path = require('path');
const { google } = require('googleapis');

const ROOT = path.resolve(__dirname, '..');
const CRED_PATH = path.join(ROOT, 'credentials', 'channels', 'constelacao-sistemica-terapia', 'google-youtube-constelacao-sistemica-terapia.json');
const TOKEN_PATH = path.join(ROOT, 'credentials', 'youtube-tokens-drama-shorts-play.json');
const VIDEO_DIR = path.join(ROOT, 'saida', 'temporada_03_animada');
const PLAYLIST_ID = 'PLbBXXUX3xR-w';

const METADADOS_EPS = {
  1: {
    titulo: 'A Vingança de Helena | Temporada 3 - Episódio 01 #Shorts',
    desc_extra: 'Helena cruza o oceano em seu jato particular grávida para encontrar sua irmã gêmea em Paris.',
    prox: 'Episódio 02: O Encontro das Gêmeas'
  },
  2: {
    titulo: 'A Vingança de Helena | Temporada 3 - Episódio 02 #Shorts',
    desc_extra: 'Helena e Camille ficam cara a cara na sacada em Paris e descobrem que estão sendo vigiadas.',
    prox: 'Episódio 03: A Conexão Francesa'
  },
  3: {
    titulo: 'A Vingança de Helena | Temporada 3 - Episódio 03 #Shorts',
    desc_extra: 'O magnata Henrique ordena o bloqueio total das contas das herdeiras na Europa.',
    prox: 'Episódio 04: O Pacto de Sangue'
  },
  4: {
    titulo: 'A Vingança de Helena | Temporada 3 - Episódio 04 #Shorts',
    desc_extra: 'As irmãs gêmeas criam um plano usando a semelhança idêntica para enganar os espiões.',
    prox: 'Episódio 05: A Infiltração'
  },
  5: {
    titulo: 'A Vingança de Helena | Temporada 3 - Episódio 05 #Shorts',
    desc_extra: 'Helena se infiltra na diretoria disfarçada de Camille e recupera os servidores centrais.',
    prox: 'Episódio 06: O Contra-Golpe em Paris'
  },
  6: {
    titulo: 'A Vingança de Helena | Temporada 3 - Episódio 06 #Shorts',
    desc_extra: 'Henrique tenta encurralar as herdeiras, mas a Interpol invade o palacete francês.',
    prox: 'Episódio 07: A Confissão do Magnata'
  },
  7: {
    titulo: 'A Vingança de Helena | Temporada 3 - Episódio 07 #Shorts',
    desc_extra: 'O magnata confessa que Gabriel era apenas um fantoche e revela o líder oculto em Tóquio.',
    prox: 'Episódio 08: O Retorno da Rainha'
  },
  8: {
    titulo: 'A Vingança de Helena | Temporada 3 - Episódio 08 #Shorts',
    desc_extra: 'Com as contas europeias desbloqueadas, o império do Fundador está protegido e o bebê segue saudável.',
    prox: 'Episódio 09: A Aliança das Gêmeas'
  },
  9: {
    titulo: 'A Vingança de Helena | Temporada 3 - Episódio 09 #Shorts',
    desc_extra: 'As gêmeas assumem o comando conjunto do império e recebem um ultimato do cartel japonês.',
    prox: 'Episódio 10: Rumo a Tóquio'
  },
  10: {
    titulo: 'A Vingança de Helena | Temporada 3 - Episódio 10 #Shorts',
    desc_extra: 'Final da Temporada 3: Helena e Camille embarcam no jato executivo rumo ao Japão!',
    prox: 'Temporada 4: Segredos em Paris / Guerra em Tóquio'
  }
};

const TAGS = [
  'a vingança de helena',
  'a vingança de helena temporada 3',
  'segredos em paris',
  'a fuga e o cartel',
  'drama shorts play',
  'novela shorts',
  'mininovela',
  'shorts',
  'youtube shorts',
  'novela brasileira',
  'reviravolta',
  'paris',
  'gêmeas',
  'vingança'
];

async function main() {
  console.log('🚀 Iniciando envio da Temporada 3 para o YouTube (Playlist: ' + PLAYLIST_ID + ')...');

  const creds = JSON.parse(fs.readFileSync(CRED_PATH, 'utf-8'));
  const tokens = JSON.parse(fs.readFileSync(TOKEN_PATH, 'utf-8'));
  const { client_id, client_secret, redirect_uris } = creds.installed || creds.web;
  const oauth2 = new google.auth.OAuth2(client_id, client_secret, redirect_uris[0]);
  oauth2.setCredentials(tokens);
  const yt = google.youtube({ version: 'v3', auth: oauth2 });

async function uploadEpisodio(yt, ep) {
  const epStr = String(ep).padStart(2, '0');
  const fileName = `novela_t03_ep${epStr}.mp4`;
  const filePath = path.join(VIDEO_DIR, fileName);

  if (!fs.existsSync(filePath)) {
    console.error(`❌ Arquivo não encontrado: ${filePath}`);
    return false;
  }

  const meta = METADADOS_EPS[ep];
  const tituloFinal = `${meta.titulo}`;
  const nextMsg = ep === 10 ? `🔥 Continua na Temporada 4! Inscreva-se para não perder!` : `👉 Próximo: ${meta.prox} (Assista em ordem na playlist!)`;
  const descricao = `A Vingança de Helena — Temporada 3: Segredos em Paris (Episódio ${epStr}/10).\n\n${meta.desc_extra}\n\n${nextMsg}\n\n📺 Playlist da Temporada 3: https://www.youtube.com/playlist?list=${PLAYLIST_ID}\n\n💬 O que você achou dessa reviravolta? Comente abaixo!\n\n#Shorts #Novela #Drama #Vingança #Paris #DramaShortsPlay`;

  console.log(`\n-----------------------------------------------------------`);
  console.log(`📤 Enviando EP ${epStr}/10: ${tituloFinal}`);
  console.log(`-----------------------------------------------------------`);

  const uploadRes = await yt.videos.insert({
    part: ['snippet', 'status', 'recordingDetails'],
    requestBody: {
      snippet: {
        title: tituloFinal,
        description: descricao,
        tags: TAGS,
        categoryId: '24', // Entretenimento
        defaultLanguage: 'pt',
        defaultAudioLanguage: 'pt-BR',
      },
      status: {
        privacyStatus: 'public',
        selfDeclaredMadeForKids: false,
        containsSyntheticMedia: true,
      },
      recordingDetails: {
        locationDescription: 'Brasil',
      }
    },
    media: {
      body: fs.createReadStream(filePath),
    },
  });

  const videoId = uploadRes.data.id;
  console.log(`✅ Upload concluído: https://youtube.com/shorts/${videoId}`);

  console.log(`📋 Adicionando à Playlist da Temporada 3...`);
  await yt.playlistItems.insert({
    part: ['snippet'],
    requestBody: {
      snippet: {
        playlistId: PLAYLIST_ID,
        resourceId: {
          kind: 'youtube#video',
          videoId: videoId,
        },
      },
    },
  });

  console.log(`🎉 EP ${epStr} adicionado com sucesso na Playlist!`);
  return true;
}

async function main() {
  console.log('🚀 Iniciando envio da Temporada 3 para o YouTube (Playlist: ' + PLAYLIST_ID + ')...');

  const creds = JSON.parse(fs.readFileSync(CRED_PATH, 'utf-8'));
  const tokens = JSON.parse(fs.readFileSync(TOKEN_PATH, 'utf-8'));
  const { client_id, client_secret, redirect_uris } = creds.installed || creds.web;
  const oauth2 = new google.auth.OAuth2(client_id, client_secret, redirect_uris[0]);
  oauth2.setCredentials(tokens);
  const yt = google.youtube({ version: 'v3', auth: oauth2 });

  // Checar quais já estão na playlist para não duplicar
  const itensPlaylist = await yt.playlistItems.list({
    part: ['snippet'],
    playlistId: PLAYLIST_ID,
    maxResults: 50
  });

  const titulosExistentes = (itensPlaylist.data.items || []).map(item => item.snippet.title);
  console.log(`📋 Vídeos já existentes na playlist: ${titulosExistentes.length}`);

  for (let ep = 1; ep <= 10; ep++) {
    const epStr = String(ep).padStart(2, '0');
    const meta = METADADOS_EPS[ep];

    const jaSubiu = titulosExistentes.some(t => t.includes(`Episódio ${epStr}`) || t.includes(`Episodio ${epStr}`));
    if (jaSubiu) {
      console.log(`⏩ EP ${epStr} já está na playlist, pulando para o próximo...`);
      continue;
    }

    try {
      await uploadEpisodio(yt, ep);
      // Pequena pausa entre uploads
      await new Promise(r => setTimeout(r, 4000));
    } catch (err) {
      if (err.message && err.message.includes('exceeded the number of videos')) {
        console.error(`\n⚠️ LIMITE DIÁRIO DE UPLOADS DO YOUTUBE ATIVO NO CANAL:`);
        console.error(`O YouTube limita canais a um número máximo de uploads a cada 24 horas.`);
        console.error(`Erro retornado: "${err.message}"`);
        process.exit(2);
      } else {
        throw err;
      }
    }
  }

  console.log('\n🌟 TODOS OS 10 EPISÓDIOS DA TEMPORADA 3 FORAM PUBLICADOS COM SUCESSO!');
}

main().catch(err => {
  console.error('❌ ERRO:', err.message || err);
  process.exit(1);
});
