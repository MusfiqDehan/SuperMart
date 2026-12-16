import * as Sentry from "@sentry/nextjs";
import { trace } from "@opentelemetry/api";
import { scrubSentryEvent } from "./src/lib/observability/scrub";

const dsn = (
  process.env.SENTRY_DSN ||
  process.env.NEXT_PUBLIC_SENTRY_DSN ||
  ""
).trim();

if (dsn) {
  Sentry.init({
    dsn,
    environment:
      process.env.SENTRY_ENVIRONMENT || process.env.DEPLOY_ENV || "local",
    release: process.env.SENTRY_RELEASE || process.env.IMAGE_TAG || "dev",
    // Tracing is owned by @vercel/otel -> OTel Collector -> Tempo.
    enableOpenTelemetrySetup: false,
    tracesSampleRate: 0,
    beforeSend(event) {
      const scrubbed = scrubSentryEvent(event as unknown as Record<string, unknown>);
      const span = trace.getActiveSpan();
      const traceId = span?.spanContext()?.traceId;
      if (traceId) {
        const tags = (scrubbed.tags as Record<string, string>) || {};
        tags.trace_id = traceId;
        scrubbed.tags = tags;
      }
      return scrubbed as unknown as Sentry.ErrorEvent;
    },
  });
}
