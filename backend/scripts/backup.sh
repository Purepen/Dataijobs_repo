#!/usr/bin/env bash
# PLAN 12.3: dump the Dataijob database (custom format) from the Compose postgres service into backend/backups/.
# Run from the repo root: bash backend/scripts/backup.sh          (needs `docker compose` and the postgres service up)
set -euo pipefail
export MSYS_NO_PATHCONV=1      # Git Bash on Windows would rewrite container paths like /tmp/x into C:/.../Temp/x
cd "$(dirname "$0")/../.."
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
OUT_DIR=backend/backups
mkdir -p "$OUT_DIR"
docker compose exec -T postgres pg_dump -U dataijob -d dataijob -Fc -f "/tmp/dataijob-$STAMP.dump"
docker compose cp "postgres:/tmp/dataijob-$STAMP.dump" "$OUT_DIR/dataijob-$STAMP.dump"
docker compose exec -T postgres rm -f "/tmp/dataijob-$STAMP.dump"
ls -l "$OUT_DIR/dataijob-$STAMP.dump"
# keep the newest 14 dumps
ls -1t "$OUT_DIR"/dataijob-*.dump | tail -n +15 | xargs -r rm -f
echo "$OUT_DIR/dataijob-$STAMP.dump"
