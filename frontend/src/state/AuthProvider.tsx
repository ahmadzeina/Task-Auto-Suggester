import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { api, errorMessage, setAuthToken } from "../api/client";
import type { Token, UserCreate, UserOut } from "../types";

export interface AuthContextValue {
  user: UserOut | null;
  token: string | null;
  isLoading: boolean;
  error: string | null;
  login: (credentials: UserCreate) => Promise<void>;
  register: (credentials: UserCreate) => Promise<void>;
  logout: () => void;
  clearError: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserOut | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const storedToken = localStorage.getItem("tas_token");
    if (storedToken) {
      setToken(storedToken);
      api
        .me()
        .then((u) => {
          setUser(u);
        })
        .catch(() => {
          // Token invalid or expired; clear it
          logout();
        })
        .finally(() => setIsLoading(false));
    } else {
      setIsLoading(false);
    }
  }, []);

  const login = useCallback(
    async (credentials: UserCreate) => {
      setIsLoading(true);
      setError(null);
      try {
        const tokenResponse: Token = await api.login(credentials);
        setAuthToken(tokenResponse.access_token);
        setToken(tokenResponse.access_token);
        localStorage.setItem("tas_token", tokenResponse.access_token);
        const u: UserOut = await api.me();
        setUser(u);
      } catch (cause) {
        setError(errorMessage(cause));
        throw cause;
      } finally {
        setIsLoading(false);
      }
    },
    [],
  );

  const register = useCallback(
    async (credentials: UserCreate) => {
      setIsLoading(true);
      setError(null);
      try {
        await api.register(credentials);
        // Auto-login after registration
        await login(credentials);
      } catch (cause) {
        setError(errorMessage(cause));
        throw cause;
      } finally {
        setIsLoading(false);
      }
    },
    [login],
  );

  const logout = useCallback(() => {
    setUser(null);
    setToken(null);
    localStorage.removeItem("tas_token");
  }, []);

  const clearError = useCallback(() => {
    setError(null);
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({ user, token, isLoading, error, login, register, logout, clearError }),
    [user, token, isLoading, error, login, register, logout, clearError],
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