# Dextera

<img src="docs/assets/dextera-logo.png" alt="Dextera" width="150" align="right" />

**Hermosas manos para tu escritorio.**
Un agente autónomo que *ve* tu pantalla, *razona* con el modelo de IA que tú elijas y *toca* el escritorio: clics, teclado, ventanas, workspaces. Sin root, 100% Wayland.

🇬🇧 [English](README.md) | 🇪🇸 Español

```
   ┌─────────┐   imagen    ┌──────────┐  acción JSON   ┌─────────────┐
   │  OJOS   │────────────>│  CEREBRO │───────────────>│    MANOS    │
   │  (grim) │             │ (tu modelo│                │ (Wayland +  │
   └─────────┘             │  o agente)│                │  Hyprland)  │
        ^                   └──────────┘                └─────────────┘
        └────────────── verificación ◄────────────────────────┘
```

## Por qué otro agente de escritorio

- **Cualquier cerebro**: GLM (z.ai), OpenRouter, OpenAI, Anthropic, Gemini, Ollama local… y **cualquier agente CLI** (Hermes, OpenClaw, Claude Code, Codex, tu script) vía el adaptador `agent_cli`.
- **Manos reales**: puntero virtual `zwlr_virtual_pointer_v1` (pywayland, sin root), teclado `wtype`, manejo completo de ventanas por IPC de Hyprland — con **ambas APIs** (dispatchers clásicos ≤0.56 y Lua `hl.dsp.*` ≥0.57).
- **Consciente, no guionado**: planea con prerrequisitos (recoge materiales *antes* de construir), verifica antes de comprometer, pausa apps en tiempo real mientras delibera, lee el reloj del programa, prioriza necesidades críticas y tiene regla de parada.
- **Se automejora**: lecciones persistentes, notas de trabajo, reflexión al terminar, supervisor en vivo que inyecta correcciones, investigación web propia (`web_search`/`web_read`) y manuales por app que él mismo escribe (`save_knowledge`).
- **Rejilla de coordenadas (Set-of-Mark)** sobre cada captura: el modelo lee coordenadas reales en líneas etiquetadas — cero confusión de escalas.
- **Seguro por defecto**: `--dry-run` no toca nada, las acciones destructivas piden confirmación, `--target-app` evita clicar si la app no está delante.

## Instalación (Arch / Omarchy / CachyOS)

```bash
sudo pacman -S --needed grim wtype          # ojos y teclado
git clone https://github.com/bitupx00/dextera && cd dextera
pip install -e '.[guide]'                   # guide necesita Pillow
dextera doctor                              # diagnóstico del entorno
dextera hands-test                          # 6 pruebas reales seguras en tu escritorio
```

Otras distros: instala `grim`, `wtype`, Hyprland (o un compositor wlroots) y `pip install pywayland`.

## Configura tu cerebro

`~/.config/dextera/config.toml` — la clave SIEMPRE por entorno, nunca en el archivo:

```toml
[provider]
kind = "openai-compatible"            # cualquier endpoint /chat/completions con visión
model = "glm-5.4"                     # GLM-5.4 localiza clics con <16 px de error
base_url = "https://api.z.ai/api/paas/v4"
api_key_env = "Z_AI_API_KEY"          # export Z_AI_API_KEY=...

# Alternativas:
# kind = "anthropic"     model = "claude-sonnet-4-5"      env: ANTHROPIC_API_KEY
# kind = "gemini"        model = "gemini-2.5-flash"       env: GEMINI_API_KEY
# kind = "ollama"        model = "qwen2.5vl:7b"           local, sin clave
# kind = "agent_cli"     command = "hermes -p {prompt}"   cualquier agente CLI
# kind = "agent_cli"     command = "openclaw agent --message {prompt}"

[general]
max_turns = 12
confirm_destructive = true
```

## Uso

```bash
dextera run "Abre kate y escribe hola mundo"     # actúa en el escritorio (con verificación)
dextera run --dry-run "..."                       # solo planifica, no toca nada
dextera run --target-app kate "..."               # nunca clickea fuera de la app
dextera ask "cuántas ventanas hay abiertas?"      # solo mira y responde
dextera guide "encierra en un círculo el botón X" # captura anotada flotante (mpv)
dextera windows                                   # lista ventanas como las ve Dextera
dextera doctor                                    # diagnóstico
dextera hands-test                                # 6 pruebas reales seguras
```

## Sistema autónomo (agente + supervisor + memoria + HUD)

```bash
dextera autonomous "objetivo en lenguaje natural"  # agente + supervisor en un proceso
dextera hud                                       # barra de control flotante arriba
```

- **Memoria de automejora**: lecciones persistentes (`~/.config/dextera/lessons.json`, recargadas cada turno) + notas de trabajo del modelo (campo `note`) + manuales por app (`~/.config/dextera/apps/`, inyectados al mencionar la app).
- **Supervisor en vivo** (`dextera watch` o dentro de `autonomous`): audita la pantalla cada N segundos y, si te ve atascado, inyecta la corrección al turno siguiente.
- **Reflexión**: al terminar cada intento extrae lecciones de sus fallos.
- **Investigación web**: acciones `web_search` / `web_read` (wikis de juegos, Wikipedia, cualquier página) — si no sabe algo, lo busca.
- **HUD**: estado/turno/objetivo, Pausa, Detener, instrucciones en vivo (escribes → lo lee al turno siguiente) y visor de lecciones. Atajos globales de Hyprland: **F1 ayuda · F2 pausa/reanudar · F3 detener**.

## Cómo funciona (percibir → decidir → actuar → verificar)

1. **Ver**: `grim` captura la región de la app; se le dibuja encima una rejilla de coordenadas etiquetada.
2. **Decidir**: el cerebro recibe captura + ventanas + lecciones + notas + historial y devuelve UNA acción JSON (`click`, `type`, `key`, `window_move`, `web_search`, `save_knowledge`, `done`…).
3. **Actuar**: `dextera.hands` ejecuta con puntero virtual / wtype / IPC de Hyprland — solo si la app objetivo está delante.
4. **Verificar**: nueva captura; el cerebro decide si logró el efecto o corrige.

Esquema completo: `src/dextera/brain/actions.py` — se le pide al modelo **solo JSON**; el parser tolera fences de markdown, texto alrededor y JSON descuidado.

## Cerebro = tu agente CLI (Hermes, OpenClaw, …)

```toml
[provider]
kind = "agent_cli"
command = "hermes -p {prompt}"           # o: openclaw agent --message {prompt}
```

`{prompt}` recibe la tarea + historial + lista de ventanas; `{screenshot}` es la ruta de la imagen actual. Tu agente solo debe imprimir un JSON de acción por stdout (texto normal también sirve: Dextera extrae el primer JSON).

## Arquitectura

```
src/dextera/
├── hands/            # LAS MANOS (sin IA, 100% deterministas)
│   ├── pointer.py    #   zwlr_virtual_pointer_v1 con pywayland (move/click/scroll/drag)
│   ├── keyboard.py   #   wtype: texto y combos (ctrl+s, super+Return…)
│   ├── hyprland.py   #   IPC: queries JSON + dispatch Lua (0.57+) y clásico (0.56-)
│   ├── screen.py     #   grim (full/region)
│   └── api.py        #   API de alto nivel = vocabulario de acciones del cerebro
├── brain/            # EL CEREBRO (conectable)
│   ├── providers/    #   openai-compatible | anthropic | gemini | ollama | agent_cli
│   ├── actions.py    #   esquema + parser tolerante de acciones JSON
│   ├── memory.py     #   lecciones, notas y conocimiento por app
│   ├── web.py        #   búsqueda y lectura de páginas para el agente
│   └── loop.py       #   rejilla, hooks del HUD, guard de app objetivo, bucle de verificación
├── supervisor.py     # auditor en vivo que inyecta correcciones
├── hud.py            # barra de control flotante (pausa/detener/instrucciones)
├── guide.py          # modo guía: captura anotada flotante
├── doctor.py         # diagnóstico del entorno
└── cli.py            # dextera run|autonomous|watch|hud|ask|guide|doctor|hands-test|windows
```

## Seguridad (modelo de amenazas honesto)

- El cerebro ve TU PANTALLA y puede ejecutar comandos (`open`) y escribir texto: **no dejes secretos visibles** y mantén `confirm_destructive = true` (ejecutar comandos siempre pregunta).
- `window_close` / `window_kill` piden confirmación en la terminal (o `--yes`).
- Las claves API van solo por entorno (`api_key_env`), jamás en config.toml ni logs.
- Las capturas se escriben en un directorio privado 0700 por sesión y se borran al terminar.
- Contenido malicioso en pantalla (prompt injection) es un riesgo inherente de los agentes de visión: `--dry-run` permite auditar el plan antes — y dry-run de verdad no toca nada.
- Dos auditorías adversariales (seguridad + lógica) aplicadas: ver `docs/auditoria/`.

## Estado y limitaciones honestas

- Probado a fondo en **Hyprland 0.57.2 + Omarchy/CachyOS** (Wayland nativo, NVIDIA, dual 1920×1080).
- Escalado fraccional: usa escala 1. Sway/wlroots deberían funcionar (mismos protocolos); GNOME/KDE requieren otro stack (ver roadmap).
- El modo guía dibuja sobre una captura (aún sin overlay en vivo).
- Voz: aún no incluida (roadmap: STT local con whisper.cpp).
- Los demos con juegos son duros: nuestras partidas de RimWorld están documentadas con honestidad, fallos incluidos, en `docs/postmortem-rimworld.md`.

## Pruebas

```bash
python -m pytest tests/          # 62 unitarias (acciones, IPC, bucle, CLI, memoria, web, seguridad, lógica, HUD/guard)
dextera hands-test               # 6 pruebas reales seguras en tu escritorio
python tests/integration_grid.py # cuadrícula 2x2 de ventanas exacta al píxel
```

## Roadmap, colaborar y apoyar

- **Roadmap** (`docs/ROADMAP.md`): adaptadores de manos por SO (GNOME/KDE Wayland, Windows, macOS, Android vía scrcpy) sobre la misma API de `hands`.
- **Contribuir** (`CONTRIBUTING.md`): buscamos colaboradores y maintainers — sobre todo adaptadores Windows/macOS, CI y políticas de decisión con evidencia de sesiones reales.
- **Apoyar**: GitHub Sponsors (`github.com/sponsors/bitupx00`) o PayPal — los fondos van a los adaptadores multi-OS y CI con escritorio real. Todo sigue siendo MIT.

[![PayPal](https://www.paypalobjects.com/en_US/i/btn/btn_donate_LG.gif)](https://paypal.me/MBitupx)

## Licencia

MIT — Bitupx 2026. Hecho en Omarchy, con cariño y adaptadores para todo.
