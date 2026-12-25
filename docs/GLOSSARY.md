# AgenticOS — Glossary

> **Purpose.** Canonical definitions for acronyms, project-specific terms,
> and technical concepts used across AgenticOS docs, code, and Brain2 notes.
> New to the project? Read this alongside `docs/README.md` and
> `docs/architecture.md`.
>
> **Maintenance policy.** This glossary is **living**. Any change that
> introduces a new acronym, project term, or non-obvious technical concept
> to the docs or codebase must also add an entry here — in the *same
> change*, same rule as `CHANGELOG.md` / `roadmap.md`. If you find a term
> in-repo that isn't here, add it. Outdated or missing entries are a bug.
>
> **Mirror.** A copy of this file lives at
> `~/tonys-neural-vault/OSA/08 - Systems/Agentic OS/GLOSSARY.md`. Keep them in sync (this
> file is authoritative; Brain2 mirrors it).
>
> **Last full pass:** 2026-07-07 (Phase 14e shipped, Phase 13f pending).

---

## Contents

1. [Core project vocabulary](#1-core-project-vocabulary)
2. [Phases, planning, and process](#2-phases-planning-and-process)
3. [Architecture and runtime](#3-architecture-and-runtime)
4. [Persistence and data](#4-persistence-and-data)
5. [Frontend, desktop, and GUI](#5-frontend-desktop-and-gui)
6. [Voice, LLM, and OSA](#6-voice-llm-and-osa)
7. [Unix, macOS, and system ops](#7-unix-macos-and-system-ops)
8. [Web, protocols, and general tech](#8-web-protocols-and-general-tech)

---

## 1. Core project vocabulary

Terms coined by or specific to AgenticOS / Tony's stack.

**AgenticOS** — This project. A personal agentic desktop OS built on a
FastAPI sidecar (port 5130), a Tauri/React desktop GUI, LangGraph
workflows, and a MySQL backend (schema `agenticos`). Repo:
`~/Codehome/AgenticOS/`.

**AGUI** — "Agent UI." The WebSocket event stream (`/ws/agui`) the sidecar
uses to push live workflow state — step starts/ends, token deltas, tool
calls, interrupts — to the desktop GUI. See `gui/desktop/src/api.js`
(`connectAgui`).

**Approval Queue** — GUI-side counterpart to the CLI's `input()` prompt.
When a workflow hits `requires_approval: true` and LangGraph raises
`interrupt()`, the sidecar's `runner.py` parks the paused run on this
queue; the desktop GUI resolves it over HTTP so the human can approve or
deny. See [constitution.md](constitution.md).

**Brain Scanner** — The Phase 16 in-app viewer for the Brain2 vault (was the
FR-50 "Obsidian Viewer" placeholder; view id `brain-scanner`, ⌘6). Three
panes: `VaultTree` (left), `BrainOrb` node cloud (center), `NoteReader`
(right), all sharing one `selectedPath`. Backend is the vault API
(`gui/sidecar/routes/api_vault.py`): `/api/vault/tree|note|graph`, path-scoped
to the vault root. Design: `docs/PHASE16_BRAIN_SCANNER.md`.

**Brain2** — Tony's Obsidian-based personal knowledge management vault at
`~/Brain2/`. AgenticOS reads it freely (spec, research, notes) and writes
to it only through the guarded filesystem tool into allowlisted roots.
Not to be confused with an AI's "brain" — it's a note vault.

**Codehome** — Tony's monorepo-style parent workspace at `~/Codehome/`,
holding 20+ personal projects. AgenticOS discovers and manages sibling
apps in Codehome via `app.json` manifests.

**Constitution** — The runtime-enforced safety model. Defined as YAML in
`config/constitution.yaml`, enforced in `core/constitution.py` at every
tool-call boundary. **Enforcement, not advisory** — a violation raises an
exception that halts the run (CLI exit code 2). See
[constitution.md](constitution.md).

**Continuation (CONTINUATION.md)** — The single-file session handoff
document at `docs/CONTINUATION.md`. Every session must checkpoint here
before ending: what shipped, what's in flight (file + line specifics),
exact next steps, verification commands. The next Claude session reads
this file first. See `CLAUDE.md` §"Session-budget rule".

**Governor / Governing Agent** — The top-level agent that supervises other
agents and enforces the Constitution during tool use. Lives in
`agents/governor.py`. Distinct from the OSA agent.

**Hub** — Historically an external Go server on port 8085 that discovered
and controlled Codehome apps. **RETIRED as of Phase 9d (late June 2026).**
Its functionality was absorbed into the sidecar natively via
`core/app_registry.py` and `core/process_manager.py`. Port 8085 is marked
RETIRED in `hub/docs/PORT_ASSIGNMENTS.md`. The name "Hub" persists in
`HubApiExplorer.jsx`, `tools/hub_mcp.py`, and older docs — treat those as
"Hub-era APIs, now sidecar-served."

**HUD** — "Heads-Up Display." A compact secondary Tauri window
(`gui/desktop/src/Hud.jsx`) that surfaces OSA presence, alerts, and status
without opening the full app. Shares origin with the `main` window; state
sync uses Tauri events. Distinct from "the HUD panel" in the dashboard.

**OSA** — The voice-driven ambient assistant introduced in Phase 14. Wake
word is "OSA". Working expansion: *Orchestrated System Assistant*
(pending Tony's final wording). Modeled on JARVIS in role, not identity.
Fully local voice pipeline: openWakeWord → faster-whisper → Piper. See
[PHASE14_OSA_ASSISTANT.md](PHASE14_OSA_ASSISTANT.md).

**OSA System MCP** — The Phase 15 capability layer (`tools/system/`, stdio
server `tools/osa_system_mcp.py`) giving OSA and Claude Desktop/Code governed
access to Tony's Mac — terminal, filesystem, iMessage, mail — dual-mode and
Constitution-guarded at the capability layer. See `skills/osa-system-mcp`.

**Sidecar** — The FastAPI Python service that is the OS's beating heart.
Listens on port **5130**. Serves the workflow runner, panel data APIs,
AGUI WebSocket, PTY WebSocket, `/api/apps`, `/api/osa/*`, and everything
else the GUI consumes. Started via `./.venv/bin/python -m gui.sidecar`.
Source: `gui/sidecar/`.

**Soul.md / Memory.md** — Persistent identity + memory files
(`config/Soul.md`, `config/Memory.md`) injected into every LLM turn by
`core/soul.py`. Soul is the persona (voice, values); Memory is
accumulated context.

**ponytail** — A Claude Code/Cowork skill (external plugin) that forces the
laziest solution that actually works: question whether code needs to exist
(YAGNI), reach for stdlib/native before dependencies, prefer the shortest
working diff. Tony runs it to conserve tokens and avoid over-engineering
(levels: lite / full / ultra).

**`promote-to-system`** — A reusable Claude skill that graduates a shipped
project from `01 - Projects/` to `08 - Systems/` in Brain2 and creates the
Operations note. Part of Tony's Codehome → Brain2 flow.

**repo-status** — Tony's git repo/branch status tool (`~/Codehome/repo-status`):
scans his repos for unpushed / never-pushed branches, would-conflict merges,
dirty trees, stale and no-remote repos, and writes a JSON + HTML report. Served
as an MCP server behind ToolBox (`repo-status.git_repos_full_report`,
`git_repos_summary`, `git_branches_attention`, `git_repo_branches`,
`open_git_repos_report`). AgenticOS's Repos view, OSA's `repo_status` tool and
the briefing's Repos line all read it through ToolBox, never by import.

**ToolBox** — Tony's shared MCP gateway (`~/Codehome/ToolBox`), a LaunchAgent
(`dev.toolbox.service`) serving streamable HTTP at `http://127.0.0.1:8795/mcp`
(address in `~/.toolbox/service.json`; JSON status at `GET /status`). Agents
see three tools — `need`, `call`, `request` — and ToolBox starts the servers
behind it on demand. AgenticOS connects as MCP client `agenticos` via
`core/toolbox_client.py`. **App gate:** when ToolBox's Settings → Apps is set
to make new apps ask first, an unknown client's calls are refused until Tony
allows it; AgenticOS reports that as error kind `app_blocked`.

**ToolBox approval** — a yes/no question a backend MCP server (e.g. `osa-system`
`contacts.add`) asks Tony during a `call`. ToolBox no longer forwards it as MCP
elicitation (it can't work under MCP 2026-07-28); it brokers the approval and
pushes it to the calling app over an authenticated SSE stream (ToolBox
`docs/APPROVALS.md`). AgenticOS authenticates as app `agenticos` with a bearer
token (`toolbox token agenticos`; stored in `AGENTICOS_TOOLBOX_TOKEN` or the 0600
file `~/.agentic-os/toolbox_token`), runs an `ApprovalListener` in the sidecar
(`gui/sidecar/toolbox_approvals.py`) and shows each as a card in the OSA rail,
the HUD and the Agent chat; it can also be answered by typed or spoken yes/no.
Separate from the **HITL** queue (`/api/approvals`), which parks workflow runs.
The sidecar answers with the stored `text_hash` (a SHA-256 of the exact question);
the GUI never sees or sends it. "Allow 5 / 10 min" = a ToolBox *grant*: the same
app asking the identical thing is auto-approved for that long.

---

## 2. Phases, planning, and process

**FR** — "Feature Requirement." A numbered requirement from the PRD,
e.g. FR-28 (a dashboard panel). Grep for `FR-\d+` to find them in docs.

**HITL** — "Human In The Loop." A design pattern where an automated
process pauses and awaits explicit human approval before continuing.
Implemented in AgenticOS via LangGraph `interrupt()` + `Command(resume=)`
on the CLI, and via the Approval Queue in the GUI.

**MVP** — "Minimum Viable Product." The smallest thing that proves the
core loop end-to-end. Phase 1 was AgenticOS's MVP.

**Phase (Phase 1, Phase 13a, etc.)** — A numbered work unit in the
renumbered PRD. Phases 1–7 are complete; recent history includes Phase 9
(Hub Absorption), Phase 10 (Governor smoke tests), Phase 13 (Data-Driven
Launch System — 13a shipped, 13f pending), Phase 14 (OSA, in progress).
Canonical list: `docs/roadmap.md`. Phase numbering must match the PRD.

**PoC** — "Proof of Concept." A throwaway spike proving an idea is
feasible before real implementation.

**PRD** — "Product Requirements Document." The master spec.
`Brain2/01 - Projects/PRDs/Agentic OS - Full PRD.md` is authoritative.
Phase numbering in `docs/roadmap.md` must match the PRD.

**Sub-phase (Phase 9a, 9b, 9c, 9d)** — A phase split into serial slices,
each independently committable. Used when a phase is too big to land as
one change.

**TR** — "Technical Requirement." Numbered like FRs (e.g. TR-03, TR-07,
TR-10) but describing an implementation constraint rather than a user
feature. TR-10 is "sidecar on port 5130." Grep for `TR-\d+`.

**YAGNI** — "You Aren't Gonna Need It." Don't build functionality until it's
actually required — speculative generality is waste. The first rung of the
`ponytail` ladder ("does this need to exist at all?").

---

## 3. Architecture and runtime

**Agent** — A plain Python module in `agents/` exposing an `ACTIONS` dict
of `action(state: dict) -> dict` functions. No classes, no framework
coupling. Current agents: `brain2`, `hub`, `briefing`, `governor`, and
`osa_agent` (Phase 14).

**AGENT_REGISTRY** — The dict in `core/orchestrator.py` mapping agent
names in `workflows.yaml` to their `ACTIONS` dicts. Adding an action means
adding a function to that dict — no other wiring.

**Allowed roots (System MCP)** — The directory allowlist confining every
`fs.*` capability (`system_mcp.fs.allowed_roots`; default `~/Codehome` +
`~/Brain2`). Paths are symlink-resolved before the check, so a link inside
a root pointing outside resolves outside. Outside the roots is a hard DENY
that approval cannot override — in both strict and effect modes. Phase 15b.

**Capability (System MCP)** — One guarded, registered system function in
`tools/system/` (e.g. `macos.run_command`). Registered via the
`@capability` decorator in `_harness.py`, which applies the Constitution
guard at registration — so OSA (in-process import) and Claude Desktop/Code
(stdio MCP) hit the identical governed function. "One guard, both doors."
Phase 15.

**Checkpoint / Checkpointer** — LangGraph's mechanism for persisting the
full graph state after every node. AgenticOS uses
`langgraph-checkpoint-mysql`'s `PyMySQLSaver` against the `AgenticOS`
schema; tables are `checkpoints`, `checkpoint_blobs`, `checkpoint_writes`,
`checkpoint_migrations`. Makes HITL interrupts durable across process
restarts.

**Effect class** — A capability's side-effect severity: `read` /
`mutate` / `irreversible`. Drives the Phase 15 safety ladder: in `strict`
mode only auto-marked capabilities and allowlisted terminal commands run
without approval; in `effect` mode reads auto-run and
mutates/irreversibles halt to approval. Denylist patterns deny in BOTH
modes. Config: `constitution.yaml` `system_mcp` block.

**Effect mode** — The Phase 15 safety posture live since 15e
(`system_mcp.mode: effect`, flipped 2026-07-14): read-effect capabilities
auto-run, mutate/irreversible ones gate to HITL approval, denylist patterns
always deny. Replaces `strict` mode (where nearly everything non-allowlisted
gated). For `macos.run_command` the ladder is denylist → allowlist → **Effect
classifier** → approve; strict mode is untouched (it never runs the
classifier). The migration target named in the Phase 15 design §4.1.

**Effect classifier** — The pure, fail-closed heuristic
(`_policy.classify_command`, Phase 15e) that lets **effect mode** auto-run a
non-allowlisted `run_command` ONLY when it is provably read-only. **No model
call** (locked decision) — a code-reviewed static table of read-only binaries
(`READ_ONLY_VERBS`) plus subcommand-aware `git` handling. Returns `"read"`
only if every pipeline segment's leading token is a confirmed read verb and no
mutating shell feature (redirection, substitution, background, chaining/pipe
with a writer, env-assignment prefix) is present; everything unknown or
mutating returns `"unknown"` and gates. Over-gating a read is acceptable;
auto-running a mutate is not.

**Dual-mode** — The OSA System MCP principle: every capability is a plain
Python function OSA imports in-process AND the same function served over one
stdio MCP server to Claude Desktop/Code. One guard governs both doors — never
build a capability that only works through the server.

**FastAPI** — The Python web framework that hosts the sidecar. Async,
Pydantic-based, generates OpenAPI automatically at `/openapi.json`.

**Harness (System MCP)** — `tools/system/_harness.py`: the capability
registry + guard applicator that replaced `hub_mcp.py`'s hand-maintained
if/elif dispatch. `list_tools` is generated from registered schemas;
`dispatch` is a registry lookup. Its companion `_policy.py` is the pure
allow/approve/deny decision function.

**HTTP status codes used deliberately** — `403 approval_required`
(constitution gate), `409` (state conflict, e.g. model not installed),
`422` (unknown-but-valid-shape input), `503` (dependency down —
`news_db.py`/`tasks_db.py` when MySQL is unreachable).

**LangGraph** — The framework AgenticOS uses to model workflows as
directed graphs of Python nodes. Provides native interrupt/resume (HITL)
and pluggable checkpointing.

**MCP** — "Model Context Protocol." Anthropic's open protocol for
LLM ↔ tool servers. AgenticOS uses MCP three ways: (1) the
filesystem tool talks to `@modelcontextprotocol/server-filesystem` over
stdio; (2) `tools/hub_mcp.py` exposes Hub-era operations as MCP tools;
(3) Tony's Claude Desktop connects to third-party MCP servers.

**Orchestrator** — `core/orchestrator.py`. Loads `workflows.yaml`, builds
a linear LangGraph `StateGraph` (one node per step), compiles with the
MySQL checkpointer, and runs it. Owns cost/token accounting and the
interrupt/resume dance.

**ProcessManager** — `core/process_manager.py`. Asyncio-based lifecycle
manager for child processes (managed Codehome apps): venv-Python rewriting,
per-app log files at `~/.agentic-os/logs/<app_id>.log`, graceful stop
(SIGTERM → SIGKILL fallback), port-probe fallback for externally-managed
apps.

**Runner** — `gui/sidecar/runner.py`. Executes workflows in worker threads
on behalf of the GUI, parking `requires_approval` interrupts on the
Approval Queue (the GUI equivalent of the CLI's `input()` loop).

**Scratch root (System MCP)** — A carve-out inside the allowed roots
(`system_mcp.fs.scratch_root`, default `data/osa_scratch`) where
`fs.write_file`/`fs.append` auto-run without approval even in strict mode —
OSA's free workspace. Writes anywhere else inside the roots still halt to
approval. Phase 15b.

**StateGraph** — LangGraph's typed graph primitive. State is a
`TypedDict`; nodes are pure functions; edges connect them.

**Subagent (Claude Code)** — A scoped Claude instance a supervising
session delegates a bounded task to, defined by a markdown file in
`.claude/agents/` (repo-versioned). AgenticOS defines two: `test-author`
(writes test files only; its green run is never the verification of
record) and `security-verifier` (adversarial pre-commit review, MANDATORY
for security-spine diffs). Rules in `CLAUDE.md` "Testing subagent rule":
supervisor independently re-runs the suite; a dead subagent leaves an
UNTRUSTED tree that must be reviewed or discarded.

**TypedDict** — Python typing construct (`typing.TypedDict`) for a dict
whose keys and value types are known statically. LangGraph state is a
`TypedDict` with reducer channels (e.g. `outputs`, `tokens_used`).

**Workflow** — A named sequence of steps declared in
`config/workflows.yaml`. Each step names an agent, an action, and its
inputs. Runs are one execution of a workflow.

---

## 4. Persistence and data

**Autocommit** — A MySQL connection mode where each statement commits
immediately (no explicit `BEGIN`/`COMMIT`). `PyMySQLSaver` requires an
autocommit connection so `saver.setup()` can create checkpoint tables.

**CRUD** — "Create, Read, Update, Delete." The four basic persistence
operations most `*_db.py` modules expose.

**Migration** — An idempotent schema change. AgenticOS runs migrations
via `gui/sidecar/migrations.py` (raw `ALTER`s), separate from
`models.py` (SQLAlchemy `create_all` for new tables). `create_all` never
alters existing tables — that's the migrations file's job.

**MySQL** — The one and only database. Schema `agenticos`. Locked in
Phase 13a (2026-07-02). Config in `~/.agentic-os/.env` (`MYSQL_HOST/
USER/PASS/DB/PORT`). Requires ≥ 8.0.19 (or MariaDB ≥ 10.7.1) for the
LangGraph MySQL checkpointer.

**ORM** — "Object-Relational Mapper." A library that maps Python classes
to SQL tables. **SQLAlchemy is the sole ORM** for AgenticOS (locked Phase
13a). No new raw `mysql.connector` code.

**PyMySQLSaver** — The LangGraph checkpointer implementation from
`langgraph-checkpoint-mysql`. Persists graph state to MySQL for durable
interrupt/resume.

**PK** — "Primary Key." A column (or set) uniquely identifying a row.

**Schema (as in `agenticos` schema)** — In MySQL, "schema" ≡ "database."
The `agenticos` schema holds all AgenticOS tables. A separate
`agenticos_test` schema is used by pytest fixtures (never in-memory
SQLite for new tests).

**SQLAlchemy** — The Python ORM/DB-toolkit AgenticOS uses. Models live in
`gui/sidecar/models.py`; sessions/engines in `gui/sidecar/db.py`.

**SQLite** — File-based DB. **Fully retired for AgenticOS state** (Phase 13a):
MySQL (`agenticos` schema) is the one and only store, `data/state.db` is gone,
and the LangGraph checkpointer is `PyMySQLSaver`. The ONLY `sqlite3` use left in
the codebase is READING Apple's external Messages `chat.db` (Phase 15c,
read-only) — that is macOS's file format, NOT AgenticOS persistence.

**TTL** — "Time To Live." How long a cached value stays fresh before
refresh. `app_registry.py` uses a 60-second TTL cache for Codehome app
discovery.

---

## 5. Frontend, desktop, and GUI

**ARIA** — "Accessible Rich Internet Applications." A W3C spec for
attributes (e.g. `aria-label`) making rich UI accessible to assistive
tech.

**CSS variable / design token** — Custom property like `--accent`,
`--text`. AgenticOS's theme tokens live in `gui/desktop/src/theme.css`
(`:root` for the terracotta default, `[data-theme=…]` for cyber, future,
term). **Never** invent tokens — undefined vars fail silently and break
hierarchy. See `docs/gui-frontend-conventions.md`.

**DOM** — "Document Object Model." The in-memory tree the browser builds
from HTML. React manipulates it via a virtual DOM diff.

**HTMX** — A JS library that lets HTML attributes trigger AJAX requests
and swap fragments. Being considered for the browser-dashboard fallback
(FR-34).

**HubApiExplorer** — `gui/desktop/src/components/HubApiExplorer.jsx`. The
in-app API browser. **Every** HTTP endpoint the app ships must appear in
its `ENDPOINTS` array in the same change that adds/renames the route (see
`docs/api-registry.md`).

**JSX** — JavaScript syntax extension for embedding HTML-like markup in
React components. AgenticOS uses `.jsx` (not TSX) for React source.

**Orb (BrainOrb) / orb node cloud** — The Brain Scanner's center pane
(`gui/desktop/src/components/BrainOrb.jsx`, Phase 16c, behavior revised
2026-07-16): a Canvas-2D pseudo-3D sphere with one solid dot per note
(fibonacci layout in deterministic hash order so folders don't band), one
UNIQUE evenly-spaced hue per group (top-level folder; ungrouped root docs
share a neutral color until they find a group), wikilink edges always
visible as faint depth-faded lines — Obsidian's global graph. Drag to steer:
the orb rotates freely on both axes and a released fling keeps the spin
going in that direction; a <4px press-release is the click/select. Tag nodes
are not rendered (no hollow placeholder dots). Selecting a doc swaps in a
LOCAL-graph orb: the doc
centered (accent + halo + title) with only its linked docs orbiting it,
edges + front-hemisphere labels; click a neighbor to re-center, click empty
space to return to the full collection. No three.js — hand-rolled by locked
decision. Distinct from OSAOrb below.

**Orb (OSAOrb) / orb states** — The JARVIS-style reactor orb
(`gui/desktop/src/components/OSAOrb.jsx`) that renders OSA's presence in the
right rail. Driven by a `data-state` of `idle | listening | thinking |
speaking | alert`; precedence is alert > live voice state > chat/context
state. Voice states come from a 1.5s poll of `/api/osa/voice/state`.

**PTY** — "Pseudo-Terminal." A pair of virtual character devices that
lets a program pretend to be a terminal. AgenticOS's interactive terminal
panel is `xterm.js` in the browser talking to a PTY on the sidecar via
`/ws/terminal`.

**React** — The frontend UI library. AgenticOS uses **React 19** (with
Vite as the bundler).

**Tauri** — Rust-based framework for building native desktop apps with a
web frontend. AgenticOS uses **Tauri 2**. Native window/menu/tray code
lives in `gui/desktop/src-tauri/src/lib.rs`; frontend in
`gui/desktop/src/`. Menu-bar tray icon is an `NSStatusItem`.

**Vite** — Fast frontend dev server / bundler. Serves the React dev build
under `tauri dev` and produces the production bundle for release.

**WCAG** — "Web Content Accessibility Guidelines." The standards
accessibility audits target — AgenticOS aims at WCAG 2.1 AA.

**xterm.js** — A JavaScript terminal emulator running in the browser.
Renders the PTY output stream in the terminal panel.

---

## 6. Voice, LLM, and OSA

**Barge-in** — Interrupting OSA mid-speech. A new wake word, a push-to-talk
press, or mute cancels in-flight Piper playback: `stop_speaking()` terminates
the `afplay` process and abandons the remaining sentence chunks. Design §3.3.

**Capability manifest** — The generated, structured description of everything
OSA has access to (tools, rules, brains, system, memory), built live by
`core/self_model.py` at agent construction. Never hand-authored. Phase 17.

**Claude** — Anthropic's LLM family. AgenticOS routes to Claude (via
`~/.agentic-os/.env` `ANTHROPIC_API_KEY`) for tool-use and heavy
reasoning. Requires a standard `sk-ant-api03-` key; `sk-admin-` keys
cannot call the Messages API.

**Cloud-degraded mode** — OSA's fallback state after a DURABLE cloud
failure (Anthropic billing/auth). An in-memory flag in `agents/osa_agent.py`
arms on the classified error: local-capable turns pre-emptively downgrade to
the local brain, cloud-worthy turns fast-fail in persona with no API call,
and the turn that hit the error gets a same-turn local rescue. Recovery:
lazy 15-min TTL re-probe (the next cloud attempt IS the probe), the phrase
"try your cloud brain again", or any successful cloud turn. Transient errors
(rate-limit / 529) never arm it. Surfaced as `cloud_degraded` in
`GET /api/osa/state`. See `docs/OSA_CLOUD_FALLBACK.md`.

**Conversation mode / follow-up window** — After a spoken reply finishes, an
~8s window (`followup_window_s`) in which the next utterance needs no wake
word. Guarded by an echo check (opens only post-playback), a hallucination
stoplist, and a ≥2-word minimum. See `osa_voice/pipeline.py`.

**Energy gate (`min_rms`)** — An RMS-amplitude floor (default 0.02) a frame
must clear, on TOP of VAD, to count as speech. Rejects a TV or background
media across the room that VAD alone calls "speech." Live-calibrated with Tony
(his voice measured ~7× the TV's frame energy). 0 disables the gate.

**faster-whisper** — A fast, CTranslate2-based reimplementation of
OpenAI's Whisper. Used as OSA's local speech-to-text engine.

**Headless voice test** — A unit test that exercises the voice state machine
without a real microphone or the optional audio deps, by injecting fake
`sounddevice` + `webrtcvad` modules and controlling the per-frame VAD verdict.
Lets CI assert pipeline transitions (e.g. idle-vs-listening) deterministically.
See `gui/sidecar/tests/test_osa_idle_state.py`.

**Introspect (tool)** — Phase 17 read-only, guard-free OSA tool returning
live self-model detail by section (`tools`/`rules`/`brains`/`system`/
`memory`/`all`). In `LOCAL_TOOL_NAMES` so offline OSA can self-describe.
Must never emit secrets.

**JARVIS** — Iron Man's fictional AI assistant. OSA mimics JARVIS's
*role* (calm, competent, always-on) — not copied identity.

**LLM** — "Large Language Model." The pluggable adapter registry in
`core/llm.py` supports four provider types: `anthropic`, `ollama`,
`openai_compatible`, `google`.

**Model aliases (default / fast / local)** — Roles resolved by
`core/llm.py` to actual models. `default` is Claude for reasoning; `fast`
is a cheap Claude tier for quick turns; `local` is an Ollama model for
private/offline use. OSA routes per turn based on need.

**Ollama** — Local LLM runtime. AgenticOS's `core/llm.py` speaks to it
via the `ollama` provider adapter. `ensure_ollama_running()` spawns
`ollama serve` lazily on first use (not at sidecar boot).

**openWakeWord** — A local wake-word detection library. Listens
continuously for "OSA" and gates the STT pipeline.

**Persona** — OSA's voice/values, defined in `config/Soul.md`.
Calm-competent-with-dry-wit + warmth. Addresses Tony as "Tony" or "Sir"
depending on context.

**Piper** — A local neural TTS engine. Produces OSA's spoken responses.

**Presence greeting** — OSA's time-of-day "welcome back" line, shown and
spoken when the app launches or regains focus after being away past a
threshold (~3 min). Templated per bucket (morning / afternoon / evening /
late night, cheek dialed to 3–4) with a pending-items clause. Backend:
`gui/sidecar/osa_greeting.py` + `POST /api/osa/greeting`; wired in `App.jsx`.

**Resting state** — The state the voice pipeline returns to when not in an
active turn: `idle` when voice is enabled with deps present, else `disabled`
(`_resting_state()`). The armed wake loop waits in the resting state (idle)
and flips to `listening` only when VAD detects directed speech (2026-07-09
fix — the orb no longer reads "listening" while merely armed and waiting).

**Self-Model / Self block** — Phase 17 ("The Sentiency of OSA"). The
Self-Model is OSA's awareness of what it has access to, delivered hybrid:
a compact auto-generated "Self block" in the system prompt (tiered — ~12
lines cloud, 3–4 lines local) plus the `introspect` tool for detail.
Absorbs the old Brain-status and voice-awareness special-case lines.

**STT** — "Speech To Text." Voice input → text. OSA uses faster-whisper.

**Tool guardrail (7B tool-calling)** — Local 7B-class models aren't
reliable for tool calls. When a user pins a small local model but the
turn needs a tool, OSA escalates to Claude and marks the reply
`escalated` ("Took Claude for that one"). See Phase 14 brain-switching
work.

**TOOL_SPECS** — Phase 17 per-tool metadata registry in
`agents/osa_agent.py` (name, trigger phrases, usage note, local flag, guard
class, group). Single source of truth: `build_tools` binds from it, the
prompt's tool-map prose renders from it, `introspect("tools")` reports from
it. Replaces the hand-written `OSA_SYSTEM` mapping paragraph.

**TTS** — "Text To Speech." Text output → voice. OSA uses Piper.

**VAD** — "Voice Activity Detection." Frame-level speech/non-speech
classification (via `webrtcvad`) that gates utterance capture: pre-roll until
speech starts, end-of-speech after `end_silence_ms` of non-speech. Paired with
the energy gate (`min_rms`) so background noise doesn't count as speech.

**Wake word** — The trigger phrase ("OSA") that flips the assistant from
passive-listening to active. Detected locally by openWakeWord.

---

## 7. Unix, macOS, and system ops

**Auto-continue runner** — `scripts/auto_continue.sh` + the
`com.agenticos.auto-continue` launchd job (2026-07-11): runs Claude Code
headless (`claude -p`, full-auto per Tony's choice) every 5 hours against
`docs/CONTINUATION.md` so phase work continues across chat-session limits.
Lock file prevents overlap; kill switch = `touch data/.auto_continue_off`;
logs at `~/.agentic-os/auto_continue.log`.

**afplay** — macOS's built-in command-line audio player (`/usr/bin/afplay`).
OSA's voice-OUT plays Piper-synthesized WAVs through it. As a child of the
sidecar, whether its sound reaches the speakers depends on the launch session
(see `skills/osa-sidecar-lifecycle`).

**Apple epoch** — The reference date Apple's Cocoa timestamps count from:
2001-01-01 00:00:00 UTC (978307200 s after the Unix epoch). macOS `chat.db`
stores `message.date` as *nanoseconds* since this epoch;
`messages_mcp._apple_to_iso` converts it to ISO-8601.

**AppleScript / osascript** — Apple's automation scripting language and the
`osascript` CLI that runs it. The Phase 15c/15d plan drives Messages.app and
Mail.app sends via AppleScript (needs macOS **Automation** permission);
Messages scripting is historically flaky, so the design spikes it first.

**attributedBody** — A BLOB column in Messages `chat.db` holding a message's
rich text as a serialized `NSAttributedString` (typedstream). On modern macOS
`message.text` is often NULL and the body lives here. `messages_mcp._body_text`
recovers plain text with a deserialization-FREE printable-byte scan (never
`NSKeyedUnarchiver`), so a hostile blob can't execute code.

**chat.db** — The macOS Messages SQLite database at
`~/Library/Messages/chat.db` (tables `message`, `handle`, `chat`,
`chat_message_join`). The System MCP's iMessage domain
(`tools/system/messages_mcp.py`, Phase 15c) reads it **read-only**; the path is
config-pinned (`system_mcp.messages.db_path`), never a caller arg. Reading
requires Full Disk Access.

**Full Disk Access (FDA)** — A macOS privacy permission (System Settings →
Privacy & Security → Full Disk Access) a process needs to read protected stores
like `chat.db` and Mail. Without it, SQLite returns "unable to open database
file." Granted per-executable — for AgenticOS, the `.venv` python / the sidecar.

**Mail domain (mail_mcp.py)** — Phase 15d capabilities driving Mail.app over
AppleScript (transport locked 2026-07-13; no IMAP, no stored credentials).
Four auto reads (`list_mailboxes`, `list_recent`, `search_mail`,
`read_message`) plus two gated irreversibles (`send_mail`, `reply`). Headers
are reliable; message BODIES may block when not downloaded locally, so
`read_message` fetches the body behind a short timeout and degrades to
headers + a note. The account name is config-anchored
(`system_mcp.mail.account`), never a caller argument.

**Reply recipient re-check** — `mail.reply`'s safety property (fs.move
pattern): Mail itself decides where a reply goes, so the capability reads
back the constructed reply's ACTUAL recipient and, if it differs from the
human-approved `to`, deletes the draft and raises `ConstitutionViolation` —
an approved call can never be redirected, and a forged sender in a listing
can never receive a reply.

**launchd** — macOS's system-wide daemon manager (analog of systemd). Runs
Tony's Brain2 vault-index job and other scheduled tasks. Configured via
`.plist` files.

**NSStatusItem** — macOS API for a menu-bar item. AgenticOS's tray icon.
Requires "Allow in Menu Bar" permission on macOS 26 (Tahoe)+ — new apps
default to OFF, so the icon creates successfully but stays invisible
until the user toggles it. See `CLAUDE.md` §"macOS Tahoe" note.

**PID** — "Process ID." Numeric identifier for a running process. Tracked
in `app_processes` table for managed Codehome apps.

**SIGKILL** — Unix signal (9) that force-terminates a process
immediately; cannot be caught or ignored. AgenticOS falls back to SIGKILL
after a SIGTERM grace period.

**SIGTERM** — Unix signal (15) requesting graceful shutdown. Process can
catch it and clean up. AgenticOS sends this first when stopping managed
apps.

**TCC** — "Transparency, Consent, and Control," the macOS privacy framework
behind permission prompts (Full Disk Access, Automation, Microphone, …). TCC
attaches a permission to the *responsible* process, so a CLI tool launched by
Terminal inherits Terminal's grants — which is why FDA for `chat.db` is granted
to the launcher (Terminal / the app), not just the python binary.

**Text Message Forwarding** — the iPhone→Mac relay that lets Messages.app on
the Mac send/receive plain SMS through the paired iPhone (Settings → Messages
→ Text Message Forwarding on the phone). It's what makes the `SMS` account in
Messages *connected*, and therefore what makes `messages.send_message`'s
iMessage→SMS fallback viable (spike-verified 2026-07-12). Without it, sends to
non-iMessage numbers fail cleanly.

**Venv** — Python virtual environment. AgenticOS uses `./.venv/`; managed
Codehome apps get their venv Python rewritten in-place when launched via
`ProcessManager`.

**WAL** — "Write-Ahead Logging," a SQLite journaling mode (writes land in a
separate `-wal` file first). Comes up ONLY because the iMessage reader opens
Apple's external `chat.db` — macOS's own SQLite file, not AgenticOS storage
(AgenticOS state is MySQL-only). Opening it `immutable=1` (lock-free) can miss
messages still in an un-checkpointed WAL — an accepted read-only trade.

**zsh** — Tony's default shell. Configured with Powerlevel10k / Starship
prompt switching.

---

## 8. Web, protocols, and general tech

**API** — "Application Programming Interface." Almost always means the
HTTP + JSON surface the sidecar (or historically the Hub) exposes.

**ASCII** — Text encoding covering plain English characters. Comes up in
"ASCII art" and encoding-sensitive edits.

**CLI** — "Command-Line Interface." The `agentic-os` command in
`main.py`. Three subcommands: `run`, `list`, `history`.

**CSS** — "Cascading Style Sheets." Styling for the GUI. AgenticOS's
tokens live in `gui/desktop/src/theme.css`.

**GET / POST / PUT / PATCH / DELETE** — HTTP verbs. AgenticOS routes
follow REST conventions (`GET` read, `POST` create, `PATCH` partial
update, `PUT` replace, `DELETE` remove).

**GUI** — "Graphical User Interface." The Tauri desktop app.

**HTML** — "HyperText Markup Language." The web's document format.

**HTTP / HTTPS** — "HyperText Transfer Protocol" (secure). The wire
protocol for the sidecar's REST API and Hub-era endpoints.

**JSON** — "JavaScript Object Notation." Payload format for every
sidecar API and most config files (`app.json`).

**KV** — "Key-Value." A simple lookup store — a table with a `key`
column and a `value` column. `osa_settings` (Phase 14) is a KV table.

**OpenAPI** — Spec for describing HTTP APIs. FastAPI auto-generates
`/openapi.json`; the recommended API-Explorer auto-discovery reads this.

**PR** — "Pull Request." A proposed set of changes on GitHub.

**REST** — "Representational State Transfer." The API style AgenticOS
uses — resource nouns, HTTP verbs, JSON payloads.

**RSS** — "Really Simple Syndication." The XML feed format Web News
ingests. Feed catalogue lives in MySQL (`news_feeds` / `news_categories`).

**stdio** — "Standard input/output." The pipe-based transport MCP servers use
to talk to a host: `tools/osa_system_mcp.py` runs as a stdio MCP server
(`python -m tools.osa_system_mcp`) that Claude Desktop/Code launch and speak to
over stdin/stdout — contrast the sidecar's HTTP/WebSocket transport.

**URL** — "Uniform Resource Locator." A web address.

**Wikilink edge** — A Brain Scanner graph edge parsed from an Obsidian
`[[wikilink]]` in a note body (`/api/vault/graph`, kind `"link"`). Targets
resolve by basename, shortest path wins (Obsidian's rule); unresolved links
are dropped in v1. `#tags` produce note→tag edges to tag NODES instead —
never pairwise note-note cliques. Code fences, inline code, and frontmatter
are stripped before parsing so code samples never become edges.

**UX** — "User Experience." Umbrella for how the app feels to use.

**WebSocket (WS)** — Bidirectional persistent connection over HTTP.
AgenticOS uses two: `/ws/agui` (workflow event stream) and
`/ws/terminal` (PTY stream).

**YAML** — "YAML Ain't Markup Language." Human-friendly config format.
Used for `workflows.yaml`, `constitution.yaml`, `settings.yaml`.

---

## How to add an entry

1. Pick the right section (create a new one only if truly needed).
2. Write the entry in the same style: **term** — one-line definition,
   then optional context (where it lives, why it matters, links).
3. If the term crosses sections, put it in the most specific one and
   cross-reference from the others.
4. Update `docs/CHANGELOG.md` with a one-line note (`glossary: added X`).
5. Sync the Brain2 copy at `~/tonys-neural-vault/OSA/08 - Systems/Agentic OS/GLOSSARY.md`.

Missing terms are a bug. File one against yourself and fix it.
