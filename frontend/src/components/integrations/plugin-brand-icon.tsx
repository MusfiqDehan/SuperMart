"use client";

import type { PluginSlug } from "@/lib/api/modules/integrations.api";

interface PluginBrandIconProps {
  slug: PluginSlug | string;
  size?: "sm" | "md" | "lg";
}

const FRAME_STYLES: Record<string, string> = {
  google_oauth: "bg-blue-500/10 text-blue-600 dark:text-blue-400 border-blue-500/20",
  meta_oauth: "bg-[#1877F2]/10 text-[#1877F2] border-[#1877F2]/25",
  gmail_smtp: "bg-red-500/10 text-red-600 dark:text-red-400 border-red-500/20",
  bkash_personal: "bg-pink-600/10 text-pink-600 dark:text-pink-400 border-pink-500/25",
  bkash_merchant: "bg-rose-600/10 text-rose-600 dark:text-rose-400 border-rose-500/25",
  sslcommerz: "bg-sky-600/10 text-sky-700 dark:text-sky-400 border-sky-500/25",
  stripe: "bg-indigo-600/10 text-indigo-600 dark:text-indigo-400 border-indigo-500/25",
  steadfast_courier: "bg-emerald-600/10 text-emerald-700 dark:text-emerald-400 border-emerald-500/25",
  pathao_courier: "bg-orange-600/10 text-orange-600 dark:text-orange-400 border-orange-500/25",
  meta_suite: "bg-[#0668E1]/10 text-[#0668E1] border-[#0668E1]/25",
  facebook_page: "bg-[#1877F2]/10 text-[#1877F2] border-[#1877F2]/25",
  facebook_messenger: "bg-[#0084FF]/10 text-[#0084FF] border-[#0084FF]/25",
  instagram: "bg-fuchsia-500/10 text-fuchsia-600 dark:text-fuchsia-400 border-fuchsia-500/25",
  instagram_dm: "bg-fuchsia-500/10 text-fuchsia-600 dark:text-fuchsia-400 border-fuchsia-500/25",
  threads: "bg-zinc-900/10 text-zinc-900 dark:bg-zinc-100/10 dark:text-zinc-100 border-zinc-500/25",
  whatsapp: "bg-[#25D366]/12 text-[#16A34A] dark:text-[#25D366] border-[#25D366]/30",
};

const SIZE_CLASSES = {
  sm: "h-8 w-8 rounded-lg",
  md: "h-10 w-10 rounded-xl",
  lg: "h-12 w-12 rounded-xl",
};

const SVG_SIZE = {
  sm: "h-4 w-4",
  md: "h-5 w-5",
  lg: "h-6 w-6",
};

export function PluginBrandIcon({ slug, size = "md" }: PluginBrandIconProps) {
  const frame = FRAME_STYLES[slug] ?? "bg-primary/10 text-primary border-primary/20";
  const svgClass = SVG_SIZE[size];

  return (
    <div
      className={`inline-flex shrink-0 items-center justify-center border ${SIZE_CLASSES[size]} ${frame}`}
      aria-hidden="true"
    >
      {slug === "google_oauth" ? (
        <svg viewBox="0 0 24 24" className={svgClass}>
          <path
            fill="#4285F4"
            d="M23.49 12.27c0-.79-.07-1.54-.19-2.27H12v4.51h6.47a5.53 5.53 0 0 1-2.4 3.63v3.02h3.88c2.27-2.09 3.54-5.17 3.54-8.89Z"
          />
          <path
            fill="#34A853"
            d="M12 24c3.24 0 5.95-1.07 7.94-2.91l-3.88-3.02c-1.08.72-2.45 1.15-4.06 1.15-3.12 0-5.77-2.11-6.72-4.96H1.29v3.11A12 12 0 0 0 12 24Z"
          />
          <path
            fill="#FBBC05"
            d="M5.28 14.26A7.2 7.2 0 0 1 4.9 12c0-.79.14-1.56.38-2.26V6.63H1.29A12 12 0 0 0 0 12c0 1.94.46 3.77 1.29 5.37l3.99-3.11Z"
          />
          <path
            fill="#EA4335"
            d="M12 4.78c1.76 0 3.34.61 4.58 1.8l3.44-3.44C17.95 1.19 15.24 0 12 0A12 12 0 0 0 1.29 6.63l3.99 3.11c.95-2.85 3.6-4.96 6.72-4.96Z"
          />
        </svg>
      ) : slug === "meta_oauth" || slug === "facebook_page" || slug === "facebook_messenger" ? (
        <svg viewBox="0 0 24 24" fill="currentColor" className={svgClass}>
          <path d="M24 12.073C24 5.405 18.627 0 12 0S0 5.405 0 12.073C0 18.1 4.388 23.094 10.125 24v-8.437H7.078v-3.49h3.047V9.41c0-3.025 1.792-4.697 4.533-4.697 1.312 0 2.686.236 2.686.236v2.97h-1.514c-1.491 0-1.956.93-1.956 1.886v2.268h3.328l-.532 3.49h-2.796V24C19.612 23.094 24 18.1 24 12.073Z" />
        </svg>
      ) : slug === "meta_suite" ? (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.1" className={svgClass}>
          <path d="M4.2 16.2c-1.6-2.4-1.5-6.6.8-8.7 2.2-2 4.7-.5 7 3.5 2.3-4 4.8-5.5 7-3.5 2.3 2.1 2.4 6.3.8 8.7-1.6 2.3-4.3 1.7-6.3-1.5L12 12.3l-1.5 2.4c-2 3.2-4.7 3.8-6.3 1.5Z" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      ) : slug === "instagram" || slug === "instagram_dm" ? (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" className={svgClass}>
          <rect x="3" y="3" width="18" height="18" rx="5" />
          <circle cx="12" cy="12" r="4" />
          <circle cx="17.5" cy="6.5" r="1" fill="currentColor" stroke="none" />
        </svg>
      ) : slug === "threads" ? (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className={svgClass}>
          <path d="M19.5 11.5c0-4.7-3.1-8-7.5-8-4.7 0-8 3.6-8 8.5s3.3 8.5 8 8.5c3.5 0 6.1-1.6 7.3-4.2" strokeLinecap="round" />
          <path d="M15.2 12.3c0 2.1-1.3 3.4-3.1 3.4-1.5 0-2.6-.9-2.6-2.2 0-1.4 1.2-2.2 3.1-2.2.9 0 1.8.2 2.6.6v-1.2c0-1.6-1-2.6-2.8-2.6-1.3 0-2.4.5-3.1 1.3" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M15.2 12.3c1.6.8 2.8 2 2.8 3.7" strokeLinecap="round" />
        </svg>
      ) : slug === "whatsapp" ? (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" className={svgClass}>
          <path d="M20.5 11.7a8.5 8.5 0 0 1-12.6 7.4L3.5 20.5l1.4-4.2a8.5 8.5 0 1 1 15.6-4.6Z" strokeLinejoin="round" />
          <path d="M9.5 9.2c.3-.5.7-.5 1 0l.7 1.3c.2.4.1.8-.2 1.1l-.4.4c.5 1 1.4 1.9 2.4 2.4l.4-.4c.3-.3.7-.4 1.1-.2l1.3.7c.5.3.5.7 0 1-.8.8-2.2.9-3.6.2-1.8-.9-3.4-2.5-4.3-4.3-.7-1.4-.6-2.8.2-3.6Z" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      ) : slug === "gmail_smtp" ? (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" className={svgClass}>
          <rect x="2.5" y="4.5" width="19" height="15" rx="2.5" />
          <path d="M3.5 6.5 12 13l8.5-6.5" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      ) : slug === "bkash_personal" || slug === "bkash_merchant" ? (
        <svg viewBox="0 0 24 24" fill="currentColor" className={svgClass}>
          <path d="M4.2 5.2 11.4 3l4.2 6.8L11.2 14 4.2 5.2Zm8.1 9.5 4.9-4.1 3.2 4.8-5.9 5.4-2.2-6.1Zm-7.6-1.2 5.3 2.5-3.4 4.5-1.9-7Z" />
        </svg>
      ) : slug === "sslcommerz" ? (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" className={svgClass}>
          <path d="M12 2.5 4.5 5.8v5.4c0 4.8 3.2 9.1 7.5 10.3 4.3-1.2 7.5-5.5 7.5-10.3V5.8L12 2.5Z" />
          <path d="m9 12 2 2 4.5-4.5" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      ) : slug === "stripe" ? (
        <svg viewBox="0 0 24 24" fill="currentColor" className={svgClass}>
          <path d="M13.98 10.56c0-.88.74-1.22 1.96-1.22 1.75 0 3.96.53 5.71 1.48V5.42A15.17 15.17 0 0 0 15.94 4C11.27 4 8.16 6.44 8.16 10.52c0 6.37 8.77 5.35 8.77 8.1 0 1.04-.91 1.38-2.18 1.38-1.88 0-4.29-.78-6.2-1.83v5.48A15.7 15.7 0 0 0 14.75 25c4.79 0 8.09-2.37 8.09-6.51-.02-6.88-8.86-5.65-8.86-7.93Z" transform="translate(-3 -2) scale(0.95)" />
        </svg>
      ) : slug === "steadfast_courier" ? (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" className={svgClass}>
          <path d="M3 7.5 12 3l9 4.5-9 4.5-9-4.5Z" strokeLinejoin="round" />
          <path d="M3 12.5 12 17l9-4.5" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M3 16.5 12 21l9-4.5" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      ) : (
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" className={svgClass}>
          <path d="M4 16.5h11.5a4.5 4.5 0 0 0 0-9H11L8.5 5H4v11.5Z" strokeLinejoin="round" />
          <circle cx="8" cy="18.5" r="1.8" />
          <circle cx="17" cy="18.5" r="1.8" />
        </svg>
      )}
    </div>
  );
}
