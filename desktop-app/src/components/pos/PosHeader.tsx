import { useState } from "react";
import logo from "@/assets/brand/supermart-logo.svg";
import {
  AlertTriangle,
  Clock,
  CloudOff,
  LogOut,
  RefreshCw,
  Wallet,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { useAuth } from "@/providers/auth-provider";
import { useActiveBranch } from "@/providers/branch-provider";
import { useSync } from "@/providers/sync-provider";
import { Badge } from "@/components/ui/badge";

type Props = {
  onOpenCashRegister: () => void;
  onOpenTodaySale: () => void;
};

export function PosHeader({ onOpenCashRegister, onOpenTodaySale }: Props) {
  const { logout } = useAuth();
  const { branches, activeBranch, setActiveBranchId, canSwitchBranch } = useActiveBranch();
  const { online, syncing, pullNow, pushNow, outbox } = useSync();
  const [showLogoutWarning, setShowLogoutWarning] = useState(false);

  const confirmLogout = () => {
    if (outbox.pending > 0) {
      setShowLogoutWarning(true);
      return;
    }
    logout();
  };

  return (
    <header className="mb-3 flex items-center justify-between gap-4 rounded-lg border border-border bg-card px-4 py-3">
      <div className="flex items-center gap-3">
        <img src={logo} alt="SuperMart POS" className="h-9 w-9 rounded-md" />
        <div>
          <p className="text-sm font-bold text-secondary">SuperMart POS</p>
          <div className="flex items-center gap-2">
            {online ? (
              <Badge variant="success">Online</Badge>
            ) : (
              <Badge variant="outline" className="gap-1">
                <CloudOff className="h-3 w-3" /> Offline
              </Badge>
            )}
            {syncing && <span className="text-xs text-muted-foreground">Syncing…</span>}
            {/* Queued-sale health: a cashier must always see offline sales that
                are waiting to sync or have permanently failed. */}
            {!syncing && outbox.pending > 0 && (
              <Badge variant="warning" className="gap-1">
                <Clock className="h-3 w-3" />
                {outbox.pending} queued
              </Badge>
            )}
            {!syncing && outbox.failed > 0 && (
              <Badge variant="danger" className="gap-1">
                <AlertTriangle className="h-3 w-3" />
                {outbox.failed} failed
              </Badge>
            )}
          </div>
        </div>
      </div>

      <div className="flex items-center gap-2">
        {canSwitchBranch && branches.length > 0 ? (
          <Select
            value={activeBranch?.id}
            onValueChange={(id) => setActiveBranchId(id)}
          >
            <SelectTrigger className="w-48">
              <SelectValue placeholder="Select branch" />
            </SelectTrigger>
            <SelectContent>
              {branches.map((b) => (
                <SelectItem key={b.id} value={b.id}>
                  {b.name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        ) : (
          <span className="text-sm text-secondary">{activeBranch?.name ?? "No branch"}</span>
        )}

        <Button variant="outline" size="sm" onClick={onOpenCashRegister}>
          <Wallet className="h-4 w-4" /> Cash register
        </Button>
        <Button variant="outline" size="sm" onClick={onOpenTodaySale}>
          Today sale
        </Button>
        <Button variant="outline" size="icon" onClick={() => void pullNow()} disabled={!online}>
          <RefreshCw className={`h-4 w-4 ${syncing ? "animate-spin" : ""}`} />
        </Button>
        <Button
          variant="ghost"
          size="icon"
          onClick={() => {
            void (async () => {
              await pushNow();
              confirmLogout();
            })();
          }}
        >
          <LogOut className="h-4 w-4" />
        </Button>
      </div>

      {showLogoutWarning && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
          <div className="w-[420px] rounded-lg border border-border bg-card p-6 shadow-lg">
            <div className="mb-3 flex items-center gap-2">
              <AlertTriangle className="h-5 w-5 text-destructive" />
              <h2 className="text-base font-semibold">Unsynced sales</h2>
            </div>
            <p className="mb-4 text-sm text-muted-foreground">
              {outbox.pending} sale{outbox.pending === 1 ? "" : "s"} have not been
              synced yet and no other user can replay them after you log out.
              Stay logged in until they sync, or log out anyway.
            </p>
            <div className="flex justify-end gap-2">
              <Button
                variant="outline"
                size="sm"
                onClick={() => setShowLogoutWarning(false)}
              >
                Stay logged in
              </Button>
              <Button
                variant="destructive"
                size="sm"
                onClick={() => {
                  setShowLogoutWarning(false);
                  logout();
                }}
              >
                Log out anyway
              </Button>
            </div>
          </div>
        </div>
      )}
    </header>
  );
}
