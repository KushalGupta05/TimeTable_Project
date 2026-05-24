import { clearSession, loadSession, refreshSession, saveSession } from "./session";
import type { TokenPair } from "../types";
import { loadStoredAcademicSessionId } from "./academicSessionStore";

export class ApiError extends Error {
  status: number;
  detail: unknown;

  constructor(status: number, detail: unknown) {
    super(typeof detail === "string" ? detail : `Request failed with status ${status}`);
    this.status = status;
    this.detail = detail;
  }
}

export function apiRoot(): string {
  return (
    (import.meta.env.VITE_API_ROOT as string | undefined) ??
    (import.meta.env.VITE_API_URL as string | undefined) ??
    "/api/v1"
  );
}

export async function apiJson<T>(
  path: string,
  init: RequestInit = {},
  retry = true,
): Promise<T> {
  const response = await apiRequest(path, init, retry);
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export async function apiBlob(
  path: string,
  init: RequestInit = {},
  retry = true,
): Promise<Blob> {
  const response = await apiRequest(path, init, retry);
  return await response.blob();
}

export async function loginRequest(email: string, password: string): Promise<TokenPair> {
  const response = await fetch(`${apiRoot()}/auth/login`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ email, password }),
  });

  if (!response.ok) {
    throw await toApiError(response);
  }

  const tokens = (await response.json()) as TokenPair;
  saveSession(tokens);
  return tokens;
}

async function apiRequest(path: string, init: RequestInit, retry: boolean): Promise<Response> {
  const headers = new Headers(init.headers ?? {});
  const session = loadSession();

  if (session?.access_token) {
    headers.set("Authorization", `Bearer ${session.access_token}`);
  }

  const academicSessionId = loadStoredAcademicSessionId();
  if (academicSessionId) {
    headers.set("X-Academic-Session", academicSessionId);
  }

  const isJsonBody =
    init.body !== undefined && !(init.body instanceof FormData) && !headers.has("Content-Type");
  if (isJsonBody) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(`${apiRoot()}${path}`, {
    ...init,
    headers,
  });

  if (response.status === 401 && retry && path !== "/auth/login" && path !== "/auth/refresh") {
    const refreshed = await refreshSession(apiRoot());
    if (refreshed) {
      return apiRequest(path, init, false);
    }
    clearSession("expired");
  }

  if (!response.ok) {
    if (response.status === 401) {
      // The old implementation surfaced the raw API message, which made an expired session look
      // like a broken job route. Translate it once here so every screen gets the same recovery cue.
      throw new ApiError(401, "Your sign-in session is missing or expired. Please sign in again.");
    }
    throw await toApiError(response);
  }

  return response;
}

async function toApiError(response: Response): Promise<ApiError> {
  try {
    const detail = await response.json();
    return new ApiError(response.status, detail?.detail ?? detail);
  } catch {
    return new ApiError(response.status, await response.text());
  }
}
