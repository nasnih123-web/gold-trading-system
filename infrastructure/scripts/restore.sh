#!/usr/bin/env bash
# PostgreSQL restore (Increment 9). Verifies the SHA-256 file, restores into the target database (objects are dropped
# and recreated: --clean --if-exists), then reports the schema revision. Refuses to run without --yes.
# Usage: DATABASE_URL=postgresql://user:pass@host:5432/db ./restore.sh BACKUP.dump --yes
set -euo pipefail
: "${DATABASE_URL:?set DATABASE_URL (postgresql://...)}"
f="${1:?backup file}"
[ "${2:-}" = "--yes" ] || { echo "refusing: this REPLACES the target database contents; re-run with --yes"; exit 2; }
PG_RESTORE="${PG_RESTORE:-pg_restore}"
PSQL="${PSQL:-psql}"
[ -f "$f.sha256" ] || { echo "missing $f.sha256"; exit 3; }
( cd "$(dirname "$f")" && sha256sum --check --status "$(basename "$f").sha256" ) || { echo "checksum mismatch: $f"; exit 4; }
url="${DATABASE_URL/postgresql+psycopg:/postgresql:}"
"$PG_RESTORE" --clean --if-exists --no-owner --no-privileges --exit-on-error --single-transaction --dbname="$url" "$f"
rev="$("$PSQL" "$url" -Atc 'SELECT version_num FROM alembic_version')"
echo "restore complete: schema revision $rev (run 'alembic upgrade head' if the application is newer)"
