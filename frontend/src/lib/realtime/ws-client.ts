"use client";

export interface RealtimeEvent {
  event: string;
  data: Record<string, unknown>;
}

/**
 * Build the WebSocket URL for tenant or platform real-time channels.
 *
 * IMPORTANT: Tenant HttpOnly auth cookies (`supermart_access`) are host-only on
 * the tenant hostname (e.g. `demo.localhost`, `shop.supermart.musfiqdehan.com`,
 * or a verified custom domain). Cookies are scoped by hostname (NOT port), so in
 * local dev when `NEXT_PUBLIC_WS_HOST` is set to `localhost:8002`, we preserve
 * `window.location.hostname` and only swap in the backend port (`demo.localhost:8002`)
 * so the browser attaches the tenant's HttpOnly cookie to the WS handshake.
 */
export function buildWebSocketUrl(
  scope: "tenant" | "platform",
  opts?: {
    protocol?: string;
    host?: string;
    hostname?: string;
    wsHostOverride?: string;
  }
): string {
  const win = typeof window !== "undefined" ? window : undefined;
  const pageProtocol = opts?.protocol ?? win?.location.protocol;
  const pageHost = opts?.host ?? win?.location.host;
  const pageHostname = opts?.hostname ?? win?.location.hostname;
  if (!pageProtocol || !pageHost || !pageHostname) return "";

  const isHttps = pageProtocol === "https:";
  const wsProtocol = isHttps ? "wss" : "ws";
  const envWsHost = (
    opts?.wsHostOverride !== undefined
      ? opts.wsHostOverride
      : process.env.NEXT_PUBLIC_WS_HOST || ""
  ).trim();

  let targetHost = pageHost;
  if (envWsHost) {
    const colonIdx = envWsHost.lastIndexOf(":");
    const overrideHostname =
      colonIdx > -1 ? envWsHost.slice(0, colonIdx) : envWsHost;
    const overridePort = colonIdx > -1 ? envWsHost.slice(colonIdx + 1) : "";

    // In local dev (`localhost:8002` / `127.0.0.1:8002`), keep the browser's
    // current hostname (e.g. `demo.localhost`) so host-only tenant auth cookies
    // are sent on the WebSocket upgrade handshake.
    if (
      overridePort &&
      (overrideHostname === "localhost" || overrideHostname === "127.0.0.1")
    ) {
      targetHost = `${pageHostname}:${overridePort}`;
    } else if (
      scope === "tenant" &&
      overrideHostname &&
      pageHostname.endsWith(`.${overrideHostname}`)
    ) {
      targetHost = overridePort ? `${pageHostname}:${overridePort}` : pageHostname;
    } else {
      targetHost = envWsHost;
    }
  }

  return `${wsProtocol}://${targetHost}/ws/${scope}/`;
}

export class SuperMartRealtimeClient {
  private ws: WebSocket | null = null;
  private reconnectAttempt = 0;
  private consecutiveHandshakeFailures = 0;
  private attemptedAuthRefresh = false;
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null;
  private heartbeatTimer: ReturnType<typeof setInterval> | null = null;
  private stopped = false;

  constructor(
    private readonly scope: "tenant" | "platform",
    private readonly onEvent: (ev: RealtimeEvent) => void,
    private readonly onStatus?: (status: "connected" | "reconnecting" | "offline") => void
  ) {}

  start() {
    this.stopped = false;
    this.consecutiveHandshakeFailures = 0;
    this.attemptedAuthRefresh = false;
    this.connect();
  }

  stop() {
    this.stopped = true;
    if (this.reconnectTimer) clearTimeout(this.reconnectTimer);
    if (this.heartbeatTimer) clearInterval(this.heartbeatTimer);
    this.ws?.close();
    this.ws = null;
  }

  private async tryRefreshSessionCookie(): Promise<"refreshed" | "unauthorized" | "error"> {
    const endpoint =
      this.scope === "platform"
        ? "/api/v1/platform-owner/auth/refresh/"
        : "/api/v1/tenancy/auth/refresh/";
    try {
      const res = await fetch(endpoint, {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          "X-Requested-With": "XMLHttpRequest",
        },
        body: JSON.stringify({}),
      });
      if (res.ok) return "refreshed";
      if (res.status === 401 || res.status === 403) return "unauthorized";
      return "error";
    } catch {
      return "error";
    }
  }

  private connect() {
    if (this.stopped || typeof window === "undefined") return;
    const url = buildWebSocketUrl(this.scope);
    if (!url) return;

    let didOpen = false;

    try {
      const ws = new WebSocket(url);
      this.ws = ws;

      ws.onopen = () => {
        didOpen = true;
        this.reconnectAttempt = 0;
        this.consecutiveHandshakeFailures = 0;
        this.attemptedAuthRefresh = false;
        this.onStatus?.("connected");
        this.heartbeatTimer = setInterval(() => {
          if (ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({ type: "ping" }));
          }
        }, 25_000);
      };

      ws.onmessage = (msg) => {
        try {
          const parsed = JSON.parse(String(msg.data)) as RealtimeEvent;
          if (parsed.event && parsed.event !== "pong") {
            this.onEvent(parsed);
          }
        } catch {
          // ignore malformed frames
        }
      };

      ws.onclose = (ev) => {
        if (this.heartbeatTimer) clearInterval(this.heartbeatTimer);
        if (this.stopped) return;

        // 4401 / 4403 = explicit auth rejection
        if (ev.code === 4401 || ev.code === 4403) {
          void this.handleAuthRejected();
          return;
        }

        // If the handshake was rejected before opening (e.g. HTTP 403 -> WS 1006),
        // try refreshing the HttpOnly access cookie once before backing off.
        if (!didOpen) {
          this.consecutiveHandshakeFailures += 1;
          if (!this.attemptedAuthRefresh) {
            void this.handleAuthRejected();
            return;
          }
          // After repeated handshake rejections even post-refresh, settle into offline/standby
          if (this.consecutiveHandshakeFailures >= 4) {
            this.onStatus?.("offline");
            return;
          }
        }

        this.scheduleReconnect();
      };

      ws.onerror = () => {
        ws.close();
      };
    } catch {
      this.scheduleReconnect();
    }
  }

  private async handleAuthRejected() {
    if (this.stopped) return;
    if (!this.attemptedAuthRefresh) {
      this.attemptedAuthRefresh = true;
      this.onStatus?.("reconnecting");
      const result = await this.tryRefreshSessionCookie();
      if (this.stopped) return;
      if (result === "refreshed") {
        this.connect();
        return;
      }
      if (result === "error") {
        this.scheduleReconnect();
        return;
      }
    }
    this.onStatus?.("offline");
  }

  private scheduleReconnect() {
    if (this.stopped) return;
    this.onStatus?.("reconnecting");
    const delay = Math.min(30_000, 1000 * 2 ** this.reconnectAttempt + Math.random() * 500);
    this.reconnectAttempt += 1;
    this.reconnectTimer = setTimeout(() => this.connect(), delay);
  }
}

export function connectRealtimeSocket(
  scopeOrPath: "tenant" | "platform" | string,
  onEvent: (event: Record<string, unknown>) => void,
  onStatus?: (status: "connected" | "reconnecting" | "offline") => void
): () => void {
  const scope: "tenant" | "platform" = scopeOrPath.includes("platform")
    ? "platform"
    : "tenant";
  const client = new SuperMartRealtimeClient(
    scope,
    (ev) => onEvent({ type: ev.event, event: ev.event, ...ev.data }),
    onStatus
  );
  client.start();
  return () => client.stop();
}
