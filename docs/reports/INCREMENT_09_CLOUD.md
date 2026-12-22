# Increment 9 — Cloud & multi-user security

Branch `feature/roadmap-completion` · Date 2026-12-22 · Mission spec §11 (and §2, §13–15)

Status vocabulary (§14): PASS · FIXED · CI-VERIFIED · PARTIAL · OPEN · BLOCKED · NOT TESTED · OWNER DECISION.

**Honest headline:** authentication, sessions, rate limiting, MFA, cloud-mode rules, security headers, append-only
audit, RBAC and tenant isolation were hardened. Authentication and viewer-RBAC tests enumerate every route; tenant
isolation is covered by a systematic test over every route that takes a resource ID (added after the independent review
found a cross-tenant strategy-version gap, finding B1 — see `docs/reports/REVIEW_FIXES.md`). A production
deployment architecture (Docker image, compose stack with PostgreSQL + Caddy TLS, backup/restore) exists and is
smoke-tested in CI on a throwaway runner. **Nothing was deployed publicly** — hosting is an owner decision. No
third-party penetration test was done.

## 1. Commits

| Commit | Content |
|---|---|
| `329a326` | Argon2id + rehash-on-login, sessions (absolute + idle expiry, rotation, device list, revocation), TOTP MFA, login rate limits (bounded memory / DB), per-user idempotency (#43), audit triggers, migration `0012_cloud_security`, data migration test |
| `0e8c590` | cloud hardening: owner token off in cloud, cloud config validation, TLS enforcement + HSTS, security headers + CSP, docs off in cloud, env secret fallback local-only, log redaction, `/health/ready`, `/health/metrics`, error hook; RBAC / tenant tests |
| `4872c3b` | gitleaks false positive (public RFC 6238 seed) marked |
| `2fec42f` | web panel sign-in (with TOTP step), Settings → Security sessions/password/MFA, user disable + revoke sessions; component tests; `.gitleaksignore` |
| `4cf6e3b` | encrypted per-user secret store for cloud (`GTS_SECRET_BACKEND=database`), migration `0013_user_secrets` |
| `f645ac4` | Dockerfile, docker-compose.prod.yml, Caddyfile, .env.example, backup.sh / restore.sh / test; CI backup test + `deploy` job |
| `8c56911` | docs `DEPLOYMENT.md`, `SECURITY.md`, `BACKUP_RESTORE.md` |
| `0b0bd51` | XSS review fix: code highlighter tokenizer (+ test) |
| `eea1680` | CI deploy job uses the non-loopback host `gts.test` |
| this report commit | reports, evidence, KNOWN_ISSUES |

## 2. Authentication (§11.1)

| Item | Status | Evidence |
|---|---|---|
| Standard, resistant password hashing | FIXED | Argon2id (argon2-cffi, t=3, 64 MiB, p=4) replaces PBKDF2 for new hashes |
| PBKDF2 vs Argon2id review + migration | FIXED | PBKDF2-SHA256 600k was acceptable (OWASP minimum) but not memory-hard; legacy hashes still verify and are re-hashed at the next successful login (`auth.password_rehashed` audited) — `test_login_rehashes_legacy_pbkdf2` |
| Session expiration | FIXED | absolute 12 h + idle 60 min (configurable); `test_session_rotation_listing_revocation_and_expiry` |
| Session rotation | FIXED | `POST /auth/refresh` (old token revoked immediately) |
| Session revocation | FIXED | logout, per session, all others, admin per user |
| Device / session management | FIXED | `GET /auth/sessions` (IP, user agent, last seen, MFA, current); UI Settings → Security; `security-sessions.test.tsx` |
| Login brute-force protection | FIXED | 5 failures / 300 s per account (blocks even the right password), constant-time path for unknown e-mails; `test_account_lockout_and_ip_limit` |
| Rate limit per IP and per account | FIXED | IP 30 attempts / 300 s; client IP from the trusted proxy's last X-Forwarded-For hop only when `GTS_TRUST_PROXY_HEADERS` |
| Bounded rate-limit memory | FIXED | LRU-bounded (10 000 keys) — `test_memory_limiter_is_bounded` (10 000 keys inserted, 100 kept) |
| Shared backend for multiple workers | FIXED | `auth_rate_limits` table; required for cloud production (start-up check) — `test_database_limiter_is_shared_between_workers` |
| MFA / TOTP | FIXED | RFC 6238 (vector test), replay-safe, Fernet-encrypted secret, enrol/enable/disable, login step in the web panel — `test_mfa_enrol_login_replay_and_disable`; recovery codes OPEN (#65) |
| Password change control | FIXED | current password required, rate-limited, must differ, other sessions revoked |
| Sessions of disabled users | FIXED | deactivation, role change and admin password reset revoke every session — `test_password_change_and_admin_actions_revoke_sessions` |

## 3. Security fixes (§11.2)

| Item | Status | Evidence |
|---|---|---|
| Owner token bypass off in cloud mode | FIXED · CI-VERIFIED | `X-GTS-Token` ignored in cloud; cloud requires users mode — `test_cloud_mode_owner_token_off_tls_hsts_docs`; CI `deploy`: token → 401 |
| Env secrets not shared across tenants | FIXED | env fallback only in local mode; cloud per-user encrypted DB store — `test_env_secret_fallback_is_local_only`, `test_cloud_database_secret_store_is_encrypted_and_per_user` |
| Strict CORS allowlist | FIXED | cloud refuses `*`, non-https, loopback origins; preflight from another origin gets no ACAO — `test_cloud_settings_validation` |
| TLS enforcement (cloud) | FIXED · CI-VERIFIED | Caddy TLS + 308 redirect + HSTS; app refuses plain HTTP with `400 TLS_REQUIRED` (probes excepted); CI `deploy` checks all three |
| CSRF review | PASS (n/a by design) | bearer header auth, no cookies → no ambient credentials |
| XSS review | FIXED | one `dangerouslySetInnerHTML` (code editor overlay) hardened with an escaping tokenizer — `highlight-xss.test.ts`; strict CSP |
| Cookies HttpOnly/Secure/SameSite | PASS (n/a) | no cookies are set (documented requirement if ever added) |
| CSP kept and strengthened | FIXED | UI CSP mirrors the Tauri CSP + `object-src 'none'`, `base-uri 'none'`, `frame-ancestors 'none'`; API `default-src 'none'` — `test_security_headers`; CI checks both via Caddy |
| Security headers | FIXED · CI-VERIFIED | nosniff, X-Frame-Options DENY, Referrer-Policy, Permissions-Policy, COOP, CORP, no-store, HSTS (cloud), X-Request-ID |
| Rate limiting coordinated across workers | FIXED | DB backend (above) |
| Audit log not deletable / alterable | FIXED | ORM guard + DB triggers (PostgreSQL function trigger, SQLite triggers) — `test_migration_0012_*` (UPDATE and DELETE refused on both engines), `test_audit_log_has_no_write_route`; trigger survives backup/restore |
| No sensitive data in logs | FIXED | redaction of bearer tokens, password/token/secret/api_key/totp/authorization values, otpauth secrets; login with a password leaves no trace in logs or audit — `test_no_secrets_in_logs_or_audit` |
| RBAC on every endpoint | FIXED | route enumeration: every route except 4 public probes depends on authentication; a viewer gets 403 on every mutating + admin route (all called, >60) — `test_every_route_requires_authentication_except_the_public_probes`, `test_viewer_is_refused_on_every_mutating_route_and_admin_routes` |
| Tenant isolation | FIXED (after review B1) | The review found `/backtests`, `/backtests/walk-forward` and `/signals/scan` accepted another user's strategy version (and the audit found order `strategy_id` unchecked); fixed in `014f5fb` (404). `tests/test_review_tenant_isolation.py` enumerates every route parameter carrying a resource ID and calls each with the other user's ID (coverage enforced; admin user management exempt by design, #81); plus `test_tenant_isolation_and_per_user_idempotency_key`; tenant = user, admin is global (#66, DECISION) |
| KNOWN_ISSUES #43 idempotency key per user | FIXED | `orders.user_id` backfilled, unique `(user_id, idempotency_key)`; same key accepted for another user, replayed for the same user |

## 4. Deployment (§11.3) — nothing deployed

| Item | Status | Evidence |
|---|---|---|
| PostgreSQL production | CI-VERIFIED (throwaway runner) | compose `postgres:17-alpine`, no published port, health check |
| Secure configuration | FIXED | `.env.example` only; start-up validation of cloud settings; secrets via env file, never in Git |
| Reverse proxy | CI-VERIFIED | Caddy 2 (`Caddyfile`), active health checks, body limit |
| TLS | CI-VERIFIED (internal CA) | Let's Encrypt on a real domain NOT TESTED (#68) |
| Health checks | CI-VERIFIED | `/health/live`, `/health/ready` (DB + schema revision) in Docker `HEALTHCHECK`, compose `--wait`, Caddy |
| Graceful shutdown | CI-VERIFIED | SIGTERM → exit code 0, "Application shutdown complete" logged (deploy job) |
| Backup / Restore | CI-VERIFIED | `backup.sh` / `restore.sh` tested against the PostgreSQL 17 service (refuses without `--yes`, refuses corrupted dump, row counts + revision + audit trigger after restore) and inside the compose stack; local run `evidence/inc09/backup_restore_local_pg17.txt` |
| Migration | CI-VERIFIED | one-shot `migrate` service gates `backend`/`scheduler`; data migration test for 0012 on SQLite + PostgreSQL |
| Monitoring | PARTIAL | `/health/metrics` (admin, per worker); no Prometheus/alerting (#67) |
| Error reporting | PARTIAL | redacted log + optional webhook (`type, method, route, request_id, at`); no hosted service chosen |
| Resource limits | CI-VERIFIED | compose `deploy.resources.limits` applied (deploy job checks the memory limit), read-only root FS, `cap_drop: ALL`, `no-new-privileges` |
| Public deploy | OWNER DECISION | not done (§11.3 "no public deploy without owner choice") |
| Docs | PASS | `docs/DEPLOYMENT.md`, `docs/SECURITY.md`, `docs/BACKUP_RESTORE.md` |

## 5. Test counts

* `tests/test_inc09_security.py` 20 + `tests/test_inc09_migration.py` 1 on SQLite (21 passed) + 1 PostgreSQL migration
  test; `tests/test_v1_auth_ai.py::test_password_hashing` updated for Argon2id.
* Frontend: `security-sessions.test.tsx` (3), `highlight-xss.test.ts` (2).
* Full backend suite (local SQLite): **441 passed, 51 skipped**; local PostgreSQL 17 (`-m postgres`): 51 passed.
* CI run 51025565460 on `eea1680`: backend (SQLite 441 passed / 51 skipped, PostgreSQL 51 passed, backup/restore), frontend (83 tests), deploy, windows — **all green** (`evidence/inc09/CI_RUNS.md`).

## 6. Database

* `0012_cloud_security`: `users` (+password_changed_at, totp_secret_enc, totp_enabled, totp_last_step),
  `user_sessions` (+last_seen_at, ip, user_agent, revoke_reason, mfa), new `auth_rate_limits`, `orders.user_id`
  (backfilled, NOT NULL, FK) with unique `(user_id, idempotency_key)` replacing the global unique key, audit triggers.
* `0013_user_secrets`: new `user_secrets` (encrypted values).
* Upgrade / `alembic check` / downgrade on SQLite and PostgreSQL 17.

## 7. Owner decisions and open items

* OWNER DECISION: cloud host, region, domain, budget; off-site backup storage; whether a multi-organisation tenant model
  is needed (#66).
* OPEN: MFA recovery codes / e-mail reset / WebAuthn / owner e-mail change (#65), metrics + alerting (#67),
  scheduler replication (#69), fixed-window rate limits (#70), trigger re-creation in future SQLite batch migrations
  of `audit_logs` (#71).
* NOT TESTED: real domain TLS, load/soak, PITR (#68).

## 8. Evidence (`docs/reports/evidence/inc09/`, SHA-256 in `SHA256SUMS.txt`)

* `inc09_pytest_security.txt` — verbose pytest output (security + migration tests).
* `backup_restore_local_pg17.txt` — backup/restore test against a local PostgreSQL 17.
* `full_backend_suite_local_sqlite.txt` — full suite summary.
* `CI_RUNS.md` — CI run ids, job results and deploy-job excerpts.
