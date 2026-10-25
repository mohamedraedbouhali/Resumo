import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, ApiError, UNAUTHORIZED_EVENT } from "../lib/api";
import type { User } from "../lib/types";

interface AuthState {
  user: User | null;
  loading: boolean;
  /** Why the session could not be checked (server or database down), if that happened. */
  problem: string | null;
  signIn: (email: string, password: string) => Promise<void>;
  signUp: (name: string, email: string, password: string) => Promise<void>;
  signOut: () => Promise<void>;
  /** Replace the user after an account change (name, picture). */
  updateUser: (user: User) => void;
  /** Ask the server again (after it was restarted). */
  recheck: () => Promise<void>;
}

const Ctx = createContext<AuthState | null>(null);

export function useAuth(): AuthState {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useAuth outside AuthProvider");
  return ctx;
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [problem, setProblem] = useState<string | null>(null);

  const recheck = useCallback(async () => {
    try {
      const r = await api.me();
      setUser(r.user);
      setProblem(null);
    } catch (e) {
      setUser(null);
      setProblem((e as ApiError).status === 401 ? null : (e as Error).message); // 401 = simply not signed in
    }
  }, []);

  useEffect(() => {
    recheck().finally(() => setLoading(false));
    const expired = () => setUser(null);
    window.addEventListener(UNAUTHORIZED_EVENT, expired);
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, expired);
  }, [recheck]);

  const signIn = useCallback(async (email: string, password: string) => {
    const r = await api.signIn(email, password);
    setProblem(null);
    setUser(r.user);
  }, []);
  const signUp = useCallback(async (name: string, email: string, password: string) => {
    const r = await api.signUp(name, email, password);
    setProblem(null);
    setUser(r.user);
  }, []);
  const signOut = useCallback(async () => {
    await api.signOut().catch(() => null);
    setUser(null);
  }, []);

  return <Ctx.Provider value={{ user, loading, problem, signIn, signUp, signOut, recheck, updateUser: setUser }}>{children}</Ctx.Provider>;
}
