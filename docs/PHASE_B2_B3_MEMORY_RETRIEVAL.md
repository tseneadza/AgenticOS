# Phase B2/B3 — Shared Memory & Retrieval Foundation (`memory_mcp` + Brain2 RAG)

**Created:** 2026-08-09 · **Status:** 🟨 DESIGN — not yet scheduled (17a stays next).
**Parent:** `docs/OSA_ENHANCEMENT_PLAN.md` (Track B). **Locked 2026-08-09:** shared
MySQL embedding layer; `memory_mcp` is its own gated system-MCP domain.

Scope of this doc: the shared embedding/index layer, the `agent_memory` schema,
the `memory_mcp` capability domain, and the OSA binding for Brain2 RAG (B3) that
reuses the same layer. B3's orb/backfill UI (the 16f front-end) is referenced but
specced in its own slice — this doc gets the retrieval spine right first.

---

## 0. Decisions locked / assumed (confirm before build)

- **Stack:** MySQL 9.4.0 (confirmed live) — native `VECTOR` column + in-DB cosine
  distance. **No** JSON/BLOB fallback needed; **no** external vector service
  (no chromadb, no resurrection of the deleted `api_chroma.py`).
- **Domain:** `memory_mcp` is a first-class domain beside system / filesystem /
  iMessage / Mail, wired through the same `_harness`/`_policy` spine.
- **v1 scope (ASSUMED — confirm):** **dev/project facts only.** Personal facts are
  a v2 flag; keeping v1 dev-only tightens the no-secrets surface and the schema.
- **9.4 Community has no native ANN index** — recall is an exact scan. Acceptable
  at current scale (thousands of rows, ~ms). ANN-index / dedicated-store swap is
  a v2 flag if the row count ever crosses ~1e5.

---

## 1. Shared embedding layer (serves B2 + B3)

One module, both consumers. Lives at `gui/sidecar/core/embeddings.py` (or
`tools/system/_embeddings.py` if it must be import-safe from the MCP process —
decide at build; the harness modules are the constraint).

- **Model:** local embedding via Ollama (e.g. `nomic-embed-text`, 768-dim) so it
  runs credit-free and offline, consistent with the local-first posture. Model id
  + dim in `config/settings.yaml` (defaults-in-code, decisions-in-data). Cloud
  embedding is a config swap, never hard-coded.
- **Interface:** `embed(texts: list[str]) -> list[Vector]`, batched, with a small
  content-hash cache table so re-embedding unchanged text is free.
- **Dim is pinned in config and asserted at write time** — a model/dim change is a
  re-index event, not a silent corruption. Store `embed_model` + `dim` on every
  row so a mismatch is detectable and backfillable.

---

## 2. Schema — `agent_memory` (+ `vault_chunk` for B3)

Via `gui/sidecar/models.py` + idempotent ALTER in `migrations.py` (create_all
never ALTERs — standing rule). Real `agenticos_test` fixture, never SQLite.

### `agent_memory` (B2)
| Column | Type | Notes |
|--------|------|-------|
| `id` | BIGINT PK | |
| `fact` | TEXT | the remembered statement, OSA's own words |
| `embedding` | `VECTOR(768)` | native 9.4 type |
| `embed_model` | VARCHAR | model id used (mismatch ⇒ re-index) |
| `dim` | SMALLINT | vector length guard |
| `tags` | JSON | freeform, e.g. `["phase20","decision"]` |
| `source` | VARCHAR | where it came from (session id / doc / "user") |
| `scope` | ENUM('dev','personal') | v1 writes only `dev`; column exists for v2 |
| `confidence` | FLOAT | consolidation/dedupe signal |
| `version` | INT | supersede-in-place, like the attention profile |
| `superseded_by` | BIGINT NULL | audit chain; `forget` soft-deletes first |
| `created_at`/`updated_at` | DATETIME | |

### `vault_chunk` (B3, same layer)
Note-chunk rows: `note_path`, `chunk_ix`, `text`, `embedding VECTOR(768)`,
`embed_model`, `dim`, `mtime`, `content_hash`. Backfill walks `~/Brain2`,
chunk→embed→upsert; invalidation on `mtime`/`content_hash` (mirrors the existing
`api_vault.py` cache invalidation). **Read-only over the vault** — no writes to
notes from this path.

**Recall query (both tables):** exact cosine via 9.4's `DISTANCE(..., 'COSINE')`,
`ORDER BY distance LIMIT k`, computed in-DB through SQLAlchemy. One query shape,
two tables.

---

## 3. `memory_mcp` capability domain

Registered through the harness so the Constitution guard applies at the
capability layer (one guard, both doors — same as 15-series). Bound into
`TOOL_SPECS` (single source for binding + prompt + introspection, per Phase 17).

| Capability | Tier | Behavior |
|-----------|------|----------|
| `memory.recall(query, k=5, tags?)` | READ · auto | embed query → top-k by cosine; returns fact + tags + source + id. |
| `memory.list(filter?)` | READ · auto | non-semantic listing (by tag/scope/recency). |
| `memory.remember(fact, tags?, source?)` | WRITE · **gated** | OSA proposes + announces ("I'll remember: …"); approval inserts. Runs the no-secrets filter first. |
| `memory.update(id, fact?, tags?)` | WRITE · **gated** | version++, keeps audit chain. |
| `memory.forget(id)` | WRITE · **gated** | soft-delete (`superseded_by`/tombstone); hard purge is a separate admin path, never an OSA auto-action. |
| `vault.search(query, k=5)` | READ · auto | B3 binding — semantic search over `vault_chunk`; OSA answers *from your notes*. |

**No-secrets rule (hard, pre-write):** `remember`/`update` refuse content matching
credential shapes (passwords, API keys, tokens, private keys, seed phrases). Fail
**closed** — on doubt, refuse and tell the user to store it elsewhere. This is a
`_policy` concern, tested adversarially, and is on the `security-verifier` path.

**Announce-every-write:** no silent memory. Every write surfaces the exact fact
text for approval — mirrors the attention-model "never a black box" §.

---

## 4. Retrieval into the turn (B2c) — after 17b

Inject top-k `recall` results into the self-block within the **local token
budget** that Phase 17b defines. Guard rails: hard cap on injected memories,
newest/highest-confidence first, and the injection is *labeled* in the prompt so
the model treats it as recalled memory, not user instruction. **Sequencing:** B2c
lands after 17b sets the budget; B2a/B2b/`vault.search` do not depend on 17.

---

## 5. Constitution / policy touchpoints

New `system_mcp` block entries for `memory_mcp` in `config/constitution.yaml`:
`approval_required` for the three writes; reads auto. Because this diff touches
`_policy` (no-secrets classifier) and `constitution.yaml` and dispatch,
**`security-verifier` is MANDATORY** before commit (CLAUDE.md rule 3). Adversarial
proofs required: (a) kwargs-payload path hits the guard (the 15a/15b hole),
(b) no-secrets filter can't be talked around, (c) `forget` can't hard-purge,
(d) recall never leaks a `personal`-scope row while v1 is dev-only.

---

## 6. Build slices & DoD

| Slice | Scope | Subagent |
|-------|-------|----------|
| S1 | Embedding layer + cache table; config-pinned model/dim; unit tests | test-author |
| S2 | `agent_memory` model + migration; recall/list/remember/update/forget over the ORM; no-secrets filter | test-author |
| S3 | `memory_mcp` harness registration + `TOOL_SPECS` binding + constitution block; **security-verifier** | security-verifier (mandatory) |
| S4 | `vault_chunk` + backfill + `vault.search` binding (B3 spine; orb UI separate) | test-author |
| S5 | B2c turn-injection (gated on 17b budget) | test-author |

**DoD:** full suite green (baseline was 942 at last CONTINUATION) · security-verifier
PASS on S3 · live proof: OSA remembers a fact (approved), recalls it next turn,
answers a vault question via `vault.search`, refuses a secret, and `forget`
soft-deletes · docs + GLOSSARY (both copies) + `api-registry.md` updated in the
landing change · committed + pushed.

---

## 7. Open questions (pre-build)

- **v1 scope:** confirm dev/project-only (assumed). Personal = v2 flag.
- **Embedding model:** `nomic-embed-text` OK, or a preferred local embed model?
- **Chunking for B3:** heading-aware vs fixed-window; store frontmatter/tags as
  chunk metadata? (reuse `api_vault.py`'s parser.)
- **Does `remember` auto-fire** on strong signals (e.g. "remember that…"), still
  gated — or only on explicit tool call? (Leaning: OSA may *propose*, approval
  always required.)
