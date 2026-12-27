"""Fabrica de proveedores a partir de la configuracion."""
from __future__ import annotations

from dextera.brain.providers.agent_cli import AgentCliProvider
from dextera.brain.providers.base import Provider
from dextera.brain.providers.vision import AnthropicProvider, GeminiProvider, OllamaProvider
from dextera.brain.providers.openai_compatible import OpenAICompatibleProvider
from dextera.config import Config, ProviderConfig


def make_provider(cfg: Config) -> Provider:
    p: ProviderConfig = cfg.provider
    kind = p.kind.lower()
    if kind in ("openai-compatible", "openai", "openrouter", "zai", "glm", "lm-studio", "vllm"):
        if not (p.model and p.base_url):
            raise ValueError("openai-compatible requiere provider.model y provider.base_url en config.toml")
        return OpenAICompatibleProvider(model=p.model, base_url=p.base_url,
                                        api_key=cfg.api_key(), timeout_s=p.timeout_s)
    if kind == "anthropic":
        return AnthropicProvider(model=p.model or "claude-sonnet-4-5", api_key=cfg.api_key())
    if kind == "gemini":
        return GeminiProvider(model=p.model or "gemini-2.5-flash", api_key=cfg.api_key())
    if kind == "ollama":
        return OllamaProvider(model=p.model or "qwen2.5vl:7b", base_url=p.base_url or "http://127.0.0.1:11434/v1")
    if kind == "agent_cli":
        if not p.command:
            raise ValueError("agent_cli requiere provider.command con {prompt} y/o {screenshot}")
        return AgentCliProvider(command=p.command, timeout_s=p.timeout_s)
    raise ValueError(f"proveedor desconocido: {p.kind} "
                     "(openai-compatible | anthropic | gemini | ollama | agent_cli)")
