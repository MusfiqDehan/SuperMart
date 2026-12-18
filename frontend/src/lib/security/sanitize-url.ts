/**
 * Shared defensive URL sanitizers for storefront configs, social links,
 * and client/server redirects. Rejects javascript:, data:, vbscript:,
 * protocol-relative (//), and backslash-normalized URLs.
 */

const ALLOWED_EXTERNAL_PROTOCOLS = new Set(["https:", "http:"]);

export function sanitizeInternalPath(
  raw: unknown,
  fallback = "/"
): string {
  if (typeof raw !== "string") return fallback;
  const trimmed = raw.trim();
  if (
    !trimmed.startsWith("/") ||
    trimmed.startsWith("//") ||
    trimmed.includes("\\") ||
    /[\r\n\t\x00-\x1f]/.test(trimmed)
  ) {
    return fallback;
  }
  try {
    const parsed = new URL(trimmed, "https://supermart.invalid");
    if (parsed.origin !== "https://supermart.invalid") {
      return fallback;
    }
    return `${parsed.pathname}${parsed.search}${parsed.hash}`;
  } catch {
    return fallback;
  }
}

export function sanitizeExternalUrl(raw: unknown): string | null {
  if (typeof raw !== "string") return null;
  const trimmed = raw.trim();
  if (!trimmed || /[\r\n\t\x00-\x1f]/.test(trimmed)) return null;
  if (trimmed.startsWith("//") || trimmed.startsWith("/\\")) return null;
  try {
    const parsed = new URL(trimmed);
    if (!ALLOWED_EXTERNAL_PROTOCOLS.has(parsed.protocol)) {
      return null;
    }
    return parsed.toString();
  } catch {
    return null;
  }
}

export function sanitizeStorefrontHref(
  raw: unknown,
  fallback = "/"
): string {
  if (typeof raw !== "string") return fallback;
  const trimmed = raw.trim();
  if (!trimmed) return fallback;
  if (trimmed.startsWith("/")) {
    return sanitizeInternalPath(trimmed, fallback);
  }
  const external = sanitizeExternalUrl(trimmed);
  return external ?? fallback;
}
