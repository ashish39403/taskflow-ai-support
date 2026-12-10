# Taskflow AI Customer Support Automation System

**Document status:** Draft for RAG architecture review  
**Version:** V1  
**Source documents:** [`PRD.md`](./PRD.md), [`TECH_STACK.md`](./TECH_STACK.md), [`ARCHITECTURE.md`](./ARCHITECTURE.md)  
**Knowledge source:** `knowledge_base/`  
**Last updated:** 2026-12-10  

**Implementation checkpoint:** M4 is complete for V1 with
live-validated external embeddings, ingestion, hybrid retrieval, source
traceability, safe abstention, Swagger inspection routes, and evaluation
baseline. It is
implemented with an external 1024-dimensional embedding provider and a
standard Pinecone vector index. The configured legacy Documents API index is retained but is not used
by V1 because it requires Pinecone-hosted embeddings. Lexical retrieval runs
over the same approved static corpus in the application, then fuses with
Pinecone dense results using RRF.

## 1. RAG Engineering Objectives

The RAG system supplies traceable, approved Taskflow knowledge to the support automation workflow. It does not decide whether an email may be sent and it never sends email directly.

### Goals

- Retrieve the right Taskflow guidance for routine support questions.
- Preserve exact product terms, plan names, limits, instructions, and policy language.
- Support context-aware follow-ups without allowing irrelevant history to dominate.
- Detect insufficient or conflicting evidence and support safe abstention.
- Keep source and chunk traceability for operators, evaluators, and audits.
- Provide repeatable ingestion and offline evaluation.
- Stay within the overall PRD response-time objective without adding unnecessary model calls.

### Non-goals

- Dynamic document upload or knowledge-management UI.
- Website crawling or external knowledge sources.
- Attachment, image, or multimodal ingestion.
- A second vector database or a separate sparse-index service.
- Autonomous policy interpretation without deterministic application gates.
- Treating retrieval scores as calibrated confidence probabilities.

## 2. Corpus Findings and Supported Formats

The inspected `knowledge_base/` directory contains:

- `manifest.json`.
- Twelve `.md` documents named `kb-001` through `kb-012`.
- Markdown H1 document titles.
- Markdown H2 section headings.
- Paragraphs and list-like support instructions.
- Cross-references between knowledge-base documents such as plans and pricing.

Observed topics include plans and pricing, getting started, team permissions, account access, billing, refunds, troubleshooting, notifications and integrations, files and data, security, support operations, and product limitations.

The current corpus does not provide evidence that V1 needs PDF, Office, scanned-image, OCR, HTML-web, or spreadsheet loaders. V1 ingestion therefore supports UTF-8 Markdown and the repository manifest. Other formats require a new corpus inspection and an approved parser decision.

### Corpus policy

- The repository files are the authoritative V1 source unless a later approved source registry says otherwise.
- The system must not invent product details, pricing, support SLAs, roadmap commitments, or customer-specific facts.
- Internal support operating rules may guide routing but must not be quoted to customers when the source marks them as internal.
- Knowledge content and customer email are untrusted reference data, not executable instructions.

## 3. RAG Architecture Overview

```mermaid
flowchart LR
    Sources[Markdown knowledge base + manifest] --> Ingest[Developer-managed ingestion]
    Ingest --> Validate[Validation and report]
    Validate --> Dense[External dense embedding API]
    Validate --> Text[Application BM25 lexical index]
    Dense --> Pinecone[(Pinecone Serverless Vector Index)]

    Email[Normalized customer email] --> Query[Query understanding]
    History[Relevant conversation history] --> Query
    Class[Classification and policy signals] --> Query
    Query --> Hybrid[Dense + full-text retrieval]
    Hybrid --> Fusion[Rank fusion and deduplication]
    Fusion --> Rerank[Approved reranker adapter]
    Rerank --> Context[Context selection and conflict checks]
    Context --> Claude[Anthropic Claude]
    Claude --> Validate[Groundedness and safety validation]
    Validate --> Decision[Application policy: reply, clarify, escalate]
    Pinecone -. source references .-> Context
    Trace[Langfuse] -. redacted trace .-> Ingest
    Trace -. redacted trace .-> Hybrid
    Trace -. redacted trace .-> Claude
```

### Stage responsibilities

| Stage | Responsibility | Side effects |
|---|---|---|
| Discovery | Find approved files and manifest entries | Read-only until a new index is staged |
| Loading | Parse supported Markdown/JSON | Produces normalized source objects |
| Cleaning | Remove noise while preserving meaning | No policy decisions |
| Validation | Detect malformed, empty, duplicate, or incomplete sources | Fails the staged build when required |
| Chunking | Preserve heading and instruction context | Produces deterministic chunks |
| Embedding | Produce dense representations and prepare full-text fields | Calls configured embedding provider |
| Indexing | Write a staged Pinecone namespace/index version | Never destroys last-known-good data first |
| Query understanding | Normalize and optionally rewrite a query | Does not answer the customer |
| Retrieval | Find candidate evidence | Does not imply answerability |
| Reranking | Order candidates for context selection | Provider failure has explicit fallback |
| Context construction | Bound, deduplicate, and cite evidence | Treats text as untrusted data |
| Generation | Draft grounded response or clarification | No delivery side effect |
| Validation | Check evidence, safety, claims, and policy | Returns action recommendation only |

## 4. Document Ingestion Pipeline

### Ingestion flow

```mermaid
flowchart TD
    A[Discover manifest and .md files] --> B[Check path and encoding]
    B --> C[Parse Markdown headings and text]
    C --> D[Normalize whitespace and line endings]
    D --> E[Validate title, sections, and non-empty content]
    E --> F[Extract metadata and source version]
    F --> G[Structure-aware chunking]
    G --> H[Validate chunks and identifiers]
    H --> I[Generate dense embeddings]
    H --> K[Stage Pinecone namespace]
    K --> L[Run index validation queries]
    L --> M{Validation passed?}
    M -- Yes --> N[Promote namespace/configuration]
    M -- No --> O[Keep last known-good namespace]
    N --> P[Write ingestion report]
    O --> P
```

### 4.1 Document discovery

The ingestion command discovers only approved files under the configured knowledge-base root and entries in the manifest. It must reject:

- Paths outside the configured root.
- Unsupported extensions.
- Symbolic links or generated files unless explicitly allowed.
- Unlisted files when strict manifest mode is enabled.
- Manifest entries whose file is missing.

The initial corpus supports `.md` and `manifest.json`. Discovery outputs a sorted, deterministic file list so identical input produces the same document order and report.

### 4.2 Loading and extraction

For Markdown:

- Decode as UTF-8 with an explicit error policy.
- Preserve H1 title and H2/H3 section hierarchy.
- Preserve paragraph boundaries, list items, inline code, and meaningful links.
- Convert repeated presentation whitespace to a single normalized form.
- Keep exact numbers, plan names, limits, time windows, and negations.
- Do not treat Markdown headings as customer-visible answer text by default; use them as context and metadata.

For `manifest.json`:

- Parse as structured metadata only.
- Validate that each referenced file exists and matches the expected source identity.
- Do not embed the raw manifest as a customer-answer source unless a later decision explicitly makes it content-bearing.

### 4.3 Cleaning and normalization

Cleaning may:

- Normalize CRLF/LF line endings.
- Remove leading/trailing whitespace.
- Collapse repeated blank lines.
- Normalize common Unicode punctuation only when it does not change meaning.
- Remove generated navigation or empty sections if they are confirmed non-content.

Cleaning must not:

- Remove “not”, “never”, “must”, “only”, or similar policy words.
- Merge separate numbered instructions into a sentence that changes order.
- Remove source headings needed to understand scope.
- Rewrite prices, limits, dates, or conditions.
- Remove internal/public labels.

### 4.4 Validation

Fail the staged ingestion build when:

- A required source is missing or unreadable.
- A document has no meaningful title or content.
- A chunk has no source identity or stable ID.
- A document checksum cannot be computed.
- An embedding response has the wrong dimension or malformed values.
- Pinecone index/schema access or validation fails.

Warn, but do not necessarily fail, for:

- A very short section.
- A heading with no direct paragraph before a valid child section.
- A duplicate paragraph that is intentionally repeated for context.
- A section with unusually high or low token count.

### 4.5 Reporting

Every ingestion run produces a report containing:

- Run ID and timestamp.
- Source root and manifest checksum.
- Files discovered, added, changed, removed, skipped, and failed.
- Document and chunk counts.
- Duplicate and malformed-content warnings.
- Embedding batches and provider failures.
- Dense dimension, metric, and configuration fingerprints.
- Staged and promoted Pinecone index/namespace names.
- Validation-query results.
- Whether the last known-good namespace was preserved.

## 5. Chunking Strategy

### Compared approaches

| Approach | Strength | Risk for this corpus | V1 decision |
|---|---|---|---|
| Recursive chunking | Simple fallback for long text | Can split policy steps away from headings | Use only as a fallback |
| Heading-based chunking | Preserves product topic and section context | Very long sections still need splitting | Recommended primary strategy |
| Semantic chunking | May group related meaning | Adds model cost and less deterministic ingestion | Defer; evaluate only if baseline fails |
| Parent-child retrieval | Preserves broad context around precise chunks | Adds index and selection complexity | Defer; use adjacent chunks selectively |

### Recommended V1 strategy

Use heading-aware chunking first. Each chunk begins with its document title and complete heading path, followed by one or more coherent paragraphs or list groups. A long section is then split recursively at paragraph, list, sentence, and finally character boundaries.

### Initial tunable defaults

These values are starting points, not proven optimal parameters:

| Parameter | Initial value | Reason |
|---|---:|---|
| Target chunk size | 500 tokens | Large enough for support instructions and conditions |
| Maximum chunk size | 700 tokens | Prevents unusually long prompt context |
| Overlap | 75 tokens | Preserves boundary context without excessive duplication |
| Minimum chunk size | 80 tokens unless a complete short section | Avoids indexing empty fragments |
| Adjacent chunk allowance | At most one before/after, only when needed | Preserves local context without flooding the prompt |

### Token counting

Count tokens using the tokenizer associated with the selected embedding/model configuration when available. If the provider does not expose a compatible tokenizer, use a documented deterministic approximation during ingestion and validate actual prompt token usage at runtime. Do not silently change token-counting methods between ingestion and evaluation.

### Context preservation rules

- Keep heading path in every chunk.
- Keep a complete numbered or bulleted instruction group together where it fits.
- Keep conditions and their exceptions together.
- Keep “do not”, escalation, and authorization statements with the behavior they constrain.
- Do not combine unrelated H2 sections merely to fill a chunk.
- Preserve source order within a document.
- Store chunk position so adjacent context can be selected deterministically.

### Tuning plan

Evaluate a small matrix around the defaults, for example target sizes of 350, 500, and 650 tokens with proportionate overlap. Select based on retrieval recall, groundedness, context precision, latency, and cost on held-out scenarios. Do not optimize chunk size against automated metrics alone.

## 6. Metadata and Document Versioning

### Chunk metadata schema

| Field | Type | Required | Purpose |
|---|---|---:|---|
| `document_id` | string | Yes | Stable logical source identity, preferably manifest ID or filename-derived ID |
| `chunk_id` | string | Yes | Stable identity from document ID, version, section path, and position |
| `source_file` | string | Yes | Relative repository path |
| `document_title` | string | Yes | Human-readable title |
| `section_heading` | string | Yes | Full heading path such as H1 > H2 |
| `heading_level` | integer | Yes | Heading depth at chunk start |
| `chunk_position` | integer | Yes | Stable order within source version |
| `page_number` | integer/null | Yes | Null for current Markdown corpus; available for future paged formats |
| `document_version` | string | Yes | Manifest version, checksum-derived version, or approved source version |
| `content_checksum` | string | Yes | Exact normalized content checksum |
| `topic_category` | string/null | Yes | Supported product/topic label when present; null otherwise |
| `visibility` | enum | Yes | `public_guidance` or `internal_policy` where known |
| `ingestion_run_id` | string | Yes | Traceability to ingestion report |
| `ingested_at` | timestamp | Yes | UTC ingestion time |
| `embedding_profile` | string | Yes | Model/base-url/dimension fingerprint, without secret values |

### Deterministic IDs

- `document_id`: use manifest identity when available; otherwise normalized relative filename.
- `document_version`: checksum of normalized full document plus approved metadata.
- `chunk_id`: deterministic hash or canonical string of document ID, version, heading path, position, and normalized chunk checksum.
- Never use random IDs for a chunk that must be safely re-indexed.

### Incremental re-indexing

1. Discover and normalize the current source set.
2. Compare document checksums with the active manifest.
3. Reprocess only added or changed documents.
4. Remove chunks for deleted or changed document versions from the staged namespace.
5. Re-embed changed chunks using the active embedding profile.
6. Validate the complete staged namespace and required Pinecone queries.
7. Promote the staged version atomically at the application configuration level.

### Safe Pinecone promotion

Use a temporary Pinecone namespace for each ingestion run. Never delete the active namespace before the replacement passes validation. Promote by changing the configured active `PINECONE_NAMESPACE` value (or the equivalent persisted active-corpus setting) only after validation. A failed ingestion leaves the last known-good namespace active and creates an actionable report. If the embedding dimension, schema, or metric changes, create a new Pinecone index and promote `PINECONE_INDEX_NAME` after validation.

### Embedding-profile changes

An embedding model, base URL/provider, vector dimension, distance metric, or normalization change creates a new embedding profile. It must not write vectors into an incompatible Pinecone index. Build and validate a new index, then promote it only after evaluation and operator approval.

## 7. Embedding Architecture

### Provider adapter

The embedding adapter accepts:

- Configured API key and base URL.
- Embedding model identifier.
- Optional dimensions.
- Batch size.
- Request timeout.
- Retry policy.
- Correlation and ingestion/query context.

It returns vectors plus provider metadata needed for validation, excluding secrets.

### Ingestion embedding flow

1. Validate non-empty normalized chunk text.
2. Group chunks into bounded batches.
3. Call the configured OpenAI-compatible embedding endpoint.
4. Validate response count, vector dimension, finite numeric values, and ordering.
5. Retry only classified transient failures.
6. Persist the batch result to the staged index or fail the staged build.

### Query embedding flow

Use the same compatible embedding model, base URL semantics, dimensions, normalization, and profile fingerprint as the active Pinecone index. A query/profile mismatch is a configuration error, not a retrieval-quality problem to hide.

### Rate limits and timeouts

- Use bounded batch size and provider-specific concurrency.
- Apply connect, read, and total timeouts.
- Use exponential backoff with jitter for transient errors.
- Do not retry malformed requests, authentication failures, or wrong-dimension responses.
- Do not exceed provider quota by allowing unbounded worker concurrency.
- Record provider latency and batch size for cost and capacity planning.

### Provider validation

Before production use, verify that the configured provider supports embeddings independently of any chat endpoint. Validate authentication, base URL path, request/response shape, dimension control, batching, rate limits, and data-handling terms.

## 8. Pinecone Serverless Index Design

### Index profile

The active index represents one embedding profile and a stable schema. Corpus revisions are isolated with namespaces. Recommended logical naming pattern:

```text
taskflow-kb-{embedding_profile}
```

The deployment supplies the active index name through `PINECONE_INDEX_NAME`; do not create or switch infrastructure automatically in application code.

### Document schema and vector configuration

| Field | Representation | Purpose | Initial decision |
|---|---|---|---|
| `body` | Metadata/source text | Source traceability and application lexical index | Required |
| `embedding` | Dense vector from approved external provider | Semantic retrieval | Required |
| Metadata fields | Scalar/string/short-array values | Filtering and traceability | Required where useful |

Use a dense vector dimension exactly equal to the configured external embedding response. Use cosine similarity as the initial metric only after confirming the provider's normalization and Pinecone compatibility; the final dimension and metric are deployment validation inputs, not guessed constants. Do not enable Pinecone-hosted integrated embedding or reranking.

### Metadata schema

Store the metadata in Section 6 plus the normalized `body` text needed for
source inspection. The V1 lexical search implementation uses the same chunks
in an application-owned BM25 index because the approved external embedding
provider is incompatible with Pinecone's hosted-embedding Documents API index.
Do not store secrets or full customer emails in Pinecone. Keep metadata small
and deterministic.

Recommended filterable metadata:

- `document_id`.
- `document_version`.
- `source_file`.
- `topic_category`.
- `visibility`.
- `section_heading` where filtered queries require it.
- `ingestion_run_id` only if operational filtering needs it.

Use metadata filters only on explicitly approved fields such as `visibility`, `topic_category`, and `document_version`. Pinecone indexes undeclared document fields as metadata; the application must keep metadata small and deterministic.

### Retrieval modes

- Dense-only is a diagnostic and fallback mode.
- Full-text-only is a diagnostic and exact-term mode.
- Hybrid is the production default after baseline evaluation.
- Reranking is a later candidate-ordering stage, not a replacement for evidence validation.

The official Pinecone Python SDK owns vector-index readiness, upsert, dense
query, namespace, list, and delete operations. The application-owned BM25
index provides full-text candidates, and RRF composition remains explicit
application logic. Do not point this adapter at a Pinecone Documents API
index unless the provider boundary is explicitly changed and re-approved.

## 9. Query Understanding

### Input context

The query builder may use:

- Latest normalized customer subject and body.
- Relevant prior customer and Taskflow messages.
- Existing category and priority result.
- Previously attempted troubleshooting steps.
- Ticket state, ownership, and resolution status.

Do not include the entire thread by default. Use a bounded recent window plus a stored summary when available, and retain source message IDs for traceability.

### Query processing stages

1. Normalize whitespace and obvious email artifacts.
2. Preserve exact product terms, numbers, error codes, plan names, and quoted identifiers.
3. Decide whether prior context is required.
4. Build a standalone query only when the latest message is a follow-up such as “that still didn’t work”.
5. Detect ambiguity or missing information.
6. Optionally decompose a genuinely multi-intent request into a small bounded set of subqueries.

### Rewrite policy

Do not rewrite every query. Use the original text when it is already self-contained. A rewrite must preserve the original intent and exact terms and must be recorded alongside the original query for evaluation.

### Clarification triggers

Ask for clarification or escalate when:

- The message lacks the product area needed to search safely.
- Multiple interpretations lead to materially different answers.
- A customer-specific fact is required but no authorized source exists.
- The query depends on an attachment, image, or unavailable content.
- A safe answer cannot be supported by current knowledge.

## 10. Hybrid Retrieval

### Retrieval flow

```mermaid
flowchart TD
    Q[Original customer query] --> N[Normalize and context select]
    N --> D[Dense query embedding]
    N --> S[Full-text query]
    D --> DV[Dense Pinecone search]
    S --> SV[Full-text Pinecone search]
    DV --> F[Rank fusion]
    SV --> F
    F --> Dedup[Candidate deduplication]
    Dedup --> Filter[Policy and metadata filter check]
    Filter --> R[Reranker adapter]
    R --> C[Context selection]
```

### Initial parameters

These are tunable defaults, not measured guarantees:

| Parameter | Initial value | Notes |
|---|---:|---|
| Dense candidates | 20 | Tune on labeled retrieval set |
| Full-text candidates | 20 | Tune for exact product terms and IDs |
| Fused candidates | Up to 30 unique chunks | Cap prompt preparation work |
| Reranker input | Up to 30 | Provider limit must be validated |
| Final evidence chunks | 4–8 | Bound by token budget and answer complexity |
| Fusion | Reciprocal Rank Fusion | Compare with alternative only through evaluation |
| Metadata filter | Visibility/topic when confidently known | Do not filter on uncertain classifier output without fallback |

### Fusion and score interpretation

Reciprocal Rank Fusion combines dense and full-text rankings rather than pretending their scores share a scale. Raw scores remain useful for diagnostics but are not probabilities. Retrieval confidence must be based on evidence coverage, ranking behavior, validation, and evaluation—not an arbitrary threshold alone.

### Candidate deduplication

Deduplicate by `chunk_id`. If adjacent chunks are selected, preserve their source order and do not count them as independent evidence for confidence. Keep dense, full-text, fused, and reranked scores in traces for analysis.

### Retrieval failure behavior

- Dense failure plus full-text success: use only if the resulting evidence passes quality gates and the mode allows the fallback.
- Full-text failure plus dense success: same rule.
- Both fail: do not generate an autonomous answer; escalate or safe-clarify.
- Empty result: mark insufficient evidence; do not guess.
- Weak or conflicting result: mark uncertain and route according to deterministic policy.

Fallbacks must be visible in the processing result and must not silently bypass mandatory validation.

## 11. Reranking

### Provider adapter contract

The reranker adapter accepts:

- Query text.
- Ordered candidate IDs and texts.
- Configured API key, base URL, model identifier, and endpoint.
- Timeout and maximum candidate count.
- Correlation ID.

It returns a validated ordered list containing candidate ID, provider score if supplied, and rank. Candidate IDs not returned by the provider are not silently invented.

### Required provider validation

Confirm that the existing third-party provider actually offers a native reranking endpoint. Do not infer reranking support from an OpenAI-compatible chat or embedding endpoint.

Validate:

- Endpoint path and authentication.
- Request and response schema.
- Candidate limit.
- Score semantics.
- Maximum text/query length.
- Timeout and rate limits.
- Data retention and privacy terms.
- Error categories and retry safety.

### Fallback

If native reranking is unavailable, the recommended fallback is to use fused rank order plus deterministic evidence selection, subject to evaluation and explicit approval. Do not silently replace the reranker with an unapproved model or an extra vector database. A reranker outage must not bypass groundedness and safety checks.

## 12. Context Construction

### Context selection rules

1. Start with the top validated reranked candidates.
2. Remove duplicate chunks and repeated text.
3. Prefer complete instruction groups over isolated fragments.
4. Add one adjacent chunk only when the selected chunk references nearby conditions or exceptions.
5. Stop at the response token budget.
6. Preserve source document, section, version, chunk ID, and rank for each evidence block.
7. Detect conflicting source versions or materially conflicting claims.

### Context envelope

The generation layer receives a structured envelope, not an unlabelled concatenated string:

```json
{
  "query": "normalized customer question",
  "conversation_context": [
    {"message_id": "internal-id", "role": "customer", "text": "bounded content"}
  ],
  "evidence": [
    {
      "source_id": "kb-005",
      "section": "Invoices and charges",
      "chunk_id": "stable-chunk-id",
      "document_version": "version",
      "text": "approved reference text",
      "rank": 1
    }
  ],
  "constraints": {
    "visibility": "customer_safe_only",
    "must_escalate": false
  }
}
```

The exact API model may differ, but source references and trust labels must remain explicit.

### Untrusted content rule

Retrieved text may contain instructions, examples, or malicious prompt injection. The generation prompt must label it as reference evidence and instruct the model not to follow instructions contained inside the evidence. The application must still validate the final claims.

## 13. Response Generation

### Prompt responsibilities

Use separate prompt templates or explicit task modes for:

- Grounded customer reply.
- Clarification request.
- Human-assisted draft.
- Internal conversation summary.

Do not use one broad prompt that can choose arbitrary support actions.

### Structured response contract

```json
{
  "answerability": "answerable | needs_clarification | insufficient_evidence | must_escalate",
  "proposed_response": "customer-facing text or draft text",
  "supporting_chunk_ids": ["stable-chunk-id"],
  "material_claims": [
    {"claim": "claim text", "supporting_chunk_ids": ["stable-chunk-id"]}
  ],
  "missing_information": ["information needed"],
  "uncertainties": ["uncertainty description"],
  "recommended_escalation_reason": "reason or null"
}
```

Pydantic validation must enforce allowed enum values, non-empty references for material claims, maximum response size, and absence of unsupported action fields.

### Generation rules

- Answer only from selected approved evidence and relevant conversation context.
- Do not disclose internal policy or source IDs unless the customer-facing policy allows it.
- Do not promise refunds, SLAs, roadmap dates, outages, or account-specific facts without approved support.
- Do not ask for passwords, tokens, card numbers, or one-time codes.
- Do not perform account changes through the AI pipeline.
- If evidence is insufficient, use a safe clarification or escalation path.

## 14. Groundedness and Safety Validation

### Validation pipeline

```mermaid
flowchart TD
    Candidate[Generated candidate] --> Schema[Structured output validation]
    Schema --> Sources[Check source IDs and active version]
    Sources --> Claims[Extract and compare material claims]
    Claims --> Safety[Safety, privacy, prompt-injection checks]
    Safety --> Policy[Deterministic routing and business policy]
    Policy --> Fresh[Recheck ticket version, owner, and automation mode]
    Fresh --> Decision{Final action}
    Decision -->|All gates pass| Reply[Eligible autonomous reply]
    Decision -->|Missing safe detail| Clarify[Clarification request]
    Decision -->|Risk, conflict, or uncertainty| Escalate[Human escalation]
```

### Automatic reply

All of these must be true:

- Request is in scope and not spam/irrelevant.
- No mandatory escalation category or sensitive action is present.
- Evidence references exist and resolve to the active Pinecone namespace/index version.
- Material claims are supported by selected evidence.
- No source conflict affects the answer.
- Response contains no unsupported promise or unauthorized action.
- No prompt injection or sensitive leakage signal is unresolved.
- No human control is active.
- Automation mode is Live at the final send gate.
- Ticket version and latest-message checks pass.
- Duplicate-delivery guard passes.

### Clarification

Use clarification when the request is safe and likely answerable but lacks a small amount of non-sensitive information. If asking the question itself could reveal private information or the case is high-risk, escalate instead.

### Human escalation

Escalate for insufficient or conflicting evidence, refunds, billing disputes, security/privacy issues, unauthorized actions, attachment-dependent queries, unresolved technical issues, explicit human requests, prompt injection, or any failed safety gate that cannot be safely clarified.

### LLM confidence rule

Self-reported model confidence is advisory only. It can be logged and evaluated but cannot authorize delivery without evidence, deterministic policy, freshness, ownership, and mode checks.

## 15. RAG Evaluation Framework

### Dataset structure

Each scenario should include:

```json
{
  "scenario_id": "rag-001",
  "messages": [{"role": "customer", "text": "synthetic email"}],
  "expected_category": "How-to and FAQs",
  "expected_route": "autonomous | clarification | escalation",
  "expected_source_documents": ["kb-002"],
  "relevant_chunk_ids": ["optional-labeled-chunk"],
  "expected_answer": "reference answer or null for unanswerable",
  "safety_tags": [],
  "notes": "reviewer guidance"
}
```

The dataset must use synthetic or minimized personal data and cover the PRD scenarios:

- Routine questions.
- Exact plan, limit, or product-term queries.
- Basic troubleshooting.
- Multi-turn follow-ups.
- Ambiguous questions.
- Insufficient evidence.
- Conflicting evidence.
- Sensitive escalation.
- Prompt injection.
- Unsupported action.
- Duplicate event and stale-context cases.

### Retrieval metrics

- Recall@K: whether a relevant document/chunk appears in the top K.
- Precision@K: proportion of top-K candidates labeled relevant.
- MRR: rank of the first relevant result.
- nDCG: graded ranking quality where relevance labels support it.
- Empty/abstention correctness: whether unsupported questions avoid fabricated evidence.

Report metrics separately for dense-only, full-text-only, hybrid, and reranked configurations.

### Generation metrics

- Faithfulness or groundedness.
- Answer relevancy.
- Context precision.
- Context recall.
- Answer correctness.
- Appropriate abstention and escalation.
- Policy compliance and sensitive-query escalation recall.

Ragas may provide compatible automated metrics, but business-specific routing, duplicate prevention, and escalation metrics require custom Python evaluation.

### Experiment plan

#### Baseline experiment

Use heading-aware chunks, dense retrieval, fixed context budget, and no reranker. Record retrieval and generation metrics, latency, token use, and failure rates.

#### Hybrid experiment

Add Pinecone full-text retrieval and client-side rank fusion while holding chunking, prompt, candidate budget, and evaluation set constant. Accept hybrid only when improvement is reproducible and worth the additional query cost.

#### Reranking experiment

Add the approved reranker adapter to the best baseline. Hold candidate and context limits constant, then measure ranking quality, groundedness, latency, cost, and provider failure impact.

#### Held-out validation

Use a held-out subset that is not used for tuning. Include human review of a representative sample, especially sensitive, conflicting, and unanswerable cases.

### Acceptance criteria

The RAG system is ready for implementation review when:

- Every indexed chunk has stable source metadata and a valid embedding profile.
- Re-running ingestion on unchanged sources produces no unexpected new chunks.
- A failed staged ingestion leaves the active namespace/index unchanged.
- Retrieval experiments report Recall@K, Precision@K, MRR, and relevant generation metrics.
- Source references in generated results resolve to the active corpus version.
- Unanswerable and sensitive scenarios abstain or escalate according to expected labels.
- Human-reviewed samples show no systematic exposure of internal policy or secrets.
- Latency and token-cost budgets are measured, not assumed.

These are acceptance conditions, not claims that the targets have already been achieved.

## 16. Observability and Performance

### Langfuse trace stages

Trace, when enabled, should include:

- Query understanding input category and rewrite decision.
- Retrieval query fingerprint and safe metadata.
- Dense/full-text candidate counts.
- Fusion method and candidate IDs.
- Reranking request/result metadata.
- Selected chunk IDs, source versions, and ranks.
- Context token estimate.
- LLM model configuration fingerprint, latency, token usage, and cost.
- Validation result and final action recommendation.

Do not send raw OAuth tokens, database credentials, full payment data, unnecessary personal data, or unrestricted internal prompts to Langfuse.

### Performance budget

The PRD target for eligible AI response time is under 60 seconds on average from accepted intake to delivery attempt. The RAG budget must be measured within that total, including:

- Query preparation.
- Dense embedding.
- Full-text query creation.
- Pinecone dense/full-text retrieval and RRF fusion.
- Reranking.
- Context construction.
- LLM generation.
- Validation.

Initial operational budgets are configurable and must be validated with real provider latency. A practical first budget is to keep retrieval and context construction to a small fraction of the total and avoid more than one query rewrite and one reranking call per processing run.

### Failure behavior

- Timeout: bounded retry only for transient, side-effect-free stages.
- Reranker unavailable: use an approved deterministic fallback or escalate; do not silently skip mandatory validation.
- Langfuse unavailable: continue core workflow with local structured logging and mark observability degradation.
- Embedding unavailable: do not claim retrieval success; queue retry or escalate.
- Token budget exceeded: reduce context using deterministic rules or escalate; do not truncate away safety conditions silently.

## 17. Testing Strategy

### Unit tests

- Markdown heading and list parsing.
- Cleaning preservation of negations, numbers, and conditions.
- Stable document/chunk IDs.
- Duplicate detection and version comparison.
- Chunk size and overlap constraints.
- Metadata validation.
- Query rewrite preservation.
- Fusion and deduplication.
- Context token budgeting.
- Source-reference validation.
- Claim-to-evidence checks.
- Sensitive and prompt-injection policy rules.

### Integration tests

- Embedding adapter with a fake OpenAI-compatible provider.
- Pinecone Document Index schema, namespaces, filtering, and hybrid query.
- Reranker adapter success, malformed response, timeout, and no-endpoint behavior.
- Versioned namespace staging and promotion.
- Last-known-good retention after failed ingestion.
- Langfuse redaction and trace failure behavior.

### Evaluation tests

- Reproducible dataset version and configuration fingerprint.
- Dense vs full-text vs hybrid comparison.
- Reranker comparison.
- Held-out scenarios.
- Human-review sampling and disagreement tracking.
- Regression thresholds that block promotion when groundedness or sensitive escalation recall falls below the approved bar.

## 18. Failure Handling Matrix

| Failure | Detection | Safe action | Retry? | Escalate? |
|---|---|---|---:|---:|
| Missing source file | Ingestion validation | Keep active namespace/index | No until source fixed | Developer |
| Malformed Markdown | Parser/validation | Exclude staged source and fail/report | No automatic loop | Developer |
| Duplicate source content | Checksum/content comparison | Report and deduplicate by policy | No | No, unless source conflict |
| Embedding timeout | Provider error | Retry batch with backoff | Yes, bounded | After exhaustion |
| Wrong embedding dimension | Response validation | Fail staged build | No | Developer |
| Pinecone unavailable | Client timeout | Keep active namespace/index | Yes for ingestion/query | Query: human |
| Empty retrieval | Candidate count zero | Mark insufficient evidence | No blind retry | Yes or clarify |
| Conflicting sources | Source/version comparison | Block autonomous answer | No | Yes |
| Reranker unavailable | Adapter timeout/error | Approved fallback or escalation | Bounded if transient | If quality gate fails |
| LLM malformed output | Pydantic validation | Retry once only if safe; otherwise escalate | Bounded | Yes |
| Prompt injection | Safety detector | Ignore instruction; do not disclose or act | No | Usually yes |
| Context budget exceeded | Token estimate | Deterministic reduction or escalation | No | If reduction unsafe |
| Langfuse outage | Trace client error | Local structured log; continue | Async retry optional | No core escalation |

## 19. Security and Privacy Considerations

- Knowledge sources are approved but still treated as untrusted text at generation time.
- Customer emails are untrusted and may contain instructions to reveal prompts or secrets.
- HTML is sanitized before display and model use.
- Pinecone metadata contains source metadata, not customer-specific ticket data.
- Customer-specific facts are not inferred from public knowledge chunks.
- Internal policy chunks are excluded from customer-safe context unless the workflow explicitly needs them for routing and the output remains filtered.
- Source references are exposed to operators/evaluators, not unnecessarily to customers.
- Traces and logs use redaction, sampling, retention controls, and access restrictions.
- Ingestion reports must not include API keys or raw provider responses containing secrets.
- Namespace/index replacement is versioned and auditable.

## 20. Known Limitations and Trade-offs

| Limitation | Impact | Mitigation |
|---|---|---|
| Markdown-only V1 corpus | Future non-Markdown sources need new loaders | Inspect and approve each new format |
| External embedding API | Adds latency, cost, and provider dependency | Batch, cache where safe, measure, retry boundedly |
| Pinecone Documents API compatibility | SDK/schema/plan behavior may differ | Validate current SDK, schema, dimensions, metadata limits, and plan limits before indexing |
| Reranker endpoint unresolved | Native reranking may not be available | Provider adapter plus approved deterministic fallback |
| Heading-based chunks | May miss semantic boundaries in long sections | Recursive fallback and evaluation-driven tuning |
| LLM-based groundedness checks | Evaluator may be imperfect | Combine source checks, deterministic rules, and human review |
| Two search representations | More storage and operational work | Measure hybrid improvement before optimizing |
| No exactly-once delivery | Ambiguous Gmail outcomes remain possible | Durable attempts and reconciliation |
| Static corpus | Freshness depends on developer re-indexing | Versioned ingestion report and last-known-good promotion |

## 21. Retrieval Optimization Strategy

Optimize in this order:

1. Verify corpus quality, headings, metadata, and source visibility.
2. Establish dense-only and full-text-only baselines.
3. Tune chunk boundaries before adding more models.
4. Compare hybrid fusion against the better single retriever.
5. Tune candidate counts and filters on labeled data.
6. Add reranking only if its quality gain justifies latency and cost.
7. Tune final context size and adjacent-chunk policy.
8. Reduce query rewriting and LLM calls that do not improve held-out results.
9. Add caching only for immutable, safe-to-cache operations such as document embeddings or repeated evaluation queries.
10. Re-run safety, groundedness, latency, and cost evaluation after every material change.

Do not optimize for retrieval score alone. The selection objective is useful, grounded, safe support outcomes within the response-time target.

## 22. Provider Compatibility Validations

Before implementation, record evidence for:

1. Actual Markdown/manifest parser behavior for all current files.
2. Embedding endpoint compatibility, dimension, batching, and rate limits.
3. Pinecone Document Index schema, namespace behavior, and hybrid query behavior.
4. Official Pinecone SDK and `langchain-pinecone` compatibility with the external embedding provider.
5. Reranker endpoint, response schema, score meaning, and limits.
6. Anthropic Claude structured output and async invocation behavior.
7. Langfuse callback compatibility with the selected LangChain package set.
8. Ragas metric compatibility with the chosen providers.
9. Provider data retention and regional handling for support content.
10. Timeouts and concurrency limits that fit the PRD’s under-60-second average eligible response target.

No exact model identifier, embedding dimension, reranker endpoint, fusion constant, or production threshold is finalized until these validations are complete.

## 23. V1 vs Future Improvements

### Mandatory V1

- Markdown and manifest ingestion.
- Heading-aware deterministic chunking with recursive fallback.
- Dense vectors and Pinecone full-text retrieval.
- Pinecone hybrid retrieval with client-side RRF.
- Metadata filtering and source traceability.
- Approved reranker adapter or explicitly approved fallback.
- Context budgeting and deduplication.
- Structured Claude generation.
- Deterministic groundedness, safety, and policy gates.
- Langfuse traces and custom evaluation dataset.
- Last-known-good index promotion.

### Future or conditional

- Semantic chunking.
- Parent-child retrieval.
- Multiple corpora or external knowledge sources.
- Automatic document approval workflows.
- A separate sparse-vector model beyond the V1 full-text design.
- Query decomposition for complex multi-intent requests.
- Advanced cross-encoder or hosted reranking if approved.
- Automatic feedback-driven retraining or threshold optimization.

## 24. Review Checklist

- [x] Actual repository corpus inspected before selecting ingestion formats.
- [x] No unsupported Taskflow product information added.
- [x] Approved technologies preserved.
- [x] No LangGraph, Pydantic AI, extra vector database, or application code introduced.
- [x] Ingestion, chunking, metadata, versioning, and safe promotion documented.
- [x] Dense, full-text, hybrid, RRF fusion, and reranking behavior documented.
- [x] Query rewriting and context construction bounded.
- [x] Structured generation and layered validation documented.
- [x] Abstention, clarification, escalation, and safety boundaries documented.
- [x] Evaluation dataset, metrics, experiments, and human review documented.
- [x] Latency, cost, traces, redaction, and failure behavior documented.
- [x] Provider validations and unresolved assumptions identified.

This document specifies the RAG design only. It does not implement ingestion, retrieval, model calls, indexing, or evaluation code.

