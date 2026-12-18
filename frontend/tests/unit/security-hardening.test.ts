import { describe, expect, it } from "vitest";
import { NextRequest } from "next/server";
import { proxy } from "@/proxy";
import {
  sanitizeExternalUrl,
  sanitizeInternalPath,
  sanitizeStorefrontHref,
} from "@/lib/security/sanitize-url";
import {
  buildRequestOrigin,
  resolveRequestHost,
} from "@/lib/seo/branding-metadata";
import { scrubSentryEvent, scrubUrlString } from "@/lib/observability/scrub";
import { GET as mediaGet } from "@/app/api/media/[...path]/route";
import { GET as apiGet, POST as apiPost } from "@/app/api/v1/[...path]/route";

describe("URL sanitizers", () => {
  it("blocks protocol-relative, backslash, and script URLs", () => {
    expect(sanitizeInternalPath("/products?page=2")).toBe("/products?page=2");
    expect(sanitizeInternalPath("//evil.com/path", "/")).toBe("/");
    expect(sanitizeInternalPath("/\\evil.com", "/")).toBe("/");
    expect(sanitizeInternalPath("javascript:alert(1)", "/")).toBe("/");

    expect(sanitizeExternalUrl("https://example.com/pay")).toBe(
      "https://example.com/pay"
    );
    expect(sanitizeExternalUrl("javascript:alert(1)")).toBeNull();
    expect(sanitizeExternalUrl("data:text/html,hi")).toBeNull();
    expect(sanitizeExternalUrl("//evil.com")).toBeNull();

    expect(sanitizeStorefrontHref("javascript:alert(1)", "/")).toBe("/");
    expect(sanitizeStorefrontHref("/categories/fresh", "/")).toBe(
      "/categories/fresh"
    );
  });
});

describe("Proxy host isolation & /tenant protection", () => {
  it("returns 404 for direct requests to /tenant/* routes", () => {
    const req = new NextRequest("http://localhost:3002/tenant/storefront", {
      headers: { host: "localhost:3002" },
    });
    const res = proxy(req);
    expect(res.status).toBe(404);
  });

  it("ignores spoofed x-supermart-host in resolveRequestHost and sanitizes proto", () => {
    const hdrs = new Headers({
      host: "demo.localhost:3002",
      "x-supermart-host": "attacker.example.com",
      "x-forwarded-proto": "javascript",
    });
    expect(resolveRequestHost(hdrs)).toBe("demo.localhost:3002");
    expect(buildRequestOrigin(hdrs)).toBe("http://demo.localhost:3002");
  });
});

describe("API and media proxy security guards", () => {
  it("rejects path traversal segments in /api/v1 and /api/media proxies", async () => {
    const apiReq = new NextRequest("http://localhost:3002/api/v1/..%2Fadmin", {
      headers: { host: "localhost:3002" },
    });
    const apiRes = await apiGet(apiReq, {
      params: Promise.resolve({ path: ["..", "admin"] }),
    });
    expect(apiRes.status).toBe(400);

    const mediaReq = new NextRequest("http://localhost:3002/media/..%2Fetc", {
      headers: { host: "localhost:3002" },
    });
    const mediaRes = await mediaGet(mediaReq, {
      params: Promise.resolve({ path: ["..", "admin"] }),
    });
    expect(mediaRes.status).toBe(400);
  });

  it("rejects cross-origin mutating cookie requests in /api/v1 proxy", async () => {
    const req = new NextRequest("http://demo.localhost:3002/api/v1/pos/checkout/", {
      method: "POST",
      headers: {
        host: "demo.localhost:3002",
        cookie: "supermart_access=abc",
        origin: "https://evil.example",
        "sec-fetch-site": "cross-site",
      },
      body: JSON.stringify({}),
    });
    const res = await apiPost(req, {
      params: Promise.resolve({ path: ["pos", "checkout"] }),
    });
    expect(res.status).toBe(403);
  });
});

describe("Sentry URL and span PII scrubbing", () => {
  it("redacts sensitive query parameters in request URLs, breadcrumbs, and spans", () => {
    expect(scrubUrlString("/auth-handoff?code=secret123&next=/dashboard")).toContain(
      "code=%5BREDACTED%5D"
    );
    const scrubbed = scrubSentryEvent({
      request: {
        url: "https://demo.supermart.musfiqdehan.com/invite?token=tok_abc&page=1",
        query_string: "token=tok_abc&page=1",
      },
      breadcrumbs: [
        { data: { url: "/setup-password?token=reset_999" } },
      ],
      spans: [
        { description: "GET /auth-handoff?code=handoff_1" },
      ],
    });
    expect(scrubbed.request.url).not.toContain("tok_abc");
    expect(scrubbed.request.query_string).not.toContain("tok_abc");
    expect(JSON.stringify(scrubbed.breadcrumbs)).not.toContain("reset_999");
    expect(JSON.stringify(scrubbed.spans)).not.toContain("handoff_1");
  });
});
