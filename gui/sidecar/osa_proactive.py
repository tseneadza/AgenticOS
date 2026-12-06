"""OSA proactive monitor (Phase 14e) — health transitions -> spoken messages.

The Phase 13e health poller computes ``"app:port up|down"`` transitions every
pass; this module turns them into OSA-voiced proactive messages, decides which
ones OSA should *announce* (speak/animate) versus record silently, and keeps a
small in-memory ring buffer the GUI polls via ``GET /api/osa/events``.

Policy (Tony's locked decisions, knobs in ``config/constitution.yaml`` under
``notifications:``, loaded by ``core.constitution.Constitution``):

* **Balanced level** — DOWN and UP (recovery) transitions are announced;
  anything else is recorded silently.
* **Quiet hours** (default 22:00-08:00 local), **activity-aware** — during
  quiet hours a message is downgraded to silent UNLESS Tony is active. Tony's
  a night owl: activity is probed best-effort via macOS HID idle time
  (``ioreg -c IOHIDSystem``; active if idle < ``activity_idle_minutes``); if
  that fails, fall back to "last /api/osa/chat turn within
  ``chat_activity_minutes``"; if both are unavailable, treat as ACTIVE
  (fail-open — better to announce than to swallow).
* **Rate limit** — at most one announced message per app per
  ``rate_limit_seconds`` (default 300); a flip-flapping app can't spam.
  Silenced duplicates are still recorded.

Scheduled briefing: ``compose_briefing()`` + ``post_briefing()`` produce a
short spoken-style daily status summary (``launch_config.list_all_health()`` +
the project-ledger count). It is scheduled INSIDE the sidecar as an asyncio
task (see ``app.py`` ``_start_osa_briefing``) at ``briefing_time`` (default
08:30) — deliberately an in-process timer matching the 13e health-poller
precedent, NOT a launchd plist via ``core/scheduler.py``: no install step, it
lives and dies with the sidecar, and quiet-hours policy still applies to it.

State is in-memory and process-local (same precedent as ``_PENDING_CONFIRM``
in ``routes/api_osa.py``) — no new DB tables. All clock-dependent functions
take an injectable ``now`` for tests.
"""
from __future__ import annotations

import json
import logging
import re
import subprocess
import threading
import time
from collections import deque
from pathlib import Path
from datetime import datetime, time as dtime, timedelta, timezone

logger = logging.getLogger(__name__)

# --------------------------------------------------------------------------- #
# Module state (in-memory, thread-safe — the health poller runs in a worker
# thread while routes read from the event loop).
# --------------------------------------------------------------------------- #
_MAX_MESSAGES = 50

_lock = threading.RLock()
_messages: deque[dict] = deque(maxlen=_MAX_MESSAGES)
_latest_id = 0                      # monotonic, survives ring-buffer eviction
_last_announced: dict[str, float] = {}  # app_id -> epoch seconds of last announce
_last_chat_ts: float | None = None      # epoch seconds of the last /api/osa/chat turn
_config_cache: dict | None = None


def reset_state() -> None:
    """Clear all in-memory proactive state (tests only)."""
    global _latest_id, _last_chat_ts, _config_cache
    with _lock:
        _messages.clear()
        _last_announced.clear()
        _latest_id = 0
        _last_chat_ts = None
        _config_cache = None


# --------------------------------------------------------------------------- #
# Config — the notifications block of the Constitution (defaults if absent).
# --------------------------------------------------------------------------- #
def notifications_config() -> dict:
    """Return the ``notifications:`` policy knobs (cached after first load).

    Loads via ``core.constitution.Constitution`` so the block lives with the
    rest of the governance config; falls back to the loader's defaults if the
    file is unreadable so policy checks never crash the poller.
    """
    global _config_cache
    with _lock:
        if _config_cache is not None:
            return _config_cache
    from core.constitution import DEFAULT_NOTIFICATIONS, Constitution

    try:
        cfg = Constitution.load().notifications
    except Exception:  # noqa: BLE001 — never let config I/O kill the poller
        cfg = dict(DEFAULT_NOTIFICATIONS)
    with _lock:
        _config_cache = cfg
    return cfg


# --------------------------------------------------------------------------- #
# Activity probe — is Tony at the machine?
# --------------------------------------------------------------------------- #
_HID_IDLE_RE = re.compile(r'"HIDIdleTime"\s*=\s*(\d+)')


def hid_idle_seconds() -> float | None:
    """Best-effort macOS HID idle time in seconds via ``ioreg -c IOHIDSystem``.

    Returns None when the probe is unavailable (non-macOS, sandbox, parse
    failure) so callers can fall back to the chat-recency signal.
    """
    try:
        out = subprocess.run(
            ["ioreg", "-c", "IOHIDSystem"],
            capture_output=True, text=True, timeout=5,
        ).stdout
        m = _HID_IDLE_RE.search(out or "")
        if m:
            return int(m.group(1)) / 1e9  # HIDIdleTime is in nanoseconds
    except Exception:  # noqa: BLE001 — probe is strictly best-effort
        pass
    return None


def note_chat_turn(*, now: datetime | None = None) -> None:
    """Record that a /api/osa/chat turn just happened (activity fallback)."""
    global _last_chat_ts
    with _lock:
        _last_chat_ts = (now.timestamp() if now is not None else time.time())


def is_tony_active(*, now: datetime | None = None, cfg: dict | None = None) -> bool:
    """Whether Tony appears to be at the machine (quiet-hours override).

    Order: HID idle probe (active if idle < ``activity_idle_minutes``) ->
    last-chat recency (active if within ``chat_activity_minutes``) ->
    fail-open True when neither signal is available.
    """
    cfg = cfg or notifications_config()
    idle = hid_idle_seconds()
    if idle is not None:
        return idle < float(cfg.get("activity_idle_minutes", 10)) * 60
    with _lock:
        last_chat = _last_chat_ts
    if last_chat is not None:
        ref = now.timestamp() if now is not None else time.time()
        return (ref - last_chat) < float(cfg.get("chat_activity_minutes", 30)) * 60
    return True  # fail-open: better to announce than to swallow


# --------------------------------------------------------------------------- #
# Policy engine — pure functions with an injectable clock.
# --------------------------------------------------------------------------- #
def _parse_hhmm(value: str) -> dtime:
    """Parse an 'HH:MM' knob into a time (invalid values -> midnight)."""
    try:
        h, m = str(value).split(":", 1)
        return dtime(int(h), int(m))
    except Exception:  # noqa: BLE001
        return dtime(0, 0)


def in_quiet_hours(now: datetime | None = None, cfg: dict | None = None) -> bool:
    """Whether local time ``now`` falls inside the configured quiet hours.

    Handles the overnight wrap (start > end, e.g. 22:00-08:00): quiet when
    t >= start OR t < end. The end boundary itself is outside quiet hours.
    """
    cfg = cfg or notifications_config()
    now = now or datetime.now()
    start = _parse_hhmm(cfg.get("quiet_hours_start", "22:00"))
    end = _parse_hhmm(cfg.get("quiet_hours_end", "08:00"))
    t = now.time()
    if start <= end:
        return start <= t < end
    return t >= start or t < end


def should_announce(
    app_id: str,
    kind: str,
    *,
    now: datetime | None = None,
    cfg: dict | None = None,
    active: bool | None = None,
) -> bool:
    """Decide whether a message is announced (spoken) or recorded silently.

    Balanced level: only "down", "up", "briefing" and "model" (pull
    completions, 2026-07-07) are announce candidates.
    Quiet hours downgrade to silent unless Tony is active (``active`` overrides
    the live probe — used by tests). The per-app rate limit is checked last and
    is only consumed by ``mark_announced`` when the caller actually announces.
    """
    cfg = cfg or notifications_config()
    now = now or datetime.now()
    if kind not in ("down", "up", "briefing", "model"):
        return False  # balanced level: anything else is silent
    if in_quiet_hours(now, cfg):
        if not (active if active is not None else is_tony_active(now=now, cfg=cfg)):
            return False
    limit = float(cfg.get("rate_limit_seconds", 300))
    with _lock:
        last = _last_announced.get(app_id)
    if last is not None and (now.timestamp() - last) < limit:
        return False
    return True


def mark_announced(app_id: str, *, now: datetime | None = None) -> None:
    """Consume the per-app rate limit for an announced message."""
    now = now or datetime.now()
    with _lock:
        _last_announced[app_id] = now.timestamp()


def seconds_until(hhmm: str, now: datetime | None = None) -> float:
    """Seconds from ``now`` until the next local occurrence of 'HH:MM'."""
    now = now or datetime.now()
    t = _parse_hhmm(hhmm)
    target = now.replace(hour=t.hour, minute=t.minute, second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    return (target - now).total_seconds()


# --------------------------------------------------------------------------- #
# Transitions -> messages
# --------------------------------------------------------------------------- #
_TRANSITION_RE = re.compile(r"^(?P<app>.+):(?P<port>\d+)\s+(?P<dir>up|down)$")


def parse_transition(entry: str) -> tuple[str, int, str] | None:
    """Parse a 13e ``"app:port up|down"`` entry -> (app_id, port, kind).

    Returns None for anything that doesn't match, so a malformed entry is
    skipped rather than crashing the poller loop.
    """
    m = _TRANSITION_RE.match((entry or "").strip())
    if not m:
        return None
    return m.group("app"), int(m.group("port")), m.group("dir")


def phrase_transition(app_id: str, port: int, kind: str) -> str:
    """Phrase a transition in OSA's spoken voice (short, no markdown)."""
    if kind == "down":
        return f"Tony — {app_id} just went down (port {port})."
    return f"{app_id} is back up."


def _append(app_id: str, kind: str, text: str, announced: bool,
            *, now: datetime | None = None) -> dict:
    """Append one message to the ring buffer and return it."""
    global _latest_id
    if now is not None:
        ts = (now if now.tzinfo else now.astimezone()).astimezone(timezone.utc)
    else:
        ts = datetime.now(timezone.utc)
    with _lock:
        _latest_id += 1
        msg = {
            "id": _latest_id,
            "ts": ts.isoformat(),
            "app_id": app_id,
            "kind": kind,
            "text": text,
            "announced": announced,
        }
        _messages.append(msg)
    # Voice-OUT (2026-07-08): an ANNOUNCED proactive message is spoken aloud
    # (best-effort, non-blocking) when voice + speak_replies are on. Silent
    # messages stay text-only. Gated + guarded inside speak_alert so a
    # voiceless machine (no Piper / disabled) is a no-op, never a raise.
    if announced:
        _speak_alert(text)
    return msg


def _speak_alert(text: str) -> None:
    """Speak an announced proactive message aloud if voice-OUT is on.

    Fully best-effort: any import/config/audio trouble is swallowed — the
    proactive buffer must never depend on the voice subsystem.
    """
    try:
        from osa_voice.config import voice_config

        cfg = voice_config()
        if not (cfg.get("enabled") and cfg.get("speak_replies")):
            return
        from osa_voice import get_service

        get_service().speak(text)  # non-blocking
    except Exception:  # noqa: BLE001 — voice is a garnish, never a dependency
        pass


def record_transitions(transitions: list[str], *, now: datetime | None = None) -> list[dict]:
    """Turn health-poller transitions into buffered OSA messages (poller hook).

    Called from the 13e health-poller loop in ``app.py``. Each parseable entry
    becomes a ring-buffer message; the policy engine decides ``announced``.
    Malformed entries are skipped. Never raises.
    """
    results: list[dict] = []
    for entry in transitions or []:
        try:
            parsed = parse_transition(entry)
            if parsed is None:
                continue
            app_id, port, kind = parsed
            text = phrase_transition(app_id, port, kind)
            announced = should_announce(app_id, kind, now=now)
            if announced:
                mark_announced(app_id, now=now)
            results.append(_append(app_id, kind, text, announced, now=now))
        except Exception:  # noqa: BLE001 — one bad entry never kills the loop
            logger.debug("proactive: skipped transition %r", entry, exc_info=True)
    return results


def post_model_event(
    model: str, *, ok: bool, error: str | None = None,
    now: datetime | None = None,
) -> dict:
    """Record a model-pull completion (kind="model", 2026-07-07).

    Called from ``agents.osa_agent._pull_worker`` when a background
    ``ollama pull`` finishes — success or failure — so the orb/rail/HUD
    surface it. Same events schema as every ring-buffer message; the
    quiet-hours/activity/rate-limit policy decides ``announced`` (keyed per
    model so two different pulls don't rate-limit each other).
    """
    if ok:
        text = f"{model} is on the shelf. Say the word."
    else:
        text = f"Couldn't pull {model}, Sir — {error or 'the download failed'}."
    app_id = f"model:{model}"
    announced = should_announce(app_id, "model", now=now)
    if announced:
        mark_announced(app_id, now=now)
    return _append(app_id, "model", text, announced, now=now)


# --------------------------------------------------------------------------- #
# Ring-buffer reads (back GET /api/osa/events)
# --------------------------------------------------------------------------- #
def latest_id() -> int:
    """The id of the newest message ever recorded (0 when none)."""
    with _lock:
        return _latest_id


def get_messages(after: int | None = None) -> dict:
    """Messages newer than the ``after`` cursor (all buffered when omitted)."""
    with _lock:
        msgs = [m for m in _messages if after is None or m["id"] > after]
        return {"messages": msgs, "latest_id": _latest_id}


# --------------------------------------------------------------------------- #
# Scheduled briefing
# --------------------------------------------------------------------------- #
def _project_count() -> int | None:
    """Project-ledger row count (same source as list_projects); None if down."""
    try:
        from gui.sidecar.db import SessionLocal
        from gui.sidecar.models import Project
        session = SessionLocal()
    except Exception:  # noqa: BLE001 — degrade like the list_projects tool
        return None
    try:
        return session.query(Project).count()
    except Exception:  # noqa: BLE001
        return None
    finally:
        session.close()


def compose_briefing() -> str:
    """Short spoken-style status summary (1-3 sentences, no markdown).

    Built from ``launch_config.list_all_health()`` + the project-ledger count.
    Both sources degrade gracefully — a briefing is always composable.
    """
    try:
        from gui.sidecar import launch_config
        health = launch_config.list_all_health()
    except Exception:  # noqa: BLE001
        health = {"apps": {}, "total": 0}
    apps = health.get("apps", {}) or {}
    total = health.get("total", len(apps))
    unhealthy = sorted(a for a, v in apps.items() if not v.get("healthy"))

    if total == 0:
        first = "Morning, Tony. Nothing's under health watch right now."
    elif not unhealthy:
        noun = "app is" if total == 1 else f"{total} tracked apps are"
        first = f"Morning, Tony. {'The one tracked ' + noun if total == 1 else 'All ' + noun} healthy."
    else:
        names = ", ".join(unhealthy)
        verb = "is" if len(unhealthy) == 1 else "are"
        first = f"Morning, Tony. {names} {verb} down; the other {total - len(unhealthy)} of {total} look fine."

    count = _project_count()
    if count is None:
        return first
    plural = "project" if count == 1 else "projects"
    return f"{first} The ledger holds {count} {plural}."



# --------------------------------------------------------------------------- #
# Attention brief — docs/OSA_ATTENTION_MODEL.md Phase B v1 (2026-08-04).
# "Brief me" (and the scheduled daily briefing) now compose a profile-ranked
# attention brief (dev-state + system + attention profile) via the unified LLM
# layer. The deterministic compose_briefing() remains the fallback on ANY
# failure, preserving the always-composable guarantee.
# --------------------------------------------------------------------------- #
_REPO_ROOT = Path(__file__).resolve().parents[2]
_PROFILE_PATH = _REPO_ROOT / "data" / "attention_profile.md"
_CONTINUATION_PATH = _REPO_ROOT / "docs" / "CONTINUATION.md"

_DEFAULT_PROFILE = """# Tony's Attention Profile (v1, seeded 2026-08-04)

## Hard rules
- ALWAYS FLAG: security incidents, exposed keys/secrets, billing or
  API-credit issues, hard deadlines.

## Standing concerns
- AgenticOS/OSA development is the top standing priority; the CONTINUATION.md
  top session's NEXT and Human items usually outrank everything else.
- Job alerts, retail promos, and newsletters are noise unless explicitly
  starred.

## Vices (protected)
- (learning - show premieres, hobbies, and genuinely good deals belong here,
  surfaced without moralizing.)

## Behavior overrides
- (none yet - feedback about the rules themselves lands here and beats
  defaults.)
"""

_ATTENTION_SYSTEM = (
    "You are OSA, Tony's personal assistant, composing his on-demand spoken "
    "brief. From the JSON context, tell him what most needs his attention, "
    "ranked by his attention profile. Output 4-6 plain sentences, no markdown, "
    "no lists - this is spoken aloud. Cover: the top 1-2 priorities and why, "
    "one human-item reminder if any stand out, system health only if something "
    "is down, and (if the profile's vices or the context offer one) a single "
    "light 'for your vices' line. Anything questionable gets flagged 'not safe "
    "for work' but never omitted. At most one wry nudge, never preachy. The "
    "profile's Behavior overrides section beats every default above. Keep it "
    "under 120 words."
)


def _attention_profile() -> str:
    """Read the attention profile, seeding the default on first use."""
    try:
        if not _PROFILE_PATH.exists():
            _PROFILE_PATH.parent.mkdir(parents=True, exist_ok=True)
            _PROFILE_PATH.write_text(_DEFAULT_PROFILE)
        return _PROFILE_PATH.read_text()
    except Exception:  # noqa: BLE001 - profile is an enhancer, never a blocker
        return _DEFAULT_PROFILE


def _dev_state(max_chars: int = 2400) -> dict:
    """Top CONTINUATION.md session: title + NEXT/Human sections (no LLM)."""
    try:
        text = _CONTINUATION_PATH.read_text()
    except Exception:  # noqa: BLE001
        return {}
    top = text.split("\n---\n", 1)[0][:max_chars]
    lines = top.splitlines()
    title = lines[0].lstrip("# ").strip() if lines else ""
    sections: dict[str, str] = {}
    current = None
    for ln in lines[1:]:
        if ln.startswith("## "):
            current = ln[3:].strip()
            sections[current] = ""
        elif current is not None and len(sections[current]) < 700:
            sections[current] += ln + "\n"
    wanted = {k: v.strip() for k, v in sections.items()
              if any(w in k.lower() for w in ("next", "human"))}
    return {"latest_session": title, **wanted}


# --------------------------------------------------------------------------- #
# Repos line (2026-12-06) — one optional sentence from repo-status via
# ToolBox, appended to the brief only when there's unpushed / never-pushed /
# would-conflict work. Fetched in parallel with the LLM compose, short
# timeout, cached data only (refresh=False); ANY ToolBox failure just drops
# the line (logged at info) — it can never block or break the briefing.
# --------------------------------------------------------------------------- #
REPOS_LINE_TIMEOUT_S = 20


def repos_line(timeout: float = REPOS_LINE_TIMEOUT_S) -> str | None:
    """'Repos: 2 branches with unpushed work and 3 that would conflict ...' or None."""
    try:
        from core import toolbox_client

        res = toolbox_client.call_tool(
            "repo-status.git_repos_summary", {"refresh": False}, timeout=timeout
        )
    except Exception:  # noqa: BLE001 - the line is an enhancer, never a blocker
        logger.info("briefing repos line skipped", exc_info=True)
        return None
    if not res.ok or not isinstance(res.structured, dict):
        logger.info("briefing repos line skipped: %s %s", res.error_kind, res.detail)
        return None
    counts = res.structured.get("counts") or {}

    def _n(key: str) -> int:
        try:
            return int(counts.get(key) or 0)
        except (TypeError, ValueError):
            return 0

    unpushed, never, conflicts = _n("unpushed"), _n("never_pushed"), _n("conflicts")
    parts: list[str] = []
    if unpushed:
        parts.append(f"{unpushed} branch{'es' if unpushed != 1 else ''} with unpushed work")
    if never:
        parts.append(f"{never} {'never' if parts else 'branch' + ('es' if never != 1 else '') + ' never'} pushed")
    if conflicts:
        parts.append(f"{conflicts} that would conflict when merged" if parts
                     else f"{conflicts} branch{'es' if conflicts != 1 else ''} that would conflict when merged")
    if not parts:
        return None
    joined = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]
    return f"Repos: {joined}."


def compose_attention_briefing() -> str:
    """Attention brief plus, when something is urgent, one Repos line.

    The repos fetch runs on a worker thread alongside the compose; if it
    hasn't answered by the time the brief is ready (cap
    ``REPOS_LINE_TIMEOUT_S`` + a little), the brief goes out without it.
    """
    from concurrent.futures import ThreadPoolExecutor

    started = time.monotonic()
    pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="briefing-repos")
    future = pool.submit(repos_line)
    pool.shutdown(wait=False)
    text = _compose_attention_core()
    try:
        remaining = max(0.5, REPOS_LINE_TIMEOUT_S + 3 - (time.monotonic() - started))
        line = future.result(timeout=remaining)
    except Exception:  # noqa: BLE001 - timeout or failure: no line
        logger.info("briefing repos line not ready; skipped")
        line = None
    return f"{text} {line}" if line else text


def _compose_attention_core() -> str:
    """Profile-ranked attention brief; falls back to compose_briefing().

    LLM-composed (active model via core.llm) from the attention profile +
    dev-state + the deterministic system line. ANY failure - model
    unavailable, cost budget, timeout - degrades to compose_briefing(), so a
    briefing can never fail to compose.
    """
    try:
        from core import llm

        # Prefer the ACTIVE brain (may be a local pin — works offline/credit-
        # free, per 07-23 local-first routing); fall back to default alias.
        model_id = llm.resolve(llm.active_model() or "default")
        if not llm.is_available(model_id):
            model_id = llm.resolve("default")
        if not llm.is_available(model_id):
            return compose_briefing()

        # Cost gate only for models that cost money — a $0 local brief must
        # not die because the cost ledger (MySQL) is unreachable. Cloud stays
        # gated; a failed gate falls back below, spending nothing.
        info = llm.get_model_info(model_id)
        if not (info and info.provider == "ollama"):
            from core import memory
            from core.constitution import Constitution

            Constitution.load().check_cost_budget(memory.cost_today())

        context = {
            "attention_profile": _attention_profile(),
            "dev_state": _dev_state(),
            "system": compose_briefing(),
        }
        result = llm.complete(
            [{"role": "user",
              "content": "Context:\n" + json.dumps(context, indent=2)}],
            system=_ATTENTION_SYSTEM,
            model=model_id,
            max_tokens=400,
        )
        text = (result.text or "").strip()
        return text or compose_briefing()
    except Exception:  # noqa: BLE001 - the brief must always compose
        logger.debug("attention briefing fell back", exc_info=True)
        return compose_briefing()


def post_briefing(*, force_announce: bool = False, now: datetime | None = None) -> dict:
    """Compose + record the daily briefing (kind="briefing").

    Announced by default; the quiet-hours/activity check still applies, so an
    early briefing while Tony's asleep lands silently in the buffer instead.

    ``force_announce=True`` bypasses that check — used by the on-demand
    ``POST /api/osa/briefing`` route: an explicit ask is its own proof of
    activity, so quiet hours never silence it. Forced announcements still
    stamp the rate-limit window (an on-demand brief defers the next
    scheduled one's announce window like any other).
    """
    text = compose_attention_briefing()
    announced = force_announce or should_announce("osa-briefing", "briefing", now=now)
    if announced:
        mark_announced("osa-briefing", now=now)
    return _append("osa", "briefing", text, announced, now=now)
