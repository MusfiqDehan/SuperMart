import { describe, expect, it } from "vitest";
import { REDACTED, scrubSentryEvent, scrubValue } from "../scrub";

describe("scrubValue & scrubSentryEvent", () => {
  it("redacts sensitive keys recursively while keeping safe metadata", () => {
    const cleaned = scrubValue({
      password: "secret",
      customer_phone: "+8801711000000",
      trace_id: "abc123",
      nested: { bkash_trx_id: "TRX-1", total: 500 },
    }) as Record<string, unknown>;

    expect(cleaned.password).toBe(REDACTED);
    expect(cleaned.customer_phone).toBe(REDACTED);
    expect(cleaned.trace_id).toBe("abc123");
    expect((cleaned.nested as Record<string, unknown>).bkash_trx_id).toBe(REDACTED);
    expect((cleaned.nested as Record<string, unknown>).total).toBe(500);
  });

  it("strips request body, cookies, and auth headers from Sentry events while keeping user contact", () => {
    const event = {
      request: {
        data: { card_number: "4111" },
        cookies: { access: "jwt" },
        headers: {
          Authorization: "Bearer secret",
          Cookie: "sid=1",
          "User-Agent": "Test",
        },
      },
      user: { id: "u1", email: "buyer@example.com", phone: "+8801700000000" },
      extra: { otp: "999999", item_count: 3 },
    };

    const out = scrubSentryEvent(event) as Record<string, unknown>;
    const req = out.request as Record<string, unknown>;
    expect(req.data).toBeUndefined();
    expect(req.cookies).toBeUndefined();
    expect((req.headers as Record<string, unknown>).Authorization).toBe(REDACTED);
    expect((req.headers as Record<string, unknown>).Cookie).toBe(REDACTED);
    expect((req.headers as Record<string, unknown>)["User-Agent"]).toBe("Test");
    expect((out.user as Record<string, unknown>).email).toBe("buyer@example.com");
    expect((out.extra as Record<string, unknown>).otp).toBe(REDACTED);
    expect((out.extra as Record<string, unknown>).item_count).toBe(3);
  });
});
