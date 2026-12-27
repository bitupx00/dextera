"""Captura de pantalla con grim (wlroots screenshot protocol)."""
from __future__ import annotations

import shutil
import subprocess


class ScreenError(RuntimeError):
    pass


def _grim() -> str:
    path = shutil.which("grim")
    if not path:
        raise ScreenError("grim no esta instalado. En Arch/Omarchy: sudo pacman -S grim")
    return path


def capture(output: str | None = None, region: tuple[int, int, int, int] | None = None) -> bytes:
    """Captura PNG como bytes. `region` = (x, y, w, h) en coords globales."""
    args = [_grim()]
    if region is not None:
        x, y, w, h = region
        args += ["-g", f"{x},{y} {w}x{h}"]
    if output:
        args += ["-o", output]
    args += ["-"]
    r = subprocess.run(args, capture_output=True, timeout=30)
    if r.returncode != 0 or not r.stdout:
        raise ScreenError(f"grim fallo: {r.stderr.decode(errors='ignore')[:200]}")
    return r.stdout
