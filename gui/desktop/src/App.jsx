// Agentic OS dashboard — Phase 7 (FR-40–44): expandable panels over Phase 3 nav shell
import { createContext, Fragment, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { get, post, connectAgui, fmtAge, fmtEta, fmtUptime, fmtBytes } from "./api";
import { applyTheme, loadTheme } from "./theme";
import { sidecarWsUrl } from "./settings"; // OSA streaming chat WS (2026-07-07 late)
import pkg from "../package.json"; // single source of truth for the version (scripts/sync_version.py)
import { getCurrentWindow } from "@tauri-apps/api/window";
import { WebviewWindow } from "@tauri-apps/api/webviewWindow";
import { emit, listen } from "@tauri-apps/api/event";
import "./App.css";
import "@xterm/xterm/css/xterm.css";

// Phase 2 GUI Components (Diagnostics + ErrorBoundary)
import DiagnosticsPanel from "./components/DiagnosticsPanel";
import ErrorBoundary from "./components/ErrorBoundary";
import HubApiExplorer from "./components/HubApiExplorer";
import ProjectCreationDrawer from "./components/ProjectCreationDrawer";  // Phase 11d
import SelfDiagnosticsView from "./components/SelfDiagnosticsView";  // Phase 12 (hidden)
import WorkflowsWorkspace from "./components/WorkflowsWorkspace";
import WebNewsView from "./components/WebNewsView";
import ScriptsExplorer from "./components/ScriptsExplorer";
import ProjectsView from "./components/ProjectsView";  // Phase 13d
import BrainScannerView from "./components/BrainScannerView";  // Phase 16 — Brain2 vault viewer
import ReposView from "./components/ReposView";  // Repos view (repo-status via ToolBox)
import { useToolboxApprovals } from "./hooks/useToolboxApprovals";
import { ToolboxApprovalList } from "./components/ToolboxApprovalCard";
import OSARail from "./components/OSARail";  // OSA right rail (14e follow-on) — orb + proactive feed

// Phase 9 Views
import SettingsView from "./views/SettingsView";

// Adaptive polling hook.
//   ms      — normal interval when service is available
//   fastMs  — recovery interval when service is down (default 2 s)
//   key     — increment to trigger an immediate extra fetch (e.g. on WS event)
function usePoll(path, ms, fastMs = 2000, key = 0) {
  const [data, setData]       = useState(null);
  const [available, setAvail] = useState(true); // optimistic; corrected on first tick

  // When down use fastMs so we detect recovery quickly; when up use ms.
  const interval = available ? ms : fastMs;

  useEffect(() => {
    let alive = true;
    const tick = () =>
      get(path)
        .then((d) => {
          if (!alive) return;
          setData(d);
          setAvail(d?.available !== false);
        })
        .catch(() => {
          if (!alive) return;
          setData({ available: false, error: "sidecar unreachable" });
          setAvail(false);
        });
    tick();                                   // immediate fetch on mount / key change
    const id = setInterval(tick, interval);
    return () => { alive = false; clearInterval(id); };
  }, [path, interval, key]);                  // key change re-runs → immediate tick

  return data;
}

// ---------------------------------------------------------------- FR-28
function SystemHealth({ expanded }) {
  const d = usePoll("/api/panels/system", 2000, 1000);
  if (!d || d.available === false) return <Empty msg="No system data" />;

  if (!expanded) {
    const root = d.disks?.find((x) => x.mount === "/") || d.disks?.[0];
    return (
      <>
        <dl className="kv">
          <dt>CPU</dt><dd>{d.cpu_percent}%</dd>
        </dl>
        <div className="bar"><i style={{ width: `${d.cpu_percent}%` }} /></div>
        <dl className="kv">
          <dt>RAM</dt><dd>{d.ram.used_gb} / {d.ram.total_gb} GB ({d.ram.percent}%)</dd>
        </dl>
        <div className="bar"><i style={{ width: `${d.ram.percent}%` }} /></div>
        <dl className="kv">
          <dt>Disk {root?.mount}</dt><dd>{root?.used_gb} GB used · {root?.free_gb} GB free</dd>
          <dt>Network</dt><dd>↓ {fmtBytes(d.network.bytes_in)} · ↑ {fmtBytes(d.network.bytes_out)}</dd>
          <dt>Uptime</dt><dd>{fmtUptime(d.uptime_s)}</dd>
          <dt>Load</dt><dd>{d.load_avg.join(" / ")}</dd>
        </dl>
        <table style={{ marginTop: 8 }}>
          <thead><tr><th>Top CPU</th><th>%</th><th>Top Mem</th><th>%</th></tr></thead>
          <tbody>
            {[0, 1, 2].map((i) => (
              <tr key={i}>
                <td>{d.top_cpu[i]?.name}</td><td>{d.top_cpu[i]?.cpu_percent}</td>
                <td>{d.top_memory[i]?.name}</td><td>{d.top_memory[i]?.memory_percent}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </>
    );
  }

  // ---- Expanded view ----
  const cores = d.cpu_per_core || [];
  return (
    <div className="exp-grid-2">
      <div className="exp-col">
        <div className="exp-section-title">CPU</div>
        <dl className="kv">
          <dt>Overall</dt><dd>{d.cpu_percent}%</dd>
          <dt>Load avg</dt><dd>{d.load_avg.join(" / ")}</dd>
          <dt>Uptime</dt><dd>{fmtUptime(d.uptime_s)}</dd>
        </dl>
        {cores.length > 0 && (
          <>
            <div className="exp-section-title" style={{ marginTop: 14 }}>Per Core</div>
            <div className="core-bars">
              {cores.map((pct, i) => (
                <div className="core-bar-wrap" key={i} title={`Core ${i}: ${pct}%`}>
                  <div className="core-bar" style={{ height: `${Math.max(pct, 2)}%` }} />
                  <span className="core-label">{i}</span>
                </div>
              ))}
            </div>
          </>
        )}

        <div className="exp-section-title" style={{ marginTop: 18 }}>RAM</div>
        <dl className="kv">
          <dt>Used</dt><dd>{d.ram.used_gb} GB</dd>
          <dt>Total</dt><dd>{d.ram.total_gb} GB</dd>
          <dt>Pressure</dt><dd>{d.ram.percent}%</dd>
        </dl>
        <div className="bar" style={{ marginTop: 6, height: 8 }}>
          <i style={{ width: `${d.ram.percent}%` }} />
        </div>

        <div className="exp-section-title" style={{ marginTop: 18 }}>Network</div>
        <dl className="kv">
          <dt>Received</dt><dd>{fmtBytes(d.network.bytes_in)}</dd>
          <dt>Sent</dt><dd>{fmtBytes(d.network.bytes_out)}</dd>
        </dl>

        <div className="exp-section-title" style={{ marginTop: 18 }}>Volumes</div>
        <table>
          <thead><tr><th>Mount</th><th>Used</th><th>Free</th><th>%</th></tr></thead>
          <tbody>
            {d.disks.map((disk) => (
              <tr key={disk.mount}>
                <td>{disk.mount}</td>
                <td>{disk.used_gb} GB</td>
                <td>{disk.free_gb} GB</td>
                <td>
                  <div className="bar inline-bar">
                    <i style={{ width: `${disk.percent}%` }} />
                  </div>
                  <span style={{ marginLeft: 6 }}>{disk.percent}%</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="exp-col">
        <div className="exp-section-title">Top Processes — CPU</div>
        <table>
          <thead><tr><th>PID</th><th>Name</th><th>CPU %</th></tr></thead>
          <tbody>
            {d.top_cpu.map((p) => (
              <tr key={p.pid}>
                <td style={{ color: "var(--text-dim)" }}>{p.pid}</td>
                <td>{p.name}</td>
                <td>{p.cpu_percent}</td>
              </tr>
            ))}
          </tbody>
        </table>

        <div className="exp-section-title" style={{ marginTop: 18 }}>Top Processes — Memory</div>
        <table>
          <thead><tr><th>PID</th><th>Name</th><th>Mem %</th></tr></thead>
          <tbody>
            {d.top_memory.map((p) => (
              <tr key={p.pid}>
                <td style={{ color: "var(--text-dim)" }}>{p.pid}</td>
                <td>{p.name}</td>
                <td>{p.memory_percent}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- FR-29
function AgentActivity({ refreshKey, expanded }) {
  // Poll every 10 s normally; drop to 2 s when sidecar is unreachable so we
  // recover quickly. refreshKey causes an immediate extra fetch on WS events.
  const d = usePoll("/api/panels/activity", 10_000, 2_000, refreshKey);
  const [allRuns, setAllRuns] = useState(null);

  useEffect(() => {
    if (!expanded) return;
    get("/api/runs?limit=50")
      .then((r) => setAllRuns(r.runs))
      .catch(() => {});
  }, [expanded, refreshKey]);

  if (!d || d.available === false) return <Empty msg="No activity data — sidecar unreachable" />;

  // Numbers can be absent in a partial/degraded payload; coerce defensively so
  // a missing field never crashes the panel (.toFixed on undefined throws).
  const costToday = Number(d.cost_today_usd ?? 0);
  const costMonth = Number(d.cost_month_usd ?? 0);
  const tokensTotal = Number(d.tokens_total ?? 0);
  const recentRuns = d.recent_runs ?? [];

  if (!expanded) {
    return (
      <>
        <dl className="kv">
          <dt>Cost today</dt><dd>${costToday.toFixed(4)}</dd>
          <dt>Cost this month</dt><dd>${costMonth.toFixed(4)}</dd>
          <dt>Runs today</dt><dd>{d.runs_today ?? 0}</dd>
          <dt>Total tokens</dt><dd>{tokensTotal.toLocaleString()}</dd>
          <dt>Success rate</dt><dd>{d.success_rate ?? "—"}%</dd>
          <dt>Avg duration</dt><dd>{d.avg_duration_s ?? "—"}s</dd>
        </dl>
        <table style={{ marginTop: 8 }}>
          <thead><tr><th>Workflow</th><th>Status</th><th>Cost</th></tr></thead>
          <tbody>
            {recentRuns.slice(0, 6).map((r) => (
              <tr key={r.run_id}>
                <td>{r.workflow}</td>
                <td>
                  <span className={`dot ${r.status === "completed" ? "on" : r.status === "running" ? "warn" : "err"}`} />
                  {r.status}
                </td>
                <td>${(r.cost_usd || 0).toFixed(4)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </>
    );
  }

  // ---- Expanded view ----
  const runs = allRuns || recentRuns;
  return (
    <div className="exp-grid-2">
      <div className="exp-col">
        <div className="exp-section-title">Summary</div>
        <dl className="kv">
          <dt>Cost today</dt><dd>${costToday.toFixed(4)}</dd>
          <dt>Cost this month</dt><dd>${costMonth.toFixed(4)}</dd>
          <dt>Runs today</dt><dd>{d.runs_today ?? 0}</dd>
          <dt>Total tokens</dt><dd>{tokensTotal.toLocaleString()}</dd>
          <dt>Success rate</dt><dd>{d.success_rate ?? "—"}%</dd>
          <dt>Avg duration</dt><dd>{d.avg_duration_s ?? "—"}s</dd>
        </dl>

        {/* Cost breakdown by workflow */}
        {runs.length > 0 && (() => {
          const bywf = {};
          for (const r of runs) {
            bywf[r.workflow] = (bywf[r.workflow] || 0) + (r.cost_usd || 0);
          }
          const sorted = Object.entries(bywf).sort((a, b) => b[1] - a[1]);
          return (
            <>
              <div className="exp-section-title" style={{ marginTop: 18 }}>Cost by Workflow</div>
              <table>
                <thead><tr><th>Workflow</th><th>Total Cost</th></tr></thead>
                <tbody>
                  {sorted.map(([wf, cost]) => (
                    <tr key={wf}>
                      <td>{wf}</td>
                      <td>${cost.toFixed(4)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          );
        })()}
      </div>

      <div className="exp-col">
        <div className="exp-section-title">Run History ({runs.length})</div>
        <div className="exp-scroll">
          <table>
            <thead>
              <tr><th>Workflow</th><th>Status</th><th>Duration</th><th>Cost</th><th>Tokens</th></tr>
            </thead>
            <tbody>
              {runs.map((r) => (
                <tr key={r.run_id}>
                  <td>{r.workflow}</td>
                  <td>
                    <span className={`dot ${r.status === "completed" ? "on" : r.status === "running" ? "warn" : "err"}`} />
                    {r.status}
                  </td>
                  <td>
                    {r.finished_at && r.started_at
                      ? `${Math.round(r.finished_at - r.started_at)}s`
                      : "—"}
                  </td>
                  <td>${(r.cost_usd || 0).toFixed(4)}</td>
                  <td>{(r.tokens_used || 0).toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- FR-30
function KenoTelemetry({ expanded }) {
  const d = usePoll("/api/panels/keno", 30_000, 3_000);
  if (!d) return <Empty msg="Loading…" />;
  if (!d.available) return <Empty msg={`Keno DB unavailable — ${d.error}`} />;

  if (!expanded) {
    return (
      <dl className="kv">
        <dt>Total draws</dt><dd>{d.total_draws.toLocaleString()}</dd>
        <dt>Latest draw</dt><dd>#{d.latest_draw}</dd>
        <dt>Last sync</dt><dd>{fmtAge(d.last_sync_age_s)}</dd>
        <dt>Next sync</dt><dd>{fmtEta(d.next_sync_eta_s)}</dd>
        <dt>Imported last run</dt><dd>{d.imported_last_run}</dd>
        <dt>Gaps remaining</dt><dd>{d.gaps_remaining}</dd>
        <dt>Coverage</dt><dd>{d.coverage_percent}%</dd>
      </dl>
    );
  }

  // ---- Expanded view ----
  const cov = d.coverage_percent ?? 0;
  return (
    <div className="exp-grid-2">
      <div className="exp-col">
        <div className="exp-section-title">Draw Database</div>
        <dl className="kv">
          <dt>Total draws</dt><dd>{d.total_draws.toLocaleString()}</dd>
          <dt>Latest draw</dt><dd>#{d.latest_draw}</dd>
          <dt>Gaps remaining</dt><dd>{d.gaps_remaining}</dd>
        </dl>

        <div className="exp-section-title" style={{ marginTop: 18 }}>Coverage</div>
        <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 6 }}>
          <div className="bar" style={{ flex: 1, height: 12, margin: 0 }}>
            <i style={{ width: `${cov}%`, background: cov > 95 ? "var(--green)" : "var(--accent)" }} />
          </div>
          <span style={{ fontFamily: "var(--mono)", fontSize: 13, minWidth: 46 }}>{cov}%</span>
        </div>
        <div style={{ fontSize: 11, color: "var(--text-dim)" }}>
          {d.gaps_remaining === 0
            ? "✓ No gaps — full coverage"
            : `${d.gaps_remaining} draw${d.gaps_remaining !== 1 ? "s" : ""} missing from span`}
        </div>
      </div>

      <div className="exp-col">
        <div className="exp-section-title">Sync Status</div>
        <dl className="kv">
          <dt>Last sync</dt><dd>{fmtAge(d.last_sync_age_s)}</dd>
          <dt>Next sync</dt><dd>{fmtEta(d.next_sync_eta_s)}</dd>
          <dt>Imported last run</dt><dd>{d.imported_last_run}</dd>
          <dt>Schedule</dt><dd>every 2 hours</dd>
        </dl>

        {d.last_sync_age_s != null && (
          <>
            <div className="exp-section-title" style={{ marginTop: 18 }}>Sync Window</div>
            <div style={{ fontSize: 11, color: "var(--text-dim)", lineHeight: 1.7 }}>
              <div>Elapsed: {fmtAge(d.last_sync_age_s)}</div>
              <div>Remaining: {fmtEta(d.next_sync_eta_s)}</div>
              <div className="bar" style={{ marginTop: 8, height: 8 }}>
                <i style={{
                  width: `${Math.min(100, Math.round(100 * d.last_sync_age_s / 7200))}%`,
                  background: "var(--text-dim)"
                }} />
              </div>
              <div style={{ marginTop: 4 }}>
                {Math.min(100, Math.round(100 * d.last_sync_age_s / 7200))}% through 2-hour window
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- FR-31
function HubPanel({ expanded }) {
  const d = usePoll("/api/panels/hub", 5_000, 2_000);
  const m = usePoll("/api/panels/hub/manifests", 60_000, 5_000);
  const [busy, setBusy] = useState(null);
  const [expandedManifest, setExpandedManifest] = useState(null);
  const lastStartAttempt = useRef(0);

  // Auto-start hub on every poll that finds it offline, rate-limited to once
  // per 30 s so we don't spam the endpoint. This fires immediately on first
  // offline poll (lastStartAttempt starts at 0) and self-resets — no stuck
  // "prevAvailable=false" state to worry about if a start attempt silently fails.
  useEffect(() => {
    if (!d || d.available) return;
    const now = Date.now();
    if (now - lastStartAttempt.current > 30_000) {
      lastStartAttempt.current = now;
      post("/api/panels/hub/start").catch(() => {});
    }
  }, [d]);

  const retryStart = () => {
    lastStartAttempt.current = 0; // reset cooldown so next poll fires immediately
    post("/api/panels/hub/start").catch(() => {});
  };

  if (!d) return <Empty msg="Loading…" />;
  if (!d.available) return (
    <div className="hub-offline">
      <span className="hub-offline-status">
        <span className="dot warn hub-pulse" />
        Hub offline — reconnecting…
      </span>
      <button className="btn" onClick={retryStart}>↻ Retry</button>
    </div>
  );

  const manifests = m?.manifests || {};
  const act = async (id, action) => {
    setBusy(id);
    try { await post(`/api/panels/hub/${id}/${action}`); } catch { /* surfaced by next poll */ }
    setBusy(null);
  };
  const toggleManifest = (id) =>
    setExpandedManifest((prev) => (prev === id ? null : id));

  if (!expanded) {
    return (
      <>
        <dl className="kv" style={{ marginBottom: 8 }}>
          <dt>Hub health</dt>
          <dd><span className="dot on" />OK · {d.response_ms}ms</dd>
        </dl>
        <table>
          <thead><tr><th>App</th><th>Port</th><th>Status</th><th>Agent</th><th></th></tr></thead>
          <tbody>
            {d.apps.map((a) => {
              const manifest = manifests[a.id];
              const hasAgent = !!(manifest && (manifest.tools?.length || manifest.api_base));
              const toolCount = manifest?.tools?.length || 0;
              return (
                <>
                  <tr key={a.id}>
                    <td>{a.name}</td>
                    <td>{a.port || "—"}</td>
                    <td><span className={`dot ${a.running ? "on" : "off"}`} />{a.running ? "running" : "stopped"}</td>
                    <td style={{ textAlign: "center" }}>
                      {hasAgent ? (
                        <button
                          className="btn"
                          title={`${toolCount} agent tool${toolCount !== 1 ? "s" : ""} — click to expand`}
                          style={{ fontSize: "0.7rem", padding: "1px 5px" }}
                          onClick={() => toggleManifest(a.id)}
                        >
                          ✦ {toolCount}
                        </button>
                      ) : "—"}
                    </td>
                    <td style={{ textAlign: "right", whiteSpace: "nowrap" }}>
                      {a.running ? (
                        <>
                          <button className="btn" disabled={busy === a.id} onClick={() => act(a.id, "restart")}>↻</button>
                          <button className="btn deny" disabled={busy === a.id} onClick={() => act(a.id, "stop")}>■</button>
                        </>
                      ) : (
                        <button className="btn approve" disabled={busy === a.id} onClick={() => act(a.id, "start")}>▶</button>
                      )}
                    </td>
                  </tr>
                  {expandedManifest === a.id && hasAgent && (
                    <tr key={`${a.id}-manifest`}>
                      <td colSpan={5} style={{ background: "var(--bg2)", padding: "6px 10px", fontSize: "0.72rem", fontFamily: "monospace" }}>
                        <b>api_base:</b> {manifest.api_base || "—"}<br />
                        {manifest.tools?.map((t, i) => (
                          <span key={i} style={{ marginRight: 12 }}>
                            <b>{t.name}</b> {t.method || "GET"} {t.path}
                            {t.description ? <span style={{ color: "var(--muted)" }}> — {t.description}</span> : null}
                            <br />
                          </span>
                        ))}
                      </td>
                    </tr>
                  )}
                </>
              );
            })}
          </tbody>
        </table>
      </>
    );
  }

  // ---- Expanded view ----
  return (
    <div className="exp-grid-2">
      <div className="exp-col">
        <div className="exp-section-title">Hub Status</div>
        <dl className="kv" style={{ marginBottom: 14 }}>
          <dt>Health</dt><dd><span className="dot on" />OK</dd>
          <dt>Response time</dt><dd>{d.response_ms}ms</dd>
          <dt>Apps registered</dt><dd>{d.apps.length}</dd>
          <dt>Running</dt><dd>{d.apps.filter((a) => a.running).length}</dd>
          <dt>Stopped</dt><dd>{d.apps.filter((a) => !a.running).length}</dd>
        </dl>

        <div className="exp-section-title">Apps</div>
        <table>
          <thead><tr><th>Name</th><th>Port</th><th>Status</th><th></th></tr></thead>
          <tbody>
            {d.apps.map((a) => (
              <tr key={a.id}>
                <td>{a.name}</td>
                <td>{a.port || "—"}</td>
                <td><span className={`dot ${a.running ? "on" : "off"}`} />{a.running ? "running" : "stopped"}</td>
                <td style={{ textAlign: "right", whiteSpace: "nowrap" }}>
                  {a.running ? (
                    <>
                      <button className="btn" disabled={busy === a.id} onClick={() => act(a.id, "restart")}>↻</button>
                      <button className="btn deny" disabled={busy === a.id} onClick={() => act(a.id, "stop")}>■</button>
                    </>
                  ) : (
                    <button className="btn approve" disabled={busy === a.id} onClick={() => act(a.id, "start")}>▶</button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="exp-col">
        <div className="exp-section-title">Agent Capability Manifests</div>
        <div className="exp-scroll">
          {d.apps.map((a) => {
            const manifest = manifests[a.id];
            const hasAgent = !!(manifest && (manifest.tools?.length || manifest.api_base));
            return (
              <div key={a.id} className="manifest-block">
                <div className="manifest-title">
                  {a.name}
                  {hasAgent
                    ? <span className="manifest-badge">✦ {manifest.tools?.length || 0} tools</span>
                    : <span className="manifest-badge muted">no agent block</span>}
                </div>
                {hasAgent && (
                  <div className="manifest-body">
                    {manifest.api_base && <div><b>api_base:</b> {manifest.api_base}</div>}
                    {manifest.tools?.map((t, i) => (
                      <div key={i} className="manifest-tool">
                        <b>{t.name}</b>
                        <span style={{ color: "var(--text-dim)" }}> {t.method || "GET"} {t.path}</span>
                        {t.description && <div style={{ color: "var(--text-dim)", marginTop: 1 }}>{t.description}</div>}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- FR-32
function ApprovalQueue({ approvals, onDecide, expanded }) {
  if (!approvals.length) return <Empty msg="No pending approvals" />;

  if (!expanded) {
    return approvals.map((a) => (
      <div className="approval" key={a.approval_id}>
        <b>{a.workflow}</b> · step <code>{a.step}</code>
        <div className="q">{a.question}</div>
        <button className="btn approve" onClick={() => onDecide(a.approval_id, "approve")}>Allow</button>
        <button className="btn deny" onClick={() => onDecide(a.approval_id, "deny")}>Deny</button>
      </div>
    ));
  }

  // ---- Expanded view ----
  return (
    <div>
      <div className="exp-section-title">
        {approvals.length} pending approval{approvals.length !== 1 ? "s" : ""}
      </div>
      {approvals.map((a) => (
        <div className="approval approval-expanded" key={a.approval_id}>
          <div className="approval-meta">
            <span className="approval-workflow">{a.workflow}</span>
            <span style={{ color: "var(--text-dim)", marginLeft: 8 }}>
              step <code>{a.step}</code>
            </span>
          </div>
          <div className="approval-question-exp">{a.question}</div>
          <div className="approval-actions-exp">
            <button className="btn approve btn-lg" onClick={() => onDecide(a.approval_id, "approve")}>
              ✓ Allow
            </button>
            <button className="btn deny btn-lg" onClick={() => onDecide(a.approval_id, "deny")}>
              ✕ Deny
            </button>
          </div>
        </div>
      ))}
    </div>
  );
}

// ---------------------------------------------------------------- FR-33
function TerminalStrip({ expanded }) {
  // Condensed: read-only strip showing the last 15 lines of agent shell output
  const d = usePoll("/api/panels/terminal", 3_000, 2_000);

  // Expanded: full interactive xterm.js terminal over a PTY WebSocket
  const containerRef = useRef(null);
  const xtermRef    = useRef(null);
  const wsRef       = useRef(null);

  useEffect(() => {
    if (!expanded) return;

    let cancelled = false;
    let resizeObserver;

    (async () => {
      // Dynamic import keeps xterm out of the initial bundle
      const { Terminal }  = await import("@xterm/xterm");
      const { FitAddon }  = await import("@xterm/addon-fit");

      if (cancelled || !containerRef.current) return;

      const term = new Terminal({
        theme: {
          background:          "#111110",
          foreground:          "#e8e6df",
          cursor:              "#d97b4f",
          cursorAccent:        "#111110",
          selectionBackground: "rgba(217,123,79,0.25)",
          black:    "#1b1b19", red:     "#d9534f",
          green:    "#7fb069", yellow:  "#e0b84c",
          blue:     "#5b87c5", magenta: "#b07fc5",
          cyan:     "#5bbcba", white:   "#e8e6df",
          brightBlack:   "#555550", brightRed:     "#e06c6b",
          brightGreen:   "#9fce85", brightYellow:  "#f0cc6e",
          brightBlue:    "#7aa0d8", brightMagenta: "#c99ad8",
          brightCyan:    "#7dd4d2", brightWhite:   "#ffffff",
        },
        fontFamily:  '"SF Mono", ui-monospace, Menlo, monospace',
        fontSize:    13,
        lineHeight:  1.4,
        cursorBlink: true,
        cursorStyle: "block",
        scrollback:  5000,
      });

      const fitAddon = new FitAddon();
      term.loadAddon(fitAddon);
      term.open(containerRef.current);
      fitAddon.fit();
      xtermRef.current = term;

      // Connect to PTY WebSocket
      const ws = new WebSocket("ws://localhost:5130/ws/terminal");
      ws.binaryType = "arraybuffer";
      wsRef.current = ws;

      ws.onopen = () => {
        const dims = fitAddon.proposeDimensions();
        if (dims) {
          ws.send(JSON.stringify({ type: "resize", cols: dims.cols, rows: dims.rows }));
        }
      };

      ws.onmessage = (e) => {
        if (e.data instanceof ArrayBuffer) {
          term.write(new Uint8Array(e.data));
        } else {
          term.write(e.data);
        }
      };

      ws.onclose = () => {
        if (!cancelled) {
          term.write("\r\n\x1b[2m[terminal session ended — collapse and re-expand to reconnect]\x1b[0m\r\n");
        }
      };

      // Keystrokes → PTY
      term.onData((data) => {
        if (ws.readyState === WebSocket.OPEN) {
          ws.send(new TextEncoder().encode(data));
        }
      });

      // Resize terminal when the panel body resizes
      resizeObserver = new ResizeObserver(() => {
        try {
          fitAddon.fit();
          const dims = fitAddon.proposeDimensions();
          if (dims && ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({ type: "resize", cols: dims.cols, rows: dims.rows }));
          }
        } catch (_) {}
      });
      resizeObserver.observe(containerRef.current);
    })();

    return () => {
      cancelled = true;
      resizeObserver?.disconnect();
      wsRef.current?.close();
      wsRef.current = null;
      xtermRef.current?.dispose();
      xtermRef.current = null;
    };
  }, [expanded]);

  if (!expanded) {
    const lines = d?.lines?.length ? d.lines.join("\n") : (d?.note || "…");
    return <div className="term">{lines}</div>;
  }

  return <div ref={containerRef} className="term-xterm" />;
}

const Empty = ({ msg }) => <div className="empty">{msg}</div>;

// ================================================================ Panel (FR-40/41)
const EXPAND_KEY = "agentic-os.expandedPanel";

const Panel = ({ title, children, expanded, onExpand }) => {
  // FR-40: Escape key collapses
  useEffect(() => {
    if (!expanded) return;
    const handler = (e) => { if (e.key === "Escape") onExpand(); };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [expanded, onExpand]);

  return (
    <section className={`panel${expanded ? " expanded" : ""}`}>
      <div className="panel-head" onDoubleClick={onExpand}>
        {title}
        <span
          className="panel-expand-icon"
          title={expanded ? "Collapse (Esc)" : "Expand (double-click)"}
          onClick={(e) => { e.stopPropagation(); onExpand(); }}
        >
          {expanded ? "✕" : "⤢"}
        </span>
      </div>
      <div className="panel-body">{children}</div>
    </section>
  );
};

// ================================================================ views (FR-38)
// Shared panel-grid expand/collapse logic (FR-40/41/44). Each multi-panel
// dashboard calls this with its own storage key so its "expanded panel"
// persists independently.
function usePanelGrid(storageKey) {
  const gridRef = useRef(null);
  const [expandedPanel, setExpandedPanel] = useState(
    () => localStorage.getItem(storageKey) || null
  );
  const toggle = useCallback((title) => {
    setExpandedPanel((prev) => {
      const next = prev === title ? null : title;
      if (next) {
        localStorage.setItem(storageKey, next);
        // scroll grid to top so the absolute overlay starts from the visible area
        if (gridRef.current) gridRef.current.scrollTop = 0;
      } else {
        localStorage.removeItem(storageKey);
      }
      return next;
    });
  }, [storageKey]);
  return { gridRef, expandedPanel, toggle };
}

const mkPanel = (title, content, expandedPanel, toggle) => (
  <Panel
    key={title}
    title={title}
    expanded={expandedPanel === title}
    onExpand={() => toggle(title)}
  >
    {content}
  </Panel>
);

// FR-47: SysOps — the system-operations grid (formerly "Dashboard").
function SysOpsView({ ctx }) {
  const { approvals, refreshKey, decide } = ctx;
  const { gridRef, expandedPanel, toggle } = usePanelGrid(EXPAND_KEY);
  const exp = expandedPanel;
  const P = (title, content) => mkPanel(title, content, expandedPanel, toggle);

  // Phase 11d: project-creation drawer, triggered from the Codehome Hub panel.
  const [showNewProject, setShowNewProject] = useState(false);

  // Codehome Hub panel body with a "New Project" trigger pinned to the top so
  // it's reachable whether the hub is online, offline, or the panel is expanded.
  const codehomeHub = (
    <>
      <button
        className="btn"
        onClick={(e) => { e.stopPropagation(); setShowNewProject(true); }}
        style={{
          marginBottom: 8, background: "var(--accent)", color: "#1b1b19",
          border: "none", borderRadius: "var(--radius-sm)", padding: "5px 11px",
          fontSize: "0.76rem", fontWeight: 600, cursor: "pointer",
        }}
      >
        ＋ New Project
      </button>
      <HubPanel expanded={exp === "Codehome Hub"} />
    </>
  );

  return (
    <div ref={gridRef} className={`grid${exp ? " has-expanded" : ""}`}>
      {P("System Health", <SystemHealth expanded={exp === "System Health"} />)}
      {P("Agent Activity", <AgentActivity refreshKey={refreshKey} expanded={exp === "Agent Activity"} />)}
      {P("Keno Telemetry", <KenoTelemetry expanded={exp === "Keno Telemetry"} />)}
      {P("Codehome Hub", codehomeHub)}
      {P("Approval Queue", <ApprovalQueue approvals={approvals} onDecide={decide} expanded={exp === "Approval Queue"} />)}
      {P("Terminal", <TerminalStrip expanded={exp === "Terminal"} />)}
      <ProjectCreationDrawer
        open={showNewProject}
        onClose={() => setShowNewProject(false)}
      />
    </div>
  );
}

// FR-48: combined "Workflows" dashboard — Workflows + Events as linked panels.
const WF_EXPAND_KEY = "agentic-os.wfExpandedPanel";
const shortId = (id) => (id ? String(id).slice(0, 8) : "—");
const runDot = (s) =>
  `dot ${s === "completed" ? "on" : s === "running" ? "warn" : s === "error" ? "err" : "off"}`;

// Workflows panel: definitions, each row expandable to its recent runs (FR-48).
function WorkflowsPanel({
  workflows, runs, feed, runWorkflow,
  selWf, selRun, openWf, onSelectWorkflow, onSelectRun, rowRefs,
}) {
  const lastRunEvent = (name) =>
    [...feed].reverse().find(
      (e) => e.workflow === name &&
        (e.type === "RUN_FINISHED" || e.type === "RUN_ERROR" || e.type === "RUN_STARTED")
    );
  const runsByWf = useMemo(() => {
    const m = {};
    for (const r of runs) (m[r.workflow] ||= []).push(r);
    return m;
  }, [runs]);

  if (!workflows.length) return <Empty msg="No workflows defined" />;
  return (
    <table className="linked-table">
      <thead><tr><th>Workflow</th><th>Last event</th><th></th></tr></thead>
      <tbody>
        {workflows.map((w) => {
          const ev = lastRunEvent(w.name);
          const wfRuns = runsByWf[w.name] || [];
          const open = openWf === w.name;
          return (
            <Fragment key={w.name}>
              <tr
                ref={(el) => { if (rowRefs) rowRefs.current[w.name] = el; }}
                className={`linked-row${selWf === w.name && !selRun ? " selected" : ""}`}
                onClick={() => onSelectWorkflow(w.name)}
              >
                <td><span className="disclosure">{open ? "▾" : "▸"}</span>{w.name}</td>
                <td>{ev ? ev.type : "—"}</td>
                <td style={{ textAlign: "right" }}>
                  <button
                    className="run-btn"
                    onClick={(e) => { e.stopPropagation(); runWorkflow(w.name); }}
                  >run</button>
                </td>
              </tr>
              {open && wfRuns.length === 0 && (
                <tr className="run-subrow">
                  <td colSpan={3} style={{ color: "var(--text-dim)", paddingLeft: 22 }}>no recorded runs</td>
                </tr>
              )}
              {open && wfRuns.map((r) => (
                <tr
                  key={r.run_id}
                  className={`run-subrow${selRun === r.run_id ? " selected" : ""}`}
                  onClick={(e) => { e.stopPropagation(); onSelectRun(r); }}
                >
                  <td style={{ paddingLeft: 22 }}>
                    <span className={runDot(r.status)} />{shortId(r.run_id)}
                  </td>
                  <td>{r.status}</td>
                  <td style={{ textAlign: "right", color: "var(--text-dim)" }}>
                    {r.finished_at && r.started_at
                      ? `${Math.round(r.finished_at - r.started_at)}s`
                      : "—"}
                  </td>
                </tr>
              ))}
            </Fragment>
          );
        })}
      </tbody>
    </table>
  );
}

// Format a millisecond epoch timestamp as HH:MM:SS
const fmtTs = (ms) => {
  if (!ms) return null;
  const d = new Date(ms);
  return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false });
};

// Events panel: the live AG-UI feed, highlight-linked to the selection (FR-49).
function LinkedEventsPanel({ feed, selWf, selRun, onSelectEvent }) {
  const ref = useRef(null);
  const hasSel = !!(selWf || selRun);
  useEffect(() => {
    if (!hasSel) ref.current?.scrollTo(0, ref.current.scrollHeight);
  }, [feed, hasSel]);
  if (!feed.length) return <Empty msg="No events yet — run a workflow" />;
  const isHi = (e) => (selRun ? e.run_id === selRun : selWf ? e.workflow === selWf : true);
  return (
    <div className="feed-scroll linked-feed" ref={ref}>
      {feed.map((e, i) => {
        const cls = hasSel ? (isHi(e) ? " hi" : " dim") : "";
        const ts = fmtTs(e.timestamp);
        return (
          <div className={`feed-line linkable${cls}`} key={i} onClick={() => onSelectEvent(e)}>
            {ts && <span className="feed-ts">{ts}</span>}
            <b>{e.type}</b> {e.workflow || ""}{e.step ? ` · ${e.step}` : ""}
            {e.run_id ? <span className="feed-run"> {shortId(e.run_id)}</span> : null}
            {e.type === 'RUN_ERROR' && e.error
              ? <span className="feed-error"> — {e.error}</span>
              : null}
            {e.type === 'RUN_SKIPPED' && e.reason
              ? <span className="feed-skipped"> — {e.reason}</span>
              : null}
          </div>
        );
      })}
    </div>
  );
}

function WorkflowsDashboard({ ctx }) {
  const { workflows, runWorkflow, feed, refreshKey } = ctx;
  const { gridRef, expandedPanel, toggle } = usePanelGrid(WF_EXPAND_KEY);
  const [runs, setRuns] = useState([]);
  const [selWf, setSelWf] = useState(null);
  const [selRun, setSelRun] = useState(null);
  const [openWf, setOpenWf] = useState(null);
  const rowRefs = useRef({});

  // FR-48: recent runs from /api/runs; refresh when a run finishes (refreshKey).
  useEffect(() => {
    get("/api/runs?limit=50").then((r) => setRuns(r.runs || [])).catch(() => {});
  }, [refreshKey]);

  // FR-49: shared selection model.
  const onSelectWorkflow = (name) => {
    setSelWf(name);
    setSelRun(null);
    setOpenWf((o) => (o === name ? null : name));
  };
  const onSelectRun = (r) => { setSelWf(r.workflow); setSelRun(r.run_id); setOpenWf(r.workflow); };
  const onSelectEvent = (e) => {
    if (e.run_id) { setSelWf(e.workflow || null); setSelRun(e.run_id); }
    else if (e.workflow) { setSelWf(e.workflow); setSelRun(null); }
    if (e.workflow) {
      setOpenWf(e.workflow);
      requestAnimationFrame(() =>
        rowRefs.current[e.workflow]?.scrollIntoView({ block: "nearest" })
      );
    }
  };
  const clearSel = () => { setSelWf(null); setSelRun(null); };

  const exp = expandedPanel;
  const selLabel = selRun ? `run ${shortId(selRun)}` : selWf || null;

  const wfPanel = (
    <WorkflowsPanel
      workflows={workflows} runs={runs} feed={feed} runWorkflow={runWorkflow}
      selWf={selWf} selRun={selRun} openWf={openWf}
      onSelectWorkflow={onSelectWorkflow} onSelectRun={onSelectRun} rowRefs={rowRefs}
    />
  );
  const evPanel = (
    <LinkedEventsPanel feed={feed} selWf={selWf} selRun={selRun} onSelectEvent={onSelectEvent} />
  );

  return (
    <>
      {selLabel && (
        <div className="sel-bar">
          <span>selection: <b>{selLabel}</b></span>
          <button className="btn" onClick={clearSel}>clear</button>
        </div>
      )}
      <div ref={gridRef} className={`grid wf-grid${exp ? " has-expanded" : ""}`}>
        {mkPanel("Workflows", wfPanel, expandedPanel, toggle)}
        {mkPanel("Events", evPanel, expandedPanel, toggle)}
      </div>
    </>
  );
}

// FR-50: shared "Coming Soon" stub for placeholder dashboards.
function ComingSoon({ dashboard }) {
  return (
    <div className="view-pad coming-soon">
      <div className="cs-card">
        <div className="cs-title">{dashboard.label}</div>
        <div className="cs-badge">Coming Soon</div>
        <p className="cs-purpose">{dashboard.purpose}</p>
      </div>
    </div>
  );
}

// ================================================================ Agent → OSA
// The "Agent" nav view is now an OSA chat (POST /api/osa/chat, synchronous
// request/response; see AgentView below). New interaction paradigm → its own
// nav link (GUI principle #7), never an always-on panel.
//
// The governor still exists and stays reachable via its own API
// (POST /api/agent/chat, streamed over the AG-UI feed with run_ids starting
// "agt-"). foldAgentEvent + AGENT_SESSION below remain the governor's plumbing;
// they are intentionally left intact even though AgentView no longer drives it.
const AGENT_SESSION = "gui";

// Fold a single AG-UI event into a *persistent* agent-turn accumulator.
// `acc` = { byId: {}, list: [] }. Returns true if the event changed state.
//
// The chat transcript must NOT be re-derived from the global event feed: that
// feed is capped (slice(-200)) and reply text streams one event per token, so a
// single answer evicts the RUN_STARTED markers that anchor earlier turns. Folding
// incrementally into long-lived state keeps the whole session's log intact.
// Collapse consecutive identical (tool, args) tool entries into one chip
// carrying a `count`. Used by the history-restore + tool_trace paths so a
// bloated thread rehydrates as `introspect ×N`, matching the live-stream
// coalescing in handleFrame/foldAgentEvent.
function coalesceTools(tools) {
  const out = [];
  for (const tc of tools || []) {
    const last = out[out.length - 1];
    if (last && last.tool === tc.tool
        && JSON.stringify(last.args) === JSON.stringify(tc.args)) {
      last.count = (last.count || 1) + 1;
    } else {
      out.push({ ...tc, count: tc.count || 1 });
    }
  }
  return out;
}

function foldAgentEvent(acc, e) {
  const id = e.run_id;
  if (!id || !String(id).startsWith("agt-")) return false;
  let t = acc.byId[id];
  switch (e.type) {
    case "RUN_STARTED":
      if (!t) {
        t = { id, model: e.model, user: e.message || "", text: "",
              tools: [], status: "running", cost: 0, tokens: 0 };
        acc.byId[id] = t;
        acc.list.push(t);
        return true;
      }
      // A late RUN_STARTED (e.g. after reconnect) may carry the user message.
      if (!t.user && e.message) { t.user = e.message; return true; }
      return false;
    case "TEXT_MESSAGE_CONTENT":
      if (t && e.delta) { t.text += e.delta; return true; }
      return false;
    case "TOOL_CALL_START":
      if (t) {
        const last = t.tools[t.tools.length - 1];
        if (last && last.status === "running" && last.tool === e.tool) {
          last.count = (last.count || 1) + 1;
        } else {
          t.tools.push({ tool: e.tool, payload: e.payload || "", status: "running", count: 1 });
        }
        return true;
      }
      return false;
    case "TOOL_CALL_END":
      if (t) {
        const tc = [...t.tools].reverse().find((x) => x.tool === e.tool && x.status === "running");
        if (tc) { tc.status = e.ok ? "done" : "error"; return true; }
      }
      return false;
    case "RUN_FINISHED":
      if (t) {
        t.status = "completed";
        if (!t.text && e.text) t.text = e.text;
        t.cost = e.cost_usd || 0;
        t.tokens = e.tokens_used || 0;
        return true;
      }
      return false;
    case "RUN_ERROR":
      if (t) { t.status = "failed"; t.error = e.error; return true; }
      return false;
    default:
      return false;
  }
}

// OSA chat view. Unlike the governor (streamed over AG-UI), OSA's
// POST /api/osa/chat is synchronous request/response, so the transcript lives
// in *local* component state — we append the user message, show a thinking
// placeholder, then append OSA's reply. thread_id is captured from the first
// reply and reused so the conversation is continuous/durable for the session.
// OSA auto-routes each turn (local vs. cloud), so there is no manual model
// picker; a read-only status strip reflects GET /api/osa/state instead.
// Phase 14c — app-level shared OSA presence state. The reactor orb (rendered at
// the shell level on every non-Agent view) reflects OSA chat activity via this
// context. A no-op default keeps AgentView renderable standalone (e.g. in unit
// tests) without a provider.
export const OSAContext = createContext({
  state: "idle",
  lastLine: "",
  events: [],          // 14e follow-on: recent proactive messages (shared poll)
  toolbox: null,       // ToolBox approvals hook result (shared poll) — inline chat cards
  setOsaState: () => {},
  speak: () => {},
});

// Phase 14e — proactive events bridge. Polls GET /api/osa/events (~12s) with an
// `after` cursor and feeds the shared OSA presence: an announced message →
// speak(text) (speaking state + caption, ~3s → idle); silent messages update
// the caption only. The FIRST successful poll just primes the cursor + caption
// (no speaking) so buffered history isn't "spoken" on app start. Polling is
// skipped while a chat turn is in flight (busyRef) and degrades silently on
// fetch errors. Renders nothing — mounted once inside the OSA provider.
//
// 14e follow-on (OSA rail): this is the SINGLE events poll — the rail's
// proactive feed consumes the same fetch via the optional `onMessages(msgs)`
// callback rather than double-polling. onMessages receives EVERY batch,
// including the priming one (the feed should show buffered history even
// though history is never spoken).
//
// Brief-me-now: the optional `cursorRef` shares the `after` cursor with the
// owner — after an on-demand POST /api/osa/briefing the app speaks the reply
// itself and advances the cursor past the new entry so the next poll doesn't
// speak it a second time.
//
// Orb alert (2026-07-09, OSAORB_IDEAS #1): the optional `onAnnounced()` fires
// once per poll that carries a NEW announced message (never on the priming
// batch), so the owner can flash the orb `alert` for full state visibility —
// announcements previously only reached the rail feed, not the orb.
export function OSAEventsBridge({ speak, onLine, onMessages, busyRef, cursorRef, onAnnounced, intervalMs = 12_000 }) {
  const internalCursorRef = useRef(null);
  const lastSeenRef = cursorRef ?? internalCursorRef;
  const primedRef = useRef(false);
  useEffect(() => {
    let alive = true;
    const tick = () => {
      if (busyRef?.current) return; // a chat turn is in flight — don't compete
      const q = lastSeenRef.current != null ? `?after=${lastSeenRef.current}` : "";
      get(`/api/osa/events${q}`)
        .then((d) => {
          if (!alive || !d) return;
          if (typeof d.latest_id === "number") lastSeenRef.current = d.latest_id;
          const msgs = d.messages || [];
          if (msgs.length && onMessages) onMessages(msgs); // rail feed (shared poll)
          if (!primedRef.current) {
            primedRef.current = true; // baseline: caption only, never speak history
            if (msgs.length) onLine(msgs[msgs.length - 1].text);
            return;
          }
          if (!msgs.length) return;
          const announced = msgs.filter((m) => m.announced);
          if (announced.length) {
            speak(announced[announced.length - 1].text);
            onAnnounced?.(); // flash the orb alert (decays owner-side)
          } else {
            onLine(msgs[msgs.length - 1].text);
          }
        })
        .catch(() => { /* sidecar down — degrade silently */ });
    };
    tick();
    const t = setInterval(tick, intervalMs);
    return () => { alive = false; clearInterval(t); };
  }, [speak, onLine, onMessages, busyRef, onAnnounced, intervalMs]);
  return null;
}

// OSA chat view — streaming upgrade (2026-07-07 late).
// Primary path: WS /api/osa/ws/chat — token deltas append live, tool chips go
// running→done as OSA works, and a destructive action surfaces REAL Allow/Deny
// buttons (a LangGraph interrupt parked on the MySQL checkpointer; the buttons
// resume it — over a fresh socket if the first one died). The sync POST
// /api/osa/chat remains as an automatic fallback when a WS can't be opened
// (that's also what keeps the jsdom test environment on the POST path).
// The "final" frame is AUTHORITATIVE — echo scrub + the escalation clause run
// on the finished text server-side, so it replaces whatever streamed.
// The thread_id persists in localStorage and GET /api/osa/history rehydrates
// the transcript on mount, so a conversation survives app restarts; "New chat"
// starts a fresh durable thread (the old one stays in the checkpointer).
const OSA_THREAD_KEY = "agentic-os.osa-thread";

export function AgentView() {
  const osaPresence = useContext(OSAContext);
  const [osa, setOsa] = useState(null); // GET /api/osa/state
  const [turns, setTurns] = useState([]); // [{ id, user, text, tools, route, model, status, error, ts, awaiting, decided, restored }]
  const [threadId, setThreadId] = useState(() => {
    try { return localStorage.getItem(OSA_THREAD_KEY) || null; } catch { return null; }
  });
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  // Voice-IN (2026-07-08): mic button shows only when the Constitution has
  // voice.enabled AND the mic deps are installed (deps_ok). ptt=true while a
  // push-to-talk turn is in flight (capture -> STT -> chat, can take a while).
  const [voiceIn, setVoiceIn] = useState(false);
  const [ptt, setPtt] = useState(false);
  // Wake mode (2026-07-08): always-listening "Hey Osa". Runtime-only — the
  // sidecar never persists it, so this reflects (and drives) live state.
  const [wakeOn, setWakeOn] = useState(false);
  const scrollRef = useRef(null);
  const idRef = useRef(0);
  const wsRef = useRef(null);
  const threadRef = useRef(threadId);
  threadRef.current = threadId;
  // 14x: turn_id -> local turn id for SPOKEN turns, shared between the PTT
  // handler (which appends the caption synchronously) and the /ws/agui voice
  // subscription (which streams wake turns live) so one exchange renders once.
  const voiceTurnsRef = useRef(new Map());

  const loadState = useCallback(() => {
    get("/api/osa/state")
      .then(setOsa)
      .catch(() => setOsa({ ready: false, ollama_up: false, active_label: "OSA", soul: null }));
  }, []);
  useEffect(() => { loadState(); }, [loadState]);

  useEffect(() => {
    get("/api/osa/voice/state")
      .then((v) => {
        setVoiceIn(Boolean(v?.enabled && v?.deps_ok));
        setWakeOn(Boolean(v?.wake_active));
      })
      .catch(() => setVoiceIn(false));
  }, []);

  // Transcript restore: rehydrate the stored thread from the checkpointer.
  // Opportunistic — MySQL/sidecar down just means starting visually fresh
  // (the thread_id is still reused, so durable memory is intact either way).
  useEffect(() => {
    const stored = threadRef.current;
    if (!stored) return;
    get(`/api/osa/history?thread_id=${encodeURIComponent(stored)}`)
      .then((d) => {
        if (!d?.exists || !d.turns?.length) return;
        setTurns((prev) => (prev.length ? prev : d.turns.map((t) => ({
          id: ++idRef.current, user: t.user || "", text: t.text || "",
          tools: coalesceTools((t.tools || []).map((tc) => ({ ...tc, status: "done" }))),
          route: null, model: null, status: "completed", restored: true,
        }))));
      })
      .catch(() => { /* degrade silently */ });
  }, []);

  // Unify the on-screen thread with voice (14x): tell the sidecar which thread
  // the chat is viewing so SPOKEN turns write into THIS conversation instead of
  // a separate osa-voice-… thread. Best-effort — a failure just means voice
  // keeps its own sticky thread. Fires on mount (if a thread is restored) and
  // whenever the thread is minted/switched/cleared.
  useEffect(() => {
    post("/api/osa/active-thread", { thread_id: threadId || null }).catch(() => { /* best-effort */ });
  }, [threadId]);

  // Voice unification (14x): fold SPOKEN turns into THIS transcript, live, from
  // the AG-UI bus. A dedicated /ws/agui subscription (separate from the App's
  // workflow events feed) filtered to source==="voice". Only subscribed while
  // voice is available. Voice turns are keyed by turn_id so START → token
  // deltas → FINISH land on one turn; PTT captions register their turn_id in
  // the shared ref so the live stream doesn't double-render them. Replayed
  // history (events older than this subscription) is ignored so a voice
  // exchange already in the hydrated transcript isn't re-added.
  useEffect(() => {
    if (!voiceIn) return undefined;
    const mountedAt = Date.now();
    const byTurn = voiceTurnsRef.current;
    let stop = () => {};
    try {
      stop = connectAgui((evt) => {
        if (!evt || evt.source !== "voice") return;
        const tid = evt.turn_id || evt.run_id;
        if (!tid) return;
        if (evt.type === "OSA_VOICE_TURN_STARTED") {
          if (evt.timestamp && evt.timestamp < mountedAt) return; // replayed history
          if (byTurn.has(tid)) return;                            // already rendered (e.g. PTT caption)
          const id = ++idRef.current;
          byTurn.set(tid, id);
          setTurns((prev) => [...prev, {
            id, user: evt.user || "", text: "", tools: [], route: null,
            model: null, status: "streaming", ts: evt.timestamp || Date.now(),
            voice: true,
          }]);
        } else if (evt.type === "TEXT_MESSAGE_CONTENT") {
          const id = byTurn.get(tid);
          if (id == null) return;                                 // no known start → ignore stray delta
          patchTurn(id, (t) => ({ ...t, text: t.text + (evt.delta || "") }));
        } else if (evt.type === "OSA_VOICE_TURN_FINISHED") {
          const id = byTurn.get(tid);
          if (id == null) return;
          patchTurn(id, (t) => ({ ...t, text: evt.reply || t.text, status: "completed", voice: true }));
          osaPresence.speak(evt.reply || "");
        }
      });
    } catch { /* no WebSocket in this environment — captions still ride the POST path */ }
    return () => { try { stop(); } catch { /* already closed */ } };
  }, [voiceIn]);

  useEffect(() => {
    if (scrollRef.current) scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
  }, [turns, sending]);

  // OSA is reachable whenever the sidecar reports ready. Until state loads we
  // optimistically allow sending (the sidecar is up if this view rendered).
  const ready = osa ? osa.ready !== false : true;

  const patchTurn = (id, fn) =>
    setTurns((prev) => prev.map((t) => (t.id === id ? fn(t) : t)));

  const setThread = (tid) => {
    setThreadId(tid);
    try {
      if (tid) localStorage.setItem(OSA_THREAD_KEY, tid);
      else localStorage.removeItem(OSA_THREAD_KEY);
    } catch { /* private mode etc. — session-only persistence */ }
  };

  const finishTurn = (id, d) => {
    patchTurn(id, (t) => ({
      ...t,
      text: d.reply || "",
      tools: coalesceTools((d.tool_trace || []).map((tc) => ({ ...tc, status: "done" }))),
      route: d.route || null, model: d.model || null,
      status: "completed", awaiting: null,
    }));
    osaPresence.speak(d.reply || "");
    setSending(false);
  };

  const failTurn = (id, err) => {
    patchTurn(id, (t) => ({ ...t, status: "failed", error: String(err), awaiting: null }));
    osaPresence.setOsaState("idle");
    setSending(false);
  };

  // Sync-POST fallback (the original 14a path) — used when a WS can't open.
  const sendViaPost = (id, text) => {
    post("/api/osa/chat", { message: text, thread_id: threadRef.current })
      .then((d) => {
        if (d.thread_id) setThread(d.thread_id);
        finishTurn(id, d);
      })
      .catch((e) => failTurn(id, e.message || e));
  };

  const handleFrame = (id, f) => {
    switch (f.type) {
      case "start":
        if (f.thread_id) setThread(f.thread_id);
        break;
      case "token":
        patchTurn(id, (t) => ({ ...t, text: t.text + (f.delta || "") }));
        break;
      case "tool_start":
        patchTurn(id, (t) => {
          const last = t.tools[t.tools.length - 1];
          if (last && last.status === "running" && last.tool === f.tool
              && JSON.stringify(last.args) === JSON.stringify(f.args)) {
            const bumped = { ...last, count: (last.count || 1) + 1 };
            return { ...t, tools: [...t.tools.slice(0, -1), bumped] };
          }
          return { ...t, tools: [...t.tools, { tool: f.tool, args: f.args, status: "running", count: 1 }] };
        });
        break;
      case "tool_end":
        patchTurn(id, (t) => {
          const tools = t.tools.map((x) => ({ ...x }));
          const tc = [...tools].reverse().find((x) => x.tool === f.tool && x.status === "running");
          if (tc) tc.status = f.ok ? "done" : "error";
          return { ...t, tools };
        });
        break;
      case "awaiting_confirm":
        patchTurn(id, (t) => ({
          ...t, awaiting: { action: f.action, description: f.description }, decided: false,
        }));
        osaPresence.setOsaState("idle"); // parked on the human, not thinking
        break;
      case "final":
        if (f.thread_id) setThread(f.thread_id); // authoritative frame reaffirms the thread
        finishTurn(id, f);
        break;
      case "error":
        failTurn(id, f.error);
        break;
      default:
        break;
    }
  };

  // Open one WS session for a turn (or a resume). Returns null when a socket
  // can't even be constructed — the caller falls back to POST.
  const openSocket = (id, firstFrame) => {
    let ws;
    try { ws = new WebSocket(sidecarWsUrl("/api/osa/ws/chat")); }
    catch { return null; }
    wsRef.current = ws;
    let gotFrame = false;
    ws.onopen = () => ws.send(JSON.stringify(firstFrame));
    ws.onmessage = (ev) => {
      gotFrame = true;
      try { handleFrame(id, JSON.parse(ev.data)); } catch { /* malformed frame */ }
    };
    ws.onerror = () => { /* onclose decides the fallback */ };
    ws.onclose = () => {
      if (wsRef.current === ws) wsRef.current = null;
      // Connection never produced a frame → sidecar WS unreachable; a NEW
      // turn falls back to the sync POST route (a resume has no fallback —
      // the interrupt stays parked and the buttons can be pressed again).
      if (!gotFrame && firstFrame.message) sendViaPost(id, firstFrame.message);
    };
    return ws;
  };

  const send = () => {
    const text = input.trim();
    if (!text || sending || !ready) return;
    const id = ++idRef.current;
    setTurns((prev) => [...prev, {
      id, user: text, text: "", tools: [], route: null, model: null,
      status: "running", ts: Date.now(),
    }]);
    setInput("");
    setSending(true);
    // Phase 14c: drive the shared reactor orb. "thinking" while OSA works;
    // "speaking" (with the reply as lastLine) on success; "idle" on error.
    osaPresence.setOsaState("thinking");
    if (!openSocket(id, { message: text, thread_id: threadRef.current })) {
      sendViaPost(id, text); // no WebSocket in this environment
    }
  };

  // Allow/Deny resume for a parked interrupt. Uses the live socket when it's
  // still open; otherwise a fresh socket resumes the checkpointed interrupt.
  const resume = (id, decision) => {
    patchTurn(id, (t) => ({ ...t, decided: true }));
    osaPresence.setOsaState("thinking");
    const ws = wsRef.current;
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ resume: decision }));
    } else {
      openSocket(id, { resume: decision, thread_id: threadRef.current });
    }
  };

  // Voice-IN (2026-07-08): one push-to-talk turn. The sidecar owns the whole
  // audio path — captures the mic, transcribes, runs the SAME /api/osa/chat
  // turn (sticky server-side voice thread), and speaks the reply itself
  // (_maybe_speak_reply). Here we only render captions: transcript + reply.
  const pushToTalk = () => {
    if (ptt || sending || !ready) return;
    setPtt(true);
    osaPresence.setOsaState("thinking");
    post("/api/osa/voice/ptt", {})
      .then((d) => {
        // The sidecar also publishes this spoken turn to the /ws/agui bus.
        // Register its turn_id so the live subscription won't append a second
        // copy, then render the caption synchronously (authoritative + works
        // even if the bus socket is momentarily down).
        const id = ++idRef.current;
        if (d.turn_id) voiceTurnsRef.current.set(d.turn_id, id);
        setTurns((prev) => [...prev, {
          id, user: d.transcript || "", text: d.reply || "",
          tools: [], route: null, model: null, status: "completed", ts: Date.now(),
          voice: true,
        }]);
        osaPresence.speak(d.reply || "");
      })
      .catch((e) => {
        const id = ++idRef.current;
        setTurns((prev) => [...prev, {
          id, user: "\u{1F3A4}", text: "", tools: [], route: null, model: null,
          status: "failed", error: String(e.message || e), ts: Date.now(),
        }]);
        osaPresence.setOsaState("idle");
      })
      .finally(() => setPtt(false));
  };

  // Wake toggle (2026-07-08): explicit per-session opt-in to the always-
  // listening loop. While on, the mic button yields to the wake loop (the
  // sidecar refuses PTT — the loop owns the mic); wake turns are spoken but
  // not captioned here (they live on the sticky server-side voice thread).
  const toggleWake = () => {
    const next = !wakeOn;
    setWakeOn(next); // optimistic; reverted on failure
    post("/api/osa/voice/wake", { enabled: next })
      .then((s) => setWakeOn(Boolean(s?.wake_active)))
      .catch(() => setWakeOn(!next));
  };

  const newChat = () => {
    if (sending) return;
    try { wsRef.current?.close(); } catch { /* already closed */ }
    setThread(null);
    setTurns([]);
  };

  const copyText = (text) => {
    try { navigator.clipboard?.writeText(text); } catch { /* clipboard blocked */ }
  };

  const fmtTs = (ts) =>
    new Date(ts).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });

  const onKey = (e) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); }
  };

  // 2026-07-07: the old agent-bar (active model + Ollama badges + soul label)
  // is GONE — it showed the legacy governor-era llm.active_model(), NOT the
  // OSA pin, and confused everyone next to the rail orb's truthful brain line.
  // The rail orb (OSAOrb ← /api/osa/state poll) is the ONE brain display.
  // /api/osa/state is still loaded here solely for the `ready` input gate.
  return (
    <div className="agent-view">
      <div className="agent-scroll" ref={scrollRef}>
        {/* ToolBox approval inline in the chat: exact text + Approve/Deny; a typed
            or spoken yes/no below also answers it (sidecar parse_yes_no). */}
        {osaPresence.toolbox && (
          <ToolboxApprovalList items={osaPresence.toolbox.approvals} notice={osaPresence.toolbox.notice}
            onAnswer={osaPresence.toolbox.answer} onPresented={osaPresence.toolbox.presented} />
        )}
        {turns.length === 0 && (
          <Empty msg="Ask OSA to run the machine — e.g. “how’s my memory?”" />
        )}
        {turns.map((t) => (
          <div className="agent-turn" key={t.id}>
            {t.user && (
              <div className="agent-msg user">
                <div className="bubble">
                  {t.voice && (
                    <span className="voice-mic" data-testid="voice-mic" title="Spoken" aria-label="spoken">{"\u{1F3A4}"} </span>
                  )}
                  {t.user}
                </div>
              </div>
            )}
            {t.tools.length > 0 && (
              <div className="agent-trace">
                {t.tools.map((tc, i) => (
                  <span className={`trace-chip ${tc.status || "done"}`} key={i}
                    title={tc.args ? JSON.stringify(tc.args) : undefined}>
                    <span className="trace-dot" />{tc.tool}{tc.count > 1 ? ` ×${tc.count}` : ""}
                  </span>
                ))}
              </div>
            )}
            <div className="agent-msg assistant">
              <div className="bubble">
                {t.text || (t.status === "running" && !t.awaiting ? <span className="typing">thinking…</span> : "")}
                {t.status === "failed" && <span className="agent-err">error: {t.error}</span>}
              </div>
              {t.awaiting && t.status === "running" && (
                <div className="agent-confirm" data-testid="agent-confirm">
                  <span className="confirm-desc">Needs your OK: {t.awaiting.description}</span>
                  <button className="btn approve" disabled={t.decided}
                    onClick={() => resume(t.id, "approve")}>✓ Allow</button>
                  <button className="btn deny" disabled={t.decided}
                    onClick={() => resume(t.id, "deny")}>✕ Deny</button>
                </div>
              )}
              {t.status === "completed" && (
                <div className="agent-meta">
                  {t.route && (
                    <span className={`agent-badge ${t.route === "local" ? "local" : "cloud"}`}>
                      {t.route === "local" ? "● local" : "☁ cloud"}
                    </span>
                  )}
                  {t.model ? ` ${t.model}` : ""}
                  {t.ts ? <span className="agent-time">{fmtTs(t.ts)}</span> : null}
                  {t.restored ? <span className="agent-time">restored</span> : null}
                  {t.text && (
                    <button className="copy-btn" title="Copy reply"
                      onClick={() => copyText(t.text)}>⧉ copy</button>
                  )}
                </div>
              )}
            </div>
          </div>
        ))}
      </div>

      <div className="agent-input">
        <textarea
          rows={2}
          placeholder="Message OSA…  (Enter to send, Shift+Enter for newline)"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={onKey}
          disabled={!ready}
        />
        <button className="btn new-chat-btn" onClick={newChat} disabled={sending}
          title="Start a fresh durable thread (the old one stays in the checkpointer)">
          ⊕ New chat
        </button>
        {voiceIn && (
          <button
            className="btn mic-btn"
            data-testid="mic-btn"
            disabled={ptt || sending || !ready || wakeOn}
            onClick={pushToTalk}
            title={wakeOn
              ? "Wake listening is on — just say the wake word"
              : "Push to talk — click, speak, OSA replies aloud"}
          >
            {ptt ? "● listening…" : "\u{1F3A4}"}
          </button>
        )}
        {voiceIn && (
          <button
            className={`btn wake-btn${wakeOn ? " approve" : ""}`}
            data-testid="wake-btn"
            disabled={!ready}
            onClick={toggleWake}
            title='Always-listening wake mode ("Hey Osa") — session-only, off at every restart'
          >
            {wakeOn ? "\u{1F399} wake: on" : "\u{1F399} wake: off"}
          </button>
        )}
        <button
          className="btn approve send-btn"
          disabled={!input.trim() || sending || !ready}
          onClick={send}
        >
          Send
        </button>
      </div>
    </div>
  );
}


// Dashboard registry (FR-46) — single source of truth for the nav + native menu.
// Order locked 2026-06-14: SysOps, Workflows, the four placeholders, then Agent
// (⌘7). Agent is appended last so the ⌘1–6 bindings stay stable.
// Phase 9: Settings added as full-page view.
const VIEWS = [
  { id: "sysops", label: "SysOps", component: SysOpsView, badge: "approvals" },
  { id: "workflows", label: "Workflows", component: WorkflowsWorkspace },
  { id: "web-news", label: "Web News", component: WebNewsView },

  { id: "scripts", label: "Scripts", component: ScriptsExplorer },
  { id: "zsh-config", label: "Zsh Config Editor", placeholder: true,
    purpose: "Edit and version your zsh configuration with safe rollbacks." },
  { id: "brain-scanner", label: "Brain Scanner", component: BrainScannerView },  // Phase 16 (was the FR-50 "obsidian" placeholder)
  { id: "projects", label: "Projects", component: ProjectsView },  // Phase 13d (⌘8 — appended after ⌘1–7 so existing bindings stay stable)
  { id: "hub-api", label: "Hub API", component: HubApiExplorer },
  { id: "settings", label: "Settings", component: SettingsView },
  { id: "agent", label: "Agent", component: AgentView, badge: "approvals" },
  { id: "repos", label: "Repos", component: ReposView },  // Repos view (repo-status via ToolBox) — appended last (⌘9) so existing bindings stay stable
];

const VIEW_KEY = "agentic-os.activeView";

// Hidden reveal for the Self-Diagnostics dashboard (Phase 12): an invisible
// hit-target pinned to the very bottom-right corner. Triple-tap within 700ms
// opens the overlay. Deliberately undiscoverable — not in the nav or menu.
function CornerReveal({ onReveal }) {
  const taps = useRef([]);
  const handle = () => {
    const now = Date.now();
    taps.current = [...taps.current, now].filter((t) => now - t < 700);
    if (taps.current.length >= 3) {
      taps.current = [];
      onReveal();
    }
  };
  return (
    <div
      onClick={handle}
      aria-hidden="true"
      style={{ position: "fixed", right: 0, bottom: 0, width: 26, height: 26, zIndex: 8000 }}
    />
  );
}

// ================================================================ shell
export default function App() {
  const [workflows, setWorkflows] = useState([]);
  const [approvals, setApprovals] = useState([]);
  const [feed, setFeed] = useState([]);
  const [agentTurns, setAgentTurns] = useState([]);
  const agentAcc = useRef({ byId: {}, list: [] });
  const [connected, setConnected] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);
  const [view, setView] = useState(() => {
    let saved = localStorage.getItem(VIEW_KEY);
    if (saved === "dashboard") saved = "sysops";      // FR-47 migration (old dashboard → sysops)
    if (saved === "events") saved = "workflows";      // Events merged into Workflows dashboard
    if (saved === "tool-viz") saved = "workflows";    // Run Visualizer merged into Workflows workspace
    if (saved === "config") saved = "scripts";        // Phase 2 migration: old config → scripts tabs
    if (saved === "obsidian") saved = "brain-scanner"; // Phase 16 migration: placeholder id → Brain Scanner
    return VIEWS.some((v) => v.id === saved) ? saved : "sysops";
  });

  // Phase 14c: shared OSA presence state for the reactor orb. AgentView drives
  // it via OSAContext (thinking on send, speaking on reply). speak() shows the
  // reply (trimmed to ~90 chars) then falls back to idle after ~3s.
  const [osaState, setOsaStateRaw] = useState("idle");
  // 14f: orb state drivers beyond chat. Active LangGraph runs (any run_id on
  // the AG-UI stream) hold "thinking"; pending approvals raise "alert";
  // window.__osaSetState("alert"|null) is a dev/preview override (same
  // global-hook pattern as __agenticOsSetView).
  const osaRunsRef = useRef(new Set());
  const [osaActiveRuns, setOsaActiveRuns] = useState(0);
  const [osaManualState, setOsaManualState] = useState(null);
  // Announcement alert (2026-07-09, OSAORB_IDEAS #1): a proactive ANNOUNCED
  // event flashes the orb `alert` for a few seconds, then decays back on its
  // own — unlike the approvals alert (which persists until the queue clears),
  // an announcement is a momentary "look here". The timer is cleared on
  // unmount and re-armed on each new announcement.
  const [osaAnnounceAlert, setOsaAnnounceAlert] = useState(false);
  const osaAnnounceTimer = useRef(null);
  const [osaLastLine, setOsaLastLine] = useState("");
  const osaSpeakTimer = useRef(null);
  const setOsaState = useCallback((s) => {
    if (osaSpeakTimer.current) { clearTimeout(osaSpeakTimer.current); osaSpeakTimer.current = null; }
    setOsaStateRaw(s);
  }, []);
  // Shared caption trim (~90 chars) — used by speak() and by silent proactive
  // messages (14e) that update the caption without the speaking animation.
  const setOsaCaption = useCallback((line) => {
    const trimmed = (line || "").trim();
    setOsaLastLine(trimmed.length > 90 ? `${trimmed.slice(0, 89)}…` : trimmed);
  }, []);
  const speak = useCallback((line) => {
    if (osaSpeakTimer.current) clearTimeout(osaSpeakTimer.current);
    setOsaCaption(line);
    setOsaStateRaw("speaking");
    osaSpeakTimer.current = setTimeout(() => {
      setOsaStateRaw("idle");
      osaSpeakTimer.current = null;
    }, 3000);
  }, [setOsaCaption]);
  useEffect(() => () => { if (osaSpeakTimer.current) clearTimeout(osaSpeakTimer.current); }, []);
  // 14e: the events bridge skips polling while a chat turn is in flight
  // (osaState "thinking" — AgentView sets it on send).
  const osaBusyRef = useRef(false);
  useEffect(() => { osaBusyRef.current = osaState === "thinking"; }, [osaState]);
  // Presence greeting (2026-07-09) — greet on launch AND on RETURN after being
  // away past the threshold, so quick alt-tabs don't retrigger. The sidecar
  // picks the time-of-day line, folds in the pending count, and speaks it; we
  // just caption it via speak(). The server de-dupes identical audio, so a dev
  // StrictMode double-mount can't double-speak. The approvals count is read
  // from a ref so this effect runs once (stable speak()), not per approval.
  const osaAwayRef = useRef(0);
  const osaApprovalsRef = useRef(0);
  useEffect(() => { osaApprovalsRef.current = approvals.length; }, [approvals.length]);
  useEffect(() => {
    const AWAY_MS = 3 * 60_000;
    const greet = () =>
      post("/api/osa/greeting", { pending: osaApprovalsRef.current })
        .then((d) => d?.text && speak(d.text))
        .catch(() => { /* sidecar down — no greeting */ });
    const onVis = () => {
      if (document.hidden) { osaAwayRef.current = Date.now(); return; }
      if (Date.now() - osaAwayRef.current >= AWAY_MS) greet();
    };
    greet(); // launch greeting
    document.addEventListener("visibilitychange", onVis);
    window.addEventListener("focus", onVis);
    return () => {
      document.removeEventListener("visibilitychange", onVis);
      window.removeEventListener("focus", onVis);
    };
  }, [speak]);
  // 14e follow-on (OSA rail): accumulate proactive messages from the SAME
  // bridge poll (onMessages) for the rail's feed — no second /api/osa/events
  // poll. Bounded here so app-level state can't grow without limit; the rail
  // re-bounds/re-orders for display.
  const [osaEvents, setOsaEvents] = useState([]);
  const recordOsaEvents = useCallback((msgs) => {
    // Dedupe by id — an on-demand briefing is recorded directly AND could
    // race the bridge poll; ids are the ring buffer's monotonic ints.
    setOsaEvents((prev) => {
      const seen = new Set(prev.map((m) => m.id));
      const fresh = msgs.filter((m) => !seen.has(m.id));
      return fresh.length ? [...prev, ...fresh].slice(-20) : prev;
    });
  }, []);
  // Brief-me-now (rail button): POST /api/osa/briefing, speak the reply
  // immediately, and advance the shared bridge cursor past the new entry so
  // the 12s poll doesn't re-speak it.
  const osaCursorRef = useRef(null);
  const requestBriefing = useCallback(async () => {
    const d = await post("/api/osa/briefing", {});
    if (!d || !d.text) return;
    recordOsaEvents([d]);
    if (typeof d.id === "number" && (osaCursorRef.current == null || d.id > osaCursorRef.current)) {
      osaCursorRef.current = d.id;
    }
    speak(d.text);
  }, [recordOsaEvents, speak]);
  // Orb alert (2026-07-09, OSAORB_IDEAS #1): flash `alert` for ANNOUNCE_ALERT_MS
  // when a proactive announcement lands, then decay. Re-arming restarts the
  // window (a fresh announcement keeps the orb lit). Stable identity so the
  // events bridge effect doesn't re-subscribe.
  const ANNOUNCE_ALERT_MS = 12_000;
  const flashAnnounceAlert = useCallback(() => {
    setOsaAnnounceAlert(true);
    if (osaAnnounceTimer.current) clearTimeout(osaAnnounceTimer.current);
    osaAnnounceTimer.current = setTimeout(() => {
      setOsaAnnounceAlert(false);
      osaAnnounceTimer.current = null;
    }, ANNOUNCE_ALERT_MS);
  }, []);
  useEffect(() => () => { if (osaAnnounceTimer.current) clearTimeout(osaAnnounceTimer.current); }, []);
  // 14f: stale-run guard — a dropped AG-UI socket strands run ids in the set
  // (their FINISHED never arrives), so clear on disconnect.
  useEffect(() => {
    if (!connected) { osaRunsRef.current.clear(); setOsaActiveRuns(0); }
  }, [connected]);

  // 14f: dev/preview override, mirroring the __agenticOsSetView bridge.
  useEffect(() => {
    window.__osaSetState = (s) =>
      setOsaManualState(
        ["idle", "thinking", "speaking", "listening", "alert"].includes(s) ? s : null
      );
    return () => { delete window.__osaSetState; };
  }, []);

  // 14f + orb-alert (2026-07-09): the state the orb actually shows. Priority —
  // manual override, then ALERT (pending approvals OR a fresh proactive
  // announcement's decaying flash), then chat-driven thinking/speaking, then
  // any active workflow run (thinking), else idle. Announcements now raise the
  // orb (OSAORB_IDEAS #1) instead of only landing in the rail feed — the
  // approvals alert persists until the queue clears; the announcement alert
  // decays on its own (flashAnnounceAlert).
  const osaEffectiveState =
    osaManualState ??
    (approvals.length > 0 || osaAnnounceAlert
      ? "alert"
      : osaState !== "idle"
        ? osaState
        : osaActiveRuns > 0
          ? "thinking"
          : "idle");

  // ToolBox approval channel: one shared poll for the rail, the Agent chat and
  // the nav badge; bus events (TOOLBOX_APPROVAL*) force an immediate re-fetch.
  const [toolboxKey, setToolboxKey] = useState(0);
  const toolbox = useToolboxApprovals({ refreshKey: toolboxKey });
  const osaCtx = useMemo(
    () => ({ state: osaState, lastLine: osaLastLine, events: osaEvents, toolbox, setOsaState, speak }),
    [osaState, osaLastLine, osaEvents, toolbox, setOsaState, speak]
  );

  // Phase 12: hidden self-diagnostics overlay. Revealed by the corner gesture
  // (CornerReveal) or the `#diag` URL-hash escape hatch when the gesture misfires.
  const [showDiag, setShowDiag] = useState(false);
  useEffect(() => {
    const check = () => { if (window.location.hash === "#diag") setShowDiag(true); };
    check();
    window.addEventListener("hashchange", check);
    return () => window.removeEventListener("hashchange", check);
  }, []);
  const closeDiag = useCallback(() => {
    setShowDiag(false);
    if (window.location.hash === "#diag") {
      history.replaceState(null, "", window.location.pathname + window.location.search);
    }
  }, []);

  // Approvals: fast when sidecar is down; immediate re-fetch on WS approval events.
  const [approvalKey, setApprovalKey] = useState(0);
  const approvalsData = usePoll("/api/approvals", 15_000, 2_000, approvalKey);
  useEffect(() => {
    if (approvalsData?.approvals) setApprovals(approvalsData.approvals);
  }, [approvalsData]);

  // Workflows: change slowly (WS events drive real-time); fast recovery when down.
  const workflowsData = usePoll("/api/workflows", 30_000, 2_000);
  useEffect(() => {
    if (workflowsData?.workflows) setWorkflows(workflowsData.workflows);
  }, [workflowsData]);

  useEffect(() => {
    const stop = connectAgui((evt) => {
      setFeed((f) => [...f.slice(-200), evt]);
      // Persist the agent chat log independently of the capped feed.
      if (foldAgentEvent(agentAcc.current, evt)) {
        setAgentTurns(agentAcc.current.list.slice());
      }
      if (evt.type === "APPROVAL_REQUIRED" || evt.type === "APPROVAL_RESOLVED")
        setApprovalKey((k) => k + 1);           // immediate re-fetch
      if (evt.type === "TOOLBOX_APPROVAL" || evt.type === "TOOLBOX_APPROVAL_CONFIRMING"
          || evt.type === "TOOLBOX_APPROVAL_RESOLVED")
        setToolboxKey((k) => k + 1);
      if (evt.type === "RUN_STARTED" && evt.run_id) {
        osaRunsRef.current.add(evt.run_id);          // 14f: run underway
        setOsaActiveRuns(osaRunsRef.current.size);
      }
      if (evt.type === "RUN_FINISHED" || evt.type === "RUN_ERROR") {
        if (evt.run_id) {
          osaRunsRef.current.delete(evt.run_id);     // 14f: run settled
          setOsaActiveRuns(osaRunsRef.current.size);
        }
        setRefreshKey((k) => k + 1);
      }
    }, setConnected);
    return stop;
  }, []);

  useEffect(() => {
    localStorage.setItem(VIEW_KEY, view);
  }, [view]);

  // Expose global hook so the native menu bar (lib.rs) can switch views
  useEffect(() => {
    window.__agenticOsSetView = (viewId) => {
      if (VIEWS.some((v) => v.id === viewId)) setView(viewId);
    };
    return () => { delete window.__agenticOsSetView; };
  }, []);

  // FR-60: apply the persisted theme on boot + expose the native-menu switch
  // bridge (View ▸ Theme in lib.rs), mirroring __agenticOsSetView above.
  useEffect(() => {
    applyTheme(loadTheme());
    // Apply locally AND broadcast so the HUD window (and any other) re-skins
    // live — keeps the HUD on the theme last set in the app (FR-60).
    window.__agenticOsSetTheme = (key) => {
      applyTheme(key);
      emit("theme-changed", key).catch(() => {});
    };
    return () => { delete window.__agenticOsSetTheme; };
  }, []);

  // FR-63: the HUD nav drives the (re-shown) main window via a Tauri event.
  useEffect(() => {
    const un = listen("goto-view", (e) => {
      const id = e.payload;
      if (typeof id === "string" && VIEWS.some((v) => v.id === id)) setView(id);
    });
    return () => { un.then((f) => f()).catch(() => {}); };
  }, []);

  // FR-63: collapse to the HUD — drop it where the sidebar was (the main
  // window's content top-left), then hide main so the sidebar appears to stay.
  const minimizeToHud = async () => {
    try {
      const main = getCurrentWindow();
      const hud = await WebviewWindow.getByLabel("hud");
      if (hud) {
        try { await hud.setPosition(await main.innerPosition()); } catch { /* positioning best-effort */ }
        await hud.show();
        await hud.setFocus();
      }
      await main.hide();
    } catch { /* not running under Tauri (browser dev) */ }
  };

  const runWorkflow = (name) => post(`/api/workflows/${name}/run`).catch(() => {});
  const decide = (id, decision) =>
    post(`/api/approvals/${id}`, { decision }).then(loadApprovals).catch(() => {});

  // Phase 2: Diagnostics panel polling (2s normal, 1s when down)
  const systemHealthData = usePoll("/api/panels/system", 2000, 1000);

  const active = VIEWS.find((v) => v.id === view) || VIEWS[0];
  const ActiveView = active.component;
  const ctx = { workflows, approvals, feed, agentTurns, refreshKey, runWorkflow, decide };

  return (
    <OSAContext.Provider value={osaCtx}>
    {/* Phase 14e: proactive events → orb speech/caption + rail feed — ONE
        shared poll (renders nothing) */}
    <OSAEventsBridge speak={speak} onLine={setOsaCaption} onMessages={recordOsaEvents} busyRef={osaBusyRef} cursorRef={osaCursorRef} onAnnounced={flashAnnounceAlert} />
    <div className="shell">
      {/* FR-36: sidebar is navigation only */}
      <aside className="sidebar">
        <div className="brand">OSA<small>agentic os · v{pkg.version}</small></div>
        <nav className="nav">
          {VIEWS.map((v) => (
            <button
              key={v.id}
              className={`nav-item${v.id === active.id ? " active" : ""}`}
              onClick={() => setView(v.id)}
            >
              {v.label}
              {v.badge === "approvals" && approvals.length + toolbox.approvals.length > 0 && (
                <span className="nav-badge">{approvals.length + toolbox.approvals.length}</span>
              )}
            </button>
          ))}
        </nav>

        {/* Phase 2: Diagnostics sidebar panel */}
        <div className="sidebar-diagnostics">
          <DiagnosticsPanel data={systemHealthData} />
        </div>

        <div className="spacer" />
        <button className="hud-btn" onClick={minimizeToHud} title="Hide the app and float a compact always-on-top HUD">
          ⤡ Minimize to HUD
        </button>
        <div className="conn">
          <span className={`dot ${connected ? "on" : "err"}`} />
          sidecar {connected ? "connected" : "disconnected"} · :5130
        </div>
      </aside>

      <main className="main">
        <div className="topbar">
          <span className="title">{active.label}</span>
          <span className="metric">approvals pending <b>{approvals.length + toolbox.approvals.length}</b></span>
        </div>
        {active.placeholder
          ? <ComingSoon dashboard={active} />
          : <ErrorBoundary key={active.id} label={active.label}>
              <ActiveView ctx={ctx} />
            </ErrorBoundary>}
        <div className="statusbar">
          <span>AG-UI {connected ? "● live" : "○ reconnecting"}</span>
          <span>events {feed.length}</span>
        </div>
      </main>

      {/* 14e follow-on: OSA right rail — reactor orb + caption + proactive
          feed, on EVERY view including Agent (replaces the 14c floating orb
          and its "hide on Agent" rule). Fixed 220px; hides itself below
          ~900px via its own media query. */}
      <OSARail
        state={osaEffectiveState}
        lastLine={osaLastLine}
        events={osaEvents}
        onOpen={() => setView("agent")}
        onBrief={requestBriefing}
        toolbox={view === "agent" ? null : toolbox}  /* on Agent the card is inline in the chat */
      />

      {/* Phase 12: hidden self-diagnostics — corner gesture reveal + overlay */}
      <CornerReveal onReveal={() => setShowDiag(true)} />
      {showDiag && <SelfDiagnosticsView onClose={closeDiag} />}
    </div>
    </OSAContext.Provider>
  );
}
