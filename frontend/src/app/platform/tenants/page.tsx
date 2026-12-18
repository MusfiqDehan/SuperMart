"use client";

import { useState } from "react";
import Link from "next/link";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { DataTableColumnDef as ColumnDef } from "@/components/dashboard/data-table";
import { toast } from "sonner";
import { ExternalLink, Lock, Pause, Play, Plus, Unlock } from "lucide-react";
import { platformApi, type PlatformTenantRecord } from "@/lib/api/modules/platform.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { useCursorPagination } from "@/lib/hooks/use-cursor-pagination";
import { PageHeader } from "@/components/dashboard/page-header";
import { DataTable } from "@/components/dashboard/data-table";
import { StatusBadge } from "@/components/dashboard/status-badge";
import { ConfirmDialog } from "@/components/dashboard/confirm-dialog";
import { PlatformPermissionGate } from "@/components/dashboard/permission-gate";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Dialog } from "@/components/ui/dialog";
import { formatDate } from "@/lib/utils/format";

export default function PlatformTenantsPage() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const pager = useCursorPagination(10);
  const [createOpen, setCreateOpen] = useState(false);
  const [confirmTarget, setConfirmTarget] = useState<{
    tenant: PlatformTenantRecord;
    action: "suspend" | "activate" | "enable_read_only" | "disable_read_only";
  } | null>(null);

  const [newName, setNewName] = useState("");
  const [newSubdomain, setNewSubdomain] = useState("");
  const [newEmail, setNewEmail] = useState("");
  const [newOwnerName, setNewOwnerName] = useState("");

  const { data, isLoading, isFetching } = useQuery({
    queryKey: queryKeys.platform.tenants({
      search,
      status: statusFilter,
      cursor: pager.cursor,
      page_size: pager.pageSize,
    }),
    queryFn: () =>
      platformApi.listTenants({
        search: search || undefined,
        status: statusFilter || undefined,
        cursor: pager.cursor,
        page_size: pager.pageSize,
      }),
    placeholderData: keepPreviousData,
  });

  const { data: counts } = useQuery({
    queryKey: queryKeys.platform.tenantCounts,
    queryFn: () => platformApi.getTenantCounts(),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      platformApi.createTenant({
        name: newName,
        subdomain: newSubdomain.toLowerCase().replace(/[^a-z0-9-]/g, ""),
        email: newEmail,
        owner_full_name: newOwnerName,
      }),
    onSuccess: () => {
      toast.success("Tenant provisioned successfully.");
      setCreateOpen(false);
      setNewName("");
      setNewSubdomain("");
      setNewEmail("");
      setNewOwnerName("");
      queryClient.invalidateQueries({ queryKey: ["platform", "tenants"] });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Failed to create tenant."),
  });

  const toggleStatusMutation = useMutation({
    mutationFn: async ({
      tenant,
      action,
    }: {
      tenant: PlatformTenantRecord;
      action: "suspend" | "activate" | "enable_read_only" | "disable_read_only";
    }) => {
      if (action === "suspend") return platformApi.suspendTenant(tenant.id, "Suspended by platform admin");
      if (action === "activate") return platformApi.activateTenant(tenant.id);
      if (action === "enable_read_only") return platformApi.setTenantReadOnly(tenant.id, true);
      return platformApi.setTenantReadOnly(tenant.id, false);
    },
    onSuccess: (_, vars) => {
      const messages = {
        suspend: `${vars.tenant.name} suspended.`,
        activate: `${vars.tenant.name} reactivated.`,
        enable_read_only: `${vars.tenant.name} switched to Read-Only mode.`,
        disable_read_only: `Write access restored for ${vars.tenant.name}.`,
      };
      toast.success(messages[vars.action]);
      setConfirmTarget(null);
      queryClient.invalidateQueries({ queryKey: ["platform", "tenants"] });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Action failed."),
  });

  const columns: ColumnDef<PlatformTenantRecord>[] = [
    {
      accessorKey: "name",
      header: "Tenant",
      cell: ({ row }) => (
        <div>
          <Link
            href={`/platform/tenants/${row.original.id}`}
            className="font-semibold text-foreground hover:text-primary hover:underline"
          >
            {row.original.name}
          </Link>
          <p className="font-mono text-xs text-muted-foreground">
            {row.original.primary_domain || row.original.slug}
          </p>
        </div>
      ),
    },
    {
      accessorKey: "status",
      header: "Status",
      cell: ({ row }) => (
        <div className="flex flex-wrap items-center gap-1.5">
          <StatusBadge status={row.original.status || (row.original.is_active ? "active" : "suspended")} />
          {row.original.is_read_only ? (
            <Badge variant="warning" className="gap-1">
              <Lock className="h-3 w-3" /> Read-Only
            </Badge>
          ) : null}
        </div>
      ),
    },
    {
      accessorKey: "subscription",
      header: "Plan",
      cell: ({ row }) => (
        <span className="text-sm text-foreground">
          {row.original.subscription?.package_name || "No plan"}
        </span>
      ),
    },
    {
      accessorKey: "created_at",
      header: "Created",
      cell: ({ row }) => <span className="text-xs text-muted-foreground">{formatDate(row.original.created_at)}</span>,
    },
    {
      id: "actions",
      header: "",
      cell: ({ row }) => {
        const isSuspended =
          row.original.status === "suspended" || row.original.is_active === false;
        const isReadOnly = Boolean(row.original.is_read_only);
        return (
          <div className="flex items-center justify-end gap-1.5">
            <Link href={`/platform/tenants/${row.original.id}`}>
              <Button variant="ghost" size="sm" className="gap-1">
                Manage <ExternalLink className="h-3.5 w-3.5" />
              </Button>
            </Link>
            <Button
              variant="outline"
              size="sm"
              className={
                isReadOnly
                  ? "gap-1 border-warning/40 bg-warning/10 text-warning hover:bg-warning/20"
                  : "gap-1 text-warning hover:text-warning"
              }
              onClick={() =>
                setConfirmTarget({
                  tenant: row.original,
                  action: isReadOnly ? "disable_read_only" : "enable_read_only",
                })
              }
            >
              {isReadOnly ? (
                <>
                  <Unlock className="h-3.5 w-3.5" /> Unlock Write
                </>
              ) : (
                <>
                  <Lock className="h-3.5 w-3.5" /> Read-Only
                </>
              )}
            </Button>
            {isSuspended ? (
              <Button
                variant="outline"
                size="sm"
                className="gap-1"
                onClick={() => setConfirmTarget({ tenant: row.original, action: "activate" })}
              >
                <Play className="h-3.5 w-3.5" /> Activate
              </Button>
            ) : (
              <Button
                variant="ghost"
                size="sm"
                className="gap-1 text-danger hover:text-danger"
                onClick={() => setConfirmTarget({ tenant: row.original, action: "suspend" })}
              >
                <Pause className="h-3.5 w-3.5" /> Suspend
              </Button>
            )}
          </div>
        );
      },
    },
  ];

  return (
    <PlatformPermissionGate moduleKey="platform.tenants" level="view">
      <div className="space-y-6">
        <PageHeader
          title="Tenants"
          description="Provision, inspect, configure domains, override features, and manage tenant lifecycles."
          actions={
            <Button onClick={() => setCreateOpen(true)} className="gap-1.5">
              <Plus className="h-4 w-4" /> Create Tenant
            </Button>
          }
        />

        {counts ? (
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
            {["total", "active", "trial", "suspended", "pending"].map((k) => (
              <div key={k} className="rounded-xl border border-border bg-card px-4 py-3">
                <p className="text-xs capitalize text-muted-foreground">{k}</p>
                <p className="mt-1 font-heading text-2xl font-bold tabular-nums text-foreground">
                  {counts[k] ?? 0}
                </p>
              </div>
            ))}
          </div>
        ) : null}

        <DataTable
          columns={columns}
          data={data?.items ?? []}
          loading={isLoading}
          fetching={isFetching}
          pagination={data?.pagination}
          onCursorChange={pager.onCursorChange}
          pageSize={pager.pageSize}
          onPageSizeChange={pager.onPageSizeChange}
          pageNumber={pager.pageNumber}
          searchValue={search}
          onSearchChange={(val) => {
            setSearch(val);
            pager.reset();
          }}
          searchPlaceholder="Search tenants by name, slug, or domain..."
          emptyTitle="No tenants match your filters"
          toolbar={
            <Select
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value);
                pager.reset();
              }}
              className="w-40"
              aria-label="Filter by status"
            >
              <option value="">All statuses</option>
              <option value="active">Active</option>
              <option value="trial">Trial</option>
              <option value="suspended">Suspended</option>
              <option value="pending">Pending</option>
            </Select>
          }
        />

        <Dialog
          open={createOpen}
          onClose={() => setCreateOpen(false)}
          title="Create New Tenant"
          description="Provision an isolated PostgreSQL schema and initial domain."
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createMutation.mutate();
            }}
            className="space-y-4"
          >
            <div className="space-y-1.5">
              <Label htmlFor="ct-name">Company Name</Label>
              <Input id="ct-name" required value={newName} onChange={(e) => setNewName(e.target.value)} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="ct-sub">Subdomain</Label>
              <Input
                id="ct-sub"
                required
                value={newSubdomain}
                onChange={(e) => setNewSubdomain(e.target.value)}
                placeholder="tenant1"
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="ct-owner">Owner Full Name</Label>
              <Input id="ct-owner" required value={newOwnerName} onChange={(e) => setNewOwnerName(e.target.value)} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="ct-email">Owner Email</Label>
              <Input id="ct-email" type="email" required value={newEmail} onChange={(e) => setNewEmail(e.target.value)} />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button type="button" variant="outline" onClick={() => setCreateOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" disabled={createMutation.isPending}>
                {createMutation.isPending ? "Creating..." : "Provision Tenant"}
              </Button>
            </div>
          </form>
        </Dialog>

        <ConfirmDialog
          open={Boolean(confirmTarget)}
          onClose={() => setConfirmTarget(null)}
          title={
            confirmTarget?.action === "suspend"
              ? `Suspend ${confirmTarget.tenant.name}?`
              : confirmTarget?.action === "activate"
              ? `Reactivate ${confirmTarget.tenant.name}?`
              : confirmTarget?.action === "enable_read_only"
              ? `Enable Read-Only Mode for ${confirmTarget.tenant.name}?`
              : `Disable Read-Only Mode for ${confirmTarget?.tenant.name}?`
          }
          description={
            confirmTarget?.action === "suspend"
              ? "Suspending immediately blocks staff dashboard logins and pauses the public storefront."
              : confirmTarget?.action === "activate"
              ? "Reactivating restores full staff dashboard and storefront access."
              : confirmTarget?.action === "enable_read_only"
              ? "This tenant will only be able to view data. All create, update, patch, and delete operations will be blocked across their workspace and storefront."
              : "This restores create, update, patch, and delete operations for this tenant."
          }
          confirmLabel={
            confirmTarget?.action === "suspend"
              ? "Suspend Tenant"
              : confirmTarget?.action === "activate"
              ? "Reactivate Tenant"
              : confirmTarget?.action === "enable_read_only"
              ? "Enable Read-Only"
              : "Unlock Write Access"
          }
          destructive={
            confirmTarget?.action === "suspend" || confirmTarget?.action === "enable_read_only"
          }
          loading={toggleStatusMutation.isPending}
          onConfirm={() => {
            if (confirmTarget) toggleStatusMutation.mutate(confirmTarget);
          }}
        />
      </div>
    </PlatformPermissionGate>
  );
}
