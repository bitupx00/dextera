"""IPC con Hyprland: consultas JSON + dispatchers.

Soporta DOS generaciones de API:
- Hyprland >= 0.57: dispatchers en Lua (hl.dsp.window.close({...}), etc.)
- Hyprland <= 0.56: dispatchers clasicos (focuswindow, closewindow, ...)

La deteccion es automatica via `hyprctl version`.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class HyprlandError(RuntimeError):
    pass


@dataclass
class Client:
    address: str
    pid: int
    klass: str
    title: str
    at: list[int]
    size: list[int]
    workspace: str
    monitor: int
    floating: bool
    pinned: bool
    fullscreen: int
    hidden: bool = False

    @property
    def center(self) -> tuple[int, int]:
        return (self.at[0] + self.size[0] // 2, self.at[1] + self.size[1] // 2)


class Hyprland:
    def __init__(self) -> None:
        self._sig = self._find_signature()
        self._api_version: tuple[int, int] | None = None

    # ------------------------------------------------------------- entorno
    @staticmethod
    def _find_signature() -> str:
        sig = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE", "").strip()
        if sig:
            return sig
        # sesiones lanzadas por uwsm/systemd: la firma vive en el user manager
        try:
            out = subprocess.run(
                ["systemctl", "--user", "show-environment"],
                capture_output=True, text=True, timeout=5,
            ).stdout
            m = re.search(r"^HYPRLAND_INSTANCE_SIGNATURE=(.+)$", out, re.M)
            if m:
                return m.group(1).strip()
        except Exception:
            pass
        # ultimo recurso: el dir runtime de hyprland
        xdg = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
        base = Path(xdg) / "hyprland"
        if base.is_dir():
            for d in sorted(base.iterdir()):
                if d.is_dir() and (d / ".socket.sock").exists():
                    return d.name
        return ""

    @property
    def signature(self) -> str:
        return self._sig

    def _env(self) -> dict[str, str]:
        env = dict(os.environ)
        if self._sig:
            env["HYPRLAND_INSTANCE_SIGNATURE"] = self._sig
        else:
            env.pop("HYPRLAND_INSTANCE_SIGNATURE", None)
        return env

    def _run(self, *args: str) -> str:
        try:
            r = subprocess.run(["hyprctl", *args], capture_output=True, text=True,
                               timeout=10, env=self._env())
        except FileNotFoundError as e:
            raise HyprlandError("hyprctl no esta instalado (paquete: hyprland)") from e
        if r.returncode != 0:
            raise HyprlandError(f"hyprctl {' '.join(args)} fallo (rc={r.returncode}): "
                                f"{(r.stderr or r.stdout).strip()[:300]}")
        return r.stdout

    def json(self, query: str) -> Any:
        return json.loads(self._run("-j", query))

    # ------------------------------------------------------------- version
    def api_version(self) -> tuple[int, int]:
        """(mayor, menor) de Hyprland; 0.57+ = API Lua."""
        if self._api_version is None:
            head = self._run("version").splitlines()[0]
            m = re.search(r"Hyprland\s+(\d+)\.(\d+)", head)
            if not m:
                raise HyprlandError(f"no pude parsear la version: {head!r}")
            self._api_version = (int(m.group(1)), int(m.group(2)))
        return self._api_version

    @property
    def lua_api(self) -> bool:
        return self.api_version() >= (0, 57)

    # ------------------------------------------------------------- queries
    def clients(self) -> list[Client]:
        out = []
        for c in self.json("clients"):
            if not c.get("mapped", True):
                continue
            ws = c.get("workspace") or {}
            out.append(Client(
                address=c.get("address", ""),
                pid=int(c.get("pid", 0)),
                klass=c.get("class", ""),
                title=c.get("title", ""),
                at=[int(x) for x in (c.get("at") or [0, 0])],
                size=[int(x) for x in (c.get("size") or [0, 0])],
                workspace=str(ws.get("name", "?")),
                monitor=int(c.get("monitor", 0)),
                floating=bool(c.get("floating", False)),
                pinned=bool(c.get("pinned", False)),
                fullscreen=int(c.get("fullscreen", 0)),
                hidden=bool(c.get("hidden", False)),
            ))
        return out

    def find_client(self, title: str | None = None, klass: str | None = None,
                    pid: int | None = None, address: str | None = None) -> Client | None:
        if title is None and klass is None and pid is None and address is None:
            return None  # sin selector no se toca ninguna ventana (LOG-03)
        for c in self.clients():
            if title is not None and title.lower() not in c.title.lower():
                continue
            if klass is not None and klass.lower() not in c.klass.lower():
                continue
            if pid is not None and c.pid != pid:
                continue
            if address is not None and c.address != address:
                continue
            return c
        return None

    def monitors(self) -> list[dict]:
        return self.json("monitors")

    def layout_bounds(self) -> tuple[int, int, int, int]:
        """BBox completo del layout (min_x, min_y, ancho, alto) para el puntero absoluto."""
        ms = self.monitors()
        xs = [int(m.get("x", 0)) for m in ms]
        ys = [int(m.get("y", 0)) for m in ms]
        rights = [int(m.get("x", 0)) + int(m.get("width", 0)) for m in ms]
        bots = [int(m.get("y", 0)) + int(m.get("height", 0)) for m in ms]
        min_x, min_y = min(xs), min(ys)
        return (min_x, min_y, max(rights) - min_x, max(bots) - min_y)

    def active_window(self) -> Client | None:
        raw = self.json("activewindow")
        if not raw or raw.get("address") is None:
            return None
        ws = raw.get("workspace") or {}
        return Client(
            address=raw.get("address", ""), pid=int(raw.get("pid", 0)),
            klass=raw.get("class", ""), title=raw.get("title", ""),
            at=[int(x) for x in (raw.get("at") or [0, 0])],
            size=[int(x) for x in (raw.get("size") or [0, 0])],
            workspace=str(ws.get("name", "?")), monitor=int(raw.get("monitor", 0)),
            floating=bool(raw.get("floating", False)), pinned=bool(raw.get("pinned", False)),
            fullscreen=int(raw.get("fullscreen", 0)), hidden=bool(raw.get("hidden", False)),
        )

    def active_workspace(self) -> dict:
        return self.json("activeworkspace")

    # ------------------------------------------------------------- dispatch
    @staticmethod
    def _lua_value(v: Any) -> str:
        if isinstance(v, bool):
            return "true" if v else "false"
        if isinstance(v, (int, float)):
            return str(v)
        s = str(v).replace("\\", "\\\\").replace('"', '\\"')
        return f'"{s}"'

    @staticmethod
    def _lua_call(path: list[str], args: dict[str, Any]) -> str:
        table = ", ".join(f"{k}={Hyprland._lua_value(v)}" for k, v in args.items())
        return "hl.dsp." + ".".join(path) + "({" + table + "})"

    def dispatch(self, name: str, args: dict[str, Any] | None = None) -> str:
        """Ejecuta un dispatcher con la API correcta segun la version.

        `name` es el nombre logico de manos (ej: 'window.close', 'focus',
        'exec_cmd'); se traduce a la sintaxis de la version instalada.
        """
        args = args or {}
        if self.lua_api:
            if name in ("exec_cmd", "exec_raw"):
                # estos toman string directo: hl.dsp.exec_cmd('cmd')
                val = self._lua_value(args.get("command", args.get("cmd", "")))
                fname = "exec_cmd" if name == "exec_cmd" else "exec_raw"
                cmd = f"hl.dsp.{fname}({val})"
            else:
                cmd = self._lua_call(name.split("."), args)
        else:
            cmd = self._classic_command(name, args)
        out = self._run("dispatch", cmd)
        if out.strip().lower().startswith("error"):
            raise HyprlandError(f"dispatch {name} {args} -> {out.strip()[:300]}")
        return out.strip()

    @staticmethod
    def _selector(args: dict[str, Any]) -> str:
        """Construye el selector clasico de ventana a partir de args."""
        if "window" in args:
            return str(args["window"])
        if "pid" in args:
            return f"pid:{args['pid']}"
        if "class" in args:
            return f"class:{args['class']}"
        if "title" in args:
            return f"title:{args['title']}"
        return "activewindow"

    def _classic_command(self, name: str, args: dict[str, Any]) -> str:
        sel = self._selector(args)
        table = {
            "window.close":  f"closewindow {sel}",
            "window.kill":   f"killwindow {sel}",
            "window.float":  f"togglefloating {sel}",
            "window.center": f"centerwindow {sel}",
            "window.move":   f"movewindowpixel exact {args.get('x', 0)},{args.get('y', 0)},{sel}",
            "window.resize": f"resizewindowpixel exact {args.get('x', 0)},{args.get('y', 0)},{sel}",
            "focus":         (f"focuswindow {sel}" if "window" in args
                              else f"workspace {args.get('workspace', '1')}"),
            "cursor.move":   f"movecursor {args.get('x', 0)} {args.get('y', 0)}",
            "workspace":     f"workspace {args.get('workspace', '1')}",
            "exec_cmd":      f"exec {args.get('command', args.get('cmd', ''))}",
            "exit":          "exit",
        }.get(name)
        if table is None:
            raise HyprlandError(f"dispatcher sin traduccion clasica: {name}")
        return table

    # ------------------------------------------------------------- accion
    def exec_cmd(self, command: str) -> None:
        self.dispatch("exec_cmd", {"command": command})

    def close_window(self, client: Client) -> None:
        self.dispatch("window.close", {"window": f"address:{client.address}"})

    def kill_window(self, client: Client) -> None:
        self.dispatch("window.kill", {"window": f"address:{client.address}"})

    def focus_window(self, client: Client) -> None:
        self.dispatch("focus", {"window": f"address:{client.address}"})

    def move_window_to(self, client: Client, x: int, y: int) -> None:
        self.dispatch("window.move", {"window": f"address:{client.address}", "x": x, "y": y})

    def resize_window_to(self, client: Client, w: int, h: int) -> None:
        """Redimensiona a w x h MANTENIENDO la esquina superior izquierda.

        El dispatcher window.resize de Hyprland ancla por el CENTRO de la
        ventana: si no se compensa, la esquina se mueve al cambiar el tamano.
        Estrategia: resize + volver a fijar la esquina original.
        """
        # leer la esquina ACTUAL (el snapshot del cliente puede estar viejo)
        pre = self.find_client(address=client.address)
        self.dispatch("window.resize", {"window": f"address:{client.address}", "x": w, "y": h})
        post = self.find_client(address=client.address)
        if pre is not None and post is not None:
            self.move_window_to(post, pre.at[0], pre.at[1])

    def float_window(self, client: Client, on: bool) -> None:
        self.dispatch("window.float", {"window": f"address:{client.address}",
                                       "action": "on" if on else "off"})

    def focus_workspace(self, ws: str) -> None:
        self.dispatch("focus", {"workspace": ws})

    def move_cursor(self, x: int, y: int) -> None:
        self.dispatch("cursor.move", {"x": x, "y": y})
