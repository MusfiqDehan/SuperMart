import pino from "pino";
import { trace } from "@opentelemetry/api";

const SERVICE_NAME = process.env.OTEL_SERVICE_NAME || "supermart-frontend";

export const logger = pino({
  level: process.env.LOG_LEVEL || "info",
  base: {
    service: SERVICE_NAME,
  },
  redact: {
    paths: [
      "req.headers.cookie",
      "req.headers.authorization",
      "headers.cookie",
      "headers.authorization",
      "password",
      "*.password",
      "token",
      "*.token",
      "secret",
      "*.secret",
      "email",
      "*.email",
      "phone",
      "*.phone",
      "api_key",
      "*.api_key",
    ],
    censor: "[REDACTED]",
  },
  mixin() {
    const span = trace.getActiveSpan();
    if (!span) return {};
    const ctx = span.spanContext();
    if (!ctx || !ctx.traceId) return {};
    return {
      trace_id: ctx.traceId,
      span_id: ctx.spanId,
    };
  },
});
