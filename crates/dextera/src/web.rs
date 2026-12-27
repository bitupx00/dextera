//! Aprender de internet: web_search (RimWorld Wiki, Wikipedia, DuckDuckGo) y web_read.

use anyhow::Result;
use serde_json::{Value, json};

fn agent() -> ureq::Agent {
    ureq::Agent::config_builder()
        .timeout_global(Some(std::time::Duration::from_secs(25)))
        .user_agent("Mozilla/5.0 (X11; Linux x86_64) Dextera/0.1")
        .build()
        .into()
}

fn get(url: &str) -> Result<String> {
    let mut r = agent().get(url).call().map_err(|e| anyhow::anyhow!("{e}"))?;
    Ok(r.body_mut().read_to_string().unwrap_or_default())
}

/// Resultados [{title, url, snippet}].
pub fn search(query: &str, limit: usize) -> Vec<Value> {
    let mut out: Vec<Value> = Vec::new();
    let q = query.replace(' ', "%20");
    let add_api = |out: &mut Vec<Value>, api: &str, base: &str| {
        if let Ok(txt) = get(api) {
            if let Ok(v) = serde_json::from_str::<Value>(&txt) {
                if let Some(rs) = v.pointer("/query/search").and_then(Value::as_array) {
                    for r in rs.iter().take(limit) {
                        let t = r.get("title").and_then(Value::as_str).unwrap_or("");
                        let s = strip_tags(r.get("snippet").and_then(Value::as_str).unwrap_or(""));
                        out.push(json!({"title": t, "url": format!("{base}{}", t.replace(' ', "_")), "snippet": s}));
                    }
                }
            }
        }
    };
    if query.to_lowercase().contains("rimworld") {
        add_api(&mut out, &format!("https://rimworldwiki.com/api.php?action=query&list=search&format=json&srlimit={limit}&srsearch={q}"), "https://rimworldwiki.com/wiki/");
    }
    if out.len() < limit {
        add_api(&mut out, &format!("https://es.wikipedia.org/w/api.php?action=query&list=search&format=json&srlimit={limit}&srsearch={q}"), "https://es.wikipedia.org/wiki/");
    }
    if out.len() < limit {
        if let Ok(txt) = get(&format!("https://api.duckduckgo.com/?q={q}&format=json&no_html=1")) {
            if let Ok(d) = serde_json::from_str::<Value>(&txt) {
                let t = d.get("Heading").and_then(Value::as_str).unwrap_or("");
                if !t.is_empty() {
                    out.push(json!({"title": t, "url": d.get("AbstractURL").and_then(Value::as_str).unwrap_or("https://duckduckgo.com"),
                        "snippet": d.get("AbstractText").and_then(Value::as_str).unwrap_or("")}));
                }
            }
        }
    }
    out.truncate(limit);
    out
}

/// Resumen en texto para inyectar al cerebro.
pub fn search_summary(query: &str, limit: usize) -> String {
    let rs = search(query, limit);
    if rs.is_empty() { return format!("web_search({query:?}): sin resultados"); }
    rs.iter().map(|r| format!("- {} — {}\n  {}", r["title"].as_str().unwrap_or(""), r["url"].as_str().unwrap_or(""), r["snippet"].as_str().unwrap_or("")))
        .collect::<Vec<_>>().join("\n")
}

/// Lee una página y devuelve texto plano recortado (primeros `max_chars`).
pub fn read(url: &str, max_chars: usize) -> Result<String> {
    let html = get(url)?;
    let mut text = strip_tags(&html);
    text = text.split_whitespace().collect::<Vec<_>>().join(" ");
    Ok(text.chars().take(max_chars).collect())
}

/// HTML → texto: omite script/style/noscript, tags y entidades básicas (una pasada).
pub fn strip_tags(html: &str) -> String {
    let lower = html.to_ascii_lowercase();
    let mut out = String::with_capacity(html.len() / 2);
    let mut i = 0usize;
    let bytes = html.as_bytes();
    while i < bytes.len() {
        if bytes[i] == b'<' {
            // bloque a omitir por completo
            let mut skipped = false;
            for tag in ["script", "style", "noscript"] {
                if lower[i + 1..].starts_with(tag) {
                    if let Some(end) = lower[i..].find(&format!("</{tag}>")) {
                        i += end + tag.len() + 3;
                        skipped = true;
                    }
                    break;
                }
            }
            if skipped { continue; }
            // tag normal: saltar hasta '>'
            match html[i..].find('>') { Some(e) => { i += e + 1; continue; } None => break }
        }
        let ch = html[i..].chars().next().unwrap();
        out.push(ch);
        i += ch.len_utf8();
    }
    out.replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot", "\"").replace("&#39;", "'")
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test] fn strips() { assert_eq!(strip_tags("<p>hola <b>mundo</b></p><script>x()</script>"), "hola mundo"); }
}
