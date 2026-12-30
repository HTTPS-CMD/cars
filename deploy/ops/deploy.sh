#!/usr/bin/env bash
# Safe deploy with automatic rollback.
#   ./deploy/ops/deploy.sh [frontend|backend|all]      (NO_CACHE=1 for an uncached build)
# Steps: DB backup -> tag the running image as :prev -> build -> start -> health check -> roll back on failure.
# Rollback restores the previous *code* only. Applied migrations are not reverted; use the pre-deploy backup if you must.
set -euo pipefail

cd "$(dirname "$0")/../.."
TARGET="${1:-all}"
if docker compose version >/dev/null 2>&1; then COMPOSE="docker compose"; else COMPOSE="docker-compose"; fi
PROJECT="$(basename "$PWD" | tr '[:upper:]' '[:lower:]' | tr -cd 'a-z0-9_-')"
HEALTH_URL="${HEALTH_URL:-http://127.0.0.1:${HTTP_PORT:-80}/health/}"

case "$TARGET" in
  frontend) SERVICES=(frontend) ;;
  backend) SERVICES=(backend worker beat) ;;
  all) SERVICES=(backend worker beat frontend) ;;
  *) echo "usage: $0 [frontend|backend|all]" >&2; exit 2 ;;
esac

wait_healthy() {
  local tries=60
  while [ "$tries" -gt 0 ]; do
    curl -fsS -m 5 -o /dev/null "$HEALTH_URL" && return 0
    tries=$((tries - 1)); sleep 2
  done
  return 1
}

echo "==> 1) pre-deploy database backup"
BACKUP_KIND=predeploy ./deploy/ops/backup.sh

echo "==> 2) remembering the running images (:prev)"
for s in "${SERVICES[@]}"; do
  cid="$($COMPOSE ps -q "$s" 2>/dev/null || true)"
  img="$([ -n "$cid" ] && docker inspect -f '{{.Image}}' "$cid" 2>/dev/null || true)"
  if [ -n "$img" ]; then docker tag "$img" "${PROJECT}-${s}:prev"; else echo "    warning: $s is not running; no rollback image"; fi
done

BUILD_FLAGS=()
[ "${NO_CACHE:-0}" = "1" ] && BUILD_FLAGS+=(--no-cache)

echo "==> 3) build"
if ! $COMPOSE build ${BUILD_FLAGS[@]+"${BUILD_FLAGS[@]}"} "${SERVICES[@]}"; then
  echo "!! build failed; the running version is untouched."; exit 1
fi

echo "==> 4) start"
$COMPOSE up -d --no-deps "${SERVICES[@]}"

echo "==> 5) health check ($HEALTH_URL)"
if wait_healthy; then echo "deploy OK"; exit 0; fi

echo "!! unhealthy after deploy; rolling back"
for s in "${SERVICES[@]}"; do
  if docker image inspect "${PROJECT}-${s}:prev" >/dev/null 2>&1; then docker tag "${PROJECT}-${s}:prev" "${PROJECT}-${s}:latest"; fi
done
$COMPOSE up -d --no-deps --force-recreate "${SERVICES[@]}"
if wait_healthy; then echo "rollback OK: previous version is serving again."; else echo "!! still unhealthy: $COMPOSE logs --tail 80"; fi
exit 1
