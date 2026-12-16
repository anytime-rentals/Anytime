# TASK TRACKER — ANYTIME

Last Updated: 2026-12-16  
Current Milestone: **M6 — Containerization & CI/CD (M6-01 & M6-02 Complete; Provisioning Pending Approval)**

---

## Completed Tasks (M0–M5)

| ID | Task | Area | Notes |
| --- | --- | --- | --- |
| M0-01 | Clone and audit `https://github.com/Intellecta2/Anytime.git` | Audit | Confirmed empty `main` branch; documented toolchain |
| M0-02 | Initialize root monorepo configs (`.gitignore`, `.env.example`, `package.json`, `tsconfig.base.json`) | Root | npm workspaces configured |
| M0-03 | Create `@anytime/shared-types` | Packages | Single source of truth for domain enums & API types |
| M0-04 | Create `@anytime/api-client` | Packages | Typed fetch client + `ApiClientError` + health helper |
| M0-05 | Create `@anytime/design-system` | Packages | Tokens (`#172B40`, `#34495E`, `#D99A36`, `#F2F4F5`, `#FFFFFF`, `#252B32`, `Inter`), Tailwind preset, UI primitives |
| M0-06 | Scaffold `apps/web`, `apps/delivery`, `apps/admin` | Frontend | Next.js 15 App Router shells wired to shared packages |
| M0-07 | Scaffold `backend/` FastAPI + SQLAlchemy + Alembic + pytest | Backend | Health endpoints, settings, Base/session, enums, exception handler |
| M0-08 | Add `infrastructure/` Docker Compose & `scripts/` | DevOps | Postgres 16, Redis 7, MinIO + `setup.sh` / `check.sh` |
| M0-09 | Author M0 documentation (`README.md` + 6 `docs/*.md` deliverables) | Docs | All required docs written in `docs/` |
| M1-01 | User, profile, role, session, reset, partner & membership models + Alembic `20261215_0001` migration | Backend / DB | 8 tables + 6 seeded configurable plans |
| M1-02 | Auth, session revocation, password reset, unified Owner/Renter role switching & Admin RBAC | Backend / API | JWT + Argon2 + `auth_sessions` + CLI admin bootstrap |
| M1-03 | Configurable membership plan retrieval, subscription activation, expiry & entitlements | Backend / API | DB-backed plans & runtime entitlement resolution |
| M1-04 | Shared `AuthProvider`, `ProtectedAuthShell`, and auth flows across `web`, `delivery`, `admin` | Packages / Frontend | Login, registration, protected routes, role switch, logout |
| M2-01 | Rental-only `items`, `item_media`, `item_availability_blocks` models, Alembic `20261215_0002`, & APIs | Backend / DB | Enforces self-fulfillment invariants, geo search, availability overlap & DB plan listing limits |
| M2-02 | Nearby discovery, owner listing creation, pause/activate & date blocking UI in `apps/web` | Packages / Frontend | Wired via `@anytime/shared-types` and `@anytime/api-client` |
| M3-01 | Immutable negotiation offers/messages, atomic rental confirmation, Rental ID, Rental Pass & availability locking | Backend / DB | Alembic `20261215_0003` + PostgreSQL `SELECT FOR UPDATE` concurrency verified |
| M3-02 | Independent pickup/return modes, lifecycle events & `apps/web` UI | Backend / Frontend | `NegotiationsPanel`, `RentalsPanel`, `DiscoveryPanel` request form |
| M4-01 | Delivery partner approvals/availability, DB pricing, atomic job assignment & rental integration | Backend / DB | Alembic `20261215_0004` + PostgreSQL `SELECT FOR UPDATE` concurrency verified |
| M4-02 | Complete `apps/delivery` partner console, `apps/web` quote/tracking UI & `apps/admin` delivery ops | Packages / Frontend | Partner portal, pre-confirmation quotes, pricing config, complaints & audit logs |
| M4-03 | Replace rental/delivery handover OTPs with **In-App Handover Code** across M3 + M4 & isolate Auth OTPs | Full-Stack / DB | Alembic `20261215_0005`, `handover_verifications`, `auth_otps`, `HandoverVerificationCard` |
| M5-01 | `PRE_HANDOVER`/`POST_RETURN` checkpoints, private S3/MinIO presigned media storage, reviews, disputes & audit trail | Backend / DB | Alembic `20261215_0006` + live PostgreSQL 16 & MinIO S3 SigV4 verified |
| M5-02 | `EvidenceDisputesPanel` in `apps/web`, partner incident uploads in `apps/delivery` & disputes/moderation in `apps/admin` | Packages / Frontend | Presigned direct uploads, signed previews, moderation & dispute workflows |
| M5-03 | Post-audit stage-aware per-party checkpoint locking (`DELIVERY` legs) & missing/cancelled evidence hardening | Full-Stack / DB | Alembic `20261215_0007` (`owner_locked_at`, `renter_locked_at`) + all 4 fulfillment mode tests |
| TCS-01 | Unified profile, reputation, public profile isolation, avatar/thumbnail processing & data export/deletion | Full-Stack / DB | `profile_service.py`, `UnifiedProfilePanel.tsx`, `/users/[id]` |
| TCS-02 | Identity, email & phone verification + granular `AdminPermissionScope` KYC & chat transcript gating | Backend / Admin | Private MinIO KYC URLs with mandatory logged reason |
| TCS-03 | Delivery Partner In-App Chat (REST + WS + Redis Pub/Sub), quick replies, XSS/code-leak guard & report/block | Shared / All Apps | `DeliveryChatPanel` across `web` & `delivery`, Admin chat moderation |
| TCS-04 | Unified Notifications, security hardening (lockout, refresh reuse detection, magic bytes, headers) & retention | Full-Stack | `NotificationBellMenu`, `SecurityTelemetryMiddleware`, retention purge |
| TCS-05 | Bounded DB pool, Redis TTL caching, health readiness, observability metrics, backup/restore drill & load test | Backend / Infra | Verified against live PG16 + Redis + MinIO (500 concurrent WSs, 100+ users, 0% err) |
| SEC-01 | Final security audit fixes (sync WS loop dispatch, EXIF GPS stripping, profile cache invalidation, IP/reset rate limits, admin scopes) & GitHub push (`5d0cf0e`) | Security / Audit | Pushed cleanly to `https://github.com/anytime-rentals/Anytime.git` (`main`) |
| M6-01 | M6 Infrastructure & Deployment Planning (`DEPLOYMENT_ARCHITECTURE.md`, `INFRASTRUCTURE_COST_ESTIMATE.md`, `PRODUCTION_READINESS_CHECKLIST.md`, `DEPLOYMENT_RUNBOOK.md`) | M6 / Docs | Audited repo, compared India cloud hosts, estimated 3 cost tiers, documented rollout & DR |
| M6-02 | Production multi-stage Dockerfiles, Next.js standalone builds, `docker-compose.prod.yml`, GitHub Actions CI/CD (`ci.yml`, `containers.yml`), ownership audit & full Compose E2E | M6 / DevOps | Verified all 4 Docker images (`392MB`/`295MB`/`283MB`/`283MB`), non-root UIDs, live PG16/Redis/MinIO/WS/presign E2E |
| M6-03A | M6-03 Domain-independent staging preparation (`infrastructure/staging/*`, `Caddyfile`, `validate_staging_env.py`, `M6_03_ACCOUNT_SETUP_CHECKLIST.md`, `M6_03_STAGING_PREPARATION.md`) | M6 / Ops | Verified Caddy config, both Compose profiles, env validator, and paid-service dependency matrix under `anytimeedo@gmail.com` |

---

## Pending Tasks (M6)

| ID | Task | Milestone | Status |
| --- | --- | --- | --- |
| M6-03B | Approve budget, add DigitalOcean billing (`anytimeedo@gmail.com`), provision `BLR1` staging, acquire final domain + Cloudflare DNS, enable GHCR & backups | M6 | Blocked (Awaiting Budget & Domain Approval) |
| M6-04 | Staging security verification, Controlled Pilot launch & Production readiness sign-off | M6 | Pending |

---

## Blocked / Open Decisions

- External cloud provisioning (`DigitalOcean BLR1` vs `AWS ap-south-1`), Anytime-owned Docker/registry credentials, domain acquisition, SMS DLT/Email OTP vendor keys, commercial OSM tile plan (`MapTiler`/`Stadia` vs self-hosted PMTiles), and optional third-party KYC vendor integration must be created strictly under Anytime's designated account email (`anytimeedo@gmail.com`) per `docs/M6_03_ACCOUNT_SETUP_CHECKLIST.md` upon founder sign-off.
- No paid cloud infrastructure, external accounts, or image pushes have been performed during M6-01/M6-02.
