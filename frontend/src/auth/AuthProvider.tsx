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

import { configureApiClient } from "@/api/client";

import { configureAmplify, isCognitoConfigured } from "./amplify";
import {
  getAccessToken,
  getSession,
  refreshSession,
  signIn as serviceSignIn,
  signOut as serviceSignOut,
  confirmMfa as serviceConfirmMfa,
  confirmNewPassword as serviceConfirmNewPassword,
  type AuthUser,
  type SignInResult,
} from "./authService";

export type AuthStatus =
  "loading" | "authenticated" | "unauthenticated" | "error";

export interface AuthContextValue {
  status: AuthStatus;
  user: AuthUser | null;
  /** Last session-level error (not form validation). */
  error: string | null;
  isConfigured: boolean;
  signIn: (username: string, password: string) => Promise<SignInResult>;
  confirmMfa: (code: string) => Promise<SignInResult>;
  confirmNewPassword: (password: string) => Promise<SignInResult>;
  signOut: () => Promise<void>;
  /** Re-check session; clears transient errors. */
  retry: () => Promise<void>;
  /** Called when an API request receives 401. */
  handleUnauthorized: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>("loading");
  const [user, setUser] = useState<AuthUser | null>(null);
  const [error, setError] = useState<string | null>(null);
  const isConfigured = isCognitoConfigured();
  const refreshAttempted = useRef(false);

  const checkSession = useCallback(async () => {
    try {
      const sessionUser = await getSession();
      setUser(sessionUser);
      setStatus(sessionUser ? "authenticated" : "unauthenticated");
      setError(null);
    } catch (err) {
      setUser(null);
      setStatus("error");
      setError(
        err instanceof Error ? err.message : "Unable to verify your session.",
      );
    }
  }, []);

  useEffect(() => {
    configureAmplify();
    let cancelled = false;
    void Promise.resolve().then(async () => {
      if (cancelled) return;
      await checkSession();
    });
    return () => {
      cancelled = true;
    };
  }, [checkSession]);

  const handleUnauthorized = useCallback(() => {
    // One silent refresh attempt per expiry; otherwise return to login.
    if (!refreshAttempted.current) {
      refreshAttempted.current = true;
      void refreshSession().then((ok) => {
        if (ok) void checkSession();
        else {
          setUser(null);
          setStatus("unauthenticated");
          setError("Your session has expired. Please sign in again.");
        }
        refreshAttempted.current = false;
      });
    } else {
      setUser(null);
      setStatus("unauthenticated");
      setError("Your session has expired. Please sign in again.");
    }
  }, [checkSession]);

  useEffect(() => {
    configureApiClient({
      getAuthToken: () => getAccessToken(),
      onUnauthorized: handleUnauthorized,
    });
  }, [handleUnauthorized]);

  const signIn = useCallback(
    async (username: string, password: string): Promise<SignInResult> => {
      const result = await serviceSignIn(username, password);
      if (result.outcome === "signed_in") {
        await checkSession();
        refreshAttempted.current = false;
      }
      return result;
    },
    [checkSession],
  );

  const confirmMfa = useCallback(
    async (code: string): Promise<SignInResult> => {
      const result = await serviceConfirmMfa(code);
      if (result.outcome === "signed_in") {
        await checkSession();
        refreshAttempted.current = false;
      }
      return result;
    },
    [checkSession],
  );

  const confirmNewPassword = useCallback(
    async (password: string): Promise<SignInResult> => {
      const result = await serviceConfirmNewPassword(password);
      if (result.outcome === "signed_in") {
        await checkSession();
        refreshAttempted.current = false;
      }
      return result;
    },
    [checkSession],
  );

  const signOut = useCallback(async () => {
    await serviceSignOut();
    setUser(null);
    setStatus("unauthenticated");
    setError(null);
  }, []);

  const retry = useCallback(async () => {
    setStatus("loading");
    setError(null);
    await checkSession();
  }, [checkSession]);

  const value = useMemo<AuthContextValue>(
    () => ({
      status,
      user,
      error,
      isConfigured,
      signIn,
      confirmMfa,
      confirmNewPassword,
      signOut,
      retry,
      handleUnauthorized,
    }),
    [
      status,
      user,
      error,
      isConfigured,
      signIn,
      confirmMfa,
      confirmNewPassword,
      signOut,
      retry,
      handleUnauthorized,
    ],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}

export type { AuthUser } from "./authService";
