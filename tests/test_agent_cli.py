"""Pruebas del adaptador agent_cli con un agente falso."""
from dextera.brain.providers.agent_cli import AgentCliProvider


def test_plantilla_sin_placeholders_rechaza():
    try:
        AgentCliProvider(command="mi-agente --sin-placeholders")
        assert False, "deberia haber lanzado ValueError"
    except ValueError:
        pass


def test_agente_falso_devuelve_click(tmp_path):
    # script falso que imprime la accion JSON que recibe en el prompt
    script = tmp_path / "fake-agent.sh"
    script.write_text('#!/bin/sh\necho \'{"action": "done", "summary": "recibido"}\'\n')
    script.chmod(0o755)
    p = AgentCliProvider(command=f"{script} {{prompt}}", timeout_s=10)
    res = p.decide(b"\x89PNG-fake", "abre kate", [])
    assert res == {"action": "done", "summary": "recibido"}


def test_agente_falso_con_screenshot(tmp_path):
    script = tmp_path / "fake-agent-shot.sh"
    # verifica que el archivo {screenshot} exista y responde done
    script.write_text('#!/bin/sh\nshot="$2"\n[ -f "$shot" ] && echo \'{"action": "answer", "text": "vi la captura"}\' || echo \'{"action": "done", "summary": "no vi captura"}\'\n')
    script.chmod(0o755)
    p = AgentCliProvider(command=f"{script} {{prompt}} {{screenshot}}", timeout_s=10)
    res = p.decide(b"\x89PNG-fake", "que ves", [])
    assert res.get("text") == "vi la captura"


def test_agente_devuelve_texto_con_json_embebido(tmp_path):
    script = tmp_path / "fake-agent-verbose.sh"
    script.write_text('#!/bin/sh\necho "Analizando... mi decision: {\\"action\\": \\"click\\", \\"x\\": 5, \\"y\\": 6} fin"\n')
    script.chmod(0o755)
    p = AgentCliProvider(command=f"{script} {{prompt}}", timeout_s=10)
    res = p.decide(b"png", "t", [])
    assert res.get("action") == "click" and res.get("x") == 5


def test_agente_sin_json_lanza(tmp_path):
    script = tmp_path / "fake-agent-bad.sh"
    script.write_text('#!/bin/sh\necho "no tengo json para ti"\n')
    script.chmod(0o755)
    p = AgentCliProvider(command=f"{script} {{prompt}}", timeout_s=10)
    try:
        p.decide(b"png", "t", [])
        assert False, "deberia lanzar RuntimeError"
    except RuntimeError:
        pass
