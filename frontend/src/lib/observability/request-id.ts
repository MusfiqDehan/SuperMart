const REQUEST_ID_RE = /^[A-Za-z0-9_-]{8,64}$/;

export function generateRequestId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID().replace(/-/g, "");
  }
  return `${Date.now().toString(16)}${Math.random().toString(16).slice(2, 18)}`;
}

export function resolveRequestId(headerValue: string | null | undefined): string {
  const trimmed = (headerValue ?? "").trim();
  if (trimmed && REQUEST_ID_RE.test(trimmed)) {
    return trimmed;
  }
  return generateRequestId();
}
