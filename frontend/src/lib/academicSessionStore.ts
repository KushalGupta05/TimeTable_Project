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
    window.localStorage.removeItem(STORAGE_KEY);
    return;
  }
  window.localStorage.setItem(STORAGE_KEY, sessionId);
}
