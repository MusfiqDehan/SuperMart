export const REDACTED = "[REDACTED]";

const SENSITIVE_KEY_FRAGMENTS = [
  "password",
  "passwd",
  "token",
  "secret",
  "authorization",
  "cookie",
  "otp",
  "pin",
  "card",
  "cvv",
  "bkash",
  "trx",
  "address",
  "phone",
  "email",
  "api_key",
  "apikey",
  "x-api-key",
  "sessionid",
] as const;

const SAFE_KEYS = new Set([
  "event",
  "timestamp",
  "level",
  "service",
  "trace_id",
  "span_id",
  "request_id",
  "tenant",
  "surface",
  "method",
  "route",
  "status",
  "duration_ms",
]);

export function isSensitiveKey(key: string): boolean {
  const lowered = key.toLowerCase().trim();
  if (SAFE_KEYS.has(lowered)) return false;
  return SENSITIVE_KEY_FRAGMENTS.some((fragment) => lowered.includes(fragment));
}

export function scrubValue(value: unknown, depth = 0, maxDepth = 6): unknown {
  if (depth >= maxDepth || value === null || value === undefined) {
    return value;
  }
  if (Array.isArray(value)) {
    return value.map((item) => scrubValue(item, depth + 1, maxDepth));
  }
  if (typeof value === "object") {
    const out: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(value as Record<string, unknown>)) {
      out[k] = isSensitiveKey(k) ? REDACTED : scrubValue(v, depth + 1, maxDepth);
    }
    return out;
  }
  return value;
}

/**
 * Sentry `beforeSend` scrubber matching backend Moderate PII policy (Q7):
 * strips request bodies, cookies, sensitive headers, and sensitive extra/breadcrumb keys,
 * while preserving `event.user` for support lookup.
 */
export function scrubSentryEvent<T extends Record<string, unknown>>(event: T): T {
  const cloned: Record<string, unknown> = { ...event };

  if (cloned.request && typeof cloned.request === "object") {
    const req = { ...(cloned.request as Record<string, unknown>) };
    delete req.data;
    delete req.cookies;
    if (req.headers && typeof req.headers === "object") {
      const headers: Record<string, unknown> = {};
      for (const [k, v] of Object.entries(req.headers as Record<string, unknown>)) {
        headers[k] = isSensitiveKey(k) ? REDACTED : v;
      }
      req.headers = headers;
    }
    cloned.request = req;
  }

  if (cloned.extra && typeof cloned.extra === "object") {
    cloned.extra = scrubValue(cloned.extra);
  }

  if (Array.isArray(cloned.breadcrumbs)) {
    cloned.breadcrumbs = cloned.breadcrumbs.map((crumb) => {
      if (crumb && typeof crumb === "object") {
        const c = { ...(crumb as Record<string, unknown>) };
        if (c.data && typeof c.data === "object") {
          c.data = scrubValue(c.data);
        }
        return c;
      }
      return crumb;
    });
  }

  return cloned as T;
}
