/**
 * ReposView — "Repos" nav view (repo-status via ToolBox)
 *
 * Renders the repo-status report (git repos + branches under the configured
 * roots: unpushed / never-pushed / conflicting / dirty / stale / deletable)
 * fetched through the sidecar, which proxies the repo-status MCP tool in
 * ToolBox:
 *   GET  /api/repos/status        → {ok, toolbox, report} | {ok:false, toolbox, error}
 *   POST /api/repos/refresh       → same shape (slow rescan, 10–90 s)
 *   POST /api/repos/open-report   → {ok, detail}   (opens the full HTML report)
 *   POST /api/repos/toolbox/start → {started, running, detail}
 *
 * When ToolBox is down / blocks the app / errors, a banner replaces the list
 * (with "Start ToolBox" when the sidecar says it can). The last good report
 * stays on screen while a rescan runs.
 *
 * Conventions: theme tokens only (docs/gui-frontend-conventions.md rule 1);
 * hover/transitions via a scoped injected stylesheet (rule 3, `rv-*` classes).
 * Every string from the report is rendered as React text (escaped) — never
 * dangerouslySetInnerHTML.
 */
import { useCallback, useEffect, useMemo, useState } from "react";
import { get, post } from "../api";

export const MANUAL_START_CMD = "launchctl kickstart -k gui/$(id -u)/dev.toolbox.service";

// ── component-scoped stylesheet (rule 3) ────────────────────────────────────
const STYLE_ID = "rv-styles";
const tint = (hue) => `color-mix(in srgb, ${hue} 14%, var(--bg-inset))`;
const STYLE_CSS = `
.rv-root { padding: var(--density-pad); overflow-y: auto; height: 100%; box-sizing: border-box; font-family: var(--sans); color: var(--text); }
.rv-head { display: flex; align-items: flex-start; gap: 12px; margin-bottom: 14px; }
.rv-title { font-size: 18px; font-weight: 600; color: var(--text); margin: 0; }
.rv-sub { font-size: 12px; color: var(--text-dim); margin-top: 3px; font-family: var(--mono); }
.rv-btn {
  all: unset; cursor: pointer; box-sizing: border-box;
  padding: 6px 12px; border-radius: var(--radius-sm);
  font-family: var(--mono); font-size: 11px; white-space: nowrap;
  border: 1px solid var(--border-soft); color: var(--text); background: var(--bg-inset);
  transition: border-color 0.12s ease, color 0.12s ease, opacity 0.12s ease;
}
.rv-btn:hover:not(:disabled) { border-color: var(--accent); color: var(--accent); }
.rv-btn:disabled { cursor: default; opacity: 0.6; }
.rv-btn-primary { background: var(--accent); border-color: var(--accent); color: #1b1b19; font-weight: 700; }
.rv-btn-primary:hover:not(:disabled) { color: #1b1b19; box-shadow: var(--glow); }
.rv-tiles { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: var(--gap); margin-bottom: 12px; }
.rv-tile {
  all: unset; cursor: pointer; box-sizing: border-box;
  background: var(--bg-panel); border: 1px solid var(--border-soft); border-radius: var(--radius);
  padding: 10px 12px; display: flex; flex-direction: column; gap: 2px;
  transition: border-color 0.12s ease, box-shadow 0.12s ease;
}
.rv-tile:hover { border-color: var(--accent); }
.rv-tile.rv-active { border-color: var(--accent); box-shadow: var(--glow); }
.rv-tile-num { font-size: 22px; font-weight: 700; font-family: var(--mono); color: var(--text); }
.rv-tile-num.rv-danger { color: var(--red); }
.rv-tile-num.rv-warn { color: var(--yellow); }
.rv-tile-label { font-size: 11px; color: var(--text-dim); }
.rv-filters { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-bottom: 14px; font-size: 12px; }
.rv-chip {
  all: unset; cursor: pointer; box-sizing: border-box;
  padding: 3px 10px; border-radius: 999px; font-size: 11px; font-family: var(--mono);
  border: 1px solid var(--border-soft); color: var(--text-dim); background: var(--bg-inset);
}
.rv-chip.rv-on { color: var(--accent); border-color: var(--accent); background: ${tint("var(--accent)")}; }
.rv-input {
  box-sizing: border-box; padding: 4px 8px; min-width: 200px;
  border-radius: var(--radius-sm); border: 1px solid var(--border-soft);
  background: var(--bg-inset); color: var(--text); font-family: var(--mono); font-size: 11px;
}
.rv-input:focus { outline: none; border-color: var(--accent); }
.rv-check { display: inline-flex; align-items: center; gap: 4px; color: var(--text-dim); font-size: 11px; cursor: pointer; }
.rv-check input { accent-color: var(--accent); }
.rv-section { font-size: 11px; text-transform: uppercase; letter-spacing: 0.6px; color: var(--text-dim); margin: 16px 0 8px; }
.rv-card {
  background: var(--bg-panel); border: 1px solid var(--border-soft); border-left-width: 4px;
  border-radius: var(--radius); margin-bottom: 8px; overflow: hidden;
}
.rv-card.rv-lv-danger { border-left-color: var(--red); }
.rv-card.rv-lv-warning { border-left-color: var(--yellow); }
.rv-card.rv-lv-ok { border-left-color: var(--green); }
.rv-card-head {
  display: flex; flex-wrap: wrap; align-items: center; gap: 8px; padding: 9px 12px; cursor: pointer;
}
.rv-card-head:hover .rv-repo-name { color: var(--accent); }
.rv-caret { font-family: var(--mono); font-size: 11px; color: var(--text-dim); width: 10px; }
.rv-repo-name { font-weight: 600; font-size: 13px; color: var(--text); }
.rv-path { font-family: var(--mono); font-size: 11px; color: var(--text-dim); }
.rv-link { font-size: 11px; color: var(--text-dim); text-decoration: none; }
.rv-link:hover { color: var(--accent); }
.rv-meta { font-size: 11px; color: var(--text-dim); font-family: var(--mono); }
.rv-badge {
  display: inline-block; padding: 1px 7px; border-radius: 999px; font-size: 10px; font-family: var(--mono);
  border: 1px solid var(--border-soft); color: var(--text-dim); background: var(--bg-inset); white-space: nowrap;
}
.rv-b-red { color: var(--red); border-color: var(--red); background: ${tint("var(--red)")}; }
.rv-b-yellow { color: var(--yellow); border-color: var(--yellow); background: ${tint("var(--yellow)")}; }
.rv-b-green { color: var(--green); border-color: var(--green); background: ${tint("var(--green)")}; }
.rv-b-accent { color: var(--accent); border-color: var(--accent); background: ${tint("var(--accent)")}; }
.rv-b-muted { color: var(--text-dim); border-color: var(--border-soft); background: var(--bg-inset); }
.rv-body { border-top: 1px solid var(--border-soft); padding: 4px 12px 10px; }
.rv-table { width: 100%; border-collapse: collapse; font-size: 12px; }
.rv-table th {
  text-align: left; font-weight: 500; font-size: 11px; color: var(--text-dim);
  padding: 6px 10px 6px 0; border-bottom: 1px solid var(--border-soft);
}
.rv-table td { padding: 7px 10px 7px 0; vertical-align: top; border-bottom: 1px solid var(--border-soft); }
.rv-table tr:last-child td { border-bottom: none; }
.rv-bname { font-family: var(--mono); font-size: 12px; color: var(--text); word-break: break-all; }
.rv-merged .rv-bname { color: var(--text-dim); }
.rv-tree { font-family: var(--mono); color: var(--text-dim); }
.rv-cur { color: var(--accent); }
.rv-small { font-size: 11px; color: var(--text-dim); }
.rv-mono { font-family: var(--mono); }
.rv-conflict { font-family: var(--mono); font-size: 11px; color: var(--red); word-break: break-all; }
.rv-flags { display: flex; flex-wrap: wrap; gap: 4px; margin-top: 3px; }
.rv-banner {
  border: 1px solid var(--border-soft); border-left: 4px solid var(--yellow); border-radius: var(--radius);
  background: var(--bg-panel); padding: 14px 16px; display: flex; flex-direction: column; gap: 10px; font-size: 13px;
}
.rv-banner.rv-banner-red { border-left-color: var(--red); }
.rv-code {
  font-family: var(--mono); font-size: 11px; padding: 6px 8px; border-radius: var(--radius-sm);
  background: var(--bg-inset); border: 1px solid var(--border-soft); color: var(--text); user-select: all;
}
.rv-notice { margin-bottom: 10px; padding: 8px 12px; border-radius: var(--radius); font-size: 12px;
  border: 1px solid var(--red); color: var(--red); background: var(--bg-inset); }
@media (max-width: 900px) { .rv-tiles { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
`;

function useScopedStyles() {
  useEffect(() => {
    if (document.getElementById(STYLE_ID)) return;
    const el = document.createElement("style");
    el.id = STYLE_ID;
    el.textContent = STYLE_CSS;
    document.head.appendChild(el);
  }, []);
}

// ── pure helpers (exported for tests) ───────────────────────────────────────
export function relTime(unixS, nowMs = Date.now()) {
  if (unixS == null || !isFinite(unixS)) return "—";
  const s = Math.max(0, Math.round(nowMs / 1000 - unixS));
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  return `${Math.floor(s / 86400)}d ago`;
}

export function shortAge(unixS, nowMs = Date.now()) {
  if (unixS == null || !isFinite(unixS)) return "—";
  const s = Math.max(0, Math.round(nowMs / 1000 - unixS));
  if (s < 3600) return `${Math.max(1, Math.floor(s / 60))}m`;
  if (s < 86400) return `${Math.floor(s / 3600)}h`;
  return `${Math.floor(s / 86400)}d`;
}

export const tildePath = (p) => (p || "").replace(/^\/(?:Users|home)\/[^/]+(?=\/|$)/, "~");
export const baseName = (p) => (p || "").replace(/\/+$/, "").split("/").pop() || p || "";

export function githubUrl(remote) {
  if (!remote) return null;
  const m = remote.match(/^(?:https?:\/\/(?:[^@/]+@)?github\.com\/|git@github\.com:|ssh:\/\/git@github\.com\/)([^/\s]+)\/([^/\s]+?)(?:\.git)?\/?$/);
  return m ? `https://github.com/${m[1]}/${m[2]}` : null;
}

const RED_REPO_FLAG = /modified|untracked|staged|uncommitted|no (github )?remote|in progress|rebas|merging|cherry|bisect/i;
export const repoFlagTone = (f) => (RED_REPO_FLAG.test(f) ? "red" : "yellow");

// Branch flags already expressed by the GitHub column are not repeated.
const PUSH_DUP_FLAG = /^\d+ unpushed|^never pushed|behind remote|^diverged from remote|^remote only/i;
export function branchFlagTone(f) {
  if (/^conflicts/i.test(f)) return "red";
  if (/^merged/i.test(f)) return "muted";
  if (/no commits yet/i.test(f)) return "accent";
  return "yellow";
}

export function pushBadge(b) {
  const flags = b.flags || [];
  const ahead = b.ahead_remote || 0;
  const behind = b.behind_remote || 0;
  switch (b.push_state) {
    case "synced": return { text: "in sync", tone: "green" };
    case "unpushed": return { text: `${ahead} unpushed`, tone: "red" };
    case "behind": return { text: `${behind} behind`, tone: "yellow" };
    case "diverged": return { text: `diverged +${ahead}/−${behind}`, tone: "red" };
    case "never_pushed":
      return { text: "never pushed", tone: flags.some((f) => /no commits yet/i.test(f)) ? "muted" : "red" };
    case "upstream_gone": return { text: "remote deleted", tone: "yellow" };
    case "untracked_pushed":
      return ahead > 0
        ? { text: `${ahead} unpushed (no tracking)`, tone: "red" }
        : { text: "on GitHub, not tracking", tone: "yellow" };
    case "remote_only": return { text: "remote only", tone: "accent" };
    case "local_repo": return { text: "no remote", tone: "red" };
    default: return b.push_state ? { text: String(b.push_state), tone: "muted" } : null;
  }
}

export function vsParent(b) {
  if (b.is_default) return "—";
  if (!b.parent) return b.level === "merged" ? "—" : "?";
  if (b.ahead_parent == null || b.behind_parent == null) return "?";
  return `+${b.ahead_parent} / −${b.behind_parent}`;
}

const isMerged = (b) => b.level === "merged" || (!!b.merged_into_default && !b.is_default);
const isRemoteOnly = (b) => b.push_state === "remote_only" || b.kind === "remote";
const isDirty = (r) => (r.modified || 0) + (r.staged || 0) + (r.untracked || 0) > 0;
const isIdle = (b) => (b.flags || []).some((f) => /^idle/i.test(f));

// Tile predicates: a repo matches if repo() is true or any branch matches.
export const TILE_FILTERS = {
  unpushed: { branch: (b) => ["unpushed", "diverged"].includes(b.push_state) || (b.push_state === "untracked_pushed" && (b.ahead_remote || 0) > 0) },
  never_pushed: { branch: (b) => b.push_state === "never_pushed" },
  conflicts: { branch: (b) => (b.conflicts_with || []).length > 0 },
  dirty: { repo: isDirty },
  // branch-level only, so the list matches the tile's branch count
  stale: { branch: (b) => !isRemoteOnly(b) && isIdle(b) },
  merged: { branch: isMerged },
};

/** Client-side fallback when the report carries no counts block. */
export function computeCounts(report) {
  const repos = report?.repos || [];
  const own = repos.filter((r) => r.category !== "third_party");
  const branches = own.flatMap((r) => r.branches || []);
  const n = (pred) => branches.filter(pred).length;
  return {
    repos: own.length,
    third_party: repos.length - own.length,
    branches: branches.length,
    never_pushed: n(TILE_FILTERS.never_pushed.branch),
    unpushed: n(TILE_FILTERS.unpushed.branch),
    dirty: own.filter(isDirty).length,
    conflicts: n(TILE_FILTERS.conflicts.branch),
    stale: n(TILE_FILTERS.stale.branch),
    merged: n(isMerged),
    no_remote: own.filter((r) => !r.remote_url).length,
  };
}

/** Order branches as a parent→child tree; returns [{branch, depth}]. */
export function branchTree(branches) {
  const names = new Set(branches.map((b) => b.name));
  const kids = new Map();
  const roots = [];
  for (const b of branches) {
    if (b.parent && b.parent !== b.name && names.has(b.parent)) {
      if (!kids.has(b.parent)) kids.set(b.parent, []);
      kids.get(b.parent).push(b);
    } else roots.push(b);
  }
  const rank = (b) => (b.is_default ? 0 : b.is_current ? 1 : 2);
  roots.sort((a, b) => rank(a) - rank(b));
  const out = [];
  const seen = new Set();
  const walk = (b, depth) => {
    if (seen.has(b.name)) return;
    seen.add(b.name);
    out.push({ branch: b, depth });
    for (const c of kids.get(b.name) || []) walk(c, depth + 1);
  };
  roots.forEach((b) => walk(b, 0));
  // cycle members (a→b→a) never reach a root: append them flat
  branches.forEach((b) => { if (!seen.has(b.name)) walk(b, 0); });
  return out;
}

const LEVEL_CHIPS = [
  { level: "danger", label: "Needs action" },
  { level: "warning", label: "Stale or behind" },
  { level: "ok", label: "In sync" },
];

const SECTIONS = [
  { category: "mine", label: "Your GitHub repos" },
  { category: "local_only", label: "Local-only repos (no remote)" },
  { category: "third_party", label: "Third-party clones" },
];

// ── small pieces ────────────────────────────────────────────────────────────
function Badge({ tone = "muted", children, testid, title }) {
  return <span className={`rv-badge rv-b-${tone}`} data-testid={testid} title={title}>{children}</span>;
}

function Tile({ id, label, value, tone, active, onClick }) {
  const cls = value > 0 ? (tone === "danger" ? " rv-danger" : tone === "warn" ? " rv-warn" : "") : "";
  return (
    <button className={`rv-tile${active ? " rv-active" : ""}`} onClick={onClick}
      data-testid={`rv-tile-${id}`} aria-pressed={active}>
      <span className={`rv-tile-num${cls}`}>{value ?? "—"}</span>
      <span className="rv-tile-label">{label}</span>
    </button>
  );
}

function BranchRow({ branch: b, depth, nowMs }) {
  const merged = b.level === "merged";
  const mute = (tone) => (merged ? "muted" : tone);
  const push = pushBadge(b);
  const flags = (b.flags || []).filter((f) => !PUSH_DUP_FLAG.test(f));
  const ageYellow = (b.flags || []).some((f) => /^idle/i.test(f)) && !merged;
  const showSource = b.parent && ["recorded", "inferred"].includes(b.parent_source);
  return (
    <tr className={merged ? "rv-merged" : ""} data-testid="rv-branch-row" data-branch={b.name}>
      <td style={{ paddingLeft: depth > 0 ? (depth - 1) * 16 : 0 }}>
        <div>
          {depth > 0 && <span className="rv-tree">{"└ "}</span>}
          <span className="rv-bname">{b.name}</span>
          {b.is_current && <span className="rv-cur" title="current branch"> ●</span>}
          {b.is_default && <> <Badge tone="muted">default</Badge></>}
        </div>
        <div style={{ paddingLeft: depth > 0 ? 16 : 0 }}>
          {b.parent && (
            <div className="rv-small">
              from <span className="rv-mono">{b.parent}</span>
              {showSource ? ` · ${b.parent_source}` : ""}
            </div>
          )}
          {b.worktree && <div className="rv-small rv-mono">worktree {tildePath(b.worktree)}</div>}
          {flags.length > 0 && (
            <div className="rv-flags">
              {flags.map((f, i) => <Badge key={i} tone={mute(branchFlagTone(f))}>{f}</Badge>)}
            </div>
          )}
          {(b.conflicts_with || []).map((c, i) => (
            <div key={i} className="rv-conflict">vs {c.against}: {(c.files || []).join(", ")}</div>
          ))}
        </div>
      </td>
      <td>{push && <Badge tone={mute(push.tone)} testid="rv-push">{push.text}</Badge>}</td>
      <td className="rv-mono rv-small" style={{ color: merged ? undefined : "var(--text)" }}>{vsParent(b)}</td>
      <td>
        <span className="rv-mono" style={{ fontSize: 11, color: ageYellow ? "var(--yellow)" : "var(--text-dim)" }}>
          {shortAge(b.last_commit, nowMs)}
        </span>{" "}
        <span style={{ color: merged ? "var(--text-dim)" : "var(--text)" }}>{b.last_subject}</span>
        {b.last_author && <span className="rv-small"> — {b.last_author}</span>}
      </td>
    </tr>
  );
}

function RepoCard({ repo, branches, nowMs, forceOpen }) {
  // null = follow the default (open unless ok; forced open while filtering);
  // a click records an explicit user choice that wins from then on.
  const [open, setOpen] = useState(null);
  const isOpen = open ?? (forceOpen || repo.level !== "ok");
  const gh = githubUrl(repo.remote_url);
  const flags = repo.flags || [];
  const tree = useMemo(() => branchTree(branches), [branches]);
  return (
    <div className={`rv-card rv-lv-${repo.level}`} data-testid="rv-repo" data-repo={repo.name}>
      <div className="rv-card-head" onClick={() => setOpen(!isOpen)}
        role="button" aria-expanded={isOpen} data-testid="rv-repo-head">
        <span className="rv-caret">{isOpen ? "▾" : "▸"}</span>
        <span className="rv-repo-name">{baseName(repo.path) || repo.name}</span>
        <span className="rv-path">{tildePath(repo.path)}</span>
        {gh && (
          <a className="rv-link" href={gh} target="_blank" rel="noopener noreferrer"
            onClick={(e) => e.stopPropagation()}>GitHub ↗</a>
        )}
        {flags.map((f, i) => <Badge key={i} tone={repoFlagTone(f)}>{f}</Badge>)}
        {repo.in_progress && <Badge tone="red">{`${repo.in_progress} in progress`}</Badge>}
        {repo.level === "ok" && flags.length === 0 && <Badge tone="green">clean</Badge>}
        <span style={{ flex: 1 }} />
        {repo.detached
          ? <Badge tone="yellow">detached HEAD</Badge>
          : repo.current_branch && <Badge tone="muted">on {repo.current_branch}</Badge>}
        {repo.last_activity != null && <span className="rv-meta">active {shortAge(repo.last_activity, nowMs)} ago</span>}
      </div>
      {isOpen && (
        <div className="rv-body">
          {repo.error && <div className="rv-conflict" style={{ padding: "6px 0" }}>{repo.error}</div>}
          {tree.length === 0 ? (
            <div className="rv-small" style={{ padding: "8px 0" }}>No branches to show.</div>
          ) : (
            <table className="rv-table">
              <thead>
                <tr>
                  <th style={{ width: "42%" }}>Branch and source</th>
                  <th>GitHub</th>
                  <th>vs parent</th>
                  <th>Last commit</th>
                </tr>
              </thead>
              <tbody>
                {tree.map(({ branch, depth }) => (
                  <BranchRow key={`${branch.kind}:${branch.name}`} branch={branch} depth={depth} nowMs={nowMs} />
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}
    </div>
  );
}

function ToolboxBanner({ error, toolbox, sidecarDown, sidecarDetail, onRetry, onStart, starting, startResult }) {
  if (sidecarDown) {
    return (
      <div className="rv-banner rv-banner-red" data-testid="rv-banner">
        <div>AgenticOS sidecar isn't responding, so repo status can't load.</div>
        {sidecarDetail && <div className="rv-small rv-mono">{sidecarDetail}</div>}
        <div><button className="rv-btn" onClick={onRetry}>Try again</button></div>
      </div>
    );
  }
  const kind = error?.kind;
  if (kind === "not_running") {
    const failed = startResult && !startResult.running && !startResult.started;
    return (
      <div className="rv-banner" data-testid="rv-banner">
        <div>ToolBox isn't running, so repo status can't load.</div>
        <div style={{ display: "flex", gap: 8 }}>
          {toolbox?.can_start && (
            <button className="rv-btn rv-btn-primary" onClick={onStart} disabled={starting}>
              {starting ? "Starting ToolBox…" : "Start ToolBox"}
            </button>
          )}
          <button className="rv-btn" onClick={onRetry} disabled={starting}>Try again</button>
        </div>
        {(failed || startResult?.error) && (
          <>
            <div className="rv-small" style={{ color: "var(--red)" }}>
              {startResult.detail || startResult.error || "ToolBox did not start."}
            </div>
            <div className="rv-small">Start it manually:</div>
            <div className="rv-code">{MANUAL_START_CMD}</div>
          </>
        )}
        {!toolbox?.can_start && !failed && (
          <>
            <div className="rv-small">Start it manually:</div>
            <div className="rv-code">{MANUAL_START_CMD}</div>
          </>
        )}
      </div>
    );
  }
  if (kind === "app_blocked") {
    return (
      <div className="rv-banner" data-testid="rv-banner">
        <div>ToolBox needs you to allow AgenticOS: open ToolBox → Settings → Apps and allow "agenticos".</div>
        <div><button className="rv-btn" onClick={onRetry}>Try again</button></div>
      </div>
    );
  }
  return (
    <div className="rv-banner rv-banner-red" data-testid="rv-banner">
      <div>{kind === "timeout" ? "ToolBox timed out loading repo status." : "Repo status failed to load."}</div>
      {error?.detail && <div className="rv-small rv-mono">{error.detail}</div>}
      <div><button className="rv-btn" onClick={onRetry}>Try again</button></div>
    </div>
  );
}

// ── view ────────────────────────────────────────────────────────────────────
export default function ReposView() {
  useScopedStyles();
  const [data, setData] = useState(null);        // last /status or /refresh response
  const [report, setReport] = useState(null);    // last GOOD report
  const [loading, setLoading] = useState(true);
  const [sidecarErr, setSidecarErr] = useState(null);
  const [scanning, setScanning] = useState(false);
  const [notice, setNotice] = useState(null);
  const [starting, setStarting] = useState(false);
  const [startResult, setStartResult] = useState(null);
  const [nowMs, setNowMs] = useState(() => Date.now());

  const [tile, setTile] = useState(null);
  const [levels, setLevels] = useState({ danger: true, warning: true, ok: true });
  const [text, setText] = useState("");
  const [showMerged, setShowMerged] = useState(true);
  const [showRemote, setShowRemote] = useState(false);
  const [showThird, setShowThird] = useState(false);

  const accept = useCallback((d) => {
    setData(d);
    setSidecarErr(null);
    if (d && d.ok && d.report) setReport(d.report);
  }, []);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      accept(await get("/api/repos/status"));
    } catch (e) {
      setSidecarErr(e?.message || String(e));
    } finally {
      setLoading(false);
    }
  }, [accept]);

  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    const id = setInterval(() => setNowMs(Date.now()), 30000);
    return () => clearInterval(id);
  }, []);

  const rescan = useCallback(async () => {
    setScanning(true);
    setNotice(null);
    try {
      const d = await post("/api/repos/refresh");
      if (d && d.ok) accept(d);
      else if (report) setNotice(`Rescan failed: ${d?.error?.detail || d?.error?.kind || "unknown error"}`);
      else accept(d);
    } catch (e) {
      if (report) setNotice(`Rescan failed: AgenticOS sidecar isn't responding (${e?.message || e})`);
      else setSidecarErr(e?.message || String(e));
    } finally {
      setScanning(false);
      setNowMs(Date.now());
    }
  }, [accept, report]);

  const openReport = useCallback(async () => {
    setNotice(null);
    try {
      const d = await post("/api/repos/open-report");
      if (d && d.ok === false) setNotice(`Couldn't open the report: ${d.detail || "unknown error"}`);
    } catch (e) {
      setNotice(`Couldn't open the report: ${e?.message || e}`);
    }
  }, []);

  const startToolbox = useCallback(async () => {
    setStarting(true);
    setStartResult(null);
    try {
      const r = await post("/api/repos/toolbox/start");
      setStartResult(r || {});
      if (r && (r.running || r.started)) await load();
    } catch (e) {
      setStartResult({ started: false, running: false, error: `AgenticOS sidecar isn't responding (${e?.message || e})` });
    } finally {
      setStarting(false);
    }
  }, [load]);

  const counts = useMemo(() => (report ? { ...computeCounts(report), ...(report.counts || {}) } : null), [report]);
  const hasThird = (report?.repos || []).some((r) => r.category === "third_party");

  const visible = useMemo(() => {
    if (!report) return [];
    const q = text.trim().toLowerCase();
    const tf = tile ? TILE_FILTERS[tile] : null;
    const out = [];
    for (const r of report.repos || []) {
      if (r.category === "third_party" && !showThird) continue;
      if (!levels[r.level] && r.level in levels) continue;
      let bs = (r.branches || []).filter((b) =>
        (showRemote || !isRemoteOnly(b) || (tf && tf.branch && tf.branch(b))) &&
        (showMerged || !isMerged(b) || tile === "merged"));
      if (tf) {
        const repoHit = tf.repo ? tf.repo(r) : false;
        const hits = tf.branch ? bs.filter(tf.branch) : [];
        if (!repoHit && hits.length === 0) continue;
        if (hits.length) bs = hits;
      }
      if (q) {
        const repoMatch = `${r.name} ${r.path}`.toLowerCase().includes(q);
        if (!repoMatch) {
          bs = bs.filter((b) => b.name.toLowerCase().includes(q));
          if (bs.length === 0) continue;
        }
      }
      out.push({ repo: r, branches: bs });
    }
    return out;
  }, [report, text, tile, levels, showMerged, showRemote, showThird]);

  const filtering = !!tile || !!text.trim();
  const blocked = sidecarErr != null || (data && data.ok === false);
  const generated = report?.generated_at;
  const fetched = report?.config?.fetch;
  const staleDays = report?.config?.stale_days ?? 7;

  return (
    <div className="rv-root" data-testid="repos-view">
      <div className="rv-head">
        <div>
          <h2 className="rv-title">Repos</h2>
          <div className="rv-sub" data-testid="rv-subline">
            {report
              ? `Scanned ${relTime(generated, nowMs)} · ${fetched ? "fetched from GitHub" : "not fetched"} · ${counts.repos} repos`
              : loading ? "loading…" : "no report"}
          </div>
        </div>
        <span style={{ flex: 1 }} />
        <button className="rv-btn" onClick={openReport} disabled={!report}>Open full report</button>
        <button className="rv-btn rv-btn-primary" onClick={rescan} disabled={scanning || (blocked && !report)}>
          {scanning ? "Scanning… (10–20 s)" : "Rescan"}
        </button>
      </div>

      {notice && <div className="rv-notice" data-testid="rv-notice">{notice}</div>}

      {loading && !report && !blocked && (
        <div className="rv-small" style={{ padding: 20 }} data-testid="rv-loading">Loading repo status…</div>
      )}

      {blocked && !loading && (
        <ToolboxBanner
          error={data?.error}
          toolbox={data?.toolbox}
          sidecarDown={sidecarErr != null}
          sidecarDetail={sidecarErr}
          onRetry={load}
          onStart={startToolbox}
          starting={starting}
          startResult={startResult}
        />
      )}

      {report && !blocked && (
        <>
          <div className="rv-tiles">
            {[
              ["unpushed", "Unpushed", "danger"],
              ["never_pushed", "Never pushed", "danger"],
              ["conflicts", "Would conflict", "danger"],
              ["dirty", "Uncommitted", "danger"],
              ["stale", `Stale ${staleDays}d+`, "warn"],
              ["merged", "Deletable", "normal"],
            ].map(([id, label, tone]) => (
              <Tile key={id} id={id} label={label} value={counts[id]} tone={tone}
                active={tile === id} onClick={() => setTile((t) => (t === id ? null : id))} />
            ))}
          </div>

          <div className="rv-filters">
            {LEVEL_CHIPS.map((c) => (
              <button key={c.level} className={`rv-chip${levels[c.level] ? " rv-on" : ""}`}
                aria-pressed={levels[c.level]}
                onClick={() => setLevels((l) => ({ ...l, [c.level]: !l[c.level] }))}>
                {c.label}
              </button>
            ))}
            <input className="rv-input" type="search" placeholder="Filter repo or branch…"
              value={text} onChange={(e) => setText(e.target.value)} aria-label="Filter repo or branch" />
            <label className="rv-check">
              <input type="checkbox" checked={showMerged} onChange={(e) => setShowMerged(e.target.checked)} />
              merged branches
            </label>
            <label className="rv-check">
              <input type="checkbox" checked={showRemote} onChange={(e) => setShowRemote(e.target.checked)} />
              remote-only branches
            </label>
            {hasThird && (
              <label className="rv-check">
                <input type="checkbox" checked={showThird} onChange={(e) => setShowThird(e.target.checked)} />
                third-party clones
              </label>
            )}
          </div>

          {visible.length === 0 && (
            <div className="rv-small" style={{ padding: 20 }} data-testid="rv-empty">No repos match the current filters.</div>
          )}

          {SECTIONS.map((s) => {
            const items = visible.filter((v) => v.repo.category === s.category);
            if (items.length === 0) return null;
            return (
              <section key={s.category} data-testid={`rv-section-${s.category}`}>
                <div className="rv-section">{s.label}</div>
                {items.map(({ repo, branches }) => (
                  <RepoCard key={repo.path || repo.name} repo={repo} branches={branches}
                    nowMs={nowMs} forceOpen={filtering} />
                ))}
              </section>
            );
          })}
          {/* repos with an unknown category still render, unlabeled */}
          {visible.filter((v) => !SECTIONS.some((s) => s.category === v.repo.category)).map(({ repo, branches }) => (
            <RepoCard key={repo.path || repo.name} repo={repo} branches={branches} nowMs={nowMs} forceOpen={filtering} />
          ))}
        </>
      )}
    </div>
  );
}
