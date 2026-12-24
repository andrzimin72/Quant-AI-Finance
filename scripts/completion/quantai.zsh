# =============================================================================
# quantai.zsh — Zsh Completion for QuantAI-Finance-Engine
# =============================================================================
# Rich zsh completion with descriptions, colors, and grouping.
#
# Installation:
#   1. Copy to ~/.zsh/completion/_quantai (or any directory in $fpath)
#   2. Add to ~/.zshrc:
#      fpath=(~/.zsh/completion $fpath)
#      autoload -Uz compinit && compinit
#
# Author: Andre Zimin
# Version: 2.0.0
# =============================================================================

#compdef quantai make

# =============================================================================
# CACHE SETUP
# =============================================================================
typeset -gA _quantai_cache
_quantai_cache_file="${HOME}/.quantai_completion_cache_zsh"
_quantai_cache_ttl=3600

# =============================================================================
# FIND MAKEFILE
# =============================================================================
_quantai_find_makefile() {
    local dir="$PWD"
    while [[ "$dir" != "/" ]]; do
        if [[ -f "$dir/Makefile" ]]; then
            echo "$dir/Makefile"
            return 0
        fi
        dir="${dir:h}"
    done
    return 1
}

# =============================================================================
# PARSE TARGETS WITH DESCRIPTIONS
# =============================================================================
_quantai_parse_targets() {
    local makefile="$1"
    
    # Check cache
    if [[ -f "$_quantai_cache_file" ]]; then
        local cache_age=$(( $(date +%s) - $(stat -f %m "$_quantai_cache_file" 2>/dev/null || stat -c %Y "$_quantai_cache_file" 2>/dev/null || echo 0) ))
        if (( cache_age < _quantai_cache_ttl )); then
            cat "$_quantai_cache_file"
            return
        fi
    fi
    
    # Parse Makefile
    awk -F ':.*?## ' '/^[a-zA-Z0-9_-]+:.*?## / {
        gsub(/[^a-zA-Z0-9_-].*/, "", $1);
        print $1 "\t" $2
    }' "$makefile" | sort -u > "$_quantai_cache_file" 2>/dev/null
    
    cat "$_quantai_cache_file"
}

# =============================================================================
# MAIN COMPLETION FUNCTION
# =============================================================================
_quantai() {
    local curcontext="$curcontext" state line
    typeset -A opt_args
    
    local makefile
    makefile=$(_quantai_find_makefile) || {
        _message "No Makefile found"
        return 1
    }
    
    # Parse targets
    local -a targets_data
    targets_data=(${(f)"$(_quantai_parse_targets "$makefile")"})
    
    # Build completion array with descriptions
    local -a completions
    local target desc
    
    for entry in "${targets_data[@]}"; do
        target="${entry%%	*}"
        desc="${entry#*	}"
        completions+=("$target:$desc")
    done
    
    # =============================================================================
    # CONTEXT-AWARE COMPLETION
    # =============================================================================
    _arguments -C \
        '1: :->command' \
        '*:: :->args'
    
    case $state in
        command)
            # Group completions by category
            local -a getting_started running infra db testing local_ci health docker packaging docs maintenance workflow info
            
            for comp in "${completions[@]}"; do
                target="${comp%%:*}"
                case "$target" in
                    setup|quickstart|dev|install*|venv|activate)
                        getting_started+=("$comp")
                        ;;
                    demo*|interactive|api*|streamlit)
                        running+=("$comp")
                        ;;
                    infra*|celery*|flower|mlflow|worker|all|start|stop|restart|status)
                        infra+=("$comp")
                        ;;
                    db-*)
                        db+=("$comp")
                        ;;
                    test*|lint|format|type-check|security|quality|pre-commit)
                        testing+=("$comp")
                        ;;
                    local-ci*)
                        local_ci+=("$comp")
                        ;;
                    health|check-*|cache-*)
                        health+=("$comp")
                        ;;
                    docker-*)
                        docker+=("$comp")
                        ;;
                    build|publish*)
                        packaging+=("$comp")
                        ;;
                    docs*|notebook|lab)
                        docs+=("$comp")
                        ;;
                    clean*|backup|restore)
                        maintenance+=("$comp")
                        ;;
                    pr|commit|release)
                        workflow+=("$comp")
                        ;;
                    info|stats)
                        info+=("$comp")
                        ;;
                esac
            done
            
            # Display grouped completions
            _describe -t getting-started '🚀 Getting Started' getting_started
            _describe -t running '🎬 Running' running
            _describe -t infra '🏗️  Infrastructure' infra
            _describe -t db '🗄️  Database' db
            _describe -t testing '🧪 Testing' testing
            _describe -t local-ci '🧪 Local CI' local_ci
            _describe -t health '🏥 Health' health
            _describe -t docker '🐳 Docker' docker
            _describe -t packaging '📦 Packaging' packaging
            _describe -t docs '📚 Documentation' docs
            _describe -t maintenance '🧹 Maintenance' maintenance
            _describe -t workflow '🎯 Workflow' workflow
            _describe -t info 'ℹ️  Info' info
            ;;
        
        args)
            case "${words[2]}" in
                db-restore|restore)
                    _files -W backups -g '*.tar.gz'
                    ;;
                test*)
                    _files -W tests -g 'test_*.py'
                    ;;
                docker-*)
                    local -a images
                    images=(${(f)"$(docker images --format '{{.Repository}}:{{.Tag}}' 2>/dev/null | grep quantai)"})
                    _describe -t images 'Docker images' images
                    ;;
                *)
                    _default
                    ;;
            esac
            ;;
    esac
}

# =============================================================================
# ALIAS COMPLETION
# =============================================================================
# If 'qai' alias exists, register completion for it too
if (( $+aliases[qai] )); then
    compdef _quantai qai
fi

# =============================================================================
# HELPER: List commands with nice formatting
# =============================================================================
quantai-list() {
    local makefile
    makefile=$(_quantai_find_makefile) || {
        print -P "%F{red}❌ No Makefile found%f"
        return 1
    }
    
    print ""
    print -P "%B%F{cyan}📋 Available QuantAI Commands%f%b"
    print -P "%F{cyan}═══════════════════════════════════════════════════════════════%f"
    print ""
    
    _quantai_parse_targets "$makefile" | while IFS=$'\t' read -r target desc; do
        print -P "  %F{yellow}${target}%f" | awk -v desc="$desc" '{printf "  %-22s %s\n", $0, desc}' | sed "s/  /  /"
    done | column -t -s $'\t'
    
    print ""
}

# =============================================================================
# REGISTER
# =============================================================================
_quantai "$@"

# =============================================================================
# NOTES
# =============================================================================
#
# Features:
#   • Grouped completions by category (🚀 Getting Started, 🧪 Testing, etc.)
#   • Rich descriptions from ## comments
#   • Context-aware (files for db-restore, tests for test commands)
#   • Cache for performance
#   • Works with 'qai' alias
#
# Usage:
#   make <TAB>               # Show grouped completions
#   make local-ci-<TAB>      # Show local-ci-* commands
#   quantai-list             # List all commands
#
# =============================================================================