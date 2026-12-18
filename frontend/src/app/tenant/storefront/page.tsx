import { serverApiFetch } from "@/lib/api/server";
import { StorefrontHomeClient } from "@/components/storefront/storefront-home-client";

export default async function StorefrontHomePage() {
  const [initialHome, initialCatalogRaw] = await Promise.all([
    serverApiFetch<Record<string, unknown>>("ecommerce/storefront/home", {
      forwardAuth: false,
      revalidate: 30,
    }).catch(() => null),
    serverApiFetch<Record<string, unknown>>("ecommerce/storefront/catalog", {
      query: { page_size: 12 },
      forwardAuth: false,
      revalidate: 30,
    }).catch(() => null),
  ]);

  const initialCatalogItems = Array.isArray(initialCatalogRaw)
    ? (initialCatalogRaw as Array<Record<string, unknown>>)
    : Array.isArray(initialCatalogRaw?.items)
      ? (initialCatalogRaw.items as Array<Record<string, unknown>>)
      : Array.isArray(initialCatalogRaw?.results)
        ? (initialCatalogRaw.results as Array<Record<string, unknown>>)
        : null;

  return (
    <StorefrontHomeClient
      initialHome={initialHome}
      initialCatalogItems={initialCatalogItems}
    />
  );
}
