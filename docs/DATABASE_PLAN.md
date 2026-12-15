# DATABASE PLAN — ANYTIME

**Engine:** PostgreSQL 16  
**ORM / Migrations:** SQLAlchemy 2.0 (`Mapped` declarative models) + Alembic (`backend/migrations/`)  
**Primary Keys:** UUID (`UUIDPrimaryKeyMixin`) with `TimestampMixin` (`created_at`, `updated_at` UTC)

---

## 1. Core Tables & Relationships

### Identity, RBAC & Auth Sessions (Implemented in M1)
- **`users`**
  - `id` (UUID PK), `email` (unique, indexed), `phone` (unique, nullable), `password_hash`, `active_role` (`OWNER | RENTER | DELIVERY_PARTNER | ADMIN`)
  - `is_verified`, `is_active`
- **`user_profiles`**
  - `id` (UUID PK), `user_id` (FK `users.id`, unique), `full_name`, `display_name`, `bio`, `city`, `neighborhood`, `avatar_url`
- **`user_roles`**
  - `id` (UUID PK), `user_id` (FK `users.id`, indexed), `role` (`OWNER | RENTER | DELIVERY_PARTNER | ADMIN`), `is_active`, `granted_by_user_id` (nullable FK `users.id`)
  - Unique constraint on `(user_id, role)`; standard registration grants both `OWNER` and `RENTER` under one account
- **`delivery_partner_profiles`**
  - `id` (UUID PK), `user_id` (FK `users.id`, unique), `vehicle_type`, `service_area`, `license_number`, `approval_status` (`PENDING | APPROVED | SUSPENDED`)
- **`auth_sessions`**
  - `id` (UUID PK), `user_id` (FK `users.id`, indexed), `refresh_token_hash` (unique), `active_role`, `expires_at`, `revoked_at`, `user_agent`, `ip_address`
- **`password_reset_tokens`**
  - `id` (UUID PK), `user_id` (FK `users.id`, indexed), `token_hash` (unique), `expires_at`, `used_at`

### Configurable Memberships (Implemented in M1)
- **`membership_plans`**
  - `id` (UUID PK), `code` (unique, e.g. `OWNER_FREE`, `OWNER_PLUS`, `OWNER_PRO`, `RENTER_BASIC`, `RENTER_PLUS`, `RENTER_PRO`), `role_scope` (`OWNER | RENTER`), `tier` (`FREE | BASIC | PLUS | PRO`), `name`, `description`
  - `currency` (`INR`), `monthly_price_paise`, `billing_interval_days`, `entitlements_json`, `is_default`, `is_active`
- **`user_memberships`**
  - `id` (UUID PK), `user_id` (FK `users.id`, indexed), `plan_id` (FK `membership_plans.id`), `role_scope` (`OWNER | RENTER`), `status` (`ACTIVE | CANCELLED | EXPIRED`), `starts_at`, `ends_at`, `cancelled_at`

### Rental-Only Inventory (Implemented in M2)
- **`items`**
  - `id` (UUID PK), `owner_id` (FK `users.id`, indexed), `title`, `description`, `category` (indexed), `condition_summary`
  - `currency` (`INR`), `hourly_rate_paise` (nullable), `daily_rate_paise` (`> 0`), `weekly_rate_paise` (nullable), `security_deposit_paise` (`>= 0`)
  - `latitude`, `longitude`, `city` (indexed), `neighborhood`
  - `allows_self_pickup` (bool, **always `true`**, DB check constraint), `allows_delivery_pickup` (bool)
  - `allows_self_return` (bool, **always `true`**, DB check constraint), `allows_delivery_return` (bool)
  - `is_active` (indexed)
- **`item_media`**
  - `id` (UUID PK), `item_id` (FK `items.id`, indexed), `media_url`, `object_key`, `media_type` (`IMAGE | VIDEO`), `sort_order`
- **`item_availability_blocks`**
  - `id` (UUID PK), `item_id` (FK `items.id`, indexed), `starts_at`, `ends_at` (`ends_at > starts_at` check constraint), `reason` (`OWNER_BLOCK | CONFIRMED_RENTAL`), `notes`

### Negotiation & Rentals
- **`rental_negotiations`**
  - `id` (UUID PK), `item_id` (FK `items.id`), `owner_id` (FK `users.id`), `renter_id` (FK `users.id`)
  - `requested_start_at`, `requested_end_at`, `proposed_daily_rate_cents`, `proposed_deposit_cents`
  - `pickup_mode` (`SELF | DELIVERY`), `return_mode` (`SELF | DELIVERY`)
  - `status` (`OPEN | ACCEPTED | REJECTED | EXPIRED | CANCELLED`)
- **`negotiation_messages`**
  - `id` (UUID PK), `negotiation_id` (FK `rental_negotiations.id`), `sender_id` (FK `users.id`), `message_text`, `offer_daily_rate_cents` (nullable)
- **`rentals`**
  - `id` (UUID PK), `rental_code` (unique human-readable **Rental ID**, e.g. `RNT-2026-000123`)
  - `rental_pass_token` (unique **Rental Pass** verification code/hash)
  - `negotiation_id` (FK `rental_negotiations.id`, nullable), `item_id` (FK `items.id`), `owner_id` (FK `users.id`), `renter_id` (FK `users.id`)
  - `start_at`, `end_at`, `agreed_daily_rate_cents`, `agreed_deposit_cents`, `total_rental_cents`
  - `pickup_mode` (`SELF | DELIVERY`), `return_mode` (`SELF | DELIVERY`)
  - `status` (`CONFIRMED | PICKUP_PENDING | HANDED_OVER | ACTIVE | RETURN_PENDING | RETURNED | COMPLETED | DISPUTED | CANCELLED`)
  - `handed_over_at`, `returned_at`, `completed_at`

### Handover, Return, Delivery & Evidence
- **`rental_otps`**
  - `id` (UUID PK), `rental_id` (FK `rentals.id`), `purpose` (`HANDOVER | RETURN`), `otp_hash`, `expires_at`, `verified_at`, `verified_by_user_id` (FK `users.id`, nullable), `attempt_count`
- **`delivery_legs`**
  - `id` (UUID PK), `rental_id` (FK `rentals.id`), `leg_type` (`PICKUP | RETURN`), `partner_id` (FK `users.id`, nullable)
  - `status` (`REQUESTED | ASSIGNED | EN_ROUTE | COMPLETED | FAILED | CANCELLED`)
  - `pickup_address`, `dropoff_address`, `fee_cents`, `assigned_at`, `completed_at`
  - Unique constraint on `(rental_id, leg_type)` when active
- **`condition_evidence`**
  - `id` (UUID PK), `rental_id` (FK `rentals.id`), `uploaded_by_id` (FK `users.id`), `stage` (`PRE_HANDOVER | POST_RETURN`), `object_key`, `media_type`, `notes`

### Trust, Reviews, Disputes & Audit
- **`reviews`**
  - `id` (UUID PK), `rental_id` (FK `rentals.id`), `reviewer_id` (FK `users.id`), `reviewee_id` (FK `users.id`), `rating` (1–5 check constraint), `comment`
  - Unique constraint on `(rental_id, reviewer_id)`
- **`disputes`**
  - `id` (UUID PK), `rental_id` (FK `rentals.id`), `opened_by_id` (FK `users.id`), `reason_code`, `description`, `status` (`OPEN | UNDER_REVIEW | RESOLVED | CLOSED`), `resolution_notes`, `resolved_by_admin_id` (FK `users.id`, nullable)
- **`audit_logs`**
  - `id` (UUID PK), `actor_id` (FK `users.id`, nullable), `action`, `entity_type`, `entity_id`, `metadata_json`

---

## 2. Integrity & Indexing Rules

- **No Sale Columns:** `items` and `rentals` contain strictly rental pricing and deposit fields.
- **Self-Fulfillment Guarantee:** Check constraints on `items` ensure `allows_self_pickup = true` and `allows_self_return = true`.
- **Overlap Prevention:** Confirmed rentals insert a corresponding `item_availability_blocks` row; M2/M3 will enforce non-overlapping date ranges (`EXCLUDE USING gist` or transactional row locking + range check).
- **Indexes:** Geospatial/city index on `items(city, is_active)`, composite index on `rentals(owner_id, status)` and `rentals(renter_id, status)`, unique index on `rentals(rental_code)`, and index on `delivery_legs(status, leg_type)`.
