// The Content Security Policy for every page: which scripts, styles and connections the
// browser may use. Scripts run only if they carry this request's random nonce (Next.js adds it
// to its own), so a script injected into a page through untrusted text would not run.
// Docs: node_modules/next/dist/docs/app/guides/content-security-policy.md

import { NextResponse, type NextRequest } from "next/server";

import { demoMode, NOINDEX } from "./lib/demo";

export function policy(nonce: string, options: { dev: boolean; https: boolean }): string {
  return [
    "default-src 'self'",
    // 'strict-dynamic': scripts loaded by a trusted script are trusted too (Next's chunks).
    // React needs eval only in development, for its error overlay.
    `script-src 'self' 'nonce-${nonce}' 'strict-dynamic'${options.dev ? " 'unsafe-eval'" : ""}`,
    // Development injects styles without a nonce; the built app only links CSS files.
    `style-src 'self' ${options.dev ? "'unsafe-inline'" : `'nonce-${nonce}'`}`,
    "img-src 'self' blob: data:",
    "font-src 'self'",
    // All data comes from /api on this origin (next.config.ts).
    "connect-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
    ...(options.https ? ["upgrade-insecure-requests"] : []),
  ].join("; ");
}

export function proxy(request: NextRequest) {
  const nonce = btoa(String.fromCharCode(...crypto.getRandomValues(new Uint8Array(16))));
  const https = request.nextUrl.protocol === "https:";
  const value = policy(nonce, { dev: process.env.NODE_ENV === "development", https });

  // Next.js reads the nonce from the request's policy and puts it on its scripts.
  const headers = new Headers(request.headers);
  headers.set("Content-Security-Policy", value);
  const response = NextResponse.next({ request: { headers } });
  response.headers.set("Content-Security-Policy", value);
  if (demoMode()) {
    // Search engines shouldn't list the demonstration or its made-up jobs (docs/demo-mode.md).
    response.headers.set("X-Robots-Tag", NOINDEX);
  }
  if (https) {
    // Only over https: browsers ignore it on http, and on localhost it would stick for
    // every other project served there.
    response.headers.set("Strict-Transport-Security", "max-age=31536000; includeSubDomains");
  }
  return response;
}

export const config = {
  matcher: [
    {
      // Pages only: not /api (the backend sets its own, stricter policy), not static files.
      source: "/((?!api|_next/static|_next/image|favicon.ico).*)",
      missing: [
        { type: "header", key: "next-router-prefetch" },
        { type: "header", key: "purpose", value: "prefetch" },
      ],
    },
  ],
};
