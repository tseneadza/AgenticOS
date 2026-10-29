# BOOTSTRAP.md — New Machine Setup Guide

**Purpose:** Set up this ~/.config on a fresh macOS machine or replicate your system configuration to another computer.

**Time Required:** 15-30 minutes (depending on your choice of sync method)

---

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Choose Your Sync Strategy](#choose-your-sync-strategy)
3. [Step-by-Step Setup](#step-by-step-setup)
4. [Validation](#validation)
5. [Troubleshooting First Boot](#troubleshooting-first-boot)
6. [Rollback Procedures](#rollback-procedures)

---

## Prerequisites

Before you start, ensure you have:

- **macOS** (10.15+) with zsh as default shell
- **Homebrew** installed (`/opt/homebrew/bin/brew` or `/usr/local/bin/brew`)
- **Git** installed (`brew install git` if missing)
- **Curl** installed (usually pre-installed)
- **Python 3** or **yq** (for YAML parsing in validation scripts)
- **Source machine:** Access to the machine with the working ~/.config

### Quick prerequisite check:

```bash
# Check macOS version
sw_vers -productVersion

# Check zsh is default
echo $SHELL | grep -q zsh && echo "✓ zsh is default" || echo "✗ zsh not default"

# Check Homebrew
which brew > /dev/null && echo "✓ Homebrew installed" || echo "✗ Install Homebrew first"

# Check Git
git --version > /dev/null && echo "✓ Git installed" || echo "✗ Install Git"

# Check Python or yq
python3 -c "import yaml" > /dev/null 2>&1 && echo "✓ Python with YAML" || echo "⚠ Install: pip install pyyaml"
```

---

## Choose Your Sync Strategy

Pick the method that matches your situation:

### **Option A: Symlink (Recommended for same machine)**
- ✓ Best for keeping in sync with git
- ✓ Changes immediately visible
- ✓ Easiest to revert
- ✗ Requires source to be stable
- ✗ May not work over network

**Use this when:** Syncing within the same physical machine or trusted NFS.

```bash
# Source is at ~/source-config, target at ~/.config
ln -s ~/source-config ~/.config
```

### **Option B: Rsync (Recommended for other machines)**
- ✓ Works across network
- ✓ Portable and reliable
- ✓ Fine-grained control over what syncs
- ✗ Manual sync required
- ✗ No automatic updates

**Use this when:** Replicating to a different machine or need portable copy.

```bash
rsync -av --delete ~/Codehome/.config/ ~/.config/
```

### **Option C: Git Submodule (For dotfiles repo)**
- ✓ Full version control
- ✓ Reproducible across machines
- ✓ Easy to maintain
- ✗ Requires git submodule knowledge
- ✗ Extra complexity

**Use this when:** You're maintaining a dotfiles repository.

```bash
cd ~/dotfiles
git submodule add <config-repo-url> config
# Then link or sync to ~/.config
```

### **Option D: Automated Script (Uses config-sync.sh)**
- ✓ Intelligent method detection
- ✓ One command to rule them all
- ✓ Validation included
- ✗ Less control over process
- ✗ Requires metadata.yaml

**Use this when:** You want zero thinking.

```bash
./config-sync.sh /path/to/source/.config
```

---

## Step-by-Step Setup

### **Method 1: Using config-sync.sh (Easiest)**

```bash
# 1. Get the script (from source machine)
curl -o config-sync.sh https://[your-repo]/config-sync.sh
chmod +x config-sync.sh

# 2. Run the sync
./config-sync.sh ~/Codehome/.config

# 3. Follow prompts (script will:
#    - Detect your sync method
#    - Show you what will be synced
#    - Ask for confirmation
#    - Execute the sync
#    - Validate the result

# 4. Verify setup (script runs this automatically, or:)
./config-validate.sh
```

### **Method 2: Manual Rsync**

```bash
# 1. On target machine, backup any existing ~/.config
if [ -d ~/.config ]; then
  mv ~/.config ~/.config.backup.$(date +%s)
  echo "Backed up to ~/.config.backup.*"
fi

# 2. Sync from source
SOURCE_HOST="source-machine"
SOURCE_USER="$USER"
rsync -av --delete \
  "${SOURCE_USER}@${SOURCE_HOST}:${HOME}/Codehome/.config/" \
  ~/.config/

# 3. Validate
./config-validate.sh
```

### **Method 3: Manual Symlink**

```bash
# 1. Clone config to a stable location (if needed)
git clone [your-config-repo] ~/config-repo

# 2. Backup existing ~/.config
if [ -d ~/.config ]; then
  mv ~/.config ~/.config.backup.$(date +%s)
fi

# 3. Create symlink
mkdir -p ~/.config  # Create parent if needed
ln -s ~/config-repo ~/.config

# 4. Verify the symlink
ls -la ~ | grep config
# Should show: config -> /Users/...../config-repo

# 5. Validate
./config-validate.sh
```

---

## Validation

After syncing, run the validation suite to verify everything is correct:

### **Quick Health Check (30 seconds)**

```bash
# Run from ~/.config directory
./config-validate.sh --quick
```

**Expected output:**
```
✓ Directory structure intact
✓ All critical files readable
✓ Metadata.yaml valid
✓ Environment variables set
✓ Zshrc sources 00-env.zsh
```

### **Full Validation (2 minutes)**

```bash
# Comprehensive check
./config-validate.sh --full

# Or with verbose output
./config-validate.sh --verbose
```

**This checks:**
- File ownership and permissions
- Configuration format (YAML, JSON, etc.)
- Critical files readable
- Metadata consistency
- Backup status
- Git status (if in a repo)
- Disk usage and cache

### **Detailed System Boot Check (after shell restart)**

```bash
# Test the full boot sequence
source ~/.zshrc

# Verify environment variables
echo "ZSH_CONFIG: $ZSH_CONFIG"
echo "OLLAMA_HOST: $OLLAMA_HOST"
echo "BRAIN2_VAULT: $BRAIN2_VAULT"

# Check LaunchAgents loaded
launchctl list | grep -E "agentic|ollama"

# Test services are online
curl -s http://localhost:11434/api/version | head -1

# Full system health
/opt/homebrew/bin/bash scripts/config-validate.sh --report
```

---

## Troubleshooting First Boot

### **Problem: "zsh: command not found: [something]"**

**Cause:** Environment variables or functions not loaded.

**Fix:**
```bash
# 1. Force zshrc reload
source ~/.zshrc

# 2. Check if 00-env.zsh was sourced
grep "00-env" ~/.zshrc

# 3. Check if 00-env.zsh exists and is readable
[ -r ~/.config/zsh/00-env.zsh ] && echo "✓ File exists" || echo "✗ File missing"

# 4. Source 00-env.zsh directly to find errors
source ~/.config/zsh/00-env.zsh

# 5. Restart shell
exec zsh
```

### **Problem: "LaunchAgents not loading" or services down**

**Cause:** Environment not inherited, or LaunchAgent plist broken.

**Fix:**
```bash
# 1. Check if LaunchAgents are loaded
launchctl list | grep agentic

# 2. Load missing agents
launchctl load ~/Library/LaunchAgents/com.agentic-os.sidecar.plist

# 3. Check for errors
cat ~/Library/Logs/com.agentic-os.sidecar.log

# 4. Verify environment was inherited
launchctl getenv OLLAMA_HOST

# If empty, restart the agent:
launchctl unload ~/Library/LaunchAgents/com.agentic-os.sidecar.plist
launchctl load ~/Library/LaunchAgents/com.agentic-os.sidecar.plist
```

### **Problem: "Permission denied" on config files**

**Cause:** Files have wrong ownership or permissions.

**Fix:**
```bash
# Fix ownership
chown -R $(whoami) ~/.config

# Fix permissions (user read/write, group/other read)
chmod -R u+rw,go+r ~/.config
chmod -R u+rwx,go+rx ~/.config/*/  # Add execute on directories
chmod 600 ~/.config/zsh/00-env.zsh   # Sensitive file
```

### **Problem: "rsync: Permission denied" during sync**

**Cause:** Source machine authentication or permissions.

**Fix:**
```bash
# Check SSH key access
ssh -v user@source-machine "ls ~/.config" 2>&1 | head -20

# If needed, copy SSH key to source
ssh-copy-id user@source-machine

# Then retry rsync with verbose
rsync -avvz --delete \
  user@source-machine:~/Codehome/.config/ \
  ~/.config/
```

### **Problem: "Validation failed" after sync**

**Cause:** Incomplete sync or format issues.

**Fix:**
```bash
# Run detailed validation
./config-validate.sh --verbose --report > validation-report.txt

# Check the report
cat validation-report.txt

# Common fixes:
# - Re-sync critical files
# - Fix permissions (see above)
# - Check metadata.yaml is present
# - Verify YAML syntax

# Try a clean sync if previous was interrupted
rm -rf ~/.config && ./config-sync.sh ~/source/.config
```

---

## Rollback Procedures

### **Rollback to Backup**

If something goes wrong, you have a backup:

```bash
# 1. Stop any running services
launchctl unload ~/Library/LaunchAgents/com.agentic-os.sidecar.plist

# 2. Move current config to trash
rm -rf ~/.config
mv ~/.config.backup.* ~/.config

# 3. Restart shell
exec zsh

# 4. Validate restored config
./config-validate.sh --quick
```

### **Rollback to Previous Git Commit**

If you're syncing from a git repo:

```bash
cd ~/.config  # (or wherever your config lives)

# See recent changes
git log --oneline -5

# Rollback to previous commit
git checkout HEAD~1

# Or rollback to a specific commit
git checkout <commit-hash>

# Verify rollback
git status
source ~/.zshrc
```

### **Rollback a Single File**

If only one file got corrupted:

```bash
# From source machine, re-sync just that file
rsync -av ~/Codehome/.config/zsh/00-env.zsh user@target:~/.config/zsh/

# Or if using git
cd ~/.config
git checkout HEAD -- zsh/00-env.zsh
```

---

## After Setup: Next Steps

Once validation passes, you're ready!

1. **Verify services are running:**
   ```bash
   ./config-validate.sh --report
   ```

2. **Reload your shell:**
   ```bash
   exec zsh
   ```

3. **Test a few commands:**
   ```bash
   # These should work if everything is set up
   osa-restart          # AgenticOS control
   switch-prompt        # Change shell prompt
   alias               # Should show custom aliases
   ```

4. **Read the other docs:**
   - [CONFIG.md](CONFIG.md) — Overview
   - [ZSH_GUIDE.md](ZSH_GUIDE.md) — Understand your shell
   - [DEPENDENCIES.md](DEPENDENCIES.md) — Understand how it all connects
   - [TROUBLESHOOTING.md](TROUBLESHOOTING.md) — When things break

---

## Additional Resources

- **[CONFIG.md](CONFIG.md)** — Master index and quick links
- **[config-metadata.yaml](config-metadata.yaml)** — Machine-readable configuration map
- **[STRUCTURE.md](STRUCTURE.md)** — Directory reference and file organization
- **[TROUBLESHOOTING.md](TROUBLESHOOTING.md)** — Extended troubleshooting guide
- **[DEPENDENCIES.md](DEPENDENCIES.md)** — System dependency cascade
- **[INIT_SEQUENCE.md](INIT_SEQUENCE.md)** — Boot timeline and service initialization

---

## Questions?

1. Check [TROUBLESHOOTING.md](TROUBLESHOOTING.md) for common issues
2. Run `./config-validate.sh --verbose` to get detailed diagnostics
3. Check the log files mentioned in [INIT_SEQUENCE.md](INIT_SEQUENCE.md)

**Happy bootstrapping!** 🚀
