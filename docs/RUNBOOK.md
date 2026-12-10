# Taskflow Local Operations Runbook

## Start the services

Run each command in a separate terminal from `E:\taskflow_automationcu`:

```powershell
rtk uv run uvicorn backend.app.main:app --reload --port 8000
```

The frontend local API base is pinned to `http://127.0.0.1:8000/api/v1` to
avoid Windows `localhost` IPv4/IPv6 resolution mismatches. In development,
the backend accepts both `http://localhost:5173` and
`http://127.0.0.1:5173` as browser origins.

```powershell
cd frontend
rtk run npm run dev
```

```powershell
rtk uv run python -m backend.app.runtime_runner
```

This starts the PostgreSQL worker and Gmail poller together. They can still be
run independently when troubleshooting:

```powershell
rtk uv run python -m backend.app.jobs.runner
rtk uv run python -m backend.app.gmail.poller
```

The poller reads Gmail history every configured interval. It writes only
redacted operational logs; message bodies and credentials are not logged.
The worker fences stale in-flight delivery attempts as `ambiguous`; verify the
provider before using the reconciliation endpoint.

## Safe E2E test

1. Keep Automation Mode on `Dry Run`.
2. Bootstrap the current Gmail cursor without importing old mailbox history:

   ```powershell
   rtk uv run python -m backend.app.gmail.poller --bootstrap
   ```

3. Send a controlled routine test email to the configured support address.
4. Watch the poller and worker terminals.
5. Confirm the new ticket, classification, grounded draft, evidence, and
   `draft_status=draft` in the dashboard.
6. Confirm there is no outbound Gmail message.

The conversation view exposes the durable outbound delivery status, provider
message ID, attempt time, and reconciliation state when a reply exists.

## Mode behavior

| Mode | Intake | Classification/RAG | Automatic Gmail send | Human send |
|---|---|---|---|---|
| Pause | Stored and visible | Held/retryable | No | Explicit operator action only |
| Dry Run | Stored and visible | Runs and stores drafts | No | Explicit operator action |
| Live | Stored and visible | Runs and applies policy gates | Only for grounded, routine, AI-owned tickets | Explicit operator action |

The worker rechecks the persisted automation mode immediately before an
automatic provider call. A mode change to Pause or Dry Run suppresses that
send and records the delivery attempt for audit.

Security, billing/refund, attachment-dependent, uncertain, escalated, human-
owned, resolved, or insufficient-evidence cases are never automatically sent.

## Controlled Live test

Only after the Dry Run result is reviewed:

1. Select `Live Mode` in the authenticated dashboard and record a reason.
2. Send one new routine test email from a controlled recipient.
3. Confirm one ticket, one processing job, one draft, and one delivery attempt.
4. Confirm the Gmail provider message ID and the reply in the same thread.
5. Repeat the poller cycle and confirm no duplicate outbound message.
6. Switch back to `Dry Run` or `Pause` after verification.

Never use a production customer recipient for the first Live test.
