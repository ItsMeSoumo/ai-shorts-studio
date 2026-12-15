#!/usr/bin/env bash
# Deploy an image from ECR, or roll back. The server never builds: CI builds and pushes the image (worker-image.yml),
# the same image the Fargate worker runs (ADR-0016, ADR-0019).
#   sudo bash /opt/shorts-studio/deploy/update.sh [tag]        # deploy ECR <tag> (default: main)
#   sudo bash /opt/shorts-studio/deploy/update.sh --rollback   # back to the image that ran before the last deploy
# Rolls back by itself when the app is not healthy within 3 minutes.
set -euo pipefail

APP_DIR=/opt/shorts-studio
CONF=/etc/shorts-studio
# shellcheck disable=SC1091
. "$CONF/deploy.env"                 # IMAGE_REPO=<account>.dkr.ecr.<region>.amazonaws.com/shorts-studio-worker
export AWS_SHARED_CREDENTIALS_FILE="$CONF/secrets/aws_credentials"   # read by the ECR credential helper
export COMPOSE_PROFILES="${COMPOSE_PROFILES:-worker}"                # web + worker (WORKER_TARGET=ecs dispatches)
COMPOSE=(docker compose -f "$APP_DIR/deploy/docker-compose.yml")
LOCAL=shorts-studio:latest

current="$(docker image inspect -f '{{.Id}}' "$LOCAL" 2>/dev/null || true)"
if [ "${1:-}" = "--rollback" ]; then
  target="$(cat "$CONF/previous-image")"
else
  tag="${1:-main}"
  docker pull -q "$IMAGE_REPO:$tag" >/dev/null
  target="$(docker image inspect -f '{{.Id}}' "$IMAGE_REPO:$tag")"
fi

deploy() {
  docker tag "$1" "$LOCAL"
  "${COMPOSE[@]}" up -d --no-build --remove-orphans
  for _ in $(seq 1 18); do
    sleep 10
    state="$(docker inspect --format '{{.State.Health.Status}}' shorts-studio-app-1 2>/dev/null || echo starting)"
    [ "$state" = healthy ] && return 0
  done
  return 1
}

if [ "$target" = "$current" ] && [ "$("${COMPOSE[@]}" ps -q app | wc -l)" -gt 0 ]; then
  echo "== already running $target"; exit 0
fi
echo "== deploying $target (was ${current:-none})"
# keep the running image tagged, so the prune below never removes the rollback target
if [ -n "$current" ] && [ "$current" != "$target" ]; then docker tag "$current" shorts-studio:previous; fi
if deploy "$target"; then
  if [ -n "$current" ] && [ "$current" != "$target" ]; then echo "$current" > "$CONF/previous-image"; fi
  echo "$target" > "$CONF/deployed-image"
  docker image prune -f >/dev/null || true      # untagged layers only
  echo "== healthy"
else
  echo "== NOT healthy: rolling back to ${current:-nothing}"
  if [ -n "$current" ]; then deploy "$current" || echo "!! rollback also unhealthy: see docs/RUNBOOK.md 'Site is down'"; fi
  exit 1
fi
