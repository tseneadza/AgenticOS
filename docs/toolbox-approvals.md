# ToolBox approvals

When OSA calls a gated tool through ToolBox (for example `osa-system` `contacts.add`), the
backend server asks Tony to approve. ToolBox brokers that question and pushes it to
AgenticOS over an authenticated stream; OSA shows it as a card and can also take a typed or
spoken yes/no. Protocol: ToolBox `docs/APPROVALS.md`. Code: `gui/sidecar/toolbox_approvals.py`,
`gui/sidecar/routes/api_toolbox_approvals.py`, `gui/desktop/src/components/ToolboxApprovalCard.jsx`.

## Turn it on (once)

1. Install the client library into the AgenticOS venv (stdlib only):
   `./.venv/bin/pip install -e ~/Codehome/ToolBox/clients/python`
2. Mint the token (printed once; rotating invalidates the old one):
   `toolbox token agenticos`
3. Store it, outside git, in either place:
   - `umask 077; printf '%s\n' 'tbx_...' > ~/.agentic-os/toolbox_token` (mode 0600), or
   - `AGENTICOS_TOOLBOX_TOKEN=tbx_...` in `~/.agentic-os/.env`.
4. Restart the sidecar, or `POST /api/toolbox/approvals/reconnect` (API Explorer).
5. Check: `GET /api/toolbox/approvals` -> `status.configured: true`, `status.connected: true`.
   With no token the status says so and gives this recipe in `hint`.

The same token is sent as `Authorization: Bearer ...` on AgenticOS's MCP calls to ToolBox, which
is what binds a call's approvals to the `agenticos` app (without it ToolBox only shows them on its
own dashboard).

## Behaviour

- The card shows the exact text the server sent. Approve / Deny; "allow 5 / 10 min" also lets
  the identical request through for that long (only offered when ToolBox says it is grantable).
- Answering anywhere (another window, the ToolBox dashboard, a typed/spoken reply) closes it.
- Typed or spoken: only a clear yes or no answers. Unclear gets "I need a clear yes or no".
  It is never approved on ambiguity, with two open it asks for the cards, and it only answers an
  approval that was actually shown or spoken.
- Too late (ToolBox already declined it) and already-answered are shown as plain sentences.
