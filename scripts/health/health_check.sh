#!/usr/bin/env bash
# =============================================================================
# health_check.sh — QuantAI Platform Health Check
# =============================================================================
# Comprehensive health check for all platform components.
# Returns exit code 0 if all healthy, 1 if any failures.
#
# Usage:
#   ./scripts/health/health_check.sh [--verbose] [--json]
#
# Exit codes:
#   0 - All systems operational
#   1 - One or more services failed
#   2 - Script error
# =============================================================================

set -euo pipefail

# =============================================================================
# CONFIGURATION
# =============================================================================
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
LOG_FILE="${PROJECT_ROOT}/logs/health_check_$(date +%Y%m%d_%H%M%S).log"

# Service URLs
API_URL="${API_URL:-http://localhost:8000}"
STREAMLIT_URL="${STREAMLIT_URL:-http://localhost:8501}"
PROMETHEUS_URL="${PROMETHEUS_URL:-http://localhost:9090}"
GRAFANA_URL="${GRAFANA_URL:-http://localhost:3000}"
MLFLOW_URL="${MLFLOW_URL:-http://localhost:5000}"
FLOWER_URL="${FLOWER_URL:-http://localhost:5555}"

# Docker container names
REDIS_CONTAINER="${REDIS_CONTAINER:-quantai_redis}"
POSTGRES_CONTAINER="${POSTGRES_CONTAINER:-quantai_postgres}"
KAFKA_CONTAINER="${KAFKA_CONTAINER:-quantai_kafka}"

# Thresholds
MAX_API_LATENCY_MS=5000
MAX_CACHE_HIT_RATE=30  # Alert if below this
MAX_DB_CONNECTIONS_PCT=80

# =============================================================================
# COLORS & OUTPUT
# =============================================================================
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m'

VERBOSE=false
JSON_OUTPUT=false
FAILURES=0
RESULTS=()

# Parse arguments
for arg in "$@"; do
    case $arg in
        --verbose|-v) VERBOSE=true ;;
        --json|-j) JSON_OUTPUT=true ;;
        --help|-h)
            echo "Usage: $0 [--verbose] [--json]"
            echo "  --verbose, -v   Show detailed output"
            echo "  --json, -j      Output as JSON"
            echo "  --help, -h      Show this help"
            exit 0
            ;;
    esac
done

# =============================================================================
# HELPER FUNCTIONS
# =============================================================================
log() {
    local level=$1
    shift
    local msg="$*"
    local timestamp=$(date '+%Y-%m-%d %H:%M:%S')
    echo "[$timestamp] [$level] $msg" >> "$LOG_FILE"
    
    if [ "$VERBOSE" = true ]; then
        case $level in
            INFO)    echo -e "${BLUE}ℹ${NC}  $msg" ;;
            SUCCESS) echo -e "${GREEN}✓${NC}  $msg" ;;
            WARNING) echo -e "${YELLOW}⚠${NC}  $msg" ;;
            ERROR)   echo -e "${RED}✗${NC}  $msg" ;;
        esac
    fi
}

check_service() {
    local name=$1
    local url=$2
    local expected_code=${3:-200}
    local timeout=${4:-5}
    
    local start_time=$(date +%s%N)
    local response_code
    response_code=$(curl -s -o /dev/null -w "%{http_code}" --max-time "$timeout" "$url" 2>/dev/null || echo "000")
    local end_time=$(date +%s%N)
    local latency_ms=$(( (end_time - start_time) / 1000000 ))
    
    if [ "$response_code" = "$expected_code" ]; then
        log SUCCESS "$name: OK (HTTP $response_code, ${latency_ms}ms)"
        RESULTS+=("{\"name\":\"$name\",\"status\":\"ok\",\"code\":$response_code,\"latency_ms\":$latency_ms}")
        return 0
    else
        log ERROR "$name: FAILED (HTTP $response_code, expected $expected_code, ${latency_ms}ms)"
        RESULTS+=("{\"name\":\"$name\",\"status\":\"failed\",\"code\":$response_code,\"latency_ms\":$latency_ms}")
        ((FAILURES++))
        return 1
    fi
}

check_docker_container() {
    local name=$1
    local container=$2
    
    if docker ps --format '{{.Names}}' 2>/dev/null | grep -q "^${container}$"; then
        local status
        status=$(docker inspect --format='{{.State.Health.Status}}' "$container" 2>/dev/null || echo "unknown")
        if [ "$status" = "healthy" ] || [ "$status" = "" ]; then
            log SUCCESS "$name: Running"
            RESULTS+=("{\"name\":\"$name\",\"status\":\"ok\"}")
            return 0
        else
            log WARNING "$name: Running but unhealthy ($status)"
            RESULTS+=("{\"name\":\"$name\",\"status\":\"warning\",\"health\":\"$status\"}")
            return 0
        fi
    else
        log ERROR "$name: Not running"
        RESULTS+=("{\"name\":\"$name\",\"status\":\"failed\"}")
        ((FAILURES++))
        return 1
    fi
}

check_command() {
    local name=$1
    shift
    local cmd=("$@")
    
    if "${cmd[@]}" >/dev/null 2>&1; then
        log SUCCESS "$name: OK"
        RESULTS+=("{\"name\":\"$name\",\"status\":\"ok\"}")
        return 0
    else
        log ERROR "$name: FAILED"
        RESULTS+=("{\"name\":\"$name\",\"status\":\"failed\"}")
        ((FAILURES++))
        return 1
    fi
}

# =============================================================================
# MAIN HEALTH CHECKS
# =============================================================================
mkdir -p "$(dirname "$LOG_FILE")"

echo ""
echo -e "${BOLD}${CYAN}╔════════════════════════════════════════════════════════════════╗${NC}"
echo -e "${BOLD}${CYAN}║                                                                ║${NC}"
echo -e "${BOLD}${CYAN}║   ${BOLD}🏥 QuantAI Platform Health Check${CYAN}                                 ║${NC}"
echo -e "${BOLD}${CYAN}║   ${BLUE}$(date '+%Y-%m-%d %H:%M:%S %Z')${CYAN}                                          ║${NC}"
echo -e "${BOLD}${CYAN}║                                                                ║${NC}"
echo -e "${BOLD}${CYAN}╚════════════════════════════════════════════════════════════════╝${NC}"
echo ""

# --- API Layer ---
echo -e "${BOLD}📡 API Layer:${NC}"
check_service "FastAPI Health" "${API_URL}/" "200" || true
check_service "API Metrics" "${API_URL}/metrics" "200" || true
check_service "API Docs" "${API_URL}/docs" "200" || true
check_service "Streamlit" "${STREAMLIT_URL}/" "200" || true
echo ""

# --- Infrastructure ---
echo -e "${BOLD}🏗️  Infrastructure:${NC}"
check_docker_container "Redis" "$REDIS_CONTAINER" || true
check_docker_container "PostgreSQL" "$POSTGRES_CONTAINER" || true
check_docker_container "Kafka" "$KAFKA_CONTAINER" || true

# Direct connectivity checks
if docker exec "$REDIS_CONTAINER" redis-cli ping 2>/dev/null | grep -q "PONG"; then
    log SUCCESS "Redis connectivity: OK"
    RESULTS+=("{\"name\":\"Redis connectivity\",\"status\":\"ok\"}")
else
    log ERROR "Redis connectivity: FAILED"
    RESULTS+=("{\"name\":\"Redis connectivity\",\"status\":\"failed\"}")
    ((FAILURES++))
fi

if docker exec "$POSTGRES_CONTAINER" psql -U quantai -d quantai_db -c "SELECT 1" 2>/dev/null | grep -q "1"; then
    log SUCCESS "PostgreSQL connectivity: OK"
    RESULTS+=("{\"name\":\"PostgreSQL connectivity\",\"status\":\"ok\"}")
else
    log ERROR "PostgreSQL connectivity: FAILED"
    RESULTS+=("{\"name\":\"PostgreSQL connectivity\",\"status\":\"failed\"}")
    ((FAILURES++))
fi
echo ""

# --- Observability ---
echo -e "${BOLD}📊 Observability:${NC}"
check_service "Prometheus" "${PROMETHEUS_URL}/-/healthy" "200" || true
check_service "Grafana" "${GRAFANA_URL}/api/health" "200" || true
check_service "MLflow" "${MLFLOW_URL}/health" "200" || true
check_service "Flower" "${FLOWER_URL}/" "200" || true
echo ""

# --- Celery Workers ---
echo -e "${BOLD}⚡ Celery Workers:${NC}"
if command -v celery &> /dev/null; then
    if celery -A src.tasks.celery_app inspect ping 2>/dev/null | grep -q "pong"; then
        worker_count=$(celery -A src.tasks.celery_app inspect ping 2>/dev/null | grep -c "pong" || echo "0")
        log SUCCESS "Celery workers: $worker_count active"
        RESULTS+=("{\"name\":\"Celery workers\",\"status\":\"ok\",\"count\":$worker_count}")
    else
        log ERROR "Celery workers: None responding"
        RESULTS+=("{\"name\":\"Celery workers\",\"status\":\"failed\"}")
        ((FAILURES++))
    fi
else
    log WARNING "Celery CLI not available"
    RESULTS+=("{\"name\":\"Celery workers\",\"status\":\"unknown\"}")
fi
echo ""

# --- Cache Statistics ---
echo -e "${BOLD}🎯 Cache Statistics:${NC}"
cache_stats=$(curl -s "${API_URL}/api/v1/cache/stats" 2>/dev/null || echo "{}")
if [ "$cache_stats" != "{}" ] && [ -n "$cache_stats" ]; then
    hit_rate=$(echo "$cache_stats" | grep -o '"hit_rate":[0-9.]*' | cut -d: -f2 || echo "0")
    total_hits=$(echo "$cache_stats" | grep -o '"total_hits":[0-9]*' | cut -d: -f2 || echo "0")
    total_misses=$(echo "$cache_stats" | grep -o '"total_misses":[0-9]*' | cut -d: -f2 || echo "0")
    
    log INFO "Hit rate: ${hit_rate}%"
    log INFO "Total hits: $total_hits, misses: $total_misses"
    
    if (( $(echo "$hit_rate < $MAX_CACHE_HIT_RATE" | bc -l 2>/dev/null || echo 0) )); then
        log WARNING "Cache hit rate below threshold (${MAX_CACHE_HIT_RATE}%)"
    fi
    RESULTS+=("{\"name\":\"Cache\",\"status\":\"ok\",\"hit_rate\":$hit_rate,\"hits\":$total_hits,\"misses\":$total_misses}")
else
    log WARNING "Cache stats unavailable"
    RESULTS+=("{\"name\":\"Cache\",\"status\":\"unknown\"}")
fi
echo ""

# --- Database Statistics ---
echo -e "${BOLD}🗄️  Database Statistics:${NC}"
if docker exec "$POSTGRES_CONTAINER" psql -U quantai -d quantai_db -c "SELECT 1" 2>/dev/null | grep -q "1"; then
    # Active connections
    conn_count=$(docker exec "$POSTGRES_CONTAINER" psql -U quantai -d quantai_db -tAc "SELECT count(*) FROM pg_stat_activity WHERE state = 'active'" 2>/dev/null || echo "0")
    max_connections=$(docker exec "$POSTGRES_CONTAINER" psql -U quantai -d quantai_db -tAc "SHOW max_connections" 2>/dev/null || echo "100")
    conn_pct=$((conn_count * 100 / max_connections))
    
    log INFO "Active connections: $conn_count / $max_connections ($conn_pct%)"
    
    if [ "$conn_pct" -gt "$MAX_DB_CONNECTIONS_PCT" ]; then
        log WARNING "Connection usage above threshold (${MAX_DB_CONNECTIONS_PCT}%)"
    fi
    
    # Table count
    table_count=$(docker exec "$POSTGRES_CONTAINER" psql -U quantai -d quantai_db -tAc "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public'" 2>/dev/null || echo "0")
    log INFO "Tables: $table_count"
    
    RESULTS+=("{\"name\":\"Database\",\"status\":\"ok\",\"connections\":$conn_count,\"max_connections\":$max_connections,\"tables\":$table_count}")
else
    log ERROR "Database not accessible"
    RESULTS+=("{\"name\":\"Database\",\"status\":\"failed\"}")
fi
echo ""

# --- Disk Space ---
echo -e "${BOLD}💾 Disk Space:${NC}"
disk_usage=$(df -h "${PROJECT_ROOT}" | tail -1 | awk '{print $5}' | sed 's/%//')
disk_avail=$(df -h "${PROJECT_ROOT}" | tail -1 | awk '{print $4}')
log INFO "Disk usage: ${disk_usage}% (${disk_avail} available)"

if [ "$disk_usage" -gt 90 ]; then
    log ERROR "Disk usage critical (>90%)"
    RESULTS+=("{\"name\":\"Disk\",\"status\":\"critical\",\"usage\":$disk_usage}")
    ((FAILURES++))
elif [ "$disk_usage" -gt 80 ]; then
    log WARNING "Disk usage high (>80%)"
    RESULTS+=("{\"name\":\"Disk\",\"status\":\"warning\",\"usage\":$disk_usage}")
else
    RESULTS+=("{\"name\":\"Disk\",\"status\":\"ok\",\"usage\":$disk_usage}")
fi
echo ""

# =============================================================================
# SUMMARY
# =============================================================================
echo -e "${BOLD}════════════════════════════════════════════════════════════════${NC}"

if [ $FAILURES -eq 0 ]; then
    echo -e "${GREEN}${BOLD}✅ All systems operational${NC}"
    SUMMARY_STATUS="healthy"
    EXIT_CODE=0
else
    echo -e "${RED}${BOLD}❌ $FAILURES service(s) failed${NC}"
    SUMMARY_STATUS="unhealthy"
    EXIT_CODE=1
fi

echo -e "${DIM}Log file: $LOG_FILE${NC}"
echo ""

# =============================================================================
# JSON OUTPUT
# =============================================================================
if [ "$JSON_OUTPUT" = true ]; then
    json_results=$(printf '%s,' "${RESULTS[@]}")
    json_results="[${json_results%,}]"
    
    cat <<EOF
{
  "timestamp": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
  "status": "$SUMMARY_STATUS",
  "failures": $FAILURES,
  "results": $json_results
}
EOF
fi

exit $EXIT_CODE