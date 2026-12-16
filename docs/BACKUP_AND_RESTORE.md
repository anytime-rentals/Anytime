# ANYTIME Backup, Retention & Disaster Recovery Runbook

## 1. Recovery Objectives

- **Target RPO (Recovery Point Objective):** `<= 24 hours` automated snapshots (`<= 1 hour` before schema migrations via manual `scripts/backup_db_minio.sh`).
- **Target RTO (Recovery Time Objective):** `<= 30 minutes` for local Docker/single-region recovery from `pg_dump` + MinIO archive.

## 2. Automated & Pre-Change Backup Procedure

Run from repository root:

```bash
chmod +x scripts/backup_db_minio.sh scripts/restore_verify.sh
./scripts/backup_db_minio.sh
```

What this backs up to `/tmp/anytime-backups/<UTC_TIMESTAMP>/` (never inside Git):
1. `postgres_anytime_db.dump` (`pg_dump -Fc` consistent snapshot of all tables, constraints, and Alembic history).
2. `minio_data.tar.gz` (private bucket objects: listing images, avatars, condition evidence, private KYC documents).
3. `SHA256SUMS` (cryptographic integrity manifest).

> **Important:** Production backups MUST be encrypted at rest (SSE-KMS / GPG / volume encryption) and stored in a separate region/account outside the application host. Never commit database dumps or private media tarballs into Git.

## 3. Non-Destructive Restore Drill

Always verify backups regularly without touching live production data:

```bash
./scripts/restore_verify.sh /tmp/anytime-backups/<UTC_TIMESTAMP>
```

`restore_verify.sh`:
1. Validates `SHA256SUMS`.
2. Verifies `minio_data.tar.gz` archive integrity.
3. Restores `postgres_anytime_db.dump` into an isolated temporary database (`anytime_restore_verify`).
4. Compares row counts across critical tables (`users`, `items`, `rentals`, `delivery_jobs`, `user_verifications`, `notifications`, `security_events`).
5. Drops `anytime_restore_verify` automatically in a `trap cleanup EXIT`.

## 4. Data Retention Enforcement

Configured defaults in `backend/app/config/settings.py`:
- `CHAT_RETENTION_DAYS=30`: completed delivery conversations move to read-only for 30 days, then message bodies are redacted while preserving audit metadata.
- `NOTIFICATION_RETENTION_DAYS=90`: expired user notifications are deleted.
- `KYC_RETENTION_DAYS=90`: expired verification artifacts are purged from private MinIO/S3 storage and `document_object_key` cleared.

Run via Trust/Security Admin console or API (`POST /api/v1/admin/retention/purge`, `SECURITY_AUDITOR` or `SUPER_ADMIN` scope).
