#!/usr/bin/env bash
# =============================================================================
# check_service_ports.sh — Verify all required ports are available
# =============================================================================

set -euo pipefail

declare -A PORTS=(
    ["FastAPI"]=8000
    ["Streamlit"]=8501
    ["PostgreSQL"]=5432
    ["Redis"]=6379
    ["Kafka"]=9092
    ["Prometheus"]=9090
    ["Grafana"]=3000
    ["MLflow"]=5000
    ["Flower"]=5555
)

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo "🔌 Port Availability Check"
echo "=========================="
echo ""

conflicts=0

for service in "${!PORTS[@]}"; do
    port=${PORTS[$service]}
    
    if lsof -i ":$port" -sTCP:LISTEN >/dev/null 2>&1; then
        proc=$(lsof -i ":$port" -sTCP:LISTEN -n -P 2>/dev/null | tail -1 | awk '{print $1}')
        echo -e "${GREEN}✓${NC} $service (:$port) — Listening ($proc)"
    else
        echo -e "${YELLOW}○${NC} $service (:$port) — Not listening"
    fi
done

echo ""
echo "Checking for port conflicts..."

# Check if any port is in use by unexpected process
for service in "${!PORTS[@]}"; do
    port=${PORTS[$service]}
    if lsof -i ":$port" -sTCP:LISTEN >/dev/null 2>&1; then
        proc=$(lsof -i ":$port" -sTCP:LISTEN -n -P 2>/dev/null | tail -1 | awk '{print $1}')
        # Check if it's the expected process (simplified check)
        if [[ ! "$proc" =~ ^(python|uvicorn|postgres|redis|java|docker) ]]; then
            echo -e "${RED}⚠${NC} Port $port ($service) used by unexpected process: $proc"
            ((conflicts++))
        fi
    fi
done

if [ $conflicts -eq 0 ]; then
    echo -e "${GREEN}✅ No port conflicts detected${NC}"
else
    echo -e "${RED}❌ $conflicts port conflict(s) detected${NC}"
    exit 1
fi