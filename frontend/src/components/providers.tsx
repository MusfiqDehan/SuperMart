"use client";

import * as React from "react";
import { ThemeProvider } from "next-themes";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Toaster } from "sonner";
import { registerServiceWorker } from "@/lib/pwa/register-sw";
import { OfflineBanner } from "@/components/pwa/offline-banner";
import { SwUpdateBanner } from "@/components/pwa/sw-update-banner";
import { WebVitalsReporter } from "@/components/observability/WebVitalsReporter";
import { PwaInstallProvider } from "@/lib/pwa/use-pwa-install";
import { tenantsApi } from "@/lib/api/modules/tenants.api";
import { classifyHost } from "@/lib/tenant/host";
import { applyBrandPaletteToDocument } from "@/lib/theme/brand-palette";

const BRAND_STORAGE_KEY = "supermart_platform_brand_colors";

function PlatformBrandBootstrap() {
  React.useEffect(() => {
    // Tenant subdomains & custom domains SSR their own brand palette;
    // avoid firing a redundant platform branding fetch or flashing platform colors.
    if (
      typeof window !== "undefined" &&
      classifyHost(window.location.host).kind !== "apex"
    ) {
      return;
    }
    let active = true;
    try {
      const cached = window.sessionStorage.getItem(BRAND_STORAGE_KEY);
      if (cached) {
        const parsed = JSON.parse(cached) as { primary?: string; secondary?: string };
        if (parsed.primary) {
          applyBrandPaletteToDocument(parsed.primary, parsed.secondary);
        }
      }
    } catch {
      // ignore storage errors
    }

    tenantsApi
      .getPublicBranding()
      .then((res) => {
        if (!active || !res?.primary_color) return;
        applyBrandPaletteToDocument(res.primary_color, res.secondary_color);
        try {
          window.sessionStorage.setItem(
            BRAND_STORAGE_KEY,
            JSON.stringify({ primary: res.primary_color, secondary: res.secondary_color })
          );
        } catch {
          // ignore
        }
      })
      .catch(() => {
        // fallback to CSS default violet tokens
      });

    return () => {
      active = false;
    };
  }, []);

  return null;
}

export function AppProviders({ children }: { children: React.ReactNode }) {
  const [queryClient] = React.useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 60_000,
            gcTime: 10 * 60_000,
            retry: (failureCount, error) => {
              const status = (error as { status?: number })?.status;
              if (status && status >= 400 && status < 500) return false;
              return failureCount < 1;
            },
            refetchOnWindowFocus: false,
            refetchOnReconnect: false,
          },
        },
      })
  );

  React.useEffect(() => {
    registerServiceWorker();
  }, []);

  return (
    <ThemeProvider attribute="class" defaultTheme="system" enableSystem disableTransitionOnChange>
      <QueryClientProvider client={queryClient}>
        <PwaInstallProvider>
          <PlatformBrandBootstrap />
          <WebVitalsReporter />
          <OfflineBanner />
          <SwUpdateBanner />
          {children}
          <Toaster
            position="top-right"
            richColors
            closeButton
            offset={{ top: 68, right: 20 }}
            mobileOffset={{ top: 64, right: 12 }}
          />
        </PwaInstallProvider>
      </QueryClientProvider>
    </ThemeProvider>
  );
}
