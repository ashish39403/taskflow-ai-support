import { afterEach, expect, it, vi } from "vitest";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  vi.resetModules();
});

it("sends automation changes to the backend in HTTP mode", async () => {
  vi.stubEnv("MODE", "development");
  vi.stubEnv("VITE_USE_MOCKS", "false");
  vi.stubEnv("VITE_API_BASE_URL", "http://localhost:8000/api/v1");
  const fetchMock = vi.fn().mockResolvedValue(
    new Response(JSON.stringify({ mode: "pause", version: 1 }), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    }),
  );
  vi.stubGlobal("fetch", fetchMock);

  const { taskflowApi } = await import("./index");
  await taskflowApi.updateAutomationSettings({ mode: "Pause" });

  expect(fetchMock).toHaveBeenCalledWith(
    expect.stringMatching(/^http:\/\/(localhost|127\.0\.0\.1):8000\/api\/v1\/automation$/),
    expect.objectContaining({ method: "PUT", body: JSON.stringify({ mode: "Pause" }) }),
  );
});
