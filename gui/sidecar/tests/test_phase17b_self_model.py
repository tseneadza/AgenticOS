"""Phase 17b — capability manifest + tiered "Self" prompt block.

Docs: PHASE17_OSA_SELF_MODEL.md §5.2 and §7 (Sub-phase 17b row).

Pinned properties:

1. **Manifest sections build from the live system.** Each of tools/rules/brains/
   system/memory returns a whitelisted dict; the tools section is derived from
   TOOL_SPECS filtered to the bound subset.
2. **Degraded modes never raise.** Ollama down, missing Memory.md, unreadable
   constitution each render a short honest line and never blow up manifest
   assembly or agent construction (§5.2 failure posture).
3. **No secrets.** The manifest and the rendered blocks never contain env vars,
   API keys, DB passwords, or a raw settings dump (§5.3).
4. **Guard-class vs Constitution consistency.** Every action the manifest lists
   as approval-required is actually in the Constitution's approval_required.
5. **Local block token budget.** The local tier stays within the tight budget a
   3B pin can afford (§5.2 / §7 latency intent).
6. **Wired into build_agent.** A cloud OSA prompt carries the Self block; the
   arming-pattern reminder survives inside it (§6.1 regression trap).
"""
from __future__ import annotations

import pytest

from core import self_model
from core.constitution import Constitution


# ── 1. section builders ──────────────────────────────────────────────────────


def test_tools_section_filters_to_bound_subset():
    from agents.osa_agent import LOCAL_TOOL_NAMES

    m = self_model.build_manifest(LOCAL_TOOL_NAMES)
    tools = m["tools"]
    assert tools["count"] == len(LOCAL_TOOL_NAMES)
    # cloud-only tools must not appear in a local manifest's groups
    flat = {n for names in tools["groups"].values() for n in names}
    assert "run_command" not in flat
    assert "delete_file" not in flat
    assert flat <= LOCAL_TOOL_NAMES


def test_tools_section_full_set_when_none():
    from agents.osa_agent import TOOL_SPECS

    m = self_model.build_manifest(None)
    assert m["tools"]["count"] == len(TOOL_SPECS)


def test_rules_section_reports_constitution():
    m = self_model.build_manifest(None, constitution=Constitution.load())
    rules = m["rules"]
    assert any("Codehome" in r for r in rules["file_roots"])
    assert "fs.delete" in rules["approval_actions"]
    assert "rm -rf" in rules["hard_blocks"]


def test_system_section_has_ports_not_secrets():
    m = self_model.build_manifest(None)
    system = m["system"]
    assert system["sidecar_port"] == self_model.SIDECAR_PORT
    assert system["mysql_db"] == self_model.MYSQL_DB
    assert "voice_on" in system


def test_memory_section_counts_facts(monkeypatch):
    monkeypatch.setattr(
        self_model, "_memory_section",
        lambda: {"fact_count": 3, "persists": "conversations persist"},
        raising=True,
    )
    m = self_model.build_manifest(None)
    assert m["memory"]["fact_count"] == 3


# ── 2. degraded modes never raise ────────────────────────────────────────────


def test_manifest_survives_every_section_failing(monkeypatch):
    for name in ("_tools_section", "_rules_section", "_brains_section",
                 "_system_section"):
        monkeypatch.setattr(
            self_model, name,
            lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")),
            raising=True,
        )
    monkeypatch.setattr(
        self_model, "_memory_section",
        lambda: (_ for _ in ()).throw(RuntimeError("boom")),
        raising=True,
    )
    # Section builders swallow internally; even if a caller passes a raising
    # stub, build_manifest must still return a dict with all five keys.
    m = self_model.build_manifest(None)
    assert set(m) == {"tools", "rules", "brains", "system", "memory"}


def test_brains_section_degrades_when_ollama_down(monkeypatch):
    import core.llm as llm

    monkeypatch.setattr(
        llm, "discover_ollama",
        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("ollama down")),
        raising=True,
    )
    section = self_model._brains_section()
    assert section["shelf"] == []
    assert "unavailable" in section["shelf_note"]
    # still renders without raising
    block = self_model.render_self_block(
        {"tools": {}, "rules": {}, "brains": section, "system": {}, "memory": {}},
        "cloud",
    )
    assert isinstance(block, str)


def test_rules_section_degrades_on_unreadable_constitution(monkeypatch):
    from core import constitution as con_mod

    monkeypatch.setattr(
        con_mod.Constitution, "load",
        classmethod(lambda cls, *a, **k: (_ for _ in ()).throw(OSError("nope"))),
        raising=True,
    )
    section = self_model._rules_section()
    assert section == {"degraded": "rules unreadable"}


def test_memory_section_degrades_when_soul_missing(monkeypatch):
    import core.soul as soul

    monkeypatch.setattr(
        soul, "load_memory",
        lambda: (_ for _ in ()).throw(OSError("no file")),
        raising=True,
    )
    assert "degraded" in self_model._memory_section()


# ── 3. no-secrets scan ───────────────────────────────────────────────────────


SECRET_MARKERS = [
    "sk-ant", "ANTHROPIC_API_KEY", "HUB_MYSQL_PASS", "password", "passwd",
    "secret", "api_key", "apikey", "token", "AUTH_TOKEN", "BEGIN PRIVATE KEY",
]


def _all_rendered_text() -> str:
    m = self_model.build_manifest(None, constitution=Constitution.load())
    parts = [
        self_model.render_self_block(m, "cloud"),
        self_model.render_self_block(m, "local"),
    ]
    for s in ("all",) + self_model.SECTIONS:
        parts.append(self_model.render_section_detail(s, m))
    return "\n".join(parts)


def test_no_secret_markers_in_any_output():
    text = _all_rendered_text().lower()
    leaked = [mk for mk in SECRET_MARKERS if mk.lower() in text]
    assert not leaked, f"possible secret leak in self-model output: {leaked}"


def test_ollama_url_credentials_are_stripped(monkeypatch):
    """A remote OLLAMA_HOST with inline basic-auth must NOT reach chat.

    Regression for the 17b security-verifier finding: a URL field is not
    credential-free by construction — ``http://user:pass@host`` embeds a
    secret. The system section keeps host+port topology (intended §5.2
    disclosure) but strips the userinfo (§5.3 no-secrets).
    """
    import core.llm as llm

    monkeypatch.setattr(
        llm, "ollama_base_url",
        lambda *a, **k: "http://admin:sup3rsecret@10.0.0.5:11434", raising=True,
    )
    section = self_model._system_section()
    assert section["ollama_url"] == "http://10.0.0.5:11434"
    assert "sup3rsecret" not in section["ollama_url"]
    assert "admin" not in section["ollama_url"]
    # and it must not surface through either renderer
    m = {"tools": {}, "rules": {}, "brains": {}, "system": section, "memory": {}}
    for text in (
        self_model.render_self_block(m, "cloud"),
        self_model.render_section_detail("system", m),
    ):
        assert "sup3rsecret" not in text
        assert "admin" not in text


def test_strip_url_credentials_edge_cases():
    f = self_model._strip_url_credentials
    assert f("http://localhost:12434") == "http://localhost:12434"
    assert f("http://u:p@host:80") == "http://host:80"
    assert f("https://user@example.com") == "https://example.com"
    assert f(None) is None
    # a bare non-URL string with an '@' is refused rather than echoed raw
    assert f("weird@thing") is None


# ── 4. guard-class vs Constitution consistency ───────────────────────────────


def test_manifest_approvals_subset_of_constitution():
    con = Constitution.load()
    m = self_model.build_manifest(None, constitution=con)
    for action in m["rules"]["approval_actions"]:
        assert action in con.approval_required, action


# ── 5. local block token budget ──────────────────────────────────────────────


def test_local_block_within_token_budget():
    m = self_model.build_manifest(
        __import__("agents.osa_agent", fromlist=["LOCAL_TOOL_NAMES"]).LOCAL_TOOL_NAMES
    )
    block = self_model.render_self_block(m, "local")
    # design §5.2: ≤ ~60 tokens, 3–4 lines. Proxy: word/line ceilings with
    # headroom. A ~4-char/token English estimate keeps this well under 60.
    assert block.count("\n") + 1 <= 4, "local block exceeds 4 lines"
    assert len(block.split()) <= 45, "local block exceeds ~60-token budget"


def test_local_and_cloud_blocks_differ():
    m = self_model.build_manifest(None)
    assert self_model.render_self_block(m, "local") != self_model.render_self_block(
        m, "cloud"
    )


# ── 6. wired into build_agent, arming reminder survives ──────────────────────


def test_cloud_self_block_contains_arming_reminder():
    m = self_model.build_manifest(None, constitution=Constitution.load())
    block = self_model.render_self_block(m, "cloud")
    # §6.1: awareness must not replace the call-first arming instruction.
    assert "call the tool first" in block.lower()
    assert "arms" in block.lower()


def test_cloud_self_block_lists_sections():
    m = self_model.build_manifest(None, constitution=Constitution.load())
    block = self_model.render_self_block(m, "cloud")
    for head in ("Tools:", "Files:", "Brains:", "System:", "Memory:"):
        assert head in block, head


def test_build_agent_injects_self_block(monkeypatch):
    """A cloud OSA prompt carries the generated Self block.

    We capture the composed prompt by stubbing create_react_agent so no model
    or network is needed.
    """
    import agents.osa_agent as osa
    import core.llm as llm
    import langgraph.prebuilt as prebuilt

    captured = {}

    def _fake_create(model, tools, **kwargs):
        captured["prompt"] = kwargs.get("prompt", "")
        return object()

    monkeypatch.setattr(prebuilt, "create_react_agent", _fake_create, raising=True)
    monkeypatch.setattr(llm, "get_chat_model", lambda *a, **k: object(), raising=True)
    # a cloud id → full toolset + cloud tier block
    osa.build_agent("claude-sonnet-4-6")
    assert "self-model, generated live" in captured["prompt"]
