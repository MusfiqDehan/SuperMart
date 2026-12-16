"use client";

import { Button } from "@/components/ui/button";

interface MetaOAuthButtonProps {
  portal: "storefront" | "tenant_staff" | "platform";
  nextPath?: string;
  label?: string;
}

export function MetaOAuthButton({
  portal,
  nextPath,
  label = "Continue with Facebook",
}: MetaOAuthButtonProps) {
  function handleClick() {
    const params = new URLSearchParams({ portal });
    if (nextPath) params.set("next", nextPath);
    window.location.href = `/api/v1/integrations/meta-auth/start/?${params.toString()}`;
  }

  return (
    <Button
      type="button"
      variant="outline"
      onClick={handleClick}
      className="w-full gap-2.5 border-[#1877F2]/30 bg-card hover:bg-[#1877F2]/5"
      data-testid={`meta-oauth-btn-${portal}`}
    >
      <svg viewBox="0 0 24 24" className="h-4 w-4 text-[#1877F2]" fill="currentColor" aria-hidden="true">
        <path d="M24 12.073C24 5.405 18.627 0 12 0S0 5.405 0 12.073C0 18.1 4.388 23.094 10.125 24v-8.437H7.078v-3.49h3.047V9.41c0-3.025 1.792-4.697 4.533-4.697 1.312 0 2.686.236 2.686.236v2.97h-1.514c-1.491 0-1.956.93-1.956 1.886v2.268h3.328l-.532 3.49h-2.796V24C19.612 23.094 24 18.1 24 12.073Z" />
      </svg>
      <span>{label}</span>
    </Button>
  );
}
