# Dextera

**Beautiful hands for your desktop.**
Un agente que *ve* tu pantalla, *piensa* con el modelo de IA que tú quieras y *toca* el escritorio: clic, teclado, ventanas, workspaces. Sin root, 100% Wayland.

```
   ┌─────────┐    PNG     ┌──────────┐   acción JSON   ┌─────────────┐
   │  OJOS   │───────────>│  CEREBRO │────────────────>│    MANOS    │
   │  (grim) │            │ (tu modelo)│               │ (Wayland +  │
   └─────────┘            └──────────┘                 │  Hyprland)  │
        ^                                              └─────────────┘
        └────────────── verificación ◄──────────────────────┘
```

## Por qué otro agente de escritorio

- **Cualquier cerebro**: GLM (z.ai), OpenRouter, OpenAI, Anthropic, Gemini, Ollama local… y **cualquier agente CLI** (Hermes, OpenClaw, Claude Code, Codex, tu script) vía el adaptador `agent_cli`.
- **Manos reales**: puntero virtual `zwlr_virtual_pointer_v1` (pywayland, sin root), teclado `wtype`, y manipulation completa de ventanas por IPC de Hyprland — con soporte de **ambas APIs** (dispatchers clásicos ≤0.56 y Lua `hl.dsp.*` ≥0.57).
- **Verificación en bucle**: cada acción se verifica con la captura siguiente antes de continuar.
- **Seguro por defecto**: `dry-run`, confirmación de acciones destructivas, ventanas de prueba propias para el self-test.

## Instalación (Arch / Omarchy / CachyOS)

```bash
sudo pacman -S --needed grim wtype          # ojos y teclado
git clone https://github.com/bitupx00/dextera && cd dextera
pip install -e '.[guide]'                   # guide necesita Pillow
dextera doctor                                # diagnostico del entorno
dextera hands-test                            # prueba integral segura (6 pruebas reales)
```

En otras distros: instala `grim`, `wtype`, `hyprland` y un compositor wlroots; `pip install pywayland`.

## Configura tu cerebro

`~/.config/dextera/config.toml` — la clave SIEMPRE por entorno, nunca en el archivo:

```toml
[provider]
kind = "openai-compatible"            # cualquier endpoint /chat/completions con vision
model = "glm-4.6v"
base_url = "https://api.z.ai/api/paas/v4"
api_key_env = "Z_AI_API_KEY"          # export Z_AI_API_KEY=...

# Otras opciones:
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
dextera run "Abre kate y escribe hola mundo"      # actua en el escritorio (con verificacion)
dextera run --dry-run "..."                       # solo muestra el plan de acciones
dextera ask "cuantas ventanas tengo abiertas?"    # solo mira y responde
dextera guide "encierra en un circulo el boton X" # captura anotada flotante (mpv)
dextera windows                                   # lista ventanas como las ve manos
dextera doctor                                    # diagnostico
dextera hands-test                                # 6 pruebas reales seguras
```

## Sistema autónomo (agente + supervisor + memoria + HUD)

```bash
dextera autonomous "objetivo en lenguaje natural"   # agente + supervisor en un proceso
dextera hud                                        # barra de control flotante arriba
```

- **Memoria de automejora**: lecciones persistentes (`~/.config/dextera/lessons.json`,
  recargadas cada turno) + notas de trabajo del modelo (campo `note`).
- **Supervisor en vivo** (`dextera watch` o dentro de `autonomous`): audita la
  pantalla cada 40 s y, si te ve atascar, te inyecta la corrección al turno siguiente.
- **Autorreflexión**: al terminar cada intento extrae lecciones de sus fallos.
- **Investigación web propia**: acciones `web_search` / `web_read` (wiki del juego,
  Wikipedia, lectura de páginas) — si no sabe algo, lo busca.
- **HUD**: estado/turno/objetivo, Pausa, Detener, instrucciones en vivo y visor de
  lecciones. Atajos globales de Hyprland: **F1 ayuda · F2 pausa/reanudar · F3 detener**.

## Como funciona (bucle percibir → decidir → actuar → verificar)

1. **Ver**: `grim` captura el layout completo (coords globales).
2. **Decidir**: el cerebro recibe la captura + ventanas abiertas + historial y devuelve UNA acción JSON (`click`, `type`, `key`, `window_move`, `done`…).
3. **Actuar**: `deft.hands` ejecuta con el puntero virtual / wtype / IPC de Hyprland.
4. **Verificar**: nueva captura; el cerebro decide si logró el efecto o corrige.

Esquema completo de acciones: `src/dextera/brain/actions.py` — el sistema pide al modelo **solo JSON**, tolera fences markdown y texto alrededor.

## Cerebro = tu agente CLI (Hermes, OpenClaw, …)

```toml
[provider]
kind = "agent_cli"
command = "hermes -p {prompt}"           # o: openclaw agent --message {prompt}
```

`{prompt}` recibe la tarea + historial + lista de ventanas; `{screenshot}` es la ruta del PNG actual. Tu agente solo debe responder en stdout un JSON de acción (si responde texto normal, manos extrae el primer JSON).

## Arquitectura

```
src/deft/
├── hands/           # LAS MANOS (sin IA, 100% deterministas)
│   ├── pointer.py   #   zwlr_virtual_pointer_v1 con pywayland (move/click/scroll/drag)
│   ├── keyboard.py  #   wtype: texto y combos (ctrl+s, super+Return…)
│   ├── hyprland.py  #   IPC: queries JSON + dispatch Lua (0.57+) y clasico (0.56-)
│   ├── screen.py    #   grim (full/region)
│   └── api.py       #   API de alto nivel = vocabulario de acciones del cerebro
├── brain/           # EL CEREBRO (conectable)
│   ├── providers/   #   openai-compatible | anthropic | gemini | ollama | agent_cli
│   ├── actions.py   #   esquema + parser tolerante de acciones JSON
│   └── loop.py      #   bucle con verificacion y log por turno
├── guide.py         # modo guia: captura anotada (circulos/flechas/etiquetas) flotante
├── doctor.py        # diagnostico del entorno
└── cli.py           # dextera run|ask|guide|doctor|hands-test|windows
```

## Seguridad (modelo de amenazas honesto)

- El cerebro ve TU PANTALLA y puede ejecutar comandos (`open`) y escribir texto: **no le des claves visibles en pantalla** y usa `confirm_destructive = true`.
- `window_close`/`window_kill` piden confirmación en el terminal (o `--yes`).
- Las claves API van por entorno (`api_key_env`), jamás en config.toml ni logs.
- Contenido malicioso en pantalla (prompt injection) es un riesgo inherente de agentes de visión: `dry_run` permite auditar el plan antes de ejecutar.

## Estado y limitaciones honestas

- Probado a fondo en **Hyprland 0.57.2 + Omarchy/CachyOS** (Wayland nativo, NVIDIA, dual monitor 1920×1080).
- Escalado fraccional de monitores: usa escala 1 (grim y las coords del puntero asumen layout 1:1). Sway/wlroots deberían funcionar (mismos protocolos); GNOME/KDE no (otro stack).
- El modo guía dibuja sobre una captura (no overlay en vivo).
- Voz: no incluida todavía (roadmap: STT local con whisper.cpp).

## Pruebas

```bash
python -m pytest tests/        # 56 unitarias (acciones, IPC, bucle, CLI, memoria, web, seguridad y logica auditadas)
dextera hands-test               # 6 pruebas reales seguras sobre tu escritorio
python tests/integration_grid.py # cuadricula 2x2 de ventanas exacta al pixel
```

Auditorias adversariales multi-agente aplicadas: ver `docs/auditoria/`.

## Roadmap, colaborar y apoyar

- **Roadmap** (`docs/ROADMAP.md`): adaptadores de manos por SO (GNOME/KDE
  Wayland, Windows, macOS, Android via scrcpy) sobre la misma API de `hands`.
- **Contribuir** (`CONTRIBUTING.md`): buscamos colaboradores y maintainers,
  sobre todo para Windows/macOS, CI y politicas de decision con evidencia real.
- **Apoyar**: `github.com/sponsors/bitupx00` — el financiamiento va a los
  adaptadores multi-OS y CI con escritorio real. Todo sigue siendo MIT.

## Licencia

MIT — Bitupx 2026. Hecho en Omarchy, con cariño y adaptadores para todo.
