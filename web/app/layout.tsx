import type { Metadata, Viewport } from "next";
import { connection } from "next/server";

import { AuthProvider } from "@/components/AuthProvider";
import { DemoBanner, DemoProvider } from "@/components/Demo";
import { Nav } from "@/components/Nav";
import { demoMode, NOINDEX } from "@/lib/demo";

import "./globals.css";

export const metadata: Metadata = {
  title: { default: "JobMatch AI", template: "%s · JobMatch AI" },
  description: "Search job postings, compare them with your profile and ask an assistant.",
};

export const viewport: Viewport = { width: "device-width", initialScale: 1 };

export default async function RootLayout({ children }: LayoutProps<"/">) {
  // Rendered per request, so each page gets a fresh script nonce (proxy.ts).
  await connection();
  const demo = demoMode(); // at request time, after connection()
  return (
    <html lang="en">
      <body>
        {demo && <meta name="robots" content={NOINDEX} />}
        <DemoProvider demo={demo}>
          <AuthProvider>
            <Nav />
            <DemoBanner />
            <main id="main" tabIndex={-1}>
              {children}
            </main>
            <footer className="site-footer">
              <p>
                {demo
                  ? "The job postings here are synthetic, made up for this demonstration."
                  : "Job postings come from public listings, credited on each job."}{" "}
                Scores are computed by rules, not predictions of being hired.
              </p>
            </footer>
          </AuthProvider>
        </DemoProvider>
      </body>
    </html>
  );
}
