"use client";

import { useState, Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useDebouncedValue } from "@/lib/hooks/use-debounced-value";
import { storefrontApi } from "@/lib/api/modules/storefront.api";
import { queryKeys } from "@/lib/api/query-keys";
import { useStorefrontContext } from "@/components/storefront/storefront-shell";
import { normalizeProduct } from "@/themes/schema";
import {
  ProductFilters,
  ProductGrid,
  SearchBar,
} from "@/themes/shared/commerce-primitives";
import { Skeleton } from "@/components/ui/skeleton";

function CatalogInner() {
  const searchParams = useSearchParams();
  const { config, categories } = useStorefrontContext();

  const initialSearch = searchParams.get("search") || "";
  const initialCategory = searchParams.get("category") || "";

  const [category, setCategory] = useState(initialCategory);
  const [sort, setSort] = useState("");
  const [minPrice, setMinPrice] = useState("");
  const [maxPrice, setMaxPrice] = useState("");
  const debouncedMinPrice = useDebouncedValue(minPrice, 250);
  const debouncedMaxPrice = useDebouncedValue(maxPrice, 250);

  const queryParams = {
    search: initialSearch || undefined,
    category: category || undefined,
    sort: sort || undefined,
    min_price: debouncedMinPrice || undefined,
    max_price: debouncedMaxPrice || undefined,
  };

  const { data, isLoading } = useQuery({
    queryKey: queryKeys.ecommerce.catalog(queryParams),
    queryFn: () => storefrontApi.listCatalog(queryParams),
    placeholderData: keepPreviousData,
  });

  const products = (data?.items ?? []).map(normalizeProduct);

  return (
    <div className="mx-auto max-w-7xl space-y-6 px-4 py-8 sm:px-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <h1 className="font-heading text-3xl font-bold text-foreground">
            {initialSearch ? `Search: "${initialSearch}"` : "Shop All Products"}
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            {products.length} item(s) available for delivery
          </p>
        </div>
        <SearchBar className="sm:w-72" />
      </div>

      <ProductFilters
        categories={categories}
        selectedCategory={category}
        onCategoryChange={setCategory}
        sort={sort}
        onSortChange={setSort}
        minPrice={minPrice}
        maxPrice={maxPrice}
        onPriceChange={(min, max) => {
          setMinPrice(min);
          setMaxPrice(max);
        }}
      />

      {isLoading ? (
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          {Array.from({ length: 8 }).map((_, i) => (
            <Skeleton key={i} className="h-64 w-full rounded-xl" />
          ))}
        </div>
      ) : (
        <ProductGrid
          products={products}
          currency={config.currency}
          variant={config.activeTheme}
        />
      )}
    </div>
  );
}

export default function StorefrontCatalogPage() {
  return (
    <Suspense fallback={<div className="mx-auto max-w-7xl px-4 py-12"><Skeleton className="h-96 w-full" /></div>}>
      <CatalogInner />
    </Suspense>
  );
}
