/**
 * Encrypted-at-rest key/value storage for auth secrets, backed by
 * tauri-plugin-stronghold (IOTA Stronghold vault).
 *
 * Threat model this closes: tokens previously lived in the webview's
 * localStorage, readable by any injected script. The vault is an encrypted
 * snapshot file; the unlock secret is a random device key kept in
 * settings.json (app-data dir, outside webview storage), so a compromised
 * page can only reach the vault through the plugin's IPC — which the Tauri
 * capability allowlist and CSP gate.
 *
 * Outside a Tauri runtime (unit tests, plain `vite dev` in a browser) the
 * module degrades to in-memory-only storage and never persists secrets.
 */

import { isTauri } from "@/lib/runtime";

const VAULT_FILE = "auth.vault";
const CLIENT_NAME = "supermart_auth";
const DEVICE_KEY_SETTING = "auth_vault_device_key";

type VaultStore = {
  get(key: string): Promise<Uint8Array | null>;
  insert(key: string, value: number[]): Promise<void>;
  remove(key: string): Promise<Uint8Array | null>;
};

let strongholdPromise: Promise<{
  store: VaultStore;
  flush: () => Promise<void>;
} | null> | null = null;

/** In-memory fallback for non-Tauri runtimes. */
const memoryStore = new Map<string, Uint8Array>();

export function isVaultAvailable(): boolean {
  return isTauri();
}

async function loadStronghold(): Promise<{ store: VaultStore; flush: () => Promise<void> }> {
  const [{ Stronghold }, { appDataDir }] = await Promise.all([
    import("@tauri-apps/plugin-stronghold"),
    import("@tauri-apps/api/path"),
  ]);
  const { load } = await import("@tauri-apps/plugin-store");

  const dir = await appDataDir();
  const settings = await load("settings.json", { defaults: {}, autoSave: true });

  // Device-local unlock secret, generated once. It never enters webview
  // storage and only unlocks the encrypted vault file.
  let deviceKey = await settings.get<string>(DEVICE_KEY_SETTING);
  if (!deviceKey) {
    const bytes = crypto.getRandomValues(new Uint8Array(32));
    deviceKey = btoa(String.fromCharCode(...bytes));
    await settings.set(DEVICE_KEY_SETTING, deviceKey);
    await settings.save();
  }

  const stronghold = await Stronghold.load(`${dir}${VAULT_FILE}`, deviceKey);
  const client = await stronghold.loadClient(CLIENT_NAME);
  const store = client.getStore() as unknown as VaultStore;
  return { store, flush: () => stronghold.save() };
}

async function getVault(): Promise<{ store: VaultStore; flush: () => Promise<void> } | null> {
  if (!isTauri()) return null;
  if (!strongholdPromise) {
    strongholdPromise = loadStronghold().catch((error) => {
      // Reset so a transient failure can be retried by the next call.
      strongholdPromise = null;
      throw error;
    });
  }
  return strongholdPromise;
}

export async function vaultSet(key: string, value: string): Promise<void> {
  const vault = await getVault();
  if (!vault) {
    memoryStore.set(key, new TextEncoder().encode(value));
    return;
  }
  await vault.store.insert(
    key,
    Array.from(new TextEncoder().encode(value)),
  );
  await vault.flush();
}

export async function vaultGet(key: string): Promise<string | null> {
  const vault = await getVault();
  if (!vault) {
    const bytes = memoryStore.get(key);
    return bytes ? new TextDecoder().decode(bytes) : null;
  }
  const raw = await vault.store.get(key);
  return raw ? new TextDecoder().decode(raw) : null;
}

export async function vaultDelete(key: string): Promise<void> {
  const vault = await getVault();
  if (!vault) {
    memoryStore.delete(key);
    return;
  }
  try {
    await vault.store.remove(key);
    await vault.flush();
  } catch {
    // Removing a missing record throws in some versions; deletion is the goal.
  }
}
