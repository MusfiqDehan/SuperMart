"use client";

import { useState } from "react";
import { AtSign, ExternalLink, MessageCircle, X } from "lucide-react";
import type { StorefrontSocialDock } from "@/themes/schema";
import { sanitizeExternalUrl } from "@/lib/security/sanitize-url";

function FacebookIcon({ className }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      className={className}
    >
      <path d="M18 2h-3a5 5 0 0 0-5 5v3H7v4h3v8h4v-8h3l1-4h-4V7a1 1 0 0 1 1-1h3z" />
    </svg>
  );
}

function InstagramIcon({ className }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      className={className}
    >
      <rect width="20" height="20" x="2" y="2" rx="5" ry="5" />
      <path d="M16 11.37A4 4 0 1 1 12.63 8 4 4 0 0 1 16 11.37z" />
      <line x1="17.5" x2="17.51" y1="6.5" y2="6.5" />
    </svg>
  );
}

const DEFAULT_CHANNEL_STYLE = {
  bg: "bg-[#25D366] text-white",
  hover: "hover:bg-[#1EB857]",
  badge: "WhatsApp",
  icon: MessageCircle,
};

const CHANNEL_STYLE: Record<
  string,
  { bg: string; hover: string; badge: string; icon: React.ComponentType<{ className?: string }> }
> = {
  whatsapp: DEFAULT_CHANNEL_STYLE,
  facebook_messenger: {
    bg: "bg-[#1877F2] text-white",
    hover: "hover:bg-[#1565D8]",
    badge: "Messenger",
    icon: FacebookIcon,
  },
  instagram: {
    bg: "bg-gradient-to-tr from-[#F58529] via-[#DD2A7B] to-[#8134AF] text-white",
    hover: "hover:opacity-95",
    badge: "Instagram",
    icon: InstagramIcon,
  },
  threads: {
    bg: "bg-neutral-900 text-white dark:bg-neutral-100 dark:text-neutral-950",
    hover: "hover:opacity-90",
    badge: "Threads",
    icon: AtSign,
  },
};

export function MetaSocialDock({ dock }: { dock?: StorefrontSocialDock | null }) {
  const [open, setOpen] = useState(false);

  const items =
    dock?.enabled && Array.isArray(dock.items)
      ? dock.items
          .map((i) => {
            const safeUrl = sanitizeExternalUrl(i.url);
            return safeUrl ? { ...i, url: safeUrl } : null;
          })
          .filter((i): i is NonNullable<typeof i> => i !== null)
      : [];
  if (items.length === 0) return null;

  // Single-channel fast path: render one sleek direct CTA pill
  if (items.length === 1) {
    const item = items[0]!;
    const style = CHANNEL_STYLE[item.channel] ?? DEFAULT_CHANNEL_STYLE;
    const Icon = style.icon;
    return (
      <div
        data-testid="storefront-social-dock"
        className="fixed bottom-5 right-5 z-40"
      >
        <a
          href={item.url}
          target="_blank"
          rel="noopener noreferrer"
          aria-label={item.label}
          className={`inline-flex items-center gap-2 rounded-full px-4 py-2.5 text-xs font-semibold shadow-lg transition-transform hover:scale-[1.02] ${style.bg} ${style.hover}`}
        >
          <Icon className="h-4 w-4 shrink-0" />
          <span>{item.label}</span>
        </a>
      </div>
    );
  }

  // Multi-channel expandable dock
  return (
    <div
      data-testid="storefront-social-dock"
      className="fixed bottom-5 right-5 z-40 flex flex-col items-end gap-2.5"
    >
      {open ? (
        <div
          role="dialog"
          aria-label="Connect with us"
          className="w-64 overflow-hidden rounded-2xl border border-border bg-card shadow-2xl animate-in fade-in slide-in-from-bottom-2 duration-150"
        >
          <div className="flex items-center justify-between border-b border-border bg-surface-subtle/60 px-3.5 py-2.5">
            <div>
              <p className="text-xs font-semibold text-foreground">Chat &amp; Follow Us</p>
              <p className="text-[10px] text-muted-foreground">Official social channels</p>
            </div>
            <button
              type="button"
              onClick={() => setOpen(false)}
              aria-label="Close social dock"
              className="rounded-full p-1 text-muted-foreground hover:bg-surface-subtle hover:text-foreground"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
          <div className="divide-y divide-border p-1.5">
            {items.map((item) => {
              const style = CHANNEL_STYLE[item.channel] ?? DEFAULT_CHANNEL_STYLE;
              const Icon = style.icon;
              return (
                <a
                  key={`${item.channel}-${item.url}`}
                  href={item.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="flex items-center gap-2.5 rounded-xl px-2.5 py-2 text-left transition-colors hover:bg-surface-subtle"
                >
                  <span
                    className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full shadow-sm ${style.bg}`}
                  >
                    <Icon className="h-4 w-4" />
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-xs font-semibold text-foreground">{item.label}</p>
                    {item.handle ? (
                      <p className="truncate text-[10px] text-muted-foreground">{item.handle}</p>
                    ) : null}
                  </div>
                  <ExternalLink className="h-3 w-3 shrink-0 text-muted-foreground" />
                </a>
              );
            })}
          </div>
        </div>
      ) : null}

      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        aria-label={open ? "Close social channels" : "Open social channels"}
        className="inline-flex items-center gap-2 rounded-full bg-primary px-4 py-2.5 text-xs font-semibold text-primary-foreground shadow-lg transition-transform hover:scale-[1.03]"
      >
        {open ? (
          <>
            <X className="h-4 w-4" />
            <span>Close</span>
          </>
        ) : (
          <>
            <MessageCircle className="h-4 w-4" />
            <span>Connect ({items.length})</span>
          </>
        )}
      </button>
    </div>
  );
}
