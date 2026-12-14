"use client";

import * as React from "react";
import * as PopoverPrimitive from "@radix-ui/react-popover";
import { Check, ChevronDown, Search, X } from "lucide-react";
import { cn } from "@/lib/utils/cn";

export interface SelectOption {
  value: string;
  label: string;
  disabled?: boolean;
  group?: string;
  description?: string;
}

export interface SelectProps
  extends Omit<React.SelectHTMLAttributes<HTMLSelectElement>, "size"> {
  /** Optional structured options array (can be used instead of <option> children). */
  options?: SelectOption[];
  /** Convenience callback emitting the selected string value directly. */
  onValueChange?: (value: string) => void;
  /** Placeholder when no option matches the current value. */
  placeholder?: string;
  /** Enable/disable search filter inside popover. Defaults to auto (>= 10 options). */
  searchable?: boolean;
  /** Compact size variant (e.g. for table pagination footers). */
  size?: "sm" | "md";
  /** Alignment of the dropdown popover relative to trigger. */
  align?: "start" | "center" | "end";
}

function extractText(node: React.ReactNode): string {
  if (typeof node === "string" || typeof node === "number") return String(node);
  if (Array.isArray(node)) return node.map(extractText).join("");
  if (React.isValidElement<{ children?: React.ReactNode }>(node)) {
    return extractText(node.props.children);
  }
  return "";
}

function parseOptionsFromChildren(
  children: React.ReactNode,
  groupName?: string
): SelectOption[] {
  const result: SelectOption[] = [];
  React.Children.forEach(children, (child) => {
    if (!React.isValidElement(child)) return;

    if (child.type === React.Fragment) {
      const fragProps = child.props as { children?: React.ReactNode };
      result.push(...parseOptionsFromChildren(fragProps.children, groupName));
      return;
    }

    if (child.type === "optgroup") {
      const ogProps = child.props as React.OptgroupHTMLAttributes<HTMLOptGroupElement>;
      result.push(...parseOptionsFromChildren(ogProps.children, ogProps.label));
      return;
    }

    if (child.type === "option") {
      const optProps = child.props as React.OptionHTMLAttributes<HTMLOptionElement>;
      const label = extractText(optProps.children);
      const value =
        optProps.value !== undefined && optProps.value !== null
          ? String(optProps.value)
          : label;
      result.push({
        value,
        label: label || value,
        disabled: Boolean(optProps.disabled),
        group: groupName,
      });
    }
  });
  return result;
}

export const Select = React.forwardRef<HTMLButtonElement, SelectProps>(
  (
    {
      className,
      children,
      options: explicitOptions,
      value,
      defaultValue,
      onChange,
      onValueChange,
      placeholder = "Select an option...",
      searchable,
      size = "md",
      align = "start",
      disabled = false,
      required = false,
      id,
      name,
      "aria-label": ariaLabel,
      "aria-labelledby": ariaLabelledBy,
      title,
    },
    ref
  ) => {
    const parsedOptions = React.useMemo(
      () => explicitOptions ?? parseOptionsFromChildren(children),
      [explicitOptions, children]
    );

    const isControlled = value !== undefined;
    const [uncontrolledValue, setUncontrolledValue] = React.useState<string>(() => {
      if (defaultValue !== undefined && defaultValue !== null) {
        return String(defaultValue);
      }
      return parsedOptions[0]?.value ?? "";
    });

    const currentValue = isControlled
      ? value === null
        ? ""
        : String(value)
      : uncontrolledValue;

    const listboxId = React.useId();
    const [open, setOpen] = React.useState(false);
    const [query, setQuery] = React.useState("");
    const [highlightedIndex, setHighlightedIndex] = React.useState(-1);
    const searchInputRef = React.useRef<HTMLInputElement>(null);
    const listRef = React.useRef<HTMLDivElement>(null);

    const showSearch =
      searchable !== undefined ? searchable : parsedOptions.length >= 10;

    const filteredOptions = React.useMemo(() => {
      const q = query.trim().toLowerCase();
      if (!q) return parsedOptions;
      return parsedOptions.filter(
        (opt) =>
          opt.label.toLowerCase().includes(q) ||
          opt.value.toLowerCase().includes(q) ||
          (opt.group && opt.group.toLowerCase().includes(q)) ||
          (opt.description && opt.description.toLowerCase().includes(q))
      );
    }, [parsedOptions, query]);

    const selectedOption = parsedOptions.find((opt) => opt.value === currentValue);

    React.useEffect(() => {
      if (open) {
        setQuery("");
        const idx = parsedOptions.findIndex((o) => o.value === currentValue);
        setHighlightedIndex(idx >= 0 ? idx : 0);
        if (showSearch) {
          requestAnimationFrame(() => searchInputRef.current?.focus());
        }
      }
    }, [open, currentValue, parsedOptions, showSearch]);

    const selectOption = React.useCallback(
      (nextValue: string) => {
        if (!isControlled) {
          setUncontrolledValue(nextValue);
        }
        onValueChange?.(nextValue);
        if (onChange) {
          const syntheticEvent = {
            target: { value: nextValue, name: name ?? "" },
            currentTarget: { value: nextValue, name: name ?? "" },
          } as unknown as React.ChangeEvent<HTMLSelectElement>;
          onChange(syntheticEvent);
        }
        setOpen(false);
      },
      [isControlled, name, onChange, onValueChange]
    );

    const moveHighlight = React.useCallback(
      (delta: number) => {
        if (filteredOptions.length === 0) return;
        setHighlightedIndex((prev) => {
          let next = prev;
          for (let tries = 0; tries < filteredOptions.length; tries++) {
            next = (next + delta + filteredOptions.length) % filteredOptions.length;
            if (!filteredOptions[next]?.disabled) return next;
          }
          return prev;
        });
      },
      [filteredOptions]
    );

    const handleKeyDown = (e: React.KeyboardEvent) => {
      if (disabled) return;
      if (!open) {
        if (e.key === "ArrowDown" || e.key === "ArrowUp" || e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          setOpen(true);
        }
        return;
      }

      if (e.key === "ArrowDown") {
        e.preventDefault();
        moveHighlight(1);
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        moveHighlight(-1);
      } else if (e.key === "Home") {
        e.preventDefault();
        setHighlightedIndex(0);
      } else if (e.key === "End") {
        e.preventDefault();
        setHighlightedIndex(Math.max(0, filteredOptions.length - 1));
      } else if (e.key === "Enter") {
        e.preventDefault();
        const opt = filteredOptions[highlightedIndex];
        if (opt && !opt.disabled) {
          selectOption(opt.value);
        }
      } else if (e.key === "Escape") {
        e.preventDefault();
        setOpen(false);
      }
    };

    // Group options cleanly while preserving order
    const groupedSections = React.useMemo(() => {
      const sections: Array<{ group?: string; items: Array<{ opt: SelectOption; idx: number }> }> =
        [];
      filteredOptions.forEach((opt, idx) => {
        const last = sections[sections.length - 1];
        if (last && last.group === opt.group) {
          last.items.push({ opt, idx });
        } else {
          sections.push({ group: opt.group, items: [{ opt, idx }] });
        }
      });
      return sections;
    }, [filteredOptions]);

    return (
      <div className={cn("relative inline-block w-full", className)}>
        {/* Native hidden input for HTML form submission & required constraint */}
        {name || required ? (
          <input
            type="text"
            tabIndex={-1}
            aria-hidden="true"
            name={name}
            required={required}
            value={currentValue}
            onChange={() => {}}
            className="pointer-events-none absolute inset-0 h-full w-full opacity-0"
          />
        ) : null}

        <PopoverPrimitive.Root open={open} onOpenChange={(next) => !disabled && setOpen(next)}>
          <PopoverPrimitive.Trigger asChild>
            <button
              ref={ref}
              id={id}
              type="button"
              role="combobox"
              aria-expanded={open}
              aria-controls={listboxId}
              aria-haspopup="listbox"
              aria-label={ariaLabel}
              aria-labelledby={ariaLabelledBy}
              title={title}
              disabled={disabled}
              onKeyDown={handleKeyDown}
              className={cn(
                "flex w-full items-center justify-between gap-2 rounded-md border border-input bg-card text-left text-foreground shadow-2xs transition-colors hover:border-border-strong focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50",
                size === "sm" ? "h-8 px-2.5 text-xs" : "h-9 px-3 text-sm",
                open && "border-primary ring-2 ring-ring/30"
              )}
            >
              <span
                className={cn(
                  "truncate",
                  !selectedOption && "text-muted-foreground"
                )}
              >
                {selectedOption ? selectedOption.label : placeholder}
              </span>
              <ChevronDown
                className={cn(
                  "shrink-0 text-muted-foreground transition-transform duration-150",
                  size === "sm" ? "h-3.5 w-3.5" : "h-4 w-4",
                  open && "rotate-180 text-primary"
                )}
              />
            </button>
          </PopoverPrimitive.Trigger>

          <PopoverPrimitive.Portal>
            <PopoverPrimitive.Content
              align={align}
              sideOffset={5}
              onKeyDown={handleKeyDown}
              className="z-[70] min-w-[var(--radix-popover-trigger-width)] max-w-[min(24rem,calc(100vw-2rem))] overflow-hidden rounded-lg border border-border bg-popover text-popover-foreground shadow-md outline-none data-[state=open]:animate-in data-[state=closed]:animate-out data-[state=closed]:fade-out-0 data-[state=open]:fade-in-0 data-[state=closed]:zoom-out-95 data-[state=open]:zoom-in-95"
            >
              {showSearch ? (
                <div className="flex items-center gap-2 border-b border-border bg-muted/30 px-2.5 py-2">
                  <Search className="h-3.5 w-3.5 shrink-0 text-muted-foreground" />
                  <input
                    ref={searchInputRef}
                    type="text"
                    value={query}
                    onChange={(e) => {
                      setQuery(e.target.value);
                      setHighlightedIndex(0);
                    }}
                    placeholder="Search options..."
                    className="w-full bg-transparent text-xs text-foreground placeholder:text-muted-foreground focus:outline-none"
                  />
                  {query ? (
                    <button
                      type="button"
                      onClick={() => setQuery("")}
                      className="text-muted-foreground hover:text-foreground"
                      aria-label="Clear search"
                    >
                      <X className="h-3 w-3" />
                    </button>
                  ) : null}
                </div>
              ) : null}

              <div
                id={listboxId}
                ref={listRef}
                role="listbox"
                className="max-h-64 overflow-y-auto p-1"
              >
                {groupedSections.length === 0 ? (
                  <p className="py-6 text-center text-xs text-muted-foreground">
                    No matching options
                  </p>
                ) : (
                  groupedSections.map((section, sIdx) => (
                    <div key={`${section.group ?? "default"}-${sIdx}`}>
                      {section.group ? (
                        <div className="px-2.5 pb-1 pt-2 text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
                          {section.group}
                        </div>
                      ) : null}
                      {section.items.map(({ opt, idx }) => {
                        const isSelected = opt.value === currentValue;
                        const isHighlighted = idx === highlightedIndex;
                        return (
                          <button
                            key={`${opt.value}-${idx}`}
                            type="button"
                            role="option"
                            aria-selected={isSelected}
                            disabled={opt.disabled}
                            onMouseEnter={() => setHighlightedIndex(idx)}
                            onClick={() => !opt.disabled && selectOption(opt.value)}
                            className={cn(
                              "flex w-full items-center justify-between gap-2 rounded-md px-2.5 py-1.5 text-left text-xs transition-colors",
                              opt.disabled
                                ? "cursor-not-allowed opacity-45"
                                : "cursor-pointer",
                              isSelected
                                ? "bg-primary/10 font-medium text-primary"
                                : isHighlighted
                                  ? "bg-muted text-foreground"
                                  : "text-foreground hover:bg-muted/70"
                            )}
                          >
                            <span className="min-w-0 flex-1">
                              <span className="block truncate">{opt.label}</span>
                              {opt.description ? (
                                <span className="block truncate text-[11px] font-normal text-muted-foreground">
                                  {opt.description}
                                </span>
                              ) : null}
                            </span>
                            {isSelected ? (
                              <Check className="h-3.5 w-3.5 shrink-0 text-primary" />
                            ) : null}
                          </button>
                        );
                      })}
                    </div>
                  ))
                )}
              </div>
            </PopoverPrimitive.Content>
          </PopoverPrimitive.Portal>
        </PopoverPrimitive.Root>
      </div>
    );
  }
);
Select.displayName = "Select";
