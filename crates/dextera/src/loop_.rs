//! Bucle consciente: percibir → deliberar → actuar → verificar, con memoria,
//! guard de app objetivo, hooks de HUD, eventos para el dashboard y reflección final.

use crate::{hud, supervisor, web};
use anyhow::{Context as _, Result, bail};
use dextera_brain::actions::{self, Action};
use dextera_brain::grid;
use dextera_brain::memory::Memory;
use dextera_brain::prompt;
use dextera_brain::providers::{self, Provider};
use dextera_hands::keyboard::Keyboard;
use dextera_hands::pointer::{Pointer, BTN_LEFT};
use dextera_hands::{Session, capture, hyprland::Hyprland};
use serde_json::{Value, json};
use std::sync::{Arc, Mutex};
use std::time::{Duration, SystemTime, UNIX_EPOCH};

#[derive(Debug, Clone, Default)]
pub struct RunOpts {
    pub region: Option<String>,
    pub target_app: Option<String>,
    pub max_turns: Option<u32>,
    pub yes: bool,
    pub dry_run: bool,
    pub supervise: Option<f64>,
}

fn args_str(a: &Action) -> String { serde_json::to_string(&a.args).unwrap_or_default() }

fn now() -> u64 { SystemTime::now().duration_since(UNIX_EPOCH).map(|d| d.as_secs()).unwrap_or(0) }

/// Región "X,Y,W,H" (coords globales del layout).
fn parse_region(s: Option<&str>, ew: i32, eh: i32) -> (i32, i32, i32, i32) {
    if let Some(s) = s {
        let p: Vec<i32> = s.split(',').filter_map(|x| x.trim().parse().ok()).collect();
        if p.len() == 4 && p[2] > 0 && p[3] > 0 { return (p[0], p[1], p[2], p[3]); }
    }
    (0, 0, ew, eh)
}

/// Monitor que contiene el origen de la región.
fn monitor_for(hypr: &Hyprland, x: i32, y: i32) -> Result<dextera_hands::hyprland::Monitor> {
    for m in hypr.monitors()? {
        if x >= m.x && x < m.x + m.width && y >= m.y && y < m.y + m.height { return Ok(m); }
    }
    hypr.focused_monitor()
}

struct Hands {
    ptr: Pointer,
    kb: Keyboard,
    ew: i32,
    eh: i32,
}

impl Hands {
    fn execute(&mut self, hypr: &Hyprland, a: &Action, yes: bool) -> Result<String> {
        let (ew, eh) = (self.ew, self.eh);
        Ok(match a.kind.as_str() {
            "click" | "double_click" => {
                let (x, y) = (a.get_i64("x").unwrap_or(0) as i32, a.get_i64("y").unwrap_or(0) as i32);
                self.ptr.click(x, y, ew, eh, BTN_LEFT)?;
                if a.kind == "double_click" { std::thread::sleep(Duration::from_millis(80)); self.ptr.click(x, y, ew, eh, BTN_LEFT)?; }
                format!("clic en ({x},{y})")
            }
            "move_cursor" => { let (x, y) = (a.get_i64("x").unwrap_or(0) as i32, a.get_i64("y").unwrap_or(0) as i32); self.ptr.move_to(x, y, ew, eh)?; format!("cursor en ({x},{y})") }
            "scroll" => { let dy = a.get_i64("dy").unwrap_or(0) as f64; self.ptr.scroll(a.get_i64("dx").unwrap_or(0) as f64, dy)?; format!("scroll dy={dy}") }
            "drag" => {
                let g = |k: &str| a.get_i64(k).unwrap_or(0) as i32;
                self.ptr.drag(g("x0"), g("y0"), g("x1"), g("y1"), ew, eh, 12)?;
                format!("arrastre ({},{})->({},{})", g("x0"), g("y0"), g("x1"), g("y1"))
            }
            "type" => { let t = a.get_str("text").unwrap_or(""); self.kb.type_text(t, 12)?; format!("tecleado {t:?}") }
            "key" => { let k = a.get_str("key").unwrap_or(""); self.kb.key(k)?; format!("tecla {k}") }
            "open" => {
                if !yes { bail!("open requiere --yes (acción destructiva)"); }
                let c = a.get_str("command").unwrap_or("");
                hypr.exec_cmd(&format!("sh -c {:+?}", c))?;
                format!("comando lanzado: {c}")
            }
            "window_focus" => { let c = find_window(hypr, a)?.context("ventana no encontrada")?; hypr.focus_window(&c)?; format!("foco en {:?}", c.title) }
            "window_close" => {
                if !yes { bail!("window_close requiere --yes"); }
                let c = find_window(hypr, a)?.context("ventana no encontrada")?;
                if a.get_bool("force") != Some(true) && hypr.active_window()?.map(|w| w.address) != Some(c.address.clone()) { bail!("window_close solo sobre la ventana activa (o force:true)"); }
                hypr.close_window(&c)?; format!("cerrada {:?}", c.title)
            }
            "window_move" => { let c = find_window(hypr, a)?.context("ventana no encontrada")?; hypr.move_window_to(&c, a.get_i64("x").unwrap_or(0) as i32, a.get_i64("y").unwrap_or(0) as i32)?; format!("movida {:?}", c.title) }
            "window_resize" => { let c = find_window(hypr, a)?.context("ventana no encontrada")?; hypr.resize_window_to(&c, a.get_i64("w").unwrap_or(0) as i32, a.get_i64("h").unwrap_or(0) as i32)?; format!("redimensionada {:?}", c.title) }
            "window_float" => { let c = find_window(hypr, a)?.context("ventana no encontrada")?; hypr.float_window(&c, a.get_bool("on").unwrap_or(true))?; format!("float {:?} = {}", c.title, a.get_bool("on").unwrap_or(true)) }
            "window_center" => { let c = find_window(hypr, a)?.context("ventana no encontrada")?; hypr.dispatch("window.center", &[("window", json!(format!("address:{}", c.address)))])?; format!("centrada {:?}", c.title) }
            "workspace" => { let n = a.get_str("name").unwrap_or("1"); hypr.focus_workspace(n)?; format!("workspace {n}") }
            "screenshot" => "captura renovada".into(),
            _ => bail!("acción {} no se ejecuta aquí", a.kind),
        })
    }
}

/// Ventana por "title" / "class" en los args; si no hay selector, la activa.
fn find_window(hypr: &Hyprland, a: &Action) -> Result<Option<dextera_hands::hyprland::Client>> {
    let title = a.get_str("title"); let class = a.get_str("class");
    if title.is_none() && class.is_none() { return Ok(hypr.active_window()?); }
    hypr.find_client(class, title, None)
}

fn windows_json(hypr: &Hyprland) -> Value {
    let list: Vec<Value> = hypr.clients().unwrap_or_default().iter().map(|c| json!({
        "class": c.klass, "title": c.title, "at": c.at, "size": c.size, "workspace": c.workspace_name(),
        "center": [c.at[0] + c.size[0] / 2, c.at[1] + c.size[1] / 2], "floating": c.floating
    })).collect();
    Value::Array(list)
}

/// Nombre de app mencionado en la tarea con manual guardado.
fn manual_for(mem: &Memory, task: &str) -> Option<(String, String)> {
    let dir = mem.dir.join("apps");
    let t = task.to_lowercase();
    if let Ok(rd) = std::fs::read_dir(&dir) {
        for e in rd.flatten() {
            let stem = e.path().file_stem()?.to_string_lossy().to_lowercase();
            if t.contains(&stem) { return Some((stem.clone(), std::fs::read_to_string(e.path()).unwrap_or_default())); }
        }
    }
    None
}

pub fn run(task: &str, opts: &RunOpts) -> Result<()> {
    let cfg = dextera_brain::config::Config::load()?;
    let provider = providers::from_config(&cfg.provider)?;
    let (cfg_dir, rt_dir) = Memory::default_paths();
    let mut mem = Memory::load(&cfg_dir, &rt_dir)?;
    hud::reset();
    let hypr = Hyprland::connect().context("Hyprland IPC")?;
    let (ox, oy, ew, eh) = hypr.layout_bounds()?;
    let (rx, ry, rw, rh) = parse_region(opts.region.as_deref(), ew, eh);
    let mut session = Session::connect()?;
    let mut hands = Hands { ptr: Pointer::new(&mut session)?, kb: Keyboard::new(&mut session)?, ew, eh };
    let _ = (ox, oy);
    let max_turns = opts.max_turns.unwrap_or(60);
    eprintln!("dextera: cerebro={} modelo={} región={rx},{ry},{rw},{rh} objetivo_app={:?} turno_máx={max_turns}{}{}",
        provider.name(), cfg.provider.model, opts.target_app, if opts.dry_run { " [DRY-RUN]" } else { "" },
        if opts.yes { " [--yes]" } else { "" });

    let mut history: Vec<Value> = Vec::new();
    let mut last_shot: Arc<Mutex<Vec<u8>>> = Arc::new(Mutex::new(Vec::new()));
    let mut parse_fails = 0;
    // detector de estancamiento: mismas acción+coords repetidas = micro-bucle
    let mut recent: Vec<String> = Vec::new();
    let mut stall_injections = 0u32;
    let mut finished = false;
    let mut mem_stats = (0usize, 0usize, 0usize);
    let _ = &mut mem_stats;

    let sup_done = Arc::new(std::sync::atomic::AtomicBool::new(false));
    let sup_thread = opts.supervise.map(|iv| supervisor::spawn(task, iv, last_shot.clone(), history_snapshot(), sup_done.clone()));

    for turn in 1..=max_turns {
        if hud::stop_requested() { eprintln!("[hud] detención solicitada"); break; }
        hud::wait_if_paused(Duration::from_secs(3600 * 24));
        // instrucción en vivo del usuario -> nota prioritaria + lección
        if let Some(ins) = mem.take_instruction() {
            eprintln!("[instrucción del usuario] {ins}");
            let msg = format!("INSTRUCCION DEL USUARIO (prioritaria, aplícala ya): {ins}");
            mem.add_note(&msg)?; mem.add_lesson(&msg)?;
        }
        // guard de app objetivo
        if let Some(app) = opts.target_app.as_deref() {
            if !hypr.ensure_front(Some(app), None)? {
                eprintln!("[turno {turn}] ventana objetivo {app:?} no encontrada; espero");
                std::thread::sleep(Duration::from_secs(2));
                continue;
            }
        }
        // percibir
        let mon = monitor_for(&hypr, rx, ry)?;
        let out = session.output(&mon.name).with_context(|| format!("output wl '{}' no encontrado", mon.name))?.proxy.clone();
        let img = capture::capture_output(&mut session, &out)?;
        let crop = crop_region(&img, rx - mon.x, ry - mon.y, rw, rh)?;
        let (gridded, _w, _h, factor) = grid::draw_grid(&crop);
        let jpeg = grid::to_jpeg(&gridded)?;
        *last_shot.lock().unwrap() = jpeg.clone();
        let _ = std::fs::write("/tmp/dextera/last-shot.jpg", &jpeg);

        // deliberar
        let manual = manual_for(&mem, task);
        let system = prompt::system_prompt(task, &mem.lessons, &mem.notes, manual.as_ref().map(|m| m.1.as_str()));
        let windows = windows_json(&hypr);
        let user = prompt::user_prompt(task, turn as usize, &mem.notes, Some(&windows));
        let sys_chars = system.chars().count();
        eprintln!("[turno {turn}] memoria inyectada: {} lecciones, {} notas ({sys_chars} chars){} | captura {}x{} factor {factor}",
            mem.lessons.len(), mem.notes.len(), manual.as_ref().map(|m| format!(" + manual {}", m.0)).unwrap_or_default(), gridded.width(), gridded.height());
        let raw = match provider.decide(&jpeg, &system, &user, &history) {
            Ok(r) => r, Err(e) => { eprintln!("[turno {turn}] error del proveedor: {e:#}"); std::thread::sleep(Duration::from_secs(3)); continue; }
        };
        let Some(action) = actions::parse_action(&raw) else {
            parse_fails += 1;
            eprintln!("[turno {turn}] el modelo no devolvió JSON de acción válido: {:?}", raw.chars().take(160).collect::<String>());
            history.push(json!({"role": "assistant", "content": raw.chars().take(400).collect::<String>()}));
            history.push(json!({"role": "user", "content": "Tu salida no es un JSON de acción válido (revisa comillas y comas: los números van sin comillas). Responde SOLO un objeto JSON como {\"action\":\"click\",\"x\":120,\"y\":340} siguiendo el esquema; note corto."}));
            if parse_fails >= 8 { bail!("el modelo no produce JSON de acción válido ({parse_fails} veces)"); }
            continue;
        };
        parse_fails = 0;
        if let Some(n) = action.note() { mem.add_note(&n)?; }
        {
            let sig = match action.kind.as_str() {
                "click" | "double_click" | "move_cursor" => format!("{}@{},{}", action.kind, action.get_i64("x").unwrap_or(0) / 20, action.get_i64("y").unwrap_or(0) / 20),
                other => other.to_string(),
            };
            // un reintento CONTADO (dado, "intento 2/8") es deliberado: no es estancamiento
            let counted_retry = action.note().map(|n| n.contains("Tirada") || n.contains("tirada") || n.contains("intento") || n.contains("/8") || n.contains("reroll")).unwrap_or(false);
            let same = if counted_retry { 0 } else { recent.iter().filter(|x| *x == &sig).count() };
            recent.push(sig.clone());
            if recent.len() > 6 { recent.remove(0); }
            if same >= 3 && stall_injections < 6 {
                stall_injections += 1;
                recent.clear();
                let msg = "ESTANCADO: llevas varios turnos repitiendo la misma acción sin efecto. PAUSA el juego YA (su tecla de pausa), haz screenshot, y reevalúa las NECESIDADES CRÍTICAS de la colonia (comida, abrigo/salud, camas) antes de seguir con la tarea menor. Cambia de estrategia: si un menú no responde, usa Escape y otra vía. Deja una note con el nuevo plan.";
                eprintln!("[estancamiento {stall_injections}] {sig} x{} -> inyección forzada", same + 1);
                let _ = std::fs::write("/tmp/dextera/instruction.txt", msg);
                mem.append_event(&json!({"ts": now(), "turn": turn, "type": "stall", "args": {"signature": sig}, "result": "inyección: pausar y reevaluar prioridades críticas", "ok": true}));
            }
        }
        eprintln!("[turno {turn}] -> {} {}{}", action.kind, args_str(&action),
            action.note().map(|n| format!("  | {n}")).unwrap_or_default());

        if opts.dry_run {
            println!("DRY-RUN turno {turn}: {} {}{}", action.kind, args_str(&action), action.note().map(|n| format!(" | {n}")).unwrap_or_default());
            mem.write_status(&json!({"state": "done", "ts": now(), "turn": turn, "max_turns": max_turns, "task": task, "action": format!("{} {}", action.kind, args_str(&action)), "note": action.note()}));
            return Ok(());
        }

        // actuar
        let result: String = match action.kind.as_str() {
            "list_windows" => format!("VENTANAS: {}", windows),
            "web_search" => web::search_summary(action.get_str("query").unwrap_or(""), 4),
            "web_read" => web::read(action.get_str("url").unwrap_or(""), 6000).unwrap_or_else(|e| format!("web_read falló: {e:#}")),
            "save_knowledge" => {
                let (n, t) = (action.get_str("name").unwrap_or("app"), action.get_str("text").unwrap_or(""));
                mem.save_knowledge(n, t).map(|_| format!("manual {n:?} guardado ({} chars)", t.chars().count())).unwrap_or_else(|e| format!("save_knowledge falló: {e:#}"))
            }
            "done" | "answer" => String::new(),
            k => match hands.execute(&hypr, &action, opts.yes) {
                Ok(r) => r,
                Err(e) => { eprintln!("[turno {turn}] acción {k} falló: {e:#}"); format!("ACCION {k} FALLO: {e:#}") }
            },
        };
        if matches!(action.kind.as_str(), "web_search" | "web_read" | "save_knowledge") {
            let brief: String = result.chars().take(700).collect();
            mem.add_note(&brief)?;
        }
        mem.append_event(&json!({"ts": now(), "turn": turn, "type": action.kind, "args": action.args, "result": result, "ok": !result.contains("FALLO")}));
        mem.write_status(&json!({"state": "running", "ts": now(), "turn": turn, "max_turns": max_turns, "task": task,
            "action": format!("{} {}", action.kind, args_str(&action)), "note": action.note(), "target_app": opts.target_app, "pid": std::process::id()}));
        history.push(json!({"role": "assistant", "content": raw.chars().take(600).collect::<String>()}));
        if !result.is_empty() { history.push(json!({"role": "user", "content": format!("RESULTADO: {}", result.chars().take(600).collect::<String>())})); }
        if history.len() > 8 { let drop_n = history.len() - 8; history.drain(0..drop_n); }

        match action.kind.as_str() {
            "done" => {
                eprintln!("[turno {turn}] DONE: {}", action.get_str("summary").unwrap_or(""));
                reflect(&*provider, task, &mut mem, &action)?;
                mem.write_status(&json!({"state": "done", "ts": now(), "turn": turn, "max_turns": max_turns, "task": task, "action": "done", "note": action.get_str("summary")}));
                finished = true;
                break;
            }
            "answer" => { println!("{}", action.get_str("text").unwrap_or("")); mem.write_status(&json!({"state": "done", "ts": now(), "turn": turn, "max_turns": max_turns, "task": task, "action": "answer"})); finished = true; break; }
            _ => {}
        }
        std::thread::sleep(Duration::from_millis(350));
    }
    sup_done.store(true, std::sync::atomic::Ordering::SeqCst);
    if let Some(t) = sup_thread { let _ = t.join(); }
    if !finished { mem.write_status(&json!({"state": "stopped", "ts": now(), "task": task, "note": "detenido o sin turnos"})); }
    Ok(())
}

fn history_snapshot() -> () {}

/// Recorta una región (coords relativas al output) con recorte seguro a los bordes.
fn crop_region(img: &image::RgbaImage, x: i32, y: i32, w: i32, h: i32) -> Result<image::RgbaImage> {
    let (iw, ih) = (img.width() as i32, img.height() as i32);
    let x0 = x.clamp(0, iw - 1); let y0 = y.clamp(0, ih - 1);
    let x1 = (x + w).clamp(x0 + 1, iw); let y1 = (y + h).clamp(y0 + 1, ih);
    let (cw, ch) = ((x1 - x0) as u32, (y1 - y0) as u32);
    let mut out = image::RgbaImage::new(cw, ch);
    for yy in 0..ch { for xx in 0..cw { out.put_pixel(xx, yy, *img.get_pixel(x0 as u32 + xx, y0 as u32 + yy)); } }
    // si la región era más grande que el monitor, rellenar para mantener el espacio de pantalla
    if cw != w as u32 || ch != h as u32 {
        let mut full = image::RgbaImage::new(w as u32, h as u32);
        for yy in 0..ch { for xx in 0..cw { full.put_pixel(xx, yy, *out.get_pixel(xx, yy)); } }
        return Ok(full);
    }
    Ok(out)
}

/// Reflexión al terminar: el cerebro destila lecciones (sin imagen).
fn reflect(provider: &dyn Provider, task: &str, mem: &mut Memory, done: &Action) -> Result<()> {
    let user = format!("Tarea: {task}\nResumen del agente: {}\nNotas: {}\n\nDestila hasta 3 LECCIONES concretas y reutilizables de esta sesión (qué hizo bien, qué falló, qué hacer distinto). Responde SOLO un array JSON de strings.",
        done.get_str("summary").unwrap_or(""), mem.notes.iter().rev().take(12).cloned().collect::<Vec<_>>().join(" | "));
    let shot = grid::to_jpeg(&image::RgbImage::from_pixel(64, 64, image::Rgb([0, 0, 0])))?;
    let Ok(raw) = provider.decide(&shot, "Eres un auditor de sesiones de un agente de escritorio. Responde SOLO JSON.", &user, &[]) else { return Ok(()) };
    if let Some(Value::Array(items)) = actions::extract_json(&raw) {
        for it in items.iter().take(3) {
            if let Some(s) = it.as_str() { mem.add_lesson(s)?; }
        }
        eprintln!("[reflexión] lecciones añadidas (total {})", mem.lessons.len());
    }
    Ok(())
}

/// Pregunta sobre la pantalla actual sin actuar.
pub fn ask(question: &str) -> Result<()> {
    let cfg = dextera_brain::config::Config::load()?;
    let provider = providers::from_config(&cfg.provider)?;
    let hypr = Hyprland::connect()?;
    let mon = hypr.focused_monitor()?;
    let mut session = Session::connect()?;
    let out = session.output(&mon.name).with_context(|| format!("output {}", mon.name))?.proxy.clone();
    let img = capture::capture_output(&mut session, &out)?;
    let (g, _, _, _) = grid::draw_grid(&img);
    let jpeg = grid::to_jpeg(&g)?;
    let user = format!("PREGUNTA: {question}\nResponde SOLO {{\"action\":\"answer\",\"text\":\"...\"}}.");
    let raw = provider.decide(&jpeg, prompt::SYSTEM_PROMPT_ES, &user, &[])?;
    match actions::parse_action(&raw) {
        Some(a) if a.kind == "answer" => println!("{}", a.get_str("text").unwrap_or("")),
        _ => println!("{}", raw.trim()),
    }
    Ok(())
}
