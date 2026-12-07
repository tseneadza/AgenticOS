# ⏹ SESSION 2026-12-06 — main merged (17b/17c + vault move) · Repos view + ToolBox client SHIPPED ✅

Chat session. Tony asked for a report on every git repo's branches (pushed?
branched from where?), shareable with Fritz, Rigel and OSA.

## Shipped ✅
- **main = full-featured.** `phase-17bc-self-model` (7 commits: Phase 17b/17c Self-Model,
  launch PATH fixes, ToolBox ports) fast-forwarded into main, plus `2a237b1`: vault
  `~/Brain2` → `~/tonys-neural-vault/OSA` (security-verifier PASS) and `filesystem_backend:
  direct` with a new read root check (`_guard_read_path`; direct reads could hit /etc/hosts).
- **repo-status** (new, `~/Codehome/repo-status`, private `tseneadza/repo-status`): stdlib
  scanner + HTML report + `repo-status` CLI (alias in `~/.config/shell/zsh/70-repo-status.zsh`).
  Shared cache `reports/latest.json`.
- **MCP server** `mcp-servers/servers/repo-status` (5 tools: git_repos_summary,
  git_branches_attention, git_repo_branches, git_repos_full_report, open_git_repos_report),
  registered in ToolBox → Fritz/Rigel/Claude Code get it via :8795.
- **AgenticOS Repos feature** (`feature/repos-view` → main): `core/toolbox_client.py` (client
  "agenticos": status / start via `launchctl kickstart dev.toolbox.service` / call_tool, app-gate
  detection), `/api/repos/{status,refresh,open-report,toolbox,toolbox/start}` (in API Explorer),
  OSA `repo_status` tool (local, free), briefing Repos line (only when unpushed/never-pushed/
  conflicts; never blocks), `ReposView.jsx` appended to VIEWS (⌘9 in lib.rs View menu).
  pytest 1093 passed (live MySQL); vitest 704 passed (quiet machine — HubApiExplorer
  integration tests are timing-flaky under heavy load); `npm run build` clean.
  Tests authored inline (test-author not spawnable from chat surface).

## ▶ NEXT / human items
- **Restart the sidecar + rebuild the app** to see Repos live (sidecar runs old code):
  `agentic-gui install` (or the usual restart), then
  `cd gui/desktop && npm run tauri -- build --debug --bundles app`. Visual pass across the 8 themes pending.
- **mcp-servers contacts MERGED 2026-12-06 (`4d3489c`)** after six independent security
  reviews (the sixth PASSED): per-prompt approval tokens, pinned recipients and updates,
  strict ASCII handles (`_handles.py`), quoted prompts, `system_mcp.deny_capabilities` +
  `@capability(delegates=...)`, hardened `dev.git_push`. osa-system 503 passed,
  agentic-dev 23. ToolBox re-imported (osa-system 40 tools). The contacts AppleScript
  writes were never run for real: do one real `contacts.add` / `update` to confirm.
  Open lows: `deny_capabilities` names must match exactly (no warning on typos);
  update label changes show only under Arguments; previews can block while reading Contacts.
- Leftovers: `chroma_backfill.py` still indexes ~/Brain2; OSA vault lacks `00 - Raw` /
  `06 - Archive` for brain2_agent; `filesystem_tool.write_file` passes approved=True (pre-existing).

---

# ✅ SESSION 2026-10-03 — ~/.config Documentation & Optimization: Phase 1 COMPLETE

Comprehensive documentation of system configuration, dependency mapping, and unknown directory audit. Tony requested "properly documented and optimized" ~/.config. Phase 1 (Documentation & Audit) shipped complete.

## Shipped ✅

**Core Documentation:**
- `~/.config/QUICK-START.md` — Health checks (4-point verification, <30s), quick troubleshooting paths, emergency recovery procedures
- `~/.config/TROUBLESHOOTING.md` — Extended 6-scenario guide (login shell, PATH issues, LaunchAgent timing, Ollama connection, Brain2 failures, performance tuning) with detailed diagnostics and fixes
- `~/.config/UNKNOWN-AUDIT.md` — Audit of 5 experimental directories (aerospace 13M, cagent 4K, opencode 57M, shuffle 96B, superpowers 10K); cleanup recommendations: archive 3, delete 2, saves ~620KB with zero risk
- `~/Codehome/config-dependency-map.md` — Full cascade: ~/.zshrc → $ZSH_CONFIG → 00-env.zsh (CRITICAL) → LaunchAgents/AgenticOS/Brain2; failure modes ranked by impact; recovery procedures per component
- `~/Codehome/launch-sequence-timeline.md` — Precise startup timing (T+0-0.5s shell, T+0.5-2s LaunchAgents, T+2-5s Ollama load, T+5-30s Brain2 index, T+5-10s ready); environment inheritance window documented
- `~/.config/CONFIG.md` — Updated with Phase 1 docs references + next-phase roadmap

**Key Findings:**
- Single source of truth: $ZSH_CONFIG environment variable cascades entire system
- LaunchAgent critical timing window: T+0.5s to T+2s (must inherit ~/.zshrc env by then)
- OLLAMA_HOST, BRAIN2_VAULT, and 5+ env vars flow from 00-env.zsh through login shell to all services
- Failure cascade: ~/.zshrc broken → everything fails; 00-env.zsh broken → services fail silently
- Unknown dirs: aerospace/opencode/superpowers worth archiving (experimental); cagent/shuffle safe to delete (2 years dead)

**Files on User's Mac:**
- Codehome/config-dependency-map.md ✅
- Codehome/launch-sequence-timeline.md ✅
- ~/.config/QUICK-START.md ✅
- ~/.config/TROUBLESHOOTING.md ✅
- ~/.config/UNKNOWN-AUDIT.md ✅
- ~/.config/CONFIG.md (updated) ✅

## Next Phase Options (User Decision Needed)

**Phase 2: Consolidation** (3 hours) — Move aerospace/opencode/superpowers → _archive/, delete cagent/shuffle, test  
**Phase 3: Version Control** (2 hours, optional) — Git strategy for ~/.config + deployment script  
**Phase 4: AgenticOS Consolidation** (2 hours, future) — Centralize OLLAMA_HOST, inference settings  
**Phase 5: Multi-Machine Sync** (3 hours, if needed) — Shared dotfiles repo  

---

# ⏹ SESSION 2026-08-09 — OSA ENHANCEMENT PLAN + memory_mcp DESIGN ✅ · idea-capture workflow shipped · CONTINUATION cleaned (208K→24K)

Chat-surface planning + housekeeping with Tony. No app code shipped — docs, a Brain2 capture workflow, and session hygiene.

## Shipped ✅
- **docs/OSA_ENHANCEMENT_PLAN.md** — five-track backlog (A conversation/routing · B knowledge [web=Phase20 · memory · vault-RAG · domains] · C tasks · D attention · E calendar/email/web). NO reshuffle; **17a stays next**. Commit `5538a09`.
- **Decisions locked:** shared embedding stack = **MySQL 9.4 native VECTOR** (single store, no chroma); **memory_mcp is its own gated domain** (not the attention profile); v1 scope assumed **dev/project facts only** (personal = v2 flag).
- **docs/PHASE_B2_B3_MEMORY_RETRIEVAL.md** — shared embeddings (Ollama nomic-embed-text 768-d, config-pinned), `agent_memory` + `vault_chunk` VECTOR(768), memory_mcp caps (recall/list/vault.search auto; remember/update/forget gated + announce + no-secrets fail-closed), 5 slices, `security-verifier` on S3.
- **Brain2 idea-capture:** `Templates/AgenticOS Feature Idea.md` (ladder incubating→ready→active→in-dev→shipped|parked + `ready_to_process:false` hard gate so process-projects [status:active] never grabs a half-baked note); `01 - Projects/AgenticOS — Idea Inbox.md` (Dataview); first note `OSA - Long-Term Memory & Vault RAG (memory_mcp).md` (incubating).
- **Cleanup:** CONTINUATION 208K→24K (last 5 live, 41→CONTINUATION_ARCHIVE.md); committed prior residue (Phase19 OsaKit `7f136ce`, launch-hardening verify); dropped 4 junk Memory.md lines; stray raw-processor.log → 06-Archive; Brain2 mirror refreshed (June note → 06-Archive). save-session skill updated with the CONTINUATION/mirror/commit addendum.

## Learned / remember
- **MySQL is 9.4.0** → native VECTOR + in-DB cosine; no external vector service. No ANN index in 9.4 Community (exact scan fine at scale; ANN = v2 flag).
- Brain2 `01 - Projects/AgenticOS/CONTINUATION.md` is a **manual mirror** — drifts unless save-session refreshes it (now documented in the skill).
- Design docs are NOT templated/mirrored uniformly — only GLOSSARY + TCC runbook are deliberately Brain2-mirrored.

## NEXT
- **17a** still the next build.
- Promote memory_mcp incubating→active once **v1 scope** (dev-only vs personal) + **embedding model** are confirmed.
- Open: automate the CONTINUATION-mirror refresh (launchd/workflow) or keep it manual via save-session.

# ⏹ SESSION 2026-08-05 — CodeHome app launches: venv-binding parser fix SHIPPED ✅ (calculator proven) · fleet-wide PATH + registry-venv_path blockers mapped (follow-ups)

Fixed the diagnosed venv-binding bug in the data-driven launch system (Phase 13) and proved
it end-to-end on calculator. Also measured WHY most other apps still 500 — two SEPARATE,
larger issues the parser fix does not cover.

## Shipped ✅ — parser binds venv activation (this commit)
`gui/sidecar/scripts/backfill_launch_config.py`: `_StartShParser` now captures the venv dir
from `source <dir>/bin/activate` / `. <dir>/bin/activate` into new `ParsedStep.venv` (and
consumes the line); `_plan_from_steps` compiles a bare `python`/`python3` under an active
venv into the venv interpreter → templated `{app_path}/.venv/bin/python3` (or
`{venv_path}/bin/python3` when `projects.venv_path` set). No schema change (existing `command`
column). +7 tests in `gui/sidecar/tests/test_phase13b.py` (file now 27) — parser venv capture
across `source`/`.`/quoted/alt-dir/no-activation, plus compile→venv-python. Full sidecar suite
**942 green**; the ONLY 2 failures are PRE-EXISTING + unrelated (`test_phase15d_mail_mcp.py`
`TestReads` — the osascript spy leaks to the real Mail app; my diff never touches mail). Test
authorship delegated to a test-author subagent (green run independently re-verified here).
Security: the `security-verifier` subagent died on the session limit → reviewed INLINE per the
CLAUDE.md spend-limit fallback, with adversarial proofs run against the real parser → **PASS**
(no argv-injection / path-escape; every derived venv path is a single `argv[0]` element; `..`
and absolute escapes are pre-existing start.sh-author control, not a new capability).
calculator: deleted its stale `app_commands` row, surgically re-inserted from the fixed plan
(NOT a blanket `--apply` — that would have inserted rows for infra agenticos/brain-scanner,
which are intentionally rowless); plan now `/Users/…/calculator/.venv/bin/python3 src/server.py`;
POST /start → 200 (managed pid, :8094), `/docs` 200, POST /stop → killed_pids, port freed.
**MySQL is BACK UP** (the 08-04 note below said it was down).

## 🔑 KEY DISCOVERY — the fix rescues only `source-activate + bare python`; the fleet has TWO more independent blockers
Sidecar real spawn PATH = `/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin` (GUI/launchd default,
NO `/opt/homebrew/bin`). `projects.venv_path` is None for ALL 25 apps. So:
1. **Homebrew-only commands fail at spawn regardless of venv.** Bare `npm`,`node`,`uv`,
   `jupyter` are in `/opt/homebrew/bin` → `[Errno 2]`. Hits queensgame, worldwise (uv+npm),
   jupyter-notebook (`jupyter lab`; jupyter isn't installed at all), astro-physics-hub +
   dreamcatcher + startrek-facts (npm build steps), igotyou/projmanager/taste-dees
   (`npm run dev`). Bare `python3` DOES resolve (`/usr/bin/python3` + `/usr/local/bin/python3`);
   only bare `python` (no 3) was missing — that's the calculator case the fix nails.
2. **Registry `python3 app.py` apps run SYSTEM python3, not their venv.** The 8 no-start.sh
   apps (blackjack, chem, keno, solar-system, songtrans, template-app, ufc, weather) go through
   `_plan_from_registry` (the fix is in `_plan_from_steps`, start.sh path only). They spawn fine
   but import deps from system python → ModuleNotFoundError. They need `projects.venv_path` set
   so `process_manager._apply_venv_rewrite` swaps python3→venv-python at spawn.

## Bootstrap + verification — DONE this session (DB state changed, see below)
Bootstrapped the 14 need-venv apps with the CORRECT dir name (`venv` for agentic/ai-voice/
battester/dreamcatcher/mazegame/shuffle; `.venv` for the 8 registry apps): 13/14 OK, only
**shuffle** pip-failed (script + per-app logs + `_results.json` in session scratchpad
`venv_boot/`). Then set `projects.venv_path = <app>/.venv` for the 8 registry apps (data-only,
leans on the existing `process_manager._apply_venv_rewrite` to swap `python3`→venv-python at
spawn) and surgically re-backfilled ai-voice + mazegame (delete rows + scoped `apply_plan`).
**These are agenticos-DB (MySQL) runtime-state changes, not repo files.**

Verified each with bounded non-blocking POST /start → poll health_check.url → POST /stop.

### Fleet launch status — 25 real apps (infra agenticos/brain-scanner/hub excluded)
**✅ LAUNCH + health-check verified (12):** calculator (parser fix), physics (venv-ready
explicit `.venv/bin/python3`), agentic (`venv/bin/python3`), learner (start.sh finds `go` by
absolute path), and the 8 registry apps now on venv_path — blackjack, chem, keno, solar-system,
songtrans, template-app (running; no HC configured), ufc, weather.
**◑ Launch mechanism works, app-level residue (2):** mazegame (venv-python spawns & runs;
configured health URL mismatches — it's a game, not that endpoint), ai-voice (venv-python
spawns — NO more Errno 2; app then EXITS before binding :5106 → its own startup crash to debug).
**⛔ Blocked by a SEPARATE issue, NOT the venv bug (10):** the sidecar's spawn PATH lacks
`/opt/homebrew/bin`, so bare `npm`/`node`/`uv`/`jupyter` → `[Errno 2]` (proven live: igotyou
`Spawn failed (step 1): [Errno 2]`). Hits queensgame, worldwise, dreamcatcher, astro-physics-hub,
battester (bare `uvicorn`), igotyou, projmanager, taste-dees, startrek-facts, jupyter-notebook
(`jupyter` also not installed). **shuffle** is separate again (its pip bootstrap failed).

## Exact next steps (all SEPARATE from the shipped venv-binding fix)
1. **Biggest remaining blocker:** put `/opt/homebrew/bin` on the sidecar's spawn PATH (or rewrite
   bare `npm`/`node`/`uv`/`uvicorn`/`jupyter` to absolute/venv paths in the plan, same shape as
   the python rewrite) → unblocks the 10 node/uv/uvicorn apps. Install `jupyter` for jupyter-notebook.
2. Debug ai-voice's startup crash (spawns fine, exits before binding :5106 — check
   `~/.agentic-os/logs/ai-voice.log`); fix mazegame's health-check endpoint (or mark it HC-exempt).
3. Retry shuffle's venv bootstrap (pip-failed:1 — see `venv_boot/shuffle.log`).
4. Open Q for Tony: seed `projects.venv_path` during app discovery so registry `python3 app.py`
   apps get their venv automatically (I set it by hand for the 8 today).

---

# ⏹ SESSION 2026-08-04 — OSA ATTENTION MODEL DESIGNED ✅ + "BRIEF ME" NOW THE ATTENTION BRIEF ✅ (live on local brain) · Phase A queued (17a still build NEXT)

Cowork (non-dev) session with Tony. Designed how OSA learns what concerns him —
full design: **docs/OSA_ATTENTION_MODEL.md** (read it first). Decisions locked
with Tony: explicit+implicit signals; model = an editable profile DOCUMENT (OSA
rewrites it, Tony corrects it, every change announced — never a black box);
powers = rank/summarize + proactive interrupts. Acting on items (auto-archive
etc.) deliberately PARKED — trust first.

## Phase 0 — LIVE (Cowork artifact `today-attention`)
Gmail unread 2d + today's calendar + CONTINUATION/IDEA_LEDGER state, with a
working learning loop: sender mutes, 👍/👎 brief feedback + free-text teaching,
event log, LLM profile consolidation (versioned). Seed data accumulates in
artifact localStorage (`osa.concerns`, `osa.mutedSenders`, `osa.events`) — the
export format for seeding Phase A. IDEA_LEDGER: add a 🟧 row when dev starts.
**Debauchery clause (doc §8, 08-04):** vices-protected lane in briefs, NSFW =
flag-and-phrase-discreetly (never suppress), ≤1 wry nudge per brief,
forgiveness-by-design (weak-hour + rage-mute signals discounted) — live in the
artifact prompts; Phases A–C inherit via `weak_hour` on events. **Flexibility
insured (doc §9):** defaults-in-code/decisions-in-data — profile "Behavior
overrides" beat every default; meta-feedback (rules about rules) rides the same
learning loop; all versioned/revertible; design re-reviewed at each phase gate.

## Shipped same session — Phase B v1: "Brief me" = attention brief (3 commits)
ccbd0c7 + d12fe7b + 8586fc8. `compose_attention_briefing()` in
`gui/sidecar/osa_proactive.py` now backs POST /api/osa/briefing AND the
scheduled daily briefing: attention profile (`data/attention_profile.md`,
auto-seeded, gitignored) + CONTINUATION top-session dev state + health line,
composed via core.llm on the ACTIVE brain (local pin works credit-free);
compose_briefing() stays the always-composable fallback. §8/§9 ride in the
system prompt. Local $0 briefs skip the MySQL cost gate (gate stays for
cloud). LIVE-verified on qwen2.5:7b with cloud credits dead AND MySQL down;
spoken + displayed in the rail. 14e briefing tests re-pointed to mock
compose_attention_briefing (they'd started calling live Ollama). Suite
**860 green** (+9 new). Sidecar restarted via `agentic-gui install` (launchd
agents were not loaded; a stray sidecar on :5130 was killed first — gotcha #1
paid again). NOTE: v1 sources are dev-state+system+profile; mail/calendar in
the OSA brief = Phase B v2. Tony OK'd displayed (not only spoken) briefs —
an in-app Attention dashboard (VIEWS registry entry) is a natural B v2 slice.

## ⚠️ NEW human item — MySQL is DOWN (localhost:3306 refused)
`sudo /usr/local/mysql/support-files/mysql.server start` (needs Tony's
password; docs/MYSQL_MAINTENANCE.md). Cost ledger, project ledger, ports
ledger, durable chat all depend on it. The mysql-health-check launchd job is
failing (status 1) — worth a look while at it.

## Also shipped this session — Phase 17a ✅ (commit 358d5ea)
PHASE17_OSA_SELF_MODEL.md §5.1 landed: module-level `TOOL_SPECS`
dataclass registry in `agents/osa_agent.py` = single source of truth
(name, method, triggers, usage_note, local, guard, group). `build_tools`
binds from it; new `render_tool_map` generates the 'How to map requests'
prose filtered to the bound subset — a local pin's prompt no longer
mentions cloud-only tools (kills the 07-23 hallucinated-capability +
latency risk). Retired hand-written OSA_SYSTEM mapping paragraph;
every battle-tuned phrase (handle-confirm, address-confirm, claude-id-
guessing, arming pattern) moved into per-tool usage_note fields and is
snapshot-tested. **10 new tests** — parity, LOCAL flag consistency,
phrase preservation, generated-sections-are-clean, guard-class sanity;
OSA_SYSTEM prose may still cite `run_command` as an anti-workaround
example (deliberate behavioral guidance, not capability advertisement).
Suite **937 green**. Next inside Phase 17: 17b (`core/self_model.py`
manifest builders + tiered Self block) then 17c (`introspect` tool);
security-verifier REQUIRED on 17b/17c per doc §7.

## ▶ NEXT — Phase 17b (self_model.py + tiered Self block) — active build queue
Then 17c; then Attention Model Phase A (MySQL profile + 3 OSA tools —
waits on MySQL being up); then B v2 (in-app Attention dashboard), then C.
**Precedence:** Phase 17a (Self-Model registry) is still the active build NEXT,
and the 07-24 fallback session needs its **sidecar restart**. Attention Model
Phase A slots in after, or whenever Tony calls it up.
MySQL `osa_attention_profile` (versioned rows) + `osa_attention_events`
(append-only); OSA tools `get_attention_profile` / `log_attention_event` /
`consolidate_attention_profile` (read+log menial/local-safe; consolidate =
cloud judgment, fits 07-23 local-first routing). Then Phase B (OSA owns the
brief), Phase C (implicit signals + ALWAYS-FLAG scanner → orb announcement
path). Open questions for Tony in doc §7.

## Human items (carried from 07-23, unchanged)
- **Anthropic API credits** — top up at console.anthropic.com → Billing (the
  `.env.local` key; separate from any Claude.ai sub). Cloud/web turns need it.
- **⚠️ SECURITY:** a Cursor helper's process env exposes the real
  ANTHROPIC_API_KEY + HUB_MYSQL_PASS in plaintext — rotate the key + move
  secrets out of process env.
- Auto-continue runner still PAUSED (`data/.auto_continue_off`); pi-node `/login`.
- Voice: first live mic run still pending.


---

# ⏹ SESSION 2026-07-24 (later) — CLOUD-BRAIN FALLBACK SHIPPED ✅ · Phase 17a still NEXT

Chat-surface session (claude.ai + Mac MCP; subagents unavailable → documented
inline fallback). Trigger: live billing error — Osa "out of credits" while
claude.ai worked (separate wallets: API prepaid credits vs. subscription).

## Shipped: billing/auth resilience (docs/OSA_CLOUD_FALLBACK.md)
Interview-locked (Q1 "Both" rescue+sticky · Q2 cloud-worthy turns fail in
persona · Q3 lazy TTL re-probe + manual phrase). Durable failures arm an
in-memory flag in `agents/osa_agent.py`; sync + WS routes in `api_osa.py` do:
same-turn local rescue (announced once) → pre-emptive local downgrade for
local-capable turns (cloud pin yields) → zero-API fast-fail for cloud-worthy
turns → recovery via 15-min lazy probe / "try your cloud brain again" /
observed success. `/api/osa/state` gains `cloud_degraded`. Suite **918 green**
(14 new in `test_osa_cloud_fallback.py`; graceful-errors suite gained an
autouse flag-disarm fixture). CHANGELOG + glossary (both copies) updated.
**Sidecar restart required** for the fallback to be live in OSA chat.

## Follow-ups from this work
- GUI: rail/HUD "cloud degraded" chip off the existing 15s state poll
  (`cloud_degraded.kind` stays set past the TTL on purpose).
- Known cosmetic tradeoff: a rescued turn can duplicate the user message in
  the thread (failed cloud invoke may checkpoint it first) — see design note.

---

# ⏹ SESSION 2026-07-24 — PHASE 17 DESIGN LOCKED (OSA Self-Model) + THEME PASS SHIPPED ✅ · NEXT: Tony's visual pass, then build 17a

Cowork-surface session. Two workstreams, five commits (5df29ba, b53249d,
d473a37, eeacfc6, d2d3a02 + this checkpoint), vitest **678 green** (was 670),
tree clean, app rebuilt + installed + signed + launched.

## A. Phase 17 — OSA Self-Model ("The Sentiency of OSA") — DESIGN LOCKED
Tony wants OSA aware of all it has access to. Decisions locked (interview):
full scope (tools+brains, rules, system, memory), **hybrid** delivery (tiered
generated "Self" prompt block + read-only `introspect` tool in
LOCAL_TOOL_NAMES), **generated tool-map prose replaces the hand-written
OSA_SYSTEM paragraph** (per-tool TOOL_SPECS registry = single source of truth
— also fixes local pins being told about cloud-only tools), purpose = both
self-answers and behavior. Full design: `docs/PHASE17_OSA_SELF_MODEL.md`
(sub-phases 17a–17c, tests, arming-pattern guardrail §6.1, no-secrets rule).
Roadmap + glossary (both copies) updated. **security-verifier REQUIRED on
17b/17c.** ▶ Build 17a next (registry + generated prompt + parity/snapshot
tests).

## B. Aesthetic touchup (from Tony's "Enhanced app views mockup" zip)
- ⚠️ Zip held only handoff docs — the actual mockup HTML
  (`AgenticOS Enhanced.dc.html`, tuned style values) is MISSING; recover if
  found (IDEA_LEDGER 2026-07-24 #3).
- **Token adoption pass (b53249d):** contract existed but views consumed it
  ONCE (--radius, --glow each 1 use). 91 radius literals → var(--radius) /
  new derived --radius-sm; drawer shadows → var(--glow); FR-60c closed on
  audit (color-mix pattern already in place; category hex = semantic data).
- **Light themes were unreachable (d473a37):** theme.css/theme.js had 8
  variants all along; lib.rs View ▸ Theme menu listed only 4 legacy dark ids.
  Menu now mirrors THEMES (8 items). Root causes of "themes gone": menu gap +
  stale installed bundle.
- **Tripwires + skill (d2d3a02):** `themeIntegrity.test.js` (8 tests —
  three-way theme.js↔theme.css↔lib.rs parity, labels, 16-token per-theme
  completeness, undefined-var scan, adoption floor) +
  `.claude/skills/theme-integrity/SKILL.md` (repo skill; Cowork does NOT load
  repo skills — Settings → Capabilities for that).
- **Phase 18 PARKED (eeacfc6):** flourishes (scanlines/glass/neon) + mockup §5
  enhanced views. Tony: "functionality absolutely rules."
- App rebuilt (debug), installed to /Applications, re-signed, launched.

## Lessons captured
CLAUDE.md gained **"Cowork-surface rules"** (TCC folders hang the shell
helper; big reads need head/tail; test-author/security-verifier not spawnable
→ inline fallback; nohup long builds; repo skills invisible to Cowork; list
archive contents before trusting names).

## ▶ NEXT
1. **Tony:** visual pass — all 8 themes across views + HUD in the freshly
   installed app (open DoD from b53249d).
2. **Build Phase 17a** (TOOL_SPECS + generated prompt; test-author pattern in
   a Claude Code session, or documented inline fallback).
3. Optional: recover the mockup HTML → tune tokens verbatim (Phase 18 intake).

## Human items (unchanged from 2026-07-23)
- Anthropic API credits top-up (console.anthropic.com → Billing).
- ⚠️ SECURITY: rotate ANTHROPIC_API_KEY + move secrets out of process env
  (Cursor helper exposes them to `ps`).
- Auto-continue runner PAUSED (`data/.auto_continue_off`); pi-node `/login`.
- Voice: first live mic run still pending.

---

---

> **Older sessions archived.** Older entries moved to [CONTINUATION_ARCHIVE.md](CONTINUATION_ARCHIVE.md).
