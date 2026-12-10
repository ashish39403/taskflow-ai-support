import type { z } from "zod";

import { ApiError, parseApiErrorBody } from "./errors";

/**
 * Shared authenticated API client for FastAPI `/api/v1`.
 * Browser never talks to Gmail, LLM, embedding, reranking, Pinecone, or
 * Cognito providers directly — only Taskflow backend endpoints.
 */

const env = import.meta.env as Record<string, string | undefined>;

const configuredApiBaseUrl = env.VITE_API_BASE_URL ?? "";

function normalizeDevApiBaseUrl(value: string): string {
  if (!import.meta.env.DEV || !value) return value;
  try {
    const url = new URL(value);
    if (url.protocol === "http:" && url.hostname === "localhost") {
      // Avoid Windows localhost resolving to IPv6 while Uvicorn listens on
      // IPv4.  This also makes stale local .env values safe after a restart.
      url.hostname = "127.0.0.1";
    }
    return url.toString().replace(/\/+$/, "");
  } catch {
    return value;
  }
}

// Keep local development pointed at the FastAPI service when the optional
// frontend env file has not set an API URL. Production still requires an
// explicit VITE_API_BASE_URL.
export const apiBaseUrl: string = normalizeDevApiBaseUrl(
  configuredApiBaseUrl || (import.meta.env.DEV ? "http://127.0.0.1:8000/api/v1" : ""),
);

/** Session handling is injected by `auth/`; no token storage here. */
export type AuthTokenProvider = () => Promise<string | null>;
export type UnauthorizedHandler = () => void;

let getAuthToken: AuthTokenProvider = async () => null;
let onUnauthorized: UnauthorizedHandler = () => {};

export function configureApiClient(options: {
  getAuthToken?: AuthTokenProvider;
  onUnauthorized?: UnauthorizedHandler;
}): void {
  if (options.getAuthToken) getAuthToken = options.getAuthToken;
  if (options.onUnauthorized) onUnauthorized = options.onUnauthorized;
}

export interface RequestOptions<T> {
  method?: "GET" | "POST" | "PATCH" | "PUT" | "DELETE";
  body?: unknown;
  query?: Record<string, string | number | undefined | null>;
  /** Optional runtime validation for external data. */
  schema?: z.ZodType<T>;
  signal?: AbortSignal;
  timeoutMs?: number;
  headers?: Record<string, string>;
}

function buildUrl(
  path: string,
  query?: RequestOptions<unknown>["query"],
): string {
  const url = `${apiBaseUrl}${path.startsWith("/") ? path : `/${path}`}`;
  if (!query) return url;
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value === undefined || value === null || value === "") continue;
    params.set(key, String(value));
  }
  const qs = params.toString();
  return qs ? `${url}?${qs}` : url;
}

export async function apiRequest<T>(
  path: string,
  options: RequestOptions<T> = {},
): Promise<T> {
  const { method = "GET", body, query, schema, timeoutMs = 30_000 } = options;

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  if (options.signal) {
    if (options.signal.aborted) controller.abort();
    else
      options.signal.addEventListener("abort", () => controller.abort(), {
        once: true,
      });
  }

  // Session refresh failure surfaces as unauthorized, not provider detail.
  const token = await getAuthToken().catch(() => null);

  const requestId =
    typeof crypto !== "undefined" && "randomUUID" in crypto
      ? crypto.randomUUID()
      : `req-${Date.now()}`;

  try {
    const response = await fetch(buildUrl(path, query), {
      method,
      headers: {
        Accept: "application/json",
        "X-Request-ID": requestId,
        ...(body !== undefined ? { "Content-Type": "application/json" } : {}),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...options.headers,
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    });

    if (response.status === 401) {
      onUnauthorized();
      throw new ApiError({
        status: 401,
        code: "unauthorized",
        message: "Your session has expired. Please sign in again.",
      });
    }

    if (response.status === 204) {
      return undefined as T;
    }

    const contentType = response.headers.get("content-type") ?? "";
    const payload: unknown = contentType.includes("application/json")
      ? await response.json().catch(() => null)
      : await response.text().catch(() => null);

    if (!response.ok) {
      throw parseApiErrorBody(payload, response.status);
    }

    if (schema) {
      const parsed = schema.safeParse(payload);
      if (!parsed.success) {
        throw new ApiError({
          status: response.status,
          code: "invalid_response",
          message: "The server returned an unexpected response shape.",
          details: { issues: parsed.error.issues.length },
        });
      }
      return parsed.data;
    }

    return payload as T;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new ApiError({
        status: 0,
        code: "timeout",
        message: "The request timed out. Check your connection and retry.",
      });
    }
    throw new ApiError({
      status: 0,
      code: "network_error",
      message: "Unable to reach Taskflow. Check your connection and retry.",
    });
  } finally {
    clearTimeout(timer);
  }
}
