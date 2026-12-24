# =============================================================================
# quantai.fish — Fish Shell Completion for QuantAI-Finance-Engine
# =============================================================================
# Installation:
#   cp quantai.fish ~/.config/fish/completions/quantai.fish
#   # Or: cp quantai.fish /etc/fish/completions/
#
# Author: Andre Zimin
# Version: 2.0.0
# =============================================================================

# =============================================================================
# HELPER: Find Makefile
# =============================================================================
function __quantai_find_makefile
    set -l dir (pwd)
    while test "$dir" != "/"
        if test -f "$dir/Makefile"
            echo "$dir/Makefile"
            return 0
        end
        set dir (dirname "$dir")
    end
    return 1
end

# =============================================================================
# HELPER: Parse targets from Makefile
# =============================================================================
function __quantai_parse_targets
    set -l makefile (__quantai_find_makefile)
    or return 1
    
    # Parse targets with descriptions
    awk -F ':.*?## ' '/^[a-zA-Z0-9_-]+:.*?## / {
        gsub(/[^a-zA-Z0-9_-].*/, "", $1);
        print $1 "\t" $2
    }' "$makefile" | sort -u
end

# =============================================================================
# MAIN COMPLETION FOR 'make'
# =============================================================================
complete -c make -f

# First argument: make targets
complete -c make -n "__fish_use_subcommand" -a "(__quantai_parse_targets | string split -f1 '\t' | string collect)"

# =============================================================================
# SPECIFIC TARGET COMPLETIONS
# =============================================================================

# Database restore — complete with backup files
complete -c make -n "__fish_seen_subcommand_from db-restore restore" -a "(ls backups/ 2>/dev/null | string collect)" -d "Backup file"

# Test commands — complete with test files
complete -c make -n "__fish_seen_subcommand_from test test-quick test-slow test-integration" -a "(find tests/ -name 'test_*.py' 2>/dev/null | string collect)" -d "Test file"

# Docker commands — complete with image names
complete -c make -n "__fish_seen_subcommand_from docker-build docker-run docker-push" -a "(docker images --format '{{.Repository}}:{{.Tag}}' 2>/dev/null | grep quantai | string collect)" -d "Docker image"

# =============================================================================
# COMPLETION FOR 'qai' ALIAS
# =============================================================================
if type -q qai
    complete -c qai -f
    complete -c qai -n "__fish_use_subcommand" -a "(__quantai_parse_targets | string split -f1 '\t' | string collect)"
end

# =============================================================================
# COMPLETION FOR 'quantai' CLI (if installed)
# =============================================================================
if type -q quantai
    # Main commands
    complete -c quantai -n "__fish_use_subcommand" -a "demo" -d "Run interactive demo"
    complete -c quantai -n "__fish_use_subcommand" -a "api" -d "Start FastAPI backend"
    complete -c quantai -n "__fish_use_subcommand" -a "dashboard" -d "Start Streamlit dashboard"
    complete -c quantai -n "__fish_use_subcommand" -a "infra" -d "Start infrastructure"
    complete -c quantai -n "__fish_use_subcommand" -a "test" -d "Run tests"
    complete -c quantai -n "__fish_use_subcommand" -a "lint" -d "Run linters"
    complete -c quantai -n "__fish_use_subcommand" -a "health" -d "Check system health"
    complete -c quantai -n "__fish_use_subcommand" -a "status" -d "Show service status"
    complete -c quantai -n "__fish_use_subcommand" -a "clean" -d "Clean artifacts"
    complete -c quantai -n "__fish_use_subcommand" -a "version" -d "Show version"
    complete -c quantai -n "__fish_use_subcommand" -a "help" -d "Show help"
    
    # Global options
    complete -c quantai -l verbose -s v -d "Verbose output"
    complete -c quantai -l quiet -s q -d "Quiet mode"
    complete -c quantai -l help -s h -d "Show help"
    complete -c quantai -l version -d "Show version"
end

# =============================================================================
# NOTES
# =============================================================================
#
# Fish shell features:
#   • Native tab completion with descriptions
#   • Context-aware completions
#   • Automatic caching
#   • Color support
#
# Usage:
#   make <TAB>               # Show all targets with descriptions
#   make local-ci-<TAB>      # Show local-ci-* commands
#   quantai <TAB>            # Show CLI commands
#
# =============================================================================