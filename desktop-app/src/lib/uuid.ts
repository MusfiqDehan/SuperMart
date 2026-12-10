export function randomUUID(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  // Idempotency keys protect against double-charging: a weak fallback that can
  // collide must never silently ship — fail loudly instead.
  throw new Error(
    "crypto.randomUUID() is unavailable in this environment; refusing to generate a weak idempotency key.",
  );
}
