"use client";

import { use, useState } from "react";
import Link from "next/link";
import { useMutation, useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { ArrowLeft, Heart, Minus, Plus, ShoppingBag, Star } from "lucide-react";
import { storefrontApi } from "@/lib/api/modules/storefront.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { useStorefrontContext } from "@/components/storefront/storefront-shell";
import { useStorefrontCartStore } from "@/stores/storefront-cart.store";
import { normalizeProduct } from "@/themes/schema";
import {
  PriceDisplay,
  ProductGallery,
  ProductGrid,
} from "@/themes/shared/commerce-primitives";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";

export default function StorefrontProductDetailPage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = use(params);
  const { config } = useStorefrontContext();
  const addOrIncrement = useStorefrontCartStore((s) => s.addOrIncrement);
  const openDrawer = useStorefrontCartStore((s) => s.openDrawer);

  const [qty, setQty] = useState(1);
  const [selectedVariant, setSelectedVariant] = useState<string | undefined>(undefined);
  const [reviewRating, setReviewRating] = useState(5);
  const [reviewComment, setReviewComment] = useState("");

  const { data, isLoading } = useQuery({
    queryKey: queryKeys.ecommerce.product(slug),
    queryFn: () => storefrontApi.getProduct(slug),
  });

  const reviewMut = useMutation({
    mutationFn: () =>
      storefrontApi.createReview({
        product_id: String(data?.id ?? slug),
        rating: reviewRating,
        comment: reviewComment,
      }),
    onSuccess: () => {
      toast.success("Review submitted for moderation.");
      setReviewComment("");
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Sign in to review products."),
  });

  if (isLoading) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6">
        <Skeleton className="h-96 w-full rounded-2xl" />
      </div>
    );
  }

  if (!data) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-16 text-center">
        <h1 className="font-heading text-2xl font-bold">Product not found</h1>
        <Link href="/products" className="mt-4 inline-block text-sm text-primary hover:underline">
          ← Browse all products
        </Link>
      </div>
    );
  }

  const product = normalizeProduct(data);
  const galleryImages =
    product.images && product.images.length > 0
      ? product.images
      : product.image_url
      ? [{ url: product.image_url }]
      : [];
  const related = Array.isArray(data.related_products)
    ? (data.related_products as Array<Record<string, unknown>>).map(normalizeProduct)
    : [];
  const effectivePrice =
    product.discount_price && product.discount_price < product.selling_price
      ? product.discount_price
      : product.selling_price;
  const outOfStock = product.stock_quantity !== undefined && product.stock_quantity <= 0;

  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "Product",
    name: product.name,
    sku: product.sku,
    description: product.description,
    offers: {
      "@type": "Offer",
      price: effectivePrice,
      priceCurrency: config.currency,
      availability: outOfStock
        ? "https://schema.org/OutOfStock"
        : "https://schema.org/InStock",
    },
  };

  async function handleAdd() {
    addOrIncrement({
      productId: product.id,
      variantId: selectedVariant,
      name: product.name,
      unitPrice: effectivePrice,
      imageUrl: product.image_url,
      quantity: qty,
    });
    try {
      await storefrontApi.addToCart({
        product_id: product.id,
        variant_id: selectedVariant ?? null,
        quantity: qty,
      });
      toast.success(`Added ${qty} × ${product.name} to cart.`);
      openDrawer();
    } catch {
      toast.info("Saved to local cart for offline sync.");
      openDrawer();
    }
  }

  return (
    <div className="mx-auto max-w-7xl space-y-16 px-4 py-8 sm:px-6">
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{
          __html: JSON.stringify(jsonLd)
            .replace(/</g, "\\u003c")
            .replace(/>/g, "\\u003e")
            .replace(/&/g, "\\u0026"),
        }}
      />

      <Link
        href="/products"
        className="inline-flex items-center gap-1.5 text-xs font-medium text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="h-3.5 w-3.5" /> Back to Catalog
      </Link>

      <div className="grid gap-10 lg:grid-cols-12">
        <div className="lg:col-span-6">
          <ProductGallery images={galleryImages} alt={product.name} />
        </div>

        <div className="space-y-6 lg:col-span-6">
          <div>
            {product.category_name ? (
              <p className="text-xs font-semibold uppercase tracking-wider text-primary">
                {product.category_name}
              </p>
            ) : null}
            <h1 className="mt-2 font-heading text-3xl font-bold tracking-tight text-foreground sm:text-4xl">
              {product.name}
            </h1>
            <div className="mt-3 flex items-center gap-3">
              <Badge variant={outOfStock ? "destructive" : "success"}>
                {outOfStock ? "Out of Stock" : "In Stock"}
              </Badge>
              {product.sku ? (
                <span className="font-mono text-xs text-muted-foreground">SKU: {product.sku}</span>
              ) : null}
            </div>
          </div>

          <PriceDisplay
            price={product.selling_price}
            discountPrice={product.discount_price}
            currency={config.currency}
            className="text-2xl"
          />

          {product.description ? (
            <p className="text-sm leading-relaxed text-muted-foreground">{product.description}</p>
          ) : null}

          {product.variants && product.variants.length > 0 ? (
            <div className="space-y-2">
              <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                Options
              </p>
              <div className="flex flex-wrap gap-2">
                {product.variants.map((v) => (
                  <button
                    key={v.id}
                    type="button"
                    onClick={() => setSelectedVariant(v.id)}
                    className={`rounded-lg border px-3 py-1.5 text-xs font-medium ${
                      selectedVariant === v.id
                        ? "border-primary bg-primary-soft text-primary"
                        : "border-border bg-card text-foreground"
                    }`}
                  >
                    {v.name || v.sku || "Variant"}
                  </button>
                ))}
              </div>
            </div>
          ) : null}

          <div className="flex flex-wrap items-center gap-3 pt-2">
            <div className="inline-flex items-center rounded-lg border border-border bg-card">
              <button
                type="button"
                onClick={() => setQty((q) => Math.max(1, q - 1))}
                className="px-3 py-2 text-muted-foreground hover:text-foreground"
                aria-label="Decrease quantity"
              >
                <Minus className="h-4 w-4" />
              </button>
              <span className="w-10 text-center font-mono text-sm font-semibold">{qty}</span>
              <button
                type="button"
                onClick={() => setQty((q) => q + 1)}
                className="px-3 py-2 text-muted-foreground hover:text-foreground"
                aria-label="Increase quantity"
              >
                <Plus className="h-4 w-4" />
              </button>
            </div>

            <Button size="lg" disabled={outOfStock} onClick={handleAdd} className="flex-1 gap-2">
              <ShoppingBag className="h-4 w-4" /> Add to Cart
            </Button>

            <Button
              size="lg"
              variant="outline"
              onClick={() =>
                storefrontApi
                  .addToWishlist(product.id)
                  .then(() => toast.success("Saved to wishlist."))
                  .catch(() => toast.info("Sign in to save to wishlist."))
              }
              aria-label="Add to wishlist"
            >
              <Heart className="h-4 w-4" />
            </Button>
          </div>
        </div>
      </div>

      {/* Customer Review Form */}
      <section className="max-w-2xl space-y-4 border-t border-border pt-10">
        <h2 className="font-heading text-xl font-bold">Write a Product Review</h2>
        <div className="flex items-center gap-1">
          {[1, 2, 3, 4, 5].map((star) => (
            <button
              key={star}
              type="button"
              onClick={() => setReviewRating(star)}
              aria-label={`Rate ${star} stars`}
              className={star <= reviewRating ? "text-warning" : "text-muted-foreground/40"}
            >
              <Star className="h-5 w-5 fill-current" />
            </button>
          ))}
        </div>
        <Textarea
          rows={3}
          value={reviewComment}
          onChange={(e) => setReviewComment(e.target.value)}
          placeholder="Share your experience with this product..."
        />
        <Button
          size="sm"
          disabled={!reviewComment.trim() || reviewMut.isPending}
          onClick={() => reviewMut.mutate()}
        >
          Submit Review
        </Button>
      </section>

      {related.length > 0 ? (
        <section className="space-y-4 border-t border-border pt-10">
          <h2 className="font-heading text-xl font-bold">Related Products</h2>
          <ProductGrid products={related} currency={config.currency} variant={config.activeTheme} />
        </section>
      ) : null}
    </div>
  );
}
