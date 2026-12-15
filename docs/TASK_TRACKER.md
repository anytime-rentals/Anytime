# TASK TRACKER — ANYTIME

Last Updated: 2026-12-15  
Current Milestone: **M0 — Repository Audit + Monorepo Setup**

---

## Completed Tasks (M0)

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

---

## Pending Tasks (M1–M6)

| ID | Task | Milestone | Status |
| --- | --- | --- | --- |
| M1-01 | User, partner profile & membership SQLAlchemy models + initial Alembic migration | M1 | Pending |
| M1-02 | Auth endpoints (register, login, refresh, `/users/me`) + RBAC dependencies | M1 | Pending |
| M1-03 | Membership plan listing & subscription endpoints | M1 | Pending |
| M1-04 | Shared auth state & protected layouts across `web`, `delivery`, `admin` | M1 | Pending |
| M2-01 | Rental-only `items`, `item_media`, `item_availability_blocks` schema & APIs | M2 | Pending |
| M2-02 | Nearby discovery & owner listing UI in `apps/web` | M2 | Pending |
| M3-01 | Negotiation, `rentals` (Rental ID + Rental Pass), and `rental_otps` | M3 | Pending |
| M3-02 | Independent pickup/return mode selection & self-handover/return UI | M3 | Pending |
| M4-01 | Optional `delivery_legs` APIs & `apps/delivery` partner console | M4 | Pending |
| M5-01 | `condition_evidence`, `reviews`, and `disputes` workflows | M5 | Pending |
| M6-01 | `apps/admin` governance UI & E2E verification | M6 | Pending |

---

## Blocked / Open Decisions

- None in M0.
- Note for M1+: Docker Desktop must be running locally before executing `alembic upgrade head` against PostgreSQL 16.
