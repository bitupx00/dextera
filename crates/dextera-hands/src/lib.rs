//! Sesión Wayland de Dextera: globals, outputs y colas de eventos.
//!
//! Un solo `Session` por proceso comparte puntero, teclado y captura.

pub mod capture;
pub mod hyprland;
pub mod keyboard;
pub mod pointer;

use anyhow::{Context as _, Result};
use std::time::{Duration, Instant};
use wayland_client::{
    Connection, Dispatch, EventQueue, QueueHandle, delegate_noop,
    protocol::{
        wl_buffer::WlBuffer, wl_output, wl_output::WlOutput, wl_registry, wl_registry::WlRegistry,
        wl_seat::WlSeat, wl_shm::WlShm, wl_shm_pool::WlShmPool,
    },
};
use wayland_protocols_misc::zwp_virtual_keyboard_v1::client::zwp_virtual_keyboard_manager_v1::ZwpVirtualKeyboardManagerV1;
use wayland_protocols_wlr::screencopy::v1::client::zwlr_screencopy_manager_v1::ZwlrScreencopyManagerV1;
use wayland_protocols_wlr::virtual_pointer::v1::client::zwlr_virtual_pointer_manager_v1::ZwlrVirtualPointerManagerV1;

/// Un monitor tal como lo anuncia el compositor.
#[derive(Debug, Clone)]
pub struct OutputInfo {
    pub proxy: WlOutput,
    pub global: u32,
    pub name: String,
}

/// Estado compartido de la cola de eventos.
#[derive(Default)]
pub struct WlState {
    pub vp_manager: Option<ZwlrVirtualPointerManagerV1>,
    pub kb_manager: Option<ZwpVirtualKeyboardManagerV1>,
    pub sc_manager: Option<ZwlrScreencopyManagerV1>,
    pub shm: Option<WlShm>,
    pub seat: Option<WlSeat>,
    pub outputs: Vec<OutputInfo>,
}

delegate_noop!(WlState: ignore ZwlrVirtualPointerManagerV1);
delegate_noop!(WlState: ignore ZwpVirtualKeyboardManagerV1);
delegate_noop!(WlState: ignore ZwlrScreencopyManagerV1);
delegate_noop!(WlState: ignore WlShmPool);
delegate_noop!(WlState: ignore WlBuffer);
delegate_noop!(WlState: ignore WlShm);
delegate_noop!(WlState: ignore WlSeat);

impl Dispatch<WlRegistry, ()> for WlState {
    fn event(state: &mut Self, registry: &WlRegistry, event: wl_registry::Event, _: &(), _: &Connection, qh: &QueueHandle<Self>) {
        let wl_registry::Event::Global { name, interface, version } = event else { return };
        match interface.as_str() {
            "zwlr_virtual_pointer_manager_v1" => {
                state.vp_manager = Some(registry.bind(name, version.min(1), qh, ()));
            }
            "zwp_virtual_keyboard_manager_v1" => {
                state.kb_manager = Some(registry.bind(name, version.min(1), qh, ()));
            }
            "zwlr_screencopy_manager_v1" => {
                state.sc_manager = Some(registry.bind(name, version.min(3), qh, ()));
            }
            "wl_shm" => {
                state.shm = Some(registry.bind(name, version.min(1), qh, ()));
            }
            "wl_seat" => {
                if state.seat.is_none() {
                    state.seat = Some(registry.bind(name, version.min(7), qh, ()));
                }
            }
            "wl_output" => {
                let proxy: WlOutput = registry.bind(name, version.min(4), qh, ());
                state.outputs.push(OutputInfo { proxy, global: name, name: String::new() });
            }
            _ => {}
        }
    }
}

impl Dispatch<WlOutput, ()> for WlState {
    fn event(state: &mut Self, output: &WlOutput, event: wl_output::Event, _: &(), _: &Connection, _: &QueueHandle<Self>) {
        if let wl_output::Event::Name { name } = event {
            if let Some(o) = state.outputs.iter_mut().find(|o| o.proxy == *output) {
                o.name = name;
            }
        }
    }
}

/// Sesión Wayland con globals enlazados.
pub struct Session {
    pub conn: Connection,
    pub queue: EventQueue<WlState>,
    pub state: WlState,
}

impl Session {
    /// Conecta al compositor por WAYLAND_DISPLAY y enlaza los globals.
    pub fn connect() -> Result<Self> {
        let conn = Connection::connect_to_env()
            .context("no hay servidor Wayland (WAYLAND_DISPLAY). ¿Estás dentro de Hyprland?")?;
        let queue = conn.new_event_queue::<WlState>();
        let qh = queue.handle();
        conn.display().get_registry(&qh, ());
        let mut s = Session { conn, queue, state: WlState::default() };
        s.queue.roundtrip(&mut s.state)?;
        s.queue.roundtrip(&mut s.state)?; // nombres de outputs
        Ok(s)
    }

    pub fn roundtrip(&mut self) -> Result<()> {
        self.queue.roundtrip(&mut self.state)?;
        Ok(())
    }

    /// Bombea eventos (roundtrips) hasta que `done` sea true o pase `timeout`.
    pub fn pump_until(&mut self, done: impl Fn(&WlState) -> bool, timeout: Duration) -> bool {
        let start = Instant::now();
        loop {
            if self.queue.dispatch_pending(&mut self.state).is_err() {
                return false;
            }
            if done(&self.state) {
                return true;
            }
            if start.elapsed() > timeout {
                return false;
            }
            let _ = self.conn.flush();
            if self.queue.roundtrip(&mut self.state).is_err() {
                std::thread::sleep(Duration::from_millis(20));
            }
        }
    }

    /// Busca un output por nombre (ej. "HDMI-A-1").
    pub fn output(&self, name: &str) -> Option<&OutputInfo> {
        self.state.outputs.iter().find(|o| o.name == name)
    }

    pub fn output_names(&self) -> Vec<String> {
        self.state.outputs.iter().map(|o| o.name.clone()).collect()
    }
}
