<p align="center">
  <img src="docs/assets/dextera-avatar.png" alt="Dextera" width="128">
</p>
<h1 align="center">Dextera</h1>
<p align="center"><strong>Beautiful hands for your desktop.</strong></p>
<p align="center">An autonomous desktop agent that sees, reasons and acts — on Hyprland/Wayland, with any AI model or CLI agent.<br><sub>Written in Rust: native Wayland hands, one static binary, no Python runtime.</sub></p>

<p align="center">
  <a href="LICENSE"><img alt="License: MIT" src="docs/assets/badges/license-mit.svg"></a>
  <img alt="Tests" src="docs/assets/badges/tests-en.svg">
  <img alt="Rust" src="docs/assets/badges/rust.svg">
  <img alt="Tests" src="docs/assets/badges/tests-rust.svg">
  <img alt="Compositor" src="docs/assets/badges/hyprland.svg">
  <img alt="Brains" src="docs/assets/badges/brains-en.svg">
  <a href="README.es.md"><img alt="Español" src="docs/assets/badges/readme-es.svg"></a>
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

**From source (Rust, recommended):**

```bash
sudo pacman -S --needed rust wayland xkbcommon   # or your distro's equivalents
git clone https://github.com/bitupx00/dextera && cd dextera
cargo build --release
install -m755 target/release/dextera target/release/hands-test ~/.local/bin/
dextera doctor && dextera hands-test             # real tests on your desktop
```

No root, no Python, no `wtype`/`grim`: the pointer, keyboard and screen capture speak Wayland natively (`zwlr_virtual_pointer`, `zwp_virtual_keyboard`, `zwlr_screencopy`) and Hyprland is driven over its IPC socket.

The original Python implementation lives in `src/dextera/` as the audited reference (same memory files, same behaviour) — see *Status*.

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
dextera ui &                                   # dashboard (Rust binary, assets embedded)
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

Every turn the brain returns **one** action — `click`, `type`, `key`, `window_move`, `web_search`, `save_knowledge`, `done`… The loop executes it only if the target app is in front, verifies the effect on the next screenshot, and records an event for the dashboard. The full schema lives in `crates/dextera-brain/src/actions.rs`.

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

Thoroughly tested on **Hyprland 0.57.2 + Omarchy/CachyOS** (Wayland, NVIDIA, dual 1920×1080). Sway and other wlroots compositors should work with the same protocols; GNOME/KDE and Windows/macOS are planned adapters (see roadmap). Known limits: monitor scale 1; `guide` (annotated screenshot) is still Python-only; no voice yet. Hyprland ≥ 0.57 expects evdev keycodes for its virtual keyboard — Dextera handles this automatically.

We document our failures as carefully as our wins — the RimWorld sessions, collapses included, are in `docs/postmortem-rimworld.md`.

```bash
cargo test --workspace             # parser, policy grid, web, memory
dextera hands-test                 # 6 real tests on your desktop (pointer, keyboard, windows, capture)
python -m pytest tests/            # legacy Python suite (69) — kept as the audited reference
```

## Roadmap · Contribute · Support

- **Roadmap** — `guide` in Rust, live overlay, per-OS hands adapters (GNOME/KDE Wayland, Windows, macOS, Android via scrcpy) on the same `hands` API: `docs/ROADMAP.md`.
- **Contribute** — we're looking for collaborators and maintainers, especially Windows/macOS, CI and decision policies backed by real sessions: `CONTRIBUTING.md`.
- **Support** — GitHub Sponsors or PayPal. Funds go to the multi-OS adapters and real-desktop CI. Everything stays MIT.

<p align="center">
  <a href="https://github.com/sponsors/bitupx00"><img alt="GitHub Sponsors" src="docs/assets/badges/sponsor.svg"></a>
  <a href="https://paypal.me/MBitupx"><img alt="PayPal" src="docs/assets/paypal-donate.gif"></a>
</p>

## License

MIT — Bitupx 2026. Built on Omarchy, with care and adapters for everything.

<p align="center"><sub>Logo and emblem by Bitupx. Dextera is not affiliated with any AI provider.</sub></p>
