# Auditoria adversarial — Dextera (logica/dominio)

Metodologia: auditor de solo lectura (10 hallazgos con mecanismo exacto y
prueba por ejecucion) + verificacion adversarial propia contra el codigo
actual + TDD inverso (test que reproduce, luego fix). Base: commit 93a50bb.

## Corregidos

| ID | Sev | Resumen | Fix |
|----|-----|---------|-----|
| LOG-01 | media | `extract_json` contaba llaves ignorando strings: un `}` dentro de un texto (`type` con "escribe } y listo") rompia el parser y abortaba la tarea completa. | Scan consciente de strings JSON (estado in_quote/escaped). Test: `test_extract_json_llave_dentro_de_string`. |
| LOG-02 | media | `bool("false") == True`: un `force:"false"` del modelo se convirtio en **SIGKILL** (killwindow) en vez de close; `on:"false"` en float=on. | `to_bool()` consciente de strings, aplicado a los bools conocidos (force/on/relative/follow). Tests: `test_force_false_no_es_kill`. |
| LOG-03 | media | `window_close`/`window_focus` sin selector tocaban la PRIMERA ventana mapped (demostrado: devolvio el chrome del usuario). | Selector obligatorio en todos los `window_*` de HandsAPI + `find_client()` devuelve None sin filtros. Test: `test_window_close_sin_selector_falla`, `test_find_client_sin_filtros_devuelve_none`. |
| LOG-05 | media | `api_key()` ignoraba los aliases de kinds aceptados (`zai`/`glm`/`openrouter`...): provider con `Bearer ` vacio -> 401. | Normalizacion del kind igual que `make_provider`. Test: `test_api_key_kind_alias`. |
| LOG-06 | baja | `EXAMPLE_TOML` tenia DOS secciones `[provider]`: TOML invalido que crasheaba el CLI al copiarse. | Una sola seccion; la alternativa agent_cli comentada. Test: `test_example_toml_valido`. |
| LOG-07 | baja | El doble `replace` de placeholders sustituia un `{screenshot}` literal dentro del prompt del agente. | `{screenshot}` se reemplaza primero. Test: `test_placeholder_no_reescanea`. |
| LOG-08 | baja | `screenshot_dir` y `guide_display` eran opciones muertas (nadie las leia). | `screenshot_dir` eliminada (las capturas ahora van a dir privado 0700, SEC-03); `guide_display` se mantiene para conectar al overlay en vivo (roadmap). Test: `test_config_sin_opciones_muertas`. |
| LOG-09 | baja | `x: Infinity` en el JSON lanzaba OverflowError no capturado y crasheaba `run()`. | `OverflowError` anadido al except del parser. Test: `test_infinity_devuelve_none`. |
| LOG-10 | baja (latente) | Con monitores en coordenadas negativas, `pointer.move` restaba el origen y desviaba cada clic exactamente (min_x,min_y). | Se deja de restar: `motion_absolute` ya mapea sobre el bbox completo del layout. Test: `test_pointer_move_no_resta_origen`. |

## Deduplicado

- LOG-04 (dry-run ejecutaba clics fisicos) = SEC-02 de la auditoria de
  seguridad; ya corregido ahi.

## Refutados por el auditor (sin prueba suficiente)

- Parseo de version vs hyprctl real 0.57.2 (la regex coincide con la salida real).
- Traduccion Lua de focus/workspace/exec_cmd (validada por hands-test real 6/6).
- Signo del scroll y valor axis wheel (consistente con la convencion Wayland).
- Inyeccion por shlex en agent_cli; EOFError en confirm().

## Estado de la suite

56/56 tests verdes (35 originales + 6 de seguridad + 10 de logica + 5 de memoria).
