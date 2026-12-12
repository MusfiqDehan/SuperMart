"use client";

import { useState, Suspense } from "react";
import { useSearchParams, useRouter } from "next/navigation";
import { toast } from "sonner";
import { UserPlus } from "lucide-react";
import { authApi } from "@/lib/api/modules/auth.api";
import { ApiError } from "@/lib/api/errors";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

function TenantInviteInner() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const token = searchParams.get("token") || "";

  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    try {
      await authApi.acceptTenantInvite({ token, full_name: fullName, password });
      toast.success("Invitation accepted! You can now sign in.");
      router.push("/login");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Could not accept invitation.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="rounded-2xl border border-border bg-card p-8 shadow-sm">
      <div className="flex items-center gap-2.5">
        <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-primary-soft text-primary">
          <UserPlus className="h-5 w-5" />
        </span>
        <div>
          <h1 className="font-heading text-xl font-bold text-foreground">Accept Team Invitation</h1>
          <p className="text-xs text-muted-foreground">Join your store workspace on SuperMart</p>
        </div>
      </div>

      <form onSubmit={onSubmit} className="mt-6 space-y-4">
        <div className="space-y-1.5">
          <Label htmlFor="inv-name">Full Name</Label>
          <Input
            id="inv-name"
            required
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="inv-pass">Create Password</Label>
          <Input
            id="inv-pass"
            type="password"
            required
            minLength={8}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </div>
        <Button type="submit" disabled={submitting} className="w-full">
          {submitting ? "Joining workspace..." : "Accept & Create Account"}
        </Button>
      </form>
    </div>
  );
}

export default function TenantInvitePage() {
  return (
    <div className="mx-auto max-w-md px-4 py-20">
      <Suspense fallback={<div className="h-64 rounded-2xl border border-border bg-card" />}>
        <TenantInviteInner />
      </Suspense>
    </div>
  );
}
