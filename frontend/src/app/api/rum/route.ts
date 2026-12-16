import { NextRequest, NextResponse } from "next/server";
import { z } from "zod";
import { recordWebVital } from "@/lib/observability/metrics";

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
        code: z.ZodIssueCode.custom,
        message: "Metric value out of realistic bounds",
      });
    }
  });

export async function POST(request: NextRequest) {
  let json: unknown;
  try {
    json = await request.json();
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
