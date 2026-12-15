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

## M3: Negotiation, Rental ID, Rental Pass & Self-Fulfillment Lifecycle
- Implement `rental_negotiations`, `negotiation_messages`, `rentals`, `rental_otps` models + migration.
- Build negotiation & counter-offer flow leading to unique **Rental ID** and **Rental Pass** issuance.
- Support independent `pickup_mode` and `return_mode` selection (`SELF` or `DELIVERY`).
- Implement OTP generation & verification for handover and return.

## M4: Optional Delivery Partner Legs & Partner App
- Implement `delivery_legs` model + migration and partner dispatch APIs.
- Build `apps/delivery` dispatch queue, leg acceptance, Rental Pass scan/verification, and OTP handover/return flows.
- Link independent pickup/return legs cleanly to rental state transitions.

## M5: Condition Evidence, Reviews & Disputes
- Implement `condition_evidence` (MinIO/S3 presigned upload + verification), `reviews`, and `disputes` models + migration.
- Enforce `PRE_HANDOVER` and `POST_RETURN` evidence checkpoints before handover/return completion.
- Build review submission and dispute filing flows in `apps/web`.

## M6: Internal Admin Dashboard, Hardening & Release Readiness
- Build `apps/admin` screens: membership plan manager, delivery partner approvals, dispute adjudication, rental pass & audit log viewer.
- Add end-to-end integration tests, security review, Docker production build checks, and deployment readiness verification.
