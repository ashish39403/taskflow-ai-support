# Taskflow AI Customer Support Automation System

**Document status:** Draft for architecture review  
**Version:** V1  
**Source documents:** [`PRD.md`](./PRD.md), [`TECH_STACK.md`](./TECH_STACK.md)  
**Last updated:** 2026-12-10  

## 1. Architecture Overview

Taskflow V1 is a modular monolith with three independently running backend processes that share one Python codebase:

1. FastAPI API server for the React dashboard and operator actions.
2. Gmail polling service for mailbox synchronization.
3. PostgreSQL-backed background worker for asynchronous processing.

The system uses Neon PostgreSQL as the transactional source of truth, Pinecone Serverless as the knowledge retrieval index, Amazon Cognito for operator authentication, Gmail API for inbound and outbound email, Anthropic Claude through LangChain for bounded AI tasks, and Langfuse for AI traces.

The LLM never receives unrestricted access to Gmail, database mutations, or email delivery. Deterministic application services own ticket transitions, automation modes, policy gates, job claiming, idempotency, and outbound sending.

### Architecture goals

- Preserve human control and safe escalation.
- Make every email, job, AI decision, delivery attempt, and operator action traceable.
- Prevent duplicate tickets, duplicate replies, stale AI replies, and email loops.
- Keep infrastructure small while retaining clear module and process boundaries.
- Allow later scaling without introducing V1 microservices.

### Explicit exclusions

No microservices, Redis, Celery, RabbitMQ, Amazon SQS, Kubernetes, LangGraph, public signup, multi-tenant workspace management, Gmail push/Pub/Sub, multimodal processing, or dynamic knowledge-base UI.

## 2. System Context

```mermaid
flowchart LR
    Customer[Customer email sender]
    Operator[Support operator]
    Browser[React support dashboard]
    Gmail[Gmail API]
    Cognito[Amazon Cognito User Pool]
    Taskflow[Taskflow Support Automation]
    Neon[(Neon PostgreSQL)]
    Pinecone[(Pinecone Serverless knowledge index)]
    Claude[Anthropic Claude]
    Embeddings[Embedding API]
    Reranker[Reranking API]
    Langfuse[Langfuse]

    Customer <--> Gmail
    Operator --> Browser
    Browser <--> Taskflow
    Browser <--> Cognito
    Taskflow <--> Gmail
    Taskflow <--> Neon
    Taskflow <--> Pinecone
    Taskflow <--> Claude
    Taskflow <--> Embeddings
    Taskflow <--> Reranker
    Taskflow --> Langfuse
    Cognito --> Taskflow
```

### External boundaries

| Boundary | Direction | Rule |
|---|---|---|
| React to FastAPI | Read/write | Authenticated REST only; no direct database or provider access |
| React to Cognito | Auth | Browser-safe Cognito flow through Amplify Auth |
| Poller to Gmail | Read | Incremental mailbox sync with cursor recovery |
| Email delivery to Gmail | Write | Deterministic delivery service; idempotency and reconciliation required |
| Backend to Neon | Read/write | Transactional source of truth; pooled app URL, direct migration URL |
| Backend to Pinecone | Read/write | Knowledge index and source metadata; not ticket state |
| AI services | Request/response | Typed, bounded calls; no unrestricted side effects |
| Backend to Langfuse | Write | Redacted traces and metrics only |

## 3. Container-Level Architecture

```mermaid
flowchart TB
    subgraph Internet
        Customer[Customer]
        Operator[Support operator]
    end

    subgraph EC2[EC2 / Ubuntu / Docker Compose]
        Nginx[Nginx reverse proxy + HTTPS]
        Frontend[React + Vite static frontend]
        API[FastAPI API process]
        Poller[Gmail polling process]
        Worker[Async PostgreSQL worker]
        Shared[Shared Python application modules]
    end

    subgraph Managed[Managed external services]
        Cognito[Amazon Cognito]
        Gmail[Gmail API]
        Neon[(Neon PostgreSQL)]
        Pinecone[(Pinecone Serverless)]
        Claude[Anthropic Claude]
        Embed[Embedding API]
        Rerank[Reranking API]
        Trace[Langfuse]
    end

    Operator --> Nginx
    Nginx --> Frontend
    Nginx --> API
    Customer <--> Gmail
    API --> Cognito
    API --> Neon
    API --> Shared
    Poller --> Gmail
    Poller --> Neon
    Poller --> Shared
    Worker --> Neon
    Worker --> Shared
    Shared --> Pinecone
    Shared --> Claude
    Shared --> Embed
    Shared --> Rerank
    Shared --> Trace
```

### Process responsibilities

| Process | Owns | Must not own |
|---|---|---|
| Frontend | Dashboard rendering, local form state, query cache, browser auth | Authorization, business truth, provider secrets |
| FastAPI API | Authenticated requests, operator commands, reads, controlled mutations | Gmail polling loop, long AI jobs, direct model-side effects |
| Gmail poller | Cursor-based Gmail synchronization and inbound event enqueueing | Classification, response generation, ticket resolution |
| Worker | Job claim, AI workflow, policy checks, delivery orchestration, retries | Browser session state |
| Shared modules | Domain rules, persistence ports, provider clients, typed services | Process-specific infinite loops |

## 4. Component-Level Architecture

```mermaid
flowchart LR
    subgraph APIProcess[FastAPI API process]
        Routes[Versioned API routes]
        Auth[Auth dependencies]
        AppServices[Application services]
        QueryServices[Read/query services]
    end

    subgraph WorkerProcess[Poller and worker shared workflow]
        Intake[Email intake service]
        Jobs[Job service]
        Ticketing[Ticket service]
        Policy[Automation policy]
        AI[AI orchestration]
        Delivery[Email delivery]
        Audit[Audit service]
    end

    subgraph AIComponents[AI components]
        Classifier[Classification]
        Understand[Query understanding]
        Retrieval[RAG retrieval]
        Generate[Response generation]
        Validate[Response validation]
        Summarize[Conversation summary]
        Draft[Human draft]
    end

    Routes --> Auth --> AppServices
    AppServices --> QueryServices
    AppServices --> Ticketing
    AppServices --> Policy
    Intake --> Ticketing
    Intake --> Jobs
    Jobs --> AI
    AI --> Classifier --> Understand --> Retrieval --> Generate --> Validate
    AI --> Summarize
    AI --> Draft
    Validate --> Policy
    Policy --> Delivery
    Ticketing --> Audit
    Delivery --> Audit
```

## 5. Backend Module Architecture

The modules below are logical boundaries in one Python codebase. They may be organized into packages later, but the dependency direction is the important contract.

| Module | Responsibility | Allowed dependencies |
|---|---|---|
| `config` | Typed environment configuration and startup validation | Pydantic Settings only |
| `auth` | Cognito JWT verification, admin identity allowlist, auth context | Config, HTTP client/JWKS cache |
| `db` | Engine, sessions, transaction helpers, repositories, migration integration | Config, SQLAlchemy |
| `customers` | Customer identity records and safe sender association | DB, domain types |
| `tickets` | Ticket creation, lookup, lifecycle, ownership, reopening | DB, domain policy |
| `messages` | Inbound/outbound message persistence and thread identity | DB, tickets |
| `gmail_sync` | Gmail cursor, normalization, inbound event detection | Gmail client, messages, tickets, jobs |
| `email_delivery` | Outbound message composition, send attempt, reconciliation | Gmail client, messages, jobs, policy |
| `jobs` | Enqueue, claim, lease, retry, dead-letter, idempotency | DB, domain types |
| `automation` | Live/Dry Run/Pause gates, stale checks, send eligibility | Tickets, messages, config, DB |
| `escalation` | Escalation reasons, human ownership, queue reads | Tickets, messages, audit |
| `ai` | Typed AI workflow coordination; no direct persistence side effects | AI components, policy interfaces |
| `ai_classification` | Category, priority, uncertainty output | LangChain, Pydantic |
| `ai_rag` | Retrieval boundary and evidence objects | Pinecone, embedding, reranker |
| `ai_generation` | Grounded response and draft generation | Claude, Pydantic, evidence |
| `ai_validation` | Groundedness, safety, policy, stale-context validation | Domain policy, evidence |
| `evaluation` | Offline datasets and metric execution | AI ports, Langfuse/Ragas adapters |
| `observability` | Logs, correlation IDs, traces, metrics, redaction | Structlog, Langfuse |
| `audit` | Immutable business-action records | DB, observability |
| `api` | REST request/response schemas and route wiring | Auth, application services only |

### Dependency rules

- API routes call application services, never repositories directly for business mutations.
- AI components return typed results and recommendations; application services decide actions.
- Repositories do persistence only and do not call Gmail or LLM providers.
- Provider clients are adapters behind narrow interfaces.
- Domain policy cannot import API schemas.
- Observability can receive events from every module but must not decide business state.
- No module may call another process directly; shared state is coordinated through PostgreSQL jobs and records.

## 6. End-to-End Email Processing

### Processing stages

1. Poll Gmail using the stored synchronization cursor.
2. Fetch messages from the configured support account.
3. Detect outgoing/self-generated messages and ignore them for inbound processing.
4. Normalize text, HTML, quoted content, and signatures.
5. Detect spam, irrelevant content, attachments, and possible loops.
6. Upsert the customer using safe, minimal identity data.
7. Find a ticket by Gmail thread ID or create one.
8. Insert the inbound message using the Gmail message ID uniqueness constraint.
9. Enqueue a processing job in the same database transaction.
10. Claim the job with a worker lease.
11. Check that the ticket is not human-controlled and that the job is still current.
12. Build bounded conversation context.
13. Run classification and priority identification.
14. Apply deterministic routing and safety policy.
15. Run RAG when the request is eligible for evidence retrieval.
16. Generate a response or clarification candidate.
17. Validate evidence, safety, policy, and freshness.
18. Recheck ticket ownership, message version, and automation mode.
19. Store a draft, escalate, or create an outbound delivery attempt.
20. Reconcile Gmail delivery result and update ticket state.
21. Record audit, metrics, traces, and evaluation events.

### Successful autonomous processing

```mermaid
sequenceDiagram
    participant P as Gmail Poller
    participant G as Gmail API
    participant DB as Neon PostgreSQL
    participant W as Worker
    participant C as Classifier
    participant R as RAG Service
    participant L as Claude
    participant V as Response Validator
    participant D as Delivery Service
    participant F as Langfuse

    P->>G: Fetch incremental messages
    P->>DB: Transaction: upsert message + enqueue job
    W->>DB: Claim job with lease
    W->>DB: Load ticket, latest message, mode, ownership
    W->>C: Classify category and priority
    C-->>W: Typed classification result
    W->>R: Retrieve approved evidence
    R-->>W: Evidence and source references
    W->>L: Generate grounded response
    L-->>W: Typed response candidate
    W->>V: Validate claims, policy, and freshness
    V-->>W: Approved for autonomous send
    W->>DB: Recheck mode, ownership, latest message
    W->>D: Create and send one delivery attempt
    D->>G: Send threaded reply
    G-->>D: Delivery result
    D->>DB: Persist delivery and ticket outcome
    W->>F: Record redacted trace and metrics
```

### Clarification request

```mermaid
sequenceDiagram
    participant W as Worker
    participant DB as Neon PostgreSQL
    participant AI as AI workflow
    participant P as Automation Policy
    participant D as Delivery Service
    participant G as Gmail API

    W->>DB: Load current ticket and context
    W->>AI: Classify and understand request
    AI-->>W: Safe but missing required information
    W->>P: Check clarification policy
    P-->>W: Clarification allowed
    W->>DB: Recheck ownership, mode, and message version
    W->>D: Prepare clarification reply
    D->>G: Send threaded clarification
    G-->>D: Delivery result
    D->>DB: Set Awaiting Customer and persist outcome
```

### Human escalation

```mermaid
sequenceDiagram
    participant W as Worker
    participant Policy as Routing Policy
    participant DB as Neon PostgreSQL
    participant UI as React Dashboard
    participant Op as Operator

    W->>Policy: Evaluate category, evidence, risk, ownership
    Policy-->>W: Escalation required
    W->>DB: Persist reason, evidence, and Escalated state
    UI->>DB: Read escalation queue through API
    Op->>UI: Take control
    UI->>DB: Persist Human Handling ownership
    Op->>UI: Generate/edit/send final response
    UI->>DB: Persist human delivery and audit event
    Op->>UI: Resolve or await customer
    UI->>DB: Persist lifecycle and resolution type
```

### Failure recovery

```mermaid
sequenceDiagram
    participant W as Worker
    participant Provider as External provider
    participant DB as Neon PostgreSQL
    participant Retry as Retry scheduler
    participant Human as Escalation queue

    W->>Provider: Execute bounded external call
    Provider-->>W: Timeout or ambiguous failure
    W->>DB: Persist stage, error class, lease outcome
    DB->>Retry: Make retryable job eligible after backoff
    Retry->>W: Worker claims retry
    W->>DB: Recheck idempotency and latest state
    alt Retryable and safe
        W->>Provider: Retry with bounded attempt
        Provider-->>W: Result
        W->>DB: Persist successful outcome
    else Permanent or repeated failure
        W->>DB: Dead-letter and create escalation
        DB->>Human: Show manual-review item
    end
```

## 7. AI Component Architecture

### AI workflow boundary

```mermaid
flowchart LR
    Input[Ticket and message context] --> Classify[Classification]
    Classify --> Policy1[Deterministic routing gates]
    Policy1 --> Understand[Query understanding]
    Understand --> Retrieve[RAG retrieval]
    Retrieve --> Select[Evidence selection]
    Select --> Generate[Response generation]
    Generate --> Validate[Response validation]
    Validate --> Policy2[Deterministic send/escalate gate]
    Policy2 --> Action[Draft, send, clarify, or escalate]
    Trace[Langfuse] -.-> Classify
    Trace -.-> Retrieve
    Trace -.-> Generate
    Trace -.-> Validate
```

### Component responsibilities

| Component | Input | Output | Side-effect rule |
|---|---|---|---|
| Classification | Normalized message and bounded thread context | Category, priority, uncertainty, rationale | No persistence or sending |
| Query understanding | Message, classification, context | Intent, entities, missing information, risk signals | No customer action |
| Retrieval | Query representation and approved filters | Evidence passages, scores, source IDs | Reads Pinecone only |
| Generation | Customer context, evidence, response policy | Typed response candidate and claims | No Gmail or DB mutation |
| Validation | Candidate, evidence, policy, current ticket version | Approved, revise, clarify, or escalate | No external side effect |
| Summarization | Bounded conversation history | Internal summary and key facts | No customer-facing send |
| Human drafting | Ticket, evidence, operator intent | Editable draft | Never sends autonomously |

### Typed result rules

Every AI component returns a Pydantic-validated result with:

- Workflow/run identifier.
- Input message/version reference.
- Result status.
- Structured fields allowed by the component.
- Uncertainty or refusal signal where relevant.
- Evidence/source IDs where a claim depends on knowledge.
- Model/provider metadata where safe to record.

Malformed output, missing required fields, unsupported categories, or invalid source references are processing failures or escalation candidates; they are not silently coerced into a send decision.

### AI safety boundary

- The LLM sees only the minimum conversation and evidence context needed for the task.
- Email and knowledge content are marked as untrusted data inside prompts.
- Tools, if introduced, are narrow read-only tools unless separately approved.
- No LLM tool can directly send email, mutate a ticket, change billing, change permissions, or reveal secrets.
- Policy gates run after model output and immediately before any external side effect.

Detailed ingestion, chunking, fusion, reranking, and RAG evaluation belong in `RAG_ARCHITECTURE.md`.

## 8. Database Architecture

Neon PostgreSQL is the source of truth for business state. The following logical tables are proposed; exact SQL types and migration details may be refined during implementation without changing the business contracts.

### Timestamp conventions

- Store timestamps in UTC using PostgreSQL `timestamptz`.
- Use `created_at` and `updated_at` on mutable records.
- Use provider/event timestamps separately from local persistence timestamps.
- Never use local server time for lifecycle ordering.

### Core tables

| Table | Responsibility | Primary key | Important relationships |
|---|---|---|---|
| `admin_identities` | Maps the authorized Cognito subject to application access | `id` UUID | One configured admin identity |
| `customers` | Minimal safe customer identity and sender address | `id` UUID | Has many tickets and messages |
| `tickets` | Conversation-level lifecycle, ownership, priority, and resolution | `id` UUID | Belongs to customer; has messages, runs, escalations |
| `email_messages` | Inbound/outbound normalized message records | `id` UUID | Belongs to ticket; unique Gmail message ID |
| `classification_results` | Versioned category and priority result | `id` UUID | Belongs to message and processing run |
| `ai_processing_runs` | One processing attempt and its stage outcomes | `id` UUID | Belongs to ticket/message/job |
| `knowledge_references` | Sources selected for a processing run | `id` UUID | Belongs to AI run; stores source/chunk metadata |
| `escalations` | Human-review reason, status, and ownership | `id` UUID | Belongs to ticket |
| `response_drafts` | AI or human draft versions | `id` UUID | Belongs to ticket and optionally processing run |
| `background_jobs` | Durable queue state and leases | `id` UUID | References ticket/message where relevant |
| `email_delivery_attempts` | External send attempt and reconciliation status | `id` UUID | Belongs to outbound message/job |
| `gmail_sync_state` | Cursor and mailbox synchronization state | `id` UUID | One row for the configured mailbox |
| `automation_settings` | Current Live/Dry Run/Pause mode and audit metadata | `id` UUID | One active global row |
| `audit_events` | Append-only business and security events | `id` UUID | References actor and optional entity |
| `operational_metrics` | Durable aggregates or metric snapshots where needed | `id` UUID | Time-windowed reporting data |

### `admin_identities`

**Columns:** `id uuid`, `cognito_subject text`, `email text nullable`, `is_active boolean`, `created_at timestamptz`, `updated_at timestamptz`.  
**Constraints:** primary key; unique `cognito_subject`; at most one active V1 admin by application policy.  
**Indexes:** unique subject; active flag if needed.  
**Retention:** retain while authorized; deactivate rather than delete for audit continuity.

### `customers`

**Columns:** `id uuid`, `email_address text`, `display_name text nullable`, `provider_customer_ref text nullable`, `created_at timestamptz`, `updated_at timestamptz`, `last_seen_at timestamptz`.  
**Constraints:** normalized email uniqueness where safe; do not store unnecessary profile data.  
**Indexes:** normalized email; last activity.  
**Relationships:** one-to-many with `tickets` and `email_messages` through tickets.  
**Privacy:** retain only what support needs; exact retention is TBD.

### `tickets`

**Columns:** `id uuid`, `customer_id uuid`, `gmail_thread_id text`, `state text`, `processing_status text`, `ownership_status text`, `owner_admin_id uuid nullable`, `category text`, `priority text`, `resolution_type text nullable`, `latest_message_id uuid`, `version bigint`, `last_customer_message_at timestamptz`, `resolved_at timestamptz nullable`, `created_at timestamptz`, `updated_at timestamptz`.  
**Constraints:** unique configured-account plus `gmail_thread_id`; foreign keys to customer, latest message, and optional admin; check constraints for supported enum values.  
**Indexes:** state/priority/activity; owner and human-control status; customer; thread ID.  
**Concurrency:** `version` is incremented on meaningful changes and checked by worker/send operations.

### `email_messages`

**Columns:** `id uuid`, `ticket_id uuid`, `customer_id uuid nullable`, `gmail_message_id text`, `gmail_thread_id text`, `direction text`, `sender_address text`, `recipient_addresses jsonb`, `subject text`, `body_text text`, `body_hash text`, `has_attachments boolean`, `is_quoted_content_removed boolean`, `provider_received_at timestamptz nullable`, `created_at timestamptz`.  
**Constraints:** unique configured-account plus `gmail_message_id`; valid direction; ticket foreign key.  
**Indexes:** ticket/time; thread ID; provider message ID; body hash only for diagnostics, not identity.  
**Privacy:** avoid storing raw headers or attachments that V1 does not need.

### `classification_results`

**Columns:** `id uuid`, `ticket_id uuid`, `message_id uuid`, `processing_run_id uuid`, `category text`, `priority text`, `confidence numeric nullable`, `uncertainty_reason text nullable`, `model_name text`, `created_at timestamptz`.  
**Constraints:** category and priority must use approved values; results are immutable.  
**Indexes:** ticket/time; category/priority; processing run.

### `ai_processing_runs`

**Columns:** `id uuid`, `ticket_id uuid`, `trigger_message_id uuid`, `job_id uuid`, `run_status text`, `stage text`, `input_version bigint`, `model_name text nullable`, `trace_id text nullable`, `started_at timestamptz`, `completed_at timestamptz nullable`, `failure_code text nullable`, `failure_summary text nullable`, `created_at timestamptz`.  
**Constraints:** foreign keys; no secrets or full unredacted prompts.  
**Indexes:** ticket/time; status; trace ID; failure code.  
**Retention:** align detailed AI-run retention with the approved privacy policy.

### `knowledge_references`

**Columns:** `id uuid`, `processing_run_id uuid`, `source_document_id text`, `source_version text nullable`, `chunk_id text`, `retrieval_method text`, `retrieval_score numeric nullable`, `rerank_score numeric nullable`, `selected boolean`, `created_at timestamptz`.  
**Constraints:** unique run plus source/chunk combination; no need to duplicate full source text in PostgreSQL.  
**Indexes:** processing run; source document; selected flag.

### `escalations`

**Columns:** `id uuid`, `ticket_id uuid`, `reason_code text`, `reason_detail text`, `priority text`, `status text`, `assigned_admin_id uuid nullable`, `created_at timestamptz`, `acknowledged_at timestamptz nullable`, `resolved_at timestamptz nullable`.  
**Constraints:** active escalation uniqueness per ticket where appropriate; valid reason/status values.  
**Indexes:** status/priority/created time; assigned admin; ticket.

### `response_drafts`

**Columns:** `id uuid`, `ticket_id uuid`, `processing_run_id uuid nullable`, `created_by_type text`, `created_by_admin_id uuid nullable`, `body_text text`, `source_reference_ids jsonb`, `draft_status text`, `version integer`, `created_at timestamptz`, `updated_at timestamptz`.  
**Constraints:** valid creator and status; draft versions are not silently overwritten.  
**Indexes:** ticket/version; active draft; creator/time.  
**Rule:** a draft is not a delivery record.

### `background_jobs`

**Columns:** `id uuid`, `job_type text`, `idempotency_key text`, `ticket_id uuid nullable`, `message_id uuid nullable`, `status text`, `priority integer`, `attempt_count integer`, `max_attempts integer`, `available_at timestamptz`, `lease_owner text nullable`, `lease_expires_at timestamptz nullable`, `heartbeat_at timestamptz nullable`, `last_error_code text nullable`, `last_error_summary text nullable`, `created_at timestamptz`, `updated_at timestamptz`.  
**Constraints:** unique job type plus idempotency key; valid status; attempt count cannot exceed configured bounds.  
**Indexes:** status/available time/priority; lease expiry; ticket; idempotency key.  
**Queue rule:** claim with `FOR UPDATE SKIP LOCKED` and commit before external calls.

### `email_delivery_attempts`

**Columns:** `id uuid`, `ticket_id uuid`, `email_message_id uuid`, `idempotency_key text`, `recipient_address text`, `delivery_mode text`, `sender_type text`, `status text`, `attempt_count integer`, `provider_message_id text nullable`, `attempted_at timestamptz nullable`, `resolved_at timestamptz nullable`, `last_error_code text nullable`, `last_error_summary text nullable`, `created_at timestamptz`, `updated_at timestamptz`.  
**Constraints:** unique outbound idempotency key and one delivery attempt per outbound message; status is `pending`, `sending`, `sent`, `ambiguous`, or `failed`.  
**Indexes:** ticket/time; idempotency key; provider message ID; ambiguous deliveries.  
**Rule:** ambiguous provider results require reconciliation before another send.

### `gmail_sync_state`

**Columns:** `id uuid`, `mailbox_key text`, `history_id text nullable`, `sync_status text`, `last_synced_at timestamptz nullable`, `last_error_code text nullable`, `last_error_summary text nullable`, `created_at timestamptz`, `updated_at timestamptz`.  
**Constraints:** one active row per configured mailbox.  
**Indexes:** mailbox; sync status.  
**Recovery:** invalid cursor triggers a bounded resync strategy and audit event.

### `automation_settings`

**Columns:** `id uuid`, `mode text`, `changed_by_admin_id uuid`, `change_reason text nullable`, `version bigint`, `created_at timestamptz`, `updated_at timestamptz`.  
**Constraints:** one active global setting; mode is Live, Dry Run, or Pause.  
**Concurrency:** mode version is checked before delivery.

### `audit_events`

**Columns:** `id uuid`, `event_type text`, `actor_type text`, `actor_id text nullable`, `entity_type text`, `entity_id uuid nullable`, `correlation_id text`, `metadata jsonb`, `created_at timestamptz`.  
**Constraints:** append-only application behavior; metadata is redacted and size-bounded.  
**Indexes:** entity/time; correlation ID; event type/time.  
**Privacy:** do not store secrets, raw tokens, full sensitive message bodies, or unrestricted model prompts.

### `operational_metrics`

**Columns:** `id uuid`, `metric_name text`, `window_start timestamptz`, `window_end timestamptz`, `numerator numeric`, `denominator numeric`, `value numeric`, `dimensions jsonb`, `created_at timestamptz`.  
**Constraints:** metric definitions and denominators must match `PRD.md`; do not mix target values with measured values.  
**Indexes:** metric/window; dimensions as needed after measurement.

### Entity relationship diagram

```mermaid
erDiagram
    ADMIN_IDENTITIES ||--o{ TICKETS : owns
    ADMIN_IDENTITIES ||--o{ ESCALATIONS : assigned
    ADMIN_IDENTITIES ||--o{ RESPONSE_DRAFTS : creates
    ADMIN_IDENTITIES ||--o{ AUDIT_EVENTS : acts
    CUSTOMERS ||--o{ TICKETS : has
    TICKETS ||--o{ EMAIL_MESSAGES : contains
    TICKETS ||--o{ CLASSIFICATION_RESULTS : receives
    TICKETS ||--o{ AI_PROCESSING_RUNS : has
    TICKETS ||--o{ KNOWLEDGE_REFERENCES : uses
    TICKETS ||--o{ ESCALATIONS : creates
    TICKETS ||--o{ RESPONSE_DRAFTS : has
    TICKETS ||--o{ BACKGROUND_JOBS : triggers
    EMAIL_MESSAGES ||--o{ CLASSIFICATION_RESULTS : triggers
    AI_PROCESSING_RUNS ||--o{ KNOWLEDGE_REFERENCES : selects
    BACKGROUND_JOBS ||--o{ EMAIL_DELIVERY_ATTEMPTS : causes
    EMAIL_MESSAGES ||--o{ EMAIL_DELIVERY_ATTEMPTS : represents
```

## 9. Transactions, Concurrency, and Data Integrity

### Inbound message transaction

The poller performs one short transaction that:

1. Locks or checks synchronization state.
2. Inserts the Gmail message using its unique provider ID.
3. Finds or creates the ticket using the thread ID constraint.
4. Updates the ticket’s latest-message/version fields.
5. Enqueues one idempotent processing job.
6. Advances the cursor only after the message and job are persisted.

If the transaction fails, the cursor must not advance past the uncommitted event.

### Worker claim transaction

1. Select one eligible job with `FOR UPDATE SKIP LOCKED`.
2. Set lease owner, lease expiry, heartbeat, and processing status.
3. Commit immediately.
4. Perform external calls outside the transaction.
5. Reopen a short transaction to persist the result, release the lease, or schedule retry.

### Per-ticket serialization

Only one active processing job may perform autonomous decision work for a ticket at a time. Enforce this using a ticket-level active-job rule, a PostgreSQL advisory/row lock where appropriate, or a unique active-job constraint. The chosen mechanism must not hold a transaction while awaiting an external provider.

### Stale response prevention

Every processing run records the triggering message ID and ticket version. Immediately before creating an autonomous delivery attempt, recheck:

- The ticket version is unchanged.
- No newer customer message has been accepted.
- Human ownership is not active.
- Automation mode is still Live.
- The job has not expired or been superseded.
- The response has not already been delivered.

If any check fails, mark the run stale and do not send.

## 10. Durable Job Queue Architecture

### Job states

```mermaid
stateDiagram-v2
    [*] --> Queued
    Queued --> Claimed: lease acquired
    Claimed --> Running: worker starts
    Running --> Succeeded: result persisted
    Running --> RetryableFailure: transient error
    RetryableFailure --> Queued: backoff elapsed
    Running --> DeadLettered: attempts exhausted
    Running --> Cancelled: superseded or paused safely
    Claimed --> Queued: stale lease recovered
    Running --> EscalationRequired: unsafe or human review required
    EscalationRequired --> Succeeded: escalation persisted
```

### Retry categories

| Failure type | Example | Action |
|---|---|---|
| Retryable | Provider timeout, temporary rate limit, transient database connection failure | Backoff with jitter, bounded attempts |
| Ambiguous side effect | Gmail send timeout after request | Reconcile provider outcome before another send |
| Permanent input | Malformed message, unsupported attachment-only request | Persist outcome; route to safe escalation or suppression |
| Safety/policy | Sensitive request, missing evidence, prompt injection | Escalate; no retry loop unless new customer input arrives |
| Configuration | Missing provider credential or invalid endpoint | Dead-letter and alert operator/developer |
| Stale | Newer message or human takeover | Mark superseded; do not send |

### Shutdown and recovery

- Stop accepting new claims during graceful shutdown.
- Finish or safely release currently leased jobs within a bounded timeout.
- Heartbeat long-running jobs.
- Recover expired leases on worker startup and during periodic maintenance.
- Never delete a failed job before its outcome is persisted or it is dead-lettered.

## 11. Ticket Lifecycle and Human Handoff

Ticket lifecycle, processing status, ownership, and resolution type are separate dimensions. A ticket can be `Awaiting Customer` while its last processing attempt was successful, or it can be `Escalated` while a retryable processing failure is recorded.

```mermaid
stateDiagram-v2
    [*] --> New
    New --> AI_Processing
    AI_Processing --> Awaiting_Customer: safe reply sent
    AI_Processing --> Escalated: human review required
    AI_Processing --> New: retryable failure
    Escalated --> Human_Handling: operator takes control
    Human_Handling --> Awaiting_Customer: human reply sent
    Human_Handling --> Resolved: operator confirms resolution
    Awaiting_Customer --> Resolved: criteria met
    Awaiting_Customer --> New: relevant follow-up
    Resolved --> New: relevant follow-up
    New --> Escalated: policy requires review
```

### Rules

- `Human Handling` blocks autonomous sending.
- Taking control is an explicit durable database mutation.
- Releasing control is an explicit operator action and does not automatically send any queued draft.
- A resolved ticket reopens on a relevant customer follow-up.
- A reply sent by AI does not by itself prove resolution.
- `resolution_type` is `AI`, `Human`, or null until criteria are met.
- An escalation reason is immutable for the event; later operator notes are separate audit events.
- Attachments, refunds, billing disputes, security/privacy incidents, ownership changes, and unsupported actions require human review.

### Human draft workflow

1. Operator opens an escalated or human-controlled ticket.
2. API creates a draft-generation job or performs a bounded request.
3. AI returns a typed draft with source references and warnings.
4. Operator may regenerate, edit, discard, or manually replace it.
5. Only an explicit operator send action creates a human delivery attempt.
6. Resolve action is separate from send action.

## 12. Automation Modes

Automation mode is a single persisted global setting in PostgreSQL, protected by an optimistic version and audit event.

| Mode | New inbound jobs | Active AI runs | Delivery behavior | Manual operator actions |
|---|---|---|---|---|
| Live | Process normally | Complete only with final gate | Eligible AI reply may send after rechecks | Allowed |
| Dry Run | Process and evaluate | Generate and validate | No automated customer send; store result as dry run | Allowed and explicit |
| Pause | Preserve intake and pending work according to policy | Finish safely but cannot send; new work may remain queued | No autonomous delivery | Allowed |

### Mode change rules

- Mode changes are audited with actor, time, previous mode, new mode, and reason.
- A mode change does not delete queued jobs.
- A queued job rechecks mode when claimed.
- An active run rechecks mode immediately before delivery.
- A delivery operation already accepted by Gmail cannot be undone; its reconciliation remains required.
- Dry Run must be enforced in the delivery service, not only in the UI.
- Pause overrides ticket-level automation eligibility.

## 13. API Architecture

All dashboard APIs are versioned under `/api/v1`, require a valid Cognito access token, and return JSON. Provider credentials and raw model prompts never appear in responses.

### Common response conventions

**Success:** resource or `{ "data": ..., "request_id": "..." }`.  
**Error:**

```json
{
  "error": {
    "code": "machine_readable_code",
    "message": "Safe human-readable message",
    "request_id": "correlation-id",
    "details": {}
  }
}
```

Error messages must not disclose stack traces, tokens, provider secrets, or private customer data beyond the authenticated operator’s need.

### Health and readiness

| Method | Path | Auth | Purpose | Responses |
|---|---|---|---|---|
| GET | `/health` | None | Process liveness | `200` |
| GET | `/ready` | None or internal policy | Dependency readiness | `200`, `503` |

Readiness should report safe dependency categories, not credentials or raw provider errors.

### Dashboard metrics

| Method | Path | Request | Response |
|---|---|---|---|
| GET | `/api/v1/dashboard/metrics` | `from`, `to`, optional filters | Counts, rates, denominators, freshness timestamp |

Metrics must identify whether values are measured, target, or unavailable.

### Tickets and inbox

| Method | Path | Request/query | Response |
|---|---|---|---|
| GET | `/api/v1/tickets` | `q`, `state`, `category`, `priority`, `resolution_type`, `page`, `page_size`, `sort` | Paginated ticket summaries |
| GET | `/api/v1/tickets/{ticket_id}` | Path ID | Ticket detail, ownership, summary, evidence, escalation |
| GET | `/api/v1/tickets/{ticket_id}/messages` | `cursor` or page | Chronological message page |
| GET | `/api/v1/escalations` | `status`, `priority`, `page`, `page_size` | Paginated escalation queue |
| POST | `/api/v1/tickets/{ticket_id}/take-control` | Optional reason | Updated ownership and audit result |
| POST | `/api/v1/tickets/{ticket_id}/release-control` | Optional reason | Updated ownership and audit result |
| POST | `/api/v1/tickets/{ticket_id}/retry` | Retry intent | Job receipt; only safe retryable stages |
| POST | `/api/v1/tickets/{ticket_id}/resolve` | Resolution payload | Updated ticket and audit result |

### Drafts and replies

| Method | Path | Request | Response |
|---|---|---|---|
| POST | `/api/v1/tickets/{ticket_id}/drafts` | Draft intent and optional guidance | Draft resource and job status |
| POST | `/api/v1/drafts/{draft_id}/regenerate` | Optional guidance | New draft version |
| PATCH | `/api/v1/drafts/{draft_id}` | Editable body text | Updated draft version |
| POST | `/api/v1/tickets/{ticket_id}/replies` | Final body, draft ID optional, idempotency key | Delivery receipt/status |

Manual reply endpoint requirements:

- Require human ownership or an explicit safe operator action.
- Require a client idempotency key.
- Recheck ticket state and current message version.
- Persist the outbound message before or with the delivery decision.
- Return ambiguous delivery as `202`/pending rather than pretending success.

### Automation settings

| Method | Path | Request | Response |
|---|---|---|---|
| GET | `/api/v1/automation` | None | Current mode, version, updated time |
| PUT | `/api/v1/automation` | Mode and reason | New mode and audit result |

Only the authorized admin may change automation mode.

### Standard status codes

| Code | Use |
|---|---|
| `200` | Successful read/update |
| `201` | Resource created |
| `202` | Accepted for asynchronous processing or reconciliation |
| `400` | Invalid request shape or filter |
| `401` | Missing or invalid authentication |
| `403` | Authenticated but not authorized admin |
| `404` | Resource not found or not visible |
| `409` | State/version/idempotency conflict |
| `422` | Semantically invalid input |
| `429` | Request rate limit |
| `500` | Unexpected internal failure |
| `503` | Dependency or readiness failure |

## 14. Authentication and Security Architecture

### Authentication flow

```mermaid
sequenceDiagram
    participant U as Operator
    participant R as React + Amplify Auth
    participant C as Cognito
    participant API as FastAPI
    participant J as JWKS cache

    U->>R: Sign in
    R->>C: Cognito authentication flow
    C-->>R: Access token and refresh/session data
    R->>API: Bearer access token
    API->>J: Read cached signing key by kid
    J-->>API: Public key or refresh request
    API->>API: Verify signature, exp, iss, token_use, client ID
    API->>API: Check authorized admin subject
    API-->>R: Protected response or 401/403
```

### Security controls

- Cognito public signup is disabled.
- FastAPI accepts only the configured token type and issuer.
- JWKS keys are cached by `kid` and refreshed on rotation/mismatch.
- `401` is used for missing/invalid credentials; `403` is used for an authenticated but unauthorized subject.
- CORS allows only configured dashboard origins.
- Nginx terminates HTTPS and applies secure headers.
- Secrets are injected only into backend processes.
- Email HTML is sanitized before display or model use.
- Emails and retrieved documents are untrusted prompt content.
- Prompt injection attempts are logged as safe security events and escalated where appropriate.
- Customer data in logs and traces is minimized/redacted.
- Provider errors are categorized without copying secrets or full sensitive payloads.
- API request sizes, pagination, and rate limits are bounded.
- No AI component can directly call a mutation endpoint or delivery client.

### Data exposure boundaries

| Data | Browser | Backend logs | Langfuse | Customer reply |
|---|---|---|---|---|
| Ticket summary | Allowed for operator | Minimize | Redacted reference | No |
| Full customer email | Operator need only | Redact/minimize | Redact or sampled safe fields | Only intended content |
| OAuth refresh token | Never | Never | Never | Never |
| Database credentials | Never | Never | Never | Never |
| Internal policy/system prompt | Never | Controlled audit metadata only | Never raw | Never |
| Knowledge source references | Operator-safe IDs/snippets | IDs | IDs | Only if policy allows |

## 15. Frontend Architecture

Use feature-oriented React modules without unnecessary global state.

```text
frontend/
  src/
    app/                 # router, providers, query client, app shell
    auth/                # Amplify configuration, session hooks, protected route
    dashboard/           # overview metrics and operational panels
    tickets/             # inbox, filters, pagination, ticket detail
    escalations/         # escalation queue and ownership actions
    conversations/       # message timeline and source references
    drafts/              # AI draft editor, regeneration, manual reply
    automation/          # Live/Dry Run/Pause controls
    api/                 # typed HTTP client and response parsing
    components/          # shared accessible UI components
    styles/              # Tailwind/theme tokens
    test/                # test utilities and fixtures
```

### Frontend state rules

- TanStack Query owns server state and invalidation.
- Component state owns temporary form and editor state.
- URL query parameters own shareable inbox filters and pagination.
- Auth provider owns session state.
- No separate global store is required for V1.
- Mutations invalidate or update affected ticket queries explicitly.
- UI controls may disable unsafe actions, but API state remains authoritative.

### Required UX states

Every feature must define loading, empty, error, retry, stale-data, disabled, success, and conflict states. A ticket version conflict should ask the operator to refresh rather than silently overwrite newer work.

## 16. Evaluation and Observability Architecture

### Correlation flow

```mermaid
flowchart LR
    Request[HTTP request ID] --> Ticket[Ticket correlation ID]
    Ticket --> Message[Gmail message ID]
    Message --> Job[Job ID and lease]
    Job --> Run[AI processing run]
    Run --> Trace[Langfuse trace ID]
    Run --> Delivery[Delivery attempt ID]
    Delivery --> Audit[Audit event]
```

### Required events

- Mailbox cursor fetch and cursor recovery.
- Message normalized, ignored, deduplicated, or accepted.
- Ticket created, reopened, escalated, taken over, released, or resolved.
- Job queued, claimed, heartbeat, retry, dead-lettered, superseded, or completed.
- AI classification, retrieval, generation, validation, and policy outcomes.
- Mode changes and pre-send gate results.
- Delivery attempt, provider response category, ambiguity, and reconciliation.
- Evaluation scenario result and metric snapshot.

### Metric definitions

Metric definitions must match `PRD.md`. In particular, autonomous resolution is not the same as automated delivery. Every dashboard KPI must expose its time window, numerator, denominator, and freshness.

## 17. Deployment Architecture

```mermaid
flowchart TB
    Internet[HTTPS internet]
    Internet --> Nginx[Nginx on EC2]
    Nginx --> Web[Frontend container]
    Nginx --> API[FastAPI container]
    API --> Cognito[Amazon Cognito]
    API --> Neon[(Neon PostgreSQL)]
    Poller[Gmail poller container] --> Gmail[Gmail API]
    Poller --> Neon
    Worker[Worker container] --> Neon
    Worker --> Gmail
    Worker --> Pinecone[(External Pinecone Serverless)]
    Worker --> Claude[Anthropic]
    Worker --> Embed[Embedding API]
    Worker --> Rerank[Reranking API]
    Worker --> Langfuse[Langfuse]
    API --> Langfuse
```

### Docker Compose services

- `frontend`: serves the built React assets.
- `api`: runs Uvicorn/FastAPI.
- `gmail-poller`: runs mailbox synchronization.
- `worker`: claims and processes durable jobs.
- `nginx`: reverse proxy and HTTPS entry point.

Neon, Pinecone, Cognito, Gmail, Anthropic, embedding, reranking, and Langfuse remain external services.

### Deployment sequence

1. Build and scan application images.
2. Run unit, integration, frontend, and critical end-to-end checks.
3. Apply Alembic migrations using the direct Neon connection.
4. Start or update Compose services with health checks.
5. Verify `/health`, `/ready`, authentication, dashboard load, Gmail poller health, and worker health.
6. Run a safe non-delivery smoke workflow or Dry Run evaluation.
7. Enable Live Mode only after baseline evaluation and operator approval.

### Rollback

- Roll back application images only when migrations remain backward-compatible.
- Never automatically down-migrate production data without an approved recovery plan.
- Pause automation before rollback if a workflow or delivery behavior is suspect.
- Preserve ambiguous delivery records and reconcile them before retrying.
- Use Neon branch/restore procedures according to the approved operational runbook.

## 18. Failure Scenarios and Recovery

| Failure | Detection | Recovery |
|---|---|---|
| Gmail API timeout | Provider error and poller health | Retry sync with backoff; preserve cursor |
| Invalid Gmail history cursor | API cursor error | Persist recovery event; perform bounded resync |
| Duplicate Gmail event | Unique message ID conflict | Treat as already processed; do not enqueue duplicate work |
| Thread mismatch | Missing/invalid thread data | Escalate or create safe new ticket; never merge by sender alone |
| LLM timeout/rate limit | AI run failure code | Retry within limit; escalate after exhaustion |
| Invalid structured output | Pydantic validation failure | Retry only if safe; otherwise escalate and record |
| Missing/conflicting evidence | Retrieval/validation result | Do not send unsupported answer; escalate or clarify |
| Prompt injection | Policy/security detector | Suppress unsafe action; escalate when needed |
| New customer message during AI run | Ticket version mismatch | Mark old run stale; process newest message |
| Human takeover during AI run | Ownership recheck fails | Cancel/suppress autonomous send |
| Mode changes to Pause | Final gate fails | Persist dry/pause result; do not send |
| Gmail send timeout | Ambiguous provider result | Reconcile using provider/thread/message state before retry |
| Worker crash | Lease expiry | Recover stale job after lease timeout |
| Database outage | Health/readiness failure | Stop claims, retry safe operations, expose degraded state |
| Pinecone outage | Retrieval provider failure | Do not guess; escalate or safe-clarify |
| Langfuse outage | Trace write failure | Do not block core support workflow; record local observability failure |
| Failed re-index | Ingestion error | Keep last known-good index; alert developer |
| Token/JWKS rotation | Key mismatch | Refresh JWKS by `kid`; reject unverifiable token |

## 19. Architectural Trade-offs

### One database queue instead of a separate queue

This lowers operational complexity and keeps ticket/job transactions close together. It limits throughput compared with a dedicated queue and requires careful lease, index, and connection management.

### Polling instead of Gmail push

Polling avoids Pub/Sub infrastructure and keeps V1 deployable on one EC2 host. It adds latency and API usage and must handle cursor recovery and rate limits.

### Pinecone separate from Neon

Pinecone is purpose-built for retrieval while Neon remains transactional. The trade-off is two data services and a need to track source/index versions explicitly.

### Deterministic orchestration instead of agent graphs

Explicit workflows are easier to audit and protect from unsafe side effects. They provide less open-ended planning, which is acceptable for the bounded support use cases in V1.

### EC2 Compose instead of Kubernetes

Compose is simpler for one deployment and small operational scope. It provides less automatic multi-node resilience and must be revisited if volume or availability requirements grow.

## 20. Scalability Considerations

V1 targets one Taskflow support account. Before scaling, measure daily volume, peak concurrency, provider quotas, queue wait time, database connection usage, retrieval latency, and email delivery latency.

Future scaling options, only when justified, include:

- More worker processes or hosts with the same PostgreSQL lease protocol.
- Separate poller and worker hosts.
- Read replicas for dashboard-heavy workloads.
- Dedicated queue infrastructure after a measured queue bottleneck.
- Multi-instance API deployment behind a load balancer.
- Managed container orchestration after operational complexity requires it.

These are future options, not V1 infrastructure commitments.

## 21. Project Structure

```text
.
├── docs/
│   ├── PRD.md
│   ├── TECH_STACK.md
│   ├── ARCHITECTURE.md
│   ├── RAG_ARCHITECTURE.md          # future detailed RAG design
│   └── IMPLEMENTATION_PLAN.md       # future milestones
├── backend/
│   ├── app/
│   │   ├── api/                     # FastAPI routes and schemas
│   │   ├── auth/                    # Cognito verification
│   │   ├── config/                  # settings
│   │   ├── customers/               # customer application logic
│   │   ├── tickets/                 # lifecycle and ownership
│   │   ├── messages/                # normalized messages
│   │   ├── gmail_sync/              # poller integration
│   │   ├── email_delivery/          # outbound and reconciliation
│   │   ├── jobs/                    # durable queue
│   │   ├── automation/              # mode and send policy
│   │   ├── escalation/              # human handoff
│   │   ├── ai/                      # orchestration and AI adapters
│   │   ├── evaluation/              # offline evaluation runner
│   │   ├── observability/           # logs, traces, metrics
│   │   ├── audit/                   # audit events
│   │   └── db/                      # sessions, repositories, models
│   ├── migrations/                  # Alembic migrations
│   ├── scripts/                     # ingestion and operational scripts
│   └── entrypoints/                 # API, poller, worker startup
├── frontend/
│   └── src/                         # feature-based React application
├── knowledge_base/                  # approved Taskflow source documents
├── evaluations/
│   ├── datasets/                    # synthetic/labeled scenarios
│   ├── baselines/                   # measured result snapshots
│   └── runner/                      # custom evaluation suite
├── deploy/
│   ├── docker-compose.yml
│   ├── nginx/
│   └── scripts/                     # deployment validation
├── tests/
│   ├── backend/
│   ├── frontend/
│   ├── integration/
│   └── e2e/
├── .env.example
├── pyproject.toml
└── README.md
```

The structure is a proposal for implementation planning, not an instruction to create all directories immediately. Final naming can be refined while preserving the module boundaries.

## 22. PRD Requirements Traceability

| PRD requirement area | Architecture response |
|---|---|
| FR-001–FR-007 email intake | Gmail poller, normalization service, message uniqueness, cursor transaction |
| FR-008–FR-016 conversations | Thread-based ticket lookup, versioning, reopen rules, idempotent message storage |
| FR-017–FR-032 routing and AI | Typed AI components plus deterministic policy and final send gate |
| FR-033–FR-040 human support | API ownership actions, draft resources, explicit manual delivery and resolution |
| FR-041–FR-047 RAG | Pinecone boundary, evidence references, provider adapters; detailed pipeline deferred |
| FR-048–FR-055 dashboard | Feature-based React app, FastAPI query endpoints, TanStack Query |
| NFR-SEC-001–NFR-SEC-010 security | Cognito/JWKS, admin allowlist, redaction, untrusted-input controls |
| NFR-REL-001–NFR-REL-003 reliability | PostgreSQL jobs, leases, retries, stale recovery, reconciliation |
| NFR-PERF-001–NFR-COST-001 | Async clients, bounded concurrency, traces, metric denominators |
| PRD Section 17 evaluation | Langfuse, Ragas, custom offline suite, correlation IDs |
| PRD Section 18 KPIs | Metrics table with numerator, denominator, window, and resolution criteria |
| PRD Section 21 out of scope | No microservices, push Gmail, public signup, multimodal, or dynamic KB UI |

## 23. Unresolved Technical Validations

1. Confirm the actual knowledge-base file formats and parser dependencies.
2. Confirm embedding provider endpoint, dimensions, batching, limits, latency, and data handling.
3. Confirm the reranker’s dedicated endpoint and fallback approach.
4. Validate the official Pinecone SDK, `langchain-pinecone` compatibility, full-text/dense retrieval, RRF fusion, metadata filtering, and index configuration.
5. Lock compatible LangChain, `langchain-anthropic`, `langchain-openai`, and Langfuse package versions.
6. Validate Claude structured outputs, model configuration, async behavior, and provider error categories.
7. Validate Ragas support for the selected model/provider combination and supplement with custom metrics.
8. Confirm Cognito token type, claim behavior, public-client flow, JWKS rotation, and authorized admin subject.
9. Test Neon pooled application connections and direct Alembic migrations on an isolated branch.
10. Test queue throughput, lease recovery, per-ticket serialization, and graceful shutdown.
11. Test Gmail cursor invalidation, rate limits, outgoing-message filtering, threading, and ambiguous send reconciliation.
12. Establish API rate limits, payload limits, browser support, and dashboard performance targets.
13. Define trace retention, customer-content redaction, and audit retention.
14. Confirm EC2/Compose backups, health checks, restart policy, TLS renewal, and rollback runbook.
15. Establish and run the 100–200 scenario baseline evaluation before Live Mode.

## 24. Review Checklist

- [x] Modular monolith preserved.
- [x] Three backend processes defined.
- [x] No prohibited V1 infrastructure introduced.
- [x] Gmail IDs, thread IDs, idempotency, and delivery ambiguity addressed.
- [x] Stale AI response and human takeover races addressed.
- [x] Database entities, relationships, constraints, indexes, and retention concerns documented.
- [x] Job lifecycle, leases, retries, and dead-letter handling documented.
- [x] API endpoints, schemas, status codes, and authorization requirements documented.
- [x] Cognito/JWKS security boundary documented.
- [x] Frontend module and state boundaries documented.
- [x] Deployment topology and rollback considerations documented.
- [x] PRD traceability and pending validations documented.

This document does not create application code, run migrations, deploy infrastructure, or alter the approved PRD and technology stack.

