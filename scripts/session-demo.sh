#!/usr/bin/env bash
# Sesion demo de deft: graba un monitor mientras el agente juega.
# Uso: session-demo.sh <monitor> <salida.mkv> <segundos>
set -e
MON="${1:-DP-1}"
OUT="${2:-/tmp/dextera-session.mkv}"
SECS="${3:-1800}"
WAYLAND_DISPLAY="${WAYLAND_DISPLAY:-wayland-1}"
XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/1000}"
export WAYLAND_DISPLAY XDG_RUNTIME_DIR

echo "grabando monitor $MON por $SECS s -> $OUT"
rm -f "$OUT"
timeout "$SECS" wf-recorder -o "$MON" -r 30 --pixel-format yuv420p -c libvpx-vp9 -f "$OUT" &
REC=$!
echo "grabador pid=$REC"
echo "$REC" > /tmp/dextera-rec.pid
wait $REC || true
echo "grabacion terminada: $(du -h "$OUT" 2>/dev/null || echo 'no file')"
