"""ToolBox approvals — the sidecar's end of ToolBox's approval channel.

ToolBox no longer forwards a backend server's approval (an MCP elicitation) to
the calling app over MCP. It brokers the approval itself and pushes it to the
app's authenticated SSE stream (ToolBox ``docs/APPROVALS.md``). This module
runs one ``toolbox_approvals.ApprovalListener`` in the sidecar, keeps the open
approvals in a small in-memory store, and lets the GUI, OSA chat and OSA voice
answer them.

Why a new store and not the existing HITL queue (``runner.pending_approvals``):
that queue parks a *workflow run* on a ``threading.Event`` (run_id, step,
hour-long timeout). A ToolBox approval has no run, has a 45-90 s server-side
deadline, a ``text_hash`` to quote back, grants, and is resolved by ToolBox
(another window, the dashboard, a grant). Forcing it through ``PendingApproval``
would invent a fake run. It reuses the pieces that DO fit: the AG-UI event bus
(``TOOLBOX_APPROVAL`` / ``TOOLBOX_APPROVAL_RESOLVED``) and the same badge/HUD
slots in the GUI.

Safety rules (the point of the module):
* The GUI never sees or sends ``text_hash``; the store keeps it and answers
  with the stored one, so what is approved is exactly what ToolBox asked.
* Nothing is ever approved on ambiguity. Typed/spoken replies go through
  ``toolbox_approvals.parse_yes_no``; only a clear "yes" approves.
* A chat/voice reply only answers an approval that has been *presented*
  (card rendered, spoken or posted), and only when exactly one is open.
"""
from __future__ import annotations

import http.client
import json
import logging
import math
import threading
import time
import urllib.parse
from typing import Any, Callable

from core import toolbox_client
from gui.sidecar.events import bus

log = logging.getLogger("agenticos.toolbox_approvals")

# Fields the GUI may see. ``text_hash`` and ``schema`` deliberately absent.
_PUBLIC = ("id", "app", "agent", "server", "tool", "message", "created", "deadline",
           "max_deadline", "grantable", "presented_at", "state", "ambiguous")

GRANT_CHOICES = (5, 10)
REREAD_MAX_WORDS = 6  # a short unclear reply is re-asked; longer chat is a normal turn

WAITING_TOUCH_ID = "Waiting for Touch ID…"
CONFIRM_SPOKEN = "Touch the sensor to confirm."
CLOSED_KEEP_S = 30.0  # how long the GUI can still read why a card went away

# Why a yes that Touch ID didn't confirm did not run (ToolBox reason codes).
UNCONFIRMED_TEXT = {
    "touch_id_cancelled": "Touch ID cancelled — not run.",
    "touch_id_failed": "Touch ID failed — not run.",
    "touch_id_timeout": "Touch ID timed out — not run.",
    "touch_id_unavailable": "Touch ID unavailable — not run.",
    "touch_id_busy": "Not approved — another Touch ID request was in progress.",
    "could_not_confirm": "Couldn't confirm with Touch ID — not run.",
    "audit_log_unavailable": "ToolBox couldn't write its audit log — not run.",
}

OUTCOME_TEXT = {
    "confirming": WAITING_TOUCH_ID + " " + CONFIRM_SPOKEN,
    "busy": "Too many requests — try again in a moment.",
    "approved": "Approved.",
    "denied": "Denied.",
    "too_late": "Too late: it was declined.",
    "conflict": "Already answered somewhere else.",
    "mismatch": "That approval changed; nothing was sent. Look at the card again.",
    "forbidden": "ToolBox refused this answer (token or app mismatch).",
    "error": "Couldn't reach ToolBox to answer. Try again.",
    "unknown": "That approval is no longer open.",
}


def busy_text(retry_after: Any = None) -> str:
    """A 429 from ToolBox (approves of unverified approvals are rate-limited)."""
    try:
        n = max(1, math.ceil(float(retry_after)))
    except (TypeError, ValueError):
        return "Too many requests — try again in a moment."
    return f"Too many requests — try again in {n} second{'' if n == 1 else 's'}."


def display_target(rec: dict) -> str:
    """What asked, for cards and speech. One of N concurrent calls has no tool:
    never 'server.' or 'undefined'."""
    server = rec.get("server") or "ToolBox"
    n = rec.get("ambiguous")
    if n:
        return f"{server} (one of {n} concurrent calls)"
    tool = rec.get("tool")
    return f"{server} · {tool}" if tool else server


def retry_aware(base: type) -> type:
    """``base`` (the library's ApprovalListener) that also keeps the 429 body's
    ``retry_after`` (toolbox_approvals 0.2.0 only returns "busy"). Read it right
    after ``answer()`` as ``listener.retry_after``."""
    codes = {200: "ok", 202: "confirming", 410: "too_late", 409: "conflict", 422: "mismatch",
             403: "forbidden", 401: "forbidden", 429: "busy"}

    class RetryAware(base):  # type: ignore[misc, valid-type]
        _tl = threading.local()

        @property
        def retry_after(self):
            return getattr(self._tl, "value", None)

        def _post(self, path, body):
            self._tl.value = None
            u = urllib.parse.urlsplit(self.base_url)
            conn = http.client.HTTPConnection(u.hostname or "127.0.0.1", u.port or 80,
                                              timeout=self.request_timeout_s)
            try:
                conn.request("POST", path, body=json.dumps(body).encode("utf-8"),
                             headers={"Authorization": "Bearer " + self.token,
                                      "Content-Type": "application/json"})
                resp = conn.getresponse()
                raw, status = resp.read(4000), resp.status
                if status == 429:
                    try:
                        value = json.loads(raw.decode("utf-8", "replace")).get("retry_after")
                    except (ValueError, AttributeError):
                        value = None
                    self._tl.value = value if value is not None else resp.getheader("Retry-After")
            except (OSError, http.client.HTTPException) as e:
                log.warning("ToolBox approval request failed: %s", e)
                return "error"
            finally:
                conn.close()
            return codes.get(status, "error")

    return RetryAware


def _public(rec: dict) -> dict:
    out = {k: rec.get(k) for k in _PUBLIC}
    out["state"] = rec.get("state") or "pending"   # pending | confirming
    out["ambiguous"] = rec.get("ambiguous") or None
    out["target"] = display_target(rec)
    # No grant for one of N concurrent calls (ToolBox can't say which tool) or without a tool.
    out["grantable"] = bool(rec.get("grantable")) and not rec.get("ambiguous") and bool(rec.get("tool"))
    return out


class ToolboxApprovals:
    """Open ToolBox approvals + the listener that feeds them."""

    def __init__(self, listener_factory: Callable[..., Any] | None = None,
                 speaker: Callable[[str], None] | None = None) -> None:
        self._factory = listener_factory
        self._speaker = speaker
        self._lock = threading.Lock()
        self._items: dict[str, dict] = {}
        self._listener: Any = None
        self._connected = False
        self._error: str | None = None
        self._presented_local: set[str] = set()
        self._closed: dict[str, dict] = {}   # id -> {state, reason, text, at}: why a card went away

    # ------------------------------------------------------------------ #
    # lifecycle
    # ------------------------------------------------------------------ #
    def start(self) -> dict:
        """(Re)start the listener from the current token. Never raises."""
        self.stop()
        info = toolbox_client.token_info()
        if not info["token"]:
            self._error = None
            return self.status()
        try:
            factory = self._factory
            if factory is None:
                from toolbox_approvals import ApprovalListener
                factory = retry_aware(ApprovalListener)
            listener = factory(
                info["token"],
                base_url=toolbox_client.base_url(),
                on_approval=self._on_approval,
                on_resolved=self._on_resolved,
                on_status=self._on_status,
                on_confirming=self._on_confirming,
            )
            self._listener = listener
            listener.start()
        except Exception as exc:  # noqa: BLE001 — the sidecar must boot without approvals
            log.warning("ToolBox approval listener not started: %s", exc)
            self._listener = None
            self._error = f"listener failed to start: {exc}"
        return self.status()

    def stop(self) -> None:
        listener, self._listener = self._listener, None
        if listener is not None:
            try:
                listener.stop()
            except Exception:  # noqa: BLE001
                pass
        with self._lock:
            self._items.clear()
            self._presented_local.clear()
            self._closed.clear()
        self._connected = False

    def status(self) -> dict:
        info = toolbox_client.token_info()
        with self._lock:
            n = len(self._items)
        return {
            "configured": bool(info["token"]),
            "token_source": info["source"],      # "env" | "file" | None; never the token
            "warning": info["warning"],
            "listening": self._listener is not None,
            "connected": self._connected,
            "error": self._error,
            "pending": n,
            "hint": None if info["token"] else
                    "No ToolBox token. Run `toolbox token agenticos`, then save it to "
                    "~/.agentic-os/toolbox_token (chmod 600) or set AGENTICOS_TOOLBOX_TOKEN.",
        }

    # ------------------------------------------------------------------ #
    # listener callbacks (listener thread: keep them quick)
    # ------------------------------------------------------------------ #
    def _on_status(self, connected: bool, error: str | None) -> None:
        self._connected = bool(connected)
        self._error = error if not connected else None

    def _on_approval(self, a: dict) -> None:
        rec = dict(a)
        if rec.get("ambiguous"):
            rec["tool"] = ""          # ToolBox can't tell which call asked: never name one
            rec["grantable"] = False
        with self._lock:
            self._items[rec["id"]] = rec
        bus.publish("TOOLBOX_APPROVAL", approval_id=rec["id"], server=rec.get("server"),
                    tool=rec.get("tool"))
        self._speak_approval(rec)

    def _on_confirming(self, a: dict) -> None:
        """Someone approved (here or on the dashboard); Touch ID is up on the Mac."""
        self._mark_confirming(a["id"])

    def _mark_confirming(self, approval_id: str) -> bool:
        with self._lock:
            rec = self._items.get(approval_id)
            if rec is None or rec.get("state") == "confirming":
                return False
            rec["state"] = "confirming"
        bus.publish("TOOLBOX_APPROVAL_CONFIRMING", approval_id=approval_id)
        return True

    def _on_resolved(self, e: dict) -> None:
        self._drop(e["id"], e.get("state") or "resolved", reason=e.get("reason"))

    def _drop(self, approval_id: str, state: str, reason: str | None = None) -> None:
        with self._lock:
            gone = self._items.pop(approval_id, None)
            self._presented_local.discard(approval_id)
            was_confirming = bool(gone and gone.get("state") == "confirming")
            if gone is not None and was_confirming:
                text = self._final_text(state, reason)
                now = time.time()
                self._closed[approval_id] = {"id": approval_id, "state": state, "reason": reason,
                                             "text": text, "at": now}
                for k in [k for k, v in self._closed.items() if now - v["at"] > CLOSED_KEEP_S]:
                    self._closed.pop(k, None)
        if gone is not None:
            extra = ({"reason": reason} if reason else {}) | ({"text": text} if was_confirming else {})
            bus.publish("TOOLBOX_APPROVAL_RESOLVED", approval_id=approval_id, state=state, **extra)
            if was_confirming:
                self._say(text)

    @staticmethod
    def _final_text(state: str, reason: str | None) -> str:
        """What a yes that waited on Touch ID turned into. Truthful: only
        ``approved`` says approved."""
        if state == "approved":
            return OUTCOME_TEXT["approved"]
        if state == "unconfirmed":
            return UNCONFIRMED_TEXT.get(str(reason), "Touch ID didn't confirm it — not run.")
        if state == "denied":
            return OUTCOME_TEXT["denied"]
        return "Not approved: it ended before Touch ID confirmed it."

    def recently_closed(self) -> list[dict]:
        """Approvals that left while waiting on Touch ID (the GUI shows ``text``)."""
        now = time.time()
        with self._lock:
            return [dict(v) for v in self._closed.values() if now - v["at"] <= CLOSED_KEEP_S]

    def _say(self, text: str) -> None:
        try:
            speak = self._speaker or _default_speaker()
            if speak is not None:
                speak(text)
        except Exception:  # noqa: BLE001 — voice is a garnish
            log.debug("could not speak", exc_info=True)

    # ------------------------------------------------------------------ #
    # voice
    # ------------------------------------------------------------------ #
    def _speak_approval(self, rec: dict) -> None:
        """Speak the approval (recipient always included) when voice-out is on,
        then tell ToolBox it was presented."""
        try:
            speak = self._speaker or _default_speaker()
            if speak is None:
                return
            from toolbox_approvals import summarize_for_voice

            spoken, _full = summarize_for_voice(rec.get("message") or "")
            who = (display_target(rec) if rec.get("ambiguous") or not rec.get("tool")
                   else f"{rec.get('server')} {rec.get('tool')}")
            speak(f"Approval needed for {who}. {spoken} Say yes or no.")
            self.presented(rec["id"])
        except Exception:  # noqa: BLE001 — voice is a garnish
            log.debug("could not speak approval", exc_info=True)

    # ------------------------------------------------------------------ #
    # reads
    # ------------------------------------------------------------------ #
    def pending(self) -> list[dict]:
        with self._lock:
            return [_public(r) for r in sorted(self._items.values(), key=lambda r: r.get("created") or 0)]

    # ------------------------------------------------------------------ #
    # actions
    # ------------------------------------------------------------------ #
    def presented(self, approval_id: str) -> bool:
        """The question is in front of the person. Idempotent per approval."""
        with self._lock:
            rec = self._items.get(approval_id)
            if rec is None:
                return False
            first = approval_id not in self._presented_local
            self._presented_local.add(approval_id)
        if first and self._listener is not None:
            try:
                self._listener.presented(approval_id)
            except Exception:  # noqa: BLE001
                log.debug("presented() failed", exc_info=True)
        return True

    def answer(self, approval_id: str, decision: str, *, grant_minutes: int | None = None,
               via_hint: str = "click") -> dict:
        """Answer with the STORED text_hash. Returns ``{outcome, text}``."""
        if decision not in ("approve", "deny"):
            raise ValueError("decision must be approve or deny")
        with self._lock:
            rec = self._items.get(approval_id)
        if rec is None or self._listener is None:
            return self._outcome("unknown")
        if rec.get("state") == "confirming":
            return self._outcome("confirming")   # Touch ID is up; ToolBox would 409 another answer
        grant = grant_minutes if (decision == "approve" and rec.get("grantable") and not rec.get("ambiguous")
                                  and rec.get("tool") and grant_minutes in GRANT_CHOICES) else None
        res = self._listener.answer(approval_id, decision, rec["text_hash"],
                                    grant_minutes=grant, via_hint=via_hint)
        if res == "confirming":
            # An approve is not final: Touch ID is up. The resolved event decides.
            self._mark_confirming(approval_id)
            self._say(CONFIRM_SPOKEN)
            return self._outcome("confirming")
        if res == "ok":
            self._drop(approval_id, "approved" if decision == "approve" else "denied")
            return self._outcome("approved" if decision == "approve" else "denied")
        if res in ("too_late", "conflict"):
            self._drop(approval_id, res)
        if res == "busy":
            # 429: the approval stays pending; say how long ToolBox wants us to wait.
            return self._outcome("busy", retry_after=getattr(self._listener, "retry_after", None))
        return self._outcome(res)

    @staticmethod
    def _outcome(key: str, retry_after: Any = None) -> dict:
        if key == "busy":
            return {"outcome": "busy", "text": busy_text(retry_after), "retry_after": retry_after}
        return {"outcome": key, "text": OUTCOME_TEXT.get(key, OUTCOME_TEXT["error"])}

    def handle_reply(self, text: str, source: str = "text") -> str | None:
        """Typed or spoken reply. Returns OSA's reply text if this message was
        about the open approval, else None (a normal chat turn).

        Never approves on ambiguity; never answers an approval the person
        hasn't been shown; never guesses between two open approvals."""
        from toolbox_approvals import parse_yes_no

        with self._lock:
            shown = [r for r in self._items.values() if r["id"] in self._presented_local]
        open_ = [r for r in shown if r.get("state") != "confirming"]
        if not open_:
            if shown and parse_yes_no(text or "") != "unclear":
                return self._outcome("confirming")["text"]   # already answered; Touch ID is up
            return None
        decision = parse_yes_no(text or "")
        if decision == "unclear":
            if len((text or "").split()) > REREAD_MAX_WORDS:
                return None  # ordinary conversation; the card stays up
            return "I need a clear yes or no for the approval waiting on screen."
        if len(open_) > 1:
            return f"{len(open_)} approvals are waiting. Please answer them on their cards."
        rec = open_[0]
        res = self.answer(rec["id"], "approve" if decision == "yes" else "deny",
                          via_hint="voice" if source == "voice" else "text")
        return res["text"]


def _default_speaker() -> Callable[[str], None] | None:
    """The OSA voice service's non-blocking speak, when voice-out is enabled."""
    from osa_voice.config import voice_config

    cfg = voice_config()
    if not (cfg.get("enabled") and cfg.get("speak_replies")):
        return None
    from osa_voice import get_service

    return lambda t: get_service().speak(t)


manager = ToolboxApprovals()
