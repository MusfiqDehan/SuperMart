"use client";

import { useState } from "react";
import { cn } from "@/lib/utils/cn";
import { mediaUrl } from "@/lib/utils/format";

export type LogoSize = "xs" | "sm" | "md" | "lg" | "xl";

const ICON_SIZES: Record<LogoSize, string> = {
  xs: "h-6 w-6",
  sm: "h-8 w-8",
  md: "h-9 w-9",
  lg: "h-11 w-11",
  xl: "h-14 w-14",
};

const TEXT_SIZES: Record<LogoSize, string> = {
  xs: "text-sm",
  sm: "text-[15px]",
  md: "text-lg",
  lg: "text-xl",
  xl: "text-2xl",
};

/**
 * Unique SuperMart geometric isometric ribbon 'S' + retail aisle spark mark.
 * Inherits CSS `var(--primary)` & `var(--primary-hover)` so updating the platform
 * or tenant primary color dynamically recolors the mark everywhere with zero reload.
 */
export function SuperMartMark({
  className,
  size = "md",
  title = "SuperMart",
}: {
  className?: string;
  size?: LogoSize;
  title?: string;
}) {
  return (
    <svg
      viewBox="0 0 40 40"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      role="img"
      aria-label={title}
      className={cn("shrink-0 select-none", ICON_SIZES[size], className)}
    >
      {/* Rounded Architectural Badge Surface */}
      <rect
        x="2"
        y="2"
        width="36"
        height="36"
        rx="10"
        style={{ fill: "var(--primary)" }}
      />
      {/* Subtle Top-Right Diagonal Highlight Plane */}
      <path
        d="M20 2H28C33.5228 2 38 6.47715 38 12V20L20 2Z"
        fill="white"
        fillOpacity="0.14"
      />
      {/* Isometric Upper Ribbon Wing (forms top of 'S' + aisle roof) */}
      <path
        d="M27.8 11.4H16.4C13.6 11.4 11.6 13.1 11.6 15.5C11.6 17.9 13.5 19.3 16.6 19.9L23.2 21.1C24.5 21.35 25.1 21.9 25.1 22.8C25.1 23.85 24.1 24.6 22.3 24.6H12.2L10.4 28.4H22.8C26.4 28.4 29.2 26.2 29.2 22.9C29.2 19.9 27.1 18.2 23.7 17.5L17.4 16.3C16.2 16.05 15.6 15.6 15.6 14.9C15.6 14.1 16.4 13.5 17.8 13.5H26.4L27.8 11.4Z"
        style={{ fill: "var(--primary-foreground)" }}
      />
      {/* Isometric Depth Under-Ribbon Accent */}
      <path
        d="M11.8 25.8L10.4 28.4H17.2L18.6 25.8H11.8Z"
        style={{ fill: "var(--primary-foreground)" }}
        fillOpacity="0.45"
      />
      {/* Retail Aisle Commerce Spark (4-point diamond) */}
      <path
        d="M29.6 8.2L30.45 10.35L32.6 11.2L30.45 12.05L29.6 14.2L28.75 12.05L26.6 11.2L28.75 10.35L29.6 8.2Z"
        style={{ fill: "var(--primary-foreground)" }}
      />
    </svg>
  );
}

export function SuperMartLogo({
  name = "SuperMart",
  subtitle,
  logoUrl,
  size = "md",
  iconOnly = false,
  className,
  nameClassName,
}: {
  name?: string;
  subtitle?: string;
  logoUrl?: string | null;
  size?: LogoSize;
  iconOnly?: boolean;
  className?: string;
  nameClassName?: string;
}) {
  const [imgBroken, setImgBroken] = useState(false);
  const resolvedUrl = logoUrl && !imgBroken ? mediaUrl(logoUrl) : "";

  return (
    <span className={cn("inline-flex items-center gap-2.5 min-w-0", className)}>
      {resolvedUrl ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={resolvedUrl}
          alt={name}
          onError={() => setImgBroken(true)}
          className={cn(
            "shrink-0 rounded-lg object-contain bg-card/80 ring-1 ring-border/70 p-0.5",
            ICON_SIZES[size]
          )}
        />
      ) : (
        <SuperMartMark size={size} title={name} />
      )}

      {!iconOnly ? (
        <span className="min-w-0 leading-tight">
          <span
            className={cn(
              "block truncate font-heading font-bold tracking-tight text-foreground",
              TEXT_SIZES[size],
              nameClassName
            )}
          >
            {name}
          </span>
          {subtitle ? (
            <span className="block truncate text-[11px] font-medium text-muted-foreground">
              {subtitle}
            </span>
          ) : null}
        </span>
      ) : null}
    </span>
  );
}
