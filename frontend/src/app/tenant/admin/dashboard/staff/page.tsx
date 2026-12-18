"use client";

import { useState } from "react";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { DataTableColumnDef as ColumnDef } from "@/components/dashboard/data-table";
import { toast } from "sonner";
import { UserCheck, UserMinus, UserPlus } from "lucide-react";
import { tenantsApi } from "@/lib/api/modules/tenants.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { useCursorPagination } from "@/lib/hooks/use-cursor-pagination";
import { PageHeader } from "@/components/dashboard/page-header";
import { DataTable } from "@/components/dashboard/data-table";
import { StatusBadge } from "@/components/dashboard/status-badge";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";

export default function TenantStaffPage() {
  const queryClient = useQueryClient();
  const [includeInactive, setIncludeInactive] = useState(true);
  const pager = useCursorPagination(10);
  const [open, setOpen] = useState(false);
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [roleId, setRoleId] = useState("");

  const { data, isLoading, isFetching } = useQuery({
    queryKey: queryKeys.tenant.users({
      include_inactive: includeInactive,
      cursor: pager.cursor,
      page_size: pager.pageSize,
    }),
    queryFn: () =>
      tenantsApi.listUsers({
        include_inactive: includeInactive ? "1" : undefined,
        cursor: pager.cursor,
        page_size: pager.pageSize,
      }),
    placeholderData: keepPreviousData,
  });

  const { data: roles } = useQuery({
    queryKey: queryKeys.tenant.roles,
    queryFn: () => tenantsApi.listRoles(),
  });

  const inviteMut = useMutation({
    mutationFn: () =>
      tenantsApi.createInvitation({
        email,
        full_name: fullName || undefined,
        role_id: roleId || undefined,
      }),
    onSuccess: () => {
      toast.success("Staff invitation sent.");
      setOpen(false);
      setEmail("");
      setFullName("");
      queryClient.invalidateQueries({ queryKey: ["tenant", "users"] });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Could not send invite."),
  });

  const toggleMut = useMutation({
    mutationFn: ({ id, active }: { id: string; active: boolean }) =>
      active ? tenantsApi.deactivateUser(id) : tenantsApi.reactivateUser(id),
    onSuccess: () => {
      toast.success("Staff member status updated.");
      queryClient.invalidateQueries({ queryKey: ["tenant", "users"] });
    },
  });

  const columns: ColumnDef<Record<string, unknown>>[] = [
    {
      accessorKey: "full_name",
      header: "Staff Member",
      cell: ({ row }) => (
        <div>
          <p className="font-medium text-foreground">{String(row.original.full_name ?? "—")}</p>
          <p className="text-xs text-muted-foreground">{String(row.original.email ?? "")}</p>
        </div>
      ),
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
              onClick={() => toggleMut.mutate({ id: String(row.original.id), active })}
            >
              {active ? <UserMinus className="h-3.5 w-3.5 text-destructive" /> : <UserCheck className="h-3.5 w-3.5 text-success" />}
              {active ? "Deactivate" : "Reactivate"}
            </Button>
          </div>
        );
      },
    },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Staff Directory"
        description="Invite store managers, cashiers, and warehouse operators with role-scoped permissions."
        actions={
          <Button onClick={() => setOpen(true)} className="gap-1.5">
            <UserPlus className="h-4 w-4" /> Invite Staff
          </Button>
        }
      />

      <DataTable
        columns={columns}
        data={data?.items ?? []}
        loading={isLoading}
        fetching={isFetching}
        pagination={data?.pagination}
        onCursorChange={data?.pagination ? pager.onCursorChange : undefined}
        pageSize={pager.pageSize}
        onPageSizeChange={data?.pagination ? pager.onPageSizeChange : undefined}
        pageNumber={pager.pageNumber}
        emptyTitle="No staff accounts found"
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
            Include deactivated staff
          </label>
        }
      />

      <Dialog open={open} onClose={() => setOpen(false)} title="Invite Store Staff">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            inviteMut.mutate();
          }}
          className="space-y-4"
        >
          <div className="space-y-1.5">
            <Label htmlFor="st-name">Full Name</Label>
            <Input id="st-name" value={fullName} onChange={(e) => setFullName(e.target.value)} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="st-email">Work Email</Label>
            <Input id="st-email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="st-role">Role</Label>
            <Select id="st-role" value={roleId} onChange={(e) => setRoleId(e.target.value)}>
              <option value="">Default role</option>
              {(roles?.items ?? []).map((r) => (
                <option key={String(r.id)} value={String(r.id)}>{String(r.name)}</option>
              ))}
            </Select>
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
            <Button type="submit" disabled={inviteMut.isPending}>Send Invite</Button>
          </div>
        </form>
      </Dialog>
    </div>
  );
}
