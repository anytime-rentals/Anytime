# ARCHITECTURE — ANYTIME

## 1. High-Level Architecture

ANYTIME is structured as a **monorepo** pairing three purpose-built Next.js frontend applications with a modular-monolith FastAPI backend and PostgreSQL persistence.

```text
+--------------------+  +--------------------+  +--------------------+
|     apps/web       |  |   apps/delivery    |  |     apps/admin     |
|  Owner & Renter    |  |  Delivery Partner  |  |   Internal Admin   |
|    (Port 3000)     |  |    (Port 3001)     |  |    (Port 3002)     |
+---------+----------+  +---------+----------+  +---------+----------+
          |                       |                       |
          +-----------------------+-----------------------+
                                  |
             +--------------------+--------------------+
             |     packages/design-system              |
             |     packages/shared-types               |
             |     packages/api-client                 |
             +--------------------+--------------------+
                                  | HTTPS / JSON (/api/v1)
                                  v
+-----------------------------------------------------------------------+
|                         backend/ (FastAPI)                            |
|  api/v1 -> modules/ (auth, listings, rentals, delivery, memberships,  |
|                      evidence_disputes, admin)                        |
|  core/ (enums, exceptions, security) | services/ | schemas/ | models/ |
+-------------------+----------------------------+----------------------+
                    |                            |
                    v                            v
          +------------------+        +--------------------+
          | PostgreSQL 16    |        | Redis 7 & MinIO S3 |
          | (SQLAlchemy +    |        | (OTP throttling,   |
          |  Alembic)        |        |  condition media)  |
          +------------------+        +--------------------+
```

---

## 2. Application Boundaries

| App / Package | Responsibility | Must NOT Contain |
| --- | --- | --- |
| `apps/web` | Single-account Owner & Renter workflows: discovery, item listing, negotiation, Rental Pass, self-pickup/return, delivery requests, reviews, disputes | Delivery partner dispatch console or admin governance |
| `apps/delivery` | Delivery partner onboarding status, assigned pickup/return legs, route/status transitions, OTP verification, handover/return evidence upload | Marketplace browsing or admin config |
| `apps/admin` | Membership plan configuration, partner verification, Rental Pass audit, dispute adjudication | Consumer rental checkout flows |
| `packages/shared-types` | Canonical domain enums & API DTO interfaces | Runtime side effects or UI components |
| `packages/api-client` | Typed HTTP client, error normalization, auth token injection | Duplicate endpoint URLs inside apps |
| `packages/design-system` | Color tokens, Tailwind preset, Inter typography, reusable UI primitives | Business-specific API calls |

---

## 3. Core Product Invariants in Architecture

1. **Rental-Only Marketplace:** Listings only model rental rates (`hourly`, `daily`, `weekly`, `deposit`) and availability windows. There is no purchase price or sale checkout flow anywhere in the schema or API.
2. **Unified Owner + Renter Account:** Every standard `USER` account can both publish items and book items without creating separate accounts.
3. **Unique Rental ID & Rental Pass:** Confirmed rentals generate a human-readable `rental_code` (Rental ID) and a signed/verifiable `rental_pass_token` (Rental Pass) used across self-handover and delivery-partner handover.
4. **Independent Pickup & Return Preferences:**
   - `pickup_mode` (`SELF | DELIVERY`) and `return_mode` (`SELF | DELIVERY`) are stored and fulfilled independently.
   - `SELF` pickup and `SELF` return are always permitted regardless of delivery partner availability or optional delivery toggles.
5. **OTP + Condition Evidence Chain:**
   - Handover requires `PRE_HANDOVER` condition evidence + handover OTP verification.
   - Return requires `POST_RETURN` condition evidence + return OTP verification.
6. **Configurable Membership Plans:** Plan entitlements (listing limits, fee discounts, priority support, deposit waivers) live in database-backed `membership_plans` managed via `apps/admin` rather than hardcoded constants.

---

## 4. Backend Modular Monolith Layout

`backend/app/` separates cross-cutting infrastructure (`config/`, `core/`, `database/`, `models/`, `schemas/`, `services/`) from vertical domain modules under `modules/` (`auth`, `listings`, `rentals`, `delivery`, `memberships`, `evidence_disputes`, `admin`). This preserves fast transactional consistency inside PostgreSQL while preventing circular dependencies and code duplication.
