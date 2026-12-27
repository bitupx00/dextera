#!/usr/bin/env bash
# Instalador de manos para Arch/Omarchy/CachyOS
set -e
echo "== manos: instalador =="

for pkg in grim wtype; do
  if ! command -v "$pkg" >/dev/null 2>&1; then
    echo "instalando $pkg..."
    sudo pacman -S --needed --noconfirm "$pkg"
  else
    echo "[ok] $pkg"
  fi
done

if ! command -v hyprctl >/dev/null 2>&1; then
  echo "ADVERTENCIA: hyprctl no encontrado: manos necesita Hyprland (o un compositor wlroots para el puntero)."
fi

python_bin="${PYTHON:-python3}"
"$python_bin" -m venv .venv 2>/dev/null || true
source .venv/bin/activate
pip install -e '.[guide,dev]'

echo
echo "== listo =="
echo "  1. manos doctor        # diagnostico"
echo "  2. manos hands-test    # 6 pruebas reales"
echo "  3. copia examples/config.toml a ~/.config/manos/config.toml y pon tu cerebro"
echo "  4. export Z_AI_API_KEY=...   (o la clave de tu proveedor)"
echo "  5. manos run \"abre kate y escribe hola\""
