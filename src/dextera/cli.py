"""CLI de Deft."""
from __future__ import annotations

import argparse
import sys

from dextera import __version__
from dextera.config import Config


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="dextera",
        description="Dextera: beautiful hands para tu escritorio Hyprland/Wayland con cualquier IA.",
    )
    ap.add_argument("--version", action="version", version=f"dextera {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("run", help="ejecutar una tarea actuando en el escritorio")
    p_run.add_argument("task", help="tarea en lenguaje natural")
    p_run.add_argument("--dry-run", action="store_true", help="solo planificar, no ejecutar")
    p_run.add_argument("--max-turns", type=int, default=None)
    p_run.add_argument("--yes", "-y", action="store_true",
                       help="no pedir confirmacion en acciones destructivas")
    p_run.add_argument("--region", default=None,
                       help="area de juego X,Y,W,H: recorta la captura y mejora la precision")
    p_run.add_argument("--target-app", default=None,
                       help="clase de ventana que debe estar delante al actuar (ej: rimworld)")

    p_ask = sub.add_parser("ask", help="preguntar que hay en la pantalla (solo mirar)")
    p_ask.add_argument("question")

    p_guide = sub.add_parser("guide", help="responder con captura anotada flotante")
    p_guide.add_argument("question")

    p_watch = sub.add_parser("watch", help="supervisor en vivo: audita el progreso e inyecta correcciones")
    p_watch.add_argument("task", help="objetivo del agente")
    p_watch.add_argument("--region", default="0,0,1920,1080")
    p_watch.add_argument("--interval", type=float, default=45.0)
    p_watch.add_argument("--max-checks", type=int, default=None)

    p_auto = sub.add_parser("autonomous",
                            help="agente + supervisor en un solo comando (totalmente autonomo)")
    p_auto.add_argument("task", help="objetivo en lenguaje natural")
    p_auto.add_argument("--dry-run", action="store_true")
    p_auto.add_argument("--max-turns", type=int, default=None)
    p_auto.add_argument("--yes", "-y", action="store_true")
    p_auto.add_argument("--region", default="0,0,1920,1080")
    p_auto.add_argument("--target-app", default=None)
    p_auto.add_argument("--interval", type=float, default=45.0)

    p_ui = sub.add_parser("ui", help="dashboard moderno: estado en vivo, pausa, detener, instruir, lecciones")
    p_ui.add_argument("--port", type=int, default=8766)
    p_ui.add_argument("--no-window", action="store_true")
    sub.add_parser("hud", help="(alias de ui) panel de control del agente")
    sub.add_parser("doctor", help="diagnosticar el entorno")
    sub.add_parser("hands-test", help="prueba integral segura de las manos")
    sub.add_parser("windows", help="listar ventanas abiertas")

    args = ap.parse_args(argv)

    if args.cmd in ("ui", "hud"):
        from dextera.ui import main as ui_main
        argv = ["--port", str(args.port)] if getattr(args, "port", None) else []
        if getattr(args, "no_window", False):
            argv.append("--no-window")
        return ui_main(argv)

    if args.cmd == "doctor":
        from dextera.doctor import doctor
        return doctor()

    if args.cmd == "hands-test":
        from dextera.hands.selftest import hands_test
        return hands_test()

    if args.cmd == "watch":
        from dextera.supervisor import main as watch_main
        return watch_main([args.task, "--region", args.region,
                           "--interval", str(args.interval)])

    if args.cmd == "autonomous":
        import threading
        from pathlib import Path as _P
        from dextera.supervisor import watch as watch_fn
        from dextera.hands.api import HandsAPI
        from dextera.hands.hyprland import Hyprland
        from dextera.brain.providers import make_provider
        from dextera.brain.loop import DriveLoop
        from dextera.brain.memory import SessionMemory

        cfg = Config.load()
        cfg_dry = cfg.dry_run or args.dry_run
        provider = make_provider(cfg)
        hands = HandsAPI(dry_run=cfg_dry, on_destructive=lambda w: True)
        memory = SessionMemory()
        region = tuple(int(v) for v in args.region.split(","))

        stop = threading.Event()
        def supervisor():
            from dextera.supervisor import watch as _w
            import os as _os
            while not stop.is_set():
                _w(task=args.task, region=region, interval=args.interval,
                   base_url=cfg.provider.base_url or "https://api.z.ai/api/paas/v4",
                   model=cfg.provider.model or "glm-5.4",
                   api_key=cfg.api_key(),
                   lessons_path=memory.lessons_path or _P("~/.config/dextera/lessons.json").expanduser(),
                   max_checks=1)
                stop.wait(args.interval)
        th = threading.Thread(target=supervisor, daemon=True)
        th.start()
        print("== dextera autonomous: agente + supervisor corriendo ==")
        loop = DriveLoop(hands, provider, max_turns=args.max_turns or cfg.max_turns,
                         region=region, memory=memory, target_app=args.target_app)
        result = loop.run(args.task)
        stop.set()
        print("\n== resultado ==")
        print(("OK: " if result.success else "FALLO: ") + result.summary)
        for t in result.turns:
            print(f"  turno {t.turn:02d} [{'ok' if t.ok else 'XX'}] {t.observation[:100]}")
        hands.close()
        return 0 if result.success else 1

    if args.cmd == "windows":
        from dextera.hands.hyprland import Hyprland
        for w in Hyprland().clients():
            if w.hidden or w.size[0] == 0:
                continue
            print(f"  [{w.workspace}] {w.klass:<18} {w.title[:60]:<60} "
                  f"at={w.at} size={w.size} pid={w.pid}")
        return 0

    cfg = Config.load()
    if args.cmd == "run":
        cfg.dry_run = cfg.dry_run or args.dry_run
    from dextera.hands.api import HandsAPI
    from dextera.hands.hyprland import Hyprland
    from dextera.brain.providers import make_provider

    try:
        provider = make_provider(cfg)
    except Exception as e:
        print(f"error de configuracion del proveedor: {e}", file=sys.stderr)
        print("ejemplo de ~/.config/dextera/config.toml:", file=sys.stderr)
        print(EXAMPLE_TOML, file=sys.stderr)
        return 2

    def confirm(what: str) -> bool:
        if getattr(args, "yes", False) or not cfg.confirm_destructive:
            return True
        r = input(f"  CONFIRMAR accion destructiva: {what}? [s/N] ")
        return r.strip().lower() in ("s", "si", "sí", "y", "yes")

    hands = HandsAPI(dry_run=cfg.dry_run, on_destructive=confirm)

    if args.cmd in ("ask", "guide"):
        from dextera.guide import guide_question
        try:
            res = guide_question(hands, provider, args.question, show=(args.cmd == "guide"))
        except Exception as e:
            print(f"error: {e}", file=sys.stderr)
            return 1
        print(res.get("answer", "(sin respuesta)"))
        if res.get("path"):
            print(f"captura anotada: {res['path']}")
        return 0

    # run
    from dextera.brain.loop import DriveLoop
    region = None
    if getattr(args, "region", None):
        try:
            region = tuple(int(v) for v in args.region.split(","))
            assert len(region) == 4
        except Exception:
            print("--region debe ser X,Y,W,H", file=sys.stderr)
            return 2
    from dextera.brain.memory import SessionMemory
    memory = SessionMemory()
    loop = DriveLoop(hands, provider, max_turns=args.max_turns or cfg.max_turns,
                     region=region, memory=memory, target_app=getattr(args, "target_app", None))
    result = loop.run(args.task)

    # AUTOMEJORA: reflexion al final; extrae lecciones para el proximo intento
    if hasattr(provider, "_chat"):
        try:
            fallos = [f"turno {t.turn}: {t.observation[:120]}"
                      for t in result.turns if not t.ok][-8:]
            msg = ("Sesion de un agente de escritorio terminada. OBJETIVO: " + args.task +
                   ". RESULTADO: " + ("logrado" if result.success else "NO logrado") +
                   " - " + result.summary[:300] +
                   (". FALLOS: " + " | ".join(fallos) if fallos else ". Sin fallos registrados.") +
                   ' Responde SOLO JSON {"lessons": ["leccion general accionable", ...]} '
                   "con maximo 3 lecciones que eviten esos fallos en un proximo intento.")
            raw = provider._chat([{"role": "user", "content": msg}])
            from dextera.brain.actions import extract_json
            data = extract_json(raw)
            for leccion in (data or {}).get("lessons", [])[:3]:
                memory.add_lesson(str(leccion))
                print(f"[reflexion] leccion guardada: {str(leccion)[:120]}")
            memory.save()
        except Exception as e:
            print(f"[reflexion] fallo (no critico): {e}", flush=True)

    print("\n== resultado ==")
    print(("OK: " if result.success else "FALLO: ") + result.summary)
    for t in result.turns:
        print(f"  turno {t.turn:02d} [{'ok' if t.ok else 'XX'}] {t.observation[:100]}")
    hands.close()
    return 0 if result.success else 1


EXAMPLE_TOML = """\
# ~/.config/dextera/config.toml
[provider]
kind = "openai-compatible"          # openai-compatible|anthropic|gemini|ollama|agent_cli
model = "glm-4.6v"
base_url = "https://api.z.ai/api/paas/v4"
api_key_env = "Z_AI_API_KEY"        # la clave se lee del entorno, nunca del archivo

# alternativa: cualquier agente CLI como cerebro
# [provider]
# kind = "agent_cli"
# command = "hermes -p {prompt}"

[general]
max_turns = 12
confirm_destructive = true
"""
