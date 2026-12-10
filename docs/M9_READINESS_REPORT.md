# M9 Readiness Report

**Status:** In progress — local hardening is green; controlled mailbox and Live
Mode validation are still required.

**Evidence date:** 2026-12-10

## Verified locally

| Area | Evidence | Result |
|---|---|---|
| Backend regression | `rtk uv run pytest -q` | 66 passed |
| Backend lint | `rtk uv run ruff check backend tests` | Passed |
| Frontend regression | `rtk npm run test --prefix frontend` | 24 passed |
| Frontend type/build | `typecheck` and `build` | Passed; bundle-size warnings remain |
| RAG hybrid smoke evaluation | 5 approved cases, Recall@3 | 5/5 hits, Recall@3 = 1.00 |
| Lexical baseline | 5 approved cases, Recall@3 | 4/5 hits, Recall@3 = 0.80 |
| Gmail intake safety check | `gmail.poller --once` after cursor bootstrap | 0 new messages, 0 sends |
| Browser/API connectivity | Playwright fetch from both local origins | Requests reach FastAPI; invalid token returns HTTP 401, not a network error |
| Authenticated draft UI path | Playwright login, ticket navigation, draft button click against port 8000 | HTTP 200, no browser console errors |
| CORS | Preflight from `localhost:5173` and `127.0.0.1:5173` | HTTP 200 for both origins |
| Migration state | Alembic live database check | `0008_response_draft_timestamps` is current head |

The RAG results are a five-case smoke evaluation, not the required held-out
100–200 scenario quality baseline. No quality target is inferred from this
small sample.

## Hardening completed

- Gmail intake uses a durable history cursor, bootstrap mode, bounded polling,
  duplicate protection, and outgoing-message loop prevention.
- Delivery attempts use durable idempotency keys, a `sending` race fence,
  stale-send recovery, explicit `ambiguous` state, and reconciliation support.
- Automatic delivery rechecks persisted automation mode immediately before the
  Gmail provider call. Dry Run and Pause suppress automatic delivery.
- A regression test proves a retry of a `sent` delivery attempt does not call
  the Gmail provider a second time.
- Pinecone empty-result responses are handled without falling through to an
  SDK-object `.get()` call.
- Local browser/API routing handles Windows `localhost` and IPv4 loopback
  origins without weakening production CORS.
- The dashboard uses bounded TanStack Query background refresh for active views;
  ticket, escalation, dashboard, and automation state refresh without a page
  reload while the browser tab is visible.
- Response-draft timestamps are set explicitly in application code and the
  live database has matching defaults through migration
  `0008_response_draft_timestamps`.
- Local credential artifacts `credentials.json` and `token.json` are ignored;
  their contents are not part of this report.

## Not yet verified

These gates remain open and keep Live Mode from being declared production-ready:

1. A controlled inbound Gmail message must be observed from poller to ticket,
   worker classification, grounded draft, and dashboard refresh.
2. One controlled Live Mode message must produce exactly one Gmail reply in the
   same thread, with a provider message ID and one durable `sent` attempt.
3. Re-poll/retry must prove that the same message does not create a duplicate
   outbound reply.
4. An ambiguous provider outcome must be reconciled against Gmail before any
   retry decision.
5. The required 100–200 scenario classification, retrieval, groundedness,
   abstention, sensitive-routing, and policy evaluation must be run with a
   reviewed held-out set.
6. Security review must include credential rotation/ownership, deployment
   secret storage, and a repository secret scan in the release environment.
7. Production latency, token usage, provider cost, queue wait, and delivery
   outcome measurements need a defined observation window and owner.

## Release decision

**Do not approve Live Mode or M10 deployment yet.** Local tests demonstrate the
application contracts and safety fences, but they do not prove external Gmail
delivery or production readiness. Keep the application in Dry Run or Pause until
the controlled validation steps above are completed and reviewed.
