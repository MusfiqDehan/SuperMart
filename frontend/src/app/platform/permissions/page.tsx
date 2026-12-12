"use client";

import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Save } from "lucide-react";
import { platformApi } from "@/lib/api/modules/platform.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { PageHeader } from "@/components/dashboard/page-header";
import { PlatformPermissionGate } from "@/components/dashboard/permission-gate";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/select";

export default function PlatformPermissionsMatrixPage() {
  const queryClient = useQueryClient();
  const [selectedRoleId, setSelectedRoleId] = useState("");
  const [matrix, setMatrix] = useState<Record<string, string>>({});

  const { data: rolesData } = useQuery({
    queryKey: queryKeys.platform.roles,
    queryFn: () => platformApi.listRoles(),
  });
  const { data: modulesData } = useQuery({
    queryKey: queryKeys.platform.modules,
    queryFn: () => platformApi.listModules(),
  });

  const roles = useMemo(() => rolesData?.items ?? [], [rolesData?.items]);
  const modules = modulesData?.items ?? [];

  useEffect(() => {
    if (!selectedRoleId && roles.length > 0) {
      const nonSuper = roles.find((r) => r.slug !== "superadmin") ?? roles[0]!;
      setSelectedRoleId(nonSuper.id);
    }
  }, [roles, selectedRoleId]);

  const currentRole = roles.find((r) => r.id === selectedRoleId);

  useEffect(() => {
    if (!currentRole) return;
    const map: Record<string, string> = {};
    for (const p of currentRole.permissions) {
      map[p.module_key] = p.permission_level;
    }
    setMatrix(map);
  }, [currentRole]);

  const saveMut = useMutation({
    mutationFn: () => {
      const payload = Object.entries(matrix)
        .filter(([, level]) => level && level !== "none")
        .map(([module_key, permission_level]) => ({ module_key, permission_level }));
      return platformApi.updateRolePermissions(selectedRoleId, payload);
    },
    onSuccess: () => {
      toast.success("Platform permission matrix saved.");
      queryClient.invalidateQueries({ queryKey: queryKeys.platform.roles });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Could not save permissions."),
  });

  return (
    <PlatformPermissionGate moduleKey="platform.platform_users" level="view">
      <div className="space-y-6">
        <PageHeader
          title="Platform Permission Matrix"
          description="Assign granular none / view / edit / full module access to platform roles."
          actions={
            <div className="flex items-center gap-2">
              <Select
                value={selectedRoleId}
                onChange={(e) => setSelectedRoleId(e.target.value)}
                className="w-52"
                aria-label="Select platform role"
              >
                {roles.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.name}
                  </option>
                ))}
              </Select>
              <Button
                onClick={() => saveMut.mutate()}
                disabled={saveMut.isPending || currentRole?.slug === "superadmin"}
                className="gap-1.5"
              >
                <Save className="h-4 w-4" /> Save Matrix
              </Button>
            </div>
          }
        />

        {currentRole?.slug === "superadmin" ? (
          <p className="rounded-lg border border-border bg-surface-subtle px-4 py-3 text-xs text-muted-foreground">
            Superadmin permanently retains full access to every platform module and cannot be restricted.
          </p>
        ) : null}

        <div className="overflow-x-auto rounded-xl border border-border bg-card">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-border bg-surface-subtle text-xs font-semibold uppercase tracking-wider text-muted-foreground">
              <tr>
                <th className="px-4 py-3">Module</th>
                <th className="px-4 py-3">Group</th>
                <th className="px-4 py-3 text-right">Access Level</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {modules.map((mod) => (
                <tr key={mod.key}>
                  <td className="px-4 py-3">
                    <p className="font-medium text-foreground">{mod.name}</p>
                    <p className="font-mono text-xs text-muted-foreground">{mod.key}</p>
                  </td>
                  <td className="px-4 py-3 text-xs text-muted-foreground">{mod.group}</td>
                  <td className="px-4 py-3 text-right">
                    <Select
                      value={matrix[mod.key] ?? "none"}
                      disabled={currentRole?.slug === "superadmin"}
                      onChange={(e) =>
                        setMatrix((prev) => ({ ...prev, [mod.key]: e.target.value }))
                      }
                      className="ml-auto h-8 w-32 text-xs"
                    >
                      <option value="none">None</option>
                      <option value="view">View</option>
                      <option value="edit">Edit</option>
                      <option value="full">Full</option>
                    </Select>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </PlatformPermissionGate>
  );
}
