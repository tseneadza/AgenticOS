"""Tests — every OSA chat path caps ReAct supersteps (2026-10-10).

LangGraph's installed default recursion_limit is 10007 (effectively unlimited).
A weak local model that keeps calling one tool looped 68+ model calls and kept
running server-side after the client disconnected. Each route now passes an
explicit ceiling in the agent config.
"""
from __future__ import annotations

from langchain_core.messages import AIMessage

from gui.sidecar.routes import api_osa

from gui.sidecar.tests.test_osa_chat_ws import (  # type: ignore
    FakeAgent,
    _patch_stack,
    client,           # noqa: F401 — pytest fixture
    _clean_ws_state,  # noqa: F401 — autouse fixture
)


def test_limit_is_finite_and_sane():
    assert 10 <= api_osa._AGENT_RECURSION_LIMIT <= 100


class _ConfigSpy(FakeAgent):
    def __init__(self, passes):
        super().__init__(passes)
        self.configs = []

    def stream(self, payload, config=None, stream_mode=None):
        self.configs.append(config)
        yield from super().stream(payload, config=config, stream_mode=stream_mode)


def test_ws_turn_passes_recursion_limit(client, monkeypatch):
    agent = _ConfigSpy([[("updates", {"agent": {"messages": [AIMessage(content="ok")]}})]])
    _patch_stack(monkeypatch, agent)
    with client.websocket_connect("/api/osa/ws/chat") as ws:
        ws.send_json({"message": "hello there"})
        for _ in range(30):
            if ws.receive_json()["type"] == "final":
                break
    assert agent.configs, "agent.stream was never called"
    assert agent.configs[0].get("recursion_limit") == api_osa._AGENT_RECURSION_LIMIT
