"""HUD de control de Dextera: barra superior siempre visible.

Muestra estado del agente (turno, objetivo) y da control total:
pausa, reanudar, detener, enviar instrucciones en vivo y limpiar lecciones.
La comunicacion es por archivos en /tmp/dextera (el mismo canal que el
bucle ya escucha), asi que el HUD es independiente del proceso del agente.

Uso: dextera hud   (ventana flotante fijada arriba del monitor activo)
"""
from __future__ import annotations

import json
import os
import subprocess
import threading
import time
from pathlib import Path

HUD_DIR = Path("/tmp/dextera")
LESSONS = Path(os.environ.get("DEXTERA_LESSONS",
                              "~/.config/dextera/lessons.json")).expanduser()

BG = "#0b1220"
FG = "#dbe6f4"
ACCENT = "#22d3ee"
DIM = "#7c8db0"
BTN = "#132033"
RED = "#ef4444"
GREEN = "#22c55e"


class Hud:
    def __init__(self) -> None:
        os.makedirs(HUD_DIR, exist_ok=True)
        import tkinter as tk
        self.tk = tk
        self.root = tk.Tk()
        self.root.title("Dextera HUD")
        self.root.configure(bg=BG)
        self.root.attributes("-topmost", True)
        self.root.resizable(False, False)
        self.paused = False
        self._build()
        self.root.after(50, self._place_top)
        self.root.after(900, self._tick)

    # ------------------------------------------------------------- ui
    def _build(self) -> None:
        tk = self.tk
        f = ("DejaVu Sans", 10)
        fb = ("DejaVu Sans", 10, "bold")

        top = tk.Frame(self.root, bg=BG)
        top.pack(fill="x", padx=10, pady=(8, 2))
        self.dot = tk.Label(top, text="●", fg=DIM, bg=BG, font=("DejaVu Sans", 12))
        self.dot.pack(side="left")
        tk.Label(top, text=" DEXTERA ", fg=ACCENT, bg=BG, font=fb).pack(side="left")
        self.state = tk.Label(top, text="sin agente", fg=DIM, bg=BG, font=f)
        self.state.pack(side="left", padx=8)
        # wraplength acota el ancho del HUD: la barra NO debe tapar el reloj
        # del juego (arriba a la derecha) ni la barra de colonos (arriba izq.)
        self.task = tk.Label(top, text="", fg=FG, bg=BG, font=f, anchor="w",
                             wraplength=430, justify="left", width=52)
        self.task.pack(side="left", fill="x", expand=True)

        mid = tk.Frame(self.root, bg=BG)
        mid.pack(fill="x", padx=10, pady=2)
        self.b_pause = tk.Button(mid, text="⏸ Pausa", command=self.toggle_pause,
                                 bg=BTN, fg=FG, font=f, relief="flat",
                                 activebackground="#1b2c47", padx=10, cursor="hand2")
        self.b_pause.pack(side="left")
        tk.Button(mid, text="⏹ Detener", command=self.stop_agent,
                  bg=BTN, fg=RED, font=f, relief="flat",
                  activebackground="#2a1420", padx=10, cursor="hand2").pack(side="left", padx=6)
        tk.Button(mid, text="✦ Lecciones: ver", command=self.show_lessons,
                  bg=BTN, fg=FG, font=f, relief="flat",
                  activebackground="#1b2c47", padx=10, cursor="hand2").pack(side="left")
        self.turn_lbl = tk.Label(mid, text="turno –", fg=DIM, bg=BG, font=f)
        self.turn_lbl.pack(side="right")

        row = tk.Frame(self.root, bg=BG)
        row.pack(fill="x", padx=10, pady=(4, 10))
        self.entry = tk.Entry(row, bg="#0e1729", fg=FG, font=f,
                              insertbackground=ACCENT, relief="flat",
                              width=52)
        self.entry.pack(side="left", fill="x", expand=True, ipady=5)
        self.entry.bind("<Return>", lambda e: self.send())
        # atajos cuando el HUD tiene el foco
        self.root.bind("<F1>", lambda e: self.show_lessons())
        self.root.bind("<F2>", lambda e: self.toggle_pause())
        self.root.bind("<F3>", lambda e: self.stop_agent())
        tk.Button(row, text="Instruir ▸", command=self.send,
                  bg=ACCENT, fg="#04121a", font=fb, relief="flat",
                  activebackground="#67e8f9", padx=12, cursor="hand2").pack(side="left", padx=(6, 0))

    def _place_top(self, monitor_width: int = 1920, monitor_x: int = 0) -> None:
        """Fijar la ventana arriba-centro del monitor indicado y fijarla en Hyprland."""
        self.root.update_idletasks()
        try:
            import json as _json
            import subprocess as _sp
            out = _sp.run(["hyprctl", "-j", "monitors"], capture_output=True,
                          text=True).stdout
            mons = _json.loads(out)
            mon = mons[0] if mons else {}
            monitor_x = int(mon.get("x", 0))
            monitor_width = int(mon.get("width", monitor_width))
        except Exception:
            pass
        w = self.root.winfo_width()
        x = max(0, monitor_x + (monitor_width - w) // 2)
        self.root.geometry(f"+{x}+8")
        subprocess.run(["hyprctl", "dispatch",
                        f"hl.dsp.window.float({{window=\"title:Dextera HUD\", action=\"on\"}})"],
                       capture_output=True)
        subprocess.run(["hyprctl", "dispatch",
                        f"hl.dsp.window.pin({{window=\"title:Dextera HUD\", action=\"on\"}})"],
                       capture_output=True)
        self.root.attributes("-topmost", True)

    # ------------------------------------------------------------- acciones
    def toggle_pause(self) -> None:
        self.paused = not self.paused
        p = HUD_DIR / "hud-pause"
        if self.paused:
            p.write_text("1")
            self.b_pause.configure(text="▶ Reanudar", fg=GREEN)
        else:
            if p.exists():
                p.unlink()
            self.b_pause.configure(text="⏸ Pausa", fg=FG)

    def stop_agent(self) -> None:
        (HUD_DIR / "hud-stop").write_text("1")
        self.state.configure(text="detenido", fg=RED)

    def send(self) -> None:
        txt = self.entry.get().strip()
        if not txt:
            return
        data = []
        if LESSONS.exists():
            try:
                data = json.loads(LESSONS.read_text(encoding="utf-8"))
                if not isinstance(data, list):
                    data = []
            except Exception:
                data = []
        data.insert(0, f"INSTRUCCION DEL USUARIO (prioritaria): {txt}")
        # mantener solo las ultimas 2 instrucciones del usuario + el resto
        user = [x for x in data if x.startswith("INSTRUCCION DEL USUARIO")][:2]
        resto = [x for x in data if not x.startswith("INSTRUCCION DEL USUARIO")]
        LESSONS.write_text(json.dumps(user + resto, ensure_ascii=False, indent=1),
                           encoding="utf-8")
        self.entry.delete(0, "end")
        self.state.configure(text="instrucción enviada ▸", fg=ACCENT)

    def show_lessons(self) -> None:
        try:
            data = json.loads(LESSONS.read_text(encoding="utf-8"))
        except Exception:
            data = []
        win = self.tk.Toplevel(self.root)
        win.title("Lecciones aprendidas")
        win.configure(bg=BG)
        win.attributes("-topmost", True)
        box = self.tk.Text(win, bg="#0e1729", fg=FG, width=90, height=22,
                           relief="flat", font=("DejaVu Sans", 10))
        box.pack(padx=8, pady=8)
        box.insert("1.0", "\n".join(f"• {x}" for x in data) or "(sin lecciones)")

    # ------------------------------------------------------------- polling
    def _tick(self) -> None:
        try:
            st = json.loads((HUD_DIR / "status.json").read_text(encoding="utf-8"))
            if st.get("paused"):
                self.state.configure(text="en pausa", fg=GREEN)
            elif st.get("state") == "done":
                self.state.configure(text="tarea completada", fg=GREEN)
            else:
                self.state.configure(text="ejecutando", fg=ACCENT)
            self.turn_lbl.configure(text=f"turno {st.get('turn', '-')}/{st.get('max_turns', '-')}")
            self.task.configure(text=st.get("task", ""))
            self.dot.configure(fg=GREEN)
        except Exception:
            self.state.configure(text="sin agente", fg=DIM)
            self.dot.configure(fg=DIM)
            self.turn_lbl.configure(text="turno –")
        self.root.after(900, self._tick)

    def run(self) -> None:
        self.root.mainloop()


def main() -> int:
    Hud().run()
    return 0
