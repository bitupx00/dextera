//! OpenAI-compatible (GLM/z.ai, OpenRouter, vLLM, LM Studio, Ollama /v1): chat/completions con imagen.

use super::{Provider, b64};
use crate::config::ProviderConfig;
use anyhow::{Context as _, Result, bail};
use serde_json::{Value, json};

pub struct OpenAi { model: String, url: String, key: Option<String>, temperature: f32, max_tokens: u32 }

impl OpenAi {
    pub fn new(cfg: &ProviderConfig) -> Result<Self> {
        let base = cfg.base_url.clone().unwrap_or_else(|| "http://127.0.0.1:11434/v1".into());
        let base = base.trim_end_matches('/');
        let key = if cfg.kind == "ollama" { None } else { Some(crate::config::api_key(cfg)?) };
        Ok(Self { model: cfg.model.clone(), url: format!("{base}/chat/completions"), key, temperature: cfg.temperature.unwrap_or(0.2), max_tokens: cfg.max_tokens.unwrap_or(1024) })
    }
}

impl Provider for OpenAi {
    fn name(&self) -> &'static str { "openai-compatible" }
    fn decide(&self, shot: &[u8], system: &str, user: &str, history: &[Value]) -> Result<String> {
        let mut messages = vec![json!({"role": "system", "content": system})];
        for h in history { messages.push(h.clone()); }
        let data_url = format!("data:image/jpeg;base64,{}", b64(shot));
        messages.push(json!({"role": "user", "content": [
            {"type": "text", "text": user},
            {"type": "image_url", "image_url": {"url": data_url, "detail": "high"}}
        ]}));
        let body = json!({"model": self.model, "messages": messages, "temperature": self.temperature, "max_tokens": self.max_tokens});
        let agent: ureq::Agent = ureq::Agent::config_builder().timeout_global(Some(std::time::Duration::from_secs(120))).build().into();
        let mut req = agent.post(&self.url).header("Content-Type", "application/json");
        if let Some(k) = &self.key { req = req.header("Authorization", &format!("Bearer {k}")); }
        let mut resp = req.send_json(&body).map_err(|e| anyhow::anyhow!("HTTP {e}"))?;
        let text: Value = resp.body_mut().read_json().context("respuesta no-JSON del proveedor")?;
        let content = text.pointer("/choices/0/message/content").and_then(Value::as_str)
            .or_else(|| text.pointer("/choices/0/message/content/0/text").and_then(Value::as_str))
            .map(str::to_string)
            .with_context(|| format!("sin choices[0].message.content: {}", &text.to_string().chars().take(300).collect::<String>()))?;
        if content.trim().is_empty() { bail!("respuesta vacía del modelo"); }
        Ok(content)
    }
}
