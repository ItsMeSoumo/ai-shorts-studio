#!/usr/bin/env bash
# First-time setup of Shorts Studio on an Ubuntu 24.04 Lightsail instance (2 GB RAM + Lambda render, ADR-0003).
# Run as root after uploading secret files to /etc/shorts-studio/secrets/, /etc/shorts-studio/caddy-users,
# and /root/.ssh_deploy_key:
#   sudo bash bootstrap-lightsail.sh <git-ref> <acme-email> [studio-domain] [drive-inbox-folder-id]
set -euo pipefail

REF="${1:?git ref, e.g. main}"
ACME_EMAIL="${2:?email for Lets Encrypt certificate notices}"
STUDIO_DOMAIN="${3:-studio.example.com}"
DRIVE_INBOX_FOLDER_ID="${4:-}"
AUTH_MODE="${AUTH_MODE:-subscription}"
REPO="${REPO:-https://github.com/ItsMeSoumo/ai-shorts-studio.git}"
APP_DIR=/opt/shorts-studio
CONF=/etc/shorts-studio

echo "== 2 GB swap (safety net for 2 GB Lightsail builds and ffmpeg)"
if ! swapon --show | grep -q '/swapfile'; then
  fallocate -l 2G /swapfile
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  grep -q '/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

echo "== packages"
apt-get update -y
apt-get install -y docker.io docker-compose-v2 git sqlite3
systemctl enable --now docker

echo "== verify secrets in $CONF (uploaded beforehand; never printed)"
install -d -m 700 "$CONF" "$CONF/secrets"
chmod 600 /root/.ssh_deploy_key
chown -R 1000:1000 "$CONF/secrets"
chmod 400 "$CONF/secrets/"*

required_files=(
  "$CONF/caddy-users"
  "$CONF/secrets/drive_sa.json"
  "$CONF/secrets/aws_credentials"
  "$CONF/secrets/lambda-stack-shorts-studio-render.json"
  "/root/.ssh_deploy_key"
)
if [ "$AUTH_MODE" = "api" ]; then
  required_files+=("$CONF/secrets/anthropic_api_key")
else
  required_files+=("$CONF/secrets/claude_oauth_token")
fi
for f in "${required_files[@]}"; do
  [ -s "$f" ] || { echo "missing required secret file: $f"; exit 1; }
done

echo "== code"
export GIT_SSH_COMMAND="ssh -i /root/.ssh_deploy_key -o StrictHostKeyChecking=accept-new"
[ -d "$APP_DIR/.git" ] || git clone "$REPO" "$APP_DIR"
git -C "$APP_DIR" fetch --all --tags
git -C "$APP_DIR" checkout --detach "$REF"

echo "== settings ($CONF/studio.env; no secrets in this file)"
grep -v '^#' "$APP_DIR/deploy/studio.env.example" \
  | sed "s|^ACME_EMAIL=.*|ACME_EMAIL=${ACME_EMAIL}|" \
  | sed "s|^STUDIO_DOMAIN=.*|STUDIO_DOMAIN=${STUDIO_DOMAIN}|" \
  | sed "s|^AUTH_MODE=.*|AUTH_MODE=${AUTH_MODE}|" \
  | sed "s|^DRIVE_INBOX_FOLDER_ID=.*|DRIVE_INBOX_FOLDER_ID=${DRIVE_INBOX_FOLDER_ID}|" \
  > "$CONF/studio.env"

if [ "$AUTH_MODE" = "api" ]; then
  sed -i 's|^CLAUDE_CODE_OAUTH_TOKEN_FILE=.*|CLAUDE_CODE_OAUTH_TOKEN_FILE=|' "$CONF/studio.env"
  sed -i 's|^ANTHROPIC_API_KEY_FILE=.*|ANTHROPIC_API_KEY_FILE=/run/studio-secrets/anthropic_api_key|' "$CONF/studio.env"
fi
[ -s "$CONF/secrets/groq_api_key" ] || sed -i 's|^GROQ_API_KEY_FILE=.*|GROQ_API_KEY_FILE=|' "$CONF/studio.env"
[ -s "$CONF/secrets/pixabay_api_key" ] || sed -i 's|^PIXABAY_API_KEY_FILE=.*|PIXABAY_API_KEY_FILE=|' "$CONF/studio.env"

echo "== reference media folder (ADR-0008): copy C:\\Users\\SOUMO\\OpenBot\\Shared\\shorts-references here"
install -d -m 755 /srv/shorts-references

echo "== start (web + API + Caddy only; worker stays off until end-to-end job passes)"
docker compose -f "$APP_DIR/deploy/docker-compose.yml" up -d --build

echo "== nightly database copy (02:30 Sydney) for snapshots"
install -m 755 "$APP_DIR/deploy/backup-db.sh" /usr/local/bin/shorts-studio-backup-db
timedatectl set-timezone Australia/Sydney
echo "30 2 * * * root /usr/local/bin/shorts-studio-backup-db >> /var/log/shorts-studio-backup.log 2>&1" \
  > /etc/cron.d/shorts-studio-backup

git -C "$APP_DIR" rev-parse HEAD > "$CONF/deployed-ref"
echo "== done: $(cat "$CONF/deployed-ref"). Next: copy reference media to /srv/shorts-references and run Smoke test."
