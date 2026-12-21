"use client";

// Who is signed in, for every page. The page asks the backend (/auth/me): the session cookie
// is httpOnly, so JavaScript can't read it, and the server is the only one that knows if it
// is still valid.

import { createContext, useCallback, useContext, useEffect, useState } from "react";

import { api, ApiError, SIGNED_OUT_EVENT } from "@/lib/api";
import type { User } from "@/lib/types";

type Auth = {
  user: User | null;
  loading: boolean;
  /** Set when a session ended while the page was open: "session_expired" or "not_signed_in". */
  endedReason: string;
  setUser: (user: User | null) => void;
  signOut: () => Promise<void>;
};

const AuthContext = createContext<Auth | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [endedReason, setEndedReason] = useState("");

  useEffect(() => {
    api<User>("/auth/me")
      .then(setUser)
      .catch((error) => {
        if (!(error instanceof ApiError && error.status === 401)) console.warn(error);
        setUser(null);
      })
      .finally(() => setLoading(false));
  }, []);

  // Any request that finds the session gone signs the page out, so it asks to sign in again
  // instead of showing errors (RequireAuth explains why).
  useEffect(() => {
    const ended = (event: Event) => {
      setUser(null);
      setEndedReason((event as CustomEvent<string>).detail ?? "");
    };
    window.addEventListener(SIGNED_OUT_EVENT, ended);
    return () => window.removeEventListener(SIGNED_OUT_EVENT, ended);
  }, []);

  const signOut = useCallback(async () => {
    await api("/auth/logout", { method: "POST" });
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider value={{ user, loading, endedReason, setUser, signOut }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): Auth {
  const auth = useContext(AuthContext);
  if (!auth) throw new Error("useAuth needs an AuthProvider");
  return auth;
}
