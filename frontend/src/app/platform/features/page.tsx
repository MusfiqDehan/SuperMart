"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { ShieldCheck, Sliders } from "lucide-react";
import { platformApi } from "@/lib/api/modules/platform.api";
import { queryKeys } from "@/lib/api/query-keys";
import { PageHeader } from "@/components/dashboard/page-header";
import { PlatformPermissionGate } from "@/components/dashboard/permission-gate";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

export default function PlatformFeaturesRegistryPage() {
  const [search, setSearch] = useState("");
  const [onlyGated, setOnlyGated] = useState(false);

  const { data, isLoading } = useQuery({
    queryKey: queryKeys.platform.features(),
    queryFn: () => platformApi.listFeatures(),
  });

  const grouped = useMemo(() => {
    const map = new Map<string, typeof items>();
    const items = (data?.items ?? []).filter((f) => {
      if (onlyGated && !f.is_package_gated) return false;
      if (!search.trim()) return true;
      const q = search.toLowerCase();
      return (
        f.name.toLowerCase().includes(q) ||
        f.key.toLowerCase().includes(q) ||
        (f.category ?? "").toLowerCase().includes(q)
      );
    });
    for (const item of items) {
      const cat = item.category || "General";
      const list = map.get(cat) ?? [];
      list.push(item);
      map.set(cat, list);
    }
    return Array.from(map.entries());
  }, [data?.items, onlyGated, search]);

  return (
    <PlatformPermissionGate moduleKey="platform.features" level="view">
      <div className="space-y-6">
        <PageHeader
          title="Canonical Feature Registry"
          description="Built-in application features synced directly from backend code. Features are assigned to subscription packages and can be enabled or disabled per tenant without dynamic creation."
          actions={
            <div className="flex flex-wrap gap-2">
              <Link href="/platform/plans">
                <Button variant="outline" size="sm">
                  Package Entitlements
                </Button>
              </Link>
              <Link href="/platform/feature-management">
                <Button size="sm" className="gap-1.5">
                  <Sliders className="h-3.5 w-3.5" /> Manage Feature Access
                </Button>
              </Link>
            </div>
          }
        />

        <div className="flex flex-wrap items-center justify-between gap-3">
          <Input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search built-in features by name, key, or category..."
            className="w-72"
          />
          <label className="flex items-center gap-2 text-xs font-medium text-muted-foreground">
            <input
              type="checkbox"
              checked={onlyGated}
              onChange={(e) => setOnlyGated(e.target.checked)}
            />
            Show API-enforced package-gated features only
          </label>
        </div>

        {isLoading ? (
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {Array.from({ length: 6 }).map((_, i) => (
              <div key={i} className="h-32 animate-pulse rounded-xl border border-border bg-card" />
            ))}
          </div>
        ) : (
          <div className="space-y-8">
            {grouped.map(([category, list]) => (
              <section key={category} className="space-y-3">
                <div className="flex items-center justify-between border-b border-border pb-2">
                  <h2 className="font-heading text-base font-semibold text-foreground">
                    {category}
                  </h2>
                  <span className="text-xs text-muted-foreground">{list.length} feature(s)</span>
                </div>
                <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
                  {list.map((feat) => (
                    <div
                      key={feat.key}
                      className="flex flex-col justify-between rounded-xl border border-border bg-card p-4"
                    >
                      <div>
                        <div className="flex items-start justify-between gap-2">
                          <h3 className="font-heading text-sm font-semibold text-foreground">
                            {feat.name}
                          </h3>
                          <Badge variant={feat.is_enabled !== false ? "success" : "destructive"}>
                            {feat.is_enabled !== false ? "Enabled" : "Disabled"}
                          </Badge>
                        </div>
                        <p className="mt-1 font-mono text-xs text-primary">{feat.key}</p>
                        {feat.is_package_gated ? (
                          <p className="mt-2 inline-flex items-center gap-1 text-[11px] font-medium text-muted-foreground">
                            <ShieldCheck className="h-3.5 w-3.5 text-primary" />
                            Enforced on Backend API & Frontend UI
                          </p>
                        ) : null}
                      </div>
                      <div className="mt-3 flex flex-wrap gap-1 border-t border-border pt-2.5">
                        {(feat.plan_slugs ?? []).length > 0 ? (
                          (feat.plan_slugs ?? []).map((slug) => (
                            <Badge key={slug} variant="outline" className="text-[10px] capitalize">
                              {slug}
                            </Badge>
                          ))
                        ) : (
                          <span className="text-[11px] text-muted-foreground">
                            Not assigned to any package
                          </span>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </section>
            ))}
          </div>
        )}
      </div>
    </PlatformPermissionGate>
  );
}
