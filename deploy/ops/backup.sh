#!/usr/bin/env bash
# Database backup (and weekly media backup) for the CARS docker-compose stack.
#   ./deploy/ops/backup.sh                       # daily backup
#   BACKUP_KIND=predeploy ./deploy/ops/backup.sh # taken automatically by deploy.sh
# Optional env: BACKUP_DIR (default ~/backups/cars)  KEEP_DAYS (14)  KEEP_PREDEPLOY (5)  OFFSITE_TARGET (rsync target, e.g. user@host:/path/)
set -euo pipefail
umask 077

PROJECT_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
BACKUP_DIR="${BACKUP_DIR:-$HOME/backups/cars}"
KEEP_DAYS="${KEEP_DAYS:-14}"
KEEP_PREDEPLOY="${KEEP_PREDEPLOY:-5}"
KIND="${BACKUP_KIND:-daily}"

if docker compose version >/dev/null 2>&1; then COMPOSE="docker compose"; else COMPOSE="docker-compose"; fi

mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"
cd "$PROJECT_DIR"

ts="$(date +%Y-%m-%d_%H%M)"
if [ "$KIND" = "predeploy" ]; then out="$BACKUP_DIR/predeploy_${ts}.dump"; else out="$BACKUP_DIR/cars_${ts}.dump"; fi
tmp="${out}.partial"
trap 'rm -f "$tmp"' EXIT

echo "[$(date '+%F %T')] dumping database -> $out"
# pg_dump runs inside the db container; credentials come from the container's own environment, never from the command line.
$COMPOSE exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$tmp"

# A backup that cannot be listed is not a backup.
[ -s "$tmp" ] || { echo "ERROR: backup file is empty" >&2; exit 1; }
$COMPOSE exec -T db pg_restore --list < "$tmp" > /dev/null

mv "$tmp" "$out"
trap - EXIT
echo "[$(date '+%F %T')] database backup verified ($(du -h "$out" | cut -f1))"

# Uploaded files: once a week (Sunday). The volume is read through a throwaway container so no host path is assumed.
if [ "$KIND" = "daily" ] && [ "$(date +%u)" = "7" ]; then
  media_out="$BACKUP_DIR/media_${ts}.tgz"
  $COMPOSE exec -T backend tar czf - -C /app media > "$media_out"
  echo "[$(date '+%F %T')] media backup: $media_out ($(du -h "$media_out" | cut -f1))"
fi

# Retention
find "$BACKUP_DIR" -maxdepth 1 -name 'cars_*.dump' -mtime +"$KEEP_DAYS" -delete
find "$BACKUP_DIR" -maxdepth 1 -name 'media_*.tgz' -mtime +35 -delete
ls -1t "$BACKUP_DIR"/predeploy_*.dump 2>/dev/null | tail -n +"$((KEEP_PREDEPLOY + 1))" | xargs rm -f -- 2>/dev/null || true

# Optional off-server copy: a backup that lives only on the server dies with the server.
if [ "$KIND" = "daily" ] && [ -n "${OFFSITE_TARGET:-}" ]; then
  rsync -a "$out" "$OFFSITE_TARGET" && echo "[$(date '+%F %T')] off-site copy done"
fi
echo "[$(date '+%F %T')] done ($KIND)"
