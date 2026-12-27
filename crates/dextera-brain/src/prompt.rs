//! Política de decisión (17 reglas) y prompt del sistema, con memoria inyectada.

pub const SYSTEM_PROMPT_ES: &str = include_str!("system_prompt.txt");

/// Prompt del sistema con la memoria del agente (lecciones, notas, manual de la app).
pub fn system_prompt(task: &str, lessons: &[String], _notes: &[String], manual: Option<&str>) -> String {
    let mut s = String::from(SYSTEM_PROMPT_ES);
    if let Some(m) = manual {
        s.push_str("\n\n== MANUAL DE LA APP (escrito por ti en sesiones anteriores) ==\n");
        s.push_str(m.trim());
        s.push('\n');
    }
    if !lessons.is_empty() {
        s.push_str("\n\n== LECCIONES DE SESIONES ANTERIORES (obligatorias) ==\n");
        for (i, l) in lessons.iter().enumerate() { s.push_str(&format!("L{}. {l}\n", i + 1)); }
    }
    let _ = task;
    s
}

/// Contexto de usuario de un turno: tarea, historial, notas de trabajo y lista de ventanas.
pub fn user_prompt(task: &str, turn: usize, notes: &[String], windows: Option<&serde_json::Value>) -> String {
    let mut s = format!("TAREA: {task}\n\nTURNO {turn}. Captura con REJILLA: entrega x,y tal como los lees (coordenadas reales de pantalla). Responde SOLO el JSON de UNA acción.\n");
    if !notes.is_empty() {
        s.push_str("\n== TUS NOTAS DE TRABAJO (memoria reciente) ==\n");
        for n in notes.iter().rev().take(20) { s.push_str(&format!("- {n}\n")); }
    }
    if let Some(w) = windows {
        s.push_str("\n== VENTANAS ABIERTAS ==\n");
        s.push_str(&serde_json::to_string_pretty(w).unwrap_or_default());
        s.push('\n');
    }
    s
}
