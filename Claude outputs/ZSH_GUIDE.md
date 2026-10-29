# ZSH_GUIDE.md — Zsh Configuration Details

**Purpose:** Complete guide to your zsh setup, shell initialization, and customization.

---

## Overview

Your zsh configuration is split across multiple files in a logical initialization sequence:

- `~/.zshrc` — Main entry point, sources environment and loads plugins
- `~/.config/zsh/00-env.zsh` — **CRITICAL** environment variables (ZSH_CONFIG, OLLAMA_HOST, BRAIN2_VAULT, etc.)
- `~/.config/zsh/functions.zsh` — Custom shell functions
- `~/.config/zsh/options.zsh` — Zsh options and behaviors
- `~/.config/zsh/aliases.zsh` — Command aliases and shortcuts
- `~/.config/zsh/plugins.zsh` — Plugin configuration (oh-my-zsh, fzf-tab, etc.)

**Total initialization time:** ~500ms from shell start to fully functional shell

---

## ~/.zshrc Architecture

Your `~/.zshrc` is the master entry point. Key responsibilities:

1. **Source 00-env.zsh FIRST** (before anything else)
   ```bash
   # This must be the first non-comment line
   source ~/.config/zsh/00-env.zsh
   ```
   
2. **Set ZSH_CONFIG variable** (used throughout the system)
   ```bash
   export ZSH_CONFIG="$HOME/.config/zsh"
   ```

3. **Load oh-my-zsh** (if used)
   ```bash
   export ZSH="$HOME/.oh-my-zsh"
   source $ZSH/oh-my-zsh.sh
   ```

4. **Source all config files**
   ```bash
   for file in $ZSH_CONFIG/{functions,options,aliases,plugins}.zsh; do
     [ -r "$file" ] && source "$file"
   done
   ```

5. **Initialize shell prompt** (Powerlevel10k or Oh My Posh)
   ```bash
   [[ ! -f ~/.p10k.zsh ]] || source ~/.p10k.zsh
   ```

---

## Initialization Load Order (T+0 to T+500ms)

| Time | Phase | File | What Happens |
|------|-------|------|--------------|
| T+0ms | Shell spawn | ~/.zshrc | Zsh process starts |
| T+10ms | Env init | 00-env.zsh | PATH, OLLAMA_HOST, BRAIN2_VAULT set |
| T+50ms | Oh-My-Zsh | oh-my-zsh.sh | Plugins and frameworks load |
| T+100ms | Functions | functions.zsh | Custom shell functions available |
| T+150ms | Options | options.zsh | Zsh behavior configured |
| T+200ms | Aliases | aliases.zsh | Command shortcuts active |
| T+300ms | Plugins | plugins.zsh | Prompt and completion plugins |
| T+400ms | Prompt | .p10k.zsh or omp | Shell prompt initialized |
| T+500ms | Ready | — | Shell fully functional, env vars available to LaunchAgents |

---

## ~/.config/zsh/ Directory Structure

```
~/.config/zsh/
├── 00-env.zsh          # CRITICAL: Environment variables
├── functions.zsh       # Custom shell functions
├── options.zsh         # Zsh configuration options
├── aliases.zsh         # Command aliases (40+)
├── plugins.zsh         # Plugin configuration
├── .zsh_history        # Command history file
├── .zcompdump*         # Completion cache (auto-generated)
└── .zwc files          # Compiled zsh files (optional optimization)
```

---

## 00-env.zsh — The Critical File

**This file is CRITICAL.** If it breaks, everything downstream breaks silently.

### What It Sets

**PATH Extensions** (in order):
1. `/opt/homebrew/bin` — Homebrew (arm64 Mac)
2. `/usr/local/bin` — Local binaries
3. `~/.cargo/bin` — Rust
4. `~/go/bin` — Go
5. `~/.venv/bin` — Python venv (when active)
6. `/opt/local/bin` — MacPorts
7. `/usr/bin` — System utilities

**Environment Variables:**
- `ZSH_CONFIG` — Root config directory (critical for scripts)
- `OLLAMA_HOST` — Ollama API endpoint (default: http://localhost:11434)
- `BRAIN2_VAULT` — Brain2 knowledge vault path
- `ANTHROPIC_API_KEY` — API credentials
- `HUB_MYSQL_PASS` — MySQL password
- `CODEHOME_BASE` — Codehome monorepo root
- Other tool-specific variables

**Database Configuration:**
- MySQL hostname, port, credentials
- PostgreSQL settings (if used)

### Critical Timing

This file must be sourced **BEFORE T+500ms** so environment variables are available to:
- LaunchAgents (inherit at T+500-2000ms)
- Services (Ollama, Brain2, sidecar)
- Subsequent shells

**If this file is broken:**
- Shell still works (zshrc continues)
- LaunchAgents don't inherit env → services fail silently
- No warning messages

---

## Custom Functions

Located in `~/.config/zsh/functions.zsh`. Key functions:

**System Control:**
- `osa-restart` — Restart AgenticOS services
- `switch-prompt` — Toggle between Powerlevel10k and Oh My Posh

**Development:**
- `cd-codehome` — Jump to ~/Codehome
- `cd-agentic` — Jump to AgenticOS project
- `preview-var <name>` — Display variable value

**Shell Utilities:**
- Custom completion functions
- Preexec hooks for command timing
- Prompt rendering helpers

---

## Command Aliases (40+)

**Navigation:**
- `cdhome` → `cd ~`
- `cdconfig` → `cd ~/.config`
- `cdcodehome` → `cd ~/Codehome`
- `cdagentic` → `cd ~/Codehome/AgenticOS`

**Modern CLI Replacements:**
- `ls` → `eza` (with colors, icons)
- `cat` → `bat` (with syntax highlighting)
- `grep` → `rg` (ripgrep)
- `find` → `fd` (faster, simpler)

**Git Shortcuts:**
- `gs` → `git status`
- `ga` → `git add`
- `gc` → `git commit`
- `gp` → `git push`
- `gl` → `git log`

**AgenticOS Control:**
- `osa` → `cd ~/Codehome/AgenticOS && ./run.sh`
- `osa-restart` → Restart services

---

## Options Configuration

Located in `~/.config/zsh/options.zsh`. Key settings:

**History:**
- Save 100,000 commands
- Deduplicate history
- Share history between sessions

**Navigation:**
- Auto CD to directories
- Correct command typos
- Use case-insensitive globbing

**Completion:**
- Menu completion (press Tab multiple times)
- Partial word completion
- Case-insensitive matching

**Safety:**
- Confirm before removing files (rm, mv)
- No accidental overwrite (>)
- Verify glob patterns

---

## Prompt System

### Dual-Prompt Setup

You have two prompt frameworks installed:

**Powerlevel10k:**
- Installed at `~/.oh-my-zsh/themes/powerlevel10k/`
- Configuration at `~/.p10k.zsh`
- Fast startup, highly customizable
- Shows git status, command timing, exit codes

**Oh My Posh:**
- Installed at `~/.config/ohmyposh/`
- Configuration at `~/.config/ohmyposh/theme.json`
- Cross-platform, JSON configuration
- Modern design with segments and colors

### Switching Prompts

```bash
# Toggle between p10k and omp
switch-prompt

# This stores your choice in:
~/.config/zsh/.prompt_choice
```

The `.zshrc` reads this file on startup and loads the chosen prompt.

---

## Oh-My-Zsh Integration

Oh-My-Zsh provides:

**Plugins Enabled:**
- `git` — Git aliases and functions
- `zsh-eza` — Better ls output
- `agentic-os` — Custom AgenticOS plugin

**Framework Features:**
- Built-in completion system
- Alias management
- Plugin directory structure

**Custom Plugins:**
Location: `~/.oh-my-zsh/custom/plugins/agentic-os/`

---

## How to Customize

### Add a New Alias

Edit `~/.config/zsh/aliases.zsh`:

```bash
# Add at the end of the file:
alias mynew="my custom command here"

# Then reload
source ~/.zshrc
```

### Add a New Function

Edit `~/.config/zsh/functions.zsh`:

```bash
# Add at the end:
my-function() {
  echo "Function called with: $@"
  # Your function body
}

# Then reload
source ~/.zshrc
```

### Add a New Environment Variable

Edit `~/.config/zsh/00-env.zsh`:

```bash
# Add at the end (IMPORTANT: before any exports!)
export MY_NEW_VAR="value"

# Then reload
source ~/.zshrc
```

### Add a New Option

Edit `~/.config/zsh/options.zsh`:

```bash
# Add at the end:
setopt MY_OPTION
unsetopt UNWANTED_OPTION

# Then reload
source ~/.zshrc
```

---

## Performance Optimization

### Measure Startup Time

```bash
# Time how long zsh takes to start
time zsh -i -c exit

# Expected: < 500ms for full initialization
```

### Profile Shell Initialization

```bash
# See what's slow
zsh -x -i -c exit 2>&1 | head -50

# Or use zprof
zprof  # Must have profiling enabled in .zshrc
```

### Compilation (Optional)

```bash
# Compile zsh files for faster loading (small improvement)
zsh -c 'zcompile ~/.zshrc'
zsh -c 'zcompile ~/.config/zsh/functions.zsh'

# Check compiled files
ls -la ~/.zsh*.zwc
```

---

## Common Issues & Solutions

### Issue: "command not found: xyz"

**Cause:** Alias or function not loaded, or not in PATH.

**Solution:**
```bash
# Reload zshrc
source ~/.zshrc

# Check if alias exists
alias xyz

# Check if in PATH
which xyz
echo $PATH
```

### Issue: "00-env.zsh: No such file"

**Cause:** ~/.config/zsh/ directory missing or file not in right place.

**Solution:**
```bash
# Check file exists
ls -la ~/.config/zsh/00-env.zsh

# Check ~/.zshrc sources it correctly
grep "00-env" ~/.zshrc

# Verify full path is correct
cat ~/.zshrc | grep ZSH_CONFIG
```

### Issue: "OLLAMA_HOST not set"

**Cause:** 00-env.zsh didn't export the variable, or wasn't sourced.

**Solution:**
```bash
# Check if variable is set
echo $OLLAMA_HOST

# If empty, source 00-env directly to find errors
source ~/.config/zsh/00-env.zsh

# Check the file has the export
grep "OLLAMA_HOST" ~/.config/zsh/00-env.zsh

# Restart shell
exec zsh
```

### Issue: "LaunchAgents not seeing env vars"

**Cause:** 00-env.zsh wasn't sourced before T+500ms.

**Solution:**
```bash
# Ensure .zshrc sources 00-env FIRST
head -20 ~/.zshrc | grep "00-env"

# Restart LaunchAgents to re-inherit
launchctl unload ~/Library/LaunchAgents/com.agentic-os.sidecar.plist
launchctl load ~/Library/LaunchAgents/com.agentic-os.sidecar.plist

# Verify they inherited env
launchctl getenv OLLAMA_HOST
```

### Issue: "Shell is slow to start"

**Cause:** Plugin or function taking too long.

**Solution:**
```bash
# Time each phase
time source ~/.config/zsh/00-env.zsh
time source ~/.config/zsh/functions.zsh
time source ~/.config/zsh/options.zsh
time source ~/.config/zsh/aliases.zsh

# Find the slow one, then optimize it
# Common culprits: oh-my-zsh plugin, completion initialization
```

### Issue: "Alias conflicts with command"

**Cause:** Alias has same name as builtin or command.

**Solution:**
```bash
# Check what the name resolves to
type myname

# If it's an unwanted alias, remove or rename it
unalias myname

# To make permanent, edit ~/.config/zsh/aliases.zsh
```

---

## See Also

- **CONFIG.md** — Master index
- **DEPENDENCIES.md** — How zsh connects to services
- **INIT_SEQUENCE.md** — Boot timeline
- **TROUBLESHOOTING.md** — Extended troubleshooting

---

**Your zsh configuration is complete and optimized.** Read [CONFIG.md](CONFIG.md) for navigation to other docs.
