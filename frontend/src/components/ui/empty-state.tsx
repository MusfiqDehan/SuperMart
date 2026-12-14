import * as React from "react";
import { cn } from "@/lib/utils/cn";

type EmptyIconLike = React.ReactNode | React.ComponentType<{ className?: string }>;

function renderEmptyIcon(icon?: EmptyIconLike) {
  if (!icon) return null;
  if (React.isValidElement(icon)) return icon;
  if (typeof icon === "function" || (typeof icon === "object" && icon !== null && "$$typeof" in icon)) {
    const Comp = icon as React.ComponentType<{ className?: string }>;
    return <Comp className="h-5 w-5" />;
  }
  return icon;
}

export function EmptyState({
  icon,
  title,
  description,
  action,
  className,
}: {
  icon?: EmptyIconLike;
  title: string;
  description?: string;
  action?: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center rounded-md border border-dashed border-border bg-card/50 px-6 py-12 text-center",
        className
      )}
    >
      {icon && (
        <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-md bg-muted text-muted-foreground">
          {renderEmptyIcon(icon)}
        </div>
      )}
      <h3 className="text-sm font-semibold text-foreground">{title}</h3>
      {description && (
        <p className="mt-1 max-w-md text-xs text-muted-foreground">{description}</p>
      )}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
