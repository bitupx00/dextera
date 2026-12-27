#!/usr/bin/env bash
# Atajos globales del HUD de Dextera (via Hyprland):
#   hud_keys.sh pause  -> alterna pausa/reanudar
#   hud_keys.sh stop   -> detiene al agente
#   hud_keys.sh help   -> recordatorio de atajos (notificacion en pantalla)
case "$1" in
  pause)
    if [ -f /tmp/dextera/hud-pause ]; then
      rm -f /tmp/dextera/hud-pause
      hyprctl notify 1 2500 0 "Dextera: REANUDADO" >/dev/null 2>&1
    else
      mkdir -p /tmp/dextera
      touch /tmp/dextera/hud-pause
      hyprctl notify 1 2500 0 "Dextera: EN PAUSA (F2 reanuda)" >/dev/null 2>&1
    fi
    ;;
  stop)
    mkdir -p /tmp/dextera
    touch /tmp/dextera/hud-stop
    rm -f /tmp/dextera/hud-pause
    hyprctl notify 2 3000 0 "Dextera: DETENIDO (F3)" >/dev/null 2>&1
    ;;
  help|*)
    hyprctl notify 1 4000 0 "Dextera HUD: F1 ayuda | F2 pausa/reanudar | F3 detener | escribir instrucciones en la barra DEXTERA" >/dev/null 2>&1
    ;;
esac
