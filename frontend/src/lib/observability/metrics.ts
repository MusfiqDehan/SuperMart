import { metrics, type Histogram } from "@opentelemetry/api";
import { OTLPMetricExporter } from "@opentelemetry/exporter-metrics-otlp-http";
import { resourceFromAttributes } from "@opentelemetry/resources";
import {
  MeterProvider,
  PeriodicExportingMetricReader,
} from "@opentelemetry/sdk-metrics";

const METER_NAME = "supermart.frontend";

let initialized = false;
let webVitalsHistogram: Histogram | null = null;
let webVitalsClsHistogram: Histogram | null = null;
let proxyDurationHistogram: Histogram | null = null;

function resolveOtlpHttpMetricsUrl(): string {
  const explicit = process.env.OTEL_EXPORTER_OTLP_METRICS_ENDPOINT?.trim();
  if (explicit) return explicit;
  const base = (
    process.env.OTEL_EXPORTER_OTLP_HTTP_ENDPOINT ||
    process.env.OTEL_EXPORTER_OTLP_ENDPOINT ||
    "http://otel-collector:4318"
  )
    .trim()
    .replace(/\/+$/, "");
  // If someone configured the gRPC port (:4317), map to OTLP HTTP (:4318).
  const httpBase = base.replace(/:4317$/, ":4318");
  return httpBase.endsWith("/v1/metrics") ? httpBase : `${httpBase}/v1/metrics`;
}

export function initFrontendMetrics(): void {
  if (initialized) return;
  if (process.env.OTEL_SDK_DISABLED === "true") return;

  const exporter = new OTLPMetricExporter({
    url: resolveOtlpHttpMetricsUrl(),
  });

  const reader = new PeriodicExportingMetricReader({
    exporter,
    exportIntervalMillis: Number(process.env.OTEL_METRIC_EXPORT_INTERVAL || "15000"),
  });

  const provider = new MeterProvider({
    resource: resourceFromAttributes({
      "service.name": process.env.OTEL_SERVICE_NAME || "supermart-frontend",
      "service.namespace": "supermart",
      "service.version": process.env.SENTRY_RELEASE || process.env.IMAGE_TAG || "dev",
      "deployment.environment":
        process.env.SENTRY_ENVIRONMENT || process.env.DEPLOY_ENV || "local",
    }),
    readers: [reader],
  });

  metrics.setGlobalMeterProvider(provider);
  initialized = true;
}

function getInstruments() {
  if (!webVitalsHistogram || !webVitalsClsHistogram || !proxyDurationHistogram) {
    const meter = metrics.getMeter(METER_NAME);
    webVitalsHistogram = meter.createHistogram("supermart_web_vitals_seconds", {
      description: "Core Web Vitals timing metrics (LCP, INP, FCP, TTFB) in seconds.",
      unit: "s",
    });
    webVitalsClsHistogram = meter.createHistogram("supermart_web_vitals_cls", {
      description: "Cumulative Layout Shift (CLS) score by surface and rating.",
      unit: "1",
    });
    proxyDurationHistogram = meter.createHistogram(
      "supermart_proxy_upstream_duration_seconds",
      {
        description: "Next.js /api/v1 proxy round-trip duration to Django in seconds.",
        unit: "s",
      }
    );
  }
  return {
    webVitalsHistogram,
    webVitalsClsHistogram,
    proxyDurationHistogram,
  };
}

export function recordWebVital(params: {
  name: "LCP" | "INP" | "CLS" | "FCP" | "TTFB";
  value: number;
  rating: "good" | "needs-improvement" | "poor";
  surface: string;
}): void {
  const { webVitalsHistogram: timing, webVitalsClsHistogram: cls } = getInstruments();
  if (params.name === "CLS") {
    cls.record(params.value, {
      surface: params.surface,
      rating: params.rating,
    });
    return;
  }
  // next/web-vitals reports timing metrics in milliseconds; convert to seconds for Prometheus.
  timing.record(params.value / 1000, {
    metric: params.name,
    surface: params.surface,
    rating: params.rating,
  });
}

export function recordProxyUpstreamDuration(
  statusCode: number,
  durationSeconds: number
): void {
  const { proxyDurationHistogram: hist } = getInstruments();
  const statusClass =
    statusCode >= 100 && statusCode < 600
      ? `${Math.floor(statusCode / 100)}xx`
      : "error";
  hist.record(Math.max(0, durationSeconds), { status_class: statusClass });
}
