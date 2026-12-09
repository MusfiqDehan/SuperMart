const SUBDOMAIN_KEY = "tenant_subdomain";
const REMEMBER_SUBDOMAIN_KEY = "remember_subdomain";
const BRANCH_KEY = "active_branch_id";

function isTauri(): boolean {
  return typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;
}

async function getTauriStore() {
  const { load } = await import("@tauri-apps/plugin-store");
  return load("settings.json", { defaults: {}, autoSave: true });
}

export async function getStoredSubdomain(): Promise<string> {
  if (!isTauri()) {
    return localStorage.getItem(SUBDOMAIN_KEY) ?? "";
  }
  const store = await getTauriStore();
  return (await store.get<string>(SUBDOMAIN_KEY)) ?? "";
}

export async function setStoredSubdomain(subdomain: string, remember: boolean): Promise<void> {
  const value = subdomain.trim().toLowerCase();
  if (!isTauri()) {
    localStorage.setItem(REMEMBER_SUBDOMAIN_KEY, String(remember));
    if (remember) localStorage.setItem(SUBDOMAIN_KEY, value);
    else localStorage.removeItem(SUBDOMAIN_KEY);
    return;
  }
  const store = await getTauriStore();
  await store.set(REMEMBER_SUBDOMAIN_KEY, remember);
  if (remember) await store.set(SUBDOMAIN_KEY, value);
  else await store.delete(SUBDOMAIN_KEY);
  await store.save();
}

export async function shouldRememberSubdomain(): Promise<boolean> {
  if (!isTauri()) {
    return localStorage.getItem(REMEMBER_SUBDOMAIN_KEY) === "true";
  }
  const store = await getTauriStore();
  return Boolean(await store.get<boolean>(REMEMBER_SUBDOMAIN_KEY));
}

export async function getActiveBranchId(): Promise<string | null> {
  if (!isTauri()) {
    return localStorage.getItem(BRANCH_KEY);
  }
  const store = await getTauriStore();
  return (await store.get<string>(BRANCH_KEY)) ?? null;
}

export async function setActiveBranchId(id: string): Promise<void> {
  if (!isTauri()) {
    localStorage.setItem(BRANCH_KEY, id);
    return;
  }
  const store = await getTauriStore();
  await store.set(BRANCH_KEY, id);
  await store.save();
}

const SESSION_SUBDOMAIN_KEY = "session_subdomain";
const ACCESS_SNAPSHOT_KEY = "tenant_access_snapshot";
const BRANCHES_SNAPSHOT_KEY = "branches_snapshot";

async function storeGet<T>(key: string): Promise<T | null> {
  if (!isTauri()) {
    const raw = localStorage.getItem(key);
    if (!raw) return null;
    try {
      return JSON.parse(raw) as T;
    } catch {
      return raw as T;
    }
  }
  const store = await getTauriStore();
  return ((await store.get<T>(key)) as T | undefined) ?? null;
}

async function storeSet(key: string, value: unknown): Promise<void> {
  if (!isTauri()) {
    if (typeof value === "string") localStorage.setItem(key, value);
    else localStorage.setItem(key, JSON.stringify(value));
    return;
  }
  const store = await getTauriStore();
  await store.set(key, value);
  await store.save();
}

async function storeDelete(key: string): Promise<void> {
  if (!isTauri()) {
    localStorage.removeItem(key);
    return;
  }
  const store = await getTauriStore();
  await store.delete(key);
  await store.save();
}

/** Active login subdomain (always persisted for the session, unlike remember-me). */
export async function getSessionSubdomain(): Promise<string> {
  const value = await storeGet<string>(SESSION_SUBDOMAIN_KEY);
  if (typeof value === "string") return value;
  return "";
}

export async function setSessionSubdomain(subdomain: string): Promise<void> {
  await storeSet(SESSION_SUBDOMAIN_KEY, subdomain.trim().toLowerCase());
}

export async function clearSessionSubdomain(): Promise<void> {
  await storeDelete(SESSION_SUBDOMAIN_KEY);
}

export async function getAccessSnapshot<T>(): Promise<T | null> {
  return storeGet<T>(ACCESS_SNAPSHOT_KEY);
}

export async function setAccessSnapshot(payload: unknown): Promise<void> {
  await storeSet(ACCESS_SNAPSHOT_KEY, payload);
}

export async function clearAccessSnapshot(): Promise<void> {
  await storeDelete(ACCESS_SNAPSHOT_KEY);
}

export async function getBranchesSnapshot<T>(): Promise<T | null> {
  return storeGet<T>(BRANCHES_SNAPSHOT_KEY);
}

export async function setBranchesSnapshot(payload: unknown): Promise<void> {
  await storeSet(BRANCHES_SNAPSHOT_KEY, payload);
}

export async function clearBranchesSnapshot(): Promise<void> {
  await storeDelete(BRANCHES_SNAPSHOT_KEY);
}
