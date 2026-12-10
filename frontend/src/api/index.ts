import { createMockService } from "./mockService";
import { apiBaseUrl } from "./client";
import { createHttpService, type TaskflowApi } from "./service";

export { createMockService } from "./mockService";

const mockService = createMockService();
const httpService = createHttpService();

/**
 * Staged integration: stable backend read contracts are live in the browser.
 * Test mode and an explicit VITE_USE_MOCKS=true keep deterministic mock data
 * available for component tests and UI-only work.
 */
const useMocks =
  (import.meta.env as Record<string, string | undefined>).VITE_USE_MOCKS ===
    "true" ||
  import.meta.env.MODE === "test";

export const taskflowApi: TaskflowApi = apiBaseUrl && !useMocks
  ? {
      ...mockService,
      kind: "http",
      getDashboardMetrics: httpService.getDashboardMetrics,
      getDashboardActivity: httpService.getDashboardActivity,
      listTickets: httpService.listTickets,
      getTicket: httpService.getTicket,
      getTicketMessages: httpService.getTicketMessages,
      takeControl: httpService.takeControl,
      releaseControl: httpService.releaseControl,
      resolveTicket: httpService.resolveTicket,
      listEscalations: httpService.listEscalations,
      generateDraft: httpService.generateDraft,
      regenerateDraft: httpService.regenerateDraft,
      updateDraft: httpService.updateDraft,
      discardDraft: httpService.discardDraft,
      sendReply: httpService.sendReply,
      getAutomationSettings: httpService.getAutomationSettings,
      updateAutomationSettings: httpService.updateAutomationSettings,
    }
  : mockService;

export * from "./contracts";
export { queryKeys } from "./queryKeys";
export { ApiError, apiErrorMessage, isApiError } from "./errors";
export type { TaskflowApi } from "./service";
export { createHttpService } from "./service";
