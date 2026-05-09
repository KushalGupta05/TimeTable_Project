import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type PropsWithChildren,
} from "react";

import { useAuth } from "./auth";
import { apiJson } from "./lib/api";
import {
  loadStoredAcademicSessionId,
  saveStoredAcademicSessionId,
} from "./lib/academicSessionStore";
import type { AcademicSession } from "./types";

interface WorkspaceContextValue {
  loading: boolean;
  sessions: AcademicSession[];
  currentSession: AcademicSession | null;
  currentSessionId: string | null;
  selectSession: (sessionId: string) => void;
  refreshSessions: () => Promise<void>;
}

const WorkspaceContext = createContext<WorkspaceContextValue | null>(null);

export function getStoredAcademicSessionId(): string | null {
  return loadStoredAcademicSessionId();
}

export function WorkspaceProvider({ children }: PropsWithChildren) {
  const { state } = useAuth();
  const [loading, setLoading] = useState(true);
  const [sessions, setSessions] = useState<AcademicSession[]>([]);
  const [currentSessionId, setCurrentSessionId] = useState<string | null>(loadStoredAcademicSessionId());

  const refreshSessions = useCallback(async () => {
    if (state !== "authed") {
      setSessions([]);
      setCurrentSessionId(null);
      saveStoredAcademicSessionId(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const nextSessions = await apiJson<AcademicSession[]>("/sessions");
      setSessions(nextSessions);
      const preferred =
        nextSessions.find((session) => session.id === loadStoredAcademicSessionId()) ??
        nextSessions.find((session) => session.is_active) ??
        nextSessions[0] ??
        null;
      setCurrentSessionId(preferred?.id ?? null);
      saveStoredAcademicSessionId(preferred?.id ?? null);
    } finally {
      setLoading(false);
    }
  }, [state]);

  useEffect(() => {
    void refreshSessions();
  }, [refreshSessions]);

  const selectSession = useCallback((sessionId: string) => {
    setCurrentSessionId(sessionId);
    saveStoredAcademicSessionId(sessionId);
  }, []);

  const currentSession = useMemo(
    () => sessions.find((session) => session.id === currentSessionId) ?? null,
    [sessions, currentSessionId],
  );

  const value = useMemo<WorkspaceContextValue>(
    () => ({
      loading,
      sessions,
      currentSession,
      currentSessionId,
      selectSession,
      refreshSessions,
    }),
    [loading, sessions, currentSession, currentSessionId, selectSession, refreshSessions],
  );

  return <WorkspaceContext.Provider value={value}>{children}</WorkspaceContext.Provider>;
}

export function useWorkspace() {
  const context = useContext(WorkspaceContext);
  if (!context) {
    throw new Error("useWorkspace must be used inside WorkspaceProvider");
  }
  return context;
}
