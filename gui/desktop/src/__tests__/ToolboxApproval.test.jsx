import { describe, it, expect, vi, afterEach, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor, act } from "@testing-library/react";
import ToolboxApprovalCard, { ToolboxApprovalList, fmtCountdown } from "../components/ToolboxApprovalCard";
import { useToolboxApprovals } from "../hooks/useToolboxApprovals";
import OSARail from "../components/OSARail";
import { AgentView, OSAContext } from "../App";

// ToolBox approval card + hook + rail wiring (2026-12-06). The GUI never sees
// or sends a text_hash; the sidecar answers with its stored one.

const NOW = 1_000_000 * 1000; // ms
const A = {
  id: "A1", app: "agenticos", server: "osa-system", tool: "contacts.add",
  message: "Add contact <b>Bob</b> <bob@example.com>?\nTo: bob@example.com",
  deadline: 1_000_000 + 31, grantable: true,
};

describe("fmtCountdown", () => {
  it("formats m:ss and clamps at zero", () => {
    expect(fmtCountdown(1_000_000 + 31, NOW)).toBe("0:31");
    expect(fmtCountdown(1_000_000 + 75, NOW)).toBe("1:15");
    expect(fmtCountdown(1_000_000 - 5, NOW)).toBe("0:00");
  });
});

describe("ToolboxApprovalCard", () => {
  it("shows server · tool, the exact text as text (not HTML), and a countdown", () => {
    render(<ToolboxApprovalCard approval={A} now={NOW} onAnswer={vi.fn()} onPresented={vi.fn()} />);
    expect(screen.getByText("osa-system · contacts.add")).toBeTruthy();
    const pre = screen.getByTestId("tbx-text");
    expect(pre.textContent).toBe(A.message);          // literal "<b>Bob</b>", not bold
    expect(pre.querySelector("b")).toBeNull();
    expect(screen.getByTestId("tbx-count").textContent).toBe("0:31");
  });

  it("calls onPresented exactly once, on mount", () => {
    const onPresented = vi.fn();
    const { rerender } = render(<ToolboxApprovalCard approval={A} now={NOW} onAnswer={vi.fn()} onPresented={onPresented} />);
    rerender(<ToolboxApprovalCard approval={{ ...A, deadline: A.deadline + 20 }} now={NOW} onAnswer={vi.fn()} onPresented={onPresented} />);
    expect(onPresented).toHaveBeenCalledTimes(1);
    expect(onPresented).toHaveBeenCalledWith("A1");
  });

  it("Approve / Deny / allow 5 / allow 10 call onAnswer correctly", async () => {
    const onAnswer = vi.fn().mockResolvedValue({});
    render(<ToolboxApprovalCard approval={A} now={NOW} onAnswer={onAnswer} onPresented={vi.fn()} />);
    fireEvent.click(screen.getByText("Approve"));
    await waitFor(() => expect(onAnswer).toHaveBeenLastCalledWith("A1", "approve", undefined));
    fireEvent.click(screen.getByText("Deny"));
    await waitFor(() => expect(onAnswer).toHaveBeenLastCalledWith("A1", "deny", undefined));
    fireEvent.click(screen.getByText("5 min"));
    await waitFor(() => expect(onAnswer).toHaveBeenLastCalledWith("A1", "approve", 5));
    fireEvent.click(screen.getByText("10 min"));
    await waitFor(() => expect(onAnswer).toHaveBeenLastCalledWith("A1", "approve", 10));
  });

  it("an ambiguous approval shows the server and 'one of N concurrent calls', never an empty tool", () => {
    const amb = { ...A, tool: "", ambiguous: 3, grantable: true };
    const { container } = render(<ToolboxApprovalCard approval={amb} now={NOW} onAnswer={vi.fn()} onPresented={vi.fn()} />);
    expect(screen.getByText("osa-system (one of 3 concurrent calls)")).toBeTruthy();
    expect(container.textContent).not.toMatch(/undefined|osa-system ·/);
    expect(screen.getByTestId("tbx-card").getAttribute("aria-label")).toBe("Approval: osa-system (one of 3 concurrent calls)");
    // no grant even though the record said grantable
    expect(screen.queryByText("5 min")).toBeNull();
    expect(screen.queryByText("10 min")).toBeNull();
    expect(screen.getByText("Approve")).toBeTruthy();
  });

  it("an empty tool without ambiguity shows just the server and offers no grant", () => {
    render(<ToolboxApprovalCard approval={{ ...A, tool: "" }} now={NOW} onAnswer={vi.fn()} onPresented={vi.fn()} />);
    expect(screen.getByText("osa-system")).toBeTruthy();
    expect(screen.queryByText("5 min")).toBeNull();
  });

  it("hides the allow-for-N-minutes choice when not grantable", () => {
    render(<ToolboxApprovalCard approval={{ ...A, grantable: false }} now={NOW} onAnswer={vi.fn()} onPresented={vi.fn()} />);
    expect(screen.queryByText("5 min")).toBeNull();
  });

  it("disables the buttons once expired", () => {
    render(<ToolboxApprovalCard approval={{ ...A, deadline: 1_000_000 - 1 }} now={NOW} onAnswer={vi.fn()} onPresented={vi.fn()} />);
    expect(screen.getByTestId("tbx-count").textContent).toBe("expired");
    expect(screen.getByText("Approve").disabled).toBe(true);
    expect(screen.getByText("Deny").disabled).toBe(true);
  });

  it("uses only theme tokens that exist", () => {
    render(<ToolboxApprovalCard approval={A} now={NOW} onAnswer={vi.fn()} onPresented={vi.fn()} />);
    const css = document.querySelector("style").textContent;
    const allowed = new Set(["--accent", "--bg-panel", "--bg-inset", "--border-soft", "--text", "--text-dim",
      "--red", "--yellow", "--mono", "--radius", "--radius-sm", "--glow"]);
    for (const m of css.matchAll(/var\((--[a-z0-9-]+)/g)) expect(allowed.has(m[1])).toBe(true);
  });
});

describe("ToolboxApprovalList", () => {
  it("renders nothing when empty and no notice", () => {
    const { container } = render(<ToolboxApprovalList items={[]} notice={null} />);
    expect(container.firstChild).toBeNull();
  });
  it("shows the outcome sentence", () => {
    render(<ToolboxApprovalList items={[]} notice="Too late: it was declined." />);
    expect(screen.getByTestId("tbx-notice").textContent).toBe("Too late: it was declined.");
  });
});

function Probe({ onReady, refreshKey }) {
  const t = useToolboxApprovals({ pollMs: 60_000, refreshKey });
  onReady(t);
  return <ToolboxApprovalList items={t.approvals} notice={t.notice} onAnswer={t.answer} onPresented={t.presented} />;
}

describe("useToolboxApprovals", () => {
  let list, calls;
  beforeEach(() => {
    list = [A];
    calls = [];
    global.fetch = vi.fn((url, opts) => {
      calls.push([url, opts?.method, opts?.body]);
      if (url.includes("/presented")) return Promise.resolve({ ok: true, json: () => Promise.resolve({ ok: true }) });
      if (opts?.method === "POST")
        return Promise.resolve({ ok: true, json: () => Promise.resolve(globalThis.__answer) });
      return Promise.resolve({ ok: true, json: () => Promise.resolve({ approvals: list, status: { configured: true } }) });
    });
  });
  afterEach(() => { delete global.fetch; delete globalThis.__answer; vi.restoreAllMocks(); });

  it("lists, tells the sidecar it was presented, and never sends a hash", async () => {
    globalThis.__answer = { ok: true, outcome: "approved", text: "Approved." };
    let api;
    render(<Probe onReady={(t) => { api = t; }} />);
    await screen.findByTestId("tbx-card");
    await waitFor(() => expect(calls.some((c) => c[0].endsWith("/api/toolbox/approvals/A1/presented"))).toBe(true));
    await act(async () => { await api.answer("A1", "approve", 5); });
    const post = calls.find((c) => c[1] === "POST" && !c[0].includes("presented"));
    expect(JSON.parse(post[2])).toEqual({ decision: "approve", grant_minutes: 5 });
    expect(post[2]).not.toMatch(/hash/);
    await waitFor(() => expect(screen.queryByTestId("tbx-card")).toBeNull());
    expect(screen.getByTestId("tbx-notice").textContent).toBe("Approved.");
  });

  it("too_late and conflict close the card and show their sentence", async () => {
    let api;
    render(<Probe onReady={(t) => { api = t; }} />);
    await screen.findByTestId("tbx-card");
    globalThis.__answer = { ok: false, outcome: "too_late", text: "Too late: it was declined." };
    await act(async () => { await api.answer("A1", "approve"); });
    await waitFor(() => expect(screen.queryByTestId("tbx-card")).toBeNull());
    expect(screen.getByTestId("tbx-notice").textContent).toBe("Too late: it was declined.");
  });

  it("a mismatch keeps the card so the person can look again", async () => {
    let api;
    render(<Probe onReady={(t) => { api = t; }} />);
    await screen.findByTestId("tbx-card");
    globalThis.__answer = { ok: false, outcome: "mismatch", text: "That approval changed; nothing was sent. Look at the card again." };
    await act(async () => { await api.answer("A1", "approve"); });
    expect(screen.getByTestId("tbx-card")).toBeTruthy();
    expect(screen.getByTestId("tbx-notice").textContent).toMatch(/changed/);
  });

  it("a 429 keeps the card and shows 'Too many requests — try again in N seconds'", async () => {
    let api;
    render(<Probe onReady={(t) => { api = t; }} />);
    await screen.findByTestId("tbx-card");
    globalThis.__answer = { ok: false, outcome: "busy", retry_after: 7, text: "Too many requests — try again in 7 seconds." };
    await act(async () => { await api.answer("A1", "approve"); });
    expect(screen.getByTestId("tbx-card")).toBeTruthy();                       // still pending
    expect(screen.getByTestId("tbx-notice").textContent).toBe("Too many requests — try again in 7 seconds.");
  });

  it("closes the card when another window answers (next poll / refresh)", async () => {
    const { rerender } = render(<Probe onReady={() => {}} refreshKey={0} />);
    await screen.findByTestId("tbx-card");
    list = [];
    rerender(<Probe onReady={() => {}} refreshKey={1} />);
    await waitFor(() => expect(screen.queryByTestId("tbx-card")).toBeNull());
  });

  it("sidecar down means no cards, no crash", async () => {
    global.fetch = vi.fn(() => Promise.reject(new Error("down")));
    render(<Probe onReady={() => {}} />);
    await act(async () => {});
    expect(screen.queryByTestId("tbx-card")).toBeNull();
  });
});

describe("OSARail with a ToolBox approval", () => {
  beforeEach(() => {
    global.fetch = vi.fn(() => Promise.resolve({ ok: true, json: () => Promise.resolve({ ready: true }) }));
  });
  afterEach(() => { delete global.fetch; });
  const tb = (over = {}) => ({ approvals: [A], notice: null, answer: vi.fn(), presented: vi.fn(), ...over });

  it("shows the card in the rail", () => {
    render(<OSARail toolbox={tb()} />);
    expect(screen.getByTestId("rail-toolbox")).toBeTruthy();
    expect(screen.getByText("osa-system · contacts.add")).toBeTruthy();
  });
  it("has no approval section when nothing is open or no toolbox prop", () => {
    const { rerender } = render(<OSARail toolbox={tb({ approvals: [] })} />);
    expect(screen.queryByTestId("rail-toolbox")).toBeNull();
    rerender(<OSARail />);
    expect(screen.queryByTestId("rail-toolbox")).toBeNull();
  });
});

describe("Agent chat shows the approval inline", () => {
  afterEach(() => { delete global.fetch; });
  it("renders the card above the conversation and answers through the shared hook", async () => {
    global.fetch = vi.fn(() => Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({}) }));
    const answer = vi.fn().mockResolvedValue({});
    const toolbox = { approvals: [{ ...A, deadline: Date.now() / 1000 + 60 }], notice: null, answer, presented: vi.fn() };
    render(
      <OSAContext.Provider value={{ state: "idle", lastLine: "", events: [], toolbox, setOsaState: () => {}, speak: () => {} }}>
        <AgentView />
      </OSAContext.Provider>
    );
    expect(await screen.findByTestId("tbx-card")).toBeTruthy();
    fireEvent.click(screen.getByText("Deny"));
    await waitFor(() => expect(answer).toHaveBeenCalledWith("A1", "deny", undefined));
  });
});

describe("Touch ID confirming (2026-12-07)", () => {
  const C = { ...A, state: "confirming" };

  it("shows the warning badge, disables every button and hides the countdown", () => {
    render(<ToolboxApprovalCard approval={C} now={NOW} onAnswer={vi.fn()} onPresented={vi.fn()} />);
    expect(screen.getByTestId("tbx-confirming").textContent).toBe("Waiting for Touch ID…");
    expect(screen.queryByTestId("tbx-count")).toBeNull();
    for (const label of ["Approve", "Deny", "5 min", "10 min"]) expect(screen.getByText(label).disabled).toBe(true);
  });

  it("is not shown as expired when the deadline passes while waiting", () => {
    render(<ToolboxApprovalCard approval={{ ...C, deadline: 1_000_000 - 30 }} now={NOW} onAnswer={vi.fn()} onPresented={vi.fn()} />);
    expect(screen.getByTestId("tbx-confirming")).toBeTruthy();
    expect(screen.queryByText("expired")).toBeNull();
  });

  it("a pending card has no badge", () => {
    render(<ToolboxApprovalCard approval={A} now={NOW} onAnswer={vi.fn()} onPresented={vi.fn()} />);
    expect(screen.queryByTestId("tbx-confirming")).toBeNull();
  });
});

describe("useToolboxApprovals with Touch ID", () => {
  let polls;
  beforeEach(() => {
    polls = [{ approvals: [A], status: {}, closed: [] }];
    global.fetch = vi.fn((url, opts) => {
      if (opts?.method === "POST")
        return Promise.resolve({ ok: true, json: () => Promise.resolve(url.includes("presented") ? { ok: true } : globalThis.__answer) });
      return Promise.resolve({ ok: true, json: () => Promise.resolve(polls[0]) });
    });
  });
  afterEach(() => { delete global.fetch; delete globalThis.__answer; vi.restoreAllMocks(); });

  async function approveThenFinish(closed) {
    let api;
    const { rerender } = render(<Probe onReady={(t) => { api = t; }} refreshKey={0} />);
    await screen.findByTestId("tbx-card");
    globalThis.__answer = { ok: true, outcome: "confirming", text: "Waiting for Touch ID… Touch the sensor to confirm." };
    await act(async () => { await api.answer("A1", "approve"); });
    // The card stays, waiting.
    expect(screen.getByTestId("tbx-confirming")).toBeTruthy();
    expect(screen.getByText("Approve").disabled).toBe(true);
    // ToolBox resolves it: the next poll no longer lists the card.
    polls = [{ approvals: [], status: {}, closed }];
    rerender(<Probe onReady={(t) => { api = t; }} refreshKey={1} />);
    await waitFor(() => expect(screen.queryByTestId("tbx-card")).toBeNull());
  }

  it("approve -> Waiting for Touch ID… -> Approved.", async () => {
    await approveThenFinish([{ id: "A1", state: "approved", text: "Approved." }]);
    await waitFor(() => expect(screen.getByTestId("tbx-notice").textContent).toBe("Approved."));
  });

  it("approve -> Waiting for Touch ID… -> Touch ID cancelled — not run.", async () => {
    await approveThenFinish([{ id: "A1", state: "unconfirmed", reason: "touch_id_cancelled", text: "Touch ID cancelled — not run." }]);
    await waitFor(() => expect(screen.getByTestId("tbx-notice").textContent).toBe("Touch ID cancelled — not run."));
  });

  it("a dashboard-started confirming shows on the card from the poll", async () => {
    polls = [{ approvals: [{ ...A, state: "confirming" }], status: {}, closed: [] }];
    render(<Probe onReady={() => {}} />);
    expect(await screen.findByTestId("tbx-confirming")).toBeTruthy();
  });
});
