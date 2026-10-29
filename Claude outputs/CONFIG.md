# ~/.config & Zsh Configuration — Master Guide

**Last Updated:** 2026-10-03 | **Template Version:** 1.0  
**Purpose:** Comprehensive documentation of system configuration, boot sequence, and service dependencies. Designed as a template for replication across machines.

---

## 📋 Quick Links

- **Getting Started?** → [BOOTSTRAP.md](BOOTSTRAP.md)
- **Understanding Zsh?** → [ZSH_GUIDE.md](ZSH_GUIDE.md) 
- **Where does X live?** → [STRUCTURE.md](STRUCTURE.md)
- **Why did Y break?** → [TROUBLESHOOTING.md](TROUBLESHOOTING.md)
- **Full dependency chain** → [DEPENDENCIES.md](DEPENDENCIES.md)
- **What happens at startup?** → [INIT_SEQUENCE.md](INIT_SEQUENCE.md)
- **Scripts & Automation** → [Automation Reference](#automation-reference)

---

## 🚀 30-Second Health Check

Verify your configuration is healthy:

```bash
# 1. Zshrc loads 00-env.zsh
grep -q "source.*00-env" ~/.zshrc && echo "✓ Zshrc loads 00-env" || echo "✗ Zshrc broken"

# 2. Environment variables set
source ~/.config/zsh/00-env.zsh && [ -n "$ZSH_CONFIG" ] && echo "✓ Env vars set" || echo "✗ Env vars broken"

# 3. LaunchAgents can start
launchctl list | grep -i agentic > /dev/null && echo "✓ LaunchAgents running" || echo "✗ LaunchAgents down"

# 4. Services responsive
curl -s http://localhost:11434/api/version > /dev/null 2>&1 && echo "✓ Ollama running" || echo "⚠ Ollama down"
```

If any check fails, see [TROUBLESHOOTING.md](TROUBLESHOOTING.md).

---

## 📚 Documentation Sections

### 1. **BOOTSTRAP.md** — New Machine Setup
For setting up this configuration on a fresh machine or another computer.
- Prerequisites (homebrew, git, zsh)
- Sync strategy (symlinks vs. copy)
- First-boot validation
- Recovery procedures

**Read this when:** Setting up a new machine, syncing to another computer, or troubleshooting initialization.

### 2. **ZSH_GUIDE.md** — Zsh Configuration Details
Deep dive into your zsh setup: load order, custom functions, aliases, completions.
- ~/.zshrc architecture
- ~/.config/zsh/ structure
  - `00-env.zsh` — Environment variable initialization (CRITICAL)
  - `functions/` — Custom shell functions
  - `aliases/` — Command aliases
  - `completions/` — Tab completion scripts
  - `plugins/` — Plugin configuration
- How oh-my-zsh integrates
- Initialization order and timing

**Read this when:** Understanding how your shell is configured, debugging shell issues, or customizing zsh.

### 3. **STRUCTURE.md** — Configuration Directory Reference
Complete map of ~/.config: what lives where, why, and what files to sync.
- Full directory tree
- Each subdirectory's purpose
- File ownership (hand-maintained vs. auto-generated)
- What to version control vs. .gitignore
- Guidelines for extending the structure

**Read this when:** Exploring the configuration, understanding file organization, or adding new configuration.

### 4. **DEPENDENCIES.md** — System Dependency Chain
How all components depend on each other: the bootstrap cascade, environment variables, critical timing windows.
- ~/.zshrc → ~/.config/zsh/00-env.zsh → LaunchAgents → Services
- Environment variable cascade (ZSH_CONFIG, OLLAMA_HOST, BRAIN2_VAULT, etc.)
- Critical timing windows
- Single points of failure & recovery
- Component interaction diagram

**Read this when:** Debugging cascading failures, understanding why a broken file breaks everything, or implementing changes.

### 5. **INIT_SEQUENCE.md** — Boot Timeline & Service Initialization
Exact sequence and timing of what happens from login shell to system ready.
- T+0 to T+30s timeline
- Login shell vs. non-login shell initialization
- LaunchAgent startup sequence
- Service boot order (Ollama, Brain2, etc.)
- How to debug slow startup

**Read this when:** Profiling startup time, understanding service initialization order, or debugging boot-time issues.

### 6. **TROUBLESHOOTING.md** — Common Issues & Fixes
Six scenario-based troubleshooting paths with diagnostics and recovery.
- Login shell failures
- PATH and environment variable issues
- LaunchAgent timing problems
- Service connectivity failures
- Performance tuning
- Emergency recovery procedures

**Read this when:** Something's broken and you need to fix it fast.

---

## 🤖 Automation Reference

Your configuration is designed to be automatable. Scripts can reference the metadata file to stay in sync.

### Machine-Readable Metadata: `config-metadata.yaml`

Located at `~/.config/config-metadata.yaml`, this file describes your configuration in a format that scripts can parse:

```yaml
version: "1.0"
machine_template: "macOS-arm64"
sections:
  zsh:
    root: ~/.config/zsh
    critical_files:
      - 00-env.zsh
    env_vars:
      - { name: ZSH_CONFIG, source: 00-env.zsh, inherited_by: [launchagents, services] }
      # ... more env vars
  launchagents:
    root: ~/Library/LaunchAgents
    bootstrap_window_ms: 500
    depends_on: [zsh.00-env.zsh]
  services:
    - { name: ollama, port: 11434, env_source: 00-env.zsh }
    - { name: brain2, env_source: 00-env.zsh }
validations:
  - { name: zshrc_loads, command: "grep -q 'source.*00-env' ~/.zshrc" }
  - { name: env_vars_set, command: "source ~/.config/zsh/00-env.zsh && [ -n \"$ZSH_CONFIG\" ]" }
```

### Available Scripts

**`~/.config/scripts/config-sync.sh`**
- Reads `config-metadata.yaml`
- Detects available sync methods (symlinks, rsync, git)
- Recommends and executes sync strategy
- Validates after sync

**Usage:**
```bash
~/.config/scripts/config-sync.sh /path/to/target/machine
```

**`~/.config/scripts/config-validate.sh`**
- Runs all validation checks from metadata
- Reports pass/fail for each component
- Suggests recovery for failures

**Usage:**
```bash
~/.config/scripts/config-validate.sh
```

---

## 🔑 Key Insights from This Configuration

1. **Single Source of Truth:** The `$ZSH_CONFIG` environment variable cascades through your entire system. If ~/.config/zsh/00-env.zsh is broken, everything fails.

2. **Critical Timing Window:** LaunchAgents must inherit their environment between T+0.5s and T+2s of shell startup. If env vars aren't set by then, services fail silently.

3. **Environment Variable Cascade:**
   - `~/.zshrc` sources `~/.config/zsh/00-env.zsh` first
   - 00-env.zsh sets `$ZSH_CONFIG`, `$OLLAMA_HOST`, `$BRAIN2_VAULT`, etc.
   - Login shell inherits these
   - LaunchAgents inherit from parent shell
   - Services read from LaunchAgent environment

4. **Failure Cascade:** If ~/.zshrc breaks → everything fails. If 00-env.zsh breaks → services fail silently but shell works.

5. **Template Reusability:** The structure and scripts are designed so you can replicate this on another machine with minimal customization.

---

## 📖 How to Use This Documentation

- **First time here?** Start with [BOOTSTRAP.md](BOOTSTRAP.md)
- **Something broke?** Go to [TROUBLESHOOTING.md](TROUBLESHOOTING.md)
- **Want to understand it all?** Read sections 2–5 in order
- **Setting up another machine?** Use [BOOTSTRAP.md](BOOTSTRAP.md) + `config-sync.sh`
- **Automating a deploy?** Reference `config-metadata.yaml` and the scripts

---

## File Organization

```
~/.config/
├── CONFIG.md (this file — master index)
├── BOOTSTRAP.md (new machine setup)
├── ZSH_GUIDE.md (zsh configuration details)
├── STRUCTURE.md (directory reference)
├── DEPENDENCIES.md (system dependency chain)
├── INIT_SEQUENCE.md (boot timeline)
├── TROUBLESHOOTING.md (issue resolution)
├── config-metadata.yaml (machine-readable metadata)
├── QUICK-START.md (health checks — from Phase 1)
├── UNKNOWN-AUDIT.md (directory audit — from Phase 1)
├── zsh/ (shell configuration)
│   ├── 00-env.zsh (environment variables — CRITICAL)
│   ├── functions/
│   ├── aliases/
│   ├── completions/
│   └── plugins/
├── scripts/
│   ├── config-sync.sh (sync to other machines)
│   └── config-validate.sh (validate configuration)
└── [other app configs]
```

---

## Changelog

**v1.0 — 2026-10-03**
- Comprehensive documentation framework
- Master CONFIG.md with all sections linked
- Machine-readable metadata.yaml for automation
- Sync and validation scripts

---

## Next Steps

1. **Verify:** Run the 30-second health check above
2. **Explore:** Read the section that matches your need (see Quick Links)
3. **Maintain:** Update documentation when you change configuration
4. **Template:** Use BOOTSTRAP.md + scripts to replicate on other machines

---

**Questions or issues?** Refer to [TROUBLESHOOTING.md](TROUBLESHOOTING.md).
