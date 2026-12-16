"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { LayoutGrid } from "lucide-react";
import { metaApi, type MetaSocialChannelSlug } from "@/lib/api/modules/meta.api";
import { queryKeys } from "@/lib/api/query-keys";
import { PluginBrandIcon } from "@/components/integrations/plugin-brand-icon";

const CHANNEL_LINKS: Array<{
  slug: MetaSocialChannelSlug;
  label: string;
  href: string;
}> = [
  { slug: "facebook_page", label: "Facebook Page", href: "/dashboard/meta/facebook" },
  { slug: "instagram", label: "Instagram", href: "/dashboard/meta/instagram" },
  { slug: "threads", label: "Threads", href: "/dashboard/meta/threads" },
  { slug: "whatsapp", label: "WhatsApp", href: "/dashboard/meta/whatsapp" },
];

export function MetaStudioNav() {
  const pathname = usePathname();
  const { data: overview } = useQuery({
    queryKey: queryKeys.meta.overview,
    queryFn: () => metaApi.getOverview(),
  });

  const entitled = overview?.entitled_channels ?? [];

  return (
    <div className="flex flex-wrap items-center gap-2 rounded-xl border border-border bg-card p-2">
      <Link
        href="/dashboard/meta"
        className={`inline-flex items-center gap-2 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
          pathname === "/dashboard/meta"
            ? "bg-primary text-primary-foreground"
            : "text-muted-foreground hover:bg-surface-subtle hover:text-foreground"
        }`}
      >
        <LayoutGrid className="h-3.5 w-3.5" />
        Unified Studio
        {overview && overview.unread_inbox_count > 0 ? (
          <span className="rounded-full bg-destructive px-1.5 py-0.5 text-[10px] font-bold text-white">
            {overview.unread_inbox_count}
          </span>
        ) : null}
      </Link>

      {CHANNEL_LINKS.filter((c) => entitled.includes(c.slug)).map((ch) => {
        const active = pathname === ch.href;
        const connected = Boolean(overview?.channels?.[ch.slug]?.connected);
        return (
          <Link
            key={ch.slug}
            href={ch.href}
            className={`inline-flex items-center gap-2 rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
              active
                ? "bg-primary text-primary-foreground"
                : "text-muted-foreground hover:bg-surface-subtle hover:text-foreground"
            }`}
          >
            <PluginBrandIcon slug={ch.slug} size="sm" />
            <span>{ch.label}</span>
            <span
              className={`h-2 w-2 rounded-full ${
                connected ? "bg-success" : "bg-muted-foreground/40"
              }`}
              title={connected ? "Connected" : "Not connected"}
            />
          </Link>
        );
      })}
    </div>
  );
}
