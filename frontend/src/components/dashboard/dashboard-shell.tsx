"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Bell,
  ChevronLeft,
  ChevronRight,
  LogOut,
  Menu,
  X,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { ThemeToggle } from "@/components/ui/theme-toggle";
import { SuperMartLogo } from "@/components/brand/supermart-logo";
import { PwaInstallBanner, PwaInstallButton } from "@/components/pwa/install-prompt";
import type { TenantAppReleaseEntry } from "@/lib/seo/branding-metadata";
import { useUiStore } from "@/stores/ui.store";
import { cn } from "@/lib/utils/cn";

export type NavIconLike = React.ReactNode | React.ComponentType<{ className?: string }>;

function renderNavIcon(icon: NavIconLike) {
  if (React.isValidElement(icon)) return icon;
  if (typeof icon === "function" || (typeof icon === "object" && icon !== null && "$$typeof" in icon)) {
    const Comp = icon as React.ComponentType<{ className?: string }>;
    return <Comp className="h-4 w-4" />;
  }
  return icon;
}

export interface NavItem {
  label: string;
  href: string;
  icon: NavIconLike;
  badge?: string | number;
}

export interface NavGroup {
  title?: string;
  label?: string;
  items: NavItem[];
}

export function DashboardShell({
  brandName,
  brandTitle,
  brandSubtitle,
  brandHref,
  brandLogoUrl,
  navGroups,
  userEmail,
  userName,
  userRoleLabel,
  notificationsHref,
  unreadCount = 0,
  realtimeStatus,
  headerSlot,
  pwaConfig,
  onLogout,
  children,
}: {
  brandName?: string;
  brandTitle?: string;
  brandSubtitle?: string;
  brandHref: string;
  brandLogoUrl?: string | null;
  navGroups: NavGroup[];
  userEmail?: string;
  userName?: string;
  userRoleLabel?: string;
  notificationsHref: string;
  unreadCount?: number;
  realtimeStatus?: "connected" | "reconnecting" | "offline";
  headerSlot?: React.ReactNode;
  pwaConfig?: {
    surface: "workspace" | "platform";
    appName: string;
    enabled: boolean;
    releases?: TenantAppReleaseEntry | null;
  };
  onLogout: () => Promise<void> | void;
  children: React.ReactNode;
}) {
  const resolvedBrandName = brandName ?? brandTitle ?? "SuperMart";
  const pathname = usePathname();
  const sidebarCollapsed = useUiStore((s) => s.sidebarCollapsed);
  const toggleSidebar = useUiStore((s) => s.toggleSidebar);
  const mobileNavOpen = useUiStore((s) => s.mobileNavOpen);
  const setMobileNavOpen = useUiStore((s) => s.setMobileNavOpen);

  const renderNav = (collapsed: boolean, onNavigate?: () => void) => (
    <nav aria-label="Primary navigation" className="flex-1 overflow-y-auto px-2.5 py-3 space-y-5">
      {navGroups
        .filter((g) => g.items.length > 0)
        .map((group) => {
          const groupLabel = group.title ?? group.label ?? "";
          return (
          <div key={groupLabel}>
            {!collapsed && (
              <div className="px-2.5 pb-1.5 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
                {groupLabel}
              </div>
            )}
            <ul className="space-y-0.5">
              {group.items.map((item) => {
                const active =
                  pathname === item.href ||
                  (item.href !== "/dashboard" &&
                    item.href !== "/platform/dashboard" &&
                    pathname.startsWith(`${item.href}/`));
                return (
                  <li key={item.href}>
                    <Link
                      href={item.href}
                      prefetch={false}
                      onClick={onNavigate}
                      title={collapsed ? item.label : undefined}
                      className={cn(
                        "flex items-center gap-2.5 rounded-sm px-2.5 py-2 text-[13px] font-medium transition-colors",
                        active
                          ? "bg-primary-soft text-primary"
                          : "text-foreground-secondary hover:bg-muted hover:text-foreground",
                        collapsed && "justify-center px-0"
                      )}
                    >
                      <span className="shrink-0 [&_svg]:size-4">{renderNavIcon(item.icon)}</span>
                      {!collapsed && <span className="truncate flex-1">{item.label}</span>}
                      {!collapsed && item.badge !== undefined && (
                        <span className="rounded-xs bg-muted px-1.5 py-0.5 text-[11px] tabular-nums text-muted-foreground">
                          {item.badge}
                        </span>
                      )}
                    </Link>
                  </li>
                );
              })}
            </ul>
          </div>
          );
        })}
    </nav>
  );

  return (
    <div className="flex min-h-dvh bg-background text-foreground">
      {/* Desktop Sidebar */}
      <aside
        className={cn(
          "hidden lg:flex lg:flex-col lg:sticky lg:top-0 lg:h-dvh border-r border-border bg-card transition-[width] duration-200 shrink-0",
          sidebarCollapsed ? "w-16" : "w-64"
        )}
      >
        <div className="flex h-14 items-center justify-between border-b border-border px-3.5">
          <Link href={brandHref} className="flex items-center min-w-0">
            <SuperMartLogo
              name={resolvedBrandName}
              subtitle={brandSubtitle}
              logoUrl={brandLogoUrl}
              iconOnly={sidebarCollapsed}
              size="sm"
            />
          </Link>
          <button
            type="button"
            onClick={toggleSidebar}
            aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="rounded-sm p-1 text-muted-foreground hover:bg-muted hover:text-foreground cursor-pointer"
          >
            {sidebarCollapsed ? (
              <ChevronRight className="h-4 w-4" />
            ) : (
              <ChevronLeft className="h-4 w-4" />
            )}
          </button>
        </div>

        {renderNav(sidebarCollapsed)}

        <div className="border-t border-border p-3">
          {!sidebarCollapsed && (
            <div className="mb-2 px-1">
              <div className="truncate text-xs font-medium text-foreground">
                {userName || userEmail || "Signed In"}
              </div>
              {userRoleLabel && (
                <div className="truncate text-[10px] font-medium uppercase tracking-wider text-primary">
                  {userRoleLabel}
                </div>
              )}
              {userName && userEmail && (
                <div className="truncate text-[11px] text-muted-foreground">
                  {userEmail}
                </div>
              )}
            </div>
          )}
          <Button
            variant="outline"
            size={sidebarCollapsed ? "icon" : "sm"}
            className={cn("w-full", !sidebarCollapsed && "justify-start")}
            onClick={() => void onLogout()}
            title="Sign out"
          >
            <LogOut className="h-4 w-4" />
            {!sidebarCollapsed && <span>Sign out</span>}
          </Button>
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileNavOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/50"
            onClick={() => setMobileNavOpen(false)}
          />
          <aside className="relative z-10 flex w-72 max-w-[85vw] flex-col border-r border-border bg-card h-dvh">
            <div className="flex h-14 items-center justify-between border-b border-border px-4">
              <Link
                href={brandHref}
                onClick={() => setMobileNavOpen(false)}
                className="flex items-center min-w-0"
              >
                <SuperMartLogo
                  name={resolvedBrandName}
                  logoUrl={brandLogoUrl}
                  size="sm"
                />
              </Link>
              <button
                type="button"
                aria-label="Close navigation"
                onClick={() => setMobileNavOpen(false)}
                className="rounded-sm p-1 text-muted-foreground hover:bg-muted"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            {renderNav(false, () => setMobileNavOpen(false))}
            <div className="border-t border-border p-3 space-y-2">
              {pwaConfig ? (
                <PwaInstallButton
                  surface={pwaConfig.surface}
                  appName={pwaConfig.appName}
                  enabled={pwaConfig.enabled}
                  releases={pwaConfig.releases}
                  variant="sidebar"
                />
              ) : null}
              <Button
                variant="outline"
                size="sm"
                className="w-full justify-start"
                onClick={() => {
                  setMobileNavOpen(false);
                  void onLogout();
                }}
              >
                <LogOut className="h-4 w-4" />
                <span>Sign out</span>
              </Button>
            </div>
          </aside>
        </div>
      )}

      {/* Main Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between gap-3 border-b border-border bg-card/95 px-4 backdrop-blur-xs lg:px-6">
          <div className="flex items-center gap-2 min-w-0">
            <Button
              variant="ghost"
              size="icon"
              className="lg:hidden"
              aria-label="Open menu"
              onClick={() => setMobileNavOpen(true)}
            >
              <Menu className="h-5 w-5" />
            </Button>
            {headerSlot}
          </div>

          <div className="flex items-center gap-2">
            {realtimeStatus && (
              <span
                title={`Live updates: ${realtimeStatus}`}
                className="hidden sm:inline-flex items-center gap-1.5 rounded-sm border border-border px-2 py-1 text-[11px] text-muted-foreground"
              >
                <span
                  className={cn(
                    "h-2 w-2 rounded-full",
                    realtimeStatus === "connected" && "bg-success",
                    realtimeStatus === "reconnecting" && "bg-warning animate-pulse",
                    realtimeStatus === "offline" && "bg-muted-foreground"
                  )}
                />
                {realtimeStatus === "connected"
                  ? "Live"
                  : realtimeStatus === "reconnecting"
                  ? "Reconnecting"
                  : "Standby"}
              </span>
            )}

            {pwaConfig ? (
              <PwaInstallButton
                surface={pwaConfig.surface}
                appName={pwaConfig.appName}
                enabled={pwaConfig.enabled}
                releases={pwaConfig.releases}
                variant="header"
              />
            ) : null}

            <Link
              href={notificationsHref}
              aria-label="Notifications"
              className="relative inline-flex h-9 w-9 items-center justify-center rounded-sm border border-border bg-card text-foreground hover:bg-muted transition-colors"
            >
              <Bell className="h-4 w-4" />
              {unreadCount > 0 && (
                <span className="absolute -right-1 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-primary px-1 text-[10px] font-semibold text-primary-foreground tabular-nums">
                  {unreadCount > 99 ? "99+" : unreadCount}
                </span>
              )}
            </Link>

            <ThemeToggle />
          </div>
        </header>

        <main className="flex-1 px-4 py-4 sm:px-5 lg:px-6 lg:py-5">
          {pwaConfig ? (
            <PwaInstallBanner
              surface={pwaConfig.surface}
              appName={pwaConfig.appName}
              enabled={pwaConfig.enabled}
              releases={pwaConfig.releases}
              className="mb-4"
            />
          ) : null}
          <div className="w-full">{children}</div>
        </main>
      </div>
    </div>
  );
}
