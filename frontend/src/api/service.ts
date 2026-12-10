import type {
  AutomationSettings,
  ConversationMessage,
  DashboardActivity,
  DashboardMetrics,
  DraftGenerationRequest,
  EscalationFilters,
  PaginatedEscalations,
  PaginatedTickets,
  RegenerateDraftRequest,
  ResponseDraft,
  SendReplyRequest,
  SendReplyResult,
  ProcessingStatus,
  ResolutionType,
  TicketCategory,
  TicketDetail,
  TicketFilters,
  TicketPriority,
  TicketSummary,
  TicketState,
  UpdateAutomationRequest,
  MessageDirection,
  DeliveryStatus,
} from "./contracts";
import { apiRequest } from "./client";

/**
 * Replaceable API service layer. Components depend on this interface;
 * swap `mockService` for `createHttpService()` once FastAPI contracts
 * are verified. No provider calls are made from the browser.
 */

export type ServiceKind = "mock" | "http";

export interface TicketMutationResult {
  ticket: TicketDetail;
}

export interface TaskflowApi {
  readonly kind: ServiceKind;

  /* Dashboard */
  getDashboardMetrics(params?: {
    from?: string;
    to?: string;
  }): Promise<DashboardMetrics>;
  getDashboardActivity(params?: {
    from?: string;
    to?: string;
  }): Promise<DashboardActivity>;

  /* Tickets */
  listTickets(filters: TicketFilters): Promise<PaginatedTickets>;
  getTicket(ticketId: string): Promise<TicketDetail>;
  getTicketMessages(ticketId: string): Promise<ConversationMessage[]>;
  takeControl(ticketId: string, reason?: string): Promise<TicketDetail>;
  releaseControl(ticketId: string, reason?: string): Promise<TicketDetail>;
  retryTicket(
    ticketId: string,
  ): Promise<{ accepted: boolean; detail: string | null }>;
  resolveTicket(
    ticketId: string,
    params?: { expected_version?: number; note?: string },
  ): Promise<TicketDetail>;

  /* Escalations */
  listEscalations(filters: EscalationFilters): Promise<PaginatedEscalations>;

  /* Drafts and replies */
  generateDraft(
    ticketId: string,
    request?: DraftGenerationRequest,
  ): Promise<ResponseDraft>;
  regenerateDraft(
    draftId: string,
    request?: RegenerateDraftRequest,
  ): Promise<ResponseDraft>;
  updateDraft(draftId: string, bodyText: string): Promise<ResponseDraft>;
  discardDraft(draftId: string): Promise<void>;
  sendReply(
    ticketId: string,
    request: SendReplyRequest,
  ): Promise<SendReplyResult>;

  /* Automation */
  getAutomationSettings(): Promise<AutomationSettings>;
  updateAutomationSettings(
    request: UpdateAutomationRequest,
  ): Promise<AutomationSettings>;
}

interface BackendTicketSummary {
  id: string;
  subject: string;
  customer_email: string;
  customer_display_name: string | null;
  category: string | null;
  priority: string | null;
  state: string;
  processing_status: string;
  ownership_status: string;
  resolution_type: string | null;
  conversation_preview: string | null;
  created_at: string;
  updated_at: string;
  last_activity_at: string;
}

interface BackendTicketPage {
  items: BackendTicketSummary[];
  limit: number;
  offset: number;
  total: number;
}

interface BackendAutomationSettings {
  id?: string | null;
  mode: string;
  changed_by_admin_id?: string | null;
  change_reason?: string | null;
  version?: number;
  created_at?: string | null;
  updated_at?: string | null;
}

interface BackendMessage {
  id: string;
  gmail_message_id: string;
  direction: MessageDirection;
  sender_address: string;
  subject: string | null;
  body_text: string;
  has_attachments: boolean;
  provider_received_at: string | null;
  created_at: string;
  delivery: {
    sender_address: string | null;
    status: string;
    provider_message_id: string | null;
    last_error_code: string | null;
    attempted_at: string | null;
    resolved_at: string | null;
    mode: string;
    sent_by_type: string;
  } | null;
}

interface BackendTicketDetail extends BackendTicketSummary {
  customer_id: string;
  gmail_thread_id: string;
  version: number;
  ownership_status: string;
  latest_message_id: string | null;
  last_customer_message_at: string | null;
  resolved_at: string | null;
  customer: {
    id: string;
    email_address: string;
    display_name: string | null;
  };
  messages: BackendMessage[];
}

const stateLabels: Record<string, TicketState> = {
  new: "New",
  ai_processing: "AI Processing",
  awaiting_customer: "Awaiting Customer",
  escalated: "Escalated",
  human_handling: "Human Handling",
  resolved: "Resolved",
};

const backendStateForLabel = Object.fromEntries(
  Object.entries(stateLabels).map(([backend, label]) => [label, backend]),
) as Record<TicketState, string>;

const categoryLabels: Record<string, TicketCategory> = {
  billing: "Billing and Subscription",
  subscription: "Billing and Subscription",
  technical_support: "Technical Support",
  technical: "Technical Support",
  general: "General Inquiry",
  product_information: "Product Information",
  how_to: "How-to and FAQs",
  feature_request: "Feature Request",
  complaint: "Complaint",
  security: "Security and Privacy",
  spam: "Spam or Irrelevant",
};

const priorityLabels: Record<string, TicketPriority> = {
  low: "Low",
  medium: "Medium",
  high: "High",
  urgent: "Urgent",
};

function normalizeCategory(value: string | null): TicketCategory {
  if (!value) return "General Inquiry";
  return categoryLabels[value.toLowerCase()] ?? (value as TicketCategory);
}

function normalizePriority(value: string | null): TicketPriority {
  if (!value) return "Medium";
  return priorityLabels[value.toLowerCase()] ?? (value as TicketPriority);
}

function normalizeAutomationMode(value: string): AutomationSettings["mode"] {
  const normalized = value.toLowerCase().replace(/[-\s]/g, "_");
  if (normalized === "live") return "Live";
  if (normalized === "pause" || normalized === "paused") return "Pause";
  return "Dry Run";
}

function mapTicketSummary(ticket: BackendTicketSummary): TicketSummary {
  return {
    ...ticket,
    category: normalizeCategory(ticket.category),
    priority: normalizePriority(ticket.priority),
    state: stateLabels[ticket.state] ?? "New",
    processing_status: ticket.processing_status as ProcessingStatus,
    processing_failure_code: null,
    ownership_status: ticket.ownership_status === "human" ? "Human" : "AI",
    owner_admin_id: null,
    resolution_type: ticket.resolution_type
      ? ((ticket.resolution_type === "human" ? "Human" : "AI") as ResolutionType)
      : null,
    last_activity_at: ticket.last_activity_at,
  };
}

function mapTicketDetail(ticket: BackendTicketDetail): TicketDetail {
  return {
    ...mapTicketSummary(ticket),
    customer: {
      id: ticket.customer.id,
      email_address: ticket.customer.email_address,
      display_name: ticket.customer.display_name,
    },
    gmail_thread_id: ticket.gmail_thread_id,
    version: ticket.version,
    ownership_status: ticket.ownership_status === "human" ? "Human" : "AI",
    owner_admin_id: null,
    summary: null,
    escalation_reason: null,
    escalation: null,
    evidence: [],
    messages: ticket.messages.map((message) => ({
      ...message,
      gmail_message_id: message.gmail_message_id ?? message.id,
      ticket_id: ticket.id,
      gmail_thread_id: ticket.gmail_thread_id,
      subject: message.subject ?? ticket.subject,
      recipient_addresses: [],
      delivery: message.delivery
        ? {
            sender_address: message.delivery.sender_address ?? "",
            mode: normalizeAutomationMode(message.delivery.mode),
            status: message.delivery.status as DeliveryStatus,
            provider_message_id: message.delivery.provider_message_id,
            failure_code: message.delivery.last_error_code,
            attempted_at: message.delivery.attempted_at,
            delivered_at: message.delivery.resolved_at,
            sent_by_type: message.delivery.sent_by_type as "AI" | "Human" | "System",
          }
        : null,
    })),
    processing_history: [],
    audit_events: [],
    resolution_type: ticket.resolution_type
      ? ((ticket.resolution_type === "human" ? "Human" : "AI") as ResolutionType)
      : null,
    resolved_at: ticket.resolved_at,
    retryable: false,
  };
}

/** REST implementation for the stable read-only ticket contract. */
export function createHttpService(): TaskflowApi {
  const base = "/tickets";
  return {
    kind: "http",

    getDashboardMetrics: (params) =>
      apiRequest<DashboardMetrics>("/dashboard/metrics", {
        query: { ...params },
      }),
    getDashboardActivity: (params) =>
      apiRequest<DashboardActivity>("/dashboard/activity", {
        query: { ...params },
      }),

    getAutomationSettings: async () => {
      const response = await apiRequest<BackendAutomationSettings>("/automation");
      return {
        id: response.id ?? null,
        mode: normalizeAutomationMode(response.mode),
        changed_by_admin_id: response.changed_by_admin_id ?? null,
        change_reason: response.change_reason ?? null,
        version: response.version ?? 0,
        created_at: response.created_at ?? null,
        updated_at: response.updated_at ?? null,
      };
    },

    listTickets: async (filters) => {
      const response = await apiRequest<BackendTicketPage>(base, {
        query: {
          q: filters.q,
          state: filters.state
            ? backendStateForLabel[filters.state]
            : undefined,
          category: filters.category,
          priority: filters.priority,
          resolution_type: filters.resolution_type,
          processing_status: filters.processing_status,
          sort: filters.sort,
          limit: filters.page_size,
          offset: (filters.page - 1) * filters.page_size,
        },
      });
      return {
        items: response.items.map(mapTicketSummary),
        total: response.total,
        page: Math.floor(response.offset / response.limit) + 1,
        page_size: response.limit,
        total_pages: Math.max(1, Math.ceil(response.total / response.limit)),
      };
    },
    getTicket: async (ticketId) => {
      const response = await apiRequest<BackendTicketDetail>(`${base}/${ticketId}`);
      return mapTicketDetail(response);
    },
    getTicketMessages: async (ticketId) => {
      const detail = await apiRequest<BackendTicketDetail>(`${base}/${ticketId}`);
      return mapTicketDetail(detail).messages;
    },
    takeControl: async (ticketId, reason) =>
      mapTicketDetail(
        await apiRequest<BackendTicketDetail>(`${base}/${ticketId}/take-control`, {
        method: "POST",
        body: reason ? { reason } : {},
        }),
      ),
    releaseControl: async (ticketId, reason) =>
      mapTicketDetail(
        await apiRequest<BackendTicketDetail>(`${base}/${ticketId}/release-control`, {
        method: "POST",
        body: reason ? { reason } : {},
        }),
      ),
    retryTicket: (ticketId) =>
      apiRequest<{ accepted: boolean; detail: string | null }>(
        `${base}/${ticketId}/retry`,
        {
          method: "POST",
          body: {},
        },
      ),
    resolveTicket: async (ticketId, params) =>
      mapTicketDetail(
        await apiRequest<BackendTicketDetail>(`${base}/${ticketId}/resolve`, {
        method: "POST",
        body: params ?? {},
        }),
      ),

    listEscalations: async (filters) => {
      const response = await apiRequest<BackendTicketPage>("/escalations", {
        query: {
          priority: filters.priority,
          limit: filters.page_size,
          offset: (filters.page - 1) * filters.page_size,
          sort: "priority_desc",
        },
      });
      const now = Date.now();
      const items = response.items.map((ticket) => {
        const summary = mapTicketSummary(ticket);
        const createdAt = new Date(ticket.created_at).getTime();
        return {
          id: ticket.id,
          ticket_id: ticket.id,
          subject: summary.subject,
          customer_email: summary.customer_email,
          category: summary.category,
          priority: summary.priority,
          reason_code: "insufficient_evidence" as const,
          reason_detail:
            "Escalated ticket awaiting human review. Detailed escalation reason is not stored by the current backend read contract.",
          status: "pending" as const,
          assigned_admin_id: null,
          ticket_state: summary.state,
          ownership_status: summary.ownership_status,
          created_at: ticket.created_at,
          age_seconds: Math.max(0, Math.floor((now - createdAt) / 1000)),
        };
      });
      return {
        items,
        total: response.total,
        page: Math.floor(response.offset / response.limit) + 1,
        page_size: response.limit,
        total_pages: Math.max(1, Math.ceil(response.total / response.limit)),
        pending_count: response.total,
      };
    },

    generateDraft: (ticketId, request) =>
      apiRequest<ResponseDraft>(`${base}/${ticketId}/drafts`, {
        method: "POST",
        body: request ?? {},
      }),
    regenerateDraft: (draftId, request) =>
      apiRequest<ResponseDraft>(`/drafts/${draftId}/regenerate`, {
        method: "POST",
        body: request ?? {},
      }),
    updateDraft: (draftId, bodyText) =>
      apiRequest<ResponseDraft>(`/drafts/${draftId}`, {
        method: "PATCH",
        body: { body_text: bodyText },
      }),
    discardDraft: (draftId) =>
      apiRequest<void>(`/drafts/${draftId}`, {
        method: "PATCH",
        body: { draft_status: "discarded" },
      }),
    sendReply: (ticketId, request) =>
      apiRequest<SendReplyResult>(`${base}/${ticketId}/replies`, {
        method: "POST",
        body: request,
      }),

    updateAutomationSettings: async (request) => {
      const response = await apiRequest<BackendAutomationSettings>("/automation", {
        method: "PUT",
        body: request,
      });
      return {
        id: response.id ?? null,
        mode: normalizeAutomationMode(response.mode),
        changed_by_admin_id: response.changed_by_admin_id ?? null,
        change_reason: response.change_reason ?? null,
        version: response.version ?? 0,
        created_at: response.created_at ?? null,
        updated_at: response.updated_at ?? null,
      };
    },
  };
}
