#!/usr/bin/env bash
# PLAN 12.3 restore drill: restore a dump into a fresh, separate database (dataijob_restore_drill) inside the same
# postgres container, compare row counts with the live database, then drop the drill database. Never touches dataijob.
# Run from the repo root: bash backend/scripts/restore_drill.sh [path/to/dump]   (default: newest in backend/backups)
set -euo pipefail
export MSYS_NO_PATHCONV=1      # Git Bash on Windows would rewrite container paths like /tmp/x into C:/.../Temp/x
cd "$(dirname "$0")/../.."
DUMP=${1:-$(ls -1t backend/backups/dataijob-*.dump | head -1)}
DRILL=dataijob_restore_drill
psql() { docker compose exec -T postgres psql -U dataijob -v ON_ERROR_STOP=1 -At "$@"; }
echo "dump: $DUMP"
docker compose cp "$DUMP" postgres:/tmp/drill.dump
psql -d postgres -c "DROP DATABASE IF EXISTS $DRILL" >/dev/null
psql -d postgres -c "CREATE DATABASE $DRILL" >/dev/null
docker compose exec -T postgres pg_restore -U dataijob -d "$DRILL" --no-owner /tmp/drill.dump
Q="SELECT (SELECT count(*) FROM jobs WHERE status='active')||' '||(SELECT count(*) FROM jobs)||' '||(SELECT count(*) FROM companies)||' '||(SELECT count(*) FROM runs)"
LIVE=$(psql -d dataijob -c "$Q"); RESTORED=$(psql -d "$DRILL" -c "$Q")
echo "active_jobs jobs companies runs"
echo "live:     $LIVE"
echo "restored: $RESTORED"
psql -d postgres -c "DROP DATABASE $DRILL" >/dev/null
docker compose exec -T postgres rm -f /tmp/drill.dump
if [ "${LIVE%% *}" = "${RESTORED%% *}" ]; then echo "restore drill: active job count matches"; else echo "restore drill: MISMATCH"; exit 1; fi
