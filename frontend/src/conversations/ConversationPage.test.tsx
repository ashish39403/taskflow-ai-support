import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";

import { createMockService, taskflowApi } from "@/api";

import { ConversationPage } from "./ConversationPage";

function renderConversation(ticketId = "t_001") {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[`/tickets/${ticketId}`]}>
        <Routes>
          <Route path="/tickets/:ticketId" element={<ConversationPage />} />
          <Route path="/tickets" element={<div>Inbox</div>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("ConversationPage", () => {
  it("renders conversation, metadata, summary, escalation, evidence, actions", async () => {
    vi.restoreAllMocks();
    // Ensure realistic sample data from the replaceable mock service.
    const mock = createMockService();
    vi.spyOn(taskflowApi, "getTicket").mockImplementation((id) =>
      mock.getTicket(id),
    );

    renderConversation("t_001");

    // Subject
    expect(
      await screen.findByRole("heading", {
        name: /Unable to reset my password/i,
      }),
    ).toBeInTheDocument();

    // Incoming messages
    expect(screen.getByText(/never arrives in my inbox/i)).toBeInTheDocument();
    expect(screen.getByText(/checked my spam folder too/i)).toBeInTheDocument();
    expect(screen.getAllByText(/Incoming/i).length).toBeGreaterThan(0);

    // Metadata + status + customer
    expect(
      screen.getAllByText(/alex\.customer@example\.com/i).length,
    ).toBeGreaterThan(0);
    expect(screen.getAllByText(/Escalated/i).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/Medium/i).length).toBeGreaterThan(0);

    // AI summary
    expect(screen.getByText(/AI summary/i)).toBeInTheDocument();
    expect(
      screen.getByText(/Customer cannot receive a password reset email/i),
    ).toBeInTheDocument();

    // Escalation reason
    expect(screen.getAllByText(/Escalation/i).length).toBeGreaterThan(0);
    expect(
      screen.getAllByText(/Insufficient approved evidence/i).length,
    ).toBeGreaterThan(0);

    // Knowledge base references
    expect(
      screen.getByRole("heading", { name: /Knowledge base references/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Account access and password recovery/i),
    ).toBeInTheDocument();
    expect(screen.getByText("KB-004", { exact: true })).toBeInTheDocument();

    // Actions
    expect(
      screen.getByRole("button", { name: /Take control/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /Generate AI draft/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /Send response/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /Resolve/i }),
    ).toBeInTheDocument();
  });
});
