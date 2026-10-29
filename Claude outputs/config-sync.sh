#!/bin/bash
# config-sync.sh — Intelligent configuration sync to another machine
#
# Purpose: Intelligently sync ~/.config to another machine using the best
#          available method (rsync, symlink, or git)
#
# Usage: ./config-sync.sh /path/to/source/.config
#        ./config-sync.sh /path/to/source/.config --force
#        ./config-sync.sh /path/to/source/.config --dry-run
#

set -euo pipefail

# Color codes
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_HOME="${HOME}/.config"
METADATA_FILE="${SCRIPT_DIR}/../config-metadata.yaml"
BACKUP_SUFFIX=".backup.$(date +%s)"

# Options
DRY_RUN=false
FORCE=false
VERBOSE=false

# ============================================================================
# Helper Functions
# ============================================================================

log_info() {
    echo -e "${BLUE}ℹ${NC} $*"
}

log_success() {
    echo -e "${GREEN}✓${NC} $*"
}

log_warning() {
    echo -e "${YELLOW}⚠${NC} $*"
}

log_error() {
    echo -e "${RED}✗${NC} $*" >&2
}

log_section() {
    echo ""
    echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    echo -e "${BLUE}$*${NC}"
    echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
}

# ============================================================================
# Main Functions
# ============================================================================

show_help() {
    cat << 'EOF'
config-sync.sh — Sync ~/.config to another machine

USAGE:
    ./config-sync.sh /path/to/source/.config [OPTIONS]

OPTIONS:
    --dry-run       Show what would be synced without executing
    --force         Skip confirmation prompts
    -v, --verbose   Show detailed output
    -h, --help      Show this help message

EXAMPLES:
    # Basic sync with prompts
    ./config-sync.sh ~/Codehome/.config

    # Dry run to preview
    ./config-sync.sh ~/Codehome/.config --dry-run

    # Automation (skip prompts)
    ./config-sync.sh ~/Codehome/.config --force

SYNC METHODS (auto-detected):
    1. Symlink — Creates symlink from ~/.config to source
       Best for: Same machine, NFS shares

    2. Rsync — Mirrors directories with rsync
       Best for: Different machines, portable copy

    3. Git — Uses git submodule (if source is git repo)
       Best for: Version control and reproducibility

The script automatically chooses the best method for your situation.

EOF
}

# Detect available sync methods
detect_methods() {
    local source="$1"
    declare -a methods

    # Check for rsync
    if command -v rsync &> /dev/null; then
        methods+=("rsync")
        log_success "rsync available"
    fi

    # Check for git
    if command -v git &> /dev/null && [ -d "$source/.git" ]; then
        methods+=("git")
        log_success "git available (source is git repo)"
    fi

    # Symlink always available
    methods+=("symlink")
    log_success "symlink available"

    printf '%s\n' "${methods[@]}"
}

# Recommend best method
recommend_method() {
    local source="$1"
    local methods=("$@")

    # Priority: rsync > git > symlink
    # Except for same-machine scenarios where symlink is preferred

    if [[ " ${methods[@]} " =~ " rsync " ]]; then
        echo "rsync"
    elif [[ " ${methods[@]} " =~ " git " ]]; then
        echo "git"
    else
        echo "symlink"
    fi
}

# Validate source
validate_source() {
    local source="$1"

    if [ ! -d "$source" ]; then
        log_error "Source directory not found: $source"
        return 1
    fi

    if [ ! -r "$source" ]; then
        log_error "Source directory not readable: $source"
        return 1
    fi

    if [ ! -f "$source/../00-env.zsh" ] && [ ! -f "$source/zsh/00-env.zsh" ]; then
        log_warning "00-env.zsh not found in source. Configuration may be incomplete."
    fi

    return 0
}

# Backup existing config
backup_config() {
    if [ -e "$CONFIG_HOME" ]; then
        local backup_path="${CONFIG_HOME}${BACKUP_SUFFIX}"
        log_info "Backing up existing ~/.config to $backup_path"

        if [ "$DRY_RUN" = true ]; then
            log_info "[DRY RUN] Would backup to $backup_path"
            return 0
        fi

        mv "$CONFIG_HOME" "$backup_path"
        log_success "Backup created: $backup_path"
        return 0
    fi
}

# Sync using rsync
sync_rsync() {
    local source="$1"

    log_section "Syncing with rsync"

    local rsync_opts=(
        -av
        --delete
        --exclude='.zsh_history'
        --exclude='.zcompdump*'
        --exclude='.zwc'
        --exclude='libreoffice/'
        --exclude='*cache*'
        --exclude='*session*'
    )

    if [ "$DRY_RUN" = true ]; then
        log_info "[DRY RUN] Would execute: rsync ${rsync_opts[@]} $source/ $CONFIG_HOME/"
        rsync "${rsync_opts[@]}" --dry-run "$source/" "$CONFIG_HOME/"
        return 0
    fi

    mkdir -p "$CONFIG_HOME"
    rsync "${rsync_opts[@]}" "$source/" "$CONFIG_HOME/"

    log_success "Sync complete via rsync"
}

# Sync using symlink
sync_symlink() {
    local source="$1"

    log_section "Syncing with symlink"

    # Make source path absolute
    local abs_source="$(cd "$source" && pwd)"

    if [ "$DRY_RUN" = true ]; then
        log_info "[DRY RUN] Would create symlink: $CONFIG_HOME -> $abs_source"
        return 0
    fi

    # Remove old config if it exists
    if [ -e "$CONFIG_HOME" ] && [ ! -L "$CONFIG_HOME" ]; then
        log_error "Cannot create symlink: $CONFIG_HOME exists and is not a symlink"
        return 1
    fi

    if [ -L "$CONFIG_HOME" ]; then
        rm "$CONFIG_HOME"
    fi

    mkdir -p "$(dirname "$CONFIG_HOME")"
    ln -s "$abs_source" "$CONFIG_HOME"

    log_success "Symlink created: $CONFIG_HOME -> $abs_source"
}

# Sync using git
sync_git() {
    local source="$1"

    log_section "Syncing with git"

    log_info "Git submodule setup (not fully automated)"
    log_info "Run these commands manually:"
    echo ""
    echo "    cd ~/dotfiles"
    echo "    git submodule add $source config"
    echo "    ln -s ~/dotfiles/config ~/.config"
    echo ""

    return 0
}

# Validate sync
validate_sync() {
    log_section "Validating sync"

    local checks=0
    local passed=0

    # Check if ~/.config exists
    checks=$((checks + 1))
    if [ -d "$CONFIG_HOME" ]; then
        log_success "~/.config directory exists"
        passed=$((passed + 1))
    else
        log_error "~/.config directory not found"
    fi

    # Check critical files
    for file in "zsh/00-env.zsh" "zsh/aliases.zsh" "zsh/options.zsh"; do
        checks=$((checks + 1))
        if [ -r "$CONFIG_HOME/$file" ]; then
            log_success "$file readable"
            passed=$((passed + 1))
        else
            log_warning "$file not found"
        fi
    done

    # Check scripts
    for script in "scripts/config-validate.sh" "scripts/config-sync.sh"; do
        checks=$((checks + 1))
        if [ -x "$CONFIG_HOME/$script" ]; then
            log_success "$script executable"
            passed=$((passed + 1))
        elif [ -r "$CONFIG_HOME/$script" ]; then
            log_warning "$script exists but not executable (fixing...)"
            chmod +x "$CONFIG_HOME/$script"
            passed=$((passed + 1))
        else
            log_warning "$script not found"
        fi
    done

    # Summary
    echo ""
    log_info "Validation: $passed/$checks checks passed"

    if [ $passed -eq $checks ]; then
        log_success "All validation checks passed!"
        return 0
    else
        log_warning "Some checks failed. Please review."
        return 1
    fi
}

# Interactive confirmation
confirm() {
    local prompt="$1"
    local response

    if [ "$FORCE" = true ]; then
        return 0
    fi

    read -p "$(echo -e ${BLUE}$prompt${NC})" -n 1 -r response
    echo
    [[ $response =~ ^[Yy]$ ]]
}

# ============================================================================
# Main Script
# ============================================================================

main() {
    # Parse arguments
    if [ $# -eq 0 ]; then
        show_help
        exit 1
    fi

    local source="$1"
    shift

    # Parse options
    while [ $# -gt 0 ]; do
        case "$1" in
            --dry-run)
                DRY_RUN=true
                ;;
            --force)
                FORCE=true
                ;;
            -v|--verbose)
                VERBOSE=true
                ;;
            -h|--help)
                show_help
                exit 0
                ;;
            *)
                log_error "Unknown option: $1"
                show_help
                exit 1
                ;;
        esac
        shift
    done

    # Validate source
    log_section "Validating source"
    if ! validate_source "$source"; then
        exit 1
    fi
    log_success "Source validated: $source"

    # Detect methods
    log_section "Detecting available sync methods"
    mapfile -t methods < <(detect_methods "$source")

    # Recommend method
    recommended=$(recommend_method "$source" "${methods[@]}")
    log_info "Recommended method: $recommended"

    # Backup existing config if it exists
    backup_config

    # Perform sync
    case "$recommended" in
        rsync)
            sync_rsync "$source" || exit 1
            ;;
        git)
            sync_git "$source" || exit 1
            ;;
        symlink)
            sync_symlink "$source" || exit 1
            ;;
    esac

    # Validate result
    validate_sync || exit 1

    # Final message
    log_section "Sync complete"
    if [ "$DRY_RUN" = true ]; then
        log_info "This was a dry run. Run again without --dry-run to execute."
    else
        log_success "Configuration synced successfully!"
        log_info "Run 'source ~/.zshrc' to reload your shell"
        log_info "Run 'exec zsh' to restart your shell"
    fi
}

# Run main script
main "$@"
