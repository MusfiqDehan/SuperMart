"use client";

import { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { KeyRound, Plus, Trash2 } from "lucide-react";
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

export default function PlatformRolesPage() {
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [description, setDescription] = useState("");

  const { data, isLoading } = useQuery({
    queryKey: queryKeys.platform.roles,
    queryFn: () => platformApi.listRoles(),
  });

  const createMut = useMutation({
    mutationFn: () =>
      platformApi.createRole({
        name,
        slug: slug || name.toLowerCase().replace(/[^a-z0-9]+/g, "_"),
        description,
      }),
    onSuccess: () => {
      toast.success("Platform role created.");
      setOpen(false);
      setName("");
      setSlug("");
      setDescription("");
      queryClient.invalidateQueries({ queryKey: queryKeys.platform.roles });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Failed to create role."),
  });

  const deleteMut = useMutation({
    mutationFn: (id: string) => platformApi.deleteRole(id),
    onSuccess: () => {
      toast.success("Role deleted.");
      queryClient.invalidateQueries({ queryKey: queryKeys.platform.roles });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Cannot delete role."),
  });

  return (
    <PlatformPermissionGate moduleKey="platform.platform_users" level="view">
      <div className="space-y-6">
        <PageHeader
          title="Platform Roles"
          description="Define platform operator roles and configure their module permission matrices."
          actions={
            <div className="flex items-center gap-2">
              <Link href="/platform/permissions">
                <Button variant="outline" size="sm" className="gap-1.5">
                  <KeyRound className="h-3.5 w-3.5" /> Permission Matrix
                </Button>
              </Link>
              <Button size="sm" onClick={() => setOpen(true)} className="gap-1.5">
                <Plus className="h-4 w-4" /> New Role
              </Button>
            </div>
          }
        />

        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {isLoading
            ? Array.from({ length: 3 }).map((_, i) => (
                <div key={i} className="h-40 animate-pulse rounded-xl border border-border bg-card" />
              ))
            : (data?.items ?? []).map((role) => (
                <Card key={role.id}>
                  <CardHeader className="flex flex-row items-start justify-between">
                    <div>
                      <CardTitle>{role.name}</CardTitle>
                      <p className="mt-1 font-mono text-xs text-muted-foreground">{role.slug}</p>
                    </div>
                    {role.is_system ? (
                      <Badge variant="outline">System</Badge>
                    ) : (
                      <Button
                        size="icon"
                        variant="ghost"
                        onClick={() => deleteMut.mutate(role.id)}
                        aria-label="Delete role"
                      >
                        <Trash2 className="h-3.5 w-3.5 text-danger" />
                      </Button>
                    )}
                  </CardHeader>
                  <CardContent className="space-y-3 text-sm">
                    <p className="text-xs text-muted-foreground">
                      {role.description || "Custom platform operator role."}
                    </p>
                    <div className="flex items-center justify-between text-xs text-muted-foreground">
                      <span>{role.user_count} assigned users</span>
                      <span>{role.permissions.length} module grants</span>
                    </div>
                  </CardContent>
                </Card>
              ))}
        </div>

        <Dialog open={open} onClose={() => setOpen(false)} title="Create Platform Role">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createMut.mutate();
            }}
            className="space-y-4"
          >
            <div className="space-y-1.5">
              <Label htmlFor="pr-name">Role Name</Label>
              <Input id="pr-name" required value={name} onChange={(e) => setName(e.target.value)} placeholder="Billing Analyst" />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="pr-slug">Slug</Label>
              <Input id="pr-slug" value={slug} onChange={(e) => setSlug(e.target.value)} placeholder="billing_analyst" />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="pr-desc">Description</Label>
              <Input id="pr-desc" value={description} onChange={(e) => setDescription(e.target.value)} />
            </div>
            <div className="flex justify-end gap-2">
              <Button type="button" variant="outline" onClick={() => setOpen(false)}>Cancel</Button>
              <Button type="submit" disabled={createMut.isPending}>Create Role</Button>
            </div>
          </form>
        </Dialog>
      </div>
    </PlatformPermissionGate>
  );
}
