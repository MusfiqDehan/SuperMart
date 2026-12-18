"use client";

import { useRef } from "react";
import { usePathname } from "next/navigation";
import { useReportWebVitals } from "next/web-vitals";
import { getSurface } from "@/lib/observability/surface";

const TRACKED_METRICS = new Set(["LCP", "INP", "CLS", "FCP", "TTFB"]);
const SAMPLE_RATE = 0.2;

export function WebVitalsReporter() {
  const pathname = usePathname();
  const sampledRef = useRef<boolean | null>(null);

  useReportWebVitals((metric) => {
    if (sampledRef.current === null) {
      sampledRef.current = Math.random() < SAMPLE_RATE;
    }
    if (!sampledRef.current) return;
    if (!TRACKED_METRICS.has(metric.name)) return;
    if (typeof window === "undefined") return;

    const host = window.location.hostname || "";
    const isTenant =
      host.includes(".") &&
      !["localhost", "127.0.0.1", "supermart.musfiqdehan.com"].includes(host);

    const payload = JSON.stringify({
      name: metric.name,
      value: metric.value,
      rating: metric.rating ?? "good",
      surface: getSurface(pathname || window.location.pathname, isTenant),
    });

    try {
      if (typeof navigator !== "undefined" && typeof navigator.sendBeacon === "function") {
        const blob = new Blob([payload], { type: "application/json" });
        navigator.sendBeacon("/api/rum", blob);
      } else {
        void fetch("/api/rum", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: payload,
          keepalive: true,
        });
      }
    } catch {
      // Never impact UX if RUM beacon fails.
    }
  });

  return null;
}
