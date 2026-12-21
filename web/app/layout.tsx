import type { Metadata, Viewport } from "next";

import { AuthProvider } from "@/components/AuthProvider";
import { Nav } from "@/components/Nav";

import "./globals.css";

export const metadata: Metadata = {
  title: { default: "JobMatch AI", template: "%s · JobMatch AI" },
  description: "Search job postings, compare them with your profile and ask an assistant.",
};

export const viewport: Viewport = { width: "device-width", initialScale: 1 };

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en">
      <body>
        <AuthProvider>
          <Nav />
          <main id="main" tabIndex={-1}>
            {children}
          </main>
          <footer className="site-footer">
            <p>
              Job postings come from public listings, credited on each job. Scores are computed
              by rules, not predictions of being hired.
            </p>
          </footer>
        </AuthProvider>
      </body>
    </html>
  );
}
