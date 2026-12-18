"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import {
  Heart,
  Minus,
  Package,
  Plus,
  Search,
  ShoppingBag,
  Trash2,
  X,
} from "lucide-react";
import { storefrontApi } from "@/lib/api/modules/storefront.api";
import { useStorefrontCartStore } from "@/stores/storefront-cart.store";
import { formatMoney, mediaUrl } from "@/lib/utils/format";
import { cn } from "@/lib/utils/cn";
import type { StorefrontCategory, StorefrontProduct } from "@/themes/schema";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";

export function PriceDisplay({
  price,
  discountPrice,
  currency = "USD",
  className,
}: {
  price: number;
  discountPrice?: number | null;
  currency?: string;
  className?: string;
}) {
  const hasDiscount =
    discountPrice !== null && discountPrice !== undefined && discountPrice > 0 && discountPrice < price;
  return (
    <div className={cn("flex items-baseline gap-2 font-mono tabular-nums", className)}>
      <span className="font-bold text-foreground">
        {formatMoney(hasDiscount ? discountPrice! : price, currency)}
      </span>
      {hasDiscount ? (
        <span className="text-xs text-muted-foreground line-through">
          {formatMoney(price, currency)}
        </span>
      ) : null}
    </div>
  );
}

export function ProductCard({
  product,
  currency = "USD",
  variant = "supermarket",
  priority = false,
}: {
  product: StorefrontProduct;
  currency?: string;
  variant?: "supermarket" | "minimal" | "boutique" | "marketplace";
  priority?: boolean;
}) {
  const addOrIncrement = useStorefrontCartStore((s) => s.addOrIncrement);
  const openDrawer = useStorefrontCartStore((s) => s.openDrawer);
  const [busy, setBusy] = useState(false);

  const href = `/products/${encodeURIComponent(product.slug || product.id)}`;
  const effectivePrice =
    product.discount_price && product.discount_price < product.selling_price
      ? product.discount_price
      : product.selling_price;
  const outOfStock = product.stock_quantity !== undefined && product.stock_quantity <= 0;

  async function handleAddToCart() {
    setBusy(true);
    addOrIncrement({
      productId: product.id,
      name: product.name,
      unitPrice: effectivePrice,
      imageUrl: product.image_url,
      quantity: 1,
    });
    try {
      await storefrontApi.addToCart({ product_id: product.id, quantity: 1 });
      toast.success(`${product.name} added to cart.`);
      openDrawer();
    } catch {
      // Offline or unauthenticated fallback: item stays queued locally in Zustand for sync on reconnect
      toast.info(`${product.name} saved to your local cart.`);
      openDrawer();
    } finally {
      setBusy(false);
    }
  }

  async function handleWishlist() {
    try {
      await storefrontApi.addToWishlist(product.id);
      toast.success("Saved to wishlist.");
    } catch {
      toast.info("Sign in to your customer account to save wishlists.");
    }
  }

  return (
    <article
      className={cn(
        "group flex flex-col justify-between overflow-hidden transition-all",
        variant === "supermarket" &&
          "rounded-xl border border-border bg-card p-3 hover:border-primary/40 hover:shadow-sm",
        variant === "minimal" && "border-b border-border/70 pb-4",
        variant === "boutique" &&
          "rounded-2xl border border-border/80 bg-card p-4 shadow-xs hover:shadow-md",
        variant === "marketplace" &&
          "rounded-lg border border-border bg-card p-3 hover:border-primary/50"
      )}
    >
      <div>
        <div className="relative aspect-square overflow-hidden rounded-lg bg-surface-subtle">
          <Link href={href} className="block h-full w-full">
            {product.image_url ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                src={mediaUrl(product.image_url)}
                alt={product.name}
                className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-105"
                loading={priority ? "eager" : "lazy"}
                decoding="async"
                fetchPriority={priority ? "high" : undefined}
              />
            ) : (
              <div className="flex h-full w-full items-center justify-center text-muted-foreground/50">
                <Package className="h-10 w-10" />
              </div>
            )}
          </Link>
          <button
            type="button"
            onClick={handleWishlist}
            aria-label={`Save ${product.name} to wishlist`}
            className="absolute right-2 top-2 flex h-8 w-8 items-center justify-center rounded-full border border-border/80 bg-card/90 text-muted-foreground backdrop-blur-xs transition-colors hover:text-destructive"
          >
            <Heart className="h-3.5 w-3.5" />
          </button>
          {outOfStock ? (
            <span className="absolute left-2 top-2 rounded bg-destructive px-2 py-0.5 text-[10px] font-semibold text-destructive-foreground">
              Out of Stock
            </span>
          ) : null}
        </div>

        <div className="mt-3">
          {product.category_name ? (
            <p className="text-[11px] font-medium uppercase tracking-wider text-muted-foreground">
              {product.category_name}
            </p>
          ) : null}
          <Link
            href={href}
            className={cn(
              "mt-0.5 line-clamp-2 font-semibold text-foreground hover:text-primary",
              variant === "boutique" ? "font-heading text-base" : "text-sm"
            )}
          >
            {product.name}
          </Link>
        </div>
      </div>

      <div className="mt-3 flex items-center justify-between gap-2 pt-2">
        <PriceDisplay
          price={product.selling_price}
          discountPrice={product.discount_price}
          currency={currency}
          className="text-sm"
        />
        <Button
          size="sm"
          disabled={outOfStock || busy}
          onClick={handleAddToCart}
          className="h-8 gap-1 px-2.5 text-xs"
        >
          <Plus className="h-3.5 w-3.5" />
          Add
        </Button>
      </div>
    </article>
  );
}

export function ProductGrid({
  products,
  currency = "USD",
  variant = "supermarket",
}: {
  products: StorefrontProduct[];
  currency?: string;
  variant?: "supermarket" | "minimal" | "boutique" | "marketplace";
}) {
  if (products.length === 0) {
    return (
      <div className="rounded-xl border border-dashed border-border bg-card/60 py-14 text-center text-sm text-muted-foreground">
        No products available in this collection yet.
      </div>
    );
  }

  return (
    <div
      className={cn(
        "grid gap-4",
        variant === "supermarket" && "grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5",
        variant === "minimal" && "grid-cols-1 gap-8 sm:grid-cols-2 lg:grid-cols-3",
        variant === "boutique" && "grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3",
        variant === "marketplace" && "grid-cols-2 sm:grid-cols-3 lg:grid-cols-4"
      )}
    >
      {products.map((p) => (
        <ProductCard key={p.id} product={p} currency={currency} variant={variant} />
      ))}
    </div>
  );
}

export function ProductGallery({
  images,
  alt,
}: {
  images: Array<{ url: string }>;
  alt: string;
}) {
  const [activeIdx, setActiveIdx] = useState(0);
  const current = images[activeIdx]?.url;

  return (
    <div className="space-y-3">
      <div className="aspect-square overflow-hidden rounded-2xl border border-border bg-surface-subtle">
        {current ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={mediaUrl(current)} alt={alt} className="h-full w-full object-cover" />
        ) : (
          <div className="flex h-full w-full items-center justify-center text-muted-foreground/40">
            <Package className="h-16 w-16" />
          </div>
        )}
      </div>
      {images.length > 1 ? (
        <div className="flex gap-2 overflow-x-auto pb-1">
          {images.map((img, i) => (
            <button
              key={`${img.url}-${i}`}
              type="button"
              onClick={() => setActiveIdx(i)}
              className={cn(
                "h-16 w-16 shrink-0 overflow-hidden rounded-lg border",
                activeIdx === i ? "border-primary ring-2 ring-primary/30" : "border-border"
              )}
            >
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={mediaUrl(img.url)} alt="" className="h-full w-full object-cover" />
            </button>
          ))}
        </div>
      ) : null}
    </div>
  );
}

export function CategoryList({
  categories,
  variant = "pills",
}: {
  categories: StorefrontCategory[];
  variant?: "pills" | "cards" | "sidebar";
}) {
  if (categories.length === 0) return null;

  if (variant === "sidebar") {
    return (
      <ul className="space-y-1 text-sm">
        <li>
          <Link
            href="/products"
            className="block rounded-md px-2.5 py-1.5 font-medium text-foreground hover:bg-surface-subtle"
          >
            All Departments
          </Link>
        </li>
        {categories.map((cat) => (
          <li key={cat.id}>
            <Link
              href={`/products?category=${encodeURIComponent(cat.id)}`}
              className="flex items-center justify-between rounded-md px-2.5 py-1.5 text-muted-foreground hover:bg-surface-subtle hover:text-foreground"
            >
              <span>{cat.name}</span>
              {cat.product_count !== undefined ? (
                <span className="font-mono text-xs">{cat.product_count}</span>
              ) : null}
            </Link>
          </li>
        ))}
      </ul>
    );
  }

  if (variant === "cards") {
    return (
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        {categories.map((cat) => (
          <Link
            key={cat.id}
            href={`/products?category=${encodeURIComponent(cat.id)}`}
            className="rounded-xl border border-border bg-card p-4 text-center transition-colors hover:border-primary/40 hover:bg-primary-soft/20"
          >
            <p className="font-heading text-sm font-semibold text-foreground">{cat.name}</p>
            {cat.product_count !== undefined ? (
              <p className="mt-1 text-xs text-muted-foreground">{cat.product_count} items</p>
            ) : null}
          </Link>
        ))}
      </div>
    );
  }

  return (
    <div className="flex items-center gap-2 overflow-x-auto pb-1">
      <Link
        href="/products"
        className="shrink-0 rounded-full border border-border bg-card px-3.5 py-1.5 text-xs font-medium text-foreground hover:border-primary"
      >
        All Items
      </Link>
      {categories.map((cat) => (
        <Link
          key={cat.id}
          href={`/products?category=${encodeURIComponent(cat.id)}`}
          className="shrink-0 rounded-full border border-border bg-card px-3.5 py-1.5 text-xs font-medium text-foreground hover:border-primary"
        >
          {cat.name}
        </Link>
      ))}
    </div>
  );
}

export function SearchBar({
  placeholder = "Search products, aisles, brands...",
  className,
}: {
  placeholder?: string;
  className?: string;
}) {
  const router = useRouter();
  const [q, setQ] = useState("");
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        router.push(`/products${q.trim() ? `?search=${encodeURIComponent(q.trim())}` : ""}`);
      }}
      className={cn("relative flex w-full items-center", className)}
    >
      <Search className="pointer-events-none absolute left-3 h-4 w-4 text-muted-foreground" />
      <Input
        value={q}
        onChange={(e) => setQ(e.target.value)}
        placeholder={placeholder}
        className="pl-9"
      />
    </form>
  );
}

export function ProductFilters({
  categories,
  selectedCategory,
  onCategoryChange,
  sort,
  onSortChange,
  minPrice,
  maxPrice,
  onPriceChange,
}: {
  categories: StorefrontCategory[];
  selectedCategory: string;
  onCategoryChange: (id: string) => void;
  sort: string;
  onSortChange: (sort: string) => void;
  minPrice: string;
  maxPrice: string;
  onPriceChange: (min: string, max: string) => void;
}) {
  return (
    <div className="flex flex-wrap items-center gap-3 rounded-xl border border-border bg-card p-3">
      <Select
        value={selectedCategory}
        onChange={(e) => onCategoryChange(e.target.value)}
        className="h-9 w-44 text-xs"
        aria-label="Filter by category"
      >
        <option value="">All Categories</option>
        {categories.map((c) => (
          <option key={c.id} value={c.id}>{c.name}</option>
        ))}
      </Select>

      <div className="flex items-center gap-1.5">
        <Input
          type="number"
          placeholder="Min $"
          value={minPrice}
          onChange={(e) => onPriceChange(e.target.value, maxPrice)}
          className="h-9 w-24 text-xs"
        />
        <span className="text-xs text-muted-foreground">–</span>
        <Input
          type="number"
          placeholder="Max $"
          value={maxPrice}
          onChange={(e) => onPriceChange(minPrice, e.target.value)}
          className="h-9 w-24 text-xs"
        />
      </div>

      <Select
        value={sort}
        onChange={(e) => onSortChange(e.target.value)}
        className="ml-auto h-9 w-44 text-xs"
        aria-label="Sort products"
      >
        <option value="">Featured</option>
        <option value="price_asc">Price: Low to High</option>
        <option value="price_desc">Price: High to Low</option>
        <option value="newest">Newest Arrivals</option>
      </Select>
    </div>
  );
}

export function CheckoutSummary({
  subtotal,
  discount = 0,
  shipping = 0,
  currency = "USD",
}: {
  subtotal: number;
  discount?: number;
  shipping?: number;
  currency?: string;
}) {
  const total = Math.max(0, subtotal - discount + shipping);
  return (
    <div className="space-y-2 rounded-xl border border-border bg-card p-5 text-sm">
      <div className="flex justify-between text-muted-foreground">
        <span>Subtotal</span>
        <span className="font-mono">{formatMoney(subtotal, currency)}</span>
      </div>
      {discount > 0 ? (
        <div className="flex justify-between text-success">
          <span>Discount</span>
          <span className="font-mono">-{formatMoney(discount, currency)}</span>
        </div>
      ) : null}
      <div className="flex justify-between text-muted-foreground">
        <span>Delivery</span>
        <span className="font-mono">
          {shipping === 0 ? "Free" : formatMoney(shipping, currency)}
        </span>
      </div>
      <div className="flex justify-between border-t border-border pt-3 text-base font-bold text-foreground">
        <span>Total</span>
        <span className="font-mono">{formatMoney(total, currency)}</span>
      </div>
    </div>
  );
}

export function CartDrawer({ currency = "USD" }: { currency?: string }) {
  const { items, drawerOpen, closeDrawer, setQuantity, removeItem } =
    useStorefrontCartStore();

  if (!drawerOpen) return null;

  const subtotal = items.reduce((sum, i) => sum + i.unitPrice * i.quantity, 0);

  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <div className="fixed inset-0 bg-black/50 backdrop-blur-[1px]" onClick={closeDrawer} />
      <aside className="relative z-10 flex h-dvh w-full max-w-md flex-col border-l border-border bg-card shadow-xl">
        <div className="flex h-14 items-center justify-between border-b border-border px-5">
          <div className="flex items-center gap-2 font-heading text-base font-bold">
            <ShoppingBag className="h-4 w-4 text-primary" />
            Shopping Cart ({items.reduce((s, i) => s + i.quantity, 0)})
          </div>
          <button
            type="button"
            onClick={closeDrawer}
            className="rounded-md p-1.5 text-muted-foreground hover:bg-surface-subtle"
            aria-label="Close cart drawer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-5">
          {items.length === 0 ? (
            <div className="py-16 text-center text-sm text-muted-foreground">
              Your cart is empty. Add groceries or products to start shopping.
            </div>
          ) : (
            <div className="space-y-3">
              {items.map((item) => (
                <div
                  key={`${item.productId}-${item.variantId ?? ""}`}
                  className="flex items-center justify-between gap-3 rounded-xl border border-border bg-background p-3"
                >
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-semibold text-foreground">{item.name}</p>
                    <p className="font-mono text-xs text-muted-foreground">
                      {formatMoney(item.unitPrice, currency)}
                    </p>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <Button
                      size="icon"
                      variant="outline"
                      className="h-7 w-7"
                      onClick={() =>
                        setQuantity(item.productId, item.quantity - 1, item.variantId)
                      }
                    >
                      <Minus className="h-3 w-3" />
                    </Button>
                    <span className="w-6 text-center font-mono text-xs">{item.quantity}</span>
                    <Button
                      size="icon"
                      variant="outline"
                      className="h-7 w-7"
                      onClick={() =>
                        setQuantity(item.productId, item.quantity + 1, item.variantId)
                      }
                    >
                      <Plus className="h-3 w-3" />
                    </Button>
                    <Button
                      size="icon"
                      variant="ghost"
                      className="h-7 w-7"
                      onClick={() => removeItem(item.productId, item.variantId)}
                    >
                      <Trash2 className="h-3.5 w-3.5 text-destructive" />
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="space-y-3 border-t border-border p-5">
          <div className="flex items-center justify-between text-sm font-bold">
            <span>Estimated Subtotal</span>
            <span className="font-mono">{formatMoney(subtotal, currency)}</span>
          </div>
          <div className="grid grid-cols-2 gap-2">
            <Link href="/cart" onClick={closeDrawer}>
              <Button variant="outline" className="w-full">
                View Cart
              </Button>
            </Link>
            <Link href="/checkout" onClick={closeDrawer}>
              <Button className="w-full" disabled={items.length === 0}>
                Checkout
              </Button>
            </Link>
          </div>
        </div>
      </aside>
    </div>
  );
}
