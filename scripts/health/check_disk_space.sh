#!/usr/bin/env bash
# =============================================================================
# check_disk_space.sh — Monitor disk space and alert if thresholds exceeded
# =============================================================================

set -euo pipefail

WARNING_THRESHOLD=${WARNING_THRESHOLD:-80}
CRITICAL_THRESHOLD=${CRITICAL_THRESHOLD:-90}
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

RED='\033[0;31m'
YELLOW='\033[1;33m'
GREEN='\033[0;32m'
NC='\033[0m'

echo "💾 Disk Space Check"
echo "==================="
echo ""

# Check main project directory
usage=$(df -h "$PROJECT_ROOT" | tail -1 | awk '{print $5}' | sed 's/%//')
avail=$(df -h "$PROJECT_ROOT" | tail -1 | awk '{print $4}')
mount=$(df -h "$PROJECT_ROOT" | tail -1 | awk '{print $6}')

echo "Mount: $mount"
echo "Usage: ${usage}%"
echo "Available: $avail"
echo ""

# Check Docker volumes
echo "Docker Volumes:"
docker system df 2>/dev/null || echo "Docker not available"
echo ""

# Check specific directories
echo "Directory Sizes:"
du -sh "$PROJECT_ROOT"/{logs,backups,mlruns,data,demo_outputs} 2>/dev/null | sort -hr || true
echo ""

# Alert logic
if [ "$usage" -gt "$CRITICAL_THRESHOLD" ]; then
    echo -e "${RED}🚨 CRITICAL: Disk usage at ${usage}% (threshold: ${CRITICAL_THRESHOLD}%)${NC}"
    echo ""
    echo "Suggested actions:"
    echo "  1. Clean old backups: ./scripts/backup/cleanup_old_backups.sh"
    echo "  2. Clean old logs: ./scripts/maintenance/rotate_logs.sh"
    echo "  3. Vacuum database: ./scripts/maintenance/vacuum_database.sh"
    echo "  4. Clean Docker: docker system prune -a"
    exit 2
elif [ "$usage" -gt "$WARNING_THRESHOLD" ]; then
    echo -e "${YELLOW}⚠️  WARNING: Disk usage at ${usage}% (threshold: ${WARNING_THRESHOLD}%)${NC}"
    exit 1
else
    echo -e "${GREEN}✅ Disk usage OK (${usage}%)${NC}"
    exit 0
fi