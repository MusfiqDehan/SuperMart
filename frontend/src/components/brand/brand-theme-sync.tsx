"use client";

import { useEffect } from "react";
import {
  applyBrandPaletteToDocument,
  DEFAULT_BRAND_PRIMARY,
  normalizeBrandHex,
} from "@/lib/theme/brand-palette";

function buildClientMarkSvgDataUrl(primaryColor: string): string {
  const fill = normalizeBrandHex(primaryColor, DEFAULT_BRAND_PRIMARY);
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40" fill="none"><rect x="2" y="2" width="36" height="36" rx="10" fill="${fill}"/><path d="M20 2H28C33.5228 2 38 6.47715 38 12V20L20 2Z" fill="#FFFFFF" fill-opacity="0.16"/><path d="M27.8 11.4H16.4C13.6 11.4 11.6 13.1 11.6 15.5C11.6 17.9 13.5 19.3 16.6 19.9L23.2 21.1C24.5 21.35 25.1 21.9 25.1 22.8C25.1 23.85 24.1 24.6 22.3 24.6H12.2L10.4 28.4H22.8C26.4 28.4 29.2 26.2 29.2 22.9C29.2 19.9 27.1 18.2 23.7 17.5L17.4 16.3C16.2 16.05 15.6 15.6 15.6 14.9C15.6 14.1 16.4 13.5 17.8 13.5H26.4L27.8 11.4Z" fill="#FFFFFF"/><path d="M11.8 25.8L10.4 28.4H17.2L18.6 25.8H11.8Z" fill="#FFFFFF" fill-opacity="0.45"/><path d="M29.6 8.2L30.45 10.35L32.6 11.2L30.45 12.05L29.6 14.2L28.75 12.05L26.6 11.2L28.75 10.35L29.6 8.2Z" fill="#FFFFFF"/></svg>`;
  return `data:image/svg+xml,${encodeURIComponent(svg)}`;
}

export function syncDocumentFavicon(opts: {
  primaryColor?: string | null;
  faviconUrl?: string | null;
}): void {
  if (typeof document === "undefined") return;
  const href = opts.faviconUrl
    ? opts.faviconUrl
    : opts.primaryColor
    ? buildClientMarkSvgDataUrl(opts.primaryColor)
    : null;
  if (!href) return;

  let link = document.querySelector<HTMLLinkElement>('link[data-supermart-dynamic-icon="1"]');
  if (!link) {
    link = document.createElement("link");
    link.rel = "icon";
    link.setAttribute("data-supermart-dynamic-icon", "1");
    document.head.appendChild(link);
  }
  link.type = opts.faviconUrl ? "image/png" : "image/svg+xml";
  link.href = href;
}

export function BrandThemeSync({
  primaryColor,
  secondaryColor,
  faviconUrl,
}: {
  primaryColor?: string | null;
  secondaryColor?: string | null;
  faviconUrl?: string | null;
}) {
  useEffect(() => {
    if (primaryColor || secondaryColor) {
      applyBrandPaletteToDocument(primaryColor, secondaryColor);
    }
    if (faviconUrl || primaryColor) {
      syncDocumentFavicon({ primaryColor, faviconUrl });
    }
  }, [primaryColor, secondaryColor, faviconUrl]);

  return null;
}
