# Backup and restore — Increment 9

## Desktop (SQLite)

The desktop database is one file: `%APPDATA%\dev.goldtradingsystem.desktop\gts.db`. Close the app, copy the file (and
the `logs` folder if wanted). Restore = close the app and put the copy back. Secrets are not in the file (Windows
Credential Manager), so re-enter API keys on a new machine.

## Cloud / server (PostgreSQL)

Scripts: `infrastructure/scripts/backup.sh`, `infrastructure/scripts/restore.sh` (bash; need `pg_dump` / `pg_restore`
/ `psql` of the server's major version or newer — 17 for the provided stack).

### Backup

```bash
DATABASE_URL=postgresql://gts:<password>@<host>:5432/gts infrastructure/scripts/backup.sh /var/backups/gts 14
```

* Custom-format dump (`pg_dump -Fc`, compressed, no owner/privileges) written as `gts-<UTC timestamp>.dump`, then a
  `.sha256` file; an incomplete dump is deleted; the newest N (default 14) are kept.
* Inside the compose stack (no published database port):

  ```bash
  docker compose -f infrastructure/deployment/docker-compose.prod.yml exec -T postgres pg_dump -U gts -d gts -Fc > gts-$(date -u +%Y%m%dT%H%M%SZ).dump
  sha256sum gts-*.dump > SHA256SUMS
  ```
* Schedule it (cron / systemd timer on the host) and copy dumps off the host. Off-site storage and its encryption are
  part of the hosting decision (OWNER DECISION).
* `GTS_DATA_ENCRYPTION_KEY` must be backed up separately and securely: without it, TOTP secrets and per-user API keys
  in the dump cannot be decrypted (users would have to re-enrol MFA and re-enter keys).

### Restore

```bash
DATABASE_URL=postgresql://gts:<password>@<host>:5432/gts infrastructure/scripts/restore.sh /var/backups/gts/gts-20261222T094025Z.dump --yes
```

* Refuses without `--yes` (it replaces the database contents) and when the SHA-256 does not match.
* `pg_restore --clean --if-exists --single-transaction --exit-on-error`: all or nothing.
* Prints the restored schema revision; if the application image is newer, start it normally — the `migrate` service
  runs `alembic upgrade head`.
* Stop `backend` and `scheduler` before restoring into the live database (`docker compose stop backend scheduler`).

### Tests

* CI `backend` job: `infrastructure/scripts/test_backup_restore.sh` against the PostgreSQL 17 service — migrates a
  fresh database, seeds users / audit rows / settings, backs up, proves restore refuses without `--yes` and refuses a
  corrupted dump, restores into a second database, compares row counts and schema revision, and checks the
  `audit_logs` append-only trigger is present after restore. Local run output:
  `docs/reports/evidence/inc09/backup_restore_local_pg17.txt`.
* CI `deploy` job: `pg_dump` / `pg_restore` inside the running compose stack, schema revision compared.
* Not tested: restore of a large production-size database, point-in-time recovery (WAL archiving is not configured).
