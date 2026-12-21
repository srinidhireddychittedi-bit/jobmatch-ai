// How job facts are shown. "Not stated" is not "none": a posting that doesn't mention a
// salary may still pay one, so unknown values are said to be unknown, never left blank.

export const NOT_STATED = "Not stated";

type Pay = { salary_min: number | null; salary_max: number | null; currency: string | null };

export function money(amount: number, currency: string | null): string {
  const rounded = amount >= 1000 ? `${Math.round(amount / 1000)}k` : String(amount);
  return currency ? `${rounded} ${currency}` : rounded;
}

export function salary(job: Pay): string {
  const { salary_min: low, salary_max: high, currency } = job;
  if (low == null && high == null) return NOT_STATED;
  if (low != null && high != null && low !== high) {
    return `${money(low, null)}–${money(high, currency)} a year`;
  }
  if (low != null && high == null) return `from ${money(low, currency)} a year`;
  if (low == null && high != null) return `up to ${money(high, currency)} a year`;
  return `${money((low ?? high) as number, currency)} a year`;
}

const REMOTE: Record<string, string> = { remote: "Remote", hybrid: "Hybrid", onsite: "On-site" };

export function workplace(remoteType: string | null): string {
  return remoteType ? (REMOTE[remoteType] ?? remoteType) : NOT_STATED;
}

export function label(value: string | null): string {
  if (!value) return NOT_STATED;
  const text = value.replaceAll("_", " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function date(iso: string | null): string {
  if (!iso) return NOT_STATED;
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return NOT_STATED;
  return parsed.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
}

/** Only http(s) links are rendered: a posting's "javascript:" URL must never become a link. */
export function safeUrl(url: string | null | undefined): string | null {
  if (!url) return null;
  try {
    const parsed = new URL(url);
    const web = parsed.protocol === "https:" || parsed.protocol === "http:";
    // A link with a user name in it ("https://bank.example@evil.example") misleads the reader.
    return web && !parsed.username && !parsed.password ? parsed.toString() : null;
  } catch {
    return null;
  }
}

/** A list typed as one line or one item per line, cleaned: "Berlin, Lisbon" -> two items. */
export function splitList(text: string): string[] {
  const items = text
    .split(/[\n,]/)
    .map((item) => item.trim())
    .filter(Boolean);
  return [...new Set(items)];
}

/** Where to go after signing in: only a path on this site, never another website.
 * "//evil.example" and "/\\evil.example" are read by browsers as other sites, so they and
 * anything with control characters fall back to the default. */
export function safeNextPath(next: string | null, fallback = "/recommendations"): string {
  if (!next || !next.startsWith("/") || /[\\\u0000-\u001f\u007f]/.test(next)) return fallback;
  try {
    const base = "https://this.site.invalid";
    const url = new URL(next, base);
    return url.origin === base ? url.pathname + url.search + url.hash : fallback;
  } catch {
    return fallback;
  }
}
