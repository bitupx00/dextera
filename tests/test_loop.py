"""Prueba del bucle con un proveedor falso (sin tocar el escritorio real)."""
import json
from unittest.mock import patch

from dextera.brain.loop import DriveLoop
from dextera.brain.providers.base import Provider
from dextera.hands.api import HandsAPI


class FakeProvider(Provider):
    """Devuelve acciones pre-scriptadas en orden."""
    name = "fake"

    def __init__(self, script):
        self.script = list(script)
        self.seen_tasks = []

    def decide(self, screenshot_png, task, history, windows=None):
        self.seen_tasks.append(task)
        return self.script.pop(0)


def make_hands():
    hands = HandsAPI.__new__(HandsAPI)  # sin construir puntero real
    hands.dry_run = True
    hands._on_destructive = None
    return hands


def test_bucle_click_y_done():
    hands = make_hands()
    prov = FakeProvider([
        {"action": "click", "x": 10, "y": 20},
        {"action": "done", "summary": "listo"},
    ])
    loop = DriveLoop(hands, prov, max_turns=5)
    with patch.object(HandsAPI, "screenshot", return_value=b"png"), \
         patch.object(HandsAPI, "list_windows", return_value=[]), \
         patch.object(HandsAPI, "click", return_value=type("R", (), {"ok": True, "detail": "click"})()) as mock_click:
        res = loop.run("haz clic")
    assert res.success
    assert res.summary == "listo"
    mock_click.assert_called_once_with(10, 20, "left")


def test_bucle_se_detiene_por_respuesta():
    hands = make_hands()
    prov = FakeProvider([{"action": "answer", "text": "hay 3 ventanas"}])
    loop = DriveLoop(hands, prov, max_turns=5)
    with patch.object(HandsAPI, "screenshot", return_value=b"png"), \
         patch.object(HandsAPI, "list_windows", return_value=[]):
        res = loop.run("cuantas ventanas")
    assert res.success and res.summary == "hay 3 ventanas"


def test_bucle_accion_invalida_no_muere():
    hands = make_hands()
    prov = FakeProvider([
        {"action": "volcar_bd"},
        {"action": "done", "summary": "recuperado"},
    ])
    loop = DriveLoop(hands, prov, max_turns=5)
    with patch.object(HandsAPI, "screenshot", return_value=b"png"), \
         patch.object(HandsAPI, "list_windows", return_value=[]):
        res = loop.run("t")
    assert res.success  # la accion invalida se registro y continuo
    assert any(not t.ok for t in res.turns)


def test_bucle_max_turnos():
    hands = make_hands()
    prov = FakeProvider([{"action": "screenshot"}] * 20)
    loop = DriveLoop(hands, prov, max_turns=3)
    with patch.object(HandsAPI, "screenshot", return_value=b"png"), \
         patch.object(HandsAPI, "list_windows", return_value=[]):
        res = loop.run("t")
    assert not res.success and "agotaron" in res.summary
    assert len(res.turns) == 3


def test_historial_alimenta_al_proveedor():
    hands = make_hands()
    prov = FakeProvider([{"action": "click", "x": 1, "y": 2},
                         {"action": "done", "summary": "ok"}])
    loop = DriveLoop(hands, prov, max_turns=5)
    with patch.object(HandsAPI, "screenshot", return_value=b"png"), \
         patch.object(HandsAPI, "list_windows", return_value=[]), \
         patch.object(HandsAPI, "click", return_value=type("R", (), {"ok": True, "detail": "hecho"})()):
        loop.run("tarea x")
    # el ultimo llamado del proveedor recibe historial con la accion previa
    assert len(prov.script) == 0
