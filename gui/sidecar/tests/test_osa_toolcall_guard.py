"""Tests — runaway tool-call guard (2026-08-10).

A small local brain can emit a single AIMessage carrying a flood of identical
tool calls (observed: ~250 duplicate ``introspect`` calls on one "what can you
do" turn). Two independent layers guard against it:

1. ``osa_agent._dedupe_and_cap_tool_calls`` — a post_model_hook that rewrites
   the last AIMessage BEFORE the tools node so ToolNode never EXECUTES the
   duplicates. Fail-safe: only ever removes calls, never rewrites args, keeps
   ids + the message id, no-ops on normal turns.
2. ``api_osa._pump_stream`` emission dedupe — collapses (name, args) repeats so
   the chat pane + tool_trace get one chip per DISTINCT call even if layer 1 is
   bypassed.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from agents import osa_agent
from gui.sidecar.routes import api_osa

# reuse the established WS harness bits
from gui.sidecar.tests.test_osa_chat_ws import (  # type: ignore
    FakeAgent,
    _patch_stack,
    client,           # noqa: F401 — pytest fixture
    _clean_ws_state,  # noqa: F401 — autouse fixture
)


def _ai(calls):
    """AIMessage carrying the given tool-call dicts (each needs name/args/id)."""
    return AIMessage(content="", tool_calls=list(calls))


def _call(name, args=None, cid="x"):
    return {"name": name, "args": args or {}, "id": cid}


# ───────────────────────────── layer 1: the hook ─────────────────────────────

def test_hook_collapses_identical_flood():
    flood = [_call("introspect", {}, f"c{i}") for i in range(250)]
    msg = _ai(flood)
    out = osa_agent._dedupe_and_cap_tool_calls({"messages": [HumanMessage("hi"), msg]})
    assert list(out.keys()) == ["messages"]
    (new_msg,) = out["messages"]
    assert len(new_msg.tool_calls) == 1
    assert new_msg.tool_calls[0]["name"] == "introspect"
    # same message id → add_messages REPLACES in place (no orphaned pair)
    assert new_msg.id == msg.id


def test_hook_noop_on_single_call():
    msg = _ai([_call("system_health", {}, "c1")])
    assert osa_agent._dedupe_and_cap_tool_calls({"messages": [msg]}) == {}


def test_hook_noop_on_zero_calls():
    # a plain final-answer AIMessage — no tool_calls
    assert osa_agent._dedupe_and_cap_tool_calls(
        {"messages": [AIMessage(content="Here are my tools.")]}
    ) == {}


def test_hook_noop_on_empty_state():
    assert osa_agent._dedupe_and_cap_tool_calls({"messages": []}) == {}
    assert osa_agent._dedupe_and_cap_tool_calls({}) == {}


def test_hook_keeps_distinct_calls_under_cap():
    calls = [_call("a", {"p": 1}, "c1"), _call("b", {}, "c2"), _call("a", {"p": 2}, "c3")]
    # three DISTINCT (name,args) → unchanged
    assert osa_agent._dedupe_and_cap_tool_calls({"messages": [_ai(calls)]}) == {}


def test_hook_dedupes_but_preserves_distinct_and_order():
    calls = [
        _call("a", {}, "c1"),
        _call("a", {}, "c2"),   # dup of c1
        _call("b", {}, "c3"),
        _call("a", {}, "c4"),   # dup of c1
        _call("c", {}, "c5"),
    ]
    out = osa_agent._dedupe_and_cap_tool_calls({"messages": [_ai(calls)]})
    kept = [c["name"] for c in out["messages"][0].tool_calls]
    assert kept == ["a", "b", "c"]


def test_hook_caps_distinct_over_ceiling():
    n = osa_agent._MAX_TOOL_CALLS_PER_STEP
    calls = [_call(f"tool_{i}", {}, f"c{i}") for i in range(n + 8)]  # all distinct
    out = osa_agent._dedupe_and_cap_tool_calls({"messages": [_ai(calls)]})
    kept = out["messages"][0].tool_calls
    assert len(kept) == n
    # truncates to the FIRST n (order preserved)
    assert [c["name"] for c in kept] == [f"tool_{i}" for i in range(n)]


def test_hook_accepts_object_state():
    msg = _ai([_call("introspect", {}, "c1"), _call("introspect", {}, "c2")])
    state = SimpleNamespace(messages=[msg])
    out = osa_agent._dedupe_and_cap_tool_calls(state)
    assert len(out["messages"][0].tool_calls) == 1


# ─────────────────────── layer 2: emission dedupe (WS) ───────────────────────

def test_ws_duplicate_tool_calls_emit_one_chip(client, monkeypatch):
    dup = [_call("introspect", {}, f"c{i}") for i in range(5)]
    agent = FakeAgent([[
        ("updates", {"agent": {"messages": [_ai(dup)]}}),
        ("updates", {"tools": {"messages": [
            ToolMessage(content="…tool list…", name="introspect", tool_call_id="c0")
        ]}}),
        ("updates", {"agent": {"messages": [AIMessage(content="Here are my tools.")]}}),
    ]])
    _patch_stack(monkeypatch, agent)

    with client.websocket_connect("/api/osa/ws/chat") as ws:
        ws.send_json({"message": "what tools do you have?"})
        frames = []
        for _ in range(30):
            f = ws.receive_json()
            frames.append(f)
            if f["type"] == "final":
                break

    starts = [f for f in frames if f["type"] == "tool_start"]
    assert len(starts) == 1, f"expected 1 deduped chip, got {len(starts)}"
    assert starts[0]["tool"] == "introspect"
    assert frames[-1]["tool_trace"] == [{"tool": "introspect", "args": {}}]
