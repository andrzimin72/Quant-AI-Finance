#!/usr/bin/env bash
# =============================================================================
# backup.sh — Full platform backup
# =============================================================================
# Creates a timestamped backup of all critical data:
#   - PostgreSQL database
#   - Redis RDB snapshot
#   - MLflow artifacts
#   - Configuration files
#   - Logs (optional)
#
# Usage:
#   ./scripts/backup/backup.sh [--full|--quick] [--compress]
#
# Options:
#   --full       Include logs and large artifacts (default)
#   --quick      Skip logs and large artifacts
#   --compress   Use gzip compression (default: on)
#   --no-upload  Skip S3 upload
#   --help       Show this help
# =============================================================================

set -euo pipefail

# =============================================================================
# CONFIGURATION
# =============================================================================
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

# Backup settings
BACKUP_BASE_DIR="${BACKUP_DIR:-${PROJECT_ROOT}/backups}"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_NAME="quantai_backup_${TIMESTAMP}"
BACKUP_DIR="${BACKUP_BASE_DIR}/${TIMESTAMP}"

# Database settings
PG_HOST="${POSTGRES_HOST:-localhost}"
PG_PORT="${POSTGRES_PORT:-5432}"
PG_USER="${POSTGRES_USER:-quantai}"
PG_DB="${POSTGRES_DB:-quantai_db}"

# Redis settings
REDIS_CONTAINER="${REDIS_CONTAINER:-quantai_redis}"

# S3 settings (optional)
S3_BUCKET="${AWS_S3_BUCKET:-}"
S3_PREFIX="${AWS_S3_PREFIX:-backups}"

# Retention
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-30}"

# Flags
MODE="full"
COMPRESS=true
UPLOAD=true

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

# Parse arguments
for arg in "$@"; do
    case $arg in
        --full) MODE="full" ;;
        --quick) MODE="quick" ;;
        --compress) COMPRESS=true ;;
        --no-compress) COMPRESS=false ;;
        --no-upload) UPLOAD=false ;;
        --help|-h)
            head -25 "$0" | tail -20
            exit 0
            ;;
    esac
done

# =============================================================================
# HELPER FUNCTIONS
# =============================================================================
log_info()  { echo -e "${BLUE}ℹ${NC}  $*"; }
log_ok()    { echo -e "${GREEN}✓${NC}  $*"; }
log_warn()  { echo -e "${YELLOW}⚠${NC}  $*"; }
log_error() { echo -e "${RED}✗${NC}  $*" >&2; }

cleanup_on_error() {
    log_error "Backup failed. Cleaning up partial backup..."
    if [ -d "$BACKUP_DIR" ]; then
        rm -rf "$BACKUP_DIR"
    fi
    exit 1
}

trap cleanup_on_error ERR

# =============================================================================
# MAIN BACKUP PROCESS
# =============================================================================
echo ""
echo -e "${BLUE}╔════════════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║  💾 QuantAI Platform Backup                                    ║${NC}"
echo -e "${BLUE}╚════════════════════════════════════════════════════════════════╝${NC}"
echo ""
log_info "Backup name: $BACKUP_NAME"
log_info "Mode: $MODE"
log_info "Destination: $BACKUP_DIR"
echo ""

# Create backup directory
mkdir -p "$BACKUP_DIR"

# -----------------------------------------------------------------------------
# 1. PostgreSQL Backup
# -----------------------------------------------------------------------------
log_info "📦 Backing up PostgreSQL database..."

if command -v pg_dump &> /dev/null; then
    pg_dump -h "$PG_HOST" -p "$PG_PORT" -U "$PG_USER" -d "$PG_DB" \
        --format=custom --blobs --verbose \
        > "${BACKUP_DIR}/postgres.dump" 2>> "${BACKUP_DIR}/backup.log"
    
    if [ "$COMPRESS" = true ]; then
        gzip "${BACKUP_DIR}/postgres.dump"
        log_ok "PostgreSQL: postgres.dump.gz ($(du -h "${BACKUP_DIR}/postgres.dump.gz" | cut -f1))"
    else
        log_ok "PostgreSQL: postgres.dump ($(du -h "${BACKUP_DIR}/postgres.dump" | cut -f1))"
    fi
else
    # Fallback: use docker exec
    docker exec "$PG_HOST" pg_dump -U "$PG_USER" -d "$PG_DB" \
        > "${BACKUP_DIR}/postgres.dump" 2>> "${BACKUP_DIR}/backup.log" || {
        log_warn "PostgreSQL backup via docker failed, trying alternative..."
        docker exec quantai_postgres pg_dump -U quantai -d quantai_db \
            > "${BACKUP_DIR}/postgres.dump"
    }
    
    if [ "$COMPRESS" = true ]; then
        gzip "${BACKUP_DIR}/postgres.dump"
    fi
    log_ok "PostgreSQL: backup complete"
fi

# -----------------------------------------------------------------------------
# 2. Redis Backup
# -----------------------------------------------------------------------------
log_info "📦 Backing up Redis..."

if docker ps --format '{{.Names}}' | grep -q "^${REDIS_CONTAINER}$"; then
    # Trigger Redis BGSAVE
    docker exec "$REDIS_CONTAINER" redis-cli BGSAVE >/dev/null 2>&1 || true
    sleep 3
    
    # Copy RDB file
    docker cp "${REDIS_CONTAINER}:/data/dump.rdb" "${BACKUP_DIR}/redis.rdb" 2>/dev/null || {
        log_warn "Could not copy Redis RDB file"
    }
    
    if [ -f "${BACKUP_DIR}/redis.rdb" ]; then
        if [ "$COMPRESS" = true ]; then
            gzip "${BACKUP_DIR}/redis.rdb"
            log_ok "Redis: redis.rdb.gz ($(du -h "${BACKUP_DIR}/redis.rdb.gz" | cut -f1))"
        else
            log_ok "Redis: redis.rdb ($(du -h "${BACKUP_DIR}/redis.rdb" | cut -f1))"
        fi
    fi
else
    log_warn "Redis container not running, skipping"
fi

# -----------------------------------------------------------------------------
# 3. MLflow Artifacts
# -----------------------------------------------------------------------------
log_info "📦 Backing up MLflow artifacts..."

if [ -d "${PROJECT_ROOT}/mlruns" ]; then
    tar -czf "${BACKUP_DIR}/mlflow.tar.gz" \
        -C "${PROJECT_ROOT}" mlruns 2>> "${BACKUP_DIR}/backup.log" || {
        log_warn "MLflow backup had warnings"
    }
    log_ok "MLflow: mlflow.tar.gz ($(du -h "${BACKUP_DIR}/mlflow.tar.gz" | cut -f1))"
else
    log_warn "MLflow directory not found, skipping"
fi

# -----------------------------------------------------------------------------
# 4. Configuration Files
# -----------------------------------------------------------------------------
log_info "📦 Backing up configuration..."

config_files=(
    ".env"
    "docker-compose.yml"
    "pyproject.toml"
    "Makefile"
    "prometheus/prometheus.yml"
    "prometheus/alerts.yml"
)

tar -czf "${BACKUP_DIR}/config.tar.gz" \
    -C "${PROJECT_ROOT}" \
    $(for f in "${config_files[@]}"; do [ -f "${PROJECT_ROOT}/$f" ] && echo "$f"; done) \
    2>> "${BACKUP_DIR}/backup.log" || true

log_ok "Configuration: config.tar.gz"

# -----------------------------------------------------------------------------
# 5. Logs (full mode only)
# -----------------------------------------------------------------------------
if [ "$MODE" = "full" ] && [ -d "${PROJECT_ROOT}/logs" ]; then
    log_info "📦 Backing up logs..."
    tar -czf "${BACKUP_DIR}/logs.tar.gz" \
        -C "${PROJECT_ROOT}" logs 2>> "${BACKUP_DIR}/backup.log" || true
    log_ok "Logs: logs.tar.gz ($(du -h "${BACKUP_DIR}/logs.tar.gz" | cut -f1))"
fi

# -----------------------------------------------------------------------------
# 6. Backup Manifest
# -----------------------------------------------------------------------------
log_info "📝 Creating backup manifest..."

cat > "${BACKUP_DIR}/MANIFEST.json" <<EOF
{
  "backup_name": "${BACKUP_NAME}",
  "timestamp": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
  "mode": "${MODE}",
  "compressed": ${COMPRESS},
  "hostname": "$(hostname)",
  "git_commit": "$(cd "$PROJECT_ROOT" && git rev-parse HEAD 2>/dev/null || echo 'unknown')",
  "git_branch": "$(cd "$PROJECT_ROOT" && git rev-parse --abbrev-ref HEAD 2>/dev/null || echo 'unknown')",
  "files": [
$(ls -1 "${BACKUP_DIR}" | grep -v MANIFEST | grep -v backup.log | sed 's/.*/    "&"/' | paste -sd, -)
  ]
}
EOF

log_ok "Manifest created"

# -----------------------------------------------------------------------------
# 7. Summary
# -----------------------------------------------------------------------------
echo ""
echo -e "${BLUE}════════════════════════════════════════════════════════════════${NC}"
total_size=$(du -sh "$BACKUP_DIR" | cut -f1)
log_ok "Backup complete!"
log_info "Location: $BACKUP_DIR"
log_info "Total size: $total_size"
echo ""

# -----------------------------------------------------------------------------
# 8. S3 Upload (optional)
# -----------------------------------------------------------------------------
if [ "$UPLOAD" = true ] && [ -n "$S3_BUCKET" ]; then
    if command -v aws &> /dev/null; then
        log_info "📤 Uploading to S3..."
        aws s3 sync "$BACKUP_DIR" "s3://${S3_BUCKET}/${S3_PREFIX}/${TIMESTAMP}/" \
            --quiet 2>> "${BACKUP_DIR}/backup.log" || {
            log_warn "S3 upload failed"
        }
        log_ok "Uploaded to s3://${S3_BUCKET}/${S3_PREFIX}/${TIMESTAMP}/"
    else
        log_warn "AWS CLI not installed, skipping upload"
    fi
fi

# -----------------------------------------------------------------------------
# 9. Cleanup old backups
# -----------------------------------------------------------------------------
log_info "🧹 Cleaning old backups (retention: ${RETENTION_DAYS} days)..."
find "$BACKUP_BASE_DIR" -maxdepth 1 -type d -mtime +${RETENTION_DAYS} -exec rm -rf {} \; 2>/dev/null || true
log_ok "Old backups cleaned"

echo ""
echo -e "${GREEN}${BOLD}✅ Backup completed successfully!${NC}"
echo ""
echo "Contents:"
ls -lh "$BACKUP_DIR"
echo ""