import type { MetadataRoute } from "next";

import { demoMode } from "@/lib/demo";

// Read at request time, so the same build serves both kinds of site.
export const dynamic = "force-dynamic";

export default function robots(): MetadataRoute.Robots {
  return demoMode()
    ? { rules: { userAgent: "*", disallow: "/" } }
    : { rules: { userAgent: "*", allow: "/", disallow: ["/api/", "/admin"] } };
}
