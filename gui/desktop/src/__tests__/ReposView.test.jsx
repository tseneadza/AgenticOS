/**
 * ReposView — Repos nav view (repo-status via ToolBox).
 *
 * Fixture is a trimmed, anonymised copy of the real repo-status
 * reports/latest.json shape (every field the view reads), plus the
 * `counts` block the sidecar adds. Fetch is stubbed per-path.
 *
 * Authored inline (test-author subagent not spawnable from this surface —
 * documented fallback, CLAUDE.md testing rule #5 / Cowork rule #4).
 */
import { describe, it, expect, vi, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor, within } from "@testing-library/react";
import ReposView, {
  branchTree, pushBadge, vsParent, githubUrl, tildePath, relTime, computeCounts, MANUAL_START_CMD,
} from "../components/ReposView";

const NOW = Math.floor(Date.now() / 1000);
const DAY = 86400;

const br = (o) => ({
  kind: "local", sha: "0".repeat(40), last_commit: NOW - 2 * DAY, last_subject: "subject",
  last_author: "Demo", is_default: false, is_current: false, worktree: null, upstream: null,
  push_state: "synced", ahead_remote: 0, behind_remote: 0, parent: "main", parent_source: "recorded",
  ahead_parent: 0, behind_parent: 0, created: null, created_source: "", merged_into_default: false,
  conflicts_with: [], idle_days: 2, level: "ok", flags: [], ...o,
});

const repo = (o) => ({
  remote_url: "", owner: "demo", category: "mine", default_branch: "main", current_branch: "main",
  detached: false, fetch_ok: true, fetch_error: "", modified: 0, staged: 0, untracked: 0, stashes: 0,
  in_progress: null, worktrees: [], last_activity: NOW - 2 * DAY, level: "ok", flags: [], error: "",
  branches: [], ...o,
});

const XSS = '<img src=x onerror="window.__pwned=1">';

const REPORT = {
  generated_at: NOW - 180, duration_s: 12.3, owners: ["demo"],
  config: { roots: ["~"], stale_days: 7, fetch: true, behind_parent_warn: 10 },
  counts: { repos: 3, third_party: 1, branches: 14, never_pushed: 3, unpushed: 3, dirty: 1, conflicts: 1, stale: 2, merged: 1, no_remote: 1 },
  report_html: "/tmp/latest.html",
  repos: [
    repo({
      name: "Codehome/lonely", path: "/Users/demo/Codehome/lonely",
      remote_url: "https://github.com/demo/lonely.git", current_branch: "feature/child",
      modified: 3, untracked: 2, level: "danger", flags: ["3 modified, 2 untracked", "no commits in 12d", "1 stash"],
      branches: [
        br({ name: "main", is_default: true, parent: null, parent_source: "default", upstream: "origin/main" }),
        br({ name: "feature/child", is_current: true, push_state: "unpushed", ahead_remote: 2, ahead_parent: 5, behind_parent: 1,
             level: "danger", flags: ["2 unpushed", "conflicts with main (2 files)"],
             conflicts_with: [{ against: "main", files: ["docs/a.md", "docs/b.md"] }],
             worktree: "/Users/demo/Codehome/.worktrees/lonely-child" }),
        br({ name: "feature/grandchild", parent: "feature/child", parent_source: "inferred", push_state: "never_pushed",
             level: "danger", flags: ["never pushed", "idle 30d"], last_commit: NOW - 30 * DAY, last_subject: "grandchild work" }),
        br({ name: "old/done", push_state: "synced", level: "merged", merged_into_default: true, flags: ["merged, safe to delete"] }),
        br({ name: "behind-b", push_state: "behind", behind_remote: 4, level: "warning", flags: ["4 behind remote"] }),
        br({ name: "diverged-b", push_state: "diverged", ahead_remote: 1, behind_remote: 2, level: "danger" }),
        br({ name: "gone-b", push_state: "upstream_gone", level: "warning" }),
        br({ name: "utp-a", push_state: "untracked_pushed", ahead_remote: 1, level: "danger" }),
        br({ name: "utp-b", push_state: "untracked_pushed", ahead_remote: 0, level: "warning" }),
        br({ name: "new-b", push_state: "never_pushed", level: "ok", flags: ["new, no commits yet"], ahead_parent: null, behind_parent: null }),
        br({ name: XSS, push_state: "never_pushed", level: "danger", parent: null, parent_source: "none" }),
        br({ name: "origin/remote-x", kind: "remote", push_state: "remote_only", level: "info", flags: ["remote only, idle 99d"] }),
      ],
    }),
    repo({
      name: "Codehome/quiet", path: "/Users/demo/Codehome/quiet", remote_url: "git@github.com:demo/quiet.git",
      level: "ok", branches: [br({ name: "main", is_default: true, parent: null, parent_source: "default" }),
                              br({ name: "tidy-branch", level: "ok" })],
    }),
    repo({
      name: "scratch", path: "/Users/demo/scratch", category: "local_only", level: "warning",
      flags: ["no GitHub remote"],
      branches: [br({ name: "main", is_default: true, parent: null, parent_source: "default", push_state: "local_repo", flags: ["idle 40d"], last_commit: NOW - 40 * DAY })],
    }),
    repo({
      name: "vendor/thing", path: "/Users/demo/src/thing", category: "third_party", level: "ok",
      remote_url: "https://github.com/someone/thing", branches: [br({ name: "main", is_default: true, parent: null })],
    }),
  ],
};

const OK = { ok: true, toolbox: { running: true, url: "http://x", reason: "", detail: "", can_start: false }, report: REPORT };
const notRunning = (can_start = true) => ({
  ok: false, toolbox: { running: false, url: null, reason: "not_running", detail: "", can_start },
  error: { kind: "not_running", detail: "connection refused" }, report: null,
});

const json = (body) => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(body) });

function stubFetch(routes) {
  const calls = [];
  global.fetch = vi.fn((url, opts = {}) => {
    const method = opts.method || "GET";
    calls.push({ url, method });
    for (const [frag, handler] of Object.entries(routes)) {
      if (url.endsWith(frag)) return typeof handler === "function" ? handler({ url, method }) : json(handler);
    }
    return Promise.resolve({ ok: false, status: 404, json: () => Promise.resolve({}) });
  });
  return calls;
}

const rowFor = (name) => document.querySelector(`[data-testid="rv-branch-row"][data-branch="${CSS.escape(name)}"]`);
const repoCard = (name) => document.querySelector(`[data-testid="rv-repo"][data-repo="${name}"]`);

afterEach(() => { vi.restoreAllMocks(); delete window.__pwned; });

describe("ReposView pure helpers", () => {
  it("push badge text/tone per push_state", () => {
    const t = (o) => pushBadge(br(o));
    expect(t({ push_state: "synced" })).toEqual({ text: "in sync", tone: "green" });
    expect(t({ push_state: "unpushed", ahead_remote: 3 })).toEqual({ text: "3 unpushed", tone: "red" });
    expect(t({ push_state: "behind", behind_remote: 4 })).toEqual({ text: "4 behind", tone: "yellow" });
    expect(t({ push_state: "diverged", ahead_remote: 1, behind_remote: 2 })).toEqual({ text: "diverged +1/−2", tone: "red" });
    expect(t({ push_state: "never_pushed" })).toEqual({ text: "never pushed", tone: "red" });
    expect(t({ push_state: "never_pushed", flags: ["new, no commits yet"] }).tone).toBe("muted");
    expect(t({ push_state: "upstream_gone" })).toEqual({ text: "remote deleted", tone: "yellow" });
    expect(t({ push_state: "untracked_pushed", ahead_remote: 2 })).toEqual({ text: "2 unpushed (no tracking)", tone: "red" });
    expect(t({ push_state: "untracked_pushed", ahead_remote: 0 })).toEqual({ text: "on GitHub, not tracking", tone: "yellow" });
    expect(t({ push_state: "remote_only" })).toEqual({ text: "remote only", tone: "accent" });
    expect(t({ push_state: "local_repo" })).toEqual({ text: "no remote", tone: "red" });
  });

  it("vs parent formatting", () => {
    expect(vsParent(br({ is_default: true }))).toBe("—");
    expect(vsParent(br({ parent: null, level: "merged" }))).toBe("—");
    expect(vsParent(br({ parent: null }))).toBe("?");
    expect(vsParent(br({ ahead_parent: null }))).toBe("?");
    expect(vsParent(br({ ahead_parent: 5, behind_parent: 1 }))).toBe("+5 / −1");
  });

  it("branchTree nests children under parents and survives cycles / remote parents", () => {
    const t = branchTree([
      br({ name: "c", parent: "b" }), br({ name: "b", parent: "main" }),
      br({ name: "main", is_default: true, parent: null }), br({ name: "x", parent: "origin/main" }),
      br({ name: "p", parent: "q" }), br({ name: "q", parent: "p" }),
    ]);
    expect(t.map((n) => `${n.branch.name}:${n.depth}`)).toEqual(["main:0", "b:1", "c:2", "x:0", "p:0", "q:1"]);
  });

  it("github url, tilde path, relative time, fallback counts", () => {
    expect(githubUrl("https://github.com/demo/lonely.git")).toBe("https://github.com/demo/lonely");
    expect(githubUrl("git@github.com:demo/quiet.git")).toBe("https://github.com/demo/quiet");
    expect(githubUrl("https://gitlab.com/a/b.git")).toBeNull();
    expect(githubUrl("")).toBeNull();
    expect(tildePath("/Users/demo/Codehome/x")).toBe("~/Codehome/x");
    expect(relTime(NOW - 180, NOW * 1000)).toBe("3 min ago");
    const c = computeCounts({ repos: REPORT.repos });
    expect(c.repos).toBe(3);
    expect(c.third_party).toBe(1);
    expect(c.conflicts).toBe(1);
    expect(c.dirty).toBe(1);
    expect(c.merged).toBe(1);
  });
});

describe("ReposView", () => {
  it("shows a loading state, then header + tiles from counts", async () => {
    let resolve;
    stubFetch({ "/api/repos/status": () => new Promise((r) => { resolve = r; }) });
    render(<ReposView />);
    expect(screen.getByTestId("rv-loading")).toBeTruthy();
    resolve({ ok: true, json: () => Promise.resolve(OK) });
    await waitFor(() => expect(screen.getByTestId("rv-subline").textContent)
      .toBe("Scanned 3 min ago · fetched from GitHub · 3 repos"));
    const num = (id) => screen.getByTestId(`rv-tile-${id}`).querySelector(".rv-tile-num");
    expect(num("unpushed").textContent).toBe("3");
    expect(num("unpushed").className).toContain("rv-danger");
    expect(num("stale").className).toContain("rv-warn");
    expect(screen.getByTestId("rv-tile-stale").textContent).toContain("Stale 7d+");
    expect(screen.getByTestId("rv-tile-merged").textContent).toContain("Deletable");
  });

  it("zero counts render in normal text and 'not fetched' when fetch is off", async () => {
    const report = { ...REPORT, config: { ...REPORT.config, fetch: false }, counts: { ...REPORT.counts, conflicts: 0 } };
    stubFetch({ "/api/repos/status": { ...OK, report } });
    render(<ReposView />);
    await waitFor(() => expect(screen.getByTestId("rv-subline").textContent).toContain("not fetched"));
    const n = screen.getByTestId("rv-tile-conflicts").querySelector(".rv-tile-num");
    expect(n.textContent).toBe("0");
    expect(n.className).not.toContain("rv-danger");
  });

  it("groups repos under section labels; third-party hidden until toggled", async () => {
    stubFetch({ "/api/repos/status": OK });
    render(<ReposView />);
    await screen.findByText("Your GitHub repos");
    expect(screen.getByText("Local-only repos (no remote)")).toBeTruthy();
    expect(screen.queryByText("Third-party clones")).toBeNull();
    fireEvent.click(screen.getByLabelText("third-party clones"));
    expect(screen.getByText("Third-party clones")).toBeTruthy();
    expect(repoCard("vendor/thing")).toBeTruthy();
  });

  it("repo header: name, ~ path, GitHub link, flag badges, current branch", async () => {
    stubFetch({ "/api/repos/status": OK });
    render(<ReposView />);
    await screen.findByText("Your GitHub repos");
    const head = within(repoCard("Codehome/lonely")).getByTestId("rv-repo-head");
    expect(within(head).getByText("lonely")).toBeTruthy();
    expect(within(head).getByText("~/Codehome/lonely")).toBeTruthy();
    const link = within(head).getByText("GitHub ↗");
    expect(link.getAttribute("href")).toBe("https://github.com/demo/lonely");
    expect(link.getAttribute("target")).toBe("_blank");
    expect(within(head).getByText("3 modified, 2 untracked").className).toContain("rv-b-red");
    expect(within(head).getByText("no commits in 12d").className).toContain("rv-b-yellow");
    expect(within(head).getByText("1 stash").className).toContain("rv-b-yellow");
    expect(within(head).getByText("on feature/child")).toBeTruthy();
    expect(within(repoCard("scratch")).getByText("no GitHub remote").className).toContain("rv-b-red");
    expect(within(repoCard("Codehome/quiet")).getByText("clean").className).toContain("rv-b-green");
  });

  it("cards are open by default unless level is ok; header toggles", async () => {
    stubFetch({ "/api/repos/status": OK });
    render(<ReposView />);
    await screen.findByText("Your GitHub repos");
    expect(rowFor("feature/child")).toBeTruthy();                 // danger → open
    expect(within(repoCard("scratch")).queryAllByTestId("rv-branch-row").length).toBe(1); // warning → open
    const quiet = repoCard("Codehome/quiet");
    expect(within(quiet).queryAllByTestId("rv-branch-row").length).toBe(0); // ok → collapsed
    fireEvent.click(within(quiet).getByTestId("rv-repo-head"));
    expect(within(quiet).queryAllByTestId("rv-branch-row").length).toBe(2);
    fireEvent.click(within(repoCard("Codehome/lonely")).getByTestId("rv-repo-head"));
    expect(rowFor("feature/child")).toBeNull();
  });

  it("renders branches as a tree with └, source, default tag, current marker, worktree, conflicts", async () => {
    stubFetch({ "/api/repos/status": OK });
    render(<ReposView />);
    await screen.findByText("Your GitHub repos");
    const rows = within(repoCard("Codehome/lonely")).getAllByTestId("rv-branch-row").map((r) => r.dataset.branch);
    expect(rows.indexOf("feature/child")).toBe(rows.indexOf("main") + 1);
    expect(rows.indexOf("feature/grandchild")).toBe(rows.indexOf("feature/child") + 1);
    const child = rowFor("feature/child");
    expect(child.textContent).toContain("└ ");
    expect(child.textContent).toContain("from main · recorded");
    expect(child.textContent).toContain("●");
    expect(child.textContent).toContain("worktree ~/Codehome/.worktrees/lonely-child");
    expect(within(child).getByText("vs main: docs/a.md, docs/b.md").className).toContain("rv-conflict");
    expect(within(child).getByText("conflicts with main (2 files)").className).toContain("rv-b-red");
    expect(child.textContent).toContain("+5 / −1");
    const grand = rowFor("feature/grandchild");
    expect(grand.textContent).toContain("from feature/child · inferred");
    expect(parseInt(grand.firstChild.style.paddingLeft, 10)).toBeGreaterThan(parseInt(child.firstChild.style.paddingLeft || "0", 10));
    const main = rowFor("main");
    expect(main.textContent).not.toContain("└");
    expect(within(main).getByText("default")).toBeTruthy();
    expect(main.textContent).toContain("—");
    expect(rowFor("new-b").textContent).toContain("?");
    expect(within(rowFor("new-b")).getByText("new, no commits yet").className).toContain("rv-b-accent");
  });

  it("GitHub column badges per push state; merged branch badges are muted", async () => {
    stubFetch({ "/api/repos/status": OK });
    render(<ReposView />);
    await screen.findByText("Your GitHub repos");
    const push = (n) => within(rowFor(n)).getByTestId("rv-push");
    expect(push("main").textContent).toBe("in sync");
    expect(push("main").className).toContain("rv-b-green");
    expect(push("feature/child").textContent).toBe("2 unpushed");
    expect(push("feature/child").className).toContain("rv-b-red");
    expect(push("behind-b").textContent).toBe("4 behind");
    expect(push("diverged-b").textContent).toBe("diverged +1/−2");
    expect(push("gone-b").textContent).toBe("remote deleted");
    expect(push("utp-a").textContent).toBe("1 unpushed (no tracking)");
    expect(push("utp-b").textContent).toBe("on GitHub, not tracking");
    expect(push("new-b").className).toContain("rv-b-muted");
    expect(within(repoCard("scratch")).getByTestId("rv-push").textContent).toBe("no remote");
    const merged = rowFor("old/done");
    expect(push("old/done").textContent).toBe("in sync");
    expect(push("old/done").className).toContain("rv-b-muted");
    expect(within(merged).getByText("merged, safe to delete").className).toContain("rv-b-muted");
    // flags duplicated by the GitHub column are not repeated as badges
    expect(within(rowFor("feature/child")).queryByText("2 unpushed", { selector: ".rv-flags *" })).toBeNull();
  });

  it("idle last-commit age is yellow; subject and author shown", async () => {
    stubFetch({ "/api/repos/status": OK });
    render(<ReposView />);
    await screen.findByText("Your GitHub repos");
    const g = rowFor("feature/grandchild");
    expect(within(g).getByText("30d").style.color).toBe("var(--yellow)");
    expect(g.textContent).toContain("grandchild work");
    expect(g.textContent).toContain("— Demo");
  });

  it("remote-only branches hidden until toggled; merged hidden when unchecked", async () => {
    stubFetch({ "/api/repos/status": OK });
    render(<ReposView />);
    await screen.findByText("Your GitHub repos");
    expect(rowFor("origin/remote-x")).toBeNull();
    fireEvent.click(screen.getByLabelText("remote-only branches"));
    expect(within(rowFor("origin/remote-x")).getByTestId("rv-push").textContent).toBe("remote only");
    expect(rowFor("old/done")).toBeTruthy();
    fireEvent.click(screen.getByLabelText("merged branches"));
    expect(rowFor("old/done")).toBeNull();
  });

  it("clicking a tile filters to matching branches; clicking again clears", async () => {
    stubFetch({ "/api/repos/status": OK });
    render(<ReposView />);
    await screen.findByText("Your GitHub repos");
    fireEvent.click(screen.getByTestId("rv-tile-conflicts"));
    expect(screen.getByTestId("rv-tile-conflicts").getAttribute("aria-pressed")).toBe("true");
    let rows = screen.getAllByTestId("rv-branch-row").map((r) => r.dataset.branch);
    expect(rows).toEqual(["feature/child"]);
    expect(repoCard("scratch")).toBeNull();
    fireEvent.click(screen.getByTestId("rv-tile-conflicts"));
    rows = screen.getAllByTestId("rv-branch-row").map((r) => r.dataset.branch);
    expect(rows.length).toBeGreaterThan(1);
    // Deletable surfaces merged branches even with "merged branches" unchecked
    fireEvent.click(screen.getByLabelText("merged branches"));
    fireEvent.click(screen.getByTestId("rv-tile-merged"));
    expect(screen.getAllByTestId("rv-branch-row").map((r) => r.dataset.branch)).toEqual(["old/done"]);
    // Uncommitted is repo-level: the dirty repo keeps all its branches
    fireEvent.click(screen.getByTestId("rv-tile-dirty"));
    expect(screen.getAllByTestId("rv-repo").map((r) => r.dataset.repo)).toEqual(["Codehome/lonely"]);
  });

  it("text filter matches branch names (and repo names keep all branches)", async () => {
    stubFetch({ "/api/repos/status": OK });
    render(<ReposView />);
    await screen.findByText("Your GitHub repos");
    const input = screen.getByLabelText("Filter repo or branch");
    fireEvent.change(input, { target: { value: "grandchild" } });
    expect(screen.getAllByTestId("rv-branch-row").map((r) => r.dataset.branch)).toEqual(["feature/grandchild"]);
    fireEvent.change(input, { target: { value: "quiet" } });
    expect(screen.getAllByTestId("rv-repo").map((r) => r.dataset.repo)).toEqual(["Codehome/quiet"]);
    expect(screen.getAllByTestId("rv-branch-row").length).toBe(2); // forced open while filtering
    fireEvent.change(input, { target: { value: "zzz-nothing" } });
    expect(screen.getByTestId("rv-empty")).toBeTruthy();
  });

  it("level chips toggle repo levels", async () => {
    stubFetch({ "/api/repos/status": OK });
    render(<ReposView />);
    await screen.findByText("Your GitHub repos");
    fireEvent.click(screen.getByText("Needs action"));
    expect(repoCard("Codehome/lonely")).toBeNull();
    expect(repoCard("scratch")).toBeTruthy();
    fireEvent.click(screen.getByText("Stale or behind"));
    expect(repoCard("scratch")).toBeNull();
    expect(repoCard("Codehome/quiet")).toBeTruthy();
  });

  it("Rescan POSTs /api/repos/refresh, shows busy state, keeps the last report visible", async () => {
    let finish;
    const calls = stubFetch({
      "/api/repos/status": OK,
      "/api/repos/refresh": () => new Promise((r) => { finish = r; }),
    });
    render(<ReposView />);
    await screen.findByText("Your GitHub repos");
    fireEvent.click(screen.getByText("Rescan"));
    const busy = await screen.findByText("Scanning… (10–20 s)");
    expect(busy.closest("button").disabled).toBe(true);
    expect(calls.some((c) => c.url.endsWith("/api/repos/refresh") && c.method === "POST")).toBe(true);
    expect(screen.getByText("Your GitHub repos")).toBeTruthy();   // last good report stays
    const fresh = { ...OK, report: { ...REPORT, counts: { ...REPORT.counts, unpushed: 9 } } };
    finish({ ok: true, json: () => Promise.resolve(fresh) });
    await waitFor(() => expect(screen.getByText("Rescan").closest("button").disabled).toBe(false));
    expect(screen.getByTestId("rv-tile-unpushed").textContent).toContain("9");
  });

  it("failed rescan keeps the report and shows a notice", async () => {
    stubFetch({ "/api/repos/status": OK, "/api/repos/refresh": { ok: false, error: { kind: "timeout", detail: "took too long" }, report: null } });
    render(<ReposView />);
    await screen.findByText("Your GitHub repos");
    fireEvent.click(screen.getByText("Rescan"));
    expect((await screen.findByTestId("rv-notice")).textContent).toContain("took too long");
    expect(screen.getByText("Your GitHub repos")).toBeTruthy();
  });

  it("Open full report POSTs /api/repos/open-report", async () => {
    const calls = stubFetch({ "/api/repos/status": OK, "/api/repos/open-report": { ok: true, detail: "opened" } });
    render(<ReposView />);
    await screen.findByText("Your GitHub repos");
    fireEvent.click(screen.getByText("Open full report"));
    await waitFor(() => expect(calls.some((c) => c.url.endsWith("/api/repos/open-report") && c.method === "POST")).toBe(true));
  });

  it("not_running: banner + Start ToolBox posts /toolbox/start then reloads status", async () => {
    let statusCalls = 0;
    const calls = stubFetch({
      "/api/repos/status": () => json(++statusCalls === 1 ? notRunning(true) : OK),
      "/api/repos/toolbox/start": { started: true, running: true, detail: "started" },
    });
    render(<ReposView />);
    expect((await screen.findByTestId("rv-banner")).textContent).toContain("ToolBox isn't running, so repo status can't load.");
    expect(screen.queryByText("Your GitHub repos")).toBeNull();
    fireEvent.click(screen.getByText("Start ToolBox"));
    await screen.findByText("Your GitHub repos");
    expect(calls.some((c) => c.url.endsWith("/api/repos/toolbox/start") && c.method === "POST")).toBe(true);
    expect(statusCalls).toBe(2);
    expect(screen.queryByTestId("rv-banner")).toBeNull();
  });

  it("not_running: failed start shows the detail and the manual command", async () => {
    stubFetch({
      "/api/repos/status": notRunning(true),
      "/api/repos/toolbox/start": { started: false, running: false, detail: "launchctl said no" },
    });
    render(<ReposView />);
    await screen.findByTestId("rv-banner");
    fireEvent.click(screen.getByText("Start ToolBox"));
    expect(await screen.findByText("launchctl said no")).toBeTruthy();
    expect(screen.getByText(MANUAL_START_CMD)).toBeTruthy();
  });

  it("not_running without can_start: no Start button", async () => {
    stubFetch({ "/api/repos/status": notRunning(false) });
    render(<ReposView />);
    await screen.findByTestId("rv-banner");
    expect(screen.queryByText("Start ToolBox")).toBeNull();
    expect(screen.getByText("Try again")).toBeTruthy();
  });

  it("app_blocked banner text + Try again reloads", async () => {
    let n = 0;
    stubFetch({ "/api/repos/status": () => json(++n === 1
      ? { ok: false, toolbox: { running: true }, error: { kind: "app_blocked", detail: "" }, report: null } : OK) });
    render(<ReposView />);
    expect((await screen.findByTestId("rv-banner")).textContent)
      .toContain('ToolBox needs you to allow AgenticOS: open ToolBox → Settings → Apps and allow "agenticos".');
    fireEvent.click(screen.getByText("Try again"));
    await screen.findByText("Your GitHub repos");
  });

  it("timeout / tool_error show the detail", async () => {
    stubFetch({ "/api/repos/status": { ok: false, toolbox: { running: true }, error: { kind: "tool_error", detail: "boom in repo_status" }, report: null } });
    render(<ReposView />);
    expect((await screen.findByTestId("rv-banner")).textContent).toContain("boom in repo_status");
    expect(screen.getByText("Try again")).toBeTruthy();
  });

  it("sidecar fetch failure shows a clear message (no endless spinner)", async () => {
    global.fetch = vi.fn(() => Promise.reject(new TypeError("Failed to fetch")));
    render(<ReposView />);
    expect((await screen.findByTestId("rv-banner")).textContent).toContain("AgenticOS sidecar isn't responding");
    expect(screen.queryByTestId("rv-loading")).toBeNull();
  });

  it("renders data strings as text (no HTML injection)", async () => {
    stubFetch({ "/api/repos/status": OK });
    const { container } = render(<ReposView />);
    await screen.findByText("Your GitHub repos");
    expect(screen.getByText(XSS)).toBeTruthy();
    expect(container.querySelector("img")).toBeNull();
    expect(window.__pwned).toBeUndefined();
  });
});
