"use client";

import * as React from "react";
import { useTheme } from "next-themes";
import { Moon, Sun, Monitor } from "lucide-react";
import { cn } from "@/lib/utils/cn";

export function ThemeToggle({
  variant = "compact",
  className,
}: {
  variant?: "compact" | "switch";
  className?: string;
}) {
  const { theme, setTheme, resolvedTheme } = useTheme();
  const [mounted, setMounted] = React.useState(false);

  React.useEffect(() => setMounted(true), []);

  if (!mounted) {
    return (
      <div
        className={cn(
          "h-9 w-9 rounded-sm border border-border bg-card",
          variant === "switch" && "w-[104px]",
          className
        )}
      />
    );
  }

  if (variant === "switch") {
    const isDark = resolvedTheme === "dark";
    return (
      <div
        role="group"
        aria-label="Theme mode"
        className={cn(
          "inline-flex items-center gap-0.5 rounded-sm border border-border bg-card/90 p-0.5 backdrop-blur-xs",
          className
        )}
      >
        <button
          type="button"
          onClick={() => setTheme("light")}
          aria-label="Day mode (Lights on)"
          aria-pressed={theme === "light"}
          className={cn(
            "inline-flex h-7 items-center gap-1 rounded-xs px-2 text-xs font-medium transition-colors cursor-pointer",
            theme === "light" || (theme === "system" && !isDark)
              ? "bg-primary text-primary-foreground"
              : "text-muted-foreground hover:text-foreground"
          )}
        >
          <Sun className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">Day</span>
        </button>
        <button
          type="button"
          onClick={() => setTheme("dark")}
          aria-label="Night mode (Lights off)"
          aria-pressed={theme === "dark"}
          className={cn(
            "inline-flex h-7 items-center gap-1 rounded-xs px-2 text-xs font-medium transition-colors cursor-pointer",
            theme === "dark" || (theme === "system" && isDark)
              ? "bg-primary text-primary-foreground"
              : "text-muted-foreground hover:text-foreground"
          )}
        >
          <Moon className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">Night</span>
        </button>
        <button
          type="button"
          onClick={() => setTheme("system")}
          aria-label="System theme"
          aria-pressed={theme === "system"}
          title="Match system theme"
          className={cn(
            "inline-flex h-7 w-7 items-center justify-center rounded-xs transition-colors cursor-pointer",
            theme === "system"
              ? "bg-muted text-foreground"
              : "text-muted-foreground hover:text-foreground"
          )}
        >
          <Monitor className="h-3.5 w-3.5" />
        </button>
      </div>
    );
  }

  const next = theme === "light" ? "dark" : theme === "dark" ? "system" : "light";
  return (
    <button
      type="button"
      onClick={() => setTheme(next)}
      aria-label={`Switch theme (current: ${theme})`}
      title={`Theme: ${theme}`}
      className={cn(
        "inline-flex h-9 w-9 items-center justify-center rounded-sm border border-border bg-card text-foreground hover:bg-muted transition-colors cursor-pointer",
        className
      )}
    >
      {theme === "dark" ? (
        <Moon className="h-4 w-4" />
      ) : theme === "light" ? (
        <Sun className="h-4 w-4" />
      ) : (
        <Monitor className="h-4 w-4" />
      )}
    </button>
  );
}
