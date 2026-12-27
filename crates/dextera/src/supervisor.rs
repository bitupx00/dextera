//! Supervisor en vivo: cada `interval` s audita la última captura + objetivo y,
//! si detecta un problema, inyecta una corrección prioritaria (instruction.txt).

use crate::hud;
use anyhow::Result;
use dextera_brain::actions;
use dextera_brain::providers::{self, Provider};
use serde_json::json;
use std::io::Write as _;
use std::sync::{Arc, Mutex, atomic::{AtomicBool, Ordering}};

pub fn spawn(task: &str, interval: f64, last_shot: Arc<Mutex<Vec<u8>>>, _snap: (), done: Arc<AtomicBool>) -> std::thread::JoinHandle<()> {
    let task = task.to_string();
    std::thread::spawn(move || {
        let provider: Arc<dyn Provider> = match dextera_brain::config::Config::load().and_then(|c| providers::from_config(&c.provider)) {
            Ok(p) => Arc::from(p), Err(e) => { eprintln!("[supervisor] sin proveedor: {e:#}"); return; }
        };
        let mut n = 0;
        loop {
            for _ in 0..((interval * 10.0) as u64) {
                if done.load(Ordering::SeqCst) || hud::stop_requested() { return; }
                std::thread::sleep(std::time::Duration::from_millis(100));
            }
            if done.load(Ordering::SeqCst) { return; }
            n += 1;
            let shot = last_shot.lock().unwrap().clone();
            if shot.is_empty() { continue; }
            let status = std::fs::read_to_string("/tmp/dextera/status.json").unwrap_or_default();
            let user = format!("AUDITOR EN VIVO (audit {n}). OBJETIVO: {task}\nESTADO DEL AGENTE: {status}\n\nMira la captura y di si el agente se está desviando, atascado o incumpliendo el objetivo. Responde SOLO JSON: {{\"ok\":true}} si todo va bien, o {{\"problem\":\"...\",\"correction\":\"instrucción concreta y breve\"}} si hay que corregir. No corrijas por gusto: solo problemas reales.");
            let Ok(raw) = provider.decide(&shot, "Eres un auditor estricto de un agente de escritorio. Responde SOLO JSON.", &user, &[]) else { continue };
            let Some(v) = actions::extract_json(&raw) else { continue };
            if v.get("ok").and_then(|x| x.as_bool()) == Some(true) { eprintln!("[audit {n}] ok"); continue; }
            let (problem, correction) = (v.get("problem").and_then(|x| x.as_str()).unwrap_or("").to_string(), v.get("correction").and_then(|x| x.as_str()).unwrap_or("").to_string());
            if correction.trim().is_empty() { continue; }
            eprintln!("[audit {n}] PROBLEMA: {problem} -> CORRECCIÓN: {correction}");
            let _ = std::fs::write("/tmp/dextera/instruction.txt", format!("AUDITOR EN VIVO: {correction}"));
            let ev = json!({"ts": std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map(|d| d.as_secs()).unwrap_or(0), "turn": 0, "type": "audit", "args": {"problem": problem}, "result": correction, "ok": true});
            if let Ok(mut f) = std::fs::OpenOptions::new().create(true).append(true).open("/tmp/dextera/events.jsonl") {
                let _ = writeln!(f, "{ev}");
            }
        }
    })
}

/// Solo el supervisor sobre un run ya en marcha.
pub fn watch_only(task: &str, interval: f64) -> Result<()> {
    let shot: Arc<Mutex<Vec<u8>>> = Arc::new(Mutex::new(Vec::new()));
    let done = Arc::new(AtomicBool::new(false));
    // leer la última captura del run desde el runtime compartido si existe
    let shot2 = shot.clone();
    std::thread::spawn(move || loop { if let Ok(b) = std::fs::read("/tmp/dextera/last-shot.jpg") { *shot2.lock().unwrap() = b; } std::thread::sleep(std::time::Duration::from_secs(2)); });
    let h = spawn(task, interval, shot, (), done.clone());
    eprintln!("supervisor: auditando cada {interval}s (Ctrl+C o hud-stop para terminar)");
    loop { if hud::stop_requested() { done.store(true, Ordering::SeqCst); break; } std::thread::sleep(std::time::Duration::from_millis(300)); }
    let _ = h.join();
    Ok(())
}
