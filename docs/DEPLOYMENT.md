# Deployment (cloud / multi-user) — Increment 9

**Status: prepared, NOT deployed.** No public deployment exists or was made. Hosting provider, region, domain and
budget are **owner decisions** (mission §2 rule 6). The desktop app (Tauri + SQLite, loopback-only API, per-launch
token) is unchanged and remains the default.

## 1. Architecture

```
Internet ──443/80──► Caddy (TLS: Let's Encrypt or internal CA, HTTP→HTTPS 308, HSTS)
                       │  X-Forwarded-Proto: https, X-Forwarded-For
                       ▼
                 backend  (uvicorn, 2 workers, GTS_DEPLOYMENT_MODE=cloud, no background loops)  ──┐
                 scheduler(uvicorn, 1 worker, loopback only, runs paper/market/news/forward loops) ─┤
                 migrate  (one-shot: alembic upgrade head, before backend/scheduler start)         ─┤
                                                                                                    ▼
                                                               PostgreSQL 17 (no published port, volume pgdata)
```

Files:

| File | Purpose |
|---|---|
| `infrastructure/docker/Dockerfile` | Multi-stage: builds the web panel (Node 22), Python 3.12 runtime, non-root user `gts` (uid 10001), `HEALTHCHECK` on `/api/v1/health/ready`, exec-form `uvicorn` (PID 1 gets SIGTERM) |
| `infrastructure/deployment/docker-compose.prod.yml` | postgres, migrate, backend, scheduler, caddy; resource limits; read-only root FS + tmpfs; `no-new-privileges`; `cap_drop: ALL` for app containers; log rotation |
| `infrastructure/deployment/Caddyfile` | TLS, compression, body limit 64 MB, active health check, JSON access log |
| `infrastructure/deployment/.env.example` | The only values to fill in (no secret is committed) |
| `infrastructure/scripts/backup.sh`, `restore.sh` | See `docs/BACKUP_RESTORE.md` |

## 2. Secure configuration (environment)

Set by the image: `GTS_ENV=production GTS_DEPLOYMENT_MODE=cloud GTS_AUTH_MODE=users GTS_TRUST_PROXY_HEADERS=true
GTS_RATE_LIMIT_BACKEND=database GTS_SECRET_BACKEND=database GTS_SERVE_UI=true`.

Set in `.env` (required): `GTS_DOMAIN`, `GTS_TLS` (`internal` or an e-mail for ACME), `POSTGRES_PASSWORD`,
`GTS_DATA_ENCRYPTION_KEY` (Fernet key; encrypts TOTP secrets and per-user API keys), `GTS_CORS_ORIGINS`
(JSON list of exact `https://` origins). Optional: `GTS_ERROR_WEBHOOK_URL`, `GTS_SESSION_TTL_HOURS` (12),
`GTS_SESSION_IDLE_MINUTES` (60), `GTS_LOGIN_MAX_FAILURES_PER_ACCOUNT` (5), `GTS_LOGIN_MAX_ATTEMPTS_PER_IP` (30),
`GTS_LOGIN_WINDOW_SECONDS` (300).

The application refuses to start in cloud mode when: `GTS_AUTH_MODE` is not `users`; a CORS origin is `*`, not
`https://`, or a loopback origin; production uses the in-memory rate limiter. `GTS_TRADING_ENABLED=true` is refused in
every mode. In cloud mode the local owner token (`X-GTS-Token`) is never accepted, API docs / OpenAPI are disabled,
plain-HTTP requests get `400 TLS_REQUIRED` (health probes excepted) and environment-variable secrets are not used
(one variable would be shared by every tenant).

## 3. First start

```bash
cd infrastructure/deployment
cp .env.example .env    # fill in; keep it out of Git
docker compose -f docker-compose.prod.yml --env-file .env up -d --build --wait
# give the built-in owner account a password (read from stdin, one line, 10+ characters):
docker compose -f docker-compose.prod.yml run --rm -T backend python gts_server.py --set-owner-password
```

> The owner signs in as `owner@local.gts` (changing that e-mail is not implemented yet - OPEN), then enables MFA in
> Settings → Security and creates the other accounts there (admin / viewer).

## 4. Migration procedure

1. Back up (`docs/BACKUP_RESTORE.md`).
2. `docker compose -f docker-compose.prod.yml build` (new image).
3. `docker compose -f docker-compose.prod.yml up -d` — the `migrate` service runs `alembic upgrade head` first;
   `backend` and `scheduler` start only after it completed successfully (`service_completed_successfully`).
4. Verify `https://<domain>/api/v1/health/ready` reports the expected `schema` revision.
5. Rollback: restore the backup taken in step 1 with the previous image (downgrades are tested in CI —
   `alembic downgrade base` / `upgrade head` on PostgreSQL 17 — but restoring the backup is the supported rollback).

Every migration runs on SQLite (desktop) and PostgreSQL; CI runs `alembic upgrade head`, `alembic check`,
`downgrade base`, `upgrade head` on PostgreSQL 17 and a data-carrying migration test for 0012.

## 5. Health, graceful shutdown, monitoring, error reporting

* `GET /api/v1/health/live` — process alive (public).
* `GET /api/v1/health/ready` — database reachable + schema revision (public; used by Docker and Caddy).
* `GET /api/v1/health/metrics` — admin only; per-worker counters: requests by status class, TLS refusals,
  unhandled errors, latency sum. Scrape each worker or rely on Caddy's access log for totals.
* Graceful shutdown: SIGTERM → uvicorn stops accepting, finishes in-flight requests (`--timeout-graceful-shutdown 20`),
  the lifespan stops background loops and releases connectors; compose waits `stop_grace_period: 30s` (60 s for
  PostgreSQL). CI checks exit code 0 and the "Application shutdown complete" log line.
* Error reporting: unhandled exceptions are logged (secrets redacted) and, when `GTS_ERROR_WEBHOOK_URL` is set, posted
  as `{type, method, route, request_id, at}` only — no bodies, headers or values. Every response carries `X-Request-ID`.

## 6. Resource limits (compose defaults; tune to the chosen host)

| Service | CPU | Memory |
|---|---|---|
| postgres | 1.0 | 1 GiB |
| backend | 1.5 | 1 GiB |
| scheduler | 0.5 | 768 MiB |
| migrate | 0.5 | 512 MiB |
| caddy | 0.5 | 256 MiB |

## 7. Verified vs not verified

* CI-verified (job `deploy`): image build, stack start with health checks, HTTPS via Caddy internal CA, HTTP→HTTPS
  redirect, HSTS/CSP/X-Frame-Options headers, 401 without a session, owner token refused, plain HTTP to the backend
  refused with `TLS_REQUIRED`, web panel served with its CSP, backup + restore inside the stack, memory limit and
  read-only root FS applied, graceful shutdown with exit code 0.
* NOT verified: a real public host, Let's Encrypt issuance on a real domain, load / soak tests, multi-host scaling,
  off-site backup storage, alerting. These depend on the owner's hosting decision.
