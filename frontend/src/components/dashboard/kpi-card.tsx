import * as React from "react";
import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils/cn";

type IconLike = React.ReactNode | React.ComponentType<{ className?: string }>;

function renderIconLike(icon?: IconLike) {
  if (!icon) return null;
  if (React.isValidElement(icon)) return icon;
  if (typeof icon === "function" || (typeof icon === "object" && icon !== null && "$$typeof" in icon)) {
    const Comp = icon as React.ComponentType<{ className?: string }>;
    return <Comp className="h-4 w-4" />;
  }
  return icon;
}

export function KpiCard({
  label,
  title,
  value,
  sublabel,
  subtitle,
  delta,
  icon,
  loading = false,
  className,
}: {
  label?: string;
  title?: string;
  value: React.ReactNode;
  sublabel?: string;
  subtitle?: string;
  delta?: { text: string; tone?: "positive" | "negative" | "neutral" };
  icon?: IconLike;
  loading?: boolean;
  className?: string;
}) {
  const displayLabel = label ?? title ?? "";
  const displaySub = sublabel ?? subtitle;
  return (
    <Card className={cn("overflow-hidden", className)}>
      <CardContent className="p-4 sm:p-5">
        <div className="flex items-start justify-between gap-2">
          <span className="text-xs font-medium text-muted-foreground">{displayLabel}</span>
          {icon && (
            <span className="flex h-8 w-8 items-center justify-center rounded-sm bg-muted text-foreground-secondary shrink-0">
              {renderIconLike(icon)}
            </span>
          )}
        </div>
        {loading ? (
          <Skeleton className="mt-2 h-7 w-28" />
        ) : (
          <div className="mt-2 font-[family-name:var(--font-display)] text-2xl font-semibold tracking-tight text-foreground tabular-nums">
            {value}
          </div>
        )}
        {(displaySub || delta) && (
          <div className="mt-1.5 flex items-center gap-2 text-xs">
            {delta && (
              <span
                className={cn(
                  "font-medium tabular-nums",
                  delta.tone === "positive" && "text-success",
                  delta.tone === "negative" && "text-destructive",
                  (!delta.tone || delta.tone === "neutral") && "text-muted-foreground"
                )}
              >
                {delta.text}
              </span>
            )}
            {displaySub && <span className="text-muted-foreground">{displaySub}</span>}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
