# ~/.config & Zsh Documentation — Structural Outline

## Master File: `~/.config/CONFIG.md` (Index + Navigation)

```
├─ Table of Contents
│  ├─ Quick Links (5 fastest paths)
│  ├─ Quick Start (30-second health check)
│  └─ File Structure
│
├─ 1. BOOTSTRAP GUIDE
│  ├─ New Machine Setup
│  ├─ File Sync Strategy
│  ├─ Validation Checklist
│  └─ Linked → ./BOOTSTRAP.md
│
├─ 2. ZSH CONFIGURATION GUIDE
│  ├─ ~/.zshrc Architecture
│  ├─ Initialization Order
│  ├─ Custom Functions/Aliases
│  ├─ Completions & Plugins
│  └─ Linked → ./ZSH_GUIDE.md
│
├─ 3. STRUCTURE REFERENCE
│  ├─ ~/.config Tree (actual tree)
│  ├─ Each Subdirectory Purpose
│  ├─ File Ownership (hand-maintained vs. auto-generated)
│  └─ Linked → ./STRUCTURE.md
│
├─ 4. DEPENDENCY MAP
│  ├─ Cascade Diagram
│  ├─ Environment Variables
│  ├─ Single Points of Failure
│  └─ Linked → ./DEPENDENCIES.md (enhanced from Phase 1)
│
├─ 5. INIT SEQUENCE DEEP DIVE
│  ├─ Login Shell Timeline (T+0 to T+30s)
│  ├─ Non-Login Shell Differences
│  ├─ LaunchAgent Startup
│  ├─ Service Boot Order
│  └─ Linked → ./INIT_SEQUENCE.md (enhanced from Phase 1)
│
├─ 6. TROUBLESHOOTING RUNBOOK
│  ├─ 10 Common Issues
│  ├─ Diagnostic Commands
│  ├─ Recovery Procedures
│  └─ Linked → ./TROUBLESHOOTING.md (from Phase 1)
│
├─ AUTOMATION REFERENCE
│  ├─ Machine-Readable Config Map (YAML/JSON structure)
│  ├─ Sync Script Template
│  ├─ Validation Script Template
│  └─ Hooks for Custom Automation
│
└─ CHANGELOG & VERSIONING
```

---

## Section Files in `~/.config/`

### `~/.config/BOOTSTRAP.md`
- **Audience:** You on a new machine (or someone following your template)
- **Content:**
  - Prerequisites check
  - Clone/symlink strategy
  - Validation after sync
  - First-boot sequence
  - Rollback procedures

### `~/.config/ZSH_GUIDE.md`
- **Audience:** Understanding your zsh setup
- **Content:**
  - ~/.zshrc file anatomy
  - ~/.config/zsh/ directory structure
    - functions/
    - aliases/
    - completions/
    - plugins/
    - 00-env.zsh (CRITICAL)
  - Load order (with actual commands)
  - Custom functions explained
  - Common customizations

### `~/.config/STRUCTURE.md`
- **Audience:** "Where do I put X?"
- **Content:**
  - Full ~/.config tree (actual, not template)
  - Each directory's purpose & contents
  - File ownership chart (hand-maintained vs. app-generated)
  - Files to sync vs. .gitignore
  - How to add new sections

### `~/.config/DEPENDENCIES.md` (Enhanced)
- **Audience:** "Why does Y break when X fails?"
- **Content:**
  - Cascade chain (zshrc → 00-env.zsh → LaunchAgents → services)
  - Environment variable map
  - Timing windows
  - Failure modes ranked by severity
  - Recovery per component

### `~/.config/INIT_SEQUENCE.md` (Enhanced)
- **Audience:** "What exactly happens at startup?"
- **Content:**
  - Precise timeline (T+0 to T+30s)
  - Shell types (login vs. non-login)
  - LaunchAgent behavior
  - Service initialization order
  - How to measure & debug

### `~/.config/TROUBLESHOOTING.md` (Phase 1)
- Already exists; link to it

---

## Automation Reference Section

### Machine-Readable Config Map
**File:** `~/.config/config-metadata.yaml` or `.json`

```yaml
version: "1.0"
machine_template: "macOS-arm64"
sections:
  zsh:
    root: ~/.config/zsh
    critical_files:
      - 00-env.zsh
    env_vars:
      - name: ZSH_CONFIG
        source: 00-env.zsh
        inherited_by: [launchagents, services]
  launchagents:
    root: ~/Library/LaunchAgents
    bootstrap_window_ms: 500
    depends_on: [zsh.00-env.zsh]
  
validations:
  - name: zshrc_loads
    command: grep -q "source.*00-env" ~/.zshrc
  - name: env_vars_set
    command: source ~/.config/zsh/00-env.zsh && [ -n "$ZSH_CONFIG" ]
```

This allows:
- **Sync scripts** to read what to sync
- **Validation scripts** to know what to check
- **Automation frameworks** to configure other machines
- **Documentation generators** to stay current

---

## Build Plan

| Section | Type | Effort | Approach |
|---------|------|--------|----------|
| CONFIG.md (master) | Guide + Index | 1h | Manual outline + cross-links |
| BOOTSTRAP.md | Guide | 1.5h | Your existing bootstrap knowledge + template |
| ZSH_GUIDE.md | Guide | 2h | Audit actual ~/.config/zsh; document each file |
| STRUCTURE.md | Reference | 1.5h | Tree dump + metadata + rationale |
| DEPENDENCIES.md | Technical | 1h | Enhance Phase 1 doc with automation context |
| INIT_SEQUENCE.md | Technical | 1h | Enhance Phase 1 doc + add non-login shell details |
| config-metadata.yaml | Reference + Automation | 1.5h | Schema + population from audit |
| Sync + Validation Script Templates | Reference | 2h | Bash templates that read metadata.yaml |

**Total estimate:** ~11 hours (with parallel sections via subagents: ~5 hours wall time)

---

## Questions Before We Build

1. **Metadata format preference:** YAML or JSON?
2. **Sync strategy for template use:** Symlinks, rsync, git submodule, or explicit copy-with-overrides?
3. **Automation scope now vs. later:**
   - Just the templates + metadata now?
   - Working Bash scripts that you can use immediately?
4. **Services to document:** Which should config-metadata.yaml track?
   - Ollama? Brain2? LaunchAgents? All?
5. **Keep Phase 1 docs** (`QUICK-START.md`, `UNKNOWN-AUDIT.md`) **in ~/.config**, or archive them?
