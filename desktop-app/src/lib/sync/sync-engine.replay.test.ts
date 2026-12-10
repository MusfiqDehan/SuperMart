import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryPosRepository } from "@/lib/db/memory-repository";
import { setPosRepositoryForTests } from "@/lib/db";
import type { CheckoutPayload } from "@/lib/pos-types";
import { setTenantSubdomain } from "@/lib/tenant-headers";

const { posCheckoutMock, getAccessTokenMock, getAccessSnapshotMock } = vi.hoisted(
  () => ({
    posCheckoutMock: vi.fn(),
    getAccessTokenMock: vi.fn(),
    getAccessSnapshotMock: vi.fn(),
  }),
);

vi.mock("@/lib/pos-api", () => ({
  posCheckout: (...args: unknown[]) => posCheckoutMock(...args),
}));

vi.mock("@/lib/auth-session", async (importOriginal) => {
  const actual =
    await importOriginal<typeof import("@/lib/auth-session")>();
  return {
    ...actual,
    getAccessToken: () => getAccessTokenMock(),
  };
});

vi.mock("@/lib/app-store", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/app-store")>();
  return {
    ...actual,
    getAccessSnapshot: () => getAccessSnapshotMock(),
  };
});

const { SyncEngine } = await import("@/lib/sync/sync-engine");

function makePayload(key: string): CheckoutPayload {
  return {
    branch: "b1",
    lines: [],
    payments: [],
    idempotency_key: key,
  };
}

async function enqueue(repo: MemoryPosRepository, key: string) {
  return repo.enqueueCheckout("demo", "b1", key, makePayload(key), "cashier-1");
}

describe("SyncEngine.pushOutbox status handling", () => {
  let repo: MemoryPosRepository;
  let engine: InstanceType<typeof SyncEngine>;

  beforeEach(() => {
    repo = new MemoryPosRepository();
    setPosRepositoryForTests(repo);
    setTenantSubdomain("demo");
    getAccessTokenMock.mockReturnValue("token-1");
    getAccessSnapshotMock.mockResolvedValue({ user_id: "cashier-1" });
    posCheckoutMock.mockReset();
    engine = new SyncEngine(() => true);
  });

  it("marks rows synced on ok response", async () => {
    const row = await enqueue(repo, "ok-1");
    posCheckoutMock.mockResolvedValue({
      ok: true,
      status: 201,
      body: { data: { id: "sale-1" } },
    });

    const result = await engine.pushOutbox();
    expect(result).toEqual({ synced: 1, failed: 0 });
    expect((await repo.listPendingCheckout("demo")).length).toBe(0);
    expect(repo.checkoutOutbox.find((r) => r.id === row.id)?.status).toBe("synced");
  });

  it("treats 409 idempotent replays as synced", async () => {
    const row = await enqueue(repo, "dup-1");
    posCheckoutMock.mockResolvedValue({
      ok: false,
      status: 409,
      body: { message: "Duplicate idempotency key" },
    });

    const result = await engine.pushOutbox();
    expect(result.synced).toBe(1);
    expect(repo.checkoutOutbox.find((r) => r.id === row.id)?.status).toBe("synced");
  });

  it.each([0, 500, 503, 429])(
    "keeps row pending on retryable status %i",
    async (status) => {
      const row = await enqueue(repo, `retry-${status}`);
      posCheckoutMock.mockResolvedValue({
        ok: false,
        status,
        body: {},
      });

      const result = await engine.pushOutbox();
      expect(result.failed).toBe(0);
      expect(repo.checkoutOutbox.find((r) => r.id === row.id)?.status).toBe("pending");
    },
  );

  it.each([400, 401, 404])(
    "marks row failed on non-retryable client error %i",
    async (status) => {
      const row = await enqueue(repo, `fail-${status}`);
      posCheckoutMock.mockResolvedValue({
        ok: false,
        status,
        body: { message: "Stock gone" },
      });

      const result = await engine.pushOutbox();
      expect(result.failed).toBe(1);
      expect(result.synced).toBe(0);
      expect(repo.checkoutOutbox.find((r) => r.id === row.id)?.status).toBe("failed");
    },
  );

  it("a corrupt outbox row does not abort the rest of the queue", async () => {
    const good = await enqueue(repo, "good-1");
    // Insert a corrupt row directly ahead of it in FIFO order.
    repo.checkoutOutbox.push({
      id: "corrupt-row",
      idempotency_key: "corrupt",
      branch_id: "b1",
      tenant_subdomain: "demo",
      payload_json: "{not-json",
      status: "pending",
      error: null,
      created_at: new Date(Date.now() - 1000).toISOString(),
      cashier_id: "cashier-1",
    });

    posCheckoutMock.mockResolvedValue({
      ok: true,
      status: 201,
      body: { data: {} },
    });

    const result = await engine.pushOutbox();
    expect(result.failed).toBe(1);
    expect(result.synced).toBe(1);
    expect(repo.checkoutOutbox.find((r) => r.id === "corrupt-row")?.status).toBe(
      "failed",
    );
    expect(repo.checkoutOutbox.find((r) => r.id === good.id)?.status).toBe("synced");
  });

  it("does nothing when offline", async () => {
    await enqueue(repo, "offline-1");
    const offlineEngine = new SyncEngine(() => false);
    const result = await offlineEngine.pushOutbox();
    expect(result).toEqual({ synced: 0, failed: 0 });
    expect(posCheckoutMock).not.toHaveBeenCalled();
  });
});
