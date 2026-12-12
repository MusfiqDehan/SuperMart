"use client";

import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Save } from "lucide-react";
import { tenantsApi } from "@/lib/api/modules/tenants.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { PageHeader } from "@/components/dashboard/page-header";
import { Button } from "@/components/ui/button";
import { Select } from "@/components/ui/select";

export default function TenantPermissionsPage() {
  const queryClient = useQueryClient();
  const [selectedRoleId, setSelectedRoleId] = useState("");
  const [levels, setLevels] = useState<Record<string, string>>({});

  const { data: rolesData } = useQuery({
    queryKey: queryKeys.tenant.roles,
    queryFn: () => tenantsApi.listRoles(),
  });
  const { data: featuresData } = useQuery({
    queryKey: queryKeys.tenant.features,
    queryFn: () => tenantsApi.listFeatures(),
  });

  const roles = useMemo(() => rolesData?.items ?? [], [rolesData?.items]);
  const features = featuresData?.items ?? [];

  useEffect(() => {
    if (!selectedRoleId && roles.length > 0) {
      setSelectedRoleId(String(roles[0]!.id));
    }
  }, [roles, selectedRoleId]);

  const saveMut = useMutation({
    mutationFn: () => {
      const payload = Object.entries(levels).map(([feature_key, permission_level]) => ({
        feature_key,
        permission_level,
      }));
      return tenantsApi.updateRolePermissions(selectedRoleId, payload);
    },
    onSuccess: () => {
      toast.success("Role permissions saved.");
      queryClient.invalidateQueries({ queryKey: queryKeys.tenant.roles });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Could not save matrix."),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Role Permission Matrix"
        description="Control view, edit, and full access per feature for each store role."
        actions={
          <div className="flex items-center gap-2">
            <Select
              value={selectedRoleId}
              onChange={(e) => setSelectedRoleId(e.target.value)}
              className="w-48"
            >
              {roles.map((r) => (
                <option key={String(r.id)} value={String(r.id)}>
                  {String(r.name)}
                </option>
              ))}
            </Select>
            <Button onClick={() => saveMut.mutate()} disabled={!selectedRoleId || saveMut.isPending} className="gap-1.5">
              <Save className="h-4 w-4" /> Save Permissions
            </Button>
          </div>
        }
      />

      <div className="overflow-x-auto rounded-xl border border-border bg-card">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-border bg-surface-subtle text-xs font-semibold uppercase tracking-wider text-muted-foreground">
            <tr>
              <th className="px-4 py-3">Feature</th>
              <th className="px-4 py-3 text-right">Permission Level</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {features.map((feat) => {
              const fKey = String(feat.key ?? feat.id);
              return (
                <tr key={fKey}>
                  <td className="px-4 py-3">
                    <p className="font-medium text-foreground">{String(feat.name ?? fKey)}</p>
                    <p className="font-mono text-xs text-muted-foreground">{fKey}</p>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <Select
                      value={levels[fKey] ?? "view"}
                      onChange={(e) => setLevels((prev) => ({ ...prev, [fKey]: e.target.value }))}
                      className="ml-auto h-8 w-32 text-xs"
                    >
                      <option value="none">None</option>
                      <option value="view">View</option>
                      <option value="edit">Edit</option>
                      <option value="full">Full</option>
                    </Select>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
