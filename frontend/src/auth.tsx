import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, TOKEN_KEY, UNAUTHORIZED_EVENT } from "./api";
import type { Me } from "./types";

interface AuthValue {
  user: Me | null;
  loading: boolean;
  sessionNotice: string | null;
  clearSessionNotice: () => void;
  login: (token: string) => Promise<Me>;
  logout: () => void;
  refresh: () => Promise<Me | null>;
}

const AuthContext = createContext<AuthValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<Me | null>(null);
  const [loading, setLoading] = useState(true);
  const [sessionNotice, setSessionNotice] = useState<string | null>(null);

  const clearSessionNotice = useCallback(() => setSessionNotice(null), []);

  const refresh = useCallback(async () => {
    if (!localStorage.getItem(TOKEN_KEY)) {
      setUser(null);
      return null;
    }
    const me = (await api.get<Me>("/auth/me")).data;
    setUser(me);
    return me;
  }, []);

  const login = useCallback(async (token: string) => {
    localStorage.setItem(TOKEN_KEY, token);
    const me = (await api.get<Me>("/auth/me")).data;
    setSessionNotice(null);
    setUser(me);
    return me;
  }, []);

  const logout = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY);
    setSessionNotice(null);
    setUser(null);
  }, []);

  useEffect(() => {
    const onUnauthorized = () => {
      localStorage.removeItem(TOKEN_KEY);
      setUser(null);
      setSessionNotice("Your session expired or the server restarted. Please sign in again.");
    };
    const onStorage = (e: StorageEvent) => {
      if (e.key === TOKEN_KEY && !e.newValue) {
        setUser(null);
      }
    };
    window.addEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
    window.addEventListener("storage", onStorage);
    return () => {
      window.removeEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
      window.removeEventListener("storage", onStorage);
    };
  }, []);

  useEffect(() => {
    if (!localStorage.getItem(TOKEN_KEY)) {
      setLoading(false);
      return;
    }
    api
      .get<Me>("/auth/me")
      .then((r) => setUser(r.data))
      .catch(() => localStorage.removeItem(TOKEN_KEY))
      .finally(() => setLoading(false));
  }, []);

  // Silently extend active sessions every 30 minutes while open
  useEffect(() => {
    if (!user) return;
    const id = window.setInterval(() => {
      if (!localStorage.getItem(TOKEN_KEY) || document.visibilityState === "hidden") return;
      api
        .post<{ access_token: string }>("/auth/refresh")
        .then((r) => localStorage.setItem(TOKEN_KEY, r.data.access_token))
        .catch(() => undefined);
    }, 30 * 60 * 1000);
    return () => window.clearInterval(id);
  }, [user]);

  const value = useMemo(
    () => ({ user, loading, sessionNotice, clearSessionNotice, login, logout, refresh }),
    [user, loading, sessionNotice, clearSessionNotice, login, logout, refresh],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}

export function useOptionalAuth(): AuthValue | null {
  return useContext(AuthContext);
}
