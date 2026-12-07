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

import logging
import threading
import time
from typing import Any, Callable

from core import toolbox_client
from gui.sidecar.events import bus

log = logging.getLogger("agenticos.toolbox_approvals")

# Fields the GUI may see. ``text_hash`` and ``schema`` deliberately absent.
_PUBLIC = ("id", "app", "agent", "server", "tool", "message", "created", "deadline",
           "max_deadline", "grantable", "presented_at")

GRANT_CHOICES = (5, 10)
REREAD_MAX_WORDS = 6  # a short unclear reply is re-asked; longer chat is a normal turn

OUTCOME_TEXT = {
    "approved": "Approved.",
    "denied": "Denied.",
    "too_late": "Too late: it was declined.",
    "conflict": "Already answered somewhere else.",
    "mismatch": "That approval changed; nothing was sent. Look at the card again.",
    "forbidden": "ToolBox refused this answer (token or app mismatch).",
    "error": "Couldn't reach ToolBox to answer. Try again.",
    "unknown": "That approval is no longer open.",
}


def _public(rec: dict) -> dict:
    return {k: rec.get(k) for k in _PUBLIC}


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
                from toolbox_approvals import ApprovalListener as factory  # type: ignore[assignment]
            listener = factory(
                info["token"],
                base_url=toolbox_client.base_url(),
                on_approval=self._on_approval,
                on_resolved=self._on_resolved,
                on_status=self._on_status,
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
        with self._lock:
            self._items[rec["id"]] = rec
        bus.publish("TOOLBOX_APPROVAL", approval_id=rec["id"], server=rec.get("server"),
                    tool=rec.get("tool"))
        self._speak_approval(rec)

    def _on_resolved(self, e: dict) -> None:
        self._drop(e["id"], e.get("state") or "resolved")

    def _drop(self, approval_id: str, state: str) -> None:
        with self._lock:
            gone = self._items.pop(approval_id, None)
            self._presented_local.discard(approval_id)
        if gone is not None:
            bus.publish("TOOLBOX_APPROVAL_RESOLVED", approval_id=approval_id, state=state)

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
            speak(f"Approval needed for {rec.get('server')} {rec.get('tool')}. {spoken} "
                  "Say yes or no.")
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
        grant = grant_minutes if (decision == "approve" and rec.get("grantable")
                                  and grant_minutes in GRANT_CHOICES) else None
        res = self._listener.answer(approval_id, decision, rec["text_hash"],
                                    grant_minutes=grant, via_hint=via_hint)
        if res == "ok":
            self._drop(approval_id, "approved" if decision == "approve" else "denied")
            return self._outcome("approved" if decision == "approve" else "denied")
        if res in ("too_late", "conflict"):
            self._drop(approval_id, res)
        return self._outcome(res)

    @staticmethod
    def _outcome(key: str) -> dict:
        return {"outcome": key, "text": OUTCOME_TEXT.get(key, OUTCOME_TEXT["error"])}

    def handle_reply(self, text: str, source: str = "text") -> str | None:
        """Typed or spoken reply. Returns OSA's reply text if this message was
        about the open approval, else None (a normal chat turn).

        Never approves on ambiguity; never answers an approval the person
        hasn't been shown; never guesses between two open approvals."""
        from toolbox_approvals import parse_yes_no

        with self._lock:
            open_ = [r for r in self._items.values() if r["id"] in self._presented_local]
        if not open_:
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
