import Database from "@tauri-apps/plugin-sql";
import { MIGRATIONS_SQL } from "./migrations";
import type { PosRepository, HeldOrderRow } from "./repository";
import { MemoryPosRepository } from "./memory-repository";
import type {
  CategoryRow,
  CheckoutOutboxRow,
  CheckoutPayload,
  OutboxStatus,
  PosCustomer,
  PosProductRow,
} from "@/lib/pos-types";

/** Rows per multi-row INSERT. Keeps each statement well under SQLite's variable cap. */
const UPSERT_CHUNK_SIZE = 100;

/** Cap on rows returned to the POS grid from the local cache. */
const MAX_PRODUCT_ROWS = 500;

let dbPromise: Promise<Database> | null = null;
let repository: PosRepository | null = null;

/** Serialize SQLite writes so UI upserts cannot nest BEGIN with pullAll. */
let writeChain: Promise<unknown> = Promise.resolve();

function enqueueWrite<T>(fn: () => Promise<T>): Promise<T> {
  const run = writeChain.then(fn, fn);
  writeChain = run.then(
    () => undefined,
    () => undefined,
  );
  return run;
}

async function getDatabase(): Promise<Database> {
  if (!dbPromise) {
    dbPromise = Database.load("sqlite:supermart.db");
  }
  return dbPromise;
}

class SqlitePosRepository implements PosRepository {
  private ready = false;
  private memory = new MemoryPosRepository();

  async init(): Promise<void> {
    if (this.ready) return;
    const db = await getDatabase();
    for (const statement of MIGRATIONS_SQL.split(";")
      .map((s) => s.trim())
      .filter(Boolean)) {
      await db.execute(statement);
    }
    try {
      await db.execute("ALTER TABLE checkout_outbox ADD COLUMN cashier_id TEXT");
    } catch {
      // Column already present on fresh installs.
    }
    this.ready = true;
  }

  async clearTenant(tenantSubdomain: string): Promise<void> {
    const db = await getDatabase();
    const tables = [
      "products",
      "categories",
      "customers",
      "payment_methods",
      "pos_config",
      "cash_register_state",
      "held_orders",
      "checkout_outbox",
      "cash_register_outbox",
      "sync_meta",
    ];
    for (const table of tables) {
      await db.execute(`DELETE FROM ${table} WHERE tenant_subdomain = $1`, [tenantSubdomain]);
    }
    await this.memory.clearTenant(tenantSubdomain);
  }

  async upsertProducts(
    tenantSubdomain: string,
    branchId: string,
    products: PosProductRow[],
  ): Promise<void> {
    await this.memory.upsertProducts(tenantSubdomain, branchId, products);
    if (products.length === 0) return;
    return enqueueWrite(async () => {
    const db = await getDatabase();

    // One transaction for the whole batch. Each db.execute is a JS->Rust IPC hop
    // plus, outside a transaction, its own SQLite auto-commit (an fsync). Writing a
    // 500-product response row by row meant 500 round-trips and 500 commits on the
    // same task as the UI, which is what stalled the grid during sync.
    await db.execute("BEGIN");
    try {
      for (let i = 0; i < products.length; i += UPSERT_CHUNK_SIZE) {
        const chunk = products.slice(i, i + UPSERT_CHUNK_SIZE);
        const values: string[] = [];
        const params: unknown[] = [];
        for (const p of chunk) {
          const base = params.length;
          values.push(
            `($${base + 1},$${base + 2},$${base + 3},$${base + 4},$${base + 5},` +
              `$${base + 6},$${base + 7},$${base + 8},$${base + 9},$${base + 10})`,
          );
          params.push(
            p.id,
            branchId,
            tenantSubdomain,
            p.sku,
            p.barcode,
            p.name,
            p.price,
            p.available_stock,
            p.category_id,
            JSON.stringify(p),
          );
        }
        await db.execute(
          `INSERT INTO products (id, branch_id, tenant_subdomain, sku, barcode, name, price, stock_qty, category_id, payload_json)
           VALUES ${values.join(",")}
           ON CONFLICT(id, branch_id, tenant_subdomain) DO UPDATE SET
             sku=excluded.sku, barcode=excluded.barcode, name=excluded.name, price=excluded.price,
             stock_qty=excluded.stock_qty, category_id=excluded.category_id, payload_json=excluded.payload_json`,
          params,
        );
      }
      await db.execute("COMMIT");
    } catch (error) {
      await db.execute("ROLLBACK").catch(() => undefined);
      throw error;
    }
    });
  }

  async listProducts(
    tenantSubdomain: string,
    branchId: string,
    categoryId?: string,
    search?: string,
  ): Promise<PosProductRow[]> {
    const db = await getDatabase();
    let sql = `SELECT payload_json FROM products WHERE tenant_subdomain = $1 AND branch_id = $2`;
    const params: unknown[] = [tenantSubdomain, branchId];
    if (categoryId && categoryId !== "all") {
      params.push(categoryId);
      sql += ` AND category_id = $${params.length}`;
    }
    // Filter in SQL, not JS. Previously every keystroke read the branch's entire
    // catalog, JSON.parse'd every row, then scanned the parsed objects in JS.
    const q = search?.trim() ?? "";
    if (q) {
      params.push(`%${q}%`);
      const like = `$${params.length}`;
      sql +=
        ` AND (name LIKE ${like} COLLATE NOCASE` +
        ` OR sku LIKE ${like} COLLATE NOCASE` +
        ` OR barcode LIKE ${like} COLLATE NOCASE)`;
    }
    params.push(MAX_PRODUCT_ROWS);
    sql += ` ORDER BY name LIMIT $${params.length}`;

    const rows = await db.select<{ payload_json: string }[]>(sql, params);
    return rows.map((r) => JSON.parse(r.payload_json) as PosProductRow);
  }

  async findProductByCode(
    tenantSubdomain: string,
    branchId: string,
    code: string,
  ): Promise<PosProductRow | null> {
    const trimmed = code.trim();
    if (!trimmed) return null;
    const db = await getDatabase();
    const rows = await db.select<{ payload_json: string }[]>(
      `SELECT payload_json FROM products
       WHERE tenant_subdomain = $1 AND branch_id = $2
         AND (barcode = $3 COLLATE NOCASE OR sku = $3 COLLATE NOCASE)
       LIMIT 1`,
      [tenantSubdomain, branchId, trimmed],
    );
    if (!rows[0]) return null;
    return JSON.parse(rows[0].payload_json) as PosProductRow;
  }

  async upsertCategories(
    tenantSubdomain: string,
    branchId: string,
    categories: CategoryRow[],
  ): Promise<void> {
    await this.memory.upsertCategories(tenantSubdomain, branchId, categories);
    if (categories.length === 0) return;
    return enqueueWrite(async () => {
      const db = await getDatabase();
      await db.execute("BEGIN");
      try {
        for (const c of categories) {
          await db.execute(
            `INSERT INTO categories (id, branch_id, tenant_subdomain, name, slug, product_count)
             VALUES ($1,$2,$3,$4,$5,$6)
             ON CONFLICT(id, branch_id, tenant_subdomain) DO UPDATE SET
               name=excluded.name, slug=excluded.slug, product_count=excluded.product_count`,
            [c.id, branchId, tenantSubdomain, c.name, c.slug, c.product_count],
          );
        }
        await db.execute("COMMIT");
      } catch (error) {
        await db.execute("ROLLBACK").catch(() => undefined);
        throw error;
      }
    });
  }

  async listCategories(tenantSubdomain: string, branchId: string): Promise<CategoryRow[]> {
    const db = await getDatabase();
    return db.select(
      `SELECT id, branch_id, tenant_subdomain, name, slug, product_count
       FROM categories WHERE tenant_subdomain = $1 AND branch_id = $2`,
      [tenantSubdomain, branchId],
    );
  }

  async upsertCustomers(
    tenantSubdomain: string,
    branchId: string,
    customers: PosCustomer[],
  ): Promise<void> {
    await this.memory.upsertCustomers(tenantSubdomain, branchId, customers);
    if (customers.length === 0) return;
    return enqueueWrite(async () => {
      const db = await getDatabase();
      await db.execute("BEGIN");
      try {
        for (const c of customers) {
          await db.execute(
            `INSERT INTO customers (id, branch_id, tenant_subdomain, name, phone, email, payload_json)
             VALUES ($1,$2,$3,$4,$5,$6,$7)
             ON CONFLICT(id, branch_id, tenant_subdomain) DO UPDATE SET
               name=excluded.name, phone=excluded.phone, email=excluded.email, payload_json=excluded.payload_json`,
            [c.id, branchId, tenantSubdomain, c.name, c.phone, c.email, JSON.stringify(c)],
          );
        }
        await db.execute("COMMIT");
      } catch (error) {
        await db.execute("ROLLBACK").catch(() => undefined);
        throw error;
      }
    });
  }

  async listCustomers(tenantSubdomain: string, branchId: string): Promise<PosCustomer[]> {
    const db = await getDatabase();
    const rows = await db.select<{ payload_json: string }[]>(
      `SELECT payload_json FROM customers WHERE tenant_subdomain = $1 AND branch_id = $2`,
      [tenantSubdomain, branchId],
    );
    return rows.map((r) => JSON.parse(r.payload_json) as PosCustomer);
  }

  async upsertPaymentMethods(
    tenantSubdomain: string,
    branchId: string,
    methods: unknown[],
  ): Promise<void> {
    await this.memory.upsertPaymentMethods(tenantSubdomain, branchId, methods);
    return enqueueWrite(async () => {
      const db = await getDatabase();
      await db.execute("BEGIN");
      try {
        await db.execute(
          `DELETE FROM payment_methods WHERE tenant_subdomain = $1 AND branch_id = $2`,
          [tenantSubdomain, branchId],
        );
        for (const m of methods) {
          const method = m as { id: string; label?: string; is_active?: boolean };
          await db.execute(
            `INSERT INTO payment_methods (id, branch_id, tenant_subdomain, name, is_active, payload_json)
             VALUES ($1,$2,$3,$4,$5,$6)`,
            [
              method.id,
              branchId,
              tenantSubdomain,
              method.label ?? method.id,
              method.is_active === false ? 0 : 1,
              JSON.stringify(m),
            ],
          );
        }
        await db.execute("COMMIT");
      } catch (error) {
        await db.execute("ROLLBACK").catch(() => undefined);
        throw error;
      }
    });
  }

  async listPaymentMethods(tenantSubdomain: string, branchId: string): Promise<unknown[]> {
    const db = await getDatabase();
    const rows = await db.select<{ payload_json: string }[]>(
      `SELECT payload_json FROM payment_methods WHERE tenant_subdomain = $1 AND branch_id = $2`,
      [tenantSubdomain, branchId],
    );
    return rows.map((r) => JSON.parse(r.payload_json));
  }

  async savePosConfig(tenantSubdomain: string, branchId: string, config: unknown): Promise<void> {
    await this.memory.savePosConfig(tenantSubdomain, branchId, config);
    const db = await getDatabase();
    await db.execute(
      `INSERT INTO pos_config (branch_id, tenant_subdomain, payload_json, updated_at)
       VALUES ($1,$2,$3,$4)
       ON CONFLICT(branch_id, tenant_subdomain) DO UPDATE SET
         payload_json=excluded.payload_json, updated_at=excluded.updated_at`,
      [branchId, tenantSubdomain, JSON.stringify(config), new Date().toISOString()],
    );
  }

  async getPosConfig(tenantSubdomain: string, branchId: string): Promise<unknown | null> {
    const db = await getDatabase();
    const rows = await db.select<{ payload_json: string }[]>(
      `SELECT payload_json FROM pos_config WHERE tenant_subdomain = $1 AND branch_id = $2 LIMIT 1`,
      [tenantSubdomain, branchId],
    );
    if (!rows[0]) return null;
    return JSON.parse(rows[0].payload_json);
  }

  async enqueueCheckout(
    tenantSubdomain: string,
    branchId: string,
    idempotencyKey: string,
    payload: CheckoutPayload,
    cashierId?: string | null,
  ): Promise<CheckoutOutboxRow> {
    const row = await this.memory.enqueueCheckout(
      tenantSubdomain,
      branchId,
      idempotencyKey,
      payload,
      cashierId,
    );
    return enqueueWrite(async () => {
      const db = await getDatabase();
      await db.execute(
        `INSERT INTO checkout_outbox (id, idempotency_key, branch_id, tenant_subdomain, payload_json, status, error, created_at, cashier_id)
         VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9)`,
        [
          row.id,
          row.idempotency_key,
          row.branch_id,
          row.tenant_subdomain,
          row.payload_json,
          row.status,
          row.error,
          row.created_at,
          row.cashier_id ?? null,
        ],
      );
      return row;
    });
  }

  async listPendingCheckout(
    tenantSubdomain: string,
    cashierId?: string | null,
  ): Promise<CheckoutOutboxRow[]> {
    const db = await getDatabase();
    if (cashierId) {
      return db.select(
        `SELECT * FROM checkout_outbox
         WHERE tenant_subdomain = $1 AND status = 'pending'
           AND (cashier_id IS NULL OR cashier_id = '' OR cashier_id = $2)
         ORDER BY created_at ASC`,
        [tenantSubdomain, cashierId],
      );
    }
    return db.select(
      `SELECT * FROM checkout_outbox WHERE tenant_subdomain = $1 AND status = 'pending' ORDER BY created_at ASC`,
      [tenantSubdomain],
    );
  }

  async getOutboxCounts(tenantSubdomain: string): Promise<{ pending: number; failed: number }> {
    const db = await getDatabase();
    const rows = await db.select<{ status: string; count: number }[]>(
      `SELECT status, COUNT(*) AS count FROM checkout_outbox
       WHERE tenant_subdomain = $1 AND status IN ('pending', 'failed')
       GROUP BY status`,
      [tenantSubdomain],
    );
    const counts = { pending: 0, failed: 0 };
    for (const row of rows) {
      if (row.status === "pending") counts.pending = Number(row.count);
      else if (row.status === "failed") counts.failed = Number(row.count);
    }
    return counts;
  }

  async updateCheckoutStatus(id: string, status: OutboxStatus, error?: string): Promise<void> {
    await this.memory.updateCheckoutStatus(id, status, error);
    return enqueueWrite(async () => {
      const db = await getDatabase();
      await db.execute(`UPDATE checkout_outbox SET status = $1, error = $2 WHERE id = $3`, [
        status,
        error ?? null,
        id,
      ]);
    });
  }

  async saveHeldOrder(row: HeldOrderRow): Promise<void> {
    await this.memory.saveHeldOrder(row);
    const db = await getDatabase();
    await db.execute(
      `INSERT INTO held_orders (id, branch_id, tenant_subdomain, label, payload_json, created_at)
       VALUES ($1,$2,$3,$4,$5,$6)
       ON CONFLICT(id) DO UPDATE SET label=excluded.label, payload_json=excluded.payload_json`,
      [row.id, row.branch_id, row.tenant_subdomain, row.label, row.payload_json, row.created_at],
    );
  }

  async listHeldOrders(tenantSubdomain: string, branchId: string): Promise<HeldOrderRow[]> {
    const db = await getDatabase();
    return db.select(
      `SELECT * FROM held_orders WHERE tenant_subdomain = $1 AND branch_id = $2 ORDER BY created_at DESC`,
      [tenantSubdomain, branchId],
    );
  }

  async deleteHeldOrder(id: string): Promise<void> {
    await this.memory.deleteHeldOrder(id);
    const db = await getDatabase();
    await db.execute(`DELETE FROM held_orders WHERE id = $1`, [id]);
  }

  async setSyncMeta(
    tenantSubdomain: string,
    branchId: string,
    entity: string,
    syncedAt: string,
  ): Promise<void> {
    const db = await getDatabase();
    await db.execute(
      `INSERT INTO sync_meta (entity, branch_id, tenant_subdomain, last_synced_at)
       VALUES ($1,$2,$3,$4)
       ON CONFLICT(entity, branch_id, tenant_subdomain) DO UPDATE SET last_synced_at=excluded.last_synced_at`,
      [entity, branchId, tenantSubdomain, syncedAt],
    );
  }

  async getSyncMeta(
    tenantSubdomain: string,
    branchId: string,
    entity: string,
  ): Promise<string | null> {
    const db = await getDatabase();
    const rows = await db.select<{ last_synced_at: string | null }[]>(
      `SELECT last_synced_at FROM sync_meta
       WHERE tenant_subdomain = $1 AND branch_id = $2 AND entity = $3 LIMIT 1`,
      [tenantSubdomain, branchId, entity],
    );
    return rows[0]?.last_synced_at ?? null;
  }

  async decrementLocalStock(
    tenantSubdomain: string,
    branchId: string,
    productId: string,
    quantity: number,
  ): Promise<void> {
    return this.decrementLocalStockBatch(tenantSubdomain, branchId, [
      { productId, quantity },
    ]);
  }

  /**
   * Decrements stock for all cart lines inside ONE queued write — a single
   * JS→Rust IPC round-trip per sale instead of one per cart line.
   */
  async decrementLocalStockBatch(
    tenantSubdomain: string,
    branchId: string,
    lines: ReadonlyArray<{ productId: string; quantity: number }>,
  ): Promise<void> {
    if (lines.length === 0) return;
    // Apply to the in-memory mirror first so the UI updates immediately.
    for (const line of lines) {
      await this.memory.decrementLocalStock(tenantSubdomain, branchId, line.productId, line.quantity);
    }
    return enqueueWrite(async () => {
      const db = await getDatabase();
      for (const line of lines) {
        const rows = await db.select<{ payload_json: string; stock_qty: string }[]>(
          `SELECT payload_json, stock_qty FROM products
           WHERE tenant_subdomain = $1 AND branch_id = $2 AND id = $3 LIMIT 1`,
          [tenantSubdomain, branchId, line.productId],
        );
        if (!rows[0]) continue;
        const product = JSON.parse(rows[0].payload_json) as PosProductRow;
        const current = Number.parseFloat(product.available_stock || rows[0].stock_qty || "0");
        const next = Number.isFinite(current) ? Math.max(0, current - line.quantity) : 0;
        product.available_stock = String(next);
        await db.execute(
          `UPDATE products SET stock_qty = $1, payload_json = $2
           WHERE tenant_subdomain = $3 AND branch_id = $4 AND id = $5`,
          [String(next), JSON.stringify(product), tenantSubdomain, branchId, line.productId],
        );
      }
    });
  }
}

export async function getPosRepository(): Promise<PosRepository> {
  if (repository) return repository;
  const isTauri = typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;
  repository = isTauri ? new SqlitePosRepository() : new MemoryPosRepository();
  await repository.init();
  return repository;
}

export function setPosRepositoryForTests(repo: PosRepository): void {
  repository = repo;
}

export function resetPosRepositoryForTests(): void {
  repository = null;
}
