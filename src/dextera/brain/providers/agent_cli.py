"""Adaptador de AGENTES CLI: cualquier agente externo puede ser el cerebro.

El comando se configura como plantilla con placeholders:
  {prompt}      -> el pedido + contexto (tarea, ventanas, historial)
  {screenshot}  -> ruta de un PNG temporal con la captura actual

Ejemplos:
  hermes:   command = "hermes -p {prompt}"
  openclaw: command = "openclaw agent --message {prompt}"
  claude:   command = "claude -p {prompt}"
  codex:    command = "codex exec {prompt}"
  script propio: command = "/home/yo/mi-agente.sh {prompt} {screenshot}"

El agente DEBE responder en stdout con un objeto JSON de accion
(ver dextera/brain/actions.py). Si el agente responde con texto normal,
se intentara extraer el primer JSON del texto.
"""
from __future__ import annotations

import json
import os
import shlex
import subprocess
import tempfile

from dextera.brain.actions import extract_json
from dextera.brain.providers.base import SYSTEM_PROMPT_ES, Provider


class AgentCliProvider(Provider):
    name = "agent_cli"

    def __init__(self, command: str, timeout_s: float = 120.0,
                 system_prompt: str = SYSTEM_PROMPT_ES) -> None:
        if "{prompt}" not in command and "{screenshot}" not in command:
            raise ValueError("la plantilla del agente debe tener {prompt} y/o {screenshot}")
        self.command = command
        self.timeout_s = timeout_s
        self.system_prompt = system_prompt

    def decide(self, screenshot_png: bytes, task: str, history: list[dict],
               windows: list[dict] | None = None) -> dict:
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            f.write(screenshot_png)
            shot_path = f.name
        try:
            prompt = self._build_prompt(task, history, windows, shot_path)
            cmd = self.command.replace(
                "{screenshot}", shlex.quote(shot_path)
            ).replace("{prompt}", shlex.quote(prompt))  # LOG-07: screenshot primero
            r = subprocess.run(cmd, shell=True, capture_output=True, text=True,
                               timeout=self.timeout_s)
            if r.returncode != 0 and not r.stdout.strip():
                raise RuntimeError(f"agente fallo (rc={r.returncode}): {r.stderr[:300]}")
            out = r.stdout.strip()
            parsed = extract_json(out)
            if not isinstance(parsed, dict):
                raise RuntimeError(f"el agente no devolvio JSON de accion: {out[:300]!r}")
            return parsed
        finally:
            try:
                os.unlink(shot_path)
            except OSError:
                pass

    def _build_prompt(self, task: str, history: list[dict], windows: list[dict] | None,
                      shot_path: str) -> str:
        parts = [
            "Eres el cerebro de un agente que controla un escritorio Hyprland (Wayland).",
            "Responde SOLO con UN objeto JSON con UNA accion de este esquema:",
            '{"action":"click","x":int,"y":int} | {"action":"type","text":"..."} | '
            '{"action":"key","key":"ctrl+s"} | {"action":"open","command":"..."} | '
            '{"action":"window_focus","title":"..."} | {"action":"window_close","title":"..."} | '
            '{"action":"window_move","x":int,"y":int,"title":"..."} | '
            '{"action":"window_resize","w":int,"h":int,"title":"..."} | '
            '{"action":"workspace","name":"2"} | {"action":"list_windows"} | '
            '{"action":"done","summary":"..."} | {"action":"answer","text":"..."}',
            "Coordenadas GLOBALES en pixels. Una accion por respuesta.",
            "",
            f"TAREA: {task}",
        ]
        if os.path.exists(shot_path):
            parts.append(f"Captura de pantalla actual guardada en: {shot_path} "
                         "(visionala si puedes)")
        if history:
            last = history[-1]
            parts.append(f"ultima accion: {json.dumps(last.get('action'), ensure_ascii=False)} "
                         f"-> {last.get('observation', '')}")
        if windows:
            short = [{"title": w["title"][:40], "class": w["class"], "at": w["at"],
                      "size": w["size"]} for w in windows[:14]]
            parts.append("VENTANAS ABIERTAS: " + json.dumps(short, ensure_ascii=False))
        parts.append("Tu proxima accion (SOLO el JSON):")
        return "\n".join(parts)
