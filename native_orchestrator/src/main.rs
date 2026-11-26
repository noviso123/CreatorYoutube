//! ==============================================================================
//!    NATIVE CREATOR ORCHESTRATOR IN RUST (v1.0.0)
//!    Extrema performance, zero-overhead, multi-thread & controle direto de processos
//! ==============================================================================

use std::collections::{HashMap, HashSet};
use std::env;
use std::fs;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::time::Instant;
use serde::{Deserialize, Serialize};

#[derive(Debug, Deserialize, Serialize, Clone)]
struct CanalConfig {
    #[serde(default)]
    id: String,
    #[serde(default)]
    nome: String,
    #[serde(default)]
    handle: String,
    #[serde(default)]
    idioma: String,
    #[serde(default)]
    pais: String,
    #[serde(default)]
    nicho: String,
    #[serde(default)]
    temas_foco: Vec<String>,
    #[serde(default = "default_true")]
    usar_avatar: bool,
    #[serde(default)]
    tema_visual: String,
    #[serde(default)]
    bgm_mood: String,
}

fn default_true() -> bool {
    true
}

#[derive(Debug, Deserialize)]
struct CanaisRegistro {
    #[serde(default)]
    canais: HashMap<String, CanalConfig>,
}

#[derive(Debug, Serialize, Deserialize)]
struct ResultadoItem {
    canal_id: String,
    handle: String,
    idioma: String,
    pais: String,
    status: String,
    tema: String,
    duracao_sec: f64,
}

#[derive(Debug, Serialize, Deserialize)]
struct RelatorioOrquestracao {
    versao: String,
    executado_em: String,
    total_canais: usize,
    sucessos: usize,
    falhas: usize,
    tempo_total_sec: f64,
    resultados: Vec<ResultadoItem>,
}

fn normalizar_chave(txt: &str) -> String {
    txt.chars()
        .filter(|c| c.is_alphanumeric())
        .collect::<String>()
        .to_lowercase()
}

fn carregar_historico_canal(content_dir: &Path, cid: &str) -> HashSet<String> {
    let mut chaves = HashSet::new();
    let hist_path = content_dir.join("historico-temas.json");
    if let Ok(data) = fs::read_to_string(&hist_path) {
        if let Ok(v) = serde_json::from_str::<serde_json::Value>(&data) {
            if let Some(arr) = v.as_array() {
                for item in arr {
                    let item_cid = item.get("canal_id").and_then(|c| c.as_str()).unwrap_or("");
                    if item_cid == cid {
                        for campo in &["tema", "titulo"] {
                            if let Some(val) = item.get(*campo).and_then(|t| t.as_str()) {
                                let norm = normalizar_chave(val);
                                if norm.len() >= 6 {
                                    chaves.insert(norm);
                                }
                            }
                        }
                    }
                }
            }
        }
    }
    chaves
}

fn resolver_python() -> PathBuf {
    if let Ok(p) = env::var("PYTHON_EXE") {
        let pb = PathBuf::from(p);
        if pb.exists() {
            return pb;
        }
    }
    // Procura no PATH
    PathBuf::from("python")
}

fn main() {
    let args: Vec<String> = env::args().collect();
    let t_inicio = Instant::now();

    println!("\n╔══════════════════════════════════════════════════════════════════════╗");
    println!("║   ⚡ NATIVE CREATOR RUST ORCHESTRATOR (v1.0.0 - ULTRA HARDWARE OPT)  ║");
    println!("╚══════════════════════════════════════════════════════════════════════╝\n");

    let mut no_publish = false;
    let mut canais_alvo: Option<Vec<String>> = None;
    let mut canal_unico: Option<String> = None;

    let mut i = 1;
    while i < args.len() {
        match args[i].as_str() {
            "--no-publish" => no_publish = true,
            "--channels" => {
                if i + 1 < args.len() {
                    i += 1;
                    let lista: Vec<String> = args[i]
                        .split(',')
                        .map(|s| s.trim().to_string())
                        .filter(|s| !s.is_empty())
                        .collect();
                    canais_alvo = Some(lista);
                }
            }
            "--channel" => {
                if i + 1 < args.len() {
                    i += 1;
                    canal_unico = Some(args[i].trim().to_string());
                }
            }
            _ => {}
        }
        i += 1;
    }

    if let Some(c) = canal_unico {
        canais_alvo = Some(vec![c]);
    }

    let root_dir = env::current_dir().unwrap_or_else(|_| PathBuf::from("."));
    let content_dir = root_dir.join("content");
    let canais_json_path = content_dir.join("canais.json");

    if !canais_json_path.exists() {
        eprintln!("❌ Erro: Arquivo canais.json não encontrado em {:?}", canais_json_path);
        std::process::exit(1);
    }

    let data_str = fs::read_to_string(&canais_json_path).expect("Falha ao ler canais.json");
    let reg: CanaisRegistro = serde_json::from_str(&data_str).expect("Falha ao fazer parse de canais.json");

    let mut canais_processar: Vec<CanalConfig> = Vec::new();
    let canais_map = reg.canais;

    if let Some(alvos) = canais_alvo {
        for cid in alvos {
            if let Some(c) = canais_map.get(&cid) {
                let mut c_clone = c.clone();
                if c_clone.id.is_empty() {
                    c_clone.id = cid.clone();
                }
                canais_processar.push(c_clone);
            } else {
                eprintln!("⚠️ Canal alvo '{}' não cadastrado no canais.json", cid);
            }
        }
    } else {
        for (cid, c) in canais_map {
            let mut c_clone = c.clone();
            if c_clone.id.is_empty() {
                c_clone.id = cid;
            }
            canais_processar.push(c_clone);
        }
    }

    if canais_processar.is_empty() {
        eprintln!("❌ Nenhum canal selecionado para processamento.");
        std::process::exit(1);
    }

    println!("🎯 Canais selecionados para a rodada (total: {}):", canais_processar.len());
    for (idx, c) in canais_processar.iter().enumerate() {
        println!("   [{}] {} (@{}) | Idioma: {} | Nicho: {}", idx + 1, c.nome, c.handle, c.idioma, c.nicho);
    }
    println!("   Publicação: {}\n", if no_publish { "NÃO (Somente renderizar e validar)" } else { "SIM" });

    let python_exe = resolver_python();
    let robots_dir = root_dir.join("robots");
    let shorts_maker_py = robots_dir.join("shorts_maker.py");

    let mut resultados: Vec<ResultadoItem> = Vec::new();

    for (idx, canal) in canais_processar.iter().enumerate() {
        let t_canal = Instant::now();
        println!("══════════════════════════════════════════════════════════════════════");
        println!("🚀 [{}/{}] PROCESSANDO: {} ({})", idx + 1, canais_processar.len(), canal.nome, canal.handle);
        println!("══════════════════════════════════════════════════════════════════════");

        let historico = carregar_historico_canal(&content_dir, &canal.id);

        // Radar rápido ou seleção do tema de maior CTR
        let mut tema_escolhido = String::new();
        for t in &canal.temas_foco {
            let n = normalizar_chave(t);
            if !historico.contains(&n) {
                tema_escolhido = t.clone();
                break;
            }
        }
        if tema_escolhido.is_empty() {
            tema_escolhido = canal.temas_foco.first().cloned().unwrap_or_else(|| canal.nicho.clone());
        }

        println!("💡 Tema Atribuído: '{}'", tema_escolhido);

        // Montar chamada otimizada do shorts_maker.py com herança limpa de variáveis
        let mut cmd = Command::new(&python_exe);
        cmd.arg(&shorts_maker_py)
            .arg("--term")
            .arg(&tema_escolhido)
            .arg("--channel")
            .arg(&canal.id)
            .arg("--lang")
            .arg(&canal.idioma)
            .arg("--forcar");

        if canal.usar_avatar {
            cmd.arg("--usar-avatar");
        } else {
            cmd.arg("--sem-avatar");
        }

        if no_publish {
            cmd.arg("--no-publish");
        }

        cmd.env("VIDEO_MAKER_CHANNEL", &canal.id);
        cmd.env("VIDEO_MAKER_LANG", &canal.idioma);
        cmd.env("VIDEO_MAKER_BGM", &canal.bgm_mood);
        cmd.env("VIDEO_MAKER_TEMA_VISUAL", &canal.tema_visual);

        // Execução do processo filho com stdio herdado (streaming ao vivo no terminal)
        cmd.stdout(Stdio::inherit());
        cmd.stderr(Stdio::inherit());

        let status_res = match cmd.status() {
            Ok(s) => {
                if s.success() {
                    "sucesso"
                } else {
                    "erro_execucao"
                }
            }
            Err(e) => {
                eprintln!("❌ Falha ao invocar processo: {}", e);
                "falha_spawn"
            }
        };

        let dur = t_canal.elapsed().as_secs_f64();
        println!("\n⏱️ Tempo de processamento do canal: {:.2}s | Status: {}\n", dur, status_res);

        resultados.push(ResultadoItem {
            canal_id: canal.id.clone(),
            handle: canal.handle.clone(),
            idioma: canal.idioma.clone(),
            pais: canal.pais.clone(),
            status: status_res.to_string(),
            tema: tema_escolhido,
            duracao_sec: dur,
        });
    }

    let t_total = t_inicio.elapsed().as_secs_f64();
    let sucessos = resultados.iter().filter(|r| r.status == "sucesso").count();
    let falhas = resultados.len() - sucessos;

    let relatorio = RelatorioOrquestracao {
        versao: "1.0.0".to_string(),
        executado_em: chrono_compat_now(),
        total_canais: resultados.len(),
        sucessos,
        falhas,
        tempo_total_sec: t_total,
        resultados,
    };

    let rel_path = content_dir.join("native-orchestrator-ultima.json");
    if let Ok(json_str) = serde_json::to_string_pretty(&relatorio) {
        let _ = fs::write(rel_path, json_str);
    }

    println!("\n╔══════════════════════════════════════════════════════════════════════╗");
    println!("║   🏁 RELATÓRIO FINAL DA ORQUESTRAÇÃO NATIVA RUST                    ║");
    println!("╠══════════════════════════════════════════════════════════════════════╣");
    println!("║   Total de canais: {:<49} ║", relatorio.total_canais);
    println!("║   Sucessos:        {:<49} ║", relatorio.sucessos);
    println!("║   Falhas:          {:<49} ║", relatorio.falhas);
    println!("║   Tempo total:     {:<46.2}s ║", relatorio.tempo_total_sec);
    println!("╚══════════════════════════════════════════════════════════════════════╝\n");
}

fn chrono_compat_now() -> String {
    use std::time::SystemTime;
    let now = SystemTime::now();
    let dur = now.duration_since(SystemTime::UNIX_EPOCH).unwrap_or_default();
    format!("timestamp_{}", dur.as_secs())
}
