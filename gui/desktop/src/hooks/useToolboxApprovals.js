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

  useEffect(() => {
    let alive = true;
    const tick = () =>
      get("/api/toolbox/approvals")
        .then((d) => {
          if (!alive) return;
          setApprovals(Array.isArray(d?.approvals) ? d.approvals : []);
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

  const answer = useCallback(async (id, decision, grantMinutes) => {
    try {
      const body = { decision };
      if (decision === "approve" && grantMinutes) body.grant_minutes = grantMinutes;
      const r = await post(`/api/toolbox/approvals/${id}`, body);
      say(r.text || (r.ok ? "Done." : "Not answered."));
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
