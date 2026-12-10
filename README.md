# Taskflow AI Support Automation

An internal support workbench that turns incoming Gmail conversations into tickets, prepares evidence-backed AI replies, and routes sensitive or uncertain cases to a human operator. The React dashboard provides an inbox, conversation history, escalation queue, draft editor, operational metrics, and automation controls.

> **Project status:** The application is implemented and locally tested, but it is **not production ready**. Controlled end-to-end Gmail delivery, duplicate-send verification, broader AI evaluation, and release security checks remain open. Keep automatic delivery in **Dry Run** or **Pause** until the [M9 readiness gates](docs/IMPLEMENTATION_PLAN.md) are reviewed and Live Mode is explicitly approved.

## What it does

1. A Gmail poller reads new messages from one configured support mailbox using a durable history cursor. It normalizes content, associates messages with Gmail-thread-based tickets, and creates processing jobs.
2. A PostgreSQL-backed worker claims jobs, classifies the latest customer message, and applies deterministic routing rules. Security, billing, attachment-dependent, and uncertain requests are directed to human review.
3. Eligible requests retrieve approved knowledge through the RAG pipeline. Anthropic Claude drafts a customer-facing answer from selected evidence, with source references retained for review.
4. Operators can inspect the conversation, take control, generate or edit drafts, send an explicit manual reply, and resolve the ticket. Human ownership suppresses autonomous sending.
5. The delivery boundary checks the persisted automation mode, ticket ownership and version, evidence, and duplicate-delivery state before an automatic send. Ambiguous Gmail outcomes require reconciliation.

**Automation modes:** Dry Run processes messages and records drafts without automatic email; Pause stops automatic processing and delivery; Live permits eligible automatic replies after backend safety checks. Changing the dashboard control does not bypass those checks.

## Architecture and stack

| Layer | Technology | Responsibility |
| --- | --- | --- |
| Dashboard | React, Vite, TypeScript, TanStack Query, Tailwind CSS | Operator workflows and API-backed views |
| API | FastAPI, Pydantic | Cognito-protected `/api/v1` routes and application services |
| Persistence | Neon PostgreSQL, SQLAlchemy async, Alembic | Tickets, messages, jobs, drafts, settings, audits, delivery ledger |
| Mailbox | Gmail API | Incremental intake and guarded outbound delivery |
| AI and retrieval | LangChain, Anthropic Claude, embeddings, Pinecone, reranking | Grounded draft generation and source traceability |
| Observability | Langfuse and application logs | AI and operational diagnostics |

The API, Gmail poller, and worker are separate runtime responsibilities in one backend codebase. `backend.app.runtime_runner` runs the poller and worker together for local development. The poller defaults to a configurable 10-second interval; actual response time also includes queue and AI provider latency.

## Local development

### Prerequisites

- Python **3.14+**, [`uv`](https://docs.astral.sh/uv/), Node.js, and npm.
- A PostgreSQL database and a Cognito user pool with a **public browser app client without a client secret**.
- Provider accounts and credentials for the integrations you intend to exercise. Health checks can run without all providers; dependent workflows fail closed when configuration is missing.

### Configure

From the repository root, copy `.env.example` to `.env` and `frontend/.env.example` to `frontend/.env`. Fill in values for your own environment. The backend uses `DATABASE_URL` for application traffic and `DATABASE_URL_UNPOOLED` for Alembic migrations. Set the frontend API base URL to `http://127.0.0.1:8000/api/v1` or the matching local API origin.

The frontend Cognito region, user pool ID, and app client ID must match the backend settings. `COGNITO_AUTHORIZED_ADMIN_SUB` limits API access to the designated operator. Only public Cognito identifiers and the API URL belong in `VITE_*` variables. Never commit `.env`, `frontend/.env`, `credentials.json`, or `token.json`.

Gmail OAuth setup is available through `gmail_setup.py` for a controlled development mailbox. It reads a local `credentials.json` and writes a local `token.json`; both are Git-ignored. Do not use a production customer mailbox for an unreviewed Live test. The sample `knowledge_base/` corpus describes a **fictional TaskFlow product** and is for development and evaluation, not real customer guidance.

### Install and start

Run from the repository root:

```powershell
uv sync
npm ci --prefix frontend
uv run alembic upgrade head
```

Start each long-running command in its own terminal:

```powershell
uv run uvicorn backend.app.main:app --reload --port 8000
npm run dev --prefix frontend
uv run python -m backend.app.runtime_runner
```

Open the frontend URL printed by Vite. The API health endpoint is `http://127.0.0.1:8000/health`. Stop a local server with `Ctrl+C` in its terminal. Start only one frontend dev server and one poller/worker runtime for the same local environment.

### Safe workflow test

1. Confirm the dashboard shows **Dry Run**. Do not enable Live for a routine local test.
2. Send a new question from a separate test mailbox to the configured support address, such as “How do I create a workspace and project in TaskFlow?”
3. Check the runtime logs, ticket inbox, and generated draft. A sensitive or unsupported question should enter human review.
4. Confirm that no automatic customer email was sent. A draft in the dashboard is not a delivery receipt.

The initial Gmail cursor can be bootstrapped to the current mailbox position with `uv run python -m backend.app.gmail.poller --bootstrap`. This intentionally skips historical mail. Do this only when establishing a new test cursor; resetting an existing cursor changes which messages the poller will see.

## Quality checks

```powershell
uv run pytest -q
uv run ruff check backend tests
npm run typecheck --prefix frontend
npm run lint --prefix frontend
npm run test --prefix frontend -- --maxWorkers=1
npm run build --prefix frontend
```

External services are mocked or isolated in many automated tests. A passing suite does not establish live Gmail delivery or production readiness. Remaining gates are tracked in the [implementation plan](docs/IMPLEMENTATION_PLAN.md).

## Repository guide

| Path | Contents |
| --- | --- |
| `backend/app/api/` | Versioned HTTP routes |
| `backend/app/auth/` | Cognito access-token verification and admin authorization |
| `backend/app/gmail/` | Gmail sync, normalization, poller, and sender |
| `backend/app/jobs/` | Durable job claiming and worker runtime |
| `backend/app/automation/` | Classification, routing, and processing workflow |
| `backend/app/rag/` | Knowledge ingestion, retrieval, grounding, and evaluation |
| `backend/app/drafts/`, `backend/app/email_delivery/` | Draft and guarded delivery services |
| `backend/migrations/` | Alembic schema revisions |
| `frontend/src/` | Dashboard features and shared API client |
| `knowledge_base/` | Fictional development knowledge corpus |
| `tests/`, `frontend/src/**/*.test.*` | Backend and frontend tests |

For product requirements and design decisions, see the [PRD](docs/PRD.md), [tech stack](docs/TECH_STACK.md), [architecture](docs/ARCHITECTURE.md), [RAG architecture](docs/RAG_ARCHITECTURE.md), and [implementation plan](docs/IMPLEMENTATION_PLAN.md). The [frontend guide](frontend/README.md) covers browser configuration.

## Release status and security

Live Mode is **not approved for production**. Remaining work includes a controlled inbound-to-draft journey, exactly-one Gmail reply in the same thread, retry and ambiguous-delivery reconciliation, a reviewed held-out AI evaluation set, credential rotation and secret review, and deployment/rollback evidence. See the [implementation plan](docs/IMPLEMENTATION_PLAN.md) for the open gates.

Before publishing or deploying, review every staged file, rotate any credentials previously exposed in shared copies or logs, and inject secrets through secure environment configuration. Local credentials may exist in ignored files; their presence does not constitute deployment approval.
