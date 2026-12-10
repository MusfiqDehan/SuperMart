import { getAccessSnapshot } from "@/lib/app-store";
import { getAccessToken } from "@/lib/auth-session";
import { getPosRepository } from "@/lib/db";
import {
  fetchAllPosCustomers,
  fetchAllPosProducts,
  fetchPaymentMethods,
  fetchPosCategoryCounts,
  fetchPosConfig,
  posCheckout,
  scanPosProduct,
} from "@/lib/pos-api";
import { extractListItems } from "@/lib/api";
import type { CheckoutPayload, PosProductRow } from "@/lib/pos-types";
import { getTenantSubdomain } from "@/lib/tenant-headers";
import { fetchCategories } from "@/lib/inventory";
import type { TenantAccessPayload } from "@/lib/access";

export type SyncProgress = {
  phase: string;
  percent: number;
};

function isRetryableStatus(status: number): boolean {
  return status === 0 || status >= 500 || status === 429;
}

export class SyncEngine {
  private chain: Promise<unknown> = Promise.resolve();

  constructor(private readonly isOnline: () => boolean) {}

  private serialize<T>(fn: () => Promise<T>): Promise<T> {
    const run = this.chain.then(fn, fn);
    this.chain = run.then(
      () => undefined,
      () => undefined,
    );
    return run;
  }

  async pullAll(branchId: string, onProgress?: (p: SyncProgress) => void): Promise<void> {
    return this.serialize(() => this.pullAllInner(branchId, onProgress));
  }

  private async pullAllInner(
    branchId: string,
    onProgress?: (p: SyncProgress) => void,
  ): Promise<void> {
    if (!this.isOnline()) return;
    const token = getAccessToken();
    const tenant = getTenantSubdomain();
    if (!token || !tenant) return;

    const repo = await getPosRepository();
    const lastProductSync = await repo.getSyncMeta(tenant, branchId, "products");
    const ageMs = lastProductSync ? Date.now() - Date.parse(lastProductSync) : Number.POSITIVE_INFINITY;
    const useIncremental =
      Number.isFinite(ageMs) && ageMs < 24 * 60 * 60 * 1000 && Boolean(lastProductSync);

    onProgress?.({ phase: "catalog", percent: 10 });
    const [products, customers, countsRes, categoriesRes, methodsRes, configRes] =
      await Promise.all([
        fetchAllPosProducts(branchId, token, useIncremental ? lastProductSync! : undefined),
        fetchAllPosCustomers(branchId, token),
        fetchPosCategoryCounts({ branch: branchId }, token),
        fetchCategories(token),
        fetchPaymentMethods({ active: true }, token),
        fetchPosConfig(token, branchId),
      ]);

    onProgress?.({ phase: "products", percent: 40 });
    await repo.upsertProducts(tenant, branchId, products);
    await repo.setSyncMeta(tenant, branchId, "products", new Date().toISOString());

    onProgress?.({ phase: "customers", percent: 55 });
    await repo.upsertCustomers(tenant, branchId, customers);

    onProgress?.({ phase: "categories", percent: 70 });
    if (categoriesRes.ok && categoriesRes.body.data) {
      const counts = countsRes.ok && countsRes.body.data ? countsRes.body.data.by_category : {};
      const items = extractListItems<{ id: string; name: string; slug: string; is_active: boolean }>(
        categoriesRes.body.data,
      );
      await repo.upsertCategories(
        tenant,
        branchId,
        items
          .filter((c) => c.is_active)
          .map((c) => ({
            id: c.id,
            branch_id: branchId,
            tenant_subdomain: tenant,
            name: c.name,
            slug: c.slug,
            product_count: counts[c.id] ?? 0,
          })),
      );
    }

    onProgress?.({ phase: "payment_methods", percent: 85 });
    if (methodsRes.ok && methodsRes.body.data) {
      const methods = extractListItems(methodsRes.body.data);
      await repo.upsertPaymentMethods(tenant, branchId, methods);
    }

    if (configRes.ok && configRes.body.data) {
      await repo.savePosConfig(tenant, branchId, configRes.body.data);
    }

    await repo.setSyncMeta(tenant, branchId, "all", new Date().toISOString());
    onProgress?.({ phase: "done", percent: 100 });
  }

  async pushOutbox(): Promise<{ synced: number; failed: number }> {
    return this.serialize(() => this.pushOutboxInner());
  }

  private async pushOutboxInner(): Promise<{ synced: number; failed: number }> {
    if (!this.isOnline()) return { synced: 0, failed: 0 };
    const token = getAccessToken();
    const tenant = getTenantSubdomain();
    if (!token || !tenant) return { synced: 0, failed: 0 };

    const snapshot = await getAccessSnapshot<TenantAccessPayload>();
    const cashierId = snapshot?.user_id ?? null;

    const repo = await getPosRepository();
    const pending = await repo.listPendingCheckout(tenant, cashierId);
    let synced = 0;
    let failed = 0;

    for (const row of pending) {
      try {
        const payload = JSON.parse(row.payload_json) as CheckoutPayload;
        const res = await posCheckout(payload, token);
        if (res.ok || res.status === 409) {
          await repo.updateCheckoutStatus(row.id, "synced");
          synced += 1;
        } else if (isRetryableStatus(res.status)) {
          await repo.updateCheckoutStatus(
            row.id,
            "pending",
            res.body.message ?? "Will retry when the server is reachable",
          );
        } else {
          await repo.updateCheckoutStatus(row.id, "failed", res.body.message ?? "Sync failed");
          failed += 1;
        }
      } catch (error) {
        // A corrupt/unreadable row must not abort the rest of the queue: mark
        // only this row failed and keep replaying the remaining sales.
        const message = error instanceof Error ? error.message : String(error);
        await repo.updateCheckoutStatus(row.id, "failed", `Corrupt outbox row: ${message}`);
        failed += 1;
      }
    }
    return { synced, failed };
  }

  async getProducts(
    branchId: string,
    categoryId?: string,
    search?: string,
  ): Promise<PosProductRow[]> {
    const tenant = getTenantSubdomain();
    const repo = await getPosRepository();
    return repo.listProducts(tenant, branchId, categoryId, search);
  }

  async scanProduct(branchId: string, code: string): Promise<PosProductRow | null> {
    const tenant = getTenantSubdomain();
    const repo = await getPosRepository();

    const local = await repo.findProductByCode(tenant, branchId, code);
    if (local) return local;

    if (this.isOnline()) {
      const token = getAccessToken();
      if (token) {
        const res = await scanPosProduct(branchId, code, token);
        if (res.ok && res.body.data) {
          const row = res.body.data as PosProductRow;
          await repo.upsertProducts(tenant, branchId, [row]);
          return row;
        }
      }
    }

    return null;
  }

  async enqueueCheckout(branchId: string, payload: CheckoutPayload) {
    const tenant = getTenantSubdomain();
    const repo = await getPosRepository();
    const snapshot = await getAccessSnapshot<TenantAccessPayload>();
    return repo.enqueueCheckout(
      tenant,
      branchId,
      payload.idempotency_key,
      payload,
      snapshot?.user_id ?? null,
    );
  }

  async checkoutOnline(payload: CheckoutPayload) {
    const token = getAccessToken();
    return posCheckout(payload, token);
  }
}
