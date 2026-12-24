# =============================================================================
# quantai.bash — Bash Completion for QuantAI-Finance-Engine
# =============================================================================
# Smart bash completion that parses Makefile '##' comments for descriptions.
#
# Installation:
#   source /path/to/quantai.bash
#   # Or copy to /etc/bash_completion.d/ or ~/.bash_completion
#
# Features:
#   • Tab completion for all make targets
#   • Shows descriptions from ## comments
#   • Smart filtering as you type
#   • Works with any Makefile using ## convention
#
# Author: Andre Zimin
# Version: 2.0.0
# =============================================================================

# =============================================================================
# CACHE MANAGEMENT — Avoid re-parsing Makefile on every tab press
# =============================================================================
_quantai_cache_file="${HOME}/.quantai_completion_cache"
_quantai_cache_ttl=3600  # 1 hour

# =============================================================================
# FIND MAKEFILE — Search in current and parent directories
# =============================================================================
_quantai_find_makefile() {
    local dir="$PWD"
    while [ "$dir" != "/" ]; do
        if [ -f "$dir/Makefile" ]; then
            echo "$dir/Makefile"
            return 0
        fi
        dir="$(dirname "$dir")"
    done
    return 1
}

# =============================================================================
# PARSE TARGETS — Extract targets with ## descriptions
# =============================================================================
_quantai_parse_targets() {
    local makefile="$1"
    local use_cache=false
    
    # Use cache if fresh
    if [ -f "$_quantai_cache_file" ]; then
        local cache_age=$(( $(date +%s) - $(stat -f %m "$_quantai_cache_file" 2>/dev/null || stat -c %Y "$_quantai_cache_file" 2>/dev/null || echo 0) ))
        if [ "$cache_age" -lt "$_quantai_cache_ttl" ]; then
            use_cache=true
        fi
    fi
    
    if [ "$use_cache" = true ]; then
        cat "$_quantai_cache_file"
        return
    fi
    
    # Parse Makefile for targets with ## comments
    # Format: target<TAB>description
    awk -F ':.*?## ' '/^[a-zA-Z0-9_-]+:.*?## / {
        gsub(/[^a-zA-Z0-9_-].*/, "", $1);
        print $1 "\t" $2
    }' "$makefile" | sort -u > "$_quantai_cache_file" 2>/dev/null
    
    cat "$_quantai_cache_file"
}

# =============================================================================
# GET TARGETS ONLY — For simple completion
# =============================================================================
_quantai_get_targets() {
    local makefile
    makefile=$(_quantai_find_makefile) || return 1
    _quantai_parse_targets "$makefile" | cut -f1
}

# =============================================================================
# MAIN COMPLETION FUNCTION
# =============================================================================
_quantai_make_completion() {
    local cur prev words cword
    _init_completion || return
    
    local makefile
    makefile=$(_quantai_find_makefile) || return
    
    # Get all targets with descriptions
    local targets_data
    targets_data=$(_quantai_parse_targets "$makefile")
    
    # Extract just target names
    local targets
    targets=$(echo "$targets_data" | cut -f1)
    
    # =============================================================================
    # CONTEXT-AWARE COMPLETION
    # =============================================================================
    
    # Complete after 'make'
    if [[ ${cword} -eq 1 ]]; then
        # Show completions with descriptions if possible
        if [[ -n "$targets_data" ]]; then
            local suggestions=()
            while IFS=$'\t' read -r target desc; do
                if [[ -z "$cur" ]] || [[ "$target" == "$cur"* ]]; then
                    suggestions+=("$target")
                fi
            done <<< "$targets_data"
            
            COMPREPLY=($(compgen -W "${suggestions[*]}" -- "$cur"))
            
            # Add descriptions to output (bash 4.0+)
            if [[ ${BASH_VERSINFO[0]} -ge 4 ]]; then
                local descriptions=()
                for target in "${COMPREPLY[@]}"; do
                    local desc
                    desc=$(echo "$targets_data" | awk -F'\t' -v t="$target" '$1 == t {print $2}')
                    descriptions+=("$target:$desc")
                done
                
                # Use compopt if available for richer display
                if command -v compopt &>/dev/null; then
                    compopt -o nospace 2>/dev/null || true
                fi
            fi
        else
            COMPREPLY=($(compgen -W "$targets" -- "$cur"))
        fi
        return 0
    fi
    
    # =============================================================================
    # SUBCOMMAND COMPLETION — Special handling for certain targets
    # =============================================================================
    case "${words[1]}" in
        db-restore|restore)
            # Complete with backup filenames
            if [[ -d "backups" ]]; then
                COMPREPLY=($(compgen -W "$(ls backups/ 2>/dev/null)" -- "$cur"))
            fi
            ;;
        
        test|test-quick|test-slow|test-integration|test-coverage)
            # Complete with test file names
            if [[ "$cur" == tests/* ]] || [[ "$cur" == test_* ]]; then
                COMPREPLY=($(compgen -W "$(find tests/ -name 'test_*.py' 2>/dev/null)" -- "$cur"))
            fi
            ;;
        
        docker-build|docker-run|docker-push)
            # Complete with image tags
            local images
            images=$(docker images --format '{{.Repository}}:{{.Tag}}' 2>/dev/null | grep quantai || echo "")
            COMPREPLY=($(compgen -W "$images" -- "$cur"))
            ;;
        
        *)
            # Default: no further completion
            COMPREPLY=()
            ;;
    esac
}

# =============================================================================
# ALTERNATIVE: Completion with Description Display
# =============================================================================
_quantai_make_completion_with_desc() {
    local cur prev
    cur="${COMP_WORDS[COMP_CWORD]}"
    prev="${COMP_WORDS[COMP_CWORD-1]}"
    
    local makefile
    makefile=$(_quantai_find_makefile) || return
    
    # Only complete first argument
    if [[ ${COMP_CWORD} -eq 1 ]]; then
        local targets_data
        targets_data=$(_quantai_parse_targets "$makefile")
        
        local matches=()
        while IFS=$'\t' read -r target desc; do
            if [[ -z "$cur" ]] || [[ "$target" == "$cur"* ]]; then
                matches+=("$target")
            fi
        done <<< "$targets_data"
        
        COMPREPLY=($(compgen -W "${matches[*]}" -- "$cur"))
        
        # Show description of current match
        if [[ ${#COMPREPLY[@]} -eq 1 ]]; then
            local match="${COMPREPLY[0]}"
            local desc
            desc=$(echo "$targets_data" | awk -F'\t' -v t="$match" '$1 == t {print $2}')
            if [[ -n "$desc" ]]; then
                echo ""
                echo -e "\033[0;36m  $match\033[0m — \033[0;33m$desc\033[0m"
            fi
        fi
    fi
}

# =============================================================================
# HELPER: List all targets with descriptions (for 'make help' alternative)
# =============================================================================
quantai-list() {
    local makefile
    makefile=$(_quantai_find_makefile) || {
        echo "❌ No Makefile found in current or parent directories"
        return 1
    }
    
    echo ""
    echo "📋 Available QuantAI Commands:"
    echo "═══════════════════════════════════════════════════════════════"
    
    _quantai_parse_targets "$makefile" | while IFS=$'\t' read -r target desc; do
        printf "  \033[0;33m%-22s\033[0m %s\n" "$target" "$desc"
    done
    
    echo ""
}

# =============================================================================
# REGISTER COMPLETION
# =============================================================================
complete -F _quantai_make_completion make
complete -F _quantai_make_completion gmake  # GNU Make on macOS

# Also register for 'qai' alias if it exists
if command -v qai &>/dev/null || alias qai &>/dev/null; then
    complete -F _quantai_make_completion qai
fi

# =============================================================================
# EXPORT HELPER FUNCTION
# =============================================================================
export -f _quantai_find_makefile
export -f _quantai_parse_targets
export -f _quantai_get_targets
export -f quantai-list

# =============================================================================
# NOTES
# =============================================================================
# 
# Usage:
#   make <TAB><TAB>          # Show all targets
#   make lo<TAB>             # Complete to 'local-ci'
#   make local-ci-<TAB>      # Show all local-ci-* commands
#   quantai-list             # List all commands with descriptions
#
# Cache management:
#   rm ~/.quantai_completion_cache  # Force cache refresh
#
# =============================================================================