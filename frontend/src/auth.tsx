import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type PropsWithChildren,
} from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Navigate, Outlet, useLocation } from "react-router-dom";

import { apiJson, loginRequest } from "./lib/api";
import { clearSession, loadSession, subscribeSession } from "./lib/session";
import type { User } from "./types";

type AuthState = "loading" | "guest" | "authed";

interface AuthContextValue {
  state: AuthState;
  user: User | null;
  login: (email: string, password: string) => Promise<User>;
  logout: () => void;
  refreshUser: () => Promise<User>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: PropsWithChildren) {
  const queryClient = useQueryClient();
  const [state, setState] = useState<AuthState>("loading");
  const [user, setUser] = useState<User | null>(null);

  const refreshUser = useCallback(async () => {
    try {
      const nextUser = await apiJson<User>("/auth/me");
      setUser(nextUser);
      setState("authed");
      return nextUser;
    } catch (error) {
      if (loadSession()) {
        clearSession("invalid");
      }
      setUser(null);
      setState("guest");
      throw error instanceof Error ? error : new Error("Authentication required");
    }
  }, []);

  useEffect(() => {
    if (!loadSession()) {
      setState("guest");
      return;
    }
    void refreshUser();
  }, [refreshUser]);

  useEffect(
    () =>
      subscribeSession((session) => {
        if (!session) {
          queryClient.clear();
          setUser(null);
          setState("guest");
          return;
        }
        void refreshUser();
      }),
    [refreshUser, queryClient],
  );

  const login = useCallback(async (email: string, password: string) => {
    queryClient.clear();
    await loginRequest(email, password);
    return await refreshUser();
  }, [refreshUser, queryClient]);

  const logout = useCallback(() => {
    clearSession("manual");
    setUser(null);
    setState("guest");
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      state,
      user,
      login,
      logout,
      refreshUser,
    }),
    [state, user, login, logout, refreshUser],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return context;
}

export function RequireAdmin() {
  const { state, user } = useAuth();
  const location = useLocation();

  if (state === "loading") {
    return <div className="screen-loader">Preparing the admin workspace...</div>;
  }

  if (state !== "authed" || !user) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }

  if (!["COLLEGE_ADMIN", "SUPER_ADMIN"].includes(user.role)) {
    return <Navigate to="/login" replace />;
  }

  return <Outlet />;
}

export function RequireTeacher() {
  const { state, user } = useAuth();
  const location = useLocation();

  if (state === "loading") {
    return <div className="screen-loader">Preparing the faculty workspace...</div>;
  }

  if (state !== "authed" || !user) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }

  if (user.role !== "FACULTY") {
    return <Navigate to="/login" replace />;
  }

  return <Outlet />;
}
