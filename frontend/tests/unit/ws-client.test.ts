import { describe, expect, it } from "vitest";
import { buildWebSocketUrl } from "@/lib/realtime/ws-client";

describe("buildWebSocketUrl", () => {
  it("preserves tenant subdomain hostname when NEXT_PUBLIC_WS_HOST overrides only local dev port", () => {
    const url = buildWebSocketUrl("tenant", {
      protocol: "http:",
      host: "demo.localhost:3002",
      hostname: "demo.localhost",
      wsHostOverride: "localhost:8002",
    });
    expect(url).toBe("ws://demo.localhost:8002/ws/tenant/");
  });

  it("keeps apex localhost for platform admin in local dev", () => {
    const url = buildWebSocketUrl("platform", {
      protocol: "http:",
      host: "localhost:3002",
      hostname: "localhost",
      wsHostOverride: "localhost:8002",
    });
    expect(url).toBe("ws://localhost:8002/ws/platform/");
  });

  it("uses wss and current host in production when no WS host override is set", () => {
    const url = buildWebSocketUrl("tenant", {
      protocol: "https:",
      host: "demo.supermart.musfiqdehan.com",
      hostname: "demo.supermart.musfiqdehan.com",
      wsHostOverride: "",
    });
    expect(url).toBe("wss://demo.supermart.musfiqdehan.com/ws/tenant/");
  });

  it("preserves verified custom domain hostname with local dev port", () => {
    const url = buildWebSocketUrl("tenant", {
      protocol: "http:",
      host: "shop.local:3002",
      hostname: "shop.local",
      wsHostOverride: "localhost:8002",
    });
    expect(url).toBe("ws://shop.local:8002/ws/tenant/");
  });
});
