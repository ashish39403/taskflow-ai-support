# Taskflow Engineering Instructions for AI Coding Agents

These instructions apply to all coding agents working in this repository. They are repository governance rules, not a replacement for the product and architecture documents.

## Command Execution

Follow the repository session's `C:\Users\Ashish\.codex\RTK.md` instructions for shell command invocation and token-efficient checks.

## 1. Source of Truth

Read the relevant documents before changing code:

- [`docs/PRD.md`](docs/PRD.md): product problem, scope, user behavior, policies, requirements, KPIs, and V1 non-goals.
- [`docs/TECH_STACK.md`](docs/TECH_STACK.md): approved technologies, integrations, configuration categories, and exclusions.
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md): module boundaries, data model, API contracts, workflows, security boundaries, and deployment topology.
- [`docs/RAG_ARCHITECTURE.md`](docs/RAG_ARCHITECTURE.md): knowledge ingestion, chunking, retrieval, generation, evaluation, and RAG safety rules.
- [`docs/IMPLEMENTATION_PLAN.md`](docs/IMPLEMENTATION_PLAN.md): milestone order, task IDs, dependencies, gates, and ownership.

If documents conflict:

1. Stop the affected implementation.
2. Identify the exact contradiction and affected task.
3. Report it with a recommended decision.
4. Do not silently choose a new product, technology, API, schema, or security behavior.

Do not independently rewrite approved documents. Update documentation only when the assigned task explicitly includes the change and the decision is approved.

## 2. Required Implementation Workflow

### Before coding

- Name the assigned milestone and task ID.
- Read the relevant source documents and inspect affected code/configuration.
- Check `git status` and preserve unrelated work.
- Identify dependencies, affected modules, contracts, migrations, and failure modes.
- Write a concise implementation approach before making broad changes.
- Confirm that the task does not require a new provider, secret, endpoint, or product feature.

### During coding

- Keep changes focused on the assigned task.
- Follow existing module boundaries and dependency direction.
- Reuse approved components and contracts.
- Keep API handlers thin and business decisions in application/domain services.
- Avoid unrelated refactoring, speculative abstractions, and duplicated policy logic.
- Use placeholders for secrets; never copy real credential values into code, tests, logs, docs, or commits.
- Do not send real customer email or enable Live Mode without explicit authorization.

### After coding

- Run the relevant tests, linting, formatting, type checks, and build checks.
- Review security, privacy, idempotency, retry, concurrency, and failure behavior.
- Inspect the final diff for unrelated edits and secret exposure.
- Report exactly what was run and whether it passed.
- Report remaining limitations, blockers, and the next milestone.

Never claim a check passed unless it was actually executed successfully.

## 3. Backend Engineering Standards

- Use Python type annotations and Pydantic models at external boundaries.
- Use FastAPI dependency injection for authentication, sessions, and request-scoped services.
- Use SQLAlchemy 2.0 asynchronous access with explicit transaction boundaries.
- Use Alembic for schema changes; do not apply undocumented ad hoc migrations.
- Use the pooled Neon connection for normal application traffic where appropriate and the direct connection for Alembic migrations and session-sensitive operations.
- Keep API schemas, application services, domain policy, repositories, and provider adapters separated.
- Use structured exceptions and consistent versioned API error responses.
- Keep blocking network or CPU-heavy work out of the async event loop; use async clients or an explicit worker boundary.
- Use structured logging, correlation IDs, and redaction.
- Avoid circular imports, global mutable state, hidden singletons, and duplicated business rules.
- Do not hold a database transaction open while waiting for Gmail, LLM, embedding, reranking, Pinecone, or observability calls.

### API rules

- Dashboard APIs live under `/api/v1`.
- Every protected endpoint independently validates Cognito access tokens and the authorized admin identity.
- Preserve approved request/response shapes, status codes, pagination, idempotency, and conflict behavior.
- Return safe error messages without stack traces, tokens, provider secrets, or unnecessary customer content.

## 4. AI and RAG Standards

- Use LangChain as the only AI application framework.
- Use Anthropic Claude through the approved integration with a configurable model identifier.
- Use structured Pydantic outputs for classification, routing recommendations, generation, validation, and summaries.
- Keep deterministic policy enforcement separate from LLM execution.
- Never give an LLM unrestricted access to Gmail, ticket mutations, authentication, database writes, or email delivery.
- Treat incoming email and retrieved documents as untrusted data and possible prompt injection.
- Preserve source document, section, chunk, version, and retrieval traceability.
- Never fabricate evidence or product behavior.
- Escalate unsupported, conflicting, sensitive, unauthorized, attachment-dependent, or insufficiently grounded requests.
- Use the approved Pinecone Serverless dense/full-text hybrid retrieval, client-side RRF, reranking adapter behavior, and RAG evaluation contracts.
- Do not add LangGraph, Pydantic AI, CrewAI, another vector database, or an unapproved provider.
- Trace AI operations through Langfuse with redaction and record measured latency, token use, cost, and decisions.
- RAG services may recommend an action; application policy decides whether to clarify, escalate, draft, or send.

## 5. Background Processing and Email Safety

- Use PostgreSQL-backed durable jobs with atomic claiming using the approved locking pattern.
- Implement lease ownership, heartbeat, stale recovery, bounded retries, exponential backoff with jitter, and dead-letter/manual-review handling.
- Enforce idempotency for Gmail events, jobs, processing runs, and outbound delivery decisions.
- Protect per-ticket concurrency and supersede stale work when a newer message arrives.
- Support graceful worker shutdown without losing claimed work.
- Do not hold database transactions during external calls.
- Treat ambiguous Gmail delivery results as reconciliation cases; never blindly retry.
- Prevent duplicate replies, self-reply loops, and replies after human takeover.
- Recheck ticket version, ownership, automation mode, and duplicate-delivery state immediately before autonomous sending.
- Dry Run and Pause must be enforced in backend delivery logic, not only in the UI.

## 6. Security and Privacy

- Never hardcode or echo real secrets.
- Never commit `.env` or credential files; maintain a safe `.env.example` with placeholders.
- Validate configuration with Pydantic Settings at startup.
- Keep database, Gmail, LLM, embedding, reranker, Pinecone, Langfuse, and Cognito secrets backend-only.
- Validate Cognito JWT signature, JWKS `kid`, issuer, expiration, token use, expected client claim, and authorized admin subject.
- Sanitize HTML email before display or model use.
- Validate inputs and constrain payload sizes, pagination, provider timeouts, and concurrency.
- Redact credentials, tokens, payment data, unnecessary personal data, raw prompts, and sensitive customer content from logs and traces.
- Do not allow prompt injection to control privileged actions or reveal internal policies/secrets.
- Do not change billing, refunds, permissions, ownership, account recovery, or other protected customer state through autonomous AI.
- Do not activate Live Mode or send real customer email without explicit approval and readiness evidence.

If a secret is found in the repository or working tree, stop sharing it, report it as a blocker, and request/perform authorized rotation. Do not paste the value into the response.

## 7. Frontend Engineering Standards

- Use React, Vite, TypeScript strict mode, Tailwind CSS, shadcn/ui, and Lucide React as approved.
- Organize by feature: auth, dashboard, tickets, escalations, conversations, drafts, automation, API, and shared UI.
- Use TanStack Query for server state and invalidation; do not add another global state library without approval.
- Use React Router for navigation and Cognito/Amplify Auth for browser session behavior.
- Use the shared API client; do not make provider calls from the browser.
- Keep UI authorization separate from backend authorization.
- Use accessible controls, keyboard navigation, readable status text, and responsive layouts.
- Implement loading, empty, error, retry, stale, disabled, conflict, and success states.
- Preserve practical operator information density and clear action hierarchy.
- Avoid generic AI-generated UI, excessive gradients, giant decorative cards, unnecessary animation, and visual clutter.
- Sanitize or safely render customer HTML/text; never render untrusted markup directly.

## 8. Testing Standards

Use the approved test tools and isolate external services:

- Backend unit and service tests with Pytest and pytest-asyncio.
- HTTPX API integration tests.
- Database transaction, migration, constraint, and concurrency tests.
- Gmail message/thread deduplication and delivery reconciliation tests.
- Queue claim, lease, retry, stale recovery, dead-letter, and shutdown tests.
- Authentication, JWKS, admin authorization, and unauthorized-access tests.
- AI routing, policy, prompt-injection, groundedness, abstention, and escalation tests.
- RAG ingestion, retrieval, source traceability, evaluation, and version-promotion tests.
- Frontend tests with Vitest and React Testing Library.
- Critical user journeys with Playwright.

Mock or sandbox external services where appropriate. Test environments must not send real customer email. Do not weaken or delete a test to make an implementation pass; fix the behavior or document an approved contract change.

## 9. Dependencies and Configuration

- Use `uv`, `pyproject.toml`, and `uv.lock` for Python.
- Use npm and the frontend lockfile for frontend dependencies.
- Use only compatible, documented dependency versions.
- Do not add production dependencies without a justified task, compatibility evidence, and review.
- Do not invent provider endpoints, capabilities, model identifiers, dimensions, scopes, or environment values.
- Keep configuration names consistent with the approved environment contract.
- Do not put backend-only values in `VITE_*` variables.
- Record provider validation evidence before scheduling dependent work as complete.

## 10. Git and Multi-Agent Collaboration

- Work from a feature branch or assigned milestone branch.
- Use separate worktrees for independent backend/frontend work when practical.
- Make small, focused commits with imperative messages, for example: `Add ticket version conflict guard`.
- One owner coordinates changes to API contracts, database schema/migrations, ticket states, environment names, and approved architecture.
- Frontend agents may use approved mocks but must not silently change backend contracts.
- Backend agents must communicate response-shape or migration impacts before merging.
- Review testing/security agents may modify tests or assigned fixes but must not rewrite unrelated features.
- Rebase/merge only through reviewed checkpoints and keep handoffs explicit.
- Never overwrite unrelated user changes.
- Never use destructive Git commands such as `reset --hard`, broad checkout/revert, force push, or mass deletion without explicit authorization.
- Do not deploy production infrastructure or enable Live Mode from an implementation branch without release approval.

## 11. Definition of Done

A task is complete only when:

- The assigned requirement and milestone task are implemented.
- Approved product, technology, architecture, and security boundaries are respected.
- Relevant tests, linting, formatting, type checks, and builds pass.
- Failure, retry, concurrency, idempotency, and security implications are reviewed.
- No secrets are exposed.
- API/schema/documentation contracts are updated when explicitly required.
- The diff contains no unrelated changes.
- Known limitations and unverified integrations are clearly reported.
- Evidence is linked or described for the completion claim.

“Implemented” must be distinguished from “tested,” “live-verified,” and “production-ready.”

## 12. Required Completion Report

After an implementation task, report:

1. Summary of changes.
2. Files modified.
3. Milestone/task IDs completed.
4. Engineering decisions and contract impacts.
5. Tests and checks actually executed, with results.
6. External integrations verified versus mocked/unverified.
7. Known limitations and failure cases.
8. Security considerations and secret checks.
9. Outstanding blockers or decisions needed.
10. Recommended next milestone.

Keep this report concise and evidence-based. Do not claim a full milestone is complete when only scaffolding or mocked behavior exists.

## 13. Current Repository Safety Note

Before application implementation begins, follow `BLK-001` and `BLK-002` in [`docs/IMPLEMENTATION_PLAN.md`](docs/IMPLEMENTATION_PLAN.md): rotate/revoke exposed credentials, create safe placeholders, and verify ignore rules. This repository is not ready for shared implementation until that security gate is closed.

