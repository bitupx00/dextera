//! IPC con Hyprland por su socket Unix (sin depender del binario `hyprctl`).
//!
//! Dos generaciones de API: >= 0.57 despacha en Lua (`hl.dsp.window.close({...})`),
//! <= 0.56 con dispatchers clásicos. La detección es automática por `version`.

use anyhow::{Context as _, Result, bail};
use serde::Deserialize;
use serde_json::Value;
use std::io::{Read as _, Write as _};
use std::os::unix::net::UnixStream;
use std::path::PathBuf;
use std::time::Duration;

#[derive(Debug, Clone, Deserialize, Default)]
pub struct Client {
    pub address: String,
    #[serde(default)]
    pub pid: i64,
    #[serde(rename = "class", default)]
    pub klass: String,
    #[serde(default)]
    pub title: String,
    #[serde(default)]
    pub at: [i32; 2],
    #[serde(default)]
    pub size: [i32; 2],
    #[serde(default)]
    pub workspace: Value,
    #[serde(default)]
    pub monitor: i64,
    #[serde(default)]
    pub floating: bool,
    #[serde(default)]
    pub pinned: bool,
    #[serde(default)]
    pub fullscreen: i64,
    #[serde(default)]
    pub mapped: Option<bool>,
    #[serde(default)]
    pub hidden: bool,
}

impl Client {
    pub fn workspace_name(&self) -> String {
        self.workspace.get("name").and_then(Value::as_str).unwrap_or("?").to_string()
    }
    pub fn center(&self) -> (i32, i32) {
        (self.at[0] + self.size[0] / 2, self.at[1] + self.size[1] / 2)
    }
}

#[derive(Debug, Clone, Deserialize, Default)]
pub struct Monitor {
    pub name: String,
    #[serde(default)]
    pub x: i32,
    #[serde(default)]
    pub y: i32,
    #[serde(default)]
    pub width: i32,
    #[serde(default)]
    pub height: i32,
    #[serde(default)]
    pub scale: f64,
    #[serde(default)]
    pub focused: bool,
}

/// Extrae el primer "N.M(.K)" de `text` → (N, M).
fn parse_triplet(text: &str) -> Option<(u32, u32)> {
    let bytes = text.as_bytes();
    let mut i = 0;
    while i < bytes.len() {
        if bytes[i].is_ascii_digit() {
            let start = i;
            while i < bytes.len() && bytes[i].is_ascii_digit() { i += 1; }
            if i < bytes.len() && bytes[i] == b'.' {
                let maj: u32 = text[start..i].parse().ok()?;
                let s2 = i + 1;
                let mut j = s2;
                while j < bytes.len() && bytes[j].is_ascii_digit() { j += 1; }
                if j > s2 {
                    let min: u32 = text[s2..j].parse().ok()?;
                    // debe parecer una versión: siguiente char no es un dígito ni letra
                    if j >= bytes.len() || !(bytes[j].is_ascii_alphanumeric() || bytes[j] == b'.') || bytes[j] == b'.' {
                        return Some((maj, min));
                    }
                }
            }
        } else {
            i += 1;
        }
    }
    None
}

#[derive(Debug, Clone)]
pub struct Hyprland {
    sig: String,
    lua_api: bool,
    version: (u32, u32),
}

fn find_signature() -> String {
    if let Ok(s) = std::env::var("HYPRLAND_INSTANCE_SIGNATURE") {
        let s = s.trim().to_string();
        if !s.is_empty() {
            return s;
        }
    }
    // sesiones lanzadas por uwsm/systemd: la firma vive en el user manager
    if let Ok(out) = std::process::Command::new("systemctl").args(["--user", "show-environment"]).output() {
        for line in String::from_utf8_lossy(&out.stdout).lines() {
            if let Some(v) = line.strip_prefix("HYPRLAND_INSTANCE_SIGNATURE=") {
                let v = v.trim().to_string();
                if !v.is_empty() {
                    return v;
                }
            }
        }
    }
    let xdg = std::env::var("XDG_RUNTIME_DIR").unwrap_or_else(|_| format!("/run/user/{}", rustix::process::getuid().as_raw()));
    // Hyprland >= 0.57 usa $XDG_RUNTIME_DIR/hypr/<sig>; versiones previas hyprland/<sig>
    let base = ["hypr", "hyprland"].iter().map(|d| PathBuf::from(&xdg).join(d)).find(|p| p.is_dir());
    if let Some(base) = base {
        if let Ok(rd) = std::fs::read_dir(&base) {
        let mut cands: Vec<_> = rd.flatten().filter(|e| e.path().join(".socket.sock").exists()).collect();
        cands.sort_by_key(|e| e.file_name());
        if let Some(e) = cands.pop() {
            return e.file_name().to_string_lossy().to_string();
        }
        }
    }
    String::new()
}

impl Hyprland {
    pub fn connect() -> Result<Self> {
        let sig = find_signature();
        if sig.is_empty() {
            bail!("Hyprland no detectado (sin HYPRLAND_INSTANCE_SIGNATURE ni socket en $XDG_RUNTIME_DIR/hyprland)");
        }
        let h = Hyprland { sig, lua_api: false, version: (0, 0) };
        let (maj, min) = h.parse_version()?;
        Ok(Hyprland { sig: h.sig, lua_api: (maj, min) >= (0, 57), version: (maj, min) })
    }

    fn socket_path(&self) -> PathBuf {
        let xdg = std::env::var("XDG_RUNTIME_DIR").unwrap_or_else(|_| format!("/run/user/{}", rustix::process::getuid().as_raw()));
        let p = PathBuf::from(&xdg).join("hypr").join(&self.sig).join(".socket.sock");
        if p.exists() { return p; }
        PathBuf::from(xdg).join("hyprland").join(&self.sig).join(".socket.sock")
    }

    /// Comando crudo por el socket (ej. "j/clients", "dispatch focus ...").
    pub fn cmd(&self, cmd: &str) -> Result<String> {
        let mut s = UnixStream::connect(self.socket_path()).context("no pude conectar al socket IPC de Hyprland")?;
        s.set_read_timeout(Some(Duration::from_secs(10)))?;
        // Hyprland >= 0.57 rechaza pedidos con salto de linea final ("unknown request")
        s.write_all(cmd.as_bytes())?;
        let mut out = String::new();
        s.read_to_string(&mut out)?;
        Ok(out)
    }

    pub fn json(&self, query: &str) -> Result<Value> {
        let out = self.cmd(&format!("j/{query}"))?;
        serde_json::from_str(&out).with_context(|| format!("respuesta no-JSON de {query}"))
    }

    /// Versión (mayor, menor) tolerante a los distintos formatos de `version`:
    /// "Hyprland, built from branch v0.57.2 at commit ...", "Tag: v0.57.2, commits: N",
    /// o "Hyprland 0.57.2 ...".
    fn parse_version(&self) -> Result<(u32, u32)> {
        // el socket no conoce "version" en 0.57: hyprctl lo resuelve localmente
        let mut out = String::new();
        if let Ok(o) = std::process::Command::new("hyprctl").args(["version"]).env("HYPRLAND_INSTANCE_SIGNATURE", &self.sig).output() {
            out = String::from_utf8_lossy(&o.stdout).to_string();
        }
        if out.trim().is_empty() {
            out = self.cmd("version").unwrap_or_default();
        }
        if out.trim().is_empty() || out.contains("unknown request") {
            // sin fuente de versión: asumir API Lua (Hyprland >= 0.57, actual)
            return Ok((0, 57));
        }
        for marker in ["Tag: v", "Tag:", "branch v", "branch ", "Hyprland "] {
            if let Some(pos) = out.find(marker) {
                if let Some(v) = parse_triplet(&out[pos + marker.len()..]) {
                    return Ok(v);
                }
            }
        }
        if let Some(v) = parse_triplet(&out) {
            return Ok(v);
        }
        bail!("no pude parsear la versión de Hyprland: {out:?}");
    }

    pub fn api_version(&self) -> (u32, u32) {
        self.version
    }
    pub fn lua_api(&self) -> bool {
        self.lua_api
    }

    // ------------------------------------------------------------------ queries
    pub fn clients(&self) -> Result<Vec<Client>> {
        let v = self.json("clients")?;
        let mut out = Vec::new();
        for c in v.as_array().cloned().unwrap_or_default() {
            let c: Client = serde_json::from_value(c)?;
            if c.mapped == Some(false) {
                continue;
            }
            out.push(c);
        }
        Ok(out)
    }

    pub fn monitors(&self) -> Result<Vec<Monitor>> {
        let v = self.json("monitors")?;
        Ok(v.as_array().cloned().unwrap_or_default().iter().cloned().filter_map(|m| serde_json::from_value(m).ok()).collect())
    }

    pub fn focused_monitor(&self) -> Result<Monitor> {
        self.monitors()?.into_iter().find(|m| m.focused).context("ningún monitor con foco")
    }

    pub fn monitor_by_name(&self, name: &str) -> Result<Monitor> {
        self.monitors()?.into_iter().find(|m| m.name == name).with_context(|| format!("monitor {name} no existe"))
    }

    /// BBox completo del layout: (min_x, min_y, ancho, alto).
    pub fn layout_bounds(&self) -> Result<(i32, i32, i32, i32)> {
        let ms = self.monitors()?;
        if ms.is_empty() {
            bail!("sin monitores");
        }
        let min_x = ms.iter().map(|m| m.x).min().unwrap_or(0);
        let min_y = ms.iter().map(|m| m.y).min().unwrap_or(0);
        let w = ms.iter().map(|m| m.x + m.width).max().unwrap_or(0) - min_x;
        let h = ms.iter().map(|m| m.y + m.height).max().unwrap_or(0) - min_y;
        Ok((min_x, min_y, w, h))
    }

    pub fn active_window(&self) -> Result<Option<Client>> {
        let v = self.json("activewindow")?;
        if v.get("address").is_none() {
            return Ok(None);
        }
        Ok(Some(serde_json::from_value(v)?))
    }

    pub fn cursor_pos(&self) -> Result<(i32, i32)> {
        let out = self.cmd("cursorpos")?;
        let mut it = out.trim().split(|c: char| !c.is_ascii_digit() && c != '-').filter(|s| !s.is_empty());
        let x: i32 = it.next().unwrap_or("0").parse().unwrap_or(0);
        let y: i32 = it.next().unwrap_or("0").parse().unwrap_or(0);
        Ok((x, y))
    }

    /// Ventana por clase / título / dirección (todos los presentes deben coincidir).
    pub fn find_client(&self, klass: Option<&str>, title: Option<&str>, address: Option<&str>) -> Result<Option<Client>> {
        if klass.is_none() && title.is_none() && address.is_none() {
            return Ok(None);
        }
        for c in self.clients()? {
            if let Some(k) = klass {
                if !c.klass.to_lowercase().contains(&k.to_lowercase()) {
                    continue;
                }
            }
            if let Some(t) = title {
                if !c.title.to_lowercase().contains(&t.to_lowercase()) {
                    continue;
                }
            }
            if let Some(a) = address {
                if c.address != a {
                    continue;
                }
            }
            return Ok(Some(c));
        }
        Ok(None)
    }

    // ------------------------------------------------------------------ dispatch
    fn lua_value(v: &Value) -> String {
        match v {
            Value::Bool(b) => b.to_string(),
            Value::Number(n) => n.to_string(),
            Value::Null => "nil".into(),
            Value::String(s) => format!("\"{}\"", s.replace('\\', "\\\\").replace('"', "\\\"")),
            other => format!("\"{}\"", other.to_string().replace('\\', "\\\\").replace('"', "\\\"")),
        }
    }

    /// `name` lógico de manos ("window.close", "focus", "exec_cmd", "cursor.move"…).
    pub fn dispatch(&self, name: &str, args: &[(&str, Value)]) -> Result<String> {
        let cmd = if self.lua_api {
            if name == "exec_cmd" || name == "exec_raw" {
                let val = args.iter().find(|(k, _)| *k == "command" || *k == "cmd").map(|(_, v)| v).cloned().unwrap_or(Value::String(String::new()));
                format!("hl.dsp.{name}({})", Self::lua_value(&val))
            } else {
                let table = args.iter().map(|(k, v)| format!("{k}={}", Self::lua_value(v))).collect::<Vec<_>>().join(", ");
                format!("hl.dsp.{}({{{}}})", name.replace('.', "."), table)
            }
        } else {
            self.classic_command(name, args)?
        };
        let out = self.cmd(&format!("dispatch {cmd}"))?;
        let t = out.trim().to_lowercase();
        if t.starts_with("error") || t.starts_with("invalid") {
            bail!("dispatch {name} -> {}", out.trim().chars().take(300).collect::<String>())
        }
        Ok(out.trim().to_string())
    }

    fn selector(args: &[(&str, Value)]) -> String {
        for (k, v) in args {
            match *k {
                "window" => return v.as_str().unwrap_or_default().to_string(),
                "pid" => return format!("pid:{v}"),
                "class" => return format!("class:{}", v.as_str().unwrap_or_default()),
                "title" => return format!("title:{}", v.as_str().unwrap_or_default()),
                _ => {}
            }
        }
        "activewindow".into()
    }

    fn classic_command(&self, name: &str, args: &[(&str, Value)]) -> Result<String> {
        let sel = Self::selector(args);
        let x = args.iter().find(|(k, _)| *k == "x").map(|(_, v)| v.as_i64().unwrap_or(0)).unwrap_or(0);
        let y = args.iter().find(|(k, _)| *k == "y").map(|(_, v)| v.as_i64().unwrap_or(0)).unwrap_or(0);
        let ws = args.iter().find(|(k, _)| *k == "workspace").map(|(_, v)| v.as_str().unwrap_or("1").to_string()).unwrap_or_else(|| "1".into());
        let cmd = args.iter().find(|(k, _)| *k == "command" || *k == "cmd").map(|(_, v)| v.as_str().unwrap_or_default().to_string()).unwrap_or_default();
        let s = match name {
            "window.close" => format!("closewindow {sel}"),
            "window.kill" => format!("killwindow {sel}"),
            "window.float" => format!("togglefloating {sel}"),
            "window.center" => format!("centerwindow {sel}"),
            "window.move" => format!("movewindowpixel exact {x},{y},{sel}"),
            "window.resize" => format!("resizewindowpixel exact {x},{y},{sel}"),
            "focus" => {
                if args.iter().any(|(k, _)| *k == "window") {
                    format!("focuswindow {sel}")
                } else {
                    format!("workspace {ws}")
                }
            }
            "cursor.move" => format!("movecursor {x} {y}"),
            "workspace" => format!("workspace {ws}"),
            "exec_cmd" => format!("exec {cmd}"),
            "exit" => "exit".to_string(),
            other => bail!("dispatcher sin traducción clásica: {other}"),
        };
        Ok(s)
    }

    // ------------------------------------------------------------------ acciones
    pub fn exec_cmd(&self, command: &str) -> Result<()> {
        self.dispatch("exec_cmd", &[("command", Value::String(command.into()))])?;
        Ok(())
    }

    pub fn notify(&self, text: &str, ms: u32) -> Result<()> {
        let _ = self.cmd(&format!("notify send {ms} 0 \"{}\"", text.replace('"', "\\\"")));
        Ok(())
    }

    pub fn close_window(&self, c: &Client) -> Result<()> {
        self.dispatch("window.close", &[("window", Value::String(format!("address:{}", c.address)))])?;
        Ok(())
    }

    pub fn focus_window(&self, c: &Client) -> Result<()> {
        self.dispatch("focus", &[("window", Value::String(format!("address:{}", c.address)))])?;
        Ok(())
    }

    pub fn focus_workspace(&self, ws: &str) -> Result<()> {
        self.dispatch("focus", &[("workspace", Value::String(ws.into()))])?;
        Ok(())
    }

    pub fn move_window_to(&self, c: &Client, x: i32, y: i32) -> Result<()> {
        self.dispatch("window.move", &[("window", Value::String(format!("address:{}", c.address))), ("x", Value::from(x)), ("y", Value::from(y))])?;
        Ok(())
    }

    /// Redimensiona a w×h MANTENIENDO la esquina superior izquierda (resize + recolocar).
    pub fn resize_window_to(&self, c: &Client, w: i32, h: i32) -> Result<()> {
        let pre = self.find_client(None, None, Some(&c.address))?;
        self.dispatch("window.resize", &[("window", Value::String(format!("address:{}", c.address))), ("x", Value::from(w)), ("y", Value::from(h))])?;
        let post = self.find_client(None, None, Some(&c.address))?;
        if let (Some(p), Some(q)) = (pre, post) {
            self.move_window_to(&q, p.at[0], p.at[1])?;
        }
        Ok(())
    }

    pub fn float_window(&self, c: &Client, on: bool) -> Result<()> {
        self.dispatch("window.float", &[("window", Value::String(format!("address:{}", c.address))), ("action", Value::String(if on { "on" } else { "off" }.into()))])?;
        Ok(())
    }

    pub fn move_cursor(&self, x: i32, y: i32) -> Result<()> {
        self.dispatch("cursor.move", &[("x", Value::from(x)), ("y", Value::from(y))])?;
        Ok(())
    }

    /// Pone la ventana objetivo delante y en pantalla; devuelve false si no se logró.
    pub fn ensure_front(&self, klass: Option<&str>, title: Option<&str>) -> Result<bool> {
        let Some(target) = self.find_client(klass, title, None)? else { return Ok(false) };
        if self.active_window()?.map(|a| a.address) == Some(target.address.clone()) {
            return Ok(true);
        }
        self.focus_window(&target)?;
        std::thread::sleep(Duration::from_millis(250));
        for _ in 0..3 {
            if self.active_window()?.map(|a| a.address) == Some(target.address.clone()) {
                return Ok(true);
            }
            self.focus_window(&target)?;
            std::thread::sleep(Duration::from_millis(250));
        }
        Ok(false)
    }
}
