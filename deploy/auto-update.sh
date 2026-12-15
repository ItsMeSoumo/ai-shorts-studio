#!/usr/bin/env bash
# Run by shorts-studio-update.timer every 5 minutes (ADR-0019). When CI has pushed a new ECR :main image, deploy it,
# but only while the studio is idle: a restart marks running jobs failed and restarts downloads.
set -euo pipefail

CONF=/etc/shorts-studio
# shellcheck disable=SC1091
. "$CONF/deploy.env"
export AWS_SHARED_CREDENTIALS_FILE="$CONF/secrets/aws_credentials"
[ -e "$CONF/auto-update.off" ] && { echo "auto-update is off ($CONF/auto-update.off)"; exit 0; }

docker pull -q "$IMAGE_REPO:main" >/dev/null
new="$(docker image inspect -f '{{.Id}}' "$IMAGE_REPO:main")"
running="$(docker inspect -f '{{.Image}}' shorts-studio-app-1 2>/dev/null || true)"
[ "$new" = "$running" ] && exit 0

if [ "$(docker inspect -f '{{.State.Running}}' shorts-studio-app-1 2>/dev/null)" = true ]; then
  rc=0; docker exec shorts-studio-app-1 python -m app.ops busy || rc=$?
  if [ "$rc" -eq 3 ]; then echo "new image $new waits: the studio is busy"; exit 0; fi
  # any other failure means we cannot tell; wait rather than risk interrupting work
  if [ "$rc" -ne 0 ]; then echo "busy check failed (exit $rc); new image $new waits"; exit 0; fi
fi
# idle, or the app is not running (nothing to interrupt, and the new image may be the fix)
exec bash /opt/shorts-studio/deploy/update.sh main
