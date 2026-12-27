"""Cargador de configuración TOML de Deft.

Config por defecto en ~/.config/dextera/config.toml, sobreecribible con
$MANOS_CONFIG. Las claves de API se leen del entorno para no escribirlas
nunca en disco:

    MANOS_API_KEY   (o OPENAI_API_KEY / ANTHROPIC_API_KEY / GEMINI_API_KEY /
                     Z_AI_API_KEY, segun proveedor)
"""
from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_CONFIG_PATH = Path(os.environ.get("MANOS_CONFIG", "~/.config/dextera/config.toml")).expanduser()


@dataclass
class ProviderConfig:
    """Proveedor del cerebro.

    kind: openai-compatible | anthropic | gemini | ollama | agent_cli
    Para openai-compatible sirve CUALQUIER endpoint con /chat/completions:
    z.ai (GLM), OpenRouter, OpenAI, vLLM, LM Studio, Together, etc.
    """
    kind: str = "openai-compatible"
    model: str = ""
    base_url: str = ""
    api_key_env: str = "MANOS_API_KEY"
    # agent_cli:
    command: str = ""          # plantilla con {prompt} y {screenshot}
    timeout_s: float = 120.0


@dataclass
class Config:
    provider: ProviderConfig = field(default_factory=ProviderConfig)
    max_turns: int = 12
    guide_display: str = ""          # monitor donde abrir la guia anotada (vacio = principal)
    dry_run: bool = False            # solo planifica, no ejecuta Deft
    confirm_destructive: bool = True  # pedir confirmacion para acciones destructivas

    @staticmethod
    def load(path: Path | None = None) -> "Config":
        path = path or DEFAULT_CONFIG_PATH
        cfg = Config()
        if not path.exists():
            return cfg
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
        prov = raw.get("provider", {})
        cfg.provider = ProviderConfig(
            kind=prov.get("kind", cfg.provider.kind),
            model=prov.get("model", ""),
            base_url=prov.get("base_url", ""),
            api_key_env=prov.get("api_key_env", "MANOS_API_KEY"),
            command=prov.get("command", ""),
            timeout_s=float(prov.get("timeout_s", 120.0)),
        )
        cfg.max_turns = int(raw.get("general", {}).get("max_turns", cfg.max_turns))
        cfg.guide_display = raw.get("general", {}).get("guide_display", "")
        cfg.dry_run = bool(raw.get("general", {}).get("dry_run", False))
        cfg.confirm_destructive = bool(raw.get("general", {}).get("confirm_destructive", True))
        return cfg

    def api_key(self) -> str:
        """Resuelve la clave de API por la variable configurada y aliases comunes."""
        candidates = [self.provider.api_key_env]
        kind = self.provider.kind.lower()
        if kind in ("zai", "glm", "openai", "openrouter", "vllm", "lm-studio"):
            kind = "openai-compatible"  # mismos aliases que make_provider (LOG-05)
        aliases = {
            "openai-compatible": ["MANOS_API_KEY", "OPENAI_API_KEY", "Z_AI_API_KEY", "OPENROUTER_API_KEY"],
            "anthropic": ["ANTHROPIC_API_KEY", "MANOS_API_KEY"],
            "gemini": ["GEMINI_API_KEY", "GOOGLE_API_KEY", "MANOS_API_KEY"],
            "ollama": [],
            "agent_cli": [],
        }
        candidates += [e for e in aliases.get(kind, []) if e not in candidates]
        for env in candidates:
            val = os.environ.get(env, "").strip()
            if val:
                return val
        return ""
