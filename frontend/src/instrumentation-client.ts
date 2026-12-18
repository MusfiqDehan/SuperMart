import * as Sentry from "@sentry/nextjs";
import { scrubSentryEvent } from "@/lib/observability/scrub";
import { getSurface } from "@/lib/observability/surface";

const dsn = process.env.NEXT_PUBLIC_SENTRY_DSN?.trim();

if (dsn) {
  Sentry.init({
    dsn,
    environment:
      process.env.NEXT_PUBLIC_SENTRY_ENVIRONMENT ||
      process.env.NODE_ENV ||
      "development",
    release: process.env.NEXT_PUBLIC_SENTRY_RELEASE || undefined,
    tracesSampleRate: 0.1,
    tracePropagationTargets: [/^\/api\/v1\//],
    integrations: [Sentry.browserTracingIntegration()],
    beforeSend(event) {
      const scrubbed = scrubSentryEvent(event as unknown as Record<string, unknown>);
      const tags = ((scrubbed.tags as Record<string, string>) || {});
      if (typeof window !== "undefined") {
        const host = window.location.hostname || "";
        const isTenant =
          host.includes(".") &&
          !["localhost", "127.0.0.1", "supermart.musfiqdehan.com"].includes(host);
        tags.surface = getSurface(window.location.pathname, isTenant);
      }
      scrubbed.tags = tags;
      return scrubbed as unknown as Sentry.ErrorEvent;
    },
    beforeSendTransaction(event) {
      const scrubbed = scrubSentryEvent(event as unknown as Record<string, unknown>);
      return scrubbed as unknown as typeof event;
    },
  });
}

export const onRouterTransitionStart = dsn
  ? Sentry.captureRouterTransitionStart
  : undefined;
