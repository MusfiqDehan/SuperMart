"use client";

import { useState, Suspense } from "react";
import { useSearchParams, useRouter } from "next/navigation";
import { toast } from "sonner";
import { Shield } from "lucide-react";
import { apiRequest } from "@/lib/api/client";
import { ApiError } from "@/lib/api/errors";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

function PlatformInviteInner() {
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
      await apiRequest("platform-owner/invitations/accept", {
        method: "POST",
        body: { token, full_name: fullName, password },
        realm: "public",
      });
      toast.success("Platform admin account activated!");
      router.push("/platform/login");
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
          <Shield className="h-5 w-5" />
        </span>
        <div>
          <h1 className="font-heading text-xl font-bold text-foreground">
            Platform Administrator Invite
          </h1>
          <p className="text-xs text-muted-foreground">Activate your SuperMart platform account</p>
        </div>
      </div>

      <form onSubmit={onSubmit} className="mt-6 space-y-4">
        <div className="space-y-1.5">
          <Label htmlFor="pinv-name">Full Name</Label>
          <Input
            id="pinv-name"
            required
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="pinv-pass">Create Password</Label>
          <Input
            id="pinv-pass"
            type="password"
            required
            minLength={8}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </div>
        <Button type="submit" disabled={submitting} className="w-full">
          {submitting ? "Activating..." : "Activate Platform Account"}
        </Button>
      </form>
    </div>
  );
}

export default function PlatformInvitePage() {
  return (
    <div className="mx-auto max-w-md px-4 py-20">
      <Suspense fallback={<div className="h-64 rounded-2xl border border-border bg-card" />}>
        <PlatformInviteInner />
      </Suspense>
    </div>
  );
}
