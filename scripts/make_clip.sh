#!/usr/bin/env bash
# Corta el video de la sesion para X.com: timelapse + clip highlights <= 2:20.
# Uso: make_clip.sh <entrada.mkv> [salida.mp4] [velocidad_timelapse]
set -e
IN="${1:?uso: make_clip.sh entrada.mkv [salida.mp4] [x]}"
OUT="${2:-/tmp/dextera/dextera-rimworld-clip.mp4}"
SPEED="${3:-12}"   # x12: 30 min -> 2:30; ajusta a 14 para <=2:15

DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$IN")
echo "duracion original: ${DUR}s"

# recorte final: si el timelapse excede 140s, recortamos desde el inicio
# (el final de la sesion suele ser lo mejor: se puede invertir con -sseof)
TARGET=135
NEEDED=$(python3 -c "print(max(1, int($DUR / $TARGET)))")
SP=$( [ "$SPEED" -lt "$NEEDED" ] && echo "$NEEDED" || echo "$SPEED" )
echo "velocidad x$SP -> ~$(python3 -c "print(int($DUR/$SP))")s"

ffmpeg -y -i "$IN" -filter_complex \
  "[0:v]setpts=PTS/$SP,fps=30,scale=1280:-2:flags=lanczos,format=yuv420p[v]" \
  -map "[v]" -an -c:v libx264 -preset medium -crf 21 -movflags +faststart \
  -t "$TARGET" "$OUT" 2>&1 | tail -2

ffprobe -v error -show_entries format=duration -of csv=p=0 "$OUT" | xargs -I{} echo "clip final: {}s"
ls -la "$OUT"
