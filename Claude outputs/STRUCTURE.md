# STRUCTURE.md — ~/.config Directory Reference

**Purpose:** Complete map of your ~/.config directory structure, what lives where, and what to sync across machines.

---

## Full Directory Tree

```
~/.config/
├── zsh/                              # Shell configuration
│   ├── 00-env.zsh                   # CRITICAL: Environment variables
│   ├── functions/                    # Custom shell functions
│   │   ├── osa-functions.zsh
│   │   ├── navigation-functions.zsh
│   │   └── utility-functions.zsh
│   ├── aliases/                      # Command aliases (40+)
│   │   ├── system-aliases.zsh
│   │   ├── git-aliases.zsh
│   │   └── dev-aliases.zsh
│   ├── completions/                  # Tab completion scripts
│   │   ├── custom-completions.zsh
│   │   └── plugin-completions.zsh
│   ├── plugins/                      # Plugin configuration
│   │   ├── oh-my-zsh.zsh
│   │   ├── fzf-config.zsh
│   │   └── prompt-plugins.zsh
│   ├── options.zsh                   # Zsh options and behaviors
│   ├── .zsh_history                  # Command history (auto-generated)
│   ├── .zcompdump*                   # Completion cache (auto-generated)
│   └── .zwc files                    # Compiled zsh files (optional)
│
├── scripts/                           # Automation and utility scripts
│   ├── config-sync.sh                # Sync to other machines
│   ├── config-validate.sh            # Validation framework
│   ├── health-check.sh               # System health diagnostics
│   └── startup-profile.sh            # Startup performance analysis
│
├── nvim/                              # Neovim configuration (if used)
│   ├── init.lua
│   ├── lua/
│   └── plugin/
│
├── git/                               # Git configuration
│   ├── config
│   ├── ignore
│   └── attributes
│
├── libreoffice/                       # LibreOffice settings (app-managed)
│   └── 4/user/
│
├── dev-tools/                         # Development tool configs
│   ├── node/
│   ├── python/
│   └── rust/
│
├── ssh/                               # SSH configuration
│   ├── config
│   └── authorized_keys
│
├── docker/                            # Docker configuration
│   └── config.json
│
├── oh-my-zsh/                         # Oh-My-Zsh installation
│   ├── themes/powerlevel10k/
│   ├── plugins/
│   └── custom/
│       └── plugins/agentic-os/
│
├── ohmyposh/                          # Oh My Posh configuration
│   ├── theme.json
│   └── themes/
│
├── CONFIG.md                          # Master index (documentation)
├── BOOTSTRAP.md                       # Setup guide (documentation)
├── ZSH_GUIDE.md                       # Zsh details (documentation)
├── STRUCTURE.md                       # This file (documentation)
├── DEPENDENCIES.md                    # System dependencies (documentation)
├── INIT_SEQUENCE.md                   # Boot timeline (documentation)
├── TROUBLESHOOTING.md                 # Issue resolution (documentation)
├── QUICK-START.md                     # Quick health checks (Phase 1)
├── UNKNOWN-AUDIT.md                   # Directory cleanup (Phase 1)
└── config-metadata.yaml               # Machine-readable metadata
```

---

## Directory Categories & Ownership

### Core Shell Configuration (Hand-Maintained)
| Path | Purpose | Size | Type | Sync? |
|------|---------|------|------|-------|
| `zsh/00-env.zsh` | Environment variables | ~2KB | Hand-maintained | ✓ YES |
| `zsh/functions/` | Custom functions | ~5KB | Hand-maintained | ✓ YES |
| `zsh/aliases/` | Command aliases | ~8KB | Hand-maintained | ✓ YES |
| `zsh/completions/` | Tab completions | ~3KB | Hand-maintained | ✓ YES |
| `zsh/options.zsh` | Zsh options | ~2KB | Hand-maintained | ✓ YES |
| `zsh/plugins/` | Plugin config | ~3KB | Hand-maintained | ✓ YES |

### Auto-Generated Files (Don't Sync)
| Path | Purpose | Syncing | Notes |
|------|---------|---------|-------|
| `zsh/.zsh_history` | Command history | ✗ NO | Machine-specific |
| `zsh/.zcompdump*` | Completion cache | ✗ NO | Regenerates automatically |
| `zsh/.zwc files` | Compiled zsh | ✗ NO | Optional optimization |
| `libreoffice/` | App cache/settings | ✗ NO | App-managed, personal |

### Application-Managed (Keep, Don't Sync)
| Path | Purpose | Ownership | Notes |
|------|---------|-----------|-------|
| `nvim/` | Neovim config | Hand-maintained | Include in sync |
| `git/` | Git config | Hand-maintained | Include in sync |
| `oh-my-zsh/` | Oh-My-Zsh | Partially managed | Only sync `custom/` |
| `ohmyposh/` | Oh My Posh | Hand-maintained | Include in sync |

### Tool-Specific Configs (Include in Sync)
| Path | Tool | Ownership | Sensitivity |
|------|------|-----------|-------------|
| `docker/config.json` | Docker | Hand-maintained | Contains credentials (be careful) |
| `ssh/config` | SSH | Hand-maintained | Contains host configurations |
| `dev-tools/` | Various | Hand-maintained | Project-specific |

---

## File Ownership Matrix

```
Hand-Maintained (always sync)
├── zsh/00-env.zsh                ← CRITICAL
├── zsh/functions.zsh
├── zsh/aliases.zsh
├── zsh/options.zsh
├── zsh/completions/
├── zsh/plugins/
├── nvim/
├── git/
├── ohmyposh/
├── scripts/*.sh
└── *.md files

Auto-Generated (ignore for sync)
├── zsh/.zsh_history             ← Machine-specific
├── zsh/.zcompdump*              ← Regenerates
├── zsh/.zwc files               ← Optional optimization
└── zsh/sessions/                ← Session-specific

App-Managed (sync selectively)
├── libreoffice/                 ✗ Ignore entirely
├── oh-my-zsh/custom/            ✓ Sync only custom/
└── oh-my-zsh/plugins/           ? Sync only if custom
```

---

## Sync Policy (What to Include/Exclude)

### ✓ INCLUDE in Sync

```bash
# Core shell configuration
zsh/00-env.zsh
zsh/functions.zsh
zsh/aliases.zsh
zsh/options.zsh
zsh/completions/
zsh/plugins/

# Scripts and automation
scripts/config-sync.sh
scripts/config-validate.sh
scripts/health-check.sh

# Documentation
*.md
config-metadata.yaml

# Development tools
nvim/
git/
ohmyposh/
dev-tools/
ssh/config

# Custom oh-my-zsh
oh-my-zsh/custom/
```

### ✗ EXCLUDE from Sync

```bash
# Auto-generated
zsh/.zsh_history
zsh/.zcompdump*
zsh/.zwc

# App-generated
libreoffice/
*.cache/
*session*

# Machine-specific
ssh/authorized_keys
docker/config.json (if contains credentials)

# Node modules and dependencies
*/node_modules/
*/venv/
```

### .gitignore Template

If you store ~/.config in git:

```bash
# Auto-generated files
zsh/.zsh_history
zsh/.zcompdump*
zsh/.zwc
.DS_Store

# App-managed
libreoffice/
**/.cache/
**/*session*

# Machine-specific
.machine-id
local-env.zsh
custom-*.zsh

# Sensitive files
ssh/authorized_keys
docker/config.json
.env

# IDE and editor cache
.vscode/
.idea/
*.swp
*.swo
*~
```

---

## Subdirectory Details

### `zsh/` — Shell Configuration Root
- **Purpose:** All zsh configuration and initialization files
- **Critical file:** `00-env.zsh` (if broken, everything fails silently)
- **Load order:** 00-env.zsh → functions → options → aliases → plugins
- **Ownership:** All hand-maintained except .zsh_history, .zcompdump*
- **Size:** ~25KB of configuration
- **Sync:** ✓ Include everything except auto-generated files

### `scripts/` — Automation & Tools
- **Purpose:** Standalone bash scripts for sync, validation, health checks
- **Contents:**
  - `config-sync.sh` — Multi-method configuration sync (rsync, symlink, git)
  - `config-validate.sh` — Comprehensive validation framework
  - `health-check.sh` — System diagnostics and boot validation
  - `startup-profile.sh` — Performance analysis of shell startup
- **Ownership:** Hand-maintained, production-ready
- **Sync:** ✓ Include all scripts

### `nvim/` — Neovim Configuration
- **Purpose:** Neovim editor configuration (if using Neovim)
- **Structure:** init.lua, lua/, plugin/
- **Ownership:** Hand-maintained
- **Sync:** ✓ Include in sync if Neovim is part of your setup

### `git/` — Git Configuration
- **Purpose:** Git settings, aliases, ignore patterns
- **Contents:** config, ignore, attributes
- **Ownership:** Hand-maintained
- **Sensitivity:** Low to medium (contains repo paths)
- **Sync:** ✓ Include in sync

### `oh-my-zsh/` — Oh-My-Zsh Installation
- **Purpose:** Framework for zsh plugin management
- **Structure:** themes/, plugins/, custom/
- **Ownership:** Partially managed by oh-my-zsh installer
- **Sync:** ⚠ Sync only `custom/` subdirectory
- **Note:** Main oh-my-zsh can be reinstalled with `git clone`, but custom plugins should be synced

### `ohmyposh/` — Oh My Posh Prompt
- **Purpose:** Cross-platform prompt engine configuration
- **Contents:** theme.json, themes/
- **Ownership:** Hand-maintained theme files
- **Sync:** ✓ Include in sync

### `dev-tools/` — Development Tool Configurations
- **Purpose:** Language-specific and tool configs
- **Subdirs:** node/, python/, rust/, etc.
- **Ownership:** Mix of hand-maintained and tool-generated
- **Sync:** ✓ Include, but be selective about auto-generated files

### `ssh/` — SSH Configuration
- **Purpose:** SSH client and key configuration
- **Contents:** config (hand-maintained), authorized_keys (machine-specific)
- **Ownership:** Hand-maintained
- **Sensitivity:** Medium (contains host information)
- **Sync:** ⚠ Sync `config` file only, not `authorized_keys`
- **Security:** config can be synced, keys should remain machine-specific

### `docker/` — Docker Configuration
- **Purpose:** Docker client settings
- **Contents:** config.json
- **Ownership:** Hand-maintained
- **Sensitivity:** High (may contain authentication tokens)
- **Sync:** ⚠ Only if no credentials in config.json
- **Security:** Be careful syncing this file

### `libreoffice/` — LibreOffice Settings
- **Purpose:** LibreOffice application settings
- **Ownership:** App-managed
- **Size:** Varies, can be large
- **Sync:** ✗ Do NOT sync
- **Reason:** Personal preferences, app-specific, regenerates automatically

---

## Customization Points

### Adding New Aliases
1. Create file: `zsh/aliases/my-aliases.zsh`
2. Source in `zsh/plugins.zsh`:
   ```bash
   source ~/.config/zsh/aliases/my-aliases.zsh
   ```
3. Reload: `source ~/.zshrc`

### Adding New Functions
1. Create file: `zsh/functions/my-functions.zsh`
2. Source in `zsh/plugins.zsh`:
   ```bash
   source ~/.config/zsh/functions/my-functions.zsh
   ```

### Adding New Environment Variables
1. Edit: `zsh/00-env.zsh`
2. Add: `export MY_VAR="value"`
3. Note: Must source before LaunchAgents start (T+500ms)

### Machine-Specific Overrides
1. Create: `zsh/local-env.zsh` (in .gitignore)
2. Source in `~/.zshrc` after 00-env.zsh:
   ```bash
   [ -r ~/.config/zsh/local-env.zsh ] && source ~/.config/zsh/local-env.zsh
   ```
3. Use for machine-specific paths, credentials, overrides

---

## Guidelines for Extension

### ✓ DO
- Add new files in logical subdirectories (zsh/functions/, zsh/aliases/, etc.)
- Use the `custom/` directory in oh-my-zsh for additional plugins
- Create `local-env.zsh` for machine-specific overrides
- Document new additions in comments
- Keep files focused on one purpose

### ✗ DON'T
- Add large binaries or cache files to ~/.config
- Store credentials in synced files (use local-env.zsh)
- Modify oh-my-zsh core files (sync only custom/)
- Commit auto-generated files to version control
- Break the 00-env.zsh → LaunchAgent dependency chain

---

## Phase 1 Cleanup Reference

See `UNKNOWN-AUDIT.md` for experimental directories that can be safely removed during Phase 2 consolidation.

---

## Quick Reference: Sync Checklist

Before syncing to another machine:

- ✓ zsh/00-env.zsh (CRITICAL)
- ✓ zsh/functions/
- ✓ zsh/aliases/
- ✓ zsh/options.zsh
- ✓ zsh/completions/
- ✓ zsh/plugins/
- ✓ scripts/
- ✓ nvim/
- ✓ git/
- ✓ ohmyposh/
- ✗ zsh/.zsh_history
- ✗ zsh/.zcompdump*
- ✗ libreoffice/
- ⚠ ssh/config (yes), ssh/authorized_keys (no)
- ⚠ docker/config.json (only if no credentials)

---

## Related Documentation

- [CONFIG.md](CONFIG.md) — Master index
- [BOOTSTRAP.md](BOOTSTRAP.md) — Setup guide
- [ZSH_GUIDE.md](ZSH_GUIDE.md) — Zsh configuration details
- [DEPENDENCIES.md](DEPENDENCIES.md) — System dependency chain
- [INIT_SEQUENCE.md](INIT_SEQUENCE.md) — Boot timeline

---

**Designed as a reusable template for macOS-arm64.**
