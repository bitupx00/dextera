"""Prueba de manipulacion multi-ventana: cuadricula 2x2 con ventanas propias.

Verifica que manos puede colocar, mover y redimensionar varias ventanas a
posiciones exactas del layout (el requisito de 'debe saber manipular por
completo todo' con muchas ventanas). Determinista: sin IA.
"""
from __future__ import annotations

import time

from dextera.hands.hyprland import Hyprland

TITLE = "dextera-grid-{i}"


def main() -> int:
    h = Hyprland()
    ox, oy, LW, LH = h.layout_bounds()
    print(f"layout: origen {ox},{oy} tamanio {LW}x{LH}")

    # area util: evitar la barra superior (~40px) y margenes
    top = oy + 48
    usable_h = LH - (top - oy) - 8
    cols, rows = 2, 2
    cw = LW // cols
    ch = usable_h // rows

    wins = []
    try:
        # abrir 4 ventanas de prueba
        for i in range(4):
            h.exec_cmd(f"alacritty --title dextera-grid-{i} -e bash")
        deadline = time.time() + 8
        while time.time() < deadline and len([w for w in h.clients() if "dextera-grid-" in w.title]) < 4:
            time.sleep(0.3)
        wins = [w for w in h.clients() if "dextera-grid-" in w.title]
        print(f"ventanas creadas: {len(wins)}")
        if len(wins) != 4:
            print("FAIL: no se crearon las 4 ventanas")
            return 1

        # colocarlas flotantes en la cuadricula
        for i, w in enumerate(wins):
            col, row = i % cols, i // cols
            x = ox + col * cw + 6
            y = top + row * ch + 6
            w_t, h_t = cw - 12, ch - 12
            h.float_window(w, True)
            h.move_window_to(w, x, y)
            h.resize_window_to(w, w_t, h_t)
        time.sleep(1.0)

        # verificar posiciones reales
        ok = True
        for i in range(4):
            w = h.find_client(title=f"dextera-grid-{i}")
            col, row = i % cols, i // cols
            x = ox + col * cw + 6
            y = top + row * ch + 6
            if w is None:
                print(f"  FAIL grid[{i}]: no existe")
                ok = False
                continue
            dx = abs(w.at[0] - x)
            dy = abs(w.at[1] - y)
            dw = abs(w.size[0] - (cw - 12))
            dh = abs(w.size[1] - (ch - 12))
            good = dx < 30 and dy < 30 and dw < 40 and dh < 40 and w.floating
            print(f"  grid[{i}] en {w.at} {w.size} (objetivo {x},{y} {cw-12}x{ch-12}) "
                  f"float={w.floating} -> {'OK' if good else 'FAIL'}")
            ok = ok and good

        print("RESULTADO:", "OK: manipulacion multi-ventana exacta" if ok else "FAIL")
        return 0 if ok else 1
    finally:
        for w in wins:
            try:
                h.close_window(w)
            except Exception:
                pass


if __name__ == "__main__":
    raise SystemExit(main())
