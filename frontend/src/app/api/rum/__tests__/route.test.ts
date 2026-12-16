import { describe, expect, it, vi } from "vitest";
import { NextRequest } from "next/server";
import { POST } from "../route";

vi.mock("@/lib/observability/metrics", () => ({
  recordWebVital: vi.fn(),
}));

describe("POST /api/rum", () => {
  it("returns 204 for valid Web Vital payload", async () => {
    const req = new NextRequest("http://localhost:3002/api/rum", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        name: "LCP",
        value: 1450,
        rating: "good",
        surface: "storefront",
      }),
    });
    const res = await POST(req);
    expect(res.status).toBe(204);
  });

  it("rejects unknown metric names with 400", async () => {
    const req = new NextRequest("http://localhost:3002/api/rum", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        name: "UNKNOWN_METRIC",
        value: 100,
        rating: "good",
        surface: "storefront",
      }),
    });
    const res = await POST(req);
    expect(res.status).toBe(400);
  });

  it("rejects out-of-range values with 400", async () => {
    const req = new NextRequest("http://localhost:3002/api/rum", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        name: "CLS",
        value: 999,
        rating: "poor",
        surface: "pos",
      }),
    });
    const res = await POST(req);
    expect(res.status).toBe(400);
  });
});
