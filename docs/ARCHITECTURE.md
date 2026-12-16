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
6. **Condition Evidence, Private Media, Reviews & Disputes (M5):**
   - `PRE_HANDOVER` and `POST_RETURN` checkpoints track Owner, Renter, and Delivery Partner submissions separately via `rental_evidence_checkpoints` and `rental_evidence` without changing Rental fulfillment state directly or fabricating missing submissions (`MISSING_EXCEPTION` recorded explicitly when incomplete).
   - Media binaries live strictly in private S3-compatible MinIO buckets accessed via AWS SigV4 short-lived presigned upload (`300`s) and download (`120`s) URLs (`StorageProviderProtocol`), with server-side MIME/extension validation, size checks, safe object keys, and expired upload cleanup.
   - Once locked at handover, original evidence cannot be deleted or edited; additional dispute proof uses separate `is_append_only` records linked to `rental_disputes`.
   - Post-rental reviews (`rental_reviews`) enforce `RETURNED` completion, one review per participant, reporting, and Admin moderation (`HIDDEN` / `REMOVED` excluded from public views).
   - Disputes (`rental_disputes`) support categories, status transitions, evidence attachments, participant threads, Admin resolution, and strict isolation of `internal_admin_notes` / `is_internal_admin_note`.
6. **Optional Delivery Partner Legs & Privacy Boundaries (M4):**
   - For `pickup_mode = DELIVERY` and/or `return_mode = DELIVERY`, confirmed rentals spawn independent `DeliveryJob` rows (`PICKUP` / `RETURN`) linked to `rental_id` and `rental_code`; `SELF` legs create zero delivery jobs.
   - `DeliveryJob` state machine: `PENDING_ASSIGNMENT` → `OFFERED` → `ACCEPTED` → `PARTNER_TO_PICKUP` → `ITEM_COLLECTED` → `IN_TRANSIT` → `DELIVERED` (`PICKUP` leg) / `RETURNED_TO_ORIGIN` (`RETURN` leg), with pre-collection `CANCELLED` and `FAILED` handling. Atomic acceptance uses `SELECT ... FOR UPDATE`.
   - Separate In-App Handover Codes verify `DELIVERY_PICKUP_COLLECTION` (Partner displays → Owner verifies), `DELIVERY_PICKUP_DROPOFF` (Renter displays → Partner verifies → Rental `ACTIVE`), `DELIVERY_RETURN_COLLECTION` (Partner displays → Renter verifies), and `DELIVERY_RETURN_DROPOFF` (Owner displays → Partner verifies → Rental `RETURNED`).
   - Privacy & Least Privilege: Partners never see Owner/Renter contact details, Rental Pass tokens, negotiation messages, or payment info; exact addresses are masked outside active assignment windows; partners never see drop-off handover codes in API responses or UI.
7. **Configurable Membership Plans & Delivery Pricing:** Plan entitlements live in `membership_plans` and delivery fees (`FIXED` / `DISTANCE` via `DistanceProviderProtocol` + Haversine dev fallback) live in `delivery_pricing_configs`, both managed via `apps/admin`. Delivery charges are displayed separately pre-confirmation and exclude Anytime transaction commissions.

---

## 4. Backend Modular Monolith Layout

`backend/app/` separates cross-cutting infrastructure (`config/`, `core/`, `database/`, `models/`, `schemas/`, `services/`) from vertical domain modules under `modules/` (`auth`, `users`, `verifications`, `listings`, `rentals`, `delivery`, `chat`, `notifications`, `memberships`, `evidence_disputes`, `location`, `admin`). This preserves fast transactional consistency inside PostgreSQL while preventing circular dependencies and code duplication.

---

## 5. Trust, Communication, Security & Scalability Architecture (Current)

1. **Data Classification & Strict Separation:**
   - **Public Profile (`/users/{user_id}/public-profile`):** Display name, avatar (`avatar-content`), public bio, neighborhood/city, verified status booleans (`is_email_verified`, `is_phone_verified`, `is_identity_verified`), role reputation stats, and published reviews.
   - **Private Account (`/users/me*`):** Email, phone, sessions, preferences, data exports, deletion status.
   - **Private KYC & Chat Evidence:** Private MinIO objects (`identity-verifications/`) and private chat transcripts require `TRUST_MODERATOR`, `SECURITY_AUDITOR`, or `SUPER_ADMIN` scope plus mandatory justification (`reason >= 8 chars`), written to both `admin_audit_logs` and `security_events`.
2. **Authentication & Security Controls:**
   - Argon2 password hashing; bounded-lifetime JWT access tokens + opaque refresh tokens with rotation, `.with_for_update()` locking, and reuse detection (invalidating the entire compromised session).
   - Distributed Redis sliding-window rate limits + login brute-force lockout, password-change/suspension immediate session revocation, `SecurityTelemetryMiddleware` (CORS tightening, `413` body cap, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Cache-Control: no-store` on sensitive routes), and structured PII/secret redaction.
   - Strict Pillow decode + thumbnail generation for listing photos & avatars (`_thumb.jpg`), plus file magic-byte header validation blocking HTML/SVG/EXE spoofing on evidence and KYC uploads.
3. **Delivery Partner In-App Chat & Unified Notifications:**
   - Job-scoped conversations (`DeliveryConversation` — unique per `delivery_job_id`) shared exclusively by the rental Owner, Renter, and currently assigned Delivery Partner.
   - XSS/HTML blocking (`UNSAFE_CHAT_CONTENT`) and regex leakage guard preventing 6-digit handover/OTP sharing in chat messages.
   - Multi-worker WebSocket fan-out & presence via `RedisRealtimeBroker` (`redis.asyncio` Pub/Sub); automatic `READ_ONLY` lock after delivery completion (30-day retention) and immediate WebSocket/REST revocation on partner reassignment, cancellation, or account suspension.
4. **Scalability, Observability & Unresolved Production Risks:**
   - Bounded SQLAlchemy `QueuePool` (`pool_size=20`, `max_overflow=20`, `pool_timeout=15s`, `pool_recycle=1800s`, `pool_pre_ping=True`), Redis TTL caching on category trees/delivery pricing/public profiles/delivery metrics, `/api/v1/health/live` + `/api/v1/health/ready`, and `/api/v1/admin/observability/metrics` (p50/p95/p99 HTTP latencies, DB pool, Redis, WS stats).
   - **Unresolved Production Blockers:** Cloud KMS secret management, automated external KYC provider integration (current workflow supports private upload + manual Admin trust review only), live email/SMS OTP delivery gateway (`expose_dev_otp=False` in production), and automated off-host encrypted backup scheduler (verified locally via `scripts/backup_db_minio.sh` + `scripts/restore_verify.sh`).
