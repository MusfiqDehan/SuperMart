"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Check, Plus, Settings2 } from "lucide-react";
import { platformApi } from "@/lib/api/modules/platform.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { PageHeader } from "@/components/dashboard/page-header";
import { PlatformPermissionGate } from "@/components/dashboard/permission-gate";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { formatMoney } from "@/lib/utils/format";

export default function PlatformPlansPage() {
  const queryClient = useQueryClient();
  const [createOpen, setCreateOpen] = useState(false);
  const [entitlementPkg, setEntitlementPkg] = useState<Record<string, unknown> | null>(null);
  const [selectedFeatureKeys, setSelectedFeatureKeys] = useState<string[]>([]);

  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [monthlyPrice, setMonthlyPrice] = useState("29");
  const [yearlyPrice, setYearlyPrice] = useState("290");
  const [description, setDescription] = useState("");

  const { data: pkgData, isLoading } = useQuery({
    queryKey: queryKeys.platform.packages,
    queryFn: () => platformApi.listPackages(),
  });

  const { data: featuresData } = useQuery({
    queryKey: queryKeys.platform.features({ scope: "tenant" }),
    queryFn: () => platformApi.listFeatures({ scope: "tenant" }),
  });

  const createMut = useMutation({
    mutationFn: () =>
      platformApi.createPackage({
        name,
        slug: slug || name.toLowerCase().replace(/[^a-z0-9]+/g, "-"),
        price_monthly: Number(monthlyPrice),
        price_yearly: Number(yearlyPrice),
        description,
      }),
    onSuccess: () => {
      toast.success("Subscription plan created.");
      setCreateOpen(false);
      setName("");
      setSlug("");
      queryClient.invalidateQueries({ queryKey: queryKeys.platform.packages });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Could not create plan."),
  });

  const saveFeaturesMut = useMutation({
    mutationFn: () =>
      platformApi.updatePackageFeatures(String(entitlementPkg!.id), selectedFeatureKeys),
    onSuccess: () => {
      toast.success("Plan feature entitlements updated and synced to subscribed tenants.");
      setEntitlementPkg(null);
      queryClient.invalidateQueries({ queryKey: queryKeys.platform.packages });
      queryClient.invalidateQueries({ queryKey: ["platform", "features"] });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Update failed."),
  });

  const openEntitlements = async (pkg: Record<string, unknown>) => {
    setEntitlementPkg(pkg);
    const existing = Array.isArray(pkg.features)
      ? pkg.features.map((f) =>
          typeof f === "string" ? f : String((f as Record<string, unknown>).key ?? "")
        )
      : Array.isArray(pkg.feature_keys)
      ? (pkg.feature_keys as string[])
      : [];
    setSelectedFeatureKeys(existing.filter(Boolean));
    try {
      const live = await platformApi.getPackageFeatures(String(pkg.id));
      if (Array.isArray(live.feature_keys)) {
        setSelectedFeatureKeys(live.feature_keys);
      }
    } catch {
      // keep pre-populated list
    }
  };

  return (
    <PlatformPermissionGate moduleKey="platform.packages" level="view">
      <div className="space-y-6">
        <PageHeader
          title="Subscription Plans"
          description="Configure pricing tiers, billing cycles, plan limits, and feature entitlements."
          actions={
            <Button onClick={() => setCreateOpen(true)} className="gap-1.5">
              <Plus className="h-4 w-4" /> New Plan
            </Button>
          }
        />

        <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
          {isLoading
            ? Array.from({ length: 3 }).map((_, i) => (
                <div key={i} className="h-64 animate-pulse rounded-xl border border-border bg-card" />
              ))
            : (pkgData?.items ?? []).map((pkg) => {
                const isCustom = pkg.pricing_model === "custom" || pkg.is_self_service === false;
                return (
                  <Card key={String(pkg.id)}>
                    <CardHeader className="flex flex-row items-start justify-between gap-2">
                      <div>
                        <CardTitle>{String(pkg.name)}</CardTitle>
                        <p className="mt-1 font-mono text-xs text-muted-foreground">
                          {String(pkg.slug ?? "")}
                        </p>
                      </div>
                      <Badge variant={isCustom ? "warning" : "success"}>
                        {isCustom ? "Contact Sales" : "Self-Service"}
                      </Badge>
                    </CardHeader>
                    <CardContent className="space-y-4">
                      <div>
                        <p className="font-heading text-2xl font-bold">
                          {isCustom
                            ? "Custom"
                            : `${formatMoney(Number(pkg.price_monthly ?? pkg.monthly_price ?? 0))}/mo`}
                        </p>
                        {!isCustom ? (
                          <p className="text-xs text-muted-foreground">
                            Yearly: {formatMoney(Number(pkg.price_yearly ?? pkg.yearly_price ?? 0))}/yr
                          </p>
                        ) : null}
                      </div>
                      <p className="text-xs text-muted-foreground">
                        {String(pkg.description ?? "No description.")}
                      </p>
                      <Button
                        variant="outline"
                        size="sm"
                        className="w-full gap-1.5"
                        onClick={() => openEntitlements(pkg)}
                      >
                        <Settings2 className="h-3.5 w-3.5" /> Configure Feature Entitlements
                      </Button>
                    </CardContent>
                  </Card>
                );
              })}
        </div>

        <Dialog open={createOpen} onClose={() => setCreateOpen(false)} title="Create Subscription Plan">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createMut.mutate();
            }}
            className="space-y-4"
          >
            <div className="space-y-1.5">
              <Label htmlFor="pl-name">Plan Name</Label>
              <Input id="pl-name" required value={name} onChange={(e) => setName(e.target.value)} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="pl-slug">Slug</Label>
              <Input id="pl-slug" value={slug} onChange={(e) => setSlug(e.target.value)} placeholder="growth" />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <Label htmlFor="pl-mo">Monthly Price</Label>
                <Input id="pl-mo" type="number" step="0.01" value={monthlyPrice} onChange={(e) => setMonthlyPrice(e.target.value)} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="pl-yr">Yearly Price</Label>
                <Input id="pl-yr" type="number" step="0.01" value={yearlyPrice} onChange={(e) => setYearlyPrice(e.target.value)} />
              </div>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="pl-desc">Description</Label>
              <Input id="pl-desc" value={description} onChange={(e) => setDescription(e.target.value)} />
            </div>
            <div className="flex justify-end gap-2">
              <Button type="button" variant="outline" onClick={() => setCreateOpen(false)}>Cancel</Button>
              <Button type="submit" disabled={createMut.isPending}>Create Plan</Button>
            </div>
          </form>
        </Dialog>

        <Dialog
          open={Boolean(entitlementPkg)}
          onClose={() => setEntitlementPkg(null)}
          title={`Feature Entitlements — ${String(entitlementPkg?.name ?? "")}`}
          maxWidthClass="max-w-2xl"
        >
          <div className="max-h-80 space-y-2 overflow-y-auto pr-1">
            {(featuresData?.items ?? []).map((feat) => {
              const checked = selectedFeatureKeys.includes(feat.key);
              return (
                <label
                  key={feat.key}
                  className="flex cursor-pointer items-center justify-between rounded-lg border border-border px-3 py-2 text-sm hover:bg-surface-subtle"
                >
                  <div>
                    <p className="font-medium text-foreground">{feat.name}</p>
                    <p className="font-mono text-xs text-muted-foreground">{feat.key}</p>
                  </div>
                  <button
                    type="button"
                    onClick={() =>
                      setSelectedFeatureKeys((prev) =>
                        prev.includes(feat.key)
                          ? prev.filter((k) => k !== feat.key)
                          : [...prev, feat.key]
                      )
                    }
                    className={`flex h-6 w-6 items-center justify-center rounded border ${
                      checked
                        ? "border-primary bg-primary text-primary-foreground"
                        : "border-border bg-background"
                    }`}
                  >
                    {checked ? <Check className="h-3.5 w-3.5" /> : null}
                  </button>
                </label>
              );
            })}
          </div>
          <div className="mt-5 flex justify-end gap-2">
            <Button variant="outline" onClick={() => setEntitlementPkg(null)}>Cancel</Button>
            <Button onClick={() => saveFeaturesMut.mutate()} disabled={saveFeaturesMut.isPending}>
              Save Entitlements
            </Button>
          </div>
        </Dialog>
      </div>
    </PlatformPermissionGate>
  );
}
