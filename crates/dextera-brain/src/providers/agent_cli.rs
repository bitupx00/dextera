//! Cualquier agente CLI (Hermes, OpenClaw, Claude Code, Codex, tu script).
//!
//! `command` admite {prompt} (tarea+contexto, se pasa como argumento) y
//! {screenshot} (ruta del JPEG). El agente debe imprimir un JSON de acción.

use super::Provider;
use crate::config::ProviderConfig;
use anyhow::{Context as _, Result};
use serde_json::Value;

pub struct AgentCli { command: String }

impl AgentCli {
    pub fn new(cfg: &ProviderConfig) -> Result<Self> {
        let command = cfg.command.clone().context("provider.command requerido para agent_cli")?;
        Ok(Self { command })
    }
}

impl Provider for AgentCli {
    fn name(&self) -> &'static str { "agent_cli" }
    fn decide(&self, shot: &[u8], system: &str, user: &str, history: &[Value]) -> Result<String> {
        let dir = std::env::temp_dir().join(format!("dextera-{}", std::process::id()));
        std::fs::create_dir_all(&dir)?;
        let shot_path = dir.join("shot.jpg");
        std::fs::write(&shot_path, shot)?;
        let history_txt = history.iter().map(|h| h.to_string()).collect::<Vec<_>>().join("\n");
        let prompt = format!("{system}\n\n{user}\n\n== HISTORIAL RECIENTE (JSON) ==\n{history_txt}");
        let cmd = self.command.replace("{screenshot}", &shot_path.display().to_string());
        let cmd = if cmd.contains("{prompt}") { cmd.replace("{prompt}", &shell_escape(&prompt)) } else { format!("{cmd} {}", shell_escape(&prompt)) };
        let out = std::process::Command::new("sh").args(["-c", &cmd]).env("DEXTERA_SCREENSHOT", &shot_path).output()
            .context("no pude ejecutar el agente CLI")?;
        let _ = std::fs::remove_file(&shot_path);
        let stdout = String::from_utf8_lossy(&out.stdout).to_string();
        if stdout.trim().is_empty() {
            anyhow::bail!("el agente CLI no imprimió nada (stderr: {})", String::from_utf8_lossy(&out.stderr).chars().take(300).collect::<String>());
        }
        Ok(stdout)
    }
}

fn shell_escape(s: &str) -> String {
    let mut out = String::from("'");
    for c in s.chars() { if c == '\'' { out.push_str("'\\''"); } else { out.push(c); } }
    out.push('\'');
    out
}
