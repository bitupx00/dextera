# Changelog

All notable changes to Dextera are documented here. Format loosely follows
Keep a Changelog; versions follow SemVer once `1.0.0` lands.

## [0.1.0] — 2026-12-27

First public release (Python). Born as "manos", renamed Deft, finally **Dextera**.

### Added
- Hands: `zwlr_virtual_pointer_v1` virtual pointer (pywayland), `wtype` keyboard,
  Hyprland IPC with both classic dispatchers (≤0.56) and Lua `hl.dsp.*` (≥0.57),
  grim capture, pixel-exact window grid, `ensure_front` target guard.
- Brains: OpenAI-compatible (GLM-5.4 validated), Anthropic, Gemini, Ollama,
  `agent_cli` adapter for any CLI agent (Hermes, OpenClaw, Claude, Codex).
- Consciousness: 17-rule decision policy (prerequisites planning, verify before
  committing, pause while deliberating, program clock, critical needs first,
  stopping rule), Set-of-Mark coordinate grid, robust JSON action parser.
- Self-improvement: persistent lessons, working notes, end-of-run reflection,
  live supervisor (`dextera watch`), web research (`web_search`/`web_read`),
  per-app manuals (`save_knowledge`).
- Dashboard: local web UI (status, feed, pause/stop, lessons/notes, live
  instructions) in a pinned app window; global hotkeys F1/F2/F3.
- Commands: `run`, `autonomous`, `watch`, `ui`/`hud`, `ask`, `guide`, `doctor`,
  `hands-test`, `windows`; `--dry-run`, `--target-app`, `--region`.
- Safety: confirmation gate for `open`/`window_close`, true dry-run, private
  0700 screenshot dirs, env-only API keys; adversarial audits (SEC-01..04,
  LOG-01..10) with regression tests — `docs/auditoria/`.
- Docs: bilingual README (EN default / ES), roadmap, contributing, security
  policy, honest post-mortems of the RimWorld sessions.

[0.1.0]: https://github.com/bitupx00/dextera/releases/tag/v0.1.0
