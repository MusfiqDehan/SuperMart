import * as Sentry from "@sentry/nextjs";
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
    tracesSampleRate: 0,
    beforeSend(event) {
      return scrubSentryEvent(
        event as unknown as Record<string, unknown>
      ) as unknown as Sentry.ErrorEvent;
    },
  });
}
