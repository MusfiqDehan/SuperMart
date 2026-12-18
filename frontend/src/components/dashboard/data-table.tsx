"use client";

import * as React from "react";
import {
  createPaginatedRowModel,
  createSortedRowModel,
  flexRender,
  rowPaginationFeature,
  rowSortingFeature,
  sortFns,
  tableFeatures,
  useTable,
  type ColumnDef,
  type PaginationState,
  type RowData,
  type SortingState,
} from "@tanstack/react-table";
import {
  ArrowUpDown,
  ChevronLeft,
  ChevronRight,
  ChevronsLeft,
  ChevronsRight,
  RefreshCw,
  Search,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/empty-state";
import type { CursorPaginationMeta } from "@/lib/api/errors";
import type { CursorDirection } from "@/lib/hooks/use-cursor-pagination";
import { cn } from "@/lib/utils/cn";

const DEFAULT_PAGE_SIZES = [10, 20, 50];

export const DATA_TABLE_FEATURES = tableFeatures({
  rowSortingFeature,
  rowPaginationFeature,
  sortedRowModel: createSortedRowModel(),
  paginatedRowModel: createPaginatedRowModel(),
  sortFns,
});

export type DataTableFeatures = typeof DATA_TABLE_FEATURES;
export type DataTableColumnDef<
  TData extends RowData,
  TValue = unknown,
> = ColumnDef<DataTableFeatures, TData, TValue>;

export function DataTable<TData extends RowData>({
  columns,
  data,
  loading = false,
  fetching = false,
  error = null,
  onRetry,
  emptyTitle = "No records found",
  emptyDescription = "Try adjusting your filters or create a new record.",
  emptyAction,
  pagination,
  onCursorChange,
  pageSize,
  onPageSizeChange,
  pageNumber = 1,
  pageSizeOptions = DEFAULT_PAGE_SIZES,
  disablePagination = false,
  toolbar,
  searchValue,
  onSearchChange,
  searchPlaceholder = "Search...",
  className,
}: {
  columns: DataTableColumnDef<TData, unknown>[];
  data: TData[];
  loading?: boolean;
  fetching?: boolean;
  error?: string | null;
  onRetry?: () => void;
  emptyTitle?: string;
  emptyDescription?: string;
  emptyAction?: React.ReactNode;
  pagination?: CursorPaginationMeta;
  onCursorChange?: (cursor: string | undefined, direction?: CursorDirection) => void;
  pageSize?: number;
  onPageSizeChange?: (size: number) => void;
  pageNumber?: number;
  pageSizeOptions?: number[];
  disablePagination?: boolean;
  toolbar?: React.ReactNode;
  searchValue?: string;
  onSearchChange?: (value: string) => void;
  searchPlaceholder?: string;
  className?: string;
}) {
  const [sorting, setSorting] = React.useState<SortingState>([]);
  const isServerCursorMode = Boolean(onCursorChange);

  const [clientPagination, setClientPagination] = React.useState<PaginationState>({
    pageIndex: 0,
    pageSize: pageSize ?? 10,
  });

  // Reset client page when dataset shrinks past current page
  React.useEffect(() => {
    if (isServerCursorMode) return;
    const maxPage = Math.max(0, Math.ceil(data.length / clientPagination.pageSize) - 1);
    if (clientPagination.pageIndex > maxPage) {
      setClientPagination((prev) => ({ ...prev, pageIndex: 0 }));
    }
  }, [data.length, clientPagination.pageIndex, clientPagination.pageSize, isServerCursorMode]);

  const table = useTable<DataTableFeatures, TData>({
    features: DATA_TABLE_FEATURES,
    data,
    columns,
    manualPagination: isServerCursorMode || disablePagination,
    state: {
      sorting,
      ...(isServerCursorMode ? {} : { pagination: clientPagination }),
    },
    onSortingChange: setSorting,
    ...(isServerCursorMode ? {} : { onPaginationChange: setClientPagination }),
  });

  const rows = table.getRowModel().rows;
  const activePageSize = pageSize ?? pagination?.page_size ?? clientPagination.pageSize;
  const serverStart = data.length === 0 ? 0 : (pageNumber - 1) * activePageSize + 1;
  const serverEnd = (pageNumber - 1) * activePageSize + data.length;

  const clientTotal = data.length;
  const clientPageCount = Math.max(1, table.getPageCount());
  const clientPageIdx = clientPagination.pageIndex;
  const clientStart = clientTotal === 0 ? 0 : clientPageIdx * clientPagination.pageSize + 1;
  const clientEnd = Math.min(clientTotal, (clientPageIdx + 1) * clientPagination.pageSize);

  return (
    <div className={cn("space-y-3", className)}>
      {(toolbar || onSearchChange) && (
        <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          {onSearchChange ? (
            <div className="relative w-full sm:max-w-xs">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
              <Input
                value={searchValue ?? ""}
                onChange={(e) => onSearchChange(e.target.value)}
                placeholder={searchPlaceholder}
                className="pl-9"
              />
            </div>
          ) : (
            <div />
          )}
          {toolbar ? <div className="flex flex-wrap items-center gap-2">{toolbar}</div> : null}
        </div>
      )}

      {error ? (
        <div className="flex flex-col items-center justify-center rounded-md border border-destructive/30 bg-card p-8 text-center">
          <p className="text-sm font-medium text-destructive">{error}</p>
          {onRetry && (
            <Button variant="outline" size="sm" onClick={onRetry} className="mt-3">
              <RefreshCw className="h-3.5 w-3.5" /> Retry
            </Button>
          )}
        </div>
      ) : loading ? (
        <div className="overflow-hidden rounded-md border border-border bg-card">
          <div className="border-b border-border bg-muted/60 px-4 py-3">
            <Skeleton className="h-4 w-48" />
          </div>
          <div className="space-y-3 divide-y divide-border p-4">
            {Array.from({ length: 5 }).map((_, i) => (
              <Skeleton key={i} className="h-9 w-full" />
            ))}
          </div>
        </div>
      ) : data.length === 0 ? (
        <EmptyState
          title={emptyTitle}
          description={emptyDescription}
          action={emptyAction}
        />
      ) : (
        <div className="overflow-hidden rounded-lg border border-border bg-card shadow-xs">
          <div className={cn("overflow-x-auto transition-opacity", fetching && "opacity-65")}>
            <table className="w-full border-collapse text-left text-sm">
              <thead className="border-b border-border bg-muted/60 text-xs font-medium text-muted-foreground">
                {table.getHeaderGroups().map((hg) => (
                  <tr key={hg.id}>
                    {hg.headers.map((header) => {
                      const canSort = header.column.getCanSort();
                      return (
                        <th
                          key={header.id}
                          className="whitespace-nowrap px-4 py-2.5 font-medium"
                        >
                          {header.isPlaceholder ? null : canSort ? (
                            <button
                              type="button"
                              onClick={header.column.getToggleSortingHandler()}
                              className="inline-flex cursor-pointer items-center gap-1 hover:text-foreground"
                            >
                              {flexRender(
                                header.column.columnDef.header,
                                header.getContext()
                              )}
                              <ArrowUpDown className="h-3 w-3 opacity-60" />
                            </button>
                          ) : (
                            flexRender(
                              header.column.columnDef.header,
                              header.getContext()
                            )
                          )}
                        </th>
                      );
                    })}
                  </tr>
                ))}
              </thead>
              <tbody className="divide-y divide-border">
                {rows.map((row) => (
                  <tr
                    key={row.id}
                    className="transition-colors hover:bg-muted/35"
                  >
                    {row.getAllCells().map((cell) => (
                      <td key={cell.id} className="px-4 py-3 align-middle text-[13px]">
                        {flexRender(cell.column.columnDef.cell, cell.getContext())}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Modern Pagination Footer Bar */}
          {!disablePagination && (
            <div className="flex flex-col gap-3 border-t border-border bg-muted/25 px-4 py-2.5 text-xs sm:flex-row sm:items-center sm:justify-between">
              <div className="flex flex-wrap items-center gap-3 text-muted-foreground">
                {isServerCursorMode ? (
                  <span className="tabular-nums">
                    Showing{" "}
                    <strong className="font-semibold text-foreground">
                      {serverStart}–{serverEnd}
                    </strong>{" "}
                    {pagination?.has_next ? "· more available" : "· end of list"}
                  </span>
                ) : (
                  <span className="tabular-nums">
                    Showing{" "}
                    <strong className="font-semibold text-foreground">
                      {clientStart}–{clientEnd}
                    </strong>{" "}
                    of{" "}
                    <strong className="font-semibold text-foreground">{clientTotal}</strong>
                  </span>
                )}

                <div className="inline-flex items-center gap-1.5">
                  <span className="text-muted-foreground">Rows</span>
                  <Select
                    size="sm"
                    searchable={false}
                    aria-label="Rows per page"
                    value={String(activePageSize)}
                    onValueChange={(val) => {
                      const next = Number(val);
                      if (isServerCursorMode) {
                        onPageSizeChange?.(next);
                      } else {
                        table.setPageSize(next);
                      }
                    }}
                    options={pageSizeOptions.map((opt) => ({
                      value: String(opt),
                      label: String(opt),
                    }))}
                    className="w-[70px]"
                  />
                </div>
              </div>

              {isServerCursorMode ? (
                <div className="flex items-center gap-1.5">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    className="h-8 px-2"
                    title="First page"
                    aria-label="First page"
                    disabled={pageNumber <= 1 && !pagination?.has_previous}
                    onClick={() => onCursorChange?.(undefined, "first")}
                  >
                    <ChevronsLeft className="h-3.5 w-3.5" />
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    className="h-8 gap-1 px-2.5"
                    disabled={!pagination?.has_previous}
                    onClick={() => onCursorChange?.(pagination?.previous_cursor, "prev")}
                  >
                    <ChevronLeft className="h-3.5 w-3.5" />
                    <span>Prev</span>
                  </Button>
                  <span className="inline-flex h-8 min-w-[4.5rem] items-center justify-center rounded-md border border-border bg-card px-2.5 font-medium text-foreground tabular-nums">
                    Page {pageNumber}
                  </span>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    className="h-8 gap-1 px-2.5"
                    disabled={!pagination?.has_next}
                    onClick={() => onCursorChange?.(pagination?.next_cursor, "next")}
                  >
                    <span>Next</span>
                    <ChevronRight className="h-3.5 w-3.5" />
                  </Button>
                </div>
              ) : (
                <div className="flex items-center gap-1.5">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    className="h-8 px-2"
                    title="First page"
                    aria-label="First page"
                    disabled={!table.getCanPreviousPage()}
                    onClick={() => table.setPageIndex(0)}
                  >
                    <ChevronsLeft className="h-3.5 w-3.5" />
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    className="h-8 gap-1 px-2.5"
                    disabled={!table.getCanPreviousPage()}
                    onClick={() => table.previousPage()}
                  >
                    <ChevronLeft className="h-3.5 w-3.5" />
                    <span>Prev</span>
                  </Button>
                  <span className="inline-flex h-8 min-w-[5.5rem] items-center justify-center rounded-md border border-border bg-card px-2.5 font-medium text-foreground tabular-nums">
                    Page {clientPageIdx + 1} / {clientPageCount}
                  </span>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    className="h-8 gap-1 px-2.5"
                    disabled={!table.getCanNextPage()}
                    onClick={() => table.nextPage()}
                  >
                    <span>Next</span>
                    <ChevronRight className="h-3.5 w-3.5" />
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    className="h-8 px-2"
                    title="Last page"
                    aria-label="Last page"
                    disabled={!table.getCanNextPage()}
                    onClick={() => table.setPageIndex(clientPageCount - 1)}
                  >
                    <ChevronsRight className="h-3.5 w-3.5" />
                  </Button>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
