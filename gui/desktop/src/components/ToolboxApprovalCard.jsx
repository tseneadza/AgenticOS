/**
 * ToolboxApprovalCard — a ToolBox-brokered approval, shown in the OSA rail, the
 * HUD and inline in the Agent chat (2026-12-06).
 *
 *   osa-system · contacts.add          [ 0:31 ]
 *   ┌ exact text, monospace ────────────┐
 *   └───────────────────────────────────┘
 *   [ Approve ] [ Deny ]   allow: [5 min] [10 min]
 *
 * - `approval.message` is the EXACT text the backend server sent. It is rendered
 *   as a React text node inside <pre> — never as HTML.
 * - The card tells the sidecar it was presented once, on mount (ToolBox then
 *   extends the deadline, capped). It never sends a hash.
 * - "allow 5 / 10 min" approves AND asks ToolBox to auto-approve the identical
 *   request for that long; shown only when the approval is `grantable` (never for
 *   an ambiguous "one of N concurrent calls" approval, which has no tool).
 * - Theme tokens only (conventions rule 1); classes are tbx-* prefixed.
 * - After Approve, ToolBox shows Touch ID on the Mac: `approval.state` becomes
 *   "confirming". The card shows a warning "Waiting for Touch ID…" badge, the
 *   buttons are off, and the countdown is hidden (the yes is already taken).
 *
 * Props:
 *   approval   { id, server, tool, message, deadline (unix s), grantable, app, state }
 *   onAnswer   (id, "approve"|"deny", grantMinutes?) => Promise
 *   onPresented (id) => void
 *   compact    tighter spacing (HUD / rail)
 *   now        injectable clock in ms (tests)
 */
import { useEffect, useRef, useState } from "react";

export function fmtCountdown(deadline, nowMs = Date.now()) {
  const s = Math.max(0, Math.ceil(Number(deadline) - nowMs / 1000));
  if (!Number.isFinite(s)) return "";
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

/** What asked. One of N concurrent calls has no tool: "server (one of N concurrent calls)", never "server · ". */
export function approvalTarget(a) {
  const server = a?.server || "ToolBox";
  if (a?.ambiguous) return `${server} (one of ${a.ambiguous} concurrent calls)`;
  return a?.tool ? `${server} · ${a.tool}` : server;
}

export default function ToolboxApprovalCard({ approval, onAnswer, onPresented, compact = false, now }) {
  const [tick, setTick] = useState(() => now ?? Date.now());
  const [busy, setBusy] = useState(false);
  const told = useRef(false);

  useEffect(() => {
    if (!told.current) { told.current = true; onPresented?.(approval.id); }
  }, [approval.id, onPresented]);

  useEffect(() => {
    if (now != null) return undefined;
    const t = setInterval(() => setTick(Date.now()), 1000);
    return () => clearInterval(t);
  }, [now]);

  const nowMs = now ?? tick;
  const left = Math.ceil(Number(approval.deadline) - nowMs / 1000);
  const confirming = approval.state === "confirming";
  const expired = !confirming && Number.isFinite(left) && left <= 0;

  const act = async (decision, grant) => {
    if (busy) return;
    setBusy(true);
    try { await onAnswer?.(approval.id, decision, grant); } finally { setBusy(false); }
  };
  const off = busy || expired || confirming;

  return (
    <div className={`tbx-card${compact ? " tbx-compact" : ""}`} data-testid="tbx-card" role="group"
         aria-label={`Approval: ${approvalTarget(approval)}`}>
      <style>{styles}</style>
      <div className="tbx-head">
        <span className="tbx-title">{approvalTarget(approval)}</span>
        {confirming ? (
          <span className="tbx-wait" data-testid="tbx-confirming" role="status">Waiting for Touch ID…</span>
        ) : (
          <span className={`tbx-count${left <= 10 ? " tbx-low" : ""}`} data-testid="tbx-count"
                title="Time left; ToolBox declines at zero">
            {expired ? "expired" : fmtCountdown(approval.deadline, nowMs)}
          </span>
        )}
      </div>
      <pre className="tbx-text" data-testid="tbx-text">{approval.message}</pre>
      <div className="tbx-actions">
        <button className="btn approve" disabled={off} onClick={() => act("approve")}>Approve</button>
        <button className="btn deny" disabled={off} onClick={() => act("deny")}>Deny</button>
      </div>
      {approval.grantable && !approval.ambiguous && !!approval.tool && (
        <div className="tbx-grant">
          <span>allow</span>
          <button className="tbx-link" disabled={off} onClick={() => act("approve", 5)}>5 min</button>
          <span>/</span>
          <button className="tbx-link" disabled={off} onClick={() => act("approve", 10)}>10 min</button>
          <span className="tbx-hint">(approves, then repeats of this exact request)</span>
        </div>
      )}
    </div>
  );
}

/** A stack of cards plus the last outcome sentence ("Too late: it was declined."). */
export function ToolboxApprovalList({ items, notice, onAnswer, onPresented, compact }) {
  if (!items?.length && !notice) return null;
  return (
    <div className="tbx-list" data-testid="tbx-list">
      {(items || []).map((a) => (
        <ToolboxApprovalCard key={a.id} approval={a} onAnswer={onAnswer}
                             onPresented={onPresented} compact={compact} />
      ))}
      {notice && <div className="tbx-notice" role="status" data-testid="tbx-notice">{notice}</div>}
    </div>
  );
}

const styles = `
.tbx-card {
  border: 1px solid var(--accent);
  border-radius: var(--radius);
  background: var(--bg-panel);
  padding: 10px 12px;
  margin: 6px 0;
  box-shadow: var(--glow);
  text-align: left;
}
.tbx-compact { padding: 8px 10px; }
.tbx-head { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; }
.tbx-title { font-size: 12px; font-weight: 700; color: var(--text); overflow-wrap: anywhere; }
.tbx-count { font-family: var(--mono); font-size: 12px; color: var(--text-dim); }
.tbx-count.tbx-low { color: var(--red); }
.tbx-text {
  font-family: var(--mono);
  font-size: 12px;
  line-height: 1.45;
  color: var(--text);
  background: var(--bg-inset);
  border: 1px solid var(--border-soft);
  border-radius: var(--radius-sm);
  padding: 8px;
  margin: 8px 0;
  max-height: 160px;
  overflow: auto;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
.tbx-actions { display: flex; gap: 8px; }
.tbx-actions .btn:disabled { opacity: .5; cursor: default; }
.tbx-grant { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-top: 8px; font-size: 11px; color: var(--text-dim); }
.tbx-link { background: transparent; border: 1px solid var(--border-soft); border-radius: var(--radius-sm); color: var(--text); font-size: 11px; padding: 1px 8px; cursor: pointer; }
.tbx-link:hover:not(:disabled) { border-color: var(--accent); }
.tbx-link:disabled { opacity: .5; cursor: default; }
.tbx-hint { flex-basis: 100%; font-size: 10px; }
.tbx-wait { font-size: 11px; font-weight: 700; color: var(--yellow); border: 1px solid var(--yellow); border-radius: var(--radius-sm); padding: 1px 8px; white-space: nowrap; }
.tbx-notice { font-size: 12px; color: var(--yellow); padding: 4px 2px; }
`;
