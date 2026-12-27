//! Puntero virtual `zwlr_virtual_pointer_v1`: mover, clic, arrastre, scroll.

use crate::{Session, WlState};
use anyhow::{Context as _, Result};
use std::time::Duration;
use wayland_client::{Connection, Dispatch, QueueHandle, protocol::wl_pointer};
use wayland_protocols_wlr::virtual_pointer::v1::client::zwlr_virtual_pointer_v1::{
    self as vptr, ZwlrVirtualPointerV1,
};

impl Dispatch<ZwlrVirtualPointerV1, ()> for WlState {
    fn event(_: &mut Self, _: &ZwlrVirtualPointerV1, _: vptr::Event, _: &(), _: &Connection, _: &QueueHandle<Self>) {}
}

pub const BTN_LEFT: u32 = 0x110;
pub const BTN_RIGHT: u32 = 0x111;
pub const BTN_MIDDLE: u32 = 0x112;

/// Puntero virtual con coordenadas globales del layout.
pub struct Pointer {
    ptr: ZwlrVirtualPointerV1,
    conn: Connection,
}

fn now_ms() -> u32 {
    std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|d| d.as_millis() as u32 & 0x7fff_ffff)
        .unwrap_or(0)
}

impl Pointer {
    pub fn new(session: &mut Session) -> Result<Self> {
        let mgr = session.state.vp_manager.clone().context(
            "el compositor no ofrece zwlr_virtual_pointer_manager_v1 (¿no es Hyprland/wlroots?)",
        )?;
        let seat = session.state.seat.clone();
        let ptr = mgr.create_virtual_pointer(seat.as_ref(), &session.queue.handle(), ());
        session.roundtrip()?;
        Ok(Self { ptr, conn: session.conn.clone() })
    }

    /// frame() + flush: sin el flush los pedidos quedan en el buffer del cliente.
    fn frame(&self) {
        self.ptr.frame();
        let _ = self.conn.flush();
    }

    /// Mueve a coordenadas globales del layout (extents = bbox completo).
    pub fn move_to(&mut self, x: i32, y: i32, extent_w: i32, extent_h: i32) -> Result<()> {
        let (w, h) = if extent_w <= 0 || extent_h <= 0 { (1920, 1080) } else { (extent_w, extent_h) };
        self.ptr.motion_absolute(now_ms(), x.max(0) as u32, y.max(0) as u32, w as u32, h as u32);
        self.frame();
        Ok(())
    }

    pub fn press(&mut self, button: u32) -> Result<()> {
        self.ptr.button(now_ms(), button, wl_pointer::ButtonState::Pressed);
        self.frame();
        Ok(())
    }

    pub fn release(&mut self, button: u32) -> Result<()> {
        self.ptr.button(now_ms(), button, wl_pointer::ButtonState::Released);
        self.frame();
        Ok(())
    }

    /// Clic completo (mueve, presiona, suelta) y espera a que el compositor lo procese.
    pub fn click(&mut self, x: i32, y: i32, extent_w: i32, extent_h: i32, button: u32) -> Result<()> {
        self.move_to(x, y, extent_w, extent_h)?;
        std::thread::sleep(Duration::from_millis(30));
        self.press(button)?;
        std::thread::sleep(Duration::from_millis(40));
        self.release(button)?;
        std::thread::sleep(Duration::from_millis(60));
        Ok(())
    }

    /// Arrastre con botón izquierdo desde (x0,y0) hasta (x1,y1) en `steps` pasos.
    pub fn drag(&mut self, x0: i32, y0: i32, x1: i32, y1: i32, extent_w: i32, extent_h: i32, steps: u32) -> Result<()> {
        self.move_to(x0, y0, extent_w, extent_h)?;
        std::thread::sleep(Duration::from_millis(30));
        self.press(BTN_LEFT)?;
        std::thread::sleep(Duration::from_millis(60));
        let n = steps.max(1);
        for i in 1..=n {
            let t = i as f64 / n as f64;
            let x = x0 as f64 + (x1 - x0) as f64 * t;
            let y = y0 as f64 + (y1 - y0) as f64 * t;
            self.move_to(x.round() as i32, y.round() as i32, extent_w, extent_h)?;
            std::thread::sleep(Duration::from_millis(25));
        }
        std::thread::sleep(Duration::from_millis(60));
        self.release(BTN_LEFT)?;
        Ok(())
    }

    /// Scroll tipo rueda. `dy` positivo hacia abajo, `dx` positivo a la derecha (en "steps").
    pub fn scroll(&mut self, dx: f64, dy: f64) -> Result<()> {
        for (axis, delta) in [(wl_pointer::Axis::VerticalScroll, dy), (wl_pointer::Axis::HorizontalScroll, dx)] {
            if delta == 0.0 {
                continue;
            }
            let t = now_ms();
            self.ptr.axis_source(wl_pointer::AxisSource::Wheel);
            self.ptr.axis(t, axis, delta.signum() * 15.0);
            let steps = delta.abs().round() as i32;
            self.ptr.axis_discrete(t, axis, delta.signum() * steps as f64, delta.signum() as i32 * steps);
            self.frame();
            std::thread::sleep(Duration::from_millis(30));
        }
        Ok(())
    }
}

impl Drop for Pointer {
    fn drop(&mut self) {
        self.ptr.destroy();
    }
}
