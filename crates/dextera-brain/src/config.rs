//! Configuración (~/.config/dextera/config.toml). La clave API siempre viene del entorno.

use anyhow::{Context as _, Result, bail};
use serde::Deserialize;
use std::path::PathBuf;

#[derive(Debug, Clone, Deserialize, Default)]
pub struct ProviderConfig {
    #[serde(default = "default_kind")] pub kind: String,
    #[serde(default)] pub model: String,
    #[serde(default)] pub base_url: Option<String>,
    #[serde(default)] pub api_key_env: Option<String>,
    #[serde(default)] pub command: Option<String>,
    #[serde(default)] pub temperature: Option<f32>,
    #[serde(default)] pub max_tokens: Option<u32>,
}
fn default_kind() -> String { "openai-compatible".into() }

#[derive(Debug, Clone, Deserialize, Default)]
pub struct Config {
    #[serde(default)] pub provider: ProviderConfig,
    #[serde(default)] pub max_turns: Option<u32>,
    #[serde(default)] pub hud_dir: Option<String>,
}

impl Config {
    pub fn path() -> PathBuf {
        dirs::config_dir().unwrap_or_else(|| PathBuf::from("~/.config")).join("dextera").join("config.toml")
    }

    pub fn load() -> Result<Self> {
        let p = Self::path();
        let text = std::fs::read_to_string(&p).unwrap_or_default();
        let cfg: Config = toml::from_str(&text).with_context(|| format!("parseando {}", p.display()))?;
        if cfg.provider.kind == "openai-compatible" && cfg.provider.base_url.is_none() {
            bail!("config.toml: falta provider.base_url para openai-compatible");
        }
        Ok(cfg)
    }

}

/// Valor de la clave API desde el entorno (nunca se imprime).
pub fn api_key(cfg: &ProviderConfig) -> Result<String> {
    let var = cfg.api_key_env.as_deref().context("config.toml: falta provider.api_key_env")?;
    std::env::var(var).with_context(|| format!("la variable de entorno {var} no está definida"))
}
