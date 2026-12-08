import { memo, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Search } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { PosBarcodeScanField } from "@/components/pos/PosBarcodeScanField";
import type { CategoryTab } from "@/hooks/usePosCategories";
import { usePosBarcodeWedge } from "@/hooks/usePosBarcodeWedge";
import { DEFAULT_POS_PRODUCT_IMAGE } from "@/lib/media";
import { POS_PRODUCT_SEARCH_ID } from "@/lib/posBarcodeWedge";
import { apiRowToPosProduct, type PosProduct } from "@/lib/posProductMapping";
import type { PosProductRow } from "@/lib/pos-types";
import { formatCurrency, parseCurrency } from "@/lib/currency";
import { cn } from "@/lib/utils";

type Props = {
  categories: CategoryTab[];
  activeTab: string;
  onTabChange: (id: string) => void;
  products: PosProductRow[];
  productsLoading: boolean;
  /** A refresh is in flight while previous results stay on screen. */
  productsFetching?: boolean;
  cartProductIds: Set<string>;
  onProductSelect: (product: PosProduct) => void;
  searchQuery: string;
  onSearchChange: (q: string) => void;
  onBarcodeScan: (code: string) => void;
};

// Cards rendered initially / added per scroll batch — keeps the mounted DOM
// bounded for large offline catalogs.
const RENDER_BATCH_SIZE = 60;

function ProductCardImage({ src, alt }: { src: string; alt: string }) {
  const [failedSrc, setFailedSrc] = useState<string | null>(null);
  // Derive from props instead of seeding state from them, so a changed URL does
  // not need a remount (the old code forced one with a composite key, which threw
  // away the decoded image and re-fetched it).
  const currentSrc = failedSrc === src ? DEFAULT_POS_PRODUCT_IMAGE : src;

  return (
    <div className="mb-2 aspect-[4/3] overflow-hidden rounded-md bg-muted">
      <img
        src={currentSrc}
        alt={alt}
        className="h-full w-full object-cover"
        // Products render as a long grid; without these every card fetched and
        // decoded a full-size remote image immediately, all at once.
        loading="lazy"
        decoding="async"
        onError={() => setFailedSrc(src)}
      />
    </div>
  );
}

type ProductCardProps = {
  product: PosProduct;
  selected: boolean;
  onSelect: (product: PosProduct) => void;
};

/**
 * Memoized so cart changes (which re-render the page) do not reconcile every card
 * in the grid. Relies on `product` identities being stable — see the useMemo in
 * PosProductsPanel — and on `onSelect` being a stable callback.
 */
const ProductCard = memo(function ProductCard({
  product,
  selected,
  onSelect,
}: ProductCardProps) {
  return (
    <button
      type="button"
      onClick={() => onSelect(product)}
      className={cn(
        "rounded-lg border bg-card p-3 text-left transition hover:ring-2 hover:ring-primary",
        selected && "border-primary bg-primary-100 ring-1 ring-primary",
        product.stockStatus === "out-of-stock" && "opacity-60",
      )}
    >
      <ProductCardImage src={product.imageSrc} alt={product.name} />
      <div className="mb-2 flex items-start justify-between gap-2">
        <p className="line-clamp-2 text-sm font-semibold text-secondary">
          {product.name}
        </p>
        <Badge
          variant={
            product.stockStatus === "in-stock"
              ? "success"
              : product.stockStatus === "low-stock"
                ? "default"
                : "outline"
          }
        >
          {product.stockStatus === "out-of-stock" ? "Out" : product.stockLabel}
        </Badge>
      </div>
      <p className="text-xs text-muted-foreground">{product.sku}</p>
      <p className="mt-2 text-base font-bold text-primary">
        {formatCurrency(parseCurrency(product.price))}
      </p>
    </button>
  );
});

export function PosProductsPanel({
  categories,
  activeTab,
  onTabChange,
  products,
  productsLoading,
  productsFetching = false,
  cartProductIds,
  onProductSelect,
  searchQuery,
  onSearchChange,
  onBarcodeScan,
}: Props) {
  // Mapping allocates a new object per row; unmemoized it ran on every render of
  // the page (cart clicks, status-message timers) and handed every card new props.
  const display = useMemo(() => products.map(apiRowToPosProduct), [products]);

  // Render the catalog incrementally: the full set lives in memory but only a
  // bounded window of cards mounts at once (offline cache holds up to 500 rows).
  const [visibleCount, setVisibleCount] = useState(RENDER_BATCH_SIZE);
  const sentinelRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    setVisibleCount(RENDER_BATCH_SIZE);
  }, [products, searchQuery]);

  const visibleProducts = useMemo(
    () => display.slice(0, visibleCount),
    [display, visibleCount],
  );
  const hasMore = visibleCount < display.length;

  useEffect(() => {
    if (!hasMore || !sentinelRef.current) return;
    const sentinel = sentinelRef.current;
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) {
          setVisibleCount((count) => count + RENDER_BATCH_SIZE);
        }
      },
      { rootMargin: "400px" },
    );
    observer.observe(sentinel);
    return () => observer.disconnect();
  }, [hasMore]);

  const clearSearch = useCallback(() => onSearchChange(""), [onSearchChange]);

  usePosBarcodeWedge({
    enabled: true,
    onScan: onBarcodeScan,
    clearSearch,
  });

  return (
    <Card className="flex min-h-0 flex-col overflow-hidden">
      <div className="space-y-3 border-b border-border p-4">
        <div className="relative">
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            id={POS_PRODUCT_SEARCH_ID}
            className="pl-9"
            placeholder="Search products or SKU"
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
          />
        </div>
        <PosBarcodeScanField onBarcodeScan={onBarcodeScan} />
        <Tabs value={activeTab} onValueChange={onTabChange}>
          <TabsList className="h-auto w-full flex-wrap justify-start bg-transparent p-0">
            {categories.map((cat) => (
              <TabsTrigger key={cat.id} value={cat.id} className="mb-1">
                {cat.name}
                <span className="ml-1 opacity-70">({cat.count})</span>
              </TabsTrigger>
            ))}
          </TabsList>
        </Tabs>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto p-4">
        {productsLoading ? (
          <p className="text-sm text-muted-foreground">Loading products…</p>
        ) : display.length === 0 ? (
          <p className="text-sm text-muted-foreground">No products found.</p>
        ) : (
          // Refreshing keeps the current grid mounted and just dims it, instead of
          // replacing it with a loading line and rebuilding it from scratch.
          <div
            className={cn(
              "grid grid-cols-2 gap-3 transition-opacity xl:grid-cols-3",
              productsFetching && "opacity-60",
            )}
            aria-busy={productsFetching}
          >
            {visibleProducts.map((product) => (
              <ProductCard
                key={product.id}
                product={product}
                selected={cartProductIds.has(product.id)}
                onSelect={onProductSelect}
              />
            ))}
          </div>
        )}
        {hasMore && !productsLoading && display.length > 0 && (
          <div ref={sentinelRef} aria-hidden="true" />
        )}
      </div>
    </Card>
  );
}
