import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { createMockService, taskflowApi } from "@/api";
import type { ResponseDraft, TicketDetail } from "@/api";

import { DraftEditor } from "./DraftEditor";

// Re-export check: `taskflowApi` is the replaceable service instance.
void createMockService;

function renderWithQuery(ui: ReactNode) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>{ui}</QueryClientProvider>,
  );
}

const sampleDraft: ResponseDraft = {
  id: "draft_test_1",
  ticket_id: "t_001",
  processing_run_id: null,
  created_by_type: "AI",
  created_by_admin_id: null,
  body_text: "Generated reply body",
  source_reference_ids: ["kb-004-password-reset-001"],
  evidence: [],
  draft_status: "draft",
  version: 1,
  created_at: new Date().toISOString(),
  updated_at: new Date().toISOString(),
  warnings: [],
};

async function sampleTicket(): Promise<TicketDetail> {
  const api = createMockService();
  return api.getTicket("t_001");
}

describe("DraftEditor", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders empty state with generate + manual compose options", async () => {
    const ticket = await sampleTicket();
    renderWithQuery(<DraftEditor ticket={ticket} />);

    expect(
      screen.getByRole("button", { name: /Generate AI draft/i }),
    ).toBeEnabled();
    expect(
      screen.getByRole("button", { name: /Compose manually/i }),
    ).toBeEnabled();
    expect(
      screen.getByRole("button", { name: /Send response/i }),
    ).toBeDisabled();
    expect(screen.getByRole("button", { name: /Resolve/i })).toBeEnabled();
  });

  it("generate → edit → send with confirmation; resolve separate", async () => {
    const user = userEvent.setup();
    const ticket = await sampleTicket();

    vi.spyOn(taskflowApi, "generateDraft").mockResolvedValue(sampleDraft);
    const sendReply = vi.spyOn(taskflowApi, "sendReply").mockResolvedValue({
      status: "sent",
      message_id: "m_test",
      delivery_attempt_id: "a_test",
      detail: null,
    });
    const resolveTicket = vi
      .spyOn(taskflowApi, "resolveTicket")
      .mockResolvedValue({
        ...ticket,
        state: "Resolved",
        resolution_type: "Human",
      });

    renderWithQuery(<DraftEditor ticket={ticket} />);

    // Generate
    await user.click(
      screen.getByRole("button", { name: /Generate AI draft/i }),
    );
    const bodyField = await screen.findByRole("textbox", {
      name: /Response body/i,
    });
    expect(bodyField).toHaveValue("Generated reply body");
    expect(screen.getByText("AI draft", { exact: true })).toBeInTheDocument();

    // Edit
    await user.clear(bodyField);
    await user.type(bodyField, "Edited by operator");
    expect(bodyField).toHaveValue("Edited by operator");

    // Send → confirmation for externally visible email
    await user.click(screen.getByRole("button", { name: /Send response/i }));
    const dialog = await screen.findByRole("alertdialog");
    expect(dialog).toHaveTextContent(/Send this response to the customer\?/i);
    expect(dialog).toHaveTextContent(ticket.customer_email);
    expect(dialog).toHaveTextContent(/cannot be unsent/i);

    await user.click(
      within(dialog).getByRole("button", { name: /Send response/i }),
    );

    await waitFor(() => {
      expect(sendReply).toHaveBeenCalledWith(
        ticket.id,
        expect.objectContaining({
          final_body: "Edited by operator",
          draft_id: "draft_test_1",
          idempotency_key: expect.any(String),
        }),
      );
    });
    // Resolve was not called by sending.
    expect(resolveTicket).not.toHaveBeenCalled();
  });

  it("send is blocked when empty; regenerate requires confirmation when dirty", async () => {
    const user = userEvent.setup();
    const ticket = await sampleTicket();

    vi.spyOn(taskflowApi, "generateDraft").mockResolvedValue(sampleDraft);
    const regenerateDraft = vi
      .spyOn(taskflowApi, "regenerateDraft")
      .mockResolvedValue({
        ...sampleDraft,
        version: 2,
        body_text: "Fresh draft",
      });

    renderWithQuery(<DraftEditor ticket={ticket} />);

    await user.click(
      screen.getByRole("button", { name: /Generate AI draft/i }),
    );
    const bodyField = await screen.findByRole("textbox", {
      name: /Response body/i,
    });
    await user.clear(bodyField);
    await user.type(bodyField, "my edits");

    // Regenerate with dirty form → confirmation
    await user.click(screen.getByRole("button", { name: /Regenerate/i }));
    const confirmDialog = await screen.findByRole("alertdialog");
    expect(confirmDialog).toHaveTextContent(/Replace your edits\?/i);
    expect(regenerateDraft).not.toHaveBeenCalled();

    await user.click(
      within(confirmDialog).getByRole("button", { name: /Regenerate/i }),
    );
    await waitFor(() =>
      expect(regenerateDraft).toHaveBeenCalledWith("draft_test_1"),
    );
    expect(bodyField).toHaveValue("Fresh draft");
  });

  it("shows conflict state on 409 and keeps draft", async () => {
    const user = userEvent.setup();
    const ticket = await sampleTicket();

    vi.spyOn(taskflowApi, "generateDraft").mockResolvedValue(sampleDraft);
    const { ApiError } = await import("@/api");
    vi.spyOn(taskflowApi, "sendReply").mockRejectedValue(
      new ApiError({
        status: 409,
        code: "version_conflict",
        message: "Ticket was updated.",
      }),
    );

    renderWithQuery(<DraftEditor ticket={ticket} />);
    await user.click(
      screen.getByRole("button", { name: /Generate AI draft/i }),
    );
    const bodyField = await screen.findByRole("textbox", {
      name: /Response body/i,
    });
    expect(bodyField).toHaveValue("Generated reply body");

    await user.click(screen.getByRole("button", { name: /Send response/i }));
    const dialog = await screen.findByRole("alertdialog");
    await user.click(
      within(dialog).getByRole("button", { name: /Send response/i }),
    );

    const conflict = await screen.findByText(/This ticket changed/i);
    expect(conflict).toBeInTheDocument();
    expect(bodyField).toHaveValue("Generated reply body"); // draft not discarded
  });
});
