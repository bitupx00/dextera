# Security Policy / Política de seguridad

## Supported versions / Versiones con soporte

| Version | Supported |
| ------- | --------- |
| latest `main` | ✅ |
| older commits | ❌ |

## Reporting a vulnerability / Cómo reportar una vulnerabilidad

- **Do not open a public issue** for exploitable problems.
- Use GitHub **Private vulnerability reporting** (Security tab → "Report a vulnerability") or write to the maintainer via the profile listed in `CONTRIBUTING.md`.
- We aim to acknowledge within 72 h and ship a fix or mitigation within 14 days.

- **No abras un issue público** para problemas explotables.
- Usa el **reporte privado de vulnerabilidades** de GitHub (pestaña Security) o contacta al maintainer vía el perfil indicado en `CONTRIBUTING.md`.
- Buscamos responder en 72 h y publicar un fix o mitigación en 14 días.

## Threat model notes / Notas del modelo de amenazas

Dextera gives an AI model control of your pointer, keyboard and windows and
can run shell commands (`open`, always behind a confirmation). The inherent
risks — prompt injection via on-screen content, accidental destructive actions,
secrets visible on screen — are documented in the README ("Security") and
mitigated by `--dry-run`, `--target-app`, confirmation gates, environment-only
API keys and private per-session screenshot directories. Past audits and their
regression tests: `docs/auditoria/`.

Dextera le da a un modelo de IA el control de tu puntero, teclado y ventanas y
puede ejecutar comandos (`open`, siempre con confirmación). Los riesgos
inherentes — prompt injection vía contenido en pantalla, acciones destructivas
accidentales, secretos visibles — están documentados en el README
("Seguridad") y mitigados con `--dry-run`, `--target-app`, confirmaciones,
claves solo por entorno y capturas en directorios privados. Auditorías previas
y sus tests: `docs/auditoria/`.
