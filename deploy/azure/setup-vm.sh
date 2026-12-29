#!/usr/bin/env bash
# Runs ON the VM (called by deploy.sh). Safe to run again: secrets and data are kept.
#   bash setup-vm.sh <public-host-name> <source.tar.gz>
set -euo pipefail
HOST="$1"; ARCHIVE="$2"
APP=/opt/assetpulse
ENV_FILE="$APP/.env"

echo "==> Preparing the VM"
sudo cloud-init status --wait >/dev/null 2>&1 || true
if ! command -v docker >/dev/null; then
  curl -fsSL https://get.docker.com -o /tmp/get-docker.sh
  sudo sh /tmp/get-docker.sh >/dev/null
fi
if [ ! -f /swapfile ]; then                      # headroom for the image builds
  sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile
  sudo mkswap /swapfile >/dev/null && sudo swapon /swapfile
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
fi

echo "==> Unpacking the code"
sudo mkdir -p "$APP" && sudo chown "$(id -un)" "$APP"
rm -rf "$APP/src" && mkdir "$APP/src"
tar -xzf "$ARCHIVE" -C "$APP/src"

if [ ! -f "$ENV_FILE" ]; then                    # secrets are created once, on the VM only
  pw() { openssl rand -hex 7; }
  ( umask 077; cat > "$ENV_FILE" <<ENV
JWT_SECRET=$(openssl rand -hex 32)
MONGO_PASSWORD=$(openssl rand -hex 24)
DEMO_PASSWORD_ADMIN=Ap-$(pw)
DEMO_PASSWORD_MANAGER=Mg-$(pw)
DEMO_PASSWORD_TECH=Tc-$(pw)
SEED_DEMO_DATA=true
ALLOW_SELF_REGISTRATION=false
HTTP_PORT=127.0.0.1:8080
ENV
  )
fi
set_env() { sed -i "/^$1=/d" "$ENV_FILE"; echo "$1=$2" >> "$ENV_FILE"; }
set_env SITE_ADDRESS "$HOST"

cd "$APP/src"
compose() {
  sudo docker compose -p assetpulse --env-file "$ENV_FILE" -f docker-compose.yml -f docker-compose.azure.yml "$@"
}
echo "==> Building and starting the containers (about 5 minutes the first time)"
compose up --build -d --remove-orphans
compose restart frontend caddy                   # pick up the current container addresses and Caddyfile

echo "==> Waiting for the API"
for i in $(seq 60); do
  grep -q '"database":"up"' <<<"$(curl -fs http://127.0.0.1:8080/api/health || true)" && break
  if [ "$i" = 60 ]; then
    echo "The API did not start. Last log lines:"; compose logs --tail 60 backend mongo; exit 1
  fi
  sleep 3
done

echo "==> Waiting for the HTTPS certificate"
URL="https://$HOST"
for i in $(seq 40); do
  curl -fs --resolve "$HOST:443:127.0.0.1" "$URL/api/health" >/dev/null 2>&1 && break
  if [ "$i" = 40 ]; then
    echo "No certificate yet, so the site is served over plain HTTP. Run deploy.sh again later to retry HTTPS."
    compose logs --tail 15 caddy
    URL="http://$HOST"
    set_env SITE_ADDRESS ":80"
    compose up -d
  fi
  sleep 3
done
sudo docker image prune -f >/dev/null

val() { grep "^$1=" "$ENV_FILE" | cut -d= -f2-; }
cat <<DONE

=====================================================
 AssetPulse AI is live:  $URL

 Admin       admin@assetpulse.local     $(val DEMO_PASSWORD_ADMIN)
 Manager     manager@assetpulse.local   $(val DEMO_PASSWORD_MANAGER)
 Technician  tech1@assetpulse.local     $(val DEMO_PASSWORD_TECH)
=====================================================
DONE
