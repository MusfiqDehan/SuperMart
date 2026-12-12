import type { Metadata } from "next";
import type { ReactNode } from "react";
import { PlatformShell } from "@/components/platform/platform-shell";

export const metadata: Metadata = {
  title: {
    default: "Platform Admin | SuperMart",
    template: "%s | SuperMart Platform",
  },
};

export default function PlatformLayout({ children }: { children: ReactNode }) {
  return <PlatformShell>{children}</PlatformShell>;
}
