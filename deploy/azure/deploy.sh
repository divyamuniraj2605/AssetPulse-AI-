#!/usr/bin/env bash
# Deploys the committed code of the current branch to one Azure VM. Run in Azure Cloud Shell (Bash):
#   bash deploy/azure/deploy.sh
# Run it again to publish new commits or to finish an interrupted run; data and passwords are kept.
# Optional: AZ_REGION=centralindia AZ_SIZE=Standard_B2s bash deploy/azure/deploy.sh
set -euo pipefail
RG=${RG:-rg-assetpulse}
VM=${VM:-vm-assetpulse}
ADMIN=azureuser
KEY=$HOME/.ssh/assetpulse_azure
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
SIZES=${AZ_SIZE:-Standard_B2als_v2 Standard_B2s Standard_B2as_v2 Standard_B2s_v2}   # 2 vCPU, 4-8 GB RAM

echo "==> Subscription: $(az account show --query name -o tsv)"
mkdir -p "$HOME/.ssh"
[ -f "$KEY" ] || ssh-keygen -q -t rsa -b 4096 -N "" -f "$KEY"

candidate_regions() {
  if [ -n "${AZ_REGION:-}" ]; then echo "$AZ_REGION"; return; fi
  {
    az vm list --query "[].location" -o tsv 2>/dev/null || true      # regions that already work for you
    az policy assignment list --query "[].parameters.listOfAllowedLocations.value[]" -o tsv 2>/dev/null || true
    printf '%s\n' centralindia southindia southeastasia eastasia
  } | tr -d '\r' | awk 'NF && !seen[$0]++'
}

if [ -z "$(az vm show -g "$RG" -n "$VM" --query id -o tsv 2>/dev/null || true)" ]; then
  REGIONS=$(candidate_regions)
  if [ "$(az group exists -n "$RG")" != true ]; then
    for r in $REGIONS; do az group create -n "$RG" -l "$r" -o none 2>/dev/null && break; done
  fi
  LABEL=assetpulse-$(openssl rand -hex 3)
  create_vm() {   # region size [extra args]
    local region=$1 size=$2; shift 2
    az vm create -g "$RG" -n "$VM" -l "$region" --size "$size" --image Canonical:ubuntu-24_04-lts:server:latest \
      --admin-username "$ADMIN" --ssh-key-values "$KEY.pub" --storage-sku StandardSSD_LRS \
      --public-ip-sku Standard --public-ip-address-dns-name "$LABEL" --only-show-errors -o none "$@"
  }
  LOG=$(mktemp); FOUND=
  echo "==> Looking for a region and VM size your subscription allows"
  for r in $REGIONS; do
    for s in $SIZES; do
      if create_vm "$r" "$s" --validate >/dev/null 2>"$LOG"; then FOUND="$r $s"; break 2; fi
      echo "    $r / $s: not available"
    done
  done
  if [ -z "$FOUND" ]; then
    echo "No allowed combination found. Last error from Azure:"; tail -c 800 "$LOG"
    echo; echo "Retry with a region from Portal > Policy > Assignments: AZ_REGION=<region> bash deploy/azure/deploy.sh"
    exit 1
  fi
  echo "==> Creating $VM ($FOUND)"
  # shellcheck disable=SC2086
  create_vm $FOUND || {
    echo "VM creation failed. Remove the partial resources with: az group delete -n $RG"
    echo "then run again with another region: AZ_REGION=<region> bash deploy/azure/deploy.sh"; exit 1; }
else
  echo "==> $VM already exists: updating it"
  az vm start -g "$RG" -n "$VM" -o none
  az vm user update -g "$RG" -n "$VM" -u "$ADMIN" --ssh-key-value "$(cat "$KEY.pub")" -o none
fi
az vm open-port -g "$RG" -n "$VM" --port 80,443 --priority 900 -o none

HOST=$(az vm show -d -g "$RG" -n "$VM" --query fqdns -o tsv)
[ -n "$HOST" ] || { echo "The VM has no public DNS name."; exit 1; }
SSH_OPTS=(-i "$KEY" -o StrictHostKeyChecking=accept-new -o ConnectTimeout=10 -o ServerAliveInterval=30)
echo "==> Waiting for SSH on $HOST"
for i in $(seq 30); do
  ssh "${SSH_OPTS[@]}" "$ADMIN@$HOST" true 2>/dev/null && break
  [ "$i" = 30 ] && { echo "SSH is not reachable. Wait a minute and run this script again."; exit 1; }
  sleep 10
done

echo "==> Uploading the code ($(git -C "$ROOT" rev-parse --abbrev-ref HEAD) @ $(git -C "$ROOT" rev-parse --short HEAD))"
TAR=$(mktemp --suffix=.tar.gz)
git -C "$ROOT" archive --format=tar.gz -o "$TAR" HEAD
scp -q "${SSH_OPTS[@]}" "$TAR" "$ADMIN@$HOST:/tmp/assetpulse.tar.gz"
scp -q "${SSH_OPTS[@]}" "$ROOT/deploy/azure/setup-vm.sh" "$ADMIN@$HOST:/tmp/setup-vm.sh"
ssh "${SSH_OPTS[@]}" "$ADMIN@$HOST" "bash /tmp/setup-vm.sh '$HOST' /tmp/assetpulse.tar.gz"

cat <<INFO
Pause (stops compute charges):  az vm deallocate -g $RG -n $VM
Resume (same address):          az vm start -g $RG -n $VM
INFO
