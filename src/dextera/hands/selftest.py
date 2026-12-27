"""Prueba integral de las manos sobre tu escritorio (segura: usa ventanas propias)."""
from __future__ import annotations

import time

from dextera.hands.api import HandsAPI
from dextera.hands.hyprland import Hyprland
from dextera.hands.pointer import VirtualPointer
from dextera.hands import keyboard
from dextera.hands.screen import capture


def hands_test() -> int:
    hypr = Hyprland()
    results: list[tuple[str, bool, str]] = []

    print("== dextera hands-test ==\n(puede que veas moverse el cursor: es normal)\n")

    # 1. IPC: listar ventanas
    try:
        wins = HandsAPI(hypr).list_windows()
        results.append(("IPC + listar ventanas", True, f"{len(wins)} ventanas"))
    except Exception as e:
        results.append(("IPC + listar ventanas", False, str(e)[:150]))

    # 2. captura
    try:
        png = capture()
        results.append(("captura de pantalla (grim)", True, f"{len(png)} bytes PNG"))
    except Exception as e:
        results.append(("captura de pantalla (grim)", False, str(e)[:150]))

    # 3. puntero: click sobre ventana propia
    ptr = None
    try:
        ptr = VirtualPointer(hypr)
        res = ptr.self_test(hypr)
        results.append(("puntero virtual (click real)", res.startswith("PASS"), res))
    except Exception as e:
        results.append(("puntero virtual (click real)", False, str(e)[:150]))
    finally:
        if ptr is not None:
            ptr.close()

    # 4. teclado
    try:
        res = keyboard.self_test(hypr)
        results.append(("teclado (wtype)", res.startswith("PASS"), res))
    except Exception as e:
        results.append(("teclado (wtype)", False, str(e)[:150]))

    # 5. manipulacion de ventanas: mover, redimensionar y cerrar una propia
    title = "dextera-win-test"
    try:
        hypr.exec_cmd(f"alacritty --title {title} -e bash")
        win = None
        deadline = time.time() + 5
        while time.time() < deadline and win is None:
            time.sleep(0.3)
            win = hypr.find_client(title=title)
        if win is None:
            raise RuntimeError("ventana de prueba no aparecio")
        time.sleep(0.5)
        hypr.move_window_to(win, win.at[0] + 40, win.at[1] + 20)
        time.sleep(0.4)
        moved = hypr.find_client(title=title)
        hypr.resize_window_to(win, 700, 500)
        time.sleep(0.4)
        resized = hypr.find_client(title=title)
        hypr.close_window(win)
        time.sleep(0.5)
        gone = hypr.find_client(title=title) is None
        ok = (moved and abs(moved.at[0] - win.at[0] - 40) < 80) and (resized and resized.size[0] > 0) and gone
        detail = f"mover dt={moved.at if moved else None} resize={resized.size if resized else None} cerrada={gone}"
        results.append(("ventanas (mover/redimensionar/cerrar)", bool(ok), detail))
    except Exception as e:
        results.append(("ventanas (mover/redimensionar/cerrar)", False, str(e)[:150]))

    # 6. workspaces: ida y vuelta
    try:
        before = hypr.active_workspace().get("name", "1")
        hypr.focus_workspace("9")
        time.sleep(0.4)
        mid = hypr.active_workspace().get("name", "?")
        hypr.focus_workspace(before if before else "1")
        time.sleep(0.3)
        ok = mid in ("9", "9 ")
        results.append(("workspaces (ida y vuelta a 9)", ok, f"antes={before} en9={mid}"))
    except Exception as e:
        results.append(("workspaces (ida y vuelta a 9)", False, str(e)[:150]))

    print()
    fails = 0
    for name, ok, detail in results:
        if not ok:
            fails += 1
        print(f"[{'OK  ' if ok else 'FAIL'}] {name}\n      {detail}")
    print(f"\n{len(results) - fails}/{len(results)} pruebas OK")
    return 0 if fails == 0 else 1
