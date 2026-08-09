# OSA Enhancement Plan — five-track backlog

**Created:** 2026-08-09 · **Status:** Planning / backlog doc — **no roadmap reshuffle.**
17a stays the next build. This maps five enhancement goals onto the existing
roadmap + design docs, breaks each into buildable slices, and flags the
decisions to lock before any slice becomes a scheduled phase. Sequencing below
is **advisory only.**

## Decisions locked (2026-08-09)

- **Shared embedding/index stack = MySQL via SQLAlchemy** (single-store). Native
  `VECTOR` type if the server is 9.0+, else a portable embeddings table
  (embedding as JSON/BLOB, cosine app-side). No new vector service; honors the
  DB rule; avoids the `api_chroma.py` scar. At current scale (thousands of
  notes/facts) similarity is milliseconds — a dedicated vector DB buys nothing
  yet. B2 (memory) and B3 (vault RAG) both consume this one layer.
- **`memory_mcp` is its own first-class system-MCP domain** (alongside system /
  filesystem / iMessage / Mail) — **not** more surface on the attention profile.
  Kept distinct on purpose: the attention profile is *what concerns you*
  (ranking + interrupt signals); memory is *facts/decisions OSA should recall.*
  They may cross-reference; separate tables, separate jobs.

## Where this came from

Source goals (Tony, 2026-08-09): (1) conversational flow & NL understanding,
(2) expand the knowledge base, (3) project/task tools, (4) personalized
recommendations & suggestions, (5) calendar/email + web integration.

Interview outcomes that shaped scope:
- **Deliverable = plan/backlog doc, no reshuffle yet.**
- **"Knowledge base" = all four of:** live web retrieval, long-term memory,
  Brain2 RAG, and more tool domains.
- **"Conversational flow" = local-model quality + local↔cloud routing** (not
  intent-parsing or the self-model).

Headline: three of the five goals are already designed or in flight
(personalization = Attention Model; web = Phase 20; email = Phase 15d). The two
genuinely open ones are the memory/RAG half of the knowledge base and the
routing half of conversation quality.

Tracks are lettered A–E to avoid colliding with the numeric phase roadmap.

---

## Track A — Conversation quality: local model + routing

**Current:** `core.llm` + brain-switching v2; cloud-fallback resilience
(billing-error → same-turn local rescue, sticky degraded flag, TTL re-probe +
manual recovery); multi-provider registry (Anthropic / Ollama / OpenAI-compat /
Google); `settings.yaml` zero-code model adds; local pin runs credit-free.

**Goal:** OSA picks the right brain per turn, and the local path feels as good
as cloud for everyday turns.

**Gap:** routing today is manual/sticky (pin + fallback floor), not
decision-driven per query; local model quality/prompting isn't tuned per task
class.

| Slice | Scope |
|-------|-------|
| A1 | **Routing policy** — declarative router (task-class → preferred brain) keyed on cost/latency/capability signals; the resilience layer stays as the floor. Rules in config (defaults-in-code, decisions-in-data). No new DB. |
| A2 | **Local model bench** — small harness scoring candidate Ollama models on OSA's real task classes (chat, tool-arg extraction, briefing compose): latency + quality → per-class defaults. Emits a decision doc. |
| A3 | **Local prompt tuning** — per-brain system-prompt variants for weaker local models (shorter tool-map, stricter formatting); rides Phase 17's generated tool-map so local stops naming cloud-only tools. |
| A4 | **Routing observability** — surface active brain + *why this brain* in the rail/HUD + run history. |

**Depends on:** Phase 17a (generated tool-map) makes A3 clean → run A with/after 17.
**Open decisions:** automatic per-turn routing vs advisory-with-confirm? behavior
when the router wants cloud but the cost cap is near? which local models are in
the candidate set?
**Subagents:** `test-author` for router tests; `security-verifier` only if the
router touches the guard.

---

## Track B — Knowledge base (four sub-tracks — you picked all four)

The biggest track. Four independent capabilities that together = "OSA knows more."
**Cross-cutting (LOCKED):** B2 and B3 share **one** embedding/index layer —
**MySQL via SQLAlchemy** (see Decisions locked). Everything read-auto /
write-gated through the harness; `security-verifier` on every new gated
capability.

### B1 — Live web retrieval  → **Phase 20 (already design-locked)**
Phase 20 kickoff is committed: local Docker **SearXNG** (health-probed), a
`tools/system/web_mcp.py` stdio MCP bound into `TOOL_SPECS`, `httpx`/`trafilatura`
fetch, full **Playwright** headless browsing (read-tier auto-approve /
mutate-tier gated), robots.txt honored on auto/bulk paths (single explicit fetch
exempt), credential entry hard-denied, stateless v1, GUI 20f parked
backend-first. **Work = execute Phase 20 as designed.**
**Open:** confirm Phase 20 build order vs 17a (17a stays next per your call).

### B2 — Long-term memory of our conversations  → **`memory_mcp` (net-new domain)**
The MySQL LangGraph checkpointer is per-thread *run recovery*, **not**
cross-session recall. This is a first-class domain following the 15-series
harness/policy pattern.

Capability surface:
- `memory.recall(query, k)` — READ, auto. Semantic search → top-k facts.
- `memory.list(filter)` — READ, auto.
- `memory.remember(fact, tags, source)` — WRITE, gated. OSA proposes + announces
  ("I'll remember: …"), you approve (mirrors the attention-model "never a black
  box" rule).
- `memory.update(id, …)` — WRITE, gated.
- `memory.forget(id)` — WRITE, gated (deletion — always gated).

| Slice | Scope |
|-------|-------|
| B2a | **Store** (LOCKED: MySQL embeddings) — `agent_memory` table via `models.py` + idempotent ALTER; embedding column (`VECTOR` if 9.0+, else JSON/BLOB + app-side cosine); versioned consolidation/dedupe like the attention profile. |
| B2b | **`memory_mcp` domain** — the capabilities above, registered through dispatch; hard **no-secrets** rule (refuses passwords/keys/tokens); every write announced. |
| B2c | **Retrieval into the turn** — inject top-k memories into the self-block within the local token budget (lands after 17b sets that budget). |

**Open:** project/dev memory first, or personal facts too, from v1?

### B3 — Brain2 RAG  → **revive parked Phase 16f (on the locked stack)**
16f (vault semantic/vector edges) is parked: fresh FastAPI router (NO Flask, do
NOT resurrect `api_chroma.py`), embeddings/backfill on the **same MySQL layer as
B2**, orb layer. **Add** an OSA tool binding so OSA (not just the orb) can query
the vault semantically ("what did I note about 432 Hz tuning?").

### B4 — More tool domains  (the "domains, not knowledge" reading)
Current system-MCP domains: system, filesystem, iMessage, Mail. Web (B1),
calendar (Track E), and memory (B2) add three more. Further candidates: contacts,
reminders/notes, clipboard, screenshots/vision, music. Each gated through the
harness/policy ladder. **Open:** which 1–2 earn a slot after B1/E/B2 land?
(contacts + reminders pair naturally with tasks + calendar.)

---

## Track C — Project & task tools  (mostly net-new)

**Current:** MySQL `Task` ORM (`tasks_db`, Phase 13f); Brain2 `01 - Projects/` +
`process-projects` skill; `ProjectsView.jsx` is app-launch cards, **not** tasks.

**Goal:** OSA can capture, track, and surface tasks tied to Brain2 projects, with
a task surface in the GUI.

| Slice | Scope |
|-------|-------|
| C1 | **`tasks_mcp` domain** — create/update/complete/list over the existing `Task` model; writes gated-light, list auto. No new store. |
| C2 | **Brain2 linkage** — tie tasks to `01 - Projects/` notes (wikilink/frontmatter); reuse vault write discipline (`.bak`, mtime-409, scoped to `~/Brain2`). |
| C3 | **GUI Tasks view** — new nav link (principle #7, not a new always-on panel); card/list + quick-add; register endpoints in `HubApiExplorer.jsx` + `api-registry.md`. |
| C4 | **Attention hook** — overdue/next tasks flow into the attention brief (ties Track D). |

**Open:** personal tasks vs project-scoped only? does the `Task` schema need
due-date/priority/project-fk columns (`models.py` + idempotent ALTER)?
**Subagents:** `test-author` (C1/C3); `security-verifier` if C1 registers through
the guard.

---

## Track D — Personalized recommendations  = **OSA Attention Model (continue it)**

This goal *is* `docs/OSA_ATTENTION_MODEL.md`. Phase 0 live (Cowork artifact),
Phase A queued (implicit signals), Phase B v1 shipped ("Brief me" attention
brief), B v2 = mail/calendar in briefs, C = proactive interrupts (acting-on-items
parked, trust-first). **This track = execution, not new design.**

| Slice | Scope |
|-------|-------|
| D1 | **Phase A** — implicit signals into the learning loop; seed from the artifact's exported `osa.concerns`/`mutedSenders`/`events`; server-side profile consolidation. Can run in parallel any time (data/loop work). |
| D2 | **Phase B v2** — mail + calendar into the OSA brief (needs Track E calendar + existing Mail MCP); in-app **Attention dashboard** = natural GUI slice (new nav link). |
| D3 | **Phase C** — proactive interrupts (rank + when-to-speak), honoring §8 debauchery clause + §9 flexibility (overrides beat defaults, versioned/revertible). |

**Depends on:** Track E (calendar) for D2; Track C enriches D.
**Open:** keep acting-on-items parked (trust-first) per your 08-04 call? confirm.

---

## Track E — Calendar / email / web integration

- **Email:** DONE — Phase 15d Mail MCP (list/read/search auto; send/reply gated
  with recipient re-check). No new work unless you want Gmail-connector parity
  or IMAP.
- **Web:** = Track B1 / Phase 20.
- **Calendar:** the real gap — no native OSA calendar domain.

| Slice | Scope |
|-------|-------|
| E1 | **Transport decision** (mirror Mail's AppleScript-vs-IMAP call) — AppleScript Calendar.app vs EventKit vs wrapping the Google Calendar MCP connector. Local-first + gated-write leans AppleScript/EventKit; the Google connector is cloud but already available. |
| E2 | **`calendar_mcp` domain** — list/search/read-event (auto), create/update/respond (gated, like Mail send) with the same re-check discipline (approved time/attendees can't be silently redirected). |
| E3 | **Brief + tasks integration** — calendar feeds the attention brief (D2) and task due-dates (C4). |

**Open:** which transport? same account the brief reads today? read-first or
two-way (create events)?
**Subagents:** `security-verifier` REQUIRED (new gated capability); `test-author`
for the suite.

---

## Suggested sequencing (non-binding — 17a stays next)

An advisory order that minimizes rework:

1. **17a/b/c** (self-model) — already next; makes A3, local prompts, and B2c
   token budgets clean.
2. **B1 = Phase 20** (web) — biggest capability jump, already designed.
3. **E1→E2** (calendar) — small, mirrors Mail; unlocks D2 + C4.
4. **D2** (brief v2) — cash calendar + mail + tasks into the brief.
5. **Track A** (routing / local quality) — benefits from 17's tool-map.
6. **B2 + B3** (memory + vault RAG) — share one embedding decision (now locked).
7. **Track C** (tasks) — can slot earlier if you want the surface sooner.

D1 (Phase A implicit signals) runs in parallel any time.

---

## Standing rules baked into every track

MySQL + SQLAlchemy only · new endpoints → `HubApiExplorer.jsx` + `api-registry.md`
· new ports → `PORT_ASSIGNMENTS.md` · CHANGELOG/roadmap/GLOSSARY (both glossary
copies) update in the same change · new paradigm = new nav link (#7) ·
`test-author` writes tests + supervisor re-runs the FULL suite before commit ·
`security-verifier` MANDATORY on any diff touching `_harness`/`_policy`/
`constitution`/dispatch or a new gated capability · commit + push at session end.

---

## Open decisions to lock (consolidated)

- ~~**B:** embedding/index stack; is memory separate from the attention
  profile?~~ ✅ **LOCKED 2026-08-09** — MySQL embeddings (shared); `memory_mcp` is
  its own domain.
- **A:** automatic vs advisory routing; local candidate model set.
- **B2 (remaining):** project/dev memory first, or personal facts too, in v1?
- **C:** `Task` schema additions (due/priority/project-fk?); personal vs
  project-scoped.
- **D:** keep acting-on-items parked?
- **E:** calendar transport (AppleScript / EventKit / Google connector);
  read-first or two-way.
