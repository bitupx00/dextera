#!/usr/bin/env bash
# Fija el boton de PayPal en todo el repo usando el HOSTED_BUTTON_ID.
# El hosted_button_id NO expone el correo del beneficiario (ni en la URL ni en el repo).
# Uso: scripts/set_paypal_button.sh <HOSTED_BUTTON_ID>
#   (PayPal -> perfil -> "Botones de donación" / Donate buttons -> crear -> copiar
#    el hosted_button_id del codigo generado, algo como "ABCD12EF34GHN")
set -e
ID="${1:?uso: set_paypal_button.sh <HOSTED_BUTTON_ID>}"
URL="https://www.paypal.com/donate/?hosted_button_id=${ID}"
cd "$(dirname "$0")/.."
for f in README.md README.es.md CONTRIBUTING.md; do
  sed -i "s#PAYPAL_DONATE_URL#${URL}#g" "$f"
  echo "actualizado: $f"
done
sed -i "s#custom: \[\"PAYPAL_DONATE_URL\"\]#custom: [\"${URL}\"]#" .github/FUNDING.yml
echo "actualizado: .github/FUNDING.yml"
grep -rn "PAYPAL_DONATE_URL" . --include=*.md --include=*.yml || echo "sin placeholders pendientes"
