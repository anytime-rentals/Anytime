import type { ApiErrorPayload, HealthResponse } from "@anytime/shared-types";

export class ApiClientError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details?: Record<string, unknown>;

  constructor(status: number, payload: ApiErrorPayload) {
    super(payload.message);
    this.name = "ApiClientError";
    this.status = status;
    this.code = payload.code;
    this.details = payload.details;
  }
}

export interface ApiClientConfig {
  baseUrl: string;
  getAuthToken?: () => string | null | undefined;
}

export class AnytimeApiClient {
  private readonly baseUrl: string;
  private readonly getAuthToken?: () => string | null | undefined;

  constructor(config: ApiClientConfig) {
    this.baseUrl = config.baseUrl.replace(/\/+$/, "");
    this.getAuthToken = config.getAuthToken;
  }

  async request<T>(path: string, init: RequestInit = {}): Promise<T> {
    const headers = new Headers(init.headers);
    if (!headers.has("Content-Type") && init.body) {
      headers.set("Content-Type", "application/json");
    }

    const token = this.getAuthToken?.();
    if (token && !headers.has("Authorization")) {
      headers.set("Authorization", `Bearer ${token}`);
    }

    const normalizedPath = path.startsWith("/") ? path : `/${path}`;
    const response = await fetch(`${this.baseUrl}${normalizedPath}`, {
      ...init,
      headers,
    });

    if (!response.ok) {
      let payload: ApiErrorPayload = {
        code: "HTTP_ERROR",
        message: `Request failed with status ${response.status}`,
      };
      try {
        const body = (await response.json()) as Partial<ApiErrorPayload> & {
          detail?: string;
        };
        payload = {
          code: body.code ?? "HTTP_ERROR",
          message: body.message ?? body.detail ?? payload.message,
          details: body.details,
        };
      } catch {
        // Keep fallback error payload when response body is not JSON.
      }
      throw new ApiClientError(response.status, payload);
    }

    return (await response.json()) as T;
  }

  getHealth(): Promise<HealthResponse> {
    return this.request<HealthResponse>("/health", { method: "GET" });
  }
}

export function createApiClient(config: ApiClientConfig): AnytimeApiClient {
  return new AnytimeApiClient(config);
}
