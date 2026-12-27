"""Diagnostico del entorno deft (doctor)."""
from __future__ import annotations

import shutil

from dextera.hands.hyprland import Hyprland, HyprlandError


def doctor() -> int:
    checks: list[tuple[str, bool, str]] = []

    def check(name: str, fn):
        try:
            ok, detail = fn()
        except Exception as e:
            ok, detail = False, str(e)[:200]
        checks.append((name, ok, detail))

    def c_wayland():
        import os
        wd = os.environ.get("WAYLAND_DISPLAY", "")
        xdg = os.environ.get("XDG_RUNTIME_DIR", "")
        return (bool(wd), f"WAYLAND_DISPLAY={wd or '<no set>'} XDG_RUNTIME_DIR={xdg or '<no set>'}")

    def c_hyprland():
        h = Hyprland()
        v = h.api_version()
        n = len(h.clients())
        return True, f"Hyprland {v[0]}.{v[1]}{' (API Lua)' if v >= (0, 57) else ' (API clasica)'}, {n} ventanas"

    def c_grim():
        p = shutil.which("grim")
        return (p is not None, p or "falta grim (pacman -S grim)")

    def c_wtype():
        p = shutil.which("wtype")
        return (p is not None, p or "falta wtype (pacman -S wtype)")

    def c_pywayland():
        import pywayland  # noqa: F401
        return True, "pywayland instalado"

    def c_protocols():
        from dextera.wayland_protocols.ffwl.wlr_virtual_pointer_unstable_v1 import (
            ZwlrVirtualPointerManagerV1,
        )
        return True, "bindings zwlr_virtual_pointer listos"

    def c_pointer_globals():
        h = Hyprland()
        from pywayland.client import Display
        from dextera.wayland_protocols.ffwl.wayland import WlSeat
        found = {}

        def on_global(registry, name, interface, version):
            found[interface] = version

        d = Display()
        d.connect()
        reg = d.get_registry()
        reg.dispatcher["global"] = on_global
        d.roundtrip(); d.roundtrip()
        d.disconnect()
        ok = "wl_seat" in found and "zwlr_virtual_pointer_manager_v1" in found
        return ok, f"globals: seat={'wl_seat' in found}, pointer={'zwlr_virtual_pointer_manager_v1' in found}"

    check("Wayland (env)", c_wayland)
    check("Hyprland IPC", c_hyprland)
    check("grim (pantalla)", c_grim)
    check("wtype (teclado)", c_wtype)
    check("pywayland", c_pywayland)
    check("bindings de protocolo", c_protocols)
    check("globals del compositor", c_pointer_globals)

    print("dextera doctor\n" + "=" * 50)
    fails = 0
    for name, ok, detail in checks:
        mark = "OK  " if ok else "FAIL"
        if not ok:
            fails += 1
        print(f"[{mark}] {name}: {detail}")
    print("=" * 50)
    if fails == 0:
        print("Todo listo: dextera puede ver y tocar tu escritorio.")
    else:
        print(f"{fails} problema(s). Revisa los detalles de arriba.")
    return 0 if fails == 0 else 1
