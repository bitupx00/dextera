# Contribuir a Dextera

Gracias por tu interes. Dextera es un proyecto abierto (MIT) y busca
colaboradores, maintainers y financiacion para convertirse en el agente de
escritorio autonomo de referencia en Linux y mas alla.

## Formas de ayudar

- **Adaptadores de manos** para GNOME/KDE Wayland, Windows y macOS (ver
  `docs/ROADMAP.md`): implementar la API de `dextera/hands/api.py`.
- **Cerebros**: nuevos proveedores o adaptadores de agentes CLI con tests.
- **Consciencia**: mejorar las politicas de decision (`brain/providers/base.py`)
  con evidencia de sesiones reales (logs + post-mortem).
- **Pruebas**: mas cobertura de `hands` con compositor real, CI en GitHub Actions.
- **Demos**: graba a Dextera usando otra app o juego y documenta el post-mortem.
- **HUD/UX**: la barra de control y el overlay de guia en vivo.

## Reglas del repo

- Todo cambio con tests (`python -m pytest tests/ -q` debe quedar verde).
- Parches verificados: ningun `str.replace` silencioso en codigo; asserts.
- Seguridad: acciones destructivas pasan por confirmacion; `--dry-run` no toca
  el escritorio; las claves solo por entorno. Ver `docs/auditoria/`.
- Documenta los errores en `docs/postmortem-*.md`: aqui los fallos se registran,
  no se esconden.

## Financiamiento

Si Dextera te sirve o crees en la vision, puedes apoyar en
**github.com/sponsors/bitupx00** (o escribenos para patrocinio/consultoria).
El financiamiento va a: adaptadores Windows/macOS, CI con escritorio real,
y tiempo dedicion de mainteners. Todo el codigo sigue siendo MIT.

## Contacto

Issues y discusiones del repo, o X: @bitupx00.
