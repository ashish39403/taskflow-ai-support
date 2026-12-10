/**
 * Taskflow FastAPI contracts (architecture docs, `/api/v1`, versioned).
 *
 * Field names mirror `docs/ARCHITECTURE.md`. Items marked "contract
 * assumption" are not pinned in the source docs and must be confirmed with
 * the backend owner before live integration (see README).
 */

/* ------------------------------------------------------------------ */
/* Enumerations                                                        */
/* ------------------------------------------------------------------ */

/** PRD FR-017. */
export const TICKET_CATEGORIES = [
  "General Inquiry",
  "Product Information",
  "How-to and FAQs",
  "Technical Support",
  "Billing and Subscription",
  "Feature Request",
  "Complaint",
  "Security and Privacy",
  "Spam or Irrelevant",
] as const;
export type TicketCategory = (typeof TICKET_CATEGORIES)[number];

/** PRD FR-018. */
export const TICKET_PRIORITIES = ["Low", "Medium", "High", "Urgent"] as const;
export type TicketPriority = (typeof TICKET_PRIORITIES)[number];

/** PRD §13 ticket lifecycle states. */
export const TICKET_STATES = [
  "New",
  "AI Processing",
  "Awaiting Customer",
  "Escalated",
  "Human Handling",
  "Resolved",
] as const;
export type TicketState = (typeof TICKET_STATES)[number];

/** PRD FR-015 / §13. */
export const RESOLUTION_TYPES = ["AI", "Human"] as const;
export type ResolutionType = (typeof RESOLUTION_TYPES)[number];

/** Ticket processing status tracked independently from lifecycle. */
export const PROCESSING_STATUSES = [
  "idle",
  "processing",
  "succeeded",
  "failed",
  "retryable_failed",
] as const;
export type ProcessingStatus = (typeof PROCESSING_STATUSES)[number];

/** Which side currently owns the ticket. Contract assumption. */
export const OWNERSHIP_STATUSES = ["AI", "Human"] as const;
export type OwnershipStatus = (typeof OWNERSHIP_STATUSES)[number];

/** FR-030 automation modes. */
export const AUTOMATION_MODES = ["Live", "Dry Run", "Pause"] as const;
export type AutomationMode = (typeof AUTOMATION_MODES)[number];

export type MessageDirection = "inbound" | "outbound";

/** FR-040 outbound delivery result. Contract assumption on enum values. */
export const DELIVERY_STATUSES = [
  "pending",
  "sent",
  "failed",
  "dry_run",
  "suppressed",
  "ambiguous",
] as const;
export type DeliveryStatus = (typeof DELIVERY_STATUSES)[number];

export type DraftCreatorType = "AI" | "Human";
export type DraftStatus = "draft" | "sent" | "discarded";

export type EscalationStatus =
  "pending" | "acknowledged" | "in_progress" | "resolved";

/** Mandatory escalation reasons (PRD §11) plus policy gates (§10). */
export const ESCALATION_REASON_CODES = [
  "human_requested",
  "sensitive_security_privacy",
  "refund_or_billing_dispute",
  "unauthorized_action",
  "account_specific_unverified",
  "attachment_dependent",
  "unsupported_product_behavior",
  "insufficient_evidence",
  "conflicting_evidence",
  "stale_evidence",
  "uncertain_classification",
  "complex_technical",
  "repeated_unresolved",
  "prompt_injection",
  "policy_gate_failed",
  "human_takeover",
  "processing_failure",
  "widespread_disruption",
] as const;
export type EscalationReasonCode =
  (typeof ESCALATION_REASON_CODES)[number] | (string & {});

/* ------------------------------------------------------------------ */
/* Tickets and inbox                                                   */
/* ------------------------------------------------------------------ */

export interface CustomerSummary {
  id: string;
  email_address: string;
  display_name: string | null;
}

export interface TicketSummary {
  id: string;
  subject: string;
  customer_email: string;
  customer_display_name: string | null;
  category: TicketCategory;
  priority: TicketPriority;
  state: TicketState;
  processing_status: ProcessingStatus;
  processing_failure_code: string | null;
  ownership_status: OwnershipStatus;
  owner_admin_id: string | null;
  resolution_type: ResolutionType | null;
  conversation_preview: string | null;
  created_at: string;
  updated_at: string;
  last_activity_at: string;
}

export type TicketSort =
  | "updated_at_desc"
  | "updated_at_asc"
  | "created_desc"
  | "created_asc"
  | "priority_desc";

export interface TicketFilters {
  q: string;
  state: TicketState | "";
  category: TicketCategory | "";
  priority: TicketPriority | "";
  resolution_type: ResolutionType | "";
  processing_status: ProcessingStatus | "";
  sort: TicketSort;
  page: number;
  page_size: number;
}

export interface PaginatedTickets {
  items: TicketSummary[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

/* ------------------------------------------------------------------ */
/* Conversation                                                        */
/* ------------------------------------------------------------------ */

export interface OutboundDelivery {
  sender_address: string;
  mode: AutomationMode;
  status: DeliveryStatus;
  provider_message_id: string | null;
  failure_code: string | null;
  attempted_at: string | null;
  delivered_at: string | null;
  sent_by_type: DraftCreatorType | "System";
}

export interface ConversationMessage {
  id: string;
  ticket_id: string;
  gmail_message_id: string;
  gmail_thread_id: string;
  direction: MessageDirection;
  sender_address: string;
  recipient_addresses: string[];
  subject: string;
  body_text: string;
  has_attachments: boolean;
  provider_received_at: string | null;
  created_at: string;
  /** Present for direction === 'outbound'. */
  delivery: OutboundDelivery | null;
}

/** Knowledge reference per `knowledge_references` + RAG context envelope. */
export interface EvidenceReference {
  source_document_id: string;
  document_title: string | null;
  section: string | null;
  chunk_id: string;
  document_version: string | null;
  retrieval_method: string | null;
  retrieval_score: number | null;
  rerank_score: number | null;
  rank: number | null;
  /** Operator-safe snippet; full source text is not exposed. */
  snippet: string | null;
}

export interface Escalation {
  id: string;
  ticket_id: string;
  reason_code: EscalationReasonCode;
  reason_detail: string;
  priority: TicketPriority;
  status: EscalationStatus;
  assigned_admin_id: string | null;
  created_at: string;
  acknowledged_at: string | null;
  resolved_at: string | null;
}

export interface AuditEvent {
  id: string;
  event_type: string;
  actor_type: "AI" | "Human" | "System" | "Operator";
  actor_id: string | null;
  created_at: string;
  /** Redacted, size-bounded metadata. */
  metadata: Record<string, unknown>;
}

export interface ProcessingHistoryEntry {
  id: string;
  stage: string;
  run_status: string;
  failure_code: string | null;
  failure_summary: string | null;
  started_at: string;
  completed_at: string | null;
}

export interface TicketDetail extends TicketSummary {
  customer: CustomerSummary;
  gmail_thread_id: string;
  version: number;
  ownership_status: OwnershipStatus;
  owner_admin_id: string | null;
  /** AI-generated conversation summary. */
  summary: string | null;
  escalation_reason: string | null;
  escalation: Escalation | null;
  evidence: EvidenceReference[];
  messages: ConversationMessage[];
  processing_history: ProcessingHistoryEntry[];
  audit_events: AuditEvent[];
  resolution_type: ResolutionType | null;
  resolved_at: string | null;
  /** Whether a retry is currently safe for a retryable failure. */
  retryable: boolean;
}

/* ------------------------------------------------------------------ */
/* Drafts and replies                                                  */
/* ------------------------------------------------------------------ */

export interface ResponseDraft {
  id: string;
  ticket_id: string;
  processing_run_id: string | null;
  created_by_type: DraftCreatorType;
  created_by_admin_id: string | null;
  body_text: string;
  source_reference_ids: string[];
  evidence: EvidenceReference[];
  draft_status: DraftStatus;
  version: number;
  created_at: string;
  updated_at: string;
  /** Model warnings or policy notes returned with an AI draft. */
  warnings: string[];
}

export interface DraftGenerationRequest {
  /** Operator intent, e.g. "acknowledge and provide next steps". */
  intent?: string;
  /** Optional operator guidance for tone/content. */
  guidance?: string;
}

export interface RegenerateDraftRequest {
  guidance?: string;
}

export interface SendReplyRequest {
  final_body: string;
  draft_id?: string;
  /** Client-generated idempotency key; required for safe retry. */
  idempotency_key: string;
  /** Ticket version the operator saw; server returns 409 on conflict. */
  expected_version?: number;
}

export interface SendReplyResult {
  status: "sent" | "pending" | "failed" | "suppressed";
  message_id: string | null;
  delivery_attempt_id: string | null;
  detail: string | null;
}

/* ------------------------------------------------------------------ */
/* Escalations                                                         */
/* ------------------------------------------------------------------ */

export interface EscalationQueueItem {
  id: string;
  ticket_id: string;
  subject: string;
  customer_email: string;
  category: TicketCategory;
  priority: TicketPriority;
  reason_code: EscalationReasonCode;
  reason_detail: string;
  status: EscalationStatus;
  assigned_admin_id: string | null;
  ticket_state: TicketState;
  ownership_status: OwnershipStatus;
  created_at: string;
  /** Convenience age in seconds at response time. */
  age_seconds: number;
}

export interface PaginatedEscalations {
  items: EscalationQueueItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  /** Count of pending (unclaimed, unresolved) escalations. */
  pending_count: number;
}

export interface EscalationFilters {
  status: EscalationStatus | "";
  priority: TicketPriority | "";
  page: number;
  page_size: number;
}

/* ------------------------------------------------------------------ */
/* Dashboard                                                           */
/* ------------------------------------------------------------------ */

export type MeasurementStatus = "measured" | "target" | "unavailable";

export interface DashboardMetrics {
  window: { from: string; to: string };
  total_tickets: number;
  ai_resolved_tickets: number;
  human_resolved_tickets: number;
  pending_escalations: number;
  autonomous_resolution_rate: number | null;
  /** Numerator/denominator backing `autonomous_resolution_rate`. */
  autonomous_resolution_rate_numerator: number;
  autonomous_resolution_rate_denominator: number;
  processing_failures: number;
  /** Counts for recent outbound delivery results in the window. */
  recent_delivery_outcomes: Record<DeliveryStatus, number>;
  current_mode: AutomationMode;
  measurement_status: MeasurementStatus;
  generated_at: string;
}

export interface ActivityTrendPoint {
  date: string;
  total: number;
  ai_resolved: number;
  human_resolved: number;
  escalated: number;
}

export interface CategoryBreakdownPoint {
  category: string;
  count: number;
}

export interface DashboardActivity {
  trend: ActivityTrendPoint[];
  by_category: CategoryBreakdownPoint[];
  recent_activity: AuditEvent[];
}

/* ------------------------------------------------------------------ */
/* Automation settings                                                 */
/* ------------------------------------------------------------------ */

export interface AutomationSettings {
  id: string | null;
  mode: AutomationMode;
  changed_by_admin_id: string | null;
  change_reason: string | null;
  version: number;
  created_at: string | null;
  updated_at: string | null;
}

export interface UpdateAutomationRequest {
  mode: AutomationMode;
  reason?: string;
}

export interface ApiErrorBody {
  error: {
    code: string;
    message: string;
    request_id?: string;
    details?: Record<string, unknown>;
  };
}

/** Conflict detail returned with HTTP 409. */
export interface ConflictDetail {
  current_version?: number;
  reason?: string;
}
