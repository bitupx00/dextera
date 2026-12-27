//! Teclado virtual `zwp_virtual_keyboard_v1` con keymap xkb propio.
//!
//! Estrategia (la misma que wtype): enviar un keymap "pc+us" y traducir cada
//! carácter a keycode + nivel. Para caracteres fuera del keymap se reenvía un
//! keymap con una tecla dedicada (`<DXTR>` = código 255) que porta el keysym.

use crate::{Session, WlState};
use anyhow::{Context as _, Result, bail};
use std::io::Write as _;
use std::os::fd::AsFd;
use wayland_client::{Connection, Dispatch, QueueHandle};
use wayland_protocols_misc::zwp_virtual_keyboard_v1::client::zwp_virtual_keyboard_v1::{
    self as vkb, ZwpVirtualKeyboardV1,
};
use xkbcommon::xkb::{self, Context, Keymap};

impl Dispatch<ZwpVirtualKeyboardV1, ()> for WlState {
    fn event(_: &mut Self, _: &ZwpVirtualKeyboardV1, _: vkb::Event, _: &(), _: &Connection, _: &QueueHandle<Self>) {}
}

const MOD_SHIFT: u32 = 1;
const MOD_CAPS: u32 = 2;
const MOD_CTRL: u32 = 4;
const MOD_ALT: u32 = 8;
const MOD_LOGO: u32 = 64;
/// evdev+8 numbering = 255 (sin uso en teclados reales): tecla portante de keysyms
const DXTR_CODE: u32 = 255;

/// Offset a restar del keycode xkb al enviar: -8 en Hyprland (evdev), 0 en el resto.
pub fn keycode_offset() -> i32 {
    if let Ok(v) = std::env::var("DEXTERA_KEYCODE_OFFSET") {
        return v.parse().unwrap_or(0);
    }
    let hypr = std::env::var("HYPRLAND_INSTANCE_SIGNATURE").map(|v| !v.trim().is_empty()).unwrap_or(false)
        || std::env::var("XDG_CURRENT_DESKTOP").map(|v| v.eq_ignore_ascii_case("Hyprland")).unwrap_or(false);
    if hypr { -8 } else { 0 }
}

fn now_ms() -> u32 {
    std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map(|d| d.as_millis() as u32).unwrap_or(0)
}

fn keymap_text(extra_sym: Option<&str>) -> String {
    match extra_sym {
        Some(s) => format!(
            "xkb_keymap {{\n xkb_keycodes {{ include \"evdev\" <DXTR> = {DXTR_CODE}; }};\n \
             xkb_types {{ include \"complete\" }};\n xkb_compat {{ include \"complete\" }};\n \
             xkb_symbols {{ include \"pc+us\" key <DXTR> {{ [ {s} ] }}; }};\n }};\n"
        ),
        None => "xkb_keymap {\n xkb_keycodes { include \"evdev\" };\n xkb_types { include \"complete\" };\n xkb_compat { include \"complete\" };\n xkb_symbols { include \"pc+us\" };\n };\n".to_string(),
    }
}

fn compile(text: &str) -> Result<Keymap> {
    let ctx = Context::new(xkb::CONTEXT_NO_FLAGS);
    Keymap::new_from_string(&ctx, text.to_string(), xkb::KEYMAP_FORMAT_TEXT_V1, xkb::ffi::XKB_KEYMAP_COMPILE_NO_FLAGS)
        .context("no pude compilar el keymap xkb")
}

pub struct Keyboard {
    kb: ZwpVirtualKeyboardV1,
    conn: Connection,
    /// Hyprland 0.57 interpreta el keycode del protocolo como evdev puro (xkb = evdev + 8).
    /// Otros compositores usan el keycode xkb tal cual. Ajustable por DEXTERA_KEYCODE_OFFSET.
    offset: i32,
    keymap: Keymap,
    /// keysym que hoy carga la tecla DXTR (si se ha reenviado keymap)
    dxtr_sym: Option<xkb::Keysym>,
}

impl Keyboard {
    pub fn new(session: &mut Session) -> Result<Self> {
        let mgr = session.state.kb_manager.clone().context("el compositor no ofrece zwp_virtual_keyboard_manager_v1")?;
        let seat = session.state.seat.clone().context("no hay wl_seat")?;
        let kb = mgr.create_virtual_keyboard(&seat, &session.queue.handle(), ());
        let text = keymap_text(None);
        let keymap = compile(&text)?;
        Self::send_keymap(&kb, &text)?;
        session.roundtrip()?;
        Ok(Self { kb, conn: session.conn.clone(), offset: keycode_offset(), keymap, dxtr_sym: None })
    }

    fn send_keymap(kb: &ZwpVirtualKeyboardV1, text: &str) -> Result<()> {
        let name = std::ffi::CString::new("dextera-keymap")?;
        let fd = rustix::fs::memfd_create(&name, rustix::fs::MemfdFlags::CLOEXEC)?;
        let mut f = std::fs::File::from(fd);
        f.write_all(text.as_bytes())?;
        f.flush()?;
        kb.keymap(xkb::KEYMAP_FORMAT_TEXT_V1, f.as_fd(), text.len() as u32);
        kb.modifiers(0, 0, 0, 0);
        Ok(())
    }

    fn press_code(&mut self, code: u32, mods: u32) {
        if mods != 0 {
            self.kb.modifiers(mods, 0, 0, 0);
        }
        let t = now_ms();
        let evdev = (code as i32 + self.offset).max(0) as u32;
        self.kb.key(t, evdev, 1);
        let _ = self.conn.flush();
        std::thread::sleep(std::time::Duration::from_millis(12));
        self.kb.key(t, evdev, 0);
        if mods != 0 {
            self.kb.modifiers(0, 0, 0, 0);
        }
        let _ = self.conn.flush();
    }

    /// Busca (keycode, nivel) para un keysym en el keymap actual.
    fn find_sym(&self, sym: xkb::Keysym) -> Option<(u32, u32)> {
        let (lo, hi) = (u32::from(u16::from(self.keymap.min_keycode())), u32::from(u16::from(self.keymap.max_keycode())));
        for code in lo..=hi {
            let kc = xkb::Keycode::from(code as u16);
            let levels = self.keymap.num_levels_for_key(kc, 0).min(8);
            for level in 0..levels {
                if self.keymap.key_get_syms_by_level(kc, 0, level).contains(&sym) {
                    return Some((code, level));
                }
            }
        }
        None
    }

    /// Envía `sym` con la tecla DXTR (rekeymap + pulsación).
    fn press_via_dxtr(&mut self, sym: xkb::Keysym) -> Result<()> {
        if self.dxtr_sym != Some(sym) {
            let name = xkb::keysym_get_name(sym);
            let text = keymap_text(Some(&name));
            let km = compile(&text).with_context(|| format!("keymap con {name}"))?;
            Self::send_keymap(&self.kb, &text)?;
            self.keymap = km;
            self.dxtr_sym = Some(sym);
        }
        self.press_code(DXTR_CODE, 0);
        Ok(())
    }

    fn key_down_up(&mut self, sym: xkb::Keysym, extra_mods: u32) -> Result<()> {
        match self.find_sym(sym) {
            Some((code, level)) => {
                if std::env::var("DEXTERA_KB_TRACE").is_ok() {
                    eprintln!("keysym {:#x} ({}) -> code {code} nivel {level}", u32::from(sym), xkb::keysym_get_name(sym));
                }
                let shift = if level % 2 == 1 { MOD_SHIFT } else { 0 };
                self.press_code(code, extra_mods | shift);
                Ok(())
            }
            None => {
                if extra_mods != 0 {
                    self.kb.modifiers(extra_mods, 0, 0, 0);
                }
                let r = self.press_via_dxtr(sym);
                if extra_mods != 0 {
                    self.kb.modifiers(0, 0, 0, 0);
                }
                r
            }
        }
    }

    /// Escribe texto como si se tecleara (una pulsación por carácter).
    pub fn type_text(&mut self, text: &str, delay_ms: u64) -> Result<()> {
        for ch in text.chars() {
            let sym = xkb::Keysym::from_char(ch);
            self.key_down_up(sym, 0)?;
            std::thread::sleep(std::time::Duration::from_millis(delay_ms));
        }
        Ok(())
    }

    /// Pulsa una tecla o combinación: "Return", "Escape", "ctrl+shift+t", "super".
    pub fn key(&mut self, combo: &str) -> Result<()> {
        let parts: Vec<&str> = combo.split('+').map(|s| s.trim()).filter(|s| !s.is_empty()).collect();
        let Some((last, mods)) = parts.split_last() else { bail!("combinación vacía") };
        let mut mask = 0u32;
        for m in mods {
            mask |= match m.to_ascii_lowercase().as_str() {
                "ctrl" | "control" => MOD_CTRL,
                "shift" => MOD_SHIFT,
                "alt" | "option" => MOD_ALT,
                "super" | "meta" | "win" | "logo" => MOD_LOGO,
                "capslock" | "caps" => MOD_CAPS,
                other => bail!("modificador desconocido: {other}"),
            };
        }
        let lookup = |n: &str| u32::from(xkb::keysym_from_name(n, 0)) != 0;
        let name = if lookup(last) { last } else {
            let alt = match last.to_ascii_lowercase().as_str() {
                "enter" => "Return", "esc" => "Escape", "windows" => "Super_L", "del" => "Delete",
                "ins" => "Insert", "pgup" => "Prior", "pgdn" => "Next", "cmd" => "Super_L", _ => last,
            };
            if !lookup(alt) {
                bail!("tecla desconocida: {last}");
            }
            alt
        };
        self.key_down_up(xkb::keysym_from_name(name, 0), mask)
    }
}

impl Drop for Keyboard {
    fn drop(&mut self) {
        self.kb.destroy();
    }
}
