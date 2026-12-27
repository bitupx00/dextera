"""Supervisor: auditoria en vivo del agente (para lograr objetivos a la primera).

Un proceso independiente (`dextera watch`) mira cada N segundos la pantalla y
juzga si el agente esta progresando hacia el objetivo. Si detecta estancamiento
o error, escribe una correccion en el archivo de lecciones que el bucle del
agente recarga en su siguiente turno: la correccion llega EN VIVO.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from dextera.brain.providers.openai_compatible import OpenAICompatibleProvider
from dextera.hands.screen import capture

AUDITOR_PROMPT = """Eres el AUDITOR de un agente que controla un escritorio para cumplir un objetivo.
OBJETIVO DEL AGENTE: {task}

Captura de pantalla actual arriba. Juzga si esta avanzando hacia el objetivo:
- ok=true si la pantalla muestra progreso razonable (pantalla de carga, menu
  siendo configurado, accion en curso coherente con el objetivo).
- ok=false si esta atascado (misma pantalla sin avanzar), en un bucle de
  clics sin efecto, en un estado de error, o haciendo algo incoherente.

Responde SOLO JSON:
{{"ok": true}}
o {{"ok": false, "problema": "que ve mal (breve)", "instruccion": "que debe hacer AHORA el agente (breve e imperativo)"}}"""


def watch(task: str, region: tuple[int, int, int, int] | None, interval: float,
          base_url: str, model: str, api_key: str,
          lessons_path: Path, max_checks: int | None = None) -> int:
    provider = OpenAICompatibleProvider(model=model, base_url=base_url,
                                        api_key=api_key, timeout_s=90)
    provider.image_size = None
    print(f"supervisor activo: audita cada {interval}s el objetivo: {task[:80]}...")
    checks = 0
    while max_checks is None or checks < max_checks:
        time.sleep(interval)
        checks += 1
        try:
            png = capture(region=region)
        except Exception as e:
            print(f"[audit {checks}] captura fallo: {e}", flush=True)
            continue
        provider.image_size = None
        try:
            raw = provider.decide(png, AUDITOR_PROMPT.format(task=task), [], None)
        except Exception as e:
            print(f"[audit {checks}] cerebro del supervisor fallo: {str(e)[:120]}", flush=True)
            continue
        ok = bool(raw.get("ok", True))
        if ok:
            print(f"[audit {checks}] OK", flush=True)
            continue
        problema = str(raw.get("problema", ""))[:200]
        instruccion = str(raw.get("instruccion", "")).strip()
        print(f"[audit {checks}] PROBLEMA: {problema}", flush=True)
        if instruccion:
            _append_lesson(lessons_path, instruccion)
            print(f"[audit {checks}] instruccion inyectada: {instruccion[:160]}", flush=True)
    return 0


def _append_lesson(lessons_path: Path, instruccion: str) -> None:
    try:
        lessons_path.parent.mkdir(parents=True, exist_ok=True)
        data = []
        if lessons_path.exists():
            try:
                data = json.loads(lessons_path.read_text(encoding="utf-8"))
                if not isinstance(data, list):
                    data = []
            except Exception:
                data = []
        # la instruccion mas reciente va primero para que domine el prompt
        data = [f"AUDITOR EN VIVO: {instruccion}"] + [
            x for x in data if not x.startswith("AUDITOR EN VIVO:")
        ] + [x for x in data if x.startswith("AUDITOR EN VIVO:")][1:8]
        json.dump(data[:30], lessons_path.open("w"), ensure_ascii=False, indent=1)
    except Exception as e:
        print(f"no pude escribir leccion: {e}", flush=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="dextera watch")
    ap.add_argument("task", help="objetivo del agente (el mismo que en dextera run)")
    ap.add_argument("--region", default="0,0,1920,1080")
    ap.add_argument("--interval", type=float, default=45.0)
    ap.add_argument("--lessons", default="~/.config/dextera/lessons.json")
    ap.add_argument("--model", default="glm-5.4")
    ap.add_argument("--base-url", default="https://api.z.ai/api/paas/v4")
    ap.add_argument("--api-key-env", default="Z_AI_API_KEY")
    ap.add_argument("--max-checks", type=int, default=None)
    args = ap.parse_args(argv)

    import os
    region = tuple(int(v) for v in args.region.split(",")) if args.region else None
    return watch(
        task=args.task,
        region=region,
        interval=args.interval,
        base_url=args.base_url,
        model=args.model,
        api_key=os.environ.get(args.api_key_env, ""),
        lessons_path=Path(args.lessons).expanduser(),
        max_checks=args.max_checks,
    )
