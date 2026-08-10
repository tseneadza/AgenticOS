"""Phase 17b — OSA self-model: capability manifest + tiered "Self" prompt block.

OSA should KNOW what it has access to — its tools, its rules and limits, its
brains, the host it runs on, and its memory — from a model **generated from the
real system**, never hand-authored prose (design: PHASE17_OSA_SELF_MODEL.md
§5.2). This module builds that manifest and renders it two ways:

* **cloud tier** — a ~12-line summary, all sections, injected into the system
  prompt by ``agents.osa_agent.build_agent``.
* **local tier** — a 3–4 line, hard-token-budgeted digest (a 3B pin's latency
  is already tight; the Self block must not measurably worsen it).

The read-only ``introspect`` tool (17c) reports the same manifest with more
detail on demand.

Design contracts honored here:

* **Best-effort, never fatal.** Every section builder is wrapped so an
  unreachable dependency (Ollama down, missing Memory.md, unreadable
  constitution) renders a short honest degraded line and NEVER blocks agent
  construction (§5.2 failure posture).
* **No secrets, ever.** Builders whitelist the fields they emit. They never
  read or surface env vars, API keys, DB passwords, or raw settings dumps
  (§5.3). The only file contents touched is ``config/Memory.md``, and only its
  *count* of durable facts is emitted — Tony's own memory, already injected in
  full by ``core.soul.identity_preamble``.
* **Bound-brain honesty.** The block describes the capabilities of the
  currently bound toolset/brain only; a local tier states "your cloud brain
  handles the web," never "I can't" nor "sure, searching" (§6.2).

All heavy / cross-layer imports are local to the builders so ``core`` stays
import-light and the renderers are unit-testable without the sidecar or LangChain.
"""
from __future__ import annotations

from typing import Any

# Valid introspect / render sections.
SECTIONS: tuple[str, ...] = ("tools", "rules", "brains", "system", "memory")

# Fixed host facts (not secrets — ports and service names, no credentials).
SIDECAR_PORT = 5130
MYSQL_DB = "agenticos"


def _strip_url_credentials(url: str | None) -> str | None:
    """Return ``scheme://host[:port]`` with any userinfo removed.

    A service URL is host topology (intended §5.2 disclosure) but is NOT
    credential-free by construction: a remote ``OLLAMA_HOST`` of the form
    ``http://user:pass@host:port`` embeds basic-auth secrets. We keep the
    host + port and drop the userinfo so the Self block / introspect never
    speak credentials into chat (§5.3 no-secrets). Best-effort — an
    unparseable value degrades to ``None`` rather than risking a raw echo.
    """
    if not url:
        return url
    try:
        from urllib.parse import urlsplit

        parts = urlsplit(url)
        host = parts.hostname
        if not host:
            # No parseable host (e.g. a bare port/string) — only safe to echo
            # if it plainly carries no userinfo separator.
            return url if "@" not in url else None
        port = f":{parts.port}" if parts.port else ""
        scheme = f"{parts.scheme}://" if parts.scheme else ""
        return f"{scheme}{host}{port}"
    except Exception:  # noqa: BLE001 — never risk echoing an unparsed secret
        return None


# --------------------------------------------------------------------------- #
# Section builders — each returns a small whitelisted dict, degrading to a
# ``{"degraded": "<honest line>"}`` marker on any failure. None raise.
# --------------------------------------------------------------------------- #
def _tools_section(bound: frozenset[str]) -> dict:
    """Tool count + groups, filtered to the bound subset (TOOL_SPECS-derived)."""
    try:
        from agents.osa_agent import TOOL_SPECS

        picked = [s for s in TOOL_SPECS if s.name in bound]
        groups: dict[str, list[str]] = {}
        for s in picked:
            groups.setdefault(s.group, []).append(s.name)
        return {"count": len(picked), "groups": groups}
    except Exception:  # noqa: BLE001 — best-effort per §5.2
        return {"degraded": "tool roster unavailable"}


def _rules_section(constitution: Any | None = None) -> dict:
    """File-scope roots, approval-required actions, and hard blocks.

    Sourced live from the Constitution (the enforcement authority). Descriptive
    only — this never changes policy, it reports it.
    """
    try:
        from core.constitution import Constitution

        con = constitution or Constitution.load()
        fs = (con.system_mcp or {}).get("fs", {}) or {}
        roots = fs.get("allowed_roots") or con.write_allowlist or []
        return {
            "file_roots": list(roots),
            "approval_actions": sorted(con.approval_required.keys()),
            "hard_blocks": list(con.blocked),
        }
    except Exception:  # noqa: BLE001
        return {"degraded": "rules unreadable"}


def _brains_section(constitution: Any | None = None) -> dict:
    """Current pin/mode, the local shelf, routing policy, and the web-access fact.

    The shelf comes from Ollama's ``/api/tags`` (best-effort, cached, non-fatal
    — same posture as ``warm_ollama``). Ollama down ⇒ an honest "shelf
    unavailable" note, never a failure.
    """
    out: dict[str, Any] = {
        "routing": "menial→local, web/heavy/sharp→cloud",
        "web": "local brain has no web access; the cloud brain does",
    }
    # Pin / mode (best-effort — the sidecar layer may be absent in unit tests).
    try:
        from agents.osa_agent import _model_label, _pin_is_local
        from gui.sidecar import osa_settings

        pin = osa_settings.get_model_pin()
        if pin:
            label = _model_label(pin)
            out["mode"] = f"pinned to {label}"
            out["pinned_local"] = bool(_pin_is_local(pin))
        else:
            out["mode"] = "auto (per-turn routing)"
    except Exception:  # noqa: BLE001
        out["mode"] = "auto (per-turn routing)"
    # Local shelf (Ollama /api/tags), capped for prompt economy.
    try:
        from core import llm

        infos = [i for i in llm.discover_ollama().values() if i.is_local]
        out["shelf"] = [i.label for i in infos]
    except Exception:  # noqa: BLE001
        out["shelf"] = []
        out["shelf_note"] = "local shelf unavailable"
    return out


def _system_section(constitution: Any | None = None) -> dict:
    """Host services OSA sits on: sidecar, MySQL, Ollama, and voice on/off.

    Ports and service names only — never a credential or a raw settings dump.
    """
    out: dict[str, Any] = {
        "sidecar_port": SIDECAR_PORT,
        "mysql_db": MYSQL_DB,
    }
    try:
        from core import llm

        out["ollama_url"] = _strip_url_credentials(llm.ollama_base_url())
    except Exception:  # noqa: BLE001
        out["ollama_url"] = None
    try:
        from core.constitution import Constitution

        con = constitution or Constitution.load()
        voice = con.voice or {}
        out["voice_on"] = bool(voice.get("enabled")) and bool(
            voice.get("speak_replies", True)
        )
    except Exception:  # noqa: BLE001
        out["voice_on"] = False
    return out


def _memory_section() -> dict:
    """Durable-fact COUNT from Memory.md + the persistence fact. Count only.

    The full contents are already injected by ``soul.identity_preamble``; the
    Self block emits only how many facts exist, never their text, and never any
    secret material.
    """
    try:
        from core import soul

        text = soul.load_memory()
        count = sum(1 for ln in text.splitlines() if ln.lstrip().startswith("- "))
        return {
            "fact_count": count,
            "persists": "conversations persist across restarts (MySQL checkpointer)",
        }
    except Exception:  # noqa: BLE001
        return {"degraded": "memory count unavailable"}


# --------------------------------------------------------------------------- #
# Manifest assembly.
# --------------------------------------------------------------------------- #
def build_manifest(
    bound_tool_names: frozenset[str] | set[str] | None = None,
    *,
    constitution: Any | None = None,
) -> dict:
    """Assemble the full capability manifest from the live system.

    Args:
        bound_tool_names: The tool names bound for the current brain (the local
            subset for a local pin, the full set for cloud). ``None`` means the
            full set — every tool in ``TOOL_SPECS``.
        constitution: An already-loaded Constitution (avoids a re-read). Loaded
            on demand when omitted.

    Returns:
        ``{"tools", "rules", "brains", "system", "memory"}`` — each a small
        whitelisted dict; a failed section carries a ``"degraded"`` marker
        instead. Never raises.
    """
    if bound_tool_names is None:
        try:
            from agents.osa_agent import TOOL_SPECS

            bound = frozenset(s.name for s in TOOL_SPECS)
        except Exception:  # noqa: BLE001
            bound = frozenset()
    else:
        bound = frozenset(bound_tool_names)

    def _safe(label: str, fn) -> dict:
        """Run a section builder, degrading (never raising) on any failure."""
        try:
            return fn()
        except Exception:  # noqa: BLE001 — §5.2: a section never blocks the manifest
            return {"degraded": f"{label} unavailable"}

    return {
        "tools": _safe("tools", lambda: _tools_section(bound)),
        "rules": _safe("rules", lambda: _rules_section(constitution)),
        "brains": _safe("brains", lambda: _brains_section(constitution)),
        "system": _safe("system", lambda: _system_section(constitution)),
        "memory": _safe("memory", lambda: _memory_section()),
    }


# --------------------------------------------------------------------------- #
# Renderers.
# --------------------------------------------------------------------------- #
def _fmt_groups(groups: dict[str, list[str]]) -> str:
    """Comma-joined group names in a stable order (largest groups read first)."""
    if not groups:
        return "none"
    order = sorted(groups, key=lambda g: (-len(groups[g]), g))
    return ", ".join(order)


def _approval_phrase(actions: list[str]) -> str:
    """A short spoken-friendly summary of what needs Tony's OK."""
    kinds = []
    joined = " ".join(actions)
    if "fs.delete" in actions or "file_delete" in actions:
        kinds.append("file deletes")
    if "fs.move" in actions:
        kinds.append("moves")
    if any(a.endswith("send_message") for a in actions):
        kinds.append("iMessages")
    if any("send_mail" in a or a == "email_send" or a == "mail.reply" for a in actions):
        kinds.append("email")
    if "macos.run_command" in actions or "shell_exec" in actions:
        kinds.append("shell commands")
    if "model_pull" in actions:
        kinds.append("model pulls")
    if "app_stop" in actions:
        kinds.append("stopping apps")
    return ", ".join(kinds) if kinds else "consequential actions"


def render_self_block(manifest: dict, tier: str) -> str:
    """Render the 'What you have access to' Self block for a brain tier.

    Args:
        manifest: A ``build_manifest`` result.
        tier: ``"cloud"`` (~12 lines, all sections) or ``"local"`` (3–4 lines,
            hard token budget — see the local-block budget test).

    Returns:
        The block text (no trailing newline). Degraded sections render a short
        honest line rather than being dropped.
    """
    tools = manifest.get("tools", {})
    rules = manifest.get("rules", {})
    brains = manifest.get("brains", {})
    system = manifest.get("system", {})
    memory = manifest.get("memory", {})

    if tier == "local":
        return _render_local(tools, rules, brains, memory)
    return _render_cloud(tools, rules, brains, system, memory)


def _render_local(tools: dict, rules: dict, brains: dict, memory: dict) -> str:
    """3–4 line, ≤~60-token digest for a local pin's tight latency budget."""
    count = tools.get("count", 0)
    groups = _fmt_groups(tools.get("groups", {}))
    roots = rules.get("file_roots") or []
    scope = " & ".join(_short_root(r) for r in roots) if roots else "the allowed roots"
    lines = [
        f"What you can do: {count} tools ({groups}).",
        f"Files: {scope} only.",
        "Your cloud brain handles web and heavy reasoning; you can't reach the web.",
        "Your memory and conversations persist across restarts.",
    ]
    return "\n".join(lines)


def _render_cloud(
    tools: dict, rules: dict, brains: dict, system: dict, memory: dict
) -> str:
    """~12-line all-sections summary for a cloud brain."""
    lines = ["# What you have access to (self-model, generated live)"]

    # tools
    if "degraded" in tools:
        lines.append(f"Tools: {tools['degraded']}.")
    else:
        lines.append(
            f"Tools: {tools.get('count', 0)} across {_fmt_groups(tools.get('groups', {}))}. "
            "Call the matching one; never guess."
        )

    # rules — file scope, approvals (with the arming reminder), hard blocks
    if "degraded" in rules:
        lines.append(f"Rules: {rules['degraded']}.")
    else:
        roots = rules.get("file_roots") or []
        if roots:
            lines.append(
                "Files: you can read and write only inside "
                + " and ".join(_short_root(r) for r in roots)
                + "."
            )
        lines.append(
            f"Needs Tony's OK: {_approval_phrase(rules.get('approval_actions', []))}. "
            "Always call the tool first — its DENIED is the only thing that arms "
            "his confirm; a bare ask arms nothing."
        )
        blocks = rules.get("hard_blocks") or []
        if blocks:
            lines.append(
                "Never (blocked outright): " + ", ".join(blocks) + "."
            )

    # brains
    mode = brains.get("mode", "auto (per-turn routing)")
    shelf = brains.get("shelf") or []
    shelf_txt = ", ".join(shelf[:6]) if shelf else brains.get(
        "shelf_note", "no local shelf"
    )
    lines.append(
        f"Brains: {mode}; routing {brains.get('routing', '')}. "
        f"Local shelf: {shelf_txt}. {brains.get('web', '')}."
    )

    # system
    if "degraded" in system:
        lines.append(f"System: {system['degraded']}.")
    else:
        voice = "on" if system.get("voice_on") else "off"
        lines.append(
            f"System: you run in the AgenticOS sidecar (:{system.get('sidecar_port')}), "
            f"MySQL '{system.get('mysql_db')}', Ollama at {system.get('ollama_url')}, "
            f"voice {voice}."
        )

    # memory
    if "degraded" in memory:
        lines.append(f"Memory: {memory['degraded']}.")
    else:
        lines.append(
            f"Memory: {memory.get('fact_count', 0)} durable facts in config/Memory.md; "
            f"{memory.get('persists', '')}."
        )

    lines.append("For live detail on any of this, call introspect.")
    return "\n".join(lines)


def _short_root(path: str) -> str:
    """Compress a home-anchored root to ``~/...`` for compact prompt lines."""
    home = "/Users/tonyseneadza"
    p = str(path).rstrip("/")
    if p.startswith(home):
        return "~" + p[len(home):]
    return p


# --------------------------------------------------------------------------- #
# introspect (17c) support — detailed, size-capped, plain-text section reports.
# --------------------------------------------------------------------------- #
def render_section_detail(section: str, manifest: dict, tier: str = "cloud") -> str:
    """Render one manifest section as voice-shaped plain text for ``introspect``.

    ``section`` in ``SECTIONS`` returns that section's detail; ``"all"`` returns
    the summary at ``tier`` — a local brain gets the tight local digest it can
    recite, not the verbose cloud block (found live 2026-08-10: a 3B pin
    fumbled the full block). Unknown sections return a short honest error.
    """
    if section == "all":
        return render_self_block(manifest, tier)
    if section not in SECTIONS:
        return (
            f"No self-model section '{section}'. "
            f"Ask for one of: {', '.join(SECTIONS)}, or all."
        )
    data = manifest.get(section, {})
    if "degraded" in data:
        return f"{section}: {data['degraded']}."

    if section == "tools":
        groups = data.get("groups", {})
        parts = [f"{data.get('count', 0)} tools bound right now."]
        for g in sorted(groups, key=lambda k: (-len(groups[k]), k)):
            parts.append(f"{g}: {', '.join(groups[g])}.")
        return " ".join(parts)
    if section == "rules":
        roots = ", ".join(_short_root(r) for r in data.get("file_roots", []))
        approvals = ", ".join(data.get("approval_actions", []))
        blocks = ", ".join(data.get("hard_blocks", []))
        return (
            f"File scope: {roots or 'none'}. "
            f"Needs your OK: {approvals or 'none'}. "
            f"Always blocked: {blocks or 'none'}."
        )
    if section == "brains":
        shelf = ", ".join(data.get("shelf", [])) or data.get(
            "shelf_note", "shelf unavailable"
        )
        return (
            f"Brain mode: {data.get('mode', '')}. "
            f"Routing: {data.get('routing', '')}. "
            f"Local shelf: {shelf}. {data.get('web', '')}."
        )
    if section == "system":
        voice = "on" if data.get("voice_on") else "off"
        return (
            f"Sidecar on port {data.get('sidecar_port')}, MySQL '{data.get('mysql_db')}', "
            f"Ollama at {data.get('ollama_url')}, voice {voice}."
        )
    if section == "memory":
        return (
            f"{data.get('fact_count', 0)} durable facts in config/Memory.md. "
            f"{data.get('persists', '')}."
        )
    return f"{section}: no detail."  # pragma: no cover — SECTIONS exhausted above
