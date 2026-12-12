"use client";

import { useState, Suspense } from "react";
import Link from "next/link";
import { useSearchParams, useRouter } from "next/navigation";
import { toast } from "sonner";
import { KeyRound } from "lucide-react";
import { authApi } from "@/lib/api/modules/auth.api";
import { ApiError } from "@/lib/api/errors";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

function ForgotPasswordInner() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const token = searchParams.get("token") || "";

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [sent, setSent] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  async function requestReset(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    try {
      await authApi.tenantPasswordResetRequest(email);
      setSent(true);
      toast.success("If that account exists, a password reset link has been sent.");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Could not request reset.");
    } finally {
      setSubmitting(false);
    }
  }

  async function confirmReset(e: React.FormEvent) {
    e.preventDefault();
    if (password !== confirmPassword) {
      toast.error("Passwords do not match.");
      return;
    }
    setSubmitting(true);
    try {
      await authApi.tenantPasswordResetConfirm({
        token,
        password,
        confirm_password: confirmPassword,
      });
      toast.success("Password updated. You can now sign in.");
      router.push("/login");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Reset token invalid or expired.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="rounded-2xl border border-border bg-card p-8 shadow-sm">
      <div className="flex items-center gap-2.5">
        <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-primary-soft text-primary">
          <KeyRound className="h-5 w-5" />
        </span>
        <div>
          <h1 className="font-heading text-xl font-bold text-foreground">
            {token ? "Choose a new password" : "Reset your password"}
          </h1>
          <p className="text-xs text-muted-foreground">
            {token
              ? "Enter your new account password below"
              : "We will email you a one-time recovery link"}
          </p>
        </div>
      </div>

      {token ? (
        <form onSubmit={confirmReset} className="mt-6 space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="new-pass">New Password</Label>
            <Input
              id="new-pass"
              type="password"
              required
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="confirm-pass">Confirm Password</Label>
            <Input
              id="confirm-pass"
              type="password"
              required
              minLength={8}
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
            />
          </div>
          <Button type="submit" disabled={submitting} className="w-full">
            {submitting ? "Updating..." : "Update Password"}
          </Button>
        </form>
      ) : sent ? (
        <div className="mt-6 space-y-4 text-sm text-muted-foreground">
          <p>
            Recovery instructions have been sent to <strong className="text-foreground">{email}</strong>.
          </p>
          <Link href="/login">
            <Button variant="outline" className="w-full">
              Back to Sign In
            </Button>
          </Link>
        </div>
      ) : (
        <form onSubmit={requestReset} className="mt-6 space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="reset-email">Account Email</Label>
            <Input
              id="reset-email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="owner@yourstore.com"
            />
          </div>
          <Button type="submit" disabled={submitting} className="w-full">
            {submitting ? "Sending link..." : "Send Recovery Link"}
          </Button>
        </form>
      )}
    </div>
  );
}

export default function ForgotPasswordPage() {
  return (
    <div className="mx-auto max-w-md px-4 py-20">
      <Suspense fallback={<div className="h-64 rounded-2xl border border-border bg-card" />}>
        <ForgotPasswordInner />
      </Suspense>
    </div>
  );
}
