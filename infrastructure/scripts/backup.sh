#!/usr/bin/env bash
# PostgreSQL backup (Increment 9). Custom-format pg_dump + SHA-256 file, optional retention.
# Usage: DATABASE_URL=postgresql://user:pass@host:5432/db ./backup.sh [OUT_DIR] [KEEP_N]
#   in the compose stack: docker compose exec -T postgres sh -c 'pg_dump -U gts -d gts -Fc' > gts.dump  (see docs/BACKUP_RESTORE.md)
# Never prints the connection string. Exit code != 0 on any failure (dump is removed when incomplete).
set -euo pipefail
: "${DATABASE_URL:?set DATABASE_URL (postgresql://...)}"
OUT_DIR="${1:-./backups}"
KEEP="${2:-14}"
PG_DUMP="${PG_DUMP:-pg_dump}"
mkdir -p "$OUT_DIR"
ts="$(date -u +%Y%m%dT%H%M%SZ)"
f="$OUT_DIR/gts-$ts.dump"
url="${DATABASE_URL/postgresql+psycopg:/postgresql:}"
trap 'rm -f "$f.partial"' ERR
"$PG_DUMP" --format=custom --compress=6 --no-owner --no-privileges --dbname="$url" --file="$f.partial"
mv "$f.partial" "$f"
( cd "$OUT_DIR" && sha256sum "$(basename "$f")" > "$(basename "$f").sha256" )
echo "backup written: $f ($(stat -c %s "$f") bytes) sha256=$(cut -d' ' -f1 "$f.sha256")"
# retention: keep the newest KEEP dumps
ls -1t "$OUT_DIR"/gts-*.dump 2>/dev/null | tail -n +"$((KEEP + 1))" | while read -r old; do rm -f "$old" "$old.sha256"; echo "pruned $old"; done
