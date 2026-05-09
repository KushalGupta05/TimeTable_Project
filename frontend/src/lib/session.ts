import type { TokenPair } from "../types";

const STORAGE_KEY = "nep-admin-session";

export function loadSession(): TokenPair | null {
  const raw = window.localStorage.getItem(STORAGE_KEY);
  if (!raw) {
    return null;
  }
  try {
    return JSON.parse(raw) as TokenPair;
  } catch {
    return null;
  }
}

export function saveSession(session: TokenPair): void {
  window.localStorage.setItem(STORAGE_KEY, JSON.stringify(session));
}

export function clearSession(): void {
  window.localStorage.removeItem(STORAGE_KEY);
}

export function getAccessToken(): string | null {
  return loadSession()?.access_token ?? null;
}

export async function refreshSession(apiRoot = "/api/v1"): Promise<TokenPair | null> {
  const current = loadSession();
  if (!current?.refresh_token) {
    return null;
  }

  const response = await fetch(`${apiRoot}/auth/refresh`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ refresh_token: current.refresh_token }),
  });

  if (!response.ok) {
    clearSession();
    return null;
  }

  const next = (await response.json()) as TokenPair;
  saveSession(next);
  return next;
}
