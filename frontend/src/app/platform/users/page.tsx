"use client";

import { useState } from "react";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { DataTableColumnDef as ColumnDef } from "@/components/dashboard/data-table";
import { toast } from "sonner";
import { UserCheck, UserMinus, UserPlus } from "lucide-react";
import { platformApi } from "@/lib/api/modules/platform.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { useCursorPagination } from "@/lib/hooks/use-cursor-pagination";
import { PageHeader } from "@/components/dashboard/page-header";
import { DataTable } from "@/components/dashboard/data-table";
import { StatusBadge } from "@/components/dashboard/status-badge";
import { PlatformPermissionGate } from "@/components/dashboard/permission-gate";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";

export default function PlatformUsersPage() {
  const queryClient = useQueryClient();
  const [includeInactive, setIncludeInactive] = useState(true);
  const pager = useCursorPagination(10);
  const [inviteOpen, setInviteOpen] = useState(false);
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRoleId, setInviteRoleId] = useState("");

  const { data, isLoading, isFetching } = useQuery({
    queryKey: queryKeys.platform.users({
      include_inactive: includeInactive,
      cursor: pager.cursor,
      page_size: pager.pageSize,
    }),
    queryFn: () =>
      platformApi.listUsers({
        include_inactive: includeInactive ? "1" : undefined,
        cursor: pager.cursor,
        page_size: pager.pageSize,
      }),
    placeholderData: keepPreviousData,
  });

  const { data: rolesData } = useQuery({
    queryKey: queryKeys.platform.roles,
    queryFn: () => platformApi.listRoles(),
  });

  const inviteMut = useMutation({
    mutationFn: () =>
      platformApi.inviteUser({
        email: inviteEmail,
        role_ids: inviteRoleId ? [inviteRoleId] : undefined,
      }),
    onSuccess: () => {
      toast.success("Platform administrator invitation sent.");
      setInviteOpen(false);
      setInviteEmail("");
      queryClient.invalidateQueries({ queryKey: ["platform", "users"] });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Could not send invite."),
  });

  const toggleUserMut = useMutation({
    mutationFn: ({ id, active }: { id: string; active: boolean }) =>
      active ? platformApi.deactivateUser(id) : platformApi.reactivateUser(id),
    onSuccess: () => {
      toast.success("User account updated.");
      queryClient.invalidateQueries({ queryKey: ["platform", "users"] });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Update failed."),
  });

  const columns: ColumnDef<Record<string, unknown>>[] = [
    {
      accessorKey: "full_name",
      header: "Administrator",
      cell: ({ row }) => (
        <div>
          <p className="font-medium text-foreground">{String(row.original.full_name ?? "—")}</p>
          <p className="text-xs text-muted-foreground">{String(row.original.email ?? "")}</p>
        </div>
      ),
    },
    {
      accessorKey: "roles",
      header: "Roles",
      cell: ({ row }) => {
        const roles = (row.original.roles ?? row.original.platform_roles ?? []) as unknown[];
        return (
          <span className="text-xs text-muted-foreground">
            {roles.map((r) => (typeof r === "string" ? r : String((r as Record<string, unknown>).name ?? ""))).join(", ") || "—"}
          </span>
        );
      },
    },
    {
      accessorKey: "is_active",
      header: "Status",
      cell: ({ row }) => (
        <StatusBadge status={row.original.is_active !== false ? "active" : "inactive"} />
      ),
    },
    {
      id: "actions",
      header: "",
      cell: ({ row }) => {
        const active = row.original.is_active !== false;
        return (
          <div className="flex justify-end">
            <Button
              size="sm"
              variant="ghost"
              className="gap-1"
              onClick={() => toggleUserMut.mutate({ id: String(row.original.id), active })}
            >
              {active ? <UserMinus className="h-3.5 w-3.5 text-danger" /> : <UserCheck className="h-3.5 w-3.5 text-success" />}
              {active ? "Deactivate" : "Reactivate"}
            </Button>
          </div>
        );
      },
    },
  ];

  return (
    <PlatformPermissionGate moduleKey="platform.platform_users" level="view">
      <div className="space-y-6">
        <PageHeader
          title="Platform Users"
          description="Invite, deactivate, and reactivate global SuperMart administrators."
          actions={
            <Button onClick={() => setInviteOpen(true)} className="gap-1.5">
              <UserPlus className="h-4 w-4" /> Invite Admin
            </Button>
          }
        />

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
          emptyTitle="No platform users found"
          toolbar={
            <label className="flex items-center gap-2 text-xs text-muted-foreground">
              <input
                type="checkbox"
                checked={includeInactive}
                onChange={(e) => {
                  setIncludeInactive(e.target.checked);
                  pager.reset();
                }}
              />
              Show deactivated accounts
            </label>
          }
        />

        <Dialog open={inviteOpen} onClose={() => setInviteOpen(false)} title="Invite Platform Administrator">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              inviteMut.mutate();
            }}
            className="space-y-4"
          >
            <div className="space-y-1.5">
              <Label htmlFor="pu-email">Email Address</Label>
              <Input id="pu-email" type="email" required value={inviteEmail} onChange={(e) => setInviteEmail(e.target.value)} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="pu-role">Platform Role</Label>
              <Select id="pu-role" value={inviteRoleId} onChange={(e) => setInviteRoleId(e.target.value)}>
                <option value="">Default role</option>
                {(rolesData?.items ?? []).map((r) => (
                  <option key={r.id} value={r.id}>{r.name}</option>
                ))}
              </Select>
            </div>
            <div className="flex justify-end gap-2">
              <Button type="button" variant="outline" onClick={() => setInviteOpen(false)}>Cancel</Button>
              <Button type="submit" disabled={inviteMut.isPending}>Send Invite</Button>
            </div>
          </form>
        </Dialog>
      </div>
    </PlatformPermissionGate>
  );
}
