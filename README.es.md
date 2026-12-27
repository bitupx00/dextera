<p align="center">
  <img src="docs/assets/dextera-avatar.png" alt="Dextera" width="128">
</p>
<h1 align="center">Dextera</h1>
<p align="center"><strong>Hermosas manos para tu escritorio.</strong></p>
<p align="center">Un agente de escritorio autónomo que ve, razona y actúa — en Hyprland/Wayland, con cualquier modelo de IA o agente CLI.<br><sub>Escrito en Rust: manos Wayland nativas, un solo binario, sin runtime de Python.</sub></p>

<p align="center">
  <a href="LICENSE"><img alt="Licencia: MIT" src="docs/assets/badges/licencia-mit.svg"></a>
  <img alt="Tests" src="docs/assets/badges/tests-es.svg">
  <img alt="Rust" src="docs/assets/badges/rust.svg">
  <img alt="Tests" src="docs/assets/badges/tests-rust.svg">
  <img alt="Compositor" src="docs/assets/badges/hyprland.svg">
  <img alt="Cerebros" src="docs/assets/badges/brains-es.svg">
  <a href="README.md"><img alt="English" src="docs/assets/badges/readme-en.svg"></a>
</p>

<p align="center">
  <img src="docs/assets/dashboard.png" alt="Panel de Dextera: estado en vivo, controles, actividad, lecciones e instrucciones" width="820">
</p>
<p align="center"><sub>El panel de Dextera — estado en vivo, pausa/detener, actividad, lecciones y notas del agente, y una caja para instruirlo mientras trabaja.</sub></p>

---

## Por qué

La mayoría de los agentes "computer-use" son servicios en la nube que capturan tu pantalla y la envían a otro lado. **Dextera es lo contrario**: corre por completo en tu máquina, maneja tu compositor de forma nativa (sin root) y te deja conectar **cualquier** cerebro — un modelo de frontera, un modelo local en Ollama, o tu propio agente CLI.

| | |
|---|---|
| 🧠 **Cualquier cerebro** | Endpoints OpenAI-compatible (GLM, OpenRouter, vLLM, LM Studio), Anthropic, Gemini, Ollama local, o cualquier agente CLI (Hermes, OpenClaw, Claude Code, Codex, tu script). |
| ✋ **Manos reales** | Puntero y teclado virtuales por protocolos de Wayland, manejo completo de ventanas por IPC de Hyprland (la API clásica y la nueva en Lua). |
| 🧭 **Consciente, no guionado** | Planea con prerrequisitos (recoge madera *antes* de construir), verifica antes de comprometer, pausa apps en tiempo real mientras piensa, lee el reloj del propio programa, prioriza lo crítico y sabe cuándo parar. |
| 📈 **Se automejora** | Lecciones persistentes, notas de trabajo, reflexión al terminar, supervisor en vivo que inyecta correcciones, investigación web propia y manuales por app que él mismo escribe. |
| 🎯 **Clics con fundamento** | Una rejilla de coordenadas etiquetada (Set-of-Mark) sobre cada captura: el modelo lee coordenadas reales de pantalla. |
| 🛡️ **Seguro por defecto** | `--dry-run` no toca nada, lo destructivo pregunta primero, `--target-app` evita clicar fuera de la app, capturas en un directorio privado 0700. |
| 🖥️ **Un panel de verdad** | Estado en vivo, pausa/detener, actividad, lecciones y notas, y una caja para instruir al agente en marcha. Atajos globales F1/F2/F3. |

## Instalación

**Desde fuente (Rust, recomendado):**

```bash
sudo pacman -S --needed rust wayland xkbcommon   # o los equivalentes de tu distro
git clone https://github.com/bitupx00/dextera && cd dextera
cargo build --release
install -m755 target/release/dextera target/release/hands-test ~/.local/bin/
dextera doctor && dextera hands-test             # pruebas reales en tu escritorio
```

Sin root, sin Python, sin `wtype`/`grim`: el puntero, el teclado y la captura hablan Wayland de forma nativa (`zwlr_virtual_pointer`, `zwp_virtual_keyboard`, `zwlr_screencopy`) y Hyprland se maneja por su socket IPC.

La implementación original en Python vive en `src/dextera/` como referencia auditada (mismos archivos de memoria, mismo comportamiento) — ver *Estado*.

## Inicio rápido

```toml
# ~/.config/dextera/config.toml — la clave API siempre viene del entorno
[provider]
kind = "openai-compatible"
model = "glm-5.4"                   # o cualquier modelo con visión que tengas
base_url = "https://api.z.ai/api/paas/v4"
api_key_env = "Z_AI_API_KEY"
```

```bash
export Z_AI_API_KEY=...
dextera ui &                                   # panel
dextera autonomous "Abre Firefox y busca Hyprland" --target-app firefox
```

Más comandos:

```bash
dextera run "..." --dry-run            # solo planifica, no toca nada
dextera ask "¿cuántas ventanas hay abiertas?"
dextera guide "encierra en un círculo el botón de cerrar"  # captura anotada flotante
dextera windows · dextera doctor · dextera hands-test
```

<details>
<summary><strong>Otros cerebros</strong> (Anthropic, Gemini, Ollama, tu agente CLI)</summary>

```toml
# Anthropic / Gemini / Ollama
kind = "anthropic"   model = "claude-sonnet-4-5"   api_key_env = "ANTHROPIC_API_KEY"
kind = "gemini"      model = "gemini-2.5-flash"    api_key_env = "GEMINI_API_KEY"
kind = "ollama"      model = "qwen2.5vl:7b"        base_url  = "http://127.0.0.1:11434/v1"

# Cualquier agente CLI: {prompt} recibe la tarea + contexto, {screenshot} la ruta de la imagen.
# Solo debe imprimir un JSON de acción por stdout.
kind = "agent_cli"
command = "hermes -p {prompt}"        # o: openclaw agent --message {prompt}
```

</details>

## Cómo funciona

```mermaid
flowchart LR
  S[grim captura<br/>+ rejilla de coords] --> B{Cerebro<br/>modelo o agente CLI}
  M[(Lecciones · Notas<br/>Manuales de app)] --> B
  B -->|una acción JSON| L[Bucle<br/>verifica · HUD · guard de app]
  L --> H[Manos<br/>puntero · teclado · ventanas]
  H --> S
  L -->|eventos| U[Panel<br/>estado · feed · controles]
  U -->|pausa / detener / instruir| M
  W[Supervisor<br/>auditoría en vivo] -->|correcciones| M
  R[web_search / web_read] --> B
```

Cada turno el cerebro devuelve **una** acción — `click`, `type`, `key`, `window_move`, `web_search`, `save_knowledge`, `done`… El bucle la ejecuta solo si la app objetivo está delante, verifica el efecto en la siguiente captura y registra un evento para el panel. El esquema completo está en `crates/dextera-brain/src/actions.rs`.

<details>
<summary><strong>Política de decisión</strong> (qué significa "consciente" aquí)</summary>

El system prompt codifica reglas ganadas en sesiones reales:

1. Lee toda la pantalla antes de actuar; los avisos suelen decir qué falta.
2. Un botón gris es un requisito pendiente — búscalo (modo, selección, confirmación).
3. Pasa el cursor para leer tooltips si dudas.
4. Usa la ayuda / asistente de aprendizaje de la app.
5. ¿Perdido? Vuelve atrás o Escape. ¿Cargando? Espera, no clickes.
6. Nunca repitas un clic sin efecto; cambia de estrategia y deja una nota.
7. Deja notas (campo `note`): memoria de trabajo entre turnos.
8. Razona sobre los valores por defecto; no los aceptes a ciegas.
9. Planea con prerrequisitos antes de actuar.
10. Antes de construir/crear, pregúntate qué consume y si lo tienes.
11. Verifica contra la lista *completa* de necesidades antes de algo irreversible.
12. En entornos en tiempo real, pausa mientras deliberas; reanuda solo para ejecutar.
13. Conoce la app primero: investígala y guarda un manual con `save_knowledge`.
14. Regla de parada: máximo 8 tiradas al azar, luego acepta la mejor.
15. Las coordenadas salen de la rejilla, tal cual.
16. Identifica el reloj *del programa*; ignora los widgets del sistema.
17. Necesidades críticas primero (comida, abrigo, salud) antes que infraestructura.

</details>

<details>
<summary><strong>Seguridad</strong> (modelo de amenazas honesto)</summary>

- El cerebro ve **tu pantalla** y puede ejecutar comandos (`open`) y escribir. No dejes secretos a la vista; ejecutar comandos siempre pide confirmación.
- Las claves API viajan solo por el entorno (`api_key_env`) — nunca en archivos de config ni logs.
- Las capturas van a un directorio privado por sesión (0700) y se borran al terminar.
- Contenido malicioso en pantalla (prompt injection) es un riesgo inherente de los agentes de visión; `--dry-run` permite auditar el plan antes, y dry-run de verdad no toca nada.
- Dos auditorías adversariales (seguridad + lógica) aplicadas con tests de regresión — ver `docs/auditoria/`. Reportes: `SECURITY.md`.

</details>

## Estado

Probado a fondo en **Hyprland 0.57.2 + Omarchy/CachyOS** (Wayland, NVIDIA, dual 1920×1080). Sway y otros compositores wlroots deberían funcionar con los mismos protocolos; GNOME/KDE y Windows/macOS son adaptadores planeados (ver roadmap). Límites conocidos: escala de monitor 1; `guide` (captura anotada) aún solo en Python; sin voz aún. Hyprland ≥ 0.57 espera keycodes evdev en su teclado virtual — Dextera lo maneja solo.

Documentamos los fracasos con el mismo cuidado que los logros — las sesiones de RimWorld, colapsos incluidos, están en `docs/postmortem-rimworld.md`.

```bash
cargo test --workspace             # parser, rejilla, web, memoria
dextera hands-test                 # 6 pruebas reales en tu escritorio (puntero, teclado, ventanas, captura)
python -m pytest tests/            # suite legacy de Python (69) — referencia auditada
```

## Roadmap · Contribuir · Apoyar

- **Roadmap** — `guide` en Rust, overlay en vivo, adaptadores de manos por SO (GNOME/KDE Wayland, Windows, macOS, Android vía scrcpy) sobre la misma API de `hands`: `docs/ROADMAP.md`.
- **Contribuir** — buscamos colaboradores y maintainers, sobre todo Windows/macOS, CI y políticas de decisión con evidencia de sesiones reales: `CONTRIBUTING.md`.
- **Apoyar** — GitHub Sponsors o PayPal. Los fondos van a los adaptadores multi-OS y CI con escritorio real. Todo sigue siendo MIT.

<p align="center">
  <a href="https://github.com/sponsors/bitupx00"><img alt="GitHub Sponsors" src="docs/assets/badges/sponsor.svg"></a>
  <a href="https://paypal.me/MBitupx"><img alt="PayPal" src="docs/assets/paypal-donate.gif"></a>
</p>

## Licencia

MIT — Bitupx 2026. Hecho en Omarchy, con cariño y adaptadores para todo.
