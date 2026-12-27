# Contributing to Dextera / Contribuir a Dextera

🇬🇧 English first / Español abajo.

## English
Thanks for your interest. Dextera is open source (MIT) and is looking for
collaborators, maintainers and funding to become the reference autonomous
desktop agent on Linux and beyond.

**Ways to help**
- **Hands adapters** for GNOME/KDE Wayland, Windows and macOS (`docs/ROADMAP.md`):
  implement the API in `src/dextera/hands/api.py` — issue template "New hands adapter".
- **Brains**: new providers or CLI-agent adapters, with tests.
- **Consciousness**: improve the decision policies (`brain/providers/base.py`)
  with evidence from real sessions (logs + post-mortem).
- **Testing**: more `hands` coverage on real compositors, GitHub Actions CI.
- **Demos**: record Dextera using another app or game and document the post-mortem.
- **HUD/UX**: the control bar and the live guide overlay.

**Becoming a maintainer / collaborator**: open 2–3 good PRs, then ask in a
Discussion; the owner sends the GitHub collaborator invitation. We especially
want Windows/macOS maintainers.

**Repo rules**
- Every change with tests (`python -m pytest tests/ -q` must stay green).
- Verified patches: no silent `str.replace` in code; assert your matches.
- Security: destructive actions ask for confirmation; `--dry-run` touches nothing;
  keys only via environment. See `docs/auditoria/`.
- Document mistakes in `docs/postmortem-*.md`: failures are recorded here, not hidden.

**Funding**
If Dextera is useful to you or you believe in the vision, support via
GitHub Sponsors (**github.com/sponsors/bitupx00**) or PayPal:

[![PayPal](https://www.paypalobjects.com/en_US/i/btn/btn_donate_LG.gif)](https://paypal.me/MBitupx)

Funds go to: Windows/macOS adapters, CI with a real desktop, and maintainer time.
All code stays MIT.

## Español
Gracias por tu interés. Dextera es open source (MIT) y busca colaboradores,
maintainers y financiamiento para ser el agente de escritorio autónomo de
referencia en Linux y más allá.

**Formas de ayudar**
- **Adaptadores de manos** para GNOME/KDE Wayland, Windows y macOS (`docs/ROADMAP.md`):
  implementa la API de `src/dextera/hands/api.py` — plantilla de issue "New hands adapter".
- **Cerebros**: proveedores o adaptadores de agentes CLI nuevos, con tests.
- **Consciencia**: mejorar las políticas de decisión con evidencia de sesiones reales.
- **Pruebas**: más cobertura de `hands` con compositor real, CI en GitHub Actions.
- **Demos**: graba a Dextera usando otra app o juego y documenta el post-mortem.
- **HUD/UX**: la barra de control y el overlay de guía en vivo.

**Ser colaborador/maintainer**: abre 2–3 buenos PRs y pídelo en una Discussion;
el dueño envía la invitación de colaborador en GitHub. Queremos sobre todo
maintainers para Windows/macOS.

**Reglas del repo**
- Todo cambio con tests (`python -m pytest tests/ -q` en verde).
- Parches verificados: nada de `str.replace` silencioso; asserts en los parches.
- Seguridad: acciones destructivas piden confirmación; `--dry-run` no toca nada;
  claves solo por entorno. Ver `docs/auditoria/`.
- Documenta los errores en `docs/postmortem-*.md`: aquí los fallos se registran, no se esconden.

**Financiamiento**
Si Dextera te sirve o crees en la visión, apoya en GitHub Sponsors
(**github.com/sponsors/bitupx00**) o PayPal:

[![PayPal](https://www.paypalobjects.com/en_US/i/btn/btn_donate_LG.gif)](https://paypal.me/MBitupx)

Los fondos van a: adaptadores Windows/macOS, CI con escritorio real y tiempo de
maintainers. Todo el código sigue siendo MIT.

## Contact / Contacto
Issues y Discussions del repo, o X: @bitupx00.
