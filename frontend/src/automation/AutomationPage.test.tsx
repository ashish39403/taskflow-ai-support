import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { taskflowApi } from "@/api";
import type { AutomationSettings } from "@/api";

import { AutomationPage } from "./AutomationPage";

function settings(mode: AutomationSettings["mode"]): AutomationSettings {
  return {
    id: "automation",
    mode,
    changed_by_admin_id: null,
    change_reason: null,
    version: 1,
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
  };
}

function renderAutomation() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <AutomationPage />
    </QueryClientProvider>,
  );
}

describe("AutomationPage", () => {
  beforeEach(() => vi.restoreAllMocks());

  it("shows current mode + impact; switches Dry Run/Pause without confirmation", async () => {
    const user = userEvent.setup();
    vi.spyOn(taskflowApi, "getAutomationSettings").mockResolvedValue(
      settings("Dry Run"),
    );
    const update = vi
      .spyOn(taskflowApi, "updateAutomationSettings")
      .mockImplementation(async (req) => settings(req.mode));

    renderAutomation();

    expect(
      await screen.findByRole("heading", { name: /Dry Run Mode/i }),
    ).toBeInTheDocument();
    expect(
      screen.getAllByText(/no automated customer email is sent/i).length,
    ).toBeGreaterThan(0);

    await user.click(screen.getByRole("button", { name: /Pause Mode/i }));
    await waitFor(() =>
      expect(update).toHaveBeenCalledWith({ mode: "Pause", reason: undefined }),
    );
  });

  it("requires explicit confirmation + acknowledgement to enable Live", async () => {
    const user = userEvent.setup();
    vi.spyOn(taskflowApi, "getAutomationSettings").mockResolvedValue(
      settings("Dry Run"),
    );
    const update = vi
      .spyOn(taskflowApi, "updateAutomationSettings")
      .mockImplementation(async (req) => settings(req.mode));

    renderAutomation();

    await screen.findByRole("heading", { name: /Dry Run Mode/i });
    await user.click(screen.getByRole("button", { name: /Live Mode/i }));

    const dialog = await screen.findByRole("alertdialog");
    expect(dialog).toHaveTextContent(/Enable Live automated email delivery\?/i);
    expect(dialog).toHaveTextContent(
      /without per-message operator confirmation/i,
    );

    const confirmButton = within(dialog).getByRole("button", {
      name: /Enable Live Mode/i,
    });
    expect(confirmButton).toBeDisabled();
    expect(update).not.toHaveBeenCalled();

    await user.click(within(dialog).getByRole("checkbox"));
    expect(confirmButton).toBeEnabled();
    await user.click(confirmButton);

    await waitFor(() =>
      expect(update).toHaveBeenCalledWith({ mode: "Live", reason: undefined }),
    );
  });

  it("when Live, shows active status; can switch to Pause without confirmation", async () => {
    const user = userEvent.setup();
    vi.spyOn(taskflowApi, "getAutomationSettings").mockResolvedValue(
      settings("Live"),
    );
    const update = vi
      .spyOn(taskflowApi, "updateAutomationSettings")
      .mockImplementation(async (req) => settings(req.mode));

    renderAutomation();

    expect(
      await screen.findByRole("heading", { name: /Live Mode/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Live automated email delivery/i),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /Pause Mode/i }));
    await waitFor(() =>
      expect(update).toHaveBeenCalledWith({ mode: "Pause", reason: undefined }),
    );
  });
});
