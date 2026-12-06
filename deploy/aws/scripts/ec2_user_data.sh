#!/usr/bin/env bash
# EC2 user-data (Amazon Linux 2023). Installs Docker, fetches secrets from AWS Secrets Manager, starts the app.
# Needs the environment variables REPO_URL, REGION and BUCKET (the CloudFormation template exports them, then runs this script).
set -euxo pipefail
dnf install -y docker git
systemctl enable --now docker
mkdir -p /usr/local/lib/docker/cli-plugins
curl -SL https://github.com/docker/compose/releases/download/v2.29.7/docker-compose-linux-x86_64 -o /usr/local/lib/docker/cli-plugins/docker-compose
chmod +x /usr/local/lib/docker/cli-plugins/docker-compose

[ -d /opt/assetpulse/.git ] || git clone "${REPO_URL}" /opt/assetpulse
cd /opt/assetpulse
# Secrets live in Secrets Manager (secret id: assetpulse/app, JSON keys JWT_SECRET, MONGO_PASSWORD, ANTHROPIC_API_KEY, ADMIN_EMAIL, ADMIN_PASSWORD)
SECRET="$(aws secretsmanager get-secret-value --secret-id assetpulse/app --region "${REGION}" --query SecretString --output text)"
python3 - "$SECRET" > .env <<'PY'
import json, sys
s = json.loads(sys.argv[1])
for k in ("JWT_SECRET", "MONGO_PASSWORD", "ANTHROPIC_API_KEY", "ADMIN_EMAIL", "ADMIN_PASSWORD"):
    print(f"{k}={s.get(k, '')}")
PY
cat >> .env <<ENV
S3_BUCKET=${BUCKET}
AWS_REGION=${REGION}
SEED_DEMO_DATA=false
ALLOW_SELF_REGISTRATION=false
ENV
chmod 600 .env
docker compose -f docker-compose.yml -f docker-compose.aws.yml up --build -d
