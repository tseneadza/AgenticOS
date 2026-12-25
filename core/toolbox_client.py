"""ToolBox client — AgenticOS's one path to Tony's MCP gateway.

ToolBox (``~/Codehome/ToolBox``) is the shared MCP gateway all of Tony's
agentic apps use (streamable HTTP at ``http://127.0.0.1:8795/mcp``). It
exposes three tools to agents — ``need``, ``call``, ``request`` — and
``call`` passes the underlying server's CallToolResult straight through.
AgenticOS uses it for the Repos feature (the ``repo-status`` server), so the
data comes through the same path Rigel and Fritz use instead of importing
repostatus directly (Tony's decision, 2026-12-06).

Public, synchronous API (safe from FastAPI sync routes, worker threads and
the OSA toolbox; no FastAPI imports, no new dependencies):

    base_url()                       -> "http://host:port"
    status(timeout=2)                -> {running, url, reason, detail, can_start}
    start(wait_s=10)                 -> {started, running, detail}
    call_tool(tool, arguments, timeout) -> ToolCallResult

Failures never raise: they come back as ``ToolCallResult(ok=False,
error_kind=...)`` with ``error_kind`` one of ``not_running`` (nothing
listening), ``app_blocked`` (ToolBox's app gate refused the ``agenticos``
client), ``tool_error`` (the tool or ToolBox reported an error) or
``timeout``.

Where ToolBox is: ``~/.toolbox/service.json`` (host + port, written by
``toolbox serve``), falling back to 127.0.0.1:8795. It runs as the LaunchAgent
``dev.toolbox.service``; ``start()`` kickstarts it.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import subprocess
import threading
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

CLIENT_NAME = "agenticos"
CLIENT_VERSION = "0.1.0"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8795
LAUNCH_LABEL = "dev.toolbox.service"

# App token for ToolBox's approval channel (ToolBox docs/APPROVALS.md). Minted
# with ``toolbox token agenticos`` and stored OUTSIDE git: the env var wins,
# else this 0600 file (same ~/.agentic-os/ home as .env and shell.sock).
TOKEN_ENV = "AGENTICOS_TOOLBOX_TOKEN"
TOKEN_FILE = Path.home() / ".agentic-os" / "toolbox_token"

# Phrases ToolBox's app gate uses when it refuses a client (ToolBox
# src/toolbox/core.py app_gate): "ToolBox is waiting for you to allow <name>"
# and, for nameless clients, "... can't let it in while new apps must ask
# first ... ToolBox Settings → Apps."
_APP_GATE_MARKERS = (
    "waiting for you to allow",
    "new apps must ask first",
    "settings → apps",
    "settings -> apps",
)

APP_BLOCKED_DETAIL = (
    'ToolBox hasn\'t allowed AgenticOS yet. Open ToolBox → Settings → Apps '
    '(or Requests in the ToolBox dashboard) and allow "agenticos".'
)


@dataclass
class ToolCallResult:
    """Outcome of one ToolBox ``call``. ``ok`` False ⇒ ``error_kind`` is set."""
    ok: bool
    text: str = ""
    structured: Any = None
    error_kind: str | None = None   # None | not_running | app_blocked | tool_error | timeout
    detail: str = ""


# --------------------------------------------------------------------------- #
# Location + status
# --------------------------------------------------------------------------- #
def _toolbox_home() -> Path:
    return Path(os.getenv("TOOLBOX_HOME", str(Path.home() / ".toolbox"))).expanduser()


def token_info() -> dict:
    """Where AgenticOS's ToolBox app token comes from. Never returns the token
    text in anything meant for display: ``{token, source, warning}`` where
    ``source`` is ``"env"``, ``"file"`` or ``None`` (no token set)."""
    env = (os.getenv(TOKEN_ENV) or "").strip()
    if env:
        return {"token": env, "source": "env", "warning": None}
    try:
        path = Path(os.getenv("AGENTICOS_TOOLBOX_TOKEN_FILE") or TOKEN_FILE).expanduser()
        text = path.read_text().strip()
        if text:
            loose = path.stat().st_mode & 0o077
            return {"token": text, "source": "file",
                    "warning": f"{path} is readable by others; run chmod 600 on it." if loose else None}
    except OSError:
        pass
    return {"token": None, "source": None, "warning": None}


def toolbox_token() -> str | None:
    """The app token, or None when none is set."""
    return token_info()["token"]


def _auth_headers() -> dict[str, str]:
    tok = toolbox_token()
    return {"Authorization": f"Bearer {tok}"} if tok else {}


def _plist_path() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{LAUNCH_LABEL}.plist"


def base_url() -> str:
    """``http://host:port`` of the ToolBox service (service.json, else default)."""
    try:
        info = json.loads((_toolbox_home() / "service.json").read_text())
        return f"http://{info.get('host') or DEFAULT_HOST}:{int(info['port'])}"
    except (OSError, ValueError, KeyError, TypeError):
        return f"http://{DEFAULT_HOST}:{DEFAULT_PORT}"


def status(timeout: float = 2) -> dict:
    """Is ToolBox answering? Never raises.

    Returns ``{running, url, reason, detail, can_start}`` where ``reason`` is
    None when running, ``"not_running"`` when nothing answers (connection
    refused / unreachable), or ``"error"`` when something answered badly.
    ``can_start`` is True when the LaunchAgent plist exists.
    """
    url = base_url()
    can_start = _plist_path().exists()
    host = url.split("://", 1)[-1]
    req = urllib.request.Request(url + "/status", headers={"Host": host})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        servers = data.get("servers") if isinstance(data, dict) else None
        detail = (f"ToolBox is running ({len(servers)} servers)." if isinstance(servers, dict)
                  else "ToolBox is running.")
        return {"running": True, "url": url, "reason": None, "detail": detail,
                "can_start": can_start}
    except urllib.error.HTTPError as exc:
        return {"running": False, "url": url, "reason": "error",
                "detail": f"ToolBox answered with HTTP {exc.code}.", "can_start": can_start}
    except (urllib.error.URLError, ConnectionError, TimeoutError, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        return {"running": False, "url": url, "reason": "not_running",
                "detail": f"ToolBox isn't running at {url} ({reason}).", "can_start": can_start}
    except Exception as exc:  # noqa: BLE001 — bad JSON etc.
        return {"running": False, "url": url, "reason": "error",
                "detail": f"ToolBox status unreadable: {exc}", "can_start": can_start}


# --------------------------------------------------------------------------- #
# Start (LaunchAgent)
# --------------------------------------------------------------------------- #
def _launchctl(args: list[str], timeout: float = 10) -> subprocess.CompletedProcess:
    return subprocess.run(["launchctl", *args], capture_output=True, text=True,
                          timeout=timeout, check=False)


def start(wait_s: float = 10) -> dict:
    """Kickstart the ToolBox LaunchAgent and wait until it answers.

    ``launchctl kickstart -k gui/<uid>/dev.toolbox.service``; if the job isn't
    loaded, ``launchctl bootstrap gui/<uid> <plist>`` first. Then polls
    ``status()`` until running or ``wait_s`` elapses. Never raises.
    """
    plist = _plist_path()
    if not plist.exists():
        return {"started": False, "running": False,
                "detail": f"ToolBox's LaunchAgent isn't installed ({plist} is missing)."}
    domain = f"gui/{os.getuid()}"
    target = f"{domain}/{LAUNCH_LABEL}"
    try:
        loaded = _launchctl(["print", target], timeout=5).returncode == 0
        if not loaded:
            boot = _launchctl(["bootstrap", domain, str(plist)])
            if boot.returncode != 0:
                msg = (boot.stderr or boot.stdout or "").strip()
                logger.info("toolbox bootstrap rc=%s: %s", boot.returncode, msg)
        kick = _launchctl(["kickstart", "-k", target])
        if kick.returncode != 0:
            msg = (kick.stderr or kick.stdout or "").strip()
            return {"started": False, "running": status()["running"],
                    "detail": f"launchctl kickstart failed: {msg or kick.returncode}"}
    except (OSError, subprocess.SubprocessError) as exc:
        return {"started": False, "running": False, "detail": f"Couldn't run launchctl: {exc}"}

    deadline = time.monotonic() + max(0.0, wait_s)
    while True:
        st = status(timeout=1)
        if st["running"]:
            return {"started": True, "running": True, "detail": "ToolBox is running."}
        if time.monotonic() >= deadline:
            return {"started": True, "running": False,
                    "detail": f"Asked launchd to start ToolBox, but it isn't answering yet ({st['detail']})."}
        time.sleep(0.5)


# --------------------------------------------------------------------------- #
# call_tool
# --------------------------------------------------------------------------- #
def is_app_gate_text(text: str) -> bool:
    """Does an error text look like ToolBox's app-gate refusal?"""
    low = (text or "").lower()
    return any(m in low for m in _APP_GATE_MARKERS)


def _result_text(result: Any) -> str:
    parts: list[str] = []
    for block in getattr(result, "content", None) or []:
        text = getattr(block, "text", None)
        if text is not None:
            parts.append(text)
    return "\n".join(p for p in parts if p).strip()


def _is_connect_error(exc: BaseException) -> bool:
    """True if ``exc`` (or anything in an exception group / cause chain) is a
    connection failure — i.e. nothing is listening."""
    import httpx

    seen: set[int] = set()
    stack: list[BaseException] = [exc]
    while stack:
        e = stack.pop()
        if id(e) in seen:
            continue
        seen.add(id(e))
        if isinstance(e, (httpx.ConnectError, ConnectionRefusedError)):
            return True
        stack.extend(getattr(e, "exceptions", ()) or ())
        if e.__cause__ is not None:
            stack.append(e.__cause__)
        if e.__context__ is not None:
            stack.append(e.__context__)
    return False


async def _call_async(url: str, tool: str, arguments: dict, timeout: float) -> Any:
    import httpx
    from mcp import ClientSession, types
    from mcp.client.streamable_http import streamable_http_client
    from mcp.shared._httpx_utils import create_mcp_http_client

    http = create_mcp_http_client(headers=_auth_headers() or None,
                                  timeout=httpx.Timeout(min(timeout, 30.0), read=timeout))
    async with http:
        async with streamable_http_client(url + "/mcp", http_client=http) as streams:
            read, write = streams[0], streams[1]
            async with ClientSession(
                read, write,
                client_info=types.Implementation(name=CLIENT_NAME, version=CLIENT_VERSION),
            ) as session:
                await session.initialize()
                return await session.call_tool("call", {"tool": tool, "arguments": arguments or {}})


def _run_in_fresh_loop(url: str, tool: str, arguments: dict, timeout: float) -> tuple[Any, BaseException | None, bool]:
    """Run the async call on a brand-new event loop in its own thread, so
    sync callers inside a running loop (or anyio worker threads) are safe.
    Returns (result, error, timed_out)."""
    box: dict[str, Any] = {}

    def _worker() -> None:
        try:
            box["result"] = asyncio.run(asyncio.wait_for(_call_async(url, tool, arguments, timeout), timeout))
        except BaseException as exc:  # noqa: BLE001 — reported to the caller
            box["error"] = exc

    t = threading.Thread(target=_worker, name="agenticos-toolbox-call", daemon=True)
    t.start()
    t.join(timeout + 5)
    if t.is_alive():
        return None, None, True
    err = box.get("error")
    if isinstance(err, (asyncio.TimeoutError, TimeoutError)):
        return None, err, True
    return box.get("result"), err, False


def call_tool(tool: str, arguments: dict | None = None, timeout: float = 30) -> ToolCallResult:
    """Run ``tool`` (``server.tool``) through ToolBox's ``call``. Never raises.

    One short-lived MCP session per call (open, initialize as client
    ``agenticos``, call, close). A quick ``status()`` probe first turns a
    stopped ToolBox into an instant ``not_running`` instead of a hang.
    """
    st = status(timeout=2)
    if not st["running"]:
        return ToolCallResult(ok=False, error_kind="not_running", detail=st["detail"])
    url = st["url"]
    result, err, timed_out = _run_in_fresh_loop(url, tool, dict(arguments or {}), float(timeout))
    if timed_out:
        return ToolCallResult(ok=False, error_kind="timeout",
                              detail=f"ToolBox didn't finish {tool} within {timeout:.0f}s.")
    if err is not None:
        if _is_connect_error(err):
            return ToolCallResult(ok=False, error_kind="not_running",
                                  detail=f"ToolBox isn't running at {url}.")
        logger.info("toolbox call %s failed: %r", tool, err)
        return ToolCallResult(ok=False, error_kind="tool_error",
                              detail=f"ToolBox call failed: {err!r}"[:500])

    text = _result_text(result)
    structured = getattr(result, "structuredContent", None)
    if structured is None:
        structured = getattr(result, "structured_content", None)
    is_error = bool(getattr(result, "isError", False) or getattr(result, "is_error", False))
    if is_error:
        if is_app_gate_text(text):
            return ToolCallResult(ok=False, text=text, error_kind="app_blocked",
                                  detail=APP_BLOCKED_DETAIL)
        return ToolCallResult(ok=False, text=text, structured=structured, error_kind="tool_error",
                              detail=(text or f"{tool} reported an error.")[:1000])
    return ToolCallResult(ok=True, text=text, structured=structured)
