/* SuperMart Production Service Worker — Multi-Tenant Safe Cross-Platform PWA */
const STATIC_CACHE = "supermart-static-v2";
const PUBLIC_STOREFRONT_CACHE = "supermart-public-storefront-v2";

const PRECACHE_URLS = ["/offline", "/icons/icon-192.png", "/icons/icon-512.png"];

const PUBLIC_STOREFRONT_API_ALLOWLIST = [
  "/api/v1/ecommerce/storefront/config/",
  "/api/v1/ecommerce/storefront/home/",
  "/api/v1/ecommerce/storefront/catalog/",
  "/api/v1/ecommerce/storefront/categories/",
  "/api/v1/ecommerce/storefront/product/",
  "/api/v1/ecommerce/storefront/pages/",
  "/api/v1/billing/public/packages/",
];

const PRIVATE_PATH_PREFIXES = [
  "/platform/",
  "/dashboard/",
  "/pos",
  "/account/",
  "/checkout",
  "/auth-handoff",
  "/api/v1/tenancy/",
  "/api/v1/access/",
  "/api/v1/platform-owner/",
  "/api/v1/inventory/",
  "/api/v1/pos/",
  "/api/v1/hrm/",
  "/api/v1/notifications/",
  "/api/v1/ecommerce/admin/",
  "/api/v1/ecommerce/storefront/cart",
  "/api/v1/ecommerce/storefront/checkout",
  "/api/v1/ecommerce/storefront/me",
  "/api/v1/ecommerce/storefront/orders",
  "/api/v1/ecommerce/storefront/addresses",
  "/api/v1/ecommerce/storefront/wishlist",
  "/api/v1/ecommerce/storefront/auth/",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(STATIC_CACHE)
      .then((cache) => cache.addAll(PRECACHE_URLS).catch(() => undefined))
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(
          keys
            .filter((k) => k !== STATIC_CACHE && k !== PUBLIC_STOREFRONT_CACHE)
            .map((k) => caches.delete(k))
        )
      )
      .then(() => self.clients.claim())
  );
});

self.addEventListener("message", (event) => {
  if (!event.data) return;

  if (event.data.type === "SKIP_WAITING") {
    self.skipWaiting();
    return;
  }

  if (event.data.type === "CLEAR_USER_CACHES") {
    event.waitUntil(
      caches
        .keys()
        .then((keys) =>
          Promise.all(
            keys
              .filter((k) => k !== STATIC_CACHE)
              .map((k) => caches.delete(k))
          )
        )
    );
  }
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;

  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  const path = url.pathname;

  // NEVER cache private, authenticated, dashboard, checkout, or auth endpoints
  if (PRIVATE_PATH_PREFIXES.some((prefix) => path.startsWith(prefix))) {
    return;
  }

  // Static Next.js assets, layers, and icons: Cache-First
  if (
    path.startsWith("/_next/static/") ||
    path.startsWith("/layers/") ||
    path.startsWith("/icons/")
  ) {
    event.respondWith(
      caches.match(req).then((cached) => {
        if (cached) return cached;
        return fetch(req).then((res) => {
          if (res.ok) {
            const copy = res.clone();
            caches.open(STATIC_CACHE).then((cache) => cache.put(req, copy));
          }
          return res;
        });
      })
    );
    return;
  }

  // Public storefront read APIs: Stale-While-Revalidate (origin-scoped by browser cache)
  if (PUBLIC_STOREFRONT_API_ALLOWLIST.some((prefix) => path.startsWith(prefix))) {
    event.respondWith(
      caches.open(PUBLIC_STOREFRONT_CACHE).then((cache) =>
        cache.match(req).then((cached) => {
          const networkPromise = fetch(req)
            .then((res) => {
              if (res.ok) cache.put(req, res.clone());
              return res;
            })
            .catch(() => cached);
          return cached || networkPromise;
        })
      )
    );
    return;
  }

  // Public page navigations: Network-First with Offline Shell Fallback
  if (req.mode === "navigate") {
    event.respondWith(
      fetch(req).catch(() => caches.match("/offline").then((r) => r || Response.error()))
    );
  }
});

self.addEventListener("push", (event) => {
  let payload = {
    title: "SuperMart Notification",
    body: "You have a new store update.",
    deep_link: "/",
  };
  try {
    if (event.data) {
      payload = { ...payload, ...event.data.json() };
    }
  } catch {
    if (event.data) payload.body = event.data.text();
  }

  const brandedIcon = "/api/favicon?format=png&size=192&purpose=standard";

  event.waitUntil(
    self.registration.showNotification(payload.title, {
      body: payload.body,
      icon: brandedIcon,
      badge: brandedIcon,
      data: { url: payload.deep_link || "/" },
    })
  );
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const targetUrl = (event.notification.data && event.notification.data.url) || "/";
  event.waitUntil(
    self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((clients) => {
      for (const client of clients) {
        if ("focus" in client) {
          client.navigate(targetUrl);
          return client.focus();
        }
      }
      if (self.clients.openWindow) {
        return self.clients.openWindow(targetUrl);
      }
      return undefined;
    })
  );
});
