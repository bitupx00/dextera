"""API de alto nivel de las manos: lo que un modelo/agente puede pedir."""
from __future__ import annotations

import base64
import time
from dataclasses import dataclass, field
from typing import Callable

from dextera.hands import keyboard
from dextera.hands.hyprland import Client, Hyprland, HyprlandError
from dextera.hands.pointer import VirtualPointer
from dextera.hands.screen import capture


class HandsError(RuntimeError):
    pass


@dataclass
class ActionResult:
    ok: bool
    action: str
    detail: str = ""


class HandsAPI:
    """Todas las acciones disponibles para el cerebro.

    Coordenadas GLOBALES del layout (igual que grim / hyprctl clients).
    """

    def __init__(self, hypr: Hyprland | None = None, dry_run: bool = False,
                 on_destructive: Callable[[str], bool] | None = None) -> None:
        self.hypr = hypr or Hyprland()
        self.pointer = VirtualPointer(self.hypr)
        self.dry_run = dry_run
        self._on_destructive = on_destructive

    # ------------------------------------------------------------- ver
    def screenshot(self, region: tuple[int, int, int, int] | None = None) -> bytes:
        return capture(region=region)

    def screenshot_b64(self, region=None) -> str:
        return base64.b64encode(self.screenshot(region)).decode()

    def list_windows(self) -> list[dict]:
        return [
            {
                "title": c.title,
                "class": c.klass,
                "pid": c.pid,
                "address": c.address,
                "at": c.at,
                "size": c.size,
                "workspace": c.workspace,
                "monitor": c.monitor,
                "floating": c.floating,
            }
            for c in self.hypr.clients()
            if not c.hidden and c.size[0] > 0
        ]

    def monitors_info(self) -> list[dict]:
        return [
            {
                "name": m.get("name"),
                "description": m.get("description", ""),
                "at": [m.get("x", 0), m.get("y", 0)],
                "size": [m.get("width", 0), m.get("height", 0)],
                "active_workspace": (m.get("activeWorkspace") or {}).get("name", "?"),
            }
            for m in self.hypr.monitors()
        ]

    def find_window(self, title: str | None = None, klass: str | None = None) -> Client | None:
        return self.hypr.find_client(title=title, klass=klass)

    # ------------------------------------------------------------- tocar
    def _destructive_check(self, what: str) -> bool:
        if self._on_destructive is None:
            return True
        return bool(self._on_destructive(what))

    def _dry(self, kind: str, detail: str) -> ActionResult | None:
        """En dry-run devuelve un resultado simulado sin tocar el escritorio."""
        if self.dry_run:
            return ActionResult(True, kind, f"(dry-run) {detail}")
        return None

    def click(self, x: int, y: int, button: str = "left") -> ActionResult:
        d = self._dry("click", f"boton {button} en {x},{y}")
        if d:
            return d
        self.pointer.click(button, x, y)
        return ActionResult(True, "click", f"boton {button} en {x},{y}")

    def double_click(self, x: int, y: int, button: str = "left") -> ActionResult:
        d = self._dry("double_click", f"en {x},{y}")
        if d:
            return d
        self.pointer.double_click(button, x, y)
        return ActionResult(True, "double_click", f"en {x},{y}")

    def move_cursor(self, x: int, y: int) -> ActionResult:
        d = self._dry("move_cursor", f"a {x},{y}")
        if d:
            return d
        self.pointer.move(x, y)
        return ActionResult(True, "move_cursor", f"a {x},{y}")

    def scroll(self, dy: int = 0, dx: int = 0, x: int | None = None, y: int | None = None) -> ActionResult:
        d = self._dry("scroll", f"dy={dy} dx={dx}")
        if d:
            return d
        if x is not None and y is not None:
            self.pointer.move(x, y)
        self.pointer.scroll(dy=dy, dx=dx)
        return ActionResult(True, "scroll", f"dy={dy} dx={dx}")

    def drag(self, x0: int, y0: int, x1: int, y1: int) -> ActionResult:
        d = self._dry("drag", f"de {x0},{y0} a {x1},{y1}")
        if d:
            return d
        self.pointer.drag(x0, y0, x1, y1)
        return ActionResult(True, "drag", f"de {x0},{y0} a {x1},{y1}")

    def type_text(self, text: str) -> ActionResult:
        if self.dry_run:
            return ActionResult(True, "type", f"(dry-run) {text[:50]!r}")
        keyboard.type_text(text)
        return ActionResult(True, "type", f"{len(text)} caracteres")

    def press(self, combo: str) -> ActionResult:
        if self.dry_run:
            return ActionResult(True, "key", f"(dry-run) {combo}")
        keyboard.press_key(keyboard.normalize_key(combo) if "+" not in combo
                           else "+".join(keyboard.normalize_key(p) for p in combo.split("+")))
        return ActionResult(True, "key", combo)

    def open_app(self, command: str) -> ActionResult:
        d = self._dry("open", command)
        if d:
            return d
        # SEC-01: ejecutar comandos es la accion mas peligrosa -> siempre gate
        if not self._destructive_check(f"ejecutar comando: {command}"):
            return ActionResult(False, "open", "cancelado por el usuario")
        self.hypr.exec_cmd(command)
        return ActionResult(True, "open", command)

    # ------------------------------------------------------------- ventanas
    def window_focus(self, title: str | None = None, klass: str | None = None) -> ActionResult:
        if title is None and klass is None:
            return ActionResult(False, "window_focus", "falta selector: title o class")
        d = self._dry("window_focus", "ventana")
        if d:
            return d
        win = self.hypr.find_client(title=title, klass=klass)
        if win is None:
            return ActionResult(False, "window_focus", f"no encontre ventana {title or klass!r}")
        self.hypr.focus_window(win)
        return ActionResult(True, "window_focus", f"{win.klass} | {win.title}")

    def window_close(self, title: str | None = None, klass: str | None = None,
                     force: bool = False) -> ActionResult:
        if title is None and klass is None:
            return ActionResult(False, "window_close", "falta selector: title o class")
        d = self._dry("window_close", "ventana")
        if d:
            return d
        win = self.hypr.find_client(title=title, klass=klass)
        if win is None:
            return ActionResult(False, "window_close", "ventana no encontrada")
        if not self._destructive_check(f"cerrar ventana {win.klass} | {win.title} (pid {win.pid})"):
            return ActionResult(False, "window_close", "cancelado por el usuario")
        if force:
            self.hypr.kill_window(win)
        else:
            self.hypr.close_window(win)
        return ActionResult(True, "window_close", f"{win.klass} | {win.title}")

    def window_move(self, x: int, y: int, title: str | None = None,
                    klass: str | None = None) -> ActionResult:
        if title is None and klass is None:
            return ActionResult(False, "window_move", "falta selector: title o class")
        d = self._dry("window_move", "ventana")
        if d:
            return d
        win = self.hypr.find_client(title=title, klass=klass)
        if win is None:
            return ActionResult(False, "window_move", "ventana no encontrada")
        self.hypr.move_window_to(win, x, y)
        return ActionResult(True, "window_move", f"{win.title} -> {x},{y}")

    def window_resize(self, w: int, h: int, title: str | None = None,
                      klass: str | None = None) -> ActionResult:
        if title is None and klass is None:
            return ActionResult(False, "window_resize", "falta selector: title o class")
        d = self._dry("window_resize", "ventana")
        if d:
            return d
        win = self.hypr.find_client(title=title, klass=klass)
        if win is None:
            return ActionResult(False, "window_resize", "ventana no encontrada")
        self.hypr.resize_window_to(win, w, h)
        return ActionResult(True, "window_resize", f"{win.title} -> {w}x{h}")

    def window_float(self, on: bool, title: str | None = None,
                     klass: str | None = None) -> ActionResult:
        if title is None and klass is None:
            return ActionResult(False, "window_float", "falta selector: title o class")
        d = self._dry("window_float", "ventana")
        if d:
            return d
        win = self.hypr.find_client(title=title, klass=klass)
        if win is None:
            return ActionResult(False, "window_float", "ventana no encontrada")
        self.hypr.float_window(win, on)
        return ActionResult(True, "window_float", f"{win.title} float={on}")

    def window_center(self, title: str | None = None, klass: str | None = None) -> ActionResult:
        if title is None and klass is None:
            return ActionResult(False, "window_center", "falta selector: title o class")
        d = self._dry("window_center", "ventana")
        if d:
            return d
        win = self.hypr.find_client(title=title, klass=klass)
        if win is None:
            return ActionResult(False, "window_center", "ventana no encontrada")
        self.hypr.dispatch("window.center", {"window": f"address:{win.address}"})
        return ActionResult(True, "window_center", win.title)

    def workspace(self, name: str) -> ActionResult:
        d = self._dry("workspace", name)
        if d:
            return d
        self.hypr.focus_workspace(name)
        return ActionResult(True, "workspace", name)

    # ------------------------------------------------------------- frente
    def ensure_front(self, app_class: str) -> bool:
        """Garantiza que una ventana de `app_class` este mapeada y enfocada
        (Hyprland cambia al workspace que la contiene). Devuelve False si no
        existe o no se pudo traer: entonces NO se debe clicar."""
        try:
            win = self.hypr.find_client(klass=app_class)
            if win is None:
                return False
            activo = self.hypr.active_window()
            if activo is None or app_class.lower() not in activo.klass.lower():
                self.hypr.focus_window(win)
                time.sleep(0.5)
                activo = self.hypr.active_window()
            return activo is not None and app_class.lower() in activo.klass.lower()
        except Exception:
            return False

    # ------------------------------------------------------------- limpieza
    def close(self) -> None:
        self.pointer.close()
