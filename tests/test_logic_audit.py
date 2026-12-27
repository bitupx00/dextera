"""Regresiones de la auditoria de logica/dominio (LOG-01..10)."""
import pytest

from dextera.brain.actions import extract_json, parse_action
from dextera.config import Config, ProviderConfig
from dextera.hands.api import HandsAPI
from unittest.mock import patch, MagicMock


# LOG-01: '}' dentro de un string JSON no debe romper el parser
def test_extract_json_llave_dentro_de_string():
    obj = extract_json('{"action": "type", "text": "escribe } y listo"}')
    assert obj == {"action": "type", "text": "escribe } y listo"}
    a = parse_action('{"action": "type", "text": "pon un } aqui"}')
    assert a is not None and a.args["text"] == "pon un } aqui"


# LOG-02: bool("false") no puede ser True
def test_force_false_no_es_kill():
    a = parse_action('{"action": "window_close", "title": "t", "force": "false"}')
    assert a is not None and a.args["force"] is False
    a2 = parse_action('{"action": "window_float", "on": "false", "title": "t"}')
    assert a2.args["on"] is False
    a3 = parse_action('{"action": "window_close", "title": "t", "force": "true"}')
    assert a3.args["force"] is True


# LOG-03: sin selector no se toca ninguna ventana
def test_window_close_sin_selector_falla():
    h = HandsAPI.__new__(HandsAPI)
    h.dry_run = False
    h._on_destructive = None
    h.pointer = MagicMock()
    h.hypr = MagicMock()
    r = h.window_close()
    assert not r.ok and "selector" in r.detail.lower()
    h.hypr.close_window.assert_not_called()
    r2 = h.window_focus()
    assert not r2.ok


def test_find_client_sin_filtros_devuelve_none():
    from dextera.hands.hyprland import Hyprland
    hh = Hyprland()
    with patch.object(Hyprland, "json", return_value=[]):
        pass
    assert hh.find_client() is None


# LOG-05: api_key con kind alias (zai/glm) resuelve Z_AI_API_KEY
def test_api_key_kind_alias(monkeypatch):
    monkeypatch.setenv("Z_AI_API_KEY", "claude-zai")
    monkeypatch.delenv("MANOS_API_KEY", raising=False)
    cfg = Config()
    cfg.provider = ProviderConfig(kind="glm", api_key_env="MANOS_API_KEY")
    assert cfg.api_key() == "claude-zai"


# LOG-06: EXAMPLE_TOML es TOML valido
def test_example_toml_valido():
    import tomllib
    from dextera.cli import EXAMPLE_TOML
    tomllib.loads(EXAMPLE_TOML)  # no debe lanzar


# LOG-07: el literal {screenshot} en el prompt no se sustituye
def test_placeholder_no_reescanea(tmp_path):
    from dextera.brain.providers.agent_cli import AgentCliProvider
    script = tmp_path / "a.sh"
    script.write_text("#!/bin/sh\nprintf '%s\\n' '{\"action\": \"done\", \"summary\": \"x\"}'\n")
    script.chmod(0o755)
    p = AgentCliProvider(command=f"{script} {{prompt}} {{screenshot}}")
    res = p.decide(b"png", "tarea que menciona {screenshot} literal", [])
    assert res.get("action") == "done"


# LOG-08: screenshot_dir eliminado del config (opciones muertas fuera)
def test_config_sin_opciones_muertas():
    assert not hasattr(Config(), "screenshot_dir")


# LOG-09: Infinity no crashea el parser
def test_infinity_devuelve_none():
    assert parse_action('{"action": "click", "x": Infinity, "y": 5}') is None


# LOG-10: pointer.move no resta el origen del layout (mapeo absoluto del compositor)
def test_prepare_shot_rejilla_sin_conversion():
    from dextera.brain.loop import DriveLoop
    from PIL import Image
    import io
    img = Image.new("RGB", (1920, 1080), (20, 20, 20))
    buf = io.BytesIO(); img.save(buf, "PNG")
    png, factor, size = DriveLoop._prepare_shot(buf.getvalue())
    assert factor == 1.0 and size == (1920, 1080)
    out = Image.open(io.BytesIO(png))
    assert out.size == (1920, 1080) and out.format == "JPEG"
    # la rejilla pinta una linea cian en x=120 (verde/azul muy por encima del rojo)
    px = out.getpixel((120, 500))
    assert px[1] > px[0] + 25 and px[2] > px[0] + 25, px


def test_pointer_move_no_resta_origen():
    from dextera.hands.pointer import VirtualPointer
    vp = VirtualPointer.__new__(VirtualPointer)
    vp._pointer = MagicMock()
    vp._display = MagicMock()
    vp._hypr = MagicMock()
    vp._hypr.layout_bounds.return_value = (-1920, 0, 3840, 1080)
    vp.move(100, 200)
    args = vp._pointer.motion_absolute.call_args[0]
    # x,y enviados tal cual (sin sumar/restar el origen); extents = bbox completo
    assert args[1] == 100 and args[2] == 200
    assert args[3] == 3840 and args[4] == 1080
