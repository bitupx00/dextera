"""Pruebas del IPC de Hyprland con salida simulada."""
import json
from unittest.mock import patch

import pytest

from dextera.hands.hyprland import Client, Hyprland, HyprlandError

CLIENTS = [
    {
        "address": "0xabc", "pid": 100, "class": "Alacritty", "title": "terminal uno",
        "at": [10, 20], "size": [800, 600], "workspace": {"id": 1, "name": "1"},
        "monitor": 0, "floating": False, "pinned": False, "fullscreen": 0, "mapped": True,
    },
    {
        "address": "0xdef", "pid": 200, "class": "firefox", "title": "Pagina - Firefox",
        "at": [1920, 48], "size": [1888, 1020], "workspace": {"id": 2, "name": "2"},
        "monitor": 1, "floating": True, "pinned": False, "fullscreen": 0, "mapped": True,
    },
    {
        "address": "0x111", "pid": 300, "class": "xterm", "title": "oculta",
        "at": [0, 0], "size": [100, 100], "workspace": {"id": -1, "name": "special"},
        "monitor": 0, "floating": True, "pinned": False, "fullscreen": 0, "mapped": False,
    },
]

MONITORS = [
    {"name": "DP-1", "x": 0, "y": 0, "width": 1920, "height": 1080,
     "activeWorkspace": {"name": "1"}},
    {"name": "DP-2", "x": 1920, "y": 0, "width": 1920, "height": 1080,
     "activeWorkspace": {"name": "2"}},
]


def make_hypr(lua=True):
    h = Hyprland()
    h._api_version = (0, 57) if lua else (0, 56)
    return h


def test_clients_parse():
    h = make_hypr()
    with patch.object(Hyprland, "json", return_value=CLIENTS):
        cs = h.clients()
    assert len(cs) == 2  # la mapeada False se descarta
    assert cs[0].klass == "Alacritty"
    assert cs[0].center == (410, 320)
    assert cs[1].floating


def test_find_client_por_titulo_insensible():
    h = make_hypr()
    with patch.object(Hyprland, "json", return_value=CLIENTS):
        win = h.find_client(title="TERMINAL")
    assert win is not None and win.pid == 100


def test_layout_bounds_multi_monitor():
    h = make_hypr()
    with patch.object(Hyprland, "json", return_value=MONITORS):
        ox, oy, w, hgt = h.layout_bounds()
    assert (ox, oy, w, hgt) == (0, 0, 3840, 1080)


def test_lua_call_encoding():
    cmd = Hyprland._lua_call(["window", "close"], {"window": 'address:0x"x', "force": True})
    assert cmd == 'hl.dsp.window.close({window="address:0x\\"x", force=true})'


def test_dispatch_lua_hypr57():
    h = make_hypr(lua=True)
    with patch.object(Hyprland, "_run", return_value="ok") as run:
        h.dispatch("window.close", {"window": "title:x"})
    cmd = run.call_args[0][1]
    assert cmd == 'hl.dsp.window.close({window="title:x"})'


def test_dispatch_clasico_hypr56():
    h = make_hypr(lua=False)
    with patch.object(Hyprland, "_run", return_value="ok") as run:
        h.dispatch("window.close", {"window": "title:x"})
    assert run.call_args[0][1] == "closewindow title:x"


def test_dispatch_clasico_move():
    h = make_hypr(lua=False)
    with patch.object(Hyprland, "_run", return_value="ok") as run:
        h.dispatch("window.move", {"window": "title:x", "x": 100, "y": 200})
    assert run.call_args[0][1] == "movewindowpixel exact 100,200,title:x"


def test_dispatch_error_lanza():
    h = make_hypr()
    with patch.object(Hyprland, "_run", return_value="error: algo mal"):
        with pytest.raises(HyprlandError):
            h.dispatch("window.close", {"window": "title:x"})


def test_version_parse():
    h = Hyprland()
    with patch.object(Hyprland, "_run", return_value="Hyprland 0.57.2 built from branch v0.57.2 at commit 11cbc..."):
        assert h.api_version() == (0, 57)
        assert h.lua_api is True


def test_dispatch_lua_exec_cmd_string():
    h = make_hypr(lua=True)
    with patch.object(Hyprland, "_run", return_value="ok") as run:
        h.dispatch("exec_cmd", {"command": "alacritty --title x"})
    assert run.call_args[0][1] == 'hl.dsp.exec_cmd("alacritty --title x")'
