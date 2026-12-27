"""Teclado virtual via wtype (zwp_virtual_keyboard_v1, sin root).

wtype usa los nombres de keysym de xkb: letras minusculas, numeros,
"Return", "space", "Tab", "Escape", "BackSpace", "Delete", flechas
("Left","Up"...), F1..F12, etc. Los combos van separados por '+':
"ctrl+shift+t", "super+Return".
"""
from __future__ import annotations

import shutil
import subprocess
from typing import Callable

Modifier = str


class KeyboardError(RuntimeError):
    pass


def _wtype_path() -> str:
    path = shutil.which("wtype")
    if not path:
        raise KeyboardError(
            "wtype no esta instalado. En Arch/Omarchy: sudo pacman -S wtype"
        )
    return path


def type_text(text: str, delay_ms: int = 0) -> None:
    """Escribe texto literal (respetando saltos de linea)."""
    args = [_wtype_path()]
    if delay_ms:
        args += ["-d", str(delay_ms)]
    args += ["--", text]
    r = subprocess.run(args, capture_output=True, text=True, timeout=30)
    if r.returncode != 0:
        raise KeyboardError(f"wtype fallo: {r.stderr.strip()[:200]}")


def press_key(combo: str, delay_ms: int = 0) -> None:
    """Pulsa un combo tipo 'ctrl+s', 'Return', 'super+v'."""
    parts = [p.strip() for p in combo.split("+") if p.strip()]
    if not parts:
        raise KeyboardError("combo vacio")
    args = [_wtype_path()]
    if delay_ms:
        args += ["-d", str(delay_ms)]
    for mod in parts[:-1]:
        args += ["-M", _normalize_mod(mod)]
    args += ["-k", parts[-1]]
    for mod in parts[:-1]:
        args += ["-m", _normalize_mod(mod)]
    r = subprocess.run(args, capture_output=True, text=True, timeout=30)
    if r.returncode != 0:
        raise KeyboardError(f"wtype fallo con {combo!r}: {r.stderr.strip()[:200]}")


def _normalize_mod(mod: str) -> str:
    table = {
        "ctrl": "ctrl", "control": "ctrl", "ctl": "ctrl",
        "alt": "alt", "option": "alt",
        "shift": "shift",
        "super": "logo", "win": "logo", "meta": "logo", "logo": "logo",
    }
    return table.get(mod.lower(), mod.lower())


KEY_ALIASES = {
    "enter": "Return", "return": "Return",
    "esc": "Escape", "escape": "Escape",
    "space": "space", "tab": "Tab",
    "backspace": "BackSpace", "del": "Delete", "delete": "Delete",
    "up": "Up", "down": "Down", "left": "Left", "right": "Right",
    "home": "Home", "end": "End", "pgup": "Prior", "pgdown": "Next",
    "pageup": "Prior", "pagedown": "Next",
}


def normalize_key(key: str) -> str:
    k = key.strip()
    return KEY_ALIASES.get(k.lower(), k)


def self_test(hypr, wait_s: float = 4.0) -> str:
    """Prueba real: abre una ventana propia, enfoca y escribe texto."""
    import time as _t
    title = "dextera-kbd-test"
    hypr.exec_cmd(f"alacritty --title {title} -e bash")
    deadline = _t.time() + wait_s
    win = None
    while _t.time() < deadline and win is None:
        _t.sleep(0.3)
        win = hypr.find_client(title=title)
    if win is None:
        return "FAIL: ventana de prueba no aparecio"
    try:
        _t.sleep(0.6)
        hypr.focus_window(win)
        _t.sleep(0.4)
        type_text("dextera-kbd-ok")
        _t.sleep(0.6)
        press_key("ctrl+shift+u")  # no-op visible: prueba combos sin riesgo
        _t.sleep(0.3)
        return "PASS: teclado (wtype) ejecuto texto y combos sin error; verifica el texto en la ventana si esta visible"
    finally:
        hypr.close_window(win)
