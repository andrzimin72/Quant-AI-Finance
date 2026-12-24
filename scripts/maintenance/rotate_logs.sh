#!/usr/bin/env bash
# =============================================================================
# rotate_logs.sh — Log rotation and cleanup
# =============================================================================

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
LOG_DIR="${PROJECT_ROOT}/logs"
RETENTION_DAYS="${LOG_RETENTION_DAYS:-30}"
MAX_SIZE_MB="${LOG_MAX_SIZE_MB:-100}"

GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${BLUE}📜 Log Rotation${NC}"
echo "=================="
echo ""

if [ ! -d "$LOG_DIR" ]; then
    echo "Log directory not found: $LOG_DIR"
    exit 0
fi

# Show current log sizes
echo "Current log sizes:"
du -sh "$LOG_DIR"/* 2>/dev/null | sort -hr | head -10
echo ""

total_size=$(du -sm "$LOG_DIR" | cut -f1)
echo "Total log size: ${total_size}MB"
echo ""

# Compress old uncompressed logs
echo "Compressing old logs..."
find "$LOG_DIR" -type f -name "*.log" -mtime +1 -exec gzip -q {} \; 2>/dev/null || true
echo -e "${GREEN}✓${NC} Old logs compressed"

# Remove old logs
echo "Removing logs older than ${RETENTION_DAYS} days..."
old_count=$(find "$LOG_DIR" -type f -mtime +${RETENTION_DAYS} | wc -l)
find "$LOG_DIR" -type f -mtime +${RETENTION_DAYS} -delete 2>/dev/null || true
echo -e "${GREEN}✓${NC} Removed $old_count old log files"

# Truncate large current logs
echo "Truncating large current logs (>${MAX_SIZE_MB}MB)..."
find "$LOG_DIR" -type f -name "*.log" -size +${MAX_SIZE_MB}M | while read -r logfile; do
    size=$(du -m "$logfile" | cut -f1)
    # Keep last 1000 lines
    tail -n 1000 "$logfile" > "${logfile}.tmp" && mv "${logfile}.tmp" "$logfile"
    echo -e "${YELLOW}⚠${NC}  Truncated: $logfile (${size}MB → $(du -m "$logfile" | cut -f1)MB)"
done

echo ""
echo "Final log sizes:"
du -sh "$LOG_DIR"/* 2>/dev/null | sort -hr | head -10
echo ""

new_total=$(du -sm "$LOG_DIR" | cut -f1)
echo -e "${GREEN}✅ Log rotation complete${NC}"
echo "   Before: ${total_size}MB"
echo "   After:  ${new_total}MB"
echo "   Saved:  $((total_size - new_total))MB"