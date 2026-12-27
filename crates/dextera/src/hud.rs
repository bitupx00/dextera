//! Hooks de control del bucle: pausa (F2), detener (F3), instrucción en vivo.
//!
//! Los atajos globales de Hyprland (`scripts/hud_keys.sh`) y el dashboard
//! escriben archivos en /tmp/dextera; el bucle los lee en cada turno.

use std::path::PathBuf;

pub fn dir() -> PathBuf { PathBuf::from("/tmp/dextera") }

pub fn stop_requested() -> bool { dir().join("hud-stop").exists() }

pub fn pause_requested() -> bool { dir().join("hud-pause").exists() }

/// Bloquea mientras exista hud-pause (máx. `max_wait` por seguridad, luego sigue).
pub fn wait_if_paused(max_wait: std::time::Duration) {
    if !pause_requested() { return; }
    eprintln!("[hud] en pausa (F2 para reanudar)");
    let start = std::time::Instant::now();
    while pause_requested() && start.elapsed() < max_wait {
        std::thread::sleep(std::time::Duration::from_millis(150));
    }
}

/// Quita una pausa vieja al iniciar un run.
pub fn reset() {
    let _ = std::fs::remove_file(dir().join("hud-stop"));
    let _ = std::fs::remove_file(dir().join("hud-pause"));
}
