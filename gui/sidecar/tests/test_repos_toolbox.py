"""Repos feature — repo-status through ToolBox (2026-12-06).

Covers ``core.toolbox_client`` (status / start / call_tool error mapping,
including ToolBox's app-gate refusal), the ``/api/repos/*`` route contract the
Repos view relies on, OSA's ``repo_status`` tool (dispatch per kind/repo,
failure sentences, TOOL_SPECS/LOCAL consistency, routing) and the briefing's
optional Repos line.

Hermetic: no real ToolBox, no real launchctl. conftest's autouse
``_isolate_toolbox`` already makes ToolBox look "not running" for every test;
the originals are captured here at import (before any fixture runs) so the
client's own logic can still be exercised against fakes at its boundary
(urllib, launchctl, the async MCP runner).

Authored inline (CLAUDE.md test-author subagent not spawnable from this
surface — documented fallback).
"""
from __future__ import annotations

import json
import socket
import subprocess
import types

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core import toolbox_client as tbc
from gui.sidecar.routes import api_repos

REAL_STATUS = tbc.status
REAL_START = tbc.start
REAL_CALL_TOOL = tbc.call_tool

RUNNING = {"running": True, "url": "http://127.0.0.1:8795", "reason": None,
           "detail": "ToolBox is running (3 servers).", "can_start": True}
DOWN = {"running": False, "url": "http://127.0.0.1:8795", "reason": "not_running",
        "detail": "ToolBox isn't running at http://127.0.0.1:8795.", "can_start": True}

GATE_TEXT_NAMED = "ToolBox is waiting for you to allow agenticos (Requests in the ToolBox dashboard)"
GATE_TEXT_NAMELESS = (
    "This app doesn't send a name, so ToolBox can't tell it apart from other apps and can't let it "
    "in while new apps must ask first. Set the app's MCP client name, or choose \"Allow and show "
    "it\" in ToolBox Settings → Apps.")

REPORT = {"generated_at": "2026-12-06T10:00:00", "duration_s": 1.2, "owners": ["tony"],
          "config": {"roots": ["~/Codehome"], "stale_days": 30, "fetch": True, "behind_parent_warn": 5},
          "repos": [{"name": "rigel", "branches": []}],
          "counts": {"repos": 1, "third_party": 0, "branches": 2, "never_pushed": 0, "unpushed": 1,
                     "dirty": 0, "conflicts": 0, "stale": 0, "merged": 0, "no_remote": 0},
          "report_html": "/tmp/latest.html"}


def _ok(text="", structured=None):
    return tbc.ToolCallResult(ok=True, text=text, structured=structured)


def _fail(kind, detail="x"):
    return tbc.ToolCallResult(ok=False, error_kind=kind, detail=detail)


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(api_repos.router)
    return TestClient(app)


# ═══════════════════════════════════════════════════════════════════════════
# toolbox_client: location + status
# ═══════════════════════════════════════════════════════════════════════════

def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class TestStatus:
    def test_base_url_defaults_when_service_json_missing(self, tmp_path, monkeypatch):
        monkeypatch.setenv("TOOLBOX_HOME", str(tmp_path))
        assert tbc.base_url() == "http://127.0.0.1:8795"

    def test_base_url_reads_service_json(self, tmp_path, monkeypatch):
        (tmp_path / "service.json").write_text(json.dumps({"host": "127.0.0.1", "port": 9911}))
        monkeypatch.setenv("TOOLBOX_HOME", str(tmp_path))
        assert tbc.base_url() == "http://127.0.0.1:9911"

    def test_base_url_survives_garbage_service_json(self, tmp_path, monkeypatch):
        (tmp_path / "service.json").write_text("{not json")
        monkeypatch.setenv("TOOLBOX_HOME", str(tmp_path))
        assert tbc.base_url() == "http://127.0.0.1:8795"

    def test_status_not_running_when_nothing_listens(self, tmp_path, monkeypatch):
        port = _free_port()  # bound then released: nothing listening
        (tmp_path / "service.json").write_text(json.dumps({"host": "127.0.0.1", "port": port}))
        monkeypatch.setenv("TOOLBOX_HOME", str(tmp_path))
        monkeypatch.setattr(tbc, "_plist_path", lambda: tmp_path / "missing.plist")
        st = REAL_STATUS(timeout=1)
        assert st["running"] is False
        assert st["reason"] == "not_running"
        assert st["url"] == f"http://127.0.0.1:{port}"
        assert st["can_start"] is False
        assert "isn't running" in st["detail"]

    def test_status_can_start_reflects_plist(self, tmp_path, monkeypatch):
        plist = tmp_path / "dev.toolbox.service.plist"
        plist.write_text("<plist/>")
        monkeypatch.setenv("TOOLBOX_HOME", str(tmp_path / "nohome"))
        monkeypatch.setattr(tbc, "_plist_path", lambda: plist)

        def refuse(req, timeout=None):
            raise tbc.urllib.error.URLError(ConnectionRefusedError(61, "Connection refused"))

        monkeypatch.setattr(tbc.urllib.request, "urlopen", refuse)
        st = REAL_STATUS()
        assert st == {**st, "running": False, "reason": "not_running", "can_start": True}

    def test_status_running(self, tmp_path, monkeypatch):
        monkeypatch.setenv("TOOLBOX_HOME", str(tmp_path))

        class _Resp:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return json.dumps({"servers": {"a": {}, "b": {}}}).encode()

        monkeypatch.setattr(tbc.urllib.request, "urlopen", lambda req, timeout=None: _Resp())
        st = REAL_STATUS()
        assert st["running"] is True and st["reason"] is None
        assert "2 servers" in st["detail"]

    def test_status_error_on_bad_body(self, tmp_path, monkeypatch):
        monkeypatch.setenv("TOOLBOX_HOME", str(tmp_path))

        class _Resp:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return b"<html>not json</html>"

        monkeypatch.setattr(tbc.urllib.request, "urlopen", lambda req, timeout=None: _Resp())
        st = REAL_STATUS()
        assert st["running"] is False and st["reason"] == "error"


# ═══════════════════════════════════════════════════════════════════════════
# toolbox_client: start (launchctl faked)
# ═══════════════════════════════════════════════════════════════════════════

class TestStart:
    def _cp(self, rc, out=""):
        return subprocess.CompletedProcess(args=[], returncode=rc, stdout=out, stderr="")

    def test_start_without_plist(self, tmp_path, monkeypatch):
        monkeypatch.setattr(tbc, "_plist_path", lambda: tmp_path / "missing.plist")
        calls = []
        monkeypatch.setattr(tbc, "_launchctl", lambda args, timeout=10: calls.append(args))
        res = REAL_START(wait_s=0)
        assert res["started"] is False and res["running"] is False
        assert calls == []

    def test_start_bootstraps_when_not_loaded_then_kickstarts(self, tmp_path, monkeypatch):
        plist = tmp_path / "dev.toolbox.service.plist"
        plist.write_text("<plist/>")
        monkeypatch.setattr(tbc, "_plist_path", lambda: plist)
        calls = []

        def fake(args, timeout=10):
            calls.append(list(args))
            return self._cp(1 if args[0] == "print" else 0)

        monkeypatch.setattr(tbc, "_launchctl", fake)
        monkeypatch.setattr(tbc, "status", lambda timeout=2: dict(RUNNING))
        res = REAL_START(wait_s=1)
        assert res == {"started": True, "running": True, "detail": "ToolBox is running."}
        verbs = [c[0] for c in calls]
        assert verbs == ["print", "bootstrap", "kickstart"]
        assert calls[1][2] == str(plist)
        assert calls[2][:2] == ["kickstart", "-k"] and calls[2][2].endswith("/dev.toolbox.service")

    def test_start_skips_bootstrap_when_loaded(self, tmp_path, monkeypatch):
        plist = tmp_path / "p.plist"
        plist.write_text("<plist/>")
        monkeypatch.setattr(tbc, "_plist_path", lambda: plist)
        calls = []
        monkeypatch.setattr(tbc, "_launchctl", lambda args, timeout=10: (calls.append(args[0]), self._cp(0))[1])
        monkeypatch.setattr(tbc, "status", lambda timeout=2: dict(RUNNING))
        assert REAL_START(wait_s=1)["running"] is True
        assert calls == ["print", "kickstart"]

    def test_start_times_out_when_never_answers(self, tmp_path, monkeypatch):
        plist = tmp_path / "p.plist"
        plist.write_text("<plist/>")
        monkeypatch.setattr(tbc, "_plist_path", lambda: plist)
        monkeypatch.setattr(tbc, "_launchctl", lambda args, timeout=10: self._cp(0))
        monkeypatch.setattr(tbc, "status", lambda timeout=2: dict(DOWN))
        monkeypatch.setattr(tbc.time, "sleep", lambda s: None)
        res = REAL_START(wait_s=0)
        assert res["started"] is True and res["running"] is False
        assert "isn't answering" in res["detail"]

    def test_start_reports_kickstart_failure(self, tmp_path, monkeypatch):
        plist = tmp_path / "p.plist"
        plist.write_text("<plist/>")
        monkeypatch.setattr(tbc, "_plist_path", lambda: plist)
        monkeypatch.setattr(tbc, "_launchctl", lambda args, timeout=10: self._cp(
            0 if args[0] == "print" else 5, "boom"))
        res = REAL_START(wait_s=0)
        assert res["started"] is False and "kickstart failed" in res["detail"]

    def test_launchctl_uses_argv_list_no_shell(self, monkeypatch):
        seen = {}

        def fake_run(argv, **kw):
            seen["argv"], seen["kw"] = argv, kw
            return self._cp(0)

        monkeypatch.setattr(tbc.subprocess, "run", fake_run)
        tbc._launchctl(["print", "gui/501/dev.toolbox.service"], timeout=3)
        assert seen["argv"] == ["launchctl", "print", "gui/501/dev.toolbox.service"]
        assert not seen["kw"].get("shell") and seen["kw"]["timeout"] == 3


# ═══════════════════════════════════════════════════════════════════════════
# toolbox_client: call_tool error mapping (async runner faked)
# ═══════════════════════════════════════════════════════════════════════════

def _mcp_result(text, is_error=False, structured=None):
    block = types.SimpleNamespace(type="text", text=text)
    return types.SimpleNamespace(content=[block], isError=is_error, structuredContent=structured)


class TestCallTool:
    @pytest.fixture(autouse=True)
    def _running(self, monkeypatch):
        monkeypatch.setattr(tbc, "status", lambda timeout=2: dict(RUNNING))

    def _runner(self, monkeypatch, result=None, err=None, timed_out=False):
        seen = {}

        def fake(url, tool, arguments, timeout):
            seen.update(url=url, tool=tool, arguments=arguments, timeout=timeout)
            return result, err, timed_out

        monkeypatch.setattr(tbc, "_run_in_fresh_loop", fake)
        return seen

    def test_ok_passes_text_and_structured(self, monkeypatch):
        seen = self._runner(monkeypatch, result=_mcp_result("hi", structured={"a": 1}))
        res = REAL_CALL_TOOL("repo-status.git_repos_summary", {"refresh": False}, timeout=5)
        assert res.ok and res.text == "hi" and res.structured == {"a": 1} and res.error_kind is None
        assert seen["tool"] == "repo-status.git_repos_summary"
        assert seen["arguments"] == {"refresh": False}

    @pytest.mark.parametrize("text", [GATE_TEXT_NAMED, GATE_TEXT_NAMELESS])
    def test_app_gate_text_maps_to_app_blocked(self, monkeypatch, text):
        self._runner(monkeypatch, result=_mcp_result(text, is_error=True))
        res = REAL_CALL_TOOL("repo-status.git_repos_summary", {}, timeout=5)
        assert not res.ok and res.error_kind == "app_blocked"
        assert '"agenticos"' in res.detail and "Settings → Apps" in res.detail

    def test_other_error_maps_to_tool_error(self, monkeypatch):
        self._runner(monkeypatch, result=_mcp_result("unknown tool repo-status.nope", is_error=True))
        res = REAL_CALL_TOOL("repo-status.nope", {}, timeout=5)
        assert not res.ok and res.error_kind == "tool_error"
        assert "unknown tool" in res.detail

    def test_timeout(self, monkeypatch):
        self._runner(monkeypatch, timed_out=True)
        res = REAL_CALL_TOOL("repo-status.git_repos_full_report", {}, timeout=5)
        assert not res.ok and res.error_kind == "timeout"

    def test_connect_error_in_exception_group_maps_to_not_running(self, monkeypatch):
        import httpx
        group = BaseExceptionGroup("tg", [httpx.ConnectError("refused")])
        self._runner(monkeypatch, err=group)
        res = REAL_CALL_TOOL("repo-status.x", {}, timeout=5)
        assert res.error_kind == "not_running"

    def test_unexpected_exception_maps_to_tool_error(self, monkeypatch):
        self._runner(monkeypatch, err=RuntimeError("protocol mismatch"))
        res = REAL_CALL_TOOL("repo-status.x", {}, timeout=5)
        assert res.error_kind == "tool_error" and "protocol mismatch" in res.detail

    def test_not_running_short_circuits_without_mcp(self, monkeypatch):
        monkeypatch.setattr(tbc, "status", lambda timeout=2: dict(DOWN))
        called = []
        monkeypatch.setattr(tbc, "_run_in_fresh_loop", lambda *a: called.append(a))
        res = REAL_CALL_TOOL("repo-status.x", {}, timeout=5)
        assert res.error_kind == "not_running" and called == []

    def test_fresh_loop_runner_works_inside_running_loop(self, monkeypatch):
        """A sync caller already inside an event loop must not crash."""
        import asyncio

        async def fake_call_async(url, tool, arguments, timeout):
            return _mcp_result("from-thread")

        monkeypatch.setattr(tbc, "_call_async", fake_call_async)

        async def inside():
            return tbc._run_in_fresh_loop("http://x", "t", {}, 5)

        result, err, timed_out = asyncio.run(inside())
        assert err is None and not timed_out and result.content[0].text == "from-thread"

    def test_is_app_gate_text(self):
        assert tbc.is_app_gate_text(GATE_TEXT_NAMED)
        assert not tbc.is_app_gate_text("repo not found")


# ═══════════════════════════════════════════════════════════════════════════
# /api/repos/* contract
# ═══════════════════════════════════════════════════════════════════════════

class TestRoutes:
    def test_router_mounted_in_sidecar_app(self):
        from gui.sidecar.app import app
        paths = {getattr(r, "path", None) for r in app.routes}
        for p in ("/api/repos/status", "/api/repos/refresh", "/api/repos/open-report",
                  "/api/repos/toolbox", "/api/repos/toolbox/start"):
            assert p in paths

    def test_status_ok_shape(self, client, monkeypatch):
        seen = {}

        def fake(tool, arguments=None, timeout=30):
            seen.update(tool=tool, arguments=arguments, timeout=timeout)
            return _ok("35 repos", REPORT)

        monkeypatch.setattr(tbc, "call_tool", fake)
        monkeypatch.setattr(tbc, "status", lambda timeout=2: dict(RUNNING))
        r = client.get("/api/repos/status")
        assert r.status_code == 200
        body = r.json()
        assert body == {"ok": True, "toolbox": RUNNING, "report": REPORT}
        assert seen["tool"] == "repo-status.git_repos_full_report"
        assert seen["arguments"]["refresh"] is False
        assert 30 <= seen["timeout"] <= 60

    @pytest.mark.parametrize("kind", ["not_running", "app_blocked", "timeout", "tool_error"])
    def test_status_failure_shape(self, client, monkeypatch, kind):
        monkeypatch.setattr(tbc, "call_tool", lambda tool, arguments=None, timeout=30: _fail(kind, f"d-{kind}"))
        r = client.get("/api/repos/status")
        assert r.status_code == 200
        body = r.json()
        assert body["ok"] is False and body["report"] is None
        assert body["error"] == {"kind": kind, "detail": f"d-{kind}"}
        assert set(body["toolbox"]) == {"running", "url", "reason", "detail", "can_start"}

    def test_status_ok_without_structured_is_tool_error(self, client, monkeypatch):
        monkeypatch.setattr(tbc, "call_tool", lambda tool, arguments=None, timeout=30: _ok("text only"))
        body = client.get("/api/repos/status").json()
        assert body["ok"] is False and body["error"]["kind"] == "tool_error"

    def test_status_default_isolation_is_not_running(self, client):
        # conftest's isolation: no ToolBox → informative not_running, never 500.
        body = client.get("/api/repos/status").json()
        assert body["ok"] is False and body["error"]["kind"] == "not_running"
        assert body["toolbox"]["running"] is False

    def test_refresh_uses_refresh_true_and_longer_timeout(self, client, monkeypatch):
        seen = {}

        def fake(tool, arguments=None, timeout=30):
            seen.update(arguments=arguments, timeout=timeout)
            return _ok("", REPORT)

        monkeypatch.setattr(tbc, "call_tool", fake)
        body = client.post("/api/repos/refresh").json()
        assert body["ok"] is True and body["report"] == REPORT
        assert seen["arguments"]["refresh"] is True and seen["timeout"] >= 60

    def test_open_report(self, client, monkeypatch):
        seen = {}
        monkeypatch.setattr(tbc, "call_tool", lambda tool, arguments=None, timeout=30: (
            seen.update(tool=tool), _ok("Opened the report."))[1])
        assert client.post("/api/repos/open-report").json() == {"ok": True, "detail": "Opened the report."}
        assert seen["tool"] == "repo-status.open_git_repos_report"

    def test_open_report_failure(self, client, monkeypatch):
        monkeypatch.setattr(tbc, "call_tool", lambda tool, arguments=None, timeout=30: _fail("app_blocked", "allow it"))
        assert client.post("/api/repos/open-report").json() == {"ok": False, "detail": "allow it"}

    def test_toolbox_status_route(self, client, monkeypatch):
        monkeypatch.setattr(tbc, "status", lambda timeout=2: dict(RUNNING))
        assert client.get("/api/repos/toolbox").json() == RUNNING

    def test_toolbox_start_route(self, client, monkeypatch):
        monkeypatch.setattr(tbc, "start", lambda wait_s=10: {"started": True, "running": True, "detail": "ok"})
        assert client.post("/api/repos/toolbox/start").json() == {"started": True, "running": True, "detail": "ok"}


# ═══════════════════════════════════════════════════════════════════════════
# OSA repo_status tool
# ═══════════════════════════════════════════════════════════════════════════

class TestOsaRepoStatus:
    @pytest.fixture
    def tb(self):
        from agents.osa_agent import OSAToolbox
        return OSAToolbox(approval_fn=lambda a, d: "deny")

    def _spy(self, monkeypatch, result=None):
        seen = {}

        def fake(tool, arguments=None, timeout=30):
            seen.update(tool=tool, arguments=arguments)
            return result or _ok("You have 3 repos.")

        monkeypatch.setattr(tbc, "call_tool", fake)
        return seen

    def test_summary_default(self, tb, monkeypatch):
        seen = self._spy(monkeypatch)
        assert tb.repo_status() == "You have 3 repos."
        assert seen["tool"] == "repo-status.git_repos_summary"

    @pytest.mark.parametrize("kind", ["unpushed", "never_pushed", "conflicts", "dirty", "all"])
    def test_attention_kinds(self, tb, monkeypatch, kind):
        seen = self._spy(monkeypatch)
        tb.repo_status(kind)
        assert seen["tool"] == "repo-status.git_branches_attention"
        assert seen["arguments"]["kind"] == kind

    def test_repo_given_uses_repo_branches(self, tb, monkeypatch):
        seen = self._spy(monkeypatch)
        tb.repo_status("unpushed", repo="rigel")
        assert seen["tool"] == "repo-status.git_repo_branches"
        assert seen["arguments"]["repo"] == "rigel"

    def test_open(self, tb, monkeypatch):
        seen = self._spy(monkeypatch)
        tb.repo_status("open")
        assert seen["tool"] == "repo-status.open_git_repos_report"

    def test_truncates_long_text(self, tb, monkeypatch):
        self._spy(monkeypatch, _ok("x" * 9000))
        out = tb.repo_status()
        assert len(out) < 4100 and out.endswith("(truncated)")

    def test_not_running_sentence_mentions_start_button(self, tb):
        out = tb.repo_status("unpushed")  # conftest isolation → not_running
        assert "ToolBox isn't running" in out and "Start button" in out

    def test_app_blocked_sentence(self, tb, monkeypatch):
        self._spy(monkeypatch, _fail("app_blocked"))
        out = tb.repo_status()
        assert "agenticos" in out and "Settings" in out

    def test_timeout_sentence(self, tb, monkeypatch):
        self._spy(monkeypatch, _fail("timeout"))
        assert "too long" in tb.repo_status()


class TestOsaRegistry:
    def test_spec_is_local_free_read_only(self):
        from agents.osa_agent import TOOL_SPECS, LOCAL_TOOL_NAMES
        spec = next(s for s in TOOL_SPECS if s.name == "repo_status")
        assert spec.local is True and spec.guard == "free"
        assert "repo_status" in LOCAL_TOOL_NAMES
        assert any("push" in t for t in spec.triggers)

    def test_bound_on_local_and_cloud(self):
        from agents import osa_agent
        tb = osa_agent.OSAToolbox(approval_fn=lambda a, d: "deny")
        assert "repo_status" in {t.name for t in osa_agent.build_tools(tb)}
        assert "repo_status" in {t.name for t in osa_agent.build_tools(tb, only=osa_agent.LOCAL_TOOL_NAMES)}

    @pytest.mark.parametrize("msg", [
        "anything I forgot to push?", "status of my repos", "which branches aren't pushed",
        "any unpushed branches?",
    ])
    def test_repo_questions_route_local(self, msg):
        from agents import osa_agent
        assert osa_agent.route_turn(msg) == "local"

    def test_heavy_still_wins(self):
        from agents import osa_agent
        assert osa_agent.route_turn("why won't this branch push") == "default"


# ═══════════════════════════════════════════════════════════════════════════
# Briefing Repos line
# ═══════════════════════════════════════════════════════════════════════════

class TestBriefingReposLine:
    @pytest.fixture
    def op(self, monkeypatch):
        from gui.sidecar import osa_proactive as op
        monkeypatch.setattr(op, "_compose_attention_core", lambda: "Morning, Tony.")
        return op

    def _counts(self, monkeypatch, **counts):
        base = {"repos": 5, "branches": 9, "unpushed": 0, "never_pushed": 0, "conflicts": 0, "dirty": 4}
        base.update(counts)
        seen = {}

        def fake(tool, arguments=None, timeout=30):
            seen.update(tool=tool, arguments=arguments, timeout=timeout)
            return _ok("summary", {"counts": base, "urgent": []})

        monkeypatch.setattr(tbc, "call_tool", fake)
        return seen

    def test_line_appended_when_urgent(self, op, monkeypatch):
        seen = self._counts(monkeypatch, unpushed=2, conflicts=3)
        text = op.compose_attention_briefing()
        assert text == ("Morning, Tony. Repos: 2 branches with unpushed work and 3 that "
                        "would conflict when merged.")
        assert seen["tool"] == "repo-status.git_repos_summary"
        assert seen["arguments"] == {"refresh": False}
        assert seen["timeout"] <= 20

    def test_line_wording_variants(self, op, monkeypatch):
        self._counts(monkeypatch, never_pushed=1)
        assert op.repos_line() == "Repos: 1 branch never pushed."
        self._counts(monkeypatch, unpushed=1, never_pushed=7, conflicts=3)
        assert op.repos_line() == ("Repos: 1 branch with unpushed work, 7 never pushed and 3 that "
                                   "would conflict when merged.")
        self._counts(monkeypatch, conflicts=2)
        assert op.repos_line() == "Repos: 2 branches that would conflict when merged."

    def test_no_line_when_nothing_urgent(self, op, monkeypatch):
        self._counts(monkeypatch)  # only dirty
        assert op.compose_attention_briefing() == "Morning, Tony."

    def test_silent_when_toolbox_down(self, op):
        # conftest isolation → not_running
        assert op.compose_attention_briefing() == "Morning, Tony."

    def test_silent_when_client_raises(self, op, monkeypatch):
        def boom(*a, **k):
            raise RuntimeError("kaboom")

        monkeypatch.setattr(tbc, "call_tool", boom)
        assert op.compose_attention_briefing() == "Morning, Tony."

    def test_slow_toolbox_does_not_block(self, op, monkeypatch):
        import time as _t
        monkeypatch.setattr(op, "REPOS_LINE_TIMEOUT_S", -2.6)  # remaining → 0.5 s floor

        def slow(*a, **k):
            _t.sleep(2)
            return _ok("", {"counts": {"unpushed": 4}})

        monkeypatch.setattr(tbc, "call_tool", slow)
        started = _t.monotonic()
        assert op.compose_attention_briefing() == "Morning, Tony."
        assert _t.monotonic() - started < 1.5

    def test_fallback_compose_briefing_untouched(self, monkeypatch):
        """compose_briefing() itself never gains the line."""
        from gui.sidecar import osa_proactive as op
        self._counts(monkeypatch, unpushed=2)
        assert "Repos:" not in op.compose_briefing()
