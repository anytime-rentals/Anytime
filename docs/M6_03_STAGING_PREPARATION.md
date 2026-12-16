# M6-03 STAGING DEPLOYMENT PREPARATION — ANYTIME

**Account Owner:** `anytimeedo@gmail.com` (`https://github.com/anytime-rentals/Anytime.git` @ `0ce4a17`)  
**Already Created Accounts:** DigitalOcean (`anytimeedo@gmail.com`), Cloudflare (`anytimeedo@gmail.com`)  
**Current Constraints:** Domain not finalized, no approved hosting budget yet, **no cloud resources provisioned, no billing added, no domain purchased**.

---

## 1. Audit of M6-01 & M6-02 Architecture (Gaps Resolved for Staging)

Inspecting M6-01 (`docs/DEPLOYMENT_ARCHITECTURE.md`, `docs/DEPLOYMENT_RUNBOOK.md`) and M6-02 (`infrastructure/docker-compose.prod.yml`, `infrastructure/backend.Dockerfile`, `infrastructure/frontend.Dockerfile`) surfaced four staging readiness gaps resolved in this preparation:

1. **Missing Reverse Proxy / HTTPS & WSS Termination in Compose:** `docker-compose.prod.yml` exposed raw HTTP ports (`3100–3102`, `8100`, `9100`). Staging adds `infrastructure/staging/Caddyfile` + `infrastructure/staging/docker-compose.staging.yml` (`caddy:2.11.9-alpine`) for automatic HTTPS (`Let's Encrypt` via `ACME_EMAIL=anytimeedo@gmail.com`), HTTP/1.1 WebSocket upgrade (`wss://`), security headers, and `26MB` upload limit matching `MAX_REQUEST_BODY_BYTES=26214400`.
2. **Domain Dependency in CORS, Presigned Storage & Next.js Build Args:** `NEXT_PUBLIC_API_BASE_URL` (baked at frontend image build time) and `CORS_ORIGINS` defaulted to `localhost`. Staging is now **domain-independent** using parameterized hosts (`WEB_HOST`, `DELIVERY_HOST`, `ADMIN_HOST`, `API_HOST`) that work immediately with zero-cost `sslip.io` wildcard IP DNS (`<STAGING_IP>.sslip.io`) and swap cleanly to the final purchased domain via `.env.staging` edits only.
3. **1 GiB Managed PostgreSQL Connection Pool Exhaustion Risk:** `backend/app/config/settings.py` defaults to `DB_POOL_SIZE=20`, `DB_MAX_OVERFLOW=20` per Uvicorn worker (`80` connections across 2 workers), which exceeds DigitalOcean's 1 GiB Managed PostgreSQL connection limit (`~25` connections). Staging explicitly sets `DB_POOL_SIZE=5`, `DB_MAX_OVERFLOW=5`, `UVICORN_WORKERS=2` (`20` max connections), enforced by `scripts/validate_staging_env.py`.
4. **Optional Lean Stateful Mode vs Managed Stateful Tier:** `docker-compose.staging.yml` isolates `postgres:16-alpine`, `redis:7-alpine`, and `pgsty/minio:RELEASE.2026-08-04T00-00-00Z` under `--profile local-infra` so staging can deploy either with DigitalOcean Managed Postgres/Valkey/Spaces or lean inside a single droplet depending on budget approval.

---

## 2. Domain-Independent Staging Routing & DNS Plan

Before a permanent brand domain is purchased:

- **Mechanism:** Map the provisioned staging Droplet's public IPv4 (e.g., `203.0.113.10` -> `203-0-113-10.sslip.io`) into `.env.staging`:
  - `WEB_HOST=<IP-DASHED>.sslip.io` -> `web:3000`
  - `DELIVERY_HOST=delivery.<IP-DASHED>.sslip.io` -> `delivery:3001`
  - `ADMIN_HOST=admin.<IP-DASHED>.sslip.io` -> `admin:3002`
  - `API_HOST=api.<IP-DASHED>.sslip.io` -> `backend:8000`
- **TLS & WebSockets:** Caddy automatically issues valid Let's Encrypt certificates for `.sslip.io` subdomains (`https://` and `wss://`) on ports `80`/`443` with `120s` read/write transport timeouts for idle WebSockets (`/api/v1/chat/ws/jobs/*`, `/api/v1/location/ws/delivery-jobs/*`).
- **Seamless Cutover to Final Domain + Cloudflare:** Once the official domain is purchased under `anytimeedo@gmail.com` and added to Anytime's Cloudflare account:
  1. Add `A` records in Cloudflare pointing `staging`, `delivery-staging`, `admin-staging`, `api-staging` to the staging IP (`Full (Strict)` SSL mode).
  2. Update `WEB_HOST`, `DELIVERY_HOST`, `ADMIN_HOST`, `API_HOST`, `CORS_ORIGINS`, `NEXT_PUBLIC_API_BASE_URL` in `.env.staging`.
  3. Rebuild frontend images with the updated `NEXT_PUBLIC_API_BASE_URL` and run `docker compose up -d`.

---

## 3. Environment Variable & Secrets Mapping

- **Template:** `infrastructure/staging/.env.staging.example`
- **Pre-Flight Validator:** `python scripts/validate_staging_env.py /path/to/.env.staging` (validates without printing any secret).
- **Storage Rule:** Store actual secret values **only** in Anytime's company password vault (`anytimeedo@gmail.com`), GitHub `staging` Environment Secrets (`anytime-rentals/Anytime`), and DigitalOcean environment secrets — **never in Git**.

| Group | Variables | Where Set | Requirements |
| --- | --- | --- | --- |
| **Runtime & CORS** | `APP_ENV=staging`, `EXPOSE_DEV_OTP=false`, `CORS_ORIGINS` | Runtime `.env.staging` | Exact HTTPS origins (`WEB_HOST`, `DELIVERY_HOST`, `ADMIN_HOST`) |
| **Frontend Build Args** | `NEXT_PUBLIC_API_BASE_URL`, `NEXT_PUBLIC_MAP_TILE_URL`, `NEXT_PUBLIC_APP_ENV=staging` | Build time (`frontend.Dockerfile`) | Must point to `https://$API_HOST/api/v1` |
| **Auth Secrets** | `JWT_SECRET_KEY` | Vault / GitHub Env Secret | `>= 64` random chars (`secrets.token_hex(32)`) |
| **PostgreSQL 16** | `DATABASE_URL`, `DB_POOL_SIZE=5`, `DB_MAX_OVERFLOW=5`, `UVICORN_WORKERS=2` | Vault / GitHub Env Secret | `?sslmode=require` on Managed PG; pool math `<= MAX_DB_CONNECTIONS` |
| **Valkey / Redis** | `REDIS_URL` | Vault / GitHub Env Secret | `rediss://default:<pass>@<host>:25061/0` (or `redis://:...` in VPC) |
| **Private Object Storage** | `STORAGE_ENDPOINT`, `STORAGE_PUBLIC_ENDPOINT`, `STORAGE_BUCKET`, `STORAGE_ACCESS_KEY`, `STORAGE_SECRET_KEY`, `STORAGE_REGION=blr1` | Vault / GitHub Env Secret | Private bucket ACL + CORS limited to `CORS_ORIGINS` (`PUT`, `GET`, `HEAD`) |
| **Maps & Retention** | `NOMINATIM_USER_AGENT=AnytimeMarketplace/1.0 (anytimeedo@gmail.com)`, `CHAT_RETENTION_DAYS=30`, `NOTIFICATION_RETENTION_DAYS=90`, `KYC_RETENTION_DAYS=90` | Runtime `.env.staging` | Never use personal email or `.local` in staging |

---

## 4. Database, Redis/Valkey & Private Object Storage Configuration

1. **PostgreSQL 16 (DigitalOcean Managed `BLR1` or `local-infra`):**
   - Enforce TLS (`sslmode=require`) and Private VPC Trusted Sources (staging droplet IP/VPC only — zero public `0.0.0.0/0` DB ingress).
   - Enable automated daily backups + Point-in-Time Recovery (PITR) on Managed DB.
   - Run `migrate` container (`alembic upgrade head`) once before `backend` starts; bootstrap initial staging admin out-of-band via `python -m app.core.bootstrap`.
2. **Redis 7 / Managed Valkey (`BLR1`):**
   - Required for multi-worker WebSocket Pub/Sub (`realtime_broker`), IP/account brute-force rate limiting, public profile TTL caching (`300s`), and Nominatim cache (`3600s`).
   - Restrict inbound access strictly to Staging VPC; enable AOF persistence + password auth (`requirepass` / `rediss://`).
3. **Private S3 / DigitalOcean Spaces (`blr1`):**
   - Bucket `anytime-staging-media` must block public listing/access; all evidence, KYC docs, avatars, and listing uploads route through `StorageProviderProtocol`.
   - Set bucket CORS XML/rule allowing `PUT` and `GET` exclusively from `CORS_ORIGINS` with exposed header `ETag` and allowed headers `Content-Type`, `x-amz-*`.

---

## 5. Backup, Monitoring, Logging & Recovery Review

- **Existing Tooling Audited:**
  - `scripts/backup_db_minio.sh`: Takes consistent `pg_dump -Fc` snapshot + object tarball + `SHA256SUMS`.
  - `scripts/restore_verify.sh`: Performs non-destructive checksum verification, restores dump into isolated `anytime_restore_verify`, compares 7 core table counts, and drops the temp DB.
  - `backend/app/services/observability.py`: Emits redacted structured JSON logs (`SENSITIVE_KEYS` redacts passwords, tokens, OTPs, handover codes, KYC docs).
- **Staging Operational Hardening Additions Needed When Provisioned:**
  1. **Backup Encryption & Off-Site Sync:** Wrap `backup_db_minio.sh` output with `gpg --batch --yes --symmetric --cipher-algo AES256` (passphrase held solely in `anytimeedo@gmail.com` vault) and sync off-host to a secondary encrypted backup bucket.
  2. **Scheduled Ops Cron on Staging Host / Worker:**
     - `02:00 UTC` daily: Encrypted backup + weekly `restore_verify.sh` drill.
     - `03:00 UTC` daily: Retention purge (`POST /api/v1/admin/retention/purge` or internal CLI runner) + expired evidence upload cleanup (`cleanup-expired`).
  3. **Health & Uptime Monitoring:** Poll `https://$API_HOST/api/v1/health/ready` (`200 OK`, checking DB + Redis + Storage) from external monitor (Grafana Cloud / Better Stack free tier or UptimeRobot under `anytimeedo@gmail.com`) alerting `anytimeedo@gmail.com` on non-200 or `> 2s` latency.

---

## 6. External Services Cost & Billing Classification

| Service | Free / Already Available Tier | Requires Paid Account / Billing Method | Staging Necessity |
| --- | --- | --- | --- |
| **GitHub Org & Actions + GHCR (`anytime-rentals`)** | Free org + public/standard CI minutes | Only if exceeding free private minutes/GB | Ready now (`ci.yml`, `containers.yml`) |
| **Cloudflare (`anytimeedo@gmail.com`)** | Free DNS, Universal TLS, basic WAF | Pro (`$20/mo`) optional later | Account ready (waiting domain) |
| **Staging IP Wildcard DNS (`sslip.io` + Let's Encrypt)** | `$0` (no registration required) | Never | Ready for domain-less staging |
| **DigitalOcean `BLR1` Compute / Managed DB / Valkey / Spaces (`anytimeedo@gmail.com`)** | None without active billing method/credits | **Yes** (~`$24–$44/mo` Staging; ~`$140–$242/mo` Pilot + 18% GST) | **Blocked on billing/budget approval** |
| **Domain Registrar (Official Anytime Domain)** | None | **Yes** (~`$10–$15/yr`) | Deferred for domain-independent staging; **Required for Pilot** |
| **Commercial OSM Map Tiles (`Stadia Maps` / `MapTiler`)** | Free dev/non-commercial testing tiers only | **Yes** (`~$20–$30/mo` for commercial Pilot) | Staging uses community OSM cautiously; **Required before public Pilot** |
| **Transactional Email (`Resend` / `SES` / `Postmark`)** | SES/Resend low-volume free tiers (needs verified domain) | Paid beyond free tier; SES needs AWS billing | `EXPOSE_DEV_OTP=false`; needed when testing real email OTP/resets in Pilot |
| **India DLT SMS Gateway (`MSG91` / `Gupshup` / `Twilio`)** | None | **Yes** (DLT entity fee + SMS credits) | Required before SMS OTP verification goes live |
| **External Monitoring / Logs (`Better Stack` / `Grafana Cloud` / `Sentry`)** | Free starter tiers | Paid at higher retention/volume | Free tier sufficient for Staging |
| **Off-Site Encrypted Backup Bucket (`Spaces` / `R2`)** | R2 10 GB free (needs Cloudflare billing method) | **Yes** (~`$2–$5/mo`) | Required before Pilot data retention |
| **Automated KYC Vendor API** | N/A | **Yes** (pay-per-check) | Optional (Admin manual private-S3 KYC review already works) |

---

## 7. Exact Execution Order Staging Deployment Checklist (Run Only After Approvals)

1. **Pre-Condition Gate:** Approve staging budget, add billing method to `anytimeedo@gmail.com` DigitalOcean account, and decide Staging mode (`Managed PG+Valkey+Spaces` vs `local-infra` single Droplet).
2. **Step 1 — Provision `BLR1` VPC & Firewall:** Allow inbound TCP `80`, `443`, and restricted SSH `22` only; block external `5432`, `6379`, `8000`, `9000`.
3. **Step 2 — Provision Managed Stateful Tier (Recommended) or Spaces Bucket:** Create `anytime-staging-media` private bucket in `blr1`, enable bucket CORS (`CORS_ORIGINS`), generate scoped Spaces keys, and create Managed PostgreSQL 16 + Valkey in VPC.
4. **Step 3 — Populate Secrets in Anytime Vault & GitHub `staging` Environment:** Generate 64-char `JWT_SECRET_KEY`, set `DATABASE_URL`, `REDIS_URL`, `STORAGE_*`.
5. **Step 4 — Populate & Validate Staging Environment File:**
   - Fill `/opt/anytime/.env.staging` from `infrastructure/staging/.env.staging.example` using the droplet's `<STAGING_IP>.sslip.io` hosts (or final domain if purchased).
   - Run `python3 scripts/validate_staging_env.py /opt/anytime/.env.staging` -> must print `ENV VALIDATION PASSED`.
6. **Step 5 — Build or Pull Immutable Images (`sha-<GIT_SHA>`):** Enable `ANYTIME_GHCR_PUBLISH_ENABLED=true` on `anytime-rentals/Anytime` and dispatch `containers.yml` with `NEXT_PUBLIC_API_BASE_URL=https://api.<HOST>/api/v1` (or build locally on staging host via Compose).
7. **Step 6 — Run Database Migrations Once:**
   ```bash
   docker compose --env-file .env.staging -f infrastructure/staging/docker-compose.staging.yml run --rm migrate
   ```
8. **Step 7 — Bootstrap Initial Super Admin (Out-of-Band):**
   ```bash
   docker compose --env-file .env.staging -f infrastructure/staging/docker-compose.staging.yml run --rm --no-deps backend \
     python -m app.core.bootstrap --email "anytimeedo@gmail.com" --password "<VAULT_ADMIN_PASSWORD>" --name "Anytime Super Admin"
   ```
9. **Step 8 — Start Reverse Proxy, Backend & Frontend Services:**
   ```bash
   docker compose --env-file .env.staging -f infrastructure/staging/docker-compose.staging.yml up -d
   ```
   *(Pass `--profile local-infra` before `-f` only if using internal Postgres/Redis/MinIO containers.)*
10. **Step 9 — Verify Live Staging Smoke Checks:**
    - `https://$API_HOST/api/v1/health/ready` -> `200 OK` (`database`, `redis`, `storage` connected)
    - `https://$API_HOST/docs` -> `404` (`APP_ENV=staging`)
    - `https://$WEB_HOST`, `https://$DELIVERY_HOST`, `https://$ADMIN_HOST` -> `200 OK` with valid HTTPS lock
    - Verify `wss://$API_HOST/api/v1/chat/ws/jobs/...` WebSocket handshake, direct presigned Spaces `PUT`, and security headers (`curl -I`).
11. **Step 10 — Enable Backups, Retention Cron & Monitoring:** Configure GPG-encrypted off-site backup cron, weekly `restore_verify.sh` drill, daily retention purge cron, and external `health/ready` alerting to `anytimeedo@gmail.com`.
12. **Step 11 — Domain Cutover (When Final Domain Purchased):** Swap `<IP>.sslip.io` hosts in `.env.staging` -> update Cloudflare DNS (`Full Strict`) -> rebuild frontend images with new `NEXT_PUBLIC_API_BASE_URL` -> re-run Steps 8–9.

---

## 8. Remaining Blockers

1. **Approved Cloud Budget & DigitalOcean Billing Method:** Account exists under `anytimeedo@gmail.com`, but no billing/credits or `BLR1` resources are approved yet.
2. **Official Domain Decision:** Final brand domain not yet selected/purchased; `sslip.io` unblocks staging immediately once a droplet IP exists, while custom domain + Cloudflare + SES email verification remain required before public Pilot.
3. **Paid Third-Party Vendors for Pilot (SMS DLT OTP & Commercial Map Tiles):** Deferred until budget approval.
