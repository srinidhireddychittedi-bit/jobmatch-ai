"use client";

// Sign-in and account creation share one form. The answer sets an httpOnly cookie; the page
// only learns who signed in, never the token.

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { useAuth } from "@/components/AuthProvider";
import { api, ApiError } from "@/lib/api";
import type { User } from "@/lib/types";

/** Where to go after signing in: only a path on this site, never another website. */
export function nextPath(search: string): string {
  const next = new URLSearchParams(search).get("next");
  return next && next.startsWith("/") && !next.startsWith("//") ? next : "/recommendations";
}

export function AuthForm({ mode }: { mode: "login" | "register" }) {
  const router = useRouter();
  const { setUser } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const registering = mode === "register";

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const user = await api<User>(registering ? "/auth/register" : "/auth/login", {
        method: "POST",
        json: { email, password },
      });
      setUser(user);
      router.push(registering ? "/profile" : nextPath(window.location.search));
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "Something went wrong.");
      setBusy(false);
    }
  }

  return (
    <div className="narrow">
      <h1>{registering ? "Create an account" : "Sign in"}</h1>
      <form onSubmit={onSubmit} noValidate={false}>
        <div className="field">
          <label htmlFor="email">Email</label>
          <input
            id="email"
            type="email"
            autoComplete="email"
            required
            maxLength={254}
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </div>
        <div className="field">
          <label htmlFor="password">Password</label>
          <input
            id="password"
            type="password"
            autoComplete={registering ? "new-password" : "current-password"}
            required
            minLength={registering ? 8 : 1}
            maxLength={128}
            aria-describedby={registering ? "password-hint" : undefined}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          {registering && (
            <p id="password-hint" className="hint">
              At least 8 characters. A few unrelated words make a strong password.
            </p>
          )}
        </div>
        {error && (
          <div className="error" role="alert">
            <p>{error}</p>
          </div>
        )}
        <button type="submit" disabled={busy}>
          {busy ? "Please wait…" : registering ? "Create account" : "Sign in"}
        </button>
      </form>
      <p>
        {registering ? (
          <>
            Already have an account? <Link href="/login">Sign in</Link>
          </>
        ) : (
          <>
            New here? <Link href="/register">Create an account</Link>
          </>
        )}
      </p>
      {registering && (
        <p className="hint">
          This is a portfolio project. Use a made-up email and profile; don&apos;t upload a real
          résumé.
        </p>
      )}
    </div>
  );
}
