import { useCallback, useEffect, useRef, useState } from "react";
import { getAccessToken } from "@/lib/auth-session";
import { extractListItems } from "@/lib/api";
import { getPosRepository } from "@/lib/db";
import { fetchPosProducts, scanPosProduct } from "@/lib/pos-api";
import type { PosProductParams, PosProductRow } from "@/lib/pos-types";
import { getTenantSubdomain } from "@/lib/tenant-headers";
import { useActiveBranch } from "@/providers/branch-provider";
import { useSync } from "@/providers/sync-provider";
import { useDebouncedValue } from "@/hooks/useDebouncedValue";

/** Keystrokes settle for this long before a search hits the network / SQLite. */
const SEARCH_DEBOUNCE_MS = 250;

export function usePosProducts(categoryId: string, searchQuery: string) {
  const { activeBranch } = useActiveBranch();
  const { online } = useSync();
  const [products, setProducts] = useState<PosProductRow[]>([]);
  const [loading, setLoading] = useState(false);
  const [isFetching, setIsFetching] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const debouncedSearch = useDebouncedValue(searchQuery, SEARCH_DEBOUNCE_MS);

  const requestIdRef = useRef(0);
  const hasLoadedRef = useRef(false);

  const reload = useCallback(async () => {
    if (!activeBranch) {
      setProducts([]);
      return;
    }

    const requestId = ++requestIdRef.current;
    if (!hasLoadedRef.current) setLoading(true);
    setIsFetching(true);
    setError(null);
    const tenant = getTenantSubdomain();
    const repo = await getPosRepository();
    const search = debouncedSearch.trim();

    const applyRows = (rows: PosProductRow[]) => {
      if (requestId !== requestIdRef.current) return false;
      setProducts(rows);
      hasLoadedRef.current = true;
      return true;
    };

    try {
      const cached = await repo.listProducts(
        tenant,
        activeBranch.id,
        categoryId === "all" ? undefined : categoryId,
        search,
      );
      if (cached.length > 0) applyRows(cached);

      if (online) {
        const token = getAccessToken();
        const params: PosProductParams = { branch: activeBranch.id };
        if (categoryId && categoryId !== "all") params.category = categoryId;
        if (search) params.search = search;

        const result = await fetchPosProducts(params, token);
        if (requestId !== requestIdRef.current) return;

        if (result.ok && result.body.data) {
          const items = extractListItems<PosProductRow>(result.body.data);
          applyRows(items);
          if (tenant && items.length > 0) {
            void repo.upsertProducts(tenant, activeBranch.id, items);
          }
        } else if (cached.length === 0) {
          setError(result.body.message ?? "Failed to load products.");
          applyRows(cached);
        }
      } else if (cached.length === 0) {
        applyRows(cached);
      }
    } finally {
      if (requestId === requestIdRef.current) {
        setLoading(false);
        setIsFetching(false);
      }
    }
  }, [activeBranch, categoryId, debouncedSearch, online]);

  useEffect(() => {
    void reload();
  }, [reload]);

  const scanBarcode = useCallback(
    async (
      code: string,
    ): Promise<
      | { ok: true; row: PosProductRow }
      | { ok: false; message: string }
    > => {
      if (!activeBranch) {
        return { ok: false, message: "Select a branch before scanning." };
      }
      if (!code.trim()) {
        return { ok: false, message: "Enter a barcode or SKU to scan." };
      }

      const tenant = getTenantSubdomain();
      const repo = await getPosRepository();
      const trimmed = code.trim();

      const local = await repo.findProductByCode(tenant, activeBranch.id, trimmed);
      if (local) return { ok: true, row: local };

      if (online) {
        const token = getAccessToken();
        const result = await scanPosProduct(activeBranch.id, trimmed, token);
        if (result.ok && result.body.data) {
          const row = result.body.data as PosProductRow;
          if (tenant) {
            await repo.upsertProducts(tenant, activeBranch.id, [row]);
          }
          return { ok: true, row };
        }
        return {
          ok: false,
          message: result.body.message ?? "Product not found for this barcode.",
        };
      }

      return { ok: false, message: "Product not found for this barcode." };
    },
    [activeBranch, online],
  );

  return { products, loading, isFetching, error, scanBarcode, reload };
}
