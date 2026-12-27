//! Proveedores de cerebro. Todos devuelven el texto crudo del modelo; el bucle lo parsea.

pub mod agent_cli;
pub mod anthropic;
pub mod gemini;
pub mod openai;

use crate::config::ProviderConfig;
use anyhow::{Result, bail};

pub trait Provider: Send + Sync {
    fn name(&self) -> &'static str;
    /// `shot_jpeg` es la captura con rejilla; `history` son turnos previos serializados.
    fn decide(&self, shot_jpeg: &[u8], system: &str, user: &str, history: &[serde_json::Value]) -> Result<String>;
}

pub fn b64(data: &[u8]) -> String {
    use base64::Engine as _;
    base64::engine::general_purpose::STANDARD.encode(data)
}

/// Fábrica según config.kind.
pub fn from_config(cfg: &ProviderConfig) -> Result<Box<dyn Provider>> {
    Ok(match cfg.kind.as_str() {
        "openai-compatible" | "openai" | "ollama" | "zai" | "glm" => Box::new(openai::OpenAi::new(cfg)?),
        "anthropic" | "claude" => Box::new(anthropic::Anthropic::new(cfg)?),
        "gemini" | "google" => Box::new(gemini::Gemini::new(cfg)?),
        "agent_cli" | "cli" => Box::new(agent_cli::AgentCli::new(cfg)?),
        other => bail!("provider.kind desconocido: {other}"),
    })
}
