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
| `apps/delivery` | Delivery partner onboarding status, availability & service areas, job queue/accept/reject, route/status transitions, In-App Handover Code verification (collection code display, drop-off code entry), fee summary | Marketplace browsing, rental terms/pricing edits, contact info, or admin config |
| `apps/admin` | Membership plan configuration, partner approvals/suspensions, delivery job monitoring/reassignment, pricing config, complaints, Rental Pass audit, dispute adjudication | Consumer rental checkout flows |
| `packages/shared-types` | Canonical domain enums & API DTO interfaces | Runtime side effects or UI components |
| `packages/api-client` | Typed HTTP client, error normalization, auth token injection | Duplicate endpoint URLs inside apps |
| `packages/design-system` | Color tokens, Tailwind preset, Inter typography, reusable UI primitives | Business-specific API calls |

---

## 3. Core Product Invariants in Architecture

1. **Rental-Only Marketplace:** Listings only model rental rates (`hourly`, `daily`, `weekly`, `deposit`) and availability windows. There is no purchase price or sale checkout flow anywhere in the schema or API.
2. **Unified Owner + Renter Account:** Every standard `USER` account can both publish items and book items without creating separate accounts.
3. **Unique Rental ID & Rental Pass:** Confirmed rentals generate a non-guessable human-readable `rental_code` (Rental ID) and an HMAC-derived `RentalPass` whose SHA-256 hash is stored in `rental_passes` with expiry, revocation, rotation, and participant-only verification.
4. **Independent Pickup & Return Preferences:**
   - `pickup_mode` (`SELF | DELIVERY`) and `return_mode` (`SELF | DELIVERY`) are stored and fulfilled independently across all four combinations.
   - `SELF` pickup and `SELF` return are always permitted regardless of delivery partner availability or optional delivery toggles.
5. **Negotiation, Availability Locking & In-App Handover Verification (M3–M5):**
   - Negotiations persist immutable `negotiation_offers` records; mutual acceptance locks the `Item` row (`SELECT ... FOR UPDATE`), creates the `Rental`, and inserts an atomic `CONFIRMED_RENTAL` block in `item_availability_blocks` (released only on valid pre-fulfilment cancellation).
   - **OTP Scope Policy:** OTPs (`auth_otps`) are strictly scoped to user registration verification and login verification. Physical rental/delivery handovers never use OTPs.
   - **In-App Handover Code Lifecycle:** Every physical handover generates a fresh cryptographically random 6-digit code displayed exclusively inside the authenticated app of the designated receiving party (`RECEIVER`), while the handing-over party (`GIVER`) enters and verifies the code in their own app (`handover_verifications`, HMAC-SHA256 hashed, 5-minute expiry, 5-attempt cap, single-use invalidation):
     - `SELF_PICKUP` (Renter displays → Owner verifies → `ACTIVE`) & `SELF_RETURN` (Owner displays → Renter verifies → `RETURNED`).
     - Condition evidence checkpoints (`PRE_HANDOVER` / `POST_RETURN`) layer onto handover/return in M5.
6. **Optional Delivery Partner Legs & Privacy Boundaries (M4):**
   - For `pickup_mode = DELIVERY` and/or `return_mode = DELIVERY`, confirmed rentals spawn independent `DeliveryJob` rows (`PICKUP` / `RETURN`) linked to `rental_id` and `rental_code`; `SELF` legs create zero delivery jobs.
   - `DeliveryJob` state machine: `PENDING_ASSIGNMENT` → `OFFERED` → `ACCEPTED` → `PARTNER_TO_PICKUP` → `ITEM_COLLECTED` → `IN_TRANSIT` → `DELIVERED` (`PICKUP` leg) / `RETURNED_TO_ORIGIN` (`RETURN` leg), with pre-collection `CANCELLED` and `FAILED` handling. Atomic acceptance uses `SELECT ... FOR UPDATE`.
   - Separate In-App Handover Codes verify `DELIVERY_PICKUP_COLLECTION` (Partner displays → Owner verifies), `DELIVERY_PICKUP_DROPOFF` (Renter displays → Partner verifies → Rental `ACTIVE`), `DELIVERY_RETURN_COLLECTION` (Partner displays → Renter verifies), and `DELIVERY_RETURN_DROPOFF` (Owner displays → Partner verifies → Rental `RETURNED`).
   - Privacy & Least Privilege: Partners never see Owner/Renter contact details, Rental Pass tokens, negotiation messages, or payment info; exact addresses are masked outside active assignment windows; partners never see drop-off handover codes in API responses or UI.
7. **Configurable Membership Plans & Delivery Pricing:** Plan entitlements live in `membership_plans` and delivery fees (`FIXED` / `DISTANCE` via `DistanceProviderProtocol` + Haversine dev fallback) live in `delivery_pricing_configs`, both managed via `apps/admin`. Delivery charges are displayed separately pre-confirmation and exclude Anytime transaction commissions.

---

## 4. Backend Modular Monolith Layout

`backend/app/` separates cross-cutting infrastructure (`config/`, `core/`, `database/`, `models/`, `schemas/`, `services/`) from vertical domain modules under `modules/` (`auth`, `listings`, `rentals`, `delivery`, `memberships`, `evidence_disputes`, `admin`). This preserves fast transactional consistency inside PostgreSQL while preventing circular dependencies and code duplication.
