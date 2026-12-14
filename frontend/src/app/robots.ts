import type { MetadataRoute } from "next";
import { headers } from "next/headers";

export default async function robots(): Promise<MetadataRoute.Robots> {
  const hdrs = await headers();
  const host = hdrs.get("x-forwarded-host") || hdrs.get("host") || "supermart.musfiqdehan.com";
  const proto = hdrs.get("x-forwarded-proto") || "https";
  return {
    rules: [
      {
        userAgent: "*",
        allow: "/",
        disallow: ["/platform/", "/dashboard/", "/pos/", "/tenant/", "/auth-handoff", "/api/"],
      },
    ],
    sitemap: `${proto}://${host}/sitemap.xml`,
  };
}
