//! Captura por `zwlr_screencopy_v1` copiando a un buffer wl_shm (sin GPU, sin dmabuf).
//!
//! Flujo: `capture_output` → evento `buffer` (formato/tamaño/stride) → memfd del
//! tamaño exacto → `wl_shm.create_pool` → `wl_buffer` → `frame.copy(buffer)` →
//! `ready` → mmap → píxeles. Entrega un `image::RgbaImage`.

use crate::{Session, WlState};
use anyhow::{Context as _, Result, bail};
use std::os::fd::{AsFd, OwnedFd};
use std::sync::{Arc, Mutex};
use std::time::Duration;
use wayland_client::{
    Connection, Dispatch, QueueHandle, WEnum,
    protocol::{wl_buffer::WlBuffer, wl_output::WlOutput, wl_shm, wl_shm_pool::WlShmPool},
};
use wayland_protocols_wlr::screencopy::v1::client::zwlr_screencopy_frame_v1::{
    self as scf, ZwlrScreencopyFrameV1,
};

#[derive(Default)]
pub struct FrameState {
    pub width: i32,
    pub height: i32,
    pub stride: i32,
    pub format: Option<WEnum<wl_shm::Format>>,
    pub fd: Option<OwnedFd>,
    pub _pool: Option<WlShmPool>,
    pub _buffer: Option<WlBuffer>,
    pub copy_sent: bool,
    pub done: bool,
    pub failed: bool,
    pub error: Option<String>,
}

pub type FrameData = Arc<Mutex<FrameState>>;

impl Dispatch<ZwlrScreencopyFrameV1, FrameData> for WlState {
    fn event(state: &mut Self, frame: &ZwlrScreencopyFrameV1, event: scf::Event, data: &FrameData, _: &Connection, qh: &QueueHandle<Self>) {
        let mut st = data.lock().unwrap();
        match event {
            scf::Event::Buffer { format, width, height, stride } => {
                st.width = width as i32;
                st.height = height as i32;
                st.stride = stride as i32;
                st.format = Some(format);
                if !st.copy_sent {
                    let shm = state.shm.clone();
                    if let Err(e) = start_copy(frame, shm.as_ref(), qh, &mut st) {
                        eprintln!("dextera-hands: screencopy: {e:#}");
                        st.error = Some(format!("{e:#}"));
                        st.failed = true;
                        st.done = true;
                    }
                }
            }
            scf::Event::Ready { .. } => st.done = true,
            scf::Event::Failed { .. } => {
                st.failed = true;
                st.done = true;
            }
            _ => {}
        }
    }
}

fn start_copy(frame: &ZwlrScreencopyFrameV1, shm: Option<&wayland_client::protocol::wl_shm::WlShm>, qh: &QueueHandle<WlState>, st: &mut FrameState) -> Result<()> {
    let shm = shm.context("el compositor no ofrece wl_shm")?;
    let len = (st.stride as usize) * (st.height as usize);
    if len == 0 || st.width <= 0 || st.height <= 0 {
        bail!("frame sin dimensiones");
    }
    let name = std::ffi::CString::new("dextera-capture")?;
    let fd: OwnedFd = rustix::fs::memfd_create(&name, rustix::fs::MemfdFlags::CLOEXEC)?;
    rustix::fs::ftruncate(&fd, len as u64)?;
    let pool = shm.create_pool(fd.as_fd(), len as i32, qh, ());
    let we = st.format.context("formato no recibido")?;
    let format = match Into::<Result<wl_shm::Format, _>>::into(we) {
        Ok(f) => f,
        Err(e) => bail!("formato de píxel desconocido para el servidor: {e}"),
    };
    let buffer = pool.create_buffer(0, st.width, st.height, st.stride, format, qh, ());
    frame.copy(&buffer);
    st.fd = Some(fd);
    st._pool = Some(pool);
    st._buffer = Some(buffer);
    st.copy_sent = true;
    Ok(())
}

/// Captura el output completo y devuelve la imagen (ARGB, alfa = 255).
pub fn capture_output(session: &mut Session, output: &WlOutput) -> Result<image::RgbaImage> {
    let mgr = session.state.sc_manager.clone().context("el compositor no ofrece zwlr_screencopy_manager_v1")?;
    let data: FrameData = Arc::new(Mutex::new(FrameState::default()));
    let _frame = mgr.capture_output(0, output, &session.queue.handle(), data.clone());
    let done = |_: &WlState| data.lock().map(|s| s.done).unwrap_or(false);
    if !session.pump_until(done, Duration::from_secs(5)) {
        let _ = session.roundtrip();
    }
    let st = data.lock().unwrap();
    if st.failed || !st.done {
        bail!("screencopy falló: {}", st.error.clone().unwrap_or_else(|| format!("failed={}, done={}", st.failed, st.done)));
    }
    let fd = st.fd.as_ref().context("sin fd del buffer")?;
    let mmap = unsafe { memmap2::MmapOptions::new().len((st.stride as usize) * (st.height as usize)).map(fd)? };
    let (w, h, stride) = (st.width as usize, st.height as usize, st.stride as usize);
    let mut img = image::RgbaImage::new(w as u32, h as u32);
    for row in 0..h {
        let src = &mmap[row * stride..row * stride + w * 4];
        for (col, px) in src.chunks_exact(4).enumerate() {
            // XRGB8888 / ARGB8888 little-endian en memoria: [B, G, R, X/A]
            img.put_pixel(col as u32, row as u32, image::Rgba([px[2], px[1], px[0], 255]));
        }
    }
    Ok(img)
}
