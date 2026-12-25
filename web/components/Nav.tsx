"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState } from "react";

import { useAuth } from "./AuthProvider";
import { useDemo } from "./Demo";

const PUBLIC = [
  { href: "/search", label: "Search" },
  { href: "/demo", label: "Walkthrough" },
];
const PRIVATE = [
  { href: "/recommendations", label: "Recommendations" },
  { href: "/saved", label: "Saved" },
  { href: "/assistant", label: "Assistant" },
  { href: "/profile", label: "Profile" },
  { href: "/memories", label: "Memories" },
  { href: "/settings", label: "Settings" },
];

export function Nav() {
  const { user, loading, signOut } = useAuth();
  const demo = useDemo();
  const path = usePathname();
  const router = useRouter();
  const [open, setOpen] = useState(false);

  // The admin link is only a convenience: /admin/stats checks the role on the server.
  const links = user
    ? [...PUBLIC, ...PRIVATE, ...(user.is_admin ? [{ href: "/admin", label: "Admin" }] : [])]
    : PUBLIC;

  async function onSignOut() {
    try {
      await signOut();
    } finally {
      router.push("/login");
    }
  }

  return (
    <header className="site-header">
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <nav className="nav" aria-label="Main">
        <Link href="/" className="brand">
          JobMatch AI
        </Link>
        <button
          type="button"
          className="menu-button"
          aria-expanded={open}
          aria-controls="nav-links"
          onClick={() => setOpen(!open)}
        >
          Menu
        </button>
        <ul id="nav-links" className={open ? "nav-links open" : "nav-links"}>
          {links.map((link) => (
            <li key={link.href}>
              <Link
                href={link.href}
                aria-current={path.startsWith(link.href) ? "page" : undefined}
                onClick={() => setOpen(false)}
              >
                {link.label}
              </Link>
            </li>
          ))}
          {!loading && !user && !demo && (
            <>
              <li>
                <Link
                  href="/login"
                  aria-current={path === "/login" ? "page" : undefined}
                  onClick={() => setOpen(false)}
                >
                  Sign in
                </Link>
              </li>
              <li>
                <Link
                  href="/register"
                  aria-current={path === "/register" ? "page" : undefined}
                  onClick={() => setOpen(false)}
                >
                  Create account
                </Link>
              </li>
            </>
          )}
          {user && (
            <li>
              <button type="button" className="link-button" onClick={onSignOut}>
                Sign out
              </button>
            </li>
          )}
        </ul>
      </nav>
    </header>
  );
}
