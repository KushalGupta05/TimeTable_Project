import type { TokenPair } from "../types";
import { clearStoredAcademicSessionId } from "./academicSessionStore";

const STORAGE_KEY = "nep-admin-session";
const NOTICE_KEY = "nep-auth-notice";

type SessionClearReason = "manual" | "expired" | "invalid";
type SessionListener = (session: TokenPair | null, reason: "saved" | SessionClearReason) => void;

const listeners = new Set<SessionListener>();

function notifySessionListeners(
  session: TokenPair | null,
  reason: "saved" | SessionClearReason,
): void {
  for (const listener of listeners) {
    listener(session, reason);
  }
}

function saveSessionNotice(message: string | null): void {
  if (typeof window === "undefined") {
    return;
  }
  if (!message) {
    window.sessionStorage.removeItem(NOTICE_KEY);
    return;
  }
  window.sessionStorage.setItem(NOTICE_KEY, message);
}

export function loadSession(): TokenPair | null {
  if (typeof window === "undefined") {
    return null;
  }
  const raw = window.localStorage.getItem(STORAGE_KEY);
  if (!raw) {
    return null;
  }
  try {
    return JSON.parse(raw) as TokenPair;
  } catch {
    window.localStorage.removeItem(STORAGE_KEY);
    return null;
  }
}

export function saveSession(session: TokenPair): void {
  if (typeof window === "undefined") {
    return;
  }
  window.localStorage.setItem(STORAGE_KEY, JSON.stringify(session));
  saveSessionNotice(null);
  notifySessionListeners(session, "saved");
}

export function clearSession(reason: SessionClearReason = "manual"): void {
  if (typeof window === "undefined") {
    return;
  }
  window.localStorage.removeItem(STORAGE_KEY);
  clearStoredAcademicSessionId();
  // Clearing the academic session alongside auth avoids reusing a stale session/job pairing
  // after a refresh-token failure or a hard logout.
  saveSessionNotice(
    reason === "manual"
      ? null
      : "Your sign-in session expired or became invalid. Please sign in again.",
  );
  notifySessionListeners(null, reason);
}

export function getAccessToken(): string | null {
  return loadSession()?.access_token ?? null;
}

export function consumeSessionNotice(): string | null {
  if (typeof window === "undefined") {
    return null;
  }
  const notice = window.sessionStorage.getItem(NOTICE_KEY);
  if (!notice) {
    return null;
  }
  window.sessionStorage.removeItem(NOTICE_KEY);
  return notice;
}

export function subscribeSession(listener: SessionListener): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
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
    clearSession("expired");
    return null;
  }

  const next = (await response.json()) as TokenPair;
  saveSession(next);
  return next;
}
