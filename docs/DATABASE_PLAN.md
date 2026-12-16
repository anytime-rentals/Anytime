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
  - `id` (UUID PK), `user_id` (FK `users.id`, unique), `vehicle_type`, `vehicle_details`, `service_area`, `license_number`, `verification_doc_ref`, `contact_phone`, `is_available` (bool), `approval_status` (`PENDING | APPROVED | REJECTED | SUSPENDED`), `rejection_reason`, `approved_at`, `approved_by_admin_id`
- **`auth_sessions`**
  - `id` (UUID PK), `user_id` (FK `users.id`, indexed), `refresh_token_hash` (unique), `active_role`, `expires_at`, `revoked_at`, `user_agent`, `ip_address`
- **`password_reset_tokens`**
  - `id` (UUID PK), `user_id` (FK `users.id`, indexed), `token_hash` (unique), `expires_at`, `used_at`
- **`auth_otps`** (strictly registration/login verification OTPs; never handovers)
  - `id` (UUID PK), `user_id` (FK `users.id`, indexed), `purpose` (`REGISTRATION_VERIFICATION | LOGIN_VERIFICATION`), `otp_hash`, `otp_salt`, `expires_at`, `attempt_count`, `max_attempts`, `last_attempt_at`, `verified_at`, `invalidated_at`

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
  - `id` (UUID PK), `item_id` (FK `items.id`, indexed), `rental_id` (nullable FK `rentals.id`, indexed, added in M3), `starts_at`, `ends_at` (`ends_at > starts_at` check constraint), `reason` (`OWNER_BLOCK | CONFIRMED_RENTAL`), `notes`

### Negotiation, Rentals, Rental Pass & OTPs (Implemented in M3)
- **`rental_negotiations`**
  - `id` (UUID PK), `item_id` (FK `items.id`, indexed), `owner_id` (FK `users.id`, indexed), `renter_id` (FK `users.id`, indexed)
  - `status` (`REQUESTED | NEGOTIATING | ACCEPTED | REJECTED | CANCELLED | EXPIRED`), `current_offer_id` (UUID nullable), `expires_at`, `accepted_at`, `confirmed_rental_id` (unique UUID nullable)
  - Check constraint: `owner_id <> renter_id`
- **`negotiation_offers`** (immutable offer & counter-offer history)
  - `id` (UUID PK), `negotiation_id` (FK `rental_negotiations.id`, indexed), `offered_by_user_id` (FK `users.id`), `offer_number` (unique per negotiation)
  - `start_at`, `end_at`, `daily_rate_paise`, `total_rental_paise`, `security_deposit_paise`, `pickup_mode` (`SELF | DELIVERY`), `return_mode` (`SELF | DELIVERY`), `pickup_delivery_fee_paise`, `return_delivery_fee_paise`, `delivery_address`, `delivery_latitude`, `delivery_longitude`, `terms_note`, `status` (`PENDING | SUPERSEDED | ACCEPTED | REJECTED | EXPIRED`), `expires_at`
- **`negotiation_messages`**
  - `id` (UUID PK), `negotiation_id` (FK `rental_negotiations.id`, indexed), `sender_id` (FK `users.id`), `offer_id` (nullable FK `negotiation_offers.id`), `message_text`
- **`rentals`**
  - `id` (UUID PK), `rental_code` (unique non-guessable **Rental ID**, e.g. `RNT-7K9P2M4X8Q`)
  - `negotiation_id` (unique FK `rental_negotiations.id`), `accepted_offer_id` (FK `negotiation_offers.id`), `item_id` (FK `items.id`, indexed), `owner_id` (FK `users.id`, indexed), `renter_id` (FK `users.id`, indexed)
  - Immutable snapshot: `item_title_snapshot`, `item_category_snapshot`, `currency`, `start_at`, `end_at`, `agreed_daily_rate_paise`, `agreed_total_rental_paise`, `agreed_deposit_paise`, `agreed_pickup_delivery_fee_paise`, `agreed_return_delivery_fee_paise`, `delivery_address_snapshot`, `delivery_latitude`, `delivery_longitude`, `agreed_terms_note`
  - Independent modes: `pickup_mode` (`SELF | DELIVERY`), `return_mode` (`SELF | DELIVERY`)
  - `status` (`CONFIRMED | PICKUP_PENDING | ACTIVE | RETURN_PENDING | RETURNED | COMPLETED | DISPUTED | CANCELLED`), `confirmed_at`, `pickup_verified_at`, `return_verified_at`, `cancelled_at`, `cancelled_by_user_id`, `cancellation_reason`
- **`rental_passes`**
  - `id` (UUID PK), `rental_id` (unique FK `rentals.id`), `pass_token_hash` (unique SHA-256 hash), `pass_nonce`, `expires_at`, `revoked_at`, `revoked_reason`, `last_verified_at`
- **`rental_otps`** *(archived M3 legacy table retained read-only for historical audit; superseded by `handover_verifications` in migration `20261215_0005`)*
- **`rental_events`**
  - `id` (UUID PK), `rental_id` (FK `rentals.id`, indexed), `actor_id` (nullable FK `users.id`), `event_type`, `from_status`, `to_status`, `metadata_json`

### Optional Delivery Partner Operations & Admin Audit (Implemented in M4)
- **`delivery_pricing_configs`**
  - `id` (UUID PK), `code` (unique, e.g. `DEFAULT_INR`), `name`, `city` (nullable indexed), `currency`, `pricing_mode` (`FIXED | DISTANCE`), `base_pickup_fee_paise`, `base_return_fee_paise`, `per_km_rate_paise`, `min_fee_paise` (all `>= 0` check constraints), `is_default`, `is_active`
- **`delivery_jobs`**
  - `id` (UUID PK), `job_code` (unique, indexed), `rental_id` (FK `rentals.id`, indexed), `rental_code` (indexed), `leg_type` (`PICKUP | RETURN`), `status` (`PENDING_ASSIGNMENT | OFFERED | ACCEPTED | PARTNER_TO_PICKUP | ITEM_COLLECTED | IN_TRANSIT | DELIVERED | RETURNED_TO_ORIGIN | CANCELLED | FAILED`, indexed)
  - Assignment: `assigned_partner_id` (FK `users.id`), `offered_to_partner_id` (FK `users.id`), `offer_expires_at`
  - Privacy & route fields: `city`, `service_area`, `origin_neighborhood`, `destination_neighborhood`, `origin_address`, `destination_address`, `estimated_distance_km`
  - Fee snapshot: `currency`, `delivery_fee_paise` (`>= 0`), `pricing_rule_code`
  - Lifecycle timestamps/reasons: `accepted_at`, `collected_at`, `in_transit_at`, `completed_at`, `failed_at`, `cancelled_at`, `failure_reason`, `cancellation_reason`
  - Unique constraint on `(rental_id, leg_type)` preventing duplicate pickup/return legs
- **`delivery_job_otps`** *(archived M4 legacy table retained read-only for historical audit; superseded by `handover_verifications` in migration `20261215_0005`)*
- **`handover_verifications`** *(Unified M3 + M4 In-App Handover Code system, migration `20261215_0005`)*
  - `id` (UUID PK), `rental_id` (FK `rentals.id`, indexed), `delivery_job_id` (nullable FK `delivery_jobs.id`, indexed)
  - `handover_type` (`SELF_PICKUP | SELF_RETURN | DELIVERY_PICKUP_COLLECTION | DELIVERY_PICKUP_DROPOFF | DELIVERY_RETURN_COLLECTION | DELIVERY_RETURN_DROPOFF`)
  - Explicit roles: `giver_user_id` (FK `users.id`, verifier), `receiver_user_id` (FK `users.id`, code recipient); DB check `giver_user_id <> receiver_user_id`
  - Security: `code_hash` (HMAC-SHA256), `code_salt`, `expires_at` (5 min), `attempt_count`, `max_attempts` (5), `last_attempt_at`, `cooldown_until`, `status` (`PENDING | VERIFIED | EXPIRED | LOCKED | SUPERSEDED | CANCELLED`), `verified_at`, `invalidated_at`
- **`delivery_job_events`**
  - `id` (UUID PK), `job_id` (FK `delivery_jobs.id`, indexed), `actor_id` (nullable FK `users.id`), `event_type`, `from_status`, `to_status`, `metadata_json`
- **`delivery_complaints`**
  - `id` (UUID PK), `job_id` (FK `delivery_jobs.id`, indexed), `rental_id` (FK `rentals.id`, indexed), `reported_by_user_id` (FK `users.id`), `reason_code`, `description`, `status` (`OPEN | UNDER_REVIEW | RESOLVED | DISMISSED`, indexed), `resolution_notes`, `resolved_by_admin_id`
- **`admin_audit_logs`**
  - `id` (UUID PK), `actor_admin_id` (FK `users.id`, indexed), `action` (indexed), `entity_type`, `entity_id`, `metadata_json`
### Condition Evidence, Reviews, Disputes & Moderation (Implemented in M5)
- **`evidence_requirement_configs`**
  - `id` (UUID PK), `code` (unique, seeded `DEFAULT_EVIDENCE_POLICY`), `name`, `min_photo_count`, `max_photo_count`, `max_video_count`, `max_file_size_bytes`, `allowed_mime_types_json`, `upload_expiry_seconds`, `is_default`, `is_active`
- **`rental_evidence_checkpoints`** *(Stage-aware per-party lock columns `owner_locked_at`, `renter_locked_at` added in migration `20261215_0007`)*
  - `id` (UUID PK), `rental_id` (FK `rentals.id`, indexed), `stage` (`PRE_HANDOVER | POST_RETURN`), `status` (`OPEN | SUBMITTED | LOCKED | MISSING_EXCEPTION | CANCELLED`), `config_code`, `owner_submitted_at`, `renter_submitted_at`, `owner_locked_at`, `renter_locked_at`, `locked_at`, `exception_reason`, `exception_reported_by_user_id`, `exception_notes`; unique `(rental_id, stage)`
- **`rental_evidence`** (metadata in PostgreSQL, binaries in private MinIO S3 bucket)
  - `id` (UUID PK), `rental_id`, `checkpoint_id`, `delivery_job_id` (nullable FK for `DELIVERY_PARTNER` incident media), `submitted_by_user_id`, `submitter_role` (`OWNER | RENTER | DELIVERY_PARTNER | ADMIN`), `stage`, `media_type` (`IMAGE | VIDEO`), `object_key` (unique safe server key), `safe_filename`, `mime_type`, `file_size_bytes` (`>= 0`), `upload_status` (`PENDING_UPLOAD | UPLOADED | FAILED | DELETED | EXPIRED`), `upload_expires_at`, `uploaded_at`, `captured_at`, `description`, `condition_notes`, `accessories_notes`, `visible_defects_notes`, `is_append_only`, `is_locked`, `deleted_at`
- **`rental_reviews`** & **`review_reports`**
  - `rental_reviews`: `id`, `rental_id`, `item_id`, `reviewer_id`, `reviewee_id`, `reviewer_role`, `overall_rating` (1–5), `condition_rating`, `communication_rating`, `punctuality_rating`, `comment`, `moderation_status` (`PUBLISHED | REPORTED | HIDDEN | REMOVED`), `moderated_by_admin_id`, `moderation_notes`; unique `(rental_id, reviewer_id)`, check `reviewer_id <> reviewee_id`
  - `review_reports`: `id`, `review_id`, `reported_by_user_id`, `reason`, `details`, `status` (`OPEN | REVIEWED | DISMISSED | ACTION_TAKEN`), `reviewed_by_admin_id`, `resolution_notes`; unique `(review_id, reported_by_user_id)`
- **`rental_disputes`**, **`dispute_messages`**, **`dispute_evidence`**, & **`dispute_events`**
  - `rental_disputes`: `id`, `dispute_code` (unique), `rental_id`, `delivery_job_id`, `opened_by_user_id`, `against_user_id`, `category`, `title`, `description`, `status` (`OPEN | UNDER_REVIEW | WAITING_FOR_INFORMATION | RESOLVED | REJECTED | CLOSED`), `assigned_admin_id`, `internal_admin_notes` (hidden from users), `additional_info_requested_from`, `additional_info_prompt`, `resolution_summary`, `resolved_by_admin_id`, `resolved_at`, `closed_at`
  - `dispute_messages`: thread messages (`is_internal_admin_note` filtered out for non-admin callers)
  - `dispute_evidence`: unique `(dispute_id, evidence_id)` links to `PRE_HANDOVER`, `POST_RETURN`, or append-only dispute uploads
  - `dispute_events`: immutable audit trail of dispute transitions and assignments

### Trust, Verification, Chat, Notifications & Security (Migration `20261216_0010`)
- **`users` & `user_profiles` & `user_roles` & `auth_sessions` extensions:**
  - `users`: `email_verified`, `phone_verified`, `failed_login_attempts`, `locked_until`, `suspended_at`, `suspension_reason`, `suspended_by_admin_id`, `deletion_requested_at`, `deletion_reason`
  - `user_profiles`: `avatar_thumb_url`, `preferred_latitude`, `preferred_longitude`
  - `user_roles`: `admin_scope` (`SUPER_ADMIN | TRUST_MODERATOR | OPERATIONS | SECURITY_AUDITOR`)
  - `auth_sessions`: `revoked_reason`, `last_used_at`
- **`rental_reviews` extension:**
  - `delivery_job_id` (FK `delivery_jobs.id`), `reviewee_role` (`OWNER | RENTER | DELIVERY_PARTNER`), `accuracy_rating`, `item_care_rating`, `timeliness_rating`, `professionalism_rating`, `item_handling_rating`
  - Composite index + unique constraint permitting one review per `(rental_id, reviewer_id, reviewee_role)`
- **`user_verifications`**
  - `id`, `user_id` (FK `users.id`), `verification_scope` (`EMAIL | PHONE | IDENTITY | DELIVERY_PARTNER`), `status` (`NOT_STARTED | PENDING | UNDER_REVIEW | APPROVED | REJECTED | RESUBMISSION_REQUIRED`), `document_type`, `document_object_key`, `document_mime_type`, `document_size_bytes`, `submitted_note`, `rejection_reason`, `reviewed_by_admin_id`, `reviewed_at`, `retention_expires_at`, `purged_at`
- **`user_preferences`** & **`data_export_requests`**
  - Per-category notification toggles, `show_read_receipts`, `quiet_mode_enabled`, plus sanitized personal export bundles with expiry
- **`delivery_conversations`**, **`delivery_chat_messages`**, & **`delivery_chat_reports`**
  - `delivery_conversations`: unique `delivery_job_id`, `rental_id`, `owner_id`, `renter_id`, `assigned_partner_id`, `status` (`ACTIVE | READ_ONLY | CLOSED`), `retention_until`, per-participant `*_last_read_at`, `blocked_user_ids_json`
  - `delivery_chat_messages`: `conversation_id`, `sender_id`, `sender_role`, `message_type` (`TEXT | QUICK_REPLY | SYSTEM_NOTICE`), `body`, `is_quick_reply`, `delivered_at`, `deleted_at`
  - `delivery_chat_reports`: `conversation_id`, `message_id`, `reported_by_user_id`, `reason`, `details`, `block_chat`, `status`, `reviewed_by_admin_id`, `resolution_notes`
- **`notifications`**
  - `id`, `user_id`, `category`, `title`, `body`, `entity_type`, `entity_id`, `dedupe_key` (unique per `(user_id, dedupe_key)`), `is_read`, `read_at`, `expires_at`
- **`security_events`**
  - `id`, `user_id`, `event_type`, `severity` (`INFO | WARN | HIGH | CRITICAL`), `ip_address` (masked on read), `user_agent`, `request_id`, `details_json`

---

## 2. Integrity & Indexing Rules

- **No Sale Columns:** `items` and `rentals` contain strictly rental pricing and deposit fields.
- **Self-Fulfillment Guarantee:** Check constraints on `items` ensure `allows_self_pickup = true` and `allows_self_return = true`.
- **Overlap Prevention:** Confirmed rentals insert a corresponding `item_availability_blocks` row; M2/M3 will enforce non-overlapping date ranges (`EXCLUDE USING gist` or transactional row locking + range check).
- **Indexes:** Geospatial/city index on `items(city, is_active)`, composite index on `rentals(owner_id, status)` and `rentals(renter_id, status)`, unique index on `rentals(rental_code)`, unique `(rental_id, leg_type)` constraint on `delivery_jobs`, and indexes on `delivery_jobs(status, leg_type, city)`.
