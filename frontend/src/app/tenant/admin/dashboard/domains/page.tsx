"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { CheckCircle2, Globe, Plus, Star, Trash2 } from "lucide-react";
import { tenantsApi } from "@/lib/api/modules/tenants.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { PageHeader } from "@/components/dashboard/page-header";
import { StatusBadge } from "@/components/dashboard/status-badge";
import { TenantPermissionGate } from "@/components/dashboard/permission-gate";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

export default function TenantDomainsPage() {
  const queryClient = useQueryClient();
  const [domainInput, setDomainInput] = useState("");

  const { data, isLoading } = useQuery({
    queryKey: queryKeys.tenant.domains,
    queryFn: () => tenantsApi.listDomains(),
  });

  const addMut = useMutation({
    mutationFn: () => tenantsApi.addDomain(domainInput.trim().toLowerCase()),
    onSuccess: () => {
      toast.success("Custom domain registered. Add the DNS TXT record below and click Verify.");
      setDomainInput("");
      queryClient.invalidateQueries({ queryKey: queryKeys.tenant.domains });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Could not add domain."),
  });

  const verifyMut = useMutation({
    mutationFn: (id: string) => tenantsApi.verifyDomain(id),
    onSuccess: (res) => {
      if (res.verification_status === "verified") {
        toast.success("DNS verified! Automatic TLS routing has been synced.");
      } else {
        toast.warning("TXT record not detected yet. DNS propagation can take a few minutes.");
      }
      queryClient.invalidateQueries({ queryKey: queryKeys.tenant.domains });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Verification failed."),
  });

  const primaryMut = useMutation({
    mutationFn: (id: string) => tenantsApi.setPrimaryDomain(id),
    onSuccess: () => {
      toast.success("Primary storefront domain updated.");
      queryClient.invalidateQueries({ queryKey: queryKeys.tenant.domains });
    },
  });

  const deleteMut = useMutation({
    mutationFn: (id: string) => tenantsApi.deleteDomain(id),
    onSuccess: () => {
      toast.success("Domain removed.");
      queryClient.invalidateQueries({ queryKey: queryKeys.tenant.domains });
    },
  });

  return (
    <TenantPermissionGate feature="storefront" level="view">
    <div className="space-y-6">
      <PageHeader
        title="Custom Domains"
        description="Connect your own domain to your storefront with DNS TXT verification and automatic HTTPS via Traefik."
      />

      <Card>
        <CardHeader>
          <CardTitle>Add Custom Domain</CardTitle>
        </CardHeader>
        <CardContent>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (domainInput.trim()) addMut.mutate();
            }}
            className="flex flex-col gap-3 sm:flex-row"
          >
            <Input
              value={domainInput}
              onChange={(e) => setDomainInput(e.target.value)}
              placeholder="shop.yourbrand.com"
              className="max-w-md"
            />
            <Button type="submit" disabled={addMut.isPending} className="gap-1.5">
              <Plus className="h-4 w-4" /> Connect Domain
            </Button>
          </form>
        </CardContent>
      </Card>

      <div className="space-y-4">
        {isLoading
          ? Array.from({ length: 2 }).map((_, i) => (
              <div key={i} className="h-28 animate-pulse rounded-xl border border-border bg-card" />
            ))
          : (data?.items ?? []).map((dom) => (
              <Card key={dom.id}>
                <CardContent className="space-y-4 pt-6">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="flex items-center gap-3">
                      <Globe className="h-5 w-5 text-primary" />
                      <div>
                        <div className="flex items-center gap-2">
                          <p className="font-mono text-sm font-semibold text-foreground">
                            {dom.domain}
                          </p>
                          <StatusBadge status={dom.verification_status} />
                          {dom.is_primary ? (
                            <span className="rounded bg-primary-soft px-2 py-0.5 text-[11px] font-semibold text-primary">
                              Primary
                            </span>
                          ) : null}
                        </div>
                        <p className="text-xs text-muted-foreground">
                          {dom.is_custom ? "Custom Hostname" : "Platform Subdomain"}
                        </p>
                      </div>
                    </div>

                    <div className="flex items-center gap-2">
                      {dom.verification_status !== "verified" ? (
                        <Button
                          size="sm"
                          onClick={() => verifyMut.mutate(dom.id)}
                          disabled={verifyMut.isPending}
                          className="gap-1.5"
                        >
                          <CheckCircle2 className="h-3.5 w-3.5" /> Verify DNS
                        </Button>
                      ) : !dom.is_primary ? (
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => primaryMut.mutate(dom.id)}
                          className="gap-1.5"
                        >
                          <Star className="h-3.5 w-3.5" /> Set Primary
                        </Button>
                      ) : null}
                      {dom.is_custom && !dom.is_primary ? (
                        <Button
                          size="icon"
                          variant="ghost"
                          onClick={() => deleteMut.mutate(dom.id)}
                          aria-label="Delete domain"
                        >
                          <Trash2 className="h-4 w-4 text-destructive" />
                        </Button>
                      ) : null}
                    </div>
                  </div>

                  {dom.is_custom && dom.verification_status !== "verified" && dom.dns_instructions ? (
                    <div className="rounded-lg border border-border bg-surface-subtle p-4 font-mono text-xs">
                      <p className="font-sans font-semibold text-foreground">
                        Required DNS Records:
                      </p>
                      <p className="mt-2 text-muted-foreground">
                        1. TXT <span className="text-foreground">{dom.dns_instructions.txt_record_host}</span> →{" "}
                        <span className="text-primary">{dom.dns_instructions.txt_record_value}</span>
                      </p>
                      <p className="mt-1 text-muted-foreground">
                        2. CNAME <span className="text-foreground">{dom.domain}</span> →{" "}
                        <span className="text-primary">{dom.dns_instructions.cname_target}</span>
                      </p>
                    </div>
                  ) : null}
                </CardContent>
              </Card>
            ))}
      </div>
    </div>
    </TenantPermissionGate>
  );
}
