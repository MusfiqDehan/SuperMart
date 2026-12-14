import type { Metadata, Viewport } from "next";
import { Inter, Plus_Jakarta_Sans, JetBrains_Mono } from "next/font/google";
import { AppProviders } from "@/components/providers";
import { buildApexOrigin } from "@/lib/tenant/host";
import "./globals.css";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",
});

const jakarta = Plus_Jakarta_Sans({
  subsets: ["latin"],
  variable: "--font-jakarta",
  display: "swap",
});

const mono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-mono-code",
  display: "swap",
});

export const metadata: Metadata = {
  metadataBase: new URL(buildApexOrigin()),
  title: {
    default: "SuperMart — Multi-Tenant Retail & E-Commerce Operating System",
    template: "%s | SuperMart",
  },
  description:
    "Run modern supermarkets, multi-branch inventory, POS, and customizable online storefronts on one unified multi-tenant SaaS platform.",
  manifest: "/manifest.webmanifest",
  icons: {
    icon: [
      { url: "/api/favicon?format=svg", type: "image/svg+xml" },
      { url: "/api/favicon?format=png&size=32", sizes: "32x32", type: "image/png" },
    ],
    shortcut: [{ url: "/api/favicon?format=png&size=32", type: "image/png" }],
    apple: [
      {
        url: "/api/favicon?format=png&size=180&purpose=apple",
        sizes: "180x180",
        type: "image/png",
      },
    ],
  },
  openGraph: {
    type: "website",
    siteName: "SuperMart",
    title: "SuperMart — Multi-Tenant Retail & E-Commerce Operating System",
    description:
      "Run modern supermarkets, multi-branch inventory, POS, and customizable online storefronts on one unified multi-tenant SaaS platform.",
    images: [
      {
        url: "/api/og",
        width: 1200,
        height: 630,
        alt: "SuperMart — Multi-Tenant Retail & E-Commerce Operating System",
      },
    ],
  },
  twitter: {
    card: "summary_large_image",
    title: "SuperMart — Multi-Tenant Retail & E-Commerce Operating System",
    description:
      "Run modern supermarkets, multi-branch inventory, POS, and customizable online storefronts on one unified multi-tenant SaaS platform.",
    images: ["/api/og"],
  },
  appleWebApp: {
    capable: true,
    statusBarStyle: "default",
    title: "SuperMart",
  },
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#f8f7fc" },
    { media: "(prefers-color-scheme: dark)", color: "#0d0b16" },
  ],
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      suppressHydrationWarning
      className={`${inter.variable} ${jakarta.variable} ${mono.variable}`}
    >
      <body className="min-h-dvh bg-background text-foreground antialiased">
        <AppProviders>{children}</AppProviders>
      </body>
    </html>
  );
}
