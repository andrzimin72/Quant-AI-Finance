#!/usr/bin/env bash
# =============================================================================
# restore.sh — Restore platform from backup
# =============================================================================
# Usage:
#   ./scripts/backup/restore.sh <backup-timestamp>
#   ./scripts/backup/restore.sh latest
#   ./scripts/backup/restore.sh 20261221_100000
# =============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
BACKUP_BASE_DIR="${BACKUP_DIR:-${PROJECT_ROOT}/backups}"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log_info()  { echo -e "${BLUE}ℹ${NC}  $*"; }
log_ok()    { echo -e "${GREEN}✓${NC}  $*"; }
log_warn()  { echo -e "${YELLOW}⚠${NC}  $*"; }
log_error() { echo -e "${RED}✗${NC}  $*" >&2; }

# =============================================================================
# ARGUMENT PARSING
# =============================================================================
if [ $# -eq 0 ]; then
    echo "Usage: $0 <backup-timestamp|latest>"
    echo ""
    echo "Available backups:"
    ls -1 "$BACKUP_BASE_DIR" 2>/dev/null | tail -10 || echo "  (none)"
    exit 1
fi

BACKUP_ID="$1"

if [ "$BACKUP_ID" = "latest" ]; then
    BACKUP_DIR=$(ls -1t "$BACKUP_BASE_DIR" | head -1)
    if [ -z "$BACKUP_DIR" ]; then
        log_error "No backups found"
        exit 1
    fi
    BACKUP_DIR="${BACKUP_BASE_DIR}/${BACKUP_DIR}"
    log_info "Using latest backup: $BACKUP_DIR"
else
    BACKUP_DIR="${BACKUP_BASE_DIR}/${BACKUP_ID}"
    if [ ! -d "$BACKUP_DIR" ]; then
        log_error "Backup not found: $BACKUP_DIR"
        exit 1
    fi
fi

# =============================================================================
# CONFIRMATION
# =============================================================================
echo ""
echo -e "${YELLOW}⚠️  WARNING: This will overwrite current data!${NC}"
echo ""
echo "Backup to restore:"
echo "  Location: $BACKUP_DIR"
echo "  Created: $(stat -f '%Sm' "$BACKUP_DIR" 2>/dev/null || stat -c '%y' "$BACKUP_DIR" 2>/dev/null)"
echo ""

if [ -f "${BACKUP_DIR}/MANIFEST.json" ]; then
    echo "Manifest:"
    cat "${BACKUP_DIR}/MANIFEST.json"
    echo ""
fi

read -p "Continue? [y/N] " -n 1 -r
echo ""
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    log_info "Restore cancelled"
    exit 0
fi

# =============================================================================
# STOP SERVICES
# =============================================================================
log_info "🛑 Stopping application services..."
pkill -f "uvicorn api.main" 2>/dev/null || true
pkill -f "celery -A" 2>/dev/null || true
pkill -f "streamlit run" 2>/dev/null || true
sleep 2
log_ok "Services stopped"

# =============================================================================
# RESTORE POSTGRESQL
# =============================================================================
log_info "📦 Restoring PostgreSQL..."

if [ -f "${BACKUP_DIR}/postgres.dump.gz" ]; then
    gunzip -c "${BACKUP_DIR}/postgres.dump.gz" | \
        psql -h localhost -U quantai -d quantai_db 2>> "${BACKUP_DIR}/restore.log" || {
        log_warn "PostgreSQL restore had warnings"
    }
    log_ok "PostgreSQL restored"
elif [ -f "${BACKUP_DIR}/postgres.dump" ]; then
    psql -h localhost -U quantai -d quantai_db < "${BACKUP_DIR}/postgres.dump" || {
        log_warn "PostgreSQL restore had warnings"
    }
    log_ok "PostgreSQL restored"
else
    log_warn "No PostgreSQL backup found, skipping"
fi

# =============================================================================
# RESTORE REDIS
# =============================================================================
log_info "📦 Restoring Redis..."

if [ -f "${BACKUP_DIR}/redis.rdb.gz" ]; then
    gunzip -c "${BACKUP_DIR}/redis.rdb.gz" > /tmp/redis_restore.rdb
    docker cp /tmp/redis_restore.rdb quantai_redis:/data/dump.rdb
    docker exec quantai_redis redis-cli CONFIG SET appendonly no
    docker restart quantai_redis
    rm /tmp/redis_restore.rdb
    log_ok "Redis restored"
elif [ -f "${BACKUP_DIR}/redis.rdb" ]; then
    docker cp "${BACKUP_DIR}/redis.rdb" quantai_redis:/data/dump.rdb
    docker restart quantai_redis
    log_ok "Redis restored"
else
    log_warn "No Redis backup found, skipping"
fi

# =============================================================================
# RESTORE MLFLOW
# =============================================================================
log_info "📦 Restoring MLflow..."

if [ -f "${BACKUP_DIR}/mlflow.tar.gz" ]; then
    rm -rf "${PROJECT_ROOT}/mlruns"
    tar -xzf "${BACKUP_DIR}/mlflow.tar.gz" -C "${PROJECT_ROOT}"
    log_ok "MLflow restored"
else
    log_warn "No MLflow backup found, skipping"
fi

# =============================================================================
# RESTORE CONFIGURATION
# =============================================================================
log_info "📦 Restoring configuration..."

if [ -f "${BACKUP_DIR}/config.tar.gz" ]; then
    # Backup current config first
    mkdir -p "${BACKUP_DIR}/config_backup"
    for f in .env docker-compose.yml pyproject.toml; do
        [ -f "${PROJECT_ROOT}/$f" ] && cp "${PROJECT_ROOT}/$f" "${BACKUP_DIR}/config_backup/"
    done
    
    tar -xzf "${BACKUP_DIR}/config.tar.gz" -C "${PROJECT_ROOT}"
    log_ok "Configuration restored (old config saved to ${BACKUP_DIR}/config_backup/)"
else
    log_warn "No configuration backup found, skipping"
fi

# =============================================================================
# START SERVICES
# =============================================================================
log_info "🚀 Starting services..."
cd "$PROJECT_ROOT"
make all >/dev/null 2>&1 &
sleep 10
log_ok "Services started"

# =============================================================================
# VERIFY
# =============================================================================
log_info "🔍 Verifying restore..."
sleep 5

if "${SCRIPT_DIR}/../health/health_check.sh" --verbose; then
    echo ""
    echo -e "${GREEN}${BOLD}✅ Restore completed successfully!${NC}"
else
    echo ""
    echo -e "${YELLOW}${BOLD}⚠️  Restore completed with warnings — check health${NC}"
fi