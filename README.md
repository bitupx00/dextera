# Dextera

<img src="docs/assets/dextera-logo.png" alt="Dextera" width="150" align="right" />

**Beautiful hands for your desktop.**
An autonomous agent that *sees* your screen, *reasons* with the AI model of your choice and *touches* the desktop: clicks, typing, windows, workspaces. No root, 100% Wayland.

🇬🇧 English | 🇪🇸 [Español](README.es.md)

```
   ┌─────────┐    image    ┌──────────┐  action JSON   ┌─────────────┐
   │  EYES   │────────────>│  BRAIN   │───────────────>│    HANDS    │
   │  (grim) │             │ (any model│                │ (Wayland +  │
   └─────────┘             │  or agent)│                │  Hyprland)  │
        ^                   └──────────┘                └─────────────┘
        └────────────── verify ◄─────────────────────────────┘
```

## Why another desktop agent

- **Any brain**: GLM (z.ai), OpenRouter, OpenAI, Anthropic, Gemini, local Ollama… and **any CLI agent** (Hermes, OpenClaw, Claude Code, Codex, your own script) through the `agent_cli` adapter.
- **Real hands**: `zwlr_virtual_pointer_v1` virtual pointer (pywayland, no root), `wtype` keyboard, full window management through Hyprland IPC — supporting **both APIs** (classic dispatchers ≤0.56 and Lua `hl.dsp.*` ≥0.57).
- **Conscious, not scripted**: it plans with prerequisites (gather materials *before* building), verifies before committing, pauses real-time apps while it deliberates, reads the program's own clock, puts critical needs first, and has a stopping rule.
- **Self-improving**: persistent lessons, working notes, end-of-run reflection, a live supervisor that injects corrections, its own web research (`web_search`/`web_read`) and per-app manuals it writes for itself (`save_knowledge`).
- **Coordinate grid (Set-of-Mark)** drawn on every screenshot: the model reads real screen coordinates from labeled gridlines — no scale confusion.
- **Safe by default**: `--dry-run` never touches the desktop, destructive actions require confirmation, `--target-app` refuses to click when the app isn't in front.

## Install (Arch / Omarchy / CachyOS)

```bash
sudo pacman -S --needed grim wtype          # eyes and keyboard
git clone https://github.com/bitupx00/dextera && cd dextera
pip install -e '.[guide]'                   # guide mode needs Pillow
dextera doctor                              # environment diagnosis
dextera hands-test                          # safe 6-test integration run on your desktop
```

Other distros: install `grim`, `wtype`, Hyprland (or a wlroots compositor) and `pip install pywayland`.

## Configure your brain

`~/.config/dextera/config.toml` — the API key ALWAYS comes from the environment, never from the file:

```toml
[provider]
kind = "openai-compatible"            # any /chat/completions endpoint with vision
model = "glm-5.4"                     # GLM-5.4 grounds clicks with <16 px error
base_url = "https://api.z.ai/api/paas/v4"
api_key_env = "Z_AI_API_KEY"          # export Z_AI_API_KEY=...

# Alternatives:
# kind = "anthropic"     model = "claude-sonnet-4-5"      env: ANTHROPIC_API_KEY
# kind = "gemini"        model = "gemini-2.5-flash"       env: GEMINI_API_KEY
# kind = "ollama"        model = "qwen2.5vl:7b"           local, no key
# kind = "agent_cli"     command = "hermes -p {prompt}"   any CLI agent
# kind = "agent_cli"     command = "openclaw agent --message {prompt}"

[general]
max_turns = 12
confirm_destructive = true
```

## Usage

```bash
dextera run "Open kate and type hello world"     # act on the desktop (with verification)
dextera run --dry-run "..."                       # plan only, touch nothing
dextera run --target-app kate "..."               # never clicks outside the app
dextera ask "how many windows are open?"          # look and answer only
dextera guide "circle the X button"               # annotated floating screenshot (mpv)
dextera windows                                   # list windows as Dextera sees them
dextera doctor                                    # diagnosis
dextera hands-test                                # 6 safe real tests
```

## Autonomous system (agent + supervisor + memory + HUD)

```bash
dextera autonomous "goal in natural language"     # agent + supervisor in one process
dextera hud                                       # floating control bar at the top
```

- **Self-improvement memory**: persistent lessons (`~/.config/dextera/lessons.json`, reloaded every turn) + the model's working notes (`note` field) + per-app manuals (`~/.config/dextera/apps/`, auto-injected when the task mentions the app).
- **Live supervisor** (`dextera watch` or inside `autonomous`): audits the screen every N seconds and, if it sees you stuck, injects the correction for the very next turn.
- **Reflection**: at the end of each run it extracts lessons from its own failures.
- **Web research**: `web_search` / `web_read` actions (game wikis, Wikipedia, any page) — if it doesn't know something, it looks it up.
- **HUD**: status/turn/goal, Pause, Stop, live instructions (type → the agent reads it next turn) and a lesson viewer. Global Hyprland hotkeys: **F1 help · F2 pause/resume · F3 stop**.

## How it works (perceive → decide → act → verify)

1. **See**: `grim` captures the app region; a labeled coordinate grid is drawn on top.
2. **Decide**: the brain gets the screenshot + open windows + lessons + notes + history and returns ONE JSON action (`click`, `type`, `key`, `window_move`, `web_search`, `save_knowledge`, `done`…).
3. **Act**: `dextera.hands` executes with the virtual pointer / wtype / Hyprland IPC — only if the target app is in front.
4. **Verify**: new screenshot; the brain decides whether the effect happened or corrects.

Full action schema: `src/dextera/brain/actions.py` — the model is asked for **JSON only**; the parser tolerates markdown fences, surrounding text and sloppy JSON.

## Brain = your CLI agent (Hermes, OpenClaw, …)

```toml
[provider]
kind = "agent_cli"
command = "hermes -p {prompt}"           # or: openclaw agent --message {prompt}
```

`{prompt}` receives the task + history + window list; `{screenshot}` is the path of the current image. Your agent only has to print an action JSON on stdout (plain text works too: Dextera extracts the first JSON).

## Architecture

```
src/dextera/
├── hands/            # THE HANDS (no AI, 100% deterministic)
│   ├── pointer.py    #   zwlr_virtual_pointer_v1 via pywayland (move/click/scroll/drag)
│   ├── keyboard.py   #   wtype: text and combos (ctrl+s, super+Return…)
│   ├── hyprland.py   #   IPC: JSON queries + Lua dispatch (0.57+) and classic (0.56-)
│   ├── screen.py     #   grim (full/region)
│   └── api.py        #   high-level API = the brain's action vocabulary
├── brain/            # THE BRAIN (pluggable)
│   ├── providers/    #   openai-compatible | anthropic | gemini | ollama | agent_cli
│   ├── actions.py    #   schema + tolerant JSON action parser
│   ├── memory.py     #   lessons, notes, per-app knowledge
│   ├── web.py        #   search + page reading for the agent
│   └── loop.py       #   grid overlay, HUD hooks, target guard, verification loop
├── supervisor.py     # live auditor that injects corrections
├── hud.py            # floating control bar (pause/stop/instructions)
├── guide.py          # guide mode: annotated floating screenshot
├── doctor.py         # environment diagnosis
└── cli.py            # dextera run|autonomous|watch|hud|ask|guide|doctor|hands-test|windows
```

## Security (honest threat model)

- The brain sees YOUR SCREEN and can run commands (`open`) and type text: **don't leave secrets visible** and keep `confirm_destructive = true` (running commands always asks).
- `window_close` / `window_kill` ask for confirmation in the terminal (or `--yes`).
- API keys travel only through the environment (`api_key_env`), never in config.toml or logs.
- Screenshots are written to a private 0700 per-session directory and deleted afterwards.
- Malicious on-screen content (prompt injection) is an inherent risk of vision agents: `--dry-run` lets you audit the plan first — and dry-run truly touches nothing.
- Two adversarial audits (security + logic) were applied: see `docs/auditoria/`.

## Honest status and limitations

- Thoroughly tested on **Hyprland 0.57.2 + Omarchy/CachyOS** (native Wayland, NVIDIA, dual 1920×1080).
- Fractional monitor scaling: use scale 1 (grim and pointer coordinates assume a 1:1 layout). Sway/wlroots should work (same protocols); GNOME/KDE need a different stack (see roadmap).
- Guide mode draws on a screenshot (no live overlay yet).
- Voice: not included yet (roadmap: local STT with whisper.cpp).
- Game demos are hard: our RimWorld runs are documented honestly, failures included, in `docs/postmortem-rimworld.md`.

## Tests

```bash
python -m pytest tests/          # 62 unit tests (actions, IPC, loop, CLI, memory, web, security, logic, HUD/guard)
dextera hands-test               # 6 safe real tests on your desktop
python tests/integration_grid.py # pixel-exact 2x2 window grid
```

## Roadmap, contribute, support

- **Roadmap** (`docs/ROADMAP.md`): per-OS hands adapters (GNOME/KDE Wayland, Windows, macOS, Android via scrcpy) on the same `hands` API.
- **Contribute** (`CONTRIBUTING.md`): we're looking for collaborators and maintainers — especially Windows/macOS adapters, CI, and decision policies backed by real-session evidence.
- **Support**: GitHub Sponsors (`github.com/sponsors/bitupx00`) or PayPal — funds go to the multi-OS adapters and real-desktop CI. Everything stays MIT.

[![PayPal](https://www.paypalobjects.com/en_US/i/btn/btn_donate_LG.gif)](https://paypal.me/MBitupx)

## License

MIT — Bitupx 2026. Built on Omarchy, with care and adapters for everything.
