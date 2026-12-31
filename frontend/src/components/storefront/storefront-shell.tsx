"use client";

import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { toast } from "sonner";
import {
  isValidThemeKey,
  normalizeStorefrontConfig,
  type StorefrontCategory,
  type StorefrontConfig,
} from "@/themes/schema";
import { getThemeDefinition } from "@/themes/registry";
import { CartDrawer } from "@/themes/shared/commerce-primitives";
import { BrandThemeSync } from "@/components/brand/brand-theme-sync";
import { PwaInstallBanner } from "@/components/pwa/install-prompt";
import { MetaSocialDock } from "@/components/storefront/meta-social-dock";
import type { TenantAppReleases } from "@/lib/seo/branding-metadata";
import { storefrontApi } from "@/lib/api/modules/storefront.api";
import { useStorefrontCartStore } from "@/stores/storefront-cart.store";

interface StorefrontContextValue {
  config: StorefrontConfig;
  categories: StorefrontCategory[];
  pwaInstallable: boolean;
  appReleases?: TenantAppReleases;
}

const StorefrontContext = createContext<StorefrontContextValue>({
  config: normalizeStorefrontConfig(null),
  categories: [],
  pwaInstallable: false,
  appReleases: undefined,
});

export function useStorefrontContext() {
  return useContext(StorefrontContext);
}

export function StorefrontShell({
  initialConfig,
  categories,
  pwaInstallable = false,
  appReleases,
  children,
}: {
  initialConfig: StorefrontConfig;
  categories: StorefrontCategory[];
  pwaInstallable?: boolean;
  appReleases?: TenantAppReleases;
  children: ReactNode;
}) {
  const [config, setConfig] = useState<StorefrontConfig>(initialConfig);
  const replaceFromServer = useStorefrontCartStore((s) => s.replaceFromServer);

  // Support Visual Builder postMessage live updates & ?themePreview= query param
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const tp = params.get("themePreview");
    if (isValidThemeKey(tp)) {
      setConfig((prev) => ({ ...prev, activeTheme: tp }));
    }

    const onMessage = (ev: MessageEvent) => {
      if (ev.origin !== window.location.origin) return;
      if (ev.data?.type === "SUPERMART_STOREFRONT_PREVIEW" && ev.data.config) {
        setConfig((prev) => ({
          ...normalizeStorefrontConfig({ published_config: ev.data.config }),
          socialDock: prev.socialDock,
        }));
      }
    };
    window.addEventListener("message", onMessage);
    return () => window.removeEventListener("message", onMessage);
  }, []);

  // Offline-to-online cart synchronization (reads store snapshot on demand so
  // cart mutations do not re-render the entire storefront shell tree).
  useEffect(() => {
    const handleOnline = async () => {
      const currentItems = useStorefrontCartStore.getState().items;
      if (currentItems.length === 0) return;
      try {
        const res = await storefrontApi.syncOfflineCart(
          currentItems.map((i) => ({
            product_id: i.productId,
            variant_id: i.variantId ?? null,
            quantity: i.quantity,
          }))
        );
        const adjustments = Array.isArray(res.adjustments) ? res.adjustments : [];
        if (adjustments.length > 0) {
          toast.warning(
            `Your cart was synced with ${adjustments.length} stock or price update(s).`
          );
        }
        const serverItems = Array.isArray(res.items)
          ? (res.items as Array<Record<string, unknown>>)
          : null;
        if (serverItems) {
          replaceFromServer(
            serverItems.map((si) => ({
              productId: String(si.product_id ?? si.product ?? ""),
              variantId: si.variant_id ? String(si.variant_id) : undefined,
              name: String(si.product_name ?? si.name ?? "Product"),
              unitPrice: Number(si.unit_price ?? si.price ?? 0),
              quantity: Number(si.quantity ?? 1),
              imageUrl: si.image_url ? String(si.image_url) : undefined,
            }))
          );
        }
      } catch {
        // retry on next online event or checkout
      }
    };
    window.addEventListener("online", handleOnline);
    return () => window.removeEventListener("online", handleOnline);
  }, [replaceFromServer]);

  const contextValue = useMemo(
    () => ({ config, categories, pwaInstallable, appReleases }),
    [appReleases, categories, config, pwaInstallable]
  );

  const theme = useMemo(() => getThemeDefinition(config.activeTheme), [config.activeTheme]);
  const Header = theme.Header;
  const Footer = theme.Footer;

  return (
    <StorefrontContext.Provider value={contextValue}>
      <BrandThemeSync
        primaryColor={config.primaryColor}
        secondaryColor={config.secondaryColor}
      />
      <div
        className="flex min-h-screen flex-col bg-background text-foreground"
        style={
          {
            "--store-primary": config.primaryColor,
            "--store-secondary": config.secondaryColor,
          } as React.CSSProperties
        }
      >
        <Header config={config} categories={categories} />
        <PwaInstallBanner
          surface="storefront"
          appName={config.storeName}
          enabled={pwaInstallable}
          releases={appReleases?.storefront}
          className="mx-auto mt-3 w-[calc(100%-2rem)] max-w-7xl"
        />
        <main className="flex-1">{children}</main>
        <Footer config={config} />
        <CartDrawer currency={config.currency} />
        <MetaSocialDock dock={config.socialDock} />
      </div>
    </StorefrontContext.Provider>
  );
}
