#!/usr/bin/env bash
set -euo pipefail

# ANYTIME backup script: PostgreSQL custom dump + MinIO /data archive + SHA256 checksums.
# Default destination is /tmp/anytime-backups (never stored inside tracked Git paths).

BACKUP_ROOT="${BACKUP_ROOT:-/tmp/anytime-backups}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
DEST_DIR="${BACKUP_ROOT}/${STAMP}"

POSTGRES_CONTAINER="${POSTGRES_CONTAINER:-anytime-postgres}"
POSTGRES_USER="${POSTGRES_USER:-anytime}"
POSTGRES_DB="${POSTGRES_DB:-anytime_db}"
MINIO_CONTAINER="${MINIO_CONTAINER:-anytime-minio}"

mkdir -p "$DEST_DIR"

echo "==> Dumping PostgreSQL database '${POSTGRES_DB}' from ${POSTGRES_CONTAINER}..."
docker exec "$POSTGRES_CONTAINER" pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc > "${DEST_DIR}/postgres_${POSTGRES_DB}.dump"

echo "==> Copying & archiving MinIO /data objects from ${MINIO_CONTAINER}..."
docker cp "${MINIO_CONTAINER}:/data" "${DEST_DIR}/minio_data"
tar -czf "${DEST_DIR}/minio_data.tar.gz" -C "${DEST_DIR}/minio_data" .
rm -rf "${DEST_DIR}/minio_data"

echo "==> Generating SHA-256 verification manifest..."
(cd "$DEST_DIR" && shasum -a 256 "postgres_${POSTGRES_DB}.dump" "minio_data.tar.gz" > SHA256SUMS)

echo "==> Backup completed successfully at: ${DEST_DIR}"
ls -lh "$DEST_DIR"
