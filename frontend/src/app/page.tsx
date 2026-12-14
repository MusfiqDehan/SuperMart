import type { Metadata } from "next";
import { headers } from "next/headers";
import { SupermartParallaxStage } from "@/components/parallax/SupermartParallaxStage";
import {
  buildRequestOrigin,
  fetchHostBranding,
  resolveRequestHost,
} from "@/lib/seo/branding-metadata";

export async function generateMetadata(): Promise<Metadata> {
  const hdrs = await headers();
  const host = resolveRequestHost(hdrs);
  const origin = buildRequestOrigin(hdrs);
  const branding = await fetchHostBranding(host, "platform");
  const v = encodeURIComponent(branding.version);

  const title = "SuperMart — Multi-Tenant Retail & E-Commerce Operating System";
  const description =
    "Run modern supermarkets, multi-branch inventory, Web POS, and customizable online storefronts in one isolated multi-tenant retail cloud.";
  const ogUrl = `/api/og?scope=platform&v=${v}`;

  return {
    metadataBase: new URL(origin),
    title,
    description,
    icons: {
      icon: [
        { url: `/api/favicon?scope=platform&format=svg&v=${v}`, type: "image/svg+xml" },
        { url: `/api/favicon?scope=platform&format=png&size=32&v=${v}`, sizes: "32x32", type: "image/png" },
      ],
      apple: [
        { url: `/api/favicon?scope=platform&format=png&size=180&v=${v}`, sizes: "180x180", type: "image/png" },
      ],
    },
    openGraph: {
      type: "website",
      siteName: "SuperMart",
      url: origin,
      title,
      description,
      images: [{ url: ogUrl, width: 1200, height: 630, alt: title }],
    },
    twitter: {
      card: "summary_large_image",
      title,
      description,
      images: [ogUrl],
    },
  };
}

export default function HomePage() {
  return <SupermartParallaxStage />;
}
