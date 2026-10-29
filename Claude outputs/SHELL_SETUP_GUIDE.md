# Shell Configuration Setup Guide

Complete interactive shell configuration system for zsh with environment variables, aliases, custom functions, and an interactive reference browser.

## 📦 What's Deployed

Your shell configuration is now fully set up with the following structure:

```
~/.config/
├── zsh/
│   ├── 00-env.zsh              (2.9K) Environment variables & PATH setup
│   ├── aliases.zsh              (1.8K) 15 command aliases
│   ├── functions.zsh            (4.5K) 6 custom functions
│   ├── options.zsh              (3.8K) Zsh shell options & behavior
│   ├── .zsh_history             (history file location)
│   └── .env.local               (optional: machine-specific config)
├── show-config-function.zsh     (9.2K) Interactive config browser (zsh function)
├── show-config.sh               (11K)  Standalone config browser (bash script)
├── config-reference.yaml        (12K)  Master metadata for all config items
└── docs/
    ├── SHELL_BOOT.md            (404 lines) Shell boot process explanation
    ├── REFERENCE.md             (auto-generated markdown reference)
    └── scripts/
        └── show-config.sh       (standalone executable)

~/.zshrc (5.2K)                 Main orchestration file
```

## 🚀 Quick Start

### 1. Reload Your Shell

Open a new terminal or run:
```bash
source ~/.zshrc
```

You should see your shell load successfully without errors.

### 2. Test the Setup

Try the interactive config browser:
```bash
show-config              # Interactive browser (with fzf if available)
show-config env          # List all environment variables
show-config alias        # List all aliases
show-config function     # List all custom functions
show-config alias git    # Search for git-related aliases
show-config --help       # Show help
```

### 3. Verify Environment Variables

```bash
echo $OLLAMA_HOST        # Should output: http://localhost:11434
echo $BRAIN2_VAULT       # Should output: ~/vault
echo $ZSH_CONFIG         # Should output: ~/.config
```

## 📖 What's Configured

### Environment Variables (6 total)

| Name | Value | Purpose |
|------|-------|---------|
| `ZSH_CONFIG` | `$HOME/.config` | Root for all zsh config files |
| `OLLAMA_HOST` | `http://localhost:11434` | Ollama inference server location |
| `BRAIN2_VAULT` | `$HOME/vault` | Knowledge vault path |
| `ANTHROPIC_API_KEY` | *in ~/.zshrc.local* | Claude API key (NOT in git) |
| `PATH` | *extended with Homebrew, Cargo, Python venv* | Executable search path |
| `LANG/LC_ALL` | `en_US.UTF-8` | Locale and encoding |

### Command Aliases (15 total)

**Navigation:**
- `l` → `ls -lah` (list with hidden files)
- `ll` → `ls -lh` (list visible files)
- `tree` → `eza --tree` (tree view)
- `cdc` → `cd ~/.config` (jump to config)
- `cdh` → `cd ~/Codehome` (jump to monorepo)

**Git:**
- `gs` → `git status`
- `ga` → `git add`
- `gc` → `git commit -m`
- `gl` → `git log --oneline`
- `gp` → `git push origin`
- `gpull` → `git pull origin`

**Development:**
- `vi` → `nvim` (open Neovim)
- `reload` → `source ~/.zshrc` (reload config)

**Utilities:**
- `cls` → `clear` (clear screen)
- `grep` → `grep --color=auto` (colored grep)

### Custom Functions (6 total)

**System Management:**
- `osa-restart [service]` — Restart AgenticOS services (ollama, brain2, sidecar)

**Navigation:**
- `cd-codehome [project]` — Navigate to Codehome project with fuzzy search

**Customization:**
- `switch-prompt [p10k|ohmyposh]` — Switch between Powerlevel10k and Oh My Posh

**Debugging:**
- `preview-var VARIABLE_NAME` — Show what a variable or command resolves to
- `git-status-all [path]` — Check git status in all local repos

### Shell Options

The configuration sets up 30+ zsh options for:
- **History:** Deduplication, sharing between sessions, verification
- **Navigation:** Auto-cd, variable expansion, extended globs
- **Completion:** Smart completion, cycling through matches
- **Behavior:** No beep, vim-style keybindings, comment support
- **Key bindings:** Vi mode + useful Emacs bindings (Ctrl-A, Ctrl-E, Ctrl-R, etc.)

## 🔄 Boot Sequence

The shell initialization happens in this critical order (see SHELL_BOOT.md for details):

```
1. T+0ms     → Shell spawns (zsh -l)
2. T+100ms   → 00-env.zsh sourced (EXPORTS variables)
3. T+500ms   → Prompt ready, LaunchAgents wake up (CRITICAL WINDOW)
4. T+500ms   → LaunchAgents query parent environment
5. T+500ms   → LaunchAgents inherit OLLAMA_HOST, BRAIN2_VAULT, etc.
6. T+2000ms  → Ollama service starts
7. T+2500ms  → Brain2 service starts
8. T+3500ms  → Sidecar service starts
9. T+5000ms  → System fully ready
```

**Key insight:** Everything depends on the T+500ms window. If `00-env.zsh` doesn't finish sourcing before LaunchAgents wake, services start with an empty environment and fail silently.

## 🎯 Interactive Config Browser

### With fzf (Recommended)

If you have fzf installed (`brew install fzf`):
```bash
show-config                    # Full interactive browser
```

Features:
- **Horizontal split layout**: Search at top, preview at bottom
- **Fuzzy filtering**: Type to search across all config items
- **Multi-select**: Select multiple items with Tab
- **Type prefixes**: `env:`, `alias:`, `function:` for filtering by type

### Without fzf

The browser falls back to simple text display:
```bash
show-config env                # Show all environment variables
show-config alias              # Show all aliases
show-config function           # Show all functions
```

### Export to Markdown

Generate a static reference document:
```bash
show-config --export
```

Creates `~/.config/docs/REFERENCE.md` with all configuration items in table format.

## 🔧 Customization

### Machine-Specific Configuration

For any machine-specific setup that shouldn't be in git, create:
```bash
~/.zshrc.local
```

This file is sourced automatically at the end of ~/.zshrc. Use it for:
- Local API keys: `export ANTHROPIC_API_KEY="sk-..."`
- Local paths: `export MY_PROJECT_PATH="/path/to/project"`
- Machine-specific functions
- Local aliases

### Custom Aliases

Add more aliases to `~/.config/zsh/aliases.zsh`:
```bash
alias myalias='actual command'
```

Then reload: `reload`

### Custom Functions

Add more functions to `~/.config/zsh/functions.zsh`, then reload.

### Environment Variables

Add more variables to `~/.config/zsh/00-env.zsh`, then reload.

### Shell Options

Adjust shell behavior in `~/.config/zsh/options.zsh`.

## 📝 Metadata and Documentation

All configuration items are documented in `~/.config/config-reference.yaml` with:
- **name:** The actual name (e.g., `OLLAMA_HOST`)
- **value:** Current/default value
- **type:** Variable type (path, url, credential, etc.)
- **source:** Where it comes from
- **description:** What it does
- **used_by:** Which services/tools use it
- **examples:** Usage examples
- **notes:** Important information
- **related:** Links to related config items

This metadata powers the interactive `show-config` browser.

## 🐛 Debugging

### Enable Debug Output

Show what configuration files were loaded:
```bash
DEBUG_ZSH=1 zsh -i
```

You'll see:
```
✓ Zsh configuration loaded from ~/.config/zsh/
  - Environment: 00-env.zsh
  - Options: options.zsh
  - Aliases: aliases.zsh
  - Functions: functions.zsh
  - Config Browser: show-config
```

### Check Environment

```bash
preview-var OLLAMA_HOST        # Show what OLLAMA_HOST is set to
preview-var PATH               # Show all paths
preview-var ls                 # Show what 'ls' command resolves to
```

### Verify Critical Variables

```bash
[[ -n "$OLLAMA_HOST" ]] && echo "✓ OLLAMA_HOST set" || echo "✗ OLLAMA_HOST not set"
[[ -n "$BRAIN2_VAULT" ]] && echo "✓ BRAIN2_VAULT set" || echo "✗ BRAIN2_VAULT not set"
```

### Test Aliases

```bash
alias gs                       # Should show: git status
gs --help                      # Should show git help
```

### Test Functions

```bash
show-config function           # List all functions
cd-codehome                    # List all Codehome projects
git-status-all ~              # Check git status in your home
```

## 🔗 Related Documentation

- **SHELL_BOOT.md** — Detailed explanation of the shell boot timeline and LaunchAgent environment inheritance
- **shell_boot_diagram.html** — Visual timeline of the boot sequence from T+0 to T+5 seconds
- **config-reference.yaml** — Complete metadata for all configuration items
- **REFERENCE.md** — Auto-generated markdown reference (create with `show-config --export`)

## ✅ Verification Checklist

- [ ] New shell opens without errors
- [ ] `show-config` displays configuration items
- [ ] `show-config env` lists environment variables
- [ ] `echo $OLLAMA_HOST` shows `http://localhost:11434`
- [ ] `gs` alias works (shows git status)
- [ ] `cd-codehome` lists Codehome projects
- [ ] `preview-var PATH` shows extended PATH with Homebrew/Cargo
- [ ] Powerlevel10k or custom prompt displays correctly
- [ ] History is working (up arrow shows previous commands)
- [ ] LaunchAgents inherit environment variables at boot

## 🚨 Troubleshooting

### Shell won't load
```bash
zsh -n ~/.zshrc              # Check for syntax errors
zsh -x ~/.zshrc              # Debug step-by-step
```

### show-config not found
```bash
source ~/.config/show-config-function.zsh
show-config --help
```

### Environment variables not set
```bash
source ~/.config/zsh/00-env.zsh
echo $OLLAMA_HOST
```

### Aliases not working
```bash
reload                       # Reload configuration
alias gs                     # Check if alias is set
```

## 📚 File Sizes

- 00-env.zsh: 2.9K
- aliases.zsh: 1.8K
- functions.zsh: 4.5K
- options.zsh: 3.8K
- ~/.zshrc: 5.2K
- show-config-function.zsh: 9.2K
- show-config.sh: 11K
- config-reference.yaml: 12K
- SHELL_BOOT.md: 10K
- **Total: ~59KB** (small, efficient, minimal dependencies)

## 🎓 Next Steps

1. **Reload your shell** and verify everything works
2. **Run `show-config`** to explore the interactive browser
3. **Add custom aliases** in `~/.config/zsh/aliases.zsh`
4. **Add custom functions** in `~/.config/zsh/functions.zsh`
5. **Create `~/.zshrc.local`** for machine-specific config
6. **Set up your prompt** (Powerlevel10k or Oh My Posh in ~/.zshrc)
7. **Read SHELL_BOOT.md** to understand the boot sequence

---

**Created:** 2026-10-04  
**Configuration System:** Complete interactive shell reference with aliases, functions, environment variables, and metadata-driven documentation.
