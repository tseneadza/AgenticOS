# INIT_SEQUENCE.md — Boot Timeline & Service Initialization

**Purpose:** Exact sequence and timing of what happens from login to system ready. Helps debug startup issues and understand service initialization order.

---

## Complete Boot Timeline (T+0 to T+30s)

### T+0.0s — Login Shell Spawns

```
macOS login process
├── User authenticates
├── /bin/zsh process created with -l flag (login shell)
├── Reads ~/.zprofile (if exists)
├── Reads ~/.zshrc
└── T+0.1s: Zsh entry point complete
```

**What to check:** Shell actually spawning
```bash
# Watch shell startup
time zsh -i -c exit
# Should complete in <500ms
```

---

### T+0.1-0.2s — ~/.zshrc Loads Initial Configuration

**Actions:**
1. Set ZSH_CONFIG variable (for scripts)
2. Source ~/.config/zsh/00-env.zsh

**Critical:**
- 00-env.zsh MUST source before anything else
- Must complete before T+0.5s (LaunchAgent inheritance deadline)

**Example timeline:**
```
T+0.00s  Enter ~/.zshrc
T+0.01s  Check if file exists
T+0.02s  Source 00-env.zsh [CRITICAL]
         ├── Set PATH
         ├── Set ZSH_CONFIG
         ├── Set OLLAMA_HOST
         ├── Set BRAIN2_VAULT
         ├── Set ANTHROPIC_API_KEY
         └── T+0.03s: 00-env.zsh complete
T+0.05s  Load oh-my-zsh.sh
         ├── Initialize plugin system
         ├── Load git plugin
         ├── Load zsh-eza plugin
         └── T+0.08s: oh-my-zsh complete
```

---

### T+0.2-0.3s — Shell Functions and Options

**Actions:**
1. Source functions.zsh (custom functions)
2. Source options.zsh (zsh options)
3. Load aliases from aliases.zsh
4. Initialize plugins

**Timeline:**
```
T+0.08s  Load functions.zsh
         ├── Register osa-restart
         ├── Register switch-prompt
         ├── Register cd-codehome
         └── T+0.10s: Functions loaded
T+0.10s  Load options.zsh
         ├── Set history options
         ├── Set navigation options
         ├── Set completion options
         └── T+0.11s: Options loaded
T+0.11s  Load aliases.zsh
         ├── Register 40+ aliases
         └── T+0.13s: Aliases loaded
T+0.13s  Load plugins.zsh
         ├── Configure fzf-tab
         ├── Configure prompt plugins
         └── T+0.20s: Plugins loaded
```

---

### T+0.3-0.4s — Prompt Initialization

**Actions:**
1. Load Powerlevel10k or Oh My Posh
2. Render shell prompt
3. Initialize command history

**Timeline:**
```
T+0.20s  Check ~/.p10k.zsh exists
T+0.21s  Source Powerlevel10k
         ├── Initialize prompt rendering
         ├── Load prompt segments
         ├── Configure colors
         └── T+0.35s: Prompt ready
T+0.35s  Initialize history
         ├── Load ~/.zsh_history
         ├── Set up history search
         └── T+0.38s: History ready
T+0.38s  Initialize completions
         ├── Load fzf-tab
         └── T+0.40s: Completions ready
```

---

### T+0.4-0.5s — Shell Ready for User Input

**T+0.5s ✓ CRITICAL MILESTONE**
- Shell is fully initialized
- All environment variables are set
- User can type commands
- **LaunchAgents wake up at this point**
- **They inherit parent shell environment**

**What happens if 00-env.zsh wasn't sourced by T+0.5s:**
- Shell works fine, user sees prompt, can type commands
- LaunchAgents wake but inherit empty/default environment
- Services start but can't find OLLAMA_HOST, BRAIN2_VAULT, etc.
- Services fail silently (no error messages)
- User notices inference not working later

---

## Login Shell vs. Non-Login Shell

### Login Shell (zsh -l)
- Used when you SSH in or start a new terminal
- Reads ~/.zprofile and ~/.zshrc
- Initialization time: ~500ms
- LaunchAgents inherit environment
- Full environment cascade

**Timeline:**
```
T+0.0s   Start
T+0.1s   Read ~/.zprofile
T+0.2s   Read ~/.zshrc
T+0.5s   Ready ✓ LaunchAgents wake
```

### Non-Login Shell (zsh)
- Used in nested shells or when running commands
- Reads only ~/.zshrc (not ~/.zprofile)
- Initialization time: ~150ms
- Faster because less initialization
- **Does NOT trigger LaunchAgent inheritance**

**Timeline:**
```
T+0.0s   Start
T+0.2s   Read ~/.zshrc
T+0.15s  Ready ✓ No LaunchAgent wake
```

**Key difference:** Only login shells inherit environment to LaunchAgents. Non-login shells skip this.

---

## LaunchAgent Startup Sequence (T+0.5 to T+2.0s)

### What is a LaunchAgent?

A LaunchAgent is a macOS daemon that:
1. Wakes at specific times (at login, on schedule, on event)
2. Inherits parent shell environment
3. Starts a subprocess (the actual service)
4. Keeps subprocess running (restarts if it crashes)

### LaunchAgent Startup Process

**T+0.5s — LaunchAgent initialization begins**

```
Parent shell sets environment:
├── export OLLAMA_HOST="http://localhost:11434"
├── export BRAIN2_VAULT="/Users/tonyseneadza/vault"
├── export ANTHROPIC_API_KEY="sk-..."
└── Shell ready for input

At T+0.5-2.0s, for each LaunchAgent:

1. LaunchAgent queries parent shell
   ├── Gets list of exported variables
   ├── Captures: PATH, OLLAMA_HOST, BRAIN2_VAULT, etc.
   └── T+0.7s: Environment captured

2. LaunchAgent reads plist (/Library/LaunchAgents/com.*.plist)
   ├── Parses XML configuration
   ├── Reads ProgramArguments
   ├── Reads EnvironmentVariables (if present)
   └── T+0.8s: Config loaded

3. LaunchAgent spawns service subprocess
   ├── Passes inherited environment to subprocess
   ├── Subprocess starts execution
   └── T+0.9s: Service subprocess created

4. Service subprocess initialization
   ├── Reads environment (OLLAMA_HOST, BRAIN2_VAULT, etc.)
   ├── Initializes subsystem
   ├── Binds to network port (if applicable)
   └── T+1.5s: Service operational
```

---

### Service Boot Order

Services start in this order (boot_order in metadata):

| Boot Order | Service | Startup Time | Port | Dependencies |
|-----------|---------|-------------|------|--------------|
| 1 | Ollama | T+2.0-2.5s | 11434 | None |
| 2 | Brain2 | T+2.5-3.5s | 8000 | Ollama |
| 3 | Sidecar | T+3.5-4.0s | 5130 | Ollama, Brain2 |

**Complete system ready at T+5.0s**

---

## Diagnostic Timeline

Use these commands to measure each phase:

### Measure Shell Startup Time

```bash
# Total time from shell spawn to ready
time zsh -i -c exit

# Expected: <500ms

# If slow, profile each section:
zsh -x -i -c exit 2>&1 | head -50
```

### Profile Shell Initialization

```bash
# Add to ~/.zshrc temporarily:
zmodload zsh/zprof

# Run shell:
zsh
zprof  # Prints profiling data

# Look for slow lines, usually:
# - oh-my-zsh loading
# - plugin initialization
# - completion compilation
```

### Use hyperfine for Benchmarking

```bash
# Install if needed:
brew install hyperfine

# Benchmark shell startup
hyperfine 'zsh -i -c exit'

# Compare two shells:
hyperfine 'zsh -i -c exit' 'bash -i -c exit'
```

### Watch Service Initialization Real-Time

```bash
# Stream logs as services start
log stream --predicate 'process contains "ollama"' --level debug

# In another terminal, restart services:
launchctl unload ~/Library/LaunchAgents/com.agentic-os.sidecar.plist
launchctl load ~/Library/LaunchAgents/com.agentic-os.sidecar.plist

# Watch the logs appear, note timestamps
```

---

## Health Check Script

Run this to validate the full boot sequence:

```bash
#!/bin/bash
# Full system health check

echo "=== Shell Configuration Check ==="
[ -r ~/.zshrc ] && echo "✓ ~/.zshrc readable" || echo "✗ ~/.zshrc missing"
[ -r ~/.config/zsh/00-env.zsh ] && echo "✓ 00-env.zsh readable" || echo "✗ 00-env.zsh missing"

echo ""
echo "=== Environment Variables Check ==="
source ~/.config/zsh/00-env.zsh
[ -n "$ZSH_CONFIG" ] && echo "✓ ZSH_CONFIG=$ZSH_CONFIG" || echo "✗ ZSH_CONFIG empty"
[ -n "$OLLAMA_HOST" ] && echo "✓ OLLAMA_HOST=$OLLAMA_HOST" || echo "✗ OLLAMA_HOST empty"
[ -n "$BRAIN2_VAULT" ] && echo "✓ BRAIN2_VAULT=$BRAIN2_VAULT" || echo "✗ BRAIN2_VAULT empty"
[ -d "$BRAIN2_VAULT" ] && echo "✓ BRAIN2_VAULT path exists" || echo "✗ BRAIN2_VAULT path missing"

echo ""
echo "=== LaunchAgent Check ==="
launchctl list | grep -i agentic > /dev/null && echo "✓ LaunchAgents loaded" || echo "✗ LaunchAgents not loaded"

echo ""
echo "=== Service Health Check ==="
curl -s http://localhost:11434/api/version > /dev/null && echo "✓ Ollama responding (11434)" || echo "✗ Ollama not responding"
curl -s http://localhost:5130/health > /dev/null && echo "✓ Sidecar responding (5130)" || echo "✗ Sidecar not responding"
[ -d "$BRAIN2_VAULT" ] && echo "✓ Brain2 vault accessible" || echo "✗ Brain2 vault not accessible"

echo ""
echo "=== LaunchAgent Environment Check ==="
echo "Ollama env: $(launchctl getenv OLLAMA_HOST)"
echo "Brain2 env: $(launchctl getenv BRAIN2_VAULT)"
echo "API key set: $(launchctl getenv ANTHROPIC_API_KEY | wc -c) bytes"

echo ""
echo "=== Complete ==="
```

Save as `~/.config/scripts/health-check.sh`, run with `bash ~/.config/scripts/health-check.sh`

---

## Troubleshooting Boot Sequence Issues

### Problem: "Shell takes >1 second to start"

**Diagnosis:**
```bash
# Profile startup
time zsh -i -c exit

# Identify slow component
zsh -x -i -c exit 2>&1 | grep -E "^\+" | head -20
```

**Common causes:**
1. oh-my-zsh plugin loading
2. Slow NFS or network home directory
3. Large ~/.zsh_history
4. Slow completion compilation

**Solutions:**
- Disable slow plugins in oh-my-zsh
- Reduce history file size: `truncate -s 0 ~/.zsh_history`
- Clear completion cache: `rm ~/.zcompdump*`
- Pre-compile zsh files: `zsh -c 'zcompile ~/.zshrc'`

---

### Problem: "LaunchAgents don't start"

**Diagnosis:**
```bash
# Check if agents are loaded
launchctl list | grep agentic

# Check for errors
launchctl getenv OLLAMA_HOST
# If empty, agents didn't inherit environment
```

**Typical cause:**
- 00-env.zsh didn't execute before T+0.5s
- LaunchAgent plist is broken
- Agent was never loaded into launchd

**Recovery:**
```bash
# Reload agents
launchctl unload ~/Library/LaunchAgents/com.agentic-os.sidecar.plist
# Wait for shell to set environment (T+0.5s)
launchctl load ~/Library/LaunchAgents/com.agentic-os.sidecar.plist

# Check if environment inherited
sleep 2
launchctl getenv OLLAMA_HOST
```

---

### Problem: "Services start but can't find environment variables"

**Diagnosis:**
```bash
# Check if shell set environment
source ~/.config/zsh/00-env.zsh
echo "OLLAMA_HOST=$OLLAMA_HOST"

# Check if LaunchAgent inherited it
launchctl getenv OLLAMA_HOST
```

**If shell has it but LaunchAgent doesn't:**
- LaunchAgent woke before T+0.5s (timing race)
- 00-env.zsh was too slow to execute

**Solutions:**
1. Restart LaunchAgents after shell is ready:
   ```bash
   sleep 2  # Give shell time to initialize
   launchctl unload ~/Library/LaunchAgents/com.agentic-os.sidecar.plist
   launchctl load ~/Library/LaunchAgents/com.agentic-os.sidecar.plist
   ```

2. Optimize 00-env.zsh to load faster:
   - Remove slow operations
   - Pre-cache any computed values
   - Use direct exports instead of function calls

---

### Problem: "Services respond but can't communicate with each other"

**Diagnosis:**
```bash
# Check each service individually
curl http://localhost:11434/api/version  # Ollama
curl http://localhost:8000/health        # Brain2
curl http://localhost:5130/health        # Sidecar

# Check if they can reach each other
# From sidecar's perspective:
curl http://localhost:11434/api/version  # Can reach Ollama?
curl http://localhost:8000/health        # Can reach Brain2?
```

**Typical causes:**
1. Services started in wrong order
2. Services bound to different IPs
3. Firewall blocking localhost connections
4. Service crashed and restarted

**Solutions:**
```bash
# Check boot order in metadata
grep "boot_order:" ~/.config/config-metadata.yaml

# Check which ports are listening
lsof -i -P -n | grep LISTEN

# Restart services in order
launchctl unload ~/Library/LaunchAgents/com.ollama.plist
launchctl unload ~/Library/LaunchAgents/com.brain2.plist
launchctl unload ~/Library/LaunchAgents/com.agentic-os.sidecar.plist

sleep 2

launchctl load ~/Library/LaunchAgents/com.ollama.plist
sleep 2
launchctl load ~/Library/LaunchAgents/com.brain2.plist
sleep 2
launchctl load ~/Library/LaunchAgents/com.agentic-os.sidecar.plist
```

---

## Performance Optimization

### Measure Current Performance

```bash
# Time each component
time source ~/.config/zsh/00-env.zsh          # Should be <10ms
time source ~/.config/zsh/functions.zsh       # Should be <20ms
time source ~/.config/zsh/options.zsh         # Should be <5ms
time source ~/.config/zsh/aliases.zsh         # Should be <10ms

# Total should be <500ms
```

### Optimize 00-env.zsh

**Slow patterns to avoid:**
```bash
# ✗ Slow: Running subshells in path
export PATH="$(which python3 | dirname):$PATH"

# ✓ Fast: Direct paths
export PATH="~/.venv/bin:$PATH"

# ✗ Slow: Multiple grep/awk operations
HOMEBREW_PATH=$(brew config | grep HOMEBREW_PREFIX | awk '{print $2}')

# ✓ Fast: Use known paths
export PATH="/opt/homebrew/bin:$PATH"
```

### Optimize Plugin Loading

**In oh-my-zsh config:**
```bash
# ✗ Slow: Load all plugins
plugins=(git brew macos nvm rust zsh-eza)

# ✓ Faster: Load only essential
plugins=(git zsh-eza)
```

### Pre-Compile Zsh Files

```bash
# Optional: Compile zsh files for faster loading
zsh -c 'zcompile ~/.zshrc'
zsh -c 'zcompile ~/.config/zsh/00-env.zsh'

# Check compiled files
ls -la ~/.zsh*.zwc
```

---

## Integration with config-validate.sh

The validation script runs several of these checks automatically:

```bash
# Quick validation (30 seconds)
~/.config/scripts/config-validate.sh --quick

# Full validation with timing
~/.config/scripts/config-validate.sh --full

# Verbose output
~/.config/scripts/config-validate.sh -v

# JSON output for scripting
~/.config/scripts/config-validate.sh --json
```

---

## Related Documentation

- [CONFIG.md](CONFIG.md) — Master index
- [DEPENDENCIES.md](DEPENDENCIES.md) — System dependency cascade
- [ZSH_GUIDE.md](ZSH_GUIDE.md) — Shell configuration details
- [BOOTSTRAP.md](BOOTSTRAP.md) — Setup procedures
- [TROUBLESHOOTING.md](TROUBLESHOOTING.md) — Extended troubleshooting

---

**Use this guide to understand and optimize your system's startup sequence.**
