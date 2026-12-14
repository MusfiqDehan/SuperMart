import type { Metadata } from "next";
import type { ReactNode } from "react";
import { PlatformShell } from "@/components/platform/platform-shell";

export const metadata: Metadata = {
  title: {
    default: "Platform Admin | SuperMart",
    template: "%s | SuperMart Platform",
  },
  manifest: "/manifest.webmanifest?surface=platform",
  appleWebApp: {
    capable: true,
    statusBarStyle: "default",
    title: "SuperMart Platform",
  },
  icons: {
    icon: [
      { url: "/api/favicon?format=svg&scope=platform", type: "image/svg+xml" },
      { url: "/api/favicon?format=png&size=32&scope=platform", sizes: "32x32", type: "image/png" },
    ],
    apple: [
      {
        url: "/api/favicon?format=png&size=180&purpose=apple&scope=platform",
        sizes: "180x180",
        type: "image/png",
      },
    ],
  },
};

export default function PlatformLayout({ children }: { children: ReactNode }) {
  return <PlatformShell>{children}</PlatformShell>;
}
