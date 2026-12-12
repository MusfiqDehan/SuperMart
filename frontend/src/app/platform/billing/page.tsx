"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { CreditCard, Plus } from "lucide-react";
import { platformApi } from "@/lib/api/modules/platform.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { PageHeader } from "@/components/dashboard/page-header";
import { StatusBadge } from "@/components/dashboard/status-badge";
import { PlatformPermissionGate } from "@/components/dashboard/permission-gate";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";

export default function PlatformBillingPage() {
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const [provider, setProvider] = useState("sslcommerz");
  const [storeId, setStoreId] = useState("");
  const [storePassword, setStorePassword] = useState("");
  const [isSandbox, setIsSandbox] = useState(true);

  const { data, isLoading } = useQuery({
    queryKey: queryKeys.platform.gateways,
    queryFn: () => platformApi.listGateways(),
  });

  const createMut = useMutation({
    mutationFn: () =>
      platformApi.createGateway({
        provider,
        store_id: storeId,
        store_password: storePassword,
        is_sandbox: isSandbox,
        is_active: true,
      }),
    onSuccess: () => {
      toast.success("Platform billing gateway configured.");
      setOpen(false);
      setStoreId("");
      setStorePassword("");
      queryClient.invalidateQueries({ queryKey: queryKeys.platform.gateways });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Could not save gateway."),
  });

  return (
    <PlatformPermissionGate moduleKey="platform.billing" level="view">
      <div className="space-y-6">
        <PageHeader
          title="Platform Billing & Gateways"
          description="Configure platform payment gateways used to collect tenant subscription payments."
          actions={
            <Button onClick={() => setOpen(true)} className="gap-1.5">
              <Plus className="h-4 w-4" /> Add Gateway
            </Button>
          }
        />

        <div className="grid gap-4 md:grid-cols-2">
          {isLoading
            ? Array.from({ length: 2 }).map((_, i) => (
                <div key={i} className="h-36 animate-pulse rounded-xl border border-border bg-card" />
              ))
            : (data?.items ?? []).length === 0
            ? (
                <Card className="col-span-full">
                  <CardContent className="py-10 text-center text-sm text-muted-foreground">
                    No platform payment gateways configured yet.
                  </CardContent>
                </Card>
              )
            : (data?.items ?? []).map((gw) => (
                <Card key={String(gw.id)}>
                  <CardHeader className="flex flex-row items-center justify-between">
                    <CardTitle className="flex items-center gap-2 uppercase">
                      <CreditCard className="h-4 w-4 text-primary" />
                      {String(gw.provider ?? gw.name ?? "Gateway")}
                    </CardTitle>
                    <StatusBadge status={gw.is_active ? "active" : "inactive"} />
                  </CardHeader>
                  <CardContent className="space-y-1 text-xs text-muted-foreground">
                    <p>Mode: {gw.is_sandbox ? "Sandbox" : "Live Production"}</p>
                    <p>Store ID: {String(gw.store_id ?? "Configured")}</p>
                  </CardContent>
                </Card>
              ))}
        </div>

        <Dialog open={open} onClose={() => setOpen(false)} title="Configure Payment Gateway">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createMut.mutate();
            }}
            className="space-y-4"
          >
            <div className="space-y-1.5">
              <Label htmlFor="gw-prov">Provider</Label>
              <Input id="gw-prov" required value={provider} onChange={(e) => setProvider(e.target.value)} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="gw-sid">Store ID</Label>
              <Input id="gw-sid" required value={storeId} onChange={(e) => setStoreId(e.target.value)} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="gw-pw">Store Password / Secret</Label>
              <Input id="gw-pw" type="password" required value={storePassword} onChange={(e) => setStorePassword(e.target.value)} />
            </div>
            <div className="flex items-center justify-between">
              <Label>Sandbox Mode</Label>
              <Switch checked={isSandbox} onCheckedChange={setIsSandbox} />
            </div>
            <div className="flex justify-end gap-2">
              <Button type="button" variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
              <Button type="submit" disabled={createMut.isPending}>Save Gateway</Button>
            </div>
          </form>
        </Dialog>
      </div>
    </PlatformPermissionGate>
  );
}
