"use client";

import { CheckCircle2, CircleDashed, FlaskConical, Globe, ShieldAlert } from "lucide-react";

export function PluginModeBadge({
  isSandbox,
  supportsSandbox,
}: {
  isSandbox: boolean;
  supportsSandbox: boolean;
}) {
  if (!supportsSandbox) return null;
  return isSandbox ? (
    <span className="inline-flex items-center gap-1 rounded-md border border-warning/35 bg-warning/10 px-2 py-0.5 text-[11px] font-medium text-warning">
      <FlaskConical className="h-3 w-3" /> Sandbox
    </span>
  ) : (
    <span className="inline-flex items-center gap-1 rounded-md border border-success/35 bg-success/10 px-2 py-0.5 text-[11px] font-medium text-success">
      <Globe className="h-3 w-3" /> Live
    </span>
  );
}

export function PluginStateBadge({
  isEnabled,
  isConfigured,
  globallyDisabled,
}: {
  isEnabled: boolean;
  isConfigured: boolean;
  globallyDisabled?: boolean;
}) {
  if (globallyDisabled) {
    return (
      <span className="inline-flex items-center gap-1 rounded-md border border-destructive/35 bg-destructive/10 px-2 py-0.5 text-[11px] font-medium text-destructive">
        <ShieldAlert className="h-3 w-3" /> Globally Off
      </span>
    );
  }
  if (isEnabled && isConfigured) {
    return (
      <span className="inline-flex items-center gap-1 rounded-md border border-success/35 bg-success/10 px-2 py-0.5 text-[11px] font-medium text-success">
        <CheckCircle2 className="h-3 w-3" /> Connected
      </span>
    );
  }
  if (isEnabled && !isConfigured) {
    return (
      <span className="inline-flex items-center gap-1 rounded-md border border-warning/35 bg-warning/10 px-2 py-0.5 text-[11px] font-medium text-warning">
        <CircleDashed className="h-3 w-3" /> Setup Needed
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-md border border-border bg-surface-subtle px-2 py-0.5 text-[11px] font-medium text-muted-foreground">
      <CircleDashed className="h-3 w-3" /> Inactive
    </span>
  );
}
