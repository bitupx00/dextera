"""Pruebas de la memoria de automejora."""
from dextera.brain.memory import SessionMemory
from dextera.brain.loop import DriveLoop
from dextera.brain.providers.base import Provider
from dextera.brain.actions import Action
import json


def test_memoria_render_vacio():
    m = SessionMemory(lessons_path=None)
    assert m.render() == ""


def test_lecciones_y_notas_se_renderizan():
    m = SessionMemory(lessons_path=None)
    m.add_lesson("click repetido no funciona")
    m.add_note("equipo: tiro 5 cocina 3 - MAL")
    r = m.render()
    assert "LECCIONES" in r and "NOTAS" in r
    assert "click repetido" in r and "tiro 5" in r


def test_lecciones_duplicadas_no_se_duplican():
    m = SessionMemory(lessons_path=None)
    m.add_lesson("x")
    m.add_lesson("x")
    assert m.lessons == ["x"]


def test_persistencia(tmp_path):
    p = tmp_path / "lessons.json"
    m = SessionMemory(lessons_path=p)
    m.add_lesson("leccion persistente")
    m.save()
    m2 = SessionMemory(lessons_path=p)
    assert "leccion persistente" in m2.lessons
    assert m2.new_lessons == []  # al recargar, ya no son "nuevas"


def test_notas_capturadas_del_modelo():
    m = SessionMemory(lessons_path=None)
    loop = DriveLoop(hands=None, provider=None, memory=m)
    # simula la captura de nota que hace el bucle
    m.add_note("[turno 3] equipo malo, reroll")
    assert "equipo malo" in m.render()
