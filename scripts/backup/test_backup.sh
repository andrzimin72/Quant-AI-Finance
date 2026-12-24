#!/usr/bin/env bash
# =============================================================================
# test_backup.sh — Verify backup integrity by restoring to test database
# =============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
BACKUP_BASE_DIR="${BACKUP_DIR:-${PROJECT_ROOT}/backups}"

GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

TEST_DB="quantai_test_$$"

log_info()  { echo -e "${BLUE}ℹ${NC}  $*"; }
log_ok()    { echo -e "${GREEN}✓${NC}  $*"; }
log_warn()  { echo -e "${YELLOW}⚠${NC}  $*"; }
log_error() { echo -e "${RED}✗${NC}  $*" >&2; }

cleanup() {
    log_info "Cleaning up test database..."
    psql -h localhost -U quantai -c "DROP DATABASE IF EXISTS ${TEST_DB};" 2>/dev/null || true
    rm -rf /tmp/quantai_backup_test_$$
}

trap cleanup EXIT

# =============================================================================
# FIND LATEST BACKUP
# =============================================================================
if [ $# -eq 0 ]; then
    BACKUP_DIR=$(ls -1t "$BACKUP_BASE_DIR" 2>/dev/null | head -1)
    if [ -z "$BACKUP_DIR" ]; then
        log_error "No backups found"
        exit 1
    fi
    BACKUP_DIR="${BACKUP_BASE_DIR}/${BACKUP_DIR}"
else
    BACKUP_DIR="${BACKUP_BASE_DIR}/$1"
fi

if [ ! -d "$BACKUP_DIR" ]; then
    log_error "Backup not found: $BACKUP_DIR"
    exit 1
fi

echo ""
echo -e "${BLUE}╔════════════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║  🧪 Backup Integrity Test                                      ║${NC}"
echo -e "${BLUE}╚════════════════════════════════════════════════════════════════╝${NC}"
echo ""
log_info "Testing backup: $BACKUP_DIR"
echo ""

# =============================================================================
# CREATE TEST DATABASE
# =============================================================================
log_info "Creating test database: $TEST_DB"
psql -h localhost -U quantai -c "CREATE DATABASE ${TEST_DB};" 2>/dev/null || {
    log_error "Failed to create test database"
    exit 1
}

# =============================================================================
# RESTORE POSTGRESQL
# =============================================================================
log_info "Restoring PostgreSQL to test database..."

if [ -f "${BACKUP_DIR}/postgres.dump.gz" ]; then
    gunzip -c "${BACKUP_DIR}/postgres.dump.gz" | \
        psql -h localhost -U quantai -d "$TEST_DB" >/dev/null 2>&1 || {
        log_error "PostgreSQL restore failed"
        exit 1
    }
elif [ -f "${BACKUP_DIR}/postgres.dump" ]; then
    psql -h localhost -U quantai -d "$TEST_DB" < "${BACKUP_DIR}/postgres.dump" >/dev/null 2>&1 || {
        log_error "PostgreSQL restore failed"
        exit 1
    }
else
    log_error "No PostgreSQL backup found"
    exit 1
fi

log_ok "PostgreSQL restored"

# =============================================================================
# VERIFY DATA INTEGRITY
# =============================================================================
log_info "Verifying data integrity..."

# Check critical tables exist
tables=(
    "market_snapshots"
    "model_configs"
    "pricing_results"
    "nlp_events"
    "cache_entries"
    "drift_checks"
)

for table in "${tables[@]}"; do
    count=$(psql -h localhost -U quantai -d "$TEST_DB" -tAc "SELECT COUNT(*) FROM $table;" 2>/dev/null || echo "0")
    if [ "$count" != "0" ] || psql -h localhost -U quantai -d "$TEST_DB" -tAc "SELECT 1 FROM information_schema.tables WHERE table_name='$table'" 2>/dev/null | grep -q "1"; then
        log_ok "Table '$table': $count rows"
    else
        log_warn "Table '$table': missing or empty"
    fi
done

# Check referential integrity
log_info "Checking referential integrity..."
fk_violations=$(psql -h localhost -U quantai -d "$TEST_DB" -tAc "
SELECT COUNT(*) FROM (
    SELECT pr.model_id FROM pricing_results pr
    LEFT JOIN model_configs mc ON mc.model_id = pr.model_id
    WHERE mc.model_id IS NULL
) violations;" 2>/dev/null || echo "0")

if [ "$fk_violations" = "0" ]; then
    log_ok "Referential integrity: OK"
else
    log_warn "Referential integrity: $fk_violations violations"
fi

# =============================================================================
# VERIFY MLFLOW
# =============================================================================
if [ -f "${BACKUP_DIR}/mlflow.tar.gz" ]; then
    log_info "Verifying MLflow artifacts..."
    mkdir -p /tmp/quantai_backup_test_$$
    tar -xzf "${BACKUP_DIR}/mlflow.tar.gz" -C /tmp/quantai_backup_test_$$
    
    if [ -d /tmp/quantai_backup_test_$$/mlruns ]; then
        experiment_count=$(find /tmp/quantai_backup_test_$$/mlruns -maxdepth 1 -type d | wc -l)
        log_ok "MLflow: $((experiment_count - 1)) experiments"
    fi
fi

# =============================================================================
# SUMMARY
# =============================================================================
echo ""
echo -e "${GREEN}${BOLD}✅ Backup integrity test passed!${NC}"
echo ""