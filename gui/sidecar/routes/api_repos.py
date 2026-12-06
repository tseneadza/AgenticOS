"""Repos view API — git repo/branch status THROUGH ToolBox (2026-12-06).

AgenticOS gets repo data from Tony's ``repo-status`` MCP server via the
ToolBox gateway (``core.toolbox_client``) — the one path shared by all his
agentic apps — never by importing repostatus. Every route answers 200 with a
shape the Repos view can render; ToolBox being down, refusing the app, or
timing out comes back as ``{ok: false, error: {kind, detail}}``, never a 500
or a hang.

- GET  /api/repos/status         full report (cached ≤10 min by repo-status)
- POST /api/repos/refresh        full report after a fresh scan (10-20 s)
- POST /api/repos/open-report    open the HTML report in the browser
- GET  /api/repos/toolbox        ToolBox status
- POST /api/repos/toolbox/start  kickstart the ToolBox LaunchAgent

Routes are sync ``def`` so FastAPI runs the blocking ToolBox work in its
threadpool, off the event loop.
"""
from __future__ import annotations

from fastapi import APIRouter

from core import toolbox_client

router = APIRouter()

REPORT_TOOL = "repo-status.git_repos_full_report"
OPEN_TOOL = "repo-status.open_git_repos_report"
STATUS_TIMEOUT_S = 45
REFRESH_TIMEOUT_S = 90
OPEN_TIMEOUT_S = 30


def _report(refresh: bool, timeout: float) -> dict:
    res = toolbox_client.call_tool(
        REPORT_TOOL, {"refresh": refresh, "include_third_party": False}, timeout=timeout
    )
    if res.ok and isinstance(res.structured, dict):
        return {"ok": True, "toolbox": toolbox_client.status(), "report": res.structured}
    if res.ok:  # answered, but without the structured report
        kind, detail = "tool_error", "repo-status returned no structured report."
    else:
        kind, detail = res.error_kind or "tool_error", res.detail
    return {
        "ok": False,
        "toolbox": toolbox_client.status(),
        "error": {"kind": kind, "detail": detail},
        "report": None,
    }


@router.get("/api/repos/status")
def repos_status() -> dict:
    """Full repo-status report (cached; fast)."""
    return _report(refresh=False, timeout=STATUS_TIMEOUT_S)


@router.post("/api/repos/refresh")
def repos_refresh() -> dict:
    """Full repo-status report after a fresh scan."""
    return _report(refresh=True, timeout=REFRESH_TIMEOUT_S)


@router.post("/api/repos/open-report")
def repos_open_report() -> dict:
    """Open repo-status's HTML report in the default browser."""
    res = toolbox_client.call_tool(OPEN_TOOL, {"refresh": False}, timeout=OPEN_TIMEOUT_S)
    if res.ok:
        return {"ok": True, "detail": res.text or "Opened the repos report."}
    return {"ok": False, "detail": res.detail}


@router.get("/api/repos/toolbox")
def repos_toolbox() -> dict:
    """ToolBox status: {running, url, reason, detail, can_start}."""
    return toolbox_client.status()


@router.post("/api/repos/toolbox/start")
def repos_toolbox_start() -> dict:
    """Start ToolBox (LaunchAgent kickstart): {started, running, detail}."""
    return toolbox_client.start()
