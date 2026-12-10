# Taskflow AI Customer Support Automation System

**Document status:** Execution plan for review  
**Version:** V1  
**Source documents:** [`PRD.md`](./PRD.md), [`TECH_STACK.md`](./TECH_STACK.md), [`ARCHITECTURE.md`](./ARCHITECTURE.md), [`RAG_ARCHITECTURE.md`](./RAG_ARCHITECTURE.md)  
**Last updated:** 2026-12-10  

## 1. Planning Scope and Delivery Rules

This plan turns the approved product, technology, architecture, and RAG documents into independently verifiable implementation milestones. It does not change those documents and does not authorize production email automation.

### Delivery rules

- Every milestone ends with evidence: tests, validation output, or a documented review result.
- External integrations are validated before dependent features are scheduled as complete.
- Dry Run Mode is the first operating mode for all AI automation.
- Live Mode requires explicit readiness approval after M9 and M10.
- No real customer email is sent during development or tests.
- No secret values are committed, logged, pasted into issues, or placed in frontend variables.
- API contracts, database constraints, and state transitions are shared contracts; one owner changes them at a time.
- A failed provider or incomplete test is reported as incomplete, not silently marked done.

## 2. Current Repository Baseline

### Observed state

- Documentation exists in `docs/`: PRD, technology stack, architecture, and RAG architecture.
- The knowledge base contains 12 Markdown documents and a JSON manifest.
- `pyproject.toml` and `uv.lock` exist with a broad backend/AI dependency set.
- `main.py` remains a disposable prototype; the implemented application boundary is the modular FastAPI/LangChain backend under `backend/app/`.
- The React frontend under `frontend/` has Cognito-protected API wiring, live dashboard/ticket/escalation reads, ticket controls, drafts, replies, and automation settings.
- Backend migrations, a durable PostgreSQL worker, RAG runtime, protected APIs, and a 58-test suite are present. Deployment orchestration and CI remain release work.
- `.env` contains populated database and AI credentials and is not currently covered by the visible `.gitignore` rule set.

### Pre-implementation blockers

| ID | Blocker | Impact | Required action | Gate |
|---|---|---|---|---|
| BLK-001 | Real-looking credentials are present in `.env` | Potential database and LLM credential exposure | Revoke/rotate affected credentials through the responsible consoles; replace local values with placeholders; never commit the file | M0 before shared work |
| BLK-002 | `.env` is not clearly ignored | Future secret commit risk | Add approved secret-ignore rules and a safe `.env.example` process | M0 |
| BLK-003 | `main.py` uses direct Anthropic SDK and a hard-coded model value | Conflicts with approved LangChain/custom orchestration boundary | Treat as disposable prototype; replace or isolate during M0/M1 | M0/M1 |
| BLK-004 | Python/dependency compatibility is not proven | Runtime may fail before implementation | Validate the locked dependency set and supported Python version in CI; do not assume every package supports current configuration | M0/M1 |
| BLK-005 | Provider endpoints, reranker capability, Cognito pool, and Gmail OAuth are incomplete/unverified | Dependent milestones cannot be accepted | Execute M1 validation tasks and record evidence | M1 |
| BLK-006 | Product-owner values remain TBD | KPI and release decisions may be ambiguous | Resolve resolution window, retention, volume, support hours, and readiness ownership before M9/M10 | M9/M10 |

### Contradictions or decisions requiring review

- The approved documents place the exact model, embedding model, reranker endpoint, and provider configuration behind environment settings, while the current prototype hard-codes a model string. The plan treats the prototype as non-authoritative.
- The PRD requests documentation in the repository documentation area in prior user direction, while embedded prompts say “project root.” This plan follows the established `docs/` convention.
- The PRD says authentication provider selection was initially separate, but `TECH_STACK.md` and later architecture decisions finalize Amazon Cognito. Cognito is authoritative for implementation planning.
- The current `.env` contains values that must not be used as planning examples. Security remediation is required before collaboration.

## 3. Dependency Order

```mermaid
flowchart TD
    M0[M0 Foundation] --> M1[M1 Integration Validation]
    M1 --> M2[M2 Database + Authentication]
    M1 --> M4[M4 RAG]
    M2 --> M3[M3 Tickets + Email]
    M2 --> M5[M5 Durable Queue]
    M3 --> M5
    M4 --> M6[M6 AI Automation]
    M5 --> M6
    M3 --> M7[M7 Human Support]
    M6 --> M7
    M2 --> M8[M8 Frontend Shell and Features]
    M3 --> M8
    M7 --> M8
    M4 --> M9[M9 Evaluation + Hardening]
    M5 --> M9
    M6 --> M9
    M7 --> M9
    M8 --> M9
    M9 --> M10[M10 Deployment + Release]
```

### Critical path

`M0 → M1 → M2 → M3/M5 → M4 → M6 → M7/M8 → M9 → M10`

M3, M4, M5, and the frontend portions of M8 can overlap after their contracts and prerequisites are stable. M6 cannot be accepted until M4 and M5 are independently testable.

## 4. Milestone Summary

| Milestone | Outcome | Depends on | Exit evidence |
|---|---|---|---|
| M0 | Safe, reproducible project foundation | None | CI/bootstrap checks and secret-safety review |
| M1 | Provider compatibility facts | M0 | Isolated validation report for every mandatory integration |
| M2 | Transactional persistence and protected operator access | M1 | Migration, auth, and API integration tests |
| M3 | Correct ticket and Gmail data flow | M2, M1 Gmail | Deduplication, lifecycle, cursor, and delivery tests |
| M4 | Independently testable production RAG | M1 embedding/Pinecone/reranker | Ingestion report, retrieval baseline, source traceability |
| M5 | Reliable durable worker | M2, M3 | Lease, retry, concurrency, recovery tests |
| M6 | Safe AI automation in Dry Run | M4, M5, M3 | Scenario tests and no-send proof |
| M7 | Human escalation workflow | M3, M6 | Operator workflow and conflict-prevention tests |
| M8 | Production-quality dashboard | M2, approved API contracts | Responsive, accessible UI and frontend tests |
| M9 | Measured quality and hardening | M4–M8 | Evaluation results and security/reliability report |
| M10 | Controlled deployment and pilot | M9 | Readiness review, rollback evidence, pilot approval |

### Current implementation evidence (2026-12-10)

| Milestone | Status | Evidence and boundary |
|---|---|---|
| M4 | Implemented and live-validated | Pinecone hybrid retrieval, external embeddings, fallback reranking, grounding, source traceability, and RAG API tests. |
| M5 | Implemented and tested | PostgreSQL-backed queue leases, retries, stale recovery, version superseding, and worker tests. |
| M6 | Implemented and tested | Classification, routing, worker draft generation, grounded drafts, audit events, and backend-enforced Live/Dry Run/Pause delivery policy. Automatic Gmail delivery is restricted to grounded, routine, AI-owned Live Mode tickets. |
| M7 | Implemented and tested locally | Escalation reads, take/release/resolve controls, versioned drafts, edit/discard, conflict checks, guarded Gmail operator delivery, durable idempotency, ambiguous-delivery reconciliation, and delivery status in conversation reads. Controlled outbound provider validation remains. |
| M8 | Implemented and tested | Cognito-authenticated React API client, dashboard/inbox/escalations, ticket actions, drafts/replies, automation settings, 15-second refresh, delivery status mapping, responsive states, 23 frontend tests, typecheck, and production build. |
| M9 | In progress | Backend/frontend regression, Gmail cursor bootstrap, safe poller read, empty-result RAG handling, delivery race fencing, lexical and live hybrid RAG evaluation, migration verification, and the initial readiness report are complete. Controlled Live send, duplicate-send proof, security review, and latency/cost report remain. See [`docs/M9_READINESS_REPORT.md`](M9_READINESS_REPORT.md). |
| M10 | Pending | Controlled deployment, rollback evidence, pilot approval, and Live Mode readiness remain. |

## 5. M0 — Project Foundation

**Objective:** Establish a safe, reproducible development base before feature work.

**Prerequisites:** Repository access and approval of the documented stack.

**Dependencies:** None.

### Tasks

- **M0-T01** Confirm repository layout and preserve approved docs and knowledge-base files.
- **M0-T02** Decide and record the supported Python version after dependency compatibility testing.
- **M0-T03** Reconcile `pyproject.toml` and `uv.lock`; remove dependencies that are not approved or not required for V1.
- **M0-T04** Create backend and frontend initialization boundaries without implementing business features.
- **M0-T05** Establish `.env.example` with placeholders and separate frontend-safe/backend-only settings.
- **M0-T06** Add `.env`, credential files, build outputs, and local runtime artifacts to approved ignore rules.
- **M0-T07** Rotate/revoke exposed local credentials and document that the old values are unusable.
- **M0-T08** Establish structured logging and correlation-ID interfaces with redaction defaults.
- **M0-T09** Configure backend/frontend test runners, linting, formatting, and type checks.
- **M0-T10** Create a minimal Docker development foundation and health-check convention.
- **M0-T11** Add CI checks for dependency resolution, lint, type check, test discovery, and frontend build once frontend exists.

### Expected deliverables

- Safe environment template.
- Clean dependency lock and compatibility decision.
- Backend/frontend scaffolding boundaries.
- Logging and test configuration.
- Development Docker foundation.
- CI bootstrap workflow.

### Relevant modules

`config`, `observability`, process entrypoints, frontend app shell, deployment configuration.

### Acceptance criteria

- A new developer can create a local environment from placeholders without receiving real secrets.
- CI resolves the lockfile and runs the configured checks.
- `.env`-style secret files cannot be accidentally committed by normal Git workflow.
- Logs redact configured secret patterns and do not print token values.
- The prototype is clearly isolated or removed from the approved application entrypoint.

### Required tests

- Configuration validation with missing and placeholder values.
- Secret-redaction tests.
- Dependency resolution and import smoke test.
- Docker build/health smoke test.

### Failure and security considerations

Do not continue shared implementation while BLK-001 or BLK-002 remains unresolved. Do not echo or copy current secret values into tickets, documentation, or test fixtures.

### Definition of done

M0 is done only when the repository is safe to share, the runtime baseline is reproducible, and CI proves the foundation works.

### Blocking conditions

Unrotated credentials, missing ignore rules, unresolved runtime compatibility, or inability to build the baseline containers.

### Parallel opportunities

Documentation review and frontend shell exploration may proceed in separate branches, but no agent may change shared dependency or environment conventions without the M0 owner.

## 6. M1 — External Integration Validation

**Objective:** Prove mandatory provider capabilities in isolated, non-production checks before dependent feature development.

**Prerequisites:** M0 safe configuration and test fixtures.

**Dependencies:** M0.

### Tasks

- **M1-T01** Validate Neon pooled application connectivity and direct migration connectivity on a safe branch/database.
- **M1-T02** Validate Gmail OAuth refresh, mailbox read, history/cursor behavior, and outgoing-message detection.
- **M1-T03** Validate Anthropic Claude through `langchain-anthropic` with structured output and async invocation.
- **M1-T04** Validate the embedding provider independently: endpoint, model, dimensions, batching, limits, and errors.
- **M1-T05** Validate Pinecone Serverless access, Document Index schema, external dense-vector dimension/metric, namespace, metadata filters, and cleanup behavior.
- **M1-T06** Validate Pinecone full-text search, dense search, client-side RRF, and `langchain-pinecone` compatibility with the external embedding provider.
- **M1-T07** Validate hybrid retrieval and score/result shape.
- **M1-T08** Validate the reranker’s actual endpoint, credentials, request/response shape, limits, and failure behavior.
- **M1-T09** Validate Cognito login fixture, access-token claims, JWKS, key rotation handling, and admin subject.
- **M1-T10** Validate Langfuse traces, redaction, token/cost metadata, and behavior when tracing is unavailable.
- **M1-T11** Create provider mocks/sandboxes for repeatable tests.

### Expected deliverables

- `integration-validation` report with pass/fail/evidence for each provider.
- Non-secret fixtures and mocked provider contracts.
- Provider compatibility decisions and unresolved limitations.

### Acceptance criteria

- Every mandatory integration has a reproducible validation command or test.
- No provider capability is assumed from an unrelated compatible API.
- Gmail send validation, if needed, uses controlled recipients and an explicit no-loop safeguard.
- A failed provider validation blocks its dependent milestone.

### Required tests

Provider smoke tests, timeout tests, malformed-response tests, auth failure tests, rate-limit tests, and safe cleanup tests.

### Failure and security considerations

Never use real customer recipients, production Gmail history, exposed secrets, or unapproved provider endpoints. Store only redacted results.

### Definition of done

M1 is done when all mandatory provider assumptions have evidence and every unresolved dependency has an owner and decision date.

### Blocking conditions

No working embedding endpoint, no native/approved reranker path, failed Cognito verification, failed Pinecone hybrid capability, or inability to safely read Gmail.

### Parallel opportunities

Neon, Gmail, AI/RAG, Cognito, and observability validations can run in parallel using isolated fixtures. One integration-validation owner consolidates the results.

## 7. M2 — Database and Authentication

**Objective:** Create the transactional persistence layer and secure admin access.

**Prerequisites:** M0 complete; M1 Neon and Cognito validations passed.

**Dependencies:** M1.

### Tasks

- **M2-T01** Implement SQLAlchemy models for the architecture-defined entities.
- **M2-T02** Implement Alembic migrations using the direct Neon URL.
- **M2-T03** Add foreign keys, unique constraints, enum/check constraints, indexes, and timestamp conventions.
- **M2-T04** Add transaction and session management with pooled application connections.
- **M2-T05** Implement Cognito JWKS retrieval/cache and JWT validation.
- **M2-T06** Implement authorized-admin subject mapping and backend dependencies.
- **M2-T07** Implement frontend Amplify Auth configuration, login/logout, refresh, and protected routes.
- **M2-T08** Add safe `401`, `403`, and configuration-failure responses.
- **M2-T09** Add audit records for auth-sensitive actions without storing tokens.

### Expected deliverables

- Initial schema and migration set.
- Database session/repository foundation.
- Protected API test fixture.
- Frontend auth boundary.

### Acceptance criteria

- Migration succeeds on an isolated Neon branch using the direct URL.
- Application traffic uses the pooled URL where appropriate.
- Invalid signature, issuer, expiry, token use, client ID, and admin subject are rejected.
- Public signup and custom token issuance do not exist.
- Protected routes and APIs behave consistently after refresh and logout.

### Required tests

Migration tests, repository transaction tests, JWT claim matrix, JWKS rotation fixture, unauthorized endpoint tests, frontend auth component tests.

### Failure and security considerations

Do not log JWTs or refresh tokens. Keep database and Cognito secrets backend-only. A frontend route guard must never be treated as authorization.

### Definition of done

M2 is done when authenticated access and persistence constraints are real, tested, and usable by later ticket/API work.

### Blocking conditions

Migration instability, unverified token claims, missing admin authorization, or inability to isolate test data.

### Parallel opportunities

Backend persistence and frontend auth UI can proceed in parallel after the token/API assumptions from M1 are fixed.

## 8. M3 — Core Ticket and Email Management

**Objective:** Build correct customer, ticket, conversation, Gmail synchronization, and delivery records before AI automation.

**Prerequisites:** M2 complete; M1 Gmail validation passed.

**Dependencies:** M2.

### Tasks

- **M3-T01** Implement customer records with minimal identity data.
- **M3-T02** Implement ticket creation, Gmail thread lookup, state fields, versioning, ownership, and reopening.
- **M3-T03** Implement inbound/outbound message persistence and normalized text.
- **M3-T04** Implement HTML-to-text, quoted-reply, signature, spam, irrelevant, and attachment detection boundaries.
- **M3-T05** Implement Gmail cursor state and incremental synchronization.
- **M3-T06** Implement Gmail message-ID deduplication and outgoing/self-message filtering.
- **M3-T07** Implement atomic inbound message plus job enqueue transaction interface.
- **M3-T08** Implement email delivery attempt records, idempotency keys, and ambiguous-result status.
- **M3-T09** Implement initial ticket, message, and escalation read APIs.
- **M3-T10** Implement safe delivery reconciliation without claiming exactly-once semantics.

### Expected deliverables

- Correct ticket/message data flow.
- Gmail poller foundation.
- Delivery tracking foundation.
- Initial versioned ticket APIs.

### Acceptance criteria

- Repeated Gmail message events create neither duplicate message records nor duplicate jobs.
- Same-thread follow-up attaches to the existing ticket.
- A relevant follow-up reopens the ticket according to lifecycle rules.
- Outgoing messages do not create inbound loops.
- Attachment-dependent content is marked for human handling.
- Ambiguous send outcomes remain pending/reconcilable.

### Required tests

Thread/message deduplication, cursor invalidation, HTML normalization, quoted content, outgoing filtering, ticket transitions, concurrent follow-up, delivery ambiguity, and API pagination tests.

### Failure and security considerations

Do not merge tickets using sender address alone. Minimize stored headers and personal data. Ensure customer text is sanitized before dashboard display.

### Definition of done

M3 is done when a controlled mailbox fixture can be synchronized into correct tickets and message history without duplicate or loop behavior.

### Blocking conditions

Unreliable thread association, duplicate events, no cursor recovery, or unhandled delivery ambiguity.

### Parallel opportunities

Ticket APIs, Gmail poller, normalization, and frontend API mocks can be built in parallel after the data contract is frozen.

## 9. M4 — Production-Grade RAG

**Objective:** Deliver the RAG system as an independently testable component before email automation.

**Implementation checkpoint (2026-12-10):** M4 implementation is complete:
strict 12-file Markdown discovery, deterministic heading-aware chunking,
external embedding dimension validation, Pinecone vector-index upsert/query,
application BM25 exact-term retrieval, RRF fusion, bounded source-aware
context, grounded no-send prompt generation, and visible reranker fallback.
The live Pinecone vector index is `taskflow-knowledge-v1` with dimension 1024
and cosine similarity. The approved reranker fallback is explicit and
observable; native reranker use remains disabled until its external contract is
validated. Ingestion defaults to a staging namespace and exposes deterministic
prefix cleanup/promotion planning so the active namespace is not changed by a
partial build.

**Prerequisites:** M0 complete; M1 embedding, Pinecone full-text, dense, and reranker validations passed.

**Dependencies:** M1; can overlap M2/M3 after provider contracts are stable.

### Tasks

- **M4-T01** Implement developer-managed discovery of the 12 Markdown files and manifest.
- **M4-T02** Implement Markdown/JSON loading, cleaning, heading metadata, and validation.
- **M4-T03** Implement deterministic IDs, checksums, version fingerprints, and duplicate detection.
- **M4-T04** Implement heading-aware chunking with recursive fallback and tunable defaults.
- **M4-T05** Implement dense batch embedding adapter and dimension validation.
- **M4-T06** Implement Pinecone full-text and external dense-vector indexing adapter using the official SDK.
- **M4-T07** Create staged versioned Pinecone namespaces; create a new index only when schema, dimension, or metric changes.
- **M4-T08** Implement safe promotion and last-known-good retention.
- **M4-T09** Implement dense, full-text, RRF hybrid fusion, deduplication, and metadata filtering.
- **M4-T10** Implement reranker adapter and approved fallback behavior.
- **M4-T11** Implement query context construction and bounded rewrite decision.
- **M4-T12** Implement source references and context envelope.
- **M4-T13** Implement Claude grounded-answer generation as a no-send service.
- **M4-T14** Implement initial retrieval evaluation dataset and baseline experiment.

### Expected deliverables

- Repeatable ingestion command/report.
- Versioned Pinecone namespace/index.
- Retrieval service with source traceability.
- No-send grounded generation service.
- Retrieval baseline results.

### Acceptance criteria

- Re-ingesting unchanged files produces no unexpected new chunks.
- Failed staging keeps the active namespace/index unchanged.
- Every result has document/chunk/version metadata.
- Dense/full-text/hybrid retrieval can be compared on the evaluation set.
- Reranker capability is evidence-backed or an approved fallback is documented.
- Generated answers never send email and abstain when evidence is insufficient.

### Required tests

Parser/cleaning preservation, deterministic IDs, incremental re-indexing, wrong-dimension embeddings, Pinecone filter/hybrid tests, reranker failures, source-reference validation, context-budget, and unanswerable-query tests.

### Failure and security considerations

Treat documents as untrusted prompt content. Do not include secrets or customer data in the Pinecone index. Do not replace the last-known-good namespace/index on partial failure.

### Definition of done

M4 is done when RAG quality, traceability, safe abstention, and repeatable ingestion are demonstrated independently of Gmail automation.

### Blocking conditions

No compatible embedding provider, no Pinecone hybrid path, no approved reranker behavior, failed source traceability, or no baseline evaluation.

### Parallel opportunities

Ingestion, retrieval service, evaluation harness, and source-reference UI contract can proceed in parallel once metadata and result schemas are frozen.

## 10. M5 — Durable Queue and Background Worker

**Objective:** Provide reliable asynchronous processing and recovery.

**Implementation status (2026-12-10):** Backend worker foundation is implemented
and locally verified. It includes PostgreSQL `SKIP LOCKED` claims, ticket-version
superseding, leases, automatic heartbeats, stale-lease recovery, bounded retry
with jitter, dead-letter transitions, graceful stop, metrics, and an explicit
handler-injection seam. AI job dispatch remains an M6 concern; the worker never
acknowledges a job without a registered handler.

**Prerequisites:** M2 complete; M3 enqueue interface available.

**Dependencies:** M2 and M3.

### Tasks

- **M5-T01** Implement PostgreSQL job records and idempotency constraints.
- **M5-T02** Implement atomic `FOR UPDATE SKIP LOCKED` claims.
- **M5-T03** Implement leases, owners, heartbeats, and stale recovery.
- **M5-T04** Implement retry classification, exponential backoff, jitter, and max attempts.
- **M5-T05** Implement dead-letter/manual-review handling.
- **M5-T06** Implement per-ticket concurrency protection and superseded-job detection.
- **M5-T07** Implement worker graceful shutdown and startup recovery.
- **M5-T08** Add worker health/readiness and job metrics.
- **M5-T09** Implement delivery job boundary with no transaction held during external calls.

### Expected deliverables

- Worker process.
- Durable job lifecycle.
- Retry/dead-letter behavior.
- Per-ticket serialization.
- Reliability test suite.

### Acceptance criteria

- Two workers cannot claim the same job.
- A crashed worker’s lease is recovered safely.
- External waits do not hold database transactions.
- Newer messages supersede stale processing work.
- Retry exhaustion creates an observable manual-review outcome.
- Shutdown does not lose claimed work.

### Required tests

Concurrent claim tests, lease expiry, heartbeat, crash recovery, retry timing, dead-letter, per-ticket contention, shutdown, and database outage tests.

### Failure and security considerations

Bound concurrency to protect providers and database connections. Do not store provider secrets or full prompts in job error messages.

### Definition of done

M5 is done when the worker can process safe fixture jobs repeatedly with proven recovery and no conflicting ticket processing.

### Blocking conditions

Duplicate claims, stale lease loss, unbounded retries, or inability to reconcile job and ticket state.

### Parallel opportunities

Worker mechanics can proceed in parallel with RAG implementation. AI workflow integration waits for both M4 and M5 exits.

## 11. M6 — AI Automation Workflow

**Objective:** Integrate classification, RAG, policy, validation, and safe delivery while operating only in Dry Run initially.

**Prerequisites:** M3, M4, and M5 complete.

**Dependencies:** M3, M4, M5.

### Tasks

- **M6-T01** Implement structured email category and priority classification.
- **M6-T02** Implement deterministic routing policy for sensitive, unsupported, and uncertain cases.
- **M6-T03** Build bounded conversation context with latest-message/version checks.
- **M6-T04** Integrate RAG retrieval and source references.
- **M6-T05** Implement response generation, clarification generation, and structured outputs.
- **M6-T06** Implement groundedness, safety, prompt-injection, and unsupported-claim validation.
- **M6-T07** Implement Live/Dry Run/Pause policy evaluation.
- **M6-T08** Implement final pre-send rechecks for mode, owner, version, and deduplication.
- **M6-T09** Implement autonomous delivery only behind Dry Run/Live Mode guard.
- **M6-T10** Implement audit events and redacted Langfuse traces.
- **M6-T11** Add explicit no-send test proof for Dry Run and Pause.

### Expected deliverables

- End-to-end AI processing job.
- Dry Run reports and drafts.
- Policy and validation result records.
- Safe delivery gate.

### Acceptance criteria

- Dry Run processes and records candidate responses but sends zero customer emails.
- Sensitive, billing, refund, security, attachment, unsupported, and prompt-injection scenarios escalate.
- Unsupported or conflicting evidence never produces an autonomous send.
- Human control and mode changes suppress sending at the final gate.
- A newer customer message makes an old run stale.
- Duplicate-send guard prevents repeated delivery decisions.

### Required tests

Classification/routing matrix, RAG integration, groundedness, prompt injection, Dry Run/Pause, stale version, human takeover race, duplicate delivery, and provider failure tests.

### Failure and security considerations

The LLM has no direct Gmail or database mutation tools. Application-level policy remains authoritative. Do not activate Live Mode in this milestone.

### Definition of done

M6 is done when Dry Run outputs are inspectable, deterministic safety gates pass, and zero-send evidence exists.

### Blocking conditions

Any unauthorized send, missing policy decision, untraceable source, stale response delivery, or unredacted trace.

### Parallel opportunities

Classification, policy tables, and response schemas can be developed in parallel with UI mock work. Delivery integration remains behind Dry Run guards.

## 12. M7 — Human Support Workflow

**Objective:** Give operators safe control of escalated conversations and AI-assisted drafting.

**Prerequisites:** M3 and M6 Dry Run workflow.

**Dependencies:** M3, M6.

### Tasks

- **M7-T01** Implement escalated queue queries, counts, priority, age, and reasons.
- **M7-T02** Implement durable take-control and release-control actions.
- **M7-T03** Implement conversation summaries with source/run metadata.
- **M7-T04** Implement AI draft generation, regeneration, and versioning.
- **M7-T05** Implement draft editing and explicit manual reply send.
- **M7-T06** Implement human resolution and Awaiting Customer transitions.
- **M7-T07** Implement follow-up reopening and suppression of conflicting AI work.
- **M7-T08** Add audit events for ownership, draft, send, and resolution actions.

### Expected deliverables

- Escalation queue API.
- Human ownership workflow.
- Draft and manual-reply services.
- Resolution/reopen behavior.

### Acceptance criteria

- Operator sees full conversation, summary, evidence, and escalation reason.
- Taking control prevents autonomous replies immediately.
- AI drafts are never sent without explicit operator action.
- Manual send and resolve are separate actions.
- Follow-up messages reopen relevant tickets without creating duplicates.
- Human and AI actions are distinguishable in audit and metrics.

### Required tests

Ownership races, draft version conflicts, regeneration, manual delivery idempotency, resolution criteria, reopening, and operator authorization tests.

### Failure and security considerations

Do not expose internal policy or secrets in customer drafts. Prevent stale draft overwrites and require explicit confirmation for external sends.

### Definition of done

M7 is done when an operator can safely own, draft, send, and resolve an escalated ticket end to end.

### Blocking conditions

Human takeover does not suppress AI, drafts can be sent implicitly, or resolution type cannot be trusted.

### Parallel opportunities

Escalation API and draft service can proceed in parallel. UI implementation can use approved schemas and mocks.

## 13. M8 — Production-Quality Frontend

**Objective:** Deliver the internal dashboard against stable API contracts.

**Prerequisites:** M2 auth, M3 ticket APIs, and M7 human workflow contracts; M6 mode contract.

**Dependencies:** API schemas must be versioned and reviewed before parallel frontend work.

### Tasks

- **M8-T01** Build application shell, navigation, authentication boundary, and error boundary.
- **M8-T02** Build dashboard overview metrics with freshness/denominator labels.
- **M8-T03** Build searchable/filterable/paginated ticket inbox.
- **M8-T04** Build conversation detail with messages, evidence, summary, and audit state.
- **M8-T05** Build escalation queue with ownership and priority indicators.
- **M8-T06** Build AI draft editor, regeneration, manual reply, and resolution controls.
- **M8-T07** Build Live/Dry Run/Pause settings with confirmation and status feedback.
- **M8-T08** Implement TanStack Query cache/invalidation rules and conflict refresh behavior.
- **M8-T09** Add responsive desktop/tablet/mobile layouts and keyboard accessibility.
- **M8-T10** Add loading, empty, error, stale, retry, disabled, and success states.
- **M8-T11** Add Vitest, React Testing Library, and Playwright critical workflows.

### Expected deliverables

- Usable responsive dashboard.
- API-integrated ticket and escalation flows.
- Accessible state handling.
- Frontend test suite.

### Acceptance criteria

- Authenticated operator can complete the full human-support workflow.
- Inbox filters and pagination preserve URL/shareable state where appropriate.
- Unsafe actions are visibly gated but remain backend-authorized.
- UI never shows a failed processing attempt as resolved.
- Core flows work at supported desktop and mobile sizes.

### Required tests

Component tests, query/mutation cache tests, keyboard navigation, responsive smoke tests, auth redirect, operator flow, and Playwright send/resolve conflict scenarios.

### Failure and security considerations

Do not embed backend secrets or provider calls. Sanitize rendered email content and clearly distinguish customer content from internal evidence.

### Definition of done

M8 is done when the dashboard is usable, accessible, API-integrated, and tested against the approved contracts.

### Blocking conditions

Unstable API schemas, missing empty/error states, inaccessible critical actions, or frontend-only security assumptions.

### Parallel opportunities

Frontend shell, dashboard, inbox, and design-system work can proceed in parallel using mocked API fixtures after M2/M3 schemas are approved. Backend agents must not silently change response shapes.

## 14. M9 — Evaluation, Observability, and Hardening

**Objective:** Measure quality and reliability against PRD definitions and close safety gaps before deployment.

**Prerequisites:** M4–M8 feature paths exist.

**Dependencies:** Complete trace IDs, metric definitions, evaluation dataset, and test fixtures.

### Tasks

- **M9-T01** Complete Langfuse traces with redaction and provider metadata.
- **M9-T02** Complete structured logging, correlation IDs, health/readiness, and worker health.
- **M9-T03** Prepare 100–200 scenario evaluation dataset with labels and synthetic data.
- **M9-T04** Run classification accuracy evaluation.
- **M9-T05** Run retrieval Recall@K, Precision@K, MRR, and nDCG evaluation.
- **M9-T06** Run groundedness, faithfulness, answer correctness, and abstention evaluation.
- **M9-T07** Run sensitive escalation recall and policy-routing evaluation.
- **M9-T08** Run prompt-injection, data-leakage, duplicate email, and duplicate-send tests.
- **M9-T09** Run stale-response, mode-change, ownership, job-lease, and race-condition tests.
- **M9-T10** Run authentication, authorization, redaction, and secret-scanning checks.
- **M9-T11** Measure latency, token use, cost, queue wait, retrieval, reranking, and delivery outcomes.
- **M9-T12** Produce a target-versus-measured report with denominator definitions.

### Expected deliverables

- Evaluation dataset/version.
- Reproducible evaluation report.
- Security and reliability hardening report.
- Performance/cost baseline.
- Remediation backlog.

### Acceptance criteria

- Results distinguish target from measured outcome.
- Autonomous resolution is measured using PRD resolution criteria, not sent-email count.
- Sensitive-query escalation recall is reported on the defined dataset.
- No unresolved critical security, duplicate-send, or stale-response defect remains.
- Latency and cost are known for representative scenarios.

### Required tests

Full backend/frontend/integration/e2e suite, provider failure simulation, load/concurrency tests at expected volume, and human review of representative AI outputs.

### Failure and security considerations

If any critical metric is below target, keep Live Mode disabled and document remediation. Do not tune thresholds on the same data used for final claims without a held-out set.

### Definition of done

M9 is done when the team has evidence to decide whether a controlled pilot is safe, not when every target is automatically achieved.

### Blocking conditions

Unmeasured targets, missing denominator, critical security issue, duplicate outbound response, failed sensitive escalation, or unreviewed provider-data exposure.

### Parallel opportunities

Evaluation, security, performance, and frontend hardening can proceed in parallel with a single report owner consolidating evidence.

## 15. M10 — Deployment and Release

**Objective:** Deploy a controlled, recoverable system and activate automation only through explicit approval.

**Prerequisites:** M9 readiness evidence and approved operational owners.

**Dependencies:** M9 plus all mandatory M1 validations.

### Tasks

- **M10-T01** Build production frontend, API, poller, worker, and Nginx images.
- **M10-T02** Create Docker Compose production configuration with health checks and restart policies.
- **M10-T03** Provision/configure AWS EC2 Ubuntu environment using secret placeholders and secure access.
- **M10-T04** Configure Nginx, HTTPS, renewal, security headers, and origin policy.
- **M10-T05** Apply Alembic migrations with direct Neon connection.
- **M10-T06** Configure external Pinecone, Cognito, Gmail, Anthropic, embedding, reranker, and Langfuse settings.
- **M10-T07** Add GitHub Actions CI/CD gates and deployment validation.
- **M10-T08** Test restart, worker recovery, poller cursor recovery, and database/provider failure behavior.
- **M10-T09** Validate rollback procedure and preserve ambiguous deliveries.
- **M10-T10** Run a Dry Run pilot with controlled support data and no automatic send.
- **M10-T11** Hold production readiness review with engineering, product, and support owners.
- **M10-T12** Activate Live Mode only after explicit written approval and monitoring readiness.

### Expected deliverables

- Production images and Compose deployment.
- HTTPS dashboard/API.
- CI/CD workflow.
- Migration and rollback runbook.
- Dry Run pilot report.
- Production readiness decision.

### Acceptance criteria

- All four runtime surfaces are healthy and observable.
- Secrets are injected securely and absent from images/logs/frontend.
- Migrations and rollback strategy are verified.
- Dry Run pilot sends zero automatic customer emails.
- Live Mode activation requires an explicit approval record.
- Post-activation monitoring and Pause control are tested.

### Required tests

Container health, HTTPS, CI/CD, migration, restart/recovery, backup/restore or branch recovery, Dry Run no-send, controlled recipient delivery if approved, and Pause Mode activation.

### Failure and security considerations

If production behavior is uncertain, activate Pause Mode and keep Live Mode disabled. Never use real credentials from a pasted/local prototype without rotation and secret review.

### Definition of done

M10 is done only after readiness approval, not after a successful container start.

### Blocking conditions

Failed rollback, missing monitoring, unrotated secrets, failed Dry Run pilot, missing operator owner, or no explicit Live Mode approval.

### Parallel opportunities

Image hardening, CI/CD, Nginx configuration, and runbook drafting can proceed in parallel after M9 contracts are stable. Production activation remains sequential.

## 16. Multi-Agent Development Strategy

### Agent roles

| Agent | Owns | Does not own |
|---|---|---|
| Backend implementation agent | FastAPI, domain modules, DB, Gmail, jobs, AI orchestration | Frontend design or unapproved contract changes |
| Frontend implementation agent | React dashboard, auth UI, query integration, accessibility | Backend auth truth, schema migrations, provider secrets |
| RAG/evaluation agent | Ingestion, retrieval, evaluation, source traceability | Ticket mutations or email delivery |
| Review/testing agent | Cross-cutting tests, security review, race review, evidence report | Feature implementation unless assigned a defect |
| Release/operations agent | Docker, CI/CD, health, deployment/runbooks | Product policy or model/provider selection |

### Branch/worktree coordination

- Use one milestone branch for integrated work.
- Use separate backend and frontend worktrees when both are active.
- Keep architecture and contract changes on a designated coordination branch.
- One owner approves changes to database schema, API response contracts, ticket states, and environment variable names.
- Agents rebase or merge only through reviewed checkpoints; do not use destructive Git resets.
- Every handoff includes changed files, tests run, known failures, and contract impact.

### Integration checkpoints

- **CP-0:** Foundation safe and CI green.
- **CP-1:** Provider validation report accepted.
- **CP-2:** DB/auth contract accepted.
- **CP-3:** Ticket/email contract accepted.
- **CP-4:** RAG result/evidence contract accepted.
- **CP-5:** Worker/job contract accepted.
- **CP-6:** Dry Run automation integrated.
- **CP-7:** Human workflow and frontend integrated.
- **CP-8:** Evaluation/readiness review accepted.

No agent should continue past a checkpoint if its dependency contract is failing.

## 17. Frontend/Backend Parallel Work Matrix

| Workstream | Can start after | Mockable contract | Integration checkpoint |
|---|---|---|---|
| Frontend auth shell | M1 Cognito claims | Auth/session fixture | CP-2 |
| Dashboard overview | M2 metric response shape | Metric fixtures | CP-7 |
| Ticket inbox | M3 ticket list schema | Paginated fixtures | CP-3 |
| Conversation detail | M3 message/evidence schema | Thread fixtures | CP-3/CP-4 |
| Escalation queue | M3 escalation schema | Escalation fixtures | CP-7 |
| Draft editor | M7 draft/reply schema | Draft mutation fixtures | CP-7 |
| Automation controls | M6 mode schema | Mode/conflict fixtures | CP-6/CP-7 |
| Accessibility/responsive work | M0 shell | Static component fixtures | CP-7 |

Frontend mocks must be labeled as mocks and must not be mistaken for live provider verification.

## 18. Progress Checklist

This checklist is maintained during implementation and must link each checked item to evidence.

### Foundation and validation

- [ ] M0-T01 through M0-T11 complete with CI evidence.
- [ ] BLK-001 credentials rotated/revoked.
- [ ] BLK-002 ignore rules and `.env.example` verified.
- [ ] M1-T01 through M1-T11 validation report accepted.

### Core platform

- [ ] M2 database/auth tests pass.
- [x] M3 ticket/Gmail/delivery tests pass. Evidence: 24 backend tests, controlled Gmail full-sync/cursor-recovery fixtures, ticket pagination/escalation API tests, delivery idempotency/ambiguity tests, and Neon migration `0002_m3_ticket_email`.
- [x] M5 worker reliability tests pass. Evidence: 35 backend tests, worker
  claim/lease/heartbeat/recovery/retry/dead-letter/supersede contract tests,
  migration `0004_m5_worker`, and Ruff validation.

### AI and support

- [x] M4 RAG baseline and source traceability accepted. Evidence: 52 backend
  tests, 12-document/45-chunk ingestion, 1024-dimension Pinecone vector-index
  validation, Swagger search/answer routes, lexical baseline recall@3 `0.80`,
  and live hybrid dense+BM25+RRF recall@3 `1.00` on five approved cases.
- [x] M6 Dry Run workflow implemented. Evidence: deterministic classification
  and routing gates, worker draft generation, grounded source-linked drafts,
  audit events, provider-failure recording, and a fail-closed zero-send guard.
  Controlled end-to-end mailbox validation remains pending.
- [x] M7 human ownership and draft workflow implemented. Evidence:
  transactional take/release/resolve actions, versioned draft generation and
  regeneration, edit/discard, conflict checks, operator audit events, and an
  explicit policy-gated Gmail delivery boundary with idempotent attempts.
  Controlled recipient validation remains pending.
- [x] M8 dashboard and frontend tests pass. Evidence: authenticated live
  FastAPI reads and mutations for dashboard, tickets, escalations, drafts,
  replies, and automation settings; 23 frontend tests, typecheck, and build.

### Readiness and release

- [ ] M9 target-versus-measured report reviewed.
- [ ] No critical security/race/duplicate-send defect open.
- [ ] M10 deployment/rollback/Dry Run pilot accepted.
- [ ] Live Mode approval recorded separately.

Current remaining work is concentrated in controlled provider validation and
release hardening: run the Gmail poller against a controlled mailbox, verify
the guarded Live Mode sender with a controlled recipient, review evaluation
and security evidence, and complete deployment/rollback/pilot work. Dry Run
and Pause remain safe; Live Mode now sends only after the final policy gate.

## 19. Unresolved Dependencies and Decision Log

| Decision | Owner | Needed by | Current state |
|---|---|---|---|
| Supported Python version and package compatibility | Engineering | M0/M1 | Validate against lockfile and CI |
| Credential rotation and secret storage | Security/owner | M0 | Blocking |
| Embedding provider/model/dimension | AI/platform owner | M1/M4 | Pending provider validation |
| Reranker native endpoint/fallback | AI/platform owner | M1/M4 | Pending provider validation |
| Cognito pool/client/admin subject | Platform owner | M1/M2 | Pending environment confirmation |
| Gmail OAuth scopes and support mailbox | Support/platform owner | M1/M3 | Pending controlled validation |
| Evaluation dataset owner and review process | Product/support | M9 | Pending |
| Resolution observation window | Product/support | M9/M10 | TBD in PRD |
| Data/log/trace retention | Security/product | M9/M10 | TBD in PRD |
| Expected daily/peak email volume | Support/product | M9/M10 | TBD in PRD |
| Live Mode approver and operating owner | Product/support | M10 | Pending |

## 20. Final Readiness Gates

Live Mode must remain disabled until all gates pass:

1. Credentials are rotated, managed, and absent from source/logs/images.
2. Mandatory providers have current validation evidence.
3. Database migrations and backup/recovery process are tested.
4. Gmail deduplication, threading, loop prevention, and delivery reconciliation pass.
5. Worker leases, retries, stale recovery, and per-ticket serialization pass.
6. RAG source traceability, safe abstention, and evaluation baseline pass.
7. Human takeover blocks autonomous sending.
8. Dry Run and Pause Mode have zero-send evidence.
9. Evaluation results are measured with defined denominators and reviewed by humans.
10. Monitoring, alert ownership, rollback, and Pause controls are operational.
11. Product/support explicitly approve the controlled activation.

This plan is execution-ready only after the blockers and unresolved decisions above have named owners and evidence dates. It intentionally does not implement application code.

