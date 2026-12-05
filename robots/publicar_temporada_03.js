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
// CORRIGIDO (frente C, 05/12/2026): a credencial apontava para o canal
// constelacao-sistemica-terapia, mas os uploads são do drama-shorts-play.
const CRED_PATH = path.join(ROOT, 'credentials', 'channels', 'drama-shorts-play', 'google-youtube-drama-shorts-play.json');
const TOKEN_PATH = path.join(ROOT, 'credentials', 'youtube-tokens-drama-shorts-play.json');
const VIDEO_DIR = path.join(ROOT, 'saida', 'temporada_03_animada');
const PLAYLIST_ID = 'PLbBXXUX3xR-w';
// Data-base do agendamento (env T03_DATA, formato YYYY-MM-DD). A data original
// 2026-11-26 já passou: se o publishAt calculado estiver no passado, o episódio
// sobe como privado sem agendamento (a API rejeita publishAt passado) e o
// agendamento deve ser feito no YouTube Studio.
const DATA_BASE = (process.env.T03_DATA || '2026-11-26').trim();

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

  let publicados = 0;
  const falhas = [];
  for (let ep = 1; ep <= 10; ep++) {
    const epStr = String(ep).padStart(2, '0');
    const fileName = `novela_t03_ep${epStr}.mp4`;
    const filePath = path.join(VIDEO_DIR, fileName);

    if (!fs.existsSync(filePath)) {
      console.error(`❌ Arquivo não encontrado: ${filePath}`);
      falhas.push({ episodio: ep, arquivo: fileName, erro: 'arquivo ausente' });
      continue;
    }

    // CORRIGIDO (frente C, 05/12/2026): uma falha abortava a temporada inteira
    // (o catch externo encerrava o processo). Agora cada episódio é isolado.
    try {
      const meta = METADADOS_EPS[ep];
      const tituloFinal = `${meta.titulo}`;
      const nextMsg = ep === 10 ? `🔥 Continua na Temporada 4! Inscreva-se para não perder!` : `👉 Próximo: ${meta.prox} (Assista em ordem na playlist!)`;
      const descricao = `A Vingança de Helena — Temporada 3: Segredos em Paris (Episódio ${epStr}/10).\n\n${meta.desc_extra}\n\n${nextMsg}\n\n📺 Playlist da Temporada 3: https://www.youtube.com/playlist?list=${PLAYLIST_ID}\n\n💬 O que você achou dessa reviravolta? Comente abaixo!\n\n#Shorts #Novela #Drama #Vingança #Paris #DramaShortsPlay`;

      console.log(`\n-----------------------------------------------------------`);
      console.log(`📤 Enviando EP ${epStr}/10: ${tituloFinal}`);
      console.log(`-----------------------------------------------------------`);

      const publishAtAlvo = `${DATA_BASE}T12:${String((ep - 1) * 2).padStart(2, '0')}:00-03:00`;
      // publishAt no passado é rejeitado pela API: sobe privado sem agendamento.
      const agendamentoValido = Date.parse(publishAtAlvo) > Date.now() + 60 * 1000;
      if (!agendamentoValido) {
        console.log(`> [t03] ⚠️ Data de agendamento ${publishAtAlvo} já passou — EP ${epStr} subirá como privado (agende no YouTube Studio).`);
      }
      const statusObj = {
        privacyStatus: 'private',
        ...(agendamentoValido ? { publishAt: publishAtAlvo } : {}),
        selfDeclaredMadeForKids: false,
        containsSyntheticMedia: true,
      };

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
          status: statusObj,
          // NOTA: recordingDetails.locationDescription é ignorado pela API v3;
          // mantido por compatibilidade, sem efeito. Localização só via Studio.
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
      publicados++;
    } catch (errEp) {
      const msgEp = String((errEp && errEp.message) || errEp || '');
      console.error(`❌ EP ${epStr} FALHOU: ${msgEp}`);
      falhas.push({ episodio: ep, arquivo: fileName, erro: msgEp });
      if (/quotaExceeded|dailyLimitExceeded|uploadLimitExceeded|exceeded the number of videos/i.test(msgEp)) {
        console.error('⏳ Cota/limite do YouTube atingido: interrompendo a temporada.');
        break;
      }
    }
  }

  console.log(`\n🌟 Temporada 3: ${publicados}/10 episódio(s) publicado(s).`);
  if (falhas.length) {
    console.log(`Falhas (${falhas.length}): ${falhas.map((f) => `EP ${String(f.episodio).padStart(2, '0')} (${String(f.erro).slice(0, 120)})`).join(' | ')}`);
    throw new Error(`${falhas.length} episódio(s) da Temporada 3 falharam na publicação.`);
  }
  console.log('\n🌟 TODOS OS 10 EPISÓDIOS DA TEMPORADA 3 FORAM PUBLICADOS COM SUCESSO!');
}

main().catch(err => {
  console.error('❌ ERRO:', err.message || err);
  process.exit(1);
});
