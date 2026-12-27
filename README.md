<p align="center">
  <img src="docs/assets/dextera-avatar.png" alt="Dextera" width="128">
</p>
<h1 align="center">Dextera</h1>
<p align="center"><strong>Beautiful hands for your desktop.</strong></p>
<p align="center">An autonomous desktop agent that sees, reasons and acts — on Hyprland/Wayland, with any AI model or CLI agent.</p>

<p align="center">
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-c9a961.svg"></a>
  <img alt="Tests" src="https://img.shields.io/badge/tests-69%20passing-5cbf7a.svg">
  <img alt="Python" src="https://img.shields.io/badge/python-3.11%2B-3776ab.svg">
  <img alt="Compositor" src="https://img.shields.io/badge/Hyprland-0.56%20%7C%200.57%2B-48b8c8.svg">
  <img alt="Brains" src="https://img.shields.io/badge/brain-any%20OpenAI--compatible%20%7C%20Claude%20%7C%20Gemini%20%7C%20Ollama%20%7C%20CLI%20agent-8da2c0.svg">
  <a href="README.es.md"><img alt="Español" src="https://img.shields.io/badge/LEEME-en%20espa%C3%B1ol-e0c17f.svg"></a>
</p>

<p align="center">
  <img src="docs/assets/dashboard.png" alt="Dextera dashboard: live status, controls, activity feed, lessons and live instructions" width="820">
</p>
<p align="center"><sub>The Dextera dashboard — live status, pause/stop, activity feed, the agent's lessons and notes, and a box to instruct it mid-run.</sub></p>

---

## Why

Most "computer-use" agents are cloud services that screenshot your desktop and send it somewhere. **Dextera is the opposite**: it runs entirely on your machine, drives your compositor natively (no root), and lets you plug in **any** brain — a frontier model, a local Ollama model, or your own CLI agent.

| | |
|---|---|
| 🧠 **Any brain** | OpenAI-compatible endpoints (GLM, OpenRouter, vLLM, LM Studio), Anthropic, Gemini, local Ollama, or any CLI agent (Hermes, OpenClaw, Claude Code, Codex, your script). |
| ✋ **Real hands** | Virtual pointer and keyboard via Wayland protocols, full window management over Hyprland IPC (both the classic and the new Lua API). |
| 🧭 **Conscious, not scripted** | It plans with prerequisites (gather wood *before* building), verifies before committing, pauses real-time apps while deliberating, reads the program's own clock, puts critical needs first, and knows when to stop. |
| 📈 **Self-improving** | Persistent lessons, working notes, end-of-run reflection, a live supervisor that injects corrections, its own web research, and per-app manuals it writes for itself. |
| 🎯 **Grounded clicks** | A labeled coordinate grid (Set-of-Mark) is drawn on every screenshot, so the model reads real screen coordinates. |
| 🛡️ **Safe by default** | `--dry-run` touches nothing, destructive actions ask first, `--target-app` refuses to click outside the target window, screenshots live in a private 0700 dir. |
| 🖥️ **A real dashboard** | Live status, pause/stop, activity feed, lessons and notes, and a box to instruct the agent mid-run. Global hotkeys F1/F2/F3. |

## Install

Arch / Omarchy / CachyOS:

```bash
sudo pacman -S --needed grim wtype
git clone https://github.com/bitupx00/dextera && cd dextera
pip install -e '.[guide]'
dextera doctor && dextera hands-test
```

Other distros: install `grim`, `wtype`, Hyprland (or any wlroots compositor) and `pip install pywayland`.

## Quick start

```toml
# ~/.config/dextera/config.toml — the API key always comes from the environment
[provider]
kind = "openai-compatible"
model = "glm-5.4"                   # or any vision model you have
base_url = "https://api.z.ai/api/paas/v4"
api_key_env = "Z_AI_API_KEY"
```

```bash
export Z_AI_API_KEY=...
dextera ui &                                   # dashboard
dextera autonomous "Open Firefox and search for Hyprland" --target-app firefox
```

More commands:

```bash
dextera run "..." --dry-run            # plan only, touch nothing
dextera ask "how many windows are open?"
dextera guide "circle the close button" # annotated floating screenshot
dextera windows · dextera doctor · dextera hands-test
```

<details>
<summary><strong>Other brains</strong> (Anthropic, Gemini, Ollama, your CLI agent)</summary>

```toml
# Anthropic / Gemini / Ollama
kind = "anthropic"   model = "claude-sonnet-4-5"   api_key_env = "ANTHROPIC_API_KEY"
kind = "gemini"      model = "gemini-2.5-flash"    api_key_env = "GEMINI_API_KEY"
kind = "ollama"      model = "qwen2.5vl:7b"        base_url  = "http://127.0.0.1:11434/v1"

# Any CLI agent: {prompt} gets the task + context, {screenshot} the image path.
# It only has to print one action JSON on stdout.
kind = "agent_cli"
command = "hermes -p {prompt}"        # or: openclaw agent --message {prompt}
```

</details>

## How it works

```mermaid
flowchart LR
  S[grim capture<br/>+ coordinate grid] --> B{Brain<br/>model or CLI agent}
  M[(Lessons · Notes<br/>App manuals)] --> B
  B -->|one JSON action| L[Loop<br/>verify · HUD hooks · target guard]
  L --> H[Hands<br/>pointer · keyboard · windows]
  H --> S
  L -->|events| U[Dashboard<br/>status · feed · controls]
  U -->|pause / stop / instruct| M
  W[Supervisor<br/>live audit] -->|corrections| M
  R[web_search / web_read] --> B
```

Every turn the brain returns **one** action — `click`, `type`, `key`, `window_move`, `web_search`, `save_knowledge`, `done`… The loop executes it only if the target app is in front, verifies the effect on the next screenshot, and records an event for the dashboard. The full schema lives in `src/dextera/brain/actions.py`.

<details>
<summary><strong>Decision policy</strong> (what "conscious" means here)</summary>

The system prompt encodes rules that were each earned in real sessions:

1. Read the whole screen before acting; banners usually say exactly what is missing.
2. A grey button means a pending requirement — find it (mode, selection, confirmation).
3. Hover to read tooltips when unsure.
4. Use in-app help / learning assistants.
5. Lost? Go back or press Escape. Loading? Wait, don't click.
6. Never repeat a click that had no effect; change strategy and leave a note.
7. Leave notes (`note` field) — working memory across turns.
8. Reason about defaults; don't accept them blindly.
9. Plan with prerequisites before acting.
10. Before building/creating, ask what it consumes and whether you have it.
11. Verify against the *complete* list of needs before irreversible choices.
12. In real-time environments, pause while deliberating; resume only to execute.
13. Know the app first: research it and save a manual with `save_knowledge`.
14. Stopping rule: at most 8 random re-rolls, then take the best seen.
15. Coordinates come from the grid, as-is.
16. Identify the *program's* clock; ignore system widgets.
17. Critical needs first (food, warmth, health) over infrastructure.

</details>

<details>
<summary><strong>Security</strong> (honest threat model)</summary>

- The brain sees **your screen** and can run commands (`open`) and type. Don't leave secrets visible; running commands always asks for confirmation.
- API keys travel only through the environment (`api_key_env`) — never in config files or logs.
- Screenshots are written to a private per-session directory (0700) and deleted afterwards.
- Malicious on-screen content (prompt injection) is an inherent risk of vision agents; `--dry-run` lets you audit a plan first, and dry-run truly touches nothing.
- Two adversarial audits (security + logic) were applied with regression tests — see `docs/auditoria/`. Security reports: `SECURITY.md`.

</details>

## Status

Thoroughly tested on **Hyprland 0.57.2 + Omarchy/CachyOS** (Wayland, NVIDIA, dual 1920×1080). Sway and other wlroots compositors should work with the same protocols; GNOME/KDE and Windows/macOS are planned adapters (see roadmap). Known limits: monitor scale 1; guide mode draws on a screenshot (live overlay pending); no voice yet.

We document our failures as carefully as our wins — the RimWorld sessions, collapses included, are in `docs/postmortem-rimworld.md`.

```bash
python -m pytest tests/            # 69 unit tests
dextera hands-test                 # 6 safe real tests on your desktop
python tests/integration_grid.py   # pixel-exact 2×2 window grid
```

## Roadmap · Contribute · Support

- **Roadmap** — per-OS hands adapters (GNOME/KDE Wayland, Windows, macOS, Android via scrcpy) on the same `hands` API: `docs/ROADMAP.md`.
- **Contribute** — we're looking for collaborators and maintainers, especially Windows/macOS, CI and decision policies backed by real sessions: `CONTRIBUTING.md`.
- **Support** — GitHub Sponsors or PayPal. Funds go to the multi-OS adapters and real-desktop CI. Everything stays MIT.

<p align="center">
  <a href="https://github.com/sponsors/bitupx00"><img alt="GitHub Sponsors" src="https://img.shields.io/badge/sponsor-bitupx00-e0c17f?logo=github-sponsors"></a>
  <a href="https://paypal.me/MBitupx"><img alt="PayPal" src="https://www.paypalobjects.com/en_US/i/btn/btn_donate_LG.gif"></a>
</p>

## License

MIT — Bitupx 2026. Built on Omarchy, with care and adapters for everything.
