#!/usr/bin/env bash
# =============================================================================
# install.sh — Install Shell Completion for QuantAI-Finance-Engine
# =============================================================================
# Automatically detects your shell and installs the appropriate completion.
#
# Usage:
#   ./scripts/completion/install.sh [--shell bash|zsh|fish|powershell]
#   ./scripts/completion/install.sh --all
#   ./scripts/completion/install.sh --uninstall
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

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m'

# =============================================================================
# HELPER FUNCTIONS
# =============================================================================
log_info()  { echo -e "${BLUE}ℹ${NC}  $*"; }
log_ok()    { echo -e "${GREEN}✓${NC}  $*"; }
log_warn()  { echo -e "${YELLOW}⚠${NC}  $*"; }
log_error() { echo -e "${RED}✗${NC}  $*" >&2; }

detect_shell() {
    local shell_name
    shell_name=$(basename "$SHELL")
    echo "$shell_name"
}

# =============================================================================
# INSTALL FUNCTIONS
# =============================================================================
install_bash() {
    log_info "Installing Bash completion..."
    
    local target_dir=""
    
    # Try system-wide first
    if [ -d "/etc/bash_completion.d" ] && [ -w "/etc/bash_completion.d" ]; then
        target_dir="/etc/bash_completion.d"
    # Then user-local
    elif [ -d "${HOME}/.local/share/bash-completion/completions" ]; then
        target_dir="${HOME}/.local/share/bash-completion/completions"
    # Fallback to bash_completion dir
    elif [ -d "${HOME}/.bash_completion.d" ]; then
        target_dir="${HOME}/.bash_completion.d"
    else
        # Create it
        mkdir -p "${HOME}/.local/share/bash-completion/completions"
        target_dir="${HOME}/.local/share/bash-completion/completions"
    fi
    
    cp "${SCRIPT_DIR}/quantai.bash" "${target_dir}/quantai"
    log_ok "Installed to: ${target_dir}/quantai"
    
    # Add to .bashrc if not already there
    if ! grep -q "quantai" "${HOME}/.bashrc" 2>/dev/null; then
        cat >> "${HOME}/.bashrc" <<EOF

# QuantAI-Finance-Engine completion
if [ -f "${target_dir}/quantai" ]; then
    . "${target_dir}/quantai"
fi
EOF
        log_ok "Added to ~/.bashrc"
    fi
    
    log_info "Restart bash or run: source ${target_dir}/quantai"
}

install_zsh() {
    log_info "Installing Zsh completion..."
    
    local target_dir=""
    
    # Use standard zsh completion directory
    if [ -d "${HOME}/.zsh/completion" ]; then
        target_dir="${HOME}/.zsh/completion"
    elif [ -d "${HOME}/.zsh" ]; then
        mkdir -p "${HOME}/.zsh/completion"
        target_dir="${HOME}/.zsh/completion"
    else
        mkdir -p "${HOME}/.zsh/completion"
        target_dir="${HOME}/.zsh/completion"
    fi
    
    cp "${SCRIPT_DIR}/quantai.zsh" "${target_dir}/_quantai"
    log_ok "Installed to: ${target_dir}/_quantai"
    
    # Add to .zshrc if not already there
    if ! grep -q "quantai" "${HOME}/.zshrc" 2>/dev/null; then
        cat >> "${HOME}/.zshrc" <<EOF

# QuantAI-Finance-Engine completion
fpath=(${target_dir} \$fpath)
autoload -Uz compinit && compinit
EOF
        log_ok "Added to ~/.zshrc"
    fi
    
    log_info "Restart zsh or run: source ${HOME}/.zshrc"
}

install_fish() {
    log_info "Installing Fish completion..."
    
    local target_dir="${HOME}/.config/fish/completions"
    mkdir -p "$target_dir"
    
    cp "${SCRIPT_DIR}/quantai.fish" "${target_dir}/quantai.fish"
    log_ok "Installed to: ${target_dir}/quantai.fish"
    
    log_info "Fish will auto-load completion on next use"
}

install_powershell() {
    log_info "Installing PowerShell completion..."
    
    local profile_dir=""
    
    if [[ "$OSTYPE" == "msys" || "$OSTYPE" == "cygwin" || "$OSTYPE" == "win32" ]]; then
        # Windows PowerShell
        profile_dir="${HOME}/Documents/WindowsPowerShell"
    else
        # PowerShell Core on Linux/macOS
        profile_dir="${HOME}/.config/powershell"
    fi
    
    mkdir -p "$profile_dir"
    cp "${SCRIPT_DIR}/quantai.ps1" "${profile_dir}/quantai_completion.ps1"
    log_ok "Installed to: ${profile_dir}/quantai_completion.ps1"
    
    # Add to profile
    local profile_file="${profile_dir}/Microsoft.PowerShell_profile.ps1"
    if ! grep -q "quantai_completion" "$profile_file" 2>/dev/null; then
        echo "" >> "$profile_file"
        echo "# QuantAI-Finance-Engine completion" >> "$profile_file"
        echo ". \"${profile_dir}/quantai_completion.ps1\"" >> "$profile_file"
        log_ok "Added to PowerShell profile"
    fi
    
    log_info "Restart PowerShell or run: . \$PROFILE"
}

# =============================================================================
# UNINSTALL FUNCTIONS
# =============================================================================
uninstall_all() {
    log_warn "Uninstalling all QuantAI completions..."
    
    # Bash
    rm -f "${HOME}/.local/share/bash-completion/completions/quantai" 2>/dev/null || true
    rm -f "${HOME}/.bash_completion.d/quantai" 2>/dev/null || true
    
    # Zsh
    rm -f "${HOME}/.zsh/completion/_quantai" 2>/dev/null || true
    
    # Fish
    rm -f "${HOME}/.config/fish/completions/quantai.fish" 2>/dev/null || true
    
    # PowerShell
    rm -f "${HOME}/.config/powershell/quantai_completion.ps1" 2>/dev/null || true
    rm -f "${HOME}/Documents/WindowsPowerShell/quantai_completion.ps1" 2>/dev/null || true
    
    log_ok "All completions uninstalled"
    log_info "You may want to manually remove entries from your shell config files"
}

# =============================================================================
# MAIN
# =============================================================================
main() {
    echo ""
    echo -e "${BOLD}${CYAN}╔════════════════════════════════════════════════════════════════╗${NC}"
    echo -e "${BOLD}${CYAN}║                                                                ║${NC}"
    echo -e "${BOLD}${CYAN}║   ${BOLD}🎯 QuantAI Shell Completion Installer${CYAN}          ║${NC}"
    echo -e "${BOLD}${CYAN}║                                                                ║${NC}"
    echo -e "${BOLD}${CYAN}╚════════════════════════════════════════════════════════════════╝${NC}"
    echo ""
    
    local action="install"
    local shell=""
    
    # Parse arguments
    while [[ $# -gt 0 ]]; do
        case $1 in
            --shell|-s)
                shell="$2"
                shift 2
                ;;
            --all|-a)
                shell="all"
                shift
                ;;
            --uninstall|-u)
                action="uninstall"
                shift
                ;;
            --help|-h)
                echo "Usage: $0 [--shell bash|zsh|fish|powershell] [--all] [--uninstall]"
                exit 0
                ;;
            *)
                log_error "Unknown option: $1"
                exit 1
                ;;
        esac
    done
    
    # Uninstall mode
    if [[ "$action" == "uninstall" ]]; then
        uninstall_all
        exit 0
    fi
    
    # Auto-detect shell if not specified
    if [[ -z "$shell" ]]; then
        shell=$(detect_shell)
        log_info "Detected shell: $shell"
    fi
    
    # Install
    case "$shell" in
        bash)
            install_bash
            ;;
        zsh)
            install_zsh
            ;;
        fish)
            install_fish
            ;;
        powershell|pwsh)
            install_powershell
            ;;
        all)
            install_bash
            install_zsh
            install_fish
            install_powershell
            ;;
        *)
            log_error "Unsupported shell: $shell"
            log_info "Supported: bash, zsh, fish, powershell"
            exit 1
            ;;
    esac
    
    echo ""
    echo -e "${GREEN}${BOLD}✅ Installation complete!${NC}"
    echo ""
    echo -e "${YELLOW}Try it out:${NC}"
    echo -e "  ${CYAN}make <TAB>${NC}              # Show all commands"
    echo -e "  ${CYAN}make local-ci-<TAB>${NC}     # Show local-ci-* commands"
    echo -e "  ${CYAN}quantai-list${NC}            # List all commands"
    echo ""
}

main "$@"