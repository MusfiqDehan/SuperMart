"use client";

import { useState } from "react";
import { Check, Copy, Lock } from "lucide-react";
import { toast } from "sonner";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";

interface SecretInputProps {
  id: string;
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  maskedHint?: string;
  disabled?: boolean;
}

export function SecretInput({
  id,
  value,
  onChange,
  placeholder,
  maskedHint,
  disabled,
}: SecretInputProps) {
  return (
    <div className="space-y-1">
      <Input
        id={id}
        type="password"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        disabled={disabled}
        placeholder={
          maskedHint ? `Saved (${maskedHint}) — leave blank to keep` : placeholder
        }
        autoComplete="new-password"
        className="font-mono text-xs"
      />
      {maskedHint ? (
        <p className="inline-flex items-center gap-1 text-[11px] text-success">
          <Lock className="h-3 w-3" /> Encrypted secret stored ({maskedHint})
        </p>
      ) : null}
    </div>
  );
}

export function CopyableUrlBox({ label, url }: { label: string; url: string }) {
  const [copied, setCopied] = useState(false);

  if (!url) return null;

  async function handleCopy() {
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
      toast.success(`${label} copied to clipboard.`);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      toast.error("Could not copy to clipboard.");
    }
  }

  return (
    <div className="rounded-lg border border-border bg-surface-subtle/60 p-3">
      <p className="text-[11px] font-medium uppercase tracking-wider text-muted-foreground">
        {label}
      </p>
      <div className="mt-1.5 flex items-center gap-2">
        <code className="flex-1 truncate rounded bg-background px-2 py-1 font-mono text-[11px] text-foreground border border-border">
          {url}
        </code>
        <Button type="button" size="sm" variant="outline" onClick={handleCopy} className="h-7 gap-1 px-2 text-xs">
          {copied ? <Check className="h-3 w-3 text-success" /> : <Copy className="h-3 w-3" />}
          {copied ? "Copied" : "Copy"}
        </Button>
      </div>
    </div>
  );
}
