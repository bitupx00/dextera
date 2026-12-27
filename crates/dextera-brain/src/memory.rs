//! Memoria persistente: lecciones, notas de trabajo, manuales por app, eventos y estado.
//!
//! Mismos archivos que la versión Python (~/.config/dextera y /tmp/dextera), para
//! que ambas implementaciones compartan lo aprendido.

use anyhow::Result;
use serde_json::{Value, json};
use std::path::{Path, PathBuf};

#[derive(Debug, Clone)]
pub struct Memory {
    pub dir: PathBuf,
    pub runtime: PathBuf,
    pub lessons: Vec<String>,
    pub notes: Vec<String>,
}

fn read_lines_json(p: &Path) -> Vec<String> {
    std::fs::read_to_string(p).ok()
        .and_then(|s| serde_json::from_str::<Value>(&s).ok())
        .map(|v| v.as_array().cloned().unwrap_or_default().into_iter().filter_map(|x| x.as_str().map(str::to_string)).collect())
        .unwrap_or_default()
}

impl Memory {
    pub fn load(dir: &Path, runtime: &Path) -> Result<Self> {
        std::fs::create_dir_all(dir)?;
        std::fs::create_dir_all(runtime)?;
        std::fs::create_dir_all(dir.join("apps"))?;
        Ok(Self {
            dir: dir.to_path_buf(), runtime: runtime.to_path_buf(),
            lessons: read_lines_json(&dir.join("lessons.json")),
            notes: read_lines_json(&runtime.join("notes.json")),
        })
    }

    pub fn default_paths() -> (PathBuf, PathBuf) {
        let cfg = dirs::config_dir().unwrap_or_else(|| PathBuf::from("~/.config")).join("dextera");
        (cfg, PathBuf::from("/tmp/dextera"))
    }

    /// Manual guardado con save_knowledge (apps/<name>.md).
    pub fn manual(&self, app: &str) -> Option<String> {
        std::fs::read_to_string(self.dir.join("apps").join(format!("{}.md", app.to_lowercase()))).ok()
    }

    pub fn save_knowledge(&mut self, name: &str, text: &str) -> Result<()> {
        let p = self.dir.join("apps").join(format!("{}.md", name.to_lowercase()));
        let prev = std::fs::read_to_string(&p).unwrap_or_default();
        let body = if prev.is_empty() { text.to_string() } else { format!("{prev}\n\n---\n\n{text}") };
        std::fs::write(&p, body)?;
        Ok(())
    }

    pub fn add_lesson(&mut self, lesson: &str) -> Result<()> {
        let l = lesson.trim();
        if l.is_empty() || self.lessons.iter().any(|x| x == l) { return Ok(()); }
        self.lessons.push(l.to_string());
        self.lessons = self.lessons.iter().filter(|x| !x.starts_with("INSTRUCCION DEL USUARIO")).cloned().collect::<Vec<_>>();
        let keep = self.lessons.len().saturating_sub(12);
        let kept: Vec<String> = self.lessons[keep..].to_vec();
        self.lessons = kept;
        std::fs::write(self.dir.join("lessons.json"), serde_json::to_string_pretty(&self.lessons)?)?;
        Ok(())
    }

    pub fn add_note(&mut self, note: &str) -> Result<()> {
        let n = note.trim();
        if n.is_empty() { return Ok(()); }
        if let Some(pos) = self.notes.iter().position(|x| x == n) { self.notes.remove(pos); }
        self.notes.push(n.to_string());
        if self.notes.len() > 40 { let keep = self.notes.len() - 40; self.notes.drain(0..keep); }
        std::fs::write(self.runtime.join("notes.json"), serde_json::to_string_pretty(&self.notes)?)?;
        Ok(())
    }

    /// Inyección de una instrucción en vivo del usuario (caja "Instruir"): se convierte
    /// en nota prioritaria y se marca para que el bucle la entregue como lección.
    pub fn take_instruction(&self) -> Option<String> {
        let p = self.runtime.join("instruction.txt");
        let s = std::fs::read_to_string(&p).ok()?;
        let s = s.trim().to_string();
        if s.is_empty() { return None; }
        let _ = std::fs::remove_file(&p);
        Some(s)
    }

    pub fn append_event(&self, ev: &Value) {
        use std::io::Write as _;
        if let Ok(mut f) = std::fs::OpenOptions::new().create(true).append(true).open(self.runtime.join("events.jsonl")) {
            let _ = writeln!(f, "{ev}");
        }
    }

    pub fn write_status(&self, status: &Value) {
        let _ = std::fs::write(self.runtime.join("status.json"), serde_json::to_string_pretty(status).unwrap_or_default());
    }

    pub fn status_stub() -> Value { json!({}) }
}
