# Post-mortem Dextera × RimWorld (27-12-2026)

Registro honesto de cada error cometido por el agente (y por su operador),
con causa raiz y correccion. Formato: sintoma → causa → fix → estado.

## A. Percepcion y coordenadas
1. **Clics a 3,75x de distancia del objetivo** (glm-4.6v clicaba x=395 donde el
   boton estaba en ~1481). Causa: el modelo reescala internamente la captura
   de 3840 px y reporta coordenadas en su espacio. Fix: downscale a 1568 px +
   conversion de coordenadas en el bucle; despues **cambio a glm-5.4** (error
   <16 px en A/B). Estado: resuelto.
2. **JSON malformado** (`"x":394,415`). Fix: reparador de JSON + parser
   string-aware (LOG-01). Resuelto.
3. **Coordenadas fuera de rango** clicaban la fila de botones (Facciones) en el
   mapa mundial. Fix: clamp al area de juego + leccion "zoom con rueda /
   Elegir lugar aleatorio + validar panel". Resuelto.
4. **Captura completa de 2 monitores**: el modelo delira. Fix: `--region` con
   el area del programa. Resuelto (regla en skill).

## B. Conocimiento de la app
5. **"Siguiente" gris en el narrador**: no sabia que habia que elegir MODO de
   guardado; 6 clics muertos. Fix: leccion persistente + politica "boton gris
   = requisito pendiente; lee el aviso rosa". Resuelto (a la primera tras la leccion).
6. **Dificultad saltada** porque el default ya tenia punto verde. Fix: leccion
   "clic explicito en dificultad" + politica 8 "no aceptar defaults sin evaluar".
   Resuelto.
7. **Ir a Arquitectura sin tener materiales** (quiere construir pero nadie ha
   recolectado madera). Causa: sin modelo de prerrequisitos. Fix: politica 9-10
   (plan con prerrequisitos; "antes de construir pregunta que consume y de
   donde sale"). Estado: aplicado, a validar en la proxima sesion.
8. **Equipo final sin cocinero (Cocina 1/10)** → riesgo de hambre. Causa: no
   verifico el equipo FINAL contra la lista completa de necesidades. Fix:
   politica 11 "verifica antes de comprometer" (comida, cura, defensa,
   construccion, animo). Estado: aplicado, a validar.
9. **No conocia controles** (zoom, pausa, velocidad) porque nadie le dio el
   manual. Fix: `web_search/web_read` para investigar solo + accion
   `save_knowledge` (manuales por app en `~/.config/dextera/apps/`, inyectados
   al mencionar la app) + playbook sembrado. Resuelto.

## C. Disciplina de tiempo real
10. **Nunca pausaba el juego para decidir**: con 10-40 s por turno, el mundo
    corria mientras pensaba. Fix: politica 12 "pausa mientras deliberas,
    reanuda solo para ejecutar". Estado: aplicado, a validar.
11. **Decisiones lentas** (GLM-5.4 10-40 s/turno con ~5 KB de memoria por
    turno). Mitigacion: la pausa del juego hace que la latencia no coste;
    memoria limitada (10 lecciones, 8 notas, historial 4). Pendiente: modelo
    rapido para turnos triviales.

## D. Control y seguridad operativa
12. **La pausa del HUD NO pausaba** (el usuario la pulso y el agente siguio).
    Causa raiz: el parche que insertaba los chequeos `hud-pause/hud-stop` en el
    bucle **nunca se aplico** (replace silencioso; se imprimo "OK" sin
    verificar). Fix: parche verificado con assert + tests
    `test_hud_stop_detiene_el_bucle`, `test_hud_pausa_bloquea_hasta_reanudar`
    + aislamiento de HUD_DIR en tests. Resuelto (verificado por test).
13. **Clics fuera del juego**: el juego quedo en otro workspace y el agente
    clico en ZCode (la ventana del usuario). Causa: sin guard de "app delante".
    Fix: `--target-app <clase>` + `HandsAPI.ensure_front()`; si la app no esta
    delante, se trae y NO se clica ese turno. Resuelto (test
    `test_target_app_no_delante_no_clica`).
14. **Bucles de repeticion** (misma accion 20 veces). Fix: aviso
    anti-repeticion + leccion automatica + memoria. Resuelto.

## E. Errores del operador (Hermes)
15. `pkill -f` con el patron literal en mi propia linea de comando mato mi
    shell 4 veces. Regla: `patter[n]` y nunca la palabra literal en el comando.
16. Parches de codigo con `str.replace` sin verificar coincidencia (dos veces:
    HUD y search). Regla: helper `patch()` con assert de coincidencias.
17. Export de `HYPRLAND_INSTANCE_SIGNATURE` vacio enveneno el shell persistente.
    Regla: tomarla de `systemctl --user show-environment`; nunca exportar vacia.
18. Matar runs que en realidad habian progresado (run10 ya estaba en la
    colonia). Leccion: mirar el log antes de matar.

## F. Hallazgos de las auditorias (docs/auditoria/)
SEC-01..04 y LOG-01..10 corregidos con tests. Los que afectan al
comportamiento: `extract_json` con `}` en textos, `bool("false")` = SIGKILL,
`window_close` sin selector cerraba la primera ventana, `open` sin
confirmacion, `--dry-run` que ejecutaba de verdad.

## Pendiente de validacion en la proxima sesion
- Plan con prerrequisitos real (recoger madera ANTES de Arquitectura).
- Checklist de supervivencia al elegir equipo (cocinero 8+).
- Pausa del juego mientras piensa; HUD pausa/detener funcionando en vivo.
- Velocidad: medir turnos/minuto y latencia p50 por decision.

## G. Run12 (27-12, 95 turnos, 40 min de video) — que si funciono y que no

FUNCIONO (por primera vez, verificable en el log):
- Plan con prerrequisitos en note antes de actuar (turno 2) y ejecucion de la
  cadena: designar arboles -> zona de almacen -> Arquitectura (turnos 27-30).
- Checklist del equipo contra TODAS las necesidades (Cocina/Tiro/Construccion/
  Medicina) con conteo de intentos 2..7 y regla de parada (turnos 12-17).
- Caza designada por Fauna (turno 58), 3 camas designadas (turno 88).
- Gestin del tiempo: x3 activado y "el juego corrio toda la noche" (17 h de
  juego entre capturas, turno 91), carta de evento atendida.
- Canal de instrucciones en vivo del HUD: 4 inyecciones, las 4 obedecidas al
  turno siguiente. Supervisor: detecto "Emergencia medica sin atender" e
  inyecto el rescate. Rejilla de coordenadas: cero confusion de escala.

FALLO:
- La colonia colapsa al dia 3: Lynx muere de inanicion, Erisen de aturdimiento
  y rabia; solo Paynes sigue. Causas: (1) ~55 turnos (media hora real) gastados
  en meta-gestion de la pausa antes de las ordenes de supervivencia; (2) camas
  designadas pero sin madera acarreada ni constructor sano; (3) cadena de comida
  (caza) demasiado tarde y en invierno; (4) el agente leia el RELOJ DE LINUX
  (barra del sistema) como si fuera el reloj del juego y creia que "1 min por
  turno" = juego corriendo lento.

## H. Errores nuevos y sus correcciones (commit f9ad4c8 + siguientes)
19. **Teoria envenenada en las notas** (run11: "multiplicar coords x1,2245")
    que se reinyectaba cada turno -> 60 turnos clicando al vacio. Fix: rejilla
    de coordenadas (Set-of-Mark) + "coordenadas tal cual" (politica 15) +
    memoria recortada (6 notas/8 lecciones). Resuelto.
20. **Bucle infinito en seleccion de personajes** (equipo "nunca valido").
    Fix: regla de parada max 8 intentos y aceptar el mejor (politica 14). Resuelto.
21. **El HUD tapaba el reloj del juego** (la barra se estiraba con objetivos
    largos). Fix: `wraplength` que acota el HUD a ~760 px. Resuelto.
22. **Reloj del sistema confundido con el del juego** + widget de musica
    ("No se esta reproduciendo") leido como estado de pausa -> toggles de pausa
    inutiles. Fix: instruccion en vivo (reloj del juego = columna derecha) y
    politica 16 (identifica el reloj DEL programa). Resuelto por instruccion;
    la politica lo generaliza.
23. **Sin prioridad de supervivencia**: infraestructura antes que hambre/abio.
    Fix: politica 17 (necesidades criticas primero). Aplicada, a validar.
24. El run murio por `timeout 3300` (55 min) en turno 95. Fix: los runs de demo
    llevan `--max-turns` y un timeout coherentes (ej. 240 turnos / 90 min).
