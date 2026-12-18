"use client";

import { useState } from "react";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { DataTableColumnDef as ColumnDef } from "@/components/dashboard/data-table";
import { toast } from "sonner";
import { Plus, Trash2 } from "lucide-react";
import { apiList, apiRequest } from "@/lib/api/client";
import { ApiError } from "@/lib/api/errors";
import { useCursorPagination } from "@/lib/hooks/use-cursor-pagination";
import { useDebouncedValue } from "@/lib/hooks/use-debounced-value";
import { PageHeader } from "@/components/dashboard/page-header";
import { DataTable } from "@/components/dashboard/data-table";
import { StatusBadge } from "@/components/dashboard/status-badge";
import { TenantPermissionGate } from "@/components/dashboard/permission-gate";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";

export interface FieldDef {
  name: string;
  label: string;
  type?: "text" | "number" | "email" | "select" | "date" | "time" | "datetime";
  required?: boolean;
  placeholder?: string;
  defaultValue?: string;
  options?: Array<{ value: string; label: string }>;
}

export function SimpleResourcePage({
  title,
  description,
  endpoint,
  queryKey,
  feature,
  fields,
  columns: customColumns,
  createLabel = "Create New",
  allowDelete = true,
}: {
  title: string;
  description: string;
  endpoint: string;
  queryKey: readonly unknown[];
  feature?: string | string[];
  fields: FieldDef[];
  columns?: ColumnDef<Record<string, unknown>>[];
  createLabel?: string;
  allowDelete?: boolean;
}) {
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState("");
  const debouncedSearch = useDebouncedValue(search, 250);
  const pager = useCursorPagination(10);
  const [values, setValues] = useState<Record<string, string>>(() => {
    const init: Record<string, string> = {};
    for (const f of fields) init[f.name] = f.defaultValue ?? "";
    return init;
  });

  const { data, isLoading, isFetching } = useQuery({
    queryKey: [...queryKey, debouncedSearch, pager.cursor, pager.pageSize],
    queryFn: () =>
      apiList<Record<string, unknown>>(endpoint, {
        query: {
          search: debouncedSearch || undefined,
          cursor: pager.cursor,
          page_size: pager.pageSize,
        },
        realm: "tenant",
      }),
    placeholderData: keepPreviousData,
  });

  const createMut = useMutation({
    mutationFn: () => {
      const payload: Record<string, unknown> = {};
      for (const f of fields) {
        const raw = values[f.name] ?? "";
        if (raw === "" && !f.required) continue;
        payload[f.name] = f.type === "number" ? Number(raw) : raw;
      }
      return apiRequest<Record<string, unknown>>(endpoint, {
        method: "POST",
        body: payload,
        realm: "tenant",
      });
    },
    onSuccess: () => {
      toast.success(`${title} entry created.`);
      setOpen(false);
      const reset: Record<string, string> = {};
      for (const f of fields) reset[f.name] = f.defaultValue ?? "";
      setValues(reset);
      queryClient.invalidateQueries({ queryKey: [...queryKey] });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Could not create item."),
  });

  const deleteMut = useMutation({
    mutationFn: (id: string) =>
      apiRequest<void>(`${endpoint}/${id}`, { method: "DELETE", realm: "tenant" }),
    onSuccess: () => {
      toast.success("Deleted successfully.");
      queryClient.invalidateQueries({ queryKey: [...queryKey] });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Delete failed."),
  });

  const baseCols: ColumnDef<Record<string, unknown>>[] = customColumns ?? [
    {
      accessorKey: "name",
      header: "Name",
      cell: ({ row }) => (
        <span className="font-medium text-foreground">
          {String(row.original.name ?? row.original.code ?? row.original.title ?? row.original.id)}
        </span>
      ),
    },
    {
      accessorKey: "description",
      header: "Details",
      cell: ({ row }) => (
        <span className="text-xs text-muted-foreground">
          {String(row.original.description ?? row.original.slug ?? row.original.address ?? "—")}
        </span>
      ),
    },
    {
      accessorKey: "is_active",
      header: "Status",
      cell: ({ row }) => (
        <StatusBadge
          status={
            row.original.status
              ? String(row.original.status)
              : row.original.is_active === false
              ? "inactive"
              : "active"
          }
        />
      ),
    },
  ];

  const finalColumns: ColumnDef<Record<string, unknown>>[] = allowDelete
    ? [
        ...baseCols,
        {
          id: "actions",
          header: "",
          cell: ({ row }) => (
            <div className="flex justify-end">
              <Button
                size="icon"
                variant="ghost"
                onClick={() => deleteMut.mutate(String(row.original.id))}
                aria-label="Delete row"
              >
                <Trash2 className="h-4 w-4 text-destructive" />
              </Button>
            </div>
          ),
        },
      ]
    : baseCols;

  const content = (
    <div className="space-y-6">
      <PageHeader
        title={title}
        description={description}
        actions={
          <Button onClick={() => setOpen(true)} className="gap-1.5">
            <Plus className="h-4 w-4" /> {createLabel}
          </Button>
        }
      />

      <DataTable
        columns={finalColumns}
        data={data?.items ?? []}
        loading={isLoading}
        fetching={isFetching}
        pagination={data?.pagination}
        onCursorChange={data?.pagination ? pager.onCursorChange : undefined}
        pageSize={pager.pageSize}
        onPageSizeChange={data?.pagination ? pager.onPageSizeChange : undefined}
        pageNumber={pager.pageNumber}
        searchValue={search}
        onSearchChange={(val) => {
          setSearch(val);
          pager.reset();
        }}
        searchPlaceholder={`Search ${title.toLowerCase()}...`}
        emptyTitle={`No ${title.toLowerCase()} yet`}
      />

      <Dialog open={open} onClose={() => setOpen(false)} title={createLabel}>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createMut.mutate();
          }}
          className="space-y-4"
        >
          {fields.map((f) => (
            <div key={f.name} className="space-y-1.5">
              <Label htmlFor={`sr-${f.name}`}>{f.label}</Label>
              {f.type === "select" ? (
                <Select
                  id={`sr-${f.name}`}
                  value={values[f.name] ?? ""}
                  onChange={(e) => setValues((prev) => ({ ...prev, [f.name]: e.target.value }))}
                >
                  {(f.options ?? []).map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </Select>
              ) : (
                <Input
                  id={`sr-${f.name}`}
                  type={f.type === "datetime" ? "datetime-local" : (f.type ?? "text")}
                  step={f.type === "number" ? "any" : undefined}
                  required={f.required}
                  placeholder={f.placeholder}
                  value={values[f.name] ?? ""}
                  onChange={(e) => setValues((prev) => ({ ...prev, [f.name]: e.target.value }))}
                />
              )}
            </div>
          ))}
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={createMut.isPending}>
              {createMut.isPending ? "Saving..." : "Save"}
            </Button>
          </div>
        </form>
      </Dialog>
    </div>
  );

  return feature ? (
    <TenantPermissionGate feature={feature} level="view">
      {content}
    </TenantPermissionGate>
  ) : (
    content
  );
}
