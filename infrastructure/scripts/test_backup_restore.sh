#!/usr/bin/env bash
# CI test of backup.sh + restore.sh against a real PostgreSQL (Increment 9).
# Needs: PG_BASE (postgresql://user:pass@host:port, no database) and optional PG_QS (query string, e.g. ?sslmode=disable),
# a role allowed to CREATE/DROP databases, pg_dump/pg_restore/psql >= server major,
# the backend venv (alembic). Creates gts_bk_src and gts_bk_dst, seeds data through the real schema, backs up,
# restores into the other database and compares row counts, schema revision and the audit_logs append-only trigger.
set -euo pipefail
: "${PG_BASE:?postgresql://user:pass@host:port}"
here="$(cd "$(dirname "$0")" && pwd)"
PG_ADMIN_URL="$PG_BASE/postgres${PG_QS:-}"
src="$PG_BASE/gts_bk_src${PG_QS:-}"; dst="$PG_BASE/gts_bk_dst${PG_QS:-}"
psql "$PG_ADMIN_URL" -qc "DROP DATABASE IF EXISTS gts_bk_src" -qc "DROP DATABASE IF EXISTS gts_bk_dst" \
     -qc "CREATE DATABASE gts_bk_src" -qc "CREATE DATABASE gts_bk_dst"
( cd "$here/../../backend" && GTS_DATABASE_URL="${src/postgresql:/postgresql+psycopg:}" alembic upgrade head >/dev/null )
psql "$src" -q -v ON_ERROR_STOP=1 <<'SQL'
INSERT INTO users (id, email, display_name, locale, is_active, role, totp_enabled, created_at, updated_at)
  VALUES ('00000000-0000-0000-0000-0000000000a1', 'backup-test@example.com', 'Backup Test', 'fa', true, 'owner', false, now(), now());
INSERT INTO audit_logs (id, user_id, occurred_at, category, action) VALUES
  ('00000000-0000-0000-0000-0000000000b1', '00000000-0000-0000-0000-0000000000a1', now(), 'SECURITY', 'backup.test.1'),
  ('00000000-0000-0000-0000-0000000000b2', '00000000-0000-0000-0000-0000000000a1', now(), 'SECURITY', 'backup.test.2');
INSERT INTO app_settings (user_id, key, value, updated_at) VALUES ('00000000-0000-0000-0000-0000000000a1', 'general', '{"v": {"x": 1}}', now());
SQL
out="$(mktemp -d)"
DATABASE_URL="$src" "$here/backup.sh" "$out" 3
dump="$(ls "$out"/gts-*.dump | head -1)"
if DATABASE_URL="$dst" "$here/restore.sh" "$dump" 2>/dev/null; then echo "FAIL: restore ran without --yes"; exit 1; fi
cp "$dump" "$dump.bad"; printf 'x' >> "$dump.bad"; cp "$dump.sha256" "$dump.bad.sha256"; sed -i "s/$(basename "$dump")/$(basename "$dump").bad/" "$dump.bad.sha256"
if DATABASE_URL="$dst" "$here/restore.sh" "$dump.bad" --yes 2>/dev/null; then echo "FAIL: corrupted dump restored"; exit 1; fi
DATABASE_URL="$dst" "$here/restore.sh" "$dump" --yes
for t in users audit_logs app_settings alembic_version; do
  a="$(psql "$src" -Atc "SELECT count(*) FROM $t")"; b="$(psql "$dst" -Atc "SELECT count(*) FROM $t")"
  echo "$t: source=$a restored=$b"; [ "$a" = "$b" ] || { echo "FAIL: row count differs for $t"; exit 1; }
done
[ "$(psql "$src" -Atc 'SELECT version_num FROM alembic_version')" = "$(psql "$dst" -Atc 'SELECT version_num FROM alembic_version')" ]
if psql "$dst" -qc "DELETE FROM audit_logs" 2>/dev/null; then echo "FAIL: audit trigger missing after restore"; exit 1; fi
echo "audit_logs append-only trigger present after restore"
psql "$PG_ADMIN_URL" -qc "DROP DATABASE gts_bk_src" -qc "DROP DATABASE gts_bk_dst"
echo "BACKUP/RESTORE TEST PASSED"
