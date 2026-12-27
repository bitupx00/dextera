"""Pruebas del doctor y configuracion."""
from dextera.config import Config, ProviderConfig


def test_config_por_defecto():
    cfg = Config()
    assert cfg.provider.kind == "openai-compatible"
    assert cfg.max_turns == 12


def test_config_desde_toml(tmp_path):
    p = tmp_path / "config.toml"
    p.write_text("""
[provider]
kind = "agent_cli"
command = "hermes -p {prompt}"
timeout_s = 60

[general]
max_turns = 3
dry_run = true
""")
    cfg = Config.load(p)
    assert cfg.provider.kind == "agent_cli"
    assert cfg.provider.command == "hermes -p {prompt}"
    assert cfg.max_turns == 3
    assert cfg.dry_run is True


def test_api_key_resuelve_aliases(monkeypatch):
    cfg = Config()
    cfg.provider = ProviderConfig(kind="openai-compatible", api_key_env="MI_CLAVE")
    monkeypatch.delenv("MI_CLAVE", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("Z_AI_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    assert cfg.api_key() == ""
    monkeypatch.setenv("Z_AI_API_KEY", "xyz")
    assert cfg.api_key() == "xyz"
