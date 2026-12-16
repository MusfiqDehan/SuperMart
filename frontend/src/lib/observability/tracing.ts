import { context, propagation, trace } from "@opentelemetry/api";
import { AsyncLocalStorageContextManager } from "@opentelemetry/context-async-hooks";
import { W3CTraceContextPropagator } from "@opentelemetry/core";
import { OTLPTraceExporter } from "@opentelemetry/exporter-trace-otlp-http";
import { resourceFromAttributes } from "@opentelemetry/resources";
import {
  AlwaysOnSampler,
  BasicTracerProvider,
  BatchSpanProcessor,
  ParentBasedSampler,
} from "@opentelemetry/sdk-trace-base";

let tracingInitialized = false;

function resolveOtlpHttpTracesUrl(): string {
  const explicit = process.env.OTEL_EXPORTER_OTLP_TRACES_ENDPOINT?.trim();
  if (explicit) return explicit;
  const base = (
    process.env.OTEL_EXPORTER_OTLP_HTTP_ENDPOINT ||
    process.env.OTEL_EXPORTER_OTLP_ENDPOINT ||
    "http://otel-collector:4318"
  )
    .trim()
    .replace(/\/+$/, "");
  const httpBase = base.replace(/:4317$/, ":4318");
  return httpBase.endsWith("/v1/traces") ? httpBase : `${httpBase}/v1/traces`;
}

/**
 * Initialize OpenTelemetry tracing directly on @opentelemetry/api so Next.js's
 * built-in spans and custom proxy/SSR spans export reliably under both Bun and Node.
 */
export function initFrontendTracing(): void {
  if (tracingInitialized) return;
  if (process.env.OTEL_SDK_DISABLED === "true") return;

  const contextManager = new AsyncLocalStorageContextManager();
  contextManager.enable();
  context.setGlobalContextManager(contextManager);
  propagation.setGlobalPropagator(new W3CTraceContextPropagator());

  const exporter = new OTLPTraceExporter({
    url: resolveOtlpHttpTracesUrl(),
  });

  const provider = new BasicTracerProvider({
    resource: resourceFromAttributes({
      "service.name": process.env.OTEL_SERVICE_NAME || "supermart-frontend",
      "service.namespace": "supermart",
      "service.version": process.env.SENTRY_RELEASE || process.env.IMAGE_TAG || "dev",
      "deployment.environment":
        process.env.SENTRY_ENVIRONMENT || process.env.DEPLOY_ENV || "local",
    }),
    sampler: new ParentBasedSampler({ root: new AlwaysOnSampler() }),
    spanProcessors: [new BatchSpanProcessor(exporter)],
  });

  trace.setGlobalTracerProvider(provider);
  tracingInitialized = true;
}

/**
 * Inject active W3C traceparent/tracestate headers into an outgoing Headers instance.
 */
export function injectTraceHeaders(headers: Headers): void {
  const carrier: Record<string, string> = {};
  propagation.inject(context.active(), carrier);
  for (const [key, value] of Object.entries(carrier)) {
    if (value) {
      headers.set(key, value);
    }
  }
}

/**
 * Extract incoming W3C traceparent/tracestate from request Headers into an OTel Context.
 */
export function extractTraceContext(headers: Headers) {
  const carrier: Record<string, string> = {};
  const traceparent = headers.get("traceparent");
  const tracestate = headers.get("tracestate");
  if (traceparent) carrier.traceparent = traceparent;
  if (tracestate) carrier.tracestate = tracestate;
  return propagation.extract(context.active(), carrier);
}
