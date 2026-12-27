"""Pruebas unitarias del parser de acciones."""
import pytest

from dextera.brain.actions import extract_json, parse_action, validate_draw_spec


def test_click_valido():
    a = parse_action('{"action": "click", "x": 100, "y": 250}')
    assert a is not None and a.kind == "click" and a.args["x"] == 100 and a.args["y"] == 250


def test_click_coordenadas_flotantes_se_redondean():
    a = parse_action('{"action": "click", "x": 100.6, "y": "250"}')
    assert a is not None and a.args["x"] == 101 and a.args["y"] == 250


def test_type_valido():
    a = parse_action('{"action": "type", "text": "hola mundo"}')
    assert a is not None and a.args["text"] == "hola mundo"


def test_done():
    a = parse_action('{"action": "done", "summary": "termine"}')
    assert a is not None and a.kind == "done"


def test_faltan_argumentos():
    assert parse_action('{"action": "click", "x": 100}') is None


def test_accion_desconocida():
    assert parse_action('{"action": "format_disk"}') is None


def test_no_es_dict():
    assert parse_action('hola esto no es json') is None


def test_json_en_fences_markdown():
    txt = 'Aqui tienes:\n```json\n{"action": "key", "key": "ctrl+s"}\n```\nlisto'
    a = parse_action(txt)
    assert a is not None and a.kind == "key" and a.args["key"] == "ctrl+s"


def test_json_embebido_en_texto():
    txt = 'Mi proxima accion es {"action": "scroll", "dy": -3} gracias'
    a = parse_action(txt)
    assert a is not None and a.kind == "scroll" and a.args["dy"] == -3


def test_extract_json_balanceado():
    obj = extract_json('x {"a": {"b": 1}} y')
    assert obj == {"a": {"b": 1}}


def test_draw_spec_circulo():
    spec = validate_draw_spec([{"type": "circle", "cx": 10, "cy": 20, "label": "aqui"}])
    assert spec == [{"type": "circle", "cx": 10, "cy": 20, "r": 40, "label": "aqui"}]


def test_draw_spec_ignora_basura():
    assert validate_draw_spec(["hola", {"type": "circle"}, None]) == []
