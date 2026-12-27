//! Pruebas reales de las manos sobre el escritorio actual (seguras: usan una
//! terminal propia con título único y la cierran al terminar).
//!
//! `cargo run -p dextera-hands --bin hands-test`

use anyhow::{Context as _, Result, bail};
use std::time::Duration;
use dextera_hands::{Session, capture, hyprland::Hyprland, keyboard::Keyboard, pointer::{Pointer, BTN_LEFT}};

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if args.iter().any(|a| a == "--skip-typing") {
        std::env::set_var("DEXTERA_SKIP_TYPING", "1");
    }
    match run() {
        Ok(n) => println!("\nHANDS-TEST OK: {n}/6 pruebas reales pasaron"),
        Err(e) => {
            eprintln!("\nHANDS-TEST FALLO: {e:#}");
            std::process::exit(1);
        }
    }
}

fn run() -> Result<u32> {
    let mut passed = 0;
    let mut fails: Vec<String> = Vec::new();

    macro_rules! test {
        ($name:expr, $body:block) => {{
            print!("[ ] {} ... ", $name);
            use std::io::Write as _; std::io::stdout().flush().ok();
            match (|| -> Result<()> { { $body }; Ok(()) })() {
                Ok(()) => { println!("ok"); passed += 1; }
                Err(e) => { println!("FALLO: {e:#}"); fails.push($name.to_string()); }
            }
        }};
    }

    let mut session = Session::connect().context("sesión Wayland")?;
    let hypr = Hyprland::connect().context("IPC Hyprland")?;
    let (ox, oy, ew, eh) = hypr.layout_bounds()?;
    let mon = hypr.focused_monitor()?;
    println!(
        "sesión: outputs={:?} | Hyprland {:?} lua_api={} | layout {:?} | monitor con foco {} {}x{}",
        session.output_names(), hypr.api_version(), hypr.lua_api(), (ox, oy, ew, eh), mon.name, mon.width, mon.height
    );

    // ventana de pruebas: terminal propia que escribe lo tecleado a un archivo
    let title = format!("dextera-hands-test-{}", std::process::id());
    let kb_file = format!("/tmp/dextera-kb-{}.txt", std::process::id());
    let _ = std::fs::remove_file(&kb_file);
    let cmd = format!("alacritty -T '{title}' -e sh -c 'read line; printf %s \"$line\" > \"{kb_file}\"; sleep 30'");
    hypr.exec_cmd(&cmd)?;
    let mut win = None;
    for _ in 0..20 {
        std::thread::sleep(Duration::from_millis(300));
        win = hypr.find_client(Some("alacritty"), Some(&title), None)?;
        if win.is_some() { break; }
    }
    let win = win.context("no apareció la terminal de pruebas (¿alacritty instalado?)")?;
    println!("ventana de pruebas: class={} title={:?} at={:?} size={:?}", win.klass, win.title, win.at, win.size);

    test!("1. sesión Wayland: globals (puntero, teclado, screencopy, seat)", {
        anyhow::ensure!(session.state.vp_manager.is_some(), "sin zwlr_virtual_pointer_manager_v1");
        anyhow::ensure!(session.state.kb_manager.is_some(), "sin zwp_virtual_keyboard_manager_v1");
        anyhow::ensure!(session.state.sc_manager.is_some(), "sin zwlr_screencopy_manager_v1");
        anyhow::ensure!(session.state.seat.is_some(), "sin wl_seat");
        anyhow::ensure!(!session.state.outputs.is_empty(), "sin outputs");
    });

    let mut ptr = Pointer::new(&mut session)?;
    test!("2. puntero: mover a un punto y verificar con el cursor real del compositor", {
        let (x, y) = (ox + 300, oy + 300);
        ptr.move_to(x, y, ew, eh)?;
        std::thread::sleep(Duration::from_millis(150));
        let (cx, cy) = hypr.cursor_pos()?;
        anyhow::ensure!((cx - x).abs() <= 3 && (cy - y).abs() <= 3, "cursor en ({cx},{cy}), esperaba ({x},{y})");
    });

    test!("3. puntero: clic y arrastre sin errores", {
        let (cx, cy) = win.center();
        ptr.click(cx, cy, ew, eh, BTN_LEFT)?;
        ptr.drag(cx - 40, cy, cx + 40, cy, ew, eh, 8)?;
        ptr.scroll(0.0, 1.0)?;
        ptr.scroll(0.0, -1.0)?;
    });

    test!("4. teclado: escribir texto en la terminal y leerlo de vuelta", {
        if std::env::var("DEXTERA_SKIP_TYPING").is_ok() { bail!("omitido por --skip-typing"); }
        hypr.focus_window(&win)?;
        std::thread::sleep(Duration::from_millis(300));
        let mut kb = Keyboard::new(&mut session)?;
        let msg = std::env::var("DEXTERA_KB_TEXT").unwrap_or_else(|_| format!("dextera-rust-ok-ñáé-{}", std::process::id() % 1000));
        eprintln!("      tecleando {msg:?}");
        kb.type_text(&msg, 25)?;
        kb.key("Return")?;
        let mut got = None;
        for _ in 0..20 {
            std::thread::sleep(Duration::from_millis(150));
            if let Ok(s) = std::fs::read_to_string(&kb_file) { got = Some(s); break; }
        }
        let got = got.context("la terminal no recibió el texto tecleado")?;
        anyhow::ensure!(got == msg, "texto recibido {got:?} != {msg:?}");
    });

    test!("5. ventanas: redimensionar manteniendo la esquina, mover, flotar, enfocar", {
        hypr.float_window(&win, true)?;
        std::thread::sleep(Duration::from_millis(300));
        let c = hypr.find_client(Some("alacritty"), Some(&title), None)?.context("ventana perdida")?;
        hypr.move_window_to(&c, ox + 100, oy + 120)?;
        std::thread::sleep(Duration::from_millis(300));
        let c = hypr.find_client(Some("alacritty"), Some(&title), None)?.context("ventana perdida")?;
        hypr.resize_window_to(&c, 700, 420)?;
        std::thread::sleep(Duration::from_millis(350));
        let d = hypr.find_client(Some("alacritty"), Some(&title), None)?.context("ventana perdida")?;
        anyhow::ensure!(d.floating, "no quedó flotante");
        anyhow::ensure!((d.at[0] - c.at[0]).abs() <= 2 && (d.at[1] - c.at[1]).abs() <= 2, "esquina se movió: {:?} -> {:?}", c.at, d.at);
        anyhow::ensure!((d.size[0] - 700).abs() <= 4 && (d.size[1] - 420).abs() <= 4, "tamaño {:?}", d.size);
        let front = hypr.ensure_front(Some("alacritty"), Some(&title))?;
        anyhow::ensure!(front, "ensure_front no trajo la ventana al frente");
    });

    test!("6. captura: screencopy del monitor con foco (dimensiones exactas y contenido no vacío)", {
        let out = session.output(&mon.name).with_context(|| format!("output wl '{}' no encontrado", mon.name))?.proxy.clone();
        let img = capture::capture_output(&mut session, &out)?;
        anyhow::ensure!(img.width() as i32 == mon.width && img.height() as i32 == mon.height, "captura {}x{} != monitor {}x{}", img.width(), img.height(), mon.width, mon.height);
        let sample: Vec<u8> = img.pixels().step_by((img.width() * img.height() / 4000).max(1) as usize).map(|p| p[0]).collect();
        let distinct = sample.iter().collect::<std::collections::HashSet<_>>().len();
        anyhow::ensure!(distinct > 3, "captura plana (solo {distinct} tonos de rojo)");
        let path = "/tmp/dextera/hands-test-capture.png";
        std::fs::create_dir_all("/tmp/dextera")?;
        img.save(path).ok();
        println!("      captura: {}x{} -> {path}", img.width(), img.height());
    });

    // limpieza: cerrar SOLO la ventana de pruebas
    if let Some(c) = hypr.find_client(Some("alacritty"), Some(&title), None)? {
        hypr.close_window(&c)?;
    }
    let _ = std::fs::remove_file(&kb_file);
    if !fails.is_empty() { bail!("fallaron: {}", fails.join(", ")); }
    Ok(passed)
}
