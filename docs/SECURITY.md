# Security — Increments 8 and 9

Earlier baseline documents: `docs/security/SECURITY_BASELINE.md`, `docs/security/THREAT_MODEL.md`. This file describes
the controls as they exist in code after Increment 9, with the tests that prove each one. Nothing here has been
penetration-tested by a third party, and no cloud deployment exists.

## 1. Live trading lock (Increment 8)

* No broker-specific live adapter is shipped. `app/services/live_gate.py: REAL_ADAPTERS = ()` → gate status
  `LIVE_ADAPTER_NOT_INCLUDED`, `allowed=false`, always.
* The gate evaluates 14 conditions (owner approval, broker, account, data provider, verified specs, complete risk
  policy, live reconciliation, emergency stop, idempotency, order-state recovery, audit trail, secure secrets,
  explicit live mode, live adapter). All must pass; a test satisfies the first 13 and proves the gate stays closed.
* The gate reads no environment variable (AST test). `GTS_TRADING_ENABLED=true` is refused at start-up; eight other
  plausible flag names are tested to change nothing.
* Owner approval: requested by an admin, approved only by the `owner` role with the typed phrase
  `I APPROVE LIVE TRADING ON <account>`, expires after 30 days, invalidated when the risk policy is re-confirmed,
  revocable; every step is in the audit log.
* No API route can reach a broker adapter (static test). The only adapter is the in-memory `SimulatorBroker` (FIXTURE).

## 2. Authentication (Increment 9)

| Control | Implementation | Tests |
|---|---|---|
| Password hashing | Argon2id (argon2-cffi; t=3, m=64 MiB, p=4). v1.0.0 PBKDF2-SHA256 (600k) hashes still verify and are re-hashed at the next login | `test_argon2id_and_legacy_pbkdf2`, `test_login_rehashes_legacy_pbkdf2` |
| Session tokens | 256-bit random, only SHA-256 stored, `Authorization: Bearer` (no cookies) | — |
| Expiry | absolute (`GTS_SESSION_TTL_HOURS`, 12 h) and idle (`GTS_SESSION_IDLE_MINUTES`, 60 min) | `test_session_rotation_listing_revocation_and_expiry` |
| Rotation | `POST /auth/refresh` issues a new token and revokes the old one | same |
| Device management | `GET /auth/sessions`, `DELETE /auth/sessions/{id}`, `POST /auth/sessions/revoke-others`; admin `GET /auth/users/{id}/sessions`, `POST /auth/users/{id}/revoke-sessions`; UI in Settings → Security | same + `test_admin_can_list_and_revoke_another_users_sessions` |
| Revocation on account change | password change (other sessions), admin reset, deactivation, role change, MFA enable | `test_password_change_and_admin_actions_revoke_sessions` |
| Brute force | per account: 5 failures / 300 s (also blocks the right password); per IP: 30 attempts / 300 s; constant work for unknown e-mails | `test_account_lockout_and_ip_limit` |
| Rate-limit memory | in-memory backend bounded (LRU, `GTS_RATE_LIMIT_MEMORY_MAX_KEYS`, 10 000); database backend (`auth_rate_limits`) shared by all workers, required in cloud production | `test_memory_limiter_is_bounded`, `test_database_limiter_is_shared_between_workers` |
| MFA | TOTP RFC 6238 (stdlib), ±1 step, replay refused, secret Fernet-encrypted with `GTS_DATA_ENCRYPTION_KEY`; enrol / enable / disable (password + code); login asks for the code | `test_totp_rfc6238_vector`, `test_mfa_enrol_login_replay_and_disable`, frontend `security-sessions.test.tsx` |
| Password change | current password required, rate-limited, must differ | covered above |

Not implemented (OPEN): MFA recovery codes, e-mail verification / password reset by e-mail, WebAuthn, changing the
built-in owner's e-mail, an organisation (tenant) model above single users.

## 3. Cloud-mode hardening

| Item | Implementation | Test |
|---|---|---|
| Owner token bypass | `X-GTS-Token` ignored when `GTS_DEPLOYMENT_MODE=cloud`; cloud requires `GTS_AUTH_MODE=users` | `test_cloud_mode_owner_token_off_tls_hsts_docs`, CI `deploy` |
| Secrets per tenant | env fallback `GTS_<NAME>` only in local mode; cloud uses `GTS_SECRET_BACKEND=database` (Fernet, per user key) | `test_env_secret_fallback_is_local_only`, `test_cloud_database_secret_store_is_encrypted_and_per_user` |
| CORS | exact allowlist; cloud refuses `*`, non-https and loopback origins; `allow_credentials=false` | `test_cloud_settings_validation`, preflight assertions |
| TLS | Caddy terminates TLS (HTTP→HTTPS 308, HSTS); the app refuses non-https requests in cloud mode (`400 TLS_REQUIRED`), trusting `X-Forwarded-Proto` only with `GTS_TRUST_PROXY_HEADERS` | cloud test + CI `deploy` |
| CSRF | not applicable by design: authentication is a bearer header that browsers never attach automatically; no cookies are set | — |
| XSS | React escaping. The one `dangerouslySetInnerHTML` (strategy code editor overlay, `Builder.tsx`) used a regex chain that escaped only `&` and `<` and could re-wrap its own inserted attributes; it was replaced by a single-pass tokenizer that escapes every character (`features/builder/highlight.ts`). Strict CSP (`script-src 'self'`, no `unsafe-eval`, `object-src 'none'`, `frame-ancestors 'none'`); API responses `default-src 'none'` | `test_security_headers`, frontend `highlight-xss.test.ts` |
| Cookies | none are used (if introduced: HttpOnly, Secure, SameSite=Strict required) | — |
| Security headers | nosniff, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, Permissions-Policy, COOP, CORP, `Cache-Control: no-store` on the API, HSTS in cloud, `X-Request-ID` | `test_security_headers` |
| Audit log | append-only: ORM guard (unit-of-work and bulk) + DB triggers on PostgreSQL and SQLite (migration 0012); no route writes or deletes audit rows | `test_audit_log_is_append_only_in_the_orm`, `test_migration_0012_*`, `test_audit_log_has_no_write_route`, backup test checks the trigger survives restore |
| Sensitive data in logs | redaction of bearer tokens, `password/token/secret/api_key/totp/authorization` values and otpauth secrets; passwords never in audit rows | `test_no_secrets_in_logs_or_audit` |
| RBAC | every route except `health/live`, `health/ready`, `auth/status`, `auth/login` depends on authentication (route enumeration); a viewer gets 403 on every mutating and every admin route (all enumerated routes called) | `test_every_route_requires_authentication_except_the_public_probes`, `test_viewer_is_refused_on_every_mutating_route_and_admin_routes` |
| Tenant isolation | every user-owned row carries `user_id`; cross-user ids answer 404; idempotency keys are per user (#43) | `test_tenant_isolation_and_per_user_idempotency_key`, `test_review_tenant_isolation.py` (every route parameter carrying a resource ID, coverage enforced by route enumeration) |

Roles: `owner` (everything, including live approval), `admin` (read/write, user administration — global across users),
`viewer` (read-only + own session/password/MFA). An `admin` is therefore a cross-tenant administrator; a hosted,
multi-organisation service would need an organisation model (OWNER DECISION / OPEN).

## 4. Reporting

Security issues: contact the repository owner privately; do not open a public issue.
