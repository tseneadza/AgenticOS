// ToolBox approvals — one polling hook shared by the main window (rail, Agent
// chat, nav badge) and the HUD window. Backed by GET /api/toolbox/approvals;
// answers go to POST /api/toolbox/approvals/{id}. The GUI never sees or sends
// a text_hash — the sidecar holds it. Other windows' answers (and ToolBox's
// own resolutions) vanish from `approvals` on the next poll or the immediate
// re-fetch triggered by `refreshKey` (bumped on TOOLBOX_APPROVAL* bus events).
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { get, post } from "../api";

const NOTICE_MS = 6000;

export function useToolboxApprovals({ pollMs = 2000, refreshKey = 0 } = {}) {
  const [approvals, setApprovals] = useState([]);
  const [status, setStatus] = useState(null);
  const [notice, setNotice] = useState(null);
  const timer = useRef(null);
  const waiting = useRef(new Set());   // ids that were "Waiting for Touch ID…"
  const noticeRef = useRef(null);

  useEffect(() => {
    let alive = true;
    const tick = () =>
      get("/api/toolbox/approvals")
        .then((d) => {
          if (!alive) return;
          const list = Array.isArray(d?.approvals) ? d.approvals : [];
          // A card that was waiting on Touch ID went away: say how it ended.
          for (const id of [...waiting.current]) {
            if (list.some((x) => x.id === id)) continue;
            waiting.current.delete(id);
            const why = (d?.closed || []).find((c) => c.id === id)?.text;
            if (why) noticeRef.current?.(why);
          }
          for (const x of list) if (x.state === "confirming") waiting.current.add(x.id);
          setApprovals(list);
          setStatus(d?.status ?? null);
        })
        .catch(() => { if (alive) { setApprovals([]); setStatus(null); } });
    tick();
    const id = setInterval(tick, pollMs);
    return () => { alive = false; clearInterval(id); };
  }, [pollMs, refreshKey]);

  useEffect(() => () => clearTimeout(timer.current), []);

  const say = useCallback((text) => {
    setNotice(text);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setNotice(null), NOTICE_MS);
  }, []);
  noticeRef.current = say;

  const answer = useCallback(async (id, decision, grantMinutes) => {
    try {
      const body = { decision };
      if (decision === "approve" && grantMinutes) body.grant_minutes = grantMinutes;
      const r = await post(`/api/toolbox/approvals/${id}`, body);
      say(r.text || (r.ok ? "Done." : "Not answered."));
      if (r.outcome === "confirming") {
        // An approve is not final: the card stays, in "Waiting for Touch ID…",
        // until the poll sees ToolBox's result.
        waiting.current.add(id);
        setApprovals((a) => a.map((x) => (x.id === id ? { ...x, state: "confirming" } : x)));
        return r;
      }
      // too_late / conflict mean it is gone; ok removes it; otherwise keep the card.
      if (["approved", "denied", "too_late", "conflict", "unknown"].includes(r.outcome)) {
        setApprovals((a) => a.filter((x) => x.id !== id));
      }
      return r;
    } catch {
      say("Couldn't reach the sidecar to answer. Try again.");
      return null;
    }
  }, [say]);

  const presented = useCallback((id) => {
    post(`/api/toolbox/approvals/${id}/presented`).catch(() => {});
  }, []);

  return useMemo(() => ({ approvals, status, notice, answer, presented }),
    [approvals, status, notice, answer, presented]);
}

export default useToolboxApprovals;
