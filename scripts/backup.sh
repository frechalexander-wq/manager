#!/usr/bin/env bash
# Daily PostgreSQL dump + .env snapshot for Proxmox Backup Server or cron.
set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-/opt/netscope/backups}"
TIMESTAMP=$(date +"%Y%m%d-%H%M%S")
mkdir -p "${BACKUP_DIR}"

echo "==> Dumping PostgreSQL database"
docker compose exec -T postgres pg_dump -U "${POSTGRES_USER:-netscope}" "${POSTGRES_DB:-netscope}"   | gzip > "${BACKUP_DIR}/netscope-db-${TIMESTAMP}.sql.gz"

echo "==> Pruning backups older than 14 days"
find "${BACKUP_DIR}" -name "netscope-db-*.sql.gz" -mtime +14 -delete
echo "Backup complete: ${BACKUP_DIR}/netscope-db-${TIMESTAMP}.sql.gz"
