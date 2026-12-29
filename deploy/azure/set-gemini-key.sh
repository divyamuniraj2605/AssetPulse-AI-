#!/usr/bin/env bash
# Saves a Google Gemini API key on the Azure VM and tests it. Run in Azure Cloud Shell after deploy.sh:
#   bash deploy/azure/set-gemini-key.sh
# The key is typed or pasted without being shown, and is stored only in /opt/assetpulse/.env on the VM.
# Press Enter without a key to remove it and go back to the offline answers.
set -euo pipefail
RG=${RG:-rg-assetpulse}
VM=${VM:-vm-assetpulse}
KEY=$HOME/.ssh/assetpulse_azure
[ -f "$KEY" ] || { echo "Run 'bash deploy/azure/deploy.sh' first in this Cloud Shell."; exit 1; }
HOST=$(az vm show -d -g "$RG" -n "$VM" --query fqdns -o tsv)

read -rsp "Paste your Gemini API key (it stays hidden), then press Enter: " GEMINI
echo
GEMINI=$(printf %s "$GEMINI" | tr -d '[:space:]')
if [ -n "$GEMINI" ] && ! [[ $GEMINI =~ ^[A-Za-z0-9._-]{20,}$ ]]; then
  echo "That does not look like an API key. Nothing was changed."; exit 1
fi

# The key travels over SSH on standard input, so it never appears in a command line or in Azure's logs.
REMOTE=$(cat <<'VM_SCRIPT'
set -eu
IFS= read -r K || true
E=/opt/assetpulse/.env
sed -i "/^GEMINI_API_KEY=/d" "$E"
[ -z "$K" ] || printf "GEMINI_API_KEY=%s\n" "$K" >> "$E"
cd /opt/assetpulse/src
dc() { sudo docker compose -p assetpulse --env-file "$E" -f docker-compose.yml -f docker-compose.azure.yml "$@" </dev/null; }
dc up -d backend
dc restart frontend
i=0
until curl -fs http://127.0.0.1:8080/api/health >/dev/null 2>&1; do
  i=$((i+1)); [ $i -lt 40 ] || { echo "The app did not come back. Run deploy.sh again."; exit 1; }
  sleep 3
done
if [ -z "$K" ]; then echo "Key removed. The app uses its offline answers."; exit 0; fi
echo "Testing the key with a real request..."
if dc exec -T backend python -c "
import logging, sys
logging.basicConfig(level=logging.WARNING)
from app.ai import llm
sys.exit(0 if llm.complete('Reply with one short sentence.', 'Say hello to the AssetPulse team.') else 1)"; then
  echo "SUCCESS: Gemini is live in AssetPulse AI."
else
  echo "Gemini did not answer (reason above). The app still works with its offline answers."; exit 1
fi
VM_SCRIPT
)
printf '%s\n' "$GEMINI" | ssh -i "$KEY" -o StrictHostKeyChecking=accept-new -o ConnectTimeout=15 "azureuser@$HOST" "$REMOTE"
