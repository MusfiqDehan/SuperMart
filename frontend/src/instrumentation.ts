import * as Sentry from "@sentry/nextjs";

export async function register() {
  if (process.env.NEXT_RUNTIME === "nodejs") {
    if (process.env.OTEL_SDK_DISABLED !== "true") {
      const [{ initFrontendTracing }, { initFrontendMetrics }] = await Promise.all([
        import("@/lib/observability/tracing"),
        import("@/lib/observability/metrics"),
      ]);
      initFrontendTracing();
      initFrontendMetrics();
    }
    await import("../sentry.server.config");
  }

  if (process.env.NEXT_RUNTIME === "edge") {
    await import("../sentry.edge.config");
  }
}

export const onRequestError = Sentry.captureRequestError;
