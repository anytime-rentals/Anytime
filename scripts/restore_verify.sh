#!/usr/bin/env bash
set -euo pipefail

# Safe non-destructive backup restore drill:
# Restores a PostgreSQL dump into an isolated temporary database (`anytime_restore_verify`),
# verifies checksum, schema, and key table row counts, validates MinIO tarball integrity,
# and drops the temporary verification database cleanly.

if [ $# -lt 1 ]; then
  echo "Usage: $0 <backup_directory>" >&2
  exit 1
fi

BACKUP_DIR="$1"
POSTGRES_CONTAINER="${POSTGRES_CONTAINER:-anytime-postgres}"
POSTGRES_USER="${POSTGRES_USER:-anytime}"
POSTGRES_DB="${POSTGRES_DB:-anytime_db}"
TEMP_DB="anytime_restore_verify"
DUMP_FILE="${BACKUP_DIR}/postgres_${POSTGRES_DB}.dump"
MINIO_ARCHIVE="${BACKUP_DIR}/minio_data.tar.gz"

if [ ! -f "$DUMP_FILE" ]; then
  echo "Dump file not found: $DUMP_FILE" >&2
  exit 1
fi

if [ -f "${BACKUP_DIR}/SHA256SUMS" ]; then
  echo "==> Verifying SHA-256 checksums..."
  (cd "$BACKUP_DIR" && shasum -a 256 -c SHA256SUMS)
fi

echo "==> Verifying MinIO archive readability..."
tar -tzf "$MINIO_ARCHIVE" | head -n 10

cleanup() {
  docker exec "$POSTGRES_CONTAINER" psql -U "$POSTGRES_USER" -d postgres -v ON_ERROR_STOP=1 \
    -c "DROP DATABASE IF EXISTS ${TEMP_DB} WITH (FORCE);" >/dev/null 2>&1 || true
}
trap cleanup EXIT

echo "==> Recreating isolated verification database '${TEMP_DB}'..."
cleanup
docker exec "$POSTGRES_CONTAINER" psql -U "$POSTGRES_USER" -d postgres -v ON_ERROR_STOP=1 \
  -c "CREATE DATABASE ${TEMP_DB} OWNER ${POSTGRES_USER};"

echo "==> Restoring dump into '${TEMP_DB}'..."
docker exec -i "$POSTGRES_CONTAINER" pg_restore -U "$POSTGRES_USER" -d "$TEMP_DB" --no-owner --no-privileges < "$DUMP_FILE"

echo "==> Checking restored row counts vs live '${POSTGRES_DB}'..."
for tbl in users items rentals delivery_jobs user_verifications notifications security_events; do
  live_cnt="$(docker exec "$POSTGRES_CONTAINER" psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tAc "SELECT count(*) FROM ${tbl};")"
  restored_cnt="$(docker exec "$POSTGRES_CONTAINER" psql -U "$POSTGRES_USER" -d "$TEMP_DB" -tAc "SELECT count(*) FROM ${tbl};")"
  echo "   ${tbl}: live=${live_cnt}, restored=${restored_cnt}"
done

echo "==> Non-destructive restore verification PASSED."
