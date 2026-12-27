# Auditoria adversarial — Dextera (seguridad)

Metodologia: multi-agente (auditor de seguridad de solo lectura) + verificacion
adversarial propia de cada hallazgo + correccion con TDD inverso (test que
reproduce, luego fix). Auditoria sobre el commit 93a50bb (repo "manos",
renombrado luego a Dextera); hallazgos re-verificados contra el codigo actual.

## Corregidos

| ID | Sev | Resumen | Fix |
|----|-----|---------|-----|
| SEC-01 | alta | `open` ejecutaba comandos sh -c sin confirmacion (el README ofrecia `confirm_destructive` pero el gate solo cubria `window_close`). Canal directo de un prompt injection. | `open` agnadio a DESTRUCTIVE + gate `_destructive_check` en `open_app`; el usuario confirma "ejecutar comando: X". Tests: `test_open_app_pide_confirmacion`, `test_open_app_ejecuta_si_se_confirma`. |
| SEC-02 | alta | `--dry-run` solo suprimia type/key/open: los clicks, drags y operaciones de ventanas se ejecutaban FISICAMENTE (verificado por el auditor con stubs). | Helper `_dry()` consultado al inicio de TODOS los mutadores de HandsAPI. Tests: `test_dry_run_suprime_clicks_y_ventanas`, `test_dry_run_suprime_operaciones_de_ventana`. |
| SEC-03 | media | Capturas de pantalla completas en `/tmp/manos` predecible, 0644/0755, sin limpieza, escritura que sigue symlinks (CWE-59) y `makedirs(exist_ok=True)` que acepta un dir ajeno 0777. | Directorio privado por sesion via `tempfile.mkdtemp(prefix="dextera-shots-")` (0700, nombre impredecible) + `shutil.rmtree` en finally. Guia anotada igual. Test: `test_capturas_en_dir_privado_y_limpieza`. Los archivos de control del HUD (/tmp/dextera/hud-*) no son sensibles y siguen en ruta fija acordada con los atajos. |
| SEC-04 | baja | API key de Gemini en la query string (`?key=`) — expone la credencial en logs de proxies (CWE-598). | Header oficial `x-goog-api-key`. Test: `test_gemini_key_en_header`. |

Bug colateral cazado por los tests: `_build_user_text` habia quedado como
metodo de instancia y rompia a los proveedores Anthropic/Gemini (lo llamaban
como estatico). Restaurado como `@staticmethod` con `image_size` opcional.

## Refutados por el auditor (ante la duda, refutar)

- Inyeccion de shell en `agent_cli`: `shell=True` con `shlex.quote` es seguro
  (demostrado: un titulo de ventana con `{screenshot}` no escapa del argumento
  citado); la plantilla viene de la config del propio usuario.
- SSRF en `base_url`: config local del usuario, no del atacante.
- Fuga de API keys en logs/errores: las claves solo van por entorno y ningun
  mensaje de error las incluye.
- Claves extra sin validar en `parse_action`: sin sink peligroso.

## Pendiente

- Auditoria de LOGICA/DOMINIO: despachada, sin devolver (se relanza sobre el
  estado final del repo).
- Auditoria OPERACIONAL y de COBERTURA de tests: por despachar.
