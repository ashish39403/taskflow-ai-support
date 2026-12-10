import { describe, expect, it } from "vitest";

import { apiBaseUrl } from "./client";

describe("API client local development URL", () => {
  it("uses IPv4 loopback for the local FastAPI fallback", () => {
    if (import.meta.env.DEV) {
      expect(apiBaseUrl).toContain("127.0.0.1:8000/api/v1");
      expect(apiBaseUrl).not.toContain("localhost:8000");
    }
  });
});
