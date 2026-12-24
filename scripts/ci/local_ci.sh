#!/usr/bin/env bash
# =============================================================================
# local_ci.sh — Run CI Checks Locally Before Pushing
# =============================================================================
# Replicates the GitHub Actions CI pipeline locally.
# Run this before pushing to catch issues early.
#
# Usage:
#   ./scripts/ci/local_ci.sh              # Run all checks
#   ./scripts/ci/local_ci.sh --quick      # Fast checks only (lint + quick tests)
#   ./scripts/ci/local_ci.sh --lint       # Lint only
#   ./scripts/ci/local_ci.sh --test       # Tests only
#   ./scripts/ci/local_ci.sh --security   # Security scans only
#   ./scripts/ci/local_ci.sh --build      # Build package only
#   ./scripts/ci/local_ci.sh --parallel   # Run checks in parallel
#   ./scripts/ci/local_ci.sh --help       # Show help
#
# Exit codes:
#   0 - All checks passed
#   1 - One or more checks failed
#   2 - Script error (missing dependencies, etc.)
#
# Author: Andre Zimin
# Version: 2.0.0
# =============================================================================

set -euo pipefail

# =============================================================================
# CONFIGURATION
# =============================================================================
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
cd "$PROJECT_ROOT"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
MAGENTA='\033[0;35m'
BOLD='\033[1m'
DIM='\033[2m'
NC='\033[0m'

# Timing
START_TIME=$(date +%s)
RESULTS=()
FAILURES=0

# Python
PYTHON=${PYTHON:-python3}
VENV_DIR=".venv"

# =============================================================================
# ARGUMENT PARSING
# =============================================================================
MODE="full"
PARALLEL=false

for arg in "$@"; do
    case $arg in
        --quick|-q)     MODE="quick" ;;
        --lint|-l)      MODE="lint" ;;
        --test|-t)      MODE="test" ;;
        --security|-s)  MODE="security" ;;
        --build|-b)     MODE="build" ;;
        --parallel|-p)  PARALLEL=true ;;
        --help|-h)
            head -25 "$0" | tail -20
            exit 0
            ;;
        *)
            echo -e "${RED}❌ Unknown option: $arg${NC}"
            echo "Run with --help for usage"
            exit 2
            ;;
    esac
done

# =============================================================================
# HELPER FUNCTIONS
# =============================================================================
log_info()    { echo -e "${BLUE}ℹ${NC}  $*"; }
log_ok()      { echo -e "${GREEN}✓${NC}  $*"; }
log_warn()    { echo -e "${YELLOW}⚠${NC}  $*"; }
log_error()   { echo -e "${RED}✗${NC}  $*" >&2; }
log_section() { echo -e "\n${BOLD}${CYAN}════════════════════════════════════════════════════════════════${NC}"; echo -e "${BOLD}${CYAN}  $*${NC}"; echo -e "${BOLD}${CYAN}════════════════════════════════════════════════════════════════${NC}\n"; }

record_result() {
    local name=$1
    local status=$2
    local duration=$3
    
    RESULTS+=("$name|$status|$duration")
    if [ "$status" = "FAIL" ]; then
        ((FAILURES++))
    fi
}

check_command() {
    local cmd=$1
    if ! command -v "$cmd" &> /dev/null; then
        log_error "Required command not found: $cmd"
        log_info "Install with: pip install $cmd"
        exit 2
    fi
}

# =============================================================================
# PREREQUISITES CHECK
# =============================================================================
check_prerequisites() {
    log_section "🔍 Checking Prerequisites"
    
    # Check Python version
    local python_version
    python_version=$($PYTHON --version 2>&1 | awk '{print $2}')
    local major minor
    major=$(echo "$python_version" | cut -d. -f1)
    minor=$(echo "$python_version" | cut -d. -f2)
    
    if [ "$major" -lt 3 ] || ([ "$major" -eq 3 ] && [ "$minor" -lt 10 ]); then
        log_error "Python 3.10+ required. Found: $python_version"
        exit 2
    fi
    log_ok "Python $python_version"
    
    # Check virtual environment
    if [ ! -d "$VENV_DIR" ]; then
        log_error "Virtual environment not found at $VENV_DIR"
        log_info "Create with: make venv"
        exit 2
    fi
    log_ok "Virtual environment: $VENV_DIR"
    
    # Activate venv
    # shellcheck disable=SC1091
    source "$VENV_DIR/bin/activate"
    
    # Check critical packages
    local required_packages=("pytest" "ruff" "black" "mypy" "bandit")
    for pkg in "${required_packages[@]}"; do
        if ! python -c "import $pkg" 2>/dev/null && ! command -v "$pkg" &> /dev/null; then
            log_warn "Package not found: $pkg"
            log_info "Install with: pip install -r requirements-dev.txt"
        fi
    done
    log_ok "Required packages available"
    
    echo ""
}

# =============================================================================
# LINT CHECKS
# =============================================================================
run_lint() {
    log_section "🔍 Lint & Format Checks"
    local start end duration
    
    # Ruff
    start=$(date +%s)
    log_info "Running Ruff linter..."
    if ruff check src/ api/ app/ tests/ --output-format=github; then
        end=$(date +%s)
        duration=$((end - start))
        log_ok "Ruff: passed (${duration}s)"
        record_result "Ruff" "PASS" "$duration"
    else
        end=$(date +%s)
        duration=$((end - start))
        log_error "Ruff: failed (${duration}s)"
        record_result "Ruff" "FAIL" "$duration"
    fi
    
    # Black
    start=$(date +%s)
    log_info "Checking Black formatting..."
    if black --check src/ api/ app/ tests/ 2>&1; then
        end=$(date +%s)
        duration=$((end - start))
        log_ok "Black: passed (${duration}s)"
        record_result "Black" "PASS" "$duration"
    else
        end=$(date +%s)
        duration=$((end - start))
        log_error "Black: failed (${duration}s)"
        record_result "Black" "FAIL" "$duration"
    fi
    
    # Isort
    start=$(date +%s)
    log_info "Checking import sorting..."
    if isort --check-only src/ api/ app/ tests/ 2>&1; then
        end=$(date +%s)
        duration=$((end - start))
        log_ok "Isort: passed (${duration}s)"
        record_result "Isort" "PASS" "$duration"
    else
        end=$(date +%s)
        duration=$((end - start))
        log_error "Isort: failed (${duration}s)"
        record_result "Isort" "FAIL" "$duration"
    fi
    
    # MyPy (non-blocking)
    start=$(date +%s)
    log_info "Running MyPy type checker..."
    if mypy src/ api/ app/ --ignore-missing-imports --no-strict-optional 2>&1; then
        end=$(date +%s)
        duration=$((end - start))
        log_ok "MyPy: passed (${duration}s)"
        record_result "MyPy" "PASS" "$duration"
    else
        end=$(date +%s)
        duration=$((end - start))
        log_warn "MyPy: found issues (${duration}s) — non-blocking"
        record_result "MyPy" "WARN" "$duration"
    fi
}

# =============================================================================
# SECURITY CHECKS
# =============================================================================
run_security() {
    log_section "🔒 Security Scans"
    local start end duration
    
    # Bandit
    start=$(date +%s)
    log_info "Running Bandit security scanner..."
    if bandit -r src/ api/ app/ --severity-level medium --confidence-level medium --skip B101 -q; then
        end=$(date +%s)
        duration=$((end - start))
        log_ok "Bandit: passed (${duration}s)"
        record_result "Bandit" "PASS" "$duration"
    else
        end=$(date +%s)
        duration=$((end - start))
        log_warn "Bandit: found issues (${duration}s) — review recommended"
        record_result "Bandit" "WARN" "$duration"
    fi
    
    # pip-audit (if available)
    if command -v pip-audit &> /dev/null; then
        start=$(date +%s)
        log_info "Running pip-audit..."
        if pip-audit -r requirements.txt --desc on 2>&1 | tee /tmp/pip-audit.log; then
            end=$(date +%s)
            duration=$((end - start))
            log_ok "pip-audit: passed (${duration}s)"
            record_result "pip-audit" "PASS" "$duration"
        else
            end=$(date +%s)
            duration=$((end - start))
            log_warn "pip-audit: found vulnerabilities (${duration}s)"
            record_result "pip-audit" "WARN" "$duration"
        fi
    else
        log_warn "pip-audit not installed — skipping"
    fi
}

# =============================================================================
# TESTS
# =============================================================================
run_tests() {
    log_section "🧪 Test Suite"
    local start end duration
    
    # Quick tests (no coverage, no slow tests)
    start=$(date +%s)
    log_info "Running quick tests..."
    if pytest tests/ -v --no-cov -x -m "not slow and not gpu" -q 2>&1; then
        end=$(date +%s)
        duration=$((end - start))
        log_ok "Quick tests: passed (${duration}s)"
        record_result "Quick Tests" "PASS" "$duration"
    else
        end=$(date +%s)
        duration=$((end - start))
        log_error "Quick tests: failed (${duration}s)"
        record_result "Quick Tests" "FAIL" "$duration"
        return 1
    fi
    
    # Full tests with coverage (only in full mode)
    if [ "$MODE" = "full" ]; then
        start=$(date +%s)
        log_info "Running full tests with coverage..."
        if pytest tests/ \
            --cov=src \
            --cov-report=term-missing \
            --cov-report=html:htmlcov \
            --cov-report=xml:coverage.xml \
            -v \
            -m "not slow and not gpu" 2>&1; then
            end=$(date +%s)
            duration=$((end - start))
            log_ok "Full tests: passed (${duration}s)"
            record_result "Full Tests" "PASS" "$duration"
            
            # Show coverage summary
            if [ -f coverage.xml ]; then
                log_info "Coverage report: htmlcov/index.html"
                local coverage
                coverage=$(python -c "
import xml.etree.ElementTree as ET
tree = ET.parse('coverage.xml')
root = tree.getroot()
print(f\"{float(root.attrib.get('line-rate', 0)) * 100:.1f}%\")
" 2>/dev/null || echo "N/A")
                log_info "Coverage: $coverage"
            fi
        else
            end=$(date +%s)
            duration=$((end - start))
            log_error "Full tests: failed (${duration}s)"
            record_result "Full Tests" "FAIL" "$duration"
            return 1
        fi
    fi
}

# =============================================================================
# BUILD
# =============================================================================
run_build() {
    log_section "📦 Build Package"
    local start end duration
    
    # Clean previous builds
    rm -rf build/ dist/ *.egg-info
    
    start=$(date +%s)
    log_info "Building sdist and wheel..."
    if python -m build 2>&1; then
        end=$(date +%s)
        duration=$((end - start))
        log_ok "Build: passed (${duration}s)"
        record_result "Build" "PASS" "$duration"
        
        # Verify with twine
        if command -v twine &> /dev/null; then
            log_info "Verifying distributions..."
            if twine check dist/* 2>&1; then
                log_ok "Twine check: passed"
                record_result "Twine" "PASS" "0"
            else
                log_error "Twine check: failed"
                record_result "Twine" "FAIL" "0"
            fi
        fi
        
        # List built files
        log_info "Built packages:"
        ls -lh dist/
    else
        end=$(date +%s)
        duration=$((end - start))
        log_error "Build: failed (${duration}s)"
        record_result "Build" "FAIL" "$duration"
        return 1
    fi
}

# =============================================================================
# SUMMARY
# =============================================================================
print_summary() {
    local end_time
    end_time=$(date +%s)
    local total_duration=$((end_time - START_TIME))
    
    log_section "📋 Local CI Summary"
    
    echo -e "${BOLD}Results:${NC}"
    echo ""
    printf "${BOLD}%-20s %-10s %10s${NC}\n" "Check" "Status" "Duration"
    echo "────────────────────────────────────────────────"
    
    for result in "${RESULTS[@]}"; do
        IFS='|' read -r name status duration <<< "$result"
        
        local status_icon
        case $status in
            PASS) status_icon="${GREEN}✓ PASS${NC}" ;;
            FAIL) status_icon="${RED}✗ FAIL${NC}" ;;
            WARN) status_icon="${YELLOW}⚠ WARN${NC}" ;;
            *)    status_icon="${DIM}?${NC}" ;;
        esac
        
        printf "%-20s %b %10ss\n" "$name" "$status_icon" "$duration"
    done
    
    echo "────────────────────────────────────────────────"
    echo ""
    
    if [ $FAILURES -eq 0 ]; then
        echo -e "${GREEN}${BOLD}✅ All checks passed!${NC}"
        echo -e "${DIM}Safe to push to Git.${NC}"
        local exit_code=0
    else
        echo -e "${RED}${BOLD}❌ $FAILURES check(s) failed${NC}"
        echo -e "${DIM}Fix issues before pushing.${NC}"
        local exit_code=1
    fi
    
    echo ""
    echo -e "${DIM}Total duration: ${total_duration}s${NC}"
    echo ""
    
    return $exit_code
}

# =============================================================================
# MAIN
# =============================================================================
main() {
    echo ""
    echo -e "${BOLD}${CYAN}╔════════════════════════════════════════════════════════════════╗${NC}"
    echo -e "${BOLD}${CYAN}║                                                                ║${NC}"
    echo -e "${BOLD}${CYAN}║   ${BOLD}🧪 QuantAI Local CI Runner${CYAN}                                     ║${NC}"
    echo -e "${BOLD}${CYAN}║   ${DIM}Mode: $MODE${CYAN}                                                  ║${NC}"
    echo -e "${BOLD}${CYAN}║                                                                ║${NC}"
    echo -e "${BOLD}${CYAN}╚════════════════════════════════════════════════════════════════╝${NC}"
    echo ""
    
    check_prerequisites
    
    case $MODE in
        quick)
            run_lint
            run_tests
            ;;
        lint)
            run_lint
            ;;
        test)
            run_tests
            ;;
        security)
            run_security
            ;;
        build)
            run_build
            ;;
        full)
            if [ "$PARALLEL" = true ]; then
                # Run independent checks in parallel
                log_info "Running checks in parallel..."
                (run_lint > /tmp/ci-lint.log 2>&1) &
                LINT_PID=$!
                
                (run_security > /tmp/ci-security.log 2>&1) &
                SECURITY_PID=$!
                
                (run_tests > /tmp/ci-tests.log 2>&1) &
                TESTS_PID=$!
                
                (run_build > /tmp/ci-build.log 2>&1) &
                BUILD_PID=$!
                
                # Wait for all to complete
                wait $LINT_PID $SECURITY_PID $TESTS_PID $BUILD_PID || true
                
                # Show outputs
                for log in /tmp/ci-*.log; do
                    if [ -f "$log" ]; then
                        echo ""
                        echo -e "${DIM}── Output from $(basename "$log") ──${NC}"
                        tail -20 "$log"
                    fi
                done
            else
                # Sequential execution
                run_lint
                run_security
                run_tests
                run_build
            fi
            ;;
    esac
    
    print_summary
}

# Run main
main
