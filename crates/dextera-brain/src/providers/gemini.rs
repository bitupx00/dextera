//! Gemini generateContent con imagen.

use super::{Provider, b64};
use crate::config::ProviderConfig;
use anyhow::{Context as _, Result, bail};
use serde_json::{Value, json};

pub struct Gemini { model: String, key: String }

impl Gemini {
    pub fn new(cfg: &ProviderConfig) -> Result<Self> { Ok(Self { model: cfg.model.clone(), key: crate::config::api_key(cfg)? }) }
}

impl Provider for Gemini {
    fn name(&self) -> &'static str { "gemini" }
    fn decide(&self, shot: &[u8], system: &str, user: &str, history: &[Value]) -> Result<String> {
        let mut contents: Vec<Value> = Vec::new();
        for h in history {
            let role = if h.get("role").and_then(Value::as_str) == Some("assistant") { "model" } else { "user" };
            if let Some(s) = h.get("content").and_then(Value::as_str) { contents.push(json!({"role": role, "parts": [{"text": s}]})); }
        }
        contents.push(json!({"role": "user", "parts": [{"text": user}, {"inline_data": {"mime_type": "image/jpeg", "data": b64(shot)}}]}));
        let body = json!({"system_instruction": {"parts": [{"text": system}]}, "contents": contents});
        let url = format!("https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent", self.model);
        let agent: ureq::Agent = ureq::Agent::config_builder().timeout_global(Some(std::time::Duration::from_secs(120))).build().into();
        let mut resp = agent.post(&url).query("key", &self.key).send_json(&body).map_err(|e| anyhow::anyhow!("HTTP {e}"))?;
        let text: Value = resp.body_mut().read_json().context("respuesta no-JSON")?;
        let out = text.pointer("/candidates/0/content/parts/0/text").and_then(Value::as_str).map(str::to_string)
            .with_context(|| format!("sin candidates[0].content.parts[0].text: {}", text.to_string().chars().take(300).collect::<String>()))?;
        if out.trim().is_empty() { bail!("respuesta vacía del modelo"); }
        Ok(out)
    }
}
