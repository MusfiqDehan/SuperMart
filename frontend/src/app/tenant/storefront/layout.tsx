import type { Metadata } from "next";
import type { ReactNode } from "react";
import { headers } from "next/headers";
import { serverApiFetch } from "@/lib/api/server";
import { normalizeStorefrontConfig, type StorefrontCategory } from "@/themes/schema";
import { StorefrontShell } from "@/components/storefront/storefront-shell";
import { buildBrandCssText } from "@/lib/theme/brand-palette";
import {
  buildRequestOrigin,
  fetchHostBranding,
  resolveRequestHost,
  type TenantAppReleases,
} from "@/lib/seo/branding-metadata";
import {
  StorefrontUnavailableView,
  SuspendedStorefrontView,
  UnknownStorefrontView,
} from "@/components/tenant/tenant-error-views";

interface ResolvedTenant {
  scope?: string;
  resolved?: boolean;
  name?: string;
  slug?: string;
  status?: string;
  is_enabled?: boolean;
  allows_entry?: boolean;
  storefront_enabled?: boolean;
  pwa_installable?: boolean;
  active_theme?: string;
  storefront_logo?: { url?: string } | null;
  company_logo?: { url?: string } | null;
  app_releases?: TenantAppReleases;
}

export async function generateMetadata(): Promise<Metadata> {
  const hdrs = await headers();
  const host = resolveRequestHost(hdrs);
  const origin = buildRequestOrigin(hdrs);
  const branding = await fetchHostBranding(host, "tenant");
  const v = encodeURIComponent(branding.version);
  const ogUrl = `/api/og?v=${v}`;

  return {
    metadataBase: new URL(origin),
    title: {
      default: branding.name,
      template: `%s · ${branding.name}`,
    },
    description: branding.tagline,
    manifest: branding.pwaInstallable ? "/manifest.webmanifest?surface=storefront" : null,
    appleWebApp: {
      capable: branding.pwaInstallable,
      statusBarStyle: "default",
      title: branding.name,
    },
    icons: {
      icon: [
        { url: `/api/favicon?format=svg&surface=storefront&v=${v}`, type: "image/svg+xml" },
        {
          url: `/api/favicon?format=png&size=32&surface=storefront&v=${v}`,
          sizes: "32x32",
          type: "image/png",
        },
      ],
      shortcut: [
        { url: `/api/favicon?format=png&size=32&surface=storefront&v=${v}`, type: "image/png" },
      ],
      apple: [
        {
          url: `/api/favicon?format=png&size=180&purpose=apple&surface=storefront&v=${v}`,
          sizes: "180x180",
          type: "image/png",
        },
      ],
    },
    openGraph: {
      title: branding.name,
      description: branding.tagline,
      siteName: branding.name,
      type: "website",
      url: origin,
      images: [
        {
          url: ogUrl,
          width: 1200,
          height: 630,
          alt: `${branding.name} — ${branding.tagline}`,
        },
      ],
    },
    twitter: {
      card: "summary_large_image",
      title: branding.name,
      description: branding.tagline,
      images: [ogUrl],
    },
  };
}

export default async function TenantStorefrontLayout({
  children,
}: {
  children: ReactNode;
}) {
  const hdrs = await headers();
  const host = resolveRequestHost(hdrs).split(":")[0] || "";

  // Fire all three public tenant reads in parallel with short public revalidation.
  const [resolved, configRes, categoriesRes] = await Promise.all([
    serverApiFetch<ResolvedTenant>("tenancy/public/resolve", {
      query: host ? { host } : undefined,
      forwardAuth: false,
      revalidate: 30,
    }).catch(() => null),
    serverApiFetch<Record<string, unknown>>("ecommerce/storefront/config", {
      forwardAuth: false,
      revalidate: 30,
    }).catch(() => null),
    serverApiFetch<Record<string, unknown>>("ecommerce/storefront/categories", {
      forwardAuth: false,
      revalidate: 30,
    }).catch(() => null),
  ]);

  if (!resolved || resolved.resolved === false || resolved.scope === "public") {
    return <UnknownStorefrontView host={host} />;
  }

  if (
    resolved.status === "suspended" ||
    resolved.is_enabled === false ||
    resolved.allows_entry === false
  ) {
    return <SuspendedStorefrontView storeName={resolved.name} />;
  }

  if (resolved.storefront_enabled === false) {
    return <StorefrontUnavailableView storeName={resolved.name} />;
  }

  const config = normalizeStorefrontConfig(configRes);
  if (resolved.name && (!config.storeName || config.storeName === "SuperMart Store")) {
    config.storeName = resolved.name;
  }
  const resolvedPrimary = (resolved as { primary_color?: string }).primary_color;
  const resolvedSecondary = (resolved as { secondary_color?: string }).secondary_color;
  if (resolvedPrimary) config.primaryColor = resolvedPrimary;
  if (resolvedSecondary) config.secondaryColor = resolvedSecondary;
  const resolvedStorefrontLogo = resolved.storefront_logo?.url;
  const resolvedCompanyLogo = resolved.company_logo?.url;
  const preferredLogo = resolvedStorefrontLogo || resolvedCompanyLogo;
  if (preferredLogo) config.logoUrl = preferredLogo;

  const ssrBrandCss = buildBrandCssText(config.primaryColor, config.secondaryColor, ":root");

  const rawCategories = Array.isArray(categoriesRes?.items)
    ? (categoriesRes.items as Array<Record<string, unknown>>)
    : Array.isArray(categoriesRes)
    ? (categoriesRes as Array<Record<string, unknown>>)
    : [];

  const categories: StorefrontCategory[] = rawCategories.map((c) => ({
    id: String(c.id ?? ""),
    name: String(c.name ?? "Category"),
    slug: c.slug ? String(c.slug) : undefined,
    product_count: c.product_count !== undefined ? Number(c.product_count) : undefined,
  }));

  return (
    <>
      <style id="supermart-ssr-brand-theme" dangerouslySetInnerHTML={{ __html: ssrBrandCss }} />
      <StorefrontShell
        initialConfig={config}
        categories={categories}
        pwaInstallable={Boolean(resolved.pwa_installable)}
        appReleases={resolved.app_releases}
      >
        {children}
      </StorefrontShell>
    </>
  );
}
