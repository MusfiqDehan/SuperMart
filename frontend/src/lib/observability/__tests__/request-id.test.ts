import { describe, expect, it } from "vitest";
import { resolveRequestId } from "../request-id";

describe("resolveRequestId", () => {
  it("preserves valid incoming request IDs", () => {
    expect(resolveRequestId("req-12345678-abc")).toBe("req-12345678-abc");
  });

  it("generates a fresh request ID when missing or malformed", () => {
    const generated = resolveRequestId(null);
    expect(generated.length).toBeGreaterThanOrEqual(16);

    const sanitized = resolveRequestId("bad\r\nvalue");
    expect(sanitized).not.toContain("\r");
    expect(sanitized.length).toBeGreaterThanOrEqual(16);
  });
});
