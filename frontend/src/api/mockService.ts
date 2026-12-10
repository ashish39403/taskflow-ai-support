import type {
  AutomationMode,
  AutomationSettings,
  ConversationMessage,
  DashboardActivity,
  DashboardMetrics,
  DeliveryStatus,
  DraftGenerationRequest,
  EscalationFilters,
  EscalationQueueItem,
  EvidenceReference,
  PaginatedEscalations,
  PaginatedTickets,
  RegenerateDraftRequest,
  ResponseDraft,
  SendReplyRequest,
  SendReplyResult,
  TicketDetail,
  TicketFilters,
  TicketPriority,
  TicketSummary,
  UpdateAutomationRequest,
} from "./contracts";
import {
  sampleAuditEvents,
  sampleEscalations,
  sampleEvidencePasswordReset,
  sampleEvidencePlans,
  sampleMessages,
  sampleTickets,
  SAMPLE_OPERATOR_ID,
} from "./mockData";
import type { TaskflowApi } from "./service";

/**
 * In-memory sample implementation of `TaskflowApi`. Session-only; no
 * persistence, no backend calls. Replace with `createHttpService()`.
 */

const tickets: TicketSummary[] = sampleTickets.map((t) => ({ ...t }));
const messages: Record<string, ConversationMessage[]> = Object.fromEntries(
  Object.entries(sampleMessages).map(([k, v]) => [k, v.map((m) => ({ ...m }))]),
);
let automation: AutomationSettings = {
  id: "automation",
  mode: "Dry Run",
  changed_by_admin_id: null,
  change_reason: null,
  version: 1,
  created_at: new Date(Date.now() - 86_400_000).toISOString(),
  updated_at: new Date(Date.now() - 86_400_000).toISOString(),
};

const drafts = new Map<string, ResponseDraft>();
let draftCounter = 0;

function nowIso(): string {
  return new Date().toISOString();
}

function evidenceFor(ticketId: string): EvidenceReference[] {
  if (ticketId === "t_001") return sampleEvidencePasswordReset;
  if (ticketId === "t_002") return sampleEvidencePlans;
  return [];
}

function summaryFor(ticketId: string): string | null {
  const ticket = tickets.find((t) => t.id === ticketId);
  if (!ticket) return null;
  switch (ticketId) {
    case "t_001":
      return "Customer cannot receive a password reset email; checked inbox and spam; workspace admin needs account access restored.";
    case "t_002":
      return "Customer is comparing plans; asked what the Team plan includes; a draft answer was generated and is awaiting customer.";
    case "t_003":
      return "Customer requests a refund for a recent invoice and cancellation; refunds require human review.";
    default:
      return null;
  }
}

function escalationReason(ticketId: string): string | null {
  const escalation = sampleEscalations[ticketId];
  return escalation ? escalation.reason_detail : null;
}

function findTicket(ticketId: string): TicketSummary {
  const ticket = tickets.find((t) => t.id === ticketId);
  if (!ticket) {
    throw Object.assign(new Error("Ticket not found"), { status: 404 });
  }
  return ticket;
}

function buildDetail(ticketId: string): TicketDetail {
  const ticket = findTicket(ticketId);
  const customerName = ticket.customer_display_name;
  return {
    ...ticket,
    customer: {
      id: `cust_${ticketId}`,
      email_address: ticket.customer_email,
      display_name: customerName,
    },
    gmail_thread_id: `sample-thread-${ticketId.replace("t_", "")}`,
    version: 3,
    ownership_status: ticket.ownership_status,
    owner_admin_id: ticket.owner_admin_id,
    summary: summaryFor(ticketId),
    escalation_reason: escalationReason(ticketId),
    escalation: sampleEscalations[ticketId]
      ? { ...sampleEscalations[ticketId]! }
      : null,
    evidence: evidenceFor(ticketId),
    messages: (messages[ticketId] ?? []).map((m) => ({ ...m })),
    processing_history: [
      {
        id: `run_${ticketId}`,
        stage: "classification",
        run_status: "succeeded",
        failure_code: null,
        failure_summary: null,
        started_at: ticket.created_at,
        completed_at: ticket.created_at,
      },
      {
        id: `run_${ticketId}`,
        stage: "policy_check",
        run_status: ticket.state === "Escalated" ? "escalated" : "succeeded",
        failure_code: null,
        failure_summary: null,
        started_at: ticket.updated_at,
        completed_at: ticket.updated_at,
      },
    ],
    audit_events: sampleAuditEvents,
    resolution_type: ticket.resolution_type,
    resolved_at: ticket.state === "Resolved" ? ticket.updated_at : null,
    retryable: ticket.processing_status === "retryable_failed",
  };
}

function matchesFilters(
  ticket: TicketSummary,
  filters: TicketFilters,
): boolean {
  if (filters.state && ticket.state !== filters.state) return false;
  if (filters.category && ticket.category !== filters.category) return false;
  if (filters.priority && ticket.priority !== filters.priority) return false;
  if (
    filters.resolution_type &&
    ticket.resolution_type !== filters.resolution_type
  )
    return false;
  if (
    filters.processing_status &&
    ticket.processing_status !== filters.processing_status
  )
    return false;
  if (filters.q.trim()) {
    const q = filters.q.trim().toLowerCase();
    const haystack = [
      ticket.subject,
      ticket.customer_email,
      ticket.customer_display_name ?? "",
      ticket.conversation_preview ?? "",
      ticket.category,
      ticket.id,
    ]
      .join(" ")
      .toLowerCase();
    if (!haystack.includes(q)) return false;
  }
  return true;
}

const PRIORITY_RANK: Record<TicketPriority, number> = {
  Urgent: 4,
  High: 3,
  Medium: 2,
  Low: 1,
};

function sortTickets(
  list: TicketSummary[],
  sort: TicketFilters["sort"],
): TicketSummary[] {
  const copy = [...list];
  switch (sort) {
    case "updated_at_asc":
      return copy.sort((a, b) => a.updated_at.localeCompare(b.updated_at));
    case "created_desc":
      return copy.sort((a, b) => b.created_at.localeCompare(a.created_at));
    case "created_asc":
      return copy.sort((a, b) => a.created_at.localeCompare(b.created_at));
    case "priority_desc":
      return copy.sort(
        (a, b) => PRIORITY_RANK[b.priority] - PRIORITY_RANK[a.priority],
      );
    case "updated_at_desc":
    default:
      return copy.sort((a, b) => b.updated_at.localeCompare(a.updated_at));
  }
}

function touch(ticket: TicketSummary): void {
  ticket.updated_at = nowIso();
  ticket.last_activity_at = ticket.updated_at;
}

function zeroDeliveryCounts(): Record<DeliveryStatus, number> {
  return {
    pending: 0,
    sent: 0,
    failed: 0,
    dry_run: 0,
    suppressed: 0,
    ambiguous: 0,
  };
}

export function createMockService(): TaskflowApi {
  return {
    kind: "mock",

    async getDashboardMetrics() {
      const total = tickets.length;
      const aiResolved = tickets.filter(
        (t) => t.state === "Resolved" && t.resolution_type === "AI",
      ).length;
      const humanResolved = tickets.filter(
        (t) => t.state === "Resolved" && t.resolution_type === "Human",
      ).length;
      const pendingEscalations = tickets.filter(
        (t) => t.state === "Escalated" && t.ownership_status !== "Human",
      ).length;
      const failed = tickets.filter(
        (t) => t.processing_status === "failed",
      ).length;
      const retryable = tickets.filter(
        (t) => t.processing_status === "retryable_failed",
      ).length;
      const denominator = total;
      const numerator = aiResolved;

      const recent_delivery_outcomes = zeroDeliveryCounts();
      for (const list of Object.values(messages)) {
        for (const m of list) {
          if (m.direction === "outbound" && m.delivery) {
            recent_delivery_outcomes[m.delivery.status] += 1;
          }
        }
      }

      const metrics: DashboardMetrics = {
        window: {
          from: new Date(Date.now() - 7 * 86_400_000).toISOString(),
          to: nowIso(),
        },
        total_tickets: total,
        ai_resolved_tickets: aiResolved,
        human_resolved_tickets: humanResolved,
        pending_escalations: pendingEscalations,
        autonomous_resolution_rate:
          denominator === 0 ? null : numerator / denominator,
        autonomous_resolution_rate_numerator: numerator,
        autonomous_resolution_rate_denominator: denominator,
        processing_failures: failed + retryable,
        recent_delivery_outcomes,
        current_mode: automation.mode,
        measurement_status: "measured",
        generated_at: nowIso(),
      };
      return metrics;
    },

    async getDashboardActivity() {
      const trend = [];
      for (let i = 6; i >= 0; i--) {
        const day = new Date(Date.now() - i * 86_400_000);
        const date = day.toISOString().slice(0, 10);
        const isToday = i === 0;
        trend.push({
          date,
          total: isToday ? tickets.length : 0,
          ai_resolved: 0,
          human_resolved: 0,
          escalated: isToday
            ? tickets.filter((t) => t.state === "Escalated").length
            : 0,
        });
      }
      const byCategory = new Map<string, number>();
      for (const t of tickets) {
        byCategory.set(t.category, (byCategory.get(t.category) ?? 0) + 1);
      }
      const activity: DashboardActivity = {
        trend,
        by_category: [...byCategory.entries()].map(([category, count]) => ({
          category,
          count,
        })),
        recent_activity: sampleAuditEvents,
      };
      return activity;
    },

    async listTickets(filters: TicketFilters): Promise<PaginatedTickets> {
      const filtered = sortTickets(
        tickets.filter((t) => matchesFilters(t, filters)),
        filters.sort,
      );
      const pageSize = Math.max(1, Math.min(filters.page_size || 20, 100));
      const page = Math.max(1, filters.page || 1);
      const total = filtered.length;
      const start = (page - 1) * pageSize;
      return {
        items: filtered.slice(start, start + pageSize).map((t) => ({ ...t })),
        total,
        page,
        page_size: pageSize,
        total_pages: Math.max(1, Math.ceil(total / pageSize)),
      };
    },

    async getTicket(ticketId: string) {
      return buildDetail(ticketId);
    },

    async getTicketMessages(ticketId: string) {
      return (messages[ticketId] ?? []).map((m) => ({ ...m }));
    },

    async takeControl(ticketId: string) {
      const ticket = findTicket(ticketId);
      ticket.ownership_status = "Human";
      ticket.owner_admin_id = SAMPLE_OPERATOR_ID;
      if (ticket.state !== "Resolved") ticket.state = "Human Handling";
      touch(ticket);
      return buildDetail(ticketId);
    },

    async releaseControl(ticketId: string) {
      const ticket = findTicket(ticketId);
      ticket.ownership_status = "AI";
      ticket.owner_admin_id = null;
      if (ticket.state === "Human Handling") ticket.state = "Escalated";
      touch(ticket);
      return buildDetail(ticketId);
    },

    async retryTicket() {
      return {
        accepted: false,
        detail: "Sample data — no retryable processing in mock mode.",
      };
    },

    async resolveTicket(ticketId: string) {
      const ticket = findTicket(ticketId);
      ticket.state = "Resolved";
      ticket.resolution_type = "Human";
      ticket.processing_status = "succeeded";
      touch(ticket);
      return buildDetail(ticketId);
    },

    async listEscalations(
      filters: EscalationFilters,
    ): Promise<PaginatedEscalations> {
      const items: EscalationQueueItem[] = tickets
        .filter((t) => t.state === "Escalated" || t.state === "Human Handling")
        .flatMap((ticket) => {
          const escalation = sampleEscalations[ticket.id];
          if (!escalation) return [];
          return [
            {
              id: escalation.id,
              ticket_id: ticket.id,
              subject: ticket.subject,
              customer_email: ticket.customer_email,
              category: ticket.category,
              priority: escalation.priority,
              reason_code: escalation.reason_code,
              reason_detail: escalation.reason_detail,
              status:
                ticket.state === "Human Handling" &&
                escalation.status === "pending"
                  ? ("in_progress" as const)
                  : escalation.status,
              assigned_admin_id: ticket.owner_admin_id,
              ticket_state: ticket.state,
              ownership_status: ticket.ownership_status,
              created_at: escalation.created_at,
              age_seconds: Math.max(
                0,
                Math.round(
                  (Date.now() - new Date(escalation.created_at).getTime()) /
                    1000,
                ),
              ),
            },
          ];
        });

      const filtered = items.filter((item) => {
        if (filters.status && item.status !== filters.status) return false;
        if (filters.priority && item.priority !== filters.priority)
          return false;
        return true;
      });

      const pageSize = Math.max(1, filters.page_size || 20);
      const page = Math.max(1, filters.page || 1);
      const start = (page - 1) * pageSize;
      const pendingCount = filtered.filter(
        (i) => i.status === "pending" && i.assigned_admin_id === null,
      ).length;

      return {
        items: filtered.slice(start, start + pageSize),
        total: filtered.length,
        page,
        page_size: pageSize,
        total_pages: Math.max(1, Math.ceil(filtered.length / pageSize)),
        pending_count: pendingCount,
      };
    },

    async generateDraft(ticketId: string, request?: DraftGenerationRequest) {
      findTicket(ticketId);
      draftCounter += 1;
      const id = `draft_${draftCounter}`;
      const ticket = findTicket(ticketId);
      const draft: ResponseDraft = {
        id,
        ticket_id: ticketId,
        processing_run_id: null,
        created_by_type: "AI",
        created_by_admin_id: null,
        body_text:
          `Hello,\n\nThanks for contacting Taskflow support. ` +
          `Regarding "${ticket.subject}", we're sorry you're running into this. ` +
          `Please let us know any additional details that may help.\n\nBest regards,\nTaskflow Support`,
        source_reference_ids: evidenceFor(ticketId).map((e) => e.chunk_id),
        evidence: evidenceFor(ticketId),
        draft_status: "draft",
        version: 1,
        created_at: nowIso(),
        updated_at: nowIso(),
        warnings: request?.guidance
          ? [
              "Review operator guidance was applied; verify factual claims before sending.",
            ]
          : [],
      };
      drafts.set(id, draft);
      return { ...draft };
    },

    async regenerateDraft(draftId: string, _request?: RegenerateDraftRequest) {
      const existing = drafts.get(draftId);
      if (!existing) throw new Error("Draft not found");
      const updated: ResponseDraft = {
        ...existing,
        version: existing.version + 1,
        updated_at: nowIso(),
      };
      drafts.set(draftId, updated);
      return { ...updated };
    },

    async updateDraft(draftId: string, bodyText: string) {
      const existing = drafts.get(draftId);
      if (!existing) throw new Error("Draft not found");
      const updated: ResponseDraft = {
        ...existing,
        body_text: bodyText,
        updated_at: nowIso(),
      };
      drafts.set(draftId, updated);
      return { ...updated };
    },

    async discardDraft(draftId: string) {
      const existing = drafts.get(draftId);
      if (existing)
        drafts.set(draftId, { ...existing, draft_status: "discarded" });
    },

    async sendReply(
      ticketId: string,
      request: SendReplyRequest,
    ): Promise<SendReplyResult> {
      const ticket = findTicket(ticketId);
      const id = `m_out_${(messages[ticketId] ?? []).length + 1}`;
      const list = messages[ticketId] ?? [];
      list.push({
        id,
        ticket_id: ticketId,
        gmail_message_id: `sample-out-${id}`,
        gmail_thread_id: `sample-thread-${ticketId.replace("t_", "")}`,
        direction: "outbound",
        sender_address: "support@example.com",
        recipient_addresses: [ticket.customer_email],
        subject: `Re: ${ticket.subject}`,
        body_text: request.final_body,
        has_attachments: false,
        provider_received_at: nowIso(),
        created_at: nowIso(),
        delivery: {
          sender_address: "support@example.com",
          mode: automation.mode,
          status: "sent",
          provider_message_id: `sample-${id}`,
          failure_code: null,
          attempted_at: nowIso(),
          delivered_at: nowIso(),
          sent_by_type: "Human",
        },
      });
      messages[ticketId] = list;
      if (ticket.state !== "Resolved") ticket.state = "Awaiting Customer";
      touch(ticket);
      if (request.draft_id) {
        const draft = drafts.get(request.draft_id);
        if (draft)
          drafts.set(request.draft_id, { ...draft, draft_status: "sent" });
      }
      return {
        status: "sent",
        message_id: id,
        delivery_attempt_id: `attempt_${id}`,
        detail: null,
      };
    },

    async getAutomationSettings() {
      return { ...automation };
    },

    async updateAutomationSettings(request: UpdateAutomationRequest) {
      const next: AutomationSettings = {
        ...automation,
        mode: request.mode,
        change_reason: request.reason ?? null,
        changed_by_admin_id: SAMPLE_OPERATOR_ID,
        version: automation.version + 1,
        updated_at: nowIso(),
      };
      automation = next;
      return { ...automation };
    },
  };
}

export type { AutomationMode };
