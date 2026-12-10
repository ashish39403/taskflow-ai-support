import { describe, expect, it } from "vitest";

import type { TicketFilters } from "./contracts";
import { createMockService } from "./mockService";

function filters(patch: Partial<TicketFilters> = {}): TicketFilters {
  return {
    q: "",
    state: "",
    category: "",
    priority: "",
    resolution_type: "",
    processing_status: "",
    sort: "updated_at_desc",
    page: 1,
    page_size: 20,
    ...patch,
  };
}

describe("createMockService", () => {
  it("lists sample tickets with pagination", async () => {
    const api = createMockService();
    const result = await api.listTickets(filters());
    expect(result.items.length).toBeGreaterThan(0);
    expect(result.total).toBe(result.items.length);
    expect(result.page).toBe(1);

    const pageSizeOne = await api.listTickets(
      filters({ page_size: 1, page: 1 }),
    );
    expect(pageSizeOne.items).toHaveLength(1);
    expect(pageSizeOne.total_pages).toBe(pageSizeOne.total);
  });

  it("filters by search, state, category, priority, resolution", async () => {
    const api = createMockService();

    const refund = await api.listTickets(filters({ q: "refund" }));
    expect(refund.items.map((t) => t.id)).toContain("t_003");
    expect(
      refund.items.every((t) =>
        JSON.stringify(t).toLowerCase().includes("refund"),
      ),
    ).toBe(true);

    const escalated = await api.listTickets(filters({ state: "Escalated" }));
    expect(escalated.items.every((t) => t.state === "Escalated")).toBe(true);

    const billing = await api.listTickets(
      filters({ category: "Billing and Subscription" }),
    );
    expect(billing.items.map((t) => t.id)).toEqual(["t_003"]);

    const high = await api.listTickets(filters({ priority: "High" }));
    expect(high.items.every((t) => t.priority === "High")).toBe(true);

    const aiResolved = await api.listTickets(
      filters({ resolution_type: "AI" }),
    );
    expect(aiResolved.items).toHaveLength(0);
  });

  it("computes dashboard metrics from sample tickets", async () => {
    const api = createMockService();
    const metrics = await api.getDashboardMetrics();
    expect(metrics.total_tickets).toBe(3);
    expect(metrics.pending_escalations).toBe(2);
    expect(metrics.ai_resolved_tickets).toBe(0);
    expect(metrics.human_resolved_tickets).toBe(0);
    expect(metrics.window.from < metrics.window.to).toBe(true);
  });

  it("supports human takeover, release, resolve", async () => {
    const api = createMockService();
    const taken = await api.takeControl("t_001");
    expect(taken.ownership_status).toBe("Human");
    expect(taken.state).toBe("Human Handling");

    const released = await api.releaseControl("t_001");
    expect(released.ownership_status).toBe("AI");

    const resolved = await api.resolveTicket("t_001");
    expect(resolved.state).toBe("Resolved");
    expect(resolved.resolution_type).toBe("Human");
  });

  it("draft generate/edit/send flow", async () => {
    const api = createMockService();
    const draft = await api.generateDraft("t_001");
    expect(draft.created_by_type).toBe("AI");
    expect(draft.body_text.length).toBeGreaterThan(0);

    const edited = await api.updateDraft(draft.id, "Edited reply body");
    expect(edited.body_text).toBe("Edited reply body");

    const regenerated = await api.regenerateDraft(draft.id);
    expect(regenerated.version).toBe(edited.version + 1);

    const sent = await api.sendReply("t_001", {
      final_body: "Final reply",
      draft_id: draft.id,
      idempotency_key: "test-key-1",
    });
    expect(sent.status).toBe("sent");

    const messages = await api.getTicketMessages("t_001");
    const outbound = messages.filter((m) => m.direction === "outbound");
    expect(outbound.some((m) => m.body_text === "Final reply")).toBe(true);
  });

  it("automation modes", async () => {
    const api = createMockService();
    const initial = await api.getAutomationSettings();
    expect(initial.mode).toBe("Dry Run");

    const paused = await api.updateAutomationSettings({
      mode: "Pause",
      reason: "test",
    });
    expect(paused.mode).toBe("Pause");
    expect(paused.version).toBe(initial.version + 1);

    const live = await api.updateAutomationSettings({ mode: "Live" });
    expect(live.mode).toBe("Live");
  });
});
