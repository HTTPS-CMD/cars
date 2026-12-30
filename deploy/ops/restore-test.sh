#!/usr/bin/env bash
# Restore test: loads the newest backup into a throwaway database ("restore_test") and counts rows.
# The live database is never touched; the temporary one is dropped afterwards. Run it after every backup change and monthly.
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
BACKUP_DIR="${BACKUP_DIR:-$HOME/backups/cars}"
cd "$PROJECT_DIR"
if docker compose version >/dev/null 2>&1; then COMPOSE="docker compose"; else COMPOSE="docker-compose"; fi

latest="$(ls -1t "$BACKUP_DIR"/cars_*.dump 2>/dev/null | head -1 || true)"
[ -n "$latest" ] || { echo "no backup found in $BACKUP_DIR" >&2; exit 1; }
echo "latest backup: $latest ($(du -h "$latest" | cut -f1))"

PGU="$($COMPOSE exec -T db printenv POSTGRES_USER | tr -d '\r')"
cleanup() { $COMPOSE exec -T db dropdb -U "$PGU" --if-exists restore_test >/dev/null 2>&1 || true; }
trap cleanup EXIT

$COMPOSE exec -T db dropdb -U "$PGU" --if-exists restore_test
$COMPOSE exec -T db createdb -U "$PGU" restore_test
$COMPOSE exec -T db pg_restore -U "$PGU" -d restore_test --no-owner < "$latest"

tables="$($COMPOSE exec -T db psql -U "$PGU" -d restore_test -Atc "select count(*) from information_schema.tables where table_schema='public'" | tr -d '\r')"
users="$($COMPOSE exec -T db psql -U "$PGU" -d restore_test -Atc "select count(*) from accounts_user" 2>/dev/null | tr -d '\r' || echo "?")"
echo "tables: $tables, users: $users"
[ "${tables:-0}" -gt 10 ] || { echo "restore looks wrong (too few tables)" >&2; exit 1; }
echo "restore OK; temporary database dropped."
