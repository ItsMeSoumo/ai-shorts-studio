#!/usr/bin/env bash
# First-time setup of the Shorts Studio pilot on an Ubuntu 24.04 EC2 instance (ADR-0003, docs/RUNBOOK.md).
# Run as root through SSM Session Manager:  sudo bash bootstrap.sh <git-ref> <acme-email>
# Needs the instance role to read /shorts-studio/* from SSM Parameter Store in ap-southeast-2.
set -euo pipefail

REF="${1:?git ref, e.g. main}"
ACME_EMAIL="${2:?email for Lets Encrypt certificate notices}"
REGION=ap-southeast-2
REPO=git@github.com:ItsMeSoumo/shorts-studio.git
APP_DIR=/opt/shorts-studio
CONF=/etc/shorts-studio

param() {  # print one SSM parameter (decrypted); empty if it does not exist
  aws ssm get-parameter --region "$REGION" --with-decryption --name "$1" --query Parameter.Value --output text 2>/dev/null || true
}

echo "== packages"
apt-get update -y
apt-get install -y docker.io docker-compose-v2 git sqlite3
systemctl enable --now docker
command -v aws >/dev/null || snap install aws-cli --classic

echo "== secrets from SSM (never printed)"
install -d -m 700 "$CONF" "$CONF/secrets"
umask 077
param /shorts-studio/claude-oauth-token > "$CONF/secrets/claude_oauth_token"
param /shorts-studio/groq-api-key > "$CONF/secrets/groq_api_key"
param /shorts-studio/caddy-users > "$CONF/caddy-users"
param /shorts-studio/github-deploy-key > /root/.ssh_deploy_key
chmod 600 /root/.ssh_deploy_key
chown -R 1000:1000 "$CONF/secrets"          # the container's non-root user
chmod 400 "$CONF/secrets/"*
for f in "$CONF/secrets/claude_oauth_token" "$CONF/caddy-users"; do
  [ -s "$f" ] || { echo "missing SSM parameter for $f"; exit 1; }
done

echo "== code"
export GIT_SSH_COMMAND="ssh -i /root/.ssh_deploy_key -o StrictHostKeyChecking=accept-new"
[ -d "$APP_DIR/.git" ] || git clone "$REPO" "$APP_DIR"
git -C "$APP_DIR" fetch --all --tags
git -C "$APP_DIR" checkout --detach "$REF"

echo "== settings (from deploy/studio.env.example; no secrets in this file)"
grep -v '^#' "$APP_DIR/deploy/studio.env.example" | sed "s/^ACME_EMAIL=.*/ACME_EMAIL=${ACME_EMAIL}/" > "$CONF/studio.env"
[ -s "$CONF/secrets/groq_api_key" ] || sed -i 's/^GROQ_API_KEY_FILE=.*/GROQ_API_KEY_FILE=/' "$CONF/studio.env"

echo "== reference media folder (ADR-0008): copy the library here once; read-only in the containers"
install -d -m 755 /srv/shorts-references

echo "== start (web + API only; the worker stays off until the end-to-end job passes)"
docker compose -f "$APP_DIR/deploy/docker-compose.yml" up -d --build

echo "== nightly database copy (02:30 Sydney) for the EBS snapshot to pick up"
install -m 755 "$APP_DIR/deploy/backup-db.sh" /usr/local/bin/shorts-studio-backup-db
timedatectl set-timezone Australia/Sydney      # cron times below are Sydney time
echo "30 2 * * * root /usr/local/bin/shorts-studio-backup-db >> /var/log/shorts-studio-backup.log 2>&1" \
  > /etc/cron.d/shorts-studio-backup

git -C "$APP_DIR" rev-parse HEAD > "$CONF/deployed-ref"
echo "== done: $(cat "$CONF/deployed-ref"). Next: docs/RUNBOOK.md 'Smoke test'."
