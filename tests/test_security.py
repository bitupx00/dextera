"""Regresiones de la auditoria de seguridad (SEC-01..04)."""
from unittest.mock import patch, MagicMock
import os, stat, tempfile

from dextera.hands.api import HandsAPI
from dextera.brain.loop import DriveLoop
from dextera.brain.providers.base import Provider


def make_hands(dry=False, confirm=True):
    h = HandsAPI.__new__(HandsAPI)
    h.dry_run = dry
    h._on_destructive = (lambda w: confirm) if confirm is not None else None
    h.pointer = MagicMock()
    h.hypr = MagicMock()
    return h


# SEC-02: dry-run NO debe tocar el escritorio en ningun mutador
def test_dry_run_suprime_clicks_y_ventanas():
    h = make_hands(dry=True)
    h.click(10, 20)
    h.double_click(10, 20)
    h.move_cursor(1, 2)
    h.scroll(dy=-3)
    h.drag(0, 0, 5, 5)
    h.pointer.click.assert_not_called()
    h.pointer.move.assert_not_called()
    h.pointer.scroll.assert_not_called()
    h.pointer.drag.assert_not_called()


def test_dry_run_suprime_operaciones_de_ventana():
    h = make_hands(dry=True)
    h.hypr.find_client.return_value = MagicMock(address="0x1", at=[0, 0],
                                                klass="x", title="t", pid=1)
    h.window_close(title="x")
    h.window_move(1, 2, title="x")
    h.window_resize(3, 4, title="x")
    h.workspace("2")
    h.hypr.dispatch.assert_not_called()
    h.hypr.close_window.assert_not_called()


# SEC-01: 'open' debe pasar por el gate destructivo
def test_open_app_pide_confirmacion():
    llamadas = []
    h = make_hands(confirm=None)
    h._on_destructive = lambda w: llamadas.append(w) or False  # usuario dice NO
    r = h.open_app("rm -rf /tmp/x")
    assert llamadas, "open_app no consulto el gate destructivo"
    assert "rm -rf" in llamadas[0]
    h.hypr.exec_cmd.assert_not_called()
    assert not r.ok


def test_open_app_ejecuta_si_se_confirma():
    h = make_hands(confirm=None)
    h._on_destructive = lambda w: True
    r = h.open_app("kate")
    h.hypr.exec_cmd.assert_called_once_with("kate")
    assert r.ok


# SEC-03: las capturas van a un directorio privado y se limpian al terminar
def test_capturas_en_dir_privado_y_limpieza():
    class FakeProv(Provider):
        name = "fake"

        def __init__(self):
            self.dirs = []
            self.paths = []

        def decide(self, png, task, history, windows=None):
            # el directorio de capturas es privado (0700) mientras corre
            import glob
            base = tempfile.gettempdir()
            for d in glob.glob(os.path.join(base, "dextera-shots-*")):
                self.dirs.append(oct(stat.S_IMODE(os.stat(d).st_mode)))
                self.paths.append(d)
            return {"action": "done", "summary": "ok"}

    prov = FakeProv()
    loop = DriveLoop(hands=make_hands(), provider=prov, max_turns=3)
    import glob
    base = tempfile.gettempdir()
    antes = set(glob.glob(os.path.join(base, "dextera-shots-*")))
    with patch.object(HandsAPI, "screenshot", return_value=b"png"), \
         patch.object(HandsAPI, "list_windows", return_value=[]):
        loop.run("t")
    assert prov.dirs and all(m == "0o700" for m in prov.dirs), prov.dirs
    # limpieza: el directorio de ESTA sesion (el nuevo) ya no existe;
    # los de otras sesiones vivas que compartan el tmpdir no son nuestros
    nuestros = [p for p in prov.paths if p not in antes]
    assert nuestros, "no se identifico el dir de esta sesion"
    assert not any(os.path.exists(p) for p in nuestros), nuestros


# SEC-04: la key de Gemini va en header, no en la URL
def test_gemini_key_en_header():
    from dextera.brain.providers.vision import GeminiProvider
    capturado = {}

    def fake_urlopen(req, timeout=None):
        capturado["url"] = req.full_url
        capturado["headers"] = dict(req.header_items())
        resp = MagicMock()
        resp.read.return_value = b'{"candidates":[{"content":{"parts":[{"text":"x"}]}}]}'
        return resp

    p = GeminiProvider(api_key="SECRETO", model="gemini-2.5-flash")
    with patch("urllib.request.urlopen", fake_urlopen):
        try:
            p.decide(b"png", "q", [], None)
        except Exception:
            pass
    assert "SECRETO" not in capturado["url"]
    headers = {k.lower(): v for k, v in capturado["headers"].items()}
    assert headers.get("x-goog-api-key") == "SECRETO"
