//! Esquema de acciones JSON que el cerebro puede devolver + parser robusto.
//!
//! Puerto fiel de `dextera/brain/actions.py`: mismas acciones, mismas coerciones,
//! misma reparación de descuidos típicos de los modelos.

use serde_json::{Map, Value};

pub const DESTRUCTIVE: &[&str] = &["window_close", "open"];

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Action {
    pub kind: String,
    pub args: Map<String, Value>,
}

impl Action {
    pub fn destructive(&self) -> bool {
        DESTRUCTIVE.contains(&self.kind.as_str())
    }
    pub fn get_i64(&self, k: &str) -> Option<i64> { self.args.get(k).and_then(Value::as_i64) }
    pub fn get_str(&self, k: &str) -> Option<&str> { self.args.get(k).and_then(Value::as_str) }
    pub fn get_bool(&self, k: &str) -> Option<bool> { self.args.get(k).and_then(Value::as_bool) }
    pub fn note(&self) -> Option<String> {
        self.args.get("note").and_then(Value::as_str).map(str::to_string)
    }
}

#[derive(Clone, Copy, PartialEq, Eq)]
pub enum FieldType { Int, Str, Bool }

/// (nombre, tipo) de los argumentos OBLIGATORIOS por acción.
pub fn schema(kind: &str) -> Option<&'static [(&'static str, FieldType)]> {
    use FieldType::*;
    Some(match kind {
        "click" => &[("x", Int), ("y", Int)],
        "double_click" => &[("x", Int), ("y", Int)],
        "move_cursor" => &[("x", Int), ("y", Int)],
        "scroll" => &[("dy", Int)],
        "drag" => &[("x0", Int), ("y0", Int), ("x1", Int), ("y1", Int)],
        "type" => &[("text", Str)],
        "key" => &[("key", Str)],
        "open" => &[("command", Str)],
        "web_search" => &[("query", Str)],
        "web_read" => &[("url", Str)],
        "save_knowledge" => &[("name", Str), ("text", Str)],
        "window_focus" | "window_close" | "window_center" => &[],
        "window_move" => &[("x", Int), ("y", Int)],
        "window_resize" => &[("w", Int), ("h", Int)],
        "window_float" => &[("on", Bool)],
        "workspace" => &[("name", Str)],
        "screenshot" | "list_windows" | "done" => &[],
        "answer" => &[("text", Str)],
        _ => return None,
    })
}

pub const VALID_KINDS: &[&str] = &[
    "click", "double_click", "move_cursor", "scroll", "drag", "type", "key", "open", "web_search",
    "web_read", "save_knowledge", "window_focus", "window_close", "window_move", "window_resize",
    "window_float", "window_center", "workspace", "screenshot", "list_windows", "done", "answer",
];

const BOOL_KEYS: &[&str] = &["force", "on", "relative", "follow"];

/// Coerción bool consciente de strings: "false"/"0"/"" -> false.
pub fn to_bool(v: &Value) -> Option<bool> {
    Some(match v {
        Value::Bool(b) => *b,
        Value::String(s) => matches!(s.trim().to_lowercase().as_str(), "true" | "1" | "yes" | "si" | "sí" | "on"),
        Value::Number(n) => n.as_f64().map(|f| f != 0.0).unwrap_or(false),
        _ => return None,
    })
}

/// Repara descuidos típicos: `"x":394,415` -> `"x":394,"y":415` (una pasada por bytes).
pub fn repair_json(text: &str) -> String {
    let b = text.as_bytes();
    let mut out = String::with_capacity(text.len() + 8);
    let mut i = 0usize;
    while i < b.len() {
        if b[i..].starts_with(b"\"x\"") {
            let mut j = i + 3;
            while j < b.len() && (b[j] as char).is_whitespace() { j += 1; }
            if j < b.len() && b[j] == b':' {
                let mut k = j + 1;
                while k < b.len() && (b[k] as char).is_whitespace() { k += 1; }
                let ds = k;
                while k < b.len() && b[k].is_ascii_digit() { k += 1; }
                if k > ds {
                    let mut m = k;
                    while m < b.len() && (b[m] as char).is_whitespace() { m += 1; }
                    if m < b.len() && b[m] == b',' {
                        m += 1;
                        while m < b.len() && (b[m] as char).is_whitespace() { m += 1; }
                        let ds2 = m;
                        while m < b.len() && b[m].is_ascii_digit() { m += 1; }
                        if m > ds2 {
                            out.push_str("\"x\":"); out.push_str(&text[ds..k]);
                            out.push_str(",\"y\":"); out.push_str(&text[ds2..m]);
                            i = m;
                            continue;
                        }
                    }
                }
            }
        }
        // descuido de GLM: `"y":985","note"` -> quitar la comilla suelta tras un dígito
        if bytes[i].is_ascii_digit() {
            let mut j = i + 1;
            while j < b.len() && b[j].is_ascii_digit() { j += 1; }
            if j < b.len() && b[j] == b'"' {
                let mut k = j + 1;
                while k < b.len() && (b[k] as char).is_whitespace() { k += 1; }
                if k < b.len() && (b[k] == b',' || b[k] == b'}') {
                    out.push_str(&text[i..j]);
                    i = j + 1;
                    continue;
                }
            }
        }
        let ch = text[i..].chars().next().unwrap();
        out.push(ch);
        i += ch.len_utf8();
    }
    out
}

/// Extrae el primer objeto JSON de un texto (tolera ```json fences y llaves dentro de strings).
pub fn extract_json(text: &str) -> Option<Value> {
    let t = text.trim();
    if let Some(a) = t.find("```") {
        if let Some(b) = t[a + 3..].find("```") {
            let fence = &t[a + 3..a + 3 + b];
            let fence = fence.strip_prefix("json").unwrap_or(fence).trim();
            if let Ok(v) = serde_json::from_str::<Value>(fence) { return Some(v); }
        }
    }
    let chars: Vec<char> = t.chars().collect();
    let mut start = 0usize;
    while start < chars.len() {
        if chars[start] != '{' { start += 1; continue; }
        let (mut depth, mut in_str, mut escaped) = (0i32, false, false);
        let mut end = None;
        for i in start..chars.len() {
            let c = chars[i];
            if in_str {
                if escaped { escaped = false } else if c == '\\' { escaped = true } else if c == '"' { in_str = false }
                continue;
            }
            match c {
                '"' => in_str = true,
                '{' => depth += 1,
                '}' => { depth -= 1; if depth == 0 { end = Some(i); break; } }
                _ => {}
            }
        }
        if let Some(e) = end {
            let candidate: String = chars[start..=e].iter().collect();
            if let Ok(v) = serde_json::from_str::<Value>(&candidate) { return Some(v); }
        }
        start += 1;
    }
    None
}

/// Convierte la salida del modelo en una Action válida (o None).
pub fn parse_action(raw: &str) -> Option<Action> {
    let data = extract_json(raw).or_else(|| {
        let repaired = repair_json(raw.trim());
        serde_json::from_str::<Value>(&repaired).ok()
    })?;
    parse_value(&data)
}

pub fn parse_value(data: &Value) -> Option<Action> {
    let obj = data.as_object()?;
    let kind = obj.get("action")?.as_str()?.trim().to_lowercase();
    let fields = schema(&kind)?;
    let mut args: Map<String, Value> = obj.iter().filter(|(k, _)| k.as_str() != "action").map(|(k, v)| (k.clone(), v.clone())).collect();
    for (fname, ftype) in fields {
        if let Some(v) = args.get_mut(*fname) {
            match ftype {
                FieldType::Int => {
                    let n = match v {
                        Value::Number(n) => n.as_f64(),
                        Value::String(s) => s.trim().parse::<f64>().ok(),
                        _ => None,
                    }?;
                    *v = Value::from(n.round() as i64);
                }
                FieldType::Bool => *v = Value::Bool(to_bool(v)?),
                FieldType::Str => {
                    if !v.is_string() { *v = Value::String(v.to_string()); }
                }
            }
        }
    }
    for k in BOOL_KEYS {
        if let Some(v) = args.get_mut(*k) { if !v.is_boolean() { *v = Value::Bool(to_bool(v)?); } }
    }
    for (fname, _) in fields { if !args.contains_key(*fname) { return None; } }
    Some(Action { kind, args })
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test] fn parses_plain() { let a = parse_action(r#"{"action":"click","x":10,"y":20}"#).unwrap(); assert_eq!(a.kind, "click"); assert_eq!(a.get_i64("x"), Some(10)); }
    #[test] fn extracts_from_fences() { let a = parse_action("Claro:\n```json\n{\"action\":\"type\",\"text\":\"hola {x} \"}\n```").unwrap(); assert_eq!(a.kind, "type"); assert_eq!(a.get_str("text"), Some("hola {x} ")); }
    #[test] fn repairs_missing_y() { let a = parse_action(r#"{"action":"click","x":394,415}"#).unwrap(); assert_eq!(a.get_i64("x"), Some(394)); assert_eq!(a.get_i64("y"), Some(415)); }
    #[test] fn coerces() { let a = parse_action(r#"{"action":"window_float","on":"false","title":"x"}"#).unwrap(); assert_eq!(a.get_bool("on"), Some(false)); let b = parse_action(r#"{"action":"scroll","dy":"-3"}"#).unwrap(); assert_eq!(b.get_i64("dy"), Some(-3)); }
    #[test] fn repairs_stray_quote_after_number() {
        let a = parse_action(r#"{"action":"click","x":652,"y":985","note":"borrar zona"}"#).unwrap();
        assert_eq!(a.get_i64("y"), Some(985)); assert_eq!(a.get_str("note"), Some("borrar zona"));
        let b = parse_action("{\"action\":\"click\",\"x\":1145,\"y\":435\",\"note\":\"El area sigue viva\"}").unwrap();
        assert_eq!(b.get_i64("y"), Some(435));
    }
    #[test] fn rejects_unknown_and_missing() { assert!(parse_action(r#"{"action":"rm","x":1}"#).is_none()); assert!(parse_action(r#"{"action":"click","x":1}"#).is_none()); }
    #[test] fn handles_glm_malformed() { let a = parse_action("\n{\"action\":\"click\",\"x\":786,392}").unwrap(); assert_eq!(a.get_i64("y"), Some(392)); }
}
