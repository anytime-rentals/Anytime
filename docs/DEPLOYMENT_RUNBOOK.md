# DEPLOYMENT RUNBOOK — ANYTIME

**Target Repository:** `https://github.com/anytime-rentals/Anytime.git` (`main` @ `5d0cf0e`)  
**Scope:** End-to-end promotion workflow (`Development → Staging → Security Verification → Controlled Pilot → Production`), smoke checks, rollback procedures, and operational triage.

---

## 1. Staged Deployment Sequence

```text
1. Development (Local Docker Compose + SQLite/PG16 tests)
       │
       ▼  (./scripts/check.sh + RUN_POSTGRES_TESTS=1 pytest + PR review)
2. Staging (BLR1 Staging Droplet/App + Single-Node PG + Spaces staging bucket)
       │
       ▼  (alembic upgrade head + E2E smoke + 2-worker load/WS verification)
3. Security Verification (Staging penetration & secret/header/TLS checks)
       │
       ▼  (Manual approval + pre-deploy encrypted snapshot)
4. Controlled Pilot (1 City / BLR1 HA PostgreSQL + HA Valkey + 2 API workers)
       │
       ▼  (Monitor 5xx, WS latency, backup restore drill, partner onboarding)
5. Production (Full Multi-City Scale + Dedicated Map/Geocoding + External OTP/KYC)
```

---

## 2. Pre-Deployment Checklist (Staging & Production)

1. Confirm CI passed on target commit SHA (`ruff check app tests`, SQLite + PostgreSQL/Redis/MinIO `pytest`, `npm run typecheck`, and `next build` for `web`, `delivery`, `admin`).
2. Verify immutable container images exist for the target commit SHA (`<registry>/anytime-api:<sha>`, `-web:<sha>`, `-delivery:<sha>`, `-admin:<sha>`) with environment-specific `NEXT_PUBLIC_API_BASE_URL` and `NEXT_PUBLIC_MAP_TILE_URL` baked cleanly.
3. Verify secrets exist in runtime vault (`APP_ENV`, `JWT_SECRET_KEY`, `DATABASE_URL`, `REDIS_URL`, `STORAGE_ACCESS_KEY`, `STORAGE_SECRET_KEY`, `CORS_ORIGINS`, `EXPOSE_DEV_OTP=false`).
4. **Mandatory Pre-Migration Backup:** Trigger a managed database snapshot **and/or** run:
   ```bash
   ./scripts/backup_db_minio.sh
   # Encrypt archive before off-site transfer:
   # gpg --batch --yes --symmetric --cipher-algo AES256 <archive>
   ```

---

## 3. Standard Release Execution Steps

### Step 1: Run Database Migrations (One-Off Job Before App Rollout)

Run Alembic against the target `DATABASE_URL` from a single migration task (never concurrently from multiple starting API pods):

```bash
cd backend
alembic current
alembic upgrade head
alembic current
```

- Expected current head revision: `20261216_0010` (or newer approved revision).
- If launching a fresh environment, bootstrap the initial Super Admin **once** out-of-band:
  ```bash
  python -m app.core.bootstrap --email "<admin-email>" --password "<strong-password>" --name "Platform Super Admin"
  ```

### Step 2: Rolling Rollout of Backend API & Frontend Containers

1. Roll out backend containers (`uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2 --proxy-headers --forwarded-allow-ips="<VPC_LB_CIDR>"`).
2. Wait for Load Balancer readiness probe `GET /api/v1/health/ready` -> `200 OK` on new backend instances before draining old instances.
3. Roll out `@anytime/web`, `@anytime/delivery`, and `@anytime/admin` containers behind the load balancer.

### Step 3: Post-Deploy Smoke Verification

Execute read-only + non-destructive checks against public HTTPS/WSS endpoints:

1. **Liveness & Readiness:**
   - `GET https://api.<domain>/api/v1/health/live` -> `200 OK`
   - `GET https://api.<domain>/api/v1/health/ready` -> `200 OK` (`database: connected`, `redis.status: connected`, `storage: connected`)
2. **Swagger / Docs Disabled in Production:**
   - `GET https://api.<domain>/docs` -> `404 Not Found` (when `APP_ENV=production`)
3. **Catalog & Auth Smoke:**
   - `GET https://api.<domain>/api/v1/categories` -> `200 OK`
   - `GET https://api.<domain>/api/v1/items?limit=5` -> `200 OK`
4. **Frontend Reachability:**
   - `https://anytime.<domain>`, `https://delivery.<domain>`, `https://admin.<domain>` return `200 OK` without mixed-content or CORS errors.
5. **Security Headers Verification:** Confirm `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Cache-Control: no-store` on `/api/v1/auth/*` and `/api/v1/users/me`.

---

## 4. Health Check Endpoints Reference

| Endpoint | Purpose | Expected Healthy Output |
| --- | --- | --- |
| `GET /health` | Process alive (load balancer fast check, no DB query) | `200 {"status": "ok"}` |
| `GET /api/v1/health/live` | Kubernetes / PaaS liveness probe | `200 {"status": "ok"}` |
| `GET /api/v1/health/ready` | Deep readiness probe (DB `SELECT 1`, Redis `PING`, S3 bucket check) | `200 {"status": "ok", "database": "connected", "redis": {"status": "connected"}, "storage": "connected"}` |

---

## 5. Rollback Strategy

### Case A: Application Regression Without Breaking Schema Changes (Preferred)

1. Re-point container orchestration / App Platform back to previous immutable image tag `<previous-sha>`.
2. Confirm `/api/v1/health/ready` returns `200 OK` and verify affected workflow.
3. Keep database forward at `head` whenever additive columns/tables are backward-compatible.

### Case B: Failed or Bad Schema Migration

1. Immediately halt rollout (`traffic stays on previous app version` if pre-deployment migration failed cleanly).
2. Prefer a **tested forward-fix migration** over destructive `alembic downgrade` if partial data writes already occurred.
3. If data corruption occurred in an isolated failure window, place the API in maintenance mode, restore from the pre-deploy managed snapshot / encrypted `pg_dump` (`pg_restore` into replacement DB or WAL PITR target timestamp prior to migration), verify table counts via `scripts/restore_verify.sh`, swap `DATABASE_URL` / endpoint, and redeploy `<previous-sha>`.

---

## 6. Operational Incident Triage Playbook

| Symptom | First Diagnostic Check | Mitigation |
| --- | --- | --- |
| **Chat or Live GPS updates missing on some connections** | Check `REDIS_URL` connectivity & `/api/v1/health/ready`; check worker logs for Pub/Sub reconnect errors | Verify Managed Valkey/Redis health and private VPC security group; restart unhealthy API worker pod. |
| **`503` / Slow DB queries / Pool Timeout** | Query `/api/v1/admin/observability/metrics` (`database.pool`), inspect PostgreSQL `pg_stat_activity` | Check `(DB_POOL_SIZE + DB_MAX_OVERFLOW) * workers < max_connections`; kill stuck idle transactions or add PgBouncer / scale DB tier. |
| **Rate-limit false positives across users (`429` burst)** | Inspect `ip_address` in `security_events` table | Ensure Uvicorn `--proxy-headers` is enabled and `--forwarded-allow-ips` trusts the load balancer CIDR so users don't share the LB IP. |
| **Presigned media upload fails in browser (`CORS` / `403`)** | Check `STORAGE_PUBLIC_ENDPOINT` reachability & bucket CORS policy | Ensure `STORAGE_PUBLIC_ENDPOINT` is HTTPS and S3/Spaces CORS allows `PUT`/`GET` from frontend origins. |
| **Location search failing (`502` / `429` Nominatim)** | Check Redis cache hit rate & `NOMINATIM_MIN_INTERVAL_SECONDS` | Confirm fallback manual address entry works in UI; raise `NOMINATIM_CACHE_TTL_SECONDS` or switch `GEOCODING_PROVIDER` to dedicated geocoder. |
