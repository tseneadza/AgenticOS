"""Tests — self-capability turns may only CALL read-only tools (2026-10-10).

Observed live: a 7B answered "What tools do you have access to?" by firing
start_app + stop_app on a real app. The prompt/Self block still describe the
full toolset (that is how OSA answers without a tool call); `self_query=True`
only limits what the model can actually invoke.
"""
from __future__ import annotations

import pytest
from langchain_core.messages import AIMessage

from agents import osa_agent

from gui.sidecar.tests.test_osa_chat_ws import (  # type: ignore
    FakeAgent,
    _patch_stack,
    client,           # noqa: F401 — pytest fixture
    _clean_ws_state,  # noqa: F401 — autouse fixture
)

MUTATORS = ("start_app", "stop_app", "remember", "switch_model", "write_file",
            "append_file", "send_message", "send_mail")


def test_allowlist_is_subset_of_local_and_read_only():
    assert osa_agent.SELF_QUERY_TOOL_NAMES <= osa_agent.LOCAL_TOOL_NAMES
    for name in MUTATORS:
        assert name not in osa_agent.SELF_QUERY_TOOL_NAMES
    assert "introspect" in osa_agent.SELF_QUERY_TOOL_NAMES


def _capture_build(monkeypatch, *, local=True):
    import langgraph.prebuilt as lp
    cap = {}

    def _spy(model, tools, **k):
        cap["tools"] = [t.name for t in tools]
        cap["prompt"] = k.get("prompt", "")
        return object()

    monkeypatch.setattr("core.llm.get_chat_model", lambda mid: object())
    monkeypatch.setattr(lp, "create_react_agent", _spy)
    monkeypatch.setattr(osa_agent, "_pin_is_local", lambda mid: local)
    return cap


def test_self_query_graph_gets_only_read_only_tools(monkeypatch):
    cap = _capture_build(monkeypatch)
    osa_agent.build_agent("qwen2.5:7b-instruct", self_query=True,
                          toolbox=osa_agent.OSAToolbox(approval_fn=lambda a, d: "deny"))
    assert set(cap["tools"]) <= osa_agent.SELF_QUERY_TOOL_NAMES
    assert "introspect" in cap["tools"]
    for name in MUTATORS:
        assert name not in cap["tools"]
    # the prompt must STILL describe the full toolset (answers w/o a tool call)
    assert "start_app" in cap["prompt"]


def test_normal_turn_keeps_full_local_toolset(monkeypatch):
    cap = _capture_build(monkeypatch)
    osa_agent.build_agent("qwen2.5:7b-instruct",
                          toolbox=osa_agent.OSAToolbox(approval_fn=lambda a, d: "deny"))
    assert "start_app" in cap["tools"] and "stop_app" in cap["tools"]


@pytest.mark.parametrize("msg,expected", [
    ("What tools do you have access to?", True),
    ("How are my CPU and memory doing right now?", False),
    ("start worldwise", False),
])
def test_ws_passes_self_query_flag(client, monkeypatch, msg, expected):
    agent = FakeAgent([[("updates", {"agent": {"messages": [AIMessage(content="ok")]}})]])
    _patch_stack(monkeypatch, agent)
    seen = []

    def _capture(*a, **k):
        seen.append(k.get("self_query"))
        return agent

    monkeypatch.setattr(osa_agent, "build_agent", _capture)
    with client.websocket_connect("/api/osa/ws/chat") as ws:
        ws.send_json({"message": msg})
        for _ in range(30):
            if ws.receive_json()["type"] == "final":
                break
    assert seen == [expected]
