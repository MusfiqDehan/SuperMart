"use client";

type UpdateListener = (hasUpdate: boolean) => void;

const updateListeners = new Set<UpdateListener>();
let waitingWorker: ServiceWorker | null = null;
let initialized = false;
let reloadingForUpdate = false;

function notifyUpdateListeners() {
  const ready = Boolean(waitingWorker);
  updateListeners.forEach((cb) => cb(ready));
}

function trackRegistration(reg: ServiceWorkerRegistration) {
  if (reg.waiting && navigator.serviceWorker.controller) {
    waitingWorker = reg.waiting;
    notifyUpdateListeners();
  }

  reg.addEventListener("updatefound", () => {
    const installing = reg.installing;
    if (!installing) return;

    installing.addEventListener("statechange", () => {
      if (installing.state === "installed" && navigator.serviceWorker.controller) {
        waitingWorker = reg.waiting || installing;
        notifyUpdateListeners();
      }
    });
  });
}

export function subscribeToServiceWorkerUpdates(listener: UpdateListener): () => void {
  updateListeners.add(listener);
  listener(Boolean(waitingWorker));
  return () => {
    updateListeners.delete(listener);
  };
}

export function applyServiceWorkerUpdate(): void {
  if (typeof window === "undefined") return;
  if (!waitingWorker) {
    window.location.reload();
    return;
  }
  waitingWorker.postMessage({ type: "SKIP_WAITING" });
}

export function registerServiceWorker() {
  if (typeof window === "undefined" || !("serviceWorker" in navigator)) return;
  if (process.env.NODE_ENV === "test") return;

  // In local development, unregister any previously installed SW so Turbopack/HMR chunks
  // are never intercepted or stale-cached across reloads — unless explicitly opted in
  // via NEXT_PUBLIC_ENABLE_DEV_SW=1 for local standalone PWA install testing.
  const devSwEnabled = process.env.NEXT_PUBLIC_ENABLE_DEV_SW === "1";
  if (process.env.NODE_ENV !== "production" && !devSwEnabled) {
    navigator.serviceWorker
      .getRegistrations()
      .then((regs) => Promise.all(regs.map((r) => r.unregister())))
      .catch(() => undefined);
    return;
  }

  if (initialized) return;
  initialized = true;

  navigator.serviceWorker.addEventListener("controllerchange", () => {
    if (reloadingForUpdate) return;
    if (waitingWorker) {
      reloadingForUpdate = true;
      waitingWorker = null;
      notifyUpdateListeners();
      window.location.reload();
    }
  });

  const doRegister = () => {
    navigator.serviceWorker
      .register("/sw.js", { scope: "/" })
      .then((reg) => {
        trackRegistration(reg);
      })
      .catch(() => {
        // SW registration failure should never block application rendering
      });
  };

  if (document.readyState === "complete") {
    doRegister();
  } else {
    window.addEventListener("load", doRegister, { once: true });
  }
}

export async function clearPrivateServiceWorkerCaches(): Promise<void> {
  if (typeof window === "undefined") return;
  if ("serviceWorker" in navigator && navigator.serviceWorker.controller) {
    navigator.serviceWorker.controller.postMessage({ type: "CLEAR_USER_CACHES" });
  }
  if ("caches" in window) {
    const keys = await caches.keys();
    await Promise.all(
      keys
        .filter((k) => k.includes("private") || k.includes("api") || k.includes("storefront"))
        .map((k) => caches.delete(k))
    );
  }
}

export const clearPrivateCachesOnLogout = clearPrivateServiceWorkerCaches;
