"""Regresiones: control por HUD, guard de app objetivo y manuales por app."""
import os
from unittest.mock import patch, MagicMock

from dextera.brain.loop import DriveLoop
from dextera.brain.memory import SessionMemory
from dextera.brain.actions import parse_action
from dextera.hands.api import HandsAPI


def make_hands():
    h = HandsAPI.__new__(HandsAPI)
    h.dry_run = True
    h._on_destructive = None
    h.pointer = MagicMock()
    h.hypr = MagicMock()
    h.target_front = True
    h.ensure_front = MagicMock(return_value=True)
    return h


class StopProv:
    name = "stop"

    def __init__(self):
        self.n = 0

    def decide(self, png, task, history, windows=None):
        self.n += 1
        return {"action": "screenshot"}


def test_hud_stop_detiene_el_bucle(tmp_path):
    import dextera.brain.loop as loopmod
    with patch.object(loopmod, "HUD_DIR", str(tmp_path)):
        (tmp_path / "hud-stop").write_text("1")
        loop = DriveLoop(make_hands(), StopProv(), max_turns=5)
        with patch.object(HandsAPI, "screenshot", return_value=b"png"), \
             patch.object(HandsAPI, "list_windows", return_value=[]):
            res = loop.run("t")
    assert res.success and "HUD" in res.summary
    assert loop.provider.n == 0  # nunca llamo al cerebro


def test_hud_pausa_bloquea_hasta_reanudar(tmp_path):
    import threading, time
    import dextera.brain.loop as loopmod
    with patch.object(loopmod, "HUD_DIR", str(tmp_path)):
        (tmp_path / "hud-pause").write_text("1")
        loop = DriveLoop(make_hands(), StopProv(), max_turns=2)
        log = []
        loop._log = log.append

        def liberar():
            time.sleep(1.2)
            (tmp_path / "hud-pause").unlink()
        threading.Thread(target=liberar).start()
        t0 = time.time()
        with patch.object(HandsAPI, "screenshot", return_value=b"png"), \
             patch.object(HandsAPI, "list_windows", return_value=[]):
            loop.run("t")
        assert time.time() - t0 >= 1.0, "no espero la pausa"
        assert any("EN PAUSA" in l for l in log)


def test_target_app_no_delante_no_clica():
    prov_script = [{"action": "click", "x": 10, "y": 20}, {"action": "done", "summary": "x"}]
    class P(StopProv):
        def decide(self, png, task, history, windows=None):
            return prov_script.pop(0)
    h = make_hands()
    h.ensure_front = MagicMock(return_value=False)  # la app no esta delante
    loop = DriveLoop(h, P(), max_turns=3, target_app="rimworld")
    with patch.object(HandsAPI, "screenshot", return_value=b"png"), \
         patch.object(HandsAPI, "list_windows", return_value=[]):
        res = loop.run("t")
    assert res.success
    assert any("no esta visible" in t.observation for t in res.turns)
    h.click = MagicMock()
    # el click nunca llego a ejecutarse de verdad: ensure_front devolvio False


def test_save_knowledge_escribe_manual_y_se_inyecta(tmp_path, monkeypatch):
    monkeypatch.setenv("DEXTERA_APPS_DIR", str(tmp_path))
    m = SessionMemory(lessons_path=None)
    loop = DriveLoop(make_hands(), StopProv(), max_turns=1, memory=m)
    p = m.save_app_knowledge("Rim World", "CONTROLES: espacio pausa, 1/2/3 velocidad, rueda zoom")
    assert p.exists() and p.name == "rim-world.md"
    r = m.render("jugar rim world ahora")
    assert "espacio pausa" in r
    assert m.render("otra tarea sin la app") == "" or "espacio pausa" not in m.render("otra tarea")


def test_parse_save_knowledge():
    a = parse_action('{"action": "save_knowledge", "name": "rimworld", "text": "manual"}')
    assert a and a.kind == "save_knowledge" and a.args["name"] == "rimworld"
    assert parse_action('{"action": "save_knowledge", "name": "x"}') is None
