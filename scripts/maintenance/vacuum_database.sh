#!/usr/bin/env bash
# =============================================================================
# vacuum_database.sh — PostgreSQL maintenance (VACUUM ANALYZE)
# =============================================================================

set -euo pipefail

PG_HOST="${POSTGRES_HOST:-localhost}"
PG_USER="${POSTGRES_USER:-quantai}"
PG_DB="${POSTGRES_DB:-quantai_db}"

GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}🗄️  PostgreSQL Maintenance${NC}"
echo "================================"
echo ""

# Get table sizes before
echo "Table sizes before VACUUM:"
psql -h "$PG_HOST" -U "$PG_USER" -d "$PG_DB" -c "
SELECT
    schemaname || '.' || tablename AS table_name,
    pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) AS total_size,
    n_dead_tup AS dead_tuples,
    n_live_tup AS live_tuples,
    CASE WHEN n_live_tup > 0 
         THEN round(100.0 * n_dead_tup / (n_live_tup + n_dead_tup), 2)
         ELSE 0 END AS dead_pct
FROM pg_stat_user_tables
ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC
LIMIT 10;"

echo ""
echo "Running VACUUM ANALYZE..."

# Run VACUUM ANALYZE on all tables
psql -h "$PG_HOST" -U "$PG_USER" -d "$PG_DB" -c "VACUUM (ANALYZE, VERBOSE);" 2>&1 | tail -20

echo ""
echo "Table sizes after VACUUM:"
psql -h "$PG_HOST" -U "$PG_USER" -d "$PG_DB" -c "
SELECT
    schemaname || '.' || tablename AS table_name,
    pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) AS total_size,
    n_dead_tup AS dead_tuples,
    last_vacuum,
    last_analyze
FROM pg_stat_user_tables
ORDER BY pg_total_relation_size(schemaname||'.'||tablename) DESC
LIMIT 10;"

echo ""
echo -e "${GREEN}✅ Maintenance complete${NC}"