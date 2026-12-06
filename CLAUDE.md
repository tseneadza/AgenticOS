# Agentic OS — agent instructions

## Session-budget rule (cost control)

Tony works on this project across Claude session windows to stay within
plan limits ("do the work when it's free"). All agents working in this
repo must follow this cycle:

1. **Work normally** while session capacity is available.
2. **Checkpoint before stopping.** If you are close to a session/usage
   limit (or asked to wrap up), stop starting new work and write a
   continuation note to `docs/CONTINUATION.md` containing: what was
   completed, what is in progress (file + line specifics), exact next
   steps, and any commands needed to verify.
3. **Never leave the repo broken** at a checkpoint — finish or revert the
   in-flight edit so the GUI builds and workflows run.
4. **ALWAYS COMMIT (and push) at session end** (Tony's standing rule,
   2026-07-10 — "there is no harm with that"). Do not leave finished work
   sitting uncommitted for review "next time"; sessions are stateless and
   uncommitted trees rot. Split into logical commits when the tree mixes
   sessions, but never end a session with a dirty tree of completed work.
5. **On resume** (new session after reset), read `docs/CONTINUATION.md`
   first, do the work, then clear or update the note.
6. Prefer cheap verification (targeted greps, single builds) over broad
   re-exploration to conserve budget.

## Debugging rule (evidence over theory, locked 2026-08-14)

For any bug, error, regression, or "still broken / same behaviour" report,
**load and follow the `debug-discipline` skill BEFORE theorizing or editing**
(`~/.claude/skills/debug-discipline/`). The non-negotiables:

1. **Reproduce on the REAL failing path first.** If the user hits it via the
   WebSocket chat UI, reproduce over that WebSocket — never validate on an
   easier adjacent path (a sync POST route, a unit test with synthetic input)
   and call it proof. (This rule exists because a WS-streaming hang was
   repeatedly mis-called "fixed" off clean POST + unit-test runs, 2026-08-14.)
2. **"Fixed" requires re-reproducing the fix on that same path** and watching
   the symptom disappear. Green tests / clean smoke tests on the wrong path are
   not verification.
3. **Believe the user over your own indirect tests.** "Still broken" is ground
   truth; go find what your test missed.
4. **Every claim points at an observation made this session** (a log line, a
   captured frame, real output) — not at code-reading. Reading code makes
   hypotheses, never conclusions.
5. **Attribute cause only with a with/without experiment** on the real path
   (stash/toggle → restart → reprobe); confirm the running process actually
   loaded the change (start-time vs edit-time, grep the running file, right
   venv/port/bundle) before concluding anything.

## Glossary rule

**Read `docs/GLOSSARY.md` early in any session** (mirrored at
`~/tonys-neural-vault/OSA/08 - Systems/Agentic OS/GLOSSARY.md`) — it defines the
acronyms and project-specific terms used across the docs and codebase
(Sidecar, Hub, Constitution, HITL, OSA, AGUI, FR/TR, checkpointer,
HUD, and so on). **Keep it current.** Any change that introduces a new
acronym or non-obvious term to the docs or code must also add an entry
to the glossary in the *same change* — same rule as `CHANGELOG.md` /
`roadmap.md`. Both copies (docs + Brain2) must stay in sync; the
`docs/` copy is authoritative.

## Build protocol (osa-build, adopted 2026-12-06)

All phase and feature work follows the global `osa-build` skill and the
agent team in `~/.claude/agents/` (see `~/.claude/CLAUDE.md`): BA interview
→ spec sign-off → Creative Content mockup gate for UI → Full-Stack Dev ⇄ QA
→ Reviewer (/age) + `security-verifier` → /cure + Docs → commit + push →
CONTINUATION checkpoint. Roster is proposed at kickoff and Tony confirms.

## Testing subagent rule (locked with Tony, 2026-07-11; updated 2026-12-06)

Repo-versioned subagent definitions live in `.claude/agents/`. The
standing pattern:

1. **Test authorship is delegated** to the global `qa` subagent
   (`~/.claude/agents/qa.md`) for any phase/feature build that needs a test
   file. `test-author` is RETIRED (kept for history). QA writes tests
   only — never production code — and reports suspicions instead of
   coding around them.
2. **The subagent's green run is NOT verification.** The supervising
   session must (a) read the test diff, and (b) independently re-run the
   FULL suite before commit. No exceptions.
3. **`security-verifier` is MANDATORY** before committing any diff that
   touches the security spine: `tools/system/_harness.py`,
   `tools/system/_policy.py`, `core/constitution.py`, the `system_mcp` /
   `approval_required` blocks of `config/constitution.yaml`, or dispatch
   in `tools/osa_system_mcp.py`. Available on request for anything else.
   (Precedent: 15a shipped green with a kwargs-payload bypass; fresh eyes
   on the diff caught it.)
4. **Dead subagent = untrusted tree.** If a subagent dies mid-task (spend
   limit, crash), its partial work must be reviewed or discarded before
   any other work proceeds — never build on top of it blind. (This has
   happened twice: brain-switching v2 and the orphaned 15b fs_mcp.py.)
5. **Spend-limit fallback:** if subagent runs hit the plan limit, drop to
   the documented inline mode (build + test in the main session) and note
   it in the CONTINUATION checkpoint.

## Project conventions

- Phase numbering follows the **renumbered PRD** (`Brain2/01 - Projects/
  PRDs/Agentic OS - Full PRD.md`): 1 Core Orchestration, 2 Tauri GUI,
  3 GUI Navigation Shell (FR-36–39), 4 Shell Integration, 5 Brain2
  Workflow Agents, 6 Codehome Deep Integration. `docs/roadmap.md` must
  match this numbering.
- Docs policy: documentation updates land in the same change that alters
  behavior (`docs/CHANGELOG.md`, `docs/roadmap.md`).
- GUI design principle #7: **new paradigm = new nav link** — never add
  another always-on dashboard panel for a new interaction paradigm.
- Sidecar port 5130 is registered in `hub/docs/PORT_ASSIGNMENTS.md`
  (TR-10); register any new port before use.
- **Database rule (locked 2026-07-02, Phase 13a):** MySQL (`agenticos`
  schema) is the one and only database; **SQLAlchemy is the sole DB access
  layer** — no new raw `mysql.connector` code, no new SQLite stores. Tests
  run against the real `agenticos_test` schema via
  `gui/sidecar/tests/conftest.py` fixtures (never in-memory SQLite for new
  tests). Schema changes go through `gui/sidecar/models.py` + idempotent
  ALTERs in `gui/sidecar/migrations.py` (create_all never ALTERs). Legacy
  exceptions being retired in Phase 13f: `news_db.py`, `tasks_db.py`, the
  SQLite-bound test files, and the raw CREATE DATABASE bootstrap in `db.py`.
  LangGraph's `data/state.db` checkpointer moves to MySQL in its own future
  phase.

## Real filesystem rule (NO SANDBOX ILLUSIONS)

**When Tony says "work on your real filesystem" or "I give you permission to work in the real world":**

1. **NEVER** give instructions for Tony to run commands. Instead:
   - Use `computer-use` tools to directly interact with his Mac
   - Use `Read`/`Write`/`Edit` tools for file operations on /Users/tonyseneadza paths
   - Create files, modify configs, generate assets — DO IT, don't describe it

2. **NEVER** assume shell commands will work. Instead:
   - For filesystem tasks: Use Read/Write/Edit directly
   - For running commands: Create a script file and ask Tony to execute it
   - For UI tasks: Use computer-use (screenshot, click, type, etc.)

3. **Pattern to avoid:** Saying "run `npm run tauri -- dev`" without first ensuring all prerequisite files (icons, configs, etc.) actually exist on disk.

4. **Pattern to use:** Write the missing files first using Write tool, then ask for the build command.

## Icon handling rule (NO REGENERATION ISSUES)

**For app icon work:**

1. **Source of truth:** `gui/desktop/src-tauri/icons/icon.png` (512×512 or larger)
   - This is the ONLY file that should be manually edited
   - All other icon files are auto-generated from this source
   - Keep it in version control

2. **Auto-generated files (never edit manually):**
   - `32x32.png`, `64x64.png`, `128x128.png`, `128x128@2x.png`
   - `icon.icns` (macOS, generated during Tauri build)
   - `icon.ico` (Windows, generated during Tauri build)

3. **When changing the icon:**
   - Update `icon.png` in `gui/desktop/src-tauri/icons/`
   - Run: `cd gui/desktop && npm run tauri icon src-tauri/icons/icon.png`
     (regenerates the full set: .icns, .ico, all sized PNGs, Windows/Android/iOS)
   - Run: `rm -rf src-tauri/target && npm run tauri dev` to rebuild
   - All five files in `tauri.conf.json` → `bundle.icon` must exist or the build fails

4. **See:** `gui/desktop/ICON_SETUP.md` for detailed icon instructions

## Tauri desktop build/run + tray rule (learned 2026-06-28, the hard way)

1. **Native features only appear in a real build, not `tauri dev`.** Frontend
   (theme CSS/JS) hot-reloads under `tauri dev`, but Rust/config/capabilities only
   take effect after a recompile — and **macOS menu-bar tray icons (`NSStatusItem`)
   do NOT render from the raw `cargo run`/`tauri dev` binary.** To test the tray,
   build + run a bundle:
   `cd gui/desktop && npm run tauri -- build --debug --bundles app && open src-tauri/target/debug/bundle/macos/"Agentic OS.app"`.
2. **`tauri::RunEvent` has NO `Reopen` variant in Tauri 2.11** — referencing it
   fails to compile (which silently leaves the last-good binary running under dev).
   Dock-icon-reopen needs another mechanism; don't use `RunEvent::Reopen`.
3. **`tauri::include_image!(path)` embeds at COMPILE time and does NOT rebuild when
   only the image file's CONTENT changes.** After regenerating that PNG, `touch`
   the source (`src-tauri/src/lib.rs`) to force a recompile, or the old bytes stay embedded.
4. **Tray icon source must be small** (~32×32). A large image (e.g. 256×256) makes
   the status item oversized and it disappears.
5. **Tray icon ≠ Dock icon.** Dock/app icon = `icon.icns`; tray = whatever
   `include_image!` points to. To change ONLY the tray, do NOT run `npm run tauri icon`
   (it overwrites `icon.icns` and changes the Dock). If you did, revert with
   `git restore gui/desktop/src-tauri/icons/`.
6. **Verify Rust on the Mac, not the sandbox.** The assistant sandbox (Linux) can't
   build the macOS Tauri app. Use the on-device shell: `cd gui/desktop/src-tauri && cargo check`.
   Background long runs with `nohup … >log 2>&1 & disown`; clean up strays with
   `pkill -f 'target/debug/desktop'` / `'Agentic OS.app/Contents/MacOS'`.
7. **Two windows, shared origin:** `main` + `hud`. Cross-window state uses Tauri
   events (`emit`/`listen`, needs `core:event:default`) or shared `localStorage`.
   Theme persists to `localStorage 'agentic-os.theme'`; HUD stays in sync via the
   `theme-changed` event.
8. **macOS Tahoe "Allow in Menu Bar" permission (learned 2026-06-29).** macOS 26+
   defaults NSStatusItem visibility to OFF for new apps. The tray icon creates
   successfully but doesn't render. Fix: user must enable in System Settings →
   Menu Bar. This is NOT a Tauri bug. The app has a first-launch onboarding dialog
   (FR-61b) that guides the user through this — marker file at
   `~/Codehome/AgenticOS/data/.tray_onboarding_shown`.
9. **Close-to-hide + ExitRequested.** To keep the app resident behind the tray
   icon, TWO things are needed: (a) `on_window_event` catching `CloseRequested`
   → `api.prevent_close()` + `window.hide()`, AND (b) `RunEvent::ExitRequested`
   → `api.prevent_exit()` in the `.run()` handler. Without (b), Tauri quits when
   all windows are hidden. Real quit goes through `PredefinedMenuItem::quit` /
   Cmd+Q, which triggers `RunEvent::Exit`.
10. **`open` reuses running instances.** If `/Applications/Agentic OS.app` is
    already running, `open …/debug/bundle/macos/Agentic OS.app` silently focuses
    the installed copy instead of launching the debug build. Kill the installed
    process first: `pkill -f '/Applications/Agentic OS.app'`.
11. **Install debug build to /Applications** for full testing:
    `cp -R src-tauri/target/debug/bundle/macos/"Agentic OS.app" /Applications/`
    then re-sign with `codesign --force --deep --sign "Apple Development: Antwan Seneadza (M36AVUL3XW)"`.

## GUI / frontend rule (NO SILENT STYLE BUGS)

> NOTE (2026-06-28): design tokens were promoted out of `App.css :root` into
> `gui/desktop/src/theme.css` (FR-60) — `:root` (terracotta default) plus
> `[data-theme="cyber|future|term"]` blocks; new tokens `--accent2/--sans/--radius/
> --border-w/--glow`. theme.css is the single source of truth; treat the App.css
> reference below as "the same tokens, now in theme.css".

**Before building or editing any React view/component in `gui/desktop/`,
read `docs/gui-frontend-conventions.md`.** Key rules, each learned the hard way:

1. **Use only the theme tokens defined in `gui/desktop/src/App.css` `:root`**
   (`--text`, `--text-dim`, `--bg`, `--bg-panel`, `--bg-inset`, `--border`,
   `--border-soft`, `--accent`, `--green`, `--red`, `--yellow`, `--mono`).
   There is NO `--fg` / `--fg-muted`. Undefined CSS vars fail **silently** and
   wreck the visual hierarchy with no error — grep any pasted component for
   `var(--` and confirm every token exists.
2. **RSS/feed work**: the feed catalogue + categories live in **MySQL** (schema
   `AgenticOS`, tables `news_feeds` / `news_categories`) via
   `routes/news_db.py` + `routes/api_news.py`, managed in the ⚙ Settings drawer.
   They are NOT hardcoded — `news_db._SEED_*` only seeds an empty DB on first
   run. In `_fetch_rss` (`app.py`): extract images BEFORE stripping HTML; don't
   over-truncate summaries (cap `[:2000]`); restart the sidecar to clear the
   15-min feed cache (and to pick up any Python change).
3. **"Show more" toggles**: gate on measured DOM overflow, not `text.length > N`.
4. **Verify edits persisted** — read the region back after editing a large file;
   a tool reporting success is not proof the change is on disk.
5. The Tauri build can't run from the assistant sandbox — hand Tony the exact
   `npm run tauri dev` / sidecar-restart command and verify by reading diffs.

## API registration rule (Codehome → AgenticOS)

**Every HTTP endpoint must appear in the in-app API Explorer**
(`gui/desktop/src/components/HubApiExplorer.jsx`). When you add, rename, or
remove a route — a sidecar route in `gui/sidecar/` (FastAPI @ :5130) or a Hub
endpoint (@ :8085) — you MUST update that file's `ENDPOINTS` array in the SAME
change. A shipped endpoint missing from the Explorer is incomplete.

- Sidecar entries: `server: "sidecar"`, full path including `/api`
  (e.g. `/api/news/rank`).
- Hub entries: omit `server`, path relative to `/api` (e.g. `/cards`);
  use `rootPath: true` for Hub root paths like `/health`.
- Full contract, checklist, and the recommended auto-discovery approach
  (Explorer reads the sidecar's `/openapi.json`) are in
  `docs/api-registry.md`. Read it before adding any API.

## Cowork-surface rules (learned 2026-07-24)

When the session runs in the Cowork desktop surface (not Claude Code CLI),
these operational facts apply:

1. **On-device commands go through the macOS shell helper** (MacOS-MCP), and
   git / cargo check / vitest / npm builds all work normally from it.
   Background anything long (`nohup … > /tmp/x.log 2>&1 & disown`) — helper
   calls have short timeouts.
2. **NEVER touch TCC-protected folders (~/Downloads, ~/Desktop, ~/Documents)
   from the shell helper** — the permission prompt can't be answered and the
   call hangs to timeout. Repo (~/Codehome), ~/Brain2, and /tmp are safe. If
   a file is needed from a protected folder, ask Tony to move/upload it.
3. **Large file reads blow the tool token limit** (CONTINUATION.md is ~200KB)
   — read with head/tail/offset, never whole.
4. **`test-author` and `security-verifier` subagents are not spawnable from
   this surface.** Documented fallback: author tests inline, note it in the
   commit/CONTINUATION, and flag security-spine diffs for a review pass in a
   Claude Code session.
5. **Repo-versioned skills (`.claude/skills/`) load in Claude Code sessions
   but NOT in Cowork** — Cowork skills install via Settings → Capabilities.
   Put lasting procedure in the repo skill + docs; don't assume Cowork picks
   it up.
6. Uploaded archives may not contain what their name implies (an "Enhanced
   app views mockup" zip contained only handoff docs, not the mockup) —
   list contents before building on assumptions.
