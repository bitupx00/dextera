//! Dextera: manos + cerebro para tu escritorio. Ver `dextera --help`.

mod hud;
mod loop_;
mod supervisor;
mod ui;
mod web;

use anyhow::{Context as _, Result, bail};
use clap::{Parser, Subcommand};

#[derive(Parser, Debug)]
#[command(name = "dextera", version, about = "Beautiful hands for your desktop — agente autónomo para Hyprland/Wayland con cualquier modelo o agente CLI")]
pub struct Cli {
    #[command(subcommand)] pub cmd: Cmd,
}

#[derive(Subcommand, Debug)]
pub enum Cmd {
    /// Ejecuta una tarea de forma autónoma (una acción por turno).
    Run {
        /// Objetivo en lenguaje natural
        task: String,
        #[arg(long)] region: Option<String>,
        #[arg(long)] target_app: Option<String>,
        #[arg(long)] max_turns: Option<u32>,
        /// Confirma acciones destructivas (open/window_close) sin preguntar
        #[arg(long)] yes: bool,
        /// Solo planifica: no toca nada
        #[arg(long)] dry_run: bool,
    },
    /// run + supervisor en vivo (audita y corrige) en un proceso.
    Autonomous {
        task: String,
        #[arg(long)] region: Option<String>,
        #[arg(long)] target_app: Option<String>,
        #[arg(long)] max_turns: Option<u32>,
        #[arg(long)] yes: bool,
        #[arg(long)] interval: Option<f64>,
    },
    /// Solo el supervisor sobre un run ya en marcha.
    Watch { task: String, #[arg(long)] interval: Option<f64> },
    /// Pregunta algo sobre la pantalla (sin actuar).
    Ask { question: String },
    /// Panel web local (dashboard).
    Ui { #[arg(long, default_value_t = 8766)] port: u16 },
    /// Diagnóstico del entorno.
    Doctor,
    /// Pruebas reales de las manos sobre tu escritorio.
    HandsTest,
    /// Lista ventanas (JSON).
    Windows,
}

fn main() {
    let cli = Cli::parse();
    if let Err(e) = dispatch(cli) {
        eprintln!("dextera: {e:#}");
        std::process::exit(1);
    }
}

fn dispatch(cli: Cli) -> Result<()> {
    match cli.cmd {
        Cmd::Run { task, region, target_app, max_turns, yes, dry_run } => {
            let cfg = dextera_brain::config::Config::load()?;
            loop_::run(&task, &loop_::RunOpts { region, target_app, max_turns: max_turns.or(cfg.max_turns), yes, dry_run, supervise: None })
        }
        Cmd::Autonomous { task, region, target_app, max_turns, yes, interval } => {
            let cfg = dextera_brain::config::Config::load()?;
            loop_::run(&task, &loop_::RunOpts { region, target_app, max_turns: max_turns.or(cfg.max_turns), yes, dry_run: false, supervise: Some(interval.unwrap_or(60.0)) })
        }
        Cmd::Watch { task, interval } => supervisor::watch_only(&task, interval.unwrap_or(40.0)),
        Cmd::Ask { question } => loop_::ask(&question),
        Cmd::Ui { port } => ui::serve(port),
        Cmd::Doctor => doctor(),
        Cmd::HandsTest => {
            let code = std::process::Command::new(std::env::current_exe()?.with_file_name("hands-test")).status()?.code().unwrap_or(1);
            if code != 0 { bail!("hands-test falló"); }
            Ok(())
        }
        Cmd::Windows => {
            let h = dextera_hands::hyprland::Hyprland::connect()?;
            let mut cs = h.clients()?;
            cs.retain(|c| !c.hidden);
            println!("{}", serde_json::to_string_pretty(&cs.iter().map(|c| serde_json::json!({
                "address": c.address, "class": c.klass, "title": c.title, "at": c.at, "size": c.size,
                "workspace": c.workspace_name(), "floating": c.floating, "fullscreen": c.fullscreen
            })).collect::<Vec<_>>())?);
            Ok(())
        }
    }
}

fn doctor() -> Result<()> {
    println!("Dextera doctor");
    let mut ok = true;
    macro_rules! chk { ($ok:expr, $name:expr, $msg:expr) => { if $ok { println!("  [ok]    {}", $name); } else { println!("  [FALTA] {} — {}", $name, $msg); ok = false; } } }
    match dextera_hands::Session::connect() {
        Ok(s) => {
            chk!(s.state.vp_manager.is_some(), "zwlr_virtual_pointer_v1", "el compositor no ofrece puntero virtual");
            chk!(s.state.kb_manager.is_some(), "zwp_virtual_keyboard_manager_v1", "el compositor no ofrece teclado virtual");
            chk!(s.state.sc_manager.is_some(), "zwlr_screencopy_manager_v1", "el compositor no ofrece captura");
            println!("  [ok]    outputs: {:?}", s.output_names());
        }
        Err(e) => { println!("  [FALTA] sesión Wayland — {e}"); ok = false; }
    }
    match dextera_hands::hyprland::Hyprland::connect() {
        Ok(h) => println!("  [ok]    Hyprland IPC {:?} (lua_api={})", h.api_version(), h.lua_api()),
        Err(e) => { println!("  [ok?]   IPC Hyprland — {e} (se puede usar sin él en otros compositores)"); }
    }
    match dextera_brain::config::Config::load() {
        Ok(c) => {
            println!("  [ok]    config {:?}: kind={} model={}", dextera_brain::config::Config::path().display(), c.provider.kind, c.provider.model);
            if c.provider.api_key_env.is_some() && std::env::var(c.provider.api_key_env.as_deref().unwrap_or("")).is_err() {
                println!("  [FALTA] variable de entorno {} (carga tu archivo de entorno antes)", c.provider.api_key_env.unwrap_or_default()); ok = false;
            }
        }
        Err(e) => { println!("  [FALTA] config — {e}"); ok = false; }
    }
    let (cfg, rt) = dextera_brain::memory::Memory::default_paths();
    let _ = dextera_brain::memory::Memory::load(&cfg, &rt).map(|m| println!("  [ok]    memoria: {} lecciones en {}", m.lessons.len(), cfg.display()));
    if ok { println!("\nTodo listo: dextera run \"objetivo\" --target-app <clase>"); Ok(()) } else { bail!("revisa los puntos [FALTA]") }
}
