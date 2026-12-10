import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { createMockService, taskflowApi } from "@/api";

import { TicketsPage } from "./TicketsPage";

function renderTickets(initialEntry = "/tickets") {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[initialEntry]}>
        <TicketsPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("TicketsPage", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    const mockService = createMockService();
    vi.spyOn(taskflowApi, "listTickets").mockImplementation((filters) =>
      mockService.listTickets(filters),
    );
  });

  it("renders inbox header, filters, ticket rows, pagination", async () => {
    renderTickets();

    expect(screen.getByRole("heading", { name: "Inbox" })).toBeInTheDocument();
    expect(screen.getByLabelText(/Search tickets/i)).toBeInTheDocument();
    expect(
      await screen.findByText(/Unable to reset my password/i),
    ).toBeInTheDocument();
    expect(screen.getByLabelText(/Previous page/i)).toBeDisabled();
  });

  it("search filters results", async () => {
    const user = userEvent.setup();
    renderTickets();

    await screen.findByText(/Unable to reset my password/i);
    await user.type(screen.getByLabelText(/Search tickets/i), "refund");

    await waitFor(() => {
      expect(
        screen.queryByText(/Unable to reset my password/i),
      ).not.toBeInTheDocument();
    });
    expect(
      screen.getByText(/Requesting a refund for my last invoice/i),
    ).toBeInTheDocument();
  });

  it("renders empty state when filters match nothing", async () => {
    renderTickets("/tickets?q=zzzzzzzz");
    expect(
      await screen.findByText(/No tickets match your filters/i),
    ).toBeInTheDocument();
  });
});
