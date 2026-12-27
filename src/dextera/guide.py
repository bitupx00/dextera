"""Modo guia: pregunta sobre la pantalla + captura anotada flotante.

1. Toma un screenshot.
2. Le pregunta al cerebro que ve / responde la pregunta, pidiendo ademas
   anotaciones (circulos/flechas/etiquetas) para senalar lo relevante.
3. Dibuja las anotaciones sobre la captura (Pillow) y abre una ventana
   flotante con el resultado (mpv --image-display).
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile

from dextera.brain.actions import validate_draw_spec
from dextera.brain.providers.base import SYSTEM_PROMPT_ES, Provider
from dextera.hands.api import HandsAPI

GUIDE_PROMPT_EXTRA = """

Adicionalmente, responde con un campo extra "draw": una lista de anotaciones para senalar en la captura:
  {"type":"circle","cx":int,"cy":int,"r":int,"label":"texto"}   circulo alrededor del elemento
  {"type":"arrow","x0":int,"y0":int,"x1":int,"y1":int,"label":"texto"}
  {"type":"label","x":int,"y":int,"text":"texto"}
Coordenadas GLOBALES en pixels. Tu respuesta debe ser SOLO un JSON con:
{"action":"answer","text":"tu respuesta","draw":[ ... ]}"""


def annotate(png: bytes, draws: list[dict], out_path: str) -> str:
    """Dibuja las anotaciones sobre el PNG con Pillow. Devuelve la ruta."""
    try:
        from PIL import Image, ImageDraw
    except ImportError as e:
        raise RuntimeError("el modo guia necesita Pillow: pip install 'dextera[guide]'") from e
    import io
    img = Image.open(io.BytesIO(png)).convert("RGB")
    draw = ImageDraw.Draw(img)
    CYAN = (0, 229, 255)
    try:
        from PIL import ImageFont
        font = ImageFont.load_default(size=22)
    except Exception:
        font = None
    for d in draws:
        if d["type"] == "circle":
            cx, cy, r = d["cx"], d["cy"], d.get("r", 40)
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=CYAN, width=4)
            if d.get("label"):
                draw.text((cx - r, cy - r - 26), d["label"], fill=CYAN, font=font)
        elif d["type"] == "arrow":
            x0, y0, x1, y1 = d["x0"], d["y0"], d["x1"], d["y1"]
            draw.line([x0, y0, x1, y1], fill=CYAN, width=4)
            draw.ellipse([x1 - 7, y1 - 7, x1 + 7, y1 + 7], fill=CYAN)
            if d.get("label"):
                draw.text((x1 + 10, y1), d["label"], fill=CYAN, font=font)
        elif d["type"] == "label":
            draw.text((d["x"], d["y"]), d["text"], fill=CYAN, font=font)
    img.save(out_path)
    return out_path


def show_floating(path: str, monitor: str = "") -> subprocess.Popen | None:
    """Abre la imagen anotada en una ventana flotante propia (mpv)."""
    if not shutil.which("mpv"):
        return None
    args = ["mpv", "--no-audio", "--image-display-duration=inf", "--ontop",
            "--title=dextera-guia", "--fullscreen=no",
            "--geometry=45%x45%+40+40", path]
    if monitor:
        args = ["mpv", "--no-audio", "--image-display-duration=inf", "--ontop",
                "--title=dextera-guia", f"--screen={monitor}", "--autofit=45%", path]
    return subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            start_new_session=True)


def guide_question(hands: HandsAPI, provider: Provider, question: str,
                   show: bool = True) -> dict:
    """Responde una pregunta sobre la pantalla con anotaciones visuales."""
    png = hands.screenshot()
    # pedir respuesta + dibujos en un solo turno (el extra viaja en el task)
    windows = hands.list_windows()
    raw = provider.decide(png, question + GUIDE_PROMPT_EXTRA, [], windows)
    answer = str(raw.get("text") or raw.get("summary") or "")
    draws = validate_draw_spec(raw.get("draw", []))

    result: dict = {"answer": answer, "annotations": draws, "path": ""}
    if draws and show:
        os.makedirs("/tmp/dextera", exist_ok=True)
        out = "/tmp/dextera/guia.png"
        annotate(png, draws, out)
        result["path"] = out
        show_floating(out)
    elif show and shutil.which("mpv"):
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            f.write(png)
            show_floating(f.name)
        result["path"] = f.name
    return result
