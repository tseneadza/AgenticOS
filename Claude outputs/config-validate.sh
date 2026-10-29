#!/bin/bash
# config-validate.sh — Configuration validation framework
#
# Purpose: Comprehensive validation of ~/.config with 7 categories of checks,
#          color-coded output, recovery suggestions, and JSON export capability
#
# Usage: ./config-validate.sh [OPTIONS]
#        ./config-validate.sh --quick
#        ./config-validate.sh --full
#        ./config-validate.sh --json
#

set -euo pipefail

# Color codes
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
GRAY='\033[0;37m'
NC='\033[0m' # No Color

# Configuration
CONFIG_HOME="${HOME}/.config"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Options
MODE="full"  # quick, full, verbose, json, strict
VERBOSE=false
JSON_OUTPUT=false
STRICT_MODE=false

# Results
PASS_COUNT=0
FAIL_COUNT=0
WARN_COUNT=0

# ============================================================================
# Helper Functions
# ============================================================================

print_check() {
    local status="$1"
    local category="$2"
    local message="$3"

    case "$status" in
        PASS)
            echo -e "${GREEN}✓${NC} [$category] $message"
            PASS_COUNT=$((PASS_COUNT + 1))
            ;;
        FAIL)
            echo -e "${RED}✗${NC} [$category] $message"
            FAIL_COUNT=$((FAIL_COUNT + 1))
            ;;
        WARN)
            echo -e "${YELLOW}⚠${NC} [$category] $message"
            WARN_COUNT=$((WARN_COUNT + 1))
            ;;
        INFO)
            echo -e "${BLUE}ℹ${NC} [$category] $message"
            ;;
    esac
}

print_recovery() {
    local message="$1"
    echo -e "${GRAY}   → Recovery: $message${NC}"
}

print_section() {
    echo ""
    echo -e "${BLUE}━━━ $1 ━━━${NC}"
}

show_help() {
    cat << 'EOF'
config-validate.sh — Validate ~/.config setup

USAGE:
    ./config-validate.sh [MODE] [OPTIONS]

MODES:
    --quick         30-second health check (critical items only)
    --full          Comprehensive validation (all 7 categories)
    --verbose       Full output with details
    --json          JSON output for scripting
    --strict        Strict mode for CI/CD (fails on warnings)
    --report        Generate validation report

OPTIONS:
    -v              Verbose output
    -h, --help      Show this help message

EXAMPLES:
    ./config-validate.sh --quick      # Fast health check
    ./config-validate.sh --full       # Comprehensive
    ./config-validate.sh --json       # Parse output
    ./config-validate.sh --strict     # For CI/CD

VALIDATION CATEGORIES:
    1. Directory Access & Permissions
    2. Subdirectory Structure
    3. File Integrity & Readability
    4. Configuration Format (YAML, JSON, TOML)
    5. Backup & Git Status
    6. Metadata Consistency
    7. Disk Usage & Cache

Exit Codes:
    0 = All passed
    1 = Failures detected
    2 = Warnings in strict mode

EOF
}

# ============================================================================
# Validation Categories
# ============================================================================

# Category 1: Directory Access & Permissions
validate_directory_access() {
    print_section "1. Directory Access & Permissions"

    # Check if ~/.config exists
    if [ -d "$CONFIG_HOME" ]; then
        print_check "PASS" "DIR" "~/.config directory exists"
    else
        print_check "FAIL" "DIR" "~/.config directory not found"
        print_recovery "Run: mkdir -p ~/.config"
        return 1
    fi

    # Check if readable
    if [ -r "$CONFIG_HOME" ]; then
        print_check "PASS" "PERMS" "~/.config is readable"
    else
        print_check "FAIL" "PERMS" "~/.config is not readable"
        print_recovery "Run: chmod u+r ~/.config"
        return 1
    fi

    # Check if writable (for new files)
    if [ -w "$CONFIG_HOME" ]; then
        print_check "PASS" "PERMS" "~/.config is writable"
    else
        print_check "WARN" "PERMS" "~/.config is not writable"
        print_recovery "Run: chmod u+w ~/.config"
    fi

    # Check ownership
    local owner=$(stat -f '%Su' "$CONFIG_HOME" 2>/dev/null || stat -c '%U' "$CONFIG_HOME" 2>/dev/null)
    local current_user=$(whoami)

    if [ "$owner" = "$current_user" ]; then
        print_check "PASS" "OWNER" "~/.config owned by $current_user"
    else
        print_check "WARN" "OWNER" "~/.config owned by $owner, not $current_user"
        print_recovery "Run: chown -R $(whoami) ~/.config"
    fi
}

# Category 2: Subdirectory Structure
validate_structure() {
    print_section "2. Subdirectory Structure"

    local required_dirs=("zsh" "scripts")

    for dir in "${required_dirs[@]}"; do
        if [ -d "$CONFIG_HOME/$dir" ]; then
            print_check "PASS" "STRUCT" "$dir/ exists"
        else
            print_check "FAIL" "STRUCT" "$dir/ missing"
            print_recovery "Run: mkdir -p ~/.config/$dir"
        fi
    done

    # Check for zsh subdirectories
    local zsh_subdirs=("functions" "aliases" "completions" "plugins")

    for subdir in "${zsh_subdirs[@]}"; do
        if [ -d "$CONFIG_HOME/zsh/$subdir" ] || [ -f "$CONFIG_HOME/zsh/$subdir.zsh" ]; then
            print_check "PASS" "STRUCT" "zsh/$subdir exists"
        else
            print_check "WARN" "STRUCT" "zsh/$subdir not found (optional)"
        fi
    done
}

# Category 3: File Integrity & Readability
validate_file_integrity() {
    print_section "3. File Integrity & Readability"

    # Critical files
    local critical_files=(
        "zsh/00-env.zsh"
        ".zshrc"
    )

    for file in "${critical_files[@]}"; do
        local filepath
        if [[ "$file" == ".zshrc" ]]; then
            filepath="$HOME/$file"
        else
            filepath="$CONFIG_HOME/$file"
        fi

        if [ -r "$filepath" ]; then
            print_check "PASS" "FILE" "$file is readable"

            # Check file size (should not be empty)
            local size=$(stat -f%z "$filepath" 2>/dev/null || stat -c%s "$filepath" 2>/dev/null)
            if [ "$size" -gt 0 ]; then
                print_check "PASS" "FILE" "$file is not empty ($size bytes)"
            else
                print_check "FAIL" "FILE" "$file is empty"
            fi
        else
            print_check "FAIL" "FILE" "$file is not readable"
            print_recovery "Check file exists: ls -la ${filepath%/*}/"
        fi
    done

    # Check zshrc sources 00-env.zsh
    if [ -r "$HOME/.zshrc" ]; then
        if grep -q "source.*00-env.zsh" "$HOME/.zshrc"; then
            print_check "PASS" "FILE" "~/.zshrc sources 00-env.zsh"
        else
            print_check "FAIL" "FILE" "~/.zshrc doesn't source 00-env.zsh"
            print_recovery "Add to ~/.zshrc: source ~/.config/zsh/00-env.zsh"
        fi
    fi

    # Check script executability
    if [ -x "$CONFIG_HOME/scripts/config-validate.sh" ] || [ -f "$CONFIG_HOME/scripts/config-validate.sh" ]; then
        if [ -x "$CONFIG_HOME/scripts/config-validate.sh" ]; then
            print_check "PASS" "FILE" "scripts/config-validate.sh is executable"
        else
            print_check "WARN" "FILE" "scripts/config-validate.sh not executable"
            print_recovery "Run: chmod +x ~/.config/scripts/*.sh"
        fi
    fi
}

# Category 4: Configuration Format
validate_config_format() {
    print_section "4. Configuration Format"

    # Validate YAML (if available)
    if [ -f "$CONFIG_HOME/config-metadata.yaml" ]; then
        if command -v python3 &> /dev/null; then
            if python3 -c "import yaml; yaml.safe_load(open('$CONFIG_HOME/config-metadata.yaml'))" 2>/dev/null; then
                print_check "PASS" "FORMAT" "config-metadata.yaml is valid YAML"
            else
                print_check "FAIL" "FORMAT" "config-metadata.yaml has syntax errors"
                print_recovery "Check YAML syntax: python3 -m yaml $CONFIG_HOME/config-metadata.yaml"
            fi
        else
            print_check "WARN" "FORMAT" "python3 not available, skipping YAML validation"
        fi
    else
        print_check "WARN" "FORMAT" "config-metadata.yaml not found"
    fi

    # Check for JSON files
    for jsonfile in $(find "$CONFIG_HOME" -name "*.json" -type f 2>/dev/null | head -5); do
        if command -v jq &> /dev/null; then
            if jq empty "$jsonfile" 2>/dev/null; then
                print_check "PASS" "FORMAT" "$(basename $jsonfile) is valid JSON"
            else
                print_check "WARN" "FORMAT" "$(basename $jsonfile) has JSON errors"
            fi
        fi
    done
}

# Category 5: Backup & Git Status
validate_backup_git() {
    print_section "5. Backup & Git Status"

    # Check for backups
    local backup_count=$(find ~ -maxdepth 1 -name ".config.backup.*" -type d 2>/dev/null | wc -l)
    if [ "$backup_count" -gt 0 ]; then
        print_check "PASS" "BACKUP" "$backup_count backup(s) found"
    else
        print_check "WARN" "BACKUP" "No backups found"
        print_recovery "Create backup: cp -r ~/.config ~/.config.backup.$(date +%s)"
    fi

    # Check if in git repo
    if [ -d "$CONFIG_HOME/.git" ]; then
        print_check "PASS" "GIT" "~/.config is a git repository"

        # Check git status
        if cd "$CONFIG_HOME" && git status --porcelain | grep -q .; then
            print_check "WARN" "GIT" "Uncommitted changes in git repo"
            print_recovery "Run: cd ~/.config && git status"
        else
            print_check "PASS" "GIT" "Git repository is clean"
        fi
    else
        print_check "INFO" "GIT" "~/.config is not a git repository"
    fi
}

# Category 6: Metadata Consistency
validate_metadata() {
    print_section "6. Metadata Consistency"

    # Check environment variables
    source "$CONFIG_HOME/zsh/00-env.zsh" 2>/dev/null || true

    local env_vars=("ZSH_CONFIG" "OLLAMA_HOST" "BRAIN2_VAULT")

    for var in "${env_vars[@]}"; do
        local value="${!var:-}"
        if [ -n "$value" ]; then
            print_check "PASS" "META" "$var is set"
        else
            print_check "WARN" "META" "$var is not set"
            print_recovery "Check ~/.config/zsh/00-env.zsh has: export $var=..."
        fi
    done

    # Verify paths
    if [ -n "${BRAIN2_VAULT:-}" ] && [ -d "$BRAIN2_VAULT" ]; then
        print_check "PASS" "META" "BRAIN2_VAULT path exists"
    elif [ -n "${BRAIN2_VAULT:-}" ]; then
        print_check "WARN" "META" "BRAIN2_VAULT path doesn't exist: $BRAIN2_VAULT"
    fi
}

# Category 7: Disk Usage & Cache
validate_disk_usage() {
    print_section "7. Disk Usage & Cache"

    # Total size
    local total_size=$(du -sh "$CONFIG_HOME" 2>/dev/null | awk '{print $1}')
    print_check "INFO" "DISK" "~/.config total size: $total_size"

    # Check for large cache directories
    local cache_size=$(find "$CONFIG_HOME" -type d -name "*cache*" 2>/dev/null | xargs du -sh 2>/dev/null | awk '{sum+=$1} END {print sum}')
    if [ -n "$cache_size" ]; then
        print_check "WARN" "DISK" "Cache directories using space: $cache_size"
        print_recovery "Clean cache: find ~/.config -name '*cache*' -type d -exec rm -rf {} +"
    fi

    # Check zsh_history size
    if [ -f "$CONFIG_HOME/zsh/.zsh_history" ]; then
        local history_size=$(stat -f%z "$CONFIG_HOME/zsh/.zsh_history" 2>/dev/null || stat -c%s "$CONFIG_HOME/zsh/.zsh_history" 2>/dev/null)
        if [ "$history_size" -gt 10485760 ]; then  # 10MB
            print_check "WARN" "DISK" "zsh_history is large: $(numfmt --to=iec-i --suffix=B $history_size 2>/dev/null || echo $history_size bytes)"
            print_recovery "Trim history: truncate -s 0 ~/.config/zsh/.zsh_history"
        else
            print_check "PASS" "DISK" "zsh_history size is reasonable"
        fi
    fi

    # Check for auto-generated files that shouldn't be synced
    local zcompdump_count=$(find "$CONFIG_HOME" -name ".zcompdump*" 2>/dev/null | wc -l)
    if [ "$zcompdump_count" -gt 0 ]; then
        print_check "INFO" "DISK" ".zcompdump* files found ($zcompdump_count)"
        print_recovery "These are auto-generated and can be deleted: rm ~/.config/zsh/.zcompdump*"
    fi
}

# ============================================================================
# Output Formatters
# ============================================================================

print_summary() {
    echo ""
    echo -e "${BLUE}━━━ Summary ━━━${NC}"
    echo -e "  ${GREEN}✓ Passed: $PASS_COUNT${NC}"
    echo -e "  ${YELLOW}⚠ Warnings: $WARN_COUNT${NC}"
    echo -e "  ${RED}✗ Failed: $FAIL_COUNT${NC}"
    echo ""
}

print_json_summary() {
    cat << EOF
{
  "summary": {
    "passed": $PASS_COUNT,
    "warnings": $WARN_COUNT,
    "failed": $FAIL_COUNT,
    "timestamp": "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  }
}
EOF
}

# ============================================================================
# Main Script
# ============================================================================

main() {
    # Parse arguments
    while [ $# -gt 0 ]; do
        case "$1" in
            --quick)
                MODE="quick"
                ;;
            --full)
                MODE="full"
                ;;
            --verbose)
                MODE="verbose"
                VERBOSE=true
                ;;
            --json)
                MODE="json"
                JSON_OUTPUT=true
                ;;
            --strict)
                MODE="strict"
                STRICT_MODE=true
                ;;
            --report)
                MODE="report"
                ;;
            -v)
                VERBOSE=true
                ;;
            -h|--help)
                show_help
                exit 0
                ;;
            *)
                echo "Unknown option: $1"
                show_help
                exit 1
                ;;
        esac
        shift
    done

    # Check if ~/.config exists
    if [ ! -d "$CONFIG_HOME" ]; then
        print_check "FAIL" "INIT" "~/.config not found"
        exit 1
    fi

    # Run validation
    case "$MODE" in
        quick)
            echo "Quick validation (critical checks only)..."
            validate_directory_access
            validate_file_integrity
            ;;
        full|verbose)
            validate_directory_access
            validate_structure
            validate_file_integrity
            validate_config_format
            validate_backup_git
            validate_metadata
            validate_disk_usage
            ;;
        json)
            validate_directory_access > /dev/null 2>&1
            validate_structure > /dev/null 2>&1
            validate_file_integrity > /dev/null 2>&1
            print_json_summary
            exit 0
            ;;
        strict)
            STRICT_MODE=true
            validate_directory_access
            validate_structure
            validate_file_integrity
            validate_config_format
            validate_backup_git
            validate_metadata
            validate_disk_usage
            ;;
    esac

    # Print summary
    if [ "$JSON_OUTPUT" = false ]; then
        print_summary
    fi

    # Exit with appropriate code
    if [ $FAIL_COUNT -gt 0 ]; then
        exit 1
    elif [ $WARN_COUNT -gt 0 ] && [ "$STRICT_MODE" = true ]; then
        exit 2
    else
        exit 0
    fi
}

# Run main script
main "$@"
