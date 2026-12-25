import type { NextConfig } from "next";

// The browser only ever talks to this app. Requests to /api/* are forwarded to the FastAPI
// backend, so the session cookie is first-party and the backend's address stays private.
// API_URL is a server-side variable (no NEXT_PUBLIC_ prefix): it never reaches the browser.
// It is read by `next build` (and `next dev`): change it, then build again.
const apiUrl = process.env.API_URL ?? "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  // A self-contained server (server.js plus only the files it needs), for the Docker image:
  // web/Dockerfile sets NEXT_OUTPUT=standalone. Other builds stay as they were, so
  // `next start` (development and the browser tests) works unchanged.
  output: process.env.NEXT_OUTPUT === "standalone" ? "standalone" : undefined,
  // Every page fetches its own data in the browser with the user's cookie, so there is
  // nothing for server-side caching to do. Off keeps the model simple.
  cacheComponents: false,
  // A separate folder lets the browser tests build against their own backend.
  distDir: process.env.NEXT_DIST_DIR ?? ".next",
  poweredByHeader: false,
  // Compressing would buffer the assistant's Server-Sent Events. A production proxy in front
  // can compress the other responses.
  compress: false,
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${apiUrl}/:path*` }];
  },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
          // Other sites' windows can't hold a reference to ours (window.opener).
          { key: "Cross-Origin-Opener-Policy", value: "same-origin" },
          // The Content-Security-Policy is set per request in proxy.ts (it needs a nonce).
        ],
      },
    ];
  },
};

export default nextConfig;
