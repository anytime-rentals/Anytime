# DEVELOPMENT ROADMAP — ANYTIME

Each milestone builds vertically on the previous one without duplicating existing schemas, services, endpoints, or UI components.

---

## M0: Repository Audit + Monorepo Setup (Current — Complete)
- Audit repository & local toolchain.
- Establish monorepo structure (`apps/web`, `apps/delivery`, `apps/admin`, `backend`, `packages/*`, `infrastructure`, `docs`, `scripts`).
- Establish `@anytime/design-system`, `@anytime/shared-types`, `@anytime/api-client`.
- Establish FastAPI + SQLAlchemy + Alembic + pytest health foundation.
- Deliver audit, architecture, database plan, API plan, roadmap, and task tracker.

## M1: Core Identity, RBAC & Configurable Memberships
- Implement `users`, `delivery_partner_profiles`, `membership_plans`, `user_memberships` models + initial Alembic migration.
- Implement JWT authentication (`/auth/register`, `/auth/login`, `/auth/refresh`) and unified Owner+Renter account capabilities.
- Implement membership plan seeding & subscription endpoints.
- Add authenticated shell & role guards in `web`, `delivery`, and `admin`.

## M2: Rental-Only Catalog, Availability & Nearby Discovery
- Implement `items`, `item_media`, `item_availability_blocks` models + migration.
- Enforce rental-only pricing and permanent `allows_self_pickup` / `allows_self_return` rules.
- Implement geo/city discovery search & owner listing management in `apps/web`.

## M3: Negotiation, Rental ID, Rental Pass & Self-Fulfillment Lifecycle (Complete)
- Implemented `rental_negotiations`, `negotiation_offers`, `negotiation_messages`, `rentals`, `rental_passes`, `rental_events` (`20261215_0003`) + unified `handover_verifications` (`20261215_0005`).
- Built immutable negotiation & counter-offer flow with expiry handling and atomic confirmation (`SELECT ... FOR UPDATE` availability locking + unique **Rental ID** and **Rental Pass** issuance).
- Supported all four independent `pickup_mode` and `return_mode` combinations (`SELF` / `DELIVERY`) with receiver-shown, giver-verified 6-digit **In-App Handover Code** workflows.
- Integrated Negotiations, Rental Pass, and Self-Fulfillment In-App Handover Code workflows in `apps/web`.

## M4: Optional Delivery Partner Legs & Partner App (Complete)
- Implemented `delivery_pricing_configs`, `delivery_jobs`, `delivery_job_events`, `delivery_complaints`, and `admin_audit_logs` models (`20261215_0004`) + unified In-App Handover Code verification & Auth-only `auth_otps` isolation (`20261215_0005`).
- Built configurable DB delivery pricing (`FIXED` / `DISTANCE` via `DistanceProviderProtocol` + Haversine dev fallback), partner approval/suspension/availability & service-area eligibility, atomic `SELECT ... FOR UPDATE` job acceptance, and role-strict collection/drop-off In-App Handover Codes.
- Integrated independent `DELIVERY` pickup/return legs with M3 rentals (`PICKUP` → `ACTIVE`, `RETURN` → `RETURNED`, `SELF` creates zero jobs), privacy boundaries, `apps/delivery`, `apps/web`, and `apps/admin` monitoring/pricing/complaints.

## M5: Condition Evidence, Reviews & Disputes (Complete)
- Implemented `evidence_requirement_configs`, `rental_evidence_checkpoints`, `rental_evidence`, `rental_reviews`, `review_reports`, `rental_disputes`, `dispute_messages`, `dispute_evidence`, and `dispute_events` + migration `20261215_0006`.
- Built S3 SigV4 `StorageProviderProtocol` (`S3MinioStorageProvider` verified against live MinIO + `InMemoryStorageProvider` test double) with private buckets, short-lived signed upload/download URLs, pre-lock delete protection, append-only dispute uploads, explicit missing-evidence exceptions, and expired upload cleanup.
- Implemented post-rental reviews (`RETURNED` enforcement, reporting, Admin moderation), structured Rental ID disputes (internal admin note isolation), partner transport incident evidence in `apps/delivery`, `EvidenceDisputesPanel` in `apps/web`, and full dispute/moderation governance in `apps/admin`.

## Trust, Communication, Security & Scalability Hardening (Complete)
- Implemented unified profile dashboard, public/private profile isolation (`/users/[id]`), avatar verification + thumbnails, session management, notification preferences, sanitized data exports, and account deletion requests.
- Implemented Email/Phone OTP contact verification and private MinIO KYC document verification (`20261216_0010`) with granular Admin permission scopes (`TRUST_MODERATOR`, `SECURITY_AUDITOR`, `OPERATIONS`, `SUPER_ADMIN`).
- Extended reviews with `DELIVERY_PARTNER` ratings (`timeliness`, `professionalism`, `item_handling`), added delivery-job-scoped WebSocket + REST chat backed by Redis Pub/Sub, unified notification feeds/bells across all apps, brute-force lockout, refresh reuse detection, bounded pooling, observability metrics, backup/restore verification scripts (`scripts/backup_db_minio.sh`, `scripts/restore_verify.sh`), and multi-worker concurrency load testing (`scripts/load_test.py`).

## M6: Infrastructure, Hardening & Production Release Readiness (In Progress — M6-01 & M6-02 Complete)
- Built `apps/admin` moderation, partner approval, pricing, dispute, verification, security, and observability consoles alongside multi-worker backend load verification (`5372a5d`, `5d0cf0e`).
- **Completed M6-01 Planning Deliverables:**
  - `docs/DEPLOYMENT_ARCHITECTURE.md`, `docs/INFRASTRUCTURE_COST_ESTIMATE.md`, `docs/PRODUCTION_READINESS_CHECKLIST.md`, `docs/DEPLOYMENT_RUNBOOK.md`.
- **Completed M6-02 Containerization & CI/CD Deliverables:**
  - Enabled Next.js `standalone` output + `outputFileTracingRoot` across `apps/web`, `apps/delivery`, and `apps/admin`.
  - Built multi-stage non-root Dockerfiles (`infrastructure/backend.Dockerfile`, `infrastructure/frontend.Dockerfile`, `.dockerignore`) with built-in health checks and zero embedded secrets.
  - Added production-like 7-service `infrastructure/docker-compose.prod.yml` + `infrastructure/.env.prod.example` (preserving `infrastructure/docker-compose.yml` independently), GitHub Actions CI & Gitleaks secret scan (`.github/workflows/ci.yml`), and org-scoped `ghcr.io/anytime-rentals/*` release workflow (`.github/workflows/containers.yml`, publishing disabled pending Anytime org credentials), documented in `docs/CONTAINERIZATION_AND_CICD.md`.
- **Completed M6-03 Staging Pre-Provisioning Preparation:**
  - Added domain-independent HTTPS/WSS staging reverse proxy (`infrastructure/staging/Caddyfile` supporting `sslip.io` IP TLS and custom-domain Cloudflare swap), parameterized `infrastructure/staging/docker-compose.staging.yml` (with optional `local-infra` profile), `.env.staging.example`, `scripts/validate_staging_env.py` (secret + DB connection pool budget validator), `docs/M6_03_ACCOUNT_SETUP_CHECKLIST.md`, and `docs/M6_03_STAGING_PREPARATION.md` (`anytimeedo@gmail.com` org ownership).
- **Pending M6-03 Cloud Provisioning (Blocked on Budget Approval & Domain Selection):**
  - Provision DigitalOcean `BLR1` staging/pilot infrastructure under `anytimeedo@gmail.com`, finalize domain + Cloudflare DNS, configure external Auth OTP SMS/email adapter, commercial OSM map tile provider, and automated encrypted off-site backups.
