#!/usr/bin/env bash
# Instalador de deft para Arch/Omarchy/CachyOS
set -e
echo "== deft: instalador =="

for pkg in grim wtype; do
  if ! command -v "$pkg" >/dev/null 2>&1; then
    echo "instalando $pkg..."
    sudo pacman -S --needed --noconfirm "$pkg"
  else
    echo "[ok] $pkg"
  fi
done

if ! command -v hyprctl >/dev/null 2>&1; then
  echo "ADVERTENCIA: hyprctl no encontrado: deft necesita Hyprland (o un compositor wlroots para el puntero)."
fi

python_bin="${PYTHON:-python3}"
"$python_bin" -m venv .venv 2>/dev/null || true
source .venv/bin/activate
pip install -e '.[guide,dev]'

echo
echo "== listo =="
echo "  1. dextera doctor        # diagnostico"
echo "  2. dextera hands-test    # 6 pruebas reales"
echo "  3. copia examples/config.toml a ~/.config/dextera/config.toml y pon tu cerebro"
echo "  4. export Z_AI_API_KEY=...   (o la clave de tu proveedor)"
echo "  5. dextera run \"abre kate y escribe hola\""
