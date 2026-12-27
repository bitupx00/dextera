//! Dashboard local: HTTP en 127.0.0.1 con los assets embebidos en el binario
//! (misma API que la versión Python) y ventana de app flotante y fijada.

use serde_json::{Value, json};
use std::sync::{Arc, Mutex};
use std::time::{SystemTime, UNIX_EPOCH};

const INDEX: &str = include_str!("../../../src/dextera/web/index.html");
const LOGO: &[u8] = include_bytes!("../../../src/dextera/web/logo.png");
const FAVICON: &[u8] = include_bytes!("../../../src/dextera/web/favicon.png");
const HUD_DIR: &str = "/tmp/dextera";

fn now() -> u64 { SystemTime::now().duration_since(UNIX_EPOCH).map(|d| d.as_secs()).unwrap_or(0) }
fn read_json(p: &str, default: Value) -> Value { std::fs::read_to_string(p).ok().and_then(|s| serde_json::from_str(&s).ok()).unwrap_or(default) }

pub fn build_status() -> Value {
    let st = read_json(&format!("{HUD_DIR}/status.json"), json!({}));
    let paused = std::path::Path::new(&format!("{HUD_DIR}/hud-pause")).exists();
    let stopped = std::path::Path::new(&format!("{HUD_DIR}/hud-stop")).exists();
    let mut state = st.get("state").and_then(Value::as_str).unwrap_or("idle").to_string();
    let ts = st.get("ts").and_then(Value::as_u64).unwrap_or(0);
    if state == "running" && now().saturating_sub(ts) > 90 { state = "idle".into(); }
    if stopped { state = "stopped".into(); } else if state == "running" && paused { state = "paused".into(); }
    let (mut label, cls): (String, &str) = match state.as_str() {
        "running" => ("ejecutando".into(), "running"), "paused" => ("en pausa".into(), "paused"),
        "stopped" => ("detenido".into(), "stopped"), "done" => ("tarea completada".into(), "done"), _ => ("sin agente".into(), ""),
    };
    if state == "idle" { if let Some(t) = st.get("turn") { if !t.is_null() { label = format!("sin agente (último turno {t})"); } } }
    let cfg_dir = dirs_config();
    json!({
        "state": state, "label": label, "cls": cls,
        "turn": st.get("turn"), "max_turns": st.get("max_turns"), "task": st.get("task").cloned().unwrap_or(json!("")), "paused_flag": paused,
        "action": st.get("action"), "note": st.get("note"),
        "lessons": read_json(&format!("{cfg_dir}/lessons.json"), json!([])),
        "notes": read_json(&format!("{HUD_DIR}/notes.json"), json!([])),
    })
}

fn dirs_config() -> String {
    std::env::var("XDG_CONFIG_HOME").map(std::path::PathBuf::from)
        .or_else(|_| std::env::var("HOME").map(|h| std::path::PathBuf::from(h).join(".config")))
        .unwrap_or_default().join("dextera").display().to_string()
}

fn read_events(limit: usize) -> Vec<Value> {
    let mut rows = Vec::new();
    if let Ok(lines) = std::fs::read_to_string(format!("{HUD_DIR}/events.jsonl")) {
        for l in lines.lines().rev().take(limit) {
            if let Ok(mut e) = serde_json::from_str::<Value>(l) {
                if let Some(o) = e.as_object_mut() { o.insert("args_json".into(), json!(o.get("args").cloned().unwrap_or(json!({})).to_string())); }
                rows.push(e);
            }
        }
    }
    rows
}

fn toggle_pause() -> bool {
    let _ = std::fs::create_dir_all(HUD_DIR);
    let p = format!("{HUD_DIR}/hud-pause");
    if std::path::Path::new(&p).exists() { let _ = std::fs::remove_file(&p); false } else { std::fs::write(p, "1").is_ok() }
}

fn stop_agent() {
    let _ = std::fs::create_dir_all(HUD_DIR);
    let _ = std::fs::write(format!("{HUD_DIR}/hud-stop"), "1");
    let _ = std::fs::remove_file(format!("{HUD_DIR}/hud-pause"));
}

fn instruct(text: &str) {
    let text: String = text.trim().chars().take(600).collect();
    if text.is_empty() { return; }
    let _ = std::fs::write(format!("{HUD_DIR}/instruction.txt"), &text);
    let lp = format!("{}/lessons.json", dirs_config());
    let mut data = read_json(&lp, json!([]));
    if let Some(a) = data.as_array_mut() {
        a.retain(|x| !x.as_str().unwrap_or("").starts_with("INSTRUCCION DEL USUARIO"));
        a.push(json!(format!("INSTRUCCION DEL USUARIO (prioritaria): {text}")));
        let _ = std::fs::write(lp, serde_json::to_string_pretty(&data).unwrap_or_default());
    }
}

/// Abre el dashboard en una ventana de app de Chrome: flotante, fijada, arriba a la derecha del monitor derecho.
fn which(bin: &str) -> bool {
    if let Ok(path) = std::env::var("PATH") {
        for d in path.split(':') { if std::path::Path::new(d).join(bin).exists() { return true; } }
    }
    false
}

pub fn open_window(url: &str, w: i32, h: i32) -> anyhow::Result<()> {
    let bin = ["google-chrome-stable", "google-chrome", "chromium", "chrome", "brave"]
        .into_iter().find(|b| which(b)).unwrap_or("google-chrome");
    let mut c = std::process::Command::new(bin);
    c.args(["--app", url, &format!("--window-size={w},{h}"), "--class=dextera-ui", "--name=Dextera"]);
    let _ = c.spawn()?;
    std::thread::sleep(std::time::Duration::from_millis(2500));
    let hypr = dextera_hands::hyprland::Hyprland::connect()?;
    let mut win = None;
    for _ in 0..20 { win = hypr.find_client(None, Some("Dextera"), None)?; if win.is_some() { break; } std::thread::sleep(std::time::Duration::from_millis(300)); }
    if let Some(win) = win {
        let sel = format!("address:{}", win.address);
        let _ = hypr.dispatch("window.float", &[("window", json!(sel))]);
        std::thread::sleep(std::time::Duration::from_millis(600));
        let mon = hypr.monitor_by_name("DP-1").or_else(|_| hypr.focused_monitor()).unwrap_or(hypr.focused_monitor()?);
        let _ = hypr.dispatch("window.move", &[("window", json!(sel)), ("x", json!(mon.x + mon.width - w - 24)), ("y", json!(36))]);
        let _ = hypr.dispatch("window.resize", &[("window", json!(sel)), ("x", json!(w)), ("y", json!(h))]);
        let _ = hypr.dispatch("window.pin", &[("window", json!(sel))]);
    }
    Ok(())
}

pub fn serve(port: u16) -> anyhow::Result<()> {
    let server = tiny_http::Server::http(("127.0.0.1", port)).map_err(|e| anyhow::anyhow!("puerto {port}: {e}"))?;
    let server = Arc::new(server);
    let _ = open_window(&format!("http://127.0.0.1:{port}/"), 980, 560);
    eprintln!("dextera ui: http://127.0.0.1:{port} (Ctrl+C para terminar)");
    let hits = Arc::new(Mutex::new(0u64));
    let workers: Vec<_> = (0..4).map(|_| {
        let server = server.clone(); let hits = hits.clone();
        std::thread::spawn(move || loop {
            let Ok(mut req) = server.recv() else { break };
            *hits.lock().unwrap() += 1;
            let (status, ctype, body) = route(&mut req);
            let resp = tiny_http::Response::from_data(body).with_status_code(status).with_header(tiny_http::Header::from_bytes(&b"Content-Type"[..], ctype.as_bytes()).unwrap());
            let _ = req.respond(resp);
        })
    }).collect();
    for w in workers { let _ = w.join(); }
    Ok(())
}

fn route(req: &mut tiny_http::Request) -> (u16, String, Vec<u8>) {
    let url = req.url().to_string();
    let path = url.split('?').next().unwrap_or("");
    let mut body = String::new();
    let _ = std::io::Read::read_to_string(req.as_reader(), &mut body);
    let json_resp = |v: &Value| (200u16, "application/json".to_string(), v.to_string().into_bytes());
    match path {
        "/" | "/index.html" => (200, "text/html; charset=utf-8".into(), INDEX.as_bytes().to_vec()),
        "/logo.png" => (200, "image/png".into(), LOGO.to_vec()),
        "/favicon.png" => (200, "image/png".into(), FAVICON.to_vec()),
        "/api/status" => json_resp(&build_status()),
        "/api/events" => json_resp(&json!(read_events(60))),
        "/api/pause" => json_resp(&json!({"paused": toggle_pause()})),
        "/api/stop" => { stop_agent(); json_resp(&json!({"ok": true})) }
        "/api/instruct" => {
            let text = serde_json::from_str::<Value>(&body).ok().and_then(|v| v.get("text").and_then(Value::as_str).map(str::to_string)).unwrap_or_else(|| body.clone());
            instruct(&text); json_resp(&json!({"ok": true}))
        }
        _ => (404, "text/plain".into(), b"no encontrado".to_vec()),
    }
}
