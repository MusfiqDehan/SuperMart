import type { MetadataRoute } from "next";
import { headers } from "next/headers";
import { classifyHost } from "@/lib/tenant/host";

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const hdrs = await headers();
  const host = hdrs.get("x-forwarded-host") || hdrs.get("host") || "supermart.musfiqdehan.com";
  const proto = hdrs.get("x-forwarded-proto") || "https";
  const base = `${proto}://${host}`;
  const kind = classifyHost(host);
  const now = new Date();

  if (kind.kind === "apex") {
    return [
      "",
      "/features",
      "/solutions",
      "/pricing",
      "/templates",
      "/about",
      "/contact",
      "/blog",
    ].map((path) => ({
      url: `${base}${path}`,
      lastModified: now,
      changeFrequency: "weekly" as const,
      priority: path === "" ? 1 : 0.8,
    }));
  }

  return ["", "/products", "/cart"].map((path) => ({
    url: `${base}${path}`,
    lastModified: now,
    changeFrequency: "daily" as const,
    priority: path === "" ? 1 : 0.8,
  }));
}
