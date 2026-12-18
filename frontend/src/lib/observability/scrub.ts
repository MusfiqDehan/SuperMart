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

const SENSITIVE_QUERY_KEYS = new Set([
  "code",
  "token",
  "key",
  "secret",
  "access_token",
  "refresh_token",
  "id_token",
  "api_key",
  "apikey",
  "password",
  "email",
  "phone",
  "sig",
  "signature",
  "val_id",
  "paymentid",
  "session_id",
]);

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

export function scrubUrlString(raw: string): string {
  if (!raw || !raw.includes("?")) return raw;
  try {
    const isAbsolute = /^https?:\/\//i.test(raw);
    const url = new URL(raw, "https://supermart.invalid");
    let modified = false;
    for (const key of Array.from(url.searchParams.keys())) {
      const lowered = key.toLowerCase();
      if (SENSITIVE_QUERY_KEYS.has(lowered) || isSensitiveKey(lowered)) {
        url.searchParams.set(key, REDACTED);
        modified = true;
      }
    }
    if (!modified) return raw;
    return isAbsolute ? url.toString() : `${url.pathname}${url.search}${url.hash}`;
  } catch {
    return raw.split("?")[0] + `?${REDACTED}`;
  }
}

export function scrubQueryString(qs: unknown): unknown {
  if (typeof qs === "string") {
    const scrubbed = scrubUrlString(`/?${qs.replace(/^\?/, "")}`);
    return scrubbed.slice(2);
  }
  if (qs && typeof qs === "object") {
    const out: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(qs as Record<string, unknown>)) {
      const lowered = k.toLowerCase();
      out[k] =
        SENSITIVE_QUERY_KEYS.has(lowered) || isSensitiveKey(lowered)
          ? REDACTED
          : v;
    }
    return out;
  }
  return qs;
}

export function scrubValue(value: unknown, depth = 0, maxDepth = 6): unknown {
  if (depth >= maxDepth || value === null || value === undefined) {
    return value;
  }
  if (typeof value === "string") {
    return value.includes("?") && (value.startsWith("/") || /^https?:\/\//i.test(value))
      ? scrubUrlString(value)
      : value;
  }
  if (Array.isArray(value)) {
    return value.map((item) => scrubValue(item, depth + 1, maxDepth));
  }
  if (typeof value === "object") {
    const out: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(value as Record<string, unknown>)) {
      if (isSensitiveKey(k)) {
        out[k] = REDACTED;
      } else if (
        (k === "url" || k === "from" || k === "to" || k === "href") &&
        typeof v === "string"
      ) {
        out[k] = scrubUrlString(v);
      } else {
        out[k] = scrubValue(v, depth + 1, maxDepth);
      }
    }
    return out;
  }
  return value;
}

/**
 * Sentry `beforeSend` / `beforeSendTransaction` scrubber matching backend Moderate PII policy:
 * strips request bodies, cookies, sensitive headers, sensitive URL query params,
 * and sensitive extra/contexts/tags/breadcrumb/span keys while preserving `event.user`.
 */
export function scrubSentryEvent<T extends Record<string, unknown>>(event: T): T {
  const cloned: Record<string, unknown> = { ...event };

  if (cloned.request && typeof cloned.request === "object") {
    const req = { ...(cloned.request as Record<string, unknown>) };
    delete req.data;
    delete req.cookies;
    if (typeof req.url === "string") {
      req.url = scrubUrlString(req.url);
    }
    if (req.query_string !== undefined) {
      req.query_string = scrubQueryString(req.query_string);
    }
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

  if (cloned.contexts && typeof cloned.contexts === "object") {
    cloned.contexts = scrubValue(cloned.contexts);
  }

  if (cloned.tags && typeof cloned.tags === "object") {
    cloned.tags = scrubValue(cloned.tags);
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

  if (Array.isArray(cloned.spans)) {
    cloned.spans = cloned.spans.map((span) => {
      if (span && typeof span === "object") {
        const s = { ...(span as Record<string, unknown>) };
        if (typeof s.description === "string") {
          s.description = scrubUrlString(s.description);
        }
        if (s.data && typeof s.data === "object") {
          s.data = scrubValue(s.data);
        }
        return s;
      }
      return span;
    });
  }

  return cloned as T;
}
