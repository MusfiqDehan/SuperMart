import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { SyncEngine, type SyncProgress } from "@/lib/sync/sync-engine";
import { useActiveBranch } from "@/providers/branch-provider";
import { getPosRepository } from "@/lib/db";
import { getTenantSubdomain } from "@/lib/tenant-headers";

export type OutboxCounts = { pending: number; failed: number };

type SyncContextValue = {
  online: boolean;
  syncing: boolean;
  progress: SyncProgress | null;
  lastError: string | null;
  outbox: OutboxCounts;
  engine: SyncEngine;
  pullNow: () => Promise<void>;
  pushNow: () => Promise<void>;
  refreshOutboxCounts: () => Promise<void>;
};

const SyncContext = createContext<SyncContextValue | null>(null);

export function SyncProvider({ children }: { children: ReactNode }) {
  const { activeBranch } = useActiveBranch();
  const [online, setOnline] = useState(
    typeof navigator !== "undefined" ? navigator.onLine : true,
  );
  const [syncing, setSyncing] = useState(false);
  const [progress, setProgress] = useState<SyncProgress | null>(null);
  const [lastError, setLastError] = useState<string | null>(null);
  // Queued-sale health, surfaced on the POS header so the cashier always knows
  // whether offline sales are waiting or have permanently failed.
  const [outbox, setOutbox] = useState<OutboxCounts>({ pending: 0, failed: 0 });

  const engine = useMemo(() => new SyncEngine(() => online), [online]);

  useEffect(() => {
    const on = () => setOnline(true);
    const off = () => setOnline(false);
    window.addEventListener("online", on);
    window.addEventListener("offline", off);
    return () => {
      window.removeEventListener("online", on);
      window.removeEventListener("offline", off);
    };
  }, []);

  const refreshOutboxCounts = useCallback(async () => {
    const tenant = getTenantSubdomain();
    if (!tenant) return;
    try {
      const repo = await getPosRepository();
      setOutbox(await repo.getOutboxCounts(tenant));
    } catch {
      // Counts are informational; never block POS usage on them.
    }
  }, []);

  useEffect(() => {
    void refreshOutboxCounts();
  }, [refreshOutboxCounts]);

  const pullNow = useCallback(async () => {
    if (!activeBranch || !online) return;
    setSyncing(true);
    setLastError(null);
    try {
      await engine.pullAll(activeBranch.id, setProgress);
      await engine.pushOutbox();
      await refreshOutboxCounts();
    } catch (err) {
      setLastError(err instanceof Error ? err.message : "Sync failed");
    } finally {
      setSyncing(false);
      setProgress(null);
    }
  }, [activeBranch, engine, online, refreshOutboxCounts]);

  const pushNow = useCallback(async () => {
    if (!online) return;
    try {
      await engine.pushOutbox();
      await refreshOutboxCounts();
    } catch (err) {
      setLastError(err instanceof Error ? err.message : "Sync failed");
    }
  }, [engine, online, refreshOutboxCounts]);

  useEffect(() => {
    if (online && activeBranch) {
      void pullNow();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [online, activeBranch?.id]);

  const value = useMemo(
    () => ({
      online,
      syncing,
      progress,
      lastError,
      outbox,
      engine,
      pullNow,
      pushNow,
      refreshOutboxCounts,
    }),
    [
      online,
      syncing,
      progress,
      lastError,
      outbox,
      engine,
      pullNow,
      pushNow,
      refreshOutboxCounts,
    ],
  );

  return <SyncContext.Provider value={value}>{children}</SyncContext.Provider>;
}

export function useSync(): SyncContextValue {
  const ctx = useContext(SyncContext);
  if (!ctx) throw new Error("useSync must be used within SyncProvider");
  return ctx;
}
