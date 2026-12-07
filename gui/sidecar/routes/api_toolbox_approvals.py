"""ToolBox approvals API (2026-12-06) — see ``gui/sidecar/toolbox_approvals.py``.

- GET  /api/toolbox/approvals                 open approvals + channel status
- POST /api/toolbox/approvals/{id}            answer {decision, grant_minutes?}
- POST /api/toolbox/approvals/{id}/presented  the card is on screen now
- POST /api/toolbox/approvals/reconnect       re-read the token, restart the listener

The GUI never sends or sees ``text_hash``; the store answers with its own.
An approve returns ``outcome: "confirming"`` (ToolBox shows Touch ID); the final
result arrives via GET ``closed`` / the TOOLBOX_APPROVAL_RESOLVED bus event.
Answers always return 200 ``{ok, outcome, text}`` (too_late / conflict are
outcomes, not errors) so the card can show the sentence as is.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from gui.sidecar.toolbox_approvals import GRANT_CHOICES, manager

router = APIRouter()


class ToolboxDecision(BaseModel):
    """Answer to one ToolBox approval."""

    decision: str                      # "approve" | "deny"
    grant_minutes: int | None = None   # 5 | 10, approve only


@router.get("/api/toolbox/approvals")
def list_toolbox_approvals() -> dict:
    """Open ToolBox approvals (no hashes) plus channel status."""
    return {"approvals": manager.pending(), "status": manager.status(),
            "closed": manager.recently_closed()}


@router.post("/api/toolbox/approvals/reconnect")
def reconnect_toolbox_approvals() -> dict:
    """Re-read the token and restart the listener (after storing a new token)."""
    return {"status": manager.start()}


@router.post("/api/toolbox/approvals/{approval_id}")
def answer_toolbox_approval(approval_id: str, body: ToolboxDecision) -> dict:
    """Approve or deny one approval. 400 on a malformed body only."""
    if body.decision not in ("approve", "deny"):
        raise HTTPException(400, "decision must be 'approve' or 'deny'")
    if body.grant_minutes is not None and (
            body.decision != "approve" or body.grant_minutes not in GRANT_CHOICES):
        raise HTTPException(400, "grant_minutes must be 5 or 10, with approve")
    res = manager.answer(approval_id, body.decision, grant_minutes=body.grant_minutes)
    # "confirming" = an approve was taken and Touch ID is up; the result comes
    # later (the card keeps showing "Waiting for Touch ID…").
    return {"ok": res["outcome"] in ("approved", "denied", "confirming"), **res}


@router.post("/api/toolbox/approvals/{approval_id}/presented")
def presented_toolbox_approval(approval_id: str) -> dict:
    """The card is rendered: tell ToolBox once (extends the deadline, capped)."""
    return {"ok": manager.presented(approval_id)}
