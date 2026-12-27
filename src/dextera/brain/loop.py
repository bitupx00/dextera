"""Bucle percibir -> decidir -> actuar -> verificar."""
from __future__ import annotations

import io
import json
import os
import shutil
import tempfile
import time

HUD_DIR = "/tmp/dextera"

from dataclasses import dataclass, field
from typing import Callable

from dextera.brain.actions import Action, parse_action
from dextera.brain.memory import SessionMemory
from dextera.brain.providers.base import Provider
from dextera.hands.api import HandsAPI
from dextera.hands.hyprland import Hyprland


@dataclass
class TurnLog:
    turn: int
    action: dict
    observation: str
    ok: bool
    screenshot_path: str = ""


@dataclass
class RunResult:
    success: bool
    summary: str
    turns: list[TurnLog] = field(default_factory=list)


class DriveLoop:
    """Bucle principal del modo run (actuar en el escritorio)."""

    def __init__(self, hands: HandsAPI, provider: Provider, max_turns: int = 12,
                 log: Callable[[str], None] | None = None,
                 region: tuple[int, int, int, int] | None = None,
                 memory: "SessionMemory | None" = None,
                 target_app: str | None = None) -> None:
        self.hands = hands
        self.provider = provider
        self.max_turns = max_turns
        self.region = region  # (x, y, w, h) del area de juego en coords globales
        self.memory = memory
        self.target_app = target_app  # clase de ventana que debe estar delante al actuar
        self._log = log or (lambda m: print(m, flush=True))

    # con la REJILLA etiquetada el modelo lee coordenadas directas de la imagen:
    # espacio de imagen == espacio de pantalla (region), sin conversion alguna
    MAX_SHOT_W = 1920
    GRID_STEP = 120

    def run(self, task: str) -> RunResult:
        history: list[dict] = []
        turns: list[TurnLog] = []
        # SEC-03: directorio PRIVADO (0700) e impredecible por sesion
        shot_dir = tempfile.mkdtemp(prefix="dextera-shots-")
        repeats = 0
        last_sig = None
        try:
            return self._run_task(task, history, turns, shot_dir)
        finally:
            shutil.rmtree(shot_dir, ignore_errors=True)

    def _run_task(self, task: str, history: list[dict], turns: list[TurnLog],
                  shot_dir: str) -> RunResult:
        repeats = 0
        last_sig = None

        for turn in range(1, self.max_turns + 1):
            # --- control desde el HUD (F2 pausa / F3 detener) ---
            os.makedirs(HUD_DIR, exist_ok=True)
            if os.path.exists(f"{HUD_DIR}/hud-stop"):
                self._log("[hud] detenido por el usuario")
                if self.memory is not None:
                    self.memory.save()
                self._publish_status(turn, task, "stopped")
                return RunResult(True, "detenido por el usuario desde el HUD", turns)
            while os.path.exists(f"{HUD_DIR}/hud-pause"):
                if not getattr(self, "_pause_logged", False):
                    self._log("[hud] EN PAUSA (F2 o el HUD reanudan)")
                    self._pause_logged = True
                    self._publish_status(turn, task, "running", paused=True)
                time.sleep(0.5)
            self._pause_logged = False
            self._publish_status(turn, task, "running")
            shot = self.hands.screenshot(region=self.region)
            png, coord_scale, img_size = self._prepare_shot(shot)
            if hasattr(self.provider, "image_size"):
                self.provider.image_size = img_size
            shot_path = os.path.join(shot_dir, f"turn-{turn:02d}.png")
            with open(shot_path, "wb") as f:
                f.write(png)

            if self.memory is not None:
                self.memory.reload()
            windows = self.hands.list_windows()
            observation_extra = ""
            if repeats >= 2:
                observation_extra = (f" ADVERTENCIA: ya repetiste la misma accion {repeats} veces "
                                     "sin efecto aparente. Revisa la captura: o las coordenadas "
                                     "estan mal o el elemento no responde; elige otra estrategia.")
                if self.memory is not None and repeats == 2:
                    self.memory.add_lesson(
                        f"la accion {action.kind if 'action' in dir() else ''} repetida 3 veces "
                        "no tuvo efecto: verificar el objetivo real en la captura antes de reintentar")
            prompt_task = task + observation_extra
            if self.memory is not None:
                mem_block = self.memory.render(task)
                if mem_block:
                    prompt_task += "\n\n" + mem_block
                    self._log(f"[turno {turn}] memoria inyectada: "
                              f"{len(self.memory.lessons)} lecciones, "
                              f"{len(self.memory.notes)} notas ({len(mem_block)} chars)")
            raw = None
            for intento, espera in enumerate((5, 15, 30), 1):
                try:
                    raw = self.provider.decide(png, prompt_task, history, windows)
                    break
                except Exception as e:
                    self._log(f"[turno {turn}] error del cerebro (intento {intento}/3): {e}")
                    if intento == 3:
                        return RunResult(False, f"error del cerebro en turno {turn}: {e}", turns)
                    time.sleep(espera)
            assert raw is not None

            action = parse_action(raw)
            if action is not None and coord_scale != 1.0:
                action = self._rescale(action, coord_scale)
            sig = json.dumps({"action": action.kind, **action.args}, sort_keys=True) if action else None
            if sig is not None and sig == last_sig:
                repeats += 1
            else:
                repeats = 0
                last_sig = sig
            if action is None:
                self._log(f"[turno {turn}] accion invalida: {raw!r}")
                history.append({"action": raw, "observation": "accion invalida, usa el esquema"})
                turns.append(TurnLog(turn, raw, "accion invalida", False, shot_path))
                continue

            self._log(f"[turno {turn}] -> {action.kind} {json.dumps(action.args, ensure_ascii=False)[:160]}")
            if self.memory is not None:
                note = action.args.get("note")
                if note:
                    self.memory.add_note(f"[turno {turn}] {note}")
            observation, ok = self._execute(action)
            # evento para la UI (feed en vivo)
            try:
                os.makedirs(HUD_DIR, exist_ok=True)
                with open(f"{HUD_DIR}/events.jsonl", "a") as f:
                    f.write(json.dumps({"turn": turn, "kind": action.kind,
                                        "args": {k: (str(v)[:80]) for k, v in action.args.items()},
                                        "note": str(action.args.get("note", ""))[:240],
                                        "ok": ok, "observation": observation[:160],
                                        "ts": int(time.time())}, ensure_ascii=False) + "\n")
            except Exception:
                pass
            if self.memory is not None and not ok and action.kind not in ("done", "answer"):
                self.memory.add_lesson(f"{action.kind} fallo: {observation[:120]}")
            history.append({"action": {"action": action.kind, **action.args},
                            "observation": observation})
            # notas publicadas para la UI
            if self.memory is not None:
                try:
                    with open(f"{HUD_DIR}/notes.json", "w") as f:
                        json.dumps = json.dumps  # noqa
                        f.write(json.dumps(self.memory.notes[-8:], ensure_ascii=False))
                except Exception:
                    pass
            turns.append(TurnLog(turn, {"action": action.kind, **action.args},
                                 observation, ok, shot_path))

            if action.kind == "done":
                self._publish_status(turn, task, "done")
                if self.memory is not None:
                    self.memory.save()
                return RunResult(True, str(action.args.get("summary", "tarea terminada")), turns)
            if action.kind == "answer":
                if self.memory is not None:
                    self.memory.save()
                return RunResult(True, str(action.args.get("text", "")), turns)
            time.sleep(0.6)  # dejar que la UI reaccione antes de la proxima captura

        if self.memory is not None:
            self.memory.save()
        return RunResult(False, f"se agotaron los {self.max_turns} turnos", turns)

    @classmethod
    def _prepare_shot(cls, png: bytes) -> tuple[bytes, float, tuple[int, int] | None]:
        """Rejilla con coordenadas + JPEG ligero. Devuelve (imagen, 1.0, (w, h))."""
        try:
            from PIL import Image, ImageDraw, ImageFont
            img = Image.open(io.BytesIO(png)).convert("RGB")
        except Exception:
            return png, 1.0, None
        w, h = img.size
        if w > cls.MAX_SHOT_W:
            k = cls.MAX_SHOT_W / w
            img = img.resize((cls.MAX_SHOT_W, int(h * k)))
            w, h = img.size
        try:
            draw = ImageDraw.Draw(img, "RGBA")
            try:
                font = ImageFont.load_default(size=14)
            except Exception:
                font = None
            step = cls.GRID_STEP
            for x in range(step, w, step):
                draw.line([(x, 0), (x, h)], fill=(0, 229, 255, 110), width=1)
                draw.text((x + 3, 3), str(x), fill=(0, 229, 255, 255), font=font)
                draw.text((x + 3, h - 18), str(x), fill=(0, 229, 255, 255), font=font)
            for y in range(step, h, step):
                draw.line([(0, y), (w, y)], fill=(0, 229, 255, 110), width=1)
                draw.text((3, y + 3), str(y), fill=(0, 229, 255, 255), font=font)
                draw.text((w - 40, y + 3), str(y), fill=(0, 229, 255, 255), font=font)
        except Exception:
            pass
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=85)
        return buf.getvalue(), 1.0, (w, h)

    def _rescale(self, action, factor: float):
        """Convierte coordenadas del espacio de la imagen al layout real."""
        coord_keys = {"x", "y", "x0", "y0", "x1", "y1"}
        args = dict(action.args)
        ox = self.region[0] if self.region else 0
        oy = self.region[1] if self.region else 1
        max_w = (self.region[2] if self.region else 0) or None
        max_h = (self.region[3] if self.region else 0) or None
        for k in coord_keys & args.keys():
            try:
                v = int(round(float(args[k]) * factor)) + (ox if k in ("x", "x0", "x1") else oy)
            except (TypeError, ValueError):
                continue
            # clamp: nunca clicar fuera del area de juego
            if max_w and k in ("x", "x0", "x1"):
                v = max(0, min(v, ox + max_w - 1))
            if max_h and k in ("y", "y0", "y1"):
                v = max(0, min(v, oy + max_h - 1))
            args[k] = v
        return Action(action.kind, args)

    def _publish_status(self, turn: int, task: str, state: str, paused: bool = False) -> None:
        try:
            with open(f"{HUD_DIR}/status.json", "w") as f:
                json.dump({"turn": turn, "max_turns": self.max_turns, "state": state,
                           "task": task[:160], "paused": paused,
                           "ts": int(time.time())}, f)  # heartbeat para la UI
        except Exception:
            pass

    POINTER_ACTIONS = {"click", "double_click", "drag", "scroll", "move_cursor", "type", "key"}

    def _execute(self, action: Action) -> tuple[str, bool]:
        h = self.hands
        a = action.args
        try:
            # guard: no clicar a ciego si la app objetivo no esta delante
            if self.target_app and action.kind in self.POINTER_ACTIONS:
                if not h.ensure_front(self.target_app):
                    return (f"la app '{self.target_app}' no esta visible; se intento traer "
                            "al frente: repite la accion en el proximo turno"), False
            if action.kind == "save_knowledge":
                if self.memory is None:
                    return "sin memoria para guardar conocimiento", False
                self.memory.save_app_knowledge(str(a.get("name", "app")), str(a.get("text", "")))
                return f"conocimiento guardado: {a.get('name', 'app')}", True
            if action.kind == "click":
                r = h.click(a["x"], a["y"], a.get("button", "left"))
            elif action.kind == "double_click":
                r = h.double_click(a["x"], a["y"])
            elif action.kind == "move_cursor":
                r = h.move_cursor(a["x"], a["y"])
            elif action.kind == "scroll":
                r = h.scroll(dy=a.get("dy", 0), dx=a.get("dx", 0), x=a.get("x"), y=a.get("y"))
            elif action.kind == "drag":
                r = h.drag(a["x0"], a["y0"], a["x1"], a["y1"])
            elif action.kind == "type":
                r = h.type_text(a["text"])
            elif action.kind == "key":
                r = h.press(a["key"])
            elif action.kind == "open":
                r = h.open_app(a["command"])
            elif action.kind == "web_search":
                from dextera.brain.web import search_summary
                return search_summary(a["query"]), True
            elif action.kind == "web_read":
                from dextera.brain.web import read as web_read
                return web_read(a["url"])[:2500], True
            elif action.kind == "window_focus":
                r = h.window_focus(title=a.get("title"), klass=a.get("class"))
            elif action.kind == "window_close":
                r = h.window_close(title=a.get("title"), klass=a.get("class"),
                                   force=bool(a.get("force", False)))
            elif action.kind == "window_move":
                r = h.window_move(a["x"], a["y"], title=a.get("title"), klass=a.get("class"))
            elif action.kind == "window_resize":
                r = h.window_resize(a["w"], a["h"], title=a.get("title"), klass=a.get("class"))
            elif action.kind == "window_float":
                r = h.window_float(bool(a.get("on", True)), title=a.get("title"), klass=a.get("class"))
            elif action.kind == "window_center":
                r = h.window_center(title=a.get("title"), klass=a.get("class"))
            elif action.kind == "workspace":
                r = h.workspace(a["name"])
            elif action.kind == "list_windows":
                wins = h.list_windows()
                r_summary = json.dumps([{"title": w["title"][:40], "class": w["class"],
                                         "at": w["at"], "size": w["size"]} for w in wins[:16]],
                                       ensure_ascii=False)
                return f"ventanas: {r_summary}", True
            elif action.kind == "screenshot":
                return "nueva captura en el proximo turno", True
            elif action.kind in ("done", "answer"):
                return str(a.get("summary") or a.get("text", "")), True
            else:
                return f"accion no implementada: {action.kind}", False
            return (f"{r.detail}" if r.ok else f"FALLO: {r.detail}"), r.ok
        except Exception as e:
            return f"excepcion ejecutando {action.kind}: {e}", False
