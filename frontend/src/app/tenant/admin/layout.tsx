import type { Metadata } from "next";
import type { ReactNode } from "react";
import { headers } from "next/headers";
import {
  buildRequestOrigin,
  fetchHostBranding,
  resolveRequestHost,
} from "@/lib/seo/branding-metadata";

export async function generateMetadata(): Promise<Metadata> {
  const hdrs = await headers();
  const host = resolveRequestHost(hdrs);
  const origin = buildRequestOrigin(hdrs);
  const branding = await fetchHostBranding(host, "tenant");
  const v = encodeURIComponent(branding.version);

  return {
    metadataBase: new URL(origin),
    title: {
      default: `${branding.name} — Store Workspace`,
      template: `%s · ${branding.name}`,
    },
    manifest: branding.pwaInstallable ? "/manifest.webmanifest?surface=workspace" : null,
    appleWebApp: {
      capable: branding.pwaInstallable,
      statusBarStyle: "default",
      title: `${branding.name} Workspace`,
    },
    icons: {
      icon: [
        { url: `/api/favicon?format=svg&surface=workspace&v=${v}`, type: "image/svg+xml" },
        {
          url: `/api/favicon?format=png&size=32&surface=workspace&v=${v}`,
          sizes: "32x32",
          type: "image/png",
        },
      ],
      apple: [
        {
          url: `/api/favicon?format=png&size=180&purpose=apple&surface=workspace&v=${v}`,
          sizes: "180x180",
          type: "image/png",
        },
      ],
    },
  };
}

export default function TenantAdminLayout({ children }: { children: ReactNode }) {
  return <>{children}</>;
}
