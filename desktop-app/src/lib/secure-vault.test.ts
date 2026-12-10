import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

// Make isTauri() report true so secure-vault exercises the stronghold path
// (with the plugin mocked below) instead of its in-memory fallback.
vi.stubGlobal("__TAURI_INTERNALS__", {});

// Mock the stronghold plugin + tauri path/store modules so the vault wrapper
// is exercised without a Tauri runtime.
const storeData = new Map<string, Uint8Array>();
let flushed = 0;

vi.mock("@tauri-apps/plugin-stronghold", () => ({
  Stronghold: {
    load: vi.fn(async () => ({
      loadClient: vi.fn(async () => ({
        getStore: () => ({
          get: async (key: string) => storeData.get(key) ?? null,
          insert: async (key: string, value: number[]) => {
            storeData.set(key, new Uint8Array(value));
          },
          remove: async (key: string) => {
            const previous = storeData.get(key) ?? null;
            storeData.delete(key);
            return previous;
          },
        }),
      })),
      save: async () => {
        flushed += 1;
      },
    })),
  },
}));

vi.mock("@tauri-apps/api/path", () => ({
  appDataDir: async () => "/mock/app-data/",
}));

const settingsData = new Map<string, unknown>();
vi.mock("@tauri-apps/plugin-store", () => ({
  load: vi.fn(async () => ({
    get: async <T>(key: string) => (settingsData.get(key) as T) ?? null,
    set: async (key: string, value: unknown) => {
      settingsData.set(key, value);
    },
    save: async () => undefined,
    delete: async (key: string) => {
      settingsData.delete(key);
    },
  })),
}));

import { vaultDelete, vaultGet, vaultSet } from "@/lib/secure-vault";

describe("secure-vault", () => {
  beforeEach(() => {
    storeData.clear();
    settingsData.clear();
    flushed = 0;
  });

  it("round-trips a value through the encrypted vault", async () => {
    await vaultSet("token", "abc.def.ghi");
    expect(await vaultGet("token")).toBe("abc.def.ghi");
    // The raw secret must exist only inside the vault snapshot, not in
    // localStorage.
    expect(window.localStorage.getItem("token")).toBeNull();
  });

  it("deletes values", async () => {
    await vaultSet("k", "v");
    await vaultDelete("k");
    expect(await vaultGet("k")).toBeNull();
  });

  it("overwrites existing values", async () => {
    await vaultSet("k", "first");
    await vaultSet("k", "second");
    expect(await vaultGet("k")).toBe("second");
  });

  it("flushes the snapshot after writes", async () => {
    await vaultSet("k", "v");
    expect(flushed).toBeGreaterThan(0);
  });
});

describe("auth-session with vault persistence", () => {
  let authSession: typeof import("@/lib/auth-session");

  beforeEach(async () => {
    vi.resetModules();
    storeData.clear();
    ({ } as never); // keep ordering explicit
    authSession = await import("@/lib/auth-session");
    authSession.__resetSessionMemoryForTests();
    window.localStorage.clear();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("saveSession persists to the vault and memory serves it back", async () => {
    authSession.saveSession({ access: "acc-1", refresh: "ref-1", kind: "tenant" });
    // Memory read is synchronous.
    expect(authSession.getAccessToken()).toBe("acc-1");
    // Give the fire-and-forget persistence a tick.
    await new Promise((resolve) => setTimeout(resolve, 0));
    expect(storeData.get("access_token")).toEqual(
      new TextEncoder().encode("acc-1"),
    );
    expect(authSession.getRefreshToken()).toBe("ref-1");
  });

  it("clearSession wipes memory and the vault", async () => {
    authSession.saveSession({ access: "acc-2", refresh: "ref-2", kind: "tenant" });
    await new Promise((resolve) => setTimeout(resolve, 0));

    authSession.clearSession();
    expect(authSession.getAccessToken()).toBe("");
    expect(authSession.getSessionKind()).toBeNull();
    await new Promise((resolve) => setTimeout(resolve, 0));
    expect(storeData.has("access_token")).toBe(false);
  });

  it("initSessionFromVault restores a persisted session", async () => {
    authSession.saveSession({ access: "acc-3", refresh: "ref-3", kind: "tenant" });
    await new Promise((resolve) => setTimeout(resolve, 0));

    // Simulate a cold start: fresh module state.
    authSession.__resetSessionMemoryForTests();

    const fresh = await import("@/lib/auth-session");
    await fresh.initSessionFromVault();
    expect(fresh.getAccessToken()).toBe("acc-3");
    expect(fresh.getRefreshToken()).toBe("ref-3");
    expect(fresh.isTenantSession()).toBe(true);
  });
});
