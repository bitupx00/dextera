//! Sonda de teclado virtual: abre su propia terminal, la enfoca, teclea y lee
//! de vuelta. Variantes: --slow (roundtrip + 80 ms entre presión y suelta).
use anyhow::{Context as _, Result};
use std::io::Write as _;
use std::os::fd::{AsFd, OwnedFd};
use std::time::Duration;
use wayland_client::protocol::wl_keyboard::KeyState;
use dextera_hands::{Session, hyprland::Hyprland};

fn keymap_text() -> String {
    "xkb_keymap {\n xkb_keycodes { include \"evdev\" };\n xkb_types { include \"complete\" };\n xkb_compat { include \"complete\" };\n xkb_symbols { include \"pc+us\" };\n };\n".to_string()
}

fn main() -> Result<()> {
    let slow = std::env::args().any(|a| a == "--slow");
    let text = std::env::args().find_map(|a| a.strip_prefix("--text=").map(str::to_string)).unwrap_or_else(|| "abc".into());
    let pid = std::process::id();
    let title = format!("dextera-kbprobe-{pid}");
    let file = format!("/tmp/dextera/kbprobe-{pid}.txt");
    let _ = std::fs::remove_file(&file);
    let hypr = Hyprland::connect()?;
    hypr.exec_cmd(&format!("alacritty -T '{title}' -e sh -c 'read line; printf %s \"$line\" > \"{file}\"; sleep 20'"))?;
    let mut win = None;
    for _ in 0..20 { std::thread::sleep(Duration::from_millis(250)); win = hypr.find_client(Some("alacritty"), Some(&title), None)?; if win.is_some() { break; } }
    let win = win.context("terminal de sonda no apareció")?;
    std::thread::sleep(Duration::from_millis(500));
    hypr.focus_window(&win)?;
    std::thread::sleep(Duration::from_millis(400));
    let active = hypr.active_window()?.map(|a| a.title).unwrap_or_default();
    println!("foco actual: {active:?} (esperaba {title:?})");

    let mut s = Session::connect()?;
    let mgr = s.state.kb_manager.clone().context("kb manager")?;
    let qh = s.queue.handle();
    let seat = s.state.seat.clone().context("seat")?;
    let kb = mgr.create_virtual_keyboard(&seat, &qh, ());
    let txt = keymap_text();
    let name = std::ffi::CString::new("dextera-km")?;
    let fd: OwnedFd = rustix::fs::memfd_create(&name, rustix::fs::MemfdFlags::CLOEXEC)?;
    { let mut f = std::fs::File::from(fd.try_clone()?); f.write_all(txt.as_bytes())?; }
    let _fd_alive = fd;
    kb.keymap(1, _fd_alive.as_fd(), txt.len() as u32);
    kb.modifiers(0, 0, 0, 0);
    s.roundtrip()?;
    std::thread::sleep(Duration::from_millis(400));
    println!("keymap enviado; tecleando {text:?} ({})", if slow { "lento" } else { "rápido" });
    let off: i32 = std::env::args().find_map(|a| a.strip_prefix("--offset=").and_then(|v| v.parse().ok())).unwrap_or(0);
    let code_of = move |c: char| -> u32 { let base = match c { 'a' => 38, 'b' => 56, 'c' => 54, _ => 0 }; ((base as i32) + off) as u32 };
    let mut t = 1000u32;
    for c in text.chars() {
        let code = code_of(c);
        if code == 0 { continue; }
        kb.key(t, code, KeyState::Pressed as u32);
        let _ = s.conn.flush();
        if slow { s.roundtrip()?; }
        std::thread::sleep(if slow { Duration::from_millis(80) } else { Duration::from_millis(12) });
        kb.key(t + 1, code, KeyState::Released as u32);
        let _ = s.conn.flush();
        if slow { s.roundtrip()?; }
        std::thread::sleep(Duration::from_millis(40));
        t += 2;
    }
    kb.key(t, (36i32 + off) as u32, KeyState::Pressed as u32);
    kb.key(t + 1, (36i32 + off) as u32, KeyState::Released as u32);
    let _ = s.conn.flush();
    s.roundtrip()?;
    let mut got = None;
    for _ in 0..20 { std::thread::sleep(Duration::from_millis(150)); if let Ok(g) = std::fs::read_to_string(&file) { got = Some(g); break; } }
    println!("RECIBIDO: {:?}", got);
    if let Some(c) = hypr.find_client(Some("alacritty"), Some(&title), None)? { hypr.close_window(&c)?; }
    let _ = std::fs::remove_file(&file);
    kb.destroy();
    match got { Some(g) if g == text => { println!("SONDA TECLADO OK"); Ok(()) }, _ => anyhow::bail!("sonda teclado: FALLO") }
}
