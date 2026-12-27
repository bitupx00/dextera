"""Anthropic (Claude) y Gemini como proveedores de vision."""
from __future__ import annotations

import json
import urllib.error
import urllib.request

from dextera.brain.actions import extract_json
from dextera.brain.providers.base import SYSTEM_PROMPT_ES, Provider
from dextera.brain.providers.openai_compatible import OpenAICompatibleProvider


class AnthropicProvider(Provider):
    name = "anthropic"

    def __init__(self, model: str = "claude-sonnet-4-5", api_key: str = "",
                 timeout_s: float = 120.0, system_prompt: str = SYSTEM_PROMPT_ES) -> None:
        self.model = model
        self.api_key = api_key
        self.timeout_s = timeout_s
        self.system_prompt = system_prompt

    def decide(self, screenshot_png: bytes, task: str, history: list[dict],
               windows: list[dict] | None = None) -> dict:
        body = json.dumps({
            "model": self.model,
            "max_tokens": 1024,
            "system": self.system_prompt,
            "messages": [{
                "role": "user",
                "content": [
                    {"type": "image", "source": {"type": "base64", "media_type": "image/png",
                                                 "data": self.b64(screenshot_png)}},
                    {"type": "text", "text": OpenAICompatibleProvider._build_user_text(task, history, windows)},
                ],
            }],
        }).encode()
        req = urllib.request.Request(
            "https://api.anthropic.com/v1/messages", data=body, method="POST",
            headers={"Content-Type": "application/json", "x-api-key": self.api_key,
                     "anthropic-version": "2023-06-01"},
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
                data = json.loads(resp.read())
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"HTTP {e.code} de Anthropic: {e.read().decode(errors='ignore')[:300]}") from e
        try:
            raw = data["content"][0]["text"]
        except (KeyError, IndexError) as e:
            raise RuntimeError(f"respuesta malformada: {str(data)[:300]}") from e
        parsed = extract_json(raw)
        if not isinstance(parsed, dict):
            raise RuntimeError(f"sin JSON de accion: {raw[:300]!r}")
        return parsed


class GeminiProvider(Provider):
    """Gemini via generateContent (vision). api_key de GEMINI_API_KEY."""
    name = "gemini"

    def __init__(self, model: str = "gemini-2.5-flash", api_key: str = "",
                 timeout_s: float = 120.0, system_prompt: str = SYSTEM_PROMPT_ES) -> None:
        self.model = model
        self.api_key = api_key
        self.timeout_s = timeout_s
        self.system_prompt = system_prompt

    def decide(self, screenshot_png: bytes, task: str, history: list[dict],
               windows: list[dict] | None = None) -> dict:
        url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
               f"{self.model}:generateContent")
        body = json.dumps({
            "system_instruction": {"parts": [{"text": self.system_prompt}]},
            "contents": [{
                "role": "user",
                "parts": [
                    {"inline_data": {"mime_type": "image/png", "data": self.b64(screenshot_png)}},
                    {"text": OpenAICompatibleProvider._build_user_text(task, history, windows)},
                ],
            }],
            "generationConfig": {"temperature": 0.1},
        }).encode()
        req = urllib.request.Request(
            url, data=body, method="POST",
            headers={"Content-Type": "application/json",
                     "x-goog-api-key": self.api_key})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
                data = json.loads(resp.read())
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"HTTP {e.code} de Gemini: {e.read().decode(errors='ignore')[:300]}") from e
        try:
            raw = data["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError) as e:
            raise RuntimeError(f"respuesta malformada: {str(data)[:300]}") from e
        parsed = extract_json(raw)
        if not isinstance(parsed, dict):
            raise RuntimeError(f"sin JSON de accion: {raw[:300]!r}")
        return parsed


class OllamaProvider(OpenAICompatibleProvider):
    """Modelos locales de Ollama con vision (llava, qwen2.5vl, llama3.2-vision...).
    Reutiliza el endpoint OpenAI-compatible de Ollama."""
    name = "ollama"

    def __init__(self, model: str = "qwen2.5vl:7b", base_url: str = "http://127.0.0.1:11434/v1",
                 timeout_s: float = 180.0, system_prompt: str = SYSTEM_PROMPT_ES) -> None:
        super().__init__(model=model, base_url=base_url, api_key="ollama",
                         timeout_s=timeout_s, system_prompt=system_prompt)
