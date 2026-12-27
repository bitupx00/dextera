//! Cerebro de Dextera: esquema de acciones, política de decisión, proveedores,
//! rejilla de coordenadas (Set-of-Mark) y memoria persistente.

pub mod actions;
pub mod config;
pub mod grid;
pub mod memory;
pub mod prompt;
pub mod providers;

/// Un turno ya ejecutado, para el historial que ve el cerebro.
#[derive(Debug, Clone, serde::Serialize, serde::Deserialize)]
pub struct Turn {
    pub action: serde_json::Value,
    pub result: String,
    pub note: Option<String>,
}
