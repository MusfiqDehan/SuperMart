import { NextRequest, NextResponse } from "next/server";
import { z } from "zod";
import { recordWebVital } from "@/lib/observability/metrics";

const MAX_RUM_BODY_BYTES = 1024;
const RATE_LIMIT_WINDOW_MS = 60_000;
const RATE_LIMIT_MAX_EVENTS = 60;
const RATE_LIMIT_MAX_BUCKETS = 2_000;

const ipBuckets = new Map<string, { count: number; resetAt: number }>();

function checkRateLimit(key: string): boolean {
  const now = Date.now();
  const bucket = ipBuckets.get(key);
  if (!bucket || bucket.resetAt <= now) {
    if (ipBuckets.size >= RATE_LIMIT_MAX_BUCKETS) {
      const oldest = ipBuckets.keys().next().value;
      if (oldest) ipBuckets.delete(oldest);
    }
    ipBuckets.set(key, { count: 1, resetAt: now + RATE_LIMIT_WINDOW_MS });
    return true;
  }
  if (bucket.count >= RATE_LIMIT_MAX_EVENTS) {
    return false;
  }
  bucket.count += 1;
  return true;
}

function isSameOriginRequest(request: NextRequest): boolean {
  const secFetchSite = request.headers.get("sec-fetch-site");
  if (secFetchSite && secFetchSite !== "same-origin" && secFetchSite !== "none") {
    return false;
  }
  const origin = request.headers.get("origin");
  if (origin) {
    const expectedHost = (
      request.headers.get("x-forwarded-host")?.split(",")[0]?.trim() ||
      request.headers.get("host")?.trim() ||
      ""
    ).toLowerCase();
    try {
      const originHost = new URL(origin).host.toLowerCase();
      if (expectedHost && originHost !== expectedHost) {
        return false;
      }
    } catch {
      return false;
    }
  }
  return true;
}

const RumPayloadSchema = z
  .object({
    name: z.enum(["LCP", "INP", "CLS", "FCP", "TTFB"]),
    value: z.number().finite().min(0),
    rating: z.enum(["good", "needs-improvement", "poor"]).default("good"),
    surface: z
      .enum(["storefront", "admin", "pos", "platform", "marketing"])
      .default("storefront"),
  })
  .superRefine((data, ctx) => {
    const maxAllowed = data.name === "CLS" ? 25 : 120_000;
    if (data.value > maxAllowed) {
      ctx.addIssue({
        code: "custom",
        message: "Metric value out of realistic bounds",
      });
    }
  });

export async function POST(request: NextRequest) {
  if (!isSameOriginRequest(request)) {
    return NextResponse.json(
      { ok: false, error: "Cross-origin RUM submission rejected" },
      { status: 403 }
    );
  }

  const clientIp =
    request.headers.get("x-forwarded-for")?.split(",")[0]?.trim() ||
    request.headers.get("x-real-ip") ||
    "local";
  if (!checkRateLimit(clientIp)) {
    return NextResponse.json(
      { ok: false, error: "Too many RUM events" },
      { status: 429 }
    );
  }

  const contentLen = Number(request.headers.get("content-length") || "0");
  if (Number.isFinite(contentLen) && contentLen > MAX_RUM_BODY_BYTES) {
    return NextResponse.json(
      { ok: false, error: "Payload too large" },
      { status: 413 }
    );
  }

  let rawText: string;
  try {
    rawText = await request.text();
  } catch {
    return NextResponse.json({ ok: false, error: "Invalid body" }, { status: 400 });
  }
  if (Buffer.byteLength(rawText, "utf8") > MAX_RUM_BODY_BYTES) {
    return NextResponse.json(
      { ok: false, error: "Payload too large" },
      { status: 413 }
    );
  }

  let json: unknown;
  try {
    json = JSON.parse(rawText);
  } catch {
    return NextResponse.json({ ok: false, error: "Invalid JSON" }, { status: 400 });
  }

  const parsed = RumPayloadSchema.safeParse(json);
  if (!parsed.success) {
    return NextResponse.json(
      { ok: false, error: "Invalid RUM payload" },
      { status: 400 }
    );
  }

  recordWebVital(parsed.data);
  return new NextResponse(null, { status: 204 });
}
