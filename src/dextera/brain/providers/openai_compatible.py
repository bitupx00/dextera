"""Proveedor OpenAI-compatible: sirve CUALQUIER endpoint /chat/completions con vision.

Ejemplos de base_url:
  z.ai:       https://api.z.ai/api/paas/v4        (modelos GLM-4.6V etc.)
  OpenRouter: https://openrouter.ai/api/v1
  OpenAI:     https://api.openai.com/v1
  LM Studio:  http://127.0.0.1:1234/v1
  vLLM:       http://127.0.0.1:8000/v1
  Ollama:     http://127.0.0.1:11434/v1
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

from dextera.brain.actions import extract_json
from dextera.brain.providers.base import SYSTEM_PROMPT_ES, Provider


class OpenAICompatibleProvider(Provider):
    name = "openai-compatible"

    def __init__(self, model: str, base_url: str, api_key: str = "",
                 timeout_s: float = 120.0, system_prompt: str = SYSTEM_PROMPT_ES) -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout_s = timeout_s
        self.system_prompt = system_prompt

    def _chat(self, messages: list[dict[str, Any]]) -> str:
        body = json.dumps({"model": self.model, "messages": messages, "temperature": 0.1}).encode()
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions", data=body, method="POST",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
                data = json.loads(resp.read())
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="ignore")[:400]
            raise RuntimeError(f"HTTP {e.code} del proveedor: {detail}") from e
        except urllib.error.URLError as e:
            raise RuntimeError(f"no pude alcanzar {self.base_url}: {e}") from e
        try:
            return data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError) as e:
            raise RuntimeError(f"respuesta malformada del proveedor: {str(data)[:300]}") from e

    image_size: tuple[int, int] | None = None

    @staticmethod
    def mime(png: bytes) -> str:
        return "image/jpeg" if png[:2] == b"\xff\xd8" else "image/png"

    def decide(self, screenshot_png: bytes, task: str, history: list[dict],
               windows: list[dict] | None = None) -> dict:
        user_content: list[dict] = [
            {"type": "image_url", "image_url": {"url": f"data:{self.mime(screenshot_png)};base64,{self.b64(screenshot_png)}"}},
            {"type": "text", "text": self._build_user_text(task, history, windows, self.image_size)},
        ]
        messages: list[dict[str, Any]] = [{"role": "system", "content": self.system_prompt}]
        # historial breve de acciones previas para no repetir
        for h in history[-4:]:
            messages.append({"role": "assistant", "content": json.dumps(h["action"], ensure_ascii=False)})
            if h.get("observation"):
                messages.append({"role": "user", "content": f"resultado: {h['observation']}"})
        messages.append({"role": "user", "content": user_content})
        raw = self._chat(messages)
        parsed = extract_json(raw)
        if not isinstance(parsed, dict):
            raise RuntimeError(f"el modelo no devolvio JSON de accion: {raw[:300]!r}")
        return parsed

    @staticmethod
    def _build_user_text(task: str, history: list[dict], windows: list[dict] | None,
                         image_size: tuple[int, int] | None = None) -> str:
        parts = [f"TAREA: {task}"]
        if image_size:
            parts.append(f"Imagen {image_size[0]}x{image_size[1]} con REJILLA de coordenadas: "
                         "lee x,y de las etiquetas de la rejilla y entregalas TAL CUAL "
                         "(son coordenadas reales de pantalla; nunca las transformes ni escales).")
        if history:
            last = history[-1]
            parts.append(f"ultima accion ejecutada: {json.dumps(last.get('action'), ensure_ascii=False)} -> {last.get('observation', '')}")
        if windows:
            short = [{"title": w["title"][:40], "class": w["class"], "at": w["at"],
                      "size": w["size"], "workspace": w["workspace"]} for w in windows[:14]]
            parts.append("VENTANAS ABIERTAS: " + json.dumps(short, ensure_ascii=False))
        parts.append("Captura actual arriba. Responde SOLO con el JSON de tu proxima accion.")
        return "\n".join(parts)
