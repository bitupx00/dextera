"""Aislamiento: cada test usa su propio HUD_DIR para no leer/escribir /tmp/dextera."""
import pytest

import dextera.brain.loop as loopmod


@pytest.fixture(autouse=True)
def hud_dir_aislado(tmp_path, monkeypatch):
    monkeypatch.setattr(loopmod, "HUD_DIR", str(tmp_path / "hud"))
    yield
