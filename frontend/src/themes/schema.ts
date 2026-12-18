import {
  sanitizeExternalUrl,
  sanitizeStorefrontHref,
} from "@/lib/security/sanitize-url";

export type ThemeKey = "supermarket" | "minimal" | "boutique" | "marketplace";

export interface StorefrontSection {
  id: string;
  type:
    | "hero"
    | "promo_strip"
    | "categories"
    | "featured_products"
    | "new_arrivals"
    | "best_sellers"
    | "newsletter";
  enabled: boolean;
  title?: string;
  subtitle?: string;
  ctaLabel?: string;
  ctaHref?: string;
  bannerImage?: string;
}

export interface StorefrontNavLink {
  label: string;
  href: string;
}

export interface StorefrontSocialDockItem {
  channel: "whatsapp" | "facebook_messenger" | "instagram" | "threads" | string;
  label: string;
  url: string;
  page_url?: string;
  handle?: string;
  avatar_url?: string;
}

export interface StorefrontSocialDock {
  enabled: boolean;
  items: StorefrontSocialDockItem[];
}

export interface StorefrontConfig {
  storeName: string;
  tagline: string;
  activeTheme: ThemeKey;
  logoUrl?: string;
  faviconUrl?: string;
  primaryColor: string;
  secondaryColor: string;
  typography: "sans" | "editorial" | "modern";
  headerStyle: "standard" | "centered" | "compact";
  footerStyle: "columns" | "minimal" | "branded";
  currency: string;
  contactEmail?: string;
  contactPhone?: string;
  contactAddress?: string;
  socialLinks?: {
    instagram?: string;
    facebook?: string;
    twitter?: string;
    threads?: string;
  };
  socialDock?: StorefrontSocialDock;
  headerLinks: StorefrontNavLink[];
  footerLinks: StorefrontNavLink[];
  sections: StorefrontSection[];
}

export interface StorefrontProduct {
  id: string;
  name: string;
  slug?: string;
  sku?: string;
  description?: string;
  selling_price: number;
  discount_price?: number | null;
  stock_quantity?: number;
  category_name?: string;
  category_id?: string;
  brand_name?: string;
  image_url?: string;
  images?: Array<{ url: string }>;
  variants?: Array<{ id: string; name?: string; sku?: string; selling_price?: number }>;
  rating?: number;
}

export interface StorefrontCategory {
  id: string;
  name: string;
  slug?: string;
  product_count?: number;
}

export const DEFAULT_SECTIONS: StorefrontSection[] = [
  {
    id: "hero",
    type: "hero",
    enabled: true,
    title: "Fresh groceries & daily essentials delivered fast",
    subtitle:
      "Shop curated produce, pantry staples, and household goods directly from our local aisles.",
    ctaLabel: "Shop All Products",
    ctaHref: "/products",
  },
  {
    id: "promo_strip",
    type: "promo_strip",
    enabled: true,
    title: "Same-day local delivery · Freshness guaranteed · Member savings",
  },
  {
    id: "categories",
    type: "categories",
    enabled: true,
    title: "Shop by Department",
  },
  {
    id: "featured_products",
    type: "featured_products",
    enabled: true,
    title: "Featured Products",
    subtitle: "Hand-picked customer favorites in stock today",
  },
  {
    id: "new_arrivals",
    type: "new_arrivals",
    enabled: true,
    title: "New Arrivals",
    subtitle: "Just stocked across our shelves",
  },
  {
    id: "best_sellers",
    type: "best_sellers",
    enabled: true,
    title: "Weekly Best Sellers",
  },
];

export function isValidThemeKey(val: unknown): val is ThemeKey {
  return (
    val === "supermarket" ||
    val === "minimal" ||
    val === "boutique" ||
    val === "marketplace"
  );
}

export function normalizeStorefrontConfig(
  raw?: Record<string, unknown> | null
): StorefrontConfig {
  const published =
    (raw?.published_config as Record<string, unknown> | undefined) ??
    (raw?.config as Record<string, unknown> | undefined) ??
    raw ??
    {};

  const themeCandidate =
    raw?.active_theme ?? published.activeTheme ?? published.active_theme ?? "supermarket";

  const rawSections = (
    Array.isArray(published.sections)
      ? (published.sections as StorefrontSection[])
      : DEFAULT_SECTIONS
  ).map((section) => ({
    ...section,
    ctaHref: section.ctaHref
      ? sanitizeStorefrontHref(section.ctaHref, "/products")
      : section.ctaHref,
  }));

  const rawHeaderLinks = (
    Array.isArray(published.headerLinks)
      ? (published.headerLinks as StorefrontNavLink[])
      : [
          { label: "Home", href: "/" },
          { label: "All Products", href: "/products" },
          { label: "Track Order", href: "/store/order" },
        ]
  ).map((link) => ({
    ...link,
    href: sanitizeStorefrontHref(link.href, "/"),
  }));

  const rawFooterLinks = (
    Array.isArray(published.footerLinks)
      ? (published.footerLinks as StorefrontNavLink[])
      : [
          { label: "Shop Catalog", href: "/products" },
          { label: "Shopping Cart", href: "/cart" },
          { label: "Track Order", href: "/store/order" },
          { label: "My Account", href: "/account/orders" },
        ]
  ).map((link) => ({
    ...link,
    href: sanitizeStorefrontHref(link.href, "/"),
  }));

  const companyLogoObj = raw?.company_logo as { url?: string } | null | undefined;
  const faviconObj = raw?.favicon as { url?: string } | null | undefined;
  const usesPlatformBranding = raw?.uses_platform_branding === true;

  const rawSocialDock = raw?.social_dock as
    | { enabled?: boolean; items?: StorefrontSocialDockItem[] }
    | undefined;
  const sanitizedDockItems =
    rawSocialDock && Array.isArray(rawSocialDock.items)
      ? rawSocialDock.items
          .map((item) => {
            const safeUrl = sanitizeExternalUrl(item.url);
            if (!safeUrl) return null;
            return {
              ...item,
              url: safeUrl,
              page_url: item.page_url ? sanitizeExternalUrl(item.page_url) ?? undefined : undefined,
            };
          })
          .filter((i): i is NonNullable<typeof i> => i !== null)
      : [];
  const socialDock: StorefrontSocialDock | undefined =
    rawSocialDock && Array.isArray(rawSocialDock.items)
      ? {
          enabled: Boolean(rawSocialDock.enabled && sanitizedDockItems.length > 0),
          items: sanitizedDockItems,
        }
      : undefined;

  const baseSocialLinks =
    (published.socialLinks as StorefrontConfig["socialLinks"]) ?? {};
  const mergedSocialLinks: StorefrontConfig["socialLinks"] = {
    ...baseSocialLinks,
  };
  if (socialDock?.items) {
    for (const item of socialDock.items) {
      if (item.channel === "facebook_messenger" && !mergedSocialLinks.facebook) {
        mergedSocialLinks.facebook = item.page_url || item.url;
      } else if (item.channel === "instagram" && !mergedSocialLinks.instagram) {
        mergedSocialLinks.instagram = item.url;
      } else if (item.channel === "threads" && !mergedSocialLinks.threads) {
        mergedSocialLinks.threads = item.url;
      }
    }
  }

  return {
    storeName: String(
      raw?.name ?? published.storeName ?? raw?.store_name ?? "SuperMart Store"
    ),
    tagline: String(
      published.tagline ?? raw?.tagline ?? "Fresh retail & everyday commerce"
    ),
    activeTheme: isValidThemeKey(themeCandidate) ? themeCandidate : "supermarket",
    logoUrl: (companyLogoObj?.url ?? published.logoUrl ?? raw?.logo_url) as string | undefined,
    faviconUrl: (faviconObj?.url ?? published.faviconUrl ?? raw?.favicon_url) as string | undefined,
    primaryColor: String(
      (usesPlatformBranding ? raw?.primary_color : published.primaryColor ?? raw?.primary_color) ||
        "#7C3AED"
    ),
    secondaryColor: String(
      (usesPlatformBranding
        ? raw?.secondary_color
        : published.secondaryColor ?? raw?.secondary_color) || "#1E1B4B"
    ),
    typography:
      published.typography === "editorial" || published.typography === "modern"
        ? published.typography
        : "sans",
    headerStyle:
      published.headerStyle === "centered" || published.headerStyle === "compact"
        ? published.headerStyle
        : "standard",
    footerStyle:
      published.footerStyle === "minimal" || published.footerStyle === "branded"
        ? published.footerStyle
        : "columns",
    currency: String(published.currency ?? raw?.currency ?? "USD"),
    contactEmail: (published.contactEmail ?? raw?.contact_email) as string | undefined,
    contactPhone: (published.contactPhone ?? raw?.contact_phone) as string | undefined,
    contactAddress: (published.contactAddress ?? raw?.contact_address) as string | undefined,
    socialLinks: mergedSocialLinks,
    socialDock,
    headerLinks: rawHeaderLinks,
    footerLinks: rawFooterLinks,
    sections: rawSections.length > 0 ? rawSections : DEFAULT_SECTIONS,
  };
}

export function normalizeProduct(raw: Record<string, unknown>): StorefrontProduct {
  const images = Array.isArray(raw.images)
    ? (raw.images as Array<string | Record<string, unknown>>)
        .map((img) => {
          if (typeof img === "string") return { url: img };
          return { url: String(img?.url ?? img?.image ?? "") };
        })
        .filter((i) => i.url)
    : [];
  const primaryImage = String(
    raw.image_url ?? raw.primary_image ?? images[0]?.url ?? ""
  );
  const categoryObj =
    raw.category && typeof raw.category === "object"
      ? (raw.category as { id?: string; name?: string })
      : null;
  const stockRaw = raw.stock_quantity ?? raw.quantity_available;
  return {
    id: String(raw.id ?? ""),
    name: String(raw.name ?? "Product"),
    slug: raw.slug ? String(raw.slug) : undefined,
    sku: raw.sku ? String(raw.sku) : undefined,
    description: raw.description ? String(raw.description) : undefined,
    selling_price: Number(raw.selling_price ?? raw.price ?? 0),
    discount_price:
      raw.discount_price !== null && raw.discount_price !== undefined
        ? Number(raw.discount_price)
        : null,
    stock_quantity: stockRaw !== undefined && stockRaw !== null ? Number(stockRaw) : undefined,
    category_name: raw.category_name
      ? String(raw.category_name)
      : categoryObj?.name
      ? String(categoryObj.name)
      : undefined,
    category_id: categoryObj?.id
      ? String(categoryObj.id)
      : raw.category
      ? String(raw.category)
      : undefined,
    brand_name: raw.brand_name ? String(raw.brand_name) : undefined,
    image_url: primaryImage || undefined,
    images,
    variants: Array.isArray(raw.variants)
      ? (raw.variants as StorefrontProduct["variants"])
      : undefined,
    rating: raw.rating !== undefined ? Number(raw.rating) : undefined,
  };
}
