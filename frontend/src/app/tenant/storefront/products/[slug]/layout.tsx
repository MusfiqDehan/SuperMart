import type { Metadata } from "next";
import type { ReactNode } from "react";
import { headers } from "next/headers";
import { serverApiFetch } from "@/lib/api/server";
import {
  buildRequestOrigin,
  fetchHostBranding,
  resolveRequestHost,
} from "@/lib/seo/branding-metadata";

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;
  const hdrs = await headers();
  const host = resolveRequestHost(hdrs);
  const origin = buildRequestOrigin(hdrs);

  const isUuid =
    /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(slug);
  const [branding, product] = await Promise.all([
    fetchHostBranding(host, "tenant"),
    serverApiFetch<Record<string, unknown>>("ecommerce/storefront/product", {
      query: isUuid ? { id: slug } : { slug },
      forwardAuth: false,
    }).catch(() => null),
  ]);

  const productName = product?.name ? String(product.name) : slug;
  const rawPrice = Number(product?.selling_price ?? product?.price ?? 0);
  const priceSuffix = rawPrice > 0 ? ` — $${rawPrice.toFixed(2)}` : "";
  const description = product?.description
    ? String(product.description).slice(0, 160)
    : `Shop ${productName} online at ${branding.name}.`;
  const v = encodeURIComponent(branding.version);
  const ogUrl = `/api/og?mode=product&slug=${encodeURIComponent(slug)}&v=${v}`;

  return {
    title: `${productName}${priceSuffix}`,
    description,
    openGraph: {
      type: "website",
      title: `${productName}${priceSuffix} · ${branding.name}`,
      description,
      url: `${origin}/products/${encodeURIComponent(slug)}`,
      images: [
        {
          url: ogUrl,
          width: 1200,
          height: 630,
          alt: `${productName} at ${branding.name}`,
        },
      ],
    },
    twitter: {
      card: "summary_large_image",
      title: `${productName}${priceSuffix} · ${branding.name}`,
      description,
      images: [ogUrl],
    },
  };
}

export default function StorefrontProductDetailLayout({
  children,
}: {
  children: ReactNode;
}) {
  return <>{children}</>;
}
