import type { Metadata } from "next";
import type { ReactNode } from "react";
import { MarketingShell } from "@/components/marketing/marketing-shell";

export const metadata: Metadata = {
  manifest: "/manifest.webmanifest?surface=marketing",
};

export default function MarketingLayout({ children }: { children: ReactNode }) {
  return <MarketingShell>{children}</MarketingShell>;
}
