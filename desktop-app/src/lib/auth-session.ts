/**
 * Session-token handling for the desktop app.
 *
 * Tokens live in three layers:
 * 1. Module memory — the synchronous source the app reads on every request.
 * 2. The encrypted Stronghold vault (`secure-vault`) — persisted at rest,
 *    restored at startup. Only available inside a Tauri runtime.
 * 3. Nothing else: tokens are NEVER written to webview localStorage.
 *
 * Only the non-sensitive "session kind" marker stays in localStorage so the
 * shell can decide whether a session exists before the first async vault read
 * completes.
 */

import { isVaultAvailable, vaultDelete, vaultGet, vaultSet } from "@/lib/secure-vault";

export type SessionKind = "tenant";

const KIND_KEY = "supermart_session_kind";
const VAULT_ACCESS_KEY = "access_token";
const VAULT_REFRESH_KEY = "refresh_token";
const LEGACY_KIND_KEY = "sortorium_session_kind";

/** Pre-rebrand/localStorage-era keys — purged once on load. */
const LEGACY_TOKEN_KEYS = [
  "supermart_access_token",
  "supermart_refresh_token",
  "sortorium_access_token",
  "sortorium_refresh_token",
];

/**
 * Sentinel returned by getAccessToken() when memory is cold but a persisted
 * session exists (vault not yet read). Truthy so callers treat the session as
 * active; api.ts filters it out instead of sending it as a Bearer header.
 */
export const COOKIE_SESSION_SENTINEL = "cookie-session";

let memoryAccess = "";
let memoryRefresh = "";
let vaultReady = false;

function canUseStorage(): boolean {
  return (
    typeof window !== "undefined" &&
    typeof window.localStorage !== "undefined" &&
    window.localStorage !== null
  );
}

/** One-time cleanup of token material written by older builds. */
function purgeLegacyTokenStorage(): void {
  if (!canUseStorage()) return;
  for (const key of LEGACY_TOKEN_KEYS) {
    window.localStorage.removeItem(key);
  }
}
if (canUseStorage()) {
  purgeLegacyTokenStorage();
}

export type AuthSession = {
  access: string;
  refresh: string;
  kind: SessionKind;
};

function setKindMarker(kind: SessionKind): void {
  if (!canUseStorage()) return;
  try {
    window.localStorage.setItem(KIND_KEY, kind);
  } catch {
    // Storage may be full or blocked; session still works from memory/vault.
  }
}

/** Persist tokens to the encrypted vault (fire-and-forget safe). */
async function persistSession(session: AuthSession): Promise<void> {
  if (!isVaultAvailable()) return;
  try {
    await vaultSet(VAULT_ACCESS_KEY, session.access);
    await vaultSet(VAULT_REFRESH_KEY, session.refresh);
    vaultReady = true;
  } catch (error) {
    // Never break login over persistence; tokens remain valid in memory.
    console.warn("auth-session: could not persist session to vault", error);
  }
}

/**
 * Restore tokens from the encrypted vault into memory. Must be awaited once
 * at startup (AuthProvider does this) before `getAccessToken()` reflects the
 * persisted session.
 */
export async function initSessionFromVault(): Promise<void> {
  if (memoryAccess) return; // already warm (e.g. login happened first)
  if (!isVaultAvailable()) return;
  try {
    const [access, refresh] = await Promise.all([
      vaultGet(VAULT_ACCESS_KEY),
      vaultGet(VAULT_REFRESH_KEY),
    ]);
    if (access && refresh) {
      memoryAccess = access;
      memoryRefresh = refresh;
      vaultReady = true;
    } else if (access || refresh) {
      // Partial state should never linger: without both halves there is no
      // usable or refreshable session.
      await vaultDelete(VAULT_ACCESS_KEY);
      await vaultDelete(VAULT_REFRESH_KEY);
    }
  } catch (error) {
    console.warn("auth-session: could not restore session from vault", error);
  }
}

export function saveSession(session: AuthSession): void {
  memoryAccess = session.access;
  memoryRefresh = session.refresh;
  setKindMarker(session.kind);
  // Persist asynchronously — callers stay synchronous and fast.
  void persistSession({
    access: session.access,
    refresh: session.refresh,
    kind: session.kind,
  });
}

export function clearSession(): void {
  memoryAccess = "";
  memoryRefresh = "";
  vaultReady = false;
  if (canUseStorage()) {
    try {
      window.localStorage.removeItem(KIND_KEY);
      window.localStorage.removeItem(LEGACY_KIND_KEY);
    } catch {
      // ignore
    }
  }
  void (async () => {
    try {
      await vaultDelete(VAULT_ACCESS_KEY);
      await vaultDelete(VAULT_REFRESH_KEY);
    } catch {
      // ignore — nothing sensitive remains in memory either way
    }
  })();
}

export function getAccessToken(): string {
  if (memoryAccess) return memoryAccess;
  // A persisted-but-not-yet-loaded session: report it as present so the UI
  // waits for initSessionFromVault() instead of flashing logged-out.
  if (getSessionKind() === "tenant") {
    return isVaultAvailable() && !vaultReady ? COOKIE_SESSION_SENTINEL : "";
  }
  return "";
}

export function getRefreshToken(): string {
  return memoryRefresh;
}

export function getSessionKind(): SessionKind | null {
  const kind = readKey(KIND_KEY);
  return kind === "tenant" ? kind : null;
}

function readKey(key: string): string | null {
  if (!canUseStorage()) return null;
  const current = window.localStorage.getItem(key);
  if (current) return current;

  const legacy = window.localStorage.getItem(LEGACY_KIND_KEY);
  if (legacy) {
    try {
      window.localStorage.setItem(key, legacy);
      window.localStorage.removeItem(LEGACY_KIND_KEY);
    } catch {
      // ignore
    }
    return legacy;
  }
  return null;
}

export function isTenantSession(): boolean {
  return getSessionKind() === "tenant";
}

/** Test-only: reset in-memory state between tests. @visibleForTesting */
export function __resetSessionMemoryForTests(): void {
  memoryAccess = "";
  memoryRefresh = "";
  vaultReady = false;
}
