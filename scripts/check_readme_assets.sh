#!/usr/bin/env bash
# Verifica que TODAS las imagenes referenciadas por los README/CONTRIBUTING
# existan en el repo (y esten en git) y que ningun recurso externo quede.
# Uso: scripts/check_readme_assets.sh
set -u
cd "$(dirname "$0")/.."
fail=0
for f in README.md README.es.md CONTRIBUTING.md; do
  grep -oE 'src="[^"]+"' "$f" | sed 's/src="//;s/"$//' | sort -u | while read -r src; do
    case "$src" in
      http*) echo "[EXT]  $f -> $src (depende de terceros: auto-alojar)";;
      *) if [ ! -f "$src" ]; then echo "[FALTA] $f -> $src (no existe en disco)";
         elif ! git ls-files --error-unmatch "$src" >/dev/null 2>&1; then echo "[NO-GIT] $f -> $src (existe pero no esta commiteado)";
         else echo "[OK]   $f -> $src"; fi;;
    esac
  done
done | tee /tmp/readme_assets.txt
grep -qE 'FALTA|NO-GIT' /tmp/readme_assets.txt && fail=1
exit $fail
