//! Rejilla de coordenadas etiquetada (Set-of-Mark) sobre la captura.
//!
//! El espacio de la imagen == espacio de pantalla (factor 1.0): las etiquetas
//! que lee el modelo son coordenadas reales. Fuente bitmap 5x7 propia (sin
//! depender de fuentes del sistema).

use image::{Rgb, RgbImage, RgbaImage};

pub const GRID_STEP: i32 = 120;
pub const MAX_SHOT_W: u32 = 1920;

/// Glifos 5x7 (filas de 5 bits, bit 4 = columna izquierda).
const GLYPHS: &[(&str, [u8; 7])] = &[
    ("0", [0b01110, 0b10001, 0b10011, 0b10101, 0b11001, 0b10001, 0b01110]),
    ("1", [0b00100, 0b01100, 0b00100, 0b00100, 0b00100, 0b00100, 0b01110]),
    ("2", [0b01110, 0b10001, 0b00001, 0b00010, 0b00100, 0b01000, 0b11111]),
    ("3", [0b11111, 0b00010, 0b00100, 0b00010, 0b00001, 0b10001, 0b01110]),
    ("4", [0b00010, 0b00110, 0b01010, 0b10010, 0b11111, 0b00010, 0b00010]),
    ("5", [0b11111, 0b10000, 0b11110, 0b00001, 0b00001, 0b10001, 0b01110]),
    ("6", [0b00110, 0b01000, 0b10000, 0b11110, 0b10001, 0b10001, 0b01110]),
    ("7", [0b11111, 0b00001, 0b00010, 0b00100, 0b01000, 0b01000, 0b01000]),
    ("8", [0b01110, 0b10001, 0b10001, 0b01110, 0b10001, 0b10001, 0b01110]),
    ("9", [0b01110, 0b10001, 0b10001, 0b01111, 0b00001, 0b00010, 0b01100]),
    (",", [0b00000, 0b00000, 0b00000, 0b00000, 0b00110, 0b00110, 0b00100]),
    ("x", [0b00000, 0b00000, 0b10001, 0b01010, 0b00100, 0b01010, 0b10001]),
    ("y", [0b00000, 0b00000, 0b10001, 0b01010, 0b00100, 0b00100, 0b00100]),
];

/// Dibuja texto 5x7 en la imagen (escala 1 o 2) con contorno oscuro para legibilidad.
fn draw_text(img: &mut RgbImage, mut x: i32, y: i32, text: &str, color: [u8; 3], scale: i32) {
    for ch in text.chars() {
        let g = GLYPHS.iter().find(|(c, _)| *c == ch.to_string()).map(|(_, g)| *g);
        if let Some(rows) = g {
            for (ry, bits) in rows.iter().enumerate() {
                for rx in 0..5 {
                    if bits >> (4 - rx) & 1 == 1 {
                        for sx in 0..scale { for sy in 0..scale {
                            let (px, py) = (x + rx as i32 * scale + sx, y + ry as i32 * scale + sy);
                            if px >= 0 && py >= 0 && (px as u32) < img.width() && (py as u32) < img.height() {
                                img.put_pixel(px as u32, py as u32, Rgb([color[0], color[1], color[2]]));
                            }
                        }}
                    }
                }
            }
        }
        x += 6 * scale;
    }
}

fn outline_box(img: &mut RgbImage, x: i32, y: i32, w: i32, h: i32) {
    for px in x - 1..x + w + 1 { for py in [y - 1, y + h] {
        if px >= 0 && py >= 0 && (px as u32) < img.width() && (py as u32) < img.height() { img.put_pixel(px as u32, py as u32, Rgb([0, 0, 0])); }
    }}
    for py in y - 1..y + h + 1 { for px in [x - 1, x + w] {
        if px >= 0 && py >= 0 && (px as u32) < img.width() && (py as u32) < img.height() { img.put_pixel(px as u32, py as u32, Rgb([0, 0, 0])); }
    }}
}

/// Rejilla con etiquetas "x,y" en cada intersección; devuelve (imagen, ancho, alto, factor=1.0).
pub fn draw_grid(src: &RgbaImage) -> (RgbImage, u32, u32, f64) {
    let (w, h) = (src.width(), src.height());
    let mut img = RgbImage::from_fn(w, h, |x, y| { let p = src.get_pixel(x, y); Rgb([p[0], p[1], p[2]]) });
    // líneas tenues
    let mut x = GRID_STEP;
    while (x as u32) < w {
        for y in 0..h { if y % 3 == 0 { img.put_pixel(x as u32, y, Rgb([255, 255, 255])); } }
        x += GRID_STEP;
    }
    let mut y = GRID_STEP;
    while (y as u32) < h {
        for xx in 0..w { if xx % 3 == 0 { img.put_pixel(xx, y as u32, Rgb([255, 255, 255])); } }
        y += GRID_STEP;
    }
    // etiquetas cada 2 pasos (legible, sin saturar)
    let gold = [201u8, 169, 97];
    let mut yy = GRID_STEP;
    while (yy as u32) < h {
        let mut xx = GRID_STEP;
        while (xx as u32) < w {
            let label = format!("{xx},{yy}");
            let (lw, lh) = (label.chars().count() as i32 * 6 + 2, 9);
            outline_box(&mut img, xx + 2, yy + 2, lw, lh);
            draw_text(&mut img, xx + 3, yy + 3, &label, gold, 1);
            xx += GRID_STEP * 2;
        }
        yy += GRID_STEP * 2;
    }
    (img, w, h, 1.0)
}

/// Convierte a JPEG (calidad 88) y devuelve los bytes.
pub fn to_jpeg(img: &RgbImage) -> anyhow::Result<Vec<u8>> {
    let mut out = std::io::Cursor::new(Vec::new());
    let mut enc = image::codecs::jpeg::JpegEncoder::new_with_quality(&mut out, 88);
    enc.encode_image(img)?;
    Ok(out.into_inner())
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test] fn grid_no_convierte_coordenadas() {
        let src = RgbaImage::from_pixel(1920, 1080, image::Rgba([10, 20, 30, 255]));
        let (img, w, h, f) = draw_grid(&src);
        assert_eq!((w, h), (1920, 1080)); assert_eq!(f, 1.0);
        assert_eq!(img.dimensions(), (1920, 1080));
        let jpg = to_jpeg(&img).unwrap(); assert!(jpg.len() > 1000);
    }
}
