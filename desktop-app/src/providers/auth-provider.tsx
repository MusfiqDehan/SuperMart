import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import {
  fetchTenantPermissions,
  type TenantAccessPayload,
  type TenantAccessResponse,
} from "@/lib/access";
import {
  clearSession,
  getAccessToken,
  getSessionKind,
  initSessionFromVault,
  type SessionKind,
} from "@/lib/auth-session";
import { deriveAccessTier, type AppTier } from "@/lib/permissions";
import {
  clearAccessSnapshot,
  clearBranchesSnapshot,
  clearSessionSubdomain,
  getAccessSnapshot,
  getSessionSubdomain,
  getStoredSubdomain,
  setAccessSnapshot,
} from "@/lib/app-store";
import { setTenantSubdomain } from "@/lib/tenant-headers";

export type AuthContextValue = {
  loading: boolean;
  sessionKind: SessionKind | null;
  tier: AppTier | null;
  tenantAccess: TenantAccessPayload | null;
  refreshAccess: () => Promise<void>;
  applyAccessPayload: (data: TenantAccessResponse) => void;
  logout: () => void;
};

const AuthContext = createContext<AuthContextValue | null>(null);

function toTenantAccess(data: TenantAccessResponse): TenantAccessPayload {
  return {
    role_slugs: data.role_slugs ?? [],
    is_tenant_admin: Boolean(data.is_tenant_admin),
    permissions: data.permissions ?? {},
    enabled_features: data.enabled_features ?? [],
    user_id: data.user_id,
    email: data.email,
    full_name: data.full_name,
  };
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [loading, setLoading] = useState(true);
  const [sessionKind, setSessionKind] = useState<SessionKind | null>(null);
  const [tenantAccess, setTenantAccess] = useState<TenantAccessPayload | null>(null);
  const hasPayloadRef = useRef(false);

  const resetAuth = useCallback(() => {
    setSessionKind(null);
    setTenantAccess(null);
    hasPayloadRef.current = false;
  }, []);

  const applyAccessPayload = useCallback((data: TenantAccessResponse) => {
    const payload = toTenantAccess(data);
    hasPayloadRef.current = true;
    setTenantAccess(payload);
    setSessionKind(getSessionKind());
    setLoading(false);
    void setAccessSnapshot(payload);
  }, []);

  const refreshAccess = useCallback(async () => {
    // Restore persisted tokens from the encrypted vault into memory before
    // anything reads getAccessToken() synchronously.
    await initSessionFromVault();

    const token = getAccessToken();
    const kind = getSessionKind();
    const subdomain =
      (await getSessionSubdomain()) || (await getStoredSubdomain());
    if (subdomain) setTenantSubdomain(subdomain);

    if (!token || !kind) {
      resetAuth();
      setLoading(false);
      return;
    }

    setSessionKind(kind);

    if (!hasPayloadRef.current) {
      const snapshot = await getAccessSnapshot<TenantAccessPayload>();
      if (snapshot) {
        hasPayloadRef.current = true;
        setTenantAccess(snapshot);
        setLoading(false);
      }
    }

    if (!navigator.onLine) {
      setLoading(false);
      return;
    }

    if (!hasPayloadRef.current) setLoading(true);

    const result = await fetchTenantPermissions(token);
    if (result.ok && result.body.success && result.body.data) {
      applyAccessPayload(result.body.data);
      return;
    }
    setLoading(false);
  }, [applyAccessPayload, resetAuth]);

  useEffect(() => {
    void refreshAccess();
  }, [refreshAccess]);

  const logout = useCallback(() => {
    clearSession();
    void clearAccessSnapshot();
    void clearSessionSubdomain();
    void clearBranchesSnapshot();
    resetAuth();
  }, [resetAuth]);

  const tier = deriveAccessTier(sessionKind, tenantAccess);

  const value = useMemo<AuthContextValue>(
    () => ({
      loading,
      sessionKind,
      tier,
      tenantAccess,
      refreshAccess,
      applyAccessPayload,
      logout,
    }),
    [loading, sessionKind, tier, tenantAccess, refreshAccess, applyAccessPayload, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used within AuthProvider");
  return context;
}
