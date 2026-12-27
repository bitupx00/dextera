# Roadmap de Dextera

## Vision

Un agente de escritorio **autonomo, consciente y auto-mejorable** que funciona
en cualquier sistema operativo con cualquier modelo o agente de IA. Dextera ve,
razona con planificacion por prerrequisitos, actua con manos reales, aprende de
sus errores (lecciones persistentes + manuales por app) y acepta orientacion en
vivo desde un HUD. Open source, MIT.

## Estado actual (v0.1, Linux/Hyprland)

- Manos: puntero virtual Wayland (`zwlr_virtual_pointer_v1`), teclado (`wtype`),
  ventanas via IPC de Hyprland (API clasica y Lua 0.57+), captura (`grim`).
- Cerebro: cualquier proveedor OpenAI-compatible (GLM-5.4 probado), Anthropic,
  Gemini, Ollama local, o un agente CLI externo (Hermes, OpenClaw, Claude, Codex).
- Consciencia: plan con prerrequisitos, verificacion antes de comprometer,
  pausa mientras delibera, reloj del programa, necesidades criticas primero,
  regla de parada; rejilla de coordenadas (Set-of-Mark) sobre la captura.
- Automejora: lecciones persistentes, notas de trabajo, reflexion al terminar,
  supervisor en vivo que inyecta correcciones, investigacion web propia
  (`web_search`/`web_read`) y manuales por app (`save_knowledge`).
- Control: HUD flotante (pausa/detener/instrucciones en vivo, F1/F2/F3 globales).
- Calidad: 62 tests, auditorias adversariales multi-agente (seguridad y logica
  aplicadas), post-mortem publico de cada demo.

## Siguiente: la familia de adaptadores por SO

Dextera se compone de un nucleo (`brain`, `memory`, `loop`, `hud`) y de
**manos por plataforma**. Hoy existe `hands/linux_hyprland`. Queremos:

| Plataforma | Manos (puntero/teclado) | Ventanas | Captura | Estado |
|------------|------------------------|----------|---------|--------|
| Linux Hyprland/Sway | `zwlr_virtual_pointer` + `wtype` | hyprctl / sway IPC | grim | ✅ hecho |
| Linux GNOME/KDE (Wayland) | `ydotool` (uinput) o libei/xdg-desktop-portal RemoteDesktop | gnome-shell ext / KWin scripts | portal ScreenCast | 📋 propuesto |
| Windows | SendInput (pywin32) + UIA | Win32 API | DXGI / mss | 📋 propuesto |
| macOS | CGEvent + Accessibility API (permiso) | AppleScript / Accessibility | screencapture | 📋 propuesto |
| Android (scrcpy) | scrcpy control / adb input | — | scrcpy video | 💡 idea |

El contrato ya esta definido (`dextera/hands/api.py`: `screenshot`, `click`,
`type_text`, `press`, `window_*`, `workspace`, `ensure_front`): un adaptador
nuevo implementa esa API y todo el cerebro funciona igual.

## Otras lineas abiertas

- Overlay de guia en vivo (layer-shell) en lugar de captura anotada.
- Voz (STT local) para hablarle al agente.
- Modo multi-agente (varios Dextera en workspaces distintos).
- Medidor de latencia por decision y modelo rapido para turnos triviales.
- Empaquetado (AUR, pipx, flatpak) e instalador de una linea.

## Como colaborar

Ver `CONTRIBING.md`. Buscamos especialmente: desarrolladores Windows/macOS para
los adaptadores de manos, gente de pytest/CI, y testers con distintos
compositores Wayland.
