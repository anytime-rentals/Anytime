# DEPLOYMENT ARCHITECTURE — ANYTIME

**Status:** M6 Infrastructure & Deployment Planning Baseline (`main` @ `5d0cf0e`)  
**Scope:** Production architecture blueprint keeping the verified modular monolith (zero premature microservices). No infrastructure has been provisioned or deployed in this planning phase.

---

## 1. Existing Repository Runtime & Dependency Inventory

### 1.1 Application Services (Monorepo)

| Component | Path | Tech Stack & Runtime | Build / Start Command | Exposed Port |
| --- | --- | --- | --- | --- |
| **Owner/Renter Web App** | `apps/web` | Next.js `^15.1.0`, React `^19.0.0`, Tailwind CSS, MapLibre GL JS (via `@anytime/design-system`) | `npm run build --workspace=@anytime/web` / `next start -p 3000` | `3000` |
| **Delivery Partner App** | `apps/delivery` | Next.js `^15.1.0`, React `^19.0.0`, Tailwind CSS, Browser Geolocation + WS | `npm run build --workspace=@anytime/delivery` / `next start -p 3001` | `3001` |
| **Admin Console** | `apps/admin` | Next.js `^15.1.0`, React `^19.0.0`, Tailwind CSS | `npm run build --workspace=@anytime/admin` / `next start -p 3002` | `3002` |
| **Shared Packages** | `packages/shared-types`, `packages/api-client`, `packages/design-system` | TypeScript `^5.7.2` (transpiled by Next.js via `transpilePackages`) | `npm run typecheck` | N/A (build-time) |
| **Backend API & WS Broker** | `backend/` | Python `>=3.12`, FastAPI `>=0.115.0`, Uvicorn `[standard]`, SQLAlchemy `2.x`, Alembic, Pydantic v2, `pwdlib[argon2]`, `pyjwt`, `pillow`, `httpx`, `redis` | `uvicorn app.main:app --host 0.0.0.0 --port 8000` | `8000` |

> **Containerization Note (`next.config.ts`):** All three Next.js apps currently use default `next start` builds (not `output: "standalone"`). Before building Docker images for frontend apps, add `output: "standalone"` (or include `node_modules` in the container runner image). Also note `NEXT_PUBLIC_API_BASE_URL` and `NEXT_PUBLIC_MAP_TILE_URL` are inlined at **build time** by Next.js.

### 1.2 Backing Stateful Services & Infrastructure

| Service | Local Dev (`infrastructure/docker-compose.yml`) | Production Role in Anytime |
| --- | --- | --- |
| **PostgreSQL 16** | `postgres:16-alpine` (10 Alembic migrations: `20261215_0001` to `20261216_0010`) | System of record for users, sessions, memberships, listings, atomic availability locks (`SELECT ... FOR UPDATE`), rentals, Rental Passes, handover verifications, delivery jobs, GPS latest coordinates, evidence metadata, reviews, disputes, notifications, chat conversations/messages, and audit/security logs. |
| **Redis 7 (or Valkey 7+)** | `redis:7-alpine` | Multi-worker WebSocket fan-out via **Redis Pub/Sub** (`anytime:ws:*` channels for delivery chat & live GPS tracking), distributed rate limiting (`auth_register`, `auth_login`, `auth_login_ip`, `auth_pw_reset*`, `auth_refresh`, chat, evidence uploads), login failure lockout counters, public profile TTL caching (`300s`), and Nominatim query caching (`3600s`). |
| **S3-Compatible Object Storage** | `minio/minio:latest` (private bucket `anytime-media`) | Private binary storage via `StorageProviderProtocol` (pure AWS SigV4) for avatars + `_thumb.jpg`, listing photos + `_thumb.jpg`, `PRE_HANDOVER` / `POST_RETURN` condition evidence, dispute evidence, and KYC identity verification documents. Served via short-lived presigned URLs or authorized backend proxy routes. |
| **Maps & Geocoding** | MapLibre GL JS + OSM raster tiles + backend Nominatim proxy (`/api/v1/location/search`) | Interactive discovery map, listing approximate-location markers, pickup/delivery coordinate selection, and live delivery GPS tracking. Distance calculations use `HaversineDistanceProvider`. |

### 1.3 In-Process Lifespan Tasks & Operational Jobs Requiring External Scheduling

| Task | Current Mechanism | Production Requirement |
| --- | --- | --- |
| **Redis Pub/Sub WS Listener** | FastAPI lifespan `realtime_broker.start_listener()` / `stop_listener()` (`backend/app/main.py`) | Runs inside each Uvicorn worker (`--workers N`); automatically reconnects to Redis and bridges sync AnyIO worker threads via `asyncio.run_coroutine_threadsafe`. |
| **Data Retention Purge** | On-demand endpoint `POST /api/v1/admin/retention/purge` (`CHAT_RETENTION_DAYS=30`, `NOTIFICATION_RETENTION_DAYS=90`, `KYC_RETENTION_DAYS=90`) | Schedule daily cron/timer calling retention service with scoped credentials (`SECURITY_AUDITOR` / `SUPER_ADMIN` or CLI job). |
| **Abandoned Upload Cleanup** | `POST /api/v1/admin/evidence/cleanup-expired` | Schedule hourly/daily cron to delete expired `UPLOADING` evidence records and orphaned objects. |
| **PostgreSQL + S3 Backups** | Manual `scripts/backup_db_minio.sh` + `scripts/restore_verify.sh` (`docs/BACKUP_AND_RESTORE.md`) | Managed automated daily DB snapshots + WAL PITR + encrypted off-site backups + weekly automated restore drills. |

### 1.4 Complete Environment Variable Matrix

Derived from `.env.example`, `backend/app/config/settings.py`, `apps/*/src/app/layout.tsx`, and `packages/design-system/src/components/AnytimeMap.tsx`:

| Variable | Owner | Secret? | Notes / Production Requirement |
| --- | --- | --- | --- |
| `APP_ENV`, `APP_NAME`, `APP_VERSION`, `LOG_LEVEL` | Backend | No | Set `APP_ENV=production` (automatically disables `/docs` & `/redoc` and enforces secret validators at boot). |
| `BACKEND_HOST`, `BACKEND_PORT`, `API_V1_PREFIX`, `CORS_ORIGINS` | Backend | No | Restrict `CORS_ORIGINS` strictly to production HTTPS domains (`web`, `delivery`, `admin`). |
| `JWT_SECRET_KEY`, `JWT_ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES`, `REFRESH_TOKEN_EXPIRE_DAYS` | Backend | **Yes** | Startup validator enforces `len >= 32` and rejects default placeholder when `APP_ENV` is `production`/`staging`. Store in KMS/Secrets Manager. |
| `DATABASE_URL`, `DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `DB_POOL_TIMEOUT_SECONDS`, `DB_POOL_RECYCLE_SECONDS` | Backend | **Yes** | Keep `(DB_POOL_SIZE + DB_MAX_OVERFLOW) * workers < PostgreSQL max_connections`. Enforce `?sslmode=require` in production. |
| `REDIS_URL` | Backend | **Yes** | Use TLS (`rediss://`) + auth password inside private VPC. |
| `STORAGE_ENDPOINT`, `STORAGE_PUBLIC_ENDPOINT`, `STORAGE_BUCKET`, `STORAGE_ACCESS_KEY`, `STORAGE_SECRET_KEY`, `STORAGE_REGION`, `STORAGE_BACKEND_MODE`, `STORAGE_PRESIGNED_*` | Backend | **Yes** | Startup validator rejects `minioadmin` in `production`/`staging`. Bucket must remain strictly private. |
| `MAX_REQUEST_BODY_BYTES`, `LOGIN_RATE_LIMIT_PER_MINUTE`, `LOGIN_LOCKOUT_*`, `AUTH_RATE_LIMIT_PER_MINUTE`, `CHAT_RATE_LIMIT_PER_MINUTE`, `EVIDENCE_UPLOAD_RATE_LIMIT_PER_MINUTE`, `DISPUTE_CREATE_RATE_LIMIT_PER_HOUR`, `WS_MAX_CONNECTIONS_PER_USER`, `WS_MAX_PAYLOAD_BYTES` | Backend | No | Tune with reverse-proxy `--proxy-headers` enabled so client IP limits do not collapse onto load-balancer IP. |
| `OTP_*`, `EXPOSE_DEV_OTP`, `HANDOVER_*`, `NEGOTIATION_EXPIRY_HOURS`, `CHAT_RETENTION_DAYS`, `NOTIFICATION_RETENTION_DAYS`, `KYC_RETENTION_DAYS` | Backend | No | Set `EXPOSE_DEV_OTP=false` strictly in non-local environments. |
| `MAP_TILE_URL`, `MAP_ATTRIBUTION`, `GEOCODING_PROVIDER`, `NOMINATIM_BASE_URL`, `NOMINATIM_USER_AGENT`, `NOMINATIM_MIN_INTERVAL_SECONDS`, `NOMINATIM_CACHE_TTL_SECONDS`, `ROUTING_PROVIDER`, `TRACKING_*` | Backend | No | Replace community `tile.openstreetmap.org` & `nominatim.openstreetmap.org` before commercial launch traffic exceeds volunteer limits. |
| `NEXT_PUBLIC_API_BASE_URL`, `NEXT_PUBLIC_MAP_TILE_URL`, `NEXT_PUBLIC_APP_ENV` | Frontends (build-time) | No | Passed during Next.js `npm run build` per environment (`https://api.<domain>/api/v1` and commercial tile URL). |

---

## 2. Cloud Hosting Comparison (India Focus)

| Criteria | **DigitalOcean (`BLR1` Bengaluru)** | **AWS (`ap-south-1` Mumbai / `ap-south-2` Hyderabad)** | **Google Cloud (`asia-south1` Mumbai / `asia-south2` Delhi)** | **Azure (`centralindia` Pune / `southindia` Chennai)** | **Hetzner Cloud (`sin` Singapore)** |
| --- | --- | --- | --- | --- | --- |
| **India Region & Data Residency** | Native **Bengaluru (`BLR1`)** | Native **Mumbai** & **Hyderabad** (multi-AZ) | Native **Mumbai** & **Delhi** (multi-AZ) | Native **Pune** & **Chennai** (multi-AZ) | **None** (Singapore only; Object Storage in **EU only**) |
| **Compute Simplicity & WebSockets** | App Platform / Droplets / LB: native long-lived `wss://`, no 60-min WS cutoff | ECS Fargate + ALB: native WS, requires VPC/IAM/ALB/NAT config | Cloud Run enforces **60-min max WebSocket request duration**; GKE/GCE needed otherwise | Container Apps supports WS, higher YAML/RBAC setup | Raw VMs (`CPX`/`CCX`); DIY reverse proxy & TLS |
| **Managed PostgreSQL** | Yes (`$15/mo` single, `$30/mo` HA; zero internal DB traffic fee) | RDS Multi-AZ (`db.t4g.small` ~$46.72/mo compute + gp3 storage) | Cloud SQL (`db-f1-micro` has no SLA; HA custom ~$90+/mo) | Flexible Server (~$18/mo burstable dev; higher for D-series HA) | **No** (self-managed Postgres + Patroni + backups required) |
| **Managed Redis / Valkey** | Managed Valkey (`$15/mo` 1 GiB single, `$30/mo` 2 GiB HA) | ElastiCache Valkey (`~$9.34/mo` `t4g.micro` single, ~$18.68/mo HA) | Memorystore (`~$35/mo` 1 GiB Basic, `~$70/mo` HA + VPC connector) | Azure Managed Redis / Cache (higher baseline hourly tiers) | **No** (self-managed) |
| **Private S3 Storage & Egress** | Spaces (`$5/mo` incl. 250 GiB + 1 TiB egress; **free internal `BLR1` traffic**) | S3 (`~₹2–2.4/GB` + egress; best KMS CMK & IAM audit integration) | Cloud Storage (per-GB + internet egress) | Blob Storage (Hot LRS ~₹1.9–2.0/GB; not native S3 SigV4 without gateway) | EU-only S3 (€4.99–5.99/mo for 1 TB) — cross-region latency to India |
| **Overall Verdict for Anytime** | **Best fit for Staging, Pilot & Early Scale** | **Best Phase-2 Target for Enterprise Scale/Compliance** | Strong Cloud SQL, but Cloud Run WS timeout & Memorystore cost hurt early stage | Viable if Microsoft stack is mandated | **Not recommended** (no India DB/residency, EU-only S3, no managed Postgres) |

> **Optional Frontend / Storage Hybrids:**
> - **Vercel (`$20/seat/mo` Pro + $0.15/GB egress >1 TB):** Strong zero-ops Next.js CDN, but cannot host FastAPI WebSockets, PostgreSQL, or Redis. Useful if deploying frontends separately, whereas hosting the 3 Next.js apps inside DigitalOcean `BLR1` (behind Cloudflare/DO LB) keeps everything in one India VPC with lower per-seat/bandwidth cost for a small team.
> - **Cloudflare R2 (`$0.0185/GB-mo`, `$0` internet egress):** Can drop in behind Anytime's `StorageProviderProtocol` via S3 SigV4 if public listing photo bandwidth grows rapidly, while keeping sensitive KYC docs in-region (`BLR1` Spaces / Mumbai S3).

---

## 3. Recommended Production Deployment Architecture

**Primary Recommendation:** **DigitalOcean `BLR1` (Bengaluru)** modular monolith stack + **Cloudflare DNS/WAF** in front (free/pro DNS + DDoS + TLS edge) + **DigitalOcean Managed PostgreSQL (HA), Managed Valkey (HA), and Spaces (`BLR1`)**, preserving a zero-code-change migration path to **AWS `ap-south-1` (Mumbai)** if regulatory or >50k DAU requirements emerge.

```mermaid
flowchart TB
    Users["Users: Owners, Renters, Delivery Partners, Admins<br/>Browser / Mobile Web + GPS"]
    CF["Cloudflare DNS + WAF + Edge TLS (HTTPS / WSS)"]
    LB["DigitalOcean BLR1 Load Balancer (TLS / WS Upgrade / Health Checks)"]

    subgraph VPC["DigitalOcean BLR1 Private VPC"]
        subgraph WebTier["Frontend Apps (Next.js 15)"]
            WebApp["@anytime/web<br/>anytime.in"]
            DelApp["@anytime/delivery<br/>delivery.anytime.in"]
            AdmApp["@anytime/admin<br/>admin.anytime.in"]
        end

        subgraph ApiTier["Backend API & Realtime Monolith (FastAPI + Uvicorn)"]
            Api1["FastAPI Worker Pod 1<br/>HTTP + WebSockets"]
            Api2["FastAPI Worker Pod 2<br/>HTTP + WebSockets"]
            OpsCron["Scheduled Ops Runner<br/>Backups Verify / Retention Purge / Cleanup"]
        end

        subgraph DataTier["Managed Stateful Tier (Private VPC Only)"]
            PG[("Managed PostgreSQL 16 HA<br/>Primary + Standby + PITR")]
            Valkey[("Managed Valkey HA<br/>Pub/Sub + Rate Limits + Cache")]
        end

        Spaces[("Spaces Object Storage BLR1<br/>Private Bucket anytime-media<br/>SSE + Presigned URLs")]
    end

    ExtMaps["Commercial OSM Tile Provider<br/>(Stadia / MapTiler / Self-Hosted PMTiles)"]
    OffsiteBackup["Encrypted Off-Site Backup Vault<br/>(GPG/KMS-Encrypted Dumps + Archive)"]

    Users -->|HTTPS & WSS| CF
    CF --> LB
    LB -->|"/"| WebApp
    LB -->|"delivery.*"| DelApp
    LB -->|"admin.*"| AdmApp
    LB -->|"api.*/api/v1 & /ws"| Api1
    LB -->|"api.*/api/v1 & /ws"| Api2
    Users -.->|"Direct Presigned PUT/GET"| Spaces
    Users -.->|"Map Tiles"| ExtMaps

    Api1 <--> PG
    Api2 <--> PG
    Api1 <--> Valkey
    Api2 <--> Valkey
    Api1 <--> Spaces
    Api2 <--> Spaces
    OpsCron --> PG
    OpsCron --> Spaces
    OpsCron -->|"Encrypted Snapshots"| OffsiteBackup
```

### 3.1 Domain, DNS, TLS & Reverse Proxy Routing

- **`anytime.<domain>`** -> `@anytime/web` (Owner + Renter unified marketplace)
- **`delivery.<domain>`** -> `@anytime/delivery` (Delivery partner operations + live GPS sender)
- **`admin.<domain>`** -> `@anytime/admin` (Internal console — optionally add Cloudflare Access / IP allowlist)
- **`api.<domain>`** -> FastAPI multi-worker backend (`HTTP` + `WSS` for `/api/v1/chat/ws/jobs/{job_id}` and `/api/v1/location/ws/delivery-jobs/{job_id}`)
- **Proxy Requirements:** Forward `X-Forwarded-For` / `X-Real-IP` and `X-Forwarded-Proto`; configure Uvicorn with `--proxy-headers --forwarded-allow-ips=<LB_VPC_CIDR>` so IP rate limits inspect the true client IP. Set WebSocket proxy idle timeout >= `120s` (client/server heartbeats keep active chat & GPS sockets open cleanly).

### 3.2 WebSocket & Multi-Worker Concurrency Guarantees

- Every FastAPI container runs behind Redis/Valkey Pub/Sub (`realtime_broker.start_listener()`).
- Commit `5d0cf0e` ensures synchronous handlers (`POST /chat/jobs/{id}/messages`, job reassignment revocation) dispatch safely onto the worker's running event loop via `asyncio.run_coroutine_threadsafe` *and* fan out to sibling workers via Redis Pub/Sub.
- **DB Connection Budget Formula:** `(DB_POOL_SIZE + DB_MAX_OVERFLOW) * total_uvicorn_workers <= 0.8 * postgres_max_connections`.

### 3.3 CI/CD Pipeline via GitHub Actions

1. **On Pull Request (`main`):**
   - `cd backend && ruff check app tests && pytest -q`
   - Live service-container job (`postgres:16`, `redis:7`, `minio`): `RUN_POSTGRES_TESTS=1 alembic upgrade head && pytest -q`
   - Root Node checks: `npm ci && npm run typecheck && npm run build`
2. **On Merge to `main` (Build & Push Artifact):**
   - Build immutable container images tagged with commit SHA (`ghcr.io/anytime-rentals/anytime-api:<sha>`, `-web`, `-delivery`, `-admin`), passing Staging vs Production `NEXT_PUBLIC_*` build args cleanly per target environment.
3. **Automated Deploy to Staging -> Manual Promotion Gate to Production:**
   - Pre-migration backup (`pg_dump` / managed snapshot) -> Run one-off migration task (`alembic upgrade head`) -> Rolling deploy new API & frontend containers -> Verify `/api/v1/health/ready` (`200 OK`, DB/Redis/Storage connected) + smoke WS check.

---

## 4. Security, Operations & Disaster Recovery Design

- **Production Secrets & KMS:** Inject `JWT_SECRET_KEY`, `DATABASE_URL`, `REDIS_URL`, and `STORAGE_SECRET_KEY` at runtime via platform secret store (DigitalOcean encrypted app secrets or AWS Secrets Manager + KMS CMK). Never bake secrets into Docker images or Next.js `NEXT_PUBLIC_*` variables.
- **Encrypted Backups & Restore Verification:**
  - Rely on Managed PostgreSQL daily automated snapshots + WAL Point-in-Time Recovery (PITR) inside `BLR1`, **plus** scheduled cron execution of `scripts/backup_db_minio.sh` piped through **GPG/age symmetric or public-key encryption** and uploaded to a separate off-site object store/region.
  - Run automated non-destructive restore verification (`scripts/restore_verify.sh` adapted for managed dump targets) weekly to prove RPO (`<= 24h`, `< 5 min` with WAL PITR) and RTO (`<= 30 min`).
- **Monitoring, Alerting & Redacted Logging:**
  - `observability.py` already emits structured JSON logs and redacts `SENSITIVE_KEYS` (tokens, passwords, handover codes, OTPs, KYC payloads). Ship container `stdout` JSON logs to Better Stack / Grafana Loki / CloudWatch Logs with retention policies.
  - Upgrade single-process `ObservabilityCollector` to Prometheus `/metrics` or Redis-backed worker aggregation before running `>2` API nodes behind a load balancer.
  - Configure alerts on: `/api/v1/health/ready != 200`, HTTP `5xx > 1%`, DB connection pool >80%, Redis latency `> 20ms`, `ACCOUNT_SUSPENDED` / `REFRESH_TOKEN_REUSE_DETECTED` / `auth_login_ip` spike events.
- **Scheduled Maintenance & Data Retention:** Run external cron/worker invoking:
  - Daily data retention purge (`CHAT_RETENTION_DAYS=30`, `NOTIFICATION_RETENTION_DAYS=90`, `KYC_RETENTION_DAYS=90`)
  - Daily abandoned evidence cleanup (`cleanup-expired`)
- **Map & Geocoding Governance:** Switch `MAP_TILE_URL` & `NEXT_PUBLIC_MAP_TILE_URL` off `tile.openstreetmap.org` before commercial traffic scales (OSM Foundation prohibits commercial reliance without SLA). Either use Stadia Maps / MapTiler Flex or self-host an India Protomaps PMTiles archive on Spaces/R2.
