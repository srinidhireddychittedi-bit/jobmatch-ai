"use client";

// Wraps pages that show a user's own data. It only decides what to render: the backend
// checks the session on every request anyway, so hiding a page is a courtesy, not security.

import Link from "next/link";
import { usePathname } from "next/navigation";

import { useAuth } from "./AuthProvider";
import { Loading } from "./Status";

export function RequireAuth({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const path = usePathname();
  if (loading) return <Loading />;
  if (!user) {
    return (
      <div className="empty">
        <p>This page shows your own data, so you need to sign in first.</p>
        <p>
          <Link className="button" href={`/login?next=${encodeURIComponent(path)}`}>
            Sign in
          </Link>{" "}
          or <Link href="/register">create an account</Link>.
        </p>
      </div>
    );
  }
  return <>{children}</>;
}
