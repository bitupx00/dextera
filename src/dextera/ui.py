"""Dextera UI: dashboard web local moderno (servidor + ventana de app).

`dextera ui` levanta un servidor HTTP en 127.0.0.1 (solo localhost) que sirve
el dashboard (`web/index.html`) y una API minima de control que habla con el
agente por los mismos archivos de /tmp/dextera que el bucle ya escucha:

    GET  /                 dashboard
    GET  /api/status       estado del agente + lecciones + notas
    GET  /api/events       ultimos eventos (feed)  ?limit=N
    POST /api/pause        alterna pausa / reanudar (hud-pause)
    POST /api/stop         detiene al agente (hud-stop)
    POST /api/instruct     {"text": "..."} -> instruccion en vivo (lessons.json)

Despues abre el dashboard en una ventana de navegador en modo app, flotante y
fijada (pin) arriba del monitor por Hyprland. Teclas globales F1/F2/F3 siguen
vigentes (binds de Hyprland).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HUD_DIR = Path("/tmp/dextera")
LESSONS = Path(os.environ.get("DEXTERA_LESSONS",
                              "~/.config/dextera/lessons.json")).expanduser()
WEB_DIR = Path(__file__).parent / "web"


# ------------------------------------------------------------------ estado
def _read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def build_status() -> dict:
    st = _read_json(HUD_DIR / "status.json", {}) or {}
    paused = (HUD_DIR / "hud-pause").exists()
    stopped = (HUD_DIR / "hud-stop").exists()
    state = st.get("state", "idle")
    # sin latido reciente -> el agente no esta corriendo
    ts = st.get("ts") or 0
    if state == "running" and (time.time() - ts) > 90:
        state = "idle"
    if stopped:
        state = "stopped"
    elif state == "running" and paused:
        state = "paused"
    label, cls = {
        "running": ("ejecutando", "running"),
        "paused": ("en pausa", "paused"),
        "stopped": ("detenido", "stopped"),
        "done": ("tarea completada", "done"),
        "idle": ("sin agente", ""),
    }.get(state, (state, "error"))
    if state == "idle" and st.get("turn"):
        label = f"sin agente (ultimo turno {st.get('turn')})"
    return {
        "state": state, "label": label, "cls": cls,
        "turn": st.get("turn"), "max_turns": st.get("max_turns"),
        "task": st.get("task", ""), "paused_flag": paused,
        "lessons": _read_json(LESSONS, []) or [],
        "notes": _read_json(HUD_DIR / "notes.json", []) or [],
    }


def read_events(limit: int = 9) -> list[dict]:
    p = HUD_DIR / "events.jsonl"
    if not p.exists():
        return []
    rows = []
    for line in p.read_text(encoding="utf-8").splitlines()[-limit:]:
        try:
            e = json.loads(line)
            e["args_json"] = json.dumps(e.get("args", {}), ensure_ascii=False)
            rows.append(e)
        except Exception:
            continue
    return rows


def toggle_pause() -> bool:
    HUD_DIR.mkdir(parents=True, exist_ok=True)
    p = HUD_DIR / "hud-pause"
    if p.exists():
        p.unlink()
        return False
    p.write_text("1")
    return True


def stop_agent() -> None:
    HUD_DIR.mkdir(parents=True, exist_ok=True)
    (HUD_DIR / "hud-stop").write_text("1")
    p = HUD_DIR / "hud-pause"
    if p.exists():
        p.unlink()


def instruct(text: str) -> None:
    text = text.strip()[:600]
    if not text:
        return
    data = _read_json(LESSONS, []) or []
    if not isinstance(data, list):
        data = []
    data = [x for x in data if not str(x).startswith("INSTRUCCION DEL USUARIO")]
    data.insert(0, f"INSTRUCCION DEL USUARIO (prioritaria): {text}")
    LESSONS.parent.mkdir(parents=True, exist_ok=True)
    LESSONS.write_text(json.dumps(data[-30:], ensure_ascii=False, indent=1),
                       encoding="utf-8")


# ------------------------------------------------------------------ servidor
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):  # silencio en el terminal
        pass

    def _json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _file(self, name: str, ctype: str):
        p = WEB_DIR / name
        if not p.exists():
            return self._json({"error": "not found"}, 404)
        data = p.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "max-age=3600")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _html(self):
        html = (WEB_DIR / "index.html").read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(html)))
        self.end_headers()
        self.wfile.write(html)

    def do_GET(self):
        if self.path.startswith("/api/status"):
            return self._json(build_status())
        if self.path.startswith("/api/events"):
            q = self.path.split("limit=")
            n = int(q[1]) if len(q) > 1 and q[1].isdigit() else 9
            return self._json(read_events(n))
        if self.path.startswith("/logo.png"):
            return self._file("logo.png", "image/png")
        if self.path.startswith("/favicon.png"):
            return self._file("favicon.png", "image/png")
        return self._html()

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n) if n else b""
        if self.path.startswith("/api/pause"):
            return self._json({"paused": toggle_pause()})
        if self.path.startswith("/api/stop"):
            stop_agent()
            return self._json({"stopped": True})
        if self.path.startswith("/api/instruct"):
            try:
                instruct(json.loads(raw or b"{}").get("text", ""))
            except Exception as e:
                return self._json({"error": str(e)}, 400)
            return self._json({"ok": True})
        self._json({"error": "not found"}, 404)


def serve(port: int = 8766) -> ThreadingHTTPServer:
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


# ------------------------------------------------------------------ ventana
BROWSERS = ("google-chrome", "google-chrome-stable", "chromium", "brave", "firefox")


def open_window(url: str, width: int = 980, height: int = 520) -> bool:
    exe = next((b for b in BROWSERS if shutil.which(b)), None)
    if not exe:
        return False
    args = [exe, f"--app={url}", "--class=dextera-ui", "--name=dextera-ui",
            f"--window-size={width},{height}", "--new-window"]
    if exe == "firefox":
        args = [exe, "--new-window", url, "--class", "dextera-ui"]
    subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=True)
    # localizar la ventana por TITULO (Chrome ignora --class bajo Ozone)
    addr = None
    for _ in range(14):
        time.sleep(0.5)
        try:
            out = subprocess.run(["hyprctl", "-j", "clients"], capture_output=True,
                                 text=True, timeout=5).stdout
            for c in json.loads(out or "[]"):
                t = c.get("title", "")
                if t.strip().lower() == "dextera" or t.startswith("Dextera \u2014"):
                    addr = c.get("address")
                    break
            if addr:
                break
        except Exception:
            pass
    sel = f"address:{addr}" if addr else "class:dextera-ui"
    for cmd in (
        f'hl.dsp.window.float({{window="{sel}", action="on"}})',
    ):
        subprocess.run(["hyprctl", "dispatch", cmd], capture_output=True)
    time.sleep(0.6)  # flotar antes de mover: mover una ventana fijada no cruza monitores
    for cmd in (
        f'hl.dsp.window.move({{window="{sel}", x={3840 - width - 24}, y=36}})',
        f'hl.dsp.window.resize({{window="{sel}", x={width}, y={height}}})',
        f'hl.dsp.window.pin({{window="{sel}", action="on"}})',
    ):
        subprocess.run(["hyprctl", "dispatch", cmd], capture_output=True)
    return True


def main(argv: list[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="dextera ui")
    ap.add_argument("--port", type=int, default=8766)
    ap.add_argument("--no-window", action="store_true", help="solo servidor")
    ap.add_argument("--width", type=int, default=980)
    ap.add_argument("--height", type=int, default=520)
    a = ap.parse_args(argv)
    srv = serve(a.port)
    url = f"http://127.0.0.1:{a.port}/"
    print(f"dextera ui: {url}  (Ctrl+C para salir)", flush=True)
    if not a.no_window:
        if not open_window(url, a.width, a.height):
            print("no encontre navegador: abre la URL manualmente", flush=True)
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        pass
    finally:
        srv.shutdown()
    return 0
