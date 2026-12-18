"use client";

import { useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import type { DataTableColumnDef as ColumnDef } from "@/components/dashboard/data-table";
import { Eye } from "lucide-react";
import { platformApi } from "@/lib/api/modules/platform.api";
import { queryKeys } from "@/lib/api/query-keys";
import { ApiError } from "@/lib/api/errors";
import { useCursorPagination } from "@/lib/hooks/use-cursor-pagination";
import { PageHeader } from "@/components/dashboard/page-header";
import { DataTable } from "@/components/dashboard/data-table";
import { PlatformPermissionGate } from "@/components/dashboard/permission-gate";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { formatDateTime } from "@/lib/utils/format";

export default function PlatformAuditLogsPage() {
  const [search, setSearch] = useState("");
  const [actionFilter, setActionFilter] = useState("");
  const [selectedEvent, setSelectedEvent] = useState<Record<string, unknown> | null>(null);
  const pager = useCursorPagination(10);

  const { data, isLoading, isFetching, isError, error, refetch } = useQuery({
    queryKey: queryKeys.platform.auditLogs({
      search,
      action: actionFilter,
      cursor: pager.cursor,
      page_size: pager.pageSize,
    }),
    queryFn: () =>
      platformApi.listAuditLogs({
        search: search || undefined,
        action: actionFilter || undefined,
        cursor: pager.cursor,
        page_size: pager.pageSize,
      }),
    placeholderData: keepPreviousData,
  });

  const columns: ColumnDef<Record<string, unknown>>[] = [
    {
      accessorKey: "action",
      header: "Action",
      cell: ({ row }) => (
        <span className="font-mono text-xs font-semibold text-primary">
          {String(row.original.action ?? "—")}
        </span>
      ),
    },
    {
      accessorKey: "actor_email",
      header: "Actor",
      cell: ({ row }) => {
        const meta = row.original.metadata as Record<string, unknown> | undefined;
        const actor =
          (typeof row.original.actor_email === "string" && row.original.actor_email.trim()) ||
          (typeof meta?.email === "string" && meta.email.trim()) ||
          "system";
        return <span className="text-sm text-foreground">{actor}</span>;
      },
    },
    {
      accessorKey: "target_type",
      header: "Target",
      cell: ({ row }) => (
        <span className="text-xs text-muted-foreground">
          {String(row.original.target_type ?? "—")} {row.original.target_id ? `#${String(row.original.target_id).slice(0, 8)}` : ""}
        </span>
      ),
    },
    {
      accessorKey: "created_at",
      header: "Timestamp",
      cell: ({ row }) => (
        <span className="text-xs text-muted-foreground">
          {formatDateTime(row.original.created_at as string | undefined)}
        </span>
      ),
    },
    {
      id: "details",
      header: "",
      cell: ({ row }) => (
        <div className="flex justify-end">
          <Button size="sm" variant="ghost" onClick={() => setSelectedEvent(row.original)} className="gap-1">
            <Eye className="h-3.5 w-3.5" /> Inspect
          </Button>
        </div>
      ),
    },
  ];

  return (
    <PlatformPermissionGate moduleKey="platform.audit_logs" level="view">
      <div className="space-y-6">
        <PageHeader
          title="Platform Audit Logs"
          description="Immutable activity history across tenant operations, feature toggles, role updates, and billing."
        />

        <DataTable
          columns={columns}
          data={data?.items ?? []}
          loading={isLoading}
          fetching={isFetching}
          error={isError ? (error instanceof ApiError ? error.message : "Failed to load audit logs.") : null}
          onRetry={() => void refetch()}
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
          searchPlaceholder="Search actor email or target..."
          emptyTitle="No audit events match your query"
          toolbar={
            <Input
              value={actionFilter}
              onChange={(e) => {
                setActionFilter(e.target.value);
                pager.reset();
              }}
              placeholder="Filter action (e.g. feature)"
              className="w-48"
            />
          }
        />

        <Dialog
          open={Boolean(selectedEvent)}
          onClose={() => setSelectedEvent(null)}
          title={`Audit Event — ${String(selectedEvent?.action ?? "")}`}
          maxWidthClass="max-w-xl"
        >
          <pre className="max-h-96 overflow-auto rounded-lg border border-border bg-surface-subtle p-4 font-mono text-xs text-foreground">
            {JSON.stringify(selectedEvent, null, 2)}
          </pre>
        </Dialog>
      </div>
    </PlatformPermissionGate>
  );
}
