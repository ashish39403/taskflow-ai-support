# Taskflow AI Customer Support Automation System

## 1. Introduction and Engineering Objectives

This document defines the approved V1 technology choices for the Taskflow AI Customer Support Automation System. It translates the approved product requirements in [`PRD.md`](./PRD.md) into a practical, production-oriented stack without defining the full system architecture, database schema, API contracts, or implementation plan.

### Engineering objectives

- Build a reliable internal support application for one Taskflow Gmail account.
- Keep automation decisions observable, testable, and under deterministic application control.
- Keep the V1 deployment simple enough to operate on a small infrastructure footprint.
- Separate the web API, Gmail synchronization, and background processing processes while sharing one backend codebase.
- Make provider-specific AI, embedding, reranking, authentication, and database settings configurable.
- Protect customer data, credentials, and internal knowledge from accidental exposure.
- Prefer explicit modules and stable boundaries over unnecessary frameworks or microservices.

### Decision status

| Status | Meaning |
|---|---|
| Finalized | Approved by the product and technical brief; implementation should use it unless a blocker is documented. |
| Configurable | The technology is selected, but a model, endpoint, region, or provider-specific value remains environment-specific. |
| Optional | Useful only if a later validation proves its value; not a V1 dependency. |
| Pending validation | Must be tested or confirmed before implementation or production rollout. |

## 2. Technology Stack Overview

| Area | V1 selection | Status |
|---|---|---|
| Frontend | React, Vite, TypeScript strict mode, Tailwind CSS, shadcn/ui, Lucide React | Finalized |
| Frontend data and routing | TanStack Query, React Router, React Hook Form, Zod, Recharts | Finalized |
| Frontend authentication | AWS Amplify Auth with Amazon Cognito User Pools | Finalized |
| Backend | Python, FastAPI, Pydantic, Pydantic Settings, SQLAlchemy 2.0, asyncpg, Alembic, Uvicorn, HTTPX, uv | Finalized |
| Backend shape | Modular monolith with separate API, Gmail poller, and worker processes | Finalized |
| LLM framework | LangChain only | Finalized |
| Primary LLM | Anthropic Claude through `langchain-anthropic` | Finalized; model configurable |
| Embeddings | OpenAI-compatible embedding API through `langchain-openai` | Finalized; provider configurable |
| Vector database | Pinecone Serverless Document Index with dense, full-text, hybrid, and metadata-filtered retrieval | Finalized |
| Sparse/full-text retrieval | Pinecone full-text search with client-side RRF fusion | Finalized with validation |
| Reranking | Existing third-party reranking API | Finalized provider; endpoint capability pending validation |
| Primary database | Neon PostgreSQL | Finalized |
| Background jobs | PostgreSQL-backed durable queue and Python asyncio worker | Finalized |
| Gmail | Gmail API, Google OAuth 2.0, Google client libraries, standard email library, BeautifulSoup4 | Finalized |
| AI observability | Langfuse with LangChain integration | Finalized |
| AI evaluation | Ragas plus custom Python evaluation suite | Finalized with compatibility validation |
| Application observability | Structlog, correlation IDs, health/readiness endpoints | Finalized |
| Deployment | AWS EC2, Ubuntu, Docker Compose, Nginx, Let's Encrypt, GitHub Actions | Finalized |

## 3. Frontend Technologies

### React and Vite

**Responsibility:** Build the internal support dashboard and its authenticated client application.

**Why selected:** React supports the modular dashboard, ticket detail views, forms, loading states, and responsive interaction patterns required by the PRD. Vite provides a small, fast development and production build workflow without requiring a larger full-stack framework.

**Integration:** React consumes authenticated FastAPI endpoints, uses TanStack Query for server state, React Router for protected routes, and shadcn/ui components styled with Tailwind CSS.

**Production considerations:** Keep the frontend as a browser client. Do not put Gmail, database, LLM, embedding, reranking, Langfuse secret, or Cognito admin credentials in the browser bundle.

### TypeScript with strict checking

**Responsibility:** Provide compile-time safety for dashboard state, API responses, forms, and reusable UI components.

**Why selected:** Strict TypeScript reduces errors in complex ticket states, automation modes, paginated results, and success/error states.

**Production considerations:** API response types must be treated as client contracts without moving business authorization into TypeScript. Runtime validation remains necessary for external data.

### Tailwind CSS and shadcn/ui

**Responsibility:** Provide maintainable styling primitives and accessible dashboard components.

**Why selected:** They support a consistent, responsive internal tool while allowing the product team to control visual design without introducing a large component framework runtime.

**Trade-off:** Component source is owned by the application, so accessibility and upgrade responsibility remains with the team. Do not add large visual libraries for decoration.

### Lucide React

**Responsibility:** Consistent interface icons for ticket state, priority, actions, and navigation.

**Production considerations:** Icons must supplement text and accessible labels; color or icon shape alone must not communicate safety-critical state.

### TanStack Query

**Responsibility:** Server-state fetching, caching, invalidation, loading states, and retry behavior for dashboard data.

**Why selected:** Ticket lists, ticket detail, metrics, and automation settings are server state with explicit freshness and mutation behavior. TanStack Query avoids building a second global state system.

**Trade-off:** Cache invalidation must be designed around ticket mutations and human takeover. It must not become a source of stale authorization or stale automation status.

### React Router

**Responsibility:** Dashboard route composition and protected navigation.

**Production considerations:** Route protection is a user-experience control only. FastAPI must independently authenticate and authorize every protected request.

### React Hook Form and Zod

**Responsibility:** Form state, validation, and user feedback for manual replies, draft editing, filters, and settings.

**Why selected:** They keep form behavior explicit and reduce unnecessary rerenders. Zod validates user input at runtime but does not replace backend validation.

### Recharts

**Responsibility:** Small operational visualizations for automation rate, ticket outcomes, latency, and quality trends.

**Trade-off:** Use only for metrics that help a support lead make a decision. Avoid a dashboard full of decorative charts.

### AWS Amplify Auth

**Responsibility:** React-side integration with Amazon Cognito User Pools for login, logout, session handling, token refresh, and authenticated requests.

**Why selected:** It is the approved frontend integration for Cognito and provides a supported client abstraction for browser authentication. AWS documentation also supports using existing Cognito resources with Amplify. See the official [Amplify Auth documentation](https://docs.amplify.aws/react/build-a-backend/auth/).

**Important boundary:** Amplify manages the browser authentication experience. The backend remains responsible for JWT verification and the single authorized admin identity.

## 4. Backend Technologies

### Python and FastAPI

**Responsibility:** HTTP API, authentication dependencies, operator actions, health endpoints, and coordination of application services.

**Why selected:** FastAPI supports asynchronous I/O, typed request handling, clear dependency boundaries, and efficient integration with Gmail, Neon, Pinecone, and model providers.

**Integration:** FastAPI shares application services with the Gmail poller and asyncio worker. It must not contain the only copy of business rules; ticket transitions and automation policy belong in reusable application-level services.

### Pydantic and Pydantic Settings

**Responsibility:** Validate API payloads, structured AI outputs, internal service data, and environment configuration.

**Why selected:** Pydantic makes malformed external input and incomplete configuration visible at boundaries.

**Production considerations:** Structured LLM output validation is a safety layer, not proof that an answer is grounded. Business policy validation must run after parsing the model result.

### SQLAlchemy 2.0 and asyncpg

**Responsibility:** Asynchronous PostgreSQL access for tickets, messages, processing results, audit records, jobs, and operational data.

**Why selected:** SQLAlchemy provides explicit transactions, query composition, constraints, and migration integration while asyncpg provides an efficient PostgreSQL driver.

**Production considerations:** Use short-lived transactions, explicit connection limits, pagination, indexes based on measured queries, and constraints for idempotency-sensitive records. The final schema is defined separately in `ARCHITECTURE.md` and migration files, not here.

### Alembic

**Responsibility:** Version-controlled database migrations.

**Production considerations:** Alembic migrations must run using a direct, non-pooled Neon connection. Test migrations on an isolated branch before production application. Never treat an ad hoc production SQL change as the migration history.

### Uvicorn

**Responsibility:** ASGI server for the FastAPI API process.

**Production considerations:** Run behind Nginx and a process supervisor/container restart policy. Worker count and timeout values remain deployment configuration, not product requirements.

### HTTPX

**Responsibility:** Async HTTP integrations with providers that do not have a dedicated client library, including embedding, reranking, Langfuse, or health checks where appropriate.

**Production considerations:** Configure explicit connect/read/write timeouts, bounded retries, error classification, and redacted request logging. Never retry non-idempotent external operations without a provider-specific safety rule.

### uv

**Responsibility:** Python dependency, lockfile, and environment management.

**Why selected:** It keeps local setup and CI dependency resolution fast and reproducible without adding another project-wide package manager.

### Modular monolith boundary

The backend will remain one codebase and one deployable product boundary, with separate processes for:

- FastAPI HTTP API.
- Gmail polling and synchronization.
- Durable background worker.

This is not a microservice architecture. The processes share validated application services, policy code, persistence access, and integration clients while keeping process-specific responsibilities separate.

## 5. AI and LLM Technologies

### LangChain

**Responsibility:** Standard interfaces for model calls, document loaders, text splitters, retrievers, structured outputs, and observability callbacks.

**Why selected:** The approved product needs multiple AI capabilities but deterministic application behavior. LangChain provides integration utilities without requiring a graph-orchestration runtime.

**Boundary:** LangChain may support model and retrieval calls. Critical product decisions remain in ordinary Python application code:

- Whether a ticket is eligible for automation.
- Whether evidence is sufficient.
- Whether a reply may be sent.
- Ticket state transitions.
- Automation mode behavior.
- Retry, idempotency, and delivery reconciliation.

**Explicit exclusion:** Do not introduce LangGraph, Pydantic AI, CrewAI, or another agent orchestration framework in V1.

### Anthropic Claude and `langchain-anthropic`

**Responsibility:** Classification, summarization, query understanding, grounded response generation, escalation reasoning, and operator draft generation.

**Why selected:** Anthropic Claude is the approved primary LLM and the official LangChain integration exposes structured output, tool calling, async invocation, and token usage capabilities. The official integration is documented at [ChatAnthropic integration](https://docs.langchain.com/oss/python/integrations/chat/anthropic).

**Configuration:** The exact model identifier must be supplied through backend environment configuration. The stack document does not select a model name, cost, context window, or temperature setting.

**Production considerations:** Model upgrades require regression evaluation. Newer Claude models may reject non-default sampling parameters, so model configuration must be validated against the selected model rather than assuming that an older parameter set remains valid.

### Pydantic structured outputs

**Responsibility:** Parse and validate machine-readable classification, priority, summary, routing, draft, and evidence-selection results.

**Trade-off:** Structured output reduces parser ambiguity but does not guarantee correct content. The application must validate allowed categories, escalation policy, source references, and customer-facing claims after parsing.

### Deterministic Python orchestration

**Responsibility:** Sequence the support workflow, enforce policy gates, coordinate retrieval and generation, and record decisions.

**Why selected:** The product has safety-critical transitions and external side effects. Ordinary Python control flow is easier to test, audit, retry, and reason about than delegating the complete workflow to an agent.

### Tools and agents

LangChain tools or agents may be used only where a real, bounded capability needs them. They must not own email delivery, financial actions, permission changes, ticket transitions, or automation-mode decisions. V1 does not require an open-ended autonomous agent.

## 6. Production-Grade RAG Technologies

### Authoritative corpus

The existing Taskflow knowledge-base documents are the source of truth. V1 uses developer-managed ingestion and re-indexing. There is no dynamic document upload UI, website crawler, or external knowledge integration.

### Document ingestion

**Selected technologies:** LangChain document loaders, format-specific parsing libraries selected after inspecting actual source formats, LangChain text splitters, and custom metadata normalization.

**Responsibilities:**

- Read approved source documents.
- Normalize text without losing support meaning.
- Create stable document and chunk identifiers.
- Record source title, location, version or update marker, and topic metadata.
- Re-index safely and preserve the last known-good index if ingestion fails.

**Pending validation:** The exact parser depends on source formats. Do not add a PDF, Office, HTML, or OCR dependency until the corpus requires it.

### Embeddings

**Selected technology:** A third-party OpenAI-compatible embedding API accessed with `langchain-openai`.

**Configuration:** API key, base URL, embedding model, and dimensions where the provider supports dimensions are backend-only settings.

**Important compatibility rule:** An OpenAI-compatible chat endpoint does not imply an OpenAI-compatible embedding endpoint. The provider must be tested for embedding routes, authentication, request shape, response dimensions, rate limits, and batching before implementation. LangChain documents `OpenAIEmbeddings` and configurable base URLs in its [OpenAI embeddings integration](https://docs.langchain.com/oss/python/integrations/embeddings/openai).

### Pinecone Serverless Document Index

**Responsibility:** Store and retrieve chunk documents, externally generated dense vectors, searchable text, and source metadata for RAG.

**Why selected:** Pinecone's Serverless Document Index can combine a full-text field, one externally supplied dense-vector field, and metadata filtering in one managed index. V1 uses the official `pinecone` Python SDK for Documents API operations and `langchain-pinecone` where its `PineconeVectorStore` abstraction is compatible with dense retrieval. See the official [Pinecone index data model](https://docs.pinecone.io/guides/indexes/data-modeling), [hybrid search guidance](https://docs.pinecone.io/guides/search/hybrid-search), and [LangChain integration](https://docs.pinecone.io/integrations/langchain).

**Required capabilities:**

- Dense vector retrieval.
- Full-text keyword retrieval.
- Client-side hybrid score fusion using reciprocal rank fusion (RRF).
- Metadata filtering.
- Retrieval score capture.
- Source and chunk traceability.
- Candidate retrieval followed by reranking or later-stage selection.

**V1 index decision:** Use a Pinecone Document Index with `body` as the full-text field and `embedding` as the dense-vector field. Keep the existing third-party OpenAI-compatible embedding provider; do not enable Pinecone-hosted integrated embedding. The embedding dimension and similarity behavior must be validated against the provider before index creation. Pinecone's Documents API supports at most one dense-vector field and one sparse-vector field per document schema, so the V1 design uses full-text search rather than adding a separate sparse model.

Application chunking remains required because Pinecone scores complete documents. Keep each indexed chunk within current Pinecone document and metadata limits, use short field names, and store only filterable or traceability metadata in Pinecone. Full source content and ingestion state remain in Neon or the source corpus.

The current Pinecone Documents API rules relevant to V1 are: one dense-vector field and one sparse-vector field per document schema, up to 100 full-text fields, field names up to 64 bytes, and metadata-indexing rules that must be selected when the index or namespace is created. The V1 schema uses one dense field plus one full-text field and keeps metadata indexing limited to fields used for filtering. Current Starter-plan allowances must be checked against the live pricing page before a full corpus rebuild; implementation must not hard-code plan limits.

### Reranking provider

The existing third-party reranking API is the approved reranking provider. Its credentials, base URL, model identifier, and endpoint path must be independently configurable.

Do not assume that an OpenAI-compatible API includes reranking. Before implementation, verify the provider’s actual dedicated reranking endpoint, request and response format, limits, latency, failure behavior, and data handling. If no dedicated endpoint exists, document a fallback and obtain approval before changing the selection.

### Retrieval and generation boundary

The technology stack supports query rewriting, hybrid retrieval, metadata filters, reranking, context selection, deduplication, grounded generation, groundedness checking, insufficient-evidence detection, and source references. Detailed ordering, parameters, thresholds, fusion strategy, prompt design, and evaluation methodology belong in `RAG_ARCHITECTURE.md`.

### RAG risks

Hybrid retrieval adds storage, indexing, and query work. The team must measure whether it improves the labeled evaluation set before tuning or expanding it. A high retrieval score is not proof that a response is correct; evidence sufficiency and groundedness remain separate checks.

## 7. Database and Persistence

### Neon PostgreSQL

**Responsibility:** Primary application database for customer records, tickets, email messages, AI results, escalations, drafts, automation settings, durable jobs, audit records, and operational metrics.

**Why selected:** Neon provides standard PostgreSQL compatibility and managed branching, connection options, and operational controls while keeping the application’s system of record relational and transactional.

**Integration:** SQLAlchemy 2.0 and asyncpg access PostgreSQL. Alembic manages migrations. Pinecone remains the separate retrieval index; PostgreSQL stores source and processing metadata needed for auditability.

### Pooled and direct connections

- Use a pooled Neon connection for normal application traffic when the runtime benefits from pooling.
- Use a direct, non-pooled connection for Alembic migrations, database administration, dump/restore, and other session-sensitive operations.
- Keep pooled and direct URLs separate in backend-only configuration.
- Do not run migrations against a pooled URL by accident.

These rules follow Neon’s documented distinction between pooled PgBouncer connections and direct connections. See the [Neon connection pooling guidance](https://neon.com/docs/connect/connection-pooling.md).

### Persistence considerations

- Use transaction boundaries around ticket state and durable job claims.
- Add uniqueness constraints for Gmail message IDs and other idempotency keys.
- Use indexes for measured inbox filters, thread lookup, state queues, and retry scheduling.
- Paginate dashboard queries and avoid transferring unused message or trace data.
- Keep the final schema and query design in `ARCHITECTURE.md` and migration work.

### Neon branching

Schema and migration work should use an isolated Neon branch or equivalent non-production environment before production application. Branching is an engineering workflow decision, not a new product feature.

## 8. Background Processing

### PostgreSQL-backed durable queue

**Responsibility:** Persist incoming-email processing, ingestion, retry, reconciliation, and other background jobs without adding a second queue infrastructure in V1.

**Concurrency:** Claim jobs atomically with PostgreSQL `FOR UPDATE SKIP LOCKED` or an equivalent transaction-safe pattern.

**Required behavior:**

- Persistent jobs and explicit status transitions.
- Job leases and stale-lease recovery.
- Configurable retry limit.
- Exponential backoff with jitter.
- Dead-letter or manual-review handling.
- Idempotency keys.
- Concurrency limits.
- Graceful worker shutdown.
- Processing failure tracking.

### Python asyncio worker

**Responsibility:** Execute claimed jobs, call application services and external providers, record outcomes, and release or recover leases.

**Why selected:** It keeps the V1 operational footprint small and matches the async Python backend.

### Delivery reality

PostgreSQL transaction commit and external Gmail delivery cannot be one atomic transaction. The system must use delivery status, provider identifiers where available, idempotent send decisions, and reconciliation. It must not claim exactly-once email delivery as a guarantee.

### Explicit exclusions

Redis, Celery, RabbitMQ, Amazon SQS, and a separate workflow orchestration service are excluded from V1.

## 9. Gmail Integration

### Selected technologies

- Google Gmail API.
- Google OAuth 2.0.
- `google-api-python-client`.
- `google-auth` and `google-auth-oauthlib`.
- Python standard `email` library.
- BeautifulSoup4 for HTML-to-text normalization.

### Gmail poller

Run a dedicated Gmail polling process with a configurable 10–30 second interval, defaulting to 10 seconds. Use incremental synchronization and Gmail history-based synchronization where appropriate. The exact synchronization strategy and recovery flow belong in `ARCHITECTURE.md`.

### Required behavior

- Refresh access tokens securely.
- Store refresh tokens only in backend secret configuration or a secret manager.
- Deduplicate by Gmail message ID.
- Track conversations by Gmail thread ID.
- Reply using correct Gmail threading metadata.
- Handle rate limits with bounded backoff.
- Recover when a synchronization cursor becomes invalid.
- Ignore or classify outgoing messages so the system does not create loops.
- Detect self-replies and other irrelevant mailbox events.

### Scope boundary

Do not add Google Cloud Pub/Sub or Gmail push notification infrastructure in V1.

## 10. Authentication and Authorization

### Amazon Cognito User Pools

**Responsibility:** Authentication and user identity for the single preconfigured admin/support account.

**Why selected:** It is the approved identity provider and provides managed user-pool authentication without custom password storage or a custom token issuer.

### Frontend

Use AWS Amplify Auth for secure login, logout, session management, token refresh, and authenticated API requests. Protected routes improve navigation behavior but are not a backend security boundary.

### Backend

Use PyJWT plus cryptographic/JWKS support to verify Cognito JWTs in FastAPI authentication dependencies. Validate:

- Signature and signing key `kid`.
- Issuer (`iss`) for the configured user pool.
- Expiration (`exp`).
- Token type/use (`token_use`).
- Expected app client using `aud` for ID tokens or `client_id` for access tokens as applicable.
- Authorized Cognito user identifier for the single admin account.

AWS documents the JWKS endpoint, issuer, token-use, and audience/client-ID checks in [Verifying JSON web tokens](https://docs.aws.amazon.com/cognito/latest/developerguide/amazon-cognito-user-pools-using-tokens-verifying-a-jwt.html). Cache signing keys by `kid` and refresh when key rotation is detected.

### Authentication scope

- One preconfigured admin account.
- Public registration disabled.
- No custom password storage.
- No custom token issuing service.
- No multi-user management.
- No RBAC.
- No Cognito Identity Pool.
- No AWS Amplify hosting.

### Authorization boundary

Frontend authentication state does not authorize backend actions. The backend must independently verify every protected request and apply the single-admin policy. The authentication design must be revisited before adding more operators or roles.

## 11. Evaluation and Observability

### Langfuse

**Responsibility:** Trace LLM calls, retrieval, classification, generation, model versions, latency, token usage, cost, and escalation decisions.

**Why selected:** Langfuse provides a LangChain callback integration that captures model, tool, retriever, and execution traces. See the [Langfuse LangChain integration](https://langfuse.com/integrations/frameworks/langchain).

**Production considerations:** Redact or minimize customer content, credentials, tokens, and sensitive account data before traces leave the application. Include correlation IDs, ticket references, policy outcomes, and source identifiers where safe.

### Ragas and custom evaluation

Use Ragas where compatible with the chosen model and provider, supplemented by a custom Python suite for business-specific metrics. Ragas supports single-turn and multi-turn evaluation concepts and custom evaluation metrics; compatibility must be tested against the selected providers. See the [Ragas quickstart](https://docs.ragas.io/en/latest/getstarted/quickstart/) and [metrics overview](https://docs.ragas.io/en/stable/concepts/metrics/overview/).

The custom suite must cover:

- Autonomous resolution rate.
- Classification accuracy.
- Retrieval quality.
- Response groundedness.
- Sensitive-query escalation recall.
- Duplicate-response prevention.
- End-to-end response latency.
- Prompt-injection resistance.

Evaluation results must distinguish measured performance from PRD targets.

### Structlog and application telemetry

Use Structlog for structured logs and correlation IDs for request-to-job-to-email traceability. Add FastAPI health/readiness endpoints, worker health tracking, job retry/failure metrics, and outbound email delivery status.

Sentry is optional and not a mandatory V1 dependency. Add it only after the baseline logs and traces are useful and after a data-redaction review.

## 12. Testing and Code Quality

### Backend tools

- Pytest for unit and integration tests.
- pytest-asyncio for async behavior.
- HTTPX for API testing.
- Ruff for linting and formatting.

### Frontend tools

- Vitest for unit and component tests.
- React Testing Library for user-facing behavior.
- Playwright for critical authenticated workflows.
- ESLint for JavaScript/TypeScript quality.
- TypeScript strict mode for compile-time checks.

### Required test coverage

- Business policy and escalation gates.
- Authentication and backend authorization.
- Gmail message/thread deduplication.
- Ticket lifecycle transitions and reopening.
- Durable job claiming, leases, retries, and stale recovery.
- Automation modes and global pause behavior.
- RAG ingestion, retrieval, evidence selection, and groundedness checks.
- Human takeover and draft/send workflows.
- Delivery reconciliation and duplicate-send prevention.
- Health/readiness and failure reporting.
- Responsive and accessible critical dashboard flows.

External Gmail, LLM, embedding, reranking, Pinecone, Cognito, and Langfuse services should be mocked or sandboxed in tests. Test environments must not send real customer emails.

## 13. Infrastructure and Deployment

### Selected deployment stack

- AWS EC2 running Ubuntu.
- Docker and Docker Compose.
- Nginx reverse proxy.
- Let's Encrypt for HTTPS.
- Git and GitHub.
- GitHub Actions for CI/CD.
- External managed Neon PostgreSQL.
- External Pinecone Serverless service.
- Amazon Cognito.
- Anthropic API.
- Third-party embedding and reranking APIs.
- Langfuse.

### Runtime processes

The Compose deployment must support separate processes for:

- React static frontend serving.
- FastAPI API.
- Gmail polling.
- Background worker.

These processes share the backend codebase and managed external services. This separation supports independent restart and health reporting without adding microservices.

### Deployment requirements

- Health checks for API, poller, and worker.
- Restart policies appropriate to each process.
- Nginx TLS termination and secure headers.
- CI checks for lint, type checking, tests, migrations, and frontend build.
- Controlled migration execution using the direct Neon connection.
- Deployment smoke checks after migrations and process restarts.
- Rollback notes for application image and migration compatibility.
- No secrets committed to GitHub, Docker images, frontend bundles, or logs.

### Explicit exclusions

Kubernetes, service meshes, serverless decomposition, additional queues, and unnecessary cloud infrastructure are excluded from V1.

## 14. Environment Configuration

The following names are proposed configuration categories. Exact naming may be adjusted in `ARCHITECTURE.md`, but secret ownership and frontend/backend separation must remain.

### Application and API

```text
APP_ENV
APP_BASE_URL
API_BASE_URL
CORS_ALLOWED_ORIGINS
LOG_LEVEL
```

### Neon PostgreSQL

```text
DATABASE_URL              # pooled application URL where appropriate
DATABASE_URL_UNPOOLED     # direct URL for Alembic and session-sensitive work
DB_POOL_SIZE
DB_MAX_OVERFLOW
```

### Cognito backend configuration

```text
COGNITO_REGION
COGNITO_USER_POOL_ID
COGNITO_APP_CLIENT_ID
COGNITO_AUTHORIZED_ADMIN_SUB
COGNITO_JWKS_URL           # may be derived from region and pool ID
```

### Frontend-safe Cognito configuration

```text
VITE_COGNITO_REGION
VITE_COGNITO_USER_POOL_ID
VITE_COGNITO_USER_POOL_CLIENT_ID
VITE_COGNITO_DOMAIN
VITE_API_BASE_URL
```

Only public client configuration belongs in frontend variables. No secret, refresh token, database credential, Gmail token, LLM key, embedding key, reranker key, Pinecone key, or Langfuse secret may be exposed to `VITE_*` variables.

### Google and Gmail

```text
GOOGLE_CLIENT_ID
GOOGLE_CLIENT_SECRET
GOOGLE_REDIRECT_URI
GMAIL_SUPPORT_ADDRESS
GMAIL_REFRESH_TOKEN
GMAIL_POLL_INTERVAL_SECONDS
```

### AI providers

```text
ANTHROPIC_API_KEY
ANTHROPIC_MODEL
EMBEDDING_API_KEY
EMBEDDING_BASE_URL
EMBEDDING_MODEL
EMBEDDING_DIMENSIONS
RERANKER_API_KEY
RERANKER_BASE_URL
RERANKER_MODEL
RERANKER_ENDPOINT
```

### Pinecone

```text
PINECONE_API_KEY
PINECONE_INDEX_NAME
PINECONE_NAMESPACE
```

### Langfuse and logging

```text
LANGFUSE_PUBLIC_KEY
LANGFUSE_SECRET_KEY
LANGFUSE_BASE_URL
LANGFUSE_ENABLED
TRACE_SAMPLE_RATE
```

### Worker and automation

```text
WORKER_CONCURRENCY
JOB_LEASE_SECONDS
JOB_MAX_RETRIES
JOB_BACKOFF_BASE_SECONDS
AUTOMATION_MODE
```

Live, Dry Run, and Pause behavior must be controlled by the application and persisted settings where required; an environment variable must not be the only protection against an unsafe send.

## 15. Technology Compatibility and Dependencies

### Compatibility rules

- Pin and lock dependencies after selecting a tested compatible set; do not invent versions in this document.
- Keep LangChain integration packages compatible with the selected LangChain core version.
- Validate the selected Anthropic model against the `langchain-anthropic` release and structured-output behavior.
- Validate the embedding provider’s OpenAI-compatible endpoint independently from its chat endpoint.
- Validate the official Pinecone Python SDK, `langchain-pinecone` dense-retrieval compatibility, Documents API schema, full-text search, metadata filters, and client-side RRF behavior together.
- Validate the reranker’s actual endpoint instead of assuming OpenAI API compatibility.
- Validate Langfuse’s callback package against the selected LangChain version and confirm redaction behavior.
- Validate Ragas metrics against the selected model providers and the local evaluation dataset.
- Validate Cognito token claim behavior for the exact token type accepted by FastAPI.
- Validate asyncpg, SQLAlchemy, Alembic, Neon pooled connections, and direct migration connections together.
- Validate Gmail history cursor invalidation and rate-limit behavior with a sandbox mailbox.

### Dependency ownership

Business-critical behavior must not depend on a provider-specific convenience feature that cannot be tested locally or in a sandbox. Provider wrappers should expose explicit timeouts, error categories, request IDs, and safe retry behavior.

### Compatibility evidence to retain

Before implementation is considered ready, record:

- Locked dependency resolution.
- Provider integration smoke results.
- Supported token claims and sample non-secret fixtures.
- Pinecone index schema and hybrid retrieval compatibility result.
- Reranker capability result.
- Migration result on a Neon branch.
- Evaluation result for the baseline dataset.

## 16. Technology Selection Rationale

### Why a modular monolith

The product has one company, one support inbox, one dashboard, and a small V1 team. A modular monolith minimizes deployment and network complexity while still separating API, ingestion, AI, persistence, and external integrations in code.

### Why managed external services

Neon, Pinecone, Cognito, Anthropic, embedding/reranking providers, and Langfuse reduce the amount of stateful infrastructure the V1 team must operate. Their boundaries are explicit and observable.

### Why PostgreSQL-backed jobs

The application already needs PostgreSQL for ticket and audit state. Reusing it for durable job state avoids operating a second queue, while leases, `SKIP LOCKED`, retry limits, and reconciliation address the main reliability needs.

### Why deterministic orchestration

Support automation has external side effects and sensitive policies. Deterministic Python control flow gives the product stronger guarantees around state transitions, human takeover, pause mode, duplicate prevention, and audit records.

### Why hybrid retrieval

Customer emails may contain both paraphrased questions and exact plan names, limits, product terms, or error identifiers. Dense and full-text retrieval cover different failure modes, but their extra operational cost must be justified by evaluation.

## 17. Trade-offs and Known Limitations

| Decision | Benefit | Cost or limitation |
|---|---|---|
| Modular monolith | Simple deployment and shared business logic | Process boundaries require discipline; later scaling may require refactoring |
| PostgreSQL-backed queue | No extra queue service | Queue throughput and lease behavior must be designed carefully |
| Pinecone plus Neon | Purpose-built retrieval plus transactional system of record | Two persistence systems require consistency and backup/runbook ownership |
| Hybrid dense/full-text retrieval | Better coverage for semantic and exact-term queries | More query work and client-side fusion; must be evaluated |
| External embedding API | No local model hosting | Provider latency, cost, rate limits, and endpoint compatibility |
| External reranker API | Higher-quality candidate ordering potential | Provider capability is unresolved and adds another failure mode |
| Claude through LangChain | Approved provider and shared AI interfaces | Model upgrades and integration packages require regression testing |
| Cognito plus Amplify | Managed authentication and supported browser integration | Backend JWT validation and identity allowlisting remain application work |
| EC2 and Compose | Low operational complexity for V1 | Less elasticity and redundancy than a larger managed platform |
| Polling Gmail | No Pub/Sub infrastructure | Response latency and API usage depend on poll interval and mailbox behavior |
| Langfuse traces | Useful AI debugging and evaluation | Customer data must be redacted and trace volume/cost controlled |

## 18. Scalability Considerations

V1 is designed for one Taskflow support account, not multi-tenant SaaS scale. The design should still avoid choices that create unnecessary rework:

- Keep API, poller, and worker processes independently restartable.
- Use pagination and indexed queries for dashboard lists.
- Bound worker concurrency and provider concurrency separately.
- Use job leases and backoff rather than unlimited in-memory retries.
- Keep external calls asynchronous with explicit timeouts.
- Capture provider latency, token cost, and email volume before changing capacity.
- Use Neon pooled application connections and direct connections for migrations/admin work.
- Declare Pinecone metadata fields used for retrieval filters and keep their values scalar or short arrays after measuring query behavior.
- Add read replicas, larger EC2 capacity, or separate services only when observed workload justifies them.

The expected daily and peak email volume is still TBD, so capacity targets and load-test sizes must be set before production scale claims are made.

## 19. Explicitly Excluded Technologies

The following are excluded from V1 unless an approved technical change reopens the decision:

- Microservices and Kubernetes.
- LangGraph, Pydantic AI, CrewAI, and other agent orchestration frameworks.
- Redis, Celery, RabbitMQ, and Amazon SQS.
- Google Cloud Pub/Sub and Gmail push notification infrastructure.
- Cognito Identity Pools.
- AWS Amplify Hosting.
- Custom password storage or custom token issuing.
- Multi-user RBAC and public registration.
- Website crawling and external knowledge integrations.
- Customer-facing knowledge-management UI.
- Multimodal and attachment ingestion.
- Slack, SMS, and external support notifications.
- A second global state-management library in the frontend.
- Unapproved model, embedding, or reranking providers.
- Sentry as a mandatory dependency.

## 20. PRD Requirements Traceability

| PRD area | Technology support | Key implementation boundary |
|---|---|---|
| FR-001 to FR-007: Gmail intake | Gmail API, poller, standard email library, BeautifulSoup4 | Gmail event handling and normalization remain backend services |
| FR-008 to FR-016: conversations | Neon PostgreSQL, SQLAlchemy, asyncpg, idempotency constraints | Final schema and state machine belong in architecture work |
| FR-017 to FR-032: classification and automation | Claude, LangChain, Pydantic, deterministic Python policy | Model output never directly sends or transitions a ticket |
| FR-033 to FR-040: human support | React, TanStack Query, React Hook Form, FastAPI | Human control is durable backend state |
| FR-041 to FR-047: knowledge and RAG | LangChain loaders/splitters, OpenAI-compatible embeddings, Pinecone full-text and dense retrieval, reranker | Detailed RAG design belongs in `RAG_ARCHITECTURE.md` |
| FR-048 to FR-055: dashboard | React, Vite, Tailwind, shadcn/ui, Recharts, React Router | Accessibility and responsive behavior are required |
| NFR-SEC-001 to NFR-SEC-010 | Cognito, Amplify Auth, PyJWT, JWKS, redacted logs | Backend independently verifies tokens and identity |
| NFR-REL-001 to NFR-REL-003 | PostgreSQL queue, leases, retries, reconciliation | Exactly-once external email delivery is not claimed |
| NFR-PERF-001 to NFR-COST-001 | Async Python, bounded concurrency, Langfuse, Structlog | Targets require measured workload and provider behavior |
| PRD Section 17: evaluation | Langfuse, Ragas, custom Python suite | Results must distinguish targets from measurements |
| PRD Section 18: KPIs | PostgreSQL operational data, traces, evaluation dataset | Denominators and observation window must be finalized |

## 21. Pending Technical Validations

Before implementation or Live Mode rollout, complete and record these validations:

1. Confirm the actual source formats in the Taskflow knowledge base and select only the needed parsing libraries.
2. Confirm the embedding provider supports the required endpoint, dimensions, batching, rate limits, and data-handling terms.
3. Confirm the reranking provider has a dedicated supported endpoint and document the fallback if it does not.
4. Test Pinecone dense and full-text retrieval, client-side RRF, metadata filtering, score capture, and source traceability together.
5. Select and regression-test the Claude model using structured outputs, async calls, token accounting, and refusal/escalation cases.
6. Confirm Langfuse callback compatibility with the selected LangChain package set and verify sensitive-data redaction.
7. Confirm Ragas metric compatibility with the selected model providers; implement custom business metrics where Ragas is insufficient.
8. Confirm Cognito browser flow, public-client configuration, token type, issuer, `aud`/`client_id`, `token_use`, key rotation, and admin-sub allowlisting.
9. Confirm Neon pooled application connections and direct Alembic migration connections on a non-production branch.
10. Test PostgreSQL job claiming, leases, stale recovery, retries, dead-letter handling, and graceful worker shutdown.
11. Test Gmail OAuth refresh, history cursor invalidation, duplicate events, threading, rate limits, outgoing-message detection, and loop prevention.
12. Confirm EC2/Compose restart behavior, Nginx HTTPS, health checks, log redaction, backups, and rollback procedure.
13. Establish expected daily and peak email volume, dashboard performance targets, and provider concurrency limits.
14. Finalize data retention, trace sampling, customer-content redaction, and operator access procedures.
15. Run the 100–200 scenario evaluation dataset and record baseline results before enabling Live Mode.

## Reference Documentation

The following official sources were used for compatibility checks and should be revisited when dependencies are locked:

- [AWS Amplify React authentication](https://docs.amplify.aws/react/build-a-backend/auth/)
- [Amazon Cognito JWT verification](https://docs.aws.amazon.com/cognito/latest/developerguide/amazon-cognito-user-pools-using-tokens-verifying-a-jwt.html)
- [LangChain ChatAnthropic](https://docs.langchain.com/oss/python/integrations/chat/anthropic)
- [LangChain OpenAI-compatible embeddings](https://docs.langchain.com/oss/python/integrations/embeddings/openai)
- [Pinecone index data modeling](https://docs.pinecone.io/guides/indexes/data-modeling)
- [Pinecone hybrid search](https://docs.pinecone.io/guides/search/hybrid-search)
- [Pinecone LangChain integration](https://docs.pinecone.io/integrations/langchain)
- [Langfuse LangChain integration](https://langfuse.com/integrations/frameworks/langchain)
- [Ragas quickstart](https://docs.ragas.io/en/latest/getstarted/quickstart/)
- [Neon connection pooling](https://neon.com/docs/connect/connection-pooling.md)

