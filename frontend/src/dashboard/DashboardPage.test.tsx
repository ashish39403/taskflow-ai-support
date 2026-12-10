import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";

import { DashboardPage } from "./DashboardPage";

function renderDashboard() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <DashboardPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("DashboardPage", () => {
  it("renders KPIs, charts sections, activity, and escalation preview", async () => {
    renderDashboard();

    expect(
      screen.getByRole("heading", { name: "Dashboard" }),
    ).toBeInTheDocument();

    // KPIs
    expect(
      await screen.findByText("Total support tickets"),
    ).toBeInTheDocument();
    expect(screen.getByText("AI-resolved tickets")).toBeInTheDocument();
    expect(screen.getByText("Human-resolved tickets")).toBeInTheDocument();
    expect(screen.getAllByText("Pending escalations").length).toBeGreaterThan(
      0,
    );
    expect(screen.getByText("Autonomous resolution rate")).toBeInTheDocument();
    expect(screen.getByText(/Measurement status/i)).toBeInTheDocument();

    // Charts
    expect(screen.getByText(/Ticket trends/i)).toBeInTheDocument();
    expect(screen.getByText(/By category/i)).toBeInTheDocument();

    // Activity
    expect(screen.getByText(/Recent activity/i)).toBeInTheDocument();
  });
});
