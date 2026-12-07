"""ToolBox approval channel in AgenticOS (2026-12-06).

Token handling + header on MCP sessions, the store (listener -> store -> bus
event -> routes), answering with the SERVER-SIDE text_hash, resolved removal,
chat/voice reply rules (never approve on ambiguity) and the no-token status.

Hermetic: a FakeListener stands in for ``toolbox_approvals.ApprovalListener``;
no real ToolBox, no network. Authored inline (test-author subagent is not
spawnable from this surface — documented fallback).
"""
from __future__ import annotations

import asyncio
import stat

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core import toolbox_client as tbc
from gui.sidecar import toolbox_approvals as tba
from gui.sidecar.routes import api_toolbox_approvals


# --------------------------------------------------------------------------- #
# fakes / fixtures
# --------------------------------------------------------------------------- #
class FakeListener:
    last = None

    def __init__(self, token, base_url=None, on_approval=None, on_resolved=None, on_status=None,
                 on_confirming=None):
        self.token, self.base_url = token, base_url
        self.on_approval, self.on_resolved, self.on_status = on_approval, on_resolved, on_status
        self.on_confirming = on_confirming
        self.answers: list[tuple] = []
        self.presented_ids: list[str] = []
        self.result = "ok"
        self.started = self.stopped = False
        FakeListener.last = self

    def start(self):
        self.started = True
        return self

    def stop(self):
        self.stopped = True

    def answer(self, approval_id, decision, text_hash, grant_minutes=None, via_hint=None):
        self.answers.append((approval_id, decision, text_hash, grant_minutes, via_hint))
        return self.result

    def presented(self, approval_id):
        self.presented_ids.append(approval_id)
        return "ok"


def approval(aid="A1", message="Add contact Bob <bob@example.com>?", grantable=True, **kw):
    return {"id": aid, "app": "agenticos", "agent": "agenticos", "server": "osa-system",
            "tool": "contacts.add", "message": message, "schema": {"type": "object"},
            "text_hash": "HASH-" + aid, "created": 100.0, "deadline": 145.0,
            "max_deadline": 190.0, "grantable": grantable, "state": "pending", **kw}


@pytest.fixture
def events(monkeypatch):
    seen: list[tuple] = []
    monkeypatch.setattr(tba.bus, "publish", lambda t, **p: seen.append((t, p)))
    return seen


@pytest.fixture
def mgr(monkeypatch, events):
    monkeypatch.setenv("AGENTICOS_TOOLBOX_TOKEN", "tbx_test")
    spoken: list[str] = []
    m = tba.ToolboxApprovals(listener_factory=FakeListener, speaker=spoken.append)
    m.spoken = spoken
    m.start()
    yield m
    m.stop()


@pytest.fixture
def client(mgr, monkeypatch):
    monkeypatch.setattr(api_toolbox_approvals, "manager", mgr)
    app = FastAPI()
    app.include_router(api_toolbox_approvals.router)
    return TestClient(app)


# --------------------------------------------------------------------------- #
# token + header
# --------------------------------------------------------------------------- #
def test_no_token_reports_unconfigured_and_no_listener(monkeypatch):
    m = tba.ToolboxApprovals(listener_factory=FakeListener)
    st = m.start()
    assert st["configured"] is False and st["listening"] is False
    assert "toolbox token agenticos" in st["hint"]
    assert tbc.toolbox_token() is None


def test_token_from_env_wins_over_file(monkeypatch, tmp_path):
    f = tmp_path / "tok"
    f.write_text("tbx_file\n")
    f.chmod(0o600)
    monkeypatch.setenv("AGENTICOS_TOOLBOX_TOKEN_FILE", str(f))
    assert tbc.token_info() == {"token": "tbx_file", "source": "file", "warning": None}
    monkeypatch.setenv("AGENTICOS_TOOLBOX_TOKEN", "tbx_env")
    assert tbc.token_info()["token"] == "tbx_env" and tbc.token_info()["source"] == "env"


def test_loose_token_file_warns_but_status_never_leaks_token(monkeypatch, tmp_path):
    f = tmp_path / "tok"
    f.write_text("tbx_secret")
    f.chmod(0o644)
    monkeypatch.setenv("AGENTICOS_TOOLBOX_TOKEN_FILE", str(f))
    info = tbc.token_info()
    assert info["warning"] and "chmod 600" in info["warning"]
    st = tba.ToolboxApprovals(listener_factory=FakeListener).status()
    assert "tbx_secret" not in repr(st) and st["token_source"] == "file"


def test_mcp_session_sends_bearer_header(monkeypatch):
    monkeypatch.setenv("AGENTICOS_TOOLBOX_TOKEN", "tbx_abc")
    import mcp.shared._httpx_utils as hu

    captured = {}

    class Stop(Exception):
        pass

    def fake_client(headers=None, timeout=None, auth=None):
        captured["headers"] = headers
        raise Stop

    monkeypatch.setattr(hu, "create_mcp_http_client", fake_client)
    with pytest.raises(Stop):
        asyncio.run(tbc._call_async("http://127.0.0.1:8795", "x.y", {}, 5))
    assert captured["headers"] == {"Authorization": "Bearer tbx_abc"}


def test_mcp_session_no_token_no_header(monkeypatch):
    import mcp.shared._httpx_utils as hu

    captured = {}

    class Stop(Exception):
        pass

    def fake_client(headers=None, timeout=None, auth=None):
        captured["headers"] = headers
        raise Stop

    monkeypatch.setattr(hu, "create_mcp_http_client", fake_client)
    with pytest.raises(Stop):
        asyncio.run(tbc._call_async("http://127.0.0.1:8795", "x.y", {}, 5))
    assert captured["headers"] is None


# --------------------------------------------------------------------------- #
# listener -> store -> GUI event / routes
# --------------------------------------------------------------------------- #
def test_listener_started_with_token_and_base_url(mgr):
    lst = FakeListener.last
    assert lst.token == "tbx_test" and lst.started and lst.base_url.startswith("http://")
    assert mgr.status()["listening"] is True


def test_approval_flows_to_store_event_and_route_without_hash(mgr, events, client):
    FakeListener.last.on_approval(approval())
    assert ("TOOLBOX_APPROVAL", {"approval_id": "A1", "server": "osa-system", "tool": "contacts.add"}) in events
    body = client.get("/api/toolbox/approvals").json()
    [a] = body["approvals"]
    assert a["message"] == "Add contact Bob <bob@example.com>?" and a["tool"] == "contacts.add"
    assert "text_hash" not in a and "schema" not in a and "HASH" not in repr(body)
    assert body["status"]["pending"] == 1 and body["status"]["configured"] is True


def test_answer_route_uses_stored_hash_and_ignores_client_hash(mgr, client):
    FakeListener.last.on_approval(approval())
    r = client.post("/api/toolbox/approvals/A1",
                    json={"decision": "approve", "grant_minutes": 5, "text_hash": "EVIL"})
    assert r.status_code == 200
    assert r.json() == {"ok": True, "outcome": "approved", "text": "Approved."}
    assert FakeListener.last.answers == [("A1", "approve", "HASH-A1", 5, "click")]
    assert client.get("/api/toolbox/approvals").json()["approvals"] == []


def test_deny_never_sends_a_grant(mgr, client):
    FakeListener.last.on_approval(approval())
    client.post("/api/toolbox/approvals/A1", json={"decision": "deny"})
    assert FakeListener.last.answers[0][1:4] == ("deny", "HASH-A1", None)


def test_grant_dropped_when_not_grantable(mgr):
    FakeListener.last.on_approval(approval(grantable=False))
    mgr.answer("A1", "approve", grant_minutes=10)
    assert FakeListener.last.answers[0][3] is None


@pytest.mark.parametrize("body", [{"decision": "maybe"}, {"decision": "deny", "grant_minutes": 5},
                                  {"decision": "approve", "grant_minutes": 7}])
def test_bad_bodies_are_400(client, body):
    assert client.post("/api/toolbox/approvals/A1", json=body).status_code == 400


def test_unknown_id_is_an_outcome_not_a_500(client):
    r = client.post("/api/toolbox/approvals/NOPE", json={"decision": "approve"})
    assert r.status_code == 200 and r.json()["ok"] is False and r.json()["outcome"] == "unknown"


@pytest.mark.parametrize("res,outcome,removed", [
    ("too_late", "too_late", True), ("conflict", "conflict", True),
    ("mismatch", "mismatch", False), ("error", "error", False), ("forbidden", "forbidden", False)])
def test_non_ok_results_map_to_outcome_text(mgr, client, res, outcome, removed):
    FakeListener.last.on_approval(approval())
    FakeListener.last.result = res
    r = client.post("/api/toolbox/approvals/A1", json={"decision": "approve"}).json()
    assert r["ok"] is False and r["outcome"] == outcome and r["text"]
    assert (client.get("/api/toolbox/approvals").json()["approvals"] == []) is removed


def test_resolved_event_removes_card_and_publishes(mgr, events):
    FakeListener.last.on_approval(approval())
    FakeListener.last.on_resolved({"id": "A1", "state": "approved", "answered_by": "dashboard"})
    assert mgr.pending() == []
    assert ("TOOLBOX_APPROVAL_RESOLVED", {"approval_id": "A1", "state": "approved"}) in events


def test_resolved_for_unknown_id_is_quiet(mgr, events):
    FakeListener.last.on_resolved({"id": "ZZ", "state": "expired"})
    assert not [e for e in events if e[0] == "TOOLBOX_APPROVAL_RESOLVED"]


def test_approval_update_replaces_not_duplicates(mgr):
    FakeListener.last.on_approval(approval())
    FakeListener.last.on_approval(approval(deadline=170.0))
    [a] = mgr.pending()
    assert a["deadline"] == 170.0


def test_presented_forwarded_once(mgr, client):
    FakeListener.last.on_approval(approval())
    assert client.post("/api/toolbox/approvals/A1/presented").json() == {"ok": True}
    client.post("/api/toolbox/approvals/A1/presented")
    assert FakeListener.last.presented_ids == ["A1"]
    assert client.post("/api/toolbox/approvals/NOPE/presented").json() == {"ok": False}


def test_reconnect_route_restarts_listener(mgr, client):
    first = FakeListener.last
    st = client.post("/api/toolbox/approvals/reconnect").json()["status"]
    assert first.stopped and FakeListener.last is not first and st["listening"] is True


def test_status_callback_tracks_connection(mgr):
    FakeListener.last.on_status(False, "HTTP 401")
    assert mgr.status()["connected"] is False and mgr.status()["error"] == "HTTP 401"
    FakeListener.last.on_status(True, None)
    assert mgr.status()["connected"] is True and mgr.status()["error"] is None


# --------------------------------------------------------------------------- #
# voice: spoken summary (recipient kept) then presented
# --------------------------------------------------------------------------- #
def test_voice_speaks_recipient_then_marks_presented(mgr):
    msg = ("Send this message?\nTo: carol@example.com\n" + "Body line about the quarterly plan. " * 12)
    FakeListener.last.on_approval(approval(message=msg))
    [spoken] = mgr.spoken
    assert "carol@example.com" in spoken and "osa-system" in spoken and spoken.endswith("Say yes or no.")
    assert FakeListener.last.presented_ids == ["A1"]


def test_no_voice_means_no_presented_until_gui(monkeypatch, events):
    monkeypatch.setenv("AGENTICOS_TOOLBOX_TOKEN", "tbx_test")
    m = tba.ToolboxApprovals(listener_factory=FakeListener, speaker=None)
    monkeypatch.setattr(tba, "_default_speaker", lambda: None)
    m.start()
    FakeListener.last.on_approval(approval())
    assert FakeListener.last.presented_ids == []
    m.stop()


# --------------------------------------------------------------------------- #
# chat / voice replies — never approve on ambiguity
# --------------------------------------------------------------------------- #
def shown(mgr, **kw):
    FakeListener.last.on_approval(approval(**kw))
    mgr.presented(kw.get("aid", "A1"))


def test_reply_noop_without_approval(mgr):
    assert mgr.handle_reply("yes") is None


def test_reply_ignored_until_presented(mgr, monkeypatch):
    monkeypatch.setattr(tba, "_default_speaker", lambda: None)
    mgr._speaker = None
    FakeListener.last.on_approval(approval())
    assert mgr.handle_reply("yes") is None and FakeListener.last.answers == []


@pytest.mark.parametrize("text", ["yes", "Yes please", "yes, do it", "approve it"])
def test_clear_yes_approves_with_stored_hash(mgr, text):
    shown(mgr)
    assert mgr.handle_reply(text, "text") == "Approved."
    assert FakeListener.last.answers == [("A1", "approve", "HASH-A1", None, "text")]


def test_yes_by_voice_is_labelled_voice(mgr):
    shown(mgr)
    assert mgr.handle_reply("yes", "voice") == "Approved."
    assert FakeListener.last.answers[0][4] == "voice"


@pytest.mark.parametrize("text", ["no", "don't do it", "no thanks"])
def test_clear_no_denies(mgr, text):
    shown(mgr)
    assert mgr.handle_reply(text) == "Denied."
    assert FakeListener.last.answers[0][1] == "deny"


@pytest.mark.parametrize("text", ["maybe", "yes no", "um yes", "is that ok?", "hmm"])
def test_unclear_never_answers_and_asks_again(mgr, text):
    shown(mgr)
    out = mgr.handle_reply(text)
    assert out and "clear yes or no" in out
    assert FakeListener.last.answers == [] and len(mgr.pending()) == 1


def test_long_chatter_is_a_normal_turn_and_never_approves(mgr):
    shown(mgr)
    assert mgr.handle_reply("can you tell me what the weather is going to be like tomorrow morning") is None
    assert FakeListener.last.answers == []


def test_two_open_approvals_are_never_guessed(mgr):
    shown(mgr, aid="A1")
    shown(mgr, aid="B2")
    out = mgr.handle_reply("yes")
    assert "2 approvals" in out and FakeListener.last.answers == []


def test_reply_after_too_late_says_so(mgr):
    shown(mgr)
    FakeListener.last.result = "too_late"
    assert "Too late" in mgr.handle_reply("yes")
    assert mgr.pending() == []


# --------------------------------------------------------------------------- #
# wired into the real chat route
# --------------------------------------------------------------------------- #
def test_chat_route_answers_without_an_llm_turn(mgr, monkeypatch):
    from gui.sidecar.routes import api_osa

    monkeypatch.setattr(tba, "manager", mgr)
    monkeypatch.setattr(api_osa, "_maybe_speak_reply", lambda r: None)
    shown(mgr)
    app = FastAPI()
    app.include_router(api_osa.router)
    r = TestClient(app).post("/api/osa/chat", json={"message": "yes", "thread_id": "t1", "source": "voice"})
    assert r.status_code == 200 and r.json()["reply"] == "Approved." and r.json()["toolbox_approval"] is True
    assert FakeListener.last.answers[0][4] == "voice"


def test_live_osa_confirm_wins_over_toolbox_approval(mgr, monkeypatch):
    from gui.sidecar.routes import api_osa

    monkeypatch.setattr(tba, "manager", mgr)
    shown(mgr)
    api_osa.record_pending("t2", "delete", "delete a file")
    try:
        assert api_osa._toolbox_approval_reply("yes", "t2", None) is None
    finally:
        api_osa.clear_pending("t2")
    assert FakeListener.last.answers == []


# --------------------------------------------------------------------------- #
# Touch ID: an approve is "confirming" until ToolBox's resolved event
# --------------------------------------------------------------------------- #
def _confirming(mgr):
    FakeListener.last.on_approval(approval())
    FakeListener.last.result = "confirming"
    return mgr.answer("A1", "approve")


def test_approve_is_confirming_not_approved(mgr, events):
    r = _confirming(mgr)
    assert r["outcome"] == "confirming" and "Waiting for Touch ID…" in r["text"]
    [p] = mgr.pending()
    assert p["id"] == "A1" and p["state"] == "confirming"          # card stays
    assert "text_hash" not in p
    assert ("TOOLBOX_APPROVAL_CONFIRMING", {"approval_id": "A1"}) in events
    assert mgr.spoken[-1] == "Touch the sensor to confirm."
    assert not [e for e in events if e[0] == "TOOLBOX_APPROVAL_RESOLVED"]


def test_confirming_then_approved(mgr, events):
    _confirming(mgr)
    mgr.spoken.clear()
    FakeListener.last.on_resolved({"id": "A1", "state": "approved", "via": "app"})
    assert mgr.pending() == []
    [c] = mgr.recently_closed()
    assert c["state"] == "approved" and c["text"] == "Approved."
    assert mgr.spoken == ["Approved."]
    assert ("TOOLBOX_APPROVAL_RESOLVED", {"approval_id": "A1", "state": "approved", "text": "Approved."}) in events


@pytest.mark.parametrize("reason,text", [
    ("touch_id_cancelled", "Touch ID cancelled — not run."),
    ("touch_id_failed", "Touch ID failed — not run."),
    ("touch_id_timeout", "Touch ID timed out — not run."),
    ("touch_id_unavailable", "Touch ID unavailable — not run."),
    ("could_not_confirm", "Couldn't confirm with Touch ID — not run."),
    ("audit_log_unavailable", "ToolBox couldn't write its audit log — not run."),
])
def test_confirming_then_unconfirmed_is_never_approved(mgr, reason, text):
    _confirming(mgr)
    mgr.spoken.clear()
    FakeListener.last.on_resolved({"id": "A1", "state": "unconfirmed", "reason": reason})
    [c] = mgr.recently_closed()
    assert c["text"] == text and "Approved" not in c["text"]
    assert mgr.spoken == [text]


def test_confirming_event_from_dashboard_marks_the_card(mgr, events):
    FakeListener.last.on_approval(approval())
    FakeListener.last.on_confirming({"id": "A1", "state": "confirming"})
    assert mgr.pending()[0]["state"] == "confirming"
    FakeListener.last.on_confirming({"id": "A1", "state": "confirming"})   # replay: once
    assert [e for e in events if e[0] == "TOOLBOX_APPROVAL_CONFIRMING"] == [
        ("TOOLBOX_APPROVAL_CONFIRMING", {"approval_id": "A1"})]


def test_no_second_answer_while_confirming(mgr):
    _confirming(mgr)
    n = len(FakeListener.last.answers)
    assert mgr.answer("A1", "deny")["outcome"] == "confirming"
    assert len(FakeListener.last.answers) == n


def test_busy_keeps_the_card(mgr):
    FakeListener.last.on_approval(approval())
    FakeListener.last.result = "busy"
    r = mgr.answer("A1", "approve")
    assert r["outcome"] == "busy" and mgr.pending()[0]["state"] == "pending"


def test_chat_yes_reports_waiting_for_touch_id(mgr):
    FakeListener.last.on_approval(approval())
    mgr.presented("A1")
    FakeListener.last.result = "confirming"
    reply = mgr.handle_reply("yes", "text")
    assert "Waiting for Touch ID…" in reply and "Touch the sensor" in reply
    assert mgr.handle_reply("yes", "voice") == reply          # still waiting; no second answer
    assert len(FakeListener.last.answers) == 1
    assert FakeListener.last.answers[0][4] == "text"


def test_route_confirming_is_ok_and_closed_listed(mgr, client):
    c = client
    FakeListener.last.on_approval(approval())
    FakeListener.last.result = "confirming"
    r = c.post("/api/toolbox/approvals/A1", json={"decision": "approve"}).json()
    assert r["ok"] is True and r["outcome"] == "confirming"
    assert c.get("/api/toolbox/approvals").json()["approvals"][0]["state"] == "confirming"
    FakeListener.last.on_resolved({"id": "A1", "state": "unconfirmed", "reason": "touch_id_cancelled"})
    d = c.get("/api/toolbox/approvals").json()
    assert d["approvals"] == [] and d["closed"][0]["text"] == "Touch ID cancelled — not run."


def test_start_passes_on_confirming(mgr):
    assert callable(FakeListener.last.on_confirming)
