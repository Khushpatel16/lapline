import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { api, ApiError, setCsrfToken } from "../api/client";
import type { User } from "../api/types";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  error: string | null;
  login: (email: string, password: string) => Promise<User>;
  register: (displayName: string, email: string, password: string) => Promise<User>;
  logout: () => Promise<void>;
  updateProfile: (displayName: string, favoriteDriver: string | null) => Promise<User>;
  refresh: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    try {
      const auth = await api.me();
      setCsrfToken(auth.csrf_token);
      setUser(auth.user);
      setError(null);
    } catch (reason) {
      setCsrfToken(null);
      setUser(null);
      if (!(reason instanceof ApiError && reason.status === 401)) {
        setError(reason instanceof Error ? reason.message : "Could not restore your session.");
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const login = useCallback(async (email: string, password: string) => {
    const auth = await api.login({ email, password });
    setCsrfToken(auth.csrf_token);
    setUser(auth.user);
    setError(null);
    return auth.user;
  }, []);

  const register = useCallback(
    async (displayName: string, email: string, password: string) => {
      const auth = await api.register({
        display_name: displayName,
        email,
        password,
      });
      setCsrfToken(auth.csrf_token);
      setUser(auth.user);
      setError(null);
      return auth.user;
    },
    [],
  );

  const logout = useCallback(async () => {
    await api.logout();
    setCsrfToken(null);
    setUser(null);
  }, []);

  const updateProfile = useCallback(
    async (displayName: string, favoriteDriver: string | null) => {
      const next = await api.updateProfile({
        display_name: displayName,
        favorite_driver: favoriteDriver,
      });
      setUser(next);
      return next;
    },
    [],
  );

  const value = useMemo(
    () => ({ user, loading, error, login, register, logout, updateProfile, refresh }),
    [user, loading, error, login, register, logout, updateProfile, refresh],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used within AuthProvider");
  return context;
}
