import type {
  AuditEvent,
  ConversationMessage,
  Escalation,
  EvidenceReference,
  TicketDetail,
  TicketSummary,
} from "./contracts";

/**
 * Minimal, clearly-labeled sample data for frontend review while FastAPI
 * contracts are being implemented. Nothing here is real customer data and
 * no backend integration is implied.
 */

const now = Date.now();
const iso = (minutesAgo: number): string =>
  new Date(now - minutesAgo * 60_000).toISOString();
const dayAgo = (days: number): string =>
  new Date(now - days * 86_400_000).toISOString();

export const SAMPLE_OPERATOR_ID = "sample-operator";

export const sampleEvidencePasswordReset: EvidenceReference[] = [
  {
    source_document_id: "KB-004",
    document_title: "Account access and password recovery",
    section: "Password reset",
    chunk_id: "kb-004-password-reset-001",
    document_version: "1.0",
    retrieval_method: "hybrid",
    retrieval_score: null,
    rerank_score: null,
    rank: 1,
    snippet: null,
  },
];

export const sampleEvidencePlans: EvidenceReference[] = [
  {
    source_document_id: "KB-001",
    document_title: "Plans and pricing",
    section: "Team plan",
    chunk_id: "kb-001-team-plan-001",
    document_version: "1.0",
    retrieval_method: "hybrid",
    retrieval_score: null,
    rerank_score: null,
    rank: 1,
    snippet: null,
  },
];

export const sampleTickets: TicketSummary[] = [
  {
    id: "t_001",
    subject: "Unable to reset my password",
    customer_email: "alex.customer@example.com",
    customer_display_name: "Alex Customer",
    category: "How-to and FAQs",
    priority: "Medium",
    state: "Escalated",
    processing_status: "succeeded",
    processing_failure_code: null,
    ownership_status: "AI",
    owner_admin_id: null,
    resolution_type: null,
    conversation_preview:
      "I requested a reset link, but it never arrives in my inbox.",
    created_at: iso(95),
    updated_at: iso(12),
    last_activity_at: iso(12),
  },
  {
    id: "t_002",
    subject: "What's included in the Team plan?",
    customer_email: "sam.buyer@example.com",
    customer_display_name: "Sam Buyer",
    category: "Product Information",
    priority: "Low",
    state: "Awaiting Customer",
    processing_status: "succeeded",
    processing_failure_code: null,
    ownership_status: "AI",
    owner_admin_id: null,
    resolution_type: null,
    conversation_preview: "We are comparing plans for a small team.",
    created_at: iso(240),
    updated_at: iso(45),
    last_activity_at: iso(45),
  },
  {
    id: "t_003",
    subject: "Requesting a refund for my last invoice",
    customer_email: "morgan.lee@example.com",
    customer_display_name: "Morgan Lee",
    category: "Billing and Subscription",
    priority: "High",
    state: "Escalated",
    processing_status: "succeeded",
    processing_failure_code: null,
    ownership_status: "AI",
    owner_admin_id: null,
    resolution_type: null,
    conversation_preview: "I was charged but need to cancel. Please refund.",
    created_at: iso(300),
    updated_at: iso(30),
    last_activity_at: iso(30),
  },
];

export const sampleMessages: Record<string, ConversationMessage[]> = {
  t_001: [
    {
      id: "m_001",
      ticket_id: "t_001",
      gmail_message_id: "sample-gmail-001",
      gmail_thread_id: "sample-thread-001",
      direction: "inbound",
      sender_address: "alex.customer@example.com",
      recipient_addresses: ["support@example.com"],
      subject: "Unable to reset my password",
      body_text:
        "I requested a reset link, but it never arrives in my inbox. I am the workspace admin and cannot get back into my account.",
      has_attachments: false,
      provider_received_at: iso(95),
      created_at: iso(95),
      delivery: null,
    },
    {
      id: "m_002",
      ticket_id: "t_001",
      gmail_message_id: "sample-gmail-002",
      gmail_thread_id: "sample-thread-001",
      direction: "inbound",
      sender_address: "alex.customer@example.com",
      recipient_addresses: ["support@example.com"],
      subject: "Re: Unable to reset my password",
      body_text: "I checked my spam folder too. Still nothing.",
      has_attachments: false,
      provider_received_at: iso(12),
      created_at: iso(12),
      delivery: null,
    },
  ],
  t_002: [
    {
      id: "m_003",
      ticket_id: "t_002",
      gmail_message_id: "sample-gmail-003",
      gmail_thread_id: "sample-thread-002",
      direction: "inbound",
      sender_address: "sam.buyer@example.com",
      recipient_addresses: ["support@example.com"],
      subject: "What's included in the Team plan?",
      body_text:
        "We are comparing plans for a small team. What's included in the Team plan?",
      has_attachments: false,
      provider_received_at: iso(240),
      created_at: iso(240),
      delivery: null,
    },
    {
      id: "m_004",
      ticket_id: "t_002",
      gmail_message_id: "sample-gmail-004",
      gmail_thread_id: "sample-thread-002",
      direction: "outbound",
      sender_address: "support@example.com",
      recipient_addresses: ["sam.buyer@example.com"],
      subject: "Re: What's included in the Team plan?",
      body_text:
        "Thanks for reaching out! The Team plan includes shared workspaces, team permissions, and priority support. Would you like a comparison with another plan?",
      has_attachments: false,
      provider_received_at: iso(45),
      created_at: iso(45),
      delivery: {
        sender_address: "support@example.com",
        mode: "Dry Run",
        status: "dry_run",
        provider_message_id: null,
        failure_code: null,
        attempted_at: iso(45),
        delivered_at: null,
        sent_by_type: "AI",
      },
    },
  ],
  t_003: [
    {
      id: "m_005",
      ticket_id: "t_003",
      gmail_message_id: "sample-gmail-005",
      gmail_thread_id: "sample-thread-003",
      direction: "inbound",
      sender_address: "morgan.lee@example.com",
      recipient_addresses: ["support@example.com"],
      subject: "Requesting a refund for my last invoice",
      body_text:
        "I was charged but need to cancel. Please refund. I was not aware a renewal would happen.",
      has_attachments: false,
      provider_received_at: iso(300),
      created_at: iso(300),
      delivery: null,
    },
  ],
};

export const sampleEscalations: Record<string, Escalation> = {
  t_001: {
    id: "esc_001",
    ticket_id: "t_001",
    reason_code: "insufficient_evidence",
    reason_detail:
      "Password reset instructions exist, but this sample escalation was created to demonstrate the queue.",
    priority: "Medium",
    status: "pending",
    assigned_admin_id: null,
    created_at: iso(12),
    acknowledged_at: null,
    resolved_at: null,
  },
  t_003: {
    id: "esc_003",
    ticket_id: "t_003",
    reason_code: "refund_or_billing_dispute",
    reason_detail:
      "Refund requests, billing disputes, duplicate or unexpected charges, and invoice corrections require human review.",
    priority: "High",
    status: "pending",
    assigned_admin_id: null,
    created_at: iso(30),
    acknowledged_at: null,
    resolved_at: null,
  },
};

export const sampleAuditEvents: AuditEvent[] = [
  {
    id: "a_001",
    event_type: "ticket_created",
    actor_type: "System",
    actor_id: null,
    created_at: dayAgo(0),
    metadata: { source: "sample" },
  },
];

export const sampleDetailExtras: Pick<
  TicketDetail,
  | "gmail_thread_id"
  | "version"
  | "processing_history"
  | "retryable"
  | "resolved_at"
> = {
  gmail_thread_id: "sample-thread-001",
  version: 3,
  processing_history: [
    {
      id: "run_001",
      stage: "classification",
      run_status: "succeeded",
      failure_code: null,
      failure_summary: null,
      started_at: iso(95),
      completed_at: iso(94),
    },
    {
      id: "run_001",
      stage: "policy_check",
      run_status: "succeeded",
      failure_code: null,
      failure_summary: null,
      started_at: iso(94),
      completed_at: iso(94),
    },
  ],
  retryable: false,
  resolved_at: null,
};
