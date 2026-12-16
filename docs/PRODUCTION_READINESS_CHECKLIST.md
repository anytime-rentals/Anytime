# PRODUCTION READINESS CHECKLIST — ANYTIME

**Baseline Reference:** `main` @ `5d0cf0e`  
**Policy:** Every gate below must be checked and signed off before promoting Anytime from **Staging -> Controlled Pilot -> General Production**.

---

## 1. Secrets, KMS & Application Security

- [ ] **`APP_ENV=production`** set on backend API containers (automatically disables `/docs` & `/redoc` and activates strict secret validation in `backend/app/config/settings.py`).
- [ ] **`JWT_SECRET_KEY`** generated via CSPRNG (>= 64 chars random, injected from KMS/Secrets Manager, not placeholder `replace-with-...`).
- [ ] **`STORAGE_SECRET_KEY` & `STORAGE_ACCESS_KEY`** provisioned with least-privilege bucket-scoped IAM/Spaces keys (startup validator blocks `minioadmin` in `production`/`staging`).
- [ ] **`EXPOSE_DEV_OTP=false`** explicitly verified so Auth OTPs are never surfaced in HTTP responses or logs.
- [ ] **`CORS_ORIGINS`** strictly allowlists production HTTPS origins (`https://anytime.<domain>`, `https://delivery.<domain>`, `https://admin.<domain>`) — zero wildcards or `localhost`.
- [ ] **Reverse Proxy IP Forwarding:** Uvicorn configured with `--proxy-headers --forwarded-allow-ips=<LB_CIDR>` so `auth_login_ip`, `auth_register`, `auth_pw_reset*`, and security audit events evaluate real client IPs rather than the load balancer's internal IP.
- [ ] **TLS / HTTPS / WSS Enforced:** All public traffic forces HTTPS redirect + HSTS (`SecurityTelemetryMiddleware`); WebSocket clients connect strictly over `wss://`.
- [ ] **Admin Bootstrap & Scopes:** Initial Super Admin created via `python -m app.core.bootstrap`; operational staff assigned least-privilege scopes (`OPERATIONS`, `TRUST_MODERATOR`, `SECURITY_AUDITOR`) via `PATCH /api/v1/admin/users/{id}/admin-scope`. Public registration cannot assign `ADMIN`.

## 2. Authentication, Privacy & Storage Gates

- [ ] **External Auth OTP & Password Reset Delivery:** Production Email (`SES`/`Resend`/SMTP) and SMS (India DLT-registered OTP provider) wired so `/auth/otp/request` and `/auth/password-reset/request` deliver codes externally rather than dev placeholders.
- [ ] **Private S3/Spaces Bucket ACL:** Bucket `anytime-media` verified strictly **non-public** (`Block Public Access` enabled); `STORAGE_PUBLIC_ENDPOINT` resolves cleanly for browser presigned PUT/GET URLs.
- [ ] **Bucket CORS Policy:** Configure bucket CORS specifically allowing `PUT` and `GET` from `web`, `delivery`, and `admin` HTTPS origins only (no wildcard `*`).
- [ ] **Server-Side Storage Encryption (SSE):** Default SSE (AES-256 / SSE-KMS) enabled on bucket for listing media, avatars, condition evidence, and KYC identity documents.
- [ ] **EXIF Stripping & Upload Limits:** Verified via `test_security_audit_regressions.py` (`strip_image_exif()` active on avatars & listing photos; `MAX_REQUEST_BODY_BYTES=26214400`).

## 3. Database, Migrations & Redis Reliability

- [ ] **PostgreSQL 16 HA & TLS:** Primary + Standby failover enabled; `DATABASE_URL` includes SSL (`?sslmode=require`).
- [ ] **Connection Pool Budget Sized:** `(DB_POOL_SIZE + DB_MAX_OVERFLOW) * total_uvicorn_workers <= 0.8 * postgres_max_connections` (e.g., 2 workers × `(20 + 20) = 80` max connections <= `100+` DB limit, or route through PgBouncer).
- [ ] **Alembic Head Applied Safely:** `alembic current` matches `20261216_0010` (`head`); pre-migration dump taken first.
- [ ] **Managed Redis/Valkey HA & Pub/Sub Verified:** TLS (`rediss://`) + auth enabled; persistence (`AOF`/`RDB`) configured for rate limits; multi-worker WS fan-out verified across >= 2 active API pods.
- [ ] **Seed Data Cleanliness:** No development demo passwords or sample users loaded into production DB (`membership_plans` and hierarchical `categories` seeded intentionally and reviewed by product).

## 4. Backups, Retention & Disaster Recovery

- [ ] **Automated Daily Backups:** Managed PostgreSQL daily snapshots + WAL PITR enabled; object storage versioning/replication enabled.
- [ ] **Encrypted Off-Site Backups:** Daily cron wraps `pg_dump` and S3 archive with **GPG / KMS encryption** before shipping to a separate off-site bucket/region (`docs/BACKUP_AND_RESTORE.md`).
- [ ] **Automated Restore Drill Passed:** Non-destructive restore test (adapted `scripts/restore_verify.sh`) run cleanly on staging/sandbox DB within RTO (`<= 30 min`) and checksum/row-count parity confirmed.
- [ ] **Scheduled Retention Purge Active:** External cron/worker runs daily purge matching configured retention policy (`CHAT_RETENTION_DAYS=30`, `NOTIFICATION_RETENTION_DAYS=90`, `KYC_RETENTION_DAYS=90`) plus expired evidence upload cleanup (`cleanup-expired`).

## 5. Maps, Frontend Builds & Observability

- [ ] **Next.js Production Config:** Add `output: "standalone"` (if deploying via containers) and verify `NEXT_PUBLIC_API_BASE_URL` & `NEXT_PUBLIC_MAP_TILE_URL` match target environment at build time across all 3 apps (`web`, `delivery`, `admin`).
- [ ] **Commercial Map Tile Provider Configured:** Replace community `tile.openstreetmap.org` in `MAP_TILE_URL` and `NEXT_PUBLIC_MAP_TILE_URL` with commercial OSM tile provider (Stadia Maps / MapTiler / self-hosted PMTiles) retaining `© OpenStreetMap contributors` attribution.
- [ ] **Geocoding Policy Compliance:** `NOMINATIM_USER_AGENT` updated with real domain/contact email, rate limit `>= 1.0s`, cache TTL `>= 3600s` (or switched behind `GeocodingProviderProtocol` to commercial/self-hosted Nominatim if search traffic grows).
- [ ] **WebSocket Proxy Timeouts:** Load balancer / reverse proxy WebSocket idle read/send timeouts `>= 120s` and max body size `>= 25 MiB` (matching FastAPI `26214400` bytes for media uploads).
- [ ] **Centralized Redacted Logging & Alerts:** `stdout` structured JSON logs ingested by central log store; alerts wired for `health/ready` failure, HTTP `5xx` rate, DB pool exhaustion, Redis latency, login lockout spikes, and refresh-token reuse alerts.
- [ ] **Multi-Worker Metrics Aggregation:** Aggregate `/observability/metrics` via Prometheus/OpenTelemetry or Redis before scaling beyond 2 API workers.
