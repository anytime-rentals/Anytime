# CONTAINERIZATION, CI/CD & ACCOUNT OWNERSHIP — ANYTIME

**Status:** M6-02 Complete  
**Target Org Repository:** `https://github.com/anytime-rentals/Anytime.git`

---

## 1. Account & Infrastructure Ownership Audit

All Anytime infrastructure, domains, container registries, CI/CD secrets, and third-party API accounts must belong strictly to the **Anytime organization** (`anytime-rentals`) and use Anytime's designated company email (`anytimeedo@gmail.com`). Never use personal email/accounts, and never commit passwords or recovery codes to Git.

| Item Inspected | Current State | Ownership Status & Action |
| --- | --- | --- |
| **Primary Git Remote (`origin`)** | `https://github.com/anytime-rentals/Anytime.git` | **Anytime Organization Owned** (Compliant) |
| **Secondary Git Remote (`intellecta`)** | `https://github.com/Intellecta2/Anytime.git` | **Legacy Pre-Org Remote** — kept locally as `intellecta` for reference only; recommend removing once org transition sign-off is complete (`git remote remove intellecta`). |
| **Container Registry (`containers.yml`)** | `ghcr.io/anytime-rentals/anytime-*` using org `GITHUB_TOKEN` | **Anytime Organization Owned**; workflow explicitly aborts if `github.repository_owner != "anytime-rentals"`, and publishing requires both manual dispatch (`publish_to_ghcr=true`) and org variable `ANYTIME_GHCR_PUBLISH_ENABLED=true`. |
| **Nominatim User-Agent Default** | `AnytimeMarketplace/0.1 (rental-platform@anytime.local)` in `settings.py` / `.env.example` | **Placeholder `.local` Address** — override `NOMINATIM_USER_AGENT` in staging/production with `anytimeedo@gmail.com` or Anytime's domain support email (never personal Gmail). |
| **Local Git Author Identity** | Existing commits authored via developer workstation config | Historical commit metadata only (zero secrets committed); all CI/CD runs, org packages, and cloud accounts must use `anytimeedo@gmail.com` and Anytime org credentials. |
| **Cloud / DNS / Email / SMS / Map Tiles** | Not yet provisioned | Provision exclusively under `anytimeedo@gmail.com` & Anytime corporate billing per `docs/M6_03_ACCOUNT_SETUP_CHECKLIST.md` upon founder approval. |

---

## 2. Production Docker Images

| Service | Dockerfile | Base Images (Multi-Stage) | Runtime User | Port | Built-In Health Check |
| --- | --- | --- | --- | --- | --- |
| **FastAPI Backend** | `infrastructure/backend.Dockerfile` | `python:3.12-slim` -> `python:3.12-slim` (no `pytest`/`ruff` or dev caches in final image) | `anytime` (`uid=1001`) | `8000` | `GET http://127.0.0.1:8000/api/v1/health/live` |
| **Owner/Renter Web (`@anytime/web`)** | `infrastructure/frontend.Dockerfile` (`APP_NAME=web`) | `node:20-alpine` (deps -> Next standalone builder -> minimal runner) | `nextjs` (`uid=1001`) | `3000` | `GET http://127.0.0.1:3000/` |
| **Delivery App (`@anytime/delivery`)** | `infrastructure/frontend.Dockerfile` (`APP_NAME=delivery`) | `node:20-alpine` (deps -> Next standalone builder -> minimal runner) | `nextjs` (`uid=1001`) | `3001` | `GET http://127.0.0.1:3001/` |
| **Admin Console (`@anytime/admin`)** | `infrastructure/frontend.Dockerfile` (`APP_NAME=admin`) | `node:20-alpine` (deps -> Next standalone builder -> minimal runner) | `nextjs` (`uid=1001`) | `3002` | `GET http://127.0.0.1:3002/` |

### Manual Image Build Commands

```bash
# Backend API + Alembic migration runner
docker build -f infrastructure/backend.Dockerfile -t anytime-backend:sha-$(git rev-parse --short HEAD) .

# Frontend standalone images (pass environment-specific NEXT_PUBLIC_* build args)
for app_spec in "web:3000" "delivery:3001" "admin:3002"; do
  app="${app_spec%%:*}"
  port="${app_spec##*:}"
  docker build -f infrastructure/frontend.Dockerfile \
    --build-arg APP_NAME="$app" \
    --build-arg APP_PORT="$port" \
    --build-arg NEXT_PUBLIC_APP_ENV=production \
    --build-arg NEXT_PUBLIC_API_BASE_URL="https://api.anytime-rentals.example/api/v1" \
    -t "anytime-${app}:sha-$(git rev-parse --short HEAD)" .
done
```

---

## 3. Container Environment Variable Matrix

- **Build-Time Arguments (`frontend.Dockerfile`):** `APP_NAME`, `APP_PORT`, `NEXT_PUBLIC_API_BASE_URL`, `NEXT_PUBLIC_MAP_TILE_URL`, `NEXT_PUBLIC_APP_ENV`. Because Next.js inlines `NEXT_PUBLIC_*` at compile time, staging and production bundles require separate builds or separate build-arg passes.
- **Runtime Variables (`backend.Dockerfile`):** `APP_ENV=production`, `JWT_SECRET_KEY` (>=32 chars), `DATABASE_URL`, `REDIS_URL`, `STORAGE_ENDPOINT`, `STORAGE_PUBLIC_ENDPOINT`, `STORAGE_BUCKET`, `STORAGE_ACCESS_KEY`, `STORAGE_SECRET_KEY`, `STORAGE_BACKEND_MODE=s3`, `CORS_ORIGINS`, `EXPOSE_DEV_OTP=false`, `NOMINATIM_USER_AGENT`. Never bake runtime secrets into Dockerfiles.

---

## 4. Local Production-Like Docker Compose (`infrastructure/docker-compose.prod.yml`)

Development Compose (`infrastructure/docker-compose.yml`) remains completely untouched for day-to-day Postgres/Redis/MinIO development.  
`infrastructure/docker-compose.prod.yml` runs the complete 7-service stack (`postgres`, `redis`, `minio`, `migrate`, `backend`, `web`, `delivery`, `admin`) using isolated network/volumes and configurable non-default passwords:

```bash
cp infrastructure/.env.prod.example .env.prod
# Edit .env.prod with strong random passwords/secrets (never commit .env.prod)
docker compose -p anytime-prod --env-file .env.prod -f infrastructure/docker-compose.prod.yml up -d --build
```

---

## 5. GitHub Actions CI/CD Workflows

1. **`.github/workflows/ci.yml`** (runs on PRs to `main` and pushes to `main`):
   - `secret-scan`: Full-history Gitleaks OSS CLI scan (`--redact`).
   - `backend-unit-and-lint`: `ruff check app tests` + `pytest -q`.
   - `backend-postgres-redis-minio-integration`: Live PostgreSQL 16 + Redis 7 + MinIO integration run (`alembic upgrade head` + `RUN_POSTGRES_TESTS=1 pytest -q`).
   - `frontend-typecheck-and-builds`: `npm run typecheck` + standalone builds for `web`, `delivery`, `admin`.
   - `docker-build-verify`: Builds all 4 Dockerfiles via Buildx with **`push: false`**.
2. **`.github/workflows/containers.yml`** (manual `workflow_dispatch`):
   - Enforces `github.repository_owner == 'anytime-rentals'`.
   - Uses immutable commit SHA tags (`sha-<full>`, `sha-<short>`).
   - Registry publishing remains gated behind `inputs.publish_to_ghcr == true && vars.ANYTIME_GHCR_PUBLISH_ENABLED == 'true'`.

---

## 6. Migration & Rollback Strategy

- **Migrations:** `migrate` runs `alembic upgrade head` strictly before `backend` starts (`service_completed_successfully`), preventing parallel DDL races across multiple Uvicorn workers.
- **Rollback:**
  1. Re-deploy previous immutable `sha-<prev>` container images for `backend`, `web`, `delivery`, and `admin`.
  2. Verify `GET /api/v1/health/ready` (`200 OK`).
  3. For schema rollbacks where writes occurred, restore the pre-deploy encrypted snapshot / WAL PITR point and verify table counts via `scripts/restore_verify.sh`.
