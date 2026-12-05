#!/usr/bin/env node
/**
 * Publicador oficial de Micro-Novelas 2D para o canal drama-shorts-play.
 * Uso:
 *   node robots/publicar_novela.js --dir "<pasta>" --novela "<nome>" --temporada 1 [--data YYYY-MM-DD]
 */
const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "..");
const { google } = require(path.join(ROOT, "node_modules", "googleapis"));
const CANAIS_PATH = path.join(ROOT, "content", "canais.json");

function parseArgs(argv) {
  const args = {};
  for (let i = 2; i < argv.length; i++) {
    const key = argv[i];
    if (key.startsWith("--") && i + 1 < argv.length) {
      args[key.slice(2)] = argv[++i];
    }
  }
  return args;
}

async function main() {
  const args = parseArgs(process.argv);
  const dirPath = args.dir ? path.resolve(args.dir) : "";
  const novelaNome = args.novela || "Novela Original";
  const tempNum = parseInt(args.temporada || "1", 10) || 1;
  const dataAgenda = (args.data || "").trim();
  const rawHora = args["hora-inicio"] !== undefined ? parseInt(args["hora-inicio"], 10) : 12;
  const horaInicio = Number.isNaN(rawHora) ? 12 : Math.max(0, Math.min(23, rawHora));
  const rawInt = args.intervalo !== undefined ? parseInt(args.intervalo, 10) : 0;
  const intervalo = Number.isNaN(rawInt) ? 0 : Math.max(0, Math.min(12, rawInt));

  if (!dirPath || !fs.existsSync(dirPath)) {
    throw new Error(`Pasta de episódios inválida ou inexistente: ${dirPath}`);
  }
  if (dataAgenda && !/^\d{4}-\d{2}-\d{2}$/.test(dataAgenda)) {
    throw new Error(`Formato de data inválido (use YYYY-MM-DD): ${dataAgenda}`);
  }

  const arquivos = fs
    .readdirSync(dirPath)
    .filter((f) => f.toLowerCase().endsWith(".mp4"))
    .sort();

  if (arquivos.length === 0) {
    throw new Error(`Nenhum arquivo .mp4 encontrado em: ${dirPath}`);
  }

  const canaisData = JSON.parse(fs.readFileSync(CANAIS_PATH, "utf-8"));
  const canal = canaisData.canais["drama-shorts-play"];
  if (!canal) {
    throw new Error("Canal 'drama-shorts-play' não encontrado em content/canais.json");
  }

  const credRel = canal.credentials_path || "credentials/google-youtube.json";
  const tokRel = canal.tokens_path;
  const credPath = path.isAbsolute(credRel) ? credRel : path.join(ROOT, credRel);
  const tokenPath = path.isAbsolute(tokRel) ? tokRel : path.join(ROOT, tokRel);

  const creds = JSON.parse(fs.readFileSync(credPath, "utf-8"));
  const { client_id, client_secret, redirect_uris } = creds.installed || creds.web;
  const oauth2Client = new google.auth.OAuth2(client_id, client_secret, redirect_uris[0]);
  oauth2Client.setCredentials(JSON.parse(fs.readFileSync(tokenPath, "utf-8")));

  const youtube = google.youtube({ version: "v3", auth: oauth2Client });

  const tagsBase = Array.isArray(canal.seo_padrao_videos?.tags_fixas_sempre)
    ? canal.seo_padrao_videos.tags_fixas_sempre
    : ["drama shorts play", "novela shorts", "mininovela", "drama"];
  const tags = Array.from(
    new Set([
      ...tagsBase,
      novelaNome.toLowerCase(),
      "novela brasileira",
      "shorts",
      "youtube shorts",
      "reviravolta",
    ])
  );

  const playlistTitle = `${novelaNome} | Temporada ${tempNum}`;
  let playlistId = null;
  try {
    const existingPl = await youtube.playlists.list({
      part: ["snippet"],
      mine: true,
      maxResults: 50,
    });
    const alvoLower = playlistTitle.toLowerCase();
    // CORRIGIDO (frente C, 05/12/2026): antes usava startsWith — "Novela | Temporada 1"
    // casava com "Novela | Temporada 10" e os episódios iam para a playlist errada.
    const encontrada = (existingPl.data.items || []).find((pl) => {
      const t = (pl.snippet?.title || "").trim().toLowerCase();
      return t === alvoLower;
    });
    if (encontrada) {
      playlistId = encontrada.id;
      console.log(`♻️ Reutilizando playlist existente: ${encontrada.snippet.title} -> https://www.youtube.com/playlist?list=${playlistId}`);
    }
  } catch (err) {
    console.warn(`Aviso ao listar playlists existentes: ${err.message}`);
  }

  if (!playlistId) {
    console.log(`Criando playlist: ${playlistTitle}...`);
    const plRes = await youtube.playlists.insert({
      part: ["snippet", "status"],
      requestBody: {
        snippet: {
          title: playlistTitle,
          description: `${novelaNome} - Temporada ${tempNum}. Novela original em micro-episódios verticais (Brasil, PT-BR).`,
          defaultLanguage: "pt",
        },
        status: { privacyStatus: "public" },
      },
    });
    playlistId = plRes.data.id;
    console.log(`Playlist criada: https://www.youtube.com/playlist?list=${playlistId}`);
  }

  const GATILHOS_VIRAIS = [
    "A VINGANÇA COMEÇOU!",
    "ELE SE ARREPENDEU!",
    "REVIRAVOLTA CHOCANTE!",
    "SEGREDO REVELADO!",
    "PERDEU TUDO!",
    "NINGUÉM ESPERAVA!",
    "TRAIÇÃO DESCOBERTA!",
    "O JOGO VIROU!",
    "CLÍMAX EXPLOSIVO!",
    "FINAL INACREDITÁVEL!",
  ];

  const totalEps = arquivos.length;
  let publicados = 0;
  const falhas = [];
  for (let idx = 0; idx < totalEps; idx++) {
    const epNum = idx + 1;
    const epStr = String(epNum).padStart(2, "0");
    const tStr = String(tempNum).padStart(2, "0");
    const filePath = path.join(dirPath, arquivos[idx]);

    // CORRIGIDO (frente C, 05/12/2026): uma falha (cota, rede, vídeo inválido)
    // abortava a temporada inteira. Agora o episódio é registrado como falha e
    // a publicação continua nos demais; o resumo final lista o que falhou.
    try {
      const gatilho = GATILHOS_VIRAIS[idx % GATILHOS_VIRAIS.length];
      let title = `${novelaNome} | T${tStr} EP ${epStr}: ${gatilho} #Shorts`;
      if (title.length > 95) {
        title = `${novelaNome.slice(0, 40)} | T${tStr} EP ${epStr}: ${gatilho} #Shorts`.slice(0, 95);
      }
      const nextText =
        epNum >= totalEps
          ? `🔥 Continua na Temporada ${tempNum + 1}! Inscreva-se para não perder!`
          : `🔥 Continua no Episódio ${String(epNum + 1).padStart(2, "0")}! Assista em ordem na playlist!`;
      const rodape = canal.padrao_publicacao?.rodape_padrao_descricao || "";
      const description = `${novelaNome} — Temporada ${tempNum}, Episódio ${epStr}.\n${nextText}\n\n💬 O que você faria nessa situação? Comente abaixo!\n#Shorts #Novela #Drama\n\n${rodape}`.trim();

      const statusObj = {
        selfDeclaredMadeForKids: false,
        containsSyntheticMedia: true,
      };
      if (dataAgenda) {
        let h;
        let m;
        if (intervalo === 0) {
          const totalMin = horaInicio * 60 + idx;
          h = Math.min(23, Math.floor(totalMin / 60));
          m = totalMin % 60;
        } else {
          const hour = horaInicio + idx * intervalo;
          h = hour <= 23 ? hour : 23;
          m = hour <= 23 ? 0 : Math.min(45, (hour - 23) * 15);
        }
        statusObj.privacyStatus = "private";
        statusObj.publishAt = `${dataAgenda}T${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:00-03:00`;
      } else {
        statusObj.privacyStatus = "public";
      }

      const upRes = await youtube.videos.insert({
        part: ["snippet", "status"],
        requestBody: {
          snippet: {
            title,
            description,
            categoryId: "24",
            defaultLanguage: "pt",
            defaultAudioLanguage: "pt-BR",
            tags,
          },
          status: statusObj,
        },
        media: {
          body: fs.createReadStream(filePath),
        },
      });

      const videoId = upRes.data.id;
      await youtube.playlistItems.insert({
        part: ["snippet"],
        requestBody: {
          snippet: {
            playlistId,
            resourceId: {
              kind: "youtube#video",
              videoId,
            },
          },
        },
      });
      const modoLog = dataAgenda ? `agendado (${statusObj.publishAt})` : "publicado";
      console.log(`EP ${epStr}/${String(totalEps).padStart(2, "0")} ${modoLog} -> https://youtube.com/shorts/${videoId}`);
      publicados++;
    } catch (errEp) {
      const msgEp = String((errEp && errEp.message) || errEp || "");
      const ehCota = /quotaExceeded|dailyLimitExceeded|uploadLimitExceeded|exceeded the number of videos/i.test(msgEp);
      console.error(`❌ EP ${epStr} FALHOU (${ehCota ? "cota/limite do YouTube" : "erro"}): ${msgEp}`);
      falhas.push({ episodio: epNum, arquivo: arquivos[idx], erro: msgEp });
      if (ehCota) {
        console.error("⏳ Cota/limite atingido: interrompendo a temporada (demais episódios ficam para a próxima rodada).");
        break;
      }
    }
  }
  console.log(`Publicação concluída: ${publicados}/${totalEps} episódio(s) publicado(s).`);
  if (falhas.length) {
    console.log(`Falhas (${falhas.length}): ${falhas.map((f) => `EP ${String(f.episodio).padStart(2, "0")} (${f.erro.slice(0, 120)})`).join(" | ")}`);
    throw new Error(`${falhas.length} episódio(s) falharam na publicação.`);
  }
  console.log("Publicação concluída com sucesso!");
}

main().catch((err) => {
  console.error("ERRO:", err.message || err);
  process.exit(1);
});
