"use client";

import { apiRequest } from "@/lib/api/client";
import { API } from "@/lib/api/endpoints";

function urlBase64ToUint8Array(base64String: string): Uint8Array {
  const padding = "=".repeat((4 - (base64String.length % 4)) % 4);
  const base64 = (base64String + padding).replace(/-/g, "+").replace(/_/g, "/");
  const rawData = window.atob(base64);
  const outputArray = new Uint8Array(rawData.length);
  for (let i = 0; i < rawData.length; ++i) {
    outputArray[i] = rawData.charCodeAt(i);
  }
  return outputArray;
}

export async function subscribeToWebPush(): Promise<{ subscribed: boolean; reason?: string }> {
  if (typeof window === "undefined" || !("serviceWorker" in navigator) || !("PushManager" in window)) {
    return { subscribed: false, reason: "Push notifications are not supported in this browser." };
  }

  const permission = await Notification.requestPermission();
  if (permission !== "granted") {
    return { subscribed: false, reason: "Notification permission was denied." };
  }

  const vapid = await apiRequest<{ enabled: boolean; public_key?: string }>(
    API.notifications.vapidKey,
    { realm: "public" }
  );
  if (!vapid?.enabled || !vapid.public_key) {
    return { subscribed: false, reason: "Web Push VAPID keys are not configured on the server." };
  }

  const reg = await navigator.serviceWorker.ready;
  const sub = await reg.pushManager.subscribe({
    userVisibleOnly: true,
    applicationServerKey: urlBase64ToUint8Array(vapid.public_key) as BufferSource,
  });

  const json = sub.toJSON();
  await apiRequest(API.notifications.pushSubscribe, {
    method: "POST",
    body: {
      endpoint: json.endpoint,
      keys: json.keys,
    },
  });
  return { subscribed: true };
}

export async function unsubscribeFromWebPush(): Promise<void> {
  if (typeof window === "undefined" || !("serviceWorker" in navigator)) return;
  const reg = await navigator.serviceWorker.ready;
  const sub = await reg.pushManager.getSubscription();
  if (!sub) return;
  const endpoint = sub.endpoint;
  await sub.unsubscribe();
  await apiRequest(API.notifications.pushUnsubscribe, {
    method: "DELETE",
    query: { endpoint },
  }).catch(() => {});
}
