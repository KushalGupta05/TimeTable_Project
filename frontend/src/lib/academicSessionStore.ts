const STORAGE_KEY = "nep-academic-session-id";

export function loadStoredAcademicSessionId(): string | null {
  if (typeof window === "undefined") {
    return null;
  }
  return window.localStorage.getItem(STORAGE_KEY);
}

export function saveStoredAcademicSessionId(sessionId: string | null): void {
  if (typeof window === "undefined") {
    return;
  }
  if (!sessionId) {
    clearStoredAcademicSessionId();
    return;
  }
  window.localStorage.setItem(STORAGE_KEY, sessionId);
}

export function clearStoredAcademicSessionId(): void {
  if (typeof window === "undefined") {
    return;
  }
  window.localStorage.removeItem(STORAGE_KEY);
}
