"use client";

import { useQuery } from "@tanstack/react-query";
import { storefrontApi } from "@/lib/api/modules/storefront.api";
import { queryKeys } from "@/lib/api/query-keys";
import { useStorefrontContext } from "@/components/storefront/storefront-shell";
import { getThemeDefinition } from "@/themes/registry";
import { normalizeProduct } from "@/themes/schema";
import { Skeleton } from "@/components/ui/skeleton";

function mapList(raw: unknown) {
  return Array.isArray(raw)
    ? (raw as Array<Record<string, unknown>>).map(normalizeProduct)
    : [];
}

export function StorefrontHomeClient({
  initialHome,
  initialCatalogItems,
}: {
  initialHome: Record<string, unknown> | null;
  initialCatalogItems: Array<Record<string, unknown>> | null;
}) {
  const { config, categories } = useStorefrontContext();
  const theme = getThemeDefinition(config.activeTheme);
  const HomeBody = theme.HomeBody;

  const { data: homeData, isLoading } = useQuery({
    queryKey: queryKeys.ecommerce.home,
    queryFn: () => storefrontApi.getHome(),
    initialData: initialHome ?? undefined,
    staleTime: 60_000,
  });

  const homeFeatured = mapList(homeData?.featured_products ?? homeData?.featured);
  const homeNew = mapList(homeData?.new_arrivals);
  const homeBest = mapList(homeData?.best_sellers);
  const needsFallback =
    !isLoading &&
    (homeFeatured.length === 0 || homeNew.length === 0 || homeBest.length === 0);

  const { data: fallbackCatalog, isLoading: fallbackLoading } = useQuery({
    queryKey: queryKeys.ecommerce.catalog({ page_size: 12 }),
    queryFn: () => storefrontApi.listCatalog({ page_size: 12 }),
    initialData: initialCatalogItems
      ? { items: initialCatalogItems, pagination: undefined }
      : undefined,
    enabled: needsFallback,
    staleTime: 60_000,
  });

  if (
    !initialHome &&
    (isLoading || (needsFallback && fallbackLoading && !fallbackCatalog))
  ) {
    return (
      <div className="mx-auto max-w-7xl space-y-6 px-4 py-10 sm:px-6">
        <Skeleton className="h-64 w-full rounded-2xl" />
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-60 w-full rounded-xl" />
          ))}
        </div>
      </div>
    );
  }

  const catalogItems = (fallbackCatalog?.items ?? []).map(normalizeProduct);
  const featured = homeFeatured.length > 0 ? homeFeatured : catalogItems.slice(0, 8);
  const newArrivals = homeNew.length > 0 ? homeNew : catalogItems.slice(0, 8);
  const bestSellers = homeBest.length > 0 ? homeBest : catalogItems.slice(0, 8);

  return (
    <HomeBody
      config={config}
      categories={categories}
      featured={featured}
      newArrivals={newArrivals}
      bestSellers={bestSellers}
    />
  );
}
