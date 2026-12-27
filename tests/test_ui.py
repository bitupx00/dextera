"""Tests del dashboard (servidor de la UI)."""
import json
import threading
import time
import urllib.request
from pathlib import Path

import pytest

import dextera.ui as ui


@pytest.fixture
def server(tmp_path, monkeypatch):
    monkeypatch.setattr(ui, "HUD_DIR", tmp_path / "hud")
    monkeypatch.setattr(ui, "LESSONS", tmp_path / "lessons.json")
    (tmp_path / "hud").mkdir()
    srv = ui.serve(port=0)
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    yield base
    srv.shutdown()


def get(base, path):
    with urllib.request.urlopen(base + path, timeout=5) as r:
        return r.status, json.loads(r.read())


def post(base, path, body=None):
    data = json.dumps(body or {}).encode()
    req = urllib.request.Request(base + path, data=data, method="POST",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.loads(r.read())


def test_index_html(server):
    with urllib.request.urlopen(server + "/", timeout=5) as r:
        html = r.read().decode()
    assert "DEXTERA" in html and "api/status" in html


def test_status_sin_agente(server):
    _, st = get(server, "/api/status")
    assert st["state"] == "idle" and st["label"] == "sin agente"


def test_status_lee_archivos_del_agente(server, tmp_path):
    (tmp_path / "hud" / "status.json").write_text(json.dumps(
        {"turn": 7, "max_turns": 100, "state": "running", "task": "jugar",
         "ts": int(time.time())}))
    (tmp_path / "hud" / "notes.json").write_text(json.dumps(["nota 1"]))
    (tmp_path / "lessons.json").write_text(json.dumps(["leccion 1"]))
    _, st = get(server, "/api/status")
    assert st["turn"] == 7 and st["label"] == "ejecutando" and st["cls"] == "running"
    assert st["lessons"] == ["leccion 1"] and st["notes"] == ["nota 1"]


def test_pausa_alterna_y_se_refleja(server, tmp_path):
    r = post(server, "/api/pause")
    assert r["paused"] is True and (tmp_path / "hud" / "hud-pause").exists()
    _, st = get(server, "/api/status")
    assert st["paused_flag"] is True
    r = post(server, "/api/pause")
    assert r["paused"] is False and not (tmp_path / "hud" / "hud-pause").exists()


def test_stop_escribe_archivo(server, tmp_path):
    post(server, "/api/stop")
    assert (tmp_path / "hud" / "hud-stop").exists()
    _, st = get(server, "/api/status")
    assert st["state"] == "stopped"


def test_instruct_escribe_leccion_prioritaria(server, tmp_path):
    (tmp_path / "lessons.json").write_text(json.dumps(["otra leccion"]))
    post(server, "/api/instruct", {"text": "deja correr el juego en x3"})
    lecciones = json.loads((tmp_path / "lessons.json").read_text())
    assert lecciones[0].startswith("INSTRUCCION DEL USUARIO") and "x3" in lecciones[0]
    assert "otra leccion" in lecciones


def test_events_feed(server, tmp_path):
    p = tmp_path / "hud" / "events.jsonl"
    p.write_text("\n".join(json.dumps({"turn": i, "kind": "click", "ts": 1700000000 + i,
                                       "args": {"x": i}, "ok": True, "observation": f"ok {i}"})
                           for i in range(12)))
    _, ev = get(server, "/api/events?limit=5")
    assert len(ev) == 5 and ev[-1]["turn"] == 11 and "args_json" in ev[0]
