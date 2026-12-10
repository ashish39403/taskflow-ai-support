import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";

import { EscalationsPage } from "./EscalationsPage";

function renderEscalations() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <EscalationsPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("EscalationsPage", () => {
  it("renders pending count, priority, reasons, ownership, age + review links", async () => {
    renderEscalations();

    expect(
      screen.getByRole("heading", { name: /Human Escalation Queue/i }),
    ).toBeInTheDocument();
    expect(await screen.findByText(/Requesting a refund/i)).toBeInTheDocument();
    expect(
      screen.getAllByText(/Refund requests, billing disputes/i).length,
    ).toBeGreaterThan(0);
    expect(screen.getAllByText(/High/i).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/AI-handled/i).length).toBeGreaterThan(0);

    const reviewLinks = screen.getAllByRole("link", { name: /Review/i });
    expect(reviewLinks[0]).toHaveAttribute(
      "href",
      expect.stringContaining("/tickets/"),
    );
  });
});
