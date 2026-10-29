# DEPENDENCIES.md — System Dependency Cascade

**Purpose:** Complete map of how system components depend on each other: the bootstrap cascade, environment variables, critical timing windows, and failure modes.

---

## System Architecture Overview

Your entire system depends on a single chain of initialization:

```
~/.zshrc (login shell entry point)
    ↓
~/.config/zsh/00-env.zsh (environment variables)
    ↓
Environment inherited by parent shell
    ↓
T+500-2000ms: LaunchAgents wake up and inherit parent environment
    ↓
LaunchAgents start system services (Ollama, Brain2, Sidecar)
    ↓
Services read environment variables from parent LaunchAgent
    ↓
Complete system ready
```

**If ANY step breaks, the entire cascade fails.**

---

## Initialization Cascade (T+0 to T+30s)

### Phase 1: Login Shell Startup (T+0 to T+500ms)

**T+0ms — Login shell begins**
- Zsh process spawns
- Reads ~/.zshrc
- Loads configuration sequentially

**T+10ms — 00-env.zsh sourced FIRST**
- Sets PATH (homebrew, local, cargo, go, venv, macports)
- Sets ZSH_CONFIG=/Users/tonyseneadza/.config/zsh
- Sets OLLAMA_HOST=http://localhost:11434
- Sets BRAIN2_VAULT=/path/to/vault
- Sets ANTHROPIC_API_KEY
- Sets HUB_MYSQL_PASS
- Sets CODEHOME_BASE
- Sets DATABASE_* variables

**T+50ms — Oh-My-Zsh loads**
- Initializes oh-my-zsh.sh
- Loads oh-my-zsh plugins (git, zsh-eza, agentic-os)

**T+100ms — Functions loaded**
- Custom functions registered (osa-restart, switch-prompt, etc.)
- Preexec hooks installed

**T+150ms — Options set**
- History configuration
- Navigation options
- Completion behavior

**T+200ms — Aliases registered**
- 40+ aliases become available
- Navigation shortcuts active

**T+300ms — Plugin completion**
- fzf-tab setup
- Additional plugin initialization

**T+400ms — Prompt initialized**
- Powerlevel10k or Oh My Posh loaded
- Shell prompt rendered

**T+500ms — Shell fully functional ✓ CRITICAL**
- Login shell ready for user input
- **LaunchAgents wake up at this point**
- **Environment variables available for inheritance**

---

### Phase 2: LaunchAgent Inheritance (T+500-2000ms)

**T+500-2000ms — LaunchAgents activate**
- Sidecar agent wakes
- Ollama agent wakes
- Brain2 agent wakes
- Each inherits parent environment at wake time
- If 00-env.zsh wasn't sourced, they inherit empty/default environment

**Critical: Environment must be set before T+500ms or services will fail silently**

---

### Phase 3: Service Initialization (T+2000-5000ms)

**T+2000ms — Ollama service starts**
- Reads OLLAMA_HOST from environment
- Binds to localhost:11434
- Loads available models
- Health check: `curl http://localhost:11434/api/version`

**T+3000ms — Brain2 service starts**
- Reads BRAIN2_VAULT from environment
- Initializes knowledge vault
- Connects to Ollama (already running)
- Loads embeddings

**T+4000ms — Sidecar service starts**
- Reads all environment variables
- Connects to Ollama
- Connects to Brain2
- Initializes orchestration

**T+5000ms — System operational ✓**
- All services online
- Inference available
- Knowledge vault accessible

---

## Environment Variable Map

### CRITICAL Variables (If missing, system fails silently)

| Variable | Source | Set By | Inherited By | Default | Sensitivity |
|----------|--------|--------|--------------|---------|-------------|
| `ZSH_CONFIG` | 00-env.zsh | User | LaunchAgents, scripts | ~/.config/zsh | Low |
| `OLLAMA_HOST` | 00-env.zsh | User | Ollama, Sidecar | http://localhost:11434 | Low |
| `BRAIN2_VAULT` | 00-env.zsh | User | Brain2, Sidecar | /path/to/vault | Low |
| `PATH` | 00-env.zsh | User | All children | System default | Low |

### Service Variables

| Variable | Source | Used By | Required | Sensitivity |
|----------|--------|---------|----------|-------------|
| `OLLAMA_HOST` | 00-env.zsh | Ollama service | ✓ YES | Low |
| `BRAIN2_VAULT` | 00-env.zsh | Brain2 service | ✓ YES | Low |
| `ANTHROPIC_API_KEY` | 00-env.zsh | Sidecar | ✓ YES | HIGH |
| `HUB_MYSQL_PASS` | 00-env.zsh | Hub service | If using | HIGH |
| `CODEHOME_BASE` | 00-env.zsh | Scripts, LaunchAgents | Optional | Low |

### PATH Components (in order)

1. `/opt/homebrew/bin` — Homebrew (arm64 Mac)
2. `/usr/local/bin` — Local binaries
3. `~/.cargo/bin` — Rust binaries
4. `~/go/bin` — Go binaries
5. `~/.venv/bin` — Python venv (when activated)
6. `/opt/local/bin` — MacPorts
7. `/usr/bin` — System utilities

### Database Variables

Set in 00-env.zsh:
- `MYSQL_HOST` (usually localhost)
- `MYSQL_PORT` (usually 3306)
- `MYSQL_USER`
- `MYSQL_PASS`
- `POSTGRES_HOST`
- `POSTGRES_PORT`
- `POSTGRES_USER`
- `POSTGRES_PASS`

---

## Dependency Flow Diagram

```
Entry Point:
    ~/.zshrc
        |
        +-- Sources ~/.config/zsh/00-env.zsh [CRITICAL]
        |       |
        |       +-- export ZSH_CONFIG
        |       +-- export OLLAMA_HOST
        |       +-- export BRAIN2_VAULT
        |       +-- export ANTHROPIC_API_KEY
        |       +-- export HUB_MYSQL_PASS
        |       +-- export CODEHOME_BASE
        |       +-- export PATH
        |       |
        |       └-- If broken here, services fail silently at T+2000ms
        |
        +-- Sources functions.zsh
        +-- Sources options.zsh
        +-- Sources aliases.zsh
        +-- Sources plugins.zsh
        |
        └-- Shell Ready at T+500ms
                |
                +-- Environment inherited by running shell
                |
                +-- LaunchAgents wake (T+500-2000ms)
                    |
                    +-- com.ollama.plist
                    |   └-- Inherits: OLLAMA_HOST
                    |       └-- Starts Ollama service
                    |           └-- Binds to OLLAMA_HOST
                    |
                    +-- com.brain2.plist
                    |   └-- Inherits: BRAIN2_VAULT
                    |       └-- Starts Brain2 service
                    |           └-- Accesses BRAIN2_VAULT
                    |
                    +-- com.agentic-os.sidecar.plist
                        └-- Inherits: ANTHROPIC_API_KEY, OLLAMA_HOST, BRAIN2_VAULT
                            └-- Starts Sidecar service
                                └-- Coordinates all services
```

---

## Single Points of Failure (Ranked by Severity)

### CRITICAL (System completely offline)

**1. ~/.zshrc is missing or broken**
- Impact: Shell doesn't load, user can't log in
- Recovery: Boot into single-user mode, repair ~/.zshrc
- Prevention: Keep backup of ~/.zshrc

**2. ~/.config/zsh/00-env.zsh is missing**
- Impact: Shell works, but LaunchAgents don't inherit env → all services fail silently
- Recovery: Restore 00-env.zsh from backup
- Prevention: Never delete without backup

**3. ~/.config/zsh/00-env.zsh is syntactically broken**
- Impact: zshrc fails to source, same as #2
- Symptom: Shell may still work, but environment empty
- Recovery: Fix syntax errors in 00-env.zsh
- Test: `source ~/.config/zsh/00-env.zsh` to validate

**4. LaunchAgent plist is malformed**
- Impact: Services won't start, not even an error message
- Recovery: Validate plist syntax, reload agent
- Test: `launchctl list | grep agentic`

---

### HIGH (Specific services offline)

**5. OLLAMA_HOST env var unset or wrong**
- Impact: Ollama fails to bind, inference unavailable
- Symptom: `curl http://localhost:11434/api/version` returns error
- Recovery: Check and fix OLLAMA_HOST in 00-env.zsh

**6. BRAIN2_VAULT path doesn't exist**
- Impact: Brain2 can't initialize, knowledge vault unavailable
- Symptom: `[ -d "$BRAIN2_VAULT" ]` returns false
- Recovery: Check BRAIN2_VAULT path exists and is readable

**7. ANTHROPIC_API_KEY is empty or invalid**
- Impact: Sidecar can't authenticate, orchestration fails
- Recovery: Set valid ANTHROPIC_API_KEY in 00-env.zsh

**8. PATH missing Homebrew or critical directories**
- Impact: Commands not found, scripts fail
- Recovery: Verify PATH includes all expected directories

---

### MEDIUM (Performance or secondary services)

**9. LaunchAgent startup is racing (too slow)**
- Impact: Services don't inherit full environment
- Symptom: Environment vars set in shell but missing in LaunchAgent
- Recovery: Ensure 00-env.zsh sources within T+500ms

**10. ~/.oh-my-zsh or plugin files missing**
- Impact: Specific features fail, but shell still works
- Recovery: Reinstall oh-my-zsh or missing plugins

---

## Recovery Procedures

### Scenario 1: "Shell won't start"

**Diagnosis:**
```bash
# Try to start shell manually
/bin/zsh -x

# Watch output for errors, typically in ~/.zshrc or early in 00-env.zsh
```

**Recovery steps:**
1. Check ~/.zshrc exists and is readable
2. Test zsh with minimal config:
   ```bash
   zsh --no-rcs  # Start without reading ~/.zshrc
   ```
3. If that works, issue is in ~/.zshrc
4. Edit ~/.zshrc, find syntax errors
5. Test each line of 00-env.zsh:
   ```bash
   source ~/.config/zsh/00-env.zsh
   echo $ZSH_CONFIG  # Should print path
   ```

---

### Scenario 2: "LaunchAgents not starting"

**Diagnosis:**
```bash
# Check if loaded
launchctl list | grep agentic

# Check LaunchAgent plist
launchctl load ~/Library/LaunchAgents/com.agentic-os.sidecar.plist

# Watch startup logs
log stream --predicate 'eventMessage contains[cd] "agentic"' --level debug
```

**Recovery steps:**
1. Validate plist syntax:
   ```bash
   plutil -lint ~/Library/LaunchAgents/com.agentic-os.sidecar.plist
   ```
2. If invalid, fix plist or restore from backup
3. If valid, try reloading:
   ```bash
   launchctl unload ~/Library/LaunchAgents/com.agentic-os.sidecar.plist
   launchctl load ~/Library/LaunchAgents/com.agentic-os.sidecar.plist
   ```
4. Check if environment was inherited:
   ```bash
   launchctl getenv OLLAMA_HOST
   # If empty, shell didn't set it before LaunchAgent started
   ```

---

### Scenario 3: "Services fail silently"

**Diagnosis:**
```bash
# Check if Ollama is running
curl -s http://localhost:11434/api/version
# If error, Ollama not responding

# Check if Brain2 vault is accessible
[ -d "$BRAIN2_VAULT" ] && echo "✓ Vault accessible" || echo "✗ Vault not found"

# Check environment in LaunchAgent
launchctl getenv OLLAMA_HOST
launchctl getenv BRAIN2_VAULT
launchctl getenv ANTHROPIC_API_KEY
```

**Recovery steps:**
1. Source 00-env.zsh manually to verify variables:
   ```bash
   source ~/.config/zsh/00-env.zsh
   echo "OLLAMA_HOST=$OLLAMA_HOST"
   echo "BRAIN2_VAULT=$BRAIN2_VAULT"
   ```
2. If variables are set, issue is LaunchAgent inheritance timing:
   ```bash
   # Restart LaunchAgents to pick up current environment
   launchctl unload ~/Library/LaunchAgents/com.agentic-os.sidecar.plist
   launchctl load ~/Library/LaunchAgents/com.agentic-os.sidecar.plist
   ```
3. Wait 5-10 seconds for services to start
4. Verify:
   ```bash
   launchctl getenv OLLAMA_HOST
   curl http://localhost:11434/api/version
   ```

---

### Scenario 4: "Environment variables not set"

**Diagnosis:**
```bash
# Check if variable is set
echo $OLLAMA_HOST

# If empty, check if 00-env.zsh was sourced
grep "source.*00-env" ~/.zshrc

# Test sourcing manually
source ~/.config/zsh/00-env.zsh
echo $OLLAMA_HOST  # Should now be set
```

**Recovery steps:**
1. Verify 00-env.zsh path in ~/.zshrc
2. Ensure it's the FIRST source (before oh-my-zsh)
3. Check file permissions:
   ```bash
   [ -r ~/.config/zsh/00-env.zsh ] && echo "✓ Readable" || echo "✗ Not readable"
   ```
4. Test syntax:
   ```bash
   zsh -n ~/.config/zsh/00-env.zsh  # -n checks syntax without executing
   ```
5. If errors, fix them in the file
6. Reload shell:
   ```bash
   exec zsh
   ```

---

## Service Dependencies

### Ollama Service

```
Ollama (Port: 11434)
├── Environment: OLLAMA_HOST
├── Health check: curl http://localhost:11434/api/version
├── Boot order: 1 (first)
├── Startup time: ~500-1000ms
└── Dependencies: None (standalone)
```

**If Ollama fails:**
- Check OLLAMA_HOST is set: `echo $OLLAMA_HOST`
- Check port is free: `lsof -i :11434`
- Check logs: `log stream --predicate 'process == "ollama"'`

### Brain2 Service

```
Brain2 (Knowledge Vault)
├── Environment: BRAIN2_VAULT
├── Dependencies: Ollama (for embeddings)
├── Boot order: 2
├── Startup time: ~1000-2000ms
├── Health check: [ -d "$BRAIN2_VAULT" ] && curl localhost:8000
└── Requires: OLLAMA_HOST accessible
```

**If Brain2 fails:**
- Ensure Ollama is running first
- Check BRAIN2_VAULT exists: `ls -la $BRAIN2_VAULT`
- Verify Ollama is accessible: `curl $OLLAMA_HOST/api/version`

### Sidecar Service

```
Sidecar (Orchestration)
├── Port: 5130
├── Environment: ANTHROPIC_API_KEY, OLLAMA_HOST, BRAIN2_VAULT
├── Boot order: 3 (last)
├── Startup time: ~500-1000ms
├── Dependencies: Ollama AND Brain2
└── Health check: curl http://localhost:5130/health
```

**If Sidecar fails:**
- Ensure both Ollama and Brain2 are running
- Check all required env vars: `launchctl getenv ANTHROPIC_API_KEY`
- Verify API key is valid (syntax, not expired)

---

## Environment Inheritance Chain

### How LaunchAgents Inherit Environment

1. **T+500ms: Shell ready, parent environment set**
   ```bash
   export OLLAMA_HOST="http://localhost:11434"
   export BRAIN2_VAULT="/Users/tonyseneadza/vault"
   # ... shell is now parent of future LaunchAgents
   ```

2. **T+500-2000ms: LaunchAgent wakes**
   - LaunchAgent queries parent shell process
   - Inherits all exported variables
   - Starts service subprocess with inherited environment

3. **Service subprocess reads environment**
   - Ollama reads OLLAMA_HOST
   - Brain2 reads BRAIN2_VAULT
   - Sidecar reads all three

4. **If step 1 is incomplete:**
   - LaunchAgent still starts
   - But inherits empty/default environment
   - Service reads empty var → fails silently

---

## Validation Checklist

### Pre-Boot Validation

```bash
# 1. Check zshrc loads 00-env
grep -q "source.*00-env" ~/.zshrc && echo "✓" || echo "✗"

# 2. Check 00-env.zsh exists and is readable
[ -r ~/.config/zsh/00-env.zsh ] && echo "✓" || echo "✗"

# 3. Check 00-env.zsh syntax
zsh -n ~/.config/zsh/00-env.zsh && echo "✓" || echo "✗"

# 4. Test sourcing 00-env.zsh
source ~/.config/zsh/00-env.zsh
[ -n "$ZSH_CONFIG" ] && echo "✓ ZSH_CONFIG set" || echo "✗ ZSH_CONFIG empty"
[ -n "$OLLAMA_HOST" ] && echo "✓ OLLAMA_HOST set" || echo "✗ OLLAMA_HOST empty"
[ -n "$BRAIN2_VAULT" ] && echo "✓ BRAIN2_VAULT set" || echo "✗ BRAIN2_VAULT empty"
```

### Post-Boot Validation

```bash
# 1. Check LaunchAgents loaded
launchctl list | grep -E "agentic|ollama|brain2" && echo "✓" || echo "✗"

# 2. Check environment inherited
launchctl getenv OLLAMA_HOST | grep -q "localhost" && echo "✓" || echo "✗ Not inherited"

# 3. Check services responding
curl -s http://localhost:11434/api/version | grep -q "version" && echo "✓ Ollama" || echo "✗"
curl -s http://localhost:5130/health | grep -q "ok" && echo "✓ Sidecar" || echo "✗"
```

---

## Automation Reference

All validation checks are available in `config-validate.sh`:

```bash
~/.config/scripts/config-validate.sh --full
~/.config/scripts/config-validate.sh --json
~/.config/scripts/config-validate.sh --verbose
```

See `config-metadata.yaml` for machine-readable dependency definitions.

---

## Related Documentation

- [CONFIG.md](CONFIG.md) — Master index
- [INIT_SEQUENCE.md](INIT_SEQUENCE.md) — Precise boot timeline
- [ZSH_GUIDE.md](ZSH_GUIDE.md) — Shell configuration details
- [BOOTSTRAP.md](BOOTSTRAP.md) — Setup procedures
- [TROUBLESHOOTING.md](TROUBLESHOOTING.md) — Issue resolution

---

**Designed to prevent silent failures and enable fast recovery.**
