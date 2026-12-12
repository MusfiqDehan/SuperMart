"use client";

import { use, useMemo, useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  ArrowLeft,
  CheckCircle2,
  Globe,
  Lock,
  Pause,
  Play,
  Plus,
  ShieldCheck,
  Trash2,
  Unlock,
} from "lucide-react";
import {
  platformApi,
  type TenantFeatureOverrideValue,
} from "@/lib/api/modules/platform.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { PageHeader } from "@/components/dashboard/page-header";
import { StatusBadge } from "@/components/dashboard/status-badge";
import { ConfirmDialog } from "@/components/dashboard/confirm-dialog";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";

function overrideState(val: TenantFeatureOverrideValue | undefined): "inherit" | "enable" | "disable" {
  if (val === undefined || val === null) return "inherit";
  if (typeof val === "boolean") return val ? "enable" : "disable";
  if (typeof val === "object") {
    return val.force_enable || val.enabled ? "enable" : "disable";
  }
  return "inherit";
}

export default function PlatformTenantDetailPage({
  params,
}: {
  params: Promise<{ tenantId: string }>;
}) {
  const { tenantId } = use(params);
  const queryClient = useQueryClient();

  const [newDomain, setNewDomain] = useState("");
  const [featureSearch, setFeatureSearch] = useState("");
  const [onlyGated, setOnlyGated] = useState(true);
  const [confirmSuspend, setConfirmSuspend] = useState(false);
  const [confirmReadOnly, setConfirmReadOnly] = useState(false);

  const { data: tenant, isLoading } = useQuery({
    queryKey: queryKeys.platform.tenantDetail(tenantId),
    queryFn: () => platformApi.getTenant(tenantId),
  });

  const { data: domainsData } = useQuery({
    queryKey: queryKeys.platform.tenantDomains(tenantId),
    queryFn: () => platformApi.listTenantDomains(tenantId),
  });

  const { data: featureSnapshot, isLoading: snapshotLoading } = useQuery({
    queryKey: queryKeys.platform.tenantFeatures(tenantId),
    queryFn: () => platformApi.getTenantFeatureSnapshot(tenantId),
  });

  const { data: allFeatures } = useQuery({
    queryKey: queryKeys.platform.features(),
    queryFn: () => platformApi.listFeatures(),
  });

  const addDomainMut = useMutation({
    mutationFn: () =>
      platformApi.addTenantDomain(tenantId, { domain: newDomain.trim(), is_custom: true }),
    onSuccess: () => {
      toast.success("Custom domain added. Follow DNS verification steps.");
      setNewDomain("");
      queryClient.invalidateQueries({ queryKey: queryKeys.platform.tenantDomains(tenantId) });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Could not add domain."),
  });

  const verifyDomainMut = useMutation({
    mutationFn: (domainId: string) => platformApi.verifyTenantDomain(tenantId, domainId),
    onSuccess: () => {
      toast.success("DNS verification check completed.");
      queryClient.invalidateQueries({ queryKey: queryKeys.platform.tenantDomains(tenantId) });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Verification failed."),
  });

  const deleteDomainMut = useMutation({
    mutationFn: (domainId: string) => platformApi.deleteTenantDomain(tenantId, domainId),
    onSuccess: () => {
      toast.success("Domain removed.");
      queryClient.invalidateQueries({ queryKey: queryKeys.platform.tenantDomains(tenantId) });
    },
  });

  const overrideMut = useMutation({
    mutationFn: ({
      featureKey,
      mode,
    }: {
      featureKey: string;
      mode: "inherit" | "enable" | "disable";
    }) => {
      const value: TenantFeatureOverrideValue =
        mode === "inherit"
          ? null
          : mode === "enable"
          ? { enabled: true, force_enable: true }
          : false;
      return platformApi.patchTenantFeatureOverrides(tenantId, { [featureKey]: value });
    },
    onSuccess: (_, vars) => {
      toast.success(
        vars.mode === "inherit"
          ? `${vars.featureKey}: reverted to package default.`
          : vars.mode === "enable"
          ? `${vars.featureKey}: enabled for tenant.`
          : `${vars.featureKey}: disabled for tenant.`
      );
      queryClient.invalidateQueries({ queryKey: queryKeys.platform.tenantFeatures(tenantId) });
      queryClient.invalidateQueries({ queryKey: ["platform", "features"] });
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Could not update feature access."),
  });

  const suspendMut = useMutation({
    mutationFn: () =>
      tenant?.status === "suspended"
        ? platformApi.activateTenant(tenantId)
        : platformApi.suspendTenant(tenantId, "Suspended by platform admin"),
    onSuccess: () => {
      toast.success("Tenant status updated.");
      setConfirmSuspend(false);
      queryClient.invalidateQueries({ queryKey: queryKeys.platform.tenantDetail(tenantId) });
    },
  });

  const readOnlyMut = useMutation({
    mutationFn: () => platformApi.setTenantReadOnly(tenantId, !tenant?.is_read_only),
    onSuccess: (updated) => {
      toast.success(
        updated.is_read_only
          ? `${updated.name} switched to Read-Only mode.`
          : `Write access restored for ${updated.name}.`
      );
      setConfirmReadOnly(false);
      queryClient.invalidateQueries({ queryKey: queryKeys.platform.tenantDetail(tenantId) });
      queryClient.invalidateQueries({ queryKey: ["platform", "tenants"] });
    },
    onError: (err) =>
      toast.error(err instanceof ApiError ? err.message : "Could not update Read-Only mode."),
  });

  const visibleFeatures = useMemo(() => {
    const list = allFeatures?.items ?? [];
    return list.filter((f) => {
      if (onlyGated && !f.is_package_gated) return false;
      if (!featureSearch.trim()) return true;
      const q = featureSearch.toLowerCase();
      return (
        f.name.toLowerCase().includes(q) ||
        f.key.toLowerCase().includes(q) ||
        (f.category ?? "").toLowerCase().includes(q)
      );
    });
  }, [allFeatures?.items, featureSearch, onlyGated]);

  if (isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-10 w-64" />
        <Skeleton className="h-48 w-full" />
      </div>
    );
  }

  if (!tenant) {
    return <p className="text-sm text-muted-foreground">Tenant not found.</p>;
  }

  const isSuspended = tenant.status === "suspended" || tenant.is_active === false;
  const isReadOnly = Boolean(tenant.is_read_only);
  const packageSet = new Set(featureSnapshot?.package_features ?? []);
  const effectiveSet = new Set(featureSnapshot?.effective_features ?? []);
  const overridesMap = featureSnapshot?.overrides ?? {};

  return (
    <div className="space-y-6">
      <Link
        href="/platform/tenants"
        className="inline-flex items-center gap-1.5 text-xs font-medium text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="h-3.5 w-3.5" /> Back to Tenants
      </Link>

      <PageHeader
        title={tenant.name}
        description={`Schema: ${tenant.schema_name || tenant.slug} · Primary domain: ${tenant.primary_domain || "—"}`}
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge status={tenant.status || "active"} />
            {isReadOnly ? (
              <Badge variant="warning" className="gap-1">
                <Lock className="h-3 w-3" /> Read-Only
              </Badge>
            ) : null}
            <Button
              variant="outline"
              size="sm"
              className={
                isReadOnly
                  ? "gap-1.5 border-warning/40 bg-warning/10 text-warning hover:bg-warning/20"
                  : "gap-1.5 text-warning hover:text-warning"
              }
              onClick={() => setConfirmReadOnly(true)}
            >
              {isReadOnly ? <Unlock className="h-3.5 w-3.5" /> : <Lock className="h-3.5 w-3.5" />}
              {isReadOnly ? "Unlock Write" : "Read-Only"}
            </Button>
            <Button
              variant={isSuspended ? "default" : "destructive"}
              size="sm"
              className="gap-1.5"
              onClick={() => setConfirmSuspend(true)}
            >
              {isSuspended ? <Play className="h-3.5 w-3.5" /> : <Pause className="h-3.5 w-3.5" />}
              {isSuspended ? "Reactivate Tenant" : "Suspend Tenant"}
            </Button>
          </div>
        }
      />

      {/* Domains Management */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Globe className="h-4 w-4 text-primary" /> Domains & Custom Hostnames
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (newDomain.trim()) addDomainMut.mutate();
            }}
            className="flex max-w-md gap-2"
          >
            <Input
              value={newDomain}
              onChange={(e) => setNewDomain(e.target.value)}
              placeholder="shop.custombrand.com"
            />
            <Button type="submit" size="sm" disabled={addDomainMut.isPending} className="gap-1">
              <Plus className="h-3.5 w-3.5" /> Add
            </Button>
          </form>

          <div className="divide-y divide-border rounded-lg border border-border">
            {(domainsData?.items ?? []).length === 0 ? (
              <p className="p-4 text-xs text-muted-foreground">No domains attached.</p>
            ) : (
              (domainsData?.items ?? []).map((dom) => {
                const id = String(dom.id);
                const status = dom.is_verified === false ? "pending" : String(dom.verification_status ?? "verified");
                return (
                  <div key={id} className="flex flex-wrap items-center justify-between gap-2 p-3 text-sm">
                    <div>
                      <p className="font-mono text-xs font-semibold text-foreground">
                        {String(dom.domain)}
                      </p>
                      <div className="mt-1 flex items-center gap-2">
                        <StatusBadge status={status} />
                        {dom.is_primary ? (
                          <span className="text-[11px] font-medium text-primary">Primary</span>
                        ) : null}
                      </div>
                    </div>
                    <div className="flex items-center gap-1.5">
                      {status !== "verified" ? (
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => verifyDomainMut.mutate(id)}
                          disabled={verifyDomainMut.isPending}
                          className="gap-1"
                        >
                          <CheckCircle2 className="h-3.5 w-3.5" /> Verify DNS
                        </Button>
                      ) : null}
                      {!dom.is_primary ? (
                        <Button
                          size="icon"
                          variant="ghost"
                          onClick={() => deleteDomainMut.mutate(id)}
                          aria-label="Remove domain"
                        >
                          <Trash2 className="h-3.5 w-3.5 text-destructive" />
                        </Button>
                      ) : null}
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </CardContent>
      </Card>

      {/* Tenant Feature Access Matrix */}
      <Card>
        <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-primary" /> Feature Access & Overrides
            </CardTitle>
            <p className="mt-1 text-xs text-muted-foreground">
              Tenant inherits features from their purchased package ({featureSnapshot?.plan || "—"}).
              Override any feature below to explicitly enable or disable it for this tenant.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Input
              value={featureSearch}
              onChange={(e) => setFeatureSearch(e.target.value)}
              placeholder="Search feature..."
              className="h-8 w-48 text-xs"
            />
            <label className="flex items-center gap-1.5 text-xs text-muted-foreground">
              <input
                type="checkbox"
                checked={onlyGated}
                onChange={(e) => setOnlyGated(e.target.checked)}
              />
              API-Gated Only
            </label>
          </div>
        </CardHeader>
        <CardContent>
          {snapshotLoading ? (
            <Skeleton className="h-48 w-full" />
          ) : (
            <div className="overflow-x-auto rounded-lg border border-border">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-border bg-surface-subtle text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  <tr>
                    <th className="px-4 py-2.5">Feature</th>
                    <th className="px-4 py-2.5">Purchased Package</th>
                    <th className="px-4 py-2.5">Effective</th>
                    <th className="px-4 py-2.5 text-right">Override Control</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {visibleFeatures.map((feat) => {
                    const inPkg = packageSet.has(feat.key);
                    const isEffective = effectiveSet.has(feat.key);
                    const mode = overrideState(overridesMap[feat.key]);

                    return (
                      <tr key={feat.key} className="hover:bg-surface-subtle/40">
                        <td className="px-4 py-2.5">
                          <p className="font-medium text-foreground">{feat.name}</p>
                          <p className="font-mono text-[11px] text-muted-foreground">
                            {feat.key} · {feat.category || "General"}
                          </p>
                        </td>
                        <td className="px-4 py-2.5">
                          <Badge variant={inPkg ? "default" : "outline"}>
                            {inPkg ? "In Plan" : "Not in Plan"}
                          </Badge>
                        </td>
                        <td className="px-4 py-2.5">
                          <Badge variant={isEffective ? "success" : "destructive"}>
                            {isEffective ? "Enabled" : "Disabled"}
                          </Badge>
                        </td>
                        <td className="px-4 py-2.5 text-right">
                          <div className="inline-flex rounded-lg border border-border bg-background p-0.5">
                            {(
                              [
                                ["inherit", "Plan"],
                                ["enable", "Enable"],
                                ["disable", "Disable"],
                              ] as const
                            ).map(([btnMode, label]) => (
                              <button
                                key={btnMode}
                                type="button"
                                disabled={overrideMut.isPending}
                                onClick={() =>
                                  overrideMut.mutate({ featureKey: feat.key, mode: btnMode })
                                }
                                className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors ${
                                  mode === btnMode
                                    ? btnMode === "disable"
                                      ? "bg-destructive text-destructive-foreground"
                                      : "bg-primary text-primary-foreground"
                                    : "text-muted-foreground hover:text-foreground"
                                }`}
                              >
                                {label}
                              </button>
                            ))}
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>

      <ConfirmDialog
        open={confirmSuspend}
        onClose={() => setConfirmSuspend(false)}
        title={isSuspended ? `Reactivate ${tenant.name}?` : `Suspend ${tenant.name}?`}
        description={
          isSuspended
            ? "This restores storefront and staff dashboard access immediately."
            : "This immediately locks staff access and pauses the public storefront."
        }
        confirmLabel={isSuspended ? "Reactivate" : "Suspend"}
        destructive={!isSuspended}
        loading={suspendMut.isPending}
        onConfirm={() => suspendMut.mutate()}
      />

      <ConfirmDialog
        open={confirmReadOnly}
        onClose={() => setConfirmReadOnly(false)}
        title={
          isReadOnly
            ? `Disable Read-Only Mode for ${tenant.name}?`
            : `Enable Read-Only Mode for ${tenant.name}?`
        }
        description={
          isReadOnly
            ? "This restores create, update, patch, and delete operations for this tenant."
            : "This tenant will only be able to view data. All create, update, patch, and delete operations will be blocked."
        }
        confirmLabel={isReadOnly ? "Unlock Write Access" : "Enable Read-Only"}
        destructive={!isReadOnly}
        loading={readOnlyMut.isPending}
        onConfirm={() => readOnlyMut.mutate()}
      />
    </div>
  );
}
