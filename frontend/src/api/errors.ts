import type { ApiErrorBody, ConflictDetail } from "./contracts";

/** Safe, typed API error. Never carries tokens, secrets, or raw payloads. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId?: string;
  readonly details: Record<string, unknown>;
  readonly conflict: ConflictDetail | null;

  constructor(params: {
    status: number;
    code: string;
    message: string;
    requestId?: string;
    details?: Record<string, unknown>;
  }) {
    super(params.message);
    this.name = "ApiError";
    this.status = params.status;
    this.code = params.code;
    this.requestId = params.requestId;
    this.details = params.details ?? {};
    this.conflict =
      params.status === 409 ? ((params.details ?? {}) as ConflictDetail) : null;
  }

  get isUnauthorized(): boolean {
    return this.status === 401;
  }

  get isForbidden(): boolean {
    return this.status === 403;
  }

  get isConflict(): boolean {
    return this.status === 409;
  }

  get isRetryable(): boolean {
    return (
      this.status === 429 || this.status >= 500 || this.code === "network_error"
    );
  }
}

export function isApiError(error: unknown): error is ApiError {
  return error instanceof ApiError;
}

export function apiErrorMessage(error: unknown): string {
  if (isApiError(error)) return error.message;
  if (error instanceof Error) return error.message;
  return "Something went wrong. Please try again.";
}

export function parseApiErrorBody(body: unknown, status: number): ApiError {
  if (body && typeof body === "object" && "error" in body) {
    const err = (body as ApiErrorBody).error;
    if (err && typeof err.message === "string") {
      return new ApiError({
        status,
        code: typeof err.code === "string" ? err.code : "unknown_error",
        message: err.message,
        requestId: err.request_id,
        details: err.details,
      });
    }
  }
  if (body && typeof body === "object" && "detail" in body) {
    const detail = (body as { detail?: unknown }).detail;
    if (typeof detail === "string" && detail.trim()) {
      return new ApiError({
        status,
        code: status >= 500 ? "server_error" : "request_failed",
        message: detail,
      });
    }
  }
  return new ApiError({
    status,
    code: "unknown_error",
    message: "The request failed. Please try again.",
  });
}
