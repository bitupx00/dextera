//! Anthropic Messages API (Claude) con imagen.

use super::{Provider, b64};
use crate::config::ProviderConfig;
use anyhow::{Context as _, Result, bail};
use serde_json::{Value, json};

pub struct Anthropic { model: String, key: String, max_tokens: u32 }

impl Anthropic {
    pub fn new(cfg: &ProviderConfig) -> Result<Self> {
        Ok(Self { model: cfg.model.clone(), key: crate::config::api_key(cfg)?, max_tokens: cfg.max_tokens.unwrap_or(1024) })
    }
}

impl Provider for Anthropic {
    fn name(&self) -> &'static str { "anthropic" }
    fn decide(&self, shot: &[u8], system: &str, user: &str, history: &[Value]) -> Result<String> {
        let mut messages: Vec<Value> = Vec::new();
        for h in history {
            let role = h.get("role").and_then(Value::as_str).unwrap_or("user");
            let content = match h.get("content") {
                Some(Value::String(s)) => json!(s),
                Some(Value::Array(items)) => Value::Array(items.iter().filter(|i| i.get("type").and_then(Value::as_str) != Some("image_url")).cloned().collect()),
                _ => json!(""),
            };
            messages.push(json!({"role": role, "content": content}));
        }
        messages.push(json!({"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": b64(shot)}},
            {"type": "text", "text": user}
        ]}));
        let body = json!({"model": self.model, "max_tokens": self.max_tokens, "system": system, "messages": messages});
        let agent: ureq::Agent = ureq::Agent::config_builder().timeout_global(Some(std::time::Duration::from_secs(120))).build().into();
        let mut resp = agent.post("https://api.anthropic.com/v1/messages")
            .header("Content-Type", "application/json").header("x-api-key", &self.key).header("anthropic-version", "2023-06-01")
            .send_json(&body).map_err(|e| anyhow::anyhow!("HTTP {e}"))?;
        let text: Value = resp.body_mut().read_json().context("respuesta no-JSON")?;
        let out = text.pointer("/content/0/text").and_then(Value::as_str).map(str::to_string).with_context(|| format!("sin content[0].text: {}", text.to_string().chars().take(300).collect::<String>()))?;
        if out.trim().is_empty() { bail!("respuesta vacía del modelo"); }
        Ok(out)
    }
}
