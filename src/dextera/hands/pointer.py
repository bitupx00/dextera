"""Puntero virtual Wayland (zwlr_virtual_pointer_v1) sin root.

Implementado con pywayland contra los bindings vendores en
dextera.wayland_protocols.ffwl. Funciona en Hyprland, Sway y cualquier
compositor wlroots con wlr-virtual-pointer.
"""
from __future__ import annotations

import time
from typing import Callable

from dextera.hands.hyprland import Hyprland

BTN_LEFT = 0x110
BTN_RIGHT = 0x111
BTN_MIDDLE = 0x112
BUTTONS = {"left": BTN_LEFT, "right": BTN_RIGHT, "middle": BTN_MIDDLE}


class PointerError(RuntimeError):
    pass


class VirtualPointer:
    """Puntero absoluto sobre el layout completo de monitores."""

    def __init__(self, hypr: Hyprland | None = None) -> None:
        self._hypr = hypr or Hyprland()
        self._display = None
        self._pointer = None
        self._registry = None
        self._seat = None

    # ------------------------------------------------------------- conexion
    def _ensure(self) -> None:
        if self._pointer is not None:
            return
        try:
            from pywayland.client import Display
            from dextera.wayland_protocols.ffwl.wlr_virtual_pointer_unstable_v1 import (
                ZwlrVirtualPointerManagerV1,
            )
            from dextera.wayland_protocols.ffwl.wayland import WlSeat
        except ImportError as e:
            raise PointerError(
                f"falta pywayland o los bindings: {e}. Instala con: pip install pywayland"
            ) from e

        display = Display()
        try:
            display.connect()
        except Exception as e:
            raise PointerError(f"no pude conectar a Wayland ({e}). "
                               "Requiere WAYLAND_DISPLAY y XDG_RUNTIME_DIR") from e

        found: dict[str, tuple[int, int]] = {}

        def on_global(registry, name, interface, version):
            found[interface] = (name, version)

        registry = display.get_registry()
        registry.dispatcher["global"] = on_global
        display.roundtrip()
        display.roundtrip()

        if "wl_seat" not in found or "zwlr_virtual_pointer_manager_v1" not in found:
            display.disconnect()
            raise PointerError(
                "el compositor no expone wl_seat o zwlr_virtual_pointer_manager_v1"
            )

        seat_name, seat_ver = found["wl_seat"]
        mgr_name, mgr_ver = found["zwlr_virtual_pointer_manager_v1"]
        seat = registry.bind(seat_name, WlSeat, min(seat_ver, 1))
        mgr = registry.bind(mgr_name, ZwlrVirtualPointerManagerV1, min(mgr_ver, 2))
        pointer = mgr.create_virtual_pointer(seat)
        display.roundtrip()

        self._display = display
        self._registry = registry
        self._seat = seat
        self._pointer = pointer

    def close(self) -> None:
        if self._display is not None:
            try:
                self._display.disconnect()
            except Exception:
                pass
        self._display = None
        self._pointer = None
        self._registry = None
        self._seat = None

    def __enter__(self):
        self._ensure()
        return self

    def __exit__(self, *exc):
        self.close()

    # ------------------------------------------------------------- helpers
    def _now(self) -> int:
        return int(time.monotonic() * 1000) & 0xFFFFFFFF

    def _p(self):
        """Puntero conectado o error claro (evita atributos opcionales)."""
        if self._pointer is None or self._display is None:
            raise PointerError("puntero no conectado: llama _ensure() primero")
        return self._pointer

    def _d(self):
        if self._display is None:
            raise PointerError("display no conectado")
        return self._display

    def _frame(self) -> None:
        self._p().frame()
        self._d().roundtrip()

    def _extents(self) -> tuple[int, int, int, int]:
        """(ox, oy, ancho, alto) del layout completo para coords globales."""
        ox, oy, w, h = self._hypr.layout_bounds()
        if w <= 0 or h <= 0:
            w, h = 1920, 1080
            ox, oy = 0, 0
        return ox, oy, w, h

    # ------------------------------------------------------------- acciones
    def move(self, x: int, y: int) -> None:
        """Mueve el puntero a coordenadas GLOBALES del layout.

        motion_absolute mapea [0,extent) sobre el bbox completo del layout
        (que empieza en su min_x/min_y), asi que NO se resta el origen: con
        monitores en coordenadas negativas, restarlo desviaba los clics.
        """
        self._ensure()
        ox, oy, w, h = self._extents()
        self._p().motion_absolute(self._now(), x, y, w, h)
        self._frame()

    def press(self, button: str = "left") -> None:
        self._ensure()
        self._p().button(self._now(), BUTTONS[button], 1)
        self._frame()

    def release(self, button: str = "left") -> None:
        self._ensure()
        self._p().button(self._now(), BUTTONS[button], 0)
        self._frame()

    def click(self, button: str = "left", x: int | None = None, y: int | None = None) -> None:
        if x is not None and y is not None:
            self.move(x, y)
            time.sleep(0.05)
        self.press(button)
        time.sleep(0.04)
        self.release(button)

    def double_click(self, button: str = "left", x: int | None = None,
                     y: int | None = None) -> None:
        self.click(button, x, y)
        time.sleep(0.08)
        self.press(button)
        time.sleep(0.04)
        self.release(button)

    def scroll(self, dy: int = 0, dx: int = 0) -> None:
        """Scroll en 'clicks' (dy negativo = hacia arriba)."""
        self._ensure()
        AXIS_VERTICAL, AXIS_HORIZONTAL = 0, 1
        for axis, delta in ((AXIS_VERTICAL, dy), (AXIS_HORIZONTAL, dx)):
            if delta == 0:
                continue
            self._p().axis_source(0)  # wheel
            steps = abs(int(delta))
            sign = -1.0 if delta < 0 else 1.0
            for _ in range(steps):
                self._p().axis(self._now(), axis, sign * 1.0)
                self._p().frame()
                self._d().roundtrip()
                time.sleep(0.02)
        self._frame()

    def drag(self, x0: int, y0: int, x1: int, y1: int, steps: int = 12,
             button: str = "left") -> None:
        self.move(x0, y0)
        time.sleep(0.08)
        self.press(button)
        time.sleep(0.06)
        for i in range(1, steps + 1):
            xi = x0 + (x1 - x0) * i // steps
            yi = y0 + (y1 - y0) * i // steps
            self.move(xi, yi)
            time.sleep(0.012)
        time.sleep(0.06)
        self.release(button)

    # ------------------------------------------------------------- prueba
    def self_test(self, hypr: Hyprland | None = None) -> str:
        """Prueba real: mueve el puntero sobre una ventana propia y clickea.

        Devuelve PASS/FAIL con detalle. Crea y cierra su propia ventana de
        prueba para no tocar ventanas del usuario.
        """
        hypr = hypr or self._hypr
        title = "dextera-selftest"
        hypr.exec_cmd(f"alacritty --title {title} -e bash")
        deadline = time.time() + 5
        win = None
        while time.time() < deadline and win is None:
            time.sleep(0.3)
            win = hypr.find_client(title=title)
        if win is None:
            return "FAIL: la ventana de prueba (alacritty) no aparecio (instalado?)"
        try:
            time.sleep(0.5)
            cx, cy = win.center
            hypr_before = hypr.active_window()
            self.click("left", cx, cy)
            time.sleep(0.6)
            after = hypr.active_window()
            if after is not None and after.title == title:
                return "PASS: clic del puntero virtual enfoco la ventana de prueba"
            return (f"FAIL: tras el clic el foco es "
                    f"{after and (after.klass, after.title)} (antes {hypr_before and hypr_before.title})")
        finally:
            hypr.close_window(win)
