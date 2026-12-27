"""Esquema de acciones JSON que el cerebro puede devolver + parser robusto."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

DESTRUCTIVE = {"window_close", "open"}

BOOL_KEYS = ("force", "on", "relative", "follow")


def to_bool(v) -> bool:
    """Coercion bool consciente de strings: 'false'/'0'/'' -> False."""
    if isinstance(v, str):
        return v.strip().lower() in ("true", "1", "yes", "si", "on")
    return bool(v)


@dataclass
class Action:
    kind: str
    args: dict[str, Any]

    @property
    def destructive(self) -> bool:
        return self.kind in DESTRUCTIVE


VALID = {
    # tocar
    "click": [("x", int), ("y", int)],
    "double_click": [("x", int), ("y", int)],
    "move_cursor": [("x", int), ("y", int)],
    "scroll": [("dy", int)],
    "drag": [("x0", int), ("y0", int), ("x1", int), ("y1", int)],
    "type": [("text", str)],
    "key": [("key", str)],
    "open": [("command", str)],
    "web_search": [("query", str)],
    "web_read": [("url", str)],
    "save_knowledge": [("name", str), ("text", str)],
    # ventanas
    "window_focus": [],
    "window_close": [],
    "window_move": [("x", int), ("y", int)],
    "window_resize": [("w", int), ("h", int)],
    "window_float": [("on", bool)],
    "window_center": [],
    "workspace": [("name", str)],
    # control del bucle
    "screenshot": [],
    "list_windows": [],
    "done": [],
    "answer": [("text", str)],
}


def repair_json(text: str) -> str:
    """Repara descuidos tipicos de los modelos al escribir JSON de accion.

    Ej: {"action":"click","x":394,415}  ->  {"action":"click","x":394,"y":415}
    """
    # "x":N,M sin clave y -> insertar "y":M
    text = re.sub(r'"(x)":\s*(\d+)\s*,\s*(\d+)', r'"\1":\2,"y":\3', text)
    # "y":N,M -> segunda coordenada suelta convertida en nada util; se ignora
    # comillas simples -> dobles (solo si el objeto entero usa simples)
    if "{" in text and '"' not in text.split("{", 1)[1][:200]:
        pass  # no forzar: extract_json tolera texto alrededor
    return text


def parse_action(raw: str | dict) -> Action | None:
    """Convierte la salida del modelo en una Action valida (o None)."""
    data = raw
    if isinstance(data, str):
        data = extract_json(data)
        if data is None:
            try:
                data = json.loads(repair_json(raw.strip()))
            except (json.JSONDecodeError, TypeError):
                return None
    if not isinstance(data, dict):
        return None
    kind = str(data.get("action", "")).strip().lower()
    if kind not in VALID:
        return None
    args = {k: v for k, v in data.items() if k != "action"}
    # coercion basica
    for fname, ftype in VALID[kind]:
        if fname in args:
            try:
                if ftype is int:
                    args[fname] = int(round(float(args[fname])))
                elif ftype is bool:
                    args[fname] = to_bool(args[fname])
                else:
                    args[fname] = ftype(args[fname])
            except (TypeError, ValueError, OverflowError):  # LOG-09
                return None
    # bools opcionales (force, on...) tambien normalizados
    for k in BOOL_KEYS:
        if k in args and not isinstance(args[k], bool):
            args[k] = to_bool(args[k])
    for fname, _ftype in VALID[kind]:
        if fname not in args:
            return None  # faltan args obligatorios
    return Action(kind, args)


def extract_json(text: str) -> Any:
    """Extrae el primer objeto JSON de un texto (tolera ```json fences)."""
    text = text.strip()
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S)
    if m:
        try:
            return json.loads(m.group(1))
        except json.JSONDecodeError:
            pass
    # primer { ... } balanceado, ignorando llaves DENTRO de strings JSON
    start = text.find("{")
    while start != -1:
        depth = 0
        in_str = False
        escaped = False
        for i in range(start, len(text)):
            c = text[i]
            if in_str:
                if escaped:
                    escaped = False
                elif c == "\\":
                    escaped = True
                elif c == '"':
                    in_str = False
                continue
            if c == '"':
                in_str = True
            elif c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(text[start:i + 1])
                    except json.JSONDecodeError:
                        break
        start = text.find("{", start + 1)
    return None


def validate_draw_spec(spec: Any) -> list[dict]:
    """Valida anotaciones del modo guia: [{type: circle|arrow|label, ...}]."""
    out = []
    if not isinstance(spec, list):
        return out
    for d in spec:
        if not isinstance(d, dict):
            continue
        t = d.get("type", "circle")
        if t == "circle" and all(k in d for k in ("cx", "cy")):
            out.append({"type": "circle", "cx": int(d["cx"]), "cy": int(d["cy"]),
                        "r": int(d.get("r", 40)), "label": str(d.get("label", ""))})
        elif t == "arrow" and all(k in d for k in ("x0", "y0", "x1", "y1")):
            out.append({"type": "arrow", "x0": int(d["x0"]), "y0": int(d["y0"]),
                        "x1": int(d["x1"]), "y1": int(d["y1"]),
                        "label": str(d.get("label", ""))})
        elif t == "label" and all(k in d for k in ("x", "y", "text")):
            out.append({"type": "label", "x": int(d["x"]), "y": int(d["y"]),
                        "text": str(d["text"])[:80]})
    return out
