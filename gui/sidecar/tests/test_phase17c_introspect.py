"""Phase 17c — the read-only ``introspect`` tool.

Docs: PHASE17_OSA_SELF_MODEL.md §5.3 and §7 (Sub-phase 17c row).

Pinned properties:

1. **Registered + local.** ``introspect`` is in TOOL_SPECS, on the toolbox,
   bound by build_tools, and a member of LOCAL_TOOL_NAMES (offline OSA can
   self-describe). The 17a parity tests already enforce registry↔toolbox
   bijection; here we assert the LOCAL membership + guard-free posture.
2. **Sections.** Each of tools/rules/brains/system/memory returns detail; "all"
   returns the summary; an unknown section returns an honest error, never a
   crash.
3. **Guard-free.** Calling introspect never routes through approval — it changes
   nothing. A deny-everything approval_fn is never consulted.
4. **Size cap.** Output is bounded (local-latency lesson).
5. **No secrets.** introspect output never contains env vars, keys, DB
   passwords, or a raw settings dump (§5.3).
6. **Bound-tier awareness.** A local-bound toolbox's introspect names only the
   local subset — never a cloud-only tool.
"""
from __future__ import annotations

import pytest

from agents import osa_agent as osa
from agents.osa_agent import LOCAL_TOOL_NAMES, OSAToolbox
from core import self_model


def _boom_approval(action_type: str, description: str) -> str:
    """An approval_fn that fails the test if introspect ever consults it."""
    raise AssertionError(f"introspect must not need approval (got {action_type})")


# ── 1. registered + local ────────────────────────────────────────────────────


def test_introspect_is_local():
    assert "introspect" in LOCAL_TOOL_NAMES
    spec = next(s for s in osa.TOOL_SPECS if s.name == "introspect")
    assert spec.local is True
    assert spec.guard == "free"


def test_introspect_bound_by_build_tools():
    tb = OSAToolbox()
    names = {t.name for t in osa.build_tools(tb)}
    assert "introspect" in names
    local_names = {t.name for t in osa.build_tools(tb, only=LOCAL_TOOL_NAMES)}
    assert "introspect" in local_names


# ── 2. sections ──────────────────────────────────────────────────────────────


@pytest.mark.parametrize("section", ["tools", "rules", "brains", "system", "memory"])
def test_each_section_returns_nonempty_detail(section):
    tb = OSAToolbox()
    out = tb.introspect(section)
    assert isinstance(out, str) and out.strip()
    assert not out.startswith("ERROR")


def test_all_returns_summary():
    tb = OSAToolbox()
    out = tb.introspect("all")
    assert "self-model, generated live" in out


def test_unknown_section_is_honest_not_a_crash():
    tb = OSAToolbox()
    out = tb.introspect("nonsense")
    assert "no self-model section" in out.lower()
    assert "tools" in out  # points at the valid options


def test_default_section_is_all():
    tb = OSAToolbox()
    assert tb.introspect() == tb.introspect("all")


# ── 3. guard-free ────────────────────────────────────────────────────────────


def test_introspect_never_asks_approval():
    tb = OSAToolbox(approval_fn=_boom_approval)
    # would raise via _boom_approval if it consulted approval for any section
    for section in ("all", "tools", "rules", "brains", "system", "memory"):
        assert isinstance(tb.introspect(section), str)


# ── 4. size cap ──────────────────────────────────────────────────────────────


def test_output_is_size_capped(monkeypatch):
    # Force a huge render and confirm introspect truncates it.
    monkeypatch.setattr(
        self_model, "render_section_detail",
        lambda section, manifest: "x" * 5000, raising=True,
    )
    tb = OSAToolbox()
    out = tb.introspect("tools")
    assert len(out) <= 1600  # 1500 cap + ellipsis slack


# ── 5. no-secrets scan ───────────────────────────────────────────────────────


SECRET_MARKERS = [
    "sk-ant", "anthropic_api_key", "hub_mysql_pass", "password", "passwd",
    "secret", "api_key", "apikey", "auth_token", "begin private key",
]


def test_no_secret_markers_in_introspect_output():
    tb = OSAToolbox()
    blob = "\n".join(
        tb.introspect(s)
        for s in ("all", "tools", "rules", "brains", "system", "memory")
    ).lower()
    leaked = [mk for mk in SECRET_MARKERS if mk in blob]
    assert not leaked, f"possible secret leak: {leaked}"


# ── 6. bound-tier awareness ──────────────────────────────────────────────────


def test_local_bound_introspect_hides_cloud_only_tools():
    tb = OSAToolbox()
    osa.build_tools(tb, only=LOCAL_TOOL_NAMES)  # records the local subset
    out = tb.introspect("tools")
    for cloud_only in ("run_command", "delete_file", "move_file", "search_files"):
        assert cloud_only not in out, f"local introspect leaked {cloud_only}"


def test_cloud_bound_introspect_includes_cloud_tools():
    tb = OSAToolbox()
    osa.build_tools(tb, only=None)  # records the full set
    out = tb.introspect("tools")
    assert "run_command" in out


def test_local_bound_introspect_all_uses_local_digest():
    """A local pin's introspect('all') must return the tight local digest, not
    the verbose cloud block (found live 2026-08-10: a 3B fumbled the big block)."""
    tb = OSAToolbox()
    osa.build_tools(tb, only=LOCAL_TOOL_NAMES)  # records the local subset
    out = tb.introspect("all")
    assert "What you can do:" in out            # local digest header
    assert "self-model, generated live" not in out  # NOT the cloud block
    assert out.count("\n") + 1 <= 4             # local block stays ≤4 lines


def test_cloud_bound_introspect_all_uses_cloud_summary():
    tb = OSAToolbox()
    osa.build_tools(tb, only=None)
    out = tb.introspect("all")
    assert "self-model, generated live" in out
