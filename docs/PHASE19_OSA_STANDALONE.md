# Phase 19 — OsaKit: OSA Standalone Module ("Project Backbone")

> **Status:** 🟨 DESIGN LOCKED 2026-08-04 (chat-surface interview with Tony)
> **Design doc for:** extracting the full OSA stack out of AgenticOS into a
> reusable module — **OsaKit** — that serves as the backbone/template for
> future projects. AgenticOS is the first consumer (refactored in place).
> **Kickoff prompt:** OSA_STANDALONE_KICKOFF_PROMPT.md (Tony's copy).

---

## 1. Mission

Make OSA (Orchestrated System Assistant — Tony's "J.A.R.V.I.S.") a
standalone, reusable module. Strategy: refactor AgenticOS *in place* so it
becomes OsaKit's first consumer; once AgenticOS runs cleanly on the module
boundary, OsaKit graduates to its own repo and any new project can adopt it.

**End state (multi-session DoD):**

1. AgenticOS contains no OSA logic outside OsaKit except AgenticOS-specific
   config and domains.
2. A new "hello-backbone" demo project stands up a working OSA (chat + one
   gated capability + orb state contract) in **under an hour**.
3. OsaKit has its own README, semver scheme, and an "adopting the backbone"
   guide.
4. Suite green at every landing point; live smoke test of >=1 gated
   capability end-to-end over WS.

## 2. Locked decisions (Phase 0 interview, 2026-08-04)

| # | Decision | Choice |
|---|----------|--------|
| 1 | Packaging model | **Hybrid: pip-installable library core + thin template shell** |
| 2 | Repo topology | **Two-step: in-repo package -> graduation to own repo** |
| 3 | Name | **OsaKit** (`packages/osakit/` -> `~/Codehome/OsaKit`, `pip install osakit`) |
| 4 | Extension surface | **Explicit factory + `@capability` decorators** |
| 5 | Config boundary | **Defaults-in-code / decisions-in-data; two consumer config surfaces** |
| 6 | Storage | **SQLAlchemy URL-agnostic; SQLite zero-config default; AgenticOS pins MySQL** |
| 7 | Versioning | **Rides AgenticOS commits in-repo; semver + exact pin after graduation** |

### 2.1 Packaging — Hybrid (library + template)

- **Library (`osakit`, Python):** agent core (LangGraph orchestration,
  `route_turn()`/`pick_model()`, provider registry), capability framework
  (decorator registry, effect classes, dual-mode execution), **safety spine**
  (constitution engine, `_harness`/`_policy`, approval flow,
  `GraphBubbleUp`/`GraphInterrupt` semantics — non-optional core, not a
  plugin), streaming WS chat layer, voice pipeline logic, persistence.
- **Template shell (copier or cookiecutter — pick in 19c):** Tauri shell,
  React orb/chat components (or contract-only — 19c decision), starter
  `constitution.yaml`, `osakit.toml`, launchd plists, port config.
- Rationale: a wheel can't carry the Tauri/React/launchd surface; a template
  alone drifts. Bug fixes flow through pip; project identity lives in the
  template.

### 2.2 Topology — Two-step with graduation gate

- **Step 1:** extract into `packages/osakit/` inside AgenticOS with its own
  `pyproject.toml`; AgenticOS imports it as a real dependency boundary.
  Atomic commits keep the suite green through heavy churn.
- **Step 2 (graduation gate = DoD #2, hello-backbone works):** lift to
  `~/Codehome/OsaKit` (history preserved), AgenticOS switches to
  `pip install -e ~/Codehome/OsaKit`, Codehome registry/Hub picks it up.

### 2.3 Extension surface — explicit factory

OsaKit exports the harness, policy engine, and `@capability` decorators.
Consumers write domain modules exactly like `tools/system/mail.py` today and
register them explicitly:

```python
app = OsaApp(
    constitution="config/constitution.yaml",
    domains=[mail, messages, my_custom_domain],
    providers=[...],
)
```

No entry-point magic, no folder scanning: registration of policy-gated tools
is security-relevant, so nothing registers that wasn't explicitly opted in.

### 2.4 Config boundary — defaults-in-code, decisions-in-data (§9 principle)

Consumer projects own exactly two config surfaces:

1. **`constitution.yaml`** — safety ladder, approval blocks, gated-capability
   policy, voice device pins. Template ships a conservative starter.
2. **`osakit.toml`** — DB URL, ports, provider selection + env-var names,
   feature toggles (voice on/off; frontend components vs. contract-only).

Secrets NEVER live in OsaKit or the template — env vars per consumer (see
the standing key-rotation human item). macOS domains (mail, messages)
declare their TCC/FDA requirements in their own docs -> per-project
permission runbook.

### 2.5 Storage — SQLAlchemy URL-agnostic

OsaKit code is pure SQLAlchemy; consumer supplies the URL. Default SQLite
(zero-config demos); AgenticOS's `osakit.toml` pins its MySQL URL, so the
locked MySQL-only *AgenticOS* convention survives untouched.
WARNING - audit item: idempotent-ALTER migrations may contain MySQL-flavored
SQL — dialect audit required during 19b.

### 2.6 Versioning

In-repo: version rides AgenticOS commits, same-commit docs rule, no separate
releases. Post-graduation: semver + git tags + own CHANGELOG; AgenticOS pins
an exact version (editable install during active dev). Upgrades are
deliberate, reviewable pin-bumps.

## 3. Sub-phases

- **19a — Spike (prove the seam).** Create `packages/osakit/` + pyproject.
  Move ONE thin vertical slice behind the boundary: harness + policy +
  constitution engine + one capability domain (filesystem), AgenticOS
  importing from `osakit`. Suite green. **security-verifier MANDATORY**
  (moves the spine by definition).
- **19b — Full backend extraction.** Agent core, provider registry, full
  capability framework + remaining domains' *framework* hooks (AgenticOS
  keeps its domain implementations as consumer code where they're
  Mac/AgenticOS-specific — boundary call per domain), WS chat layer, voice
  pipeline logic, persistence (URL-agnostic refactor + dialect audit).
  **security-verifier MANDATORY.**
- **19c — Frontend contract + template shell.** Orb state machine contract
  (IDLE/THINKING/SPEAKING/LISTENING/ALERT, `osaEffectiveState`, ARMED
  affordance) formalized as versioned events/schema. Decide: ship React
  components in template vs. contract-only. Build the copier/cookiecutter
  template (Tauri shell, starter configs, launchd, port registration docs).
- **19d — hello-backbone demo.** New project from the template; chat + one
  gated capability + orb contract live in <1 hour. Adoption guide written.
- **19e — Graduation.** Lift to `~/Codehome/OsaKit`, v0.1.0 tag, AgenticOS
  -> editable install. Register in Codehome/Hub conventions.

## 4. Guardrails (landmines preserved from Phases 15a–15d)

- `_payload_of` must read positional AND kwargs via `inspect.signature`.
- `except GraphBubbleUp: raise` precedes any broad `except Exception`
  (silent-dead gated tools over WS — paid twice).
- `_osascript` pre-launches via `open -ga <App>` (error -600).
- Gated-tool tests go through the WS path; curl only hits sync.
- Suite must stay green at every landing point (baseline at design time:
  918; re-baseline at 19a start).
- jsdom computes no layout — orb/visual rendering is not verifiable by green
  tests (`skills/css-layered-visuals`).

## 5. Process notes

- Phase 0 interview ran on the chat surface (subagents not spawnable there).
  **19a+ builds should run where `test-author`/`security-verifier` spawn**
  (Claude Code); if forced inline, follow the documented fallback and flag
  spine diffs for a review pass.
- Precedence: **Phase 17a remains the active build NEXT** (per
  CONTINUATION 2026-08-04). Phase 19 slots after 17a or whenever Tony calls
  it up. MySQL-down human item is unrelated but blocks parts of the live
  suite — resolve before 19a.
- Same-commit docs rule applies throughout (CHANGELOG, roadmap, glossary
  both copies, API Explorer for any new/renamed endpoints).
