import type { EscalationFilters, TicketFilters } from "./contracts";

/** Centralized TanStack Query keys. Mutations invalidate affected keys. */
export const queryKeys = {
  all: ["taskflow"] as const,

  dashboard: {
    all: ["taskflow", "dashboard"] as const,
    metrics: (window: { from?: string; to?: string }) =>
      ["taskflow", "dashboard", "metrics", window] as const,
    activity: (window: { from?: string; to?: string }) =>
      ["taskflow", "dashboard", "activity", window] as const,
  },

  tickets: {
    all: ["taskflow", "tickets"] as const,
    lists: () => ["taskflow", "tickets", "list"] as const,
    list: (filters: TicketFilters) =>
      ["taskflow", "tickets", "list", filters] as const,
    details: () => ["taskflow", "tickets", "detail"] as const,
    detail: (ticketId: string) =>
      ["taskflow", "tickets", "detail", ticketId] as const,
    messages: (ticketId: string) =>
      ["taskflow", "tickets", "detail", ticketId, "messages"] as const,
  },

  escalations: {
    all: ["taskflow", "escalations"] as const,
    lists: () => ["taskflow", "escalations", "list"] as const,
    list: (filters: EscalationFilters) =>
      ["taskflow", "escalations", "list", filters] as const,
    pendingCount: () => ["taskflow", "escalations", "pending-count"] as const,
  },

  drafts: {
    all: ["taskflow", "drafts"] as const,
    forTicket: (ticketId: string) => ["taskflow", "drafts", ticketId] as const,
    detail: (draftId: string) =>
      ["taskflow", "drafts", "detail", draftId] as const,
  },

  automation: {
    all: ["taskflow", "automation"] as const,
    settings: () => ["taskflow", "automation", "settings"] as const,
  },
};
