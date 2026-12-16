"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import {
  AnytimeApiClient,
  ApiClientError,
  createApiClient,
  createBrowserTokenStorage,
  type StoredTokens,
} from "@anytime/api-client";
import type {
  LoginRequest,
  RegisterRequest,
  UpdateProfileRequest,
  UserRole,
  UserSummary,
} from "@anytime/shared-types";

export interface AuthContextValue {
  user: UserSummary | null;
  isLoading: boolean;
  error: string | null;
  client: AnytimeApiClient;
  clearError: () => void;
  login: (payload: LoginRequest) => Promise<void>;
  register: (payload: RegisterRequest) => Promise<void>;
  logout: (allSessions?: boolean) => Promise<void>;
  refreshUser: () => Promise<void>;
  updateProfile: (payload: UpdateProfileRequest) => Promise<void>;
  switchRole: (targetRole: UserRole) => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export interface AuthProviderProps {
  apiBaseUrl: string;
  storageKey: string;
  children: ReactNode;
}

export function AuthProvider({
  apiBaseUrl,
  storageKey,
  children,
}: AuthProviderProps) {
  const storage = useMemo(
    () => createBrowserTokenStorage(storageKey),
    [storageKey],
  );
  const tokensRef = useRef<StoredTokens | null>(null);
  const [user, setUser] = useState<UserSummary | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const applyTokens = useCallback(
    (next: StoredTokens | null) => {
      tokensRef.current = next;
      if (next) {
        storage.save(next);
      } else {
        storage.clear();
      }
    },
    [storage],
  );

  const client = useMemo(
    () =>
      createApiClient({
        baseUrl: apiBaseUrl,
        getAuthToken: () => tokensRef.current?.accessToken ?? null,
        getRefreshToken: () => tokensRef.current?.refreshToken ?? null,
        onTokensRefreshed: (next) => applyTokens(next),
      }),
    [apiBaseUrl, applyTokens],
  );

  const hydrateSession = useCallback(async () => {
    setIsLoading(true);
    const saved = storage.load();
    if (!saved) {
      tokensRef.current = null;
      setUser(null);
      setIsLoading(false);
      return;
    }

    tokensRef.current = saved;
    try {
      const me = await client.getMe();
      setUser(me);
    } catch (err) {
      if (err instanceof ApiClientError && err.status === 401) {
        try {
          const refreshed = await client.refresh(saved.refreshToken);
          applyTokens({
            accessToken: refreshed.tokens.access_token,
            refreshToken: refreshed.tokens.refresh_token,
          });
          setUser(refreshed.user);
        } catch {
          applyTokens(null);
          setUser(null);
        }
      } else {
        applyTokens(null);
        setUser(null);
      }
    } finally {
      setIsLoading(false);
    }
  }, [applyTokens, client, storage]);

  useEffect(() => {
    void hydrateSession();
  }, [hydrateSession]);

  const login = useCallback(
    async (payload: LoginRequest) => {
      setError(null);
      try {
        const res = await client.login(payload);
        applyTokens({
          accessToken: res.tokens.access_token,
          refreshToken: res.tokens.refresh_token,
        });
        setUser(res.user);
      } catch (err) {
        const message =
          err instanceof Error ? err.message : "Failed to sign in.";
        setError(message);
        throw err;
      }
    },
    [applyTokens, client],
  );

  const register = useCallback(
    async (payload: RegisterRequest) => {
      setError(null);
      try {
        const res = await client.register(payload);
        applyTokens({
          accessToken: res.tokens.access_token,
          refreshToken: res.tokens.refresh_token,
        });
        setUser(res.user);
      } catch (err) {
        const message =
          err instanceof Error ? err.message : "Failed to register account.";
        setError(message);
        throw err;
      }
    },
    [applyTokens, client],
  );

  const logout = useCallback(
    async (allSessions = false) => {
      try {
        if (tokensRef.current) {
          await client.logout(allSessions);
        }
      } catch {
        // Clear client session state even if server session already expired.
      } finally {
        applyTokens(null);
        setUser(null);
        setError(null);
      }
    },
    [applyTokens, client],
  );

  const refreshUser = useCallback(async () => {
    if (!tokensRef.current) return;
    const me = await client.getMe();
    setUser(me);
  }, [client]);

  const updateProfile = useCallback(
    async (payload: UpdateProfileRequest) => {
      setError(null);
      const updated = await client.updateMe(payload);
      setUser(updated);
    },
    [client],
  );

  const switchRole = useCallback(
    async (targetRole: UserRole) => {
      setError(null);
      const switched = await client.switchRole(targetRole);
      if (tokensRef.current) {
        applyTokens({
          accessToken: switched.tokens.access_token,
          refreshToken: tokensRef.current.refreshToken,
        });
      }
      setUser(switched.user);
    },
    [applyTokens, client],
  );

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      isLoading,
      error,
      client,
      clearError: () => setError(null),
      login,
      register,
      logout,
      refreshUser,
      updateProfile,
      switchRole,
    }),
    [
      user,
      isLoading,
      error,
      client,
      login,
      register,
      logout,
      refreshUser,
      updateProfile,
      switchRole,
    ],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside an AuthProvider.");
  }
  return ctx;
}
